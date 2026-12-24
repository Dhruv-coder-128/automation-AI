"""The background music, made here note by note (no licence issues): warm pads, a plucked melody, soft drums. The mood of the story picks
tempo, chords and drums; the title of the video is the seed for key, chord progression, melody and speed, so every video has its own tune.
A long film changes the tune at every chapter and moves to a related mood and back."""
import functools
import numpy as np
from scipy import signal

SR = 48000
MOODS = {
    #           bpm  chord roots (midi)     quality    drums     lead pattern (scale degrees, None = rest)
    'playful': (112, [60, 65, 67, 65], (0, 4, 7), 'light', [0, None, 2, 4, None, 4, 2, None]),
    'tense': (96, [50, 50, 46, 48], (0, 3, 7), 'pulse', [0, 0, None, 0, 3, None, 0, None]),
    'cinematic': (80, [48, 44, 51, 46], (0, 3, 7), 'toms', [None, None, 2, None, None, None, 1, None]),
    'news': (104, [57, 53, 60, 55], (0, 3, 7), 'tick', [0, 2, 1, 2, 0, 2, 1, 2]),
    'lofi': (76, [53, 52, 50, 48], (0, 4, 7), 'lofi', [2, None, None, 1, None, 0, None, None]),
    'mystery': (72, [45, 45, 41, 43], (0, 3, 7), 'none', [2, None, None, None, 1, None, None, None]),
    'epic': (92, [50, 46, 53, 48], (0, 3, 7), 'toms', [0, None, 1, None, 2, None, 1, 2]),
}
# other progressions (steps from the key note; upper case = major chord), so two videos with the same mood do not share a tune
TURNS = {'minor': [((0, 'm'), (-4, 'M'), (3, 'M'), (-2, 'M')), ((0, 'm'), (-7, 'm'), (-4, 'M'), (-2, 'M')), ((0, 'm'), (3, 'M'), (-2, 'M'), (-7, 'm')), ((0, 'm'), (0, 'm'), (-4, 'M'), (-5, 'm'))],
         'major': [((0, 'M'), (5, 'M'), (7, 'M'), (5, 'M')), ((0, 'M'), (-3, 'm'), (5, 'M'), (7, 'M')), ((0, 'M'), (7, 'M'), (-3, 'm'), (5, 'M')), ((0, 'M'), (4, 'm'), (5, 'M'), (7, 'M'))]}
NEXT = {'cinematic': ('mystery', 'epic'), 'epic': ('cinematic', 'tense'), 'mystery': ('cinematic', 'tense'), 'tense': ('mystery', 'news'), 'news': ('lofi', 'tense'), 'playful': ('lofi', 'news'), 'lofi': ('playful', 'cinematic')}     # where the chapters of a long film go


def t_(d):
    return np.arange(int(d * SR)) / SR


def filt(x, kind, f, order=2):
    return signal.sosfilt(signal.butter(order, np.array(f) / (SR / 2), btype=kind, output='sos'), x)


def env(d, attack, decay):
    t = t_(d); return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def sweep(f0, f1, d):
    t = t_(d); return np.sin(2 * np.pi * np.cumsum(f0 * (f1 / f0) ** (t / d)) / SR)


def hiss(d, n):
    return np.random.default_rng(900 + n).standard_normal(int(d * SR))


def note(midi):
    return 440 * 2 ** ((midi - 69) / 12)


@functools.lru_cache(256)
def pluck(m, d, bright=.6):
    f, t = note(m), t_(d)
    return ((np.sin(2 * np.pi * f * t) + bright * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 9) + .25 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 14)) * env(d, .004, d * .35)).astype('f4')


@functools.lru_cache(64)
def pad(m, d):
    f, t = note(m), t_(d); w = sum(signal.sawtooth(2 * np.pi * f * r * t) for r in (1, 1.005, .995)) / 3
    return (filt(w, 'lowpass', 1100) * np.minimum(1, t / (d * .25)) * np.minimum(1, (d - t) / (d * .25))).astype('f4')


