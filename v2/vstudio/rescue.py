"""Takes the last change of the app back. Uses nothing else of the program, so it also works when the app no longer opens (undo_last_change.bat)."""
import hashlib, json, os, shutil, sys, time
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
SHOP = Path(os.environ.get('VSTUDIO_DATA') or V2 / 'data') / 'workshop'


def mark(f):
    try:
        return hashlib.sha256(f.read_bytes()).hexdigest()[:16]
    except OSError:
        return ''


def cards():
    out = []
    for f in sorted(SHOP.glob('*/card.json'), reverse=True):
        try:
            out.append(json.loads(f.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            pass
    return out


def undo(cid=None, root=V2):
    """put back the files as they were before change `cid` (or the last one that is in)."""
    c = next((c for c in cards() if c['state'] == 'in' and cid in (None, c['id'])), None)
    if not c:
        raise ValueError('There is no change to take back.')
    d = SHOP / c['id']
    moved = [f['name'] for f in c['files'] if mark(root / f['name']) != f['new']]
    if moved:
        raise ValueError('Something newer changed the same files (' + ', '.join(moved[:3]) + '). Take the newer change back first.')
    for f in sorted(c['files'], key=lambda f: f['name'].endswith('.py')):
        if f['old']:
            shutil.copyfile(d / 'before' / f['name'], root / f['name'])
        else:
            (root / f['name']).unlink(missing_ok=True)
    c.update(state='undone', at=time.time()); (d / 'card.json').write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding='utf-8'); return c


if __name__ == '__main__':
    try:
        c = undo(); print('Taken back:', c['wish'][:200].encode('ascii', 'replace').decode()); print('Now start the app again with start_app.bat')
    except (ValueError, OSError) as e:
        print(e); sys.exit(1)
