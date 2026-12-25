"""The next part of a Short that did well. A Short with clearly more views than the channel's average gets a proposal: one more true story that its viewers
want to hear now. The proposal becomes a small series (the old video is part 1), so the mark in the picture, the title, the links and the playlist work as
for any series. The AI is asked once per hit. Auto mode makes at most one a day, when the switch is on."""
import threading, time
from . import formats, llm, paths, schema, series
from .director import LANGS
from .util import log, read_json, sha, write_json

FILE = paths.DATA / 'hits.json'; _lock = threading.RLock()
LEAST, ENOUGH, SHOW, DAYS, AGAIN = 100, 4, 3, 90, 6 * 3600        # views a hit has at least; Shorts needed for an average; proposals at a time; how old a hit may be; seconds until the AI is asked again


def wanted():
    from . import auto
    return auto.settings()['sequels']


def _shorts():
    from . import publish
    seen, out = set(), []
    for e in reversed(publish.history()):
        if e.get('platform') == 'youtube' and e.get('id') and e['id'] not in seen and not e.get('gone') and not e.get('wide'):
            seen.add(e['id']); out.append(e)
    return out[:50]


def average():
    """views of a usual Short: those of the last twelve hours are still being shown to people and only count once they have reached LEAST. 0 = too few to say."""
    L = [e.get('views') or 0 for e in _shorts() if time.time() - (e.get('at') or 0) > 12 * 3600 or (e.get('views') or 0) >= LEAST]
    return sum(L) / len(L) if len(L) >= ENOUGH else 0


def best():
    """[(video, series it belongs to or None, number of the next part)] of the Shorts that did clearly better than the rest, best first."""
    d = read_json(FILE, {}); mean = average(); out, took = [], set()
    if not mean:
        return []
    for e in sorted(_shorts(), key=lambda e: -(e.get('views') or 0)):
        if (e.get('views') or 0) < max(LEAST, mean) or e['id'] in d.get('no', []) or time.time() - (e.get('at') or 0) > DAYS * 86400 or e.get('format') not in formats.TRUE or e.get('format') in formats.SHORT_ONLY:
            continue
        s, i = series.of(e.get('project')); s = s or next((x for x in series.all_() if any(p.get('video') == e['id'] for p in x['parts'])), None); n = series.upcoming(s) if s else 1
        if s:
            i = next(k for k, p in enumerate(s['parts']) if p.get('video') == e['id'] or e.get('project') and e['project'] in (p.get('project'), *(p.get('was') or [])))
            if s['id'] in took or series.unfinished(s) or n is None and (i < len(s['parts']) - 1 or len(s['parts']) > 5):          # its next part exists or is being made
                continue
            took.add(s['id']); n = len(s['parts']) if n is None else n
        out.append((e, s, n + 1))
    return out[:SHOW]


def _told(e):
    return ' '.join(s.get('line', '') for s in read_json(paths.OUTPUT / str(e.get('project') or '-') / 'storyboard.json', {}).get('shots', []))[:1500]


def _language(e):
    from . import auto
    r = read_json(paths.OUTPUT / str(e.get('project') or '-') / 'request.json', {}); return r.get('language') if r.get('language') in LANGS else auto.settings()['language']


def prompt(L, used):
    return f'''These Shorts did much better than the others on a YouTube channel of true stories and explainers (mostly Indian audience). For each one, plan the next part.
{chr(10).join(f'{i}. TITLE: {e.get("title", "")}{chr(10)}   ABOUT: {e.get("idea", "")}{chr(10)}   TOLD ALREADY: {_told(e) or "(not known, only the lines above)"}{chr(10)}   LANGUAGE OF "name": {LANGS[_language(e)][0]}' for i, e in enumerate(L))}
RULES
- The next part answers what a viewer asks at the end: what happened afterwards, who was really behind it, what was hidden, or the one true story closest to it. It is NOT the same story again and not a summary.
- One concrete person, place, event or thing; true, checkable, with enough known facts for a whole Short. If little is known about what came after, take the closest related true story instead of guessing. No rumours, no living politicians, no private people.
- Strong enough for somebody who never saw the first part.
- "idea": one specific, curious English sentence. "subject": exact English Wikipedia article title. "name": 2 to 5 words that hold both parts together.
- Made on this channel already, do not repeat: {'; '.join(i[:70] for i in used[-60:]) or 'nothing'}
Return ONLY JSON: {{"parts": [{{"n": 0, "idea": "...", "subject": "...", "name": "..."}}]}}'''


def _ask(L, stage='hits'):
    """-> {video id: proposal}"""
    from . import trending
    used = trending._used(); old = [i['idea'] for i in read_json(FILE, {}).get('ideas', {}).values()]

    def ok(d):
        out = {}
        for x in d.get('parts') or []:
            if isinstance(x, dict) and x.get('n') in range(len(L)) and not isinstance(x['n'], bool) and schema.clean(x.get('idea'), 200) and schema.clean(x.get('name'), 60):
                idea = schema.clean(x['idea'], 200); twin = next((u for u in [*used, *old, *(o['idea'] for o in out.values())] if trending.similar(idea, u)), None)
                if twin:
                    raise ValueError(f'"{idea}" is the same story as "{twin[:80]}": take another one')
                out[L[x['n']]['id']] = {'idea': idea, 'subject': schema.clean(x.get('subject'), 90), 'name': schema.clean(x['name'], 60), 'at': time.time()}
        if len(out) < len(L):
            raise ValueError(f'"parts" needs one entry with idea, subject and name for every one of the {len(L)} videos')
        return out
    return llm.complete_json(prompt(L, [*used, *old]), ok, fast='writer', stage=stage, repairs=2)


