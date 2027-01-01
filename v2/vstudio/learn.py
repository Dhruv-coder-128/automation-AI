"""What the viewers of this channel really do, read from YouTube's own statistics (free, read-only): how much of each video is watched, at which sentence
people leave, what brings subscribers. Plain arithmetic, no AI: a lesson is only drawn when enough people have watched. The lessons go into the next
stories and topics (brief, ideas) and onto the Channel page."""
import datetime, time, urllib.parse
from . import formats, paths, vault
from .util import log, read_json, write_json

FILE = paths.DATA / 'learn.json'


def enable_link():
    """straight to the switch of exactly the Google project this app is connected with: the number at the beginning of the Client ID."""
    n = str(vault.secret('youtube').get('client') or '').split('-')[0]
    return 'https://console.developers.google.com/apis/api/youtubeanalytics.googleapis.com/overview?project=' + n if n.isdigit() else 'https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com'


EVERY, VIEWS, VIDEOS = 20 * 3600, 100, 3               # how often; how many views make a video count; how many such videos make a lesson
NUMBERS = ('views', 'engagedViews', 'averageViewDuration', 'averageViewPercentage', 'subscribersGained', 'likes', 'comments')
SIZES = ((40, 'under 40 seconds'), (75, '45 to 75 seconds'), (180, '90 seconds to 3 minutes'), (10 ** 6, 'long films'))


def stay(v):
    """how many of the people to whom a Short was shown did not swipe it away at once: YouTube counts every start as a view, but only these as engaged. None for long films."""
    return round(min(1.0, v['engagedViews'] / v['views']), 3) if v.get('views') and v.get('engagedViews') and (v.get('seconds') or 999) <= 183 else None


def wanted():
    from . import auto
    return auto.settings()['learn']


def _ask(**q):
    from . import publish
    r = publish.call(publish.NET['yta'] + '/reports?' + urllib.parse.urlencode({'ids': 'channel==MINE', 'endDate': datetime.date.today().isoformat(), **q}), headers={'Authorization': 'Bearer ' + publish.token('youtube')})
    names = [c['name'] for c in r.get('columnHeaders', [])]; return [dict(zip(names, row)) for row in r.get('rows') or []]


