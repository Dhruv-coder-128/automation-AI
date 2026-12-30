"""The free AI services of the user, working as one: Groq, OpenRouter, Ollama Cloud, Mistral, NVIDIA. One key per service; the app finds the models itself,
asks the best one that is free at this moment and goes on to the next one when it is used up, slow, too small for the request or gone.
Only models that cost nothing are asked. What every service allows was read on its own pages in December 2026 (see NOTE).
FILE holds keys and switches and is written by the studio only; STATE is what was learned while asking and is written by every video."""
import base64, json, mimetypes, queue, re, subprocess, threading, time, urllib.error, urllib.request, uuid
from pathlib import Path
from . import live, paths, vault
from .util import log, read_json, write_json

FILE, STATE = paths.DATA / 'ai_services.json', paths.DATA / 'ai_state.json'
SERVICES = {        # name, address, page for the key, what its keys look like
    'openrouter': ('OpenRouter', 'https://openrouter.ai/api/v1', 'https://openrouter.ai/settings/keys', r'sk-or-[\w\-]{20,}'),
    'groq': ('Groq', 'https://api.groq.com/openai/v1', 'https://console.groq.com/keys', r'gsk_\w{20,}'),
    'ollama': ('Ollama Cloud', 'https://ollama.com/v1', 'https://ollama.com/settings/keys', r'[0-9a-f]{32}\.[\w\-]{16,}'),
    'mistral': ('Mistral', 'https://api.mistral.ai/v1', 'https://console.mistral.ai/api-keys', r'[A-Za-z0-9]{32}'),
    'nvidia': ('NVIDIA', 'https://integrate.api.nvidia.com/v1', 'https://build.nvidia.com/settings/api-keys', r'nvapi-[\w\-]{20,}'),
}
NOTE = {
    'openrouter': 'About 50 free requests a day, only models marked ":free".',
    'groq': 'Very quick. About 100 requests a day for each model. Also listens to recordings when Google cannot.',
    'ollama': 'A small free amount every month, for some of its models.',
    'mistral': 'Its free plan no longer includes the API: a key only answers when the account pays. So it stays off until you switch it on.',
    'nvidia': 'NVIDIA allows free use for testing only, not for videos you publish. So it stays off until you switch it on.',
}
CARE = {'mistral', 'nvidia'}                                # off until the user himself switches them on
BLOCK = {'groq': 8000}                                       # tokens a minute of the free plan: a longer request is refused, however long one waits
NOT = r'embed|guard|rerank|clip|parse|tts|whisper|orpheus|detect|pii|calibrat|translat|toolcall|coder|-code|starcoder|decision|decider|reward|ocr|topic|riva|cosmos|moderat|voxtral|transcri|audio'
BEST = [(r'glm-5\.[34](?!-flash)', 97), (r'glm-latest', 0), (r'kimi-k3', 96), (r'deepseek-v[4-9][\w.]*-pro', 95), (r'mistral-large', 90), (r'kimi', 88), (r'nemotron-3-ultra', 87), (r'minimax-m3(?!.*flash)', 86), (r'mimo.*pro', 85), (r'glm-5(?!.*flash)', 85),
        (r'step-5', 84), (r'deepseek', 83), (r'glm', 81), (r'qwen[4-9]', 80), (r'hy4|intellect', 79), (r'gpt-oss.120b', 78), (r'gemma-?4.*(31|27)b', 77), (r'nemotron.*super', 76), (r'qwen', 75), (r'mistral-medium', 80), (r'gemma-?3', 50), (r'gemma', 70), (r'minimax|mimo|muse', 72), (r'gpt-oss', 62), (r'nano|tiny|mini|small|lightning|-[1-9](\.\d)?b', 45)]
LIGHT = {'alike', 'channel', 'ideas', 'trending', 'viewers'}         # small jobs around the videos; the story itself is not one of them
_lock = threading.RLock(); _me = threading.local(); _test = {'on': '', 'done': 0, 'of': 0}


