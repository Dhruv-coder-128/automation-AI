"""The quiz: a hook, then question after question with three answers and a countdown of three seconds, the last one left open for the comments.
Accuracy first: more questions are written than needed, and a second reader who does not see the answers has to solve every one of them, with the
Wikipedia article of the question in hand. What the two do not agree on is thrown away. The question scenes are engine/kit/variants_quiz.js; the lines
between them (hook, answer with its reason) get their pictures from the scene library like any other story."""
import json, random, re
from concurrent.futures import ThreadPoolExecutor
from . import ends, llm, paths, schema, script
from .director import LANGS
from .util import log, read_json, write_json

WAIT, SHOW, OPEN, BEFORE = 3.0, .85, 1.3, .12          # the countdown, how long the right answer stays, how long "write it in the comments" stays, breath before the clock starts (clock() in variants_quiz.js)
ASKED = paths.DATA / 'quiz_asked.json'                 # every question that was ever used, so that none comes again
WORDS = {'en': ('Question {i} / {n}', 'Last question', 'or', 'Answer in the comments', 'Write your answer in the comments.', ''),
         'hinglish': ('Sawaal {i} / {n}', 'Aakhri sawaal', 'ya', 'Jawab comment mein likho', 'Jawab comment mein likho.', 'या|जवाब कमेंट में लिखो।'),
         'hi': ('सवाल {i} / {n}', 'आखिरी सवाल', 'या', 'जवाब कमेंट में लिखो', 'जवाब कमेंट में लिखो।', ''), 'gu': ('સવાલ {i} / {n}', 'છેલ્લો સવાલ', 'કે', 'જવાબ કમેન્ટમાં લખો', 'જવાબ કમેન્ટમાં લખો.', '')}


def is_quiz(s):
    """a card with a clock: the question of a quiz, or the decision of a story (decide.py), which keeps the same time."""
    return (s.get('scene') or {}).get('type') in ('quiz', 'decide')


def hold(s):
    """what comes after the last word of a question."""
    return BEFORE + WAIT + (OPEN if s['scene'].get('open') else SHOW)


def holds(sb):
    return sum(hold(s) for s in sb.get('shots') or [] if is_quiz(s))


def sounds(sb, tl):
    """a tick for every second, a bell for the answer."""
    out = []
    for s, t in zip(sb['shots'], tl['shots']):
        if is_quiz(s):
            z = t['start'] + t['dur'] - (OPEN if s['scene'].get('open') else SHOW)
            out += [{'name': 'click', 'at': z - WAIT + i, 'gain': .55} for i in range(3)] + [{'name': 'pop' if s['scene'].get('open') else 'boom' if s['scene']['type'] == 'decide' else 'ding', 'at': z, 'gain': .5}]
    return out


def size(req, pace):
    """(questions, words per answer) for the wanted length."""
    secs = min(req['length'], 171) - ends.seconds(req) - 3.6; last = 14 / pace + BEFORE + WAIT + OPEN; one = 13 / pace + BEFORE + WAIT + SHOW; n = max(1, round((secs - last) / (one + 14 / pace)))
    return n + 1, round(min(26, max(8, ((secs - last) / n - one) * pace)))


