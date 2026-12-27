"""What is left of every free limit, on one page. Google sends no counter with an answer, so three sources are put together: what this app itself has asked since
midnight in California (when Google's day begins), the number Google writes into its refusal ("quotaValue"), and the numbers in Google's documentation.
A limit nobody has told us is shown as unknown, never guessed. The user's own models (Groq, OpenRouter, another Gemini model, any OpenAI-like address) live here too."""
import base64, datetime, json, mimetypes, re, threading, time, urllib.error, urllib.request
from pathlib import Path
from . import config, paths, vault
from .util import read_json, sha, write_json

FILE, MINE = paths.DATA / 'limits.json', paths.DATA / 'my_models.json'
G = 'https://generativelanguage.googleapis.com/v1beta/models'
KNOWN = {'gemini-3.8-flash-tts': 10, 'gemini-3.8-flash-lite-tts': 10, 'gemini-3.1-flash-tts-preview': 10, 'gemini-transcribe-1': 300}       # requests a day: named by Google in its refusal or its documentation (December 2026)
JOB = {'gemini-3.8-flash-tts': 'voice', 'gemini-3.8-flash-lite-tts': 'voice', 'gemini-3.1-flash-tts-preview': 'voice', 'gemini-2.5-flash-preview-tts': 'plain', 'gemini-transcribe-1': 'ears', 'gemini-3.5-transcribe': 'ears'}
SERVICES = {'google': ('Google Gemini', G, 'https://aistudio.google.com/rate-limit'), 'openrouter': ('OpenRouter', 'https://openrouter.ai/api/v1', 'https://openrouter.ai/keys'),
            'groq': ('Groq', 'https://api.groq.com/openai/v1', 'https://console.groq.com/keys'), 'other': ('Another service', '', '')}
_lock = threading.RLock()


# ---------------------------------------------------------------- counting
def _day():
    """Google's day: it begins at midnight in California."""
    try:
        import zoneinfo
        return datetime.datetime.now(zoneinfo.ZoneInfo('America/Los_Angeles')).date().isoformat()
    except Exception:
        return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=8)).date().isoformat()


def _mark():
    return sha(config.load()['GEMINI_API_KEY'] or '-')[:8]


def _book():
    b = read_json(FILE, {}); return b if b.get('k') == _mark() else {'k': _mark(), 'm': {}, **({'models': b['models']} if b.get('models') else {})}


def _put(model, **kw):
    try:
        with _lock:
            b = _book(); m = b['m'].setdefault(model, {}); today = _day()
            if m.get('day') != today:
                m.update(day=today, used=0, out=False)
            m['used'] = m.get('used', 0) + kw.pop('add', 0); m.update(kw); write_json(FILE, b)
    except (OSError, ValueError, TypeError, KeyError):
        pass                                                                      # counting is never worth a failed video


def model_of(url):
    m = re.search(r'generativelanguage\.googleapis\.com/v1beta/models/([\w.\-]+):generateContent', str(url)); return m and m[1]


def used(model):
    """one answer from this model."""
    if model:
        _put(model, add=1, free=True)


def refused(model, code, body):
    """Google said no: when it names the limit of the day, that number is remembered."""
    if code in (400, 401, 403) and re.search(r'API_KEY_INVALID|API key not valid|API key expired|reported as leaked', body or ''):
        config.recheck()                                        # asks with the key that is saved now: this request may still have had an older one
    if not model or code != 429:
        return
    try:
        V = [v for d in json.loads(body)['error'].get('details') or [] for v in d.get('violations') or []]
    except (ValueError, KeyError, TypeError, AttributeError):
        V = []
    for v in V:
        n = str(v.get('quotaValue') or '')
        if 'FreeTier' in str(v.get('quotaId')) and 'Requests' in str(v.get('quotaId')) and n.isdigit():
            if int(n) == 0:
                _put(model, free=False, out=True, limit=0); return
            _put(model, **({'limit': int(n), 'out': True, 'free': True} if 'PerDay' in v['quotaId'] else {'minute': int(n)}))


def reset():
    from .voice_gemini import until_midnight
    return time.time() + until_midnight()


