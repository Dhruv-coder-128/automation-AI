"""Google Cloud's Chirp 3 HD as a second narrator: the same ten people as in Gemini TTS, one million letters a month free, no style notes (it only follows the
punctuation). Needs a key of its own from a project with billing, so everything sent is counted here and nothing goes out past the user's monthly limit,
which can never be above the free amount. Off until the user switches it on (Settings)."""
import base64, datetime, io, json, re, threading, time, urllib.error, urllib.request, wave
from . import config, paths
from .util import log, read_json, write_json

MODEL, URL = 'chirp3-hd', 'https://texttospeech.googleapis.com/v1/text:synthesize'
FILE, USE = paths.DATA / 'chirp.json', paths.DATA / 'chirp_use.json'
MOST, BYTES = 950_000, 4600                              # letters a month at the very most (Google: 1,000,000 free); bytes in one request (Google: 5,000)
DEFAULT = {'on': False, 'when': 'backup', 'voice': 'auto', 'accent': 'en-US', 'limit': 900_000}
_lock = threading.RLock()


class Trouble(RuntimeError):
    """this voice cannot be used now; msg is for the user."""


def settings():
    return {**DEFAULT, **{k: v for k, v in read_json(FILE, {}).items() if k in DEFAULT}}


def save(d):
    from . import voice_gemini
    s = settings()
    if isinstance(d.get('on'), bool):
        if d['on'] and not config.load().get('GOOGLE_TTS_KEY'):
            raise ValueError('paste the key first')
        s['on'] = d['on']
    for k, ok in (('when', ('backup', 'first', 'only')), ('voice', ('auto', *voice_gemini.VOICES)), ('accent', ('en-US', 'en-IN'))):
        if d.get(k) in ok:
            s[k] = d[k]
    if d.get('limit'):
        s['limit'] = min(MOST, max(10_000, int(d['limit'])))
    write_json(FILE, s); _block('', 0); return s


def set_key(key):
    key = str(key or '').strip()
    if key and key == config.load().get('GEMINI_API_KEY'):
        raise ValueError('this is your Gemini key. Make a new key in a new Google project: a project with billing loses the free Gemini voice')
    if key and not re.fullmatch(r'[\w.-]{20,200}', key):
        raise ValueError('this does not look like a Google key: copy it again')
    config.save({'GOOGLE_TTS_KEY': key}); _block('', 0)
    if not key:
        write_json(FILE, {**settings(), 'on': False})


def _now():
    """Google's bill begins a new month at midnight in California."""
    try:
        import zoneinfo; return datetime.datetime.now(zoneinfo.ZoneInfo('America/Los_Angeles'))
    except Exception:
        return datetime.datetime.now()


def _use():
    m = _now().strftime('%Y-%m'); d = read_json(USE, {}); return d if d.get('month') == m else {'month': m, 'letters': 0, 'problem': d.get('problem', ''), 'until': d.get('until', 0)}


def _block(problem, until):
    with _lock:
        write_json(USE, {**_use(), 'problem': problem, 'until': until})


def _count(n):
    """n letters are about to be sent (or, with a minus, were not taken)."""
    with _lock:
        d = _use()
        if n > 0 and d['letters'] + n > settings()['limit']:
            raise Trouble('the monthly limit you set for Chirp is reached')
        write_json(USE, {**d, 'letters': max(0, d['letters'] + n)})


def left():
    return max(0, settings()['limit'] - _use()['letters'])


def on():
    return settings()['on'] and bool(config.load().get('GOOGLE_TTS_KEY'))


def ready(letters=200):
    return on() and left() >= letters and _use().get('until', 0) < time.time()


def back():
    """when it can be used again."""
    u = _use().get('until', 0)
    if left() >= 200:
        return u
    n = _now(); first = (n.replace(day=1, hour=0, minute=5, second=0, microsecond=0) + datetime.timedelta(days=32)).replace(day=1); return max(u, first.timestamp())


def who(name):
    """the narrator: the one of the film, or the one the user wants for all Chirp films."""
    v = settings()['voice']; return name if v == 'auto' else v


