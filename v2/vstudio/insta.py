"""The Instagram version of a Short. Instagram has followers, no subscribers, and shows reels with a visible watermark to fewer people
(creators.instagram.com/blog/recommendations-and-originality). So a reel gets its own file, instagram.mp4: the same scenes, voice and music, but the
buttons and the last sentence say "follow" and there is no logo in the corner. The YouTube file is never touched. Only the last card is drawn and recorded
again; without a free voice the card stays silent, so a reel never says "subscribe"."""
import copy, random, re, shutil, wave
from . import cta, ends, paths, render, styles, voice
from .util import log, read_json, run, sha

FILE = 'instagram.mp4'
KEEP = paths.DATA / 'follow_voice'                       # last sentences that were recorded once: the same narrator need not say them again
WORD = [(r'\b[Ss]ubscribe to\b', 'follow'), (r'\b[Ss]ubscribe\b', 'follow'), (r'सब्सक्राइब', 'फ़ॉलो'), (r'સબ્સ્ક્રાઇબ', 'ફોલો'), (r'\bon the channel\b', 'on this page'), (r'\b[Cc]hannel par\b', 'page par'), ('चैनल', 'पेज'), ('ચેનલ', 'પેજ')]
FILM = {'en': ('The whole film is on YouTube. Follow {n}.',), 'hinglish': ('Poori film YouTube par hai. {n} ko follow karein.', 'पूरी फ़िल्म यूट्यूब पर है। {n} को फ़ॉलो करें।'),
        'hi': ('पूरी फ़िल्म यूट्यूब पर है। {n} को फ़ॉलो करें।',), 'gu': ('આખી ફિલ્મ યુટ્યુબ પર છે. {n} ને ફોલો કરો.',)}
SHOWN = {'en': 'Full film on YouTube', 'hinglish': 'Poori film YouTube par', 'hi': 'पूरी फ़िल्म YouTube पर', 'gu': 'આખી ફિલ્મ YouTube પર'}


def follow(t):
    """the sentence of the last card for Instagram."""
    for a, b in WORD:
        t = re.sub(a, b, t)
    return re.sub(r'(^|[.!?।]\s+)follow\b', lambda m: m[1] + 'Follow', t)


def on():
    from . import auto
    return bool(auto.settings()['ig_follow'])


def needs(p):
    """does this video ask for subscribers? (Videos from before the channel had its card and buttons are posted as they are.)"""
    sb = read_json(p / 'storyboard.json', {}) or {}
    return on() and not paths.is_wide(p) and sb.get('engine') == 'scenes' and (any((s.get('scene') or {}).get('type') == 'outro' for s in sb['shots']) or bool((sb.get('art') or {}).get('cta') or sb.get('loop')))


def ready(p):
    f, v = p / FILE, paths.final(p); return f if f.exists() and v.exists() and f.stat().st_mtime >= v.stat().st_mtime else None


def board(p, sb):
    """(the storyboard for Instagram, number of its last card or None)"""
    from . import publish
    sb = copy.deepcopy(sb); sb['platform'] = 'instagram'; at = next((i for i, s in enumerate(sb['shots']) if (s.get('scene') or {}).get('type') == 'outro'), None)
    if at is None:
        if (sb.get('loop') or {}).get('ask'):                                                # the words beside the button at the end
            lang = sb.get('language') if sb.get('language') in SHOWN else 'en'; sb['loop']['ask'] = SHOWN[lang] if (read_json(p / 'request.json', {}) or {}).get('from') else follow(sb['loop']['ask'])
        return sb, None
    s = sb['shots'][at]; c = s['scene']; c['follow'] = True; lang = sb.get('language') if sb.get('language') in ends.SHORT else 'en'; name = cta.channel()[0]; rng = random.Random(p.name); pair = None
    if (read_json(p / 'request.json', {}) or {}).get('from'):                                # cut from a long film, which Instagram does not have
        pair = FILM[lang]; c['title'] = SHOWN[lang]
    elif c.get('over'):                                                                     # it shows another video: only when that one is on Instagram too
        also = sb.get('also') or {}; H = publish.history(); q = next((e.get('project') for e in H if e.get('id') == also.get('id')), None)
        if q and any(e.get('project') == q and e['platform'] == 'instagram' and not e.get('gone') for e in H):
            c['over'] = follow(c['over'])
        else:
            c.pop('over'); fmt = sb.get('format') if sb.get('format') in cta.WORDS['en'] else 'history'; c['title'] = rng.choice(cta.WORDS[lang][fmt]); pair = tuple(follow(x) for x in rng.choice(ends.SHORT[lang]))
    if pair:
        said = ends.SPOKEN.get(name.lower(), {}).get({'hinglish': 'hi'}.get(lang, lang), name); s['line'] = pair[0].format(n=name); s.pop('speech', None)
        if (say := pair[-1].format(n=said)) != s['line']:
            s['speech'] = say
    else:
        for k in ('line', 'speech'):
            if s.get(k):
                s[k] = follow(s[k])
    return sb, at


