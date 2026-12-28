"""Drawn 3D films: one world per video, drawn like an inked cartoon (engine/kit/film.js). The story is told first (story.py). Then a director puts it into
places with people and machines, a builder writes the machines as code, the film is looked at before anything is recorded, and only what is wrong is made again."""
import json, random, re, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import llm, paths, sandbox, schema, script
from .util import log, read_json, sha, write_json

KINDS = ('machine', 'tale')


class Weak(RuntimeError):
    """the pictures did not get good enough. The same film again would cost the same and end the same."""


PLACES = 'street village field forest city road railway sea coast port desert mountain sky space battlefield office home shop bank court hospital lab factory kitchen classroom jail stage museum mine bench'.split()
INSIDE = 'office home shop bank court hospital lab factory kitchen classroom jail stage museum mine'.split()
PROPS = ('table desk counter chair bench stool shelf cupboard bed lamp fan clock calendar paper board sign door window tree palm pine bush rock cactus hut house tower pole streetlamp fence wallpiece barrel crate sack pot jar bottle cup phone laptop tv computer '
         'camera safe cash coins goldbar trophy ballot podium car taxi oldcar police truck bus train wagon cart bicycle ship boat cargo plane helicopter balloon rocket motor pipe magnet battery bulb ladder tent cannon flagpole well stove fridge sofa plant bucket box fire '
         'smoke skeleton blackboard bars machine').split()
DO = 'stand talk explain wave cheer point pointup think shrug cross hips hold give write work hammer push pull lift phone pray salute scared panic cry laugh walk run sit sitwork drive fall float lie kneel'.split()
FACE = 'neutral happy laugh sad cry angry shock scared think smug sleepy brave proud confused'.split()
SIZES = ('face', 'half', 'close', 'full', 'wide', 'world')
WEAR = 'shirt tshirt kurta suit saree uniform army coat dress stripes apron vest'.split(); HATS = 'turban cap topi helmet crown police brim space'.split(); HAIR = 'short parted curly long bun old spiky bald dupatta'.split()
TIMES = ('day', 'sunset', 'night', 'overcast', 'dawn')
INKS = [{'hatch': 1, 'line': 1.25, 'sat': 1.1, 'sun': -1, 'hi': '#ffd23c'}, {'hatch': 2, 'line': 1.5, 'sat': 1.0, 'sun': 1, 'hi': '#ffb52e'}, {'hatch': 0, 'line': 1.05, 'sat': 1.2, 'sun': -.6, 'hi': '#9be15d'},
        {'hatch': 3, 'line': 1.35, 'sat': .92, 'sun': .8, 'hi': '#ffe08a'}, {'hatch': 1, 'line': 1.7, 'sat': 1.16, 'sun': -1.3, 'hi': '#ff9f43'}, {'hatch': 2, 'line': 1.1, 'sat': 1.06, 'sun': .5, 'hi': '#7fe0c0'}]
GROUP = 15                   # shots one director call stages

STAGE = f'''THE STAGE. Metres; x to the right, y up, z towards the viewer; people are 1.7 high. A place's scenery stands behind z = -2; act between x -4 and 4, z -1.5 and 2 (rooms: x -2.8 to 2.8). A machine stands at about [0, -2.5] outside, [0, -1] in a room or on "bench".
PLACES: {' '.join(PLACES)}. "bench" is an empty studio ground: only for a machine on its own; "sky" is up in the air. time: {' '.join(TIMES)}.
PROPS (extra things in a place): {' '.join(PROPS)}.
PEOPLE do: {' '.join(DO)}. face: {' '.join(FACE)}. hold (optional): any small prop. look: "camera", "left", "right", or the id of a person or model.
CAMERA size: face, half (waist up), close (a part, filling the picture), full (all of it), wide, world. side: angle in degrees, 0 is the front, -60 to 60. up: 0 eye level, 15 from above, 45 steep, -6 from below.'''

SHOT = '''{"n": 1, "place": "place id",
 "people": [{"id": "cast id", "at": [x, z], "do": "...", "face": "...", "look": "...", "hold": "", "from": [x, z] (only if they walk in), "to": [x, z] and "word": "..." (only if they walk on that word), "on": "model.part" (only if they ride in or on it; then "at" is the offset), "acts": [{"word": "...", "do": "...", "face": "..."}] (a reaction in mid-sentence)}],
 "cam": [{"on": ["what must be seen: person id, model, model.part or prop"], "size": "...", "side": 0, "up": 8}, {"word": "word of the line on which the camera arrives", "on": ["..."], "size": "...", "side": 20, "up": 8}],
 "set": [{"model": "model.state", "to": 1, "word": "word on which it starts", "take": 1.2}],
 "tag": [{"on": "model.part", "text": "2 to 4 words", "word": "..."}], "sfx": {"name": "whoosh|impact|boom|riser|ding|splash|footsteps|heartbeat", "word": "..."}, "jolt": "word on which the picture shakes, only for a crash"}'''