def place(text):
    return 'gu-IN' if re.search(r'[\u0A80-\u0AFF]', text) else 'hi-IN' if re.search(r'[\u0900-\u097F]', text) else settings()['accent']


def pieces(text, most=BYTES):
    """cut where a sentence ends, so that every request fits."""
    size = lambda t: len(t.encode()); out, cur = [], ''
    for s in re.findall(r'.+?(?:[.!?।…]["\'”’)]*(?=\s|$)|$)', ' '.join(text.split())):
        for w in [s] if size(s) <= most else s.split():                 # one endless sentence: word by word
            t = f'{cur} {w.strip()}'.strip()
            if size(t) > most:
                out.append(cur); t = w.strip()
            cur = t
    return [x for x in [*out, cur] if x]


def _why(code, raw):
    try:
        e = json.loads(raw).get('error', {})
    except ValueError:
        e = {}
    r = ' '.join(str(d.get('reason', '')) for d in e.get('details', []) if isinstance(d, dict)); m = str(e.get('message', ''))
    if 'API_KEY_INVALID' in r or 'API key not valid' in m:
        return 'Google does not know this key: copy it again'
    if 'BILLING' in r or 'billing' in m.lower():
        return 'billing is not switched on in this Google project'
    if 'SERVICE_DISABLED' in r or 'has not been used' in m:
        return 'the Cloud Text-to-Speech API is not switched on in this Google project: press Enable there and wait a few minutes'
    if 'BLOCKED' in r or code == 403:
        return 'this key may not use Cloud Text-to-Speech: check its restrictions on the Google page'
    return f'Google refused the text ({code})'


def synth(text, name, timeout=90):
    """-> a WAV file (24 kHz, mono). Server errors go up as they are (voice_gemini.speak tries again)."""
    key = config.load().get('GOOGLE_TTS_KEY'); lang = place(text); pcm = []
    if not key:
        raise Trouble('no key for Chirp')
    for part in pieces(text):
        _count(len(part)); body = {'input': {'text': part}, 'voice': {'languageCode': lang, 'name': f'{lang}-Chirp3-HD-{who(name)}'}, 'audioConfig': {'audioEncoding': 'LINEAR16', 'sampleRateHertz': 24000}}
        try:
            with urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), {'x-goog-api-key': key, 'Content-Type': 'application/json'}), timeout=timeout) as r:
                raw = base64.b64decode(json.loads(r.read())['audioContent'])
        except urllib.error.HTTPError as e:
            _count(-len(part))
            if e.code >= 500 or e.code == 429:
                raise
            why = _why(e.code, e.read()); _block(why, time.time() + 3600 if 'refused the text' not in why else 0); raise Trouble(why) from None
        with wave.open(io.BytesIO(raw)) as w:
            pcm.append(w.readframes(w.getnframes()))
    if _use().get('problem'):
        _block('', 0)
    out = io.BytesIO()
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((b'\0' * 9600).join(pcm))
    return out.getvalue()


def sample(lang):
    """a sentence to hear before it is switched on; kept, so it is only paid for in letters once."""
    from . import voice
    from .util import run
    lang = lang if lang in voice.SAMPLE else 'hinglish'; d = paths.DATA / 'voice_samples'; d.mkdir(parents=True, exist_ok=True); s = settings(); f = d / f'chirp-{lang}-{who("Algenib")}{"-in" if lang == "en" and s["accent"] == "en-IN" else ""}.mp3'
    if not f.exists():
        raw = f.with_suffix('.tmp.wav')
        try:
            raw.write_bytes(synth(voice.SAMPLE[lang], 'Algenib')); run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-b:a', '128k', f])
        except Trouble as e:
            raise ValueError(str(e)) from None
        except (OSError, KeyError) as e:
            raise ValueError('Google did not answer; try again in a minute') from e
        finally:
            raw.unlink(missing_ok=True)
    return f


def card():
    from . import voice_gemini
    u = _use(); return {**settings(), 'key': bool(config.load().get('GOOGLE_TTS_KEY')), 'letters': u['letters'], 'left': left(), 'problem': u.get('problem', ''), 'most': MOST, 'voices': voice_gemini.VOICES}
