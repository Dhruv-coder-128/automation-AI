"""Cartoon stories. The AI writes only words: who plays, what is said, and for every shot the stage, what each character does and feels, and the camera.
Drawing, acting and lip movement are engine/kit/toon.js on this PC, so a cartoon costs one request (a long film: one plan and a few chapters) and no picture
quota. The user can bring own characters and choose the art, the tone and the lesson; in a series the characters of part 1 come back unchanged."""
import json, re
from concurrent.futures import ThreadPoolExecutor
from . import llm, paths, schema, script
from .director import LANGS
from .util import log, read_json, sha, write_json

PAINTED = {'movie': '3D animated movie', 'painted': 'Hand-painted film, warm', 'clay': 'Clay figures', 'ink': 'Comic, inked', 'storybook': 'Watercolour storybook', 'dark': 'Dark film, moonlight'}      # painted picture by picture on this PC (paint.py)
DRAWN = {'bold': 'Bold cartoon (thick outlines)', 'comic': 'Comic book (dots)', 'soft': 'Picture book (soft, no lines)', 'paper': 'Paper cut-out', 'sketch': 'Pencil sketch'}                # drawn by code (toon.js): fast, needs no graphics card
ARTS = {**PAINTED, **DRAWN}
PLAIN = {'movie': 'soft', 'painted': 'soft', 'clay': 'paper', 'ink': 'comic', 'storybook': 'sketch', 'dark': 'comic'}          # what is drawn where nothing can be painted
TONES = {
    'funny': ('Comedy', 'A comedy of everyday Indian life: one small wish or lie that grows into a bigger and bigger mess. Running gag, comic misunderstanding, the punchline turns the first line upside down. Funny because it is true, never because somebody is mocked.'),
    'moral': ('Moral story', 'A fable like the Panchatantra: clear wish, clever obstacle, a choice, the price of that choice. The lesson is SHOWN by what happens and said in one short, surprising sentence at the end, never preached.'),
    'wit': ('Clever minister', 'A riddle or an unfair order in front of everybody, in the spirit of Birbal and Tenali Rama but with your own characters. The clever one answers with a trick that makes the whole court laugh; the viewer should try to solve it first.'),
    'spooky': ('Spooky comedy', 'A ghost story told with a smile: quiet beginning, one strange detail after another, a real shiver, and a twist that explains everything or makes it funny. No blood, no gore.'),
    'heart': ('Emotional', 'A small, quiet story about family, friendship or kindness that brings a tear: one object or habit from the beginning comes back at the end and means something else now.'),
    'adventure': ('Adventure', 'A quest: a goal, a way full of dangers, a helper nobody took seriously, a moment when all is lost, a brave idea.'),
    'fear': ('Real horror', 'A serious ghost story. One wrong detail, then the next one, closer every time; silence before the shock; the worst is only suggested. No jokes, no blood, no gore.'),
    'strange': ('Strange world', 'One impossible rule that everybody finds normal, followed to its last consequence: funny, then uncomfortable, then true.'),
    'epic': ('Epic', 'An old heroic tale told with respect: a vow, a doubt, a price. Dignified words, great pictures, silence after the hardest sentence.'),
    'suspense': ('Suspense', 'A mystery in a small world: something is gone or somebody lies. Every shot gives one clue, the viewer suspects the wrong one, the last clue changes everything.'),
}
PEOPLE = ('human',)
ANIMALS = ('lion', 'tiger', 'cat', 'dog', 'fox', 'rabbit', 'monkey', 'mouse', 'elephant', 'cow', 'donkey', 'bear', 'crow', 'parrot', 'owl', 'frog', 'crocodile', 'snake')
THINGS = ('mango', 'tomato', 'potato', 'onion', 'chilli', 'banana', 'egg', 'apple', 'phone', 'book', 'money', 'cloud', 'pot', 'brain', 'tooth')
ODD = ('ghost', 'robot', 'alien', 'skeleton')
LOOK = {'age': ('kid', 'adult', 'old'), 'gender': ('male', 'female'), 'build': ('normal', 'thin', 'big'), 'skin': ('fair', 'light', 'medium', 'brown', 'dark'), 'hair': ('short', 'spiky', 'curly', 'long', 'braid', 'ponytail', 'bun', 'bob', 'veil', 'bald'),
        'haircolor': ('black', 'brown', 'grey', 'white', 'red', 'blond'), 'beard': ('none', 'short', 'long'), 'moustache': ('none', 'small', 'big'), 'outfit': ('shirt', 'tshirt', 'hoodie', 'kurta', 'dhoti', 'saree', 'dress', 'school', 'suit', 'coat', 'uniform', 'robe', 'armor', 'vest'),
        'hat': ('none', 'turban', 'crown', 'cap', 'police', 'topi', 'helmet', 'straw'), 'face': ('round', 'long', 'wide', 'square')}
