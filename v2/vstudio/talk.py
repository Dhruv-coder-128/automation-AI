"""A story told by two: the narrator tells it, a friend sits beside and asks what every listener wants to know. The narration is finished and checked before; the
friend only gets short lines in between, so no fact and no word of the story changes. He has a voice of his own (actors.py), and when the channel has a mascot,
it is the mascot who asks (mascot.py)."""
import re
from . import llm, options, schema, script, vox
from .util import log

NEVER = ('cartoon', 'quiz')                    # these have voices of their own
SHARE = .17                                    # how much of the text is the friend's
FRIENDS = {'fresh': 'Young man, curious', 'bright': 'Young woman, curious', 'boy': 'Cheeky boy', 'girl': 'Clever girl', 'amma': 'Warm mother', 'dada': 'Old grandfather', 'dadi': 'Strict grandmother', 'uncle': 'Loud, funny uncle', 'squeak': 'Tiny squeaky creature', 'sly': 'Sly joker', 'story': 'Warm man', 'gravel': 'Deep gravelly man'}


def wanted(req):
    return bool(options.of(req)['talk']) and req.get('format') not in NEVER and not req.get('script')


def part(req):
    """how much of the length is left for the story."""
    return 1 - SHARE if wanted(req) else 1.0


def who(req):
    """whose voice the friend has: the one chosen, else the mascot's own, else a woman beside a man and a man beside a woman."""
    from . import mascot, voice_gemini
    o = options.of(req); m = mascot.settings()
    if o['friend'] in FRIENDS:
        return o['friend']
    if mascot.wanted(req):
        return m['voice'] if m['voice'] in FRIENDS else vox.cast([m['character']]).get(m['character']['id'], 'fresh')
    v = str(req.get('voice') or '').split(':')[-1]; v = voice_gemini.AUTO.get(req.get('format'), 'Charon') if v in ('', 'auto') else v; return 'fresh' if vox.LIKE.get(v) in ('amma', 'bright') or v in ('amma', 'bright') else 'bright'


def prompt(texts, lang, n, name, never=()):
    from . import story
    nat = story.native(lang) if lang == 'hinglish' else None
    return f'''A storyteller tells this true story to a curious friend. His lines are finished and must not change. Write what the friend{f" ({name})" if name else ""} says in between.

{chr(10).join(f'{i + 1}. {t}' for i, t in enumerate(texts))}

THE FRIEND
- Speaks {n} times, spread over the whole story: the first time after line 2 or 3, never after the last line, at least two lines of the storyteller between two of his.{f' Never after line {", ".join(map(str, never))}: the listener is asked something there.' if never else ''}
- Says what every listener thinks in that second: a question whose answer IS the next line, a wrong guess that the next line corrects, a doubt, a short shock. Read your line and then the next line aloud: together they must sound like two people really talking.
- 2 to 9 words each, in the spoken language of the story, no names, no greetings, no facts or numbers of his own. Never the same beginning twice, never "wow" or "interesting". Nothing is given away before the storyteller says it.
- Polite: he says "aap" to the storyteller in Hindi and Hinglish, "tame" in Gujarati. No swear words.
{story.shown(lang)}
Return ONLY JSON {{"friend": [{{"after": 2, "say": "..."{f', "speech": "the same words in {nat[1]} script"' if nat else ''}}}]}}'''


def read(d, texts, lang, n, never=()):
    from . import story
    nat = story.native(lang) if lang == 'hinglish' else None; out, bad = [], []; have = {script.flat(t) for t in texts}
    for x in sorted((x for x in d.get('friend') or [] if isinstance(x, dict) and isinstance(x.get('after'), int)), key=lambda x: x['after']):
        t = schema.clean(x.get('say'), 90).strip('"“” '); sp = schema.clean(x.get('speech'), 140).strip('"“” '); at = x['after']
        why = ('no such line' if not 1 <= at < len(texts) else 'the listener is asked something there' if at in never else 'the storyteller has not finished his sentence' if not re.search(r'[.!?।…]["”\')]*$', texts[at - 1]) else 'too close to the one before' if out and at - out[-1]['after'] < 2 else '1 to 12 words' if not 1 <= len(t.split()) <= 12
               else 'said already' if script.flat(t) in have else f'"speech" must be in {nat[1]} script' if nat and not re.search(nat[2], sp) else '')
        if why:
            bad.append(f'after {at}: {why}'); continue
        t = t if t[-1] in '.?!।…' else t + '.'; have.add(script.flat(t)); out.append({'after': at, 'line': t, 'speech': (sp if sp[-1] in '.?!।…' else sp + '।') if nat else ''})
    if len(out) < max(1, round(n * .6)):
        raise ValueError(f'{len(out)} usable lines of the friend, {n} are needed. ' + '; '.join(bad[:5]))
    return out


def add(texts, req, starts=None, stops=()):
    """-> (all lines in order, {number of the friend's line: its voice text}). starts: where the chapters begin, stops: where the viewer decides (decide.py); both move along."""
    if not wanted(req) or len(texts) < 6:
        return texts, {}
    from . import mascot
    never = [x['after'] for x in stops]; n = max(2, round(len(texts) / (6 if req.get('wide') else 3.4))); name = mascot.settings()['character'].get('name', '') if mascot.wanted(req) else ''
    try:
        L = llm.complete_json(prompt(texts, req['language'], n, name, never), lambda d: read(d, texts, req['language'], n, never), fast='writer', stage='plan', repairs=2)
    except llm.LLMError as e:
        log(f'the friend had nothing to say ({str(e)[:100]}); one narrator tells the story', 'plan', 'warn'); return texts, {}
    by = {x['after']: x for x in L}; out, mine, new = [], {}, []
    for i, t in enumerate(texts):
        if starts and i in starts:
            new.append(len(out))
        out.append(t); x = by.get(i + 1)
        if x:
            mine[len(out)] = x['speech']; out.append(x['line'])
    if starts:
        starts[:] = new
    for x in stops:
        x['after'] += sum(a < x['after'] for a in by)
    log(f'told by two: the friend speaks {len(mine)} times', 'plan', pct=9); return out, mine


def mark(sb, mine, req):
    """after the pictures are chosen (one shot per line): which shots are the friend's."""
    if mine:
        for i, sp in mine.items():
            sb['shots'][i]['by'] = 'friend'
            if sp:
                sb['shots'][i]['speech'] = sp
        sb['talk'] = {'who': who(req)}
    return sb


def roles(sb, spoken):
    """{sentence for the voice: person of vox.py}"""
    return {spoken(s): sb['talk']['who'] for s in sb['shots'] if s.get('by') == 'friend'} if sb.get('talk') else {}
