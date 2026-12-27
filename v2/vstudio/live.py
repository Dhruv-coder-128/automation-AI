"""Which AI is asked right now, and what the last answers were. Videos are made in a process of their own, so this goes through small files:
one per running request (gone when it is answered) and one list of the last answers. Showing it is never worth a failed video."""
import contextlib, json, os, re, threading, time
from . import paths
from .util import read_json

WHERE = paths.DATA / 'live'
KEYLIKE = re.compile(r'(AIza|gsk_|sk-|nvapi-|Bearer )[\w\-.]{8,}')
_n = [0]


def clean(text, n=170):
    """an error message without anything that looks like a key."""
    return KEYLIKE.sub('(key)', re.sub(r'\s+', ' ', str(text)))[:n]


def note(service, model, job, ok, began, why=''):
    try:
        WHERE.mkdir(parents=True, exist_ok=True)
        with open(WHERE / 'last.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps({'service': service, 'model': model, 'job': job, 'ok': ok, 'at': round(time.time()), 'secs': round(time.time() - began, 1), 'why': clean(why)}, ensure_ascii=False) + '\n')
    except OSError:
        pass


@contextlib.contextmanager
def doing(service, model, job, least=0):
    """least: a failure quicker than this was known before asking (used up until ...), so it is not an answer."""
    _n[0] += 1; began = time.time(); f = WHERE / f'{os.getpid()}_{threading.get_ident()}_{_n[0]}.json'
    try:
        WHERE.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps({'service': service, 'model': model, 'job': job, 'at': began}), encoding='utf-8')
    except OSError:
        pass
    try:
        yield
    except BaseException as e:
        if time.time() - began >= least:
            note(service, model, job, False, began, e)
        raise
    else:
        note(service, model, job, True, began)
    finally:
        with contextlib.suppress(OSError):
            f.unlink(missing_ok=True)


def card(n=12):
    now = []
    for f in WHERE.glob('*_*.json'):
        d = read_json(f, None)
        if d and time.time() - d.get('at', 0) < 1500:
            now.append({**d, 'secs': round(time.time() - d['at'])})
        elif d or time.time() - _age(f) > 60:                           # its program was closed in the middle
            with contextlib.suppress(OSError):
                f.unlink()
    last = []
    try:
        f = WHERE / 'last.jsonl'; L = f.read_text(encoding='utf-8').splitlines()
        if len(L) > 600 and not now:
            f.write_text('\n'.join(L[-200:]) + '\n', encoding='utf-8')
        for x in L[-n:]:
            with contextlib.suppress(ValueError):
                last.append(json.loads(x))
    except OSError:
        pass
    return {'now': sorted(now, key=lambda d: d['at']), 'last': last[::-1]}


def _age(f):
    try:
        return f.stat().st_mtime
    except OSError:
        return time.time()
