"""Pluggable LLM layer. Providers: antigravity (agy CLI, no key), gemini, anthropic, openai-compatible, ollama.
'free' is all the free services of the user together (pool.py). Every provider does text and (where it can) vision. Retries with backoff+jitter on 429/5xx. Never invents output."""
import base64, contextlib, json, mimetypes, re, shutil, subprocess, tempfile, time, urllib.error, urllib.request
from pathlib import Path
from . import agy, config, limits, live, pool
from .util import backoff, log, run_tree


class LLMError(RuntimeError):
    def __init__(self, msg, retry=False):
        super().__init__(msg); self.retry = retry


def _http(url, body=None, headers=None, timeout=300):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None,
                                 {'Content-Type': 'application/json', 'User-Agent': 'video-studio/2.0', **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read()); limits.used(limits.model_of(url)); return d
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors='replace'); limits.refused(limits.model_of(url), e.code, msg)
        raise LLMError(f'HTTP {e.code}: {msg[:300]}', retry=e.code == 429 or e.code >= 500)
    except (urllib.error.URLError, TimeoutError) as e:
        raise LLMError(f'network: {e}', retry=True)


def _b64(p):
    return base64.b64encode(Path(p).read_bytes()).decode(), mimetypes.guess_type(str(p))[0] or 'image/jpeg'


def _agy(prompt, images, model, cfg, timeout, stage='llm'):
    exe = shutil.which('agy')
    if not exe:
        raise LLMError('Antigravity CLI `agy` not found on PATH')
    if not agy.ready():
        raise LLMError('nobody is signed in to Antigravity (Settings > Change account)')
    back = agy.empty()
    if back:                                                           # known to be used up: do not even ask, the next free provider takes over at once
        raise LLMError('Antigravity quota is used up until ' + time.strftime('%d %b %H:%M', time.localtime(back)))
    timeout = min(timeout, 300 if images else 600)                     # a normal reply takes seconds to two minutes
    for small in (True, False):                                        # the bare agent first (see agy.py); the full toolbox only if this version of agy does not know it
        with tempfile.TemporaryDirectory(prefix='vs_llm_', ignore_cleanup_errors=True) as d:       # empty workspace: the agent can see nothing of yours
            names = []
            for i, img in enumerate(images):
                n = f'image_{i + 1}{Path(img).suffix}'; shutil.copy(img, Path(d) / n); names.append((Path(d).resolve() / n).as_posix())
            head = '' if small else 'You are being used as a plain completion engine. Do not create or edit files, do not run commands, do not browse. Reply with the answer only.\n'
            if names:
                head += f'First view these image files, then answer: {", ".join(names)}\n'
            msg = json.dumps({'event': 'user', 'message': {'content': head + '\n' + prompt}}, ensure_ascii=False) + '\n'
            try:
                r = run_tree([exe, '-p', '', '--input-format', 'stream-json', '--output-format', 'stream-json', '--model', model, '--disable-slash-commands', *(['--agent', 'eyes' if names else 'words'] if small else [])],
                             msg, timeout, cwd=d, env=agy.env() if small else None)
            except subprocess.TimeoutExpired:
                raise LLMError(f'agy timed out after {timeout}s', retry=True)
        why = f'agy stopped without an answer (code {r.returncode}): {(r.stderr or "").strip()[-200:] or "no message"}'
        for line in reversed(r.stdout.splitlines()):
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get('event') == 'result':
                res = ev['result']; agy.note(stage, res.get('usage'))
                if res.get('status') == 'SUCCESS' and res.get('response', '').strip():
                    return res['response']
                why = f'agy: {res.get("error") or res.get("status")}'; small = False; break          # it knows the agent, so the big call would not help
        if re.search(agy.SPENT, why, re.I):
            try:
                agy.refresh()                                          # remember when it comes back
            except Exception:
                pass
            raise LLMError(why)
        if not small:
            break
    raise LLMError(why, retry=True)


def _gemini(prompt, images, model, cfg, timeout):
    key = cfg['GEMINI_API_KEY']
    if not key:
        raise LLMError('GEMINI_API_KEY missing')
    if not model:
        model = gemini_models(key)[0]
    parts = [{'inline_data': {'mime_type': m, 'data': d}} for d, m in map(_b64, images)] + [{'text': prompt}]
    r = _http(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
              {'contents': [{'parts': parts}]}, {'x-goog-api-key': key}, timeout)
    return ''.join(p.get('text', '') for p in r['candidates'][0]['content']['parts'])


def gemini_models(key):
    """Ask the API which models exist instead of hardcoding IDs. Newest 'flash' first."""
    ms = [m['name'].split('/')[-1] for m in _http('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', headers={'x-goog-api-key': key})['models']
          if 'generateContent' in m.get('supportedGenerationMethods', [])]
    flash = sorted((m for m in ms if re.fullmatch(r'gemini-[\d.]+-flash', m)), reverse=True)
    return flash + [m for m in ms if m not in flash]


