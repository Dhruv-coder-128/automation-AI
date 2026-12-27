"""Which word is spoken when. The finished recording is written down by a speech recogniser that returns the start and end of
every word (Gemini Transcribe, free tier, about 5 s for a 3 minute video), and the caption words are matched to what was HEARD.
So a scene always gets the sound of its own line, in any language, even where the narrator pauses, slows down or adds a breath."""
import base64, difflib, functools, json, re, subprocess, time, unicodedata, urllib.error, urllib.request
from . import limits, live

MODELS = ['gemini-transcribe-1', 'gemini-3.5-transcribe']
LATE = .07                                          # the recogniser reports word starts this much late (measured against the sound itself)


# ---------------------------------------------------------------- listening
def listen(wav, key, timeout=90, waits=(3, 8, 15)):
    """[[word, start, end]] of everything that is said in the file. Raises when no model answers."""
    mp3 = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-ar', '24000', '-ac', '1', '-b:a', '64k', '-f', 'mp3', '-'], capture_output=True, check=True, timeout=60).stdout
    body = json.dumps({'contents': [{'role': 'user', 'parts': [{'inlineData': {'mimeType': 'audio/mp3', 'data': base64.b64encode(mp3).decode()}}]}], 'generationConfig': {'audioTranscriptionConfig': {'wordTimestamp': True}}}).encode(); errors = []
    ask = [(m, w) for w in (*waits, 0) for m in MODELS]; dead = set()                # both listeners in turn; a busy one (503) is asked again a little later
    for model, pause in ask:
        if model not in dead:
            req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', body, {'x-goog-api-key': key, 'Content-Type': 'application/json'})
            try:
                with live.doing('Google', model, 'listening'), urllib.request.urlopen(req, timeout=timeout) as r:
                    got = parse(json.loads(r.read())); limits.used(model)
                if got:
                    return got
                errors.append(f'{model}: no words'); dead.add(model); continue
            except urllib.error.HTTPError as e:
                msg = e.read().decode('utf-8', 'replace'); errors.append(f'{model} {e.code}'); limits.refused(model, e.code, msg); wait = re.search(r'"retryDelay":\s*"(\d+)', msg)
                if e.code < 500 and (e.code != 429 or 'PerDay' in msg):
                    dead.add(model); continue
                time.sleep(min(30, int(wait[1]) + 1) if wait else pause)
            except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError) as e:
                errors.append(f'{model} {type(e).__name__}')
                if isinstance(e, TimeoutError):
                    dead.add(model)
    raise RuntimeError('nobody could listen to the recording: ' + ', '.join(errors))


