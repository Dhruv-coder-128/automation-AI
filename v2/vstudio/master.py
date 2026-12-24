"""Turns the raw narration into a finished studio voice: even tone, no sharp s, the same level in every line, dense but not pumping.
Google's narrators come with very loud s and sh sounds and with lines of different loudness; both sound "computer made" on a phone."""
import numpy as np
from scipy import ndimage, signal

SR = 48000
OCT = (125, 250, 500, 1000, 2000, 4000, 8000)
TONE = (-1.5, .5, 0, -5, -9, -11.5, -14.5)             # energy per octave of a good documentary narrator, in dB against 500 Hz
LOUD = -17.0                                           # dBFS of the speaking voice inside the mix; the film is set to its final loudness later
db = lambda x: 20 * np.log10(np.maximum(x, 1e-9))
amp = lambda d: 10 ** (np.asarray(d) / 20)


def rms(x, ms=20):
    n = int(SR * ms / 1000); m = len(x) // n
    return np.sqrt((x[:m * n].reshape(m, n).astype('f8') ** 2).mean(1) + 1e-14) if m else np.sqrt([(x.astype('f8') ** 2).mean() + 1e-14]) if len(x) else np.array([1e-7])


def level(x):
    """loudness of the spoken parts only, pauses do not count."""
    e = rms(x); top = np.percentile(e, 95); on = e[e > top * .1]; return float(db(np.sqrt((on ** 2).mean()))) if len(on) else -120.0


def tone(x):
    f, p = signal.welch(x[:SR * 150], SR, nperseg=4096); e = np.array([10 * np.log10(p[(f >= c / 1.414) & (f < c * 1.414)].sum() + 1e-18) for c in OCT]); return e - e[2]


def _colour(x):
    """one gentle equaliser for the whole film, from how this narrator really sounds."""
    g = np.clip(.75 * (np.array(TONE) - tone(x)), (-3, -3, -3, -3, -4, -5, -8), (2, 2, 2, 3, 3, 3, 3))
    f = np.array([0, 50, 80, *OCT, 12000, SR / 2]); a = np.array([-60, -40, -4, *g, g[-1] * .7, g[-1] * .7]); grid = np.linspace(0, SR / 2, 1025)
    return signal.firwin2(2049, grid, amp(np.interp(np.log2(grid + 20), np.log2(f + 20), a)), fs=SR)


def _deess(x):
    """holds back only the moments in which s, sh and ch jump out."""
    sos = signal.butter(4, (4800, 11000), 'bandpass', fs=SR, output='sos'); hi = signal.sosfiltfilt(sos, x); k = int(.004 * SR)
    e = np.sqrt(ndimage.uniform_filter1d(hi ** 2, k) + 1e-14); full = np.sqrt(ndimage.uniform_filter1d(x ** 2, int(.12 * SR)) + 1e-14); limit = np.maximum(full, np.percentile(full, 60)) * amp(-13)
    g = np.minimum(1, (limit / e) ** .65); return x - hi * (1 - ndimage.uniform_filter1d(np.maximum(g, amp(-9)), k))


def _press(x, over, ratio, up=.006, down=.11):
    """a compressor: what is louder than `over` (dBFS) comes closer to it."""
    n = SR // 1000; m = -(-len(x) // n); e = db(np.abs(np.pad(x, (0, m * n - len(x))).reshape(m, n)).max(1)) - 3; a, b = np.exp(-.001 / up), np.exp(-.001 / down); s, out = -90.0, np.empty(m)
    for i, v in enumerate(e):
        s = (a if v > s else b) * s + (1 - (a if v > s else b)) * v; out[i] = s
    d = out - over; cut = np.where(d <= -4, 0, np.where(d >= 4, d, (d + 4) ** 2 / 16)) * (1 - 1 / ratio); return x * amp(-np.interp(np.arange(len(x)) / n, np.arange(m) + .5, cut))


def limit(x, top):
    """nothing above `top` (linear), without a click: the gain goes down 3 ms before the peak."""
    k = int(.003 * SR) | 1; pk = np.abs(x) if x.ndim == 1 else np.abs(x).max(1); g = np.minimum(1, top / np.maximum(pk, 1e-9)); g = ndimage.minimum_filter1d(g, 2 * k + 1); g = ndimage.uniform_filter1d(g, 2 * k + 1)
    return np.clip(x * (g if x.ndim == 1 else g[:, None]), -top, top)


def narration(clips):
    """[mono clips at 48 kHz] -> the same clips, same lengths, ready for the mix."""
    clips = [np.asarray(c, 'f8') for c in clips]; full = [c for c in clips if len(c) > SR // 10]
    if not full or max(np.abs(c).max() for c in full) < 1e-4:
        return clips
    whole = np.concatenate(full); fir = _colour(whole); mid = level(whole); out = []
    for c in clips:
        if len(c) <= SR // 10 or np.abs(c).max() < 1e-4:
            out.append(c); continue
        y = signal.fftconvolve(np.pad(c, 1024), fir, 'valid'); y = y * amp(np.clip(.8 * (mid - level(c)), -5, 6))
        out.append(_deess(y))
    k = LOUD - level(np.concatenate(out)); out = [_press(_press(c * amp(k), LOUD + 1, 1.8, .012, .22), LOUD + 4, 2.6) for c in out]; k = LOUD - level(np.concatenate([c for c in out if len(c)]))
    fade = int(.004 * SR); res = []
    for c in out:
        c = limit(c * amp(k), amp(-3.5))
        if len(c) > 4 * fade:                                     # a clip never starts or ends with a click
            c[:fade] *= np.linspace(0, 1, fade); c[-fade:] *= np.linspace(1, 0, fade)
        res.append(c)
    return res


UNDER, FREE = -16.0, -9.5                              # music against the voice: while somebody speaks, and in the pauses


def bed(voice, music, share=1.0):
    """gain curve (one value per 10 ms) that keeps the music under the words and lets it breathe between the sentences."""
    e = rms(voice, 10); top = np.percentile(e, 95); on = ndimage.binary_closing(np.pad(e > max(top * .09, 1e-5), 60), np.ones(45))[60:-60] if top > 1e-4 else np.zeros(len(e), bool)
    on = ndimage.binary_dilation(on, np.ones(17)); m = level(music); lo, hi = LOUD + UNDER - m, LOUD + FREE - m; g = np.where(on, lo, hi) + db(share); return amp(ndimage.gaussian_filter1d(g.astype('f8'), 11))
