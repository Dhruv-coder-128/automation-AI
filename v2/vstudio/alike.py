"""More like the videos that did well: new topics with the same pull as the best Shorts of this channel, as many as wanted and never the same story again.
(hits.py makes the NEXT PART of such a video; this finds its brothers.) Asked rarely (a dozen topics wait at a time) but from the best storyteller: small models wrote textbook lines and wrong facts here. Every topic needs its Wikipedia article. The ideas wait in data/alike.json."""
import datetime, re, threading, time
from . import formats, llm, media, paths, schema, trending
from .util import log, read_json, write_json

FILE = paths.DATA / 'alike.json'; _lock = threading.RLock()
LEAST, STARS, EACH, DAYS, KEEP, ASKS = 100, 3, 6, 45, 14, 4             # views a model video has at least; how many models; topics for each; how old a model may be; days a topic waits; questions a day


def wanted():
    from . import auto
    return auto.settings()['alike']


def stars():
    """the best Shorts: many views count, and so does having got them quickly. One of a series is enough."""
    from . import hits
    now, out = time.time(), []
    heat = lambda e: (e.get('views') or 0) / (max(0.0, (now - (e.get('at') or now)) / 86400) + 2) ** .5
    for e in sorted(hits._shorts(), key=heat, reverse=True):
        if (e.get('views') or 0) < LEAST or now - (e.get('at') or 0) > DAYS * 86400 or e.get('format') not in formats.TRUE or e.get('format') in formats.SHORT_ONLY or any(trending.similar(e.get('idea') or e.get('title', ''), o.get('idea') or o.get('title', '')) for o in out):
            continue
        out.append(e)
        if len(out) >= STARS:
            break
    return out


def prompt(L, used):
    return f'''These Shorts did best on a YouTube channel of true explainers and stories (mostly Indian audience). Find {EACH} NEW topics for EACH of them that pull the same people for the same reason.
{chr(10).join(f'{i}. "{e.get("title", "")}" ({e.get("views", 0)} views, kind: {formats.FORMATS[e["format"]]["label"]}). About: {(e.get("idea") or "")[:200]}' for i, e in enumerate(L))}
FIRST understand why strangers stopped (for example: a tiny place on which something huge depends; an everyday thing that turns out to be impossible; a man against a mountain). Then look for other true things in the world with exactly that pull.
{trending.NEAR}
RULES
- Another place, person or thing every time (for a map: another place in India or at its borders, or a foreign one on which something in every Indian home depends): not the next part, not the same story from another side, no two topics about the same subject.
- True and checkable, with an English Wikipedia article and enough known facts for a minute. Never build on a claim that is only half true. No rumours, no living politicians, no party politics, nobody private; borders and wars as history and geography, without taking sides.
- Something can be SEEN in it, and there is one answer nobody guesses.
- "idea": a question that starts with Why, How or What, at most 16 words, with the name of the place, person or thing and the one odd detail that makes a stranger stop. Good: "Why does a train to Kashmir have to cross a bridge higher than the Eiffel Tower". Bad: "The Strait of Malacca is the only chokepoint between two oceans" (a lesson, and not even true). "only", "first", "biggest" stand there when it is certain, never otherwise. No school-book topics (how a dam, a cell or a solar panel works).
- "subject": exact English Wikipedia article title about that very thing; its name also stands in the idea. "n": the number of the Short it belongs to.
- Made already, do not repeat or resemble: {'; '.join(i[:70] for i in used[-90:]) or 'nothing'}
Return ONLY JSON: {{"ideas": [{{"n": 0, "idea": "...", "subject": "...", "near": 9}}]}}'''


def _open(d=None):
    """what still waits: young enough, not made, not turned down."""
    d = read_json(FILE, {}) if d is None else d; old = (datetime.date.today() - datetime.timedelta(days=KEEP)).isoformat(); used, T = trending._used(), trending.subjects()
    return [i for i in d.get('ideas', []) if i['day'] >= old and not i.get('no') and trending.near(i) and not trending.taken(i, used, T)]


