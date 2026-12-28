"""Google's Antigravity command line tool as a plain writer: small requests, and how much of the free quota is left.

A normal call of `agy` sends its whole toolbox along (tools, skills, rules, MCP servers of this PC): about 20,000 tokens before our own
words begin. The two agents below have none of that (`excludeDefaultComponents`, a documented setting), so a call costs only what we
ask. They live in a home folder of their own in data/agy: the settings of the user's Antigravity are never read or changed. The sign-in
is the one Windows keeps for Antigravity; we never see or store it, only the name of the account and the numbers of `agy usage`."""
import datetime, json, os, re, shutil, subprocess, threading, time
from pathlib import Path
from . import paths
from .util import read_json, write_json

AGENTS = {
    'words': '---\nname: words\ndescription: Plain text completion, no tools.\ntools: []\nexcludeDefaultComponents: true\n---\nAnswer the request with the answer only.\n',
    'eyes': '---\nname: eyes\ndescription: Looks at the named image files and answers.\ntools: [view_file]\nexcludeDefaultComponents: true\n---\nOpen every named image file with view_file first, then answer the request with the answer only.\n'}
_lock = threading.Lock(); KEEP = 2 * 86400
SPENT = r'quota|429|exhaust|rate.?limit|limit reached|out of .*credits'


def exe():
    return shutil.which('agy')


def home():
    h = paths.DATA / 'agy'; d = h / '.gemini' / 'config' / 'agents'
    with _lock:
        d.mkdir(parents=True, exist_ok=True)
        for n, t in AGENTS.items():
            f = d / f'{n}.md'
            if not f.exists() or f.read_text(encoding='utf-8') != t:
                f.write_text(t, encoding='utf-8')
    return h


def env():
    h = home(); sign = '.gemini/antigravity-unified-session'            # an empty file: Antigravity's own mark that its programs share one sign-in, kept by Windows. Without it agy looks in the old place and finds nobody
    try:
        (h / sign).touch() if (Path.home() / sign).exists() else (h / sign).unlink(missing_ok=True)
    except OSError:
        pass
    h = str(h); return {**os.environ, 'USERPROFILE': h, 'HOME': h}


def tidy():
    """agy keeps every request on disk: forget those older than two days."""
    base = paths.DATA / 'agy' / '.gemini' / 'antigravity-cli'
    for d in ('brain', 'conversations', 'implicit', 'log', 'crashes', 'media_cas'):
        for f in (base / d).glob('*') if (base / d).is_dir() else ():
            try:
                if time.time() - f.stat().st_mtime > KEEP:
                    shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink()
            except OSError:
                pass


# ------------------------------------------------------------------ how much is left
def _book():
    return paths.DATA / 'agy_accounts.json'


def _when(s):
    try:
        return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).timestamp()
    except ValueError:
        return 0