def refresh(force=False):
    """asks the AI for the hits that have no proposal yet. Never raises for a silent AI: what is wrong stands in 'problem'."""
    with _lock:
        d = read_json(FILE, {}); L = [e for e, s, n in best() if not (s and series.upcoming(s) is not None) and e['id'] not in d.get('ideas', {})] if wanted() else []
        if not L or not force and time.time() - d.get('at', 0) < AGAIN:
            return
        try:
            got, problem = _ask(L), ''; log(f'{len(got)} next parts planned for videos that did well', 'hits')
        except (llm.LLMError, KeyError, TypeError, ValueError) as e:
            got, problem = {}, 'The AI found no next part this time; it is asked again later.'; log(str(e)[:140], 'hits', 'warn')
        d = read_json(FILE, {}); d.update(at=time.time(), problem=problem, ideas={**d.get('ideas', {}), **got}); write_json(FILE, d)


def ready():
    """what can be made now: [{id, title, url, views, part, idea, format}]."""
    I = read_json(FILE, {}).get('ideas', {}); out = []
    for e, s, n in best():
        planned = s and n <= len(s['parts']); idea = s['parts'][n - 1]['idea'] if planned else I.get(e['id'], {}).get('idea')
        if idea:
            out.append({'id': e['id'], 'title': e.get('title', ''), 'url': e.get('url', ''), 'views': e.get('views') or 0, 'part': n, 'idea': idea, 'format': e.get('format'), 'planned': bool(planned)})
    return out


def change(vid, no=False):
    """no: never offer this one again. Otherwise another idea for it."""
    with _lock:
        d = read_json(FILE, {}); e = next((e for e, _, _ in best() if e['id'] == vid), None)
        if not e:
            raise ValueError('this proposal does not exist any more')
        if no:
            d['no'] = [*d.get('no', []), vid][-300:]
        else:
            try:
                d['ideas'] = {**d.get('ideas', {}), **_ask([e])}
            except llm.LLMError as x:
                raise ValueError('the AI found no other idea right now; try again in a while') from x
        write_json(FILE, d)


def make(vid, idea=None, auto=None, **own):
    """creates the project of the next part. -> its folder"""
    from . import pipeline
    with _lock:
        x = next((x for x in best() if x[0]['id'] == vid), None); d = read_json(FILE, {}); plan = d.get('ideas', {}).get(vid)
        if not x:
            raise ValueError('this proposal does not exist any more')
        e, s, n = x; mine = schema.clean(idea, 200); new = {'idea': mine or (plan or {}).get('idea', ''), 'subject': (plan or {}).get('subject', '') if not mine or plan and mine == plan['idea'] else '', 'teaser': '', 'say': '', 'project': ''}
        L = series.all_()
        if s and n <= len(s['parts']):                                          # the plan of the series has it already
            if mine and mine != s['parts'][n - 1]['idea']:
                series.change(s['id'], parts=[mine if i == n - 1 else p['idea'] for i, p in enumerate(s['parts'])])
            sid = s['id']
        elif not new['idea']:
            raise ValueError('write what the next part should be about')
        elif s:
            sid = s['id']; next(q for q in L if q['id'] == sid)['parts'].append(new); series._save(L)
        else:
            r = read_json(paths.OUTPUT / str(e.get('project') or '-') / 'request.json', {}); sid = sha(vid, time.time())[:8]; long = int(r.get('length') or 60)
            old = {'idea': e.get('idea') or e.get('title', ''), 'subject': '', 'teaser': '', 'say': '', 'project': e.get('project') or '', 'done': True, 'video': vid, 'url': e.get('url', '')}
            series._save([{'id': sid, 'name': (plan or {}).get('name') or schema.clean(e.get('title'), 40), 'format': e['format'], 'language': _language(e), 'length': min(pipeline.LENGTHS, key=lambda k: abs(k - long)), 'on': False, 'at': time.time(), 'parts': [old, new]}, *L][:40])
        p = series.start(sid, auto=auto, **{'mode': 'auto', **own}); d.get('ideas', {}).pop(vid, None)
        if auto:
            d['last'] = str(auto)
        write_json(FILE, d); return p


def today(day):
    """the best one for the daily mode, or None: at most one a day."""
    return next(iter(ready()), None) if wanted() and day and read_json(FILE, {}).get('last') != str(day) else None


def card():
    """for the Channel page."""
    return {'on': wanted(), 'average': round(average()), 'enough': len(_shorts()), 'need': ENOUGH, 'least': LEAST, 'problem': read_json(FILE, {}).get('problem', ''), 'ideas': ready() if wanted() else []}
