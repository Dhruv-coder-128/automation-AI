"""Gemini TTS on the free tier: studio-quality narration in English, Hindi, Hinglish and Gujarati. One request reads the
whole script, directed by a style note per format. Every model has its own small free daily quota, so they are tried in turn.
The "live" models have the same voices too, but they are made for conversations: flat, and they skip or repeat words. They never read a video."""
import base64, json, re, time, urllib.error, urllib.request, wave
from pathlib import Path
from . import paths
from .util import log, read_json, sha, write_json

MODELS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts']
VOICES = {'Charon': 'Charon - deep man, clear', 'Algenib': 'Algenib - gravelly man, dramatic', 'Algieba': 'Algieba - smooth man', 'Fenrir': 'Fenrir - excited man', 'Orus': 'Orus - firm man', 'Puck': 'Puck - upbeat young man',
          'Sulafat': 'Sulafat - warm woman', 'Kore': 'Kore - firm woman', 'Aoede': 'Aoede - light woman', 'Leda': 'Leda - young woman'}
AUTO = {'body': 'Charon', 'history': 'Algenib', 'map': 'Orus', 'case': 'Algenib', 'money': 'Algieba', 'scale': 'Charon', 'versus': 'Fenrir', 'quiz': 'Puck', 'whatif': 'Fenrir', 'engineering': 'Orus', 'roblox': 'Puck', 'stickman': 'Puck'}
STYLE = {
    'body': 'A gripping science storyteller. Intimate and close to the microphone, curious suspense in the first line, a small shock in the voice on every reveal, calm authority on the facts.',
    'history': 'A cinematic history storyteller. Low, warm and grave, quiet tension, weight on names and dates, a short silence before the twist, quiet emotion at the end.',
    'map': 'A sharp geopolitics explainer. Confident and curious, crisp on places and numbers, leaning in on the surprising part.',
    'case': 'A tense true-crime narrator. Low, controlled, almost whispering before a reveal, never theatrical.',
    'money': 'A smart friend who understands money. Conversational, direct, a little provocative, warm at the end.',
    'scale': 'A storyteller full of awe. Starts small and calm, grows in wonder as things get bigger.',
    'versus': 'A sports commentator who knows his facts: playful, building up every round, a beat of silence before the winner.',
    'quiz': 'A cheerful quiz host who dares the listener. Clear on every option with a tiny pause between them, teasing before the answer, delighted on the reason.',
    'whatif': 'A thrilled storyteller imagining the impossible, energy rising until the last line.',
    'engineering': 'A fascinated engineer explaining a marvel to a friend, clear and energetic.',
    'roblox': 'A playful storyteller with cheeky energy and quick comic timing.', 'stickman': 'A dry, funny storyteller with perfect comic timing.',
}
LANG = {'en': 'Natural conversational American English.', 'hi': 'Natural spoken Hindi of a top Indian YouTuber, clean Indian pronunciation.',
        'hinglish': 'Natural urban Hinglish of a top Indian YouTuber; English words in an Indian accent.', 'gu': 'Natural spoken Gujarati of a native from Ahmedabad, pure Gujarati pronunciation.'}


TONE = {       # how this one video is told; looks.py gives every film another one
    'close': 'Told like a secret late at night, leaning in.', 'fresh': 'Told like somebody who found this out an hour ago and cannot wait to share it.', 'dry': 'Calm, a little dry humour; the facts do the shocking.',
    'campfire': 'Told like a campfire story: eyes wide, close to the listener.', 'reporter': 'Told like a reporter standing on the spot, clear and precise.', 'wonder': 'Told with honest wonder, a smile in the voice, soft on the last words.'}


class DailyLimit(RuntimeError):
    pass


class WrongKey(RuntimeError):
    pass


class Later(RuntimeError):
    """the video waits for Google's voice and goes on by itself. until: when it is back (a time), or 0: try again in a few minutes."""
    def __init__(self, msg, until=0):
        super().__init__(msg); self.until = until


LIMIT = paths.DATA / 'voice_limit.json'


def resets():
    """when the first free voice comes back (Google's day starts at midnight in California), 0 when one is there."""
    t = min(float(read_json(LIMIT, {}).get(m) or 0) for m in MODELS); return t if t > time.time() else 0


def style_note(fmt, lang, tone=''):
    return f'{STYLE.get(fmt, STYLE["body"])} {TONE.get(tone, "")} {LANG.get(lang, LANG["en"])} Talking to one friend, never an announcer or an advert. One steady, natural speaking speed from the first word to the last: never rushing, never dragging; feeling comes from the melody, not from the speed. No long gaps between sentences.'