def _level(new, like, out):
    """writes the new sentence as loud as the one it replaces -> its seconds."""
    import numpy as np
    with wave.open(str(new)) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64)
    if like.is_file():
        with wave.open(str(like)) as w:
            y = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64)
        loud = lambda v: np.sqrt(np.mean(v[np.abs(v) > 400] ** 2)) if (np.abs(v) > 400).any() else 0
        if loud(x) and loud(y):
            x = np.clip(x * min(2.0, max(.5, loud(y) / loud(x))), -32000, 32000)
    with wave.open(str(out), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.astype(np.int16).tobytes())
    return len(x) / sr


def _say(p, sb, at, words):
    """the last sentence in the voice of this film: kept from an earlier video, or recorded now, or None (nobody can read it now)."""
    s = sb['shots'][at]; text = voice.spoken(s); lang, fmt, art = sb.get('language', 'en'), sb.get('format') or 'body', sb.get('art') or {}; adir = p / 'audio'
    key = sha(text, words.get('_model'), words.get('_name'), words.get('_chirp'), words.get('_tone'), words.get('_speed'), fmt)[:16]; f = KEEP / f'{key}.wav'; wav = adir / f'ig_{key}.wav'
    if text == voice.spoken(read_json(p / 'storyboard.json')['shots'][at]):
        return words[s['id']]
    if not f.exists():
        if not str(words.get('_voice') or '').startswith(('gemini', 'home')) or not words.get('_model'):
            return None                                                                     # the user's own voice, or a plain old one
        texts, lines = [voice.spoken(x) for x in sb['shots']], [x['line'] for x in sb['shots']]
        try:
            part = voice._patch(p, sb['shots'], texts, lines, words['_voice'], words['_voice'].split(':', 1)[1], words, 'ig' + key, lang, fmt, art)
            if not part or part.get('_model') != words['_model']:
                return None
            KEEP.mkdir(parents=True, exist_ok=True); shutil.copy(adir / part[s['id']]['wav'], f)
        except (RuntimeError, OSError, KeyError, ValueError) as e:
            log(f'the last sentence for Instagram cannot be recorded now ({str(e)[:90]}); the card stays silent', 'instagram'); return None
        finally:
            for x in adir.glob(f'ig{key}_*.wav'):
                x.unlink(missing_ok=True)
    dur = _level(f, adir / words[s['id']]['wav'], wav)
    return {'key': key, 'wav': wav.name, 'dur': round(dur, 3), 'words': voice._proportional(s['line'], dur), 'gap': 0.0}


def make(p):
    """draws the last card, mixes the sound and puts the file together -> its path. The scenes come from the cache when they are still there."""
    from . import pipeline
    log('making the Instagram version: "Follow" instead of "Subscribe"', 'instagram'); old, words = pipeline._need(p, 'storyboard.json', 'plan'), read_json(p / 'words.json', {}); style = styles.load(old['style']); sb, at = board(p, old); mix = p / 'audio' / 'mix_ig.wav'; quiet = None
    try:
        if at is not None:
            sid = sb['shots'][at]['id']; said = _say(p, sb, at, words); quiet = sid if said is None else None; words = {**words, sid: said or {**words[sid], 'dur': 1.5, 'words': [], 'gap': 0.0}}
        tl = voice.timeline(sb, words); times = {t['id']: t for t in tl['shots']}
        spoken = [{'wav': str((p / 'audio' / t['wav']).resolve()), 'at': t['start'] + t['lead']} for t in (times[s['id']] for s in sb['shots']) if t['id'] != quiet]
        files = render.render_shots(p, render.page_data(p, sb, tl, style, read_json(p / 'geo.json'), read_json(p / 'media' / 'manifest.json', {})))
        render.mix_audio(p, sb, tl, style, spoken, mix); return render.assemble(p, files, mix, tl, sb, p / FILE)
    finally:
        for x in (mix, *(p / 'audio').glob('ig_*.wav')):
            x.unlink(missing_ok=True)


def video(p):
    """the file Instagram gets. A trouble here never stops a post: then it is the video as it is."""
    if not needs(p):
        return paths.film(p)
    try:
        return ready(p) or make(p)
    except Exception as e:
        log(f'the Instagram version could not be made ({str(e)[:160]}); the video goes out as it is', 'instagram', 'warn'); return paths.film(p)


def early(p):
    """right after a video is finished, when it will go to Instagram: then it can be watched before it is posted."""
    from . import auto, vault
    if vault.info('instagram') and auto.settings()['instagram'] and needs(p) and not ready(p):
        video(p)


def tidy(days=7):
    """a version nobody posted for a week is made again when it is wanted."""
    import time
    for f in paths.OUTPUT.glob(f'*/{FILE}'):
        if time.time() - f.stat().st_mtime > days * 86400:
            f.unlink(missing_ok=True)
