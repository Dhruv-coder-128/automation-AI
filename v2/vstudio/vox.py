"""The dramatic narrators of this PC: VoxCPM2 (OpenBMB, Apache 2.0) on the graphics card, run by llama.cpp. No key, no limit, no internet.
Every person here was invented by the model itself from a description ("deep, husky, gravelly baritone, thriller storyteller"); none is the copy of a real
human. The take in which it was invented lies in v2/engine/voices and is given along with every sentence, so the person stays the same in a whole film and in all
later ones. It speaks Hindi and English; Gujarati is read from Devanagari letters and sounds a little Hindi. About one second of work per second of voice."""
import base64, hashlib, json, os, re, socket, subprocess, threading, time, urllib.request, wave, zipfile
from pathlib import Path
from . import paths
from .util import log, swap

NAME = 'voxcpm2'
DIR = paths.KIT.parent.parent / 'voices'
REFS = paths.ENGINE / 'voices'                          # one short take per person, made by the model
HF = 'https://huggingface.co/ggml-org/VoxCPM2-GGUF/resolve/main/'
MODEL, PART, SMALL, EXE = DIR / 'voxcpm2' / 'VoxCPM2-Q8_0.gguf', DIR / 'voxcpm2' / 'mmproj-VoxCPM2-BF16.gguf', DIR / 'voxcpm2' / 'mm-q8.gguf', DIR / 'llama' / 'bin' / 'llama-server.exe'
GET = [(HF + MODEL.name, MODEL, 1565764064, 'b09cd3afab454f23922632fd474aa0d5d667e128e8bf36e81e77ec7e71fac64b'), (HF + PART.name, PART, 2007741504, '2d0be367461d11e12a8544487491936a8f1d61d70d5313bb25dd50a4693be2ee'),
       ('https://github.com/ggml-org/llama.cpp/releases/download/b13710/llama-b13710-bin-win-vulkan-x64.zip', DIR / 'llama' / 'l.zip', 31191983, '0fc304dd213c509effb10065311497023d1e708f69e0a7aee3a666812d4fd0e4')]
NEEDS = 4300                                          # MiB of free memory on the graphics card
# id: (what the page says, how it is directed)
PEOPLE = {
    'gravel': ('Gravelly man, dramatic', 'deep gravelly dramatic storyteller, intense and suspenseful'), 'epic': ('Powerful man, epic', 'powerful epic narrator, expressive'), 'saga': ('Dark man, thriller', 'dark cinematic narrator, slow and menacing'),
    'story': ('Warm man, storyteller', 'warm playful storyteller, full of expression'), 'fresh': ('Young man, energetic', 'energetic confident storyteller, exciting'), 'amma': ('Warm woman, emotional', 'warm emotional storyteller, expressive'), 'bright': ('Young woman, lively', 'lively engaging storyteller, playful'),
}
ROLES = {          # only for the characters of cartoons
    'boy': 'a cheeky child, playful', 'girl': 'a clever little girl, lively', 'dada': 'an old grandfather, warm, very expressive', 'dadi': 'an old grandmother, strict but loving', 'beast': 'a huge proud beast, growling', 'squeak': 'a tiny nervous cartoon animal, panicking', 'sly': 'a sly trickster, smug', 'lady': 'a confident funny woman', 'uncle': 'a loud funny uncle, exaggerated',
}
LIKE = {'Algenib': 'gravel', 'Charon': 'saga', 'Orus': 'epic', 'Algieba': 'story', 'Fenrir': 'fresh', 'Puck': 'fresh', 'Sulafat': 'amma', 'Kore': 'bright', 'Aoede': 'bright', 'Leda': 'bright'}
talk = False                                                                        # a story told by two (talk.py), not a cartoon
roles, moods, lang, take = {}, {}, 'hinglish', 0                                   # for the film that is being read: sentence -> person (a cartoon whose characters speak); which take, so that a second try sounds different
PAUSE, IDLE = .2, 40                                  # silence between two pieces; the memory is given back after so many quiet seconds
_lock, _srv, _get = threading.RLock(), {'p': None, 'port': 0, 'used': 0.0, 'broken': '', 'when': 0.0}, {'share': 0, 'on': False, 'error': ''}