FLAGS = ('glasses', 'scarf', 'tilak')
PLACES = ('home', 'kitchen', 'bedroom', 'school', 'office', 'shop', 'hospital', 'palace', 'jail', 'lab', 'street', 'village', 'market', 'forest', 'farm', 'river', 'beach', 'mountain', 'desert', 'city', 'road', 'temple', 'fort', 'graveyard', 'cave', 'space', 'rooftop', 'playground', 'station', 'snow')
TIMES = ('day', 'morning', 'evening', 'night', 'rain')
ACTS = ('stand', 'talk', 'explain', 'point', 'up', 'wave', 'cheer', 'think', 'hips', 'cross', 'walk', 'run', 'sneak', 'jump', 'dance', 'sit', 'kneel', 'sleep', 'fall', 'cry', 'facepalm', 'shiver', 'back', 'give', 'hold', 'push', 'fight', 'bow', 'dig')
MOODS = ('neutral', 'happy', 'laugh', 'proud', 'sad', 'cry', 'angry', 'evil', 'shock', 'scared', 'think', 'confused', 'smug', 'love', 'sleepy', 'tired')
PROPS = ('stick', 'book', 'phone', 'bag', 'cash', 'letter', 'key', 'flower', 'sword', 'lamp', 'cup', 'food', 'gem', 'umbrella', 'laptop', 'magnifier', 'box', 'gift', 'flag', 'pot')
SETS = ('table', 'chest', 'fire', 'tree', 'bed', 'door', 'car', 'auto', 'well', 'chair', 'rock', 'cart', 'boat', 'tv')
FX = ('speed', 'burst', 'rays', 'gloom', 'hearts', 'stars', 'sparkle', 'question', 'alarm', 'anger', 'zzz', 'music', 'money', 'confetti', 'dust', 'flash')
CAMS = ('wide', 'full', 'two', 'medium', 'close', 'extreme')
SOUND = {'burst': 'impact', 'dust': 'impact', 'alarm': 'impact', 'flash': 'boom', 'gloom': 'heartbeat', 'speed': 'whoosh', 'sparkle': 'ding', 'money': 'ding', 'confetti': 'ding'}
LIKE = {'jungle': 'forest', 'house': 'home', 'room': 'home', 'living room': 'home', 'classroom': 'school', 'field': 'farm', 'garden': 'playground', 'park': 'playground', 'court': 'palace', 'throne': 'palace', 'castle': 'fort', 'sea': 'beach', 'lake': 'river', 'pond': 'river', 'town': 'street', 'bazaar': 'market', 'moon': 'space', 'roof': 'rooftop', 'laboratory': 'lab', 'prison': 'jail', 'clinic': 'hospital', 'cemetery': 'graveyard', 'hill': 'mountain', 'highway': 'road', 'train station': 'station'}
SAME = {'tears': 'cry', 'surprised': 'shock', 'shocked': 'shock', 'afraid': 'scared', 'fear': 'scared', 'nervous': 'scared', 'joy': 'happy', 'excited': 'laugh', 'worried': 'sad', 'curious': 'think', 'thinking': 'think', 'greedy': 'evil', 'sly': 'smug', 'angry': 'angry', 'furious': 'angry', 'calm': 'neutral', 'crying': 'cry', 'laughing': 'laugh'}
FILE = paths.DATA / 'characters.json'                 # the user's own cast
MOST = {False: 4, True: 6}                            # characters in one story


# ---------------------------------------------------------------- characters
def kinds():
    return (*PEOPLE, *ANIMALS, *THINGS, *ODD)


def character(c):
    """whatever the AI or the page says about a character -> only what the pencil understands."""
    c = c if isinstance(c, dict) else {}; name = schema.clean(c.get('name') or c.get('id'), 30); kind = str(c.get('kind') or 'human').lower().strip()
    out = {'id': re.sub(r'[^a-z0-9]+', '_', str(c.get('id') or name).lower()).strip('_')[:20] or 'x' + sha(name)[:5], 'name': name, 'kind': kind if kind in kinds() else 'human'}
    for k, L in LOOK.items():
        if str(c.get(k) or '').lower() in L and str(c[k]).lower() not in ('none', 'normal'):
            out[k] = str(c[k]).lower()
    for k in ('color', 'color2', 'accent', 'legs'):
        if re.fullmatch(r'#[0-9a-fA-F]{6}', str(c.get(k) or '')):
            out[k] = c[k]
    out.update({k: True for k in FLAGS if c.get(k) is True}); nature = schema.clean(c.get('nature') or c.get('role'), 120)
    if nature:
        out['nature'] = nature
    if schema.clean(c.get('looks'), 260):
        out['looks'] = schema.clean(c['looks'], 260)
    if c.get('voice'):
        out['voice'] = schema.clean(c['voice'], 24)
    return out


def mine():
    return read_json(FILE, [])


def keep(c):
    """saves one of the user's characters (same id: replaced)."""
    c = character(c)
    if not c['name']:
        raise ValueError('give the character a name')
    L = [x for x in mine() if x['id'] != c['id']]; write_json(FILE, [c, *L][:60]); return c


def forget(cid):
    write_json(FILE, [x for x in mine() if x['id'] != cid])


def wishes(raw):
    """the choices of the page for one cartoon."""
    raw = raw if isinstance(raw, dict) else {}; out = {}
    if raw.get('art') in ARTS:
        out['art'] = raw['art']
    if raw.get('tone') in TONES:
        out['tone'] = raw['tone']
    if raw.get('told') in ('talk', 'narrator'):
        out['told'] = raw['told']
    if schema.clean(raw.get('lesson'), 160):
        out['lesson'] = schema.clean(raw['lesson'], 160)
    cast = [character(c) for c in raw.get('cast') or [] if isinstance(c, dict) and (c.get('name') or c.get('id'))][:6]
    if cast:
        out['cast'] = list({c['id']: c for c in cast}.values())
    return out


def options():
    """everything the page offers."""
    from . import paint, vox
    return {'arts': ARTS, 'painted': PAINTED, 'drawn': DRAWN, 'painter': paint.card(), 'tones': {k: v[0] for k, v in TONES.items()}, 'people': PEOPLE, 'animals': ANIMALS, 'things': THINGS, 'odd': ODD, 'look': LOOK, 'flags': FLAGS, 'mine': mine(), 'voices': {**{k: v[0] for k, v in vox.PEOPLE.items()}, **{k: v[0].upper() + v[1:] for k, v in ((k, re.sub(r'^an? ', '', v)) for k, v in vox.ROLES.items())}}}