def prompt(req, n, each, asked, need):
    from . import story
    lang = LANGS[req['language']][0]; nat = story.native(req['language'])
    say = f', "question_speech": "the question written in {nat[1]} script, the same words", "options_speech": ["the three options in {nat[1]} script"]' if nat else ''
    return f'''You write quiz Shorts people play along with and send to a friend. Write the questions for ONE video in {lang}.
TOPIC: {req['idea']}
{story.extra(req, 'quiz')}Write {n} different questions; the best {need} will be used.

EVERY QUESTION
- About the topic, and one a normal curious Indian viewer believes to know but often gets wrong: a surprise, not school homework. From easy to hard; the last two are hard enough to start an argument in the comments.
- 5 to 11 words, spoken language, one clear question mark at the end. Complete in itself.
- Three options of 1 to 3 words, at most 20 characters each, of the same kind (three countries, three years, three animals). Exactly ONE is right without any discussion; the wrong ones are tempting but plainly wrong. Never "all of these", never two that could both be defended, nothing that depends on how it is measured, on opinion, or that changed lately (records, prices, population ranks, office holders, sport records).
- "answer": 0, 1 or 2. "article": exact title of the English Wikipedia article whose text proves the answer.
- "reveal": what is said after the countdown, about {each} words in one or two flowing sentences: the right answer by name first, then the reason or the fact that makes people say "really?". True, checkable, no "sahi jawab hai" formula twice.
- "level": 1 (easy) to 5 (hard).
Nothing about living private people, religion against religion, party politics, tragedies as fun, medicine as advice.
Never one of these again: {'; '.join(asked[-70:]) or 'nothing yet'}

"hook": the first sentence of the video, 8 to 14 words: a dare the viewer cannot refuse, naming the topic. No invented statistics ("only 1% can"), no greeting.
Title, description, hook, cover words and cover number never give away an answer and never say how many questions there are.
{story.shown(req['language'])}
Return ONLY JSON:
{{"title": "short title", {story.TITLE}, "description": "2 short sentences that make people play along", {story.FOUND}, "music": "playful", {story.THUMB},
 "hook": "...", "subject": "English Wikipedia article title of the topic, or empty",
 "questions": [{{"question": "...?", "options": ["...", "...", "..."]{say}, "answer": 0, "article": "...", "reveal": "...", "level": 1}}]}}'''


def read(raw, lang, need):
    """the usable questions of a reply."""
    from . import story
    nat = story.native(lang); good, bad = [], []
    for q in raw.get('questions') or []:
        if not isinstance(q, dict):
            continue
        text = schema.clean(q.get('question'), 120).rstrip('?.! ') + '?'; O = [schema.clean(o, 40) for o in q.get('options') or []] if isinstance(q.get('options'), list) else []; say = schema.clean(q.get('reveal'), 260); k = q.get('answer')
        why = ('needs three different options' if len(O) != 3 or len({o.lower() for o in O}) != 3 or not all(O) else 'an option is longer than 24 characters' if max(map(len, O)) > 24 else 'answer must be 0, 1 or 2' if k not in (0, 1, 2) else 'question is too long' if len(text.split()) > 15
               else 'reveal is missing or too long' if not 5 <= len(say.split()) <= 38 else 'the options must be in the letters of the question' if story.one_alphabet({'w': ' '.join(O)}, text) else 'the question already contains the answer' if len(O[k]) > 3 and re.search(rf'(?<!\w){re.escape(O[k])}(?!\w)', text, re.I) else '')
        d = {'question': text, 'options': O, 'answer': k, 'reveal': say if re.search(r'[.!?।…]$', say) else say + '.', 'article': schema.clean(q.get('article'), 100), 'level': q.get('level') if isinstance(q.get('level'), int) else 3}
        if not why and nat:
            S = [schema.clean(q.get('question_speech'), 160).rstrip('?.! ') + '?', *[schema.clean(o, 60) for o in (q.get('options_speech') or [])]]
            if len(re.findall(nat[2], text)) >= 6:                              # already in its own letters
                S = [text, *O]
            if len(S) != 4 or len(re.findall(nat[2], S[0])) < 4 or not all(S):
                why = f'question_speech and options_speech must be the same words in {nat[1]} script'
            d['say'] = S
        if why:
            bad.append(f'"{text[:40]}": {why}'); continue
        good.append(d)
    hook = schema.clean(raw.get('hook'), 160)
    if len(good) < need:
        raise ValueError(f'only {len(good)} good questions, at least {need} needed. ' + '; '.join(bad[:6]))
    if not 4 <= len(hook.split()) <= 22:
        raise ValueError('hook must be one sentence of 8 to 14 words')
    raw['hook'] = hook if re.search(r'[.!?।…]$', hook) else hook + '.'; return good