def _anthropic(prompt, images, model, cfg, timeout):
    key = cfg['ANTHROPIC_API_KEY']
    if not key:
        raise LLMError('ANTHROPIC_API_KEY missing')
    h = {'x-api-key': key, 'anthropic-version': '2023-06-01'}
    if not model:
        model = _http('https://api.anthropic.com/v1/models', headers=h)['data'][0]['id']
    content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': m, 'data': d}} for d, m in map(_b64, images)] + [{'type': 'text', 'text': prompt}]
    r = _http('https://api.anthropic.com/v1/messages', {'model': model, 'max_tokens': 16000, 'messages': [{'role': 'user', 'content': content}]}, h, timeout)
    return ''.join(b.get('text', '') for b in r['content'])


def _openai(prompt, images, model, cfg, timeout):
    if not cfg['OPENAI_API_KEY'] or not model:
        raise LLMError('OPENAI_API_KEY / OPENAI_MODEL missing')
    content = [{'type': 'text', 'text': prompt}] + [{'type': 'image_url', 'image_url': {'url': f'data:{m};base64,{d}'}} for d, m in map(_b64, images)]
    r = _http(cfg['OPENAI_BASE_URL'].rstrip('/') + '/chat/completions', {'model': model, 'messages': [{'role': 'user', 'content': content}]},
              {'Authorization': f'Bearer {cfg["OPENAI_API_KEY"]}'}, timeout)
    return r['choices'][0]['message']['content']


def _ollama(prompt, images, model, cfg, timeout):
    if not model:
        tags = _http(cfg['OLLAMA_URL'].rstrip('/') + '/api/tags', timeout=10)['models']
        if not tags:
            raise LLMError('Ollama has no models pulled')
        model = tags[0]['name']
    r = _http(cfg['OLLAMA_URL'].rstrip('/') + '/api/generate', {'model': model, 'prompt': prompt, 'stream': False, 'images': [_b64(i)[0] for i in images]}, timeout=timeout)
    return r['response']


def lms_exe():
    p = Path.home() / '.lmstudio' / 'bin' / ('lms.exe' if __import__('os').name == 'nt' else 'lms')
    return str(p) if p.exists() else shutil.which('lms')


def _lmstudio(prompt, images, model, cfg, timeout):
    """local model in LM Studio: no quota, no key, works offline. The server is started on demand."""
    base = cfg['LMSTUDIO_URL'].rstrip('/')
    try:
        ms = _http(base + '/models', timeout=5)['data']
    except LLMError:
        if not lms_exe():
            raise LLMError('LM Studio is not installed')
        subprocess.run([lms_exe(), 'server', 'start'], capture_output=True, timeout=90)
        ms = _http(base + '/models', timeout=30)['data']
    model = model or next((m['id'] for m in ms if 'embed' not in m['id']), None)
    if not model:
        raise LLMError('LM Studio has no chat model downloaded')
    content = [{'type': 'text', 'text': prompt}] + [{'type': 'image_url', 'image_url': {'url': f'data:{m};base64,{d}'}} for d, m in map(_b64, images)]
    r = _http(base + '/chat/completions', {'model': model, 'messages': [{'role': 'user', 'content': content if images else prompt}], 'temperature': .7, 'max_tokens': 8000}, timeout=420 if images else max(timeout, 1500))
    text = r['choices'][0]['message']['content'] or ''
    return re.sub(r'<think>.*?</think>', '', text, flags=re.S)


PROVIDERS = {
    'antigravity': (_agy, 'ANTIGRAVITY_MODEL', 'ANTIGRAVITY_FAST_MODEL'), 'gemini': (_gemini, 'GEMINI_MODEL', 'GEMINI_FAST_MODEL'),
    'anthropic': (_anthropic, 'ANTHROPIC_MODEL', 'ANTHROPIC_MODEL'), 'openai': (_openai, 'OPENAI_MODEL', 'OPENAI_MODEL'), 'ollama': (_ollama, 'OLLAMA_MODEL', 'OLLAMA_MODEL'),
    'lmstudio': (_lmstudio, 'LMSTUDIO_MODEL', 'LMSTUDIO_MODEL'), 'free': (lambda prompt, images, model, cfg, timeout, stage='llm': pool.ask(prompt, images, timeout, stage), 'LLM_PROVIDER', 'LLM_PROVIDER'),
}
SAY = {'antigravity': 'Antigravity', 'gemini': 'Google', 'anthropic': 'Anthropic', 'openai': 'OpenAI', 'ollama': 'Ollama on this PC', 'lmstudio': 'LM Studio on this PC'}


def provider_name():
    return config.load()['LLM_PROVIDER']


