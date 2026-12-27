"""The actors of a cartoon in Google's voices: every character has an own narrator of Gemini TTS, own directions and an own pitch, so that nobody sounds like
somebody else. One request per person (all his sentences together, cut apart again at the pauses), not one per sentence: a Short needs three or four. A person whom
Google does not read any more today is played by the dramatic voice of this PC (vox.py); everybody else stays who he is."""
import re, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import vox
from .util import log, run, sha

# person of vox.py -> (Google's narrators, best first; half tones up or down; how he is played)
STARS = {
    'gravel': (('Algenib', 'Alnilam'), 0, 'a deep, gravelly, dramatic man'), 'epic': (('Orus', 'Alnilam'), 0, 'a powerful, proud man'), 'saga': (('Charon', 'Iapetus'), -1, 'a dark, slow, dangerous man'),
    'story': (('Algieba', 'Umbriel'), 0, 'a warm, playful storyteller'), 'fresh': (('Puck', 'Achird'), 0, 'an energetic young man'), 'amma': (('Sulafat', 'Vindemiatrix'), 0, 'a warm, caring mother'), 'bright': (('Aoede', 'Callirrhoe'), 0, 'a lively young woman'),
    'boy': (('Leda', 'Zephyr'), 2.5, 'a cheeky eight year old boy, breathless and curious'), 'girl': (('Zephyr', 'Leda'), 3.5, 'a clever little girl of six'), 'dada': (('Sadaltager', 'Rasalgethi'), -1.5, 'a very old grandfather: slow, shaky, chuckling, cracking voice'),
    'dadi': (('Gacrux', 'Vindemiatrix'), 1, 'an old Indian grandmother: strict, loving, dramatic, a little shaky'), 'beast': (('Alnilam', 'Orus'), -3.5, 'a huge proud beast: booming, lazy, growling'), 'squeak': (('Fenrir', 'Puck'), 6, 'a tiny nervous creature: quick, squeaky, panicking'),
    'sly': (('Zubenelgenubi', 'Achird'), 1, 'a sly trickster: oily, smug, drawing out his words'), 'lady': (('Kore', 'Despina'), 0, 'a confident, sharp, funny woman'), 'uncle': (('Sadachbia', 'Rasalgethi'), -1, 'a loud, funny Indian uncle, exaggerating everything'),
}
MOOD = {'neutral': '', 'happy': 'happy', 'laugh': 'laughing', 'proud': 'proud', 'sad': 'sad', 'cry': 'sobbing', 'angry': 'furious', 'evil': 'plotting, low', 'shock': 'shocked, gasping', 'scared': 'trembling with fear', 'think': 'thinking aloud', 'confused': 'confused',
        'smug': 'smug', 'love': 'tender', 'sleepy': 'yawning', 'tired': 'exhausted'}


def star(person, taken=()):
    """the Google narrator of this person, never the one of somebody else in the film."""
    names = STARS[person][0]; return next((n for n in names if n not in taken), names[0])


def casting(texts, narrator):
    """-> {person or None (the storyteller): (narrator of Google, half tones, directions, the numbers of his sentences)}"""
    out, taken = {None: (narrator, 0, '', [])}, {narrator}
    for i, t in enumerate(texts):
        k = vox.roles.get(t)
        if k is not None and k not in out:
            n = star(k, taken); taken.add(n); out[k] = (n, STARS[k][1], STARS[k][2], [])
        out[k][3].append(i)
    return {k: v for k, v in out.items() if v[3]}


def blocks(texts):
    """a story told by two: what one of them says without a break is one piece, so that he really tells it. -> (pieces, who says which)"""
    out, roles, last = [], {}, 0
    for t in texts:
        k = vox.roles.get(t)
        if out and k == last:
            out[-1] += ' ' + t
        else:
            out.append(t)
        last = k
        if k is not None:
            roles[out[-1]] = k
    return out, {t: k for t, k in roles.items() if t in out}


def bundles(ids, texts, most=260):
    """pieces that are recorded in one take, about two minutes each."""
    out, n = [[]], 0
    for i in ids:
        k = len(texts[i].split())
        if out[-1] and n + k > most:
            out.append([]); n = 0
        out[-1].append(i); n += k
    return out


