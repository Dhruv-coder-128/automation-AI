"""A series: one big subject in three to six parts. The AI plans the parts once, the user can change every one of them; each part is a complete story and ends
with the question of the next one, so there is a reason to subscribe. While a series is on, the daily mode makes its next part before anything else."""
import random, re, shutil, threading, time
from . import formats, llm, paths, schema
from .director import LANGS
from .util import log, read_json, sha, write_json

FILE = paths.DATA / 'series.json'; _lock = threading.RLock()
PART = {'en': 'Part {k}', 'hinglish': 'Part {k}', 'hi': 'भाग {k}', 'gu': 'ભાગ {k}'}
SAY = {'hi': ['', 'एक', 'दो', 'तीन', 'चार', 'पाँच', 'छह'], 'gu': ['', 'એક', 'બે', 'ત્રણ', 'ચાર', 'પાંચ', 'છ']}
NEXT = {'en': ['Part {k} is coming. Subscribe to {n} so you do not miss it.', 'The answer comes in part {k}. Subscribe to {n}.'],
        'hinglish': ['Part {k} miss na ho, {n} ko subscribe karein.|पार्ट {s} मिस ना हो, {n} को सब्सक्राइब करें।', 'Iska jawab part {k} mein. {n} ko subscribe karein.|इसका जवाब पार्ट {s} में। {n} को सब्सक्राइब करें।'],
        'hi': ['भाग {k} छूट न जाए, {n} को सब्सक्राइब करें।|भाग {s} छूट न जाए, {n} को सब्सक्राइब करें।', 'इसका जवाब भाग {k} में। {n} को सब्सक्राइब करें।|इसका जवाब भाग {s} में। {n} को सब्सक्राइब करें।'],
        'gu': ['ભાગ {k} ચૂકી ન જાઓ, {n} ને સબ્સ્ક્રાઇબ કરો.|ભાગ {s} ચૂકી ન જાઓ, {n} ને સબ્સ્ક્રાઇબ કરો.', 'આનો જવાબ ભાગ {k} માં. {n} ને સબ્સ્ક્રાઇબ કરો.|આનો જવાબ ભાગ {s} માં. {n} ને સબ્સ્ક્રાઇબ કરો.']}

BACK = {'en': ['Part 1 is on the channel. Subscribe to {n}.', 'Missed the beginning? Part 1 is on {n}. Subscribe.'],
        'hinglish': ['Shuruaat part 1 mein hai, channel par dekhiye. {n} ko subscribe karein.|शुरुआत पार्ट एक में है, चैनल पर देखिए। {n} को सब्सक्राइब करें।'],
        'hi': ['शुरुआत भाग 1 में है, चैनल पर देखिए। {n} को सब्सक्राइब करें।|शुरुआत भाग एक में है, चैनल पर देखिए। {n} को सब्सक्राइब करें।'],
        'gu': ['શરૂઆત ભાગ 1 માં છે, ચેનલ પર જુઓ. {n} ને સબ્સ્ક્રાઇબ કરો.|શરૂઆત ભાગ એક માં છે, ચેનલ પર જુઓ. {n} ને સબ્સ્ક્રાઇબ કરો.']}        # the last part sends people to the first one


def all_():
    return read_json(FILE, [])


def _save(L):
    write_json(FILE, L)


