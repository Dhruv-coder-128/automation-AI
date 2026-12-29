"""Small shared helpers: structured logs, subprocess, json files, hashing."""
import signal
import ctypes, hashlib, json, os, subprocess, sys, threading, time, random
from pathlib import Path


def log(msg, stage='', level='info', **extra):
    """One JSON object per line on stdout; the server and CLI both read this."""
    print(json.dumps({'t': round(time.time(), 2), 'level': level, 'stage': stage, 'msg': str(msg), **extra}, ensure_ascii=False) + '\n', end='', flush=True)          # one piece: two threads must not write into each other's line


def clock():
    """seconds this PC was really on. The time it slept does not count, so a laptop that was closed for an hour does not break the video it was making."""
    if os.name == 'nt':
        t = ctypes.c_ulonglong(); ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(t)); return t.value / 1e7
    return time.monotonic()


def finish(p, input, timeout):
    """communicate() with a limit that does not run while the PC sleeps."""
    end = clock() + timeout
    while True:
        try:
            return p.communicate(input, timeout=max(.1, min(15, end - clock())))
        except subprocess.TimeoutExpired:
            input = None
            if clock() >= end:
                raise


def run(cmd, timeout=900, input=None, **kw):
    p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE if input is not None else None, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', **kw)
    try:
        r = subprocess.CompletedProcess(cmd, None, *finish(p, input, timeout)); r.returncode = p.returncode
    except subprocess.TimeoutExpired:
        p.kill(); p.communicate(); raise RuntimeError(f'{Path(str(cmd[0])).name} took longer than {round(timeout / 60) or 1} minutes and was stopped') from None
    except BaseException:
        p.kill(); raise
    if r.returncode != 0:
        raise RuntimeError(f'{Path(str(cmd[0])).name} failed: {(r.stderr or r.stdout)[-600:]}')
    return r.stdout


def run_tree(cmd, input, timeout, cwd=None, env=None):
    """subprocess.run for tools that spawn helpers: on timeout the whole tree dies, so the pipes close and we return."""
    p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding='utf-8', errors='replace', cwd=cwd, env=env, start_new_session=os.name != 'nt')
    try:
        out, err = finish(p, input, timeout)
    except BaseException:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGKILL)
        try:
            p.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        raise
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def swap(tmp, dst):
    """moves a finished file or folder to its place. Windows refuses while a virus scanner or the sync of a cloud folder still looks at it: a moment later it works."""
    for k in range(16):
        try:
            return os.replace(tmp, dst)
        except PermissionError:
            if k == 15:
                raise
            time.sleep(min(1, .05 * 2 ** k))


def write_json(p, obj):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(f'{p.suffix}.{os.getpid()}_{threading.get_ident()}.tmp')
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding='utf-8')
    for k in range(12):                                  # Windows refuses to replace a file another process is reading at this very moment
        try:
            return os.replace(tmp, p)
        except PermissionError:
            if k == 11:
                raise
            time.sleep(.05 * (k + 1))


def sha(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        b = p if isinstance(p, bytes) else json.dumps(p, sort_keys=True, ensure_ascii=False).encode()
        h.update(len(b).to_bytes(8, 'big')); h.update(b)
    return h.hexdigest()


def backoff(fn, tries=4, base=2.0, retry_on=lambda e: True, on_retry=lambda e, s: None):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:
            if i == tries - 1 or not retry_on(e):
                raise
            s = min(60, base * 2 ** i) * (0.7 + random.random() * 0.6)
            on_retry(e, s); time.sleep(s)


def media_duration(p) -> float:
    return float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).strip())