def direction(lines, how, lang, story):
    """the style note of one person: who he is and what he feels in which sentence."""
    from .voice_gemini import LANG
    if vox.talk:
        who = f'You are {how}, sitting beside a storyteller who tells a true story. React like a real friend: curious, surprised, a little impatient, never acting or announcing.' if how else story + ' You tell it to a friend who sits beside you and speaks in the pauses.'
        return f'{who} {LANG.get(lang, LANG["en"])} The paragraphs belong to one conversation; you only hear your own part. Leave a clear silence of one and a half seconds after every paragraph. Never say a number, a name of a speaker or a stage direction that is not in the text.'
    feel = [f'{i + 1} {MOOD.get(vox.moods.get(t), "")}' for i, t in enumerate(lines) if MOOD.get(vox.moods.get(t))]; feel = f' Feelings by line: {", ".join(feel[:30])}.' if feel else ''
    return (f'You are the voice actor of one cartoon character: {how}. Act, do not read: big, funny, honest feelings like in a good animated film.' if how else story) + f' {LANG.get(lang, LANG["en"])} The lines come from different moments of the film. Leave a clear silence of one and a half seconds after every line. Never say a number, a name of a speaker or anything that is not written.{feel}'


def quiet(x, sr):
    """[(from, to)] of the silences, in samples."""
    import numpy as np
    n = int(.02 * sr); m = len(x) // n; e = np.sqrt((x[:m * n].astype(np.float64).reshape(m, n) ** 2).mean(1)); loud = e > max(120, .045 * np.percentile(e, 95)); out, a = [], None
    for i in range(m + 1):
        if i < m and not loud[i]:
            a = i if a is None else a
        elif a is not None:
            if (i - a) * .02 >= .16:
                out.append((a * n, i * n))
            a = None
    return out


def cut(x, sr, lines):
    """a take of several sentences -> one piece per sentence, cut at those silences that fit the lengths of the sentences best. None: it does not fit."""
    import numpy as np
    Q = quiet(x, sr); a = Q[0][1] if Q and Q[0][0] == 0 else 0; z = Q[-1][0] if Q and Q[-1][1] >= len(x) - .05 * sr else len(x); Q = [q for q in Q if q[0] > a and q[1] < z]; n = len(lines)
    if n == 1:
        return [x[a:z]]
    if len(Q) < n - 1:
        return None
    L = np.array([vox.letters(t) + 3 for t in lines], float); talk = z - a - sum(q[1] - q[0] for q in Q); want = L / L.sum() * talk; INF = 1e18
    spoken = lambda i, j: (Q[j][0] if j < len(Q) else z) - (Q[i][1] if i >= 0 else a) - sum(q[1] - q[0] for q in Q[i + 1:j]); C = {-1: (0.0, None)}; back = []
    for k in range(n):                                              # the k-th sentence goes from silence i to silence j
        new = {}
        for j in ([len(Q)] if k == n - 1 else range(k, len(Q) - (n - 2 - k))):
            best = (INF, None); long = 0 if j == len(Q) else min(1.5, (Q[j][1] - Q[j][0]) / sr)
            for i, (c, _) in C.items():
                if i < j:
                    c += abs(float(np.log(max(1, spoken(i, j)) / want[k]))) * 1.6 - long
                    if c < best[0]:
                        best = (c, i)
            new[j] = best
        back.append(new); C = new
    j = len(Q); ends = []
    for k in range(n - 1, -1, -1):
        i = back[k][j][1]
        if i is None:
            return None
        ends.append((Q[i][1] if i >= 0 else a, Q[j][0] if j < len(Q) else z)); j = i
    ends.reverse()
    if any(not 3.5 < len(re.sub(r'\W', '', t)) / max(.05, (q - p) / sr) < 32 and len(t) > 12 for t, (p, q) in zip(lines, ends)):
        return None
    pad = int(.05 * sr); return [x[max(0, p - pad):q + pad] for p, q in ends]


