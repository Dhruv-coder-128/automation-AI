"""Art direction without an AI call. Every video gets its own look (engine/looks.json: colours, type, surfaces, map skin, captions,
transitions, music) and every shot its own staging (the variants in engine/kit/variants_*.js). What was used longest ago comes
first, so two videos in a row never share a look, and the same kind of shot is animated differently every time.
On top of that every video has its own director, sb['art']: picture technique, layout, captions, camera, narrator (see AXES).
Inside one video no animation comes twice (cast); only a film of many minutes may bring one back, much later. From about a minute on
a video has sections: at a turning point the layout, the camera and sometimes the colours change, so it never settles into a pattern."""
import copy, random, re
import json
from collections import Counter
from functools import lru_cache
from . import formats, paths
from .schema import MOODS
from .util import read_json

COVER = ('wipe', 'blinds', 'tear', 'blocks', 'doors', 'stripes', 'ink', 'slats', 'shutter', 'clock', 'page', 'brush', 'curtain', 'teeth', 'planks', 'checker', 'corner')             # these close over the old shot and open on the new one
MOVES = ('whip', 'zoom', 'spin', 'push', 'fall', 'stretch', 'pixel', 'burn', 'shake', 'fold', 'split2')             # the new picture itself moves
TRANS = (*MOVES, 'flash', 'fade', 'glitch', *COVER)
MUDDY = {'radar': ('halftone',), 'noir': ('halftone',), 'candy': ('riso', 'duotone')}                                      # pairs that were hard to read when looked at
FLAT = ('duotone', 'riso', 'led', 'engrave')                                                                 # techniques that leave one or two colours: never for a whole video of a minute and a half or more
LIGHT_OK = ('film',)                                            # techniques that stay readable on a light look
AXES = {        # what a director decides. Two videos in a row never share a value; inside one kind of video what was used longest ago comes first
    'medium': ('film',),                   # engine/kit/medium.js; prints, paint and paper over the picture looked cheap, and paper drew rings around every lamp: no longer chosen
    'layout': ('full', 'low', 'card', 'tilt', 'cinema', 'split', 'page', 'rail'),
    'caption': ('pop', 'one', 'line', 'under', 'type', 'ribbon', 'stack'),
    'motion': ('glide', 'hand', 'dutch', 'punch', 'rack', 'stop', 'slide', 'orbit', 'drop', 'creep'),
    'backdrop': ('dots', 'grid', 'stripes', 'plain', 'waves'),
    'narrator': (), 'tone': ('close', 'fresh', 'dry', 'campfire', 'reporter', 'wonder'), 'cta': ('pill', 'unfold', 'flip', 'bar', 'keys'),
    'thumb': ('face', 'number', 'split', 'poster', 'circle', 'strip', 'stamp', 'giant', 'frame', 'question', 'bold')}
WIDE_AXES = {'layout': ('beside', 'cinema', 'low'),       # a card or a coloured panel leaves a third of a wide screen empty
              'caption': ('pop', 'line', 'under', 'type', 'ribbon')}
NARRATORS = {   # Gemini voices that suit each kind of video
    'body': ('Charon', 'Sulafat', 'Puck', 'Kore', 'Algieba'), 'history': ('Algenib', 'Charon', 'Sulafat', 'Orus', 'Algieba'), 'map': ('Orus', 'Kore', 'Puck', 'Charon', 'Fenrir'),
    'case': ('Algenib', 'Kore', 'Charon', 'Algieba', 'Sulafat'), 'money': ('Algieba', 'Puck', 'Kore', 'Orus', 'Sulafat'), 'scale': ('Charon', 'Aoede', 'Fenrir', 'Sulafat', 'Puck'),
    'versus': ('Fenrir', 'Puck', 'Orus', 'Kore', 'Charon'), 'quiz': ('Puck', 'Kore', 'Fenrir', 'Sulafat', 'Leda'),
    'decide': ('Algenib', 'Charon', 'Orus', 'Fenrir'), 'how': ('Orus', 'Charon', 'Kore', 'Puck', 'Algieba'), 'imagine': ('Fenrir', 'Charon', 'Aoede', 'Algenib', 'Puck'), 'life': ('Algenib', 'Sulafat', 'Charon', 'Algieba', 'Orus'), 'nature': ('Charon', 'Aoede', 'Algieba', 'Sulafat', 'Fenrir'), 'cartoon': ('Algieba', 'Puck', 'Sulafat', 'Algenib', 'Aoede'), 'machine': ('Charon', 'Algenib', 'Orus', 'Fenrir', 'Algieba'), 'tale': ('Algenib', 'Charon', 'Algieba', 'Sulafat', 'Orus')}