def refresh(force=False):
    """asks YouTube for the numbers of the last fifty videos. Never raises: what is wrong stands in 'problem'."""
    from . import publish
    d = read_json(FILE, {})
    if not vault.ready('youtube') or not wanted() or not force and time.time() - d.get('at', 0) < (3600 if d.get('enable') else EVERY):
        return d
    d.update(at=time.time(), problem='', enable=False); H = [e for e in publish.history() if e.get('platform') == 'youtube' and e.get('id')][-50:]; V = d.get('videos', {})
    try:
        if H:
            start = datetime.date.fromtimestamp(min(e.get('at') or time.time() for e in H) - 86400).isoformat(); q = {'startDate': start, 'dimensions': 'video', 'filters': 'video==' + ','.join(e['id'] for e in H), 'maxResults': 50, 'sort': '-views'}
            try:
                rows = _ask(metrics=','.join(NUMBERS), **q)
            except publish.PostError as e:
                if e.code != 400:
                    raise
                rows = _ask(metrics=','.join(n for n in NUMBERS if n != 'engagedViews'), **q)
            by = {r['video']: r for r in rows}
            for e in H:
                p = paths.OUTPUT / str(e.get('project') or '-'); old = V.get(e['id'], {}); r = by.get(e['id'], {}); sb = read_json(p / 'storyboard.json', {}) if e.get('project') else {}
                V[e['id']] = {**old, 'title': e.get('title', ''), 'format': e.get('format') or old.get('format', ''), 'seconds': (read_json(p / 'final.json', {}) or {}).get('duration') or old.get('seconds') or 0, 'first': (sb.get('shots') or [{}])[0].get('line') or old.get('first', ''), 'way': (sb.get('opening') or {}).get('way') or old.get('way', ''), **{k: r.get(k, old.get(k, 0)) for k in NUMBERS}}
            for e in sorted(H, key=lambda e: -V[e['id']]['views'])[:12]:
                v = V[e['id']]
                if v['views'] >= VIEWS and (time.time() - v.get('curve_at', 0) > 3 * 86400 or v['views'] > 1.5 * v.get('curve_views', 0) or 'ten' not in v):
                    c = _ask(startDate=start, metrics='audienceWatchRatio', dimensions='elapsedVideoTimeRatio', filters='video==' + e['id']); v.update(curve_at=time.time(), curve_views=v['views'])
                    if len(c) > 20:
                        v.update(watched(sorted((r['elapsedVideoTimeRatio'], r['audienceWatchRatio']) for r in c), v['seconds'], *story_of(paths.OUTPUT / str(e.get('project') or '-'))))
            for e in sorted((e for e in H if not e.get('wide') and time.time() - (e.get('at') or 0) > 4 * 86400), key=lambda e: -V[e['id']]['views'])[:8]:
                v = V[e['id']]
                if v['views'] >= VIEWS and 'day' not in v:                       # how much of it came on the first two days
                    R = _ask(startDate=start, metrics='views', dimensions='day', filters='video==' + e['id'], sort='day'); n = sum(r['views'] for r in R); L = [r['views'] for r in R if r['views']]
                    v.update(day=round(sum(L[:2]) / n, 3) if n else 0)
            for e in H:                                                         # does a card of its own stand at the end?
                p = paths.OUTPUT / str(e.get('project') or '-'); S = (read_json(p / 'storyboard.json', {}) or {}).get('shots') or []
                if S:
                    V[e['id']]['card'] = (S[-1].get('scene') or {}).get('type') == 'outro'
        d['videos'] = V; d['lessons'] = lessons(list(V.values()))
    except publish.PostError as e:
        d['enable'] = e.reason == 'accessNotConfigured'; d['problem'] = 'The statistics are not switched on in your Google project yet.' if d['enable'] else str(e)
    except (KeyError, ValueError, TypeError, OSError) as e:
        d['problem'] = f'YouTube answered in an unexpected way ({type(e).__name__})'
    write_json(FILE, d); log('statistics of the channel read' if not d['problem'] else d['problem'], 'learn'); return d


def story_of(p):
    """[(start, end, line, kind of scene)] of a video that is still on this PC."""
    sb, tl = read_json(p / 'storyboard.json', {}), read_json(p / 'timeline.json', {}); at = {t['id']: t for t in tl.get('shots', [])}
    return ([(at[s['id']]['start'], at[s['id']]['start'] + at[s['id']]['dur'], s['line'], (s.get('scene') or {}).get('type', '')) for s in sb.get('shots', []) if s['id'] in at],)


def watched(curve, seconds, shots=()):
    """curve: [(part of the video, how many are watching)] -> how many stay past the third second, and the places where most people go."""
    if not seconds:
        return {}
    at = lambda t: min(curve, key=lambda c: abs(c[0] * seconds - t))[1]; end = seconds * .9; out = {'hold': round(at(3), 3), 'half': round(at(seconds / 2), 3), 'ten': round(at(10) / (at(3) or 1), 3), 'again': round(at(.5), 3), 'last': round(at(seconds - .6) / (at(seconds - 5.5) or 1), 3), 'drops': []}; step = max(3.0, seconds / 40); falls = []; t = 3.0
    while t + step <= end:
        falls.append((round(at(t) - at(t + step), 3), t)); t += step
    for fall, t in sorted(falls, reverse=True)[:2]:
        if fall >= .04:
            s = next((s for s in shots if s[0] <= t + step / 2 < s[1]), None); out['drops'].append({'at': round(t, 1), 'fall': fall, **({'line': s[2], 'scene': s[3]} if s else {})})
    return out


