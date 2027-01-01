"""Gemini TTS on the free tier: studio-quality narration in English, Hindi, Hinglish and Gujarati. One request reads the
whole script, directed by a style note per format. Every model has its own small free daily quota, so they are tried in turn.
The "live" models have the same voices too, but they are made for conversations: flat, and they skip or repeat words. They never read a video."""
import base64, json, re, time, urllib.error, urllib.request, wave
from pathlib import Path
from . import formats, limits, chirp, home_voice, paths, vox, live
from .util import log, read_json, sha, write_json

MODELS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts']
SPARE = 'gemini-2.5-flash-preview-tts'                            # flat next to the others: it read some older films and reads no new one
HOME = home_voice.MODEL                                                 # the narrator on this PC: no key, no limit. Reads when the user chose it, or prefers it to waiting
DRAMA = vox.NAME                                                        # the dramatic narrators on this PC's graphics card (vox.py); where there is none, HOME reads
AT_HOME = (DRAMA, HOME)
CHIRP = chirp.MODEL                                                     # Google Cloud's narrator (chirp.py), when the user has switched it on
_spare = None
VOICES = {'Charon': 'Charon - deep man, clear', 'Algenib': 'Algenib - gravelly man, dramatic', 'Algieba': 'Algieba - smooth man', 'Fenrir': 'Fenrir - excited man', 'Orus': 'Orus - firm man', 'Puck': 'Puck - upbeat young man',
          'Sulafat': 'Sulafat - warm woman', 'Kore': 'Kore - firm woman', 'Aoede': 'Aoede - light woman', 'Leda': 'Leda - young woman'}
AUTO = {'body': 'Charon', 'history': 'Algenib', 'map': 'Orus', 'case': 'Algenib', 'money': 'Algieba', 'scale': 'Charon', 'versus': 'Fenrir', 'quiz': 'Puck', 'decide': 'Algenib', 'how': 'Orus', 'imagine': 'Fenrir', 'life': 'Algenib', 'nature': 'Charon', 'cartoon': 'Algieba', 'machine': 'Charon', 'tale': 'Algenib', 'whatif': 'Fenrir', 'engineering': 'Orus', 'roblox': 'Puck', 'stickman': 'Puck'}
STYLE = {
    'body': 'A gripping science storyteller. Intimate and close to the microphone, curious suspense in the first line, a small shock in the voice on every reveal, calm authority on the facts.',
    'history': 'A cinematic history storyteller. Low, warm and grave, quiet tension, weight on names and dates, a short silence before the twist, quiet emotion at the end.',
    'map': 'A sharp geopolitics explainer. Confident and curious, crisp on places and numbers, leaning in on the surprising part.',
    'case': 'A tense true-crime narrator. Low, controlled, almost whispering before a reveal, never theatrical.',
    'money': 'A smart friend who understands money. Conversational, direct, a little provocative, warm at the end.',
    'scale': 'A storyteller full of awe. Starts small and calm, grows in wonder as things get bigger.',
    'versus': 'A sports commentator who knows his facts: playful, building up every round, a beat of silence before the winner.',
    'quiz': 'A cheerful quiz host who dares the listener. Clear on every option with a tiny pause between them, teasing before the answer, delighted on the reason.',
    'decide': 'A thriller narrator who puts the listener inside the moment: close, low, breath held, the seconds running; calm and clear on the two ways, a heavy silence after the question, then the truth without any drama.',
    'machine': 'A storyteller who knows the secret inside the machine: low, gripping, quick through the easy parts, slow and precise on the one clever trick, real tension when it breaks.',
    'tale': 'A gripping storyteller with a dry smile who tells something nobody will believe: a dramatic first line, dead serious about the absurd, tension that grows, a small silence before the turn.',
    'how': 'The best teacher you ever had: curious, clear, delighted when it clicks, a tiny pause before the surprising step.',
    'imagine': 'A storyteller imagining the impossible out loud: calm at first, more and more breathless as the consequences grow.',
    'life': 'A warm biographer who admires this person. Close and human, quiet on the hard moments, proud but never loud at the end.',
    'nature': 'A wildlife documentary narrator: hushed and close, full of respect, tense in the hunt, amazed at the trick.',
    'cartoon': 'A beloved storyteller who plays every character of the cartoon with a little change in the voice: cheeky, warm, wide-eyed, perfect comic timing, a tiny silence before the punchline.',
    'whatif': 'A thrilled storyteller imagining the impossible, energy rising until the last line.',
    'engineering': 'A fascinated engineer explaining a marvel to a friend, clear and energetic.',
    'roblox': 'A playful storyteller with cheeky energy and quick comic timing.', 'stickman': 'A dry, funny storyteller with perfect comic timing.',
}
STYLE.update({
    'any': 'A born storyteller who has just found out something astonishing and cannot keep it to themself: close, warm, low, quick where it is easy, slow on the turn.',
    'city': 'A local who walks ahead and knows every stone: warm, unhurried, a little mysterious at every corner, proud at the end.',
    'rank': 'A showman who counts down: crisp on every number, a breath before each rank, the longest silence before number one.',
    'myth': 'A clever friend who enjoys catching everybody out: teasing at first, then exact, then generous.',
    'day': 'Close and breathless, as if whispering to somebody who lives through it this minute; calm at dawn, tense in the afternoon, quiet at night.'})