# ---------------------------------------------------------------- is it there
def ready():
    return MODEL.is_file() and MODEL.stat().st_size == GET[0][2] and SMALL.is_file() and EXE.is_file() and any(REFS.glob('gravel.*'))


def usable():
    """there, and it did not fail within the last ten minutes (a game may have needed the graphics card)."""
    return ready() and not (_srv['broken'] and time.time() - _srv['when'] < 600)


def card():
    return {'ready': ready(), 'getting': _get['on'], 'share': round(_get['share'], 3), 'error': _get['error'] or _srv['broken']}


def start():
    if _get['on'] or ready():
        return
    _get.update(on=True, share=0, error='')

    def go():
        try:
            fetch(lambda x: _get.update(share=x))
        except Exception as e:
            _get['error'] = f'The download stopped ({type(e).__name__}: {str(e)[:90]}). Press the button again, what is there stays.'
        finally:
            _get['on'] = False
    threading.Thread(target=go, daemon=True).start()


def fetch(say=lambda share: None):
    """the three files from their makers' pages, each checked against its fingerprint; then the second one is made half as big, so that everything fits on a 6 GB card."""
    todo = [g for g in GET if not (g[1].is_file() and g[1].stat().st_size == g[2]) and not (g[1] == PART and SMALL.is_file()) and not (g[1].suffix == '.zip' and EXE.is_file())]; whole = sum(g[2] for g in todo) or 1; got = 0
    for url, out, size, want in todo:
        out.parent.mkdir(parents=True, exist_ok=True); tmp = out.with_name(out.name + '.part'); h = hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r, open(tmp, 'wb') as w:
            while b := r.read(1 << 20):
                w.write(b); h.update(b); got += len(b); say(min(.98, got / whole))
        if tmp.stat().st_size != size or h.hexdigest() != want:
            tmp.unlink(missing_ok=True); raise OSError(f'{out.name} did not arrive whole')
        swap(tmp, out)
    if not EXE.is_file():
        with zipfile.ZipFile(GET[2][1]) as z:
            z.extractall(EXE.parent)
        GET[2][1].unlink(missing_ok=True)
    if not SMALL.is_file():
        tmp = SMALL.with_suffix('.new'); subprocess.run([str(EXE.with_name('llama-quantize.exe')), str(PART), str(tmp), 'q8_0'], check=True, capture_output=True, timeout=600, creationflags=NO_WINDOW); tmp.replace(SMALL)
    PART.unlink(missing_ok=True); say(1)


# ---------------------------------------------------------------- the little server
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def device():
    """the graphics card with the most free memory that is not a part of the processor."""
    t = subprocess.run([str(EXE), '--list-devices'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=40, creationflags=NO_WINDOW); L = re.findall(r'(\w+\d+): (.+?) \((\d+) MiB, (\d+) MiB free\)', t.stdout + t.stderr)
    L = sorted((int(free), d) for d, name, _, free in L if not re.search(r'Intel.*(UHD|HD|Iris)|Radeon\(TM\) Graphics|llvmpipe', name))
    if not L or L[-1][0] < NEEDS:
        raise RuntimeError(f'the graphics card has {L[-1][0] if L else 0} MB of free memory, this voice needs {NEEDS}. Close games or other AI programs and try again')
    return L[-1][1]


class Busy(RuntimeError):
    """another part of the studio is speaking with it; nothing is broken."""


GATE, WAIT = 47613, {'s': 240}                        # one voice server per PC: two would need 14 GB of memory and stop the whole computer. The gate is a local port, Windows opens it again when its owner ends


def _gate():
    t0 = time.time()
    while not _srv.get('gate'):
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, getattr(socket, 'SO_EXCLUSIVEADDRUSE', socket.SO_REUSEADDR), 1)
        try:
            s.bind(('127.0.0.1', GATE)); s.listen(1); _srv['gate'] = s
        except OSError:
            s.close()
            if time.time() - t0 > WAIT['s']:
                raise Busy('the dramatic voice is reading a video at the moment; try again in a few minutes') from None
            time.sleep(1)