def plan(wish, fmt, language, length, parts, own='', toon_=None):
    """asks the AI for the parts of a new series. Nothing is made yet."""
    from . import pipeline, presets, trending
    toons = fmt == 'cartoon' or own and (presets.get(own) or {}).get('base') == 'cartoon'; parts = min(6, max(3, int(parts or 4))); wish = schema.clean(wish, 300); used = [i[:70] for i in trending._used()[-60:]]
    if len(wish) < 3:
        raise ValueError('say what the series should be about')
    own = presets.get(own) if own else None; fmt = own['base'] if own else fmt
    if fmt not in formats.PRO:
        raise ValueError('unknown kind of video')
    from . import story
    nat = story.native(language); say = f' "teaser_speech": the same words in {nat[1]} script, numbers as words.' if nat else ''
    from . import toon
    f = formats.FORMATS[fmt]; ask = f'''Plan a series of {parts} short videos ({length} seconds each) for a YouTube channel {'of original cartoon stories' if toons else 'of true stories and explainers'} with a mostly Indian audience.
SUBJECT OF THE SERIES: {wish}
KIND: {f['label']} ({f['blurb']})
{presets.brief({'preset': own}) if own else ''}- "name": 2 to 5 words in {LANGS[language][0]}, the promise of the whole series.
{'- The same two to four characters live through all parts (name them in the ideas). Every part is a complete little story with its own trouble and its own ending, and one big open question runs through all parts until the last one answers it.' if toons else '- Every part is ONE concrete person, place, event, thing or question of its own, true and checkable, strong enough to work for somebody who saw no other part. No overview part, no summary part.'}
- The order builds up: part 1 is the one most people click, each following part is more surprising, the last one is the strongest.
- "teaser": the question with which the part BEFORE it makes people wait for this one, one short sentence of 6 to 13 words in {LANGS[language][0]}, understandable without the plan and without the answer.{say}
- Already made on this channel, do not repeat: {'; '.join(used) or 'nothing yet'}
Return ONLY JSON: {{"name": "...", "parts": [{{"idea": "the part as one specific, curious English sentence", "subject": "{"" if toons else "exact English Wikipedia article title"}", "teaser": "..."{', "teaser_speech": "..."' if nat else ''}}}]}}'''

    def ok(d):
        L = [{'idea': schema.clean(x.get('idea'), 200), 'subject': schema.clean(x.get('subject'), 90), 'teaser': schema.clean(x.get('teaser'), 160), 'say': schema.clean(x.get('teaser_speech'), 260)} for x in d.get('parts') or [] if isinstance(x, dict) and x.get('idea')]
        if len(L) < parts or not schema.clean(d.get('name'), 60):
            raise ValueError(f'"name" and exactly {parts} parts are needed')
        if not toons and any(trending.similar(a['idea'], b['idea']) for i, a in enumerate(L) for b in L[:i]):
            raise ValueError('two parts are about the same thing')
        if any(len(x['teaser'].split()) > 18 or len(x['teaser'].split()) < 3 or nat and not re.search(nat[2], x['teaser'] + x['say']) for x in L[1:parts]):
            raise ValueError('every "teaser" is one sentence of 6 to 13 words' + (' and has a "teaser_speech"' if nat else ''))
        return {'name': schema.clean(d['name'], 60), 'parts': L[:parts]}
    d = llm.complete_json(ask, ok, fast='writer', stage='series', repairs=2)
    s = {'id': sha(d['name'], time.time())[:8], 'name': d['name'], 'format': fmt, 'language': language, 'length': int(length) if int(length) in pipeline.LENGTHS else 60, 'on': False, 'at': time.time(), **({'preset': own['id']} if own else {}), **({'toon': t} if toons and (t := toon.wishes(toon_)) else {}), 'parts': [{**x, 'project': ''} for x in d['parts']]}
    with _lock:
        _save([s, *all_()][:40])
    return s


def change(sid, **d):
    """the user's own words for a part, the switch for the daily mode, or away with it (videos stay)."""
    with _lock:
        L = all_(); s = next((x for x in L if x['id'] == sid), None)
        if not s:
            raise ValueError('this series does not exist any more')
        if d.get('delete'):
            _save([x for x in L if x is not s]); return None
        if isinstance(d.get('on'), bool):
            s['on'] = d['on']
        if d.get('name') and schema.clean(d['name'], 60):
            s['name'] = schema.clean(d['name'], 60)
        if isinstance(d.get('parts'), list):
            for p, new in zip(s['parts'], d['parts']):
                if not made(p) and schema.clean(new, 200) and schema.clean(new, 200) != p['idea']:
                    p.update(idea=schema.clean(new, 200), subject='', teaser='', say='')
        _save(L); return s


def made(part):
    return bool(part.get('project')) and (part.get('done') or (paths.OUTPUT / part['project'] / 'request.json').exists())


def upcoming(s):
    """number of the next part (from 0), None when all are made."""
    return next((i for i, p in enumerate(s['parts']) if not made(p)), None)


def request(s, i):
    """what the project of a part is made from."""
    nxt = s['parts'][i + 1] if i + 1 < len(s['parts']) else None
    return {**{k: s[k] for k in ('preset', 'toon') if s.get(k)}, 'idea': s['parts'][i]['idea'], 'format': s['format'], 'language': s['language'], 'length': s['length'], 'series': {'id': s['id'], 'name': s['name'], 'part': i + 1, 'of': 0 if s.get('show') else len(s['parts']), 'before': s['parts'][i - 1]['idea'] if i else '', 'next': nxt['idea'] if nxt else '', 'teaser': nxt.get('teaser', '') if nxt else '', 'say': nxt.get('say', '') if nxt else ''}}