def solve(Q):
    """the second reader: sees question, options and the article, not the answer. -> the questions both agree on."""
    from . import story
    with ThreadPoolExecutor(4) as ex:
        A = list(ex.map(lambda q: story.article(q['article'], 2600) if q['article'] else '', Q))
    ask = 'You check a quiz before it is published. For every question choose the right option yourself. Go by the article text where it settles the matter, otherwise by what is certain. "sure" is true only when exactly one option is right, whoever reads the question, today as well as in five years; when two could be defended, when the question has a false premise, or when the reason below is wrong, "sure" is false.\n\n' + \
          '\n\n'.join(f'{i}. {q["question"]}\n   0: {q["options"][0]}  1: {q["options"][1]}  2: {q["options"][2]}\n   reason that will be told: {q["reveal"]}\n   article: {a or "(not found)"}' for i, (q, a) in enumerate(zip(Q, A))) + \
          '\n\nReturn ONLY JSON: {"answers": [{"n": 0, "option": 0, "sure": true, "reason_true": true}]}'

    def check(d):
        by = {r['n']: r for r in d.get('answers') or [] if isinstance(r, dict) and r.get('n') in range(len(Q))}
        if len(by) < len(Q):
            raise ValueError(f'answer all {len(Q)} questions')
        return by
    by = llm.complete_json(ask, check, fast='writer', stage='plan', repairs=2)
    return [q for i, q in enumerate(Q) if by[i].get('option') == q['answer'] and by[i].get('sure') is True and by[i].get('reason_true') is not False]


def _shot(q, i, n, lang, rng):
    """one question as a shot; the options are mixed, so the right one is not always in the same place."""
    W = WORDS[lang]; order = [0, 1, 2]; rng.shuffle(order); O = [q['options'][k] for k in order]; last = i == n
    line = f'{q["question"]} {O[0]}, {O[1]}, {W[2]} {O[2]}?' + (f' {W[4]}' if last else ''); s = {}
    if q.get('say'):
        P = [q['say'][k + 1] for k in order]; o, c = (W[5].split('|') if W[5] else (W[2], W[4])); say = f'{q["say"][0]} {P[0]}, {P[1]}, {o} {P[2]}?' + (f' {c}' if last else ''); s = {'speech': say} if say != line else {}
    return {'id': '', 'line': line, 'set': 'main', 'visual': line, 'lighting': 'day', 'camera': 'slow push in', 'blocking': '', 'held_props': [], 'custom_props': [], 'actions': [], 'hud': [], 'caption_mode': 'none', 'highlight': [], 'sfx': [], 'transition': 'cut', 'media_query': '', **s,
            'scene': {'type': 'quiz', 'kicker': W[1] if last else W[0].format(i=i, n=n), 'title': q['question'], 'items': [{'label': o} for o in O], 'answer': order.index(q['answer']), **({'open': True, 'say': W[3]} if last else {})}}


def scene(sc, variants):
    """clean_scene for the quiz: only its own params, and a right answer that exists."""
    items = [{'label': schema.clean(i.get('label'), 24)} for i in sc.get('items') or [] if isinstance(i, dict) and i.get('label')][:3]; k = sc.get('answer') if sc.get('answer') in (0, 1, 2) else 0
    return {'type': 'quiz', **{a: schema.clean(sc[a], n) for a, n in (('kicker', 26), ('title', 120), ('say', 40)) if sc.get(a)}, 'items': items, 'answer': k, **({'open': True} if sc.get('open') is True else {}), **({'v': sc['v']} if sc.get('v') in variants else {})}, ([] if len(items) == 3 else ['a quiz needs three options'])


def reread(s):
    """the user changed the sentence of a question: the writing on the screen follows it."""
    q, mark, rest = s['line'].partition('?'); L = [x.strip(' ?.!') for x in re.split(r',\s*(?:or|ya|या|કે)\s+|,|\s(?:or|ya|या|કે)\s', rest.partition('?')[0]) if x.strip(' ?.!')]; sc = s['scene']
    if mark and len(L) == 3:
        old = [i['label'] for i in sc['items']]; right = old[sc['answer']]; sc.update(title=q.strip() + '?', items=[{'label': x[:24]} for x in L]); sc['answer'] = L.index(right) if right in L else sc['answer']
    elif mark:
        sc['title'] = q.strip() + '?'


def answer(sb):
    """the open question and its answer, for the page and a pinned comment."""
    s = next((s for s in sb.get('shots') or [] if is_quiz(s) and s['scene'].get('open')), None)
    return {'question': s['scene'].get('title', ''), 'answer': s['scene']['items'][s['scene']['answer']]['label']} if s and len(s['scene'].get('items') or []) == 3 else None


