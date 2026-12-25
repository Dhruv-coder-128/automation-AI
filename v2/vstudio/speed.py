"""Windows puts programs without a window of their own on the slow, power-saving part of the processor. A video then takes several times
longer (measured here: 44 s instead of 7 s for the same encoding). This tells Windows that the programs of a running job are wanted at full speed,
at a slightly lower priority than what the user is doing in front."""
import ctypes, os, sys, threading, time

FULL, BELOW_NORMAL = 1, 0x4000


def _api():
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [('dwSize', w.DWORD), ('cntUsage', w.DWORD), ('pid', w.DWORD), ('heap', ctypes.c_size_t), ('module', w.DWORD), ('threads', w.DWORD), ('parent', w.DWORD), ('pri', w.LONG), ('flags', w.DWORD), ('exe', w.WCHAR * 260)]

    class Throttle(ctypes.Structure):
        _fields_ = [('Version', w.ULONG), ('ControlMask', w.ULONG), ('StateMask', w.ULONG)]
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = k.OpenProcess.restype = w.HANDLE; k.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]; k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]; k.CloseHandle.argtypes = [w.HANDLE]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.c_void_p]; k.SetProcessInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]; k.SetPriorityClass.argtypes = [w.HANDLE, w.DWORD]
    return k, Entry, Throttle


def family(root, k, Entry):
    """the ids of a process and of everything it started."""
    snap = k.CreateToolhelp32Snapshot(2, 0); kids = {}; e = Entry(); e.dwSize = ctypes.sizeof(Entry)
    try:
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            kids.setdefault(e.parent, []).append(e.pid); ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    out, todo = {root}, [root]
    while todo:
        for c in kids.get(todo.pop(), []):
            if c not in out:
                out.add(c); todo.append(c)
    return out


def boost(pid, k, Throttle):
    h = k.OpenProcess(0x0200, False, pid)                        # PROCESS_SET_INFORMATION
    if not h:
        return False
    try:
        s = Throttle(1, FULL, 0); ok = bool(k.SetProcessInformation(h, 4, ctypes.byref(s), ctypes.sizeof(s))); k.SetPriorityClass(h, BELOW_NORMAL); return ok
    finally:
        k.CloseHandle(h)


def once():
    """this process alone at full speed from now on: the server when it makes a voice sample itself (25 s before)."""
    if sys.platform == 'win32':
        try:
            k, _, Throttle = _api(); return boost(os.getpid(), k, Throttle)
        except (OSError, AttributeError):
            pass
    return False


def keep():
    """for as long as this process lives: itself and all its helpers (browser, encoder) run at full speed."""
    if sys.platform != 'win32' or os.environ.get('VSTUDIO_SLOW'):
        return None
    try:
        k, Entry, Throttle = _api()
    except (OSError, AttributeError):
        return None

    def loop():
        done = set()
        while True:
            try:
                now = family(os.getpid(), k, Entry)
                for pid in now - done:
                    boost(pid, k, Throttle)
                done = now
            except Exception:                                    # only speed is lost
                return
            time.sleep(.4)
    t = threading.Thread(target=loop, daemon=True, name='full-speed'); t.start(); return t
