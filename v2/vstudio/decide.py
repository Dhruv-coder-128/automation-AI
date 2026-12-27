"""You decide: the viewer is the person in a true story. Right before the moment that cannot be taken back the film stops, two ways are on the screen, three
seconds run, and only then the story tells what really happened. The story itself is written and checked like every other one (story.tell); here one small question
to the AI finds the place where it has to stop. The card is engine/kit/variants_decide.js and keeps the time of the quiz (quiz.hold)."""
import re
from . import llm, schema, script
from .util import log

KIND = 'decide'
LONG = 26                                      # letters on one button
# (above the card, after the time is up, "A," "B," in the sentence, the call for the comments, the same in the letters of the voice)
WORDS = {'en': ('YOU DECIDE', 'This is what really happened', '{q} A: {a}. Or B: {b}?', ' Write A or B in the comments.', ''),
         'hinglish': ('AAP HOTE TO?', 'Ab dekhiye, asal mein kya hua', '{q} A: {a}. Ya B: {b}?', ' Comment mein likhiye, A ya B.', ('{q} A: {a}। या B: {b}?', ' कमेंट में लिखिए, A या B।')),
         'hi': ('आप होते तो?', 'अब देखिए, असल में क्या हुआ', '{q} A: {a}। या B: {b}?', ' कमेंट में लिखिए, A या B।', ''),
         'gu': ('તમે હોત તો?', 'હવે જુઓ, ખરેખર શું થયું', '{q} A: {a}. કે B: {b}?', ' કમેન્ટમાં લખો, A કે B.', '')}
PARTS = re.compile(r'^(?P<q>.*?\?)\s*A\s*[:,]\s*(?P<a>.+?)[.।,]?\s+(?:or|ya|या|કે)\s+B\s*[:,]\s*(?P<b>[^?]+)\?', re.I)


def is_card(s):
    return (s.get('scene') or {}).get('type') == KIND


def many(req):
    """how often the film stops."""
    return 0 if req.get('format') != KIND or req.get('script') else (3 if req['length'] > 300 else 2) if req.get('wide') else 2 if req['length'] >= 90 else 1


def seconds(req):
    """what the cards take from the wanted length: the question, the two ways and the clock."""
    return 12.5 * many(req)


def prompt(texts, lang, n):
    from . import story
    nat = story.native(lang); say = f', "speech": ["question, A and B in {nat[1]} script, the same words", "...", "..."]' if nat and lang == 'hinglish' else ''
    return f'''This is the finished narration of a true story in which the viewer is the person it happens to. The film stops {'once' if n == 1 else f'{n} times'} and asks the viewer to choose between two ways. Find the best place{'' if n == 1 else 's'}.

{chr(10).join(f'{i + 1}. {t}' for i, t in enumerate(texts))}

A GOOD PLACE
- "after": the number of the line after which the film stops. The viewer already knows what is at stake and what speaks for both ways; the very next line begins to tell what was really done. No line up to there gives the answer away.
- Not in the first quarter and not in the last fifth of the story.{'' if n == 1 else ' The places are far apart, and the last one is the greatest decision.'}
- "question": what the viewer is asked, 3 to 7 words, ends with "?", for example what they would do now. Speak to the listener with respect ("aap" in Hindi and Hinglish, "tame" in Gujarati).
- "a" and "b": the two ways, 2 to 5 words and at most {LONG} letters each, as something the viewer does. Both must be tempting, honest and possible in that second, one of them is what was really done. Not "yes" and "no".
- "real": "a" or "b", what was really done. Let it be sometimes the one, sometimes the other.
{story.shown(lang)}
Return ONLY JSON {{"stops": [{{"after": 9, "question": "...?", "a": "...", "b": "...", "real": "a"{say}}}]}}'''


