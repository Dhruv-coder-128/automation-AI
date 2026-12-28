"""The mascot's own series: a cartoon in which he is always the hero, one new episode every week (or as often as the user likes). It is an ordinary series
(series.py) that never ends: the AI plans four episodes at a time, each a story of its own, and the user can change every idea before it is made.
data/show.json holds the choices of the user; it is off until he switches it on."""
import datetime, threading, time
from . import llm, mascot, paths, schema, series, toon
from .director import LANGS
from .util import read_json, sha, write_json

FILE = paths.DATA / 'show.json'; _lock = threading.RLock()
EVERY = {'week': 7, 'twice': 3, 'day': 1}
FOUR = 4


def settings():
    from . import pipeline
    d = read_json(FILE, {}); return {'on': d.get('on') is True, 'every': d.get('every') if d.get('every') in EVERY else 'week', 'day': d['day'] if d.get('day') in range(7) else 6, 'tone': d.get('tone') if d.get('tone') in toon.TONES else '',
                                     'art': d.get('art') if d.get('art') in toon.ARTS else '', 'language': d.get('language') if d.get('language') in LANGS else 'hinglish', 'length': d.get('length') if d.get('length') in pipeline.LENGTHS else 60,
                                     'wish': str(d.get('wish') or '')[:200], 'last': str(d.get('last') or ''), 'series': str(d.get('series') or '')}


def save(d, today=None):
    from . import pipeline
    with _lock:
        s = settings(); was = s['on']
        s.update({k: d[k] for k, L in (('every', EVERY), ('language', LANGS)) if d.get(k) in L}); s.update({k: d[k] for k, L in (('tone', toon.TONES), ('art', toon.ARTS)) if d.get(k) in L or d.get(k) == ''})
        if str(d.get('length')).isdigit() and int(d['length']) in pipeline.LENGTHS:
            s['length'] = int(d['length'])
        if str(d.get('day')).isdigit() and int(d['day']) in range(7):
            s['day'] = int(d['day'])
        if 'wish' in d:
            s['wish'] = schema.clean(d['wish'], 200)
        if isinstance(d.get('on'), bool):
            s['on'] = d['on']
        if s['on'] and not was and not s['last']:                     # counted from yesterday: a series switched on on its own day begins today
            s['last'] = ((today or datetime.date.today()) - datetime.timedelta(days=1)).isoformat()
        write_json(FILE, s); return card()


def current():
    """the series of the mascot as he is now, or None: another hero gets a series of his own."""
    s, c = settings(), mascot.settings()['character']; x = next((x for x in series.all_() if x['id'] == s['series']), None)
    return x if x and x.get('hero') == c.get('name') else None


def plan():
    """four new episodes at the end of the series. One small request to the AI for four videos."""
    s, c = settings(), mascot.settings()['character']; old = current(); lang = LANGS[s['language']][0]; past = [p['idea'] for p in (old or {}).get('parts', [])]
    ask = f'''Plan the next {FOUR} episodes of a cartoon series for YouTube Shorts ({s['length']} seconds each, mostly Indian viewers). The hero is always {c['name']}: {json_(c)}
{'KIND OF STORY: ' + toon.TONES[s['tone']][1] if s['tone'] else 'The kind of story changes from episode to episode: funny, clever, a little spooky, touching.'}
{'WHAT THE CREATOR WANTS: ' + s['wish'] if s['wish'] else ''}
- "name": 2 to 5 words in {lang}, with the name of the hero in it. {'Keep: ' + old['name'] if old else ''}
- Every episode is a complete little story for somebody who has seen no other one: {c['name']} wants something small, his own habit makes it worse and worse, and the end surprises. The trouble comes out of his nature, never out of chance.
- The first second of every episode is a picture nobody expects ({c['name']} is already in the middle of the trouble).
- Everyday things every Indian child and parent knows. No real person, no known cartoon character, no religion, nobody is humiliated.
- Already told, do not repeat place, trouble or trick: {'; '.join(past[-24:]) or 'nothing yet'}
Return ONLY JSON: {{"name": "...", "episodes": ["one specific English sentence of 15 to 30 words: what he wants, what goes wrong, how it turns"]}}'''

    def ok(d):
        from . import trending
        L = [t for t in (schema.clean(x.get('idea') if isinstance(x, dict) else x, 200) for x in d.get('episodes') or []) if len(t.split()) >= 6]; new = [t for i, t in enumerate(L) if not any(trending.similar(t, o) for o in [*past, *L[:i]])]
        if len(new) < FOUR or not schema.clean(d.get('name'), 60):
            raise ValueError(f'"name" and {FOUR} episodes that are really different from each other and from the old ones are needed')
        return schema.clean(d['name'], 60), new[:FOUR]
    name, ideas = llm.complete_json(ask, ok, fast='writer', stage='series', repairs=2); parts = [{'idea': t, 'subject': '', 'teaser': '', 'say': '', 'project': ''} for t in ideas]
    with _lock, series._lock:
        L = series.all_(); x = next((x for x in L if old and x['id'] == old['id']), None)
        if x:
            x['parts'] += parts
        else:
            x = {'id': sha(name, time.time())[:8], 'name': name, 'format': 'cartoon', 'on': False, 'at': time.time(), 'show': True, 'hero': c['name'], 'language': s['language'], 'length': s['length'], 'parts': parts}; L.insert(0, x)
        series._save(L[:40]); write_json(FILE, {**settings(), 'series': x['id']})
    return card()


def json_(c):
    return ', '.join(f'{k} {c[k]}' for k in ('kind', 'age', 'gender', 'nature') if c.get(k))


def make(auto=None, day=None, **own):
    """the next episode. -> its folder"""
    x = current()
    if not x or series.upcoming(x) is None:
        plan(); x = current()
    s = settings(); hero = mascot.settings()['character']
    with _lock, series._lock:
        L = series.all_(); y = next(q for q in L if q['id'] == x['id']); y.update(language=s['language'], length=s['length'], toon=toon.wishes({'cast': [hero], 'tone': s['tone'], 'art': s['art']})); series._save(L)
    p = series.start(x['id'], auto=auto, **{'mode': 'auto', **own}); write_json(FILE, {**settings(), 'last': str(day or datetime.date.today().isoformat())}); return p


def due(day):
    """is an episode due on this day? A day on which the PC was off is made up for."""
    s = settings()
    if not s['on'] or not s['last']:
        return False
    d, last = datetime.date.fromisoformat(str(day)), datetime.date.fromisoformat(s['last'])
    return last < d - datetime.timedelta(days=(d.weekday() - s['day']) % 7) if s['every'] == 'week' else (d - last).days >= EVERY[s['every']]


def today(day):
    """for the daily mode: what it needs to know of the episode of today, or None."""
    return {'id': 'show', 'name': (current() or {}).get('name') or mascot.settings()['character']['name'], 'show': True} if day and due(day) else None


def card():
    """for the page."""
    x = current(); n = series.upcoming(x) if x else None; s = settings()
    return {**s, 'tones': {k: v[0] for k, v in toon.TONES.items()}, 'arts': toon.ARTS, 'id': x['id'] if x else '', 'name': x['name'] if x else '', 'next': n + 1 if n is not None else len(x['parts']) + 1 if x else 1,
            'parts': [{'idea': p['idea'], 'project': p['project'] if (paths.OUTPUT / (p.get('project') or '-') / 'request.json').exists() else '', 'made': series.made(p)} for p in x['parts']] if x else []}
