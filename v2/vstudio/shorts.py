"""Shorts out of a finished long film. The AI only points at the strongest stretches and writes one new opening sentence; everything else is the film's own:
its sentences word for word, its recorded voice, its checked photos. Drawn again upright, with another look. So a Short needs three or four small AI requests
and one short recording instead of a whole story. It ends by telling that the whole film is on the channel."""
import datetime, random, re, shutil
from . import cta, ends, llm, looks, options, paths, schema, script, story, voice
from .director import LANGS
from .util import log, read_json, write_json

LOW, HIGH = 24, 50                                     # seconds of film in one Short; with opening and end it stays under a minute
FILM = {'en': [('The whole story is on {n}. Subscribe.',), ('That was only one part. The full film is on {n}.',)],
        'hinglish': [('Poori kahani {n} par hai, abhi subscribe karein.', 'पूरी कहानी {n} पर है, अभी सब्सक्राइब करें।'), ('Yeh sirf ek hissa tha. Poori film {n} par dekhiye.', 'यह सिर्फ़ एक हिस्सा था। पूरी फ़िल्म {n} पर देखिए।')],
        'hi': [('पूरी कहानी {n} पर है, अभी सब्सक्राइब करें।',), ('यह सिर्फ़ एक हिस्सा था। पूरी फ़िल्म {n} पर देखिए।',)], 'gu': [('આખી વાત {n} પર છે, અત્યારે જ સબ્સ્ક્રાઇબ કરો.',), ('આ તો એક જ ભાગ હતો. આખી ફિલ્મ {n} પર જુઓ.',)]}
SHOWN = {'en': 'Full film on the channel', 'hinglish': 'Poori film channel par', 'hi': 'पूरी फ़िल्म चैनल पर', 'gu': 'આખી ફિલ્મ ચેનલ પર'}


def possible(p):
    """'' or why no Shorts can be cut from this video."""
    sb = read_json(p / 'storyboard.json', {})
    if not sb.get('wide') or sb.get('engine') != 'scenes' or not paths.final(p).exists():
        return 'only a finished long film can be cut into Shorts'
    if any(s.get('fresh') for s in sb['shots']):
        return 'build the changed film first'
    return ''


def made(p):
    """the Shorts that came out of this film already: [(project, first line, last line)]."""
    return [(f.parent.name, r['from'].get('a', 0), r['from'].get('z', 0)) for f in paths.OUTPUT.glob('*/request.json') if (r := read_json(f, {})).get('from', {}).get('project') == p.name]


def usable(sb, words, taken):
    """per shot: its seconds, or 0 where a Short must not go (the channel's cards, what another Short has used)."""
    return [0 if ends.is_card(s) or any(a <= i <= z for a, z in taken) else (words.get(s['id']) or {}).get('dur', 0) + ((words.get(s['id']) or {}).get('gap') or 0) for i, s in enumerate(sb['shots'])]


def snug(a, z, shots, D):
    """whole sentences: the start moves back to the beginning of its sentence, the end forward to its full stop. None when that does not give a good length."""
    full = lambda i: bool(voice.ENDS.search(shots[i]['line'].strip()))
    if not (0 <= a <= z < len(shots)):
        return None
    while a > 0 and not full(a - 1) and D[a - 1]:
        a -= 1
    while z < len(shots) - 1 and not full(z) and D[z + 1]:
        z += 1
    while sum(D[a:z + 1]) > HIGH and any(full(i) for i in range(a, z)):       # too long: it ends one sentence earlier
        z = max(i for i in range(a, z) if full(i))
    return (a, z) if all(D[a:z + 1]) and full(z) and (a == 0 or full(a - 1) or not D[a - 1]) and LOW <= sum(D[a:z + 1]) <= HIGH else None


