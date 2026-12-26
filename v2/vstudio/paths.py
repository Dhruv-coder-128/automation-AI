"""All filesystem locations in one place + the path-containment guard used by every file route."""
import json, os, sys
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
ENGINE = V2 / 'engine'
STYLES = V2 / 'styles'
WEB = V2 / 'web'
ASSETS = Path(os.environ.get('VSTUDIO_ASSETS') or V2 / 'assets')
OUTPUT = Path(os.environ.get('VSTUDIO_OUTPUT') or V2 / 'output')
CACHE = Path(os.environ.get('VSTUDIO_CACHE') or V2 / 'cache')
DATA = Path(os.environ.get('VSTUDIO_DATA') or V2 / 'data')
KIT = Path(os.environ.get('VSTUDIO_KIT') or V2.parent / '_repos' / 'claude-animation-skills' / 'kit')
REFS = V2.parent / 'references' / 'sheets'


def is_wide(p: Path) -> bool:
    """a long 16:9 film for YouTube, or an upright short?"""
    try:
        return bool(json.loads((p / 'request.json').read_text(encoding='utf-8')).get('wide'))
    except (OSError, ValueError):
        return False


def final(p: Path) -> Path:
    """the finished film of a project."""
    return p / ('final_16x9.mp4' if is_wide(p) else 'final_9x16.mp4')


def film(p: Path) -> Path:
    """the same in full quality, also when only a preview is here and the film itself is in Google Drive (drive.py)."""
    from . import drive
    return drive.full(p)


def venv_python() -> str:
    for p in (KIT / '.venv' / 'Scripts' / 'python.exe', KIT / '.venv' / 'bin' / 'python'):
        if p.exists():
            return str(p)
    return sys.executable


def safe_path(base: Path, *parts: str) -> Path:
    """Resolve base/parts and refuse anything that escapes base (.., absolute paths, drive letters, symlinks)."""
    base = base.resolve()
    for p in parts:
        if not p or '\x00' in p or ':' in p or Path(p).is_absolute() or p.startswith(('/', '\\')):
            raise ValueError('unsafe path')
    f = base.joinpath(*parts).resolve()
    if base not in f.parents:
        raise ValueError('path escapes base')
    return f
