"""The user's own colours and letters. A theme is one of the built-in looks (engine/looks.json) with other colours, another headline font and other subtitles;
kept in data/themes.json, so it survives every update of the app. looks.looks() mixes them in: they are used only when the user picks them."""
import copy, json, re
from . import paths, schema
from .util import read_json, sha, write_json

FILE = paths.DATA / 'themes.json'
FONTS = {"'Archivo Black'": 'Archivo Black (heavy)', "'Inter Tight'": 'Inter Tight (modern)', 'Montserrat': 'Montserrat (round)', 'Poppins': 'Poppins (friendly)', 'Newsreader': 'Newsreader (book)', "'JetBrains Mono'": 'JetBrains Mono (typewriter)'}
SURFACES = {'paper': 'Paper', 'wood': 'Wood', 'metal': 'Metal', 'felt': 'Felt', 'marble': 'Marble', 'velvet': 'Velvet', 'concrete': 'Concrete', 'grid': 'Grid', 'plain': 'Plain'}
FILMS = {'natural': ('Natural photos', 'contrast(1.08) brightness(.98)'), 'warm': ('Warm, old', 'grayscale(.45) sepia(.3) contrast(1.14) brightness(.95)'), 'cold': ('Cold', 'grayscale(.35) contrast(1.15) brightness(.94)'), 'bw': ('Black and white', 'grayscale(1) contrast(1.28) brightness(.96)')}


def _rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def _hex(v):
    return '#' + ''.join(f'{max(0, min(255, round(x))):02x}' for x in v)


def mix(a, b, k):
    return _hex([x + (y - x) * k for x, y in zip(_rgb(a), _rgb(b))])


def lum(c):
    r, g, b = [(x / 255) ** 2.2 for x in _rgb(c)]; return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    x, y = sorted((lum(a), lum(b))); return (y + .05) / (x + .05)


def clean(t):
    """what the page sends -> a theme that can be read. The colour of the letters is corrected when nobody could read them."""
    col = lambda k, d: str(t.get(k)).lower() if re.fullmatch(r'#[0-9a-fA-F]{6}', str(t.get(k) or '')) else d; name = schema.clean(t.get('name'), 40)
    if not name:
        raise ValueError('give the theme a name')
    out = {'id': t['id'] if re.fullmatch(r'my_[0-9a-f]{8}', str(t.get('id') or '')) else 'my_' + sha(name, json.dumps(t, sort_keys=True, default=str))[:8], 'name': name, 'bg': col('bg', '#1b2430'), 'accent': col('accent', '#ffb627'), 'second': col('second', '#4fb0a5'), 'ink': col('ink', ''), 'font': t['font'] if t.get('font') in FONTS else "'Inter Tight'",
           'cap': t['cap'] if t.get('cap') in FONTS else 'Montserrat', 'upper': t.get('upper') is True, 'surface': t['surface'] if t.get('surface') in SURFACES else 'metal', 'film': t['film'] if t.get('film') in FILMS else 'natural'}
    if not out['ink'] or contrast(out['ink'], out['bg']) < 4:
        out['ink'] = '#ffffff' if lum(out['bg']) < .3 else '#1d1a16'
    if contrast(out['accent'], out['bg']) < 1.9:                              # the accent has to stand out from the background
        out['accent'] = mix(out['accent'], '#ffffff' if lum(out['bg']) < .3 else '#000000', .45)
    return out


def look(t):
    """a theme in the form the engine draws with."""
    base = read_json(paths.ENGINE / 'looks.json', {}); light = lum(t['bg']) >= .3; L = copy.deepcopy(base['paper' if light else 'navy']); bg, ink = t['bg'], t['ink']; halo = ','.join(map(str, _rgb(bg if light else '#000000')))
    L.update(id=t['id'], label=t['name'], formats=[], mine=True, surface=t['surface'], map='relief', light=light, ink=ink, halo=halo, veil=halo, chip='rgba(255,255,255,.94)' if light else 'rgba(14,14,14,.8)', chipInk=ink if light else '#ffffff', pal=[t['accent'], t['second'], mix(t['accent'], '#ffffff', .4), mix(t['second'], '#ffffff', .35), mix(t['accent'], t['second'], .5)])
    L['th'].update({'in': bg, 'out': mix(bg, '#000000', .16 if light else .72), 'c': t['accent'], 'key': mix(bg, '#ffffff', .85), 'rim': mix(t['second'], '#ffffff', .25), 'film': FILMS[t['film']][1], 'wood': [mix(bg, '#000000', .1 if light else .35), mix(bg, '#000000', .2 if light else .6), mix(bg, '#ffffff', .25 if light else .12)]})
    L['type'].update(head=t['font'], num=t['font'], upper=t['upper'], weight=400 if t['font'] == "'Archivo Black'" else 500 if t['font'] == 'Newsreader' else 800)
    L['cap'].update(font=t['cap'], weight=400 if t['cap'] == "'Archivo Black'" else 800, color=ink if light else '#ffffff', stroke=f'rgba({halo},.92)' if light else 'rgba(0,0,0,.82)', hi=t['accent'] if not light else mix(t['accent'], '#000000', .25), pill=''); return L


def all_():
    return read_json(FILE, [])


def looks():
    return {t['id']: look(t) for t in all_()}


def _fresh():
    from . import looks as L
    L.looks.cache_clear()


def keep(t):
    t = clean(t if isinstance(t, dict) else {}); write_json(FILE, [t, *(x for x in all_() if x['id'] != t['id'])][:40]); _fresh(); return t


def forget(tid):
    """films made with it keep their picture; made again they get another look."""
    write_json(FILE, [x for x in all_() if x['id'] != tid]); _fresh()


def options():
    return {'fonts': FONTS, 'surfaces': SURFACES, 'films': {k: v[0] for k, v in FILMS.items()}, 'mine': all_()}