def higher(f, tones):
    """another pitch at the same speed; the throat goes along, which is what makes a mouse a mouse."""
    if tones:
        g = f.with_suffix('.tone.wav'); run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-af', f'rubberband=pitch={2 ** (tones / 12):.4f}:formant=shifted:pitchq=quality', '-ar', '24000', '-ac', '1', g]); g.replace(f)


def play(texts, wav, narrator, story, key, models, lang):
    """the whole cartoon, every sentence by the one who says it -> the model that read most of it. models: Google's, and vox.NAME when this PC may help."""
    if not vox.talk:
        return _play(texts, wav, narrator, story, key, models, lang)
    had = vox.roles; pieces, vox.roles = blocks(texts)
    try:
        return _play(pieces, wav, narrator, story, key, models, lang)
    finally:
        vox.roles = had                              # another model may be asked next, sentence by sentence


def _play(texts, wav, narrator, story, key, models, lang):
    import numpy as np
    from . import voice_gemini as g
    wav = Path(wav); google = [m for m in models if m in g.MODELS]; home = vox.NAME in models and vox.usable(); C = casting(texts, narrator); used, problems = {}, []; name = lambda k, i: wav.parent / f'part_{sha("actor", k or narrator, C[k][0], texts[i], vox.take)[:16]}.wav'

    def one(k):
        for ids in bundles(C[k][3], texts) if vox.talk else [C[k][3]]:
            take(k, ids)

    def take(k, ids):
        who, tones, how, _ = C[k]; ids = [i for i in ids if not name(k, i).exists()]
        if not ids:
            return
        tmp = wav.parent / f'cast_{k or "story"}.new.wav'; T = [texts[i] for i in ids]
        try:
            for turn in range(2):
                m = g.speak('\n\n'.join(T), tmp, who, direction(T, how, lang, story), key, models=google); x, sr = g._sound(tmp); parts = cut(x, sr, T)
                if parts:
                    break
            if not parts:
                raise RuntimeError(f'the sentences of {how or "the storyteller"} could not be told apart')
            for i, p in zip(ids, parts):
                f = name(k, i); t = f.with_suffix('.new.wav')
                with wave.open(str(t), 'wb') as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(p.tobytes())
                higher(t, tones); t.replace(f)
            used[m] = used.get(m, 0) + len(ids); log(f'voice: {who} plays {how or "the storyteller"}, {len(ids)} lines', 'voice')
        except g.WrongKey:
            raise
        except RuntimeError as e:
            problems.append((k, ids, e))
        finally:
            tmp.unlink(missing_ok=True)
    if google:
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(one, C))
    else:
        problems = [(k, C[k][3], g.DailyLimit("today's free Gemini voice limit is used up; it resets every day")) for k in C]
    if problems and not home:
        raise next((e for *_, e in problems if not isinstance(e, g.DailyLimit)), problems[0][2])
    for k, ids, e in problems:                                      # the graphics card of this PC, one after the other
        log(f'{C[k][2] or "the storyteller"}: {str(e)[:90]}; the dramatic voice of this PC plays this part', 'voice')
        for i in ids:
            f = name(k, i)
            if not f.exists():
                t = f.with_suffix('.new.wav'); vox.speak(texts[i], t, k or narrator, 7 + i % 5, vox.direct(k or narrator, texts[i])); t.replace(f)
        used[vox.NAME] = used.get(vox.NAME, 0) + len(ids)
    out = []; owner = {i: k for k in C for i in C[k][3]}
    for i in range(len(texts)):                                     # everybody equally loud, a short breath between two people
        x, sr = g._sound(name(owner[i], i)); loud = np.flatnonzero(np.abs(x.astype(np.int32)) > 350); x = x[max(0, loud[0] - int(.04 * sr)):loud[-1] + int(.09 * sr)] if len(loud) else x; y = x.astype(np.float64); v = np.abs(y) > 400
        level = np.sqrt((y[v] ** 2).mean()) if v.any() else 3000; y = np.clip(y * min(4, max(.3, 3600 / level)), -32000, 32000); out += [y.astype(np.int16), np.zeros(int(.24 * sr), np.int16)]
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(np.concatenate(out[:-1]).tobytes())
    return max(used, key=used.get) if used else (google or [vox.NAME])[0]