def row(model, b=None):
    m = (b or _book())['m'].get(model, {}); now = m if m.get('day') == _day() else {}; lim = m.get('limit', KNOWN.get(model)); n = now.get('used', 0); out = bool(now.get('out'))
    return {'model': model, 'used': max(n, lim or 0) if out else n, 'limit': lim, 'left': 0 if out else None if lim is None else max(0, lim - n), 'out': out or lim is not None and n >= lim > 0, 'free': m.get('free'), 'minute': m.get('minute')}


# ---------------------------------------------------------------- the user's own models
def mine():
    return read_json(MINE, {}).get('models', [])


def _keys():
    return vault.unlock(read_json(MINE, {}).get('_')) if read_json(MINE, {}).get('_') else {}


def _save(models, keys=None):
    write_json(MINE, {'models': models, '_': vault.lock(_keys() if keys is None else keys)})


def public():
    K = _keys(); return [{**m, 'service_name': SERVICES[m['service']][0], 'key': bool(m['service'] == 'google' or K.get(_slot(m))), 'left': row(m['model']) if m['service'] == 'google' else m.get('left')} for m in mine()]


def _slot(m):
    return m['service'] if m['service'] != 'other' else m['url']                   # one key for each service: a second one replaces the first


def add(d):
    s = d.get('service'); model = str(d.get('model') or '').strip().removeprefix('models/'); url = str(d.get('url') or '').strip().rstrip('/'); key = str(d.get('key') or '').strip()
    if s not in SERVICES or not re.fullmatch(r'[\w.:/@\-]{2,120}', model):
        raise ValueError('write the name of the model exactly as the service writes it')
    if s == 'other' and not re.match(r'https://[\w.\-]+|http://(127\.0\.0\.1|localhost)(:\d+)?', url):
        raise ValueError('the address has to begin with https://')
    if s == 'openrouter' and not model.endswith(':free'):
        raise ValueError('on OpenRouter only models whose name ends with ":free" cost nothing: choose one of those')
    m = {'id': sha(s, url if s == 'other' else '', model)[:8], 'service': s, 'model': model, 'url': url if s == 'other' else SERVICES[s][1], 'use': d.get('use') if d.get('use') in ('off', 'after', 'first') else 'off', 'at': time.time()}
    K = _keys()
    if key:
        K[_slot(m)] = key
    if s in ('openrouter', 'groq') and not K.get(_slot(m)):
        raise ValueError('this service needs its free key')
    if s == 'google' and not config.load()['GEMINI_API_KEY']:
        raise ValueError('save the Gemini key first')
    old = _keys()
    with _lock:
        _save([*(x for x in mine() if x['id'] != m['id']), m], K)
    try:
        ask(m, 'Reply with the word OK.', timeout=60)
    except Exception as e:                                                        # a used-up model may stay; a wrong name or key may not
        if '429' not in str(e):
            with _lock:
                _save([x for x in mine() if x['id'] != m['id']], old)
            raise ValueError(f'it did not answer: {str(e)[:200]}')
    look(m['id']); return public()


def change(id_, use=None, drop=False):
    with _lock:
        L = [x for x in mine() if not (drop and x['id'] == id_)]; K = {k: v for k, v in _keys().items() if k in {_slot(x) for x in L}}
        _save([{**x, 'use': use} if x['id'] == id_ and use in ('off', 'after', 'first') else x for x in L], K)
    return public()


def _span(t):
    """"2m59.56s" -> seconds"""
    return sum(float(n) * {'d': 86400, 'h': 3600, 'm': 60, 's': 1, 'ms': .001}[u] for n, u in re.findall(r'([\d.]+)(ms|d|h|m|s)', str(t or '')))


def _left(id_, **kw):
    with _lock:
        _save([{**x, 'left': {**(x.get('left') or {}), **kw, 'seen': time.time()}} if x['id'] == id_ else x for x in mine()])


def _heads(m, h):
    """Groq and many others write the numbers into every answer."""
    try:
        lim, left = h.get('x-ratelimit-limit-requests'), h.get('x-ratelimit-remaining-requests')
        if lim and left:
            _left(m['id'], limit=int(float(lim)), left=int(float(left)), out=float(left) <= 0, reset=time.time() + _span(h.get('x-ratelimit-reset-requests')))
    except (ValueError, TypeError, KeyError):
        pass


def _send(url, key, body=None, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {'Content-Type': 'application/json', 'User-Agent': 'video-studio/2.0', **({'Authorization': 'Bearer ' + key} if key else {})}), timeout=timeout)


