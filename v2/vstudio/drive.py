"""Finished videos go to the user's own Google Drive, into the folder "AI videos". The studio may only see files it put there itself (scope drive.file).
The upload is checked byte for byte (size and MD5) before anything on this PC gets smaller; then a small preview stays here under the old name,
so every page still works, and the full film is fetched back by itself whenever something needs it (posting, a new cover, Shorts out of a film).

Two ways: 'app' puts the whole folder of every finished video into the folder of Google's own program "Google Drive for desktop" (desk.py: no key, only
its normal sign-in, any account). The folder keeps its name, so it can be put back into v2/output by hand or with the button (bring),
'key' sends them with a key of the user's own Google project."""
import base64, hashlib, io, json, os, re, secrets, shutil, subprocess, threading, time, urllib.parse
from pathlib import Path
from . import desk, jobs, paths, power, publish, vault
from .util import log, read_json, write_json

FILE = paths.DATA / 'drive.json'; NAME = 'drive.json'                       # the account and the switches; in a project: where its film is
SCOPE = 'https://www.googleapis.com/auth/drive.file'; API = 'https://www.googleapis.com/drive/v3'; UP = 'https://www.googleapis.com/upload/drive/v3/files'
KEEP = {'posted': 'until it is posted, at most two days', 'now': 'only until Drive has it', 'always': 'for ever'}
DEFAULT = {'on': False, 'keep': 'posted', 'folder': 'AI videos', 'old': False}
_lock, _tok, _pending = threading.RLock(), {}, {}; _busy = {'project': '', 'pct': 0}


def settings():
    return {**DEFAULT, **{k: v for k, v in read_json(FILE, {}).items() if k in DEFAULT}}