def choose(sb, D, count):
    """[{a, z, hook, ...}] the strongest stretches of the film, best first."""
    shots, lang = sb['shots'], sb['language']; nat = story.native(lang); said = re.sub(r'(?<=\d)[,\s](?=\d)', '', ' '.join(s['line'] for s in shots)); t, rows = 0.0, []
    for i, s in enumerate(shots):
        rows.append(f'{i}. [{t:.0f}s] {s["line"]}' if D[i] else f'{i}. (not available)'); t += D[i]
    ask = f'''This is the narration of a finished YouTube film, one line per scene, with the time in seconds. Find the {count + 1} stretches that work best as separate vertical Shorts for people who have never seen the film.
FILM: {sb.get('title')} ({LANGS[lang][0]})
{chr(10).join(rows)}

A STRETCH
- Lines "from" to "to" without a gap, {LOW + 6} to {HIGH - 6} seconds, beginning at the start of a sentence and stopping at the end of one. Stretches never overlap.
- A small story that a stranger understands alone: its first line does not begin with "this", "he", "but" about something said before, every name in it is explained in it, and it ends on its own surprise or answer, not in the middle of an explanation.
- The most astonishing, tense or useful moments of the film. Not simply its beginning.
FOR EACH ONE
- "hook": ONE new spoken sentence of 6 to 14 words in the narration language and letters that comes before it: it stops a thumb within two seconds, gives a stranger what is needed to understand the first line, and leaves open what the stretch answers. Only facts and numbers that are in the film. It flows into line "from".{f' "hook_speech": the same words in {nat[1]} script, numbers as words.' if nat else ''}
- {story.shown(lang)} {story.TITLE.replace('"yt_title": ', 'For "yt_title": ')}. "description": 2 short sentences. "thumb_words": three texts of 2 to 4 words for the cover.
Return ONLY JSON: {{"shorts": [{{"from": 0, "to": 9, "hook": "..."{', "hook_speech": "..."' if nat else ''}, "title": "short title", "yt_title": "...", "description": "...", "tags": ["8 search phrases"], "hashtags": ["Subject", "WiderTopic"], "ask": "one short question for the comments", "thumb_words": ["...", "...", "..."]}}]}}'''

    def check(d):
        out, bad = [], []
        for x in d.get('shorts') or []:
            if not isinstance(x, dict) or not isinstance(x.get('from'), int) or not isinstance(x.get('to'), int):
                continue
            hook = schema.clean(x.get('hook'), 160); r = snug(x['from'], x['to'], shots, D); say = schema.clean(x.get('hook_speech'), 240)
            why = f'lines {x["from"]} to {x["to"]} are not {LOW} to {HIGH} seconds of whole sentences' if not r else 'the hook must be one sentence of 6 to 14 words' if not 4 <= len(hook.split()) <= 18 else 'the hook has a number that is not in the film' if any(n not in said for n in re.findall(r'\d+', hook.replace(',', ''))) \
                else 'the hook must be in the letters of the narration' if story.one_alphabet({'w': hook}, shots[x['from']]['line']) else f'hook_speech must be the hook in {nat[1]} script' if nat and not re.search(nat[2], hook) and len(re.findall(nat[2], say)) < 4 else 'it overlaps another one' if any(r[0] <= o['z'] and o['a'] <= r[1] for o in out) else ''
            if why:
                bad.append(why); continue
            out.append({**x, 'a': r[0], 'z': r[1], 'hook': hook if re.search(r'[.!?।…]$', hook) else hook + '.', 'say': say})
        if not out:
            raise ValueError('no usable stretch: ' + '; '.join(bad[:4]))
        return out
    return llm.complete_json(ask, check, fast='writer', stage='plan', repairs=2)[:count]


