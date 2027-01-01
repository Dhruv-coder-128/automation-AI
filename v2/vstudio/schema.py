"""storyboard.json contract: JSON-schema validation plus tolerant normalisation. Unicode is preserved."""
import re, unicodedata
import jsonschema

CAPTION_MODES = ['1-word', '2-3-word', 'none']
SHOT = {
    'type': 'object', 'required': ['id', 'line', 'set', 'visual'],
    'properties': {
        'id': {'type': 'string', 'pattern': r'^s\d{2,3}$'}, 'line': {'type': 'string', 'minLength': 1}, 'set': {'type': 'string', 'minLength': 1},
        'visual': {'type': 'string'}, 'lighting': {'type': 'string'}, 'camera': {'type': 'string'}, 'blocking': {'type': 'string'}, 'duration': {'type': 'number', 'minimum': 0},
        'held_props': {'type': 'array', 'items': {'type': 'string'}}, 'custom_props': {'type': 'array', 'items': {'type': 'string'}},
        'actions': {'type': 'array', 'items': {'type': 'string'}}, 'hud': {'type': 'array', 'items': {'type': 'string'}},
        'caption_mode': {'enum': CAPTION_MODES}, 'caption_y': {'type': 'integer'}, 'highlight': {'type': 'array', 'items': {'type': 'string'}},
        'sfx': {'type': 'array', 'items': {'type': 'object', 'properties': {'name': {'type': 'string'}, 'at': {'type': 'number'}}}},
        'transition': {'type': 'string'}, 'media_query': {'type': 'string'}, 'speech': {'type': 'string'},
    },
}
STORYBOARD = {
    'type': 'object', 'required': ['title', 'shots'],
    'properties': {
        'title': {'type': 'string', 'minLength': 1}, 'yt_title': {'type': 'string'}, 'description': {'type': 'string'}, 'tags': {'type': 'array', 'items': {'type': 'string'}},
        'language': {'type': 'string'}, 'style': {'type': 'string'}, 'music': {'type': 'string'},
        'cast': {'type': 'array', 'items': {'type': 'object', 'required': ['id'], 'properties': {'id': {'type': 'string'}}}},
        'shots': {'type': 'array', 'minItems': 3, 'maxItems': 240, 'items': SHOT},
    },
}
SFX = ['whoosh', 'pop', 'impact', 'boom', 'riser', 'click', 'ding', 'footsteps', 'glitch', 'heartbeat', 'splash', 'swish']
TRANSITIONS = ['cut', 'flash', 'fade', 'whip', 'zoom', 'spin', 'glitch', 'wipe', 'iris', 'blinds', 'tear', 'dots', 'blocks', 'doors', 'stripes', 'rings', 'ink', 'slats', 'shutter', 'clock', 'page', 'brush', 'curtain', 'teeth', 'planks', 'checker', 'corner', 'push', 'fall', 'stretch', 'pixel', 'burn', 'shake', 'fold', 'split2']
MOODS = ['playful', 'tense', 'cinematic', 'news', 'lofi', 'mystery', 'epic']


def clean(s, n=600):
    """NFC, drop control characters, collapse spaces. Devanagari / Gujarati / emoji-free punctuation all survive."""
    s = unicodedata.normalize('NFC', str(s or ''))
    s = ''.join(c for c in s if c in '\n\t' or unicodedata.category(c) not in ('Cc', 'Cs', 'Co', 'Cn'))
    return re.sub(r'\s+', ' ', s).strip()[:n]


def _list(v, n=8, size=200):
    if isinstance(v, str):
        v = [v]
    return [clean(x, size) for x in (v or []) if clean(x, size)][:n]