def available():
    cfg = config.load()
    return {'antigravity': bool(shutil.which('agy')), 'gemini': bool(cfg['GEMINI_API_KEY']), 'anthropic': bool(cfg['ANTHROPIC_API_KEY']),
            'openai': bool(cfg['OPENAI_API_KEY'] and cfg['OPENAI_MODEL']), 'ollama': bool(shutil.which('ollama')), 'lmstudio': bool(lms_exe()), 'free': pool.ready(), 'offline': True}


FREE_CHAIN = ['antigravity', 'gemini', 'free', 'lmstudio', 'ollama']     # automatic fallback only ever goes to free providers
_dead = {}                                                        # provider -> reason, skipped for the rest of this run


def chain():
    cfg = config.load(); first = cfg['LLM_PROVIDER']; av = available()
    order = [first] + ([p for p in FREE_CHAIN if p != first and av.get(p)] if cfg['LLM_FALLBACK'] != 'off' and first != 'offline' else [])
    order = [p for p in order if p in PROVIDERS]
    if 'free' in order and pool.settings()['when'] == 'first':
        order = ['free', *(p for p in order if p != 'free')]
    if cfg['LLM_FALLBACK'] != 'off' and first != 'offline':                       # the user's own free models (Settings > Free limits)
        order = order[:1] + ['own:' + m['id'] for m in limits.helpers('first')] + order[1:] + ['own:' + m['id'] for m in limits.helpers('after')]
    return order


def _own(id_):
    m = next(x for x in limits.mine() if x['id'] == id_); return lambda prompt, images, model, cfg, timeout: limits.ask(m, prompt, images, min(timeout, 400))


def complete(prompt, images=(), fast=False, timeout=900, stage='llm', prefer=None):
    """fast: small quick model. fast='writer': the best storyteller. prefer: try this free provider first (e.g. gemini for looking at photos)."""
    cfg = config.load(); names = chain()
    if prefer and names and prefer in FREE_CHAIN and cfg['LLM_FALLBACK'] != 'off' and available().get(prefer):
        names = [prefer] + [n for n in names if n != prefer]
    if 'free' in names and stage in pool.LIGHT and not images and pool.settings()['when'] == 'small' and not pool.failed():       # small jobs do not need Antigravity
        names = ['free'] + [n for n in names if n != 'free']
    if not names:
        raise LLMError(f'no LLM in provider "{cfg["LLM_PROVIDER"]}"')
    errors = []
    for name in [n for n in names if n not in _dead] or names[-1:]:
        fn, big, small = PROVIDERS[name] if name in PROVIDERS else (_own(name[4:]), 'LLM_PROVIDER', 'LLM_PROVIDER')
        model = cfg['ANTIGRAVITY_WRITER_MODEL' if fast == 'writer' and name == 'antigravity' else small if fast is True else big]

        def go():
            with live.doing(SAY[name], model or 'its newest model', stage, .15) if name in SAY else contextlib.nullcontext():
                return fn(prompt, list(images), model, cfg, timeout, **({'stage': stage} if name in ('antigravity', 'free') else {}))
        try:
            return backoff(go, tries=2 if len(names) > 1 else 4, base=5,
                           retry_on=lambda e: getattr(e, 'retry', False), on_retry=lambda e, s: log(f'{name}: {e} - retry in {s:.0f}s', stage, 'warn'))
        except Exception as e:
            errors.append(f'{name}: {e}')
            if name != 'free' and re.search(r'quota|429|exhaust|limit|login|not found|missing|not installed', str(e), re.I):
                _dead[name] = str(e)
            log(f'{name} unavailable ({str(e)[:140]}), trying the next free provider', stage, 'warn')
    raise LLMError('no free AI provider answered. ' + ' | '.join(errors)[:600])


def extract_json(text):
    """First balanced JSON object/array in a reply, tolerating code fences and chatter."""
    t = re.sub(r'```(?:json)?', '', text)
    dec = json.JSONDecoder()
    for m in re.finditer(r'[\{\[]', t):
        try:
            return dec.raw_decode(t[m.start():])[0]
        except ValueError:
            continue
    raise ValueError('no JSON in model reply')


def complete_json(prompt, validate=lambda d: d, images=(), fast=False, stage='llm', repairs=2, prefer=None):
    """Ask, parse, validate; on failure show the model its error and ask again."""
    ask = prompt; pool.begin(); i = more = 0
    while True:
        reply = complete(ask, images, fast, stage=stage, prefer=prefer)
        try:
            out = validate(extract_json(reply)); pool.judged(True); return out
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            if pool.judged(False) and more < 3:                                  # one of the free services: another model answers next time, and this try does not count
                more += 1
            else:
                i += 1
            if i > repairs:
                raise LLMError(f'model reply failed validation: {e}')
            log(f'invalid reply ({str(e)[:160]}), asking again', stage, 'warn')
            ask = f'{prompt}\n\nYour previous reply was rejected: {str(e)[:500]}\nReturn corrected JSON only.'