def earlier(req):
    """the characters of the part before, so that a series keeps its faces."""
    from . import series
    r = req.get('series') or {}
    if not r or r.get('part', 1) < 2:
        return None
    s = next((x for x in series.all_() if x['id'] == r.get('id')), None); t = None
    for q in reversed((s or {}).get('parts', [])[:r['part'] - 1]):
        t = t or read_json(paths.OUTPUT / (series.version(q) or '-') / 'storyboard.json', {}).get('toon')
    return t


# ---------------------------------------------------------------- one shot
def _pick(x, L, d=None, near=None):
    x = str(x or '').lower().strip(); x = (near or {}).get(x, x); return x if x in L else next((v for v in L if x and (x.startswith(v) or v.startswith(x) and len(x) > 3)), d)


def scene(sc, cast=None):
    """the picture of one shot, only with things that exist -> (scene, what was wrong)."""
    sc = sc if isinstance(sc, dict) else {}; ids = {c['id']: c['id'] for c in cast or []} | {c['name'].lower(): c['id'] for c in cast or []}; who, bad = [], []
    for w in sc.get('who') or []:
        w = {'id': w} if isinstance(w, str) else w
        if not isinstance(w, dict):
            continue
        i = str(w.get('id') or '').lower().strip(); i = ids.get(i, ids.get(i.replace(' ', '_'))) if cast is not None else i
        if not i or i in [x['id'] for x in who]:
            if not i:
                bad.append(f'unknown character "{w.get("id")}"')
            continue
        x = {'id': i, 'act': _pick(w.get('act'), ACTS, 'stand'), 'mood': _pick(w.get('mood'), MOODS, 'neutral', SAME)}
        for k, L, n in (('then', ACTS, None), ('feel', MOODS, SAME), ('prop', PROPS, None), ('enter', ('left', 'right', 'top', 'pop'), None), ('face', ('left', 'right'), None), ('look', ('camera',), None)):
            if v := _pick(w.get(k), L, None, n):
                x[k] = v
        who.append(x)
    out = {'type': 'toon', 'place': _pick(sc.get('place'), PLACES, 'street', LIKE), 'time': _pick(sc.get('time'), TIMES, 'day'), 'who': who[:4], 'camera': _pick(sc.get('camera'), CAMS, 'two')}; sp = str(sc.get('speaker') or '').lower().strip(); sp = ids.get(sp, ids.get(sp.replace(' ', '_'), '')) if cast is not None else sp
    if sp in [w['id'] for w in who]:
        out['speaker'] = sp
    for k, L in (('fx', FX), ('set', SETS), ('move', ('push', 'pull', 'pan', 'rise', 'drift'))):
        if v := _pick(sc.get(k), L):
            out[k] = v
    if schema.clean(sc.get('picture'), 420):
        out['picture'] = schema.clean(sc['picture'], 420)
    if schema.clean(sc.get('boom'), 16):
        out['boom'] = schema.clean(sc['boom'], 16).upper()
    if str(sc.get('take') or '').isdigit() and int(sc['take']):
        out['take'] = min(99, int(sc['take']))
    if isinstance(sc.get('cut'), (int, float)):
        out['cut'] = min(.8, max(.2, float(sc['cut'])))
    return out, bad


def painted(sb):
    """does this cartoon get painted pictures on this PC?"""
    from . import paint
    return (sb.get('toon') or {}).get('art') in PAINTED and paint.ready()


def is_toon(s):
    return (s.get('scene') or {}).get('type') == 'toon'


def film(shots):
    """the rules of a cutter: whoever comes for the first time enters, the camera never stays the same for long, no picture comes twice in a row."""
    inside, light = {'home', 'kitchen', 'bedroom', 'school', 'office', 'shop', 'hospital', 'palace', 'jail', 'lab', 'cave'}, None
    for s in shots:                                      # rain stays outside: a room keeps the light it had, and the bed of a bedroom is there already
        sc = s['scene']
        if sc['place'] in inside:
            if sc['time'] == 'rain':
                sc['time'] = light or 'night'
            light = sc['time']
        if (sc['place'], sc.get('set')) in (('bedroom', 'bed'), ('home', 'sofa'), ('kitchen', 'stove')):
            sc.pop('set')
    seen, last, run, sides = set(), None, 0, ['left', 'right', 'pop']
    for i, s in enumerate(shots):
        sc = s['scene']; n = len(sc['who']); new = [w for w in sc['who'] if w['id'] not in seen]
        for j, w in enumerate(sc['who']):
            if w['id'] not in seen and i and 'enter' not in w and (len(new) < n or n < 2):
                w['enter'] = 'right' if j >= n / 2 and n > 1 else sides[len(seen) % 3]
            if w['id'] in seen and w.get('enter') == 'pop':
                w.pop('enter')
            seen.add(w['id'])
        if n > 2 and sc['camera'] in ('close', 'extreme', 'medium') and not sc.get('speaker'):
            sc['camera'] = 'full'
        run = run + 1 if last and sc['camera'] == last['camera'] and sc['place'] == last['place'] else 0
        if run >= (1 if n < 2 else 2) or last and all(sc.get(k) == last.get(k) for k in ('camera', 'place', 'who')):
            order = ('medium', 'close', 'two', 'full') if n < 3 else ('full', 'two', 'wide'); sc['camera'] = next(c for c in order[i % 2:] + order[:i % 2] if c != sc['camera']); run = 0
        if not i:                                       # the headline stands over the first picture: no second word there, and room above the heads
            sc.pop('boom', None); sc['camera'] = 'full' if sc['camera'] not in ('two', 'wide') or n < 2 else sc['camera']
        if last and sc.get('fx') and sc.get('fx') == last.get('fx'):
            sc.pop('fx')
        s['sfx'] = [{'name': SOUND[sc['fx']], 'at': .1}] if sc.get('fx') in SOUND else [{'name': 'footsteps', 'at': .1}] if any(w['act'] in ('run', 'sneak') for w in sc['who']) else []
        s['transition'] = 'cut' if not last or last['place'] == sc['place'] and last['time'] == sc['time'] else s.get('transition') if s.get('transition') not in (None, 'cut') else ('whip', 'zoom')[i % 2]; last = sc
    return shots