def normalize(raw: dict, style: str = '', language: str = 'en', caption_default: str = '2-3-word') -> dict:
    if not isinstance(raw, dict) or not isinstance(raw.get('shots'), list):
        raise ValueError('reply must be an object with a "shots" array')
    shots = []
    for s in raw['shots']:
        if not isinstance(s, dict):
            continue
        line = clean(s.get('line') or s.get('text') or s.get('narration'), 300)
        if not line:
            continue
        sfx = []
        for c in s.get('sfx') or s.get('sfx_cues') or []:
            c = {'name': c} if isinstance(c, str) else c
            if isinstance(c, dict) and c.get('name') in SFX:
                sfx.append({'name': c['name'], 'at': max(0.0, float(c.get('at') or 0))})
        mode = s.get('caption_mode')
        shot = {
            'id': f's{len(shots) + 1:02d}', 'line': line, 'set': clean(s.get('set') or s.get('zone') or 'main', 60),
            'visual': clean(s.get('visual') or s.get('blocking') or line, 500), 'lighting': clean(s.get('lighting') or s.get('lighting_preset') or 'day', 40),
            'camera': clean(s.get('camera') or s.get('camera_path') or 'slow push in', 160), 'blocking': clean(s.get('blocking') or s.get('subject_blocking'), 300),
            'held_props': _list(s.get('held_props')), 'custom_props': _list(s.get('custom_props') or s.get('custom_prop_requirements')),
            'actions': _list(s.get('actions') or s.get('action_beats')), 'hud': _list(s.get('hud') or s.get('hud_overlays')),
            'caption_mode': mode if mode in CAPTION_MODES else caption_default, 'highlight': _list(s.get('highlight'), 3, 30), 'sfx': sfx[:4],
            'transition': s.get('transition') if s.get('transition') in TRANSITIONS else 'cut', 'media_query': clean(s.get('media_query'), 120),
        }
        speech = clean(s.get('speech') or s.get('tts') or s.get('voice_text'), 500)
        if speech and language != 'en':
            shot['speech'] = speech
        if isinstance(s.get('caption_y'), (int, float)) or isinstance(s.get('caption_y_hint'), (int, float)):
            shot['caption_y'] = int(min(1440, max(300, s.get('caption_y') or s.get('caption_y_hint'))))
        if s.get('fresh') in ('new', 'edited'):                    # added or changed by hand: the next build writes what is missing (story.complete)
            shot['fresh'] = s['fresh']
        if s.get('by') == 'friend':                                # told by two (talk.py): this is the friend's line
            shot['by'] = 'friend'
        g = s.get('guest')
        if isinstance(g, dict):                                    # the mascot comes in here (mascot.py)
            shot['guest'] = {**{k: clean(g[k], 24) for k in ('mood', 'act', 'in', 'say') if g.get(k)}, 'side': -1 if g.get('side') == -1 else 1, **{k: True for k in ('speaks', 'end') if g.get(k) is True}}
        if isinstance(s.get('scene'), dict) and s['scene'].get('type'):
            shot['scene'] = s['scene']                         # scene library choice (pro mode); checked by story.clean_scene
        shots.append(shot)
    cast = []
    for c in raw.get('cast') or []:
        if isinstance(c, dict) and c.get('id'):
            cast.append({'id': clean(c['id'], 24), 'name': clean(c.get('name') or c['id'], 40), 'role': clean(c.get('role'), 80), 'look': c.get('look') if isinstance(c.get('look'), dict) else {}})
    sb = {
        'title': clean(raw.get('title') or 'Untitled', 90), 'yt_title': clean(raw.get('yt_title') or raw.get('title'), 100), 'description': clean(raw.get('description'), 600),
        'tags': [t for t in _list(raw.get('tags'), 15, 90) if len(t) <= 60], 'language': language, 'style': style, 'music': raw.get('music') if raw.get('music') in MOODS else 'cinematic',
        'cast': cast[:8], 'shots': shots,
    }
    sb.update({k: clean(raw[k], 24) for k in ('format', 'engine', 'look', 'shape') if raw.get(k)})
    sb.update({k: True for k in ('own', 'wide', 'varied') if raw.get(k)})
    if isinstance(raw.get('art'), dict):                       # the director of this video, see looks.py
        sb['art'] = raw['art']
    if isinstance(raw.get('chapters'), list):
        sb['chapters'] = [{'title': clean(c.get('title'), 60), 'shot': int(c['shot'])} for c in raw['chapters'] if isinstance(c, dict) and str(c.get('shot')).isdigit() and int(c['shot']) < len(shots)]
    if raw.get('hashtags'):                                     # what the description ends with; videos from before this keep the hashtags made from their tags
        sb['hashtags'] = [t for t in (re.sub(r'[^\w\u0900-\u0963\u0966-\u097f\u0a80-\u0aff]', '', x) for x in _list(raw['hashtags'], 24, 40)) if 2 < len(t) <= 26][:20]
    if raw.get('ask'):
        sb['ask'] = clean(raw['ask'], 160)
    if raw.get('sources'):
        sb['sources'] = _list(raw['sources'], 6, 120)
    if raw.get('ways'):                                         # how the chapters of a film were told
        sb['ways'] = _list(raw['ways'], 9, 24)
    if isinstance(raw.get('thumb'), dict):
        sb['thumb'] = raw['thumb']
    validate(sb)
    return sb


def validate(sb):
    try:
        jsonschema.validate(sb, STORYBOARD)
    except jsonschema.ValidationError as e:
        raise ValueError(f'storyboard invalid at {"/".join(map(str, e.absolute_path))}: {e.message[:200]}')
    ids = [s['id'] for s in sb['shots']]
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate shot ids')
    return sb