RULES = '''HOW THE BEST FILMS OF THIS KIND ARE STAGED
- The picture SHOWS the sentence: whoever hears nothing still understands it. Every line gets its own action: something moves, breaks, opens, arrives, somebody reacts. Never a person who only stands and talks while something else is told.
- One world: at most 3 places in a Short, and stay in a place for several shots, so the camera can travel instead of cutting. Things and people stay where they are; what has happened stays happened.
- The camera never rests. Mostly pushes in, sometimes pulls back for a reveal. 1 or 2 stops per shot; the second one lands exactly on the word that names what it shows. Change size and side from shot to shot; faces for feelings, "close" on the part that is being explained, "full" to understand, "world" once or twice for a surprise of size.
- A state has to have ARRIVED when the word that names its result is spoken: let it start on an earlier word, or "take" at most 0.6. A number on a machine must equal the number that is being said.
- People stand beside what is shown, never between it and the viewer, at least 1 metre apart from each other, with their faces in the picture. Passengers ("on") at most 3, side by side.
- First shot: the most impossible moment, already happening, seen large. Nobody waves hello.
- "tag" only where a part or a number needs a name (about every third shot), in the language of the narration, with letters like the narration. Never repeat the sentence.
- "sfx" only when something can really be heard, in about every third shot.
- Whatever the sentence measures or compares is really shown at that size.'''


def _j(x):
    return json.dumps(x, ensure_ascii=False)


# ---------------------------------------------------------------- what the director returns, checked
def _id(x):
    return re.sub(r'[^a-z0-9_]', '', str(x or '').lower().replace(' ', '_').replace('-', '_'))[:24]


def _num(x, lo, hi, d=0.0):
    try:
        return round(max(lo, min(hi, float(x))), 3)
    except (TypeError, ValueError):
        return d


def _pos(x, inside=False):
    if not isinstance(x, (list, tuple)) or len(x) < 2:
        return None
    lim = 3.0 if inside else 9.0; return [_num(x[0], -lim, lim), _num(x[-1] if len(x) == 2 else x[2], -2.4 if inside else -9, 2.2 if inside else 5)]


def bible(raw, kind, strict=True):
    """places, cast and models, with everything unknown replaced or refused."""
    raw = raw if isinstance(raw, dict) else {}; places, cast, models = {}, {}, {}
    for k, v in (raw.get('places') or {}).items():
        if isinstance(v, dict) and _id(k):
            kd = _id(v.get('kind')); props = [{**{a: b for a, b in p.items() if a in ('text', 'color', 'w', 'h', 'turn', 'size', 'y') and isinstance(b, (str, int, float))}, 'name': _id(p.get('name')), 'at': _pos(p.get('at'), kd in INSIDE) or [2, -1]} for p in v.get('props') or [] if isinstance(p, dict) and _id(p.get('name')) in PROPS][:8]
            places[_id(k)] = {'kind': kd if kd in PLACES else 'street', 'time': v.get('time') if v.get('time') in TIMES else 'day', 'props': props, **({'signs': [schema.clean(x, 24) for x in v['signs'][:3]]} if isinstance(v.get('signs'), list) else {})}
    for k, v in (raw.get('cast') or {}).items():
        if isinstance(v, dict) and _id(k):
            c = {a: schema.clean(v.get(a), 40) for a in ('who', 'wear', 'color', 'color2', 'hair', 'hat') if v.get(a)}; c.update({a: True for a in ('beard', 'mustache', 'glasses', 'fat', 'tall') if v.get(a) is True})
            for a, ok in (('wear', WEAR), ('hair', HAIR), ('hat', HATS)):
                if a in c and c[a] not in ok:
                    c.pop(a)
            for a in ('color', 'color2'):
                if a in c and not re.fullmatch(r'#[0-9a-fA-F]{6}', c[a]):
                    c.pop(a)
            cast[_id(k)] = c
    for k, v in (raw.get('models') or {}).items():
        if isinstance(v, dict) and _id(k) and v.get('what'):
            at = v.get('place') if v.get('place') in places else _id(v.get('place')); at = at if at in places else next(iter(places), '')
            models[_id(k)] = {'place': at, 'at': _pos(v.get('at'), places.get(at, {}).get('kind') in INSIDE) or [0, -2.5], 'turn': _num(v.get('turn'), -180, 180), 'what': schema.clean(v['what'], 1500), 'dims': schema.clean(v.get('dims'), 60),
                              'parts': {_id(a): schema.clean(b, 160) for a, b in (v.get('parts') or {}).items() if _id(a)}, 'states': {_id(a): schema.clean(b, 200) for a, b in (v.get('states') or {}).items() if _id(a)}, 'start': {_id(a): _num(b, -100, 100) for a, b in (v.get('start') or {}).items() if _id(a)}}
    models = dict(list(models.items())[:4])
    if not places:
        raise ValueError('"places" is empty')
    if strict and len(places) > 9:
        raise ValueError(f'{len(places)} places are too many')
    if kind == 'machine' and not models:
        raise ValueError('"models" is empty: the machine or thing this film explains must be one')
    for k, m in models.items():
        if strict and (len(m['parts']) < 2 or not m['states']):
            raise ValueError(f'model "{k}" needs at least two named parts and one state that moves')
    return {'places': places, 'cast': cast, 'models': models}


