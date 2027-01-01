"""Layered audio: voice + genre music loop + cued SFX + sidechain ducking. All sounds are synthesised here
(no licence issues). Run with the kit venv: JSON spec on stdin -> writes a 48 kHz stereo wav."""
import json, os, sys
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")              # nothing here needs a worker per core, and each one reserves memory
import numpy as np, soundfile as sf
from scipy import signal

SR = 48000
spec = json.load(sys.stdin)
rng = np.random.default_rng(spec.get('seed', 1))
N = int(spec['duration'] * SR) + SR // 2


def t_(d):
    return np.arange(int(d * SR)) / SR


def noise(d):
    return rng.standard_normal(int(d * SR))


def filt(x, kind, f, order=2):
    sos = signal.butter(order, np.array(f) / (SR / 2), btype=kind, output='sos')
    return signal.sosfilt(sos, x)


def env(d, attack, decay):
    t = t_(d)
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def sweep(f0, f1, d):
    t = t_(d)
    return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** (t / d)) / SR)


def sfx(name):
    if name == 'whoosh':
        x = noise(.55); k = np.sin(np.pi * t_(.55) / .55) ** 2
        return (filt(x, 'bandpass', [300, 2600]) * k + filt(x, 'bandpass', [1500, 6000]) * k ** 3 * .5) * .55
    if name == 'swish':
        return filt(noise(.28), 'bandpass', [1800, 7000]) * np.sin(np.pi * t_(.28) / .28) ** 2 * .4
    if name == 'pop':
        return sweep(320, 950, .12) * env(.12, .002, .035) * .7
    if name == 'click':
        return filt(noise(.05), 'highpass', 2500) * env(.05, .0005, .008) * .7
    if name == 'ding':
        t = t_(1.2)
        return sum(np.sin(2 * np.pi * f * t) * a for f, a in ((1318, 1), (2637, .4), (3951, .18))) * env(1.2, .002, .35) * .3
    if name == 'impact':
        return (sweep(150, 45, .6) * env(.6, .002, .16) + filt(noise(.6), 'lowpass', 1400) * env(.6, .001, .06) * .8) * .85
    if name == 'boom':
        return (sweep(90, 28, 1.6) * env(1.6, .004, .55) + filt(noise(1.6), 'lowpass', 500, 3) * env(1.6, .003, .35) * 1.4) * .8
    if name == 'riser':
        d = 1.4; k = (t_(d) / d) ** 2.2
        return (filt(noise(d), 'bandpass', [500, 5000]) * k * .5 + sweep(200, 1400, d) * k * .25)
    if name == 'footsteps':
        out = np.zeros(int(1.3 * SR))
        for i in range(4):
            s = filt(noise(.12), 'lowpass', 900) * env(.12, .001, .025) * (.9 if i % 2 else .7)
            a = int(i * .32 * SR); out[a:a + len(s)] += s
        return out
    if name == 'glitch':
        x = np.sign(sweep(90, 2400, .35)) * (rng.random(int(.35 * SR)) > .3)
        return filt(x, 'highpass', 600) * .22
    if name == 'heartbeat':
        out = np.zeros(int(1.0 * SR))
        for at, a in ((0, 1), (.22, .7)):
            s = sweep(70, 40, .18) * env(.18, .004, .05) * a; i = int(at * SR); out[i:i + len(s)] += s
        return out * .9
    if name == 'splash':
        return filt(noise(.8), 'bandpass', [400, 5000]) * env(.8, .006, .18) * .55
    return np.zeros(10)


KIT = spec.get('kit', 0) % 4                    # every film has its own set of effects: other pitch, other body
RATE = (1.0, .84, 1.16, .93)[KIT]


def voiced(name):
    x = sfx(name); n = max(2, int(len(x) / RATE)); x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    if KIT in (1, 3):                              # a room around it
        d = int((.071 if KIT == 1 else .043) * SR); y = np.zeros(len(x) + 5 * d); y[:len(x)] = x
        for i in range(1, 5):
            y[i * d:i * d + len(x)] += x * .42 ** i * (1 if i % 2 else -1)
        x = y
    if KIT == 2 and name in ('impact', 'boom', 'whoosh'):      # a brighter, harder top
        x = x + filt(np.abs(x) * noise(len(x) / SR + .01)[:len(x)], 'highpass', 3000) * .5
    return x


sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent)); import master, music


def load(f):
    a, sr = sf.read(f, dtype='float64'); a = a.mean(1) if a.ndim > 1 else a
    return signal.resample_poly(a, SR, sr) if sr != SR else a


voice = np.zeros(N, 'f4')                       # whole-film arrays are float32 and used block by block: a 10 minute film must not fill the memory
for v, a in zip(spec['voice'], master.narration([load(v['wav']) for v in spec['voice']])):
    i = int(v['at'] * SR); n = min(len(a), N - i); voice[i:i + n] += a[:n].astype('f4')

fx = np.zeros(N, 'f4')
cache = {}
for c in spec['sfx']:
    x = cache[c['name']] if c['name'] in cache else cache.setdefault(c['name'], voiced(c['name']))
    i = max(0, int(c['at'] * SR)); n = min(len(x), N - i)
    if n > 0:
        fx[i:i + n] += x[:n] * c.get('gain', 1.0)

mood = spec.get('music', 'cinematic'); parts = spec.get('parts') or [0]          # a long film: another tune, now and then a related mood, from chapter to chapter
mus = music.film(mood, parts, N / SR, spec.get('tune', 1)) if len(parts) > 1 else music.play(mood, N / SR, spec.get('tune', 1))
# the music steps back while somebody speaks and comes up between the sentences; it also leaves the band free in which words are understood
BLOCK = SR * 10; mus = np.pad(mus[:N], (0, max(0, N - len(mus))));          # N / SR * SR can come out one sample short
# spec['loop']: the end runs into the beginning, so the music does not say goodbye
q = 10 ** (-3.5 / 40); w = 2 * np.pi * 2300 / SR; al = np.sin(w) / 1.3
pocket = np.array([[1 + al * q, -2 * np.cos(w), 1 - al * q, 1 + al / q, -2 * np.cos(w), 1 - al / q]]); pocket /= pocket[0, 3]; zi = np.zeros((1, 2)); parts_ = []
for i in range(0, N, BLOCK):
    y, zi = signal.sosfilt(pocket, mus[i:i + BLOCK].astype('f8'), zi=zi); parts_.append(y.astype('f4'))
mus = np.concatenate(parts_); del parts_; gain = master.bed(voice, mus, spec.get('music_gain', .16) / .16) if spec.get('music_gain', .16) else np.zeros(2); late = int(.011 * SR); before = None
with sf.SoundFile(spec['out'], 'w', SR, 2, subtype='FLOAT') as out:
    for i in range(0, N, BLOCK):
        n = np.arange(i, min(N, i + BLOCK)); fade = np.minimum(1, n / (SR * (.08 if spec.get('loop') else .6))) * np.minimum(1, (N - n) / (SR * (.12 if spec.get('loop') else 1.2))); m = mus[i:i + BLOCK] * np.interp(n / (SR * .01), np.arange(len(gain)) + .5, gain) * fade
        x = fx[i:i + BLOCK] * spec.get('sfx_gain', 1.0) * .32; vo = voice[i:i + BLOCK]
        r = np.concatenate([before if before is not None else np.zeros(late), m])[:len(m)]; before = m[-late:]         # the right side hears the music 11 ms later
        out.write(master.limit(np.stack([vo + m + x, vo + r * .96 + x], 1), .89).astype('f4'))
print('ok')