formats.kin(STYLE); formats.kin(AUTO); AUTO.update(any='Algenib', rank='Fenrir', rise='Algieba')
LANG = {'en': 'Natural conversational American English.', 'hi': 'Natural spoken Hindi of a top Indian YouTuber, clean Indian pronunciation.',
        'hinglish': 'Natural urban Hinglish of a top Indian YouTuber; English words in an Indian accent.', 'gu': 'Natural spoken Gujarati of a native from Ahmedabad, pure Gujarati pronunciation.'}


TONE = {       # how this one video is told; looks.py gives every film another one
    'close': 'Told like a secret late at night, leaning in.', 'fresh': 'Told like somebody who found this out an hour ago and cannot wait to share it.', 'dry': 'Calm, a little dry humour; the facts do the shocking.',
    'campfire': 'Told like a campfire story: eyes wide, close to the listener.', 'reporter': 'Told like a reporter standing on the spot, clear and precise.', 'wonder': 'Told with honest wonder, a smile in the voice, soft on the last words.'}


class DailyLimit(RuntimeError):
    pass


KEYGONE = 'Google does not accept the Gemini key any more: make a new one and paste it in Settings'


class WrongKey(RuntimeError):
    pass


class Later(RuntimeError):
    """the video waits for Google's voice and goes on by itself. until: when it is back (a time), or 0: try again in a few minutes."""
    def __init__(self, msg, until=0):
        super().__init__(msg); self.until = until


LIMIT = paths.DATA / 'voice_limit.json'


def allow_spare(on):
    """for the one film that is being read now: may the voice of this PC read it when Google's are used up? True or False as its user decided, None = as the settings say, 'only' = it is the chosen narrator,
    'plain' = one of its simple voices is, 'play' = a cartoon in which every character has a voice, which only the dramatic ones of this PC can do."""
    global _spare; _spare = on


def readers():
    """the voices that may read a film, best first."""
    from . import auto
    here = [m for m, ok in ((DRAMA, vox.usable()), (HOME, home_voice.ready())) if ok]
    if _spare in ('only', 'plain'):
        return [HOME] if _spare == 'plain' else here or [HOME]
    if _spare == 'play':                                                 # a cartoon with actors: Google's voices, whoever is missing is played by this PC
        return [*(m for m in MODELS if m != SPARE), *here]
    spare = here if (auto.settings()['narrator'] != 'google' if _spare is None else _spare) else []; best = [m for m in MODELS if m != SPARE]
    if not chirp.on():
        return best + spare
    return {'only': [CHIRP], 'first': [CHIRP, *best]}.get(chirp.settings()['when'], [*best, CHIRP]) + spare


def resets():
    """when the first free voice comes back (Google's day starts at midnight in California), 0 when one is there."""
    k = read_json(LIMIT, {}); t = min((0 if chirp.ready() else chirp.back()) if m == CHIRP else 0 if m in AT_HOME else float(k.get(m) or 0) for m in readers()); return t if t > time.time() else 0