def _open():
    if _srv.get('gate'):
        _srv.pop('gate').close()


def _room():
    """MB of memory Windows can still give away."""
    if os.name != 'nt':
        return 1 << 20
    import ctypes
    b = (ctypes.c_ulonglong * 8)(); ctypes.cast(b, ctypes.POINTER(ctypes.c_uint32))[0] = 64
    return b[4] >> 20 if ctypes.windll.kernel32.GlobalMemoryStatusEx(b) else 1 << 20          # b[4] = ullAvailPageFile


def _with_me(p):
    """the voice server ends together with this program, however that ends."""
    if os.name != 'nt':
        return
    import ctypes
    k = ctypes.WinDLL('kernel32', use_last_error=True); k.CreateJobObjectW.restype = ctypes.c_void_p
    job = k.CreateJobObjectW(None, None); info = (ctypes.c_ubyte * 144)(); ctypes.cast(ctypes.byref(info, 16), ctypes.POINTER(ctypes.c_uint32))[0] = 0x2000          # KILL_ON_JOB_CLOSE
    if job and k.SetInformationJobObject(ctypes.c_void_p(job), 9, info, 144) and k.AssignProcessToJobObject(ctypes.c_void_p(job), ctypes.c_void_p(int(p._handle))):
        _srv['jobs'] = [*_srv.get('jobs', [])[-3:], job]


def _up():
    """the address of the running server; starts it when needed (about ten seconds, the first sentence takes a little longer)."""
    p = _srv['p']
    if p and p.poll() is None:
        return f'http://127.0.0.1:{_srv["port"]}'
    _gate()
    if _room() < 7500:
        _open(); raise RuntimeError('this PC has too little free memory for the dramatic voice now. Close some programs and try again')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
    d = device(); note = open(paths.DATA / 'voice_server.log', 'wb'); p = subprocess.Popen([str(EXE), '-m', str(MODEL), '-mm', str(SMALL), '-dev', d, '-mmdev', d, '-ngl', '99', '-c', '1024', '-b', '512', '-ub', '512', '-np', '1', '-fit', 'off', '--no-webui', '--host', '127.0.0.1', '--port', str(port)], stdout=note, stderr=note, cwd=str(EXE.parent), creationflags=NO_WINDOW)
    _with_me(p); _srv.update(p=p, port=port, used=time.time()); t0 = time.time()
    while time.time() - t0 < 90:
        if p.poll() is not None:
            _open(); raise RuntimeError('the dramatic voice could not start on this graphics card')
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=2) as r:
                if b'ok' in r.read():
                    threading.Thread(target=_watch, args=(p,), daemon=True).start(); return f'http://127.0.0.1:{port}'
        except OSError:
            time.sleep(.4)
    p.kill(); _open(); raise RuntimeError('the dramatic voice did not start in time')


def _watch(p):
    while p.poll() is None:
        time.sleep(5)
        if time.time() - _srv['used'] > IDLE and _lock.acquire(blocking=False):
            try:
                if time.time() - _srv['used'] > IDLE:
                    p.kill(); p.wait(10); _open()
            finally:
                _lock.release()


def stop():
    """gives the memory of the graphics card back at once (before the pictures are drawn, and when the studio closes)."""
    with _lock:
        if _srv['p'] and _srv['p'].poll() is None:
            _srv['p'].kill(); _srv['p'].wait(10)
        _srv['p'] = None; _open()


import atexit; atexit.register(lambda: _srv['p'] and _srv['p'].poll() is None and _srv['p'].kill())


# ---------------------------------------------------------------- speaking
def who(name):
    return name if name in PEOPLE or name in ROLES else LIKE.get(name, 'gravel')