COUNT = re.compile(r'\b\d+\s+(?=(?:[^\W\d]+\s+){0,3}(?:sawaa?l|savaal|questions?|सवाल|प्रश्न|સવાલ|પ્રશ્ન))', re.I)


def discreet(meta, good):
    """title, description and cover keep the answers to themselves and promise no number of questions: some of those that were written are not used."""
    R = [q['options'][q['answer']].lower() for q in good]; tells = lambda t, L: any(re.search(r'(?<!\w)' + re.escape(a) + r'(?!\w)', str(t).lower()) for a in L)
    first = lambda t: t[:1].upper() + t[1:]
    for k in ('title', 'yt_title', 'description'):
        meta[k] = first(COUNT.sub('', str(meta.get(k) or '')))
    keep = [x for x in re.split(r'(?<=[.!?।])\s+', meta['description']) if not tells(x, R)]; meta['description'] = ' '.join(keep) or good[-1]['question']
    if tells(meta['yt_title'], R[-1:]):                       # only the open question matters here: names in the title are what people search for
        meta['yt_title'] = meta['title'] if not tells(meta['title'], R[-1:]) else good[-1]['question']
    t = dict(meta.get('thumb') or {}) if isinstance(meta.get('thumb'), dict) else {}; W = t.get('words') if isinstance(t.get('words'), list) else []
    t.update(number='', words=[w for w in W if not tells(w, R)]); meta['thumb'] = t; return meta


def write(req, rows, mem):
    """request -> storyboard without the cards of the channel."""
    from . import story
    lang = req['language']; n, each = size(req, story.pace(lang, 'quiz')); asked = read_json(ASKED, []); rng = random.Random(); good, raw = [], None; seen = lambda q: any(q['question'].lower() == a.lower() for a in asked) or any(q['question'].lower() == g['question'].lower() for g in good)
    for turn in range(3):
        want = n - len(good); box = {}
        def check(d):
            box['q'] = read(d, lang, max(2, want)); return d
        d = llm.complete_json(prompt(req, want + 4, each, asked + [g['question'] for g in good], want), check, fast='writer', stage='plan', repairs=2); raw = raw or d
        new = [q for q in box['q'] if not seen(q)]; ok = solve(new) if new else []; good += ok
        log(f'quiz: {len(new)} questions written, {len(ok)} confirmed by the second reader', 'plan', pct=7 + turn)
        if len(good) >= n:
            break
    if len(good) < 2:
        raise RuntimeError('not enough questions with one certain answer for this topic. Try a wider topic')
    good = sorted(sorted(good, key=lambda q: q['level'])[-n:] if len(good) > n else good, key=lambda q: q['level']); n = len(good)
    texts, at = [raw['hook']], []                       # at[i] = after how many story lines question i comes
    for q in good[:-1]:
        at.append(len(texts)); a, b, c = q['reveal'].partition('! ') if '! ' in q['reveal'][:30] else (q['reveal'], '', '')      # "Chile!" alone is over before anybody has seen its picture
        texts += script.lines(f'{a}, {c}' if c and len(a.split()) < 4 else q['reveal'], 5, 15)
    at.append(len(texts)); meta = {k: raw.get(k) for k in story.KEEP}; sub = schema.clean(raw.get('subject'), 90); meta.update(subject=sub, shape='quiz', sources=[sub] if sub else [], ask=good[-1]['question']); discreet(meta, good)
    sb = story.dress(texts, meta, req, 'quiz', mem=mem); shots = sb['shots']; out = []
    for i, s in enumerate(shots + [None]):
        out += [_shot(q, k + 1, n, lang, rng) for k, q in enumerate(good) if at[k] == i]
        if s:
            out.append(s)
    for i, s in enumerate(out):
        s['id'] = f's{i + 1:02d}'
    sb['shots'] = out; sb['thumb'] = story.cover_words(sb.get('thumb'), [s['line'] for s in out]); write_json(ASKED, (asked + [q['question'] for q in good])[-2000:]); return sb