def shot(r, F, line, strict=True):
    """one shot of the director -> the scene engine/kit/film.js draws. Raises (strict) or repairs."""
    bad = []; r = r if isinstance(r, dict) else {}; place = r.get('place') if r.get('place') in F['places'] else _id(r.get('place'))
    if place not in F['places']:
        bad.append(f'unknown place "{r.get("place")}"'); place = next(iter(F['places']))
    inside = F['places'][place]['kind'] in INSIDE; said = [script.flat(w) for w in script.words(line)]; models = {k: m for k, m in F['models'].items() if m['place'] == place}; P = []

    def word(w):
        w = script.flat(str(w or '').split(' ')[0]) if w else ''; return w if any(x.startswith(w) for x in said) and w else ''

    def thing(x):
        a, _, b = str(x or '').partition('.'); a, b = _id(a), _id(b); return f'{a}.{b}' if a in models and b in models[a]['parts'] else a if a in models else ''
    for p in (r.get('people') or [])[:7]:
        i = _id(p.get('id')) if isinstance(p, dict) else ''
        if i not in F['cast']:
            bad.append(f'"{i}" is not in the cast') if i else None; continue
        if any(q['id'] == i for q in P):
            continue
        q = {'id': i, 'do': p.get('do') if p.get('do') in DO else 'stand', 'face': p.get('face') if p.get('face') in FACE else 'neutral', 'look': str(p.get('look') or 'camera')[:40]}; on = thing(p.get('on'))
        q['at'] = _pos(p.get('at'), inside) or [0, .5]
        if on:
            q['on'] = on; q['at'] = [_num(q['at'][0], -2, 2), _num(q['at'][1], -1.5, 1.5)]; q['y'] = _num(p.get('y'), -3, 12)
        elif p.get('y'):
            q['y'] = _num(p['y'], -30, 30)
        for k in ('from', 'to'):
            if not on and _pos(p.get(k), inside):
                q[k] = _pos(p[k], inside)
        if _id(p.get('hold')) in PROPS:
            q['hold'] = _id(p['hold'])
        if word(p.get('word')):
            q['word'] = word(p['word'])
        A = [{'word': word(a.get('word')), **({'do': a['do']} if a.get('do') in DO else {}), **({'face': a['face']} if a.get('face') in FACE else {})} for a in p.get('acts') or [] if isinstance(a, dict)][:2]
        if A:
            q['acts'] = A
        for o in P:                                               # nobody stands inside somebody else
            if o.get('on') == q.get('on') and abs(o['at'][0] - q['at'][0]) < (.55 if on else .95) and abs(o['at'][1] - q['at'][1]) < .8:
                q['at'][0] = round(o['at'][0] + (.58 if on else 1) * (1 if q['at'][0] >= o['at'][0] else -1), 2)
        P.append(q)
    ids = {p['id'] for p in P}; props = {p['name'] for p in F['places'][place]['props']}; C = []
    for c in (r.get('cam') or [])[:2]:
        if not isinstance(c, dict):
            continue
        on = [x for x in ([_id(o)] if _id(o) in ids or _id(o) in props else [thing(o)] if thing(o) else [] for o in ([c['on']] if isinstance(c.get('on'), str) else c.get('on') or [])) for x in x]
        if not on and c.get('on') not in ('place', ['place']):
            bad.append(f'the camera looks at {_j(c.get("on"))}, which is not in this shot (people here: {sorted(ids)}, models here: {_j({k: list(m["parts"]) for k, m in models.items()})})')
        k = {'on': on or ['place'], 'size': c.get('size') if c.get('size') in SIZES else 'full', 'side': _num(c.get('side'), -75, 75), 'up': _num(c.get('up'), -20, 70, 8)}
        if k['size'] in ('face', 'half') and not set(on) & ids:
            k['size'] = 'close'
        if C:
            k['word'] = word(c.get('word'))
        C.append(k)
    C = C or [{'on': [P[0]['id']] if P else ['place'], 'size': 'half' if P else 'wide', 'side': 15, 'up': 6}]; sets, tags = [], []
    for x in (r.get('set') or [])[:4]:
        m, _, st = str(x.get('model') or '').partition('.') if isinstance(x, dict) else ('', '', ''); m, st = _id(m), _id(st or (x.get('state') if isinstance(x, dict) else ''))
        if m in F['models'] and st in F['models'][m]['states']:
            sets.append({'model': m, 'state': st, 'to': _num(x.get('to'), -100, 100, 1), 'take': _num(x.get('take'), .1, 12, .9), **({'word': word(x.get('word'))} if word(x.get('word')) else {})})
        elif x:
            bad.append(f'"{x.get("model") if isinstance(x, dict) else x}" is no state of a model (use {_j([f"{a}.{b}" for a, v in F["models"].items() for b in v["states"]])})')
    for x in (r.get('tag') or [])[:3]:
        on = isinstance(x, dict) and (thing(x.get('on')) or (_id(x.get('on')) if _id(x.get('on')) in ids | props else ''))
        if on and x.get('text'):
            tags.append({'on': on, 'text': schema.clean(x['text'], 30), **({'word': word(x.get('word'))} if word(x.get('word')) else {})})
    if strict and bad:
        raise ValueError('; '.join(bad[:4]))
    out = {'type': 'film', 'place': place, 'people': P, 'cam': C, 'set': sets, 'tag': tags}
    if word(r.get('jolt')):
        out['jolt'] = word(r['jolt'])
    s = r.get('sfx'); s = {'name': s} if isinstance(s, str) else s if isinstance(s, dict) else {}
    if s.get('name') in schema.SFX:
        w = word(s.get('word')); out['sound'] = [s['name'], round(next((i for i, x in enumerate(said) if w and x.startswith(w)), 0) / max(1, len(said)), 2)]
    return out


def _rows(texts, notes=None):
    return '\n'.join(f'{i + 1}. {t}' + (f'   [the creator wants to see: {notes[i]}]' if (notes or {}).get(i) else '') for i, t in enumerate(texts))