def lessons(V):
    """sentences for people and for the story writer, each from at least three videos that were really watched."""
    V = [v for v in V if v.get('views', 0) >= VIEWS]; out = []
    if len(V) < VIDEOS:
        return []
    mean = lambda L: sum(v['averageViewPercentage'] * v['views'] for v in L) / max(1, sum(v['views'] for v in L)); whole = mean(V)
    def groups(key, what):
        G = {}
        for v in V:
            G.setdefault(key(v), []).append(v)
        R = sorted(((mean(L), k, len(L)) for k, L in G.items() if k and len(L) >= 2), reverse=True)
        if len(R) > 1 and R[0][0] >= 1.15 * R[-1][0]:
            out.append({'kind': what, 'best': R[0][1], 'worst': R[-1][1], 'text': f'{R[0][1]}: {R[0][0]:.0f}% of the video is watched. {R[-1][1]}: {R[-1][0]:.0f}%.'})
    groups(lambda v: formats.FORMATS.get(v['format'], {}).get('label', ''), 'format'); groups(lambda v: next(n for m, n in SIZES if v['seconds'] <= m) if v.get('seconds') else '', 'length')
    H = sorted((v for v in V if stay(v) and v.get('first')), key=lambda v: -stay(v))
    if len(H) >= VIDEOS:
        out.append({'kind': 'stay', 'text': f'{sum(v["engagedViews"] for v in H) / sum(v["views"] for v in H) * 100:.0f}% of the people who were shown a Short stayed after the first moment, the others swiped on. This number decides how far YouTube spreads it.'})
        if stay(H[0]) - stay(H[-1]) >= .05:
            out.append({'kind': 'opening', 'best': H[0]['first'], 'worst': H[-1]['first'], 'text': f'"{H[0]["first"]}" kept {stay(H[0]) * 100:.0f}% of them, "{H[-1]["first"]}" only {stay(H[-1]) * 100:.0f}%.'})
        from .opening import WAYS
        G = sorted(((sum(stay(v) for v in L) / len(L), k) for k in WAYS if len(L := [v for v in H if v.get('way') == k]) >= 2), reverse=True)
        if len(G) > 1 and G[0][0] - G[-1][0] >= .04:
            out.append({'kind': 'way', 'best': WAYS[G[0][1]], 'worst': WAYS[G[-1][1]], 'text': f'Best way to begin so far: {WAYS[G[0][1]]} ({G[0][0] * 100:.0f}% stay). Weakest: {WAYS[G[-1][1]]} ({G[-1][0] * 100:.0f}%).'})
    S = sorted((v for v in V if v.get('subscribersGained')), key=lambda v: -v['subscribersGained'] / v['views'])
    if S and sum(v['subscribersGained'] for v in V) >= 5:
        out.append({'kind': 'subscribers', 'best': S[0]['title'], 'text': f'"{S[0]["title"]}" brought the most subscribers for its views ({S[0]["subscribersGained"]} from {S[0]["views"]}).'})
    D = sorted(({**x, 'title': v['title']} for v in V for x in v.get('drops', []) if x.get('line')), key=lambda x: -x['fall'])[:4]
    if D:
        out.append({'kind': 'exits', 'lines': [x['line'] for x in D], 'text': 'People left at: ' + '; '.join(f'"{x["line"]}" ({x["fall"] * 100:.0f}% of the viewers)' for x in D) + '.'})
    out.append({'kind': 'all', 'text': f'On average {whole:.0f}% of a video is watched ({len(V)} videos with {VIEWS} views or more).'}); return out


