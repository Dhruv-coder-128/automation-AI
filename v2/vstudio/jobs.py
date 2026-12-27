"""Persistent job queue (SQLite). A job that needs Google's voice while it is used up is 'waiting' and goes on by itself at its `resume` time. One worker makes videos, a second one uploads, both run `python -m vstudio ...` subprocesses, so Cancel kills the whole tree."""
import ctypes, json, os, re, signal, sqlite3, subprocess, threading, time, uuid
from . import paths

_lock = threading.RLock()
_wake = threading.Event()
_procs = {}
WAIT = 77                                                  # exit code of a job that waits for the voice
AGAIN = (4, 10, 25, 60, 120, 240)                          # minutes until the next try when Google does not answer
REPEAT = ('build', 'check', 'render', 'dub')              # these go on where they stopped, so they may simply be started again
_hold = threading.Event()                                  # set while the studio restarts: nothing new is started


def db():
    paths.DATA.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(paths.DATA / 'jobs.db', timeout=30)
    c.row_factory = sqlite3.Row
    return c


def _exec(sql, args=()):
    with _lock:
        c = db()
        try:
            with c:
                return [dict(r) for r in c.execute(sql, args).fetchall()]
        finally:
            c.close()


def init():
    _exec('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, project TEXT, kind TEXT, args TEXT, status TEXT, stage TEXT, pct INTEGER, pid INTEGER, error TEXT, created REAL, finished REAL)')
    _exec('CREATE TABLE IF NOT EXISTS logs(n INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, line TEXT)')
    if 'resume' not in {r['name'] for r in _exec('PRAGMA table_info(jobs)')}:
        _exec('ALTER TABLE jobs ADD COLUMN resume REAL'); _exec('ALTER TABLE jobs ADD COLUMN tries INTEGER')
    if 'again' not in {r['name'] for r in _exec('PRAGMA table_info(jobs)')}:
        _exec('ALTER TABLE jobs ADD COLUMN again INTEGER')
    # jobs left "running" by a crash or a closed window: a video is finished now, everything else is an honest failure, not a zombie
    _exec(f"UPDATE jobs SET status='queued', stage='queued', again=COALESCE(again, 0) + 1 WHERE status='running' AND COALESCE(again, 0) < 2 AND kind IN ({','.join('?' * len(REPEAT))})", REPEAT)
    _exec("UPDATE jobs SET status='failed', error='The app was closed while this was being made. Press the button again: everything that is ready is kept.' WHERE status='running'")


SORRY = 'It could not be finished this time. Press the button again: everything that is ready is kept, so it goes on from there.'


def plain(msg):
    """what a person can do about an error, in one sentence. The complete text stays in the technical log."""
    m = str(msg or '').strip(); low = m.lower()
    if re.search(r'no space left|not enough space|disk is full|errno 28', low):
        return 'The disk is full. Free some space (Settings, "Clear the render cache"), then press the button again.'
    if re.search(r'getaddrinfo|urlopen error|connection (?:reset|aborted|refused)|remote end closed|network is unreachable|name resolution|ssl:|winerror 100\d\d', low):
        return 'There is no internet, or the site did not answer. Check the connection and press the button again.'
    if re.search(r'\b429\b|quota|resource_exhausted|used up', low):
        return "The free limit of the AI is used up for the moment. Press the button again a little later; everything that is ready is kept."
    if not m or '\n' in m or len(m) > 230 or re.search(r"traceback|failed: |crashed|exit code|took longer than|\.exe|\.js\b|\.py\b|node\.js|errno|object has no attribute|unexpected keyword|list index|nonetype|^'\w+'$|http error 5|division by zero", low):
        return SORRY
    return m[0].upper() + m[1:]


def add(kind, args, project=''):
    jid = uuid.uuid4().hex[:10]
    if project:                                                                      # the new job does everything the waiting one still had to do
        _exec("UPDATE jobs SET status='cancelled', finished=? WHERE project=? AND status='waiting'", (time.time(), project))
    _exec('INSERT INTO jobs(id, project, kind, args, status, stage, pct, pid, error, created, finished) VALUES(?,?,?,?,?,?,?,?,?,?,?)', (jid, project, kind, json.dumps(args), 'queued', 'queued', 0, 0, '', time.time(), None))
    _wake.set()
    return jid


def get(jid):
    r = _exec('SELECT * FROM jobs WHERE id=?', (jid,))
    return r[0] if r else None


def recent(n=30):
    return _exec('SELECT * FROM jobs ORDER BY created DESC LIMIT ?', (n,))


def logs(jid, after=0, limit=500):
    return _exec('SELECT n, line FROM logs WHERE job=? AND n>? ORDER BY n LIMIT ?', (jid, after, limit))


def kill_tree(pid):
    if not pid:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def cancel(jid):
    with _lock:
        j = get(jid)
        if not j or j['status'] not in ('queued', 'running', 'waiting'):
            return False
        _exec("UPDATE jobs SET status='cancelled', finished=? WHERE id=?", (time.time(), jid))
        p = _procs.get(jid)
    if p and p.poll() is None:          # only ever kills a process this server started
        kill_tree(p.pid)
    return True


def active():
    return bool(_exec("SELECT 1 FROM jobs WHERE status IN ('queued','running')"))


def hold():
    """stop starting jobs; False (and nothing changes) when one is running or waiting."""
    _hold.set()
    with _lock:
        if active():
            _hold.clear(); return False
    return True


def held():
    return _hold.is_set()


