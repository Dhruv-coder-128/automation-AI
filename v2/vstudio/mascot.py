"""The channel's own character. He jumps into a film for a few seconds, is shocked, thinks, laughs, asks, and is gone again; whoever saw him twice knows whose video this is.
The user makes him (My styles, Mascot): who he is, where he stands, how often he comes, whether he says something. data/mascot.json. Every storyboard keeps its own copy,
so a film that exists never changes when the mascot does. Drawn by engine/runtime.js (guest) with the pencil of the cartoons (toon.js)."""
import random, re
from . import ends, options, paths, script, toon
from .util import read_json, write_json

FILE = paths.DATA / 'mascot.json'
OFTEN = {'little': (1, 50), 'normal': (2, 32), 'much': (4, 18)}      # (times in a Short of a minute, seconds between two in a long film)
SIZES = {'small': .8, 'normal': 1.0, 'big': 1.22}
SIDES = ('auto', 'left', 'right')
READY = [        # to begin with; every one can be changed like an own character
    {'id': 'kathu', 'name': 'Kathu', 'kind': 'human', 'age': 'kid', 'gender': 'male', 'hair': 'spiky', 'outfit': 'hoodie', 'color': '#e0862a', 'nature': 'asks why until nobody has an answer left'},
    {'id': 'chulbul', 'name': 'Chulbul', 'kind': 'human', 'age': 'kid', 'gender': 'female', 'hair': 'ponytail', 'outfit': 'tshirt', 'color': '#2f8f7a', 'nature': 'finds the hole in every story'},
    {'id': 'gyani', 'name': 'Gyani Dada', 'kind': 'human', 'age': 'old', 'gender': 'male', 'beard': 'long', 'glasses': True, 'outfit': 'kurta', 'color': '#e8dcc0', 'nature': 'pretends to have known it all along'},
    {'id': 'sheru', 'name': 'Sheru', 'kind': 'tiger', 'outfit': 'shirt', 'color': '#2f7d6b', 'nature': 'brave in every story and afraid of the ending'},
    {'id': 'mirchi', 'name': 'Mirchi', 'kind': 'chilli', 'nature': 'small, sharp, gets excited about everything'},
    {'id': 'robo', 'name': 'Robo', 'kind': 'robot', 'color': '#4f8f86', 'nature': 'does not understand people and wants to'},
]
MOODS = {        # mood -> (what he does, what he may say)
    'shock': (('jump', 'back', 'shiver'), {'en': ('What?!', 'No way!', 'Really?!'), 'hinglish': ('Kya?!', 'Sach mein?!', 'Arre baap re!'), 'hi': ('क्या?!', 'सच में?!', 'अरे बाप रे!'), 'gu': ('શું?!', 'સાચે?!', 'અરે બાપ રે!')}),
    'think': (('think', 'hips'), {'en': ('Hmm ...', 'But how?', 'Why?'), 'hinglish': ('Hmm ...', 'Par kaise?', 'Aisa kyun?'), 'hi': ('हम्म ...', 'पर कैसे?', 'ऐसा क्यों?'), 'gu': ('હમ્મ ...', 'પણ કેવી રીતે?', 'આવું કેમ?')}),
    'scared': (('shiver', 'back'), {'en': ('Oh no!', 'What now?'), 'hinglish': ('Ab kya hoga?', 'Mujhe darr lag raha hai'), 'hi': ('अब क्या होगा?', 'मुझे डर लग रहा है'), 'gu': ('હવે શું થશે?', 'મને ડર લાગે છે')}),
    'sad': (('facepalm', 'stand'), {'en': ('Oh ...',), 'hinglish': ('Oh ...',), 'hi': ('ओह ...',), 'gu': ('ઓહ ...',)}),
    'proud': (('cheer', 'up'), {'en': ('Wow!', 'Brilliant!'), 'hinglish': ('Kamaal hai!', 'Waah!'), 'hi': ('कमाल है!', 'वाह!'), 'gu': ('કમાલ છે!', 'વાહ!')}),
}
FEEL = [('sad', r'\b(died|dead|death|killed|maut|mar gay\w*|maare gaye|jaan chali|kho diya|shaheed|akel[ae])\b|मौत|मर ग|मारे ग|शहीद|મોત|મૃત્યુ|મરી ગ'), ('scared', r'\b(danger|fire|attack|explo\w+|khatr\w+|hamla|aag|dhamak\w+|darr?|toof\w+|bomb|missile)\b|ख़?तर|हमला|आग|धमाक|डर|ખતર|હુમલ|આગ|ધડાક|ડર'),
        ('think', r'\?|\b(why|how|secret|mystery|kyun|kaise|raaz|rahasya)\b|क्यों|कैसे|राज़|रहस्य|કેમ|કેવી|રહસ્ય'), ('proud', r'\b(won|saved|first time|record|jeet\w*|bacha li\w+|pehli baar|kamaal)\b|जीत|बचा लि|पहली बार|જીત|બચાવી|પહેલી વાર'), ('shock', r'!|\d')]
BUSY = ('document', 'list', 'chart', 'bars', 'duel', 'versus', 'chat', 'news', 'quote', 'diagram', 'ratio', 'cause', 'split', 'board', 'custom', 'toon', 'words', 'body_graph', 'body_clock', 'organ_compare', 'map_route', 'map_gap', 'map_size')      # full of writing: he would stand in front of it
ENTER = ('side', 'hop', 'drop', 'lean', 'spin', 'grow')