def _bible_text(kind, long):
    hero = ('The machine, thing or force that is explained is a MODEL: a big cut-away view that a builder will code from your description, open towards the viewer, so that everything important inside can be seen and moves the way it really does. It is the star of most shots. At most ' + ('4' if long else '2') + ' models; one good one that can do everything beats three.'
            if kind == 'machine' else 'A MODEL is a special thing the story turns on that is not in the list of props (a strange machine, a huge jar with dragons, a broken bridge). A builder codes it from your description. 0 to 2 of them, only when the story needs it.')
    return f'''1. "places": {'up to 8' if long else '1 to 3'} places, each {{"kind", "time", "props": [{{"name", "at": [x, z], "turn", "text"}}], "signs": ["short words on shop signs"]}}.
2. "cast": every person with a fixed look: {{"who": "man|woman|boy|girl|old man|old woman", "wear": "{'|'.join(WEAR)}", "color": "#rrggbb", "hair": "{'|'.join(HAIR)}", "hat": "{'|'.join(HATS)}" or "", "beard", "mustache", "glasses", "fat", "tall": true}}. Clothes fit the country and the century. Everybody must be told apart at a glance. 2 to 6 people{'; in an explanation ordinary people use the machine and react (fear, pride, relief), they are what makes it fun' if kind == 'machine' else ''}.
3. "models": {hero} Each: {{"place", "at": [x, z], "turn": 0, "dims": "width x height x depth in metres", "what": "exact building description: which parts, their shapes, colours, where they sit, what is cut open, how it works, how the parts move together", "parts": {{"name": "what it is"}} (3 to 7, everything the camera or a label needs), "states": {{"name": "what is seen at 0 and at 1, and which way it moves"}} (2 to 6), "start": {{"state": 0}}}}. The physics must be right: what turns, which way, what pulls what. If people ride in it, say so and make it big enough (2.1 m high inside).'''


def direct(texts, meta, kind, lang, notes=None, F=None, only=None, why=None):
    """narration lines -> (the world, one scene per line). F: the world exists already; only: line numbers to stage again, why: what was wrong with them."""
    from .story import LANGS
    long = len(texts) > 34; story_ = f'''You direct a drawn 3D film for a vertical short video: a world of simple inked figures and cut-away machines, like the best hand-drawn explainer animations. One camera glides through it without stopping.
TITLE: {meta.get('title')}
THE NARRATION ({LANGS[lang][0]}), one shot per line. The words are final.
{_rows(texts, notes)}

{STAGE}
{RULES}
'''; tries = [0]; got = {}

    def shots(raw, W, nums):
        for r in raw.get('shots') or []:
            if isinstance(r, dict) and str(r.get('n')).isdigit() and int(r['n']) in nums:
                try:
                    got[int(r['n'])] = shot(r, W, texts[int(r['n']) - 1], strict=tries[0] < 3)
                except ValueError as e:
                    raise ValueError(f'shot {r["n"]}: {e}')
        gone = [n for n in nums if n not in got]
        if gone:
            raise ValueError(f'shots {gone} are missing')
        return raw
    if F is None and not long:
        world = {}

        def check(raw):
            tries[0] += 1; world['F'] = bible(raw, kind, strict=tries[0] < 3); return shots(raw, world['F'], range(1, len(texts) + 1))
        llm.complete_json(f'''{story_}
First design the world, then stage every line in it.
{_bible_text(kind, False)}
4. "shots": exactly {len(texts)}, one per line, each: {SHOT}
Leave out keys you do not need. Return ONLY JSON {{"places": {{...}}, "cast": {{...}}, "models": {{...}}, "shots": [...]}}''', check, stage='plan', repairs=2)
        return world['F'], [got[i + 1] for i in range(len(texts))]
    if F is None:
        def check(raw):
            tries[0] += 1; return bible(raw, kind, strict=tries[0] < 3)
        F = llm.complete_json(f'''{story_}
Design the world in which all of this can be shown; other people will stage the lines in it.
{_bible_text(kind, True)}
Return ONLY JSON {{"places": {{...}}, "cast": {{...}}, "models": {{...}}}}''', check, stage='plan', repairs=2)
    nums = sorted(only) if only else list(range(1, len(texts) + 1)); show = {**F, 'models': {k: {a: m[a] for a in ('place', 'at', 'what', 'parts', 'states')} for k, m in F['models'].items()}}

    def part(group):
        n = [0]

        def check(raw):
            n[0] += 1; tries[0] = n[0]; return shots(raw, F, group)
        llm.complete_json(f'''{story_}
THE WORLD, already built: {_j(show)}
{('These shots were drawn and a viewer found faults. Stage them again so that the fault is gone:' + chr(10) + chr(10).join(f'{i}: {why[i]}' for i in group if i in why)) if why else ''}
Stage ONLY the lines {group[0]} to {group[-1]}{'' if len(group) == group[-1] - group[0] + 1 else f' that are in this list: {group}'}. States keep their value from shot to shot. Each: {SHOT}
Leave out keys you do not need. Return ONLY JSON {{"shots": [...]}}''', check, stage='plan', repairs=2)
    groups = [nums[i:i + GROUP] for i in range(0, len(nums), GROUP)]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(part, groups))
    return F, {n: got[n] for n in nums} if only else [got[i + 1] for i in range(len(texts))]


