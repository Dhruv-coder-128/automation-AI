"""Google's own program "Google Drive for desktop" on this PC: is it there, whose Drive is open, was a file sent. It needs no key and no Google project,
only the normal sign-in of any account, and it does the uploading itself. Without the program every answer here is simply "no"."""
import glob, os, re, shutil, string, subprocess, threading
from pathlib import Path

PLACE = r'C:\Program Files\Google\Drive File Stream\*\GoogleDriveFS.exe'; WINGET = 'Google.GoogleDrive'
_job = {'state': '', 'msg': ''}                               # the installation the user started


def program():
    """the newest installed version, or None."""
    f = [Path(x) for x in glob.glob(PLACE)]; return max(f, key=lambda x: x.stat().st_mtime) if f else None


def _label(root):
    import ctypes
    b = ctypes.create_unicode_buffer(261); return b.value if ctypes.windll.kernel32.GetVolumeInformationW(root, b, 261, None, None, None, None, 0) else ''


def find():
    """the folders "My Drive" of everybody who is signed in: a drive letter of its own, or (mirrored) a folder in the user's home."""
    if os.name != 'nt':
        return []
    import ctypes
    out = []; bits = ctypes.windll.kernel32.GetLogicalDrives()
    for i, c in enumerate(string.ascii_uppercase):
        root = f'{c}:\\'
        if not bits >> i & 1 or c == 'C' or ctypes.windll.kernel32.GetDriveTypeW(root) not in (3, 4):       # a fixed or a network drive
            continue
        try:
            if 'google drive' in _label(root).lower() or (Path(root) / '.shortcut-targets-by-id').exists():
                d = Path(root) / 'My Drive'; d = d if d.is_dir() else next((x for x in sorted(Path(root).iterdir()) if x.is_dir() and x.name[0] not in '.$' and 'shared' not in x.name.lower()), None)       # Windows in another language
                if d:
                    out.append(str(d))
        except OSError:
            pass
    h = Path.home() / 'My Drive'
    try:
        if 'drivefs' in (h / 'desktop.ini').read_bytes().replace(b'\0', b'').decode('latin-1').lower():
            out.append(str(h))
    except OSError:
        pass
    return out


def local(base):
    """does Windows report the size of the PC's own disk for this Drive? (It does when the plan is large or shared; the real numbers are only at Google.)"""
    try:
        return shutil.disk_usage(base).total == shutil.disk_usage(Path.home()).total
    except OSError:
        return True


def there(base):
    return bool(base) and Path(base).is_dir()


def sent(f):
    """the id Google gave the file, or '' while it is only on this PC (also when that cannot be read: then nothing is ever removed here).
    Seen on 27 December 2026: "local-..." while it is being sent, 33 characters afterwards."""
    try:
        with open(f'{f}:user.drive.id', encoding='utf-8', errors='replace') as x:
            i = x.read(200).strip('\0 \r\n')
    except (OSError, ValueError):
        return ''
    return i if re.fullmatch(r'[\w-]{20,}', i) and not i.startswith('local') else ''


def start():
    """opens the program; when nobody is signed in, it shows its sign-in window."""
    p = program()
    if not p:
        raise ValueError('Google Drive is not installed yet')
    os.startfile(str(p))


def install():
    """the user pressed Install: Windows' own installer fetches the program from Google. Windows asks him once for permission."""
    if program() or _job['state'] == 'on':
        return
    w = shutil.which('winget')
    if not w:
        raise ValueError('This Windows cannot install it by itself: use the link next to the button')
    _job.update(state='on', msg='')

    def go():
        try:
            r = subprocess.run([w, 'install', '--id', WINGET, '-e', '--source', 'winget', '--silent', '--accept-source-agreements', '--accept-package-agreements'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1800, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if program():
                _job.update(state='done', msg=''); start()
            else:
                _job.update(state='failed', msg='It was not installed' + (f' (code {r.returncode & 0xffffffff:#x})' if r.returncode else '') + '. Press Install again and answer Yes when Windows asks. If it still fails, restart the PC once.')
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            _job.update(state='failed', msg=f'It was not installed ({type(e).__name__}): use the link next to the button')
    threading.Thread(target=go, daemon=True, name='install-drive').start()


def card():
    return {'installed': bool(program()), 'found': find(), **_job}