def ask(m, prompt, images=(), timeout=300):
    """one request to a model of the user."""
    from . import llm
    if m['service'] == 'google':
        return llm._gemini(prompt, list(images), m['model'], config.load(), timeout)
    if images and m.get('sees') is False:
        raise llm.LLMError('this model does not look at pictures')
    content = [{'type': 'text', 'text': prompt}] + [{'type': 'image_url', 'image_url': {'url': f'data:{mimetypes.guess_type(str(i))[0] or "image/jpeg"};base64,{base64.b64encode(Path(i).read_bytes()).decode()}'}} for i in images]
    try:
        with _send(m['url'] + '/chat/completions', _keys().get(_slot(m)), {'model': m['model'], 'messages': [{'role': 'user', 'content': content if images else prompt}]}, timeout) as r:
            _heads(m, r.headers); d = json.loads(r.read())
        return re.sub(r'<think>.*?</think>', '', d['choices'][0]['message']['content'] or '', flags=re.S)
    except urllib.error.HTTPError as e:
        _heads(m, e.headers); msg = e.read().decode('utf-8', 'replace')[:240]
        if e.code in (400, 404, 415, 422) and images:
            with _lock:
                _save([{**x, 'sees': False} if x['id'] == m['id'] else x for x in mine()])
            raise llm.LLMError('this model does not look at pictures')
        raise llm.LLMError(f'HTTP {e.code}: {msg}', retry=e.code >= 500)
    except (urllib.error.URLError, TimeoutError) as e:
        raise llm.LLMError(f'network: {e}', retry=True)
    except (KeyError, IndexError, ValueError, TypeError):
        raise llm.LLMError('an answer without text')


