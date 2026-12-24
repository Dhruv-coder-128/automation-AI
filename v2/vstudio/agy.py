"""Google's Antigravity command line tool as a plain writer: small requests, and how much of the free quota is left.

A normal call of `agy` sends its whole toolbox along (tools, skills, rules, MCP servers of this PC): about 20,000 tokens before our own
words begin. The two agents below have none of that (`excludeDefaultComponents`, a documented setting), so a call costs only what we
ask. They live in a home folder of their own in data/agy: the settings of the user's Antigravity are never read or changed. The sign-in
is the one Windows keeps for Antigravity; we never see or store it, only the name of the account and the numbers of `agy usage`."""
import datetime, json, os, re, shutil, subprocess, threading, time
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
    h = str(home()); return {**os.environ, 'USERPROFILE': h, 'HOME': h}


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


def refresh():
    """ask agy who is signed in and what is left; every account seen on this PC is remembered with its last numbers."""
    book = read_json(_book(), None) or {'now': '', 'accounts': {}}
    if not exe():
        return book
    tidy()
    try:
        who = re.search(r'Signed in as (\S+@\S+)', _run('login', '--status').stdout or ''); book['now'] = who[1] if who else ''
        if who:
            data = json.loads(_run('usage', '--json').stdout)['command']['data']; left = {}
            for g in data.get('groups') or []:
                if 'gemini' in g.get('name', '').lower():
                    for b in g.get('buckets') or []:
                        left['week' if b.get('window') == 'weekly' else 'hours'] = {'left': max(0, min(1, float(b.get('remaining_fraction') or 0))), 'reset': _when(b.get('reset_time'))}
            book['accounts'][who[1]] = {'seen': time.time(), **left}
        book['checked'] = time.time(); book.pop('error', None)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        book['error'] = f'{type(e).__name__}'; book['checked'] = time.time()
    with _lock:
        write_json(_book(), book)
    return book


def fresh(a, now=None):
    """the numbers of an account as they are by now: a limit whose reset time has passed is full again."""
    now = now or time.time(); return {**a, **{k: ({'left': 1, 'reset': 0} if a[k].get('reset') and a[k]['reset'] < now else a[k]) for k in ('week', 'hours') if isinstance(a.get(k), dict)}}


def status(max_age=300):
    book = read_json(_book(), None) or {}
    if time.time() - book.get('checked', 0) > max_age:
        book = refresh()
    rows = [{'name': n, 'now': n == book.get('now'), **fresh(a)} for n, a in (book.get('accounts') or {}).items()]
    return {'installed': bool(exe()), 'signed_in': bool(book.get('now')), 'accounts': sorted(rows, key=lambda r: not r['now']), 'today': spent(), 'error': book.get('error')}


def empty():
    """when the free quota of the signed-in account comes back, if it is used up right now; else 0. Reads only what is already known."""
    book = read_json(_book(), None) or {}; a = fresh((book.get('accounts') or {}).get(book.get('now')) or {})
    return max([a[k]['reset'] for k in ('week', 'hours') if isinstance(a.get(k), dict) and a[k]['left'] <= 0.001 and a[k]['reset'] > time.time()] or [0])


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


def switch():
    """a window in which the user signs in to Antigravity with an account of their choice. We only open it: account and password stay between the user and Google."""
    if os.name != 'nt' or not exe():
        raise ValueError('Open a terminal and run: agy logout, then agy login')
    f = paths.DATA / 'agy' / 'switch.cmd'; home()
    f.write_text(f'@echo off\r\ntitle Antigravity account\r\necho Choose your Google account in the browser window that opens now.\r\necho.\r\n"{exe()}" logout\r\n"{exe()}" login\r\necho.\r\necho Done. You can close this window.\r\ntimeout /t 8 >nul\r\n', encoding='utf-8')
    subprocess.Popen(['cmd', '/c', str(f)], creationflags=subprocess.CREATE_NEW_CONSOLE); (read_json(_book(), None) or {}) and write_json(_book(), {**read_json(_book()), 'checked': 0})
    return {'ok': True}
