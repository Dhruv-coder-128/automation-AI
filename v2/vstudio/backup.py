"""A copy of everything the user has made in this app except the videos: styles, presets, series, topics, history, channel texts and pictures, settings.
It lies outside the project folder, so it is still there when that folder or its disk is lost. Sign-ins and keys are never in it."""
import json, os, re, time, zipfile
from pathlib import Path
from . import config, paths
from .util import log, read_json, write_json

WHERE = Path(os.environ.get('VSTUDIO_BACKUP') or Path.home() / 'Video Studio backup')
NOT = {'accounts.json', 'ai_services.json', 'ai_state.json', 'agy_accounts.json', 'agy_use.json', 'phone.json', 'limits.json', 'voice_limit.json', 'chirp_use.json', 'power.json', 'backup.json'}       # secrets, and what belongs to this PC or this day
DIRS, KEEP = ('channel', 'faces'), 10
NAME = re.compile(r'studio-\d{8}-\d{6}\.zip')
SW = paths.DATA / 'backup.json'


def _files():
    out = [f for f in sorted(paths.DATA.glob('*.json')) if f.name not in NOT]
    return out + [f for d in DIRS for f in sorted((paths.DATA / d).glob('*')) if f.is_file()]


def make(why='by hand'):
    WHERE.mkdir(parents=True, exist_ok=True); f = WHERE / time.strftime('studio-%Y%m%d-%H%M%S.zip'); part = f.with_suffix('.part')
    with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED) as z:
        for x in _files():
            rel = x.relative_to(paths.DATA).as_posix()
            if x.suffix == '.json' and isinstance(d := read_json(x, None), dict) and '_' in d:       # "_" holds locked keys everywhere in this app
                z.writestr(rel, json.dumps({k: v for k, v in d.items() if k != '_'}, ensure_ascii=False))
            else:
                z.write(x, rel)
        z.writestr('settings.json', json.dumps({k: v for k, v in config.load().items() if not config.SECRET(k)}, ensure_ascii=False)); z.writestr('about.json', json.dumps({'at': time.time(), 'why': why}))
    part.replace(f)
    for old in sorted(WHERE.glob('studio-*.zip'))[:-KEEP]:
        if NAME.fullmatch(old.name):
            old.unlink(missing_ok=True)
    return f.name


def back(name):
    """puts a copy back. What is there now is copied first, so this can be undone too."""
    if not NAME.fullmatch(str(name)) or not (WHERE / name).is_file():
        raise ValueError('this copy is not there any more')
    with zipfile.ZipFile(WHERE / name) as z:
        want = {}
        for i in z.infolist():
            if i.filename in ('about.json', 'settings.json') or i.file_size > 30_000_000 or not re.fullmatch(r'(?:(?:channel|faces)/)?[\w\-]+\.(?:json|jpg|jpeg|png|webp)', i.filename) or i.filename in NOT:
                continue
            want[i.filename] = z.read(i)
            if i.filename.endswith('.json'):
                json.loads(want[i.filename])                                      # a damaged copy changes nothing
        sets = json.loads(z.read('settings.json')) if 'settings.json' in z.namelist() else {}
    make('before a copy was put back')
    for rel, raw in want.items():
        f = paths.DATA / rel; f.parent.mkdir(parents=True, exist_ok=True); lock = (read_json(f, None) or {}).get('_') if rel == 'my_models.json' else None
        t = f.with_name(f.name + '.new'); t.write_bytes(raw); t.replace(f)
        if lock:
            write_json(f, {**json.loads(raw), '_': lock})
    config.save({k: v for k, v in sets.items() if not config.SECRET(k)}); log(f'{len(want)} files put back from {name}', 'backup')
    return len(want)


def card():
    L = []
    for f in sorted(WHERE.glob('studio-*.zip'), reverse=True)[:KEEP]:
        if NAME.fullmatch(f.name):
            L.append({'name': f.name, 'at': f.stat().st_mtime, 'kb': round(f.stat().st_size / 1000)})
    return {'on': bool(read_json(SW, {}).get('on')), 'where': str(WHERE), 'list': L}


def switch(on):
    write_json(SW, {'on': bool(on)}); return card()


def daily():
    """once a day while the switch is on."""
    c = card()
    if c['on'] and (not c['list'] or time.time() - c['list'][0]['at'] > 86400):
        make('by itself')
