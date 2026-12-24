"""Word timings for a voice engine that returns only audio (Gemini TTS).
The same text is read by a second engine that DOES report word times; both recordings are turned into MFCC features and
aligned with dynamic time warping, so every reference word time maps onto the real take. numpy only, ~1 s for a minute.
Runs in the kit venv:  python voice_align.py  < {"take": wav, "ref": wav, "words": [[w, start, end]], "breaks": [i, ...]}"""
import json, sys, wave
import numpy as np

HOP = 0.02


def read(path):
    with wave.open(str(path), 'rb') as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() > 1:
            x = x.reshape(-1, w.getnchannels()).mean(1)
    return x, sr


def features(x, sr):
    """cepstra + energy, mean/variance normalised over speech so two different speakers become comparable."""
    n, hop = int(.032 * sr), int(HOP * sr); x = np.append(x[0], x[1:] - .97 * x[:-1]); x = np.pad(x, (n // 2, n))
    idx = np.arange(0, len(x) - n, hop)[:, None] + np.arange(n); nfft = 1 << (n - 1).bit_length()
    p = np.abs(np.fft.rfft(x[idx] * np.hanning(n), nfft)) ** 2
    mel = lambda f: 2595 * np.log10(1 + f / 700); pts = 700 * (10 ** (np.linspace(mel(80), mel(min(7600, sr / 2)), 30) / 2595) - 1); b = np.fft.rfftfreq(nfft, 1 / sr)
    fb = np.maximum(0, np.minimum((b - pts[:-2, None]) / (pts[1:-1] - pts[:-2])[:, None], (pts[2:, None] - b) / (pts[2:] - pts[1:-1])[:, None]))
    lm = np.log(p @ fb.T + 1e-8); k = np.arange(28); c = lm @ np.cos(np.pi / 28 * (k + .5)[:, None] * np.arange(1, 14))
    e = np.log(p.sum(1) + 1e-8); lo, hi = np.percentile(e, 5), np.percentile(e, 95); s = np.clip((e - lo) / max(1e-3, hi - lo), 0, 1); v = s > .35
    c = (c - c[v].mean(0)) / (c[v].std(0) + 1e-6); d = np.gradient(c, axis=0)
    c = c * s[:, None]                                                  # silence carries no spectral colour
    return np.concatenate([c, d * .8, s[:, None] * 6], 1), s


def dtw(a, b):
    """path[i] = matching frame of b for every frame i of a (anti-diagonal sweep, fully vectorised rows)."""
    n, m = len(a), len(b); aa, bb = (a ** 2).sum(1), (b ** 2).sum(1)
    D = np.sqrt(np.maximum(0, aa[:, None] + bb[None] - 2 * a @ b.T)).astype(np.float32)
    r = m / n; i, j = np.arange(n)[:, None], np.arange(m)[None]; D += (np.abs(j - i * r) > max(150, .16 * m)) * 1e4      # both readers start and end together
    C = np.full((n + 1, m + 1), np.inf, np.float32); C[0, 0] = 0; T = np.zeros((n + 1, m + 1), np.int8)
    for s in range(2, n + m + 1):
        i = np.arange(max(1, s - m), min(n, s - 1) + 1); j = s - i
        o = np.stack([C[i - 1, j - 1] + D[i - 1, j - 1] * 1.4, C[i - 1, j] + D[i - 1, j - 1], C[i, j - 1] + D[i - 1, j - 1]]); q = o.argmin(0); C[i, j] = o[q, np.arange(len(i))]; T[i, j] = q
    path = [[] for _ in range(n)]; i, j = n, m
    while i > 0 and j > 0:
        path[i - 1].append(j - 1); q = T[i, j]
        if q == 0: i -= 1; j -= 1
        elif q == 1: i -= 1
        else: j -= 1
    out = np.array([np.mean(p) if p else np.nan for p in path]); ok = ~np.isnan(out)
    return np.interp(np.arange(n), np.arange(n)[ok], out[ok]), float(C[n, m] / (n + m))


def silences(s, dur):
    """[(start, end)] of pauses longer than 0.1 s in the take."""
    q = s < .3; out = []; i = 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            if (j - i) * HOP >= .1:
                out.append((i * HOP, min(dur, j * HOP)))
            i = j
        else:
            i += 1
    return out


def settle(out, sil):
    """no word starts before a pause that comes ahead of it, or ends after one that follows it."""
    for w in out:
        for s, e in sil:
            if e - s >= .22 and w[1] < e and w[2] > s:
                if s - w[1] < .2 and w[2] > e + .08:
                    w[1] = e
                elif s - w[1] >= .12 and w[2] - e < .15:
                    w[2] = s


def align(take, ref, words, breaks=()):
    x, sr = read(take); fx, sx = features(x, sr); dur = len(x) / sr; cost = 0.0
    if ref:
        y, sr2 = read(ref); fy, _ = features(y, sr2); k = -(-max(len(fx), len(fy)) // 4500)       # long takes are compared in coarser steps: the table grows with the square of the length
        pool = lambda f: f[:len(f) // k * k].reshape(-1, k, f.shape[1]).mean(1).astype(np.float32)
        path, cost = dtw(pool(fy), pool(fx)); mid = (k - 1) / 2; path = np.interp(np.arange(len(fy)), np.arange(len(path)) * k + mid, path * k + mid)
        at = lambda t: float(np.interp(t / HOP, np.arange(len(path)), path) * HOP); out = [[w, at(a), at(b)] for w, a, b in words]
    else:                                                               # no reference: spread by word length, snapped to pauses below
        L = np.cumsum([0] + [len(w) + 2 + 5 * (i + 1 in set(breaks)) for i, (w, _, _) in enumerate(words)]) / 1.0; L = L / L[-1] * (dur - .1) + .05
        out = [[w, float(L[i]), float(L[i + 1])] for i, (w, _, _) in enumerate(words)]
    sil = silences(sx, dur); breaks = set(breaks)
    for i in range(1, len(out)):                                       # sentence starts sit right after a real pause
        if i in breaks and sil:
            t = out[i][1]; near = [(abs(e - t) - min(.45, .6 * (e - a)), a, e) for a, e in sil if abs(e - t) < (.5 if ref else 1.2) or ref and e - a > .3 and abs(e - t) < 1.1 or a - .1 <= t <= e + .1]      # a long pause wins over a breath
            if near:
                _, a, e = min(near); out[i][1] = e; out[i - 1][2] = min(max(out[i - 1][1] + .05, a), e)
    settle(out, sil)
    prev = 0.0
    for w in out:                                                       # monotone, never empty
        w[1] = max(prev, w[1]); w[2] = min(dur, max(w[1] + .04, w[2])); prev = max(prev, w[1] + .02)
    for a, b in zip(out, out[1:]):
        a[2] = min(a[2], max(a[1] + .03, b[1]))
    return {'words': [[w, round(a, 3), round(b, 3)] for w, a, b in out], 'cost': round(cost, 3), 'dur': round(dur, 3)}


if __name__ == '__main__':
    q = json.load(sys.stdin)
    print(json.dumps(align(q['take'], q['ref'], q['words'], q.get('breaks', []))))