def read(d, texts, lang, n):
    """the usable places of a reply, in the order of the film."""
    from . import story
    out, bad, N = [], [], len(texts); nat = story.native(lang) if lang == 'hinglish' else None
    for x in d.get('stops') or []:
        if not isinstance(x, dict):
            continue
        at = x.get('after'); q = schema.clean(x.get('question'), 90).rstrip('?.! ') + '?'; a, b = (schema.clean(x.get(k), 60).strip(' .?!,') for k in 'ab')
        why = ('"after" is not the number of a line' if not isinstance(at, int) or isinstance(at, bool) or not 1 <= at < N else 'too early' if at < max(2, round(N * .22)) else 'too late' if at > round(N * .84) else 'the sentence is not finished there' if not re.search(r'[.!?।…]["”\')]*$', texts[at - 1])
               else 'the question needs 2 to 10 words' if not 2 <= len(q.split()) <= 10 else 'two different ways are needed' if not a or not b or a.lower() == b.lower() else f'a way has more than {LONG + 6} letters' if max(len(a), len(b)) > LONG + 6
               else 'the ways must be in the letters of the question' if story.one_alphabet({'w': f'{a} {b}'}, q) else '')
        say = x.get('speech') if isinstance(x.get('speech'), list) else []; say = [schema.clean(t, 120).strip(' .') for t in say]
        if not why and nat and (len(say) != 3 or any(not re.search(nat[2], t) for t in say)):
            why = f'"speech" must be question, A and B in {nat[1]} script'
        if why:
            bad.append(f'{at}: {why}'); continue
        out.append({'after': at, 'q': q, 'a': a, 'b': b, 'real': 'b' if str(x.get('real')).lower() == 'b' else 'a', 'say': say if nat else []})
    out.sort(key=lambda x: x['after']); out = [x for i, x in enumerate(out) if not i or x['after'] - out[i - 1]['after'] >= max(4, N // 8)]
    if not out:
        raise ValueError('no usable place. ' + '; '.join(bad[:4]))
    return out[-n:]


def places(texts, req):
    """[where the film stops], [] when the AI finds none: the story is then told without a stop."""
    n = many(req)
    if not n or len(texts) < 6:
        return []
    try:
        L = llm.complete_json(prompt(texts, req['language'], n), lambda d: read(d, texts, req['language'], n), fast='writer', stage='plan', repairs=2)
    except llm.LLMError as e:
        log(f'no place for the decision was found ({str(e)[:100]}); the story is told without it', 'plan', 'warn'); return []
    log(f'the viewer decides {"once" if len(L) == 1 else f"{len(L)} times"}', 'plan', pct=9); return L


def shot(x, lang, last):
    W = WORDS[lang]; line = W[2].format(q=x['q'], a=x['a'], b=x['b']) + (W[3] if last else ''); s = {}
    if x['say']:
        q, a, b = x['say']; s = {'speech': W[4][0].format(q=q.rstrip('?।. ') + '?', a=a.rstrip('।?'), b=b.rstrip('।?')) + (W[4][1] if last else '')}
    return {'id': '', 'line': line, 'set': 'main', 'visual': line, 'lighting': 'day', 'camera': 'slow push in', 'blocking': '', 'held_props': [], 'custom_props': [], 'actions': [], 'hud': [], 'caption_mode': 'none', 'highlight': [], 'sfx': [], 'transition': 'cut', 'media_query': '', **s,
            'scene': {'type': KIND, 'kicker': W[0], 'title': x['q'], 'items': [{'label': x['a']}, {'label': x['b']}], 'say': W[1]}}


def insert(sb, L):
    """puts the cards into the finished storyboard; chapters keep their first line."""
    for k, x in reversed(list(enumerate(L))):
        at = x['after']; sb['shots'].insert(at, shot(x, sb['language'], k == len(L) - 1))
        for c in sb.get('chapters') or []:
            c['shot'] += c['shot'] >= at
    for i, s in enumerate(sb['shots']):
        s['id'] = f's{i + 1:02d}'
    if L:
        x = L[-1]; sb['ask'] = f'{x["q"]} A: {x["a"]} / B: {x["b"]}'
    return sb


def scene(sc, variants):
    """clean_scene for the card."""
    items = [{'label': schema.clean(i.get('label'), LONG + 8)} for i in sc.get('items') or [] if isinstance(i, dict) and i.get('label')][:2]
    return {'type': KIND, **{a: schema.clean(sc[a], n) for a, n in (('kicker', 26), ('title', 90), ('say', 60)) if sc.get(a)}, 'items': items, **({'v': sc['v']} if sc.get('v') in variants else {})}, ([] if len(items) == 2 else ['a decision needs two ways'])


def reread(s):
    """the user changed the sentence: the card follows it."""
    m = PARTS.match(s['line'])
    if m:
        s['scene'].update(title=m['q'].strip(), items=[{'label': m[k].strip(' .।')[:LONG + 8]} for k in 'ab'])