@functools.lru_cache(64)
def drum(name, n=0):
    x = {'kick': lambda: sweep(130, 45, .22) * env(.22, .001, .07), 'hat': lambda: filt(hiss(.06, n), 'highpass', 7000) * env(.06, .001, .012),
         'snare': lambda: filt(hiss(.2, n + 50), 'bandpass', [900, 5000]) * env(.2, .001, .05) + sweep(220, 160, .2) * env(.2, .001, .04) * .5,
         'tom': lambda: sweep(110, 60, .5) * env(.5, .002, .16), 'tom2': lambda: sweep(150, 80, .35) * env(.35, .002, .1)}[name]()
    return x.astype('f4')


def play(mood, seconds, seed=1):
    """`seconds` of music as float32, loudest point 1."""
    bpm, roots, chord, drums, lead = MOODS.get(mood, MOODS['cinematic']); pick = np.random.default_rng(seed + 11); N = int(seconds * SR)
    steps = TURNS['major' if chord[1] == 4 else 'minor'][pick.integers(4)]; key = roots[0] + int(pick.integers(-3, 4)); bpm *= 1 + (pick.random() - .5) * .12
    lead = list(np.roll(np.array(lead, dtype=object), int(pick.integers(0, 4)) * 2)); lead = [d if d is None or pick.random() > .3 else int(pick.integers(0, 5)) for d in lead]
    beat = 60 / bpm; bar = beat * 4; calm = int(pick.integers(0, 2)) + 1; out = np.zeros(N + int(bar * SR) * 2, 'f4')

    def add(x, at, a):
        i = int(at * SR); n = min(len(x), len(out) - i)
        if n > 0:
            out[i:i + n] += x[:n] * a
    for b in range(int(N / SR / bar) + 1):
        t0 = b * bar; st, kind = steps[b % len(steps)]; root = key + st; tri = (0, 4, 7) if kind == 'M' else (0, 3, 7); on = b >= calm and b % 16 < 14      # a quiet start, and two calm bars before every new section
        for iv in tri:
            add(pad(root + iv, bar * 1.05), t0, .085)
        add(pad(root - 12, bar), t0, .14)
        for i, deg in enumerate(lead):
            if deg is not None:
                add(pluck(root + 12 + tri[deg % 3] + 12 * (deg // 3), beat * .9), t0 + i * beat / 2, .11)
        for q in range(4) if on else ():
            at = t0 + q * beat; v = (b * 4 + q) % 7
            if drums == 'light':
                add(drum('kick'), at, .35 if q % 2 == 0 else 0); add(drum('hat', v), at + beat / 2, .18); add(drum('snare', v), at, .12 if q % 2 else 0)
            elif drums == 'pulse':
                add(drum('kick'), at, .45); add(drum('kick'), at + beat * .25, .22)
            elif drums == 'toms' and q in (0, 2):
                add(drum('tom'), at, .5); add(drum('tom2'), at + beat * .75, .3 if q == 2 else 0)
            elif drums == 'tick':
                add(drum('hat', v), at, .14); add(drum('hat', v + 7), at + beat / 2, .08); add(drum('kick'), at, .3 if q == 0 else 0)
            elif drums == 'lofi':
                add(drum('kick'), at, .3 if q in (0, 2) else 0); add(drum('snare', v), at, .1 if q in (1, 3) else 0); add(drum('hat', v), at + beat * .66, .1)
    out = out[:N]; return out / (np.abs(out).max() or 1)


def film(mood, parts, seconds, seed=1):
    """the music of a film with chapters. parts: the seconds at which one begins. Every chapter has another tune; every second one moves to a related mood."""
    out = np.zeros(int(seconds * SR), 'f4'); ends = [*parts[1:], seconds]; other = NEXT.get(mood, ('mystery', 'epic'))
    for i, (a, z) in enumerate(zip(parts, ends)):
        x = play(mood if i % 2 == 0 else other[i // 2 % 2], z - a + 1.4, seed + i * 17); n = np.arange(len(x)); x *= (np.minimum(1, n / (SR * .7)) * np.minimum(1, (len(x) - n) / (SR * 1.4))).astype('f4'); j = int(a * SR); k = min(len(x), len(out) - j)
        if k > 0:
            out[j:j + k] += x[:k]
        pluck.cache_clear(); pad.cache_clear()
    return out
