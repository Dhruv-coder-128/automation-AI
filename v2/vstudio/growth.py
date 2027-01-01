"""Two small things for My channel. They ask no AI and cost no limit.

The phone test: videos are watched like on a phone, one below the other, by somebody who swipes when he is bored. The page sends how long he stayed
(project/swipes.json); whoever leaves within three seconds says that the beginning is weak, while the second opening can still be put in.

How the channel grows: one number a day is kept (data/growth.json), so a week can be compared with the week before; records and round numbers are
celebrated once. Nothing here is a promise: the pace is what the last days were, written out."""
import datetime, time
from . import paths, publish, vault
from .util import read_json, write_json

FILE, FEED, EARLY = paths.DATA / 'growth.json', 8, 3.0
STEPS = {'short': (500, 1000, 1500, 2000, 3000, 5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000, 10000000), 'subs': (10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 100000),
         'all': (1000, 5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000, 10000000), 'posts': (5, 10, 25, 50, 100, 250, 500, 1000)}
SAY = {'short': 'views on one Short', 'subs': 'subscribers', 'all': 'views on the whole channel', 'posts': 'videos online'}


# ---------------------------------------------------------------- the phone test
def _made(p):
    f = paths.final(p); return f.stat().st_mtime if f.exists() else 0


def tested(p):
    """-> {'n': how often watched, 'gone': how many left in the first seconds, 'stay': the middle one, in seconds} or None"""
    s = sorted(x['sec'] for x in read_json(p / 'swipes.json', []) if isinstance(x, dict) and 'sec' in x and x.get('of') == _made(p))           # a video that was built anew is judged anew
    return {'n': len(s), 'gone': sum(x < EARLY for x in s), 'stay': round(s[len(s) // 2], 1)} if s else None


def feed():
    """the Shorts of the test: what waits for a yes first, then the newest others, up to eight."""
    from . import auto, opening
    L = [p for p in sorted(paths.OUTPUT.glob('*/'), key=lambda p: p.name, reverse=True) if not paths.is_wide(p) and auto.finished(p)]
    L.sort(key=lambda p: auto.choice(p).get('state') != 'waiting'); out = []
    for p in L[:FEED]:
        f = paths.final(p); sb = read_json(p / 'storyboard.json', {}); o = opening.about(p, sb)
        out.append({'id': p.name, 'title': sb.get('yt_title') or sb.get('title') or p.name, 'file': f.name, 'mtime': f.stat().st_mtime, 'secs': read_json(p / 'final.json', {}).get('duration'), 'other': bool(o and not o.get('online')), 'waiting': auto.choice(p).get('state') == 'waiting', 'test': tested(p)})
    return out


def swiped(p, sec):
    sec = float(sec)
    if not 0 <= sec < 7200:
        raise ValueError('this is not a time')
    made = _made(p)
    write_json(p / 'swipes.json', [*[x for x in read_json(p / 'swipes.json', []) if x.get('of') == made], {'sec': round(sec, 1), 'at': time.time(), 'of': made}][-60:]); return tested(p)


# ---------------------------------------------------------------- the channel
def _shorts(H):
    return [e for e in H if e.get('platform') == 'youtube' and not e.get('gone')]


def _now(H):
    y = vault.info('youtube') or {}; L = _shorts(H)
    return {'subs': int(y.get('followers') or 0), 'all': sum(int(e.get('views') or 0) for e in L), 'short': max([int(e.get('views') or 0) for e in L if not e.get('wide')], default=0), 'posts': len({e.get('project') for e in L}), 'ig': int((vault.info('instagram') or {}).get('followers') or 0)}


def note():
    """after the numbers were read: today's line, and what was reached for the first time. The very first look celebrates nothing."""
    if not vault.info('youtube'):
        return
    d = read_json(FILE, {}); n = _now(publish.history()); first = 'won' not in d; won = d.get('won', {}); now = time.time()
    for k, steps in STEPS.items():
        for s in steps:
            if n[k] >= s and f'{k}{s}' not in won:
                won[f'{k}{s}'] = 0 if first else now
    write_json(FILE, {'days': dict(sorted({**d.get('days', {}), datetime.date.today().isoformat(): n}.items())[-400:]), 'won': won})


refresh = note


def streak(H, today=None):
    """days in a row with a video online; today may still come."""
    today = today or datetime.date.today(); D = {datetime.date.fromtimestamp(e['at']) for e in _shorts(H) if e.get('at')}; d = today if today in D else today - datetime.timedelta(1); n = 0
    while d in D:
        n += 1; d -= datetime.timedelta(1)
    return n, today in D


def card():
    from . import auto
    if not auto.settings().get('board', True) or not vault.info('youtube'):
        return None
    H = publish.history(); n = _now(H)
    if not n['posts']:
        return None
    d = read_json(FILE, {}); days = d.get('days', {}); today = datetime.date.today(); run, done = streak(H); best = max((e for e in _shorts(H) if not e.get('wide')), key=lambda e: e.get('views') or 0, default=None)
    def back(k, far):
        """the number on the last kept day at least `far` days ago"""
        L = [v for t, v in sorted(days.items()) if t <= (today - datetime.timedelta(far)).isoformat()]; return L[-1].get(k) if L else None
    a, b = back('all', 7), back('all', 14); week = {'views': n['all'] - a if a is not None else None, 'before': a - b if a is not None and b is not None else None, 'subs': n['subs'] - back('subs', 7) if a is not None else None}
    goals = []
    for k in ('short', 'subs', 'all'):
        s = next((s for s in STEPS[k] if s > n[k]), None)
        if s:
            old = max([x for x in STEPS[k] if x <= n[k]], default=0); g = {'what': SAY[k], 'have': n[k], 'next': s, 'pct': round(100 * (n[k] - old) / (s - old))}; then = {'subs': week['subs'], 'all': week['views']}.get(k)
            if then and then > 0 and (s - n[k]) / then * 7 < 400:
                g['days'] = max(1, round((s - n[k]) / then * 7))
            goals.append(g)
    new = [k for k, at in d.get('won', {}).items() if at and time.time() - at < 3 * 86400]; top = {}
    for k in new:                                                               # of every kind only the highest
        w = k.rstrip('0123456789'); top[w] = max(top.get(w, 0), int(k[len(w):]))
    return {'streak': run, 'today': done, 'week': week, 'goals': goals, 'best': {'title': best['title'], 'views': best.get('views') or 0, 'url': best.get('url')} if best else None, 'over': sum((e.get('views') or 0) >= 1000 for e in _shorts(H) if not e.get('wide')), 'won': [{'key': f'{k}{s}', 'text': f'{s:,} {SAY[k]}'} for k, s in top.items()]}