FIRST = {'medium': 'film', 'layout': 'full', 'caption': 'pop', 'motion': 'glide', 'narrator': {'body': 'Charon', 'history': 'Algenib', 'map': 'Orus', 'case': 'Algenib', 'money': 'Algieba', 'scale': 'Charon', 'versus': 'Fenrir', 'quiz': 'Puck', 'decide': 'Algenib', 'how': 'Orus', 'imagine': 'Fenrir', 'life': 'Algenib', 'nature': 'Charon', 'cartoon': 'Algieba', 'machine': 'Charon', 'tale': 'Algenib'}}      # what every video had before directors existed
formats.kin(NARRATORS); formats.kin(FIRST['narrator']); NARRATORS['any'] = ('Algenib', 'Charon', 'Orus', 'Algieba', 'Kore')
OWN = {'photo': ('table', 'archive'), 'intro': (), 'outro': (), 'clip': (), 'quiz': (), 'decide': ()}                   # stagings built into the plain scene; every other scene has one plain staging
RETIRED = {              # never chosen again: toy models and stock pictures that looked the same in every film (peg people, coins, domino, iceberg, speedometer, orbit rings). Old films keep them.
    'object': '*', 'split': '*', 'crowd': '*', 'nature': '*', 'place': '*', 'move': '*', 'hidden': 'plain torn roots', 'meter': 'plain thermo leds', 'cause': 'plain gears fuse', 'flow': 'plain belt carousel ring stairs', 'choice': 'plain signpost coinflip', 'money': 'plain storm ingots',
    'ratio': 'plain person ring', 'list': 'plain pillars tower', 'scale': 'rings', 'map_zone': 'marker', 'map_gap': 'plain', 'map_size': 'plain', 'year': 'leader', 'body_scan': 'ring', 'organ': 'hologram dive jar pedestal', 'habit': 'hero', 'depth': 'plain tunnel', 'outro': 'rings', 'quiz': 'ring', 'versus': 'plain tug balance towers', 'duel': 'tug balance lanes', 'bars': 'dials', 'diagram': 'plain'}
FREE = ('custom', 'toon', 'film')                                 # pictures that are made for their sentence: no stagings to choose from, never a repetition
GONE = tuple(t for t, v in RETIRED.items() if v == '*')                 # whole scene types the art director is no longer offered; real photos show these things now
WORLDS = ('place', 'nature', 'crowd', 'move')            # scenes whose param "what" is the staging itself: a fort can only be shown as a fort
SMALL = ('card', 'page', 'rail')                         # layouts that leave a part of the screen empty: never for more than one section
REST = 20                                                # videos until an animation begins to fade from memory
FAR = 40                                                 # shots before a long film may bring an animation back


@lru_cache(1)
def looks():
    from . import themes
    return {**read_json(paths.ENGINE / 'looks.json', {}), **themes.looks()}


