"""Style pack loader."""
from . import paths
from .util import read_json

ALIASES = {'stickman': 'stickman-2d', 'stick-figure': 'stickman-2d', 'zach-3d-films': 'zach-3d-whatif', 'zach-d-films': 'zach-3d-whatif',
           'roblox': 'roblox-cinematic', 'minimalistic-graphics': 'minimalistic'}


def ids():
    return sorted(p.parent.name for p in paths.STYLES.glob('*/pack.json'))


def load(style_id):
    sid = ALIASES.get(style_id, style_id)
    if sid not in ids():
        raise ValueError(f'unknown style "{style_id}"')
    d = paths.STYLES / sid
    pack = read_json(d / 'pack.json')
    pack['palette'] = read_json(d / 'palette.json')
    pack['captions'] = read_json(d / 'caption_defaults.json')
    pack['audio'] = read_json(d / 'audio_profile.json')
    pack['prompt'] = (d / 'prompt.md').read_text(encoding='utf-8')
    pack['kit'] = (d / 'kit.js').read_text(encoding='utf-8')
    return pack
