"""Presets: kinds of video the user makes without a programmer. A preset stands on one of the built-in kinds and adds how it is told, its topics, its look, its voice and,
for cartoons, its characters. The words of a preset go into every request to the writer (brief), so a new preset really is another kind of story, not only a name.
Built-in ones are below; the user's own live in data/presets.json and survive every update. One sentence is enough to have the AI fill in a new one."""
import json, random, re, time
from . import formats, llm, paths, schema
from .util import read_json, sha, write_json

FILE, USED = paths.DATA / 'presets.json', paths.DATA / 'preset_ideas.json'


def _b(id_, name, emoji, base, blurb, how, ideas, **more):
    return {'id': id_, 'name': name, 'emoji': emoji, 'base': base, 'blurb': blurb, 'how': how, 'ideas': ideas, 'built': True, **more}


BUILT = [
    _b('jungle', 'Jungle Kahani', '🦁', 'cartoon', 'Animals with very human problems', 'All characters are animals of one Indian jungle with human habits: a lazy king, a clever small one, a greedy trickster. A fable with a modern joke in it; the smallest animal has the best idea.',
       ['The lion opens a complaint office', 'The fox sells tickets for the river', 'The rabbit who sold water to the elephant', 'The monkey becomes doctor for one day', 'The crow finds a phone and rules the jungle', 'The mouse lends the lion money', 'The jungle holds an election', 'The donkey who sang in front of the tiger'], toon={'tone': 'moral', 'art': 'soft', 'told': 'talk'}),
    _b('darbar', 'Raja aur Chatur Mantri', '👑', 'cartoon', 'An unfair order, a brilliant answer', 'A king, a jealous courtier and a clever minister, all invented. The king asks something impossible, the jealous one is sure the minister will fail, the answer makes everybody laugh and is logically perfect. The viewer gets the riddle early enough to think along.',
       ['Bring me something that is not in this world', 'Who is the biggest fool in the kingdom', 'Count the crows of the city', 'The king wants a palace in the air', 'The thief whose stick grows at night', 'Half reward, half punishment at the gate', 'Bring milk from a bull by tomorrow', 'The guest nobody can recognise the language of'], toon={'tone': 'wit', 'art': 'bold', 'told': 'talk'}),
    _b('gharelu', 'Ghar Ghar ki Comedy', '😂', 'cartoon', 'What happens in every Indian home', 'Everyday Indian family comedy: mother, father, grandmother, children, relatives, neighbours. Things everybody knows (the TV remote, tuition, guests, the phone bill, wedding food) taken one step too far. Every line sounds like a real home.',
       ['Mother finds the phone during exams', 'Guests come one minute before the match', 'Father repairs the fan himself', 'Grandmother joins the family group chat', 'The last samosa', 'Relatives ask for the exam marks', 'The day the wifi died', 'The steel box that never holds sweets'], toon={'tone': 'funny', 'art': 'bold', 'told': 'talk'}),
    _b('bhoot', 'Funny Bhoot', '👻', 'cartoon', 'Spooky at first, then you laugh', 'A ghost story at night that begins truly eerie; the ghost turns out to have a small, silly, human problem. One real shiver before the laugh.',
       ['The ghost who was afraid of the dark', 'A ghost lives in the lift', 'The haunted well wants a friend', 'The ghost fails the ghost exam', 'Somebody eats the food at night', 'The driver picks up a strange passenger', 'The empty house sends a rent bill', 'The ghost and the mosquito'], toon={'tone': 'spooky', 'art': 'comic', 'told': 'talk'}),
    _b('dil', 'Dil Chhu Lene Wali', '🥹', 'cartoon', 'Small stories that bring a tear', 'A quiet story about parents, grandparents, friends or strangers. Few words, one object that comes back at the end and means something else. Never a tragedy for its own sake; it ends with warmth.',
       ['The father who always said he is not hungry', 'The old man who posts a letter every day', 'The second ticket', 'The tailor and the school uniform', 'The boy who paid with a drawing', 'The umbrella at the bus stop', 'Grandfather learns to send a message', 'The broken toy in the repair shop'], toon={'tone': 'heart', 'art': 'soft', 'told': 'narrator'}),
    _b('cheezein', 'Bolti Cheezein', '🍅', 'cartoon', 'Vegetables, phones and organs that talk', 'The characters are things: vegetables in a kitchen, a phone, a brain and a tooth, money in a pocket. They argue about who is most important and by the way something true and useful about them comes out.',
       ['Onion and tomato fight over their price', 'The brain argues with the phone at 2 am', 'The tooth complains about sweets', 'Potato wants to be famous', 'Money in the pocket makes plans', 'The chilli who wanted to be sweet', 'An egg asks what comes first', 'The mango waits all year for summer'], toon={'tone': 'funny', 'art': 'bold', 'told': 'talk'}),
    _b('raaz', 'Cartoon Suspense', '🕵️', 'cartoon', 'A small mystery, one clue per shot', 'A little detective story in a village, school or train. Three suspects, fair clues that can be seen in the picture, the wrong one is suspected, the last clue changes everything.',
       ['Who stole the temple bell', 'The missing exam paper', 'Someone rings at midnight every night', 'The gold that turned into stones', 'The passenger without a ticket', 'The painting that changes at night', 'Who ate the wedding cake', 'The key that fits every door'], toon={'tone': 'suspense', 'art': 'comic', 'told': 'talk'}),
    _b('ek_minute', 'One minute, one mystery', '🌀', 'case', 'Unsolved, told in the dark', 'One real unsolved mystery, told almost like a whisper. Only what is documented; every theory gets one sentence and one reason against it. The end leaves the strongest open question.',
       ['The Dyatlov Pass campers cut their tent from inside', 'The ship that was found without a crew', 'The signal from space that came only once', 'The village that disappeared overnight in Rajasthan', 'The book nobody can read', 'The man in the iron mask'], opts={'visuals': 'real', 'music': 'mystery'}),
    _b('bharat', 'Bharat ka Garv', '🪔', 'life', 'Indians the world should know', 'One real Indian who did something the world did not think possible. Proud but never loud, never against anybody; precise facts, one human weakness, the moment of doubt.',
       ['The man who built a road through a mountain', 'The engineer behind the first Indian satellite', 'The doctor who treated patients for two rupees', 'The mathematician who wrote in dreams', 'The woman who planted eight thousand trees', 'The athlete who ran barefoot'], opts={'visuals': 'real'}),
    _b('roz_kyun', 'Roz ka Kyun', '💡', 'how', 'The why behind ordinary things', 'One ordinary thing everybody saw today and nobody can explain. It begins with the wrong answer everybody believes, then the true reason in three small steps, then where else the same trick works.',
       ['Why does the pressure cooker whistle', 'Why are manhole covers round', 'Why does the fan look as if it turns backwards', 'Why do we yawn when others yawn', 'Why is the sky red in the evening', 'Why do onions make us cry'], opts={'pace': 'fast'}),
]