@lru_cache(1)
def variants():
    """scene type -> {variant: its needs}, read from the engine so this list can never drift from the code."""
    out = {}
    for f in sorted((paths.ENGINE / 'kit').glob('variants_*.js')):
        for m in re.finditer(r"KIT\.variant\('(\w+)', '(\w+)', \{([^}]*)\}", f.read_text(encoding='utf-8')):
            out.setdefault(m[1], {})[m[2]] = dict(re.findall(r"(\w+): '([^']*)'", m[3]))
        for m in re.finditer(r"\bW\('(\w+)', '(\w+)'", f.read_text(encoding='utf-8')):
            out.setdefault(m[1], {})[m[2]] = {}
        for m in re.finditer(r'^  const LIST = (\{.*\});', f.read_text(encoding='utf-8'), re.M):          # variants_flat.js
            for t, x in json.loads(m[1]).items():
                out.setdefault(t, {}).update({n: {'needs': x['needs']} if x['needs'] else {} for n in x['names']})
    return out


@lru_cache(1)
def parts():
    """the factory (engine/kit/variants_mix.js): family -> {axis: its values}. A recipe "mix:a.b.c" takes one value of every axis."""
    m = re.search(r'^.*?const MIX = (\{.*\});', (paths.ENGINE / 'kit' / 'variants_mix.js').read_text(encoding='utf-8'), re.M); return json.loads(m[1])


def family(t):
    return next((f for f, x in parts().items() if t in x['types']), None)


def known(t, v):
    """is this a staging of the scene type: a fixed one, or a recipe of the factory."""
    v = str(v or '')
    if v.startswith('mix:'):
        f = family(t); L = [x for k, x in parts()[f].items() if k != 'types'] if f else []; p = v[4:].split('.'); return bool(L) and len(p) == len(L) and all(a in x for a, x in zip(p, L))
    return v != 'mix' and v in (*variants().get(t, {}), *OWN.get(t, ('plain',)))


def recipe(t, seen, here, rng, wide=False):
    """a new animation for a scene of this type: never one that was made before, from the parts that have been away the longest. What one sees first, the
    shape and the way it comes in, counts most, and that pair does not come back before every other pair had its turn.
    seen: {(type, staging): 0..1, how fresh}; here: the stagings of this video."""
    f = family(t); ax = [(k, x) for k, x in parts()[f].items() if k != 'types']; kin = parts()[f]['types']; worn, pair, made = Counter(), Counter(), set()
    for (tt, v), w in [*seen.items(), *(((tt, v), 1.5) for (tt, v), L in here.items() for _ in L)]:
        if tt in kin and str(v).startswith('mix:'):
            p = v[4:].split('.'); made.add(v); pair[p[0], p[1]] += .2 + w
            for i, x in enumerate(p):
                worn[i, x] += w * (.3 if x == 'whole' else 1)         # a real photo over the whole screen is always right
    best = None
    for _ in range(140):
        p = [rng.choice(x) for _, x in ax]; v = 'mix:' + '.'.join(p)
        if v in made:
            continue
        cost = 12 * pair[p[0], p[1]] + sum(worn[i, x] * (3, 2.5, 1.5)[min(i, 2)] for i, x in enumerate(p)) + rng.random()
        if best is None or cost < best[0]:
            best = (cost, v)
    return best[1]


def alive(t):
    """the stagings of a scene type that new videos may use."""
    off = RETIRED.get(t, '').split(); return [v for v in [*OWN.get(t, () if t in WORLDS else ('plain',)), *variants().get(t, {})] if v not in off or off == ['*']]


def for_format(fmt):
    if fmt == 'any':                                      # a topic of any kind may wear any look
        return [k for k, v in looks().items() if not v.get('mine')]
    return [k for k, v in looks().items() if ('case' if fmt == 'decide' else formats.base(fmt)) in v['formats'] or fmt in v['formats']] or [k for k, v in looks().items() if not v.get('mine')]