class Refused(RuntimeError):
    """the service does not know this key."""


def settings():
    d = read_json(FILE, {}); return {'when': d.get('when') if d.get('when') in ('small', 'after', 'first') else 'small', 's': d.get('s') or {}}


def _keys():
    d = read_json(FILE, {})
    try:
        return vault.unlock(d['_']) if d.get('_') else {}
    except ValueError:                                                          # the folder came from another PC
        return {}


def _set(keys=None, when=None, **on):
    with _lock:
        d = read_json(FILE, {}); s = d.get('s') or {}
        for k, v in on.items():
            s[k] = {**s.get(k, {}), 'on': bool(v)}
        write_json(FILE, {'when': when or d.get('when') or 'small', 's': s, '_': vault.lock(_keys() if keys is None else keys)})


def _state():
    return read_json(STATE, {})


def _put(sid, mid=None, **kw):
    """remember something about a service or one of its models."""
    try:
        with _lock:
            d = _state(); s = d.setdefault(sid, {'models': {}}); x = s if mid is None else s.setdefault('models', {}).setdefault(mid, {})
            for k in ('good', 'bad'):
                if k in kw:
                    x[k] = x.get(k, 0) + kw.pop(k)
            if kw.pop('used', 0):
                day = time.strftime('%Y-%m-%d', time.gmtime())
                x.update(day=day, n=(x.get('n', 0) if x.get('day') == day else 0) + 1)
            x.update(kw); write_json(STATE, d)
    except (OSError, ValueError, TypeError):
        pass


def _on(sid, K, S):
    return bool(K.get(sid)) and S['s'].get(sid, {}).get('on', sid not in CARE)


# ---------------------------------------------------------------- which models there are
def rank(mid):
    n = mid.lower(); return next((r for p, r in BEST if re.search(p, n)), 55)


def _send(sid, path, key, body=None, timeout=60, kind='application/json'):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    return urllib.request.urlopen(urllib.request.Request(SERVICES[sid][1] + path, data, {'Content-Type': kind, 'User-Agent': 'video-studio/2.0', 'Authorization': 'Bearer ' + key}), timeout=timeout)


def models(sid, L):
    """what the service lists -> {model: {sees, ctx, ears}}: only models that write (or listen), at OpenRouter only the free ones."""
    out = {}
    for m in L:
        i = str(m.get('id') or ''); a = m.get('architecture') or {}; cap = m.get('capabilities') or {}
        if sid == 'groq' and i.startswith('whisper'):
            out[i] = {'ears': True}; continue
        if not i or i.startswith('~') or re.search(NOT, i, re.I) or m.get('active') is False or cap.get('completion_chat') is False:
            continue
        if sid == 'openrouter' and (not i.endswith(':free') or any(float(v or 0) for v in (m.get('pricing') or {}).values() if isinstance(v, (str, int, float))) or 'text' not in (a.get('output_modalities') or ['text'])):
            continue
        x = {'ctx': m.get('context_length') or m.get('context_window') or m.get('max_context_length')}; see = 'image' in a['input_modalities'] if a.get('input_modalities') else cap.get('vision')
        if see is not None:
            x['sees'] = bool(see)
        out[i] = x
    return out


def refresh(sid, key=None):
    """asks the service which models it has now. Raises Refused for a wrong key."""
    key = key or _keys().get(sid, '')
    try:
        if sid == 'openrouter':                                                 # its list is open to everybody; this page knows the key
            with _send(sid, '/key', key, timeout=20) as r:
                f = (json.loads(r.read()).get('data') or {}).get('free_model_daily_requests') or {}
            if f.get('limit') is not None:
                _put(sid, limit=int(f['limit']), left=int(f.get('remaining') or 0), **({'until': _utc(), 'why': 'the free requests of today are used up'} if not f.get('remaining') else {'until': 0}))
        with _send(sid, '/models', key, timeout=25) as r:
            found = models(sid, json.loads(r.read())['data'])
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise Refused(f'{SERVICES[sid][0]} does not accept this key') from None
        raise RuntimeError(f'{SERVICES[sid][0]} answered with error {e.code}') from None
    with _lock:
        d = _state(); s = d.setdefault(sid, {'models': {}}); old = s.get('models', {}); s['models'] = {i: {**old.get(i, {}), **{k: v for k, v in x.items() if v is not None}} for i, x in found.items()}
        s.update(seen=time.time(), refused=False); write_json(STATE, d)
    return found


