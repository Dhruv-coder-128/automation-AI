"""Settings: defaults < .env < config.local.json (both gitignored). Secrets are never returned in plaintext.
A Gemini key that Google refuses (deleted, or its project was) counts as "no key" everywhere, so videos go on with what this PC has; see refused()."""
import os, re, time, urllib.error, urllib.request
from . import paths
from .util import read_json, sha, write_json

DEFAULTS = {
    'LLM_PROVIDER': 'antigravity', 'ANTIGRAVITY_MODEL': 'gemini-4-hydrogen-high', 'ANTIGRAVITY_FAST_MODEL': 'gemini-4-hydrogen-medium', 'ANTIGRAVITY_WRITER_MODEL': 'gemini-helium-medium',
    'GEMINI_API_KEY': '', 'GEMINI_MODEL': '', 'GEMINI_FAST_MODEL': 'gemini-3.5-flash-lite', 'ANTHROPIC_API_KEY': '', 'ANTHROPIC_MODEL': '',
    'OPENAI_API_KEY': '', 'OPENAI_BASE_URL': 'https://openrouter.ai/api/v1', 'OPENAI_MODEL': '',
    'OLLAMA_URL': 'http://127.0.0.1:11434', 'OLLAMA_MODEL': '', 'POLLINATIONS_KEY': '', 'GOOGLE_TTS_KEY': '', 'AI_IMAGES': 'off', 'CONTACT_URL': '',
    'LMSTUDIO_URL': 'http://127.0.0.1:1234/v1', 'LMSTUDIO_MODEL': '', 'LLM_FALLBACK': 'free',
}
SECRET = lambda k: k.endswith('_KEY')
MASK = '********'


def _env_file():
    out = {}
    p = paths.V2 / '.env'
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                out[k.strip()] = v.strip().strip('"\'')
    return out


def load(whole=False):
    cfg = dict(DEFAULTS)
    for src in ({k: v for k, v in os.environ.items() if k in DEFAULTS}, _env_file(), read_json(paths.V2 / 'config.local.json', {})):
        cfg.update({k: v for k, v in src.items() if k in DEFAULTS and v})
    if not whole and cfg['GEMINI_API_KEY'] and _dead().get('k') == sha(cfg['GEMINI_API_KEY'])[:12]:
        cfg['GEMINI_API_KEY'] = ''
    return cfg


def _dead():
    return read_json(paths.DATA / 'key_refused.json', {}) or {}


def refused():
    """since when Google refuses the saved key, or 0."""
    k = load(True)['GEMINI_API_KEY']; d = _dead(); return d.get('at', 0) if k and d.get('k') == sha(k)[:12] else 0


def ask_google(key):
    """'ok', 'refused' or 'unknown' (no internet, Google busy). Costs nothing: it only asks for the list of models."""
    try:
        with urllib.request.urlopen(urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models?pageSize=1', headers={'x-goog-api-key': key}), timeout=15):
            return 'ok'
    except urllib.error.HTTPError as e:
        return 'refused' if e.code in (400, 401, 403) and re.search(r'API.?key|API_KEY|PERMISSION_DENIED|project', e.read().decode('utf-8', 'replace'), re.I) else 'unknown'
    except (OSError, ValueError):
        return 'unknown'


def recheck():
    """is the saved key still good? Remembers a refused one, forgets it when Google takes it again -> True when it just came back."""
    k = load(True)['GEMINI_API_KEY']; was = refused(); f = paths.DATA / 'key_refused.json'
    if not k:
        return False
    s = ask_google(k)
    if s == 'refused' and not was:
        write_json(f, {'k': sha(k)[:12], 'at': time.time()})
    if s == 'ok' and was:
        f.unlink(missing_ok=True); return True
    return False


def masked():
    return {k: (MASK if SECRET(k) and v else v) for k, v in load().items()}


def save(changes: dict):
    new = str(changes.get('GEMINI_API_KEY') or '').strip().strip('"\'')
    if new and new != MASK:
        changes = {**changes, 'GEMINI_API_KEY': new}
        if ask_google(new) == 'refused':
            raise ValueError('Google does not accept this key. Copy it again as a whole from aistudio.google.com/apikey, or make a new one there')
    cur = read_json(paths.V2 / 'config.local.json', {})
    for k, v in changes.items():
        if k in DEFAULTS and v != MASK:
            cur[k] = str(v).strip()
    write_json(paths.V2 / 'config.local.json', cur)
