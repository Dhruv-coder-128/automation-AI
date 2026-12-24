"""Another title for long films that few people click. YouTube says that a new title or thumbnail can change how a video does, because viewers react to it
differently (support.google.com/youtube/answer/16559651). Two days after going online a film with few views gets three other titles from the AI, once;
nothing changes on YouTube until the user clicks one. Shorts are swiped, not clicked, so they are left out."""
import json, threading, time
from . import llm, paths, schema, series
from .director import LANGS
from .util import log, read_json, write_json

FILE = paths.DATA / 'titles.json'; _lock = threading.RLock()
WAIT, FEW, REST, SHOW, AGAIN = 48 * 3600, 50, 7 * 86400, 3, 6 * 3600         # when a film is judged; views that are few in any case; time a new title gets; films at a time; seconds until the AI is asked again


def wanted():
    from . import auto
    return auto.settings()['titles']


def slow():
    """long films online for two days with fewer than 50 views or less than half of what the others have."""
    from . import publish
    D = read_json(FILE, {}).get('films', {}); L = {e['id']: e for e in publish.history() if e.get('platform') == 'youtube' and e.get('id') and e.get('wide') and not e.get('gone')}
    old = [e for e in L.values() if time.time() - (e.get('at') or time.time()) > WAIT]; mean = sum(e.get('views') or 0 for e in old) / len(old) if len(old) > 3 else 0; out = []
    for e in sorted(old, key=lambda e: -(e.get('at') or 0)):
        d = D.get(e['id'], {})
        if (e.get('views') or 0) < max(FEW, mean / 2) and not d.get('no') and len(d.get('was', [])) < 2 and time.time() - d.get('set', 0) > REST:
            out.append(e)
    return out[:SHOW]


def _ask(e):
    p = paths.OUTPUT / str(e.get('project') or '-'); sb = read_json(p / 'storyboard.json', {}); r = read_json(p / 'request.json', {}); lang = sb.get('language') or r.get('language') or 'hinglish'; was = [e.get('title', ''), *read_json(FILE, {}).get('films', {}).get(e['id'], {}).get('was', [])]

    def ok(d):
        L = list(dict.fromkeys(schema.clean(x, 100) for x in d.get('titles') or [] if isinstance(x, str) and schema.clean(x, 100)))
        if len(L) < 3 or any(len(x) > 70 or len(x) < 12 or x.lower() in [w.lower() for w in was] for x in L[:3]):
            raise ValueError('"titles" needs three different new titles of 12 to 70 characters')
        return [series.title(x, r, lang) for x in L[:3]]
    return llm.complete_json(f'''A true story film on YouTube is shown to people, but few click it. Write three other titles in {LANGS.get(lang, LANGS["hinglish"])[0]}.
TITLES IT HAD: {' | '.join(was)}
ABOUT: {e.get('idea', '')}
NARRATION: {' '.join(s.get('line', '') for s in sb.get('shots', []))[:3000] or '(not known)'}
RULES
- 12 to 60 characters. The thing people know or search for stands in the first words. One concrete surprise that really is in the narration; the answer stays open.
- Three really different angles: the strangest fact, the person or the stake, the question everybody asks.
- Only what the narration says. No false promise, no capitals for whole words, no emoji, no hashtags.
Return ONLY JSON: {{"titles": ["...", "...", "..."]}}''', ok, fast='writer', stage='titles', repairs=2)


def _keep(vid, **kw):
    with _lock:
        d = read_json(FILE, {}); F = d.setdefault('films', {}); F[vid] = {**F.get(vid, {}), **kw}; write_json(FILE, d)


def refresh(force=False):
    if not wanted():
        return
    for e in slow():
        d = read_json(FILE, {}).get('films', {}).get(e['id'], {})
        if d.get('titles') or not force and time.time() - d.get('asked', 0) < AGAIN:
            continue
        try:
            _keep(e['id'], asked=time.time(), titles=_ask(e)); log('other titles written for a film few people click', 'titles')
        except (llm.LLMError, KeyError, TypeError, ValueError) as x:
            _keep(e['id'], asked=time.time()); log(str(x)[:140], 'titles', 'warn')


def dismiss(vid):
    _keep(vid, no=True, titles=[])


def use(vid, title):
    """the user chose this one: YouTube gets it, everything else about the video stays."""
    from . import publish, vault
    title = publish.clean(title, 100); e = next((e for e in publish.history() if e.get('id') == vid and e.get('platform') == 'youtube' and not e.get('gone')), None)
    if not e or len(title) < 5:
        raise ValueError('this video is not on YouTube any more' if not e else 'write a title first')
    if 'comments' not in ((vault.info('youtube') or {}).get('rights') or []):
        raise ValueError('YouTube needs one more permission for this: My channel, "Give the permission"')
    h = {'Authorization': 'Bearer ' + publish.token('youtube')}; items = publish.call(publish.NET['yt'] + f'/videos?part=snippet&id={vid}', headers=h).get('items') or []
    if not items:
        raise ValueError('YouTube does not find this video')
    s = items[0]['snippet']; new = {k: s[k] for k in ('description', 'tags', 'categoryId', 'defaultLanguage', 'defaultAudioLanguage') if s.get(k)}          # what is left out would be deleted
    publish.call(publish.NET['yt'] + '/videos?part=snippet', json.dumps({'id': vid, 'snippet': {'categoryId': '27', **new, 'title': title}}, ensure_ascii=False).encode(), {**h, 'Content-Type': 'application/json; charset=UTF-8'}, 'PUT')
    write_json(publish.HISTORY, [{**x, 'title': title} if x.get('id') == vid else x for x in publish.history()]); d = read_json(FILE, {}).get('films', {}).get(vid, {})
    _keep(vid, set=time.time(), titles=[], was=[*d.get('was', []), e.get('title', '')], views=e.get('views') or 0); log(f'new title on YouTube: {title}', 'titles')


def card():
    D = read_json(FILE, {}).get('films', {})
    return {'on': wanted(), 'films': [{'id': e['id'], 'title': e.get('title', ''), 'url': e.get('url', ''), 'views': e.get('views') or 0, 'titles': D[e['id']]['titles']} for e in slow() if D.get(e['id'], {}).get('titles')] if wanted() else []}