# ---------------------------------------------------------------- the machines
TOOLS = '''m.box(w, h, d, color, [x, y, z], {to, tilt, turn, roll, round})      at = its CENTRE. tilt/turn/roll = degrees around x/y/z. to = group it belongs to
m.cyl(radius, height, color, at, {axis: 'x'|'z', top: radius, open: true})     m.ball(r, color, at, {half, squash: [x, y, z]})     m.cone(r, h, color, at, {axis})
m.hoop(r, thickness, color, at, {tilt, arc})     m.tube([[x, y, z], ...], radius, color, {closed})     m.lathe([[radius, y], ...], color, at)
m.plate([[x, y], ...], depth, color, at, {holes: [[x, y, r]]})      a flat outline in the x-y plane with thickness, for sections and brackets
m.glass(w, h, d, at)     m.gear(r, teeth, width, color, at)     m.wheel(r, width, color, at)  grooved pulley, turns with .rotation.z     m.sign('TEXT', w, h, at, {bg, color})
const g = m.group([x, y, z], {to, turn})      a group; move it with g.position.y, g.rotation.z ...; children are placed relative to it
const r = m.rope(radius, color); r.set([x, y, z], [x, y, z])      call r.set in the update function     const s = m.spring(radius, turns, color, at); s.set(height)
const a = m.arrow('#d2331f', at, {width: .1}); a.set(length, [dx, dy, dz])      a force arrow, length 0 hides it
const f = m.flow([[x, y, z], ...], count, color, size, {closed}); f(t, speed, on)      beads (water, air, current) running along a path; on 0..1
const p = m.puffs(at, {color, size, up}); p(t, on)  smoke or steam     const fl = m.flame(at, size); fl(t, on)
m.prop('name', at, {size, turn})  ready things: window door motor pipe battery bulb magnet bucket barrel car truck train wagon plane rock tree house tower fire ...
m.name('part', object)     names a part. m.lerp(a, b, k)  m.clamp(x, lo, hi)  m.ease(k)  m.sin  m.cos  m.PI  m.rng()  (never Math.random)'''
EXAMPLE = '''KIT.model('lift', (m) => {
  m.box(4.4, .2, 2.6, '#c4602f', [0, 9.4, 0]); for (const x of [-1.6, 1.6]) m.box(1.2, 9.3, 2.4, '#ecdcb6', [x, 4.65, 0]); m.box(2, 9.3, .12, '#bfcfc0', [0, 4.65, -1.15]);       // the front is open
  const wheel = m.wheel(.4, .22, '#8a9096', [0, 10.1, 0]); m.name('wheel', wheel);
  const cab = m.group([-.4, 0, 0]); m.box(1.1, .08, 1, '#a4602f', [0, .04, 0], { to: cab }); m.box(1.1, .08, 1, '#a4602f', [0, 2.2, 0], { to: cab }); m.box(1.1, 2.1, .05, '#c98a4c', [0, 1.1, -.48], { to: cab }); m.name('cab', cab);
  const weight = m.group([.65, 0, 0]); m.box(.4, 1.2, .4, '#3b3a42', [0, .6, 0], { to: weight }); m.name('weight', weight);
  const a = m.rope(.025), b = m.rope(.025), pull = m.arrow('#d2331f', [.65, 0, .4]);
  return (s, t) => {                                   // s.height, s.pull: the states, moving smoothly from 0 to 1. t: seconds
    const y = s.height * 6.6, z = 7.6 - y; cab.position.y = y; weight.position.y = z; wheel.rotation.z = y / .4;
    a.set([-.4, y + 2.2, 0], [-.4, 10.1, 0]); b.set([.65, z + 1.2, 0], [.4, 10.1, 0]); pull.position.y = z; pull.set(s.pull * .8, [0, -1, 0]);
  };
});'''


def _model_prompt(mid, m, title, lines, code=None, faults=None, where=''):
    return f'''Write the JavaScript of one 3D model for a drawn explainer film "{title}". It is rendered with flat colours, dark ink outlines and one sun, so clear big shapes and well chosen colours count.
MODEL ID: {mid}. SIZE: {m['dims'] or 'as described'}. Stands on y = 0 {where}, centred at x = 0, z = 0; its open side faces the viewer (+z).
WHAT IT IS: {m['what']}
PARTS that must be named with m.name: {_j(m['parts'])}
STATES your update function receives as numbers (normally 0 to 1): {_j(m['states'])}; at the start {_j(m['start'] or 'all 0')}
WHAT IS SAID WHILE IT IS SEEN: {' '.join(lines)[:1800]}

TOOLS (metres; there is nothing else; plain JavaScript, no imports, no DOM, no timers)
{TOOLS}

EXAMPLE of the form and the level of care
{EXAMPLE}

RULES
- Cut it open: nothing may stand between the viewer (+z) and the parts that matter. No front wall, or one of m.glass.
- Recognisable at a glance and rich: 25 to 90 shapes, proportions like the real thing, bolts, ribs, frames, floors where they really are. Everything touches what it hangs on or stands on; nothing floats, nothing sticks through something else, two faces never lie in the same plane (offset by 0.01).
- Parts that belong together move together and at the right ratio (rope speed = wheel edge speed, gears turn against each other). Every state changes something big enough to be seen. Everything is computed from s and t alone, never accumulated: the frames are drawn in any order. States may go down again.
- Colours: warm natural ones (cream, brick, wood, teal, olive, mustard, steel). No pink, purple or neon. The important moving part has the strongest colour. Dark parts never on dark ground.
- At most {'170' if m['dims'] else '150'} lines.
{f"""THE CURRENT CODE HAS FAULTS. Return the whole corrected code.
FAULTS: {'; '.join(faults)}
CODE
{code}
""" if code else ''}Return ONLY the code, starting with KIT.model('{mid}', and ending with }});'''


def check_code(code, mid):
    """problems of the code of a model, before it ever runs."""
    if not re.search(r"KIT\.model\(\s*['\"]" + re.escape(mid) + r"['\"]", code):
        return [f"it must start with KIT.model('{mid}', (m) => {{"]
    out = [x for x in sandbox.check(f"KIT.shot('x', () => {{}});\n{code}", 'x')]; s = sandbox._strip(code)
    if re.search(r'(?<![.\w$])(?:VS|D|W0)\b|KIT\.(?!model\b)', s):
        out.append('only KIT.model and the tools of m may be used')
    return out