def all_():
    """the user's own first."""
    return [*read_json(FILE, []), *BUILT]


def get(pid):
    return next((p for p in all_() if p['id'] == pid), None) if pid else None


def clean(d):
    from . import options, toon, voice
    from .director import LANGS
    d = d if isinstance(d, dict) else {}; name = schema.clean(d.get('name'), 40); how = schema.clean(d.get('how'), 1500)
    if not name:
        raise ValueError('give the preset a name')
    base = d.get('base') if d.get('base') in formats.PRO else 'history'; text = lambda v, n, m: [x for x in (schema.clean(i, m) for i in (v if isinstance(v, list) else str(v or '').splitlines())) if x][:n]; em = str(d.get('emoji') or '').strip()
    out = {'id': d['id'] if re.fullmatch(r'my[0-9a-f]{8}', str(d.get('id') or '')) else 'my' + sha(name, time.time())[:8], 'name': name, 'emoji': em[:4] if em and not re.search(r'[\w<>&"\']', em) else '⭐', 'base': base, 'blurb': schema.clean(d.get('blurb'), 90), 'how': how, 'ideas': text(d.get('ideas'), 40, 200)}
    for k, v in (('opts', options.clean(d.get('opts'))), ('toon', toon.wishes(d.get('toon')) if base == 'cartoon' else {})):
        if v:
            out[k] = v
    if d.get('language') in LANGS:
        out['language'] = d['language']
    if any(d.get('voice') in L for L in voice.VOICES.values()) and d['voice'] != voice.BEST:
        out['voice'] = d['voice']
    if str(d.get('length') or '').isdigit() and 15 <= int(d['length']) <= 600:
        out['length'] = int(d['length'])
    return out