def start(sid, auto=None, **own):
    """creates the project of the next part. -> its folder"""
    from . import pipeline
    with _lock:
        L = all_(); s = next((x for x in L if x['id'] == sid), None); i = upcoming(s) if s else None
        if i is None:
            raise ValueError('every part of this series is made')
        p = pipeline.new({**request(s, i), **own}, auto=auto); s['parts'][i]['project'] = p.name; _save(L); return p


def again(sid, k, over=False, **own):
    """makes part k (from 0) once more, from the same idea. over: the old video goes away, but only when the new one is ready; otherwise it stays in the library
    and the new one takes its place in the series. -> the folder of the new project"""
    from . import pipeline
    with _lock:
        L = all_(); s = next((x for x in L if x['id'] == sid), None); q = s['parts'][k] if s and 0 <= k < len(s['parts']) else None
        if not q or not q.get('done'):
            raise ValueError('this part is not finished yet')
        p = pipeline.new({**request(s, k), **own}); old = q.get('project')
        if old:
            q['was'] = [*q.get('was', []), old][-6:]
            q['over'] = [*q.get('over', []), old] if over else q.get('over', [])
        q.update(project=p.name, done=False); _save(L); return p


def version(q):
    """the video that stands for a part: one that is online before one that is not."""
    from . import publish
    names = [x for x in (q.get('project'), *reversed(q.get('was') or [])) if x and (paths.OUTPUT / x).is_dir()]
    return next((x for x in names if any(y.get('state') == 'live' for y in publish.posted(paths.OUTPUT / x).values())), names[0] if names else q.get('project') or '')


def unfinished(s):
    """the project of a part that was begun and never became a video."""
    return next((q for p in s['parts'] if p.get('project') and not p.get('done') and (q := paths.OUTPUT / p['project']).is_dir() and not paths.final(q).exists()), None)


def active():
    """the series the daily mode goes on with, or None."""
    return next((s for s in all_() if s.get('on') and (upcoming(s) is not None or unfinished(s))), None)


def told(r):
    """what the part before said, so that the next one goes on instead of starting over. r: the series part of a request."""
    s = next((x for x in all_() if x['id'] == r.get('id')), None); k = r['part'] - 2
    return ' '.join(x.get('line', '') for x in read_json(paths.OUTPUT / (version(s['parts'][k]) or '-') / 'storyboard.json', {}).get('shots', []))[:1600] if s and 0 <= k < len(s['parts']) else ''


def brief(req):
    """for the story writer."""
    s = req.get('series')
    if not s:
        return ''
    out = f'THIS IS EPISODE {s["part"]} OF THE RUNNING CARTOON SERIES "{s["name"]}". The hero is known; the story is complete: whoever sees only this one misses nothing.' if not s['of'] else f'THIS IS PART {s["part"]} OF {s["of"]} OF THE SERIES "{s["name"]}". It has to be a complete story of its own: whoever sees only this one misses nothing and gets the full answer to its hook.'
    if s.get('before'):
        out += f' Part {s["part"] - 1} was about: {s["before"]}. At most half a sentence may remember it.'
        if said := told(s):
            out += f' Part {s["part"] - 1} already said this, so do not tell it again and never contradict it: "{said}"'
    if s.get('teaser'):
        out += ' The question of the next part and the call to subscribe are added later: do not write them.'
    elif s.get('next'):
        out += f' After the payoff comes ONE last extra sentence that makes people wait for part {s["part"] + 1} ("{s["next"]}"): an open question, without giving the answer. Never ask to subscribe; that is added later.'
    return out + '\n'


def bait(sb, req):
    """the question of the next part, as the last sentence of the story."""
    from . import ends
    s = req.get('series') or {}
    if s.get('teaser') and s['teaser'].lower() not in sb['shots'][-1]['line'].lower():
        lang = sb['language']; t = s['teaser'] if re.search(r'[.!?।…]$', s['teaser']) else s['teaser'] + '?'
        shot = ends._shot('title', (t.replace('{', '').replace('}', ''), (s.get('say') or t).replace('{', '').replace('}', '')), '', lang, {'title': PART[lang].format(k=s['part'] + 1), 'kicker': s['name'][:28]}, random)
        shot['caption_mode'] = sb['shots'][-1].get('caption_mode') if sb['shots'][-1].get('caption_mode') != 'none' else '2-3-word'; shot['id'] = f's{len(sb["shots"]) + 1:02d}'; sb['shots'].append(shot)
    return sb