def build_models(p, sb, faults=None):
    """writes scene/film.js: the code of every model of the film. faults: {model: [what is wrong]} -> only these are written again."""
    F = sb['film']; d = p / 'scene'; d.mkdir(exist_ok=True); lines = {k: [s['line'] for s in sb['shots'] if k in _j(s.get('scene') or {})] or [s['line'] for s in sb['shots']] for k in F['models']}; imgs = [p / 'snaps' / 'world.jpg'] if faults and (p / 'snaps' / 'world.jpg').exists() else []

    def one(k):
        f = d / f'model_{k}.js'; old = f.read_text(encoding='utf-8') if f.exists() else None
        if old and not (faults or {}).get(k):
            return
        note = list((faults or {}).get(k) or []); code = old if note else None
        for _ in range(3):
            r = llm.complete(_model_prompt(k, F['models'][k], sb['title'], lines[k], code, note or None), images=imgs if code and old else (), stage='code', timeout=900); r = re.sub(r'^.*?```(?:js|javascript)?\s*\n|\n```.*$', '', r, flags=re.S) if '```' in r else r; i = r.find('KIT.model('); r = r[i:].strip() if i >= 0 else r
            note = check_code(r, k)
            if not note:
                f.write_text(r + '\n', encoding='utf-8'); return
            code = r
        if not old:
            raise RuntimeError(f'the machine "{k}" could not be built: {note[0]}')
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(one, F['models']))
    (d / 'film.js').write_text('\n'.join((d / f'model_{k}.js').read_text(encoding='utf-8') for k in F['models']), encoding='utf-8')


# ---------------------------------------------------------------- looking at the film before it is made
def guess(sb):
    """a timeline before the voice exists: about how long every sentence takes."""
    from . import story
    v = story.pace(sb['language'], sb.get('format'), sb.get('opts')); shots, at = [], 0
    for s in sb['shots']:
        w = script.words(s['line']); d = max(1.2, len(w) / v + .3); shots.append({'id': s['id'], 'start': at, 'dur': round(d, 2), 'lead': 0, 'wav': '', 'words': [[x, round(.1 + i * (d - .35) / len(w), 2), round(.1 + (i + 1) * (d - .35) / len(w), 2)] for i, x in enumerate(w)]}); at += d
    return {'fps': 30, 'duration': at, 'shots': shots}


def preview(p, sb, ids=None, name='world'):
    """draws every scene in the middle and near its end -> ({shot: [problems]}, picture sheets)."""
    from . import critic, render, styles
    tl = read_json(p / 'timeline.json') or guess(sb); tl = tl if {t['id'] for t in tl['shots']} >= {s['id'] for s in sb['shots']} else guess(sb); data = render.page_data(p, sb, tl, styles.load(sb['style'])); data['wide'] = bool(sb.get('wide')); out = p / 'snaps'; out.mkdir(exist_ok=True); dur = {t['id']: t['dur'] for t in tl['shots']}
    ids = ids or [s['id'] for s in sb['shots'] if is_film(s)]; job = [{'id': i, 'frames': [int(dur[i] * 30 * k) for k in (.42, .9)]} for i in ids]; bad, pics = {}, []
    for ev in render._node(p, data, {'mode': 'snap', 'out': str(out.resolve()), 'shots': job, 'workers': 2}, 120 + 6 * len(job)):
        if ev['ev'] == 'snap':
            for r in ev['results']:
                pics.append((r['file'], ev['id']))
                for x in r['issues']:
                    if x['msg'] not in bad.setdefault(ev['id'], []):
                        bad[ev['id']].append(x['msg'])
        elif ev['ev'] == 'error':
            bad.setdefault(ev.get('id') or '', []).append('ERROR ' + ev['msg'][:400])
    pics.sort(key=lambda x: (x[1], Path(x[0]).name)); sheets = [critic.labelled_sheet(pics[i:i + 16], out / (f'{name}.jpg' if not i else f'{name}{i // 16}.jpg'), wide=bool(sb.get('wide'))) for i in range(0, len(pics), 16)]
    return {k: v for k, v in bad.items() if v}, sheets, pics


