"""Settings: defaults < .env < config.local.json (both gitignored). Secrets are never returned in plaintext."""
import os
from . import paths
from .util import read_json, write_json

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


def load():
    cfg = dict(DEFAULTS)
    for src in ({k: v for k, v in os.environ.items() if k in DEFAULTS}, _env_file(), read_json(paths.V2 / 'config.local.json', {})):
        cfg.update({k: v for k, v in src.items() if k in DEFAULTS and v})
    return cfg


def masked():
    return {k: (MASK if SECRET(k) and v else v) for k, v in load().items()}


def save(changes: dict):
    cur = read_json(paths.V2 / 'config.local.json', {})
    for k, v in changes.items():
        if k in DEFAULTS and v != MASK:
            cur[k] = str(v).strip()
    write_json(paths.V2 / 'config.local.json', cur)