def options(sc):
    """the stagings that can show this scene."""
    t = sc.get('type'); out = list(OWN.get(t, ('plain',))); L = [i for i in sc.get('items') or [] if isinstance(i, dict)]
    if t in WORLDS:
        return [sc['what'] if sc.get('what') in variants()[t] else next(iter(variants()[t]))]
    if t == 'chat' and sc.get('shape') in ('search', 'alert'):
        return [sc['shape']]
    if t == 'map_route' and sc.get('blocked'):            # a way that is cut has one staging of its own
        return ['severed']
    if t == 'diagram':                                    # its shape says what it is: a chain, something that starts again, or layers
        return {'loop': ['loop'], 'layers': ['layers', 'core']}.get(sc.get('shape'), ['pipe', 'track', 'plan'])
    for name, m in variants().get(t, {}).items():
        need = m.get('needs')
        if need in ('search', 'alert') or need == 'objects' and not (L and all(i.get('object') for i in L)) or need == 'numbers' and not all(re.search(r'\d', str(sc.get(k) or '')) for k in ('top_value', 'bottom_value')):
            continue
        if need == 'year' and not re.search(r'\d{3,4}', str(sc.get('year') or sc.get('value') or '')) or need in ('organ', 'title', 'object') and not sc.get(need) \
                or need == 'digits' and not re.search(r'\d', str(sc.get('value') or '')) or need == 'organs2' and not (sc.get('from') and sc.get('to')) or m.get('organs') and sc.get('organ') not in m['organs'].split(','):
            continue
        if t == 'map_route' and name == 'severed':
            continue
        if t == 'money' and name == 'screen' and not re.search(r'\b(shares?|stocks?|market|bazaa?r|sensex|nifty|invest\w*|valuation|ipo)\b', str([sc.get(k) for k in ('title', 'label', 'sub', 'kicker')]), re.I):
            continue                                     # a stock chart only when it is about the stock market
        out.append(name)
    fine = alive(t); return [v for v in out if v in fine] or out          # "mix" among them: the factory can make one


def row(sb):
    """what one video looked and sounded like."""
    art, fmt = sb.get('art') or {}, sb.get('format'); shots = [s for s in sb.get('shots') or [] if s.get('scene')]
    return {**{k: v[fmt] if isinstance(v, dict) and fmt in v else v if isinstance(v, str) else None for k, v in FIRST.items()}, **art, 'format': fmt, 'look': sb.get('look'), 'music': sb.get('music'), 'shape': sb.get('shape'), 'ways': sb.get('ways') or [], 'toon': (sb.get('toon') or {}).get('art'), 'ink': ((sb.get('film') or {}).get('ink') or {}).get('n'),
            'trans': tuple(art.get('trans') or ()), 'opening': shots[0]['scene'].get('type') if shots else None, 'types': Counter(s['scene'].get('type') for s in shots), 'v': {(s['scene'].get('type'), s['scene'].get('v')) for s in shots}}


def history(exclude=None, n=150):
    """what the last videos looked like, newest first."""
    rows = []
    for f in sorted(paths.OUTPUT.glob('*/storyboard.json'), key=lambda f: f.stat().st_mtime, reverse=True):
        sb = read_json(f, {})
        if f.parent == exclude or not sb.get('look'):
            continue
        rows.append(row(sb))
        if len(rows) >= n:
            break
    return rows


def freshest(choices, used, rng):
    """the choice that was used longest ago (`used` is newest first); never used wins, ties are random."""
    age = lambda c: used.index(c) if c in used else 999
    best = max(map(age, choices)); return rng.choice([c for c in choices if age(c) == best])