def keep(d):
    p = clean(d); write_json(FILE, [p, *(x for x in read_json(FILE, []) if x['id'] != p['id'])][:80]); return p


def forget(pid):
    write_json(FILE, [x for x in read_json(FILE, []) if x['id'] != pid])


def brief(req):
    """the lines for the writer. req['preset']: the id, or the copy that was taken when the video was started."""
    p = req.get('preset'); p = get(p) if isinstance(p, str) else p
    return f'THE CREATOR\'S OWN KIND OF VIDEO, "{p["name"]}": {p["how"]} This decides tone, characters and structure wherever it says something else than the general rules; truth, decency and length stay as they are.' if p and p.get('how') else ''


def apply(req):
    """a request that names a preset gets everything the preset decides and the user did not decide himself."""
    p = get(req.get('preset')) if isinstance(req.get('preset'), str) else None
    if not p:
        return {k: v for k, v in req.items() if k != 'preset' or isinstance(v, dict)}
    out = {**req, 'format': p['base'], 'preset': {k: p[k] for k in ('id', 'name', 'emoji', 'how') if p.get(k)}, 'opts': {**p.get('opts', {}), **(req.get('opts') or {})}, 'toon': {**p.get('toon', {}), **(req.get('toon') or {})}}
    for k in ('language', 'voice', 'length'):
        if p.get(k) and not req.get(k):
            out[k] = p[k]
    return out


# ---------------------------------------------------------------- its topics
def _used(seen=True):
    from . import trending
    return [*trending._used(), *(read_json(USED, {}).get('seen', []) if seen else [])]


def ideas(pid, more=False):
    """topics on the home page for a preset: its own list and what the AI added, without those that were made or put aside."""
    from . import trending
    p = get(pid)
    if not p:
        return {'ideas': [], 'low': False}
    d = read_json(USED, {}); used = _used(); pool = [x for x in dict.fromkeys([*d.get('new', {}).get(pid, []), *p.get('ideas', [])]) if not any(trending.similar(x, u) for u in used)]
    if more and pool:
        d['seen'] = [*d.get('seen', []), *pool[:8]][-400:]; write_json(USED, d); pool = pool[8:]
    return {'ideas': [{'idea': x, 'format': p['base'], 'preset': pid} for x in pool[:8]], 'low': len(pool) < 6}


def fill(pid, n=20):
    """new topics from the AI, only when the list runs low."""
    from . import trending
    p = get(pid)
    if not p:
        raise ValueError('this preset does not exist any more')
    f = formats.FORMATS[p['base']]; used = _used(); toon = p['base'] == 'cartoon'
    ask = f'''Find {n} topics for a channel's own kind of short video.
NAME: {p['name']}
HOW IT IS TOLD: {p.get('how') or f['beats']}
KIND: {f['label']} ({f['blurb']})
Topics it already has, in the same spirit but never the same: {'; '.join(p.get('ideas', [])[:14]) or 'none yet'}
Never again, not even similar: {'; '.join(x[:60] for x in used[-70:]) or 'nothing yet'}
Each topic is one specific, curious English sentence of 4 to 14 words{", an original story seed with a conflict inside" if toon else ", true and checkable, about a real person, place, thing or event"}. No two alike.
Return ONLY JSON: {{"ideas": ["..."]}}'''

    def ok(d):
        L = [schema.clean(x, 200) for x in d.get('ideas') or []]; L = [x for i, x in enumerate(L) if len(x) > 8 and not any(trending.similar(x, y) for y in [*used, *L[:i]])]
        if len(L) < min(6, n):
            raise ValueError('too few new topics')
        return L
    L = llm.complete_json(ask, ok, fast=True, stage='ideas', repairs=1); d = read_json(USED, {}); new = d.get('new', {}); new[pid] = [*new.get(pid, []), *L][-60:]; write_json(USED, {**d, 'new': new}); return len(L)