def watch(sb, sheets, pics, F, mem=None):
    """the strictest viewer: what is wrong with the pictures -> {'shots': {id: why}, 'models': {id: [why]}, 'score': 0..10}"""
    from . import critic
    line = {s['id']: s['line'] for s in sb['shots']}; mem = {} if mem is None else mem; key = {}; uses = {s['id']: [k for k in F['models'] if k in _j(s.get('scene') or {})] for s in sb['shots']}
    for i in dict.fromkeys(i for _, i in pics):
        key[i] = sha(line[i], *[Path(f).read_bytes() if Path(f).exists() else str(f) for f, j in pics if j == i])
    todo = [x for x in pics if (mem.get(x[1]) or {}).get('key') != key[x[1]]]                  # the very same pictures were judged in the round before
    if len(todo) < len(pics):
        log(f'{len({i for _, i in todo})} of {len(key)} scenes changed and are looked at again', 'critic'); wide = bool(sb.get('wide')); pics = todo
        sheets = [critic.labelled_sheet(pics[i:i + 16], Path(pics[i][0]).parent / f'changed{i // 16}.jpg', wide=wide) for i in range(0, len(pics), 16)]

    def ask(n):
        part = list(dict.fromkeys(i for _, i in pics[n * 16:n * 16 + 16]))
        r = llm.complete_json(f'''You check a drawn 3D explainer film before it is published. The sheet holds two moments of every shot (middle and end), labelled with the shot's id; label and red frame are ours. The narrator says:
{chr(10).join(f'{i}: "{line[i]}"' for i in part)}
Machines in this film (built from code): {_j({k: {'what': m['what'][:500], 'parts': list(m['parts'])} for k, m in F['models'].items()})}
Name only what a viewer would really notice:
- "shots": the picture does not show what the sentence says, the subject is hidden, cut off, far too small or missing, the picture is nearly empty, a person stands inside a thing, two shots in a row look the same.
- "models": the machine cannot be recognised, a part floats, sticks through another or is missing, the front hides the inside, a movement is physically wrong.
Say how to repair it in one short sentence each. The subtitle at the bottom is fine as it is. If a shot is good, leave it out.
Return JSON {{"score": 0 to 10 for how clear and lively it looks (3: one cannot follow it, 5: ordinary, several unclear pictures, 7: one watches to the end, 9: as good as the biggest explainer channels), "shots": [{{"id": "s01", "why": "..."}}], "models": [{{"id": "...", "why": "..."}}]}}''', lambda d: d if isinstance(d.get('shots'), list) else 1 / 0, images=[sheets[n]], fast=True, stage='critic', repairs=1)
        return part, r
    with ThreadPoolExecutor(3) as ex:
        for job in [ex.submit(ask, n) for n in range(len(sheets))]:
            try:
                part, r = job.result()
            except Exception as e:
                log(f'nobody could look at some of the pictures ({str(e)[:90]})', 'critic', 'warn'); continue
            why = {x['id']: schema.clean(x.get('why'), 240) for x in r['shots'] if isinstance(x, dict) and x.get('id') in part}; bad = [(_id(x.get('id')), schema.clean(x.get('why'), 300)) for x in r.get('models') or [] if isinstance(x, dict) and _id(x.get('id')) in F['models']]
            for i in part:
                mem[i] = {'key': key[i], 'why': why.get(i), 'score': _num(r.get('score'), 0, 10, 5), 'models': [b for b in bad if b[0] in uses[i]] or ([b for b in bad if not any(b[0] in uses[j] for j in part)] if i == part[0] else [])}
    seen = [(i, mem[i]) for i in key if (mem.get(i) or {}).get('key') == key[i]]; out = {'shots': {i: m['why'] for i, m in seen if m['why'] is not None}, 'models': {}}
    for _, m in seen:
        for k, t in m['models']:
            if t not in out['models'].setdefault(k, []):
                out['models'][k].append(t)
    out['score'] = round(sum(m['score'] for _, m in seen) / len(seen), 1) if seen else None; return out


def make(p, sb, rounds=2):
    """machines, a look at the whole film, repairs. Leaves the storyboard and scene/film.js ready for rendering."""
    log('building the machines and the world of the film', 'code', pct=28); mem = {}; build_models(p, sb); texts = [s['line'] for s in sb['shots']]; best = None
    for n in range(rounds + 1):
        bad, sheets, pics = preview(p, sb); broken = {k: [] for k in sb['film']['models']}; hard = [m for v in bad.values() for m in v if m.startswith('ERROR')]
        if hard:                                                    # code that does not run: nothing can be seen yet
            named = {k for k in broken if any(f'model {k}' in m or f"'{k}'" in m for m in hard)} or set(broken)
            if (n == rounds or not named) and best:                 # the repair made it worse: the film from before it still works
                break
            if n == rounds or not named:
                raise RuntimeError(f'the machine of this film does not work: {hard[0][:200]}')
            log(f'a machine does not run yet, it is repaired: {hard[0][:120]}', 'code', 'warn', pct=32); build_models(p, sb, {k: sorted(set(hard))[:3] for k in named}); continue
        if llm.provider_name() == 'offline':
            break
        seen = watch(sb, sheets, pics, sb['film'], mem); why = {i: ', '.join(filter(None, [seen['shots'].get(i), '; '.join(bad.get(i, []))])) for i in {*seen['shots'], *bad}}; score = (seen['score'] or 5) - .25 * len(why) - .7 * len(seen['models'])
        files = {f.name: f.read_text(encoding='utf-8') for f in (p / 'scene').glob('*.js')}; state = (score, json.loads(_j(sb['shots'])), files, seen['score']); log(f'looked at the film: {seen["score"]}/10, {len(why)} scenes and {len(seen["models"])} machines to improve', 'critic', pct=36 + n * 5)
        gain = 9 if best is None else score - best[0]
        if gain > 0:
            best = state
        if n == rounds or not why and not seen['models'] or (seen['score'] or 0) >= 8 and len(why) <= 2 and not seen['models']:
            break
        if gain < .5:                                               # the last repair hardly helped: another one costs a lot and helps as little
            log('the last repair hardly made it better, so no more of them', 'critic'); break
        nums = {s['id']: i + 1 for i, s in enumerate(sb['shots']) if is_film(s)}; again = {nums[i]: w for i, w in why.items() if i in nums}
        with ThreadPoolExecutor(2) as ex:
            a = ex.submit(build_models, p, sb, seen['models']) if seen['models'] else None; b = ex.submit(direct, texts, sb, sb['format'], sb['language'], None, sb['film'], set(again), again) if again else None
            try:
                a and a.result()
                for i, sc in (b.result()[1] if b else {}).items():
                    sb['shots'][i - 1]['scene'] = sc
            except llm.LLMError as e:
                log(f'no more repairs ({str(e)[:90]})', 'critic', 'warn'); break
        sounds(sb)
    if best:
        sb['shots'] = best[1]
        for name, text in best[2].items():
            (p / 'scene' / name).write_text(text, encoding='utf-8')
        sb['film']['score'] = best[3]
        if best[3] is not None and best[3] < 5:                      # a weak film is not a finished film
            raise Weak(f'the pictures of this film did not get good enough ({best[3]}/10), so it is not made. Press the button again for a new try, or choose another topic')
    sb['film']['ready'] = True; write_json(p / 'storyboard.json', sb); return sb


