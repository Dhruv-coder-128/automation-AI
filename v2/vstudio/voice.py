"""Narration + word timestamps. The narrator is a Google Gemini voice, or the one that lives on this PC (home_voice.py) when the user chose it; always one voice for the whole film,
word times from what is really heard in it. When Google's free voices are used up for the day the video waits (Later) and goes on by itself, unless its user prefers the voice of this PC.
Custom: drop <shot_id>.wav into project/custom_voice/ to read it yourself."""
import asyncio, json, re, shutil, subprocess, time, unicodedata, wave
from pathlib import Path
from . import paths
from .util import log, run, sha, read_json, write_json, backoff, media_duration
from . import chirp, home_voice, quiz, voice_gemini, voice_sync, vox

BEST = 'auto:best'
VOICES = {l: {BEST: 'Auto - best AI voice for this video', **{f'gemini:{k}': t for k, t in voice_gemini.VOICES.items()}, 'home:auto': 'Auto - the one that fits this video', **{f'home:{k}': t for k, (t, _) in vox.PEOPLE.items()}, **{f'home:{k}': f'Simple: {t}' for k, t in home_voice.NAMES.items()}} for l in ('en', 'hi', 'hinglish', 'gu')}
GAP = 0.10


def default_voice(lang):
    return BEST


def choose(voice):
    """the voice of a request; older videos may still ask for one that is no longer offered."""
    return voice if str(voice or '').startswith('gemini:') or str(voice or '') in ('home:auto', *(f'home:{p}' for p in (*vox.PEOPLE, *home_voice.PEOPLE))) else 'gemini:auto'


def _groups(texts, limit=70):
    out = [[]]
    for t in texts:
        if out[-1] and sum(len(x.split()) for x in out[-1]) + len(t.split()) > limit:
            out.append([])
        out[-1].append(t)
    return [' '.join(g) for g in out]


REFS = {'en': ['en-US-AndrewNeural', 'en-US-GuyNeural', 'en-GB-RyanNeural'], 'hi': ['hi-IN-MadhurNeural', 'hi-IN-SwaraNeural'], 'gu': ['gu-IN-NiranjanNeural', 'gu-IN-DhwaniNeural']}
_stalled = {}                                                                # voice -> when it last failed; single voices of the free service hang now and then