def outro(req, lang, rng=random):
    """(shown, spoken) sentence for the last card, or None."""
    s = req.get('series')
    if not s or not s.get('next') and (s['part'] < 2 or not s.get('of')):
        return None
    k = s['part'] + 1; T = rng.choice(NEXT[lang] if s.get('next') else BACK[lang]).split('|'); return tuple(t.replace('{k}', str(k)).replace('{s}', dict(enumerate(SAY.get({'hinglish': 'hi'}.get(lang, lang), []))).get(k) or str(k)) for t in T)


def title(t, req, lang):
    """the title on YouTube says which part it is."""
    s = req.get('series')
    if not s or re.search(r'part\s*\d|भाग|ભાગ', t, re.I):
        return t
    end = ' | ' + number(s, lang); return (t if len(t) + len(end) <= 100 else t[:99 - len(end)].rsplit(' ', 1)[0] + '…') + end


def number(s, lang):
    """"Part 1/3": what every viewer has to see, in the video, on its cover, in the title and in the text."""
    return PART.get(lang, PART['en']).format(k=s['part']) + (f'/{s["of"]}' if s.get('of') else '')


def of(project):
    """(series, number from 0) a project belongs to, or (None, None)."""
    return next(((s, i) for s in all_() for i, p in enumerate(s['parts']) if project and (p.get('project') == project or project in (p.get('was') or []))), (None, None))


def lines(p, req, lang, links=True):
    """for the text under the video: which part this is, where the others are, and the question of the next one."""
    from . import publish
    r = req.get('series')
    if not r:
        return []
    out = [f'{number(r, lang)} · {r["name"]}']; s = next((x for x in all_() if x['id'] == r.get('id')), None)
    for i, q in enumerate(s['parts'] if s and links else []):
        v = version(q); y = publish.posted(paths.OUTPUT / v).get('youtube', {}) if v and i + 1 != r['part'] else {}
        if y.get('state') == 'live' and y.get('url'):
            out.append(f'{PART.get(lang, PART["en"]).format(k=i + 1)}: {y["url"]}')
        elif q.get('url') and not y and i + 1 != r['part'] and not any(e.get('id') == q.get('video') and e.get('gone') for e in publish.history()):               # its files are gone, the video is online
            out.append(f'{PART.get(lang, PART["en"]).format(k=i + 1)}: {q["url"]}')
    if r.get('teaser') and not any(x.startswith(PART.get(lang, PART['en']).format(k=r['part'] + 1) + ':') for x in out):
        out.append(f'{PART.get(lang, PART["en"]).format(k=r["part"] + 1)}: {r["teaser"]}')
    return out


def before(project):
    """earlier parts that are finished videos: [(number, folder)]."""
    s, i = of(project)
    return [(k + 1, q) for k, x in enumerate(s['parts'][:i]) if x.get('project') and paths.final(q := paths.OUTPUT / version(x)).exists()] if s else []


def place(p, sign):
    """for the page of a video."""
    s, i = of(p.name)
    if not s:
        return None
    n = upcoming(s); return {'id': s['id'], 'name': s['name'], 'part': i + 1, 'next': None if n is None else n + 1, 'sign': bool(sign), 'parts': [{'idea': q['idea'], 'project': q['project'] if (paths.OUTPUT / (q['project'] or '-') / 'request.json').exists() else '', 'ready': bool(q.get('done'))} for q in s['parts']]}


def finished(project):
    """a part whose video exists counts as made for ever, also when the video is deleted later."""
    with _lock:
        L = all_()
        for s in L:
            for p in s['parts']:
                if p.get('project') == project and not p.get('done'):
                    gone = p.pop('over', []); p['done'] = True; p['was'] = [x for x in p.get('was', []) if x not in gone]; _save(L)
                    for x in gone:                                          # "overwrite": the old video leaves now that the new one exists
                        if re.fullmatch(r'[\w-]+', x) and x != project:
                            shutil.rmtree(paths.OUTPUT / x, ignore_errors=True)
                    return


def playlist(sid, pid=None):
    with _lock:
        L = all_(); s = next((x for x in L if x['id'] == sid), {})
        if pid and s:
            s['playlist'] = pid; _save(L)
        return s.get('playlist', '')


def listing():
    out = []
    for s in all_():
        i = upcoming(s); out.append({**s, 'next': i, 'parts': [{'idea': p['idea'], 'project': p['project'] if (paths.OUTPUT / (p['project'] or '-') / 'request.json').exists() else '', 'made': made(p), 'ready': bool(p.get('done'))} for p in s['parts']]})
    return out