def style_note(fmt, lang, tone=''):
    return f'{STYLE.get(fmt, STYLE["body"])} {TONE.get(tone, "")} {LANG.get(lang, LANG["en"])} Talking to one friend, never an announcer or an advert. One steady, natural speaking speed from the first word to the last: never rushing, never dragging; feeling comes from the melody, not from the speed. The same pitch, energy and distance to the microphone to the very end, as if all of it was recorded in one sitting. No long gaps between sentences.'


def _at_home(model, text, voice):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'a.wav'; (vox if model == DRAMA else home_voice).speak(text, f, voice); return f.read_bytes()


def _request(model, text, voice, style, key, timeout):
    if model == CHIRP:
        return chirp.synth(text, voice)
    if model in AT_HOME:
        return _at_home(model, text, voice)
    new = not re.match(r'gemini-(2|3\.[01])', model)                   # 3.8 models take the style note separately and return WAV
    if new:
        part, vc = {'text': text, 'speech_metadata': {'style': style}}, {'voice': voice}
    else:
        part, vc = {'text': f'{style}\nRead exactly this, nothing else:\n{text}'}, {'prebuiltVoiceConfig': {'voiceName': voice}}
    body = {'contents': [{'role': 'user', 'parts': [part]}], 'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': vc}}}
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', json.dumps(body).encode(), {'x-goog-api-key': key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    limits.used(model)
    blob = next(p['inlineData'] for p in data['candidates'][0]['content']['parts'] if 'inlineData' in p)
    return base64.b64decode(blob['data'])


def until_midnight():
    """seconds until Google's day begins again: midnight in California."""
    import datetime, zoneinfo
    try:
        now = datetime.datetime.now(zoneinfo.ZoneInfo('America/Los_Angeles')); return ((now + datetime.timedelta(days=1)).replace(hour=0, minute=2, second=0) - now).total_seconds()
    except Exception:                                                   # no time zone table on this PC
        return 6 * 3600


def note(model, key, seconds):
    """this model is used up for so long."""
    k = read_json(LIMIT, {}); write_json(LIMIT, {**(k if k.get('k') == sha(key)[:8] else {}), model: time.time() + seconds + 90, 'k': sha(key)[:8]})


def used_up(model, key):
    if model == CHIRP:
        return not chirp.ready()
    if model in AT_HOME:
        return not (vox.usable() if model == DRAMA else home_voice.ready())
    k = read_json(LIMIT, {}); return k.get('k') == sha(key)[:8] and float(k.get(model) or 0) > time.time()


def speak(text, wav, voice, style, key, timeout=None, models=None, patient=False):
    """writes wav (24 kHz mono) and returns the model used."""
    models = [m for m in models or readers() if not used_up(m, key)]                          # Google said when: no need to ask every model again
    if not models:
        raise DailyLimit("today's free Gemini voice limit is used up; it resets every day")
    errors = []; timeout = timeout or 45 + .45 * len(text.split()); waits = 3 if patient else 1          # a longer text takes longer to record
    for model in models:
        for attempt in range(waits + 1):
            try:
                with live.doing('This PC' if model in AT_HOME else 'Google', model, 'voice'):
                    raw = _request(model, text, voice, style, key, timeout)
                if raw[:4] == b'RIFF':
                    Path(wav).write_bytes(raw)
                else:
                    with wave.open(str(wav), 'wb') as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(raw)
                return model
            except chirp.Trouble as e:
                errors.append(f'{model} 429'); log(f'Chirp: {e}', 'voice', 'warn'); break
            except urllib.error.HTTPError as e:
                msg = e.read().decode('utf-8', 'replace'); errors.append(f'{model} {e.code}'); limits.refused(model, e.code, msg)
                wait = re.search(r'"retryDelay":\s*"(\d+)', msg)
                if e.code == 429 and 'PerDay' not in msg and attempt < waits and wait and int(wait[1]) <= 65:
                    log(f'free voice is busy, waiting {wait[1]}s', 'voice'); time.sleep(int(wait[1]) + 1); continue
                if e.code == 429 and 'PerDay' in msg:
                    note(model, key, int(wait[1]) if wait else 3600)
                if e.code >= 500 and attempt == 0:
                    time.sleep(3); continue
                if e.code in (400, 401, 403) and 'API key' in msg:
                    raise WrongKey(KEYGONE)
                break
            except RuntimeError as e:
                errors.append(f'{model} {str(e)[:120]}'); log(f'{"the dramatic voice of this PC" if model == DRAMA else model}: {str(e)[:160]}', 'voice', 'warn'); break
            except (urllib.error.URLError, TimeoutError, KeyError, StopIteration, IndexError) as e:
                errors.append(f'{model} {type(e).__name__}')
                if attempt >= waits or 'timed out' in str(e).lower() or isinstance(e, TimeoutError):
                    log(f'{model} did not answer, trying the next voice model', 'voice'); break
    if errors and all(' 429' in e for e in errors):
        raise DailyLimit("today's free Gemini voice limit is used up; it resets every day")
    raise RuntimeError('Gemini voice failed: ' + ', '.join(errors))