def take(pid):
    """one topic for the daily mode; used up by it."""
    L = ideas(pid)['ideas']
    if len(L) < 3:
        try:
            fill(pid); L = ideas(pid)['ideas']
        except llm.LLMError:
            pass
    if not L and (p := get(pid)):                                     # everything was put aside on the page and the AI has no time: better one of those than no video
        used = _used(False); L = [{'idea': x} for x in p.get('ideas', []) if not any(trending.similar(x, u) for u in used)]
    return random.choice(L[:4])['idea'] if L else None


# ---------------------------------------------------------------- made from one sentence
def dream(wish):
    """one sentence of the user -> a complete preset to look at; nothing is saved."""
    from . import looks, toon
    from .schema import MOODS
    wish = schema.clean(wish, 900)
    if len(wish) < 6:
        raise ValueError('say in one sentence what kind of video you want')
    ask = f'''The owner of a video studio describes a new kind of video for the channel. Fill in the form so that a scriptwriter can make a hundred different videos of this kind.
THE WISH (may be in Hindi, Gujarati or mixed): {wish}
KINDS THE STUDIO CAN BUILD ON (choose the one whose pictures fit):
{chr(10).join(f'- {k}: {formats.FORMATS[k]["label"]}, {formats.FORMATS[k]["blurb"]}' + (' (drawn characters that act and speak; for every invented story)' if k == 'cartoon' else '') for k in formats.PRO)}
Return ONLY JSON:
{{"name": "2 to 4 words, in the letters of the wish", "emoji": "one emoji", "base": "one kind from the list", "blurb": "at most 7 English words",
 "how": "60 to 120 English words for the writer: who tells it and how, what every video of this kind has in common, how it begins, what happens in the middle, how it ends, what it never does",
 "ideas": ["16 very different topics, each one specific English sentence of 4 to 14 words"],
 "music": "{'|'.join(MOODS)}", "visuals": "mixed|real|drawn", "pace": "calm|normal|fast",
 "art": "only for cartoon: {'|'.join(toon.ARTS)}", "tone": "only for cartoon: {'|'.join(toon.TONES)}", "told": "only for cartoon: talk (the characters speak) or narrator"}}'''

    def ok(d):
        if d.get('base') not in formats.PRO or len(str(d.get('how') or '')) < 80 or len(d.get('ideas') or []) < 8:
            raise ValueError('"base" from the list, "how" with 60 to 120 words and 16 "ideas" are needed')
        p = clean({**d, 'id': '', 'opts': {k: d.get(k) for k in ('music', 'visuals', 'pace')}, 'toon': {k: d.get(k) for k in ('art', 'tone', 'told')}}); p.pop('id'); return p
    return llm.complete_json(ask, ok, fast='writer', stage='preset', repairs=1)


# ---------------------------------------------------------------- carried to another PC
def export(ids=None):
    from . import themes, toon
    mine = [p for p in read_json(FILE, []) if not ids or p['id'] in ids]; look = {(p.get('opts') or {}).get('look') for p in mine}
    return {'video_studio': 1, 'presets': mine, 'themes': [t for t in themes.all_() if not ids or t['id'] in look], 'characters': toon.mine() if not ids else []}


def bring(text):
    """the contents of an exported file: added to what is there."""
    from . import themes, toon
    try:
        d = json.loads(text) if isinstance(text, str) else text
    except ValueError as e:
        raise ValueError('this is not a file that was exported here') from e
    if not isinstance(d, dict) or not d.get('video_studio'):
        raise ValueError('this is not a file that was exported here')
    n = 0
    for what, f in ((d.get('themes'), themes.keep), (d.get('characters'), toon.keep), (d.get('presets'), keep)):          # themes first: a preset may use one
        for x in (what if isinstance(what, list) else [])[:80]:
            try:
                f(x); n += 1
            except (ValueError, AttributeError, TypeError):
                pass
    return n