def look(id_=None):
    """OpenRouter has a page that says what is left of its free models."""
    for m in mine():
        if m['service'] == 'openrouter' and id_ in (None, m['id']):
            try:
                with _send(SERVICES['openrouter'][1] + '/key', _keys().get('openrouter'), timeout=15) as r:
                    f = (json.loads(r.read()).get('data') or {}).get('free_model_daily_requests') or {}
                if f.get('limit') is not None:
                    _left(m['id'], limit=int(f['limit']), left=int(f.get('remaining') or 0), out=not f.get('remaining'), reset=(int(time.time() // 86400) + 1) * 86400)
            except (OSError, ValueError, TypeError, AttributeError):
                pass


def helpers(when):
    """the user's models that may write when: "first" = right after the chosen writer, "after" = when every other free one is used up."""
    return [m for m in mine() if m.get('use') == when and not ((m.get('left') or {}).get('out') and (m['left'].get('reset') or 0) > time.time())]


# ---------------------------------------------------------------- which Google models are free at all
_busy = {'on': False, 'done': 0, 'of': 0}


def catalogue(old=False):
    """every model Google offers for this key, asked once a day."""
    b = _book(); c = b.get('models') or {}
    if c.get('k') == b['k'] and (old and c.get('names') or c.get('day') == _day()):
        return c['names']
    key = config.load()['GEMINI_API_KEY']
    if not key:
        return []
    try:
        with urllib.request.urlopen(urllib.request.Request(G + '?pageSize=300', headers={'x-goog-api-key': key}), timeout=15) as r:
            names = [m['name'].split('/')[-1] for m in json.loads(r.read())['models'] if 'generateContent' in m.get('supportedGenerationMethods', [])]
        with _lock:
            b = _book(); b['models'] = {'day': _day(), 'k': b['k'], 'names': names}; write_json(FILE, b)
        return names
    except (OSError, ValueError, KeyError):
        return c.get('names', [])


WRITES = lambda n: re.match(r'(gemini|gemma)-', n) and not re.search(r'tts|image|banana|audio|live|transcribe|robotics|computer-use|embedding|omni|latest|customtools|decision', n)


def check_free():
    """one tiny request to every writing model not known yet: Google answers at once whether it is free for this key."""
    if _busy['on']:
        return
    b = _book(); todo = [n for n in catalogue() if WRITES(n) and b['m'].get(n, {}).get('free') is None]; key = config.load()['GEMINI_API_KEY']; _busy.update(on=True, done=0, of=len(todo))

    def go():
        from concurrent.futures import ThreadPoolExecutor

        def one(n):
            try:
                with urllib.request.urlopen(urllib.request.Request(f'{G}/{n}:generateContent', json.dumps({'contents': [{'parts': [{'text': 'Hi'}]}], 'generationConfig': {'maxOutputTokens': 8}}).encode(), {'x-goog-api-key': key, 'Content-Type': 'application/json'}), timeout=25) as r:
                    r.read()
                used(n)
            except urllib.error.HTTPError as e:
                refused(n, e.code, e.read().decode('utf-8', 'replace'))
                if e.code in (400, 403, 404):
                    _put(n, free=False, limit=0)
            except (OSError, ValueError):
                pass
            _busy['done'] += 1
        try:
            with ThreadPoolExecutor(5) as ex:
                list(ex.map(one, todo))
        finally:
            _busy['on'] = False
    threading.Thread(target=go, daemon=True).start()


# ---------------------------------------------------------------- the page
def card(now=False):
    from . import agy, voice_gemini
    key = bool(config.load()['GEMINI_API_KEY']); b = _book(); lim = read_json(voice_gemini.LIMIT, {}); names = catalogue(not now) if key else []                    # first what is known, at once; the page then asks again with now
    if now:
        look()

    def r(m):
        x = row(m, b)
        if JOB.get(m) in ('voice', 'plain') and lim.get('k') == b['k'] and float(lim.get(m) or 0) > time.time():      # found out by the voice itself, perhaps before this page existed
            x.update(out=True, left=0, used=x['limit'] or x['used'])
        return x
    V = [r(m) for m, j in JOB.items() if j == 'voice']; seen = [m for m in b['m'] if m not in JOB]; text = [r(m) for m in dict.fromkeys([*(n for n in names if WRITES(n)), *(m for m in seen if WRITES(m))])]
    ig = vault.info('instagram') or {}
    return {'key': key, 'reset': reset(), 'agy': agy.status(30 if now else 10 ** 9), 'voice': V, 'voice_left': sum(x['left'] or 0 for x in V), 'voice_all': sum(x['limit'] or 0 for x in V), 'plain': [r(m) for m, j in JOB.items() if j == 'plain'], 'ears': [r(m) for m, j in JOB.items() if j == 'ears'],
            'free': sorted((x for x in text if x['free']), key=lambda x: -x['used']), 'paid': [x['model'] for x in text if x['free'] is False], 'unknown': [x['model'] for x in text if x['free'] is None], 'checking': dict(_busy),
            'instagram': ig.get('quota'), 'mine': public(), 'services': {k: {'name': v[0], 'site': v[2]} for k, v in SERVICES.items()}}


def mains():
    """Antigravity and Google in the same words as the other services (no request)."""
    from . import agy
    s = short(); back = agy.empty(); key = config.load()['GEMINI_API_KEY']; bad = config.refused(); ai = agy.ready()
    return [{'name': 'Antigravity', 'state': 'none' if not ai else 'rest' if back else 'ok', 'text': 'nobody is signed in' if not ai else 'used up for now' if back else f'{s["ai"]}% left' if s['ai'] is not None else 'ready', 'until': back or 0, 'for': 'Stories, scenes and checking'},
            {'name': 'Google Gemini', 'state': 'bad' if bad else 'none' if not key else 'ok', 'text': 'the key is refused' if bad else 'no key' if not key else f'{s["voice"]} recordings left today' if s['voice'] else 'its voice is used up for today', 'until': 0, 'for': 'The narrator, listening, photos'}]


def short():
    """two words for the corner of the page, from what is known already (no request)."""
    from . import agy, voice_gemini
    book = read_json(agy._book(), None) or {}; a = agy.fresh((book.get('accounts') or {}).get(book.get('now')) or {}); L = [a[k]['left'] for k in ('week', 'hours') if isinstance(a.get(k), dict)]; b = _book(); lim = read_json(voice_gemini.LIMIT, {})
    V = [0 if lim.get('k') == b['k'] and float(lim.get(m) or 0) > time.time() else row(m, b)['left'] or 0 for m, j in JOB.items() if j == 'voice']
    return {'ai': round(min(L) * 100) if L else None, 'voice': sum(V) if config.load()['GEMINI_API_KEY'] else None}