def daily():
    """the lists change often: once a day they are read again."""
    K, d = _keys(), _state()
    for sid in SERVICES:
        if K.get(sid) and time.time() - d.get(sid, {}).get('seen', 0) > 86400:
            try:
                refresh(sid)
            except Refused:
                _put(sid, refused=True, seen=time.time())
            except (RuntimeError, OSError, ValueError, KeyError, TypeError):
                pass


# ---------------------------------------------------------------- choosing
def _utc():
    return (int(time.time() // 86400) + 1) * 86400


def size(prompt, images=()):
    """tokens of a request, rather too many than too few; Hindi letters weigh more."""
    return int(len(prompt.encode()) / 3.3) + 1600 * len(images)


def choice(tokens=0, sees=False, ears=False, light=False, only=None, anyway=False):
    """[(service, model)] that may be asked now, the best first."""
    K, S, D, now = _keys(), settings(), _state(), time.time(); out = []; day = time.strftime('%Y-%m-%d', time.gmtime())
    for sid in SERVICES:
        s = D.get(sid, {})
        if only and sid != only or not (K.get(sid) if anyway else _on(sid, K, S)) or s.get('refused') and not anyway or (s.get('until') or 0) > now or light and (s.get('slow') or 0) >= 2 and now - s.get('slow_at', 0) < 6 * 3600:
            continue
        for i, m in (s.get('models') or {}).items():
            room = min(m.get('ctx') or 10 ** 9, m.get('cap') or 10 ** 9, s.get('tpm') or BLOCK.get(sid) or 10 ** 9)
            if bool(m.get('ears')) != ears or m.get('off') or m.get('paid') or (m.get('until') or 0) > now or sees and m.get('sees') is False or not ears and tokens + 2500 > room or (sid, i) in getattr(_me, 'skip', ()):
                continue
            g, b = m.get('good', 0), m.get('bad', 0); r = rank(i) - (40 * b / (g + b) if g + b >= 3 else 0) - (8 if sees and m.get('sees') is None else 0) + (30 if light and sid == 'groq' else 0)
            out.append((r, -(m.get('n', 0) if m.get('day') == day else 0), sid, i))
    return [(sid, i) for _, _, sid, i in sorted(out, key=lambda x: (-x[0], -x[1], x[2], x[3]))]


def ready(**kw):
    return bool(choice(**kw))


def _span(t):
    """"2m59.56s" or "12" -> seconds"""
    t = str(t or ''); return float(t) if re.fullmatch(r'[\d.]+', t) else sum(float(n) * {'d': 86400, 'h': 3600, 'm': 60, 's': 1, 'ms': .001}[u] for n, u in re.findall(r'([\d.]+)(ms|d|h|m|s)', t))


def _heads(sid, mid, h):
    try:
        lim, left = h.get('x-ratelimit-limit-requests'), h.get('x-ratelimit-remaining-requests')
        if sid == 'groq' and lim and left:
            _put(sid, mid, limit=int(float(lim)), left=int(float(left)))
        if sid == 'groq' and h.get('x-ratelimit-limit-tokens'):
            _put(sid, tpm=int(float(h['x-ratelimit-limit-tokens'])))
    except (ValueError, TypeError):
        pass


def _no(sid, mid, code, body, h, tokens, images):
    """what a refusal means, for this model or the whole service -> a short reason."""
    now = time.time(); low = body.lower(); name = SERVICES[sid][0]; wait = _span(h.get('retry-after')) if h else 0
    if code == 401:
        _put(sid, refused=True); return f'{name} does not accept the key'
    if code == 402:
        why = 'its free plan does not include the API' if sid == 'mistral' else 'it asks for a payment'
        if sid == 'ollama':
            _put(sid, mid, paid=True, why=why)
        else:
            _put(sid, until=now + 86400, why=why)
        return why
    if code == 413 or code == 400 and re.search(r'context|too (long|large)|maximum.*token|reduce', low):
        _put(sid, mid, cap=max(3000, int(tokens * .9))); return 'the request was too long for it'
    if code == 429:
        if sid == 'openrouter' and re.search(r'per-day|per day|daily', low):
            _put(sid, until=_utc(), left=0, why='the free requests of today are used up'); return 'the free requests of today are used up'
        if sid == 'ollama' and re.search(r'usage|month|upgrade|limit reached', low):
            _put(sid, until=now + 6 * 3600, why='the free amount is used up; tried again in some hours'); return 'the free amount is used up'
        day = re.search(r'per day|\(rpd\)|\(tpd\)|\(asd\)', low); t = min(86400, max(20, wait or _span((re.search(r'try again in ([\d.hms]+)', low) or [0, ''])[1]) or (3600 if day else 90)))
        why = 'used up for today' if day else 'busy, a short break'; _put(sid, mid, until=now + t, why=why); return why
    if code == 404:
        why = 'your privacy setting at OpenRouter does not allow free models: openrouter.ai/settings/privacy' if 'data policy' in low or 'privacy' in low else 'this model is gone'
        _put(sid, mid, until=now + 43200, why=why); return why
    if code == 403:
        paid = re.search(r'subscri|upgrade|credit|payment|plan', low); _put(sid, mid, **({'paid': True, 'why': 'not in the free plan'} if paid else {'until': now + 21600, 'why': 'it is not allowed to answer now'})); return 'not in the free plan' if paid else 'refused'
    if images and code in (400, 415, 422):
        _put(sid, mid, sees=False); return 'it cannot look at pictures'
    _put(sid, mid, until=now + (300 if code >= 500 else 3600), why=f'error {code}'); return f'error {code}'


# ---------------------------------------------------------------- asking
def _late(sid, mid):
    """no answer in time. A service that is late again and again is not asked for small jobs for some hours."""
    _put(sid, mid, until=time.time() + 3600, why='too slow just now', bad=1); s = _state().get(sid, {}); _put(sid, slow=(s.get('slow') or 0) + 1, slow_at=time.time())


def _ask(sid, mid, prompt, images, timeout, job, key=None):
    """one request. Returns the text or raises RuntimeError with the reason; what the refusal means is remembered."""
    key = key or _keys().get(sid, ''); tokens = size(prompt, images)
    content = prompt if not images else [{'type': 'text', 'text': prompt}] + [{'type': 'image_url', 'image_url': {'url': f'data:{mimetypes.guess_type(str(i))[0] or "image/jpeg"};base64,{base64.b64encode(Path(i).read_bytes()).decode()}'}} for i in images]
    with live.doing(SERVICES[sid][0], mid, job):
        try:
            with _send(sid, '/chat/completions', key, {'model': mid, 'messages': [{'role': 'user', 'content': content}]}, timeout) as r:
                _heads(sid, mid, r.headers); d = json.loads(r.read())
            if d.get('error'):                                                  # OpenRouter sends some errors with a good status
                raise RuntimeError(_no(sid, mid, int((d['error'] or {}).get('code') or 500), json.dumps(d['error']), {}, tokens, images))
            c = d['choices'][0]; text = re.sub(r'<think>.*?</think>', '', (c.get('message') or {}).get('content') or '', flags=re.S).strip()
            if not text or c.get('finish_reason') == 'length':
                _put(sid, mid, bad=1); raise RuntimeError('the answer was empty or cut off')
            _put(sid, mid, used=1, until=0, why='', **({'sees': True} if images else {}))
            if _state().get(sid, {}).get('slow'):
                _put(sid, slow=0)
            if sid == 'openrouter' and (left := _state().get(sid, {}).get('left')) is not None:
                _put(sid, left=max(0, left - 1))
            return text
        except urllib.error.HTTPError as e:
            _heads(sid, mid, e.headers); raise RuntimeError(_no(sid, mid, e.code, e.read().decode('utf-8', 'replace')[:3000], e.headers, tokens, images)) from None
        except TimeoutError:
            _late(sid, mid); raise RuntimeError('too slow just now') from None
        except urllib.error.URLError as e:
            if 'timed out' in str(e):
                _late(sid, mid)
            raise RuntimeError('no connection' if 'timed out' not in str(e) else 'too slow just now') from None
        except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
            _put(sid, mid, until=time.time() + 300, why='a broken answer'); raise RuntimeError(f'a broken answer ({type(e).__name__})') from None


def ask(prompt, images=(), timeout=300, job='llm'):
    """the best free model that can do it now. No answer after a moment: a second one from another service is asked beside it, and the first good answer counts.
    A small job waits a minute and a half at most: Antigravity does it in seconds."""
    from .llm import LLMError
    images = list(images); tokens = size(prompt, images); tried = []; light = job in LIGHT and not images; each, calm = (min(timeout, 60), 12) if light else (min(timeout, 240), 60); end = time.time() + (90 if light else max(timeout, 240)); got = queue.Queue(); busy = set()

    def one(c):                                                                 # a thread that does not hold up the program when its answer comes too late
        try:
            got.put((c, _ask(*c, prompt, images, each, job), None))
        except RuntimeError as e:
            got.put((c, None, str(e)))
        except Exception as e:
            got.put((c, None, type(e).__name__))
    while time.time() < end:
        C = [c for c in choice(tokens, bool(images), light=light) if c not in tried and c[0] not in {s for s, _ in busy}] if len(tried) < 8 and len(busy) < 2 else []
        if C:
            tried.append(C[0]); busy.add(C[0]); threading.Thread(target=one, args=(C[0],), daemon=True).start()
        elif not busy:
            break
        try:
            c, out, why = got.get(timeout=max(.1, min(end - time.time(), calm if len(busy) < 2 and C else 600)))
        except queue.Empty:
            continue
        busy.discard(c)
        if out is not None:
            _me.last = c; log(f'{SERVICES[c[0]][0]} answered: {c[1]}', job); return out
        log(f'{SERVICES[c[0]][0]}, {c[1]}: {why}; the next free model is asked', job)
        if why == 'no connection' and len({s for s, _ in tried}) > 1:
            break
    raise LLMError('your free AI services cannot answer now' if tried else 'no free AI service is ready')


def begin():
    """a new question: every model may answer it again."""
    _me.skip = set(); _me.last = None


def judged(ok):
    """was the last answer of this thread usable? A model that gives wrong answers is not asked the same thing again, and later less often."""
    x = getattr(_me, 'last', None)
    if x:
        _put(*x, **{'good' if ok else 'bad': 1}); _me.last = None
        if not ok:
            _me.skip = {*getattr(_me, 'skip', ()), x}
    return bool(x)


def failed():
    """has one of these services already given an unusable answer to this question?"""
    return bool(getattr(_me, 'skip', None))


def hear(wav, key=None, timeout=90, waits=()):
    """[[word, start, end]] of a recording, by Whisper at Groq (100 recordings a day, two hours of sound)."""
    mp3 = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-ar', '16000', '-ac', '1', '-b:a', '64k', '-f', 'mp3', '-'], capture_output=True, check=True, timeout=60).stdout; why = 'nobody can listen'
    for sid, mid in choice(ears=True):
        b = uuid.uuid4().hex; part = lambda n, v: f'--{b}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode()
        body = part('model', mid) + part('response_format', 'verbose_json') + part('timestamp_granularities[]', 'word') + part('temperature', '0') + f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n'.encode() + mp3 + f'\r\n--{b}--\r\n'.encode()
        try:
            with live.doing(SERVICES[sid][0], mid, 'listening'), _send(sid, '/audio/transcriptions', _keys()[sid], body, timeout, f'multipart/form-data; boundary={b}') as r:
                _heads(sid, mid, r.headers); W = json.loads(r.read()).get('words') or []
            _put(sid, mid, used=1, until=0, why=''); out = [[w['word'].strip(), float(w['start']), max(float(w['end']), float(w['start']) + .04)] for w in W if re.search(r'\w', w.get('word') or '')]
            if out:
                return sorted(out, key=lambda w: w[1])
            why = 'no words'
        except urllib.error.HTTPError as e:
            why = _no(sid, mid, e.code, e.read().decode('utf-8', 'replace')[:3000], e.headers, 0, ())
        except (OSError, ValueError, KeyError, TypeError) as e:
            why = type(e).__name__
    raise RuntimeError(why)


# ---------------------------------------------------------------- the page
def which(key):
    """the service a key belongs to, by its look. Mistral's have no mark of their own, so there the user says it."""
    return next((s for s in SERVICES if s != 'mistral' and re.fullmatch(SERVICES[s][3], key)), '')


def _first(sid, key):
    """does anything answer? A few of the best models are tried; a wrong key is told apart from a busy model."""
    why = ''; left = 5
    for _, mid in choice(only=sid, anyway=True)[:20]:
        try:
            _ask(sid, mid, 'Reply with the word OK.', [], 60, 'test', key); return True, ''
        except RuntimeError as e:
            why = str(e); left -= not (_state().get(sid, {}).get('models', {}).get(mid) or {}).get('paid')           # "not in the free plan" is said at once: look further
            if _state().get(sid, {}).get('refused'):
                raise Refused(why) from None
            if left <= 0 or (_state().get(sid, {}).get('until') or 0) > time.time():
                break
    return False, why


def add(d):
    key = re.sub(r'\s', '', str(d.get('key') or '')).strip('"\''); sid = which(key) or str(d.get('service') or '')
    if key.startswith('AIza'):
        raise ValueError('this is a Google key: paste it in Settings, under Google voice and AI')
    if not re.fullmatch(r'[\w\-.]{16,400}', key):
        raise ValueError('this does not look like a key: copy it again as a whole')
    if sid not in SERVICES:
        raise ValueError('choose which service this key is from')
    if d.get('service') in SERVICES and which(key) and which(key) != d['service']:
        raise ValueError(f'this key is from {SERVICES[sid][0]}, not from {SERVICES[d["service"]][0]}')
    name = SERVICES[sid][0]; old = _keys(); was = _state().get(sid)
    with _lock:
        s = _state(); s[sid] = {'models': {i: {k: v for k, v in m.items() if k in ('ctx', 'sees', 'ears', 'off', 'good', 'bad')} for i, m in ((was or {}).get('models') or {}).items()}}; write_json(STATE, s)
    try:
        refresh(sid, key); _set({**old, sid: key}); ok, why = _first(sid, key)
    except (Refused, OSError, ValueError, KeyError, RuntimeError) as e:
        with _lock:
            s = _state(); s.pop(sid, None)
            if was:
                s[sid] = was
            write_json(STATE, s); _set(old)
        raise ValueError(f'{name} does not accept this key. Copy it again as a whole' if isinstance(e, Refused) else f'{name} could not be reached: {live.clean(e, 90)}') from None
    said = f'{name} works' if ok else f'The key of {name} is saved, but nothing answers yet: {why or "no model is free"}'
    if ok and sid in CARE:
        said += '. It is still switched off: read the note first'
    return {**card(), 'said': said, 'ok': ok}


def change(sid, d):
    if sid not in SERVICES:
        raise ValueError('no such service')
    if d.get('drop'):
        _set({k: v for k, v in _keys().items() if k != sid})
        with _lock:
            s = _state(); s.pop(sid, None); write_json(STATE, s)
    elif 'model' in d:
        if d['model'] in (_state().get(sid, {}).get('models') or {}):
            _put(sid, d['model'], off=not d.get('on'))
    elif 'on' in d:
        _set(**{sid: d['on']})
    elif d.get('test'):
        test(sid)
    return card()


def when(w):
    if w in ('small', 'after', 'first'):
        _set(when=w)
    return card()


def test(sid):
    """one tiny request to every model of the service, so that the page shows who really answers."""
    if _test['on']:
        return
    with _lock:
        d = _state(); s = d.get(sid, {}); s.update(until=0, refused=False)
        for m in (s.get('models') or {}).values():
            m.update(until=0, why='', paid=False)
        write_json(STATE, d)
    try:
        refresh(sid)
    except Refused:
        _put(sid, refused=True); return
    except (RuntimeError, OSError, ValueError, KeyError):
        pass
    L = [m for _, m in choice(only=sid, anyway=True)]; key = _keys().get(sid, ''); _test.update(on=sid, done=0, of=len(L))

    def go():
        try:
            for mid in L:
                try:
                    _ask(sid, mid, 'Reply with the word OK.', [], 45, 'test', key)
                except RuntimeError:
                    pass
                _test['done'] += 1; s = _state().get(sid, {})
                if s.get('refused') or (s.get('until') or 0) > time.time():
                    break
        finally:
            _test['on'] = ''
    threading.Thread(target=go, daemon=True).start()


def card():
    """names, switches and what is known; no key and no request."""
    K, S, D, now = _keys(), settings(), _state(), time.time(); out = []; day = time.strftime('%Y-%m-%d', time.gmtime())
    for sid, (name, _, site, _) in SERVICES.items():
        s = D.get(sid, {}); on = _on(sid, K, S); L = []; rest = (s.get('until') or 0) > now
        for i, m in (s.get('models') or {}).items():
            st = 'off' if m.get('off') else 'paid' if m.get('paid') else 'rest' if (m.get('until') or 0) > now else 'ok' if m.get('day') else 'new'
            L.append({'model': i, 'state': st, 'why': m.get('why', '') if st in ('rest', 'paid') else '', 'until': m.get('until') if st == 'rest' else 0, 'sees': m.get('sees'), 'ears': bool(m.get('ears')), 'used': m.get('n', 0) if m.get('day') == day else 0, 'limit': m.get('limit'), 'left': m.get('left') if m.get('day') == day else None, 'rank': rank(i)})
        L.sort(key=lambda m: ({'ok': 0, 'new': 0, 'rest': 1, 'paid': 2, 'off': 2}[m['state']], -m['rank'], m['model'])); free = [m for m in L if m['state'] in ('ok', 'new')]
        state = 'none' if not K.get(sid) else 'bad' if s.get('refused') else 'off' if not on else 'rest' if rest or L and not free else 'ok' if free else 'rest'
        out.append({'id': sid, 'name': name, 'site': site, 'note': NOTE[sid], 'care': sid in CARE, 'key': bool(K.get(sid)), 'on': on, 'state': state, 'why': s.get('why', '') if rest else '', 'until': s.get('until') if rest else min([m['until'] for m in L if m['until']] or [0]) if state == 'rest' else 0,
                    'limit': s.get('limit'), 'left': s.get('left'), 'models': L, 'free': len(free), 'used': sum(m['used'] for m in L)})
    return {'when': S['when'], 'services': out, 'test': dict(_test), 'next': [[SERVICES[a][0], b] for a, b in choice()[:3]], 'eyes': ready(sees=True), 'ears': ready(ears=True)}
