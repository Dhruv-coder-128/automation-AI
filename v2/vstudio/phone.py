"""The studio on the user's own phone, from anywhere, without opening the PC to the internet.

The server itself keeps listening on 127.0.0.1 only. Tailscale, a free program the user installs and signs in to on both devices, makes a private
encrypted line between them and hands the phone's requests to us (`tailscale serve`). It writes the account of the person who asks into a header that
nobody can fake through that line; only the account that owns this PC gets in. Off until the user switches it on."""
import json, os, re, shutil, subprocess, threading, time
from pathlib import Path
from . import jobs, paths
from .util import read_json, write_json

PORT = int(os.environ.get('VSTUDIO_PORT') or 8770)
QUIET = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
_ask = {'link': '', 'error': ''}; _seen = [0, None]


def _book():
    return paths.DATA / 'phone.json'


def saved():
    return {'on': False, 'awake': True, 'owner': '', 'hosts': [], **(read_json(_book(), {}) or {})}


def exe():
    for f in (shutil.which('tailscale'), r'C:\Program Files\Tailscale\tailscale.exe', '/Applications/Tailscale.app/Contents/MacOS/Tailscale'):
        if f and Path(f).is_file():
            return str(f)
    return ''


def line(fresh=False):
    """what Tailscale says about this PC: {running, owner, name, hosts}, or None when it is not installed."""
    if not exe():
        return None
    if not fresh and time.time() - _seen[0] < 5:
        return _seen[1]
    d = {'running': False, 'owner': '', 'name': '', 'hosts': [], 'phones': []}
    try:
        s = json.loads(subprocess.run([exe(), 'status', '--json'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=12, **QUIET).stdout or '{}'); me = s.get('Self') or {}
        name = (me.get('DNSName') or '').rstrip('.').lower()
        d = {'running': s.get('BackendState') == 'Running', 'owner': ((s.get('User') or {}).get(str(me.get('UserID'))) or {}).get('LoginName', ''), 'name': name,
             'hosts': [h for h in (name, name.split('.')[0], *(me.get('TailscaleIPs') or [])) if h],
             'phones': [p.get('HostName') or 'phone' for p in (s.get('Peer') or {}).values() if p.get('UserID') == me.get('UserID') and (p.get('OS') or '').lower() in ('android', 'ios')]}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    _seen[:] = [time.time(), d]; return d


def card():
    s, t = saved(), line(); up = bool(t and t['running'])
    return {'installed': t is not None, 'running': up, 'on': bool(s['on']), 'awake': bool(s['awake']), 'phones': t['phones'] if up else [],
            'url': f'http://{t["name"]}:{PORT}' if up and s['on'] and t['name'] else '', **_ask}


def picture():
    """the address as a QR code for the phone's camera; drawn here, so the address goes to nobody."""
    url = card()['url'].replace(':', r'\:'); f = paths.CACHE / 'phone.png'              # ffmpeg reads a bare colon as the next option
    if not url:
        return None
    f.parent.mkdir(parents=True, exist_ok=True); r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f"qrencodesrc=text='{url}':q=320:Q=360:level=M", '-frames:v', '1', '-update', '1', str(f)], capture_output=True, **QUIET)
    return f if r.returncode == 0 and f.exists() else None


def _serve(cmd, wait=10):
    """run `tailscale serve`; when it first needs a permission it prints a link and goes on after the click."""
    p = subprocess.Popen([exe(), 'serve', *cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', **QUIET); out = []

    def read():
        for x in p.stdout:
            out.append(x.strip()); m = re.search(r'https://login\.tailscale\.com/\S+', x)
            if m:
                _ask['link'] = m[0]
        if p.wait() == 0:
            _ask['link'] = ''
    th = threading.Thread(target=read, daemon=True); th.start(); end = time.time() + wait
    while th.is_alive() and time.time() < end and not _ask['link']:
        time.sleep(.2)
    if th.is_alive() and not _ask['link']:
        p.kill(); raise RuntimeError('Tailscale did not answer. Open it, check that it says Connected, then try again.')
    if not th.is_alive() and p.returncode:
        raise RuntimeError('Tailscale said: ' + (' '.join(x for x in out if x)[-220:] or f'error {p.returncode}'))


def switch(on):
    _ask.update(link='', error='')
    if on:
        t = line(True)
        if not t:
            raise ValueError('Install Tailscale on this PC first')
        if not t['running'] or not t['owner'] or not t['name']:
            raise ValueError('Open Tailscale on this PC and sign in first')
        _serve(['--bg', f'--http={PORT}', f'http://127.0.0.1:{PORT}'])
        write_json(_book(), {**saved(), 'on': True, 'owner': t['owner'], 'hosts': t['hosts']})
    else:
        write_json(_book(), {**saved(), 'on': False})                  # closed here at once, whatever Tailscale answers
        if exe():
            try:
                _serve([f'--http={PORT}', 'off'])
            except RuntimeError:
                pass
    return card()


def keep_awake(on):
    write_json(_book(), {**saved(), 'awake': bool(on)}); return card()


def allowed(headers):
    """may this request come in? Yes from this PC itself; through the private line only for the owner's own account."""
    host = (headers.get('Host') or '').lower(); host = host[1:].split(']')[0] if host.startswith('[') else host.split(':')[0]
    if not any(headers.get(h) for h in ('X-Forwarded-For', 'X-Forwarded-Host', 'X-Forwarded-Proto', 'Tailscale-User-Login')):
        return host in ('127.0.0.1', 'localhost')
    s = saved(); return bool(s['on'] and s['owner'] and host in s['hosts'] and (headers.get('Tailscale-User-Login') or '').lower() == s['owner'].lower())


def away(headers):
    return bool(headers.get('Tailscale-User-Login'))


def start():
    """a sleeping PC cannot answer the phone: stay awake while the switch says so (the screen may go dark)."""
    def loop():
        was = False
        while True:
            s = saved(); now = bool(s['on'] and s['awake'])
            if now != was:
                jobs.awake(now); was = now
            time.sleep(20)
    threading.Thread(target=loop, daemon=True, name='phone-awake').start()