def making():
    """a video is being made or waits for its turn."""
    return bool(_exec("SELECT 1 FROM jobs WHERE kind!='publish' AND status IN ('queued','running')"))


def waiting(project=None):
    """the job (of this project, or any) that waits for Google's voice."""
    r = _exec("SELECT * FROM jobs WHERE status='waiting'" + (' AND project=?' if project else '') + ' ORDER BY resume LIMIT 1', (project,) if project else ()); return r[0] if r else None


def go_now(jid):
    _exec("UPDATE jobs SET resume=0 WHERE id=? AND status='waiting'", (jid,)); _wake.set()


def release():
    """what they waited for is there: all waiting videos go on now."""
    _exec("UPDATE jobs SET resume=0 WHERE status='waiting'"); _wake.set()


def posting():
    return bool(_exec("SELECT 1 FROM jobs WHERE kind='publish' AND status IN ('queued','running')"))


def awake(on):
    """keeps the PC from falling asleep while this thread works (the screen may still switch off)."""
    if os.name == 'nt':
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000001 if on else 0x80000000))


def busy(project):
    return bool(_exec("SELECT 1 FROM jobs WHERE project=? AND status IN ('queued','running')", (project,)))


def event(line):
    """a line of a job's output as a dict, None for everything else: a printed result has lines like "school holiday" that are JSON too."""
    try:
        ev = json.loads(line)
    except ValueError:
        return None
    return ev if isinstance(ev, dict) else None


def _run(job):
    jid = job['id']
    cmd = [paths.venv_python(), '-m', 'vstudio', *json.loads(job['args'])]
    env = {**os.environ, 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8'}
    kw = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
    p = subprocess.Popen(cmd, cwd=paths.V2, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env=env, **kw)
    _procs[jid] = p
    _exec('UPDATE jobs SET pid=? WHERE id=?', (p.pid, jid))
    error = kind = ''; wait = None
    for line in p.stdout:
        line = line.rstrip()
        if not line:
            continue
        _exec('INSERT INTO logs(job, line) VALUES(?,?)', (jid, line[:2000]))
        ev = event(line)
        if ev is None:
            continue
        if ev.get('project'):
            _exec('UPDATE jobs SET project=? WHERE id=?', (ev['project'], jid))
        if ev.get('stage'):
            _exec('UPDATE jobs SET stage=? WHERE id=?', (ev['stage'], jid))
        if ev.get('pct') is not None:
            _exec('UPDATE jobs SET pct=? WHERE id=?', (int(ev['pct']), jid))
        if ev.get('stage') == 'render' and ev.get('total'):
            _exec('UPDATE jobs SET pct=? WHERE id=?', (ev.get('lo', 76) + int((91 - ev.get('lo', 76)) * ev.get('done', 0) / ev['total']), jid))
        if ev.get('level') == 'error':
            error, kind = ev.get('msg', ''), ev.get('kind', '')
        if 'wait' in ev:
            wait = ev
    code = p.wait()
    _procs.pop(jid, None)
    with _lock:
        if get(jid)['status'] == 'cancelled':
            return
        n = (job.get('tries') or 0) + 1
        if code == WAIT and wait and (wait['wait'] or n <= len(AGAIN)):            # used up: until Google gives it back. No answer: sooner, but not for ever
            _exec("UPDATE jobs SET status='waiting', error=?, resume=?, tries=? WHERE id=?", (wait.get('msg', ''), wait['wait'] or time.time() + 60 * AGAIN[n - 1], job.get('tries') or 0 if wait['wait'] else n, jid)); return
        error = error or (wait or {}).get('msg', '')
        if code and job['kind'] in REPEAT and not job.get('again') and kind not in ('ValueError', 'WrongKey') and 'key' not in error.lower().split():     # a hiccup of the net, the disk or the browser: once more, by itself
            _exec('INSERT INTO logs(job, line) VALUES(?,?)', (jid, json.dumps({'level': 'warn', 'stage': 'queued', 'msg': 'something went wrong; trying once more by itself'})))
            _exec("UPDATE jobs SET status='queued', stage='queued', again=1 WHERE id=?", (jid,)); return
        _exec('UPDATE jobs SET status=?, error=?, finished=? WHERE id=?', ('done' if code == 0 else 'failed', '' if code == 0 else plain(error or f'exit code {code}'), time.time(), jid))


def _claim(jid):
    """True for exactly one worker, also when the studio is open twice."""
    with _lock:
        c = db()
        try:
            with c:
                return c.execute("UPDATE jobs SET status='running', error='' WHERE id=? AND status IN ('queued','waiting')", (jid,)).rowcount == 1
        finally:
            c.close()


def worker(upload=False):
    lane = "kind='publish'" if upload else "kind!='publish'"
    while True:
        if _hold.is_set():
            time.sleep(.5); continue
        r = _exec(f"SELECT * FROM jobs WHERE (status='queued' OR status='waiting' AND resume<=?) AND {lane} ORDER BY created LIMIT 1", (time.time(),))
        if not r:
            _wake.wait(2); _wake.clear(); continue
        if not _claim(r[0]['id']):
            continue
        try:
            awake(True); _run(r[0])
        except Exception as e:
            _exec("UPDATE jobs SET status='failed', error=?, finished=? WHERE id=?", (plain(e), time.time(), r[0]['id']))
        finally:
            awake(False)


def start():
    init()
    for upload in (False, True):
        threading.Thread(target=worker, args=(upload,), daemon=True).start()