PART = 230                      # words in one request; about 80 seconds


def split(texts, limit=PART):
    """lines -> text parts of similar size, cut only where a sentence ends. A long take is slow and loses its energy towards the end."""
    n = sum(len(t.split()) for t in texts); parts = -(-n // limit); out, cur, have = [], [], 0
    for i, t in enumerate(texts):
        cur.append(t); have += len(t.split())
        if len(out) < parts - 1 and have >= n * (len(out) + 1) / parts * .97 and re.search(r'[.!?।…]["\'”’)]*$', t.strip()) and i < len(texts) - 1:
            out.append(' '.join(cur)); cur = []
    return out + [' '.join(cur)]


def colour(x, rate):
    """what a voice sounds like in numbers: its middle pitch (Hz) and how loud the bands from bass to treble are against each other (dB). None: too little speech."""
    import numpy as np
    n, h = int(.04 * rate), int(.02 * rate); x = np.asarray(x, np.float64)
    if len(x) < n * 20:
        return None
    F = np.lib.stride_tricks.sliding_window_view(x, n)[::h]; F = F[np.sqrt((F ** 2).mean(1)) > 600]
    if len(F) < 40:
        return None
    F = F[::max(1, len(F) // 1500)]; X = np.abs(np.fft.rfft((F - F.mean(1, keepdims=True)) * np.hanning(n), 4 * n)) ** 2; ac = np.fft.irfft(X); lo, hi = int(rate / 300), int(rate / 65)
    r = ac[:, lo:hi] / np.maximum(ac[:, :1], 1e-9); ok = r.max(1) > .45
    if ok.sum() < 20:
        return None
    fr = np.fft.rfftfreq(4 * n, 1 / rate); P = X.sum(0); e = (100, 300, 600, 1000, 1700, 2700, 4000, 6000, 9000)
    b = np.array([10 * np.log10(P[(fr >= a) & (fr < z)].sum() + 1) for a, z in zip(e, e[1:])]); return float(np.median(rate / (r.argmax(1)[ok] + lo))), b - b.mean()


def apart(a, b):
    """how different two takes sound; above 1 a listener notices that the narrator changed. Long takes of one model measured 0.2 to 0.8, those of two models 1.05 to 1.8."""
    import math
    import numpy as np
    return 0.0 if a is None or b is None else max(abs(12 * math.log2(a[0] / b[0])) / 2.1, float(np.sqrt(((a[1] - b[1]) ** 2).mean())) / 2.35)


def _sound(f):
    import numpy as np
    with wave.open(str(f), 'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16), w.getframerate()


def odd(files):
    """the part that sounds least like the others, if a listener would notice -> (its number, the part to compare with, how far apart) or None."""
    C = [colour(*_sound(f)) for f in files]; n = len(C); D = [[apart(a, b) for b in C] for a in C]; mid = min(range(n), key=lambda i: (round(sum(D[i]), 1), i))
    far = max(range(n), key=lambda i: D[mid][i]); return (far, mid, D[mid][far]) if D[mid][far] > 1 else None


def record(texts, wav, voice, style, key, models=None):
    """the whole script in one voice: short scripts in one take, long ones in parts, three at a time. ALL parts are read by the same model, because
    the same narrator sounds different in another one. A part that is recorded is kept until the film has its voice: after a pause of the net, or on the
    next day when the free limit is back, only the missing ones are read."""
    if vox.roles and set(models or readers()) & {DRAMA, *MODELS}:                          # a cartoon: never one narrator for everybody
        from . import actors
        L = [m for m in models or readers() if m == DRAMA or not used_up(m, key)]
        if L and L[0] == DRAMA:
            return vox.play(texts, wav, voice)
        return actors.play(texts, wav, voice, style, key, L, vox.lang)
    n = sum(len(t.split()) for t in texts); parts = split(texts, 300 if n > 700 else PART)
    if len(parts) == 1:
        return speak(parts[0], wav, voice, style, key, models=models)
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    wav = Path(wav); errors = []; name = lambda m, i: wav.parent / f'part_{sha(m, chirp.who(voice) if m == CHIRP else home_voice.who(voice) if m == HOME else f'{vox.who(voice)}{vox.take}' if m == DRAMA else voice, style, parts[i])[:16]}.wav'; todo = lambda m: [i for i in range(len(parts)) if not name(m, i).exists()]
    order = sorted(models or readers(), key=lambda m: len(todo(m)))                       # a model that has already read some of it goes first
    for model in order:
        for again in range(3):
            if todo(model) and (used_up(model, key) or model == CHIRP and not chirp.ready(sum(len(parts[i]) for i in todo(model)))):          # Chirp only begins a film that its month still has room for
                errors.append(DailyLimit("today's free Gemini voice limit is used up; it resets every day")); break

            def one(i):
                tmp = name(model, i).with_suffix('.new.wav')
                try:
                    speak(parts[i], tmp, voice, style, key, models=[model], patient=len(parts) > 3); tmp.replace(name(model, i)); log(f'voice: part {len(parts) - len(todo(model))} of {len(parts)} is recorded', 'voice')
                except WrongKey:
                    raise
                except RuntimeError as e:
                    errors.append(e)
                finally:
                    tmp.unlink(missing_ok=True)
            with ThreadPoolExecutor(3) as ex:
                list(ex.map(one, todo(model)))
            if not todo(model) or errors and isinstance(errors[-1], DailyLimit):
                break
            log(f'{len(todo(model))} of {len(parts)} parts are missing; the same voice model is asked again', 'voice')
        if not todo(model):
            break
    else:
        if all(isinstance(e, DailyLimit) for e in errors):
            raise DailyLimit("today's free Gemini voice limit is used up; it resets every day")
        raise next((e for e in errors if not isinstance(e, DailyLimit)), errors[-1])
    files = [name(model, i) for i in range(len(parts))]; bad = odd(files)
    if bad and model not in (CHIRP, *AT_HOME):                                                             # one part came out lower, brighter or flatter than the others: a second try, the closer one stays
        i, mid, far = bad; new = files[i].with_suffix('.new.wav')
        try:
            log(f'part {i + 1} sounds different from the rest; it is recorded again', 'voice'); speak(parts[i], new, voice, style, key, models=[model])
            if apart(colour(*_sound(new)), colour(*_sound(files[mid]))) < far:
                new.replace(files[i])
        except WrongKey:
            raise
        except RuntimeError:
            log('no second try possible now; the first recording stays', 'voice')
        finally:
            new.unlink(missing_ok=True)
    sound = []
    for f in files:
        x, rate = _sound(f); loud = np.flatnonzero(np.abs(x.astype(np.int32)) > 400); pad = int(.06 * rate); x = x[max(0, loud[0] - pad):loud[-1] + 2 * pad]
        level = np.sqrt(np.mean(x[np.abs(x.astype(np.int32)) > 400].astype(np.float64) ** 2)); first = level if not sound else first              # every part as loud as the first
        sound += [np.clip(x * min(2.0, max(.5, first / level)), -32000, 32000).astype(np.int16), np.zeros(int(.26 * rate), np.int16)]
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(np.concatenate(sound[:-1]).tobytes())
    return model