def _ref(person):
    return base64.b64encode(next(REFS.glob(f'{person}.*')).read_bytes()).decode()


def _say(text, person, seed, direct=''):
    import io
    import numpy as np
    note = direct or (PEOPLE[person][1] if person in PEOPLE else ROLES[person]); body = json.dumps({'input': f'({note}){text}', 'seed': seed, 'speaker_ref_b64': _ref(person), 'max_tokens': int((letters(text) / 5 + 1.4) / .16)}).encode()          # one step is .16 s of sound; without the limit a bad take murmurs on for 25 s
    for turn in range(2):
        base = _up()
        try:
            with urllib.request.urlopen(urllib.request.Request(base + '/tts', body, {'Content-Type': 'application/json'}), timeout=240) as r:
                raw = r.read()
            break
        except OSError as e:
            stop()
            if turn:
                raise RuntimeError(f'the dramatic voice stopped working ({type(e).__name__})') from e
    _srv['used'] = time.time()
    with wave.open(io.BytesIO(raw), 'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768, w.getframerate()


def direct(person, text):
    """how this person says this sentence: who he is, and what he feels in it."""
    from .actors import MOOD
    k = who(person); m = MOOD.get(moods.get(text), ''); return (PEOPLE[k][1] if k in PEOPLE else ROLES[k]) + (f', {m}' if m else '') if m else ''


def letters(t):
    """how much there is to say: Indian vowel signs belong to their letter."""
    return len(re.findall(r'[^\W_]', t))


def _good(x, sr, t):
    """a take is wrong when it is much too short (words are missing) or much too long (it repeats itself or murmurs on)."""
    import numpy as np
    loud = np.flatnonzero(np.abs(x) > .015)
    if len(loud) < sr * .15:
        return None
    x = x[max(0, loud[0] - int(.03 * sr)):loud[-1] + int(.1 * sr)]; rate = letters(t) / (len(x) / sr); return x if 5.0 < rate < 24 or letters(t) < 12 and len(x) / sr < 4 else None


def speak(text, wav, person='gravel', seed=7, direct=''):
    """writes wav (24 kHz, mono)."""
    import numpy as np
    from scipy import signal
    from . import home_voice
    if not usable():
        raise RuntimeError('the dramatic voice of this PC is not ready')
    person = who(person); out = []; sr = 48000; seed += take * 1009
    with _lock:
        for i, t in enumerate(home_voice.pieces(plain(text), 200)):
            takes = []
            for k in range(5):
                try:
                    x, sr = _say(t, person, seed + i * 7 + k * 101, direct)
                except Busy:
                    raise
                except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                    _srv.update(broken=str(e)[:160], when=time.time()); raise RuntimeError(str(e)) from e
                g = _good(x, sr, t)
                if g is not None:
                    break
                takes.append(x)
            else:
                log('one sentence of the voice sounded unusual five times; the most likely take was used', 'voice', 'warn'); g = min(takes, key=lambda x: abs(len(x) / sr - letters(t) / 11 - .3))
            n = min(len(g) // 2, int(.012 * sr)); g[:n] *= np.linspace(0, 1, n); g[-n:] *= np.linspace(1, 0, n); level = np.sqrt((g[np.abs(g) > .02] ** 2).mean()) if (np.abs(g) > .02).any() else .1
            out += [g * min(3, .11 / level), np.zeros(int(PAUSE * sr))]
    y = warm(np.concatenate(out[:-1]), sr); y = signal.resample_poly(y, 24000, sr) if sr != 24000 else y; y = y / max(1e-6, np.abs(y).max()) * .85
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((y * 32767).astype(np.int16).tobytes())
    _srv['broken'] = ''; return person


def play(texts, wav, person, say=lambda k: None):
    """a cartoon: every sentence by the one who says it, the rest by the storyteller. What is recorded is kept beside the wav until the film has its voice."""
    import numpy as np
    from .util import sha
    wav = Path(wav); sound = []
    for i, t in enumerate(texts):
        who_ = who(roles.get(t) or person); f = wav.parent / f'part_{sha(NAME, who_, t, take)[:16]}.wav'
        if not f.exists():
            tmp = f.with_suffix('.new.wav'); speak(t, tmp, who_, 7 + i % 5, direct(who_, t)); tmp.replace(f)
        with wave.open(str(f), 'rb') as w:
            sound += [np.frombuffer(w.readframes(w.getnframes()), np.int16), np.zeros(int(.2 * 24000), np.int16)]
        say((i + 1) / len(texts))
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(np.concatenate(sound[:-1]).tobytes())
    return NAME


def plain(t):
    """letters the model knows: Gujarati in the Devanagari letters that sound the same, no brackets (they would be read as a direction)."""
    t = ''.join(chr(ord(c) - 0x180) if '\u0a80' <= c <= '\u0aff' else c for c in t); t = re.sub(r'[()\[\]{}|/#*_<>~]', ' ', t).replace('₹', ' रुपये ' if re.search('[\u0900-\u097f]', t) else ' rupees ')
    t = re.sub('[“”„"]', '', t).replace('…', '...').replace('–', ', ').replace('—', ', '); return ' '.join(t.split())


def warm(x, sr):
    """what a studio does with a narrator: rumble away, a little chest, a little air, and quiet words closer to the loud ones."""
    import numpy as np
    from scipy import signal
    x = signal.sosfilt(signal.butter(2, 62, 'high', fs=sr, output='sos'), x)

    def bell(x, f, db, q):
        a, w = 10 ** (db / 40), 2 * np.pi * f / sr; al = np.sin(w) / (2 * q); b = [1 + al * a, -2 * np.cos(w), 1 - al * a]; c = [1 + al / a, -2 * np.cos(w), 1 - al / a]; return signal.lfilter(np.array(b) / c[0], np.array(c) / c[0], x)
    x = bell(bell(bell(x, 135, 1.8, .8), 420, -1.2, 1.0), 4200, 1.4, .8); n = int(.02 * sr); e = np.sqrt(np.maximum(signal.oaconvolve(x ** 2, np.ones(n) / n, 'same'), 1e-10)); e = signal.sosfiltfilt(signal.butter(1, 7, fs=sr, output='sos'), e); ref = .1
    g = np.where(e > ref, (np.maximum(e, 1e-5) / ref) ** -.38, 1.0); return x * g


def cast(characters, narrator='story'):
    """a voice for every character of a cartoon, no two the same as long as that is possible. -> {id: person}"""
    out, used = {}, {who(narrator)}
    for c in characters:
        k, girl, age = c.get('kind', 'human'), c.get('gender') == 'female', c.get('age')
        L = [c['voice']] if c.get('voice') in PEOPLE or c.get('voice') in ROLES else []
        L += (['girl', 'boy'] if girl else ['boy', 'girl']) if age == 'kid' else (['dadi', 'amma', 'lady'] if girl else ['dada', 'story', 'uncle']) if age == 'old' else []
        L += ['beast', 'gravel', 'saga'] if k in ('lion', 'tiger', 'bear', 'crocodile', 'elephant') else ['squeak', 'boy', 'girl'] if k in ('mouse', 'rabbit', 'frog', 'parrot', 'egg') else ['sly', 'fresh', 'uncle'] if k in ('fox', 'crow', 'snake', 'cat') else ['saga', 'sly', 'dada'] if k in ('ghost', 'skeleton') else []
        L += ['lady', 'bright', 'amma', 'girl'] if girl else ['uncle', 'epic', 'story', 'fresh', 'gravel', 'sly', 'boy'] if c.get('build') == 'big' or re.search(r'papa|father|baap|chacha|kaka|uncle|mama|seth|raja|king|pita', f'{c["id"]} {c.get("name", "")} {c.get("nature", "")}', re.I) else ['fresh', 'uncle', 'sly', 'epic', 'story', 'gravel', 'boy']; out[c['id']] = v = next((x for x in L if x not in used), L[0]); used.add(v)
    return out