def _real(L):
    """only topics whose article exists and is about the thing the idea names. Without a connection nothing is thrown away."""
    words = lambda t: {w[:5] for w in re.findall(r'[a-z]{4,}', _plain(t))}
    L = [i for i in L if i['subject'] and words(i['subject']) & words(i['idea'])]
    try:
        q = media._wiki('en.wikipedia.org', titles='|'.join(dict.fromkeys(i['subject'] for i in L[:40])), redirects=1, prop='info') if L else {}
    except Exception:  # noqa: BLE001 - offline
        return L
    if not q.get('pages'):
        return L
    to = {x['from']: x['to'] for k in ('normalized', 'redirects') for x in q.get(k, [])}; good = {p['title'] for p in q['pages'].values() if 'missing' not in p}
    end = lambda t: to.get(to.get(t, t), to.get(t, t))
    return [i for i in L if end(i['subject']) in good]


def _plain(t):
    import unicodedata
    return unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()


def fill(force=False):
    """asks for new topics when there are too few. -> how many came. Raises ValueError with a sentence for the page."""
    with _lock:
        d = read_json(FILE, {}); today = datetime.date.today().isoformat(); L = stars(); have = _open(d); need = [e for e in L if sum(i['of'] == e['id'] for i in have) < 2] if not force else L
        if not L or not need:
            return 0
        asks = d['asks'][1] if (d.get('asks') or [''])[0] == today else 0
        if asks >= ASKS:
            raise ValueError('That is enough searching for today. More topics come tomorrow.')
        d['asks'] = [today, asks + 1]; write_json(FILE, d); used = [*trending._used(), *(i['idea'] for i in d.get('ideas', []))]

        def ok(r):
            out = [x for x in r.get('ideas') or [] if isinstance(x, dict) and x.get('n') in range(len(need)) and not isinstance(x['n'], bool) and schema.clean(x.get('idea'), 200)]
            out = [x for x in out if trending.near(x)]
            if len(out) < min(4, 2 * len(need)):
                raise ValueError(f'"ideas" needs {EACH} entries with n, idea, subject and near (7 or more) for each of the {len(need)} Shorts')
            return out
        try:
            got = llm.complete_json(prompt(need, used), ok, fast='writer', stage='alike', repairs=1)
        except llm.LLMError as e:
            raise ValueError('No new topics right now. Try again in a few minutes.') from e
        new = _real(trending.fresh([{'idea': schema.clean(x['idea'], 200), 'subject': schema.clean(x.get('subject'), 90), 'format': need[x['n']]['format'], 'of': need[x['n']]['id'], 'day': today, 'near': x['near']} for x in got], used))
        d = read_json(FILE, {}); d['ideas'] = [*d.get('ideas', []), *new][-300:]; write_json(FILE, d); log(f'{len(new)} topics like the best videos', 'alike'); return len(new)


def more(vid):
    """the topics shown for this video are not wanted: they never come back."""
    with _lock:
        d = read_json(FILE, {}); shown = {i['idea'] for i in [i for i in _open(d) if i['of'] == vid][:EACH]}
        for i in d.get('ideas', []):
            if i['idea'] in shown:
                i['no'] = True
        write_json(FILE, d)


def card():
    """for the start page: the best videos, each with its topics."""
    L = stars(); have = _open() if L else []
    G = [{'id': e['id'], 'title': e.get('title', ''), 'views': e.get('views') or 0, 'format': e['format'], 'ideas': [{k: i[k] for k in ('idea', 'subject', 'format')} for i in have if i['of'] == e['id']][:EACH]} for e in L]
    return {'stars': G, 'low': any(len(g['ideas']) < 2 for g in G)}


def take(n, only=(), used=()):
    """topics for the daily videos: one for each of the best videos in turn."""
    if n <= 0:
        return []
    only = tuple(only)
    pick = lambda: [i for i in _open() if (not only or i['format'] in only) and not any(trending.similar(i['idea'], u) for u in used)]
    have = pick(); L = [e for e in stars() if not only or e['format'] in only]
    if L and len(have) < n:
        try:
            fill(); have = pick()
        except ValueError as e:
            log(str(e), 'alike', 'warn')
    out = []
    for e in L * n:
        i = next((i for i in have if i['of'] == e['id'] and i not in out), None)
        if i and len(out) < n:
            out.append(i)
    return [{'idea': i['idea'], 'subject': i['subject'], 'format': i['format'], 'style': formats.FORMATS[i['format']]['style'], 'why': 'like a video that did well', 'like': i['of']} for i in out]