def _request(model, text, voice, style, key, timeout):
    new = not re.match(r'gemini-(2|3\.[01])', model)                   # 3.8 models take the style note separately and return WAV
    if new:
        part, vc = {'text': text, 'speech_metadata': {'style': style}}, {'voice': voice}
    else:
        part, vc = {'text': f'{style}\nRead exactly this, nothing else:\n{text}'}, {'prebuiltVoiceConfig': {'voiceName': voice}}
    body = {'contents': [{'role': 'user', 'parts': [part]}], 'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': vc}}}
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', json.dumps(body).encode(), {'x-goog-api-key': key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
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
    k = read_json(LIMIT, {}); return k.get('k') == sha(key)[:8] and float(k.get(model) or 0) > time.time()


def speak(text, wav, voice, style, key, timeout=None, models=None, patient=False):
    """writes wav (24 kHz mono) and returns the model used."""
    models = [m for m in models or MODELS if not used_up(m, key)]                          # Google said when: no need to ask every model again
    if not models:
        raise DailyLimit("today's free Gemini voice limit is used up; it resets every day")
    errors = []; timeout = timeout or 45 + .45 * len(text.split()); waits = 3 if patient else 1          # a longer text takes longer to record
    for model in models:
        for attempt in range(waits + 1):
            try:
                raw = _request(model, text, voice, style, key, timeout)
                if raw[:4] == b'RIFF':
                    Path(wav).write_bytes(raw)
                else:
                    with wave.open(str(wav), 'wb') as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(raw)
                return model
            except urllib.error.HTTPError as e:
                msg = e.read().decode('utf-8', 'replace'); errors.append(f'{model} {e.code}')
                wait = re.search(r'"retryDelay":\s*"(\d+)', msg)
                if e.code == 429 and 'PerDay' not in msg and attempt < waits and wait and int(wait[1]) <= 65:
                    log(f'free voice is busy, waiting {wait[1]}s', 'voice'); time.sleep(int(wait[1]) + 1); continue
                if e.code == 429 and 'PerDay' in msg:
                    note(model, key, int(wait[1]) if wait else 3600)
                if e.code >= 500 and attempt == 0:
                    time.sleep(3); continue
                if e.code in (400, 401, 403) and 'API key' in msg:
                    raise WrongKey('the Gemini key was refused; check it in Settings')
                break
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


def record(texts, wav, voice, style, key, models=None):
    """the whole script in one voice: short scripts in one take, long ones in parts, three at a time. A part that is recorded stays recorded:
    when the model reaches its daily limit in the middle, the next model reads only what is left, with the same voice."""
    n = sum(len(t.split()) for t in texts); parts = split(texts, 300 if n > 700 else PART)
    if len(parts) == 1:
        return speak(parts[0], wav, voice, style, key, models=models)
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    files = [Path(wav).with_suffix(f'.part{i}.wav') for i in range(len(parts))]; errors, by = [], {}
    try:
        for model in models or MODELS:
            if used_up(model, key):
                errors.append(DailyLimit("today's free Gemini voice limit is used up; it resets every day")); continue
            def one(i):
                try:
                    speak(parts[i], files[i], voice, style, key, models=[model], patient=len(parts) > 3); by[i] = model; log(f'voice: part {len(by)} of {len(parts)} is recorded', 'voice')
                except RuntimeError as e:
                    errors.append(e)
            todo = [i for i in range(len(parts)) if i not in by]
            with ThreadPoolExecutor(3) as ex:
                list(ex.map(one, todo))
            if len(by) == len(parts):
                break
        else:
            if all(isinstance(e, DailyLimit) for e in errors):
                raise DailyLimit("today's free Gemini voice limit is used up; it resets every day")
            raise next((e for e in errors if not isinstance(e, DailyLimit)), errors[-1])
        sound = []
        for f in files:
            with wave.open(str(f), 'rb') as w:
                rate, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16)
            loud = np.flatnonzero(np.abs(x.astype(np.int32)) > 400); pad = int(.06 * rate); x = x[max(0, loud[0] - pad):loud[-1] + 2 * pad]
            level = np.sqrt(np.mean(x[np.abs(x.astype(np.int32)) > 400].astype(np.float64) ** 2)); first = level if not sound else first      # every part as loud as the first
            sound += [np.clip(x * min(2.0, max(.5, first / level)), -32000, 32000).astype(np.int16), np.zeros(int(.26 * rate), np.int16)]
        with wave.open(str(wav), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(np.concatenate(sound[:-1]).tobytes())
        return by[len(parts) - 1]
    finally:
        for f in files:
            f.unlink(missing_ok=True)