def _reference(texts, lang, wav):
    """the same script read by the Microsoft voice, only for its word times; nobody ever hears it. Short pieces side by side: one long request can stall for minutes."""
    import wave
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    parts = _groups(texts); files = [wav.with_suffix(f'.{i}.mp3') for i in range(len(parts))]
    try:
        voices = sorted(REFS.get({'hinglish': 'hi'}.get(lang, lang), REFS['en']), key=lambda v: _stalled.get(v, 0) > time.time() - 900); got = None
        for i, voice in enumerate(voices):                                   # one voice for every piece, so the comparison stays even
            ex = ThreadPoolExecutor(6)
            try:
                got = [f.result() for f in [ex.submit(_edge, p, voice, 1.1, f, 14) for p, f in zip(parts, files)]]; break
            except Exception as e:
                _stalled[voice] = time.time()
                if i == len(voices) - 1:
                    raise RuntimeError(f'{voice}: {type(e).__name__} {e}')
            finally:
                ex.shutdown(wait=True, cancel_futures=True)
        words, sound, at = [], [], 0.0
        for ws, f in zip(got, files):
            pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-f', 's16le', '-ar', '24000', '-ac', '1', '-'], capture_output=True, check=True, timeout=60).stdout
            words += [[w, a + at, b + at] for w, a, b in ws]; sound.append(np.frombuffer(pcm, np.int16)); at += len(sound[-1]) / 24000
        with wave.open(str(wav), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(np.concatenate(sound).tobytes())
        return words
    finally:
        for f in files:
            f.unlink(missing_ok=True)


def _estimate(texts, wav, lang):
    """word times without a listener: compare the take with a Microsoft reading of the same text. Less exact; only when nobody can listen."""
    ref_wav = wav.with_suffix('.ref.wav')
    try:
        try:
            words = _reference(texts, lang, ref_wav); b = split_by_shot(texts, words)[1:-1]
        except Exception as e:
            log(f'timing reference unavailable ({str(e)[:80]}); estimating word times', 'voice', 'warn')
            words = [[w, 0, 0] for w in ' '.join(texts).split() if _norm_tok(w)]; b, k = [], 0
            for t in texts[:-1]:
                k += len([w for w in t.split() if _norm_tok(w)]); b.append(k)
        return json.loads(run([paths.venv_python(), Path(__file__).with_name('voice_align.py')], input=json.dumps({'take': str(wav), 'ref': str(ref_wav) if ref_wav.exists() else '', 'words': words, 'breaks': b}), timeout=120 + len(words) // 2))['words']
    finally:
        ref_wav.unlink(missing_ok=True)


def _heard(lines, texts, wav, lang):
    """(word times, how): what is really heard in the recording, or the estimate when the listener is not available."""
    from . import config, pool
    cfg = config.load()
    if cfg.get('GEMINI_API_KEY'):
        try:
            heard = voice_sync.listen_long(wav, cfg['GEMINI_API_KEY'])
            with wave.open(str(wav), 'rb') as w:
                p = w.getparams(); pcm = w.readframes(w.getnframes())
            heard = voice_sync.closer(pcm, p.framerate, heard, cfg['GEMINI_API_KEY']); heard, pcm, gone = voice_sync.once([x for t in texts for x in voice_sync.clean(t)], heard, pcm, p.framerate)
            if gone:                                                            # a sentence said twice would hold its picture for ten seconds
                with wave.open(str(wav), 'wb') as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(p.framerate); w.writeframes(pcm)
                log(f'cut out what the voice said twice or added: "{gone[0][:70]}"' + (f' and {len(gone) - 1} more' if len(gone) > 1 else ''), 'voice')
            return heard, 'heard'
        except Exception as e:
            log(f'{str(e)[:160]}; ' + ('Groq listens instead' if pool.ready(ears=True) else 'estimating the word times'), 'voice', 'warn')
    if pool.ready(ears=True):                                                   # another listener. It knows some languages less well: only what fits the script is believed
        try:
            heard = voice_sync.listen_long(wav, '', ask=pool.hear); sure = voice_sync.sure(voice_sync.times([w for t in lines for w in voice_sync.clean(t)], heard))
            if sure >= .85:
                return heard, 'heard'
            log(f'Groq understood only {round(sure * 100)}% of the words; estimating the word times', 'voice', 'warn')
        except Exception as e:
            log(f'Groq could not listen ({str(e)[:100]}); estimating the word times', 'voice', 'warn')
    return _estimate(texts, wav, lang), 'estimated'


def _gemini(texts, lines, wav, name, lang, fmt, art=None, only=None):
    """a directed take that says every word of the script -> (word times, how, model). A take that skips words is recorded again by the next model."""
    from . import config
    art = art or {}; name = (art.get('narrator') if art.get('narrator') in voice_gemini.VOICES else voice_gemini.AUTO.get(fmt, 'Charon')) if name == 'auto' else name; raw = wav.with_suffix('.raw.wav'); models = [only] if only else voice_gemini.readers(); kept = None
    try:
        for attempt in (0, 1):
            vox.take = attempt
            try:
                model = voice_gemini.record(texts, raw, name, voice_gemini.style_note(fmt, lang, art.get('tone')), config.load()['GEMINI_API_KEY'], models)
            except RuntimeError:
                if kept:
                    break
                raise
            # stored as it was spoken, only without rumble; the studio sound is made in the mix (master.py)
            out = wav.with_suffix(f'.{attempt}.wav')
            run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', 'highpass=f=60', '-ar', '24000', '-ac', '1', out])
            heard, how = _heard(lines, texts, out, lang); dur = media_duration(out); pace = sum(len(t.split()) for t in texts) / max(1, dur)
            rows = voice_sync.times([w for t in lines for w in voice_sync.clean(t)], heard) if how == 'heard' else []
            gone = voice_sync.left_out(rows); good = voice_sync.sure(rows) if rows else 1.0
            if not 1.2 < pace < 5.5:
                gone, good = gone or ['the take does not match the script'], 0.0
            log(f'voice ready: {name}, {model}, {dur:.0f}s' + (f', {round(good * 100)}% of the words heard' if rows else ''), 'voice')
            if kept is None or good > kept[0]:
                kept = (good, out, heard, how, gone, model)
            models = [m for m in models if m != model or m == voice_gemini.DRAMA and not attempt]          # this one can simply try again: another take, the same person
            if not gone and good >= .8 or not models:
                break
            if good >= .9 and len(rows) > 200 and sum(len(g.split()) for g in gone) < .12 * len(rows):
                log(f'the voice left out {len(gone)} {"place" if len(gone) == 1 else "places"}; only those sentences are recorded again', 'voice'); break      # a long film is not read twice for a few words (_synth_whole does the rest)
            log(f'the voice left something out ("{(gone or ["unclear words"])[0][:60]}"); recording again', 'voice', 'warn')
        if kept[0] < .5:
            raise RuntimeError('the recording does not match the script')
        if kept[4]:
            log(f'the voice may have skipped: {kept[4][0][:80]}', 'voice', 'warn')
        shutil.move(str(kept[1]), str(wav))
        for f in wav.parent.glob('part_*.wav'):                        # the film has its voice
            f.unlink(missing_ok=True)
        return kept[2], kept[3], kept[5]
    finally:
        for f in [raw, *(wav.with_suffix(f'.{i}.wav') for i in (0, 1))]:
            f.unlink(missing_ok=True)


def _proportional(text, dur):
    words = text.split(); total = sum(len(w) + 2 for w in words) or 1; t = 0.05; out = []
    for w in words:
        d = (len(w) + 2) / total * max(0.1, dur - 0.15); out.append([w, round(t, 3), round(t + d, 3)]); t += d
    return out


def _fit_to_script(heard, text, dur):
    """Keep the script's spelling; take timing from recognised words (difflib alignment, gaps interpolated)."""
    import difflib
    words = text.split(); norm = lambda w: re.sub(r'\W+', '', w.lower())
    sm = difflib.SequenceMatcher(None, [norm(w) for w in words], [norm(w) for w, _, _ in heard], autojunk=False)
    times = [None] * len(words)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            times[a + k] = (heard[b + k][1], heard[b + k][2])
    out = []; i = 0; prev = heard[0][1] if heard else 0.05
    while i < len(words):
        if times[i]:
            out.append([words[i], *times[i]]); prev = times[i][1]; i += 1; continue
        j = i
        while j < len(words) and not times[j]:
            j += 1
        nxt = times[j][0] if j < len(words) else dur - 0.05
        step = max(0.08, nxt - prev) / (j - i)
        for k in range(i, j):
            out.append([words[k], round(prev + (k - i) * step, 3), round(prev + (k - i + 1) * step, 3)])
        prev = nxt; i = j
    return out


def _map_by_index(heard, display_text):
    """captions are Latin Hinglish, the voice read Devanagari: spread the heard word times over the caption words."""
    shown = display_text.split(); m = len(heard)
    if not shown or not m:
        return []
    out = []
    for i, w in enumerate(shown):
        a = min(m - 1, int(i * m / len(shown))); b = min(m - 1, max(a, int((i + 1) * m / len(shown)) - 1))
        out.append([w, heard[a][1], heard[b][2]])
    for i in range(len(out) - 1):                      # no overlaps
        out[i][2] = min(out[i][2], out[i + 1][1]) if out[i + 1][1] > out[i][1] else out[i][2]
    return out


def _edge(text, voice, speed, mp3, timeout=None):
    import edge_tts
    async def go():
        com = edge_tts.Communicate(text, voice, rate=f'{int((speed - 1) * 100):+d}%', boundary='WordBoundary')
        words = []
        with open(mp3, 'wb') as f:
            async for ch in com.stream():
                if ch['type'] == 'audio':
                    f.write(ch['data'])
                elif ch['type'] == 'WordBoundary':
                    words.append([ch['text'], ch['offset'] / 1e7, (ch['offset'] + ch['duration']) / 1e7])
        return words
    return asyncio.run(asyncio.wait_for(go(), timeout or 45 + len(text.split()) / 3))      # the service sometimes stalls in the middle of a long text


def spoken(s):
    """text for the voice engine: the speech field (native script) or the line, always ending in a punctuation mark
    so the engine pauses, and keeping the caption's question mark (a hook question must SOUND like a question)."""
    t = (s.get('speech') or s['line']).strip()
    if s['line'].rstrip().endswith('?') and not t.endswith('?'):
        t = t.rstrip('.।!,; ') + '?'
    if t and t[-1] not in '.?!।…':
        t += '.'
    return t


def _norm_tok(w):
    return ''.join(c for c in unicodedata.normalize('NFC', w) if not unicodedata.category(c).startswith(('P', 'S'))).lower()


def split_by_shot(shot_texts, heard):
    """the whole script was read in ONE take (natural intonation). Find where each shot starts in the heard word list:
    difflib on normalised tokens, unmatched starts estimated from neighbours. Returns n+1 heard-word indices."""
    import difflib
    toks, owner = [], []
    for i, t in enumerate(shot_texts):
        for w in t.split():
            if _norm_tok(w):
                toks.append(_norm_tok(w)); owner.append(i)
    hn = [_norm_tok(w) for w, _, _ in heard]; m = len(heard); n = len(shot_texts)
    first = [owner.index(i) if i in owner else None for i in range(n)]
    sm = difflib.SequenceMatcher(None, toks, hn, autojunk=False)
    amap = {}
    for a, b, k in sm.get_matching_blocks():
        for j in range(k):
            amap[a + j] = b + j
    bounds = [0]
    for i in range(1, n):
        f = first[i]; end = first[i + 1] if i + 1 < n and first[i + 1] is not None else len(toks)
        h = None
        if f is not None:
            j = next((j for j in range(f, end) if j in amap), None)
            if j is not None:
                h = amap[j] - (j - f)
            else:
                h = round(f / max(1, len(toks)) * m)
        h = bounds[-1] + 1 if h is None else h
        bounds.append(min(m - (n - i), max(bounds[-1] + 1, h)))
    bounds.append(m)
    return bounds


LONGEST = 900               # a 16:9 film of the user's own script
LIMIT = 178                 # seconds of finished video; Shorts and Reels end at three minutes
EDGES = 1.02                # the breath before the first word and the picture that stays after the last one (see timeline)
BRISK = {'en': 2.55, 'hi': 2.55, 'hinglish': 2.6, 'gu': 2.2}               # words per second below which a script of the user's own drags
SPEED = {'en': 1.05, 'hi': 1.04, 'hinglish': 1.04}                              # part of a recording's name, so older recordings stay valid
SYNC = 3                    # version of the scene cutting; older videos are cut again from their own recording


TEMPO = {'en': 4.3, 'hi': 5.1, 'hinglish': 5.1, 'gu': 5.3}                   # syllables per second every film is told with: the middle of the first 34 recordings, which went from 4.2 to 5.8
PER_WORD = {'en': 1.6, 'hi': 1.87, 'hinglish': 1.87, 'gu': 2.3}


def syllables(text):
    """how much there is to say. Words are no measure: a sentence of long words sounds rushed when it gets the time of short ones."""
    n = 0
    for w in re.findall(r'[\w\u0900-\u097F\u0A80-\u0AFF]+', text.lower()):
        num = re.findall(r'\d+', w)
        if num:
            n += sum(2 + len(x) for x in num)
        elif re.search(r'[\u0900-\u0AFF]', w):
            k = len(re.findall(r'[\u0904-\u0914\u0915-\u0939\u0958-\u095F\u0A85-\u0A94\u0A95-\u0AB9]', w)) - len(re.findall(r'[\u094D\u0ACD]', w)); n += max(1, k - (k > 1 and bool(re.search(r'[\u0915-\u0939\u0A95-\u0AB9]$', w))))
        else:
            n += max(1, len(re.findall(r'[aeiouy]+', w)) - bool(re.search(r'[aeiouy].*[^l]e$', w)))
    return n


def tempo(lang, opts=None):
    from . import options
    return TEMPO.get(lang, 4.3) * options.SPEED.get((opts or {}).get('pace'), 1.0)


def _even(full, pcm, sr, seg, cut, lines, texts, want):
    """one speed from the first sentence to the last, and the same in every film: stretches of about eight seconds that were read too fast or too slowly are
    brought near the wanted syllables per second, at the same pitch. A stretch is changed by 8 to 16 percent at most, and never much more than the one before it."""
    groups, i = [], 0
    for j in range(len(seg)):
        long = sum(z - a for a, z in seg[i:j + 1])
        if long >= 8 and ENDS.search(lines[j].strip()) or j == len(seg) - 1:
            if j == len(seg) - 1 and long < 4 and groups:
                groups[-1][1] = j
            else:
                groups.append([i, j])
            i = j + 1
    ks = []
    for i, j in groups:
        rate = sum(syllables(t) for t in texts[i:j + 1]) / max(.5, sum(z - a for a, z in seg[i:j + 1])); ks.append(min(1.16, max(.92, 1 + .8 * (want / rate - 1))))
    ks = [round(k * .6 + (ks[max(0, n - 1)] + ks[min(len(ks) - 1, n + 1)]) * .2, 3) for n, k in enumerate(ks)]
    if all(abs(k - 1) < .012 for k in ks):
        return pcm, seg
    T = len(pcm) / (2 * sr); cuts = [0.0, *[(seg[j][1] + seg[j + 1][0]) / 2 if seg[j + 1][0] > seg[j][1] else seg[j + 1][0] for _, j in groups[:-1]], T]; new, out, at = [], list(seg), 0.0
    from concurrent.futures import ThreadPoolExecutor

    def one(n):
        raw = pcm[int(cuts[n] * sr) * 2:int(cuts[n + 1] * sr) * 2]
        if abs(ks[n] - 1) < .005 or not raw:
            return raw
        a, b = full.with_suffix(f'.e{n}.wav'), full.with_suffix(f'.f{n}.wav'); _write(a, raw, sr)
        run(['ffmpeg', '-v', 'error', '-y', '-i', a, '-af', f'atempo={ks[n]:.4f}', '-ar', str(sr), '-ac', '1', b]); r = _read(b)[0]; a.unlink(missing_ok=True); b.unlink(missing_ok=True); return r
    with ThreadPoolExecutor(4) as ex:
        new = list(ex.map(one, range(len(groups))))
    for n, (i, j) in enumerate(groups):
        k = (cuts[n + 1] - cuts[n]) / max(.01, len(new[n]) / (2 * sr)); move = lambda t, o=cuts[n], b=at, k=k: b + (t - o) / k
        for x in range(i, j + 1):
            out[x] = (max(0.0, move(seg[x][0])), move(seg[x][1])); cut[x]['words'] = [[t, move(a), move(b)] for t, a, b in cut[x]['words']]
        at += len(new[n]) / (2 * sr)
    log(f'voice evened out: {min(ks):.2f} to {max(ks):.2f} times the recorded speed', 'voice'); return b''.join(new), out


def goal(req):
    """seconds the finished film should have. Shorts end at three minutes; an "8 minute" film ends safely after minute 8, because only from there YouTube shows adverts in the middle."""
    n = req.get('length') or LIMIT; return n + (14 if n >= 480 else 6) if req.get('wide') else min(LIMIT, n)


def fit(total, req, ends, pace=9, lang=None):
    """(speed, extra pause after each sentence) that bring the recording to the length the user chose. A topic video is as long as
    asked: up to 6 percent faster (one speed in every film matters more than the exact second), or a little more air between the sentences. It is never really slowed down: a slowed voice sounds
    like a machine (rated 5 instead of 8 of 10 by blind listeners). The user's own script keeps its own length."""
    still = req.get('still', 0); want = goal(req) - EDGES - still; most = (LONGEST if req.get('wide') else LIMIT) - EDGES - still           # still: seconds without a voice, the countdowns of a quiz
    if req.get('script'):
        k = total / most; k = 1.0 if k > 1.12 else k                                  # a long script of the user's own is left alone when that is not enough
        return min(1.12, max(1.0, k, BRISK.get(lang, 0) / pace)), 0.0
    if total > want * 1.01:                                                # a slow voice may be hurried more only where the film would stop being a Short
        return min(1.12 if req.get('wide') or total / 1.12 <= most else 1.24, max(total / most, min(1.06, total / want))), 0.0
    if total > want * .985:
        return 1.0, 0.0
    if total < want * .78:                                                 # the script was cut short on purpose: a natural voice matters more
        return 1.0, 0.0
    gap = min(.2, (want - total) / ends) if ends else 0.0
    return max(.98, min(1.0, (total + gap * ends) / want)), gap


def plain(words):
    """this take was made by a model for conversations (see voice_gemini): flat, not a narrator."""
    return any(x in str(words.get('_model', '')) for x in ('live', 'native-audio'))


def doubled(words):
    """an older video in which the narrator said something twice: a scene with seconds of sound that belong to none of its words."""
    if words.get('_once') or '_take' not in words:
        return False
    for k, x in words.items():
        W = x.get('words') if k[0] != '_' and isinstance(x, dict) else None
        if W and max([b[1] - a[2] for a, b in zip(W, W[1:])] + [x['dur'] - W[-1][2]]) > 1.8:
            return True
    return False


def _write(f, pcm, sr):
    with wave.open(str(f), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm)


def _read(f):
    with wave.open(str(f), 'rb') as w:
        return w.readframes(w.getnframes()), w.getframerate()


def _segments(lines, texts, heard, how, pcm, sr):
    """where every line lies in a take: ([(from, to)], cut, rows, how). Each scene = its words + a short breath on both sides; the long pauses between sentences are dropped (reels pace)."""
    if len(heard) < len(texts):
        raise RuntimeError('voice engine returned too few word timings')
    cut, rows = voice_sync.scenes(lines, heard, pcm, sr)
    if voice_sync.sure(rows) < .7:                                         # captions and speech are written very differently: match the speech text, then spread the captions over it
        cut, rows = voice_sync.scenes(texts, heard, pcm, sr); how = how if voice_sync.sure(rows) >= .7 else 'estimated'
        for c, t in zip(cut, lines):
            c['words'] = _map_by_index(c['words'], t)
    seg = []
    for i, c in enumerate(cut):
        before = cut[i - 1]['pause'] if i else .2
        seg.append((max(0.0, c['a'] - min(.1, before * .4)), min(len(pcm) / (2 * sr), c['z'] + min(.22, c['pause'] * .6))))
    return seg, cut, rows, how


def _faster(full, pcm, sr, k, seg, cut):
    """the take a little faster (or a touch slower), same pitch."""
    if abs(k - 1) <= .005:
        return pcm, seg
    f = full.with_suffix('.fast.wav'); run(['ffmpeg', '-v', 'error', '-y', '-i', full, '-af', f'atempo={k:.4f}', '-ar', str(sr), '-ac', '1', f]); pcm = _read(f)[0]; f.unlink(missing_ok=True)
    for c in cut:
        c['words'] = [[t, x / k, y / k] for t, x, y in c['words']]
    return pcm, [(a / k, z / k) for a, z in seg]


def _clip(adir, key, s, text, pcm, sr, a, z, words, gap):
    wav = adir / f'{key}_{SYNC}_{s["id"]}.wav'; _write(wav, pcm[int(a * sr) * 2:int(z * sr) * 2], sr)
    words = [[t, round(min(z - a, max(0, x - a)), 3), round(min(z - a, max(0, y - a)), 3)] for t, x, y in words]
    return {'key': key, 'wav': wav.name, 'dur': round(z - a, 3), 'words': words, 'gap': round(gap, 3), 'say': sha(text)[:12]}


ENDS = re.compile(r'[.!?।…]["\'”’)]*$')


def unchanged(shots, texts, lines, result, adir):
    """{index: old clip} of the lines whose sound can stay as it is, in the same order as before."""
    import difflib
    old = [(k, v) for k, v in sorted(result.items()) if k[0] != '_' and isinstance(v, dict) and (adir / v.get('wav', '-')).is_file()]
    if not old:
        return {}
    exact = all('say' in v for _, v in old); was = [('bad ' + k) if v.get('bad') else v['say'] if exact else ' '.join(w[0] for w in v['words']) for k, v in old]
    now = [sha(t)[:12] for t in texts] if exact else [' '.join(voice_sync.clean(t)) for t in lines]; out = {}
    for a, b, n in difflib.SequenceMatcher(None, now, was, autojunk=False).get_matching_blocks():
        out.update({a + i: old[b + i][1] for i in range(n)})
    return out


def _patch(project, shots, texts, lines, voice, name, result, key, lang, fmt, art, hole=False):
    """a few lines were changed, added or removed: only their sentences are recorded, by the same narrator. None = record everything."""
    adir = project / 'audio'; who = art.get('narrator') or voice_gemini.AUTO.get(fmt, '') if name == 'auto' else name; req = read_json(project / 'request.json', {})
    if plain(result) or result.get('_voice') != voice or result.get('_how') != 'heard' or result.get('_sync') != SYNC or (result.get('_name') or who) != who or result.get('_tone', art.get('tone')) != art.get('tone'):
        return None
    if result.get('_model') == voice_gemini.CHIRP and result.get('_chirp') != chirp.who(who):
        return None                                                        # another narrator was chosen for Chirp since then
    keep = unchanged(shots, texts, lines, result, adir); n = len(shots); new = [i not in keep for i in range(n)]
    if not keep or not any(new) and len(keep) == sum(k[0] != '_' for k in result):
        return None                                                        # nothing is known to be different: the safe way
    for i in range(n):                                                     # whole sentences, so the melody is right
        if new[i]:
            j = i
            while j > 0 and not ENDS.search(lines[j - 1].strip()) and not new[j - 1]:
                j -= 1; new[j] = True
            j = i
            while j < n - 1 and not ENDS.search(lines[j].strip()) and not new[j + 1]:
                j += 1; new[j] = True
    ids = [i for i in range(n) if new[i]]; count = lambda L: sum(len(t.split()) for t in L)
    if count(lines[i] for i in ids) > max(60, .45 * count(lines)):
        return None
    k = max(1.0, float(result.get('_speed') or 1)); gap = max([v.get('gap') or 0 for v in keep.values()] or [0]); out, model, rows = {}, result.get('_model', ''), []
    if ids:
        log(f'recording only the {len(ids)} changed {"line" if len(ids) == 1 else "lines"}, the rest of the voice stays', 'voice'); full = adir / f'take_{key}.part.wav'; T, L = [texts[i] for i in ids], [lines[i] for i in ids]
        first = result.get('_model'); first = first if first in (*voice_gemini.MODELS, voice_gemini.CHIRP, *voice_gemini.AT_HOME) else None         # the model that read the film: another one would be heard as another narrator
        try:
            try:
                heard, how, model = _gemini(T, L, full, name, lang, fmt, art, first)
            except voice_gemini.WrongKey:
                raise
            except RuntimeError:
                if not first:
                    raise
                if not hole:
                    log('the voice model of this film is not free now: the whole text is read again, so that it stays one voice', 'voice'); return None
                heard, how, model = _gemini(T, L, full, name, lang, fmt, art)      # words are missing in a fresh recording: better said by a close voice than not at all
            pcm, sr = _read(full)
            if how == 'heard':
                heard, pcm = voice_sync.tighten(heard, pcm, sr); _write(full, pcm, sr)
            seg, cut, rows, how = _segments(L, T, heard, how, pcm, sr)
            if result.get('_even') and how == 'heard':
                pcm, seg = _even(full, pcm, sr, seg, cut, L, T, tempo(lang, read_json(project / 'storyboard.json', {}).get('opts'))); _write(full, pcm, sr)
            pcm, seg = _faster(full, pcm, sr, k, seg, cut)
        finally:
            full.unlink(missing_ok=True)
        for q, i in enumerate(ids):
            a, z = seg[q]; out[i] = _clip(adir, key, shots[i], texts[i], pcm, sr, a, z, cut[q]['words'], gap if ENDS.search(lines[i].strip()) and i < n - 1 else 0.0)
    clips = {i: out.get(i) or {**keep[i], 'say': sha(texts[i])[:12]} for i in range(n)}; total = sum(c['dur'] + (c.get('gap') or 0) for c in clips.values()) + EDGES
    if not req.get('wide') and total > LIMIT and sum(v['dur'] for x, v in result.items() if x[0] != '_') + EDGES <= LIMIT:
        return None                                                        # it would stop being a Short: the whole take is fitted to the length instead
    # several clips may have had the names that the new numbering needs: every kept one moves to its own name
    for i in range(n):
        if i not in out:
            src = adir / clips[i]['wav']; tmp = adir / f'move_{shots[i]["id"]}.wav'; shutil.copy(src, tmp)
    for i in range(n):
        if i not in out:
            wav = f'{key}_{SYNC}_{shots[i]["id"]}.wav'; (adir / f'move_{shots[i]["id"]}.wav').replace(adir / wav); clips[i] = {**clips[i], 'key': key, 'wav': wav}
    head = {**{a: b for a, b in result.items() if a[0] == '_'}, '_take': key, '_model': model, '_name': who, '_natural': round(total, 2)}
    if rows:
        head['_heard'] = round((float(result.get('_heard') or 1) * len(keep) + voice_sync.sure(rows) * len(ids)) / max(1, len(keep) + len(ids)), 3)
    return {**head, **{s['id']: clips[i] for i, s in enumerate(shots)}}


def _tidy(adir, words):
    """clips no scene uses any more."""
    used = {v['wav'] for k, v in words.items() if k[0] != '_' and isinstance(v, dict)}
    for f in [*adir.glob('*_s*.wav'), *adir.glob('*_x*.wav')]:
        if f.name not in used:
            f.unlink(missing_ok=True)


def take_key(storyboard, voice):
    """the same key = the same recording."""
    name = voice.split(':', 1)[1]; fmt, lang = storyboard.get('format') or 'body', storyboard.get('language', 'en')
    art = storyboard.get('art') or {}; own = [art.get('narrator') if name == 'auto' else '', art.get('tone')] if art.get('narrator') or art.get('tone') else []; opts = storyboard.get('opts') or {}; own += [opts['pace']] if opts.get('pace') else []; own += [storyboard['talk']['who']] if storyboard.get('talk') else []
    return sha('whole', *(spoken(s) for s in storyboard['shots']), voice, SPEED.get(lang, 1.0), fmt, *own)[:20]


def _synth_whole(project, storyboard, voice, result):
    """one take for the whole script, then every scene gets exactly the stretch in which its own line is heard."""
    adir = project / 'audio'; name = voice.split(':', 1)[1]; shots = storyboard['shots']
    texts, lines = [spoken(s) for s in shots], [s['line'] for s in shots]
    fmt, lang = storyboard.get('format') or 'body', storyboard.get('language', 'en')
    art = storyboard.get('art') or {}; opts = storyboard.get('opts') or {}
    key = take_key(storyboard, voice); there = all(s['id'] in result and (adir / result[s['id']]['wav']).exists() for s in shots); bad = any(isinstance(v, dict) and v.get('bad') for v in result.values())
    weak = bool(read_json(project / 'request.json', {}).get('best_voice')) and result.get('_model') in (voice_gemini.SPARE, *voice_gemini.AT_HOME) and not vox.roles or bool(vox.roles and there and result.get('_take') and not result.get('_cast') and read_json(project / 'request.json', {}).get('recast'))         # the user wants this film read by a better model, or its characters by actors
    same = result.get('_take') == key and there and not plain(result) and not bad and not weak
    if same and result.get('_sync') == SYNC and result.get('_how') != 'estimated' and not doubled(result):
        return result
    full = adir / f'take_{key}.wav'; how = 'heard'; model = result.get('_model', '')
    if same:                                                               # the voice is fine, only the cutting was not
        log('checking which words are heard in which scene', 'voice')
        _write(full, b''.join(_read(adir / result[s['id']]['wav'])[0] for s in shots), 24000)
        heard, how = _heard(lines, texts, full, lang)
        if how != 'heard':
            full.unlink(missing_ok=True); return result
    else:
        cast = vox.roles; vox.roles = cast if result.get('_cast') else {}                    # an older cartoon was read by one narrator: a changed line stays his
        part = _patch(project, shots, texts, lines, voice, name, result, key, lang, fmt, art) if result.get('_take') and not doubled(result) and not weak else None
        if part:
            write_json(project / 'words.json', part); _tidy(adir, part); return part
        vox.roles = cast
        log(f'voicing the whole script with {voice}', 'voice')
        heard, how, model = _gemini(texts, lines, full, name, lang, fmt, art)
    pcm, sr = _read(full)
    if how == 'heard':
        heard, pcm = voice_sync.tighten(heard, pcm, sr); _write(full, pcm, sr)
    seg, cut, rows, how = _segments(lines, texts, heard, how, pcm, sr); even = result.get('_even') if same else how == 'heard'
    if even and not same:
        pcm, seg = _even(full, pcm, sr, seg, cut, lines, texts, tempo(lang, opts)); _write(full, pcm, sr)
    ends = [i for i, t in enumerate(lines[:-1]) if ENDS.search(t.strip()) and shots[i]['id'][0] != 'x']; T = sum(z - a for (a, z), s in zip(seg, shots) if s['id'][0] != 'x')          # x..: the other opening, not a part of the length
    k, gap = fit(T, {**read_json(project / 'request.json', {}), 'still': quiz.holds({'shots': shots})}, len(ends), sum(len(t.split()) for t, s in zip(lines, shots) if s['id'][0] != 'x') / max(.1, T), lang)
    pcm, seg = _faster(full, pcm, sr, k, seg, cut)
    if abs(k - 1) > .005:
        log(f'voice made {abs(round((k - 1) * 100))}% {"faster" if k > 1 else "slower"} to fit the length', 'voice')
    out = {'_take': key, '_voice': voice, '_name': (art.get('narrator') or voice_gemini.AUTO.get(fmt, '')) if name == 'auto' else name, '_tone': art.get('tone'), '_model': model, '_sync': SYNC, '_once': how == 'heard', '_how': how, '_heard': round(voice_sync.sure(rows), 3),
           '_speed': round(k * float((result.get('_speed') or 1) if same else 1), 4), '_natural': round(T + EDGES, 2), **({'_even': True} if even else {}), **({'_cast': True} if (result.get('_cast') if same else vox.roles) else {}), **({'_chirp': result.get('_chirp') if same else chirp.who((art.get('narrator') or voice_gemini.AUTO.get(fmt, '')) if name == 'auto' else name)} if model == voice_gemini.CHIRP else {})}
    for i, s in enumerate(shots):
        out[s['id']] = _clip(adir, key, s, texts[i], pcm, sr, *seg[i], cut[i]['words'], gap if i in ends else 0.0)
    full.unlink(missing_ok=True); ws = lines if len(rows) == sum(len(voice_sync.clean(t)) for t in lines) else texts; owner = [i for i, t in enumerate(ws) for _ in voice_sync.clean(t)]
    if how == 'heard' and not same and len(owner) == len(rows) > 200:
        holes = {owner[k] for a, z in voice_sync.gaps(rows) for k in range(a, z)}
        for i in holes:
            out[shots[i]['id']]['bad'] = True
        if holes:
            write_json(project / 'words.json', out); part = _patch(project, shots, texts, lines, voice, name, out, key, lang, fmt, art, True)
            for i in holes:
                out[shots[i]['id']].pop('bad', None)
            out = part or out
    write_json(project / 'words.json', out); _tidy(adir, out); return out


def synth(project: Path, storyboard: dict, voice: str = BEST):
    """the narration of a video: {shot_id: {wav, dur, words}}. Raises Later when Google cannot give its voice right now."""
    from . import auto, config
    (project / 'audio').mkdir(exist_ok=True)
    if all((project / 'custom_voice' / f'{s["id"]}.wav').exists() for s in storyboard['shots']):
        return _own_voice(project, storyboard)
    from . import opening
    storyboard = opening.both(storyboard)          # the other opening is spoken in the same breath: one voice, and no second recording
    r = read_json(project / 'request.json', {}); voice = choose(voice); key = config.load().get('GEMINI_API_KEY')
    plainly = voice[5:] in home_voice.PEOPLE and voice.startswith('home:'); here = home_voice.ready() or vox.usable() and not plainly
    if not key and config.refused() and not voice.startswith('home:') and (not here or not r.get('spare_voice') and (r.get('best_voice') or auto.settings()['narrator'] == 'google')):
        raise voice_gemini.Later(voice_gemini.KEYGONE, time.time() + 3600)          # only Google's voice will do: the video waits for the new key
    if voice.startswith('home:') and not here:
        raise RuntimeError('the voice of this PC is not downloaded yet: open Settings and press Download there, or choose a Google voice')
    if not key and not here:
        raise RuntimeError('the voice needs the free Google key: open Settings and paste it there')
    try:
        vox.take = 0; vox.lang = storyboard.get('language', 'en'); vox.talk, vox.roles, vox.moods = bool(storyboard.get('talk')), roles(project, storyboard, voice), feelings(storyboard)
        voice_gemini.allow_spare('play' if vox.roles and not vox.talk and not voice.startswith('home:') and not r.get('best_voice') or vox.roles and r.get('spare_voice') else 'plain' if plainly else 'only' if voice.startswith('home:') or not key else True if r.get('spare_voice') else False if r.get('best_voice') else None); return _synth_whole(project, storyboard, voice, read_json(project / 'words.json', {}))
    except voice_gemini.DailyLimit as e:
        raise voice_gemini.Later("Google's free voice is used up for today", voice_gemini.resets() or time.time() + 3600) from e
    except voice_gemini.WrongKey:
        if not key or not config.refused():                                # Google was asked again and does take the key
            raise voice_gemini.Later("Google's voice did not answer properly", 0) from None
        log(voice_gemini.KEYGONE, 'voice', 'warn'); return synth(project, storyboard, voice)          # now as somebody without a key
    except (RuntimeError, OSError) as e:
        if voice.startswith('home:') or not key:
            raise
        raise voice_gemini.Later(f"Google's voice did not answer properly ({str(e)[:140]})") from e
    finally:
        voice_gemini.allow_spare(None); vox.roles = {}; vox.moods = {}; vox.take = 0; vox.talk = False; vox.stop()


def roles(project, sb, voice):
    """cartoon: sentence -> person of vox.py. The voice the user picked is the storyteller; the characters always have their own. Empty when one storyteller tells it all."""
    from . import talk, toon
    if sb.get('talk'):
        return {} if voice.startswith('home:') and (not vox.usable() or voice[5:] in home_voice.PEOPLE) else talk.roles(sb, spoken)
    if not sb.get('toon') or sb['toon'].get('told') == 'narrator' or voice.startswith('home:') and (not vox.usable() or voice[5:] in home_voice.PEOPLE):
        return {}
    art = (sb.get('art') or {}).get('narrator') or voice_gemini.AUTO['cartoon']; who = toon.voices(sb); P = vox.cast(sb['toon']['cast'], art if voice in ('gemini:auto', 'home:auto') else voice.split(':', 1)[1]); return {spoken(s): P[c['id']] for s, c in zip(sb['shots'], who) if c}


def feelings(sb):
    """cartoon: sentence -> what its speaker feels while saying it."""
    out = {}
    for s in sb['shots'] if sb.get('toon') else []:
        sc = s.get('scene') or {}; w = next((w for w in sc.get('who') or [] if w.get('id') == sc.get('speaker')), None)
        if w and w.get('mood'):
            out[spoken(s)] = w['mood']
    return out


def _own_voice(project, storyboard):
    """the user's own recordings, one file per line."""
    adir = project / 'audio'; result = {'_voice': 'own'}
    for s in storyboard['shots']:
        src = project / 'custom_voice' / f'{s["id"]}.wav'; key = sha(spoken(s), 'own', src.stat().st_mtime)[:20]; wav = adir / f'{key}.wav'
        if not wav.exists():
            run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ar', '24000', '-ac', '1', wav])
        dur = media_duration(wav); result[s['id']] = {'key': key, 'wav': wav.name, 'dur': round(dur, 3), 'words': _proportional(s['line'], dur)}
    write_json(project / 'words.json', result); return result


SAMPLE = {'en': 'At two in the morning, your brain makes one very strange decision.', 'hi': 'रात के दो बजे, आपका दिमाग एक बहुत अजीब फैसला लेता है।', 'gu': 'રાત્રે બે વાગ્યે, તમારું મગજ એક બહુ અજીબ નિર્ણય લે છે.'}
DRAMA = {'en': 'Nobody came back from that lake. But that night... one light was still burning.', 'hi': 'उस झील से कोई लौटकर नहीं आया। लेकिन उस रात... एक दिया अब भी जल रहा था।', 'gu': 'એ તળાવમાંથી કોઈ પાછું ન આવ્યું. પણ એ રાતે... એક દીવો હજી સળગતો હતો.'}; DRAMA['hinglish'] = DRAMA['hi']          # a line that shows what a storyteller can do
SAMPLE['hinglish'] = 'रात के दो बजे, आपका brain एक बहुत अजीब decision लेता है।'


def sample(voice, lang, fmt='body'):
    """a short preview clip, made once and kept."""
    from . import config
    if voice not in VOICES.get(lang, {}):
        raise ValueError('unknown voice')
    home = voice.startswith('home:'); name = choose(voice).split(':', 1)[1]; deep = home and name not in home_voice.PEOPLE and vox.usable(); name = voice_gemini.AUTO.get(fmt, 'Charon') if name == 'auto' else name
    d = paths.DATA / 'voice_samples'; d.mkdir(parents=True, exist_ok=True); f = d / (re.sub(r'[^\w-]', '_', f'{lang}-{"drama" if deep else "home" if home else "gemini"}-{name}') + '.mp3')
    if not f.exists():
        raw = f.with_suffix('.tmp.wav')
        if deep:                                                                 # the listen button never keeps anybody waiting: when a video is using the voice, the take in which this person was made is played
            vox.WAIT['s'] = 0
            try:
                vox.speak(DRAMA[lang], raw, name); run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-b:a', '96k', f]); return f
            except RuntimeError:
                src = next(vox.REFS.glob(vox.who(name) + '.*')); own = d / f'first-{src.name}'; own.write_bytes(src.read_bytes()); return own
            finally:
                vox.WAIT['s'] = 240; raw.unlink(missing_ok=True)
        if home and not deep:
            from . import speed
            speed.once()
        try:
            home_voice.speak(SAMPLE[lang], raw, name) if home else voice_gemini.speak(SAMPLE[lang], raw, name, voice_gemini.style_note(fmt, lang), config.load()['GEMINI_API_KEY'], timeout=60); run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-b:a', '96k', f])
        finally:
            raw.unlink(missing_ok=True)
    return f


def about(project):
    """what the result page says about the sound: whose voice it is, and whether every scene was checked against it."""
    w = read_json(project / 'words.json', {}); v = str(w.get('_voice') or '')
    name = 'Gemini AI voice' + (f' ({w["_name"]})' if w.get('_name') else '') if v.startswith('gemini') else 'your own voice' if v == 'own' else 'an older plain voice' if v else ''
    name = f'the voice of this PC ({home_voice.who(w.get("_name"))})' if w.get('_model') == voice_gemini.HOME else name
    if w.get('_model') == voice_gemini.DRAMA:
        k = vox.who(w.get('_name')); name = 'the voice of this PC (' + (vox.PEOPLE.get(k) or (vox.ROLES.get(k, k),))[0] + ')'
    name = f'Google Chirp 3 HD ({w.get("_chirp") or ""})' if w.get('_model') == voice_gemini.CHIRP else name
    sync = '' if not w else 'ok' if '_take' not in w else 'old' if w.get('_sync') != SYNC else 'twice' if doubled(w) else 'ok' if w.get('_how') == 'heard' else 'estimated'
    if w.get('_cast'):
        name = f'every character has an own voice, {w.get("_name") or "a storyteller"} tells the story'
    return {'one': one_for_all(project, w), 'voice': name, 'sync': sync, 'heard': round(100 * (w.get('_heard') or 0)), 'better': better(project, v)}


def one_for_all(project, w):
    """an older cartoon in which one narrator plays everybody: the page offers actors, as long as it is not published."""
    t = read_json(project / 'storyboard.json', {}).get('toon') or {}
    return bool(t and w.get('_take') and not w.get('_cast') and t.get('told') != 'narrator') and not any(x.get('state') == 'live' for x in read_json(project / 'posted.json', {}).values())


def better(project, used):
    """an older video that a plain voice still reads: the page offers the Google voice for it as soon as there is one."""
    from . import config
    key = config.load().get('GEMINI_API_KEY')
    if key and read_json(project / 'words.json', {}).get('_model') in (voice_gemini.SPARE, *voice_gemini.AT_HOME) and used.startswith(('gemini', 'home')):
        return not any(x.get('state') == 'live' for x in read_json(project / 'posted.json', {}).values())                                                        # offered also while the good ones are used up: the video then waits for them
    return bool(key) and (used.startswith(('edge:', 'kokoro:', 'eleven:', 'local:')) or plain(read_json(project / 'words.json', {}))) and any(not voice_gemini.used_up(m, key) for m in voice_gemini.readers())


def timeline(storyboard: dict, words: dict, fps: int = 30) -> dict:
    """Frame-exact shot timeline. Each shot lasts its line (+ gap), min 1.3s; the last one holds for the payoff."""
    shots = []; frame = 0; n = len(storyboard['shots'])
    for i, s in enumerate(storyboard['shots']):
        w = words[s['id']]
        lead = 0.12 if i == 0 else 0.0
        dur = max(1.3, lead + w['dur'] + w.get('gap', GAP)) + ((0.1 if storyboard.get('loop') else 0.9) if i == n - 1 else 0)           # a loop: the last word runs into the first picture
        if (s.get('scene') or {}).get('type') == 'outro':                       # the last card stays: the button is seen, and a film has room for YouTube's end screen
            from . import ends; dur = max(dur, ends.HOLD[bool(storyboard.get('wide'))])
        if i + 1 < n and (storyboard['shots'][i + 1].get('scene') or {}).get('type') == 'outro':      # the last sentence of the story may sink in before the channel speaks
            dur += 0.6
        if quiz.is_quiz(s):                                                     # three seconds to think, then the answer
            dur = lead + w['dur'] + quiz.hold(s)
        frames = max(1, round(dur * fps))
        shots.append({'id': s['id'], 'start': round(frame / fps, 3), 'dur': round(frames / fps, 3), 'frames': frames, 'lead': lead, 'wav': w['wav'],
                      'words': [[t, round(a + lead, 3), round(b + lead, 3)] for t, a, b in w['words']]})
        frame += frames
    return {'fps': fps, 'duration': round(frame / fps, 3), 'shots': shots}