def again(s):
    """another camera for the same shot (the button "Other animation")."""
    sc = s['scene']; order = [c for c in CAMS if len(sc.get('who') or []) < 3 or c not in ('close', 'extreme')]; k = order.index(sc['camera']) if sc.get('camera') in order else 0; moves = ('push', 'pan', 'rise', 'drift', 'pull')
    sc['camera'] = order[(k + 1) % len(order)]; sc['take'] = int(sc.get('take') or 0) + 1; sc['move'] = moves[(moves.index(sc['move']) + 1 if sc.get('move') in moves else 0) % 5]; return f'{sc["camera"]} {sc["move"]}'


# ---------------------------------------------------------------- the writer
def tools():
    """what the stage can show, for every prompt."""
    return f'''THE STAGE (use only these words)
place: {' '.join(PLACES)}
time: {' '.join(TIMES)}
act: {' '.join(ACTS)}
mood: {' '.join(MOODS)}
prop (in the hand): {' '.join(PROPS)}
set (stands beside them): {' '.join(SETS)}
fx: {' '.join(FX)}
camera: wide full two medium close extreme'''


def body_words():
    return f'''kind: human | {' '.join(ANIMALS)} | {' '.join(THINGS)} | {' '.join(ODD)}
{chr(10).join(f'{k}: {" ".join(L)}' for k, L in LOOK.items())}
glasses, scarf, tilak: true or left out. color (main garment), accent, legs: "#rrggbb", strong clear colours that differ from character to character, no pink, no purple. Animals may wear an outfit, things wear none.'''


def cast_rule(req, given):
    if given:
        return 'THE CHARACTERS ARE FIXED, use exactly these ids, names and natures and write them into "cast" unchanged:\n' + json.dumps([{k: c[k] for k in ('id', 'name', 'kind', 'age', 'gender', 'nature', 'looks') if c.get(k)} for c in given], ensure_ascii=False) + ('\nYou may add at most one small side character, described in full with the words below.\n' + body_words() if len(given) < 3 else '')
    return f'''CAST: 2 to {MOST[bool(req.get('wide'))] - 1} characters that are loved or hated at first sight, each with ONE strong habit that causes the story. Very different from each other in kind, size, colour and voice. Invented names that Indians find funny or warm; never a real person, never a known cartoon character{', no gods' if (req.get('toon') or {}).get('tone') != 'epic' else ''}.
{body_words()}'''


def shot_rule(req, nat):
    talk = (req.get('toon') or {}).get('told') != 'narrator'
    return f'''EVERY SHOT
- "line": 4 to 13 words, spoken aloud. {"Mostly what one character SAYS, in the first person, short and lively like real talk; the storyteller speaks only where time or place jumps or a thought is needed (about every fourth line). One line belongs to ONE voice: never 'he said', never two speakers in one line." if talk else "The storyteller tells everything, warm and lively; what somebody says is quoted inside his sentence."}
{f'- "speech": the same sentence, word for word, in {nat[1]} letters (English words stay in English letters, numbers as spoken words).' if nat else ''}
- "speaker": the id of the character who says this line; "" for the storyteller. The speaker is in "who".
- "who": 1 to 3 characters who are in the picture, from left to right, each with "act" and "mood" that SHOW the line even without sound. "then" and "feel": what he does and feels in the second half of the shot, whenever something turns; use them in most shots. "prop" when he holds something the story needs.
- "picture": 25 to 45 ENGLISH words for the illustrator: the exact place with two or three real things in it, what every character does with his hands and body and what his face shows, the light, what stands near and far. Write a character as [id]. One clear moment that tells the line without sound, never two moments; every picture is a different one: another angle, another distance, another place in the room. Nothing written in it.
- "place" and "time": change the stage often enough, at least {3 if req['length'] < 80 else 5} different places in the story if it allows that, but the same place always at the same time of day within one scene.
- "camera": near for feelings (close, extreme for the shock), wide for a new place, never the same three times.
- "fx": only where it hits, at most every third shot. "set" when a thing is part of the story. "boom": one comic word of at most 9 letters drawn large (DHADAM!, KYA?!, ARRE!) in at most every fifth shot, in the letters of the line.'''


def head(req, fmt, given, lang):
    from . import story
    t = req.get('toon') or {}; tone = t.get('tone')
    return f'''You write and direct cartoon Shorts that Indians of every age send to their family. Write ONE original cartoon in {LANGS[lang][0]}.
STORY IDEA: {req['idea']}
TONE: {TONES[tone][1] if tone else 'Choose what fits the idea best: comedy, fable, clever riddle, spooky comedy, emotional, adventure or suspense, and stay with it.'}
{f"WHAT IT LEAVES BEHIND: {t['lesson']}{chr(10)}" if t.get('lesson') else ''}{story.extra(req, fmt)}{story.manners(req) if hasattr(story, 'manners') else ''}
{story.DECENT} Never make fun of religion, caste, skin colour, body or disability; nobody is beaten for a laugh. Suitable for children, funny for adults.

THE STORY COMES FIRST
{story.COMPLETE}
HOW BIG IT IS: {story.room(req['length'])}
- Every shot is caused by the one before (because of that, but then). If a shot can be taken out and nothing is missing, it is the wrong shot.
- The hero wants one clear thing and DOES something for it; he pays a price, makes a mistake, decides. Somebody who only talks or waits is boring. Two people want opposite things and both are right.
- Show the reason early. The viewer knows after ten seconds who these people are to each other and what is lost if it goes wrong.
- A surprise or a new trouble every 6 to 8 seconds. The middle is where people leave: there the worst thing happens.
- The twist at about two thirds is prepared fairly and changes what the beginning meant. After it the story is NOT over: we see what the hero understands, what he does now, and how the two stand to each other at the end.
- The last line is the shortest and strongest of all.
- The end is a real end: the last two shots close the question of shot 1 with a thing or a sentence from the beginning that now means something else. Nobody explains the lesson, nothing stays unclear.
{story.HOOK}
No "ek baar ki baat hai", no greeting, no introduction of the characters. After the opening the story goes on from there; it never jumps back to tell a "before" for longer than one shot.
- Natural spoken language with rhythm: very short lines beside longer ones. Concrete things, no empty words.'''