# ---------------------------------------------------------------- the storyboard
def is_film(s):
    return (s.get('scene') or {}).get('type') == 'film'


def sounds(sb):
    for s in sb['shots']:
        c = s['scene'].get('sound') if is_film(s) else None
        if c:
            s['sfx'] = [{'name': c[0], 'at': round(c[1] * max(1.2, len(script.words(s['line'])) / 2.5), 2)}]
    return sb


def ink(rows):
    """pencil, light and shading of this film: the ones used longest ago."""
    used = [r.get('ink') for r in rows if r.get('ink') is not None]; n = min(range(len(INKS)), key=lambda i: (-(used.index(i) if i in used else 99), random.random())); return {**INKS[n], 'n': n}


def stage(texts, meta, req, kind, rows, notes=None, own=False):
    from . import formats, story
    log(f'directing {len(texts)} scenes in one drawn world', 'plan', pct=10); F, scenes = direct(texts, meta, kind, req['language'], notes)
    sb = schema.normalize({**{k: meta.get(k) for k in (*story.KEEP, 'shape')}, 'chapters': meta.get('chapters'), 'format': kind, 'engine': 'scenes', 'wide': bool(req.get('wide')), 'shots': [{'line': t, 'scene': sc, 'caption_mode': '2-3-word'} for t, sc in zip(texts, scenes)]}, formats.FORMATS[kind]['style'], req['language'], '2-3-word')
    if own:
        sb['own'] = True
    for k in ('hashtags', 'ask', 'see', 'subject', 'sources'):
        if meta.get(k) and not sb.get(k):
            sb[k] = meta[k]
    sb['film'] = {**F, 'ink': ink(rows)}; sb['thumb'] = story.cover_words(meta.get('thumb'), texts); return sounds(sb)


def speak(sb):
    """the text for the voice in the letters of the language, sentence by sentence (Hinglish is read from Devanagari)."""
    from . import story
    nat = story.native(sb['language']); L = [s for s in sb['shots'] if not s.get('speech')] if nat else []; got = {}
    for n in range(0, len(L), 40):
        part = L[n:n + 40]

        def check(d):
            r = [schema.clean(x, 500) for x in d['speech']]
            if len(r) != len(part) or any(not re.search(nat[2], x) for x in r):
                raise ValueError(f'{len(r)} sentences, need exactly {len(part)}, all in {nat[1]} letters')
            return r
        got.update(zip((s['id'] for s in part), llm.complete_json(f'''Write these sentences in {nat[1]} letters for a narrator: word for word the same, nothing translated, added or left out; English words as they sound; numbers as spoken words.
{chr(10).join(f'{i + 1}. {s["line"]}' for i, s in enumerate(part))}
Return ONLY JSON {{"speech": ["exactly {len(part)} sentences"]}}''', check, fast=True, stage='plan', repairs=2)))
    for s in sb['shots']:
        if got.get(s['id']):
            s['speech'] = got[s['id']]
    return sb


def complete(sb, todo):
    """lines typed in or changed by hand: their voice text and, for new ones, their own staging. The words are never touched."""
    texts = [s['line'] for s in sb['shots']]; nums = {i + 1 for i, s in enumerate(sb['shots']) if s in todo and (s['fresh'] == 'new' or not is_film(s)) and (s.get('scene') or {}).get('type') not in ('intro', 'outro')}; got = {}
    try:
        got = direct(texts, sb, sb['format'], sb['language'], None, sb['film'], nums)[1] if nums else {}
    except (llm.LLMError, ValueError) as e:
        log(f'the AI did not answer ({str(e)[:100]}); the new lines borrow the picture beside them', 'plan', 'warn')
    for i, s in enumerate(sb['shots']):
        if i + 1 in nums:
            near = next((x['scene'] for d in range(1, len(texts)) for x in (sb['shots'][i - d] if i >= d else None, sb['shots'][i + d] if i + d < len(texts) else None) if x and is_film(x)), None); s['scene'] = got.get(i + 1) or ({**near, 'set': [], 'tag': []} if near else {'type': 'film', 'place': next(iter(sb['film']['places'])), 'people': [], 'cam': []})
        s.pop('fresh', None)
    try:
        speak(sb)
    except (llm.LLMError, ValueError):
        pass
    sb['film'].pop('ready', None); return sounds(sb)


def again(sb, ids, why):
    """scenes a reviewer refused: staged anew in the same world."""
    nums = {i + 1: why.get(s['id']) or 'the picture does not show the sentence' for i, s in enumerate(sb['shots']) if s['id'] in ids and is_film(s)}
    if nums:
        for i, sc in direct([s['line'] for s in sb['shots']], sb, sb['format'], sb['language'], None, sb['film'], set(nums), nums)[1].items():
            sb['shots'][i - 1]['scene'] = sc
    sounds(sb); return [sb['shots'][i - 1]['id'] for i in nums]


def safe(sc):
    """the plainest version of a scene that could not be drawn."""
    return {'type': 'film', 'place': sc.get('place'), 'people': [{k: v for k, v in q.items() if k in ('id', 'at', 'do', 'face')} for q in (sc.get('people') or [])[:2] if not q.get('on')], 'cam': [{'on': ['place'], 'size': 'wide', 'side': 12, 'up': 10}], 'set': [], 'tag': []}
