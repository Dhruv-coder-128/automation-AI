"""Sign-ins of the channel accounts: data/accounts.json. The secret part is locked to this Windows user (DPAPI); it is never logged and never sent to the page."""
import base64, ctypes, json, os, threading
from . import paths
from .util import read_json, write_json

FILE = paths.DATA / 'accounts.json'
_lock = threading.RLock()


class _Blob(ctypes.Structure):
    _fields_ = [('n', ctypes.c_uint32), ('p', ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, lock: bool) -> bytes:
    lib = ctypes.windll.crypt32; buf = ctypes.create_string_buffer(data, len(data)); a = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))); b = _Blob()
    if not (lib.CryptProtectData if lock else lib.CryptUnprotectData)(ctypes.byref(a), None, None, None, None, 1, ctypes.byref(b)):
        raise ValueError('this sign-in belongs to another Windows user: connect the account again')
    try:
        return ctypes.string_at(b.p, b.n)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(b.p, ctypes.c_void_p))


def lock(obj) -> str:
    raw = json.dumps(obj).encode()
    return 'w:' + base64.b64encode(_dpapi(raw, True)).decode() if os.name == 'nt' else 'p:' + base64.b64encode(raw).decode()


def unlock(text) -> dict:
    kind, _, body = str(text or '').partition(':')
    if not body:
        return {}
    raw = base64.b64decode(body)
    return json.loads(_dpapi(raw, False) if kind == 'w' else raw)


def info(platform=None):
    """what may be shown on the page: names and numbers, no secrets."""
    d = {k: {a: b for a, b in v.items() if a != '_'} for k, v in read_json(FILE, {}).items()}
    return d if platform is None else d.get(platform)


def secret(platform) -> dict:
    return unlock(read_json(FILE, {}).get(platform, {}).get('_'))


def put(platform, public, secrets=None):
    with _lock:
        d = read_json(FILE, {}); cur = d.get(platform, {})
        d[platform] = {**cur, **public, **({'_': lock(secrets)} if secrets is not None else {})}
        write_json(FILE, d)


def drop(platform):
    with _lock:
        d = read_json(FILE, {}); d.pop(platform, None); write_json(FILE, d)


def ready(platform):
    a = info(platform)
    return bool(a) and not a.get('problem')


def connected():
    return [k for k in ('youtube', 'instagram') if ready(k)]