def meta_rule(lang):
    from . import story
    return f'"title": "short title", {story.TITLE}, "description": "2 short sentences that make people curious, nothing given away", {story.FOUND}, "music": "playful | mystery | tense | cinematic | epic | lofi", {story.THUMB}'


SPINE = '"spine": {"hero": "who, and what he is to the other one", "wants": "what, and WHY it matters to him", "against": "who or what is against it, and why that is right too", "steps": ["because of that ...", "but then ...", "the worst moment"], "turn": "what nobody expected, and which early shot prepared it", "end": "what the hero understands and does, how it ends for everybody", "last": "what from shot 1 comes back and what it means now"}'
BEATS = ('hook', 'wish', 'trouble', 'worst', 'turn', 'end', 'last')
SHOT = '{"line": "...", %s"speaker": "id or empty", "place": "...", "time": "...", "camera": "...", "who": [{"id": "...", "act": "...", "mood": "...", "then": "...", "feel": "...", "prop": ""}], "picture": "...", "fx": "", "set": "", "boom": ""}'
BODY = '{"id": "short_latin_id", "name": "name in the language", "nature": "his one strong habit, 4 to 10 words", "looks": "20 to 35 English words for the illustrator: age, face, hair, body, clothes with their colours, one thing nobody else has", "kind": "...", "age": "...", "gender": "...", "build": "...", "skin": "...", "hair": "...", "haircolor": "...", "beard": "...", "moustache": "...", "outfit": "...", "hat": "...", "color": "#rrggbb", "accent": "#rrggbb", "legs": "#rrggbb"}'