def settings():
    d = read_json(FILE, {}); c = d.get('character') if isinstance(d.get('character'), dict) and d['character'].get('name') else READY[0]
    return {'on': d.get('on') is True, 'character': c, 'often': d.get('often') if d.get('often') in OFTEN else 'normal', 'size': d.get('size') if d.get('size') in SIZES else 'normal', 'side': d.get('side') if d.get('side') in SIDES else 'auto',
            'talks': d.get('talks') is not False, 'edge': d.get('edge') is not False, 'end': d.get('end') is not False, 'words': [str(w)[:24] for w in d.get('words') or []][:12], 'voice': str(d.get('voice') or '')}


def save(d):
    """what the page sends: only the fields that are in it change."""
    from . import schema, talk
    s = settings(); out = {**s, **{k: d[k] for k in ('on', 'talks', 'edge', 'end') if isinstance(d.get(k), bool)}, **{k: d[k] for k, L in (('often', OFTEN), ('size', SIZES), ('side', SIDES)) if d.get(k) in L}}
    if isinstance(d.get('character'), dict):
        out['character'] = toon.character(d['character'])
        if not out['character']['name']:
            raise ValueError('give the mascot a name')
    if isinstance(d.get('words'), list):
        out['words'] = [w for w in (schema.clean(x, 24) for x in d['words']) if w][:12]
    if 'voice' in d:
        out['voice'] = d['voice'] if d['voice'] in talk.FRIENDS else ''
    write_json(FILE, out); return card()


def card():
    from . import show, talk
    return {**settings(), 'show': show.card(), 'ready': READY, 'friends': talk.FRIENDS}


def wanted(x):
    """does this film get him: the switch of the channel, and the choice for this one video."""
    return settings()['on'] and options.of(x)['mascot'] and (x or {}).get('format') != 'cartoon'


def mood(line):
    t = str(line).lower(); return next((m for m, r in FEEL if re.search(r, t)), 'think')


def attach(sb, req=None, rng=None):
    """chooses his moments in a new storyboard: when the friend speaks it is always him, otherwise spread over the story, never in the first sentence."""
    if not wanted({**(req or {}), 'format': sb.get('format'), 'opts': sb.get('opts') or (req or {}).get('opts')}) or sb.get('engine') != 'scenes':
        return sb
    m = settings(); rng = rng or random.Random(); S = sb['shots']; secs = [max(1.3, len(script.words(s['line'])) / 2.5) for s in S]; total = sum(secs); at = [sum(secs[:i]) for i in range(len(S))]; wide = bool(sb.get('wide')); n, gap = OFTEN[m['often']]
    free = [i for i, s in enumerate(S) if i > 1 and not ends.is_card(s) and (s.get('scene') or {}).get('type') not in BUSY and 1.4 <= secs[i] <= 6.5]; talks = [i for i, s in enumerate(S) if s.get('by') == 'friend']; goals = []
    if not talks:
        count = max(1, round(total / gap)) if wide else max(1, round(n * max(.6, min(2.2, total / 60)))); goals = [total * (k + .55) / count for k in range(count)]
    took = list(talks)
    for g in goals:
        L = [i for i in free if all(abs(at[i] - at[j]) >= (12 if wide else 7) for j in took)]
        if L:
            took.append(min(L, key=lambda i: abs(at[i] - g) + (0 if mood(S[i]['line']) != 'think' or '?' in S[i]['line'] else 3)))
    lang = sb.get('language') if sb.get('language') in MOODS['shock'][1] else 'en'; side = rng.choice((-1, 1)); way = rng.sample(ENTER, len(ENTER)); said, acts = [], []
    for k, i in enumerate(sorted(took)):
        f = mood(S[i]['line']); A, W = MOODS[f]; pool = [a for a in A if a not in acts[-2:]] or list(A); act = rng.choice(pool); acts.append(act); S[i]['guest'] = {'mood': f, 'act': act, 'side': {'left': -1, 'right': 1}.get(m['side'], side), 'in': way[k % len(way)]}; side = -side
        if S[i].get('by') == 'friend':
            S[i]['guest'].update(speaks=True, act='talk' if k % 2 else 'explain')
        elif m['talks'] and secs[i] >= 1.8:
            L = [w for w in (m['words'] or W[lang]) if w not in said] or list(m['words'] or W[lang]); w = rng.choice(L); said.append(w); S[i]['guest']['say'] = w
    if m['end'] and S and (S[-1].get('scene') or {}).get('type') == 'outro':
        S[-1]['guest'] = {'mood': 'happy', 'act': 'point', 'side': side, 'in': 'hop', 'end': True}
    elif m['end'] and sb.get('loop') and len(S) > 3 and not S[-1].get('guest') and (S[-1].get('scene') or {}).get('type') not in BUSY:      # he points while the button is pressed
        S[-1]['guest'] = {'mood': 'happy', 'act': 'point', 'side': side, 'in': 'hop'}
    sb['mascot'] = {'c': m['character'], 'size': SIZES[m['size']], 'edge': m['edge']}; return sb


def drawn(sb, s):
    """what the pencil needs for one shot, {} without him."""
    g = s.get('guest') if sb.get('mascot') else None; return {'guest': {**g, **sb['mascot']}} if isinstance(g, dict) else {}