def why():
    """why Shorts stop: [(what was measured, what the app does about it)], the clearest first. Only from numbers of this channel."""
    from . import hits
    V = [v for v in read_json(FILE, {}).get('videos', {}).values() if v.get('views', 0) >= VIEWS and 0 < (v.get('seconds') or 999) <= 183]; out = []; mid = lambda L: sorted(L)[len(L) // 2]
    if len(V) < VIDEOS:
        return out
    if len(L := [v['day'] for v in V if v.get('day')]) >= VIDEOS:
        out.append([f'{mid(L) * 100:.0f}% of all views come in the first two days. YouTube shows a new Short to one group of strangers; it goes on to the next group only when enough of them stay.', 'So everything below is about making that first group stay.'])
    if len(L := [stay(v) for v in V if stay(v)]) >= VIDEOS:
        out.append([f'{100 - mid(L) * 100:.0f} of 100 people swipe the Short away at once.', 'Every story is written with a topic most people in India know already, and with a first picture and sentence that show something impossible.'])
    if len(L := [v['ten'] for v in V if v.get('ten')]) >= VIDEOS:
        out.append([f'Of those who stay, {100 - min(1, mid(L)) * 100:.0f} of 100 leave between second 3 and second 10.', 'Sentences 2 and 3 are short now and go on with the moment of the first one: no background, no year, no place first.'])
    a, b = [v['last'] for v in V if v.get('last') and v.get('card')], [v['last'] for v in V if v.get('last') and v.get('card') is False]
    if len(a) >= VIDEOS and len(b) >= 2 and mid(b) > mid(a) + .1:
        r = [v['again'] for v in V if v.get('again') and v.get('card') is False]; s = [v['again'] for v in V if v.get('again') and v.get('card')]
        out.append([f'When the outro card came, {100 - min(1, mid(a)) * 100:.0f} of 100 remaining viewers left; in Shorts without it only {100 - min(1, mid(b)) * 100:.0f}.' + (f' Those without it were also played again more often ({mid(r):.2f} against {mid(s):.2f} starts per viewer).' if r and s and mid(r) > mid(s) + .05 else ''), 'New Shorts sign on their last picture and run straight into their beginning again.'])
    H = [e for e in sorted(hits._shorts(), key=lambda e: e.get('at') or 0) if time.time() - (e.get('at') or 0) > 86400 and (e.get('views') or 0) > 0]
    if len(H) >= 9:
        new, old = H[-4:], H[:-4]; n, o = (sum(e['views'] for e in L) / len(L) for L in (new, old))
        out.append([f'The last {len(new)} Shorts (older than a day) have {n:,.0f} views on average, the {len(old)} before them {o:,.0f}.', 'Good, the changes work: keep going.' if n > 1.2 * o else 'Watch this line: it shows whether the changes work.'])
    return out


def brief(fmt=''):
    """for the story writer. '' while too little is known."""
    L = {x['kind']: x for x in read_json(FILE, {}).get('lessons') or []} if wanted() else {}; out = []
    if x := L.get('opening'):
        out.append(f'- Most viewers stayed after the opening "{x["best"]}"; most swiped away at "{x["worst"]}". Learn what the first one does (subject, tension, shortness), never copy it.')
    if x := L.get('way'):
        out.append(f'- Openings of this kind kept the most viewers here: {x["best"]}. The fewest: {x["worst"]}. Prefer the first when the story allows it.')
    if x := L.get('exits'):
        out.append('- They left at sentences like: ' + '; '.join(f'"{t}"' for t in x['lines']) + '. Avoid what these have in common (slow, abstract, explaining what was already clear).')
    return 'WHAT THE VIEWERS OF THIS CHANNEL DID (from its real statistics)\n' + '\n'.join(out) if out else ''


def ideas():
    """for the topic search."""
    L = [x for x in read_json(FILE, {}).get('lessons') or [] if x['kind'] in ('format', 'subscribers', 'opening')] if wanted() else []
    return 'MEASURED: ' + ' '.join(x['text'] for x in L) if L else ''


def card():
    """for the Channel page."""
    d = read_json(FILE, {}); V = d.get('videos', {}); n = sum(v.get('views', 0) >= VIEWS for v in V.values())
    return {'on': wanted(), 'at': d.get('at', 0), 'problem': d.get('problem', ''), 'enable': enable_link() if d.get('enable') else '', 'lessons': [x['text'] for x in d.get('lessons') or []], 'enough': n, 'need': VIDEOS, 'views': VIEWS,
            'why': why(), 'videos': [{**{k: v.get(k) for k in ('title', 'views', 'averageViewPercentage', 'subscribersGained', 'drops')}, 'stay': stay(v)} for v in sorted(V.values(), key=lambda v: -v.get('views', 0))[:8]]}