def fresh(pool, key, rows, fmt, rng):
    """one value for a new video: never the one of the video made just before, nor of the last ones of this kind; then one of those used longest ago."""
    pool = list(dict.fromkeys(pool)); same = [r.get(key) for r in rows if r['format'] == fmt]; every = [r.get(key) for r in rows]
    for ban in ([*every[:1], *same[:max(1, len(pool) // 2)]], [*every[:1], *same[:1]], same[:1], every[:1]):        # as strict as the pool allows
        left = [c for c in pool if c not in ban]
        if left:
            break
    else:
        left = pool
    age = lambda c, L: L.index(c) if c in L else 99
    left.sort(key=lambda c: (-age(c, same), -age(c, every), rng.random())); return rng.choice(left[:max(1, len(left) // 2)])


def pick(fmt, rows, rng, ban=()):
    pool = [k for k in for_format(fmt) if k not in ban] or for_format(fmt); return fresh(pool, 'look', rows, fmt, rng)


def direct(sb, rows, rng, keep=None):
    """the director of one video. keep: the old one, when only the pictures get a new look; the recorded voice stays."""
    fmt, L, wide = sb.get('format'), looks()[sb['look']], bool(sb.get('wide')); art = {}
    pools = {**AXES, **(WIDE_AXES if wide else {}), 'narrator': NARRATORS.get(fmt, NARRATORS['body'])}
    if L.get('light'):
        pools['medium'] = LIGHT_OK
    if fmt in ('body', 'history', 'case'):                # small lamps swallow faces and organs
        pools['medium'] = [m for m in pools['medium'] if m != 'led']
    if sb['look'] in MUDDY:
        pools['medium'] = [m for m in pools['medium'] if m not in MUDDY[sb['look']]]
    for k, pool in pools.items():
        if k == 'caption' and art.get('layout') == 'low':
            pool = [c for c in pool if c != 'stack']          # one word below the other needs the room of the headline
        art[k] = keep[k] if keep and k in ('narrator', 'tone') and keep.get(k) else fresh(pool, k, rows, fmt, rng)
    if 'film' not in [r.get('medium') for r in rows if r['format'] == fmt][:2] + [r.get('medium') for r in rows[:1]] and rng.random() < .6:
        art['medium'] = 'film'                            # the clean 3D picture stays the most common one
    late = [t for r in rows[:8] for t in r.get('trans') or ()]; kinds = [t for t in TRANS if t not in late]; rng.shuffle(kinds); art['trans'] = kinds[:3]
    art['panel'] = rng.choice(['accent', 'pal']); art['seed'] = rng.randrange(1, 10 ** 6)
    lay = [x for x in pools['layout'] if x != art['layout'] and not (x == 'low' and art['caption'] == 'stack')]; mo = [x for x in pools['motion'] if x not in (art['motion'], 'stop')]; rng.shuffle(lay); rng.shuffle(mo)
    late_looks = [r.get('look') for r in rows[:2]]; other = [k for k in for_format(fmt) if k not in (sb['look'], *late_looks) and bool(looks()[k].get('light')) == bool(L.get('light')) and art['medium'] not in MUDDY.get(k, ())]; rng.shuffle(other)
    tech = 'film' if art['medium'] != 'film' else rng.choice([m for m in pools['medium'] if m != 'film'] or ['film']); back = lambda: rng.choice(AXES['backdrop'])
    if wide:                                              # a long film changes its layout and camera from chapter to chapter, every second chapter its colours, now and then its technique
        art['chapters'] = [{'layout': ([art['layout']] + lay)[i % (1 + len(lay))], 'motion': ([art['motion']] + mo)[i % (1 + len(mo))], 'backdrop': back(), **({'look': other[i // 2 % min(3, len(other))]} if i % 2 and other else {}), **({'medium': tech} if i % 4 == 2 else {})} for i in range(12)]
    else:
        art['sections'] = sections(sb, art, lay, mo, other, tech, back)
    return art


def sections(sb, art, lay, mo, other, tech, back):
    """a video of a minute or more: where the picture changes its face, and to what. [] for a short one."""
    n = len(sb['shots']); k = 1 if n < 15 else 2 if n < 25 else 3 if n < 37 else 4
    if k == 1:
        return []
    marked = [i for i, s in enumerate(sb['shots']) if i and s.get('transition', 'cut') != 'cut']; starts = [0]
    for j in range(1, k):
        at = round(j * n / k); near = [i for i in marked if abs(i - at) <= 2 and i - starts[-1] > 4]; starts.append(min(near, key=lambda i: abs(i - at)) if near else at)
    big = [x for x in lay if x not in SMALL]; big = (['full'] if 'full' in big else []) + [x for x in big if x != 'full']; small = [x for x in lay if x in SMALL]
    if art['layout'] in SMALL:                            # the small window waits for the middle; the video begins large
        seq = [big[0], art['layout'], *big[1:]]
    else:
        seq = [art['layout'], big[0], *(small[:1] if k > 3 else []), *big[1:]]
    art['layout'] = seq[0]
    return [{'from': a, 'layout': seq[i % len(seq)], 'motion': ([art['motion']] + mo)[i % (1 + len(mo))], 'backdrop': back(), **({'look': other[0]} if i == k // 2 and k > 2 and other else {}), **({'medium': tech} if i == 1 and k > (2 if art['medium'] in FLAT else 3) else {})} for i, a in enumerate(starts)]


def cut(sb, rng):
    """transitions at the turning points the writer marked, topped up evenly; everything else is a hard cut."""
    if sb.get('film'):                                    # one world, one camera: nothing is wiped away
        for s in sb['shots']:
            s['transition'] = 'cut'
        return
    shots = sb['shots']; marked = [i for i, s in enumerate(shots) if i and s.get('transition', 'cut') != 'cut']; starts = [c['shot'] for c in sb.get('chapters') or [] if c.get('shot')] + [x['from'] for x in sb['art'].get('sections') or [] if x['from']]
    want = max(2, round(len(shots) / 5)); turns = list(dict.fromkeys(starts + marked))[:want + 2]
    for i in (round((j + 1) * len(shots) / (want + 1)) for j in range(want)):
        if len(turns) < want and 0 < i < len(shots) and all(abs(i - k) > 1 for k in turns):
            turns.append(i)
    kinds = sb['art']['trans'] or ['zoom']; turns.sort(); off = rng.randrange(len(kinds))
    for i, s in enumerate(shots):
        s['transition'] = kinds[(off + turns.index(i)) % len(kinds)] if i in turns else 'cut'


def capacity(t):
    """how many different animations a scene type has."""
    return len(alive(t)) + (99 if 'mix' in alive(t) else 0)


def real(sb):
    """how much of a film may be photos: the user's choice."""
    return {'real': .8, 'drawn': .3}.get((sb.get('opts') or {}).get('visuals'), .6)


def quota(t, n, wide=False, real=.6):
    """how often a type may come in a video of n shots: never more than it has animations, and never so often that it wears out."""
    if t in ('quiz', 'decide', 'toon', 'film'):                                       # the questions are the video; each gets a staging of its own as long as there are any
        return n
    if t == 'chat':                                       # an ordinary message has one staging only
        return 2 if wide else 1
    if t in ('photo', 'organ'):
        return min(capacity(t) * (2 if wide else 1), max(2, round(n * (real if t == 'photo' else .35) + .49)))
    return min(capacity(t) if wide else -(-capacity(t) * 6 // 10), max(1 if n < 12 else 2, round(n * .1 + .49)))          # a short uses about half of the stagings of a type, so the next video has the other half


def cast(sb, seen=None, rng=None, redo=False):
    """gives every scene without a staging one that this video has not shown yet; what the last videos showed comes last (seen).
    -> the ids of the shots for which none was left. They get the one that is furthest away."""
    seen, rng, wide = seen or {}, rng or random.Random(0), bool(sb.get('wide')); at, todo, again, fresh_ = {}, {}, [], []           # at: (type, staging) -> shots that show it
    for i, s in enumerate(sb['shots']):
        sc = s.get('scene') or {}; t = sc.get('type')
        if not t or t in FREE:
            continue
        opts = options(sc); new = 'mix' in opts; opts = [v for v in opts if v != 'mix']
        if (sc.get('v') in opts or new and known(t, sc.get('v'))) and not redo:
            at.setdefault((t, sc['v']), []).append(i); continue
        if new:                                           # a fixed one only if no video has shown it yet; the factory makes the others
            rested = [v for v in opts if seen.get((t, v), 0) <= 0 and v != sc.get('v') and (t, v) not in at]; opts = rested if rested and rng.random() < .4 else []
            if not opts:
                fresh_.append((i, sc)); continue
        pool = [v for v in opts if v != sc.get('v') or t in WORLDS] or opts; todo.setdefault(t, []).append((i, sc, sorted(pool, key=lambda v: (round(seen.get((t, v), 0), 3), rng.random()))))
    for t, L in todo.items():
        got = {}                                          # staging -> its shot: every shot gets one of its own as long as that is possible at all

        def seat(k, tried):
            for v in L[k][2]:
                if v not in tried and (t, v) not in at:
                    tried.add(v)
                    if v not in got or seat(got[v], tried):
                        got[v] = k; return True
            return False
        for k in range(len(L)):
            seat(k, set())
        mine = {k: v for v, k in got.items()}
        for k, v in mine.items():
            at.setdefault((t, v), []).append(L[k][0])
        for k, (i, sc, pool) in enumerate(L):
            if k in mine:
                sc['v'] = mine[k]; continue
            if family(sc['type']) and 'mix' in options(sc):
                fresh_.append((i, sc)); continue
            gap = lambda v: min([abs(i - j) for j in at.get((t, v), [])] or [999]); sc['v'] = max(pool, key=lambda v: (gap(v) >= FAR, -len(at.get((t, v), [])), gap(v)))
            if not wide or gap(sc['v']) < FAR or len(at.get((t, sc['v']), [])) > 1:
                again.append(sb['shots'][i]['id'])
            at.setdefault((t, sc['v']), []).append(i)
    for i, sc in sorted(fresh_, key=lambda x: x[0]):
        sc['v'] = recipe(sc['type'], seen, at, rng, wide); at.setdefault((sc['type'], sc['v']), []).append(i)
    return again


def surplus(sb):
    """the ids of the shots that would show something this video has already shown: an animation, or the same kind of thing too often."""
    t = {**sb, 'shots': [{'id': s['id'], 'scene': {k: v for k, v in (s.get('scene') or {}).items() if k != 'v'}} for s in sb['shots']]}; out = set(cast(t)); n = len(sb['shots']); kinds, things = Counter(), Counter()
    for s in sb['shots']:
        sc = s.get('scene') or {}; k = sc.get('type')
        if not k or k in FREE or s['id'] in out:
            continue
        kinds[k] += 1; things[sc.get('object') if k == 'object' else sc.get('shape') if k == 'chat' and sc.get('shape') in ('alert', 'search') else 'cut' if sc.get('blocked') else None] += 1
        if kinds[k] > quota(k, n, bool(sb.get('wide')), real(sb)) or k == 'object' and things[sc.get('object')] > (3 if sb.get('wide') else 2) or k == 'chat' and sc.get('shape') in ('alert', 'search') and things[sc['shape']] > 1 or sc.get('blocked') and things['cut'] > 1:
            out.add(s['id'])
    return [s['id'] for s in sb['shots'] if s['id'] in out and s.get('visual') in (None, '', s.get('line'))]             # what the creator asked for stays (without a wish "visual" is just the line)


def again(sb):
    """the shots that show the very same animation as an earlier one (a long film: as one within the last few minutes)."""
    last, out = {}, []
    for i, s in enumerate(sb.get('shots') or []):
        sc = s.get('scene') or {}; k = (sc.get('type'), sc.get('v'))
        if k[0] in (None, *FREE):
            continue
        if k in last and i - last[k] < (FAR if sb.get('wide') else 10 ** 6):
            out.append(i)
        last[k] = i
    return out


def twice(sb):
    return bool(again(sb) or surplus(sb))


def room(sb, skip=()):
    """scene type -> how often it may still come in this video; for the little worlds the list of those not shown yet."""
    n, wide = len(sb['shots']), bool(sb.get('wide')); shots = [s['scene'] for s in sb['shots'] if s['id'] not in skip and s.get('scene')]; used = Counter(sc.get('type') for sc in shots); out = {}
    for t in {*variants(), *used}:
        if t in WORLDS:
            seen = {sc.get('what') for sc in shots if sc.get('type') == t}; out[t] = [w for w in variants()[t] if w not in seen] if used[t] < quota(t, n, wide) else []
        else:
            out[t] = max(0, quota(t, n, wide, real(sb)) - used[t])
    return out


def shown(rows, fmt):
    """(type, staging) -> how fresh it is in the viewer's mind: 1.0 = in the video made just before, whatever kind it was; 0 = long enough ago. Types
    the factory can draw never leave the list: there the very same animation is never shown twice, not even a fixed one."""
    seen = {}
    for i, r in enumerate(rows):
        for tv in r['v']:
            w = max(0, 1 - i / REST) * (1 if r['format'] == fmt else .9)
            if w or family(tv[0]) or i < 2 * REST:
                seen[tv] = max(seen.get(tv, 0), w or .01 * (1 - i / 200))
    return seen


def assign(sb, rows=(), seed=None, new_look=False):
    """fills sb['look'], sb['art'] and every missing scene['v']. new_look: another look, another director and another staging everywhere."""
    if sb.get('engine') != 'scenes':
        return sb
    rows = list(rows); rng = random.Random(seed); fmt = sb.get('format'); first = new_look or sb.get('look') not in looks()
    if first:
        rows = [row(sb)] + rows if sb.get('look') in looks() else rows; own = (sb.get('opts') or {}).get('look'); sb['look'] = own if own in looks() and not new_look else pick(fmt, rows, rng, (sb.get('look'),))
    cast(sb, shown(rows, fmt), rng, new_look)
    if first:
        if sb.get('music') not in MOODS:
            sb['music'] = rng.choice(looks()[sb['look']].get('music') or ['cinematic'])
        sb['art'] = direct(sb, rows, rng, sb.get('art') if new_look else None); cut(sb, rng)
    return sb


def memory(fmt, rows):
    """for the art director: how the last videos of this kind began, which pictures they leaned on, and which they hardly used."""
    same = [r for r in rows if r['format'] == fmt][:4]; n = sum((r['types'] for r in same), Counter()); return {'opened': list(dict.fromkeys(r['opening'] for r in same[:3] if r['opening'])), 'worn': [t for t, c in n.most_common(3) if c > 2], 'used': n}


def restage(sb, shot_id, seed=None):
    """one shot, same scene, another animation. Returns its name."""
    s = next(x for x in sb['shots'] if x['id'] == shot_id); sc = s['scene']; opts = [v for v in options(sc) if v != sc.get('v')]       # animations the video has not shown yet come first
    if 'mix' in opts:
        here = {(x['scene']['type'], x['scene'].get('v')): [0] for x in sb['shots'] if x.get('scene')}; sc['v'] = recipe(sc['type'], shown(history(), sb.get('format')), here, random.Random(seed), bool(sb.get('wide'))); return sc['v']
    if not opts:
        raise ValueError('this scene has only one animation; use Other scene')
    others = Counter(x['scene'].get('v') for x in sb['shots'] if x is not s and x['scene']['type'] == sc['type']); rng = random.Random(seed)
    sc['v'] = min(opts, key=lambda v: (others[v], rng.random())); return sc['v']


def listing():
    return [{'id': k, 'label': v['label'], 'formats': v['formats'], 'c': v['th']['c'], 'bg': v['th']['in'], **({'mine': True} if v.get('mine') else {})} for k, v in looks().items()]