def read_shots(raw, cast, lang, nat, lo=0, hi=0, strict=True):
    """the shots of a reply, cleaned; ValueError with what has to be repaired."""
    from . import story
    out, bad = [], []
    for i, r in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(r, dict) or not schema.clean(r.get('line'), 300):
            continue
        line = schema.clean(re.sub(r'[*#\[\]]', '', str(r['line'])), 300); line = line if re.search(r'[.!?।…"”]$', line) else line + '.'; sc, b = scene(r, cast); s = {'line': line, 'scene': sc}
        if nat and len(re.findall(nat[2], line)) < 3:
            sp = schema.clean(r.get('speech'), 500); a, z = len(script.words(sp)), len(script.words(line))
            if not re.search(nat[2], sp) or not .6 < a / max(1, z) < 1.7:
                bad.append(f'shot {i + 1}: "speech" must be the same sentence in {nat[1]} letters')
            else:
                s['speech'] = sp
        if not sc['who'] or b:
            bad.append(f'shot {i + 1}: ' + ('; '.join(b) or '"who" is empty'))
        if len(script.words(line)) > 20:
            bad.append(f'shot {i + 1}: {len(script.words(line))} words, at most 13; make two shots of it')
        out.append(s)
    n = sum(len(script.words(s['line'])) for s in out)
    if len(out) < 4:
        raise ValueError('"shots" is missing or too short')
    if lo and (n < lo * (.86 if strict else .6) or n > hi * 1.3):
        bad.insert(0, f'the lines have {n} words together, they must have {lo} to {hi}: ' + ('add shots' if n < lo else 'take the weakest shots out'))
    if bad and (strict or len(bad) > len(out) // 3):
        raise ValueError('; '.join(bad[:8]))
    return [s for s in out if s['scene']['who']]


def read_cast(raw, given, most):
    cast = [character(c) for c in raw if isinstance(c, dict)] if isinstance(raw, list) else []; have = {c['id'] for c in given or []}; cast = [*(given or []), *(c for c in cast if c['id'] not in have)]
    if not cast:
        raise ValueError('"cast" is missing')
    return cast[:max(most, len(given or []))]


def _patient(f):
    """the third reply is repaired by hand instead of thrown away."""
    n = [0]

    def g(raw):
        n[0] += 1; return f(raw, n[0] < 3)
    return g


def write(req, rows, mem):
    """request -> storyboard without the cards of the channel."""
    from . import story
    lang = req['language']; nat = story.native(lang) if lang != 'hi' and lang != 'gu' else None; before = earlier(req); t = req.get('toon') or {}; given = t.get('cast') or (before or {}).get('cast'); lo, hi = story.target(req, 'cartoon'); sp = '"speech": "...", ' if nat else ''
    if req.get('wide'):
        meta, cast, shots = _long(req, given, lang, nat, lo, hi, sp); shots = edit(shots, cast, meta, req, lang, nat, lo, hi, sp)
    else:
        n = round((lo + hi) / 2 / 8.6); box = {}
        ask = f'''{head(req, 'cartoon', given, lang)}

LENGTH: {lo} to {hi} spoken words in all lines together, that is about {n} shots. Count them.
{cast_rule(req, given)}

{shot_rule(req, nat)}

{tools()}
{story.shown(lang)}
Return ONLY JSON:
{{{SPINE},
 {meta_rule(lang)},
 "cast": [{BODY}],
 "shots": [{SHOT % sp}]}}
Write "spine" first and check it: is it a story somebody would tell at dinner? Every shot also has "beat": one of {", ".join(BEATS)}, in this order, each used at least once ("trouble" several times).'''

        def check(d, strict):
            box['cast'] = read_cast(d.get('cast'), given, MOST[False]); box['shots'] = read_shots(d.get('shots'), box['cast'], lang, nat, lo, hi, strict)
            if strict and (gone := [b for b in BEATS if b not in [str(r.get('beat') or '').strip().lower() for r in d['shots'] if isinstance(r, dict)]]):
                raise ValueError(f'the story is not complete, no shot has the beat {", ".join(gone)}')
            return d
        log('writing the cartoon', 'plan', pct=7); meta = llm.complete_json(ask, _patient(check), fast='writer', stage='plan', repairs=2); cast, shots = box['cast'], box['shots']
    shots = edit(shots, cast, meta, req, lang, nat, lo, hi, sp)
    return build(meta, cast, shots, req, rows, (before or {}).get('art'))


def edit(shots, cast, meta, req, lang, nat, lo, hi, sp):
    """the second pair of eyes for a cartoon: is it one complete story that somebody wants to see to the end? Only what is weak is written again. The draft stays when the editor fails."""
    from . import story
    n = sum(len(script.words(s['line'])) for s in shots); names = {c['id']: c['name'] for c in cast}; most = max(4, len(shots) // 2); box = {}
    ask = f'''You are the toughest story editor for cartoon {"films" if req.get("wide") else "Shorts"}. Language of the lines: {LANGS[lang][0]}. IDEA: {req['idea']}
CHARACTERS: {json.dumps([{k: c[k] for k in ('id', 'name', 'nature') if c.get(k)} for c in cast], ensure_ascii=False)}
WHAT THE WRITER PLANNED: {json.dumps(meta.get('spine') or {}, ensure_ascii=False)[:1800]}
THE LINES ({n} words, wanted {lo} to {hi}):
{chr(10).join(f"{i + 1}. [{names.get(s['scene'].get('speaker'), 'storyteller')}] {s['line']}" for i, s in enumerate(shots))}

Hear it once, like a stranger with a thumb on the screen, only the lines, nothing of the plan. {story.COMPLETE}
Repair what fails:
1. The opening: {story.HOOK}
Write five openings into "openings" first (each: sentence 1 and 2, who says them), then give shots 1 and 2 again with the strongest. The storyteller or the hero speaking to the viewer may open, even when the story itself is all dialogue. The old opening stays only when it beats all five.
2. A missing link: somebody says something the viewer cannot understand yet, a reason is missing, a jump in time without a word, an answer that does not fit the line before. Two speakers must sound like people who really answer each other.
3. A dull middle: lines that repeat, only comment, or could be left out. Replace them by something that HAPPENS and makes it worse.
4. The end: is the turn understood by everybody? Do we see what the hero does after it? Does the last line close the first one, and is it short, with something the viewer feels instead of an explanation? If not, write the missing shots.
5. Bookish, translated or unnatural sentences.
{story.manners(req)}
Keep what is good. Change at most {most} lines and add at most {max(2, len(shots) // 6)}; {"make it longer, it is too short" if n < lo else "do not make it longer" if n > hi else "keep the length"}. A changed or new line needs its whole shot, with a "picture" that shows exactly this line.
{shot_rule(req, nat)}
{tools()}
Return ONLY JSON: {{"openings": ["...", "...", "...", "...", "..."], "fixes": [{{"n": 3, "shot": {SHOT % sp}}}], "add": [{{"after": 12, "shot": {SHOT % sp}}}]}}; "fixes" and "add" are empty when nothing is wrong.{" In a film of chapters only change lines, add none." if req.get("wide") else ""}'''

    def check(d, strict):
        new = {}; F_, A = ([x for x in d.get(k) or [] if isinstance(x, dict) and isinstance(x.get('shot'), dict)] for k in ('fixes', 'add')); A = [] if req.get('wide') else A; raw = [x['shot'] for x in (*F_, *A)]; L = []
        for x in raw:                                                             # one by one: read_shots wants a whole film
            sc, b = scene(x, cast); line = schema.clean(re.sub(r'[*#\[\]]', '', str(x.get('line') or '')), 300); say = schema.clean(x.get('speech'), 500); ok = bool(line and sc['who'] and len(script.words(line)) <= 20 and (not nat or len(re.findall(nat[2], line)) >= 3 or re.search(nat[2], say)))
            if not ok and strict:
                raise ValueError(f'"{line[:40]}": the shot needs "line" (at most 13 words), "who" and "speech"')
            L.append({'line': line if re.search(r'[.!?।…"”]$', line) else line + '.', 'scene': sc, **({'speech': say} if nat and re.search(nat[2], say) and len(re.findall(nat[2], line)) < 3 else {})} if ok else None)
        for x, s in zip(F_, L):
            if s and str(x.get('n')).isdigit() and 1 <= int(x['n']) <= len(shots):
                new[int(x['n']) - 1] = s
        out = []
        for i, s in enumerate(shots):
            out.append(new.get(i, s)); out += [s2 for x, s2 in zip(A, L[len(F_):]) if s2 and str(x.get('after')) == str(i + 1)]
        k = sum(len(script.words(s['line'])) for s in out)
        if not min(n, lo) * .9 <= k <= max(n, hi) * 1.12:
            raise ValueError(f'with your changes the lines have {k} words, they must have {lo} to {hi}')
        box['s'] = out; box['n'] = len(new) + len(out) - len(shots); return d
    try:
        llm.complete_json(ask, _patient(check), fast=True, stage='plan', repairs=1); log(f'story checked: {box["n"]} shots made better', 'plan', pct=9); return box['s']
    except Exception as e:
        log(f'story review skipped ({str(e)[:90]})', 'plan', 'warn'); return shots


def _long(req, given, lang, nat, lo, hi, sp):
    """a film of several minutes: one plan with the cast, then its chapters side by side."""
    from . import story
    n = max(3, min(9, round(hi / 190))); each = (round(lo / n), round(hi / n)); box = {}
    ask = f'''{head(req, 'cartoon', given, lang)}

This is a cartoon FILM of {round(req['length'] / 60)} minutes in {n} chapters. Now write only its plan.
{cast_rule(req, given)}
Every chapter: a goal, a new trouble and a turn that makes people stay for the next one; every chapter happens in two or three different places and no place carries more than a quarter of the film; the best gag is not at the beginning. The twist comes in chapter {max(2, n - 1)}.
{story.shown(lang)}
Return ONLY JSON:
{{{SPINE}, {meta_rule(lang)}, "cast": [{BODY}], "chapters": [{{"title": "2 to 4 words", "happens": "60 to 90 words: what happens, step by step, with the important lines and the places", "ends": "the exact situation at its end"}}]}}'''

    def plan(d, strict):
        box['cast'] = read_cast(d.get('cast'), given, MOST[True]); C = [c for c in d.get('chapters') or [] if isinstance(c, dict) and c.get('happens')]
        if len(C) < n:
            raise ValueError(f'exactly {n} chapters with "title", "happens" and "ends" are needed')
        d['chapters'] = C[:n]; return d
    log('planning the cartoon film', 'plan', pct=5); meta = llm.complete_json(ask, _patient(plan), fast='writer', stage='plan', repairs=2); cast = box['cast']; C = meta['chapters']
    whole = '\n'.join(f'{i + 1}. {schema.clean(c.get("title"), 60)}: {schema.clean(c["happens"], 900)} END: {schema.clean(c.get("ends"), 200)}' for i, c in enumerate(C))

    def one(i):
        q = f'''{head(req, 'cartoon', cast, lang)}

THE PLAN OF THE WHOLE FILM
{whole}
Write now ONLY chapter {i + 1} of {n}, {each[0]} to {each[1]} spoken words, about {round(sum(each) / 2 / 8.6)} shots. {"It opens the film." if not i else "It goes on exactly where the chapter before ended, without repeating anything."} {"It ends the film: the payoff and the last strong line." if i == n - 1 else "Its last line makes people stay."}
{cast_rule(req, cast)}

{shot_rule(req, nat)}

{tools()}
Return ONLY JSON: {{"shots": [{SHOT % sp}]}}'''
        got = {}

        def check(d, strict):
            got['s'] = read_shots(d.get('shots'), cast, lang, nat, *each, strict); return d
        llm.complete_json(q, _patient(check), fast='writer', stage='plan', repairs=2); log(f'chapter {i + 1} of {n} is written', 'plan'); return got['s']
    with ThreadPoolExecutor(3) as ex:
        parts = list(ex.map(one, range(n)))
    at, ch = 0, []
    for c, p in zip(C, parts):
        ch.append({'title': schema.clean(c.get('title'), 60), 'shot': at}); at += len(p)
    meta['chapters'] = ch; return meta, cast, [s for p in parts for s in p]


def stage(texts, meta, req, notes, rows):
    """the user's own words, line by line unchanged, as a cartoon."""
    from . import story
    lang = req['language']; nat = story.native(lang) if lang != 'hi' and lang != 'gu' else None; before = earlier(req); given = (req.get('toon') or {}).get('cast') or (before or {}).get('cast'); box = {'cast': given}; out = []; size = 26; sp = '"speech": "...", ' if nat else ''
    for a in range(0, len(texts), size):
        part = texts[a:a + size]; ask = f'''You direct a cartoon. The words are finished and belong to the creator: never change them. Choose the characters and for every numbered line its picture.
THE WHOLE TEXT: {' '.join(texts)[:6000]}
{cast_rule(req, box['cast'])}

FOR EVERY LINE
- "who": 1 to 3 characters from left to right, "act" and "mood" that show this line without sound; "then" and "feel" for the second half when something turns; "prop" when needed.
- "speaker": the id of the character whose own words this line is; "" when the storyteller speaks.
{f'- "speech": the same sentence, word for word, in {nat[1]} letters.' if nat else ''}
- "picture": 25 to 45 ENGLISH words for the illustrator: the exact place with two or three real things in it, what every character does and what his face shows, the light. Write a character as [id]. Every picture is a different one. Nothing written in it.
- "camera" near for feelings, wide for a new place; "fx" and "boom" (one drawn comic word) only where it hits.
{tools()}
LINES
{chr(10).join(f"{i + 1}. {x}" + (f"   (the creator wants: {(notes or {})[a + i]})" if (notes or {}).get(a + i) else "") for i, x in enumerate(part))}
Return ONLY JSON: {{"cast": [{BODY}], "shots": [{SHOT.replace('"line": "..."', '"n": 1') % sp}]}}'''

        def check(d, strict):
            cast = read_cast(d.get('cast') or box['cast'], box['cast'], 6); by = {r.get('n'): r for r in d.get('shots') or [] if isinstance(r, dict)}; miss = [i + 1 for i in range(len(part)) if i + 1 not in by]
            if miss and (strict or len(miss) > len(part) // 3):
                raise ValueError(f'these lines have no picture: {miss[:12]}')
            L = []
            for i, x in enumerate(part):
                r = by.get(i + 1) or {'who': [cast[0]['id']]}; sc, b = scene(r, cast); s = {'line': x, 'scene': sc}
                if not sc['who']:
                    if strict:
                        raise ValueError(f'line {i + 1}: ' + ('; '.join(b) or '"who" is empty'))
                    sc['who'] = [{'id': cast[0]['id'], 'act': 'talk', 'mood': 'neutral'}]
                if nat and len(re.findall(nat[2], x)) < 3:
                    say = schema.clean(r.get('speech'), 500)
                    if re.search(nat[2], say):
                        s['speech'] = say
                    elif strict:
                        raise ValueError(f'line {i + 1}: "speech" is missing')
                L.append(s)
            box.update(cast=cast, shots=L); return d
        log('staging your script as a cartoon', 'plan', pct=8); llm.complete_json(ask, _patient(check), fast='writer', stage='plan', repairs=2); out += box['shots']
    return build(meta, box['cast'], out, req, rows, (before or {}).get('art'), own=True)


def art_for(rows, title):
    """the art used longest ago."""
    used = [r.get('toon') for r in rows if r.get('toon')]; from . import paint; order = list(PAINTED if paint.ready() else DRAWN); return min(order, key=lambda a: (-(used.index(a) if a in used else 99), sha(title, a)))


def build(meta, cast, shots, req, rows, art=None, own=False):
    from . import formats, story
    chapters = meta.pop('chapters', None) if isinstance(meta, dict) else None; meta = {k: meta.get(k) for k in (*story.KEEP, 'subject')}
    sb = schema.normalize({**meta, 'shape': 'cartoon', 'shots': [{'line': 'x', **s} for s in film(shots)], 'format': 'cartoon', 'engine': 'scenes', 'wide': bool(req.get('wide'))}, formats.FORMATS['cartoon']['style'], req['language'], '2-3-word')
    if own:
        sb['own'] = True
    used = {w['id'] for s in shots for w in s['scene']['who']}; sb['toon'] = {**({'told': 'narrator'} if (req.get('toon') or {}).get('told') == 'narrator' else {}), 'art': (req.get('toon') or {}).get('art') or art or art_for(rows, sb['title']), 'cast': [c for c in cast if c['id'] in used]}
    if chapters:
        sb['chapters'] = chapters
    for k in ('hashtags', 'ask'):
        if meta.get(k) and not sb.get(k):
            sb[k] = meta[k]
    story.spoken_numbers(sb); sb['thumb'] = story.cover_words(meta.get('thumb'), [s['line'] for s in sb['shots']]); sb['subject'] = ''; sb['sources'] = []; return sb


def heal(sb):
    """a shot of a cartoon without anybody in it (a line typed in by hand, a character that was taken out) borrows the picture of its neighbour."""
    shots = [s for s in sb['shots'] if is_toon(s)]; ids = {c['id'] for c in (sb.get('toon') or {}).get('cast', [])}
    for i, s in enumerate(shots):
        sc = s['scene']; sc['who'] = [w for w in sc.get('who') or [] if w.get('id') in ids]
        if not sc['who']:
            near = next((x['scene'] for d in range(1, len(shots)) for x in (shots[i - d] if i >= d else None, shots[i + d] if i + d < len(shots) else None) if x and x['scene'].get('who')), None)
            s['scene'] = {**near, 'camera': 'medium' if near['camera'] != 'medium' else 'full', 'who': [{**w, 'act': 'talk'} for w in near['who']]} if near else {**scene({})[0], 'who': [{'id': next(iter(ids), 'x'), 'act': 'talk', 'mood': 'neutral'}]}
            for k in ('fx', 'boom', 'speaker', 'enter'):
                s['scene'].pop(k, None)
    return sb


def complete(sb, todo):
    """lines that were typed in or changed by hand: the text for the voice and, for new ones, their own picture. The words are never touched."""
    from . import story
    nat = story.native(sb['language']) if sb['language'] not in ('hi', 'gu') else None; cast = sb['toon']['cast']; rows = [(i, s) for i, s in enumerate(sb['shots']) if s in todo]; got = {}
    ask = f'''A cartoon is finished; its creator typed some lines anew. Give each its picture. Never change the words.
THE STORY: {' '.join(s['line'] for s in sb['shots'])[:5000]}
CHARACTERS: {json.dumps([{k: c[k] for k in ('id', 'name', 'kind', 'nature') if c.get(k)} for c in cast], ensure_ascii=False)}
{tools()}
LINES
{chr(10).join(f'{i + 1}. {s["line"]} (before it: {sb["shots"][i - 1]["scene"].get("place", "")})' for i, s in rows)}
Return ONLY JSON: {{"shots": [{SHOT.replace('"line": "..."', '"n": 1') % ('"speech": "the same sentence, word for word, in ' + nat[1] + ' letters", ' if nat else '')}]}}'''

    def check(d):
        for r in d.get('shots') or []:
            if isinstance(r, dict) and r.get('n') in [i + 1 for i, _ in rows]:
                got[r['n'] - 1] = r
        if len(got) < len(rows):
            raise ValueError('every numbered line needs an entry')
        return d
    try:
        llm.complete_json(ask, check, fast=True, stage='plan', repairs=1)
    except llm.LLMError as e:
        log(f'the AI did not answer ({str(e)[:100]}); the new lines borrow the picture beside them', 'plan', 'warn')
    for i, s in rows:
        r = got.get(i) or {}; sc, _ = scene(r, cast); say = schema.clean(r.get('speech'), 500)
        if nat and not s.get('speech') and re.search(nat[2], say):
            s['speech'] = say
        if sc['who'] and (s['fresh'] == 'new' or not s['scene'].get('who')) and s['scene'].get('type') not in ('intro', 'outro'):
            s['scene'] = sc
        s.pop('fresh', None)
    return heal(sb)


def voices(sb):
    """shot by shot who speaks: a character, or None for the storyteller."""
    by = {c['id']: c for c in (sb.get('toon') or {}).get('cast', [])}; return [by.get((s.get('scene') or {}).get('speaker')) if is_toon(s) else None for s in sb['shots']]