def listen_long(wav, key, piece=170, ask=listen):
    """a film of many minutes is heard in pieces, cut where the narrator pauses; more exact than one long file, and side by side it is quicker too."""
    import tempfile, wave
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    import numpy as np
    with wave.open(str(wav), 'rb') as w:
        sr, n = w.getframerate(), w.getnframes(); pcm = w.readframes(n)
    if n / sr <= piece * 1.4:
        return ask(wav, key)
    e, floor = energy(pcm, sr); parts = -(-n // int(piece * sr)); at = [0]
    for i in range(1, parts):                                                   # the longest pause within 15 seconds of an even split
        mid = int(n / sr * i / parts / .02); best, run = (0, mid), 0
        for j in range(max(0, mid - 750), min(len(e), mid + 750)):
            run = run + 1 if e[j] <= floor else 0; best = max(best, (run, j - run // 2))
        at.append(int(best[1] * .02 * sr))
    at.append(n); x = np.frombuffer(pcm, np.int16)
    with tempfile.TemporaryDirectory(prefix='vs_hear_') as d:
        def one(i):
            f = Path(d) / f'{i}.wav'
            with wave.open(str(f), 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x[at[i]:at[i + 1]].tobytes())
            return [[t, a + at[i] / sr, b + at[i] / sr] for t, a, b in ask(f, key)]
        with ThreadPoolExecutor(3) as ex:
            return [w for part in ex.map(one, range(parts)) for w in part]


def parse(data):
    out = []; sec = lambda v: float(str(v or '0').rstrip('s'))
    for part in data['candidates'][0]['content']['parts']:
        for w in (part.get('audioTranscription') or {}).get('words') or []:
            a, b = sec(w.get('startOffset')), sec(w.get('endOffset'))
            if re.search(r'\w', w.get('word') or ''):
                out.append([w['word'], max(0.0, a - LATE), max(a - LATE + .04, b - LATE)])
    return sorted(out, key=lambda w: w[1])


# ---------------------------------------------------------------- the same word in two alphabets
_CONS = dict(zip('कखगघङचछजझञटठडढणतथदधनपफबभमयरलळवशषसह', 'kkggnccjjnttddnttddnppbbmyrllvsssh')) | {'ं': 'n', 'ँ': 'n', 'ऋ': 'r', 'ृ': 'r'}
_VOW = {**dict.fromkeys('अआाऍॅऑॉ', 'a'), **dict.fromkeys('इईिीएऐेै', 'i'), **dict.fromkeys('उऊुूओऔोौ', 'u')}
_PAIRS = [('tion', 'sn'), ('sion', 'sn'), ('cian', 'sn'), ('sch', 's'), ('chh', 'C'), ('ch', 'C'), ('kh', 'k'), ('gh', 'g'), ('th', 't'), ('dh', 'd'), ('ph', 'p'), ('bh', 'b'), ('sh', 's'), ('jh', 'j'), ('ck', 'k'), ('qu', 'kv'),
          ('geo', 'ju'), ('x', 'ks'), ('q', 'k'), ('w', 'v'), ('z', 'j'), ('f', 'p')]


@functools.lru_cache(20000)
def key(word):
    """a rough sound of the word: consonants only, and the first letter. 'degree' = 'डिग्री' = 'ડિગ્રી'. Digits stay digits."""
    w = unicodedata.normalize('NFD', word.lower()); w = ''.join(chr(ord(c) - 0x180) if '\u0a80' <= c <= '\u0aff' else c for c in w)
    w = ''.join(str(ord(c) - 0x966) if '\u0966' <= c <= '\u096f' else c for c in w); num = re.sub(r'\D', '', w)
    if num:
        return '#' + num
    if re.search(r'[\u0900-\u097f]', w):
        s = ''.join(_CONS.get(c) or _VOW.get(c, '') for c in w)
    else:
        s = re.sub(r'ge$', 'j', re.sub(r'[^a-z]', '', w))
        for a, b in _PAIRS:
            s = s.replace(a, b)
        s = re.sub(r'c(?=[eiy])', 's', s).replace('c', 'k').replace('C', 'c').replace('e', 'i').replace('o', 'u')
        s = re.sub(r'^kn', 'n', s)
    if not s:
        return w
    rest = re.sub(r'(?<=.)h', '', re.sub(r'[aiuy]', '', s[1:])); return re.sub(r'(.)\1+', r'\1', ('a' if s[0] in 'aiu' else s[0]) + rest)


@functools.lru_cache(200000)
def like(a, b):
    """0 to 1: could these two be the same spoken word?"""
    if a == b:
        return 1.0
    if a[:1] == '#' or b[:1] == '#':
        return .35 if a[:1] != b[:1] else .3 if a[1:2] == b[1:2] else .1
    r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    return r * (1 if a[:1] == b[:1] else .75)


def clean(text):
    """caption tokens that are really spoken (a lone dash or emoji is not)."""
    return [w for w in text.split() if re.search(r'\w', w)]


def match(said, heard):
    """for every script word the (first, last) index of the heard words that are it, or None. Dynamic programming over both lists;
    two words can be heard as one (or one as two), and a number can stand for a row of number words."""
    A, B = [key(w) for w in said], [key(w) for w in heard]; n, m = len(A), len(B)
    if not n or not m:
        return [None] * n
    INF = 1e9; band = max(40, abs(n - m) + 30); prev = None; back = []; cost = []
    for i in range(n + 1):
        mid = i * m // n; lo, hi = max(0, mid - band), min(m, mid + band); row = [INF] * (m + 1); bk = [None] * (m + 1)
        for j in range(lo, hi + 1):
            if i == 0:
                row[j] = .55 * j; bk[j] = (0, 1) if j else None; continue
            best, how = cost[i - 1][j] + .7, (1, 0)                             # word not heard
            if j:
                c = row[j - 1] + (.3 if A[i - 1][:1] == '#' else .55)           # something extra was heard (cheap right after a number: its other words)
                if c < best: best, how = c, (0, 1)
                c = cost[i - 1][j - 1] + 1.15 * (1 - like(A[i - 1], B[j - 1]))
                if c <= best: best, how = c, (1, 1)
                if j > 1 and '#' not in A[i - 1] + B[j - 2] + B[j - 1]:
                    c = cost[i - 1][j - 2] + 1.15 * (1 - like(A[i - 1], B[j - 2] + B[j - 1])) + .12
                    if c < best: best, how = c, (1, 2)
                if i > 1 and '#' not in A[i - 2] + A[i - 1] + B[j - 1]:
                    c = cost[i - 2][j - 1] + 1.15 * (1 - like(A[i - 2] + A[i - 1], B[j - 1])) + .12
                    if c < best: best, how = c, (2, 1)
            row[j] = best; bk[j] = how
        cost.append(row); back.append(bk)
    out = [None] * n; i, j = n, m
    while i > 0 or j > 0:
        di, dj = back[i][j] or ((1, 0) if i else (0, 1))
        if di and dj:
            for q in range(i - di, i):
                out[q] = (j - dj, j - 1, q - (i - di), di)
        i -= di; j -= dj
    for i, w in enumerate(out):                                                 # "1913" heard as three words: take them all
        if w and A[i][:1] == '#' and B[w[0]][:1] != '#':
            z = next((out[q][0] for q in range(i + 1, n) if out[q]), m); a = max([out[q][1] + 1 for q in range(i) if out[q]] or [0]); out[i] = (a, max(w[1], z - 1), 0, 1)
    return out


def closer(pcm, sr, heard, key, ask=listen):
    """over a long file the listener leaves out what it has just written down (a sentence said twice), and now and then its times run ahead of the voice.
    Both show as seconds of voice without words. Those places are heard again on their own, from a word that is certainly there to another one."""
    import numpy as np, tempfile, wave
    from pathlib import Path
    e, floor = energy(pcm, sr); H = [list(w) for w in heard]; total = len(pcm) / (2 * sr); x = np.frombuffer(pcm, np.int16); done = 0.0

    def same(p, q):                                                             # the first (or last) words of both lists are the same ones
        return max((sum(like(key_(u[0]), key_(v[0])) for u, v in zip(p[k:], q)) / max(1, min(len(p) - k, len(q))) for k in range(min(2, len(p)))), default=0) >= .6
    key_ = globals()['key']; asked = 0
    with tempfile.TemporaryDirectory(prefix='vs_near_') as d:
        while asked < 14:
            at = [w[1] for w in H] + [total]; i = None
            for k in range(len(H)):
                a, b = at[k], at[k + 1]; part = e[int(a / .02):int(b / .02)]
                if a >= done and b - a > (3.2 if re.search(r'\d', H[k][0]) else 1.7) and len(part) and float((part > floor).mean()) * (b - a) > 1.3:
                    i = k; break
            if i is None:
                break
            a, b = max(0, i - 7), min(len(H), i + 9); done = at[i + 1]
            for _ in range(4):
                t, z = max(0.0, at[a] - .06) if a else 0.0, at[b] - .06 if b < len(H) else total; f = Path(d) / f'{asked}.wav'; asked += 1
                with wave.open(str(f), 'wb') as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x[int(t * sr):int(z * sr)].tobytes())
                try:
                    got = [[w, s + t, min(q + t, z)] for w, s, q in ask(f, key, timeout=45, waits=(3, 8))]
                except RuntimeError:
                    break
                left, right = a == 0 or same(got[:5], H[a:a + 3]), b == len(H) or same(got[::-1][:5], H[a:b][::-1][:3])
                if left and right:
                    H[a:b] = got; done = max(done, z - .5); break
                a, b = a if left else max(0, a - 25), b if right else min(len(H), b + 25)
    return H


def added(said, heard, least=3):
    """[(i, j)]: rows of heard words i..j-1 that are not in the script. A narrator sometimes says a sentence twice, or puts one of its own in between.
    Like match(), but one long row of extra words costs little, so it stays in one piece instead of being spread over the script."""
    A, B = [key(w) for w in said], [key(w) for w in heard]; n, m = len(A), len(B)
    if not n or m < least:
        return []
    INF = 1e9; band = abs(n - m) + 60; prev = [[INF] * (m + 1) for _ in range(3)]; prev[0][0] = 0.0; back = []                # 0 = the same word, 1 = a script word nobody heard, 2 = an extra word
    for j in range(1, min(m, band) + 1):
        prev[2][j] = 1.3 + .1 * j
    back.append([None, None, bytearray([2] * (m + 1))]); back[0][2][1:2] = b'\0'
    for i in range(1, n + 1):
        cur = [[INF] * (m + 1) for _ in range(3)]; bk = [bytearray(m + 1) for _ in range(3)]; mid = i * m // n
        for j in range(max(0, mid - band), min(m, mid + band) + 1):
            c = [prev[s][j] for s in range(3)]; s = c.index(min(c)); cur[1][j] = c[s] + .85; bk[1][j] = s
            if j:
                c = [prev[s][j - 1] for s in range(3)]; s = c.index(min(c)); cur[0][j] = c[s] + 1.15 * (1 - like(A[i - 1], B[j - 1])); bk[0][j] = s
                c = [cur[0][j - 1] + 1.4, cur[1][j - 1] + 1.4, cur[2][j - 1] + .1]; s = c.index(min(c)); cur[2][j] = c[s]; bk[2][j] = s
        prev = cur; back.append(bk)
    i, j = n, m; s = min(range(3), key=lambda s: prev[s][m]); way = []
    while i > 0 or j > 0:
        way.append((s, i - 1, j - 1)); t = back[i][s][j] if back[i][s] is not None else 2
        i -= s != 2; j -= s != 1; s = t
    way.reverse(); out = []; k = 0
    while k < len(way):
        if way[k][0] != 2:
            k += 1; continue
        z = k
        while z < len(way) and way[z][0] == 2:
            z += 1
        a, b = way[k][2], way[z - 1][2] + 1; near = way[max(0, k - 4):k] + way[z:z + 4]; miss = sum(w[0] == 1 for w in near); number = any(w[0] == 0 and A[w[1]][:1] == '#' and B[w[2]][:1] != '#' or w[0] == 1 and A[w[1]][:1] == '#' for w in way[max(0, k - 2):k] + way[z:z + 2])
        if b - a >= (10 if number else least) and miss <= (b - a) // 4:                   # "5,359" may be heard as five words, and misheard words are not extra ones
            out.append((a, b))
        k = z
    return out


def once(said, heard, pcm, sr):
    """cuts out of a recording whatever is said twice or was never in the script -> (heard, pcm, [what was cut])."""
    import numpy as np
    x = np.frombuffer(pcm, np.int16).copy(); H = [list(w) for w in heard]; K = [key(w[0]) for w in H]; e, floor = energy(pcm, sr); gone = []

    def edge(i):                                                                # (the voice before word i stops, word i starts)
        if i <= 0:
            return 0.0, max(0.0, H[0][1] - .05) if H else 0.0
        if i >= len(H):
            t = H[-1][2]; return t, t
        z, a = H[i - 1][1], H[i][1]; t = max(0, int((min(z, a) - 1) / .02)) * .02; near = pcm[int(t * sr) * 2:int((a + 1) * sr) * 2]             # only the sound around the place
        return tuple(v + t for v in cuts(near, sr, [z - t], [a - t], floor=floor)[0])
    for a, b in reversed(added(said, [w[0] for w in H])):
        span = H[b - 1][2] - H[a][1]; part = e[int(H[a][1] / .02):int(H[b - 1][2] / .02)]
        if span < .13 * (b - a) or not len(part) or float((part > floor).mean()) < .5:           # the listener stuttered, not the narrator
            continue
        spots = [(a, b)]                                                        # the same piece may start a few words earlier or later: cut where the narrator pauses
        while spots[-1][1] < len(H) and spots[-1][1] - b < 40 and like(K[spots[-1][0]], K[spots[-1][1]]) > .6:
            spots.append((spots[-1][0] + 1, spots[-1][1] + 1))
        p, q = a, b
        while p > 0 and a - p < 40 and like(K[p - 1], K[q - 1]) > .6:
            p, q = p - 1, q - 1; spots.append((p, q))
        pause = lambda i: min(.6, (lambda v: v[1] - v[0])(edge(i))) if 0 < i < len(H) else .6
        p, q = max(spots, key=lambda s: (round(pause(s[0]) + pause(s[1]), 2), -abs(s[0] - a))); (stop, _), (stop2, go) = edge(p), edge(q); stop2 = max(stop2, go - .45, stop + .02); u, v = int(stop * sr), min(len(x), int(stop2 * sr)); d = (v - u) / sr
        n = min(int(.008 * sr), u, max(0, len(x) - v)); ramp = np.linspace(1, 0, n) if n else np.zeros(0)
        if n:
            x[u - n:u] = x[u - n:u] * ramp; x[v:v + n] = x[v:v + n] * ramp[::-1]
        gone.append(' '.join(w[0] for w in H[p:q])); x = np.concatenate([x[:u], x[v:]]); H = H[:p] + [[w, max(stop, s - d), max(stop, z - d)] for w, s, z in H[q:]]; K = K[:p] + K[q:]; pcm = x.tobytes(); e, floor = energy(pcm, sr)
    return H, x.tobytes(), gone[::-1]


def tighten(heard, pcm, sr, most=.55):
    """a narrator model sometimes stops for a second in the middle of the story. Silence longer than `most` becomes that long; words are never touched. -> (heard, pcm)"""
    import numpy as np
    e, floor = energy(pcm, sr); H = [list(w) for w in heard]; x = np.frombuffer(pcm, np.int16); keep, at, gone = [], 0, 0.0
    for i in range(len(H) - 1):
        a, b = H[i][1] + .05, H[i + 1][1] - .02; H[i][1] -= gone; H[i][2] -= gone
        if b - a <= most:
            continue
        lo, hi = int(a / .02), int(b / .02); best = (0, lo); run = 0
        for j in range(lo, min(hi, len(e))):
            run = run + 1 if e[j] <= floor else 0; best = max(best, (run, j + 1 - run))
        long = best[0] * .02 - most
        if long > .08:
            z = int((best[1] * .02 + most * .55) * sr); keep.append(x[at:z]); at = z + int(long * sr); gone += int(long * sr) / sr
    if H:
        H[-1][1] -= gone; H[-1][2] -= gone
    for p, q in zip(H, H[1:]):
        p[2] = min(p[2], max(p[1] + .03, q[1]))
    return (H, np.concatenate([*keep, x[at:]]).tobytes()) if keep else ([list(w) for w in heard], pcm)


def times(said, heard):
    """[[word, start, end, sure]] for every script word. Words nobody heard are spread between their neighbours."""
    hit = match(said, [w for w, _, _ in heard]); out = []
    for w, h in zip(said, hit):
        if not h:
            out.append([w, None, None, 0.0]); continue
        a, b = heard[h[0]][1], heard[h[1]][2]; d = (b - a) / h[3]
        k, q = key(w), key(''.join(x for x, _, _ in heard[h[0]:h[1] + 1]))
        out.append([w, a + d * h[2], a + d * (h[2] + 1), .8 if h[3] > 1 or (k[:1] == '#') != (q[:1] == '#') else like(k, q)])      # a number against its words: they are the only thing left there
    i, n = 0, len(out)
    while i < n:
        if out[i][1] is not None:
            i += 1; continue
        j = i
        while j < n and out[j][1] is None:
            j += 1
        a = out[i - 1][2] if i else max(0.0, (out[j][1] if j < n else 0) - .3 * (j - i)); b = out[j][1] if j < n else a + .3 * (j - i); L = [len(w[0]) + 1 for w in out[i:j]]; t = a; b = max(a + .03 * (j - i), b)
        for q, k in zip(range(i, j), L):
            out[q][1] = t; t += (b - a) * k / sum(L); out[q][2] = t
        i = j
    for p, q in zip(out, out[1:]):
        q[1] = max(q[1], p[1] + .02); p[2] = min(max(p[2], p[1] + .03), max(q[1], p[1] + .03)); q[2] = max(q[2], q[1] + .03)
    return out


def gaps(rows):
    """[(from, to)]: script words that were not spoken: a run of three or more unheard words squeezed into almost no time."""
    out, a = [], 0
    for i, r in enumerate(rows + [['', 0, 0, 1.0]]):
        if r[3] < .3:
            continue
        if i - a >= 3 and (rows[i - 1][2] - rows[a][1]) / (i - a) < .16:
            out.append((a, i))
        a = i + 1
    return out


def left_out(rows):
    return [' '.join(x[0] for x in rows[a:b]) for a, b in gaps(rows)]


# ---------------------------------------------------------------- where one scene ends and the next begins
def energy(pcm, sr, hop=.02):
    import numpy as np
    n = int(hop * sr); x = np.abs(np.frombuffer(pcm, np.int16).astype(np.int32)); e = x[:len(x) // n * n].reshape(-1, n).max(1)
    return e, max(300, .05 * float(np.percentile(e, 95))) if len(e) else 300


def cuts(pcm, sr, lasts, starts, hop=.02, floor=None):
    """for every scene change (its last word starts at lasts[i], the next scene's first word at starts[i]): (where the voice stops,
    where it starts again; a breath belongs to the next scene). Reported word ends are not used: they often reach over the pause."""
    import numpy as np
    e, f = energy(pcm, sr, hop); quiet = e <= (floor or f); out = []
    for z, a in zip(lasts, starts):
        lo, hi = max(0, int((min(z, a - .1) + .08) / hop)), min(len(e), int((a + .16) / hop)); best = None; i = lo
        while i < hi:
            if not quiet[i]:
                i += 1; continue
            j = i
            while j < hi and quiet[j]:
                j += 1
            n, off = (j - i) * hop, a - j * hop                                 # a short gap only counts right before the word: it may be a consonant
            if n >= .06 and (n >= .16 or -.1 <= off <= .12):
                score = n - .5 * max(0, off - .3) - max(0, -off - .1)
                if best is None or score > best[0]:
                    best = (score, i * hop, j * hop)
            i = j
        if best:
            out.append((best[1], best[2])); continue
        w = slice(max(0, int((a - .12) / hop)), max(int((a - .12) / hop) + 1, min(len(e), int((a + .06) / hop)))); t = (w.start + int(np.argmin(e[w]))) * hop if len(e[w]) else a
        out.append((t, t))
    return out


def scenes(lines, heard, pcm, sr):
    """[{'a','z','pause','words'}] per line: where its sound starts and ends in the recording, the pause after it and its word times."""
    said = [clean(t) for t in lines]; flat = [w for ws in said for w in ws]; rows = times(flat, heard); total = len(pcm) / (2 * sr); k, idx = 0, []
    for ws in said:
        idx.append((k, k + len(ws))); k += len(ws)
    gaps = cuts(pcm, sr, [rows[b - 1][1] for _, b in idx[:-1]], [rows[a][1] for a, _ in idx[1:]]); out = []; first, last = max(0.0, rows[0][1] - .1), min(total, rows[-1][2] + .35)
    e, floor = energy(pcm, sr); loud = [i for i in range(int(rows[-1][1] / .02), min(len(e), int(last / .02))) if e[i] > floor]; last = min(last, (loud[-1] + 1) * .02 + .25) if loud else last
    for i, (a, b) in enumerate(idx):
        s0 = first if i == 0 else gaps[i - 1][1]; s1 = last if i == len(idx) - 1 else gaps[i][0]; s1 = max(s1, s0 + .2)
        out.append({'a': s0, 'z': s1, 'pause': 0.0 if i == len(idx) - 1 else max(0.0, gaps[i][1] - gaps[i][0]), 'words': [[w, min(max(x, s0), s1), min(max(y, s0), s1)] for w, x, y, _ in rows[a:b]]})
    return out, rows


def sure(rows):
    """share of the script words that were clearly heard."""
    return sum(r[3] >= .5 for r in rows) / max(1, len(rows))
