"""Working while the laptop is closed or asleep (Windows). A PC that is shut down can do nothing; these two switches cover the rest.

lid:  with the charger in, closing the lid does nothing, so videos and the phone go on. What Windows did before is kept and put back.
charger: the daily videos are only made while the charger is in (one video takes about a tenth of a laptop battery). What the user starts himself always runs.
wake: with the charger in, the PC gets up from sleep by itself when something is due (the daily videos, a voice that is back, a posting time)."""
import datetime, os, re, subprocess, threading, time
from . import jobs, paths
from .util import read_json, write_json

QUIET = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
WHAT = {'lid': ('SUB_BUTTONS', 'LIDACTION', 0), 'wake': ('SUB_SLEEP', 'RTCWAKE', 1)}          # group, setting, the value that is wanted while the charger is in
_lock = threading.Lock(); STAY = 600


def _book():
    return paths.DATA / 'power.json'


def saved():
    return {'lid': False, 'wake': False, 'charger': True, 'before': {}, **(read_json(_book(), {}) or {})}


def _cfg(*a):
    r = subprocess.run(['powercfg', *a], capture_output=True, text=True, errors='replace', timeout=15, **QUIET)
    if r.returncode:
        raise RuntimeError('Windows did not allow this change: ' + ' '.join((r.stderr or r.stdout or '').split())[:200])
    return r.stdout


def value(k):
    """what Windows does now with the charger in, or None. The last two hex numbers are charger and battery, in every language."""
    try:
        n = re.findall(r'0x([0-9a-f]{8})\b', _cfg('/qh', 'SCHEME_CURRENT', *WHAT[k][:2]), re.I); return int(n[-2], 16) if len(n) >= 2 else None
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return None


def _put(k, v):
    _cfg('/setacvalueindex', 'SCHEME_CURRENT', *WHAT[k][:2], str(v)); _cfg('/setactive', 'SCHEME_CURRENT')


def battery():
    """{'has', 'in' (the charger), 'pct'}. A PC without a battery always has its charger in."""
    if os.name != 'nt':
        return {'has': False, 'in': True, 'pct': None}
    import ctypes

    class S(ctypes.Structure):
        _fields_ = [('ac', ctypes.c_ubyte), ('flag', ctypes.c_ubyte), ('pct', ctypes.c_ubyte), ('saver', ctypes.c_ubyte), ('left', ctypes.c_ulong), ('full', ctypes.c_ulong)]
    s = S()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)) or s.flag == 255 or s.flag & 128:
        return {'has': False, 'in': True, 'pct': None}
    return {'has': True, 'in': s.ac != 0, 'pct': s.pct if s.pct <= 100 else None}


def out():
    """runs on battery right now."""
    return not battery()['in']


def rest():
    """the automatic work waits for the charger."""
    return saved()['charger'] and out()


def switch(k, on):
    if k == 'charger':
        with _lock:
            write_json(_book(), {**saved(), 'charger': bool(on)})
        return card()
    if k not in WHAT or os.name != 'nt':
        raise ValueError('This works on Windows only')
    with _lock:
        s = saved(); was = value(k); want = WHAT[k][2]
        if on:
            if was is None:
                raise ValueError('Windows does not offer this setting on this PC')
            if was != want:
                _put(k, want); s['before'][k] = was
        elif k in s['before']:
            old = s['before'].pop(k)
            if was == want:                                              # changed by hand since then: leave it
                _put(k, old)
        s[k] = bool(on); write_json(_book(), s)
    return card()


def card():
    s = saved(); d = due() if s['wake'] else None
    return {'can': os.name == 'nt', 'lid': bool(s['lid']), 'wake': bool(s['wake']), 'charger': bool(s['charger']), 'battery': battery(), 'next': d}


def due(now=None):
    """the next moment at which the studio has something to do, or None."""
    from . import auto
    now = now or datetime.datetime.now(); s = auto.settings(); at = []; w = jobs.waiting()
    if w and w.get('resume'):
        at.append(w['resume'] + 30)
    if s['mode'] != 'off':
        for t in {s['start'], *s['times']}:
            x = datetime.datetime.combine(now.date(), datetime.time.fromisoformat(t)); at.append((x if x > now else x + datetime.timedelta(days=1)).timestamp())
    return min((t for t in at if t > now.timestamp() + 5), default=None)


class Alarm:
    """a Windows timer that also rings while the PC sleeps."""
    def __init__(self):
        import ctypes
        from ctypes import wintypes as w
        self.c = ctypes; self.k = k = ctypes.WinDLL('kernel32', use_last_error=True); self.at = None
        k.CreateWaitableTimerW.restype = w.HANDLE; k.CreateWaitableTimerW.argtypes = [w.LPVOID, w.BOOL, w.LPCWSTR]
        k.SetWaitableTimer.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_longlong), w.LONG, w.LPVOID, w.LPVOID, w.BOOL]; k.CancelWaitableTimer.argtypes = [w.HANDLE]
        self.h = k.CreateWaitableTimerW(None, True, None)

    def set(self, at):
        if at == self.at:
            return True
        self.at = at
        if at is None:
            return bool(self.k.CancelWaitableTimer(self.h))
        ticks = self.c.c_longlong(int((at + 11644473600) * 10_000_000)); return bool(self.k.SetWaitableTimer(self.h, self.c.byref(ticks), 0, None, None, True))


def start():
    if os.name != 'nt':
        return

    def loop():
        alarm = Alarm(); last = time.time(); until = 0; held = False
        while True:
            try:
                now = time.time(); on = saved()['wake']
                if on and now - last > 90 and alarm.at and -60 < now - alarm.at < 300:      # we slept, and the alarm got us up: time for the network and for auto mode
                    until = now + STAY
                last = now; stay = now < until
                if stay != held:
                    jobs.awake(stay); held = stay                           # afterwards Windows goes back to sleep by itself
                alarm.set(due() if on else None)
            except Exception as e:                                          # an alarm is never worth a crash
                print(f'power: {type(e).__name__} {e}'[:200], flush=True)
            time.sleep(15)
    threading.Thread(target=loop, daemon=True, name='power').start()