def _run(*a):
    return subprocess.run([exe(), *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=40, env=env(),
                          stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def who():
    """the account that is signed in, or ''. Asked before a request: agy without a sign-in would open a page of Google in the browser by itself."""
    m = re.search(r'Signed in as (\S+@\S+)', _run('login', '--status').stdout or ''); return m[1] if m else ''


_ok = {'at': 0}


def ready():
    if time.time() - _ok['at'] < 60:
        return True
    try:
        name = who()
    except (OSError, subprocess.TimeoutExpired):
        return True                                                    # no answer is no reason to give up: the request itself will tell
    if not name:
        return False
    _ok['at'] = time.time()
    if name != (read_json(_book(), None) or {}).get('now'):            # changed here or in the Antigravity program: other numbers count now
        refresh()
    return True


def refresh():
    """ask agy who is signed in and what is left; every account seen on this PC is remembered with its last numbers."""
    book = read_json(_book(), None) or {'now': '', 'accounts': {}}
    if not exe():
        return book
    tidy()
    try:
        name = book['now'] = who()
        if name:
            data = json.loads(_run('usage', '--json').stdout)['command']['data']; left = {}
            for g in data.get('groups') or []:
                if 'gemini' in g.get('name', '').lower():
                    for b in g.get('buckets') or []:
                        left['week' if b.get('window') == 'weekly' else 'hours'] = {'left': max(0, min(1, float(b.get('remaining_fraction') or 0))), 'reset': _when(b.get('reset_time'))}
            book['accounts'][name] = {'seen': time.time(), **left}
        book['checked'] = time.time(); book.pop('error', None)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        book['error'] = f'{type(e).__name__}'; book['checked'] = time.time()
    with _lock:
        write_json(_book(), book)
    return book


def fresh(a, now=None):
    """the numbers of an account as they are by now: a limit whose reset time has passed is full again."""
    now = now or time.time(); return {**a, **{k: ({'left': 1, 'reset': 0} if a[k].get('reset') and a[k]['reset'] < now else a[k]) for k in ('week', 'hours') if isinstance(a.get(k), dict)}}


def status(max_age=60):
    book = read_json(_book(), None) or {}
    if time.time() - book.get('checked', 0) > max_age:
        book = refresh()
    rows = [{'name': n, 'now': n == book.get('now'), **fresh(a)} for n, a in (book.get('accounts') or {}).items()]
    return {'installed': bool(exe()), 'signed_in': bool(book.get('now')), 'accounts': sorted(rows, key=lambda r: not r['now']), 'today': spent(), 'error': book.get('error')}


def empty():
    """when the free quota of the signed-in account comes back, if it is used up right now; else 0. Reads only what is already known."""
    book = read_json(_book(), None) or {}; a = fresh((book.get('accounts') or {}).get(book.get('now')) or {})
    return max([a[k]['reset'] for k in ('week', 'hours') if isinstance(a.get(k), dict) and a[k]['left'] <= 0.001 and a[k]['reset'] > time.time()] or [0])


def low():
    """little of the free amount is left: nothing expensive now, so that the other videos of the day still get theirs. Unknown numbers count as enough."""
    book = read_json(_book(), None) or {}; a = fresh((book.get('accounts') or {}).get(book.get('now')) or {})
    return any(isinstance(a.get(k), dict) and a[k].get('left', 1) < least for k, least in (('hours', .25), ('week', .1)))


# ------------------------------------------------------------------ what we use
def note(stage, usage):
    """tokens by day and step: Settings shows today's sum."""
    try:
        n = int((usage or {}).get('total_tokens') or 0)
        with _lock:
            f = paths.DATA / 'agy_use.json'; use = read_json(f, None) or {}; day = use.setdefault(time.strftime('%Y-%m-%d'), {}); x = day.setdefault(stage or 'llm', [0, 0]); x[0] += 1; x[1] += n
            write_json(f, dict(sorted(use.items())[-30:]))
    except (OSError, ValueError, TypeError):
        pass


def spent():
    day = (read_json(paths.DATA / 'agy_use.json', None) or {}).get(time.strftime('%Y-%m-%d')) or {}
    return {'calls': sum(x[0] for x in day.values()), 'tokens': sum(x[1] for x in day.values())}


_sign = {'p': None, 'link': '', 'from': '', 'at': 0}


def switch():
    """starts Google's own sign-in in the browser. We only start it: account and password stay between the user and Google, and until it is done the old account stays."""
    if not exe():
        raise ValueError('Antigravity is not installed on this PC')
    stop(); p = subprocess.Popen([exe(), 'login'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    _sign.update(p=p, link='', at=time.time(), **{'from': (read_json(_book(), None) or {}).get('now', '')})

    def listen():
        for line in p.stdout:
            m = re.search(r'https://accounts\.google\.com/\S+', line)
            if m and _sign['p'] is p:
                _sign['link'] = m[0]
    threading.Thread(target=listen, daemon=True).start(); return {'ok': True}


def stop():
    p = _sign['p']; _sign['p'] = None
    if p and p.poll() is None:
        p.kill()


def switching():
    """waiting, done (with the account) or ended without a change."""
    p = _sign['p']
    if not p:
        return {'state': 'none'}
    if p.poll() is None:
        if time.time() - _sign['at'] < 300:
            return {'state': 'waiting', 'link': _sign['link']}
        stop(); return {'state': 'late'}
    _sign['p'] = None; _ok['at'] = 0; b = refresh()
    return {'state': 'done' if p.returncode == 0 and b.get('now') else 'failed', 'name': b.get('now', ''), 'same': b.get('now') == _sign['from']}