def _project(p, sb, words, x, n, auto):
    """one Short as a project of its own, with everything the film already has."""
    from .pipeline import slugify
    lang, rng = sb['language'], random.Random(); man = read_json(p / 'media' / 'manifest.json', {}); req = read_json(p / 'request.json', {}); on, name = ends.wanted()
    q = paths.OUTPUT / f'{datetime.date.today():%Y-%m-%d}-{slugify(x.get("title") or x["hook"])}-{random.randrange(1 << 24):06x}'; (q / 'media').mkdir(parents=True); (q / 'audio').mkdir()
    part = [{k: v for k, v in s.items() if k != 'fresh'} for s in sb['shots'][x['a']:x['z'] + 1]]; made_, W = {}, {k: v for k, v in words.items() if k[0] == '_'}; shots = []
    for i, s in enumerate(part):
        sid = f's{i + 2:02d}'; old = man.get(s['id']); sc = dict(s.get('scene') or {}); sc.pop('v', None) if sc.get('type') not in looks.WORLDS else None
        if sc.get('type') == 'custom':
            sc = story.fallback({**s, 'scene': {}}, sb['format'])
        if old and (p / old['file']).exists():
            made_[sid] = {**old, 'file': f'media/{sid}{(p / old["file"]).suffix}'}; shutil.copy(p / old['file'], q / made_[sid]['file'])
            if old.get('clip') and (p / old['clip']).exists():
                made_[sid]['clip'] = f'media/{sid}.mp4'; shutil.copy(p / old['clip'], q / made_[sid]['clip'])
        w = words.get(s['id'])
        if w and (p / 'audio' / w['wav']).exists():
            shutil.copy(p / 'audio' / w['wav'], q / 'audio' / w['wav']); W[sid] = w
        shots.append({**s, 'id': sid, 'scene': sc, 'transition': 'cut', 'caption_mode': 'none' if sc.get('type') == 'decide' else '2-3-word'}); shots[-1].pop('caption_y', None)
    big = [m for k, m in sorted(man.items()) if k.startswith('front') and (p / m['file']).exists()] or [m for m in made_.values() if m.get('source') != 'film']; first = ends._shot('intro', (x['hook'], x['say'] or x['hook']), name, lang, {}, rng); first['id'] = 's01'
    if big:                                                                  # the opening shows the film's clearest picture; every Short another one
        m = big[(n - 1) % len(big)]; src = (p if (p / m['file']).exists() and m not in made_.values() else q) / m['file']; made_['s01'] = {k: v for k, v in m.items() if k != 'clip'} | {'file': 'media/s01' + src.suffix, 'query': m.get('query') or 'film'}; shutil.copy(src, q / made_['s01']['file'])
        first.update(scene={'type': 'photo'}, media_query=made_['s01']['query'])
    else:
        first['scene'] = story.fallback({'line': x['hook'], 'scene': {}}, sb['format'])
    out = schema.normalize({'title': x.get('title'), 'yt_title': x.get('yt_title') or x.get('title'), 'description': x.get('description'), 'tags': x.get('tags') or sb.get('tags'), 'hashtags': x.get('hashtags') or sb.get('hashtags'), 'ask': x.get('ask'), 'sources': sb.get('sources'), 'music': sb.get('music'),
                            'shots': [first, *shots], 'format': sb['format'], 'engine': 'scenes', 'shape': 'from a film'}, sb['style'], lang, '2-3-word')
    out.update({k: sb[k] for k in ('talk', 'mascot') if sb.get(k)})
    if sb.get('toon'):
        out['toon'] = sb['toon']; first['scene'] = out['shots'][0]['scene'] = {**next(s['scene'] for s in shots if s['scene'].get('type') == 'toon'), 'camera': 'close'}
    from . import opening
    if opening.works(out):
        out['opening'] = {'cuts': bool((sb.get('opts') or {}).get('cuts', True))}; out['subject'] = sb.get('subject') or ''
    wish = (sb.get('thumb') or {}).get('pictures') or []; out['thumb'] = story.cover_words({'words': x.get('thumb_words'), 'pictures': wish}, [s['line'] for s in out['shots']]); story.vary(out)
    for k, m in man.items():                                                 # the cover photos were found and checked for the film already
        if k.startswith('front') and (p / m['file']).exists():
            shutil.copy(p / m['file'], q / 'media' / f'{k}{(p / m["file"]).suffix}'); made_[k] = {**m, 'file': f'media/{k}{(p / m["file"]).suffix}'}
    if on and options.of(sb)['ending'] == 'loop':
        out['loop'] = {'ask': SHOWN[lang]}
    elif on:
        out['shots'].append(ends._shot('outro', rng.choice(FILM[lang]), name, lang, {'title': SHOWN[lang]}, rng)); out['shots'][-1]['id'] = f's{len(out["shots"]):02d}'
    rows = looks.history(q); looks.assign(out, rows); art = sb.get('art') or {}; out['art'].update({k: art[k] for k in ('narrator', 'tone') if art.get(k)})       # the voice of the film speaks the two new sentences too
    write_json(q / 'words.json', W); write_json(q / 'media' / 'manifest.json', made_); write_json(q / 'storyboard.json', out)
    write_json(q / 'request.json', {**{k: req[k] for k in ('language', 'voice', 'style', 'allow_template') if k in req}, 'idea': x.get('title') or x['hook'], 'format': sb['format'], 'engine': 'scenes', 'length': 60, 'mode': 'auto', 'script': ' '.join(s['line'] for s in out['shots']),
                                    'created': datetime.datetime.now().isoformat(timespec='seconds'), 'from': {'project': p.name, 'title': sb.get('yt_title') or sb['title'], 'a': x['a'], 'z': x['z']}, **({'auto': auto} if auto else {})}); return q


def cut(p, count=2, auto=None):
    """film -> new projects, ready to be built."""
    if why := possible(p):
        raise ValueError(why)
    sb, words = read_json(p / 'storyboard.json'), read_json(p / 'words.json', {}); old = made(p); D = usable(sb, words, [(a, z) for _, a, z in old])
    if sum(D) < LOW * 2:
        raise ValueError('nothing is left of this film that was not used in a Short yet')
    log('looking for the strongest moments of the film', 'shorts', pct=3); X = choose(sb, D, max(1, min(3, count))); out = [_project(p, sb, words, x, len(old) + i + 1, auto) for i, x in enumerate(X)]
    for q, x in zip(out, X):
        log(f'Short from lines {x["a"] + 1} to {x["z"] + 1}: {x["hook"]}', 'shorts', project=q.name)
    return out


def film_link(req):
    """address of the film a Short was cut from, when it is online."""
    f = req.get('from') or {}
    return next((e['url'] for e in reversed(read_json(paths.DATA / 'posted.json', [])) if e.get('platform') == 'youtube' and e.get('project') == f.get('project')), '') if f else ''