def save(d):
    with _lock:
        s = read_json(FILE, {})
        for k in ('on', 'old'):
            if isinstance(d.get(k), bool):
                s[k] = d[k]
        if d.get('keep') in KEEP:
            s['keep'] = d['keep']
        if isinstance(d.get('folder'), str) and (n := re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', d['folder']).strip()[:60]) and n != settings()['folder']:
            s['folder'] = n; s.pop('folder_id', None)
        write_json(FILE, s)
    return settings()


def app():
    return read_json(FILE, {}).get('how') == 'app'


def connected():
    d = read_json(FILE, {})
    if d.get('how') == 'app':
        return desk.there(d.get('base'))
    return bool(d.get('_')) and not d.get('problem')


def use(base):
    """from now on the films go into this Drive of Google's own program."""
    if base not in desk.find():
        raise ValueError('Google Drive is not open on this PC, or nobody is signed in to it yet')
    with _lock:
        d = read_json(FILE, {}); d.update(how='app', base=base, on=True, problem='', note=''); [d.pop(k, None) for k in ('folder_id', 'space', 'mail')]; write_json(FILE, d); _tok.clear()
    for x in paths.OUTPUT.glob('*/' + NAME):                        # films that are not in this Drive go there again
        r = read_json(x, {})
        if r.get('path') and not r.get('small') and not (Path(base) / r['path']).exists():
            x.unlink(missing_ok=True)


# ---------------------------------------------------------------- the account
def _key(who, client='', secret=''):
    """the key the sign-in uses. A Google project "for personal use" only lets in the account that made it (support.google.com/cloud/answer/15549945),
    so the Drive of another account than the one of the channel needs a key made with that other account."""
    client, secret = str(client or '').strip(), str(secret or '').strip()
    if who == 'channel':
        yt = vault.secret('youtube')
        if not yt.get('client'):
            raise ValueError('YouTube is not connected yet, so its key cannot be used: choose "Another account"')
        return yt['client'], yt['secret']
    if not client and not secret:
        old = vault.unlock(read_json(FILE, {}).get('own')) or {}; client, secret = old.get('client', ''), old.get('secret', '')
    if not re.fullmatch(r'[\w-]+\.apps\.googleusercontent\.com', client):
        raise ValueError('choose the file from Google first, or copy the Client ID: it ends with .apps.googleusercontent.com')
    if len(secret) < 12:
        raise ValueError('the client secret is missing or too short')
    return client, secret


def begin(port, who='own', client='', secret=''):
    """the address of Google's own sign-in page."""
    client, secret = _key(who, client, secret)
    state = 'gd-' + secrets.token_urlsafe(24); check = secrets.token_urlsafe(48); back = f'http://127.0.0.1:{port}'; _pending.clear(); _pending[state] = {'check': check, 'back': back, 'at': time.time(), 'client': client, 'secret': secret, 'own': who != 'channel'}
    return publish.NET['g_auth'] + '?' + urllib.parse.urlencode({'client_id': client, 'redirect_uri': back, 'response_type': 'code', 'scope': SCOPE, 'access_type': 'offline', 'prompt': 'select_account consent', 'state': state,
                                                                 'code_challenge': base64.urlsafe_b64encode(hashlib.sha256(check.encode()).digest()).rstrip(b'=').decode(), 'code_challenge_method': 'S256'})


def finish(q):
    s = _pending.pop(q.get('state', ''), None)
    if not s or time.time() - s['at'] > 1800:
        raise ValueError('this sign-in is too old or did not start here: press Connect again')
    if q.get('error') or not q.get('code'):
        raise ValueError('the permission was not given')
    key = {'client': s['client'], 'secret': s['secret']}; t = publish.call(publish.NET['g_token'], {'code': q['code'], 'client_id': key['client'], 'client_secret': key['secret'], 'redirect_uri': s['back'], 'grant_type': 'authorization_code', 'code_verifier': s['check']})
    if SCOPE not in t.get('scope', '').split() or not t.get('refresh_token'):
        raise ValueError('the box for Google Drive was not ticked: press Connect again and tick it')
    with _lock:
        d = read_json(FILE, {}); d.update({'_': vault.lock({**key, 'refresh': t['refresh_token']}), **({'own': vault.lock(key)} if s['own'] else {}), 'problem': '', 'on': True, 'how': 'key'}); [d.pop(k, None) for k in ('folder_id', 'space', 'mail', 'note', 'base')]; write_json(FILE, d); _tok.clear()
    try:
        space()
    except publish.PostError as e:                                    # the switch in the Google project is still off: said on the card
        _note(str(e), e.auth)
        if e.auth:                                                    # never "connected" when it cannot work
            raise ValueError(str(e)) from None
    m = read_json(FILE, {}).get('mail'); return 'Google Drive' + (f' of {m}' if m else '')


def drop():
    with _lock:
        d = read_json(FILE, {})
        for k in (('how', 'base', 'problem', 'space', 'note') if d.get('how') == 'app' else ('_', 'how', 'problem', 'folder_id', 'space', 'mail', 'note')):
            d.pop(k, None)
        write_json(FILE, {**d, 'on': False}); _tok.clear()


GONE = 'The Google project this key belongs to was deleted at Google, so nothing can be sent with it. Make a new key with the steps below, or bring the project back.'


def again():
    """the user has put something right at Google: forget the old complaint and try."""
    if app():
        return _note('')
    with _lock:
        d = read_json(FILE, {}); d.update(problem='', note=''); d.pop('space', None); write_json(FILE, d); _tok.clear()
    try:
        space()
    except publish.PostError as e:
        _note(str(e), e.auth)


def _auth():
    if time.time() > _tok.get('until', 0) - 120:
        s = vault.unlock(read_json(FILE, {}).get('_'))
        if not s.get('refresh'):
            raise publish.PostError('Google Drive is not connected', auth=True)
        r = publish.call(publish.NET['g_token'], {'client_id': s['client'], 'client_secret': s['secret'], 'refresh_token': s['refresh'], 'grant_type': 'refresh_token'}); _tok.update(t=r['access_token'], until=time.time() + int(r.get('expires_in') or 3600))
    return {'Authorization': 'Bearer ' + _tok['t']}


def _call(path, body=None, method=None, **q):
    try:
        return publish.call(f'{API}{path}?{urllib.parse.urlencode(q)}', None if body is None else json.dumps(body, ensure_ascii=False).encode(), {**_auth(), **({'Content-Type': 'application/json; charset=UTF-8'} if body is not None else {})}, method)
    except publish.PostError as e:
        if e.reason == 'accessNotConfigured':
            raise publish.PostError('the Google Drive API is not switched on yet in your Google project: open the link below, press Enable, wait a minute, then press Try again', reason=e.reason) from None
        if re.search(r'project\b.{0,40}\bdeleted', str(e), re.I) or e.reason in ('deleted_client', 'invalid_client'):      # the sign-in itself still works then, but nothing can be stored
            raise publish.PostError(GONE, auth=True, reason='gone') from None
        raise


def _folder(fresh=False):
    d = read_json(FILE, {}); n = settings()['folder']
    if d.get('folder_id') and not fresh:
        return d['folder_id']
    kind = 'application/vnd.google-apps.folder'; safe = n.replace('\\', '\\\\').replace("'", "\\'"); have = _call('/files', q=f"name = '{safe}' and mimeType = '{kind}' and trashed = false", fields='files(id)').get('files') or []
    i = have[0]['id'] if have else _call('/files', {'name': n, 'mimeType': kind}, 'POST', fields='id')['id']
    with _lock:
        write_json(FILE, {**read_json(FILE, {}), 'folder_id': i})
    return i


# ---------------------------------------------------------------- there and back
def _md5(f):
    h = hashlib.md5()
    with open(f, 'rb') as x:
        while b := x.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def _elsewhere(d):
    """the film was sent another way, or to the Drive of another account."""
    if app():
        return not d.get('path')
    m = read_json(FILE, {}).get('mail'); return bool(d.get('path')) or bool(m and d.get('mail') and m != d['mail'])


def _at(d):
    """where a film of the 'app' way is on this PC."""
    return Path(read_json(FILE, {}).get('base') or '?:/') / d['path']


def where(p):
    """what is known about the film of a project: {} when Drive does not have the present version."""
    d = read_json(p / NAME, {}); f = paths.final(p)
    if _elsewhere(d) and not d.get('small'):                       # it is in the Drive of an account that was used before: the present one gets it too
        return {}
    return d if (d.get('id') or d.get('path')) and f.exists() and d.get('mtime') == f.stat().st_mtime and f.stat().st_size == (d.get('small') or d['size']) else {}


def is_small(p):
    d = read_json(p / NAME, {}); f = paths.final(p); return bool(d.get('small')) and f.exists() and f.stat().st_size == d['small']


def home():
    b = read_json(FILE, {}).get('base')
    if not app() or not desk.there(b):
        raise ValueError('Google Drive is not open on this PC')
    f = Path(b) / settings()['folder']; f.mkdir(exist_ok=True); return f


def _same(a, b):
    return a.stat().st_size == b.stat().st_size and _md5(a) == _md5(b)


def _put(a, b):
    """one file, with its date: covers, subtitles and checks belong to the date of the film."""
    b.parent.mkdir(parents=True, exist_ok=True); size = a.stat().st_size
    with open(a, 'rb') as x, open(b, 'wb') as y:
        while c := x.read(4 << 20):
            y.write(c)
            if size > 5e6:
                _busy['pct'] = round(100 * y.tell() / size)
    t = a.stat(); os.utime(b, (t.st_atime, t.st_mtime))


def _files(p):
    """everything of a video except the film itself (it may be the small preview here) and what is only true for this PC."""
    film = paths.final(p).name; out = {}
    for r, _, names in os.walk(p):
        for n in names:
            q = Path(r) / n; rel = q.relative_to(p).as_posix()
            if rel not in (NAME, film) and '.part' not in n:
                try:
                    s = q.stat(); out[rel] = [s.st_size, s.st_mtime]
                except OSError:                                       # just being replaced
                    pass
    return out


def _behind(p, d):
    """files that are new or changed since they were copied."""
    have = d.get('files') or {}; return {k: v for k, v in _files(p).items() if have.get(k) != v}


def _rest(p):
    """the other files of the video: photos, sound, story. Files that vanished here stay in Drive."""
    d = read_json(p / NAME, {}); to = _at(d).parent; done = dict(d.get('files') or {}); todo = _behind(p, d); old = time.time()
    if not todo:
        return
    _busy.update(project=p.name, pct=0)
    try:
        for n, (rel, sig) in enumerate(todo.items(), 1):
            if jobs.posting() or jobs.busy(p.name):                   # later: nothing is copied while the video changes or something is posted
                break
            if (p / rel).exists():
                _put(p / rel, to / rel); done[rel] = sig
            _busy['pct'] = round(100 * n / len(todo))
            if time.time() - old > 20:
                old = time.time(); _keep_files(p, done)
    except OSError as e:
        raise publish.PostError(f'the folder of Google Drive could not be written ({type(e).__name__}): is the Google Drive program open and signed in?', retry=True) from None
    finally:
        _keep_files(p, done); _busy.update(project='', pct=0)


def _keep_files(p, done):
    d = read_json(p / NAME, {})
    if d.get('path'):
        write_json(p / NAME, {**d, 'files': done})


def _flat(d):
    """sent by an earlier version: the film alone, without a folder."""
    return bool(d.get('path')) and len(Path(d['path']).parts) == 2


def _move(p):
    """a film that was sent alone moves into the folder of its video; Google does not need it a second time."""
    d = read_json(p / NAME, {}); a = _at(d); b = home() / p.name / paths.final(p).name
    if a.exists():
        b.parent.mkdir(exist_ok=True); os.replace(a, b); os.utime(b, (d['mtime'], d['mtime']))
    elif not d.get('small'):                                        # removed there: it goes again
        (p / NAME).unlink(missing_ok=True); return
    write_json(p / NAME, {**d, 'path': b.relative_to(read_json(FILE, {})['base']).as_posix()})


def _copy(p):
    """the 'app' way: into the folder; Google's program does the rest. Read back and compared before it counts."""
    f = paths.final(p); size, mt = f.stat().st_size, f.stat().st_mtime; base = Path(read_json(FILE, {})['base']); old = read_json(p / NAME, {}); _busy.update(project=p.name, pct=0)
    try:
        to = home() / p.name / f.name
        if shutil.disk_usage(base).free < size + 500e6:
            raise publish.PostError('there is no room for the next video: ' + ('disk C of this PC is almost full, and Google Drive needs it while it sends' if desk.local(base) else 'this Google Drive is full'))
        if not (to.exists() and _same(f, to)):                       # put back by hand from Drive: it is there already
            to.unlink(missing_ok=True); _put(f, to)                   # a new file, so "has it been sent" is asked anew
            if not _same(f, to) or f.stat().st_mtime != mt:
                to.unlink(missing_ok=True); raise publish.PostError('the copy in Google Drive is not the same as the film; nothing was removed here, it is copied again later', retry=True)
    except OSError as e:
        raise publish.PostError(f'the folder of Google Drive could not be written ({type(e).__name__}): is the Google Drive program open and signed in?', retry=True) from None
    finally:
        _busy.update(project='', pct=0)
    write_json(p / NAME, {'path': to.relative_to(base).as_posix(), 'size': size, 'md5': _md5(f), 'mtime': mt, 'at': time.time(), 'files': old.get('files') or {}}); log(f'"{p.name}" is in the Google Drive folder ({round(size / 1e6)} MB)', 'drive'); _rest(p); return read_json(p / NAME)


def safe(p):
    """may the folder leave this PC? With Google's program on: only when Drive really has all of it."""
    if not (app() and settings()['on']):
        return True
    d = read_json(p / NAME, {}); return bool(d.get('path')) and (bool(d.get('small')) or bool(where(p)) and bool(desk.sent(_at(d)))) and not _behind(p, d)


def away():
    """videos that are in Drive, but not on this PC (any more)."""
    if not app() or not connected():
        return []
    out = []
    try:
        for x in sorted((Path(read_json(FILE, {})['base']) / settings()['folder']).iterdir(), key=lambda x: x.name, reverse=True):
            if re.fullmatch(r'\d{4}-\d\d-\d\d-[A-Za-z0-9._-]{3,79}', x.name) and not (paths.OUTPUT / x.name).exists() and (x / 'request.json').exists():
                out.append({'id': x.name, 'title': (read_json(x / 'storyboard.json', {}) or {}).get('title') or x.name})
    except OSError:
        pass
    return out


def bring(pid):
    """the whole folder of a video back from Drive."""
    if pid not in [x['id'] for x in away()]:
        raise ValueError('this video is not in the Google Drive folder, or it is on this PC already')
    if not _run.acquire(timeout=5):
        raise ValueError('Google Drive is busy with another video: try again in a minute')
    try:
        src = home() / pid; tmp = paths.OUTPUT / f'.back-{pid}'; shutil.rmtree(tmp, ignore_errors=True); all_ = [Path(r) / n for r, _, ns in os.walk(src) for n in ns if n != NAME]; whole = sum(x.stat().st_size for x in all_)
        if shutil.disk_usage(paths.OUTPUT).free < whole + 1e9:
            raise ValueError(f'this PC needs {whole / 1e9 + 1:.1f} GB of free space for it')
        _busy.update(project=pid, pct=0); got = 0
        for x in all_:
            b = tmp / x.relative_to(src); b.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(x, b); got += x.stat().st_size; _busy.update(project=pid, pct=round(100 * got / max(1, whole)))
            if b.stat().st_size != x.stat().st_size:
                raise ValueError('a file did not arrive whole: try again')
        f = paths.final(tmp)
        if f.exists():                                             # Drive has it: it does not go there again
            write_json(tmp / NAME, {'path': f'{settings()["folder"]}/{pid}/{f.name}', 'size': f.stat().st_size, 'md5': _md5(f), 'mtime': f.stat().st_mtime, 'at': time.time(), 'back': time.time(), 'files': _files(tmp)})
        os.replace(tmp, paths.OUTPUT / pid); return pid
    except OSError as e:
        raise ValueError(f'the video could not be fetched from Google Drive ({type(e).__name__}): is the program open and the internet on?') from None
    finally:
        _busy.update(project='', pct=0); _run.release(); shutil.rmtree(paths.OUTPUT / f'.back-{pid}', ignore_errors=True)


def send(p):
    """uploads the finished film and makes sure that Drive has exactly this file."""
    if app():
        return _copy(p)
    f = paths.final(p); size, mt = f.stat().st_size, f.stat().st_mtime; t = publish.texts(p); md5 = _md5(f); title = re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', re.sub(r'\s*#\S+', '', t['title'])).strip()[:100] or p.name
    old = read_json(p / NAME, {}); old = {} if old.get('path') else old; meta = {'name': f'{p.name[:10]} {title}.mp4', 'description': (t['title'] + '\n\n' + t['description'])[:4000], 'mimeType': 'video/mp4'}; at = 0; sess = ''; slow = 0; got = {}; _busy.update(project=p.name, pct=0)
    try:
        while not got.get('id'):
            try:
                if not sess:
                    new = not old.get('id'); body = {**meta, **({'parents': [_folder(slow > 0)]} if new else {})}          # built again: the file in Drive becomes the new version
                    try:
                        _, h, _ = publish.call(UP + ('' if new else '/' + old['id']) + '?uploadType=resumable&fields=id,size,md5Checksum,webViewLink', json.dumps(body, ensure_ascii=False).encode(), {**_auth(), 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': str(size), 'X-Upload-Content-Type': 'video/mp4'}, 'POST' if new else 'PATCH', full=True)
                    except publish.PostError as e:
                        if e.code == 404 and slow < 3:                    # the file or the folder was deleted in Drive: a new one
                            old, slow = {}, slow + 1; continue
                        raise
                    sess = h.get('Location') or ''; u = urllib.parse.urlsplit(sess)
                    if u.scheme != 'https' or not (u.hostname or '').endswith('.googleapis.com'):
                        raise publish.PostError('Google Drive gave no upload address', retry=True)
                    at = 0
                if at < 0:
                    code, h, r = publish.call(sess, b'', {'Content-Range': f'bytes */{size}'}, 'PUT', full=True)
                else:
                    with open(f, 'rb') as x:
                        x.seek(at); part = x.read(publish.CHUNK)
                    code, h, r = publish.call(sess, publish._Counted(io.BytesIO(part), len(part)), {'Content-Length': str(len(part)), 'Content-Range': f'bytes {at}-{at + len(part) - 1}/{size}'}, 'PUT', publish.STALL, full=True)
                if code == 308:
                    m = re.search(r'-(\d+)', h.get('Range') or ''); at = int(m[1]) + 1 if m else 0; slow = 0; _busy['pct'] = round(100 * at / size); continue
                got = r
                if not got.get('id'):
                    raise publish.PostError('Google Drive did not confirm the video', retry=True)
            except publish.PostError as e:
                slow += 1
                if e.code in (404, 410):
                    sess = ''
                if e.code == 401 and slow < 3:
                    _tok.clear(); continue
                if not e.retry and e.code not in (404, 410) or slow > 5:
                    raise
                time.sleep(publish.WAIT * min(60, 3 * 2 ** slow)); at = -1 if sess else 0
    finally:
        _busy.update(project='', pct=0)
    if int(got.get('size') or 0) != size or got.get('md5Checksum') != md5:
        got = {**got, **_call('/files/' + got['id'], fields='id,size,md5Checksum,webViewLink')}
    if int(got.get('size') or 0) != size or got.get('md5Checksum') != md5:
        raise publish.PostError('the copy in Google Drive is not the same as the film; nothing was removed here, it is sent again later', retry=True)
    if not f.exists() or f.stat().st_mtime != mt:
        raise publish.PostError('the film was made again while it was sent', retry=True)
    d = {'id': got['id'], 'url': got.get('webViewLink') or f'https://drive.google.com/file/d/{got["id"]}/view', 'size': size, 'md5': md5, 'mtime': mt, 'at': time.time(), 'mail': read_json(FILE, {}).get('mail') or ''}; write_json(p / NAME, d); log(f'Google Drive has "{title}" ({round(size / 1e6)} MB)', 'drive'); return d


def shrink(p):
    """Drive has the film: here a small preview takes its place. Its date stays, because covers, subtitles and checks belong to that date."""
    d = where(p); f = paths.final(p)
    if not d or d.get('small') or f.stat().st_size != d['size'] or _md5(f) != d['md5']:
        return False
    if d.get('path'):
        g = _at(d); i = desk.sent(g)
        if not i and g.exists():                                                                     # still only on this PC: the film must stay
            return False
        far = {'trashed': not g.exists(), 'md5Checksum': _md5(g) if g.exists() else ''}; d.update(id=i, url=f'https://drive.google.com/file/d/{i}/view')
    else:
        far = _call('/files/' + d['id'], fields='size,md5Checksum,trashed')                          # still there right now?
    if far.get('trashed') or far.get('md5Checksum') != d['md5']:
        (p / NAME).unlink(missing_ok=True)
        with _lock:
            write_json(FILE, {k: v for k, v in read_json(FILE, {}).items() if k != 'folder_id'})
        return False
    tmp = p / 'preview.part.mp4'; w = '640:360' if paths.is_wide(p) else '360:640'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(f), '-vf', f'scale={w}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '30', '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', str(tmp)], check=True, timeout=900, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if tmp.stat().st_size >= d['size']:
        tmp.unlink(); return False
    write_json(p / NAME, {**d, 'small': tmp.stat().st_size}); os.utime(tmp, (d['mtime'], d['mtime'])); os.replace(tmp, f); return True


def full(p):
    """the film in full quality: fetched back from Drive when only the preview is here. Every part that reads the picture or sound of a finished film asks here."""
    f = paths.final(p)
    if not is_small(p):
        return f
    import urllib.request
    with _lock:
        if not is_small(p):
            return f
        d = read_json(p / NAME); tmp = p / 'final.part.mp4'
        if d.get('path'):
            log('fetching the film back from Google Drive', 'drive')
            try:
                shutil.copyfile(_at(d), tmp)
            except OSError:
                tmp.unlink(missing_ok=True); raise publish.PostError(f'the full film is in your Google Drive ("{d["path"]}"), but the Google Drive program is not open on this PC, or the film was removed there', retry=True) from None
            return _back(p, d, tmp)
        if app():
            raise publish.PostError('the full film was sent with a key: connect that way again in Settings, or download it from Drive')
        if _elsewhere(d):
            raise publish.PostError(f'the full film is in the Google Drive of {d["mail"]}: connect that account again in Settings, or download it there')
        log('fetching the film back from Google Drive', 'drive')
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{API}/files/{d["id"]}?alt=media', headers={**_auth(), 'User-Agent': 'VideoStudio/2'}), timeout=60) as r, open(tmp, 'wb') as o:
                while b := r.read(1 << 20):
                    o.write(b)
        except OSError as e:
            tmp.unlink(missing_ok=True); raise publish.PostError(f'the film could not be fetched from Google Drive ({type(e).__name__}); is the file still in the folder "{settings()["folder"]}"?', retry=True) from None
        return _back(p, d, tmp)


def _back(p, d, tmp):
    if tmp.stat().st_size != d['size'] or _md5(tmp) != d['md5']:
        tmp.unlink(missing_ok=True); raise publish.PostError('the film in Google Drive is not the one that was sent', retry=True)
    f = paths.final(p); os.utime(tmp, (d['mtime'], d['mtime'])); os.replace(tmp, f); d.pop('small'); write_json(p / NAME, {**d, 'back': time.time()}); return f


# ---------------------------------------------------------------- by itself
def _done(p):
    from . import auto
    return auto.finished(p) and not jobs.busy(p.name)


def due():
    """(films to send, films that may get small), newest first. Films from before the switch was turned on only when the user asked for them."""
    s = settings(); since = read_json(FILE, {}).get('since', 0); up, small = [], []
    for p in sorted((x for x in paths.OUTPUT.glob('*') if x.is_dir()), key=lambda x: x.name, reverse=True):
        f = paths.final(p)
        if not f.exists() or is_small(p) or not _done(p) or not s['old'] and f.stat().st_mtime < since:
            continue
        if not where(p):
            up.append(p); continue
        d = where(p)
        if d.get('path') and not desk.sent(_at(d)):                 # Google's program has not sent it yet
            if desk.there(read_json(FILE, {}).get('base')) and not _at(d).exists():        # removed from the folder before it was sent: once more
                up.append(p)
            continue
        posted = [v for v in publish.posted(p).values() if v.get('state') == 'live']; rest = max(d['at'], d.get('back', 0))
        if s['keep'] == 'now' and time.time() - rest > 600 or s['keep'] == 'posted' and (posted and time.time() - rest > 3600 or time.time() - rest > 2 * 86400):
            small.append(p)
    return up, small


def tick():
    """one round of the background: called every few minutes, one film at a time."""
    if not connected() or not settings()['on'] or jobs.posting() or not _run.acquire(blocking=False):
        return
    try:
        d = read_json(FILE, {})
        if not d.get('since'):
            write_json(FILE, {**d, 'since': time.time() - 3 * 86400})
        if app():
            for x in paths.OUTPUT.glob('*/' + NAME):
                if _flat(read_json(x, {})) and not jobs.busy(x.parent.name):
                    _move(x.parent)
        up, small = due()
        for p in up[:1]:
            send(p)
        if app() and not up and time.time() - _tok.get('looked', 0) > 600:        # what changed since: posts, covers, new sound
            for x in sorted(paths.OUTPUT.glob('*/' + NAME), reverse=True):
                if read_json(x, {}).get('path') and not jobs.busy(x.parent.name) and not jobs.posting():
                    _rest(x.parent)
            _tok['looked'] = time.time(); n = sum(1 for x in paths.OUTPUT.glob('*/' + NAME) if (r := read_json(x, {})).get('path') and not r.get('small') and not desk.sent(_at(r)))
            with _lock:
                c = read_json(FILE, {}); w = c.get('wait') or {}
                if n != w.get('n'):                                                  # since when nothing reached Google any more
                    write_json(FILE, {**c, 'wait': {'n': n, 'at': time.time()}})
        for p in [] if power.out() else small[:2]:                 # making the preview is work for the processor: not on battery
            shrink(p)
        _note(''); space()
    except publish.PostError as e:
        log(f'Google Drive: {e}', 'drive', 'warn'); _note(str(e), e.auth)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        log(f'Google Drive: {type(e).__name__} {str(e)[:160]}', 'drive', 'warn')
    finally:
        _run.release()


_run = threading.Lock()


def _note(text, auth=False):
    with _lock:
        d = read_json(FILE, {})
        if d.get('note', '') != text or bool(d.get('problem')) != auth:
            write_json(FILE, {**d, 'note': text, 'problem': text if auth else ''})


def space():
    """how much room the account has left, at most once an hour."""
    d = read_json(FILE, {})
    if time.time() - (d.get('space') or {}).get('at', 0) < 3600:
        return
    if app():
        u = shutil.disk_usage(d['base']); mine = desk.local(d['base'])     # often Windows only knows the disk of this PC, not the plan
        with _lock:
            write_json(FILE, {**read_json(FILE, {}), 'space': {'used': 0 if mine else u.used, 'of': 0 if mine else u.total, 'at': time.time()}})
    else:
        q = _call('/about', fields='storageQuota,user(emailAddress)'); m = (q.get('user') or {}).get('emailAddress') or ''; q = q.get('storageQuota') or {}
        with _lock:
            write_json(FILE, {**read_json(FILE, {}), 'mail': m, 'space': {'used': int(q.get('usage') or 0), 'of': int(q.get('limit') or 0), 'at': time.time()}})


def card():
    d = read_json(FILE, {}); up, small = due() if connected() and settings()['on'] else ([], []); P = [x for x in paths.OUTPUT.glob('*/' + NAME)]; there = [read_json(x, {}) for x in P]; a = app(); here = connected(); going = sum(1 for x in there if here and x.get('path') and not x.get('small') and not desk.sent(_at(x))) if a else 0
    return {'how': 'app' if a else 'key' if d.get('_') else '', 'base': d.get('base') or '', 'program': desk.card(), 'going': going, 'stuck': sum(1 for x in there if a and here and x.get('path') and not x.get('small') and x.get('at', 0) < time.time() - 86400 and not desk.sent(_at(x))), 'away': away(), 'settings': settings(), 'keeps': KEEP, 'connected': connected(), 'linked': bool(d.get('_')), 'problem': d.get('problem') or '', 'note': d.get('note') or '', 'space': d.get('space'), 'mail': d.get('mail') or '', 'own': bool(d.get('own')), 'gone': d.get('problem') == GONE, 'youtube': bool(vault.info('youtube')), 'waiting': len(up), 'there': len(there), 'saved': sum(x['size'] - x['small'] for x in there if x.get('small')),
            'busy': dict(_busy) if _busy['project'] else None, 'folder': f'https://drive.google.com/drive/folders/{d["folder_id"]}' if d.get('folder_id') else ''}
