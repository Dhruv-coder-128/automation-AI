"""Auto mode: makes N videos every day and posts them. mode 'ask' waits for a yes before anything is uploaded, 'full' uploads by itself.
Runs inside the studio (tick every 15 s). Everything is on disk, so a closed window or a restart continues where it stopped."""
import datetime, os, shutil, threading, time, webbrowser
from pathlib import Path
from . import growth, backup, config, director, formats, hits, insta, jobs, learn, paths, pipeline, power, publish, series, titles, vault, viewers, voice, voice_gemini, thumbs, pool
from .util import log, read_json, write_json

SETTINGS, DAYS = paths.DATA / 'auto.json', paths.DATA / 'auto_days.json'
DEFAULT = {'alike': 1, 'least': 4.5, 'ahead': True, 'opts': {}, 'mode': 'off', 'count': 3, 'language': 'hinglish', 'length': 45, 'long': 1, 'long_length': 480, 'formats': [], 'start': '08:00', 'times': ['12:30', '17:30', '20:30'], 'youtube': True, 'instagram': True, 'privacy': 'public', 'keep': 0, 'open': True, 'logo': True, 'ask': True, 'ends': True, 'clips': False, 'cuts': 1, 'learn': True, 'comments': True, 'sequels': True, 'subtitles': True, 'titles': True, 'market': True, 'board': True, 'art_cover': True, 'ig_follow': True, 'narrator': 'google', 'drawn': 2}
GAP = 30 * 60                                                 # full auto never posts two videos closer together than this
_lock = threading.RLock()
page_seen = 0.0                                               # last time an open page asked for something


def _clock(t):
    try:
        return datetime.datetime.strptime(str(t).strip(), '%H:%M').strftime('%H:%M')
    except ValueError:
        return None


def times_for(n):
    """good posting times for n videos: lunch, evening, night, then spread between 9 and 22."""
    return [['18:30'], ['12:30', '19:30'], ['12:30', '17:30', '20:30'], ['09:30', '12:30', '17:30', '20:30'], ['09:30', '12:30', '16:00', '18:30', '21:00']][min(5, max(1, n)) - 1]


def settings():
    from . import vox
    return {**DEFAULT, 'narrator': 'both' if vox.ready() else DEFAULT.get('narrator', 'google'), **{k: v for k, v in read_json(SETTINGS, {}).items() if k in DEFAULT}}


def save(d):
    with _lock:
        s = settings(); old = dict(s)
        if d.get('mode') in ('off', 'ask', 'full'):
            s['mode'] = d['mode']
        if 'count' in d:
            s['count'] = min(5, max(1, int(d['count'])))
        if d.get('language') in director.LANGS:
            s['language'] = d['language']
        if 'length' in d and int(d['length']) in pipeline.LENGTHS:
            s['length'] = int(d['length'])
        if 'long_length' in d and int(d['long_length']) in pipeline.LONG:
            s['long_length'] = int(d['long_length'])
        if 'long' in d:
            s['long'] = max(0, int(d['long']))
        if 'cuts' in d:
            s['cuts'] = min(2, max(0, int(d['cuts'])))
        s['long'] = min(s['long'], s['count'], 2)                  # of the videos of a day, not on top of them
        if isinstance(d.get('formats'), list):
            from . import presets
            s['formats'] = [f for f in formats.PRO if f in d['formats']] + [f for f in dict.fromkeys(map(str, d['formats'])) if f.startswith('my:') and presets.get(f[3:])]
        if _clock(d.get('start')):
            s['start'] = _clock(d['start'])
        if isinstance(d.get('times'), list) and (t := sorted({_clock(x) for x in d['times']} - {None})):
            s['times'] = t[:8]
        elif s['count'] != old['count']:
            s['times'] = times_for(s['count'])
        for k in ('youtube', 'instagram', 'open', 'logo', 'ask', 'ends', 'clips', 'learn', 'comments', 'sequels', 'subtitles', 'titles', 'market', 'board', 'art_cover', 'ig_follow', 'ahead'):
            if isinstance(d.get(k), bool):
                s[k] = d[k]
        if isinstance(d.get('opts'), dict):
            from . import options
            s['opts'] = options.clean(d['opts'])
        if isinstance(d.get('drawn'), int) and not isinstance(d['drawn'], bool):       # how many of the daily videos are drawn 3D films
            s['drawn'] = min(5, max(0, d['drawn']))
        if d.get('alike') in (0, 1, 2, 5) and not isinstance(d['alike'], bool):          # how many of the daily videos take a topic like the ones that did best
            s['alike'] = d['alike']
        if d.get('least') in (0, 4.5, 5, 6) and not isinstance(d['least'], bool):         # of 10: a daily video below this is not offered for posting
            s['least'] = d['least']
        if d.get('narrator') in ('google', 'both', 'home'):         # Google and wait, Google and then this PC, always this PC
            s['narrator'] = d['narrator']
        if d.get('privacy') in ('public', 'unlisted', 'private'):
            s['privacy'] = d['privacy']
        if d.get('keep') in (0, 7, 30, '0', '7', '30'):
            s['keep'] = int(d['keep'])
        write_json(SETTINGS, s); return s


def day_state(day):
    return {'runs': 0, 'next': 0, 'jobs': [], 'tries': {}, 'made': [], 'slots': 0, 'last_post': 0, 'asked': {}, 'stopped': False, 'told': False, **read_json(DAYS, {}).get(day, {})}


def _keep(day, st):
    d = read_json(DAYS, {}); d[day] = st
    write_json(DAYS, dict(sorted(d.items())[-14:]))


def targets(s=None):
    s = s or settings(); return [k for k in vault.connected() if s[k]]


# ---------------------------------------------------------------- making
def mine(day):
    """the projects auto mode made for this day (a batch may run past midnight)."""
    return [p for p in sorted(paths.OUTPUT.glob('*/')) if p.name[:10] >= day and read_json(p / 'request.json', {}).get('auto') == day]


def finished(p):
    return paths.final(p).exists() and bool(read_json(p / 'final.json'))


def shelf_full(s):
    """nobody said yes for days, or more is made than posted: no point in filling the disk."""
    n = sum(1 for p in items() if read_json(p / 'request.json', {}).get('auto') and (choice(p).get('state') == 'waiting' or choice(p).get('state') == 'approved' and missing(p)))
    return n >= s['count'] * 4


def voice_wait(s):
    """when Google's voice is back, or 0: automatic videos wait for it."""
    return voice_gemini.resets() if config.load().get('GEMINI_API_KEY') and s['narrator'] == 'google' else 0


def disk_full():
    """GB left when there is no room for a day's films (videos are never deleted unasked), else None."""
    free = shutil.disk_usage(paths.OUTPUT if paths.OUTPUT.exists() else paths.V2).free / 1e9; return round(free, 1) if free < 4 else None


def make(s, now, day):
    """keeps going until today's videos exist; at most one job at a time."""
    st = day_state(day); before = repr(st)
    if any((jobs.get(j) or {}).get('status') == 'cancelled' for j in st['jobs']):
        st['stopped'] = True                                   # the user pressed Stop: not again today unless asked
    try:
        if power.rest():                                       # on battery: later, and a round that ended for this reason does not count as failed
            st['runs'] = min(st['runs'], 3); return
        if s['mode'] == 'off' or st['stopped'] or now.strftime('%H:%M') < s['start'] or jobs.making() or jobs.waiting() or voice_wait(s) or disk_full() is not None:
            return
        ps = mine(day); st['made'] += [p.name for p in ps if finished(p) and p.name not in st['made']]
        for p in ps:
            n = st['tries'].get(p.name, 0)
            if not finished(p) and n < 3 and len(st['made']) < s['count'] and (n == 0 or time.time() > st['next']) or finished(p) and n < 3 and voice.about(p)['sync'] == 'estimated' and not (p / 'publish.json').exists() and time.time() > st['next']:
                st['tries'][p.name] = n + 1; st['next'] = time.time() + 900          # unfinished: continue it. Timing only estimated: listen again
                st['jobs'].append(jobs.add('build', ['build', p.name, '--auto'], p.name)); return
        old = (datetime.date.fromisoformat(day) - datetime.timedelta(days=1)).isoformat(); was = day_state(old)          # yesterday's voice ran out: that video is finished first, its story and pictures are there
        for p in mine(old):
            if not finished(p) and (p / 'storyboard.json').exists() and was['tries'].get(p.name, 0) < 3 and sum(finished(x) for x in mine(old)) < s['count'] and time.time() > st['next'] and not was['stopped']:
                was['tries'][p.name] = was['tries'].get(p.name, 0) + 1; _keep(old, was); st['jobs'].append(jobs.add('build', ['build', p.name, '--auto'], p.name)); return
        left = s['count'] - len(st['made'])
        if left > 0 and st['runs'] < 5 and time.time() > st['next'] and not shelf_full(s):
            st['runs'] += 1; st['next'] = time.time() + 1800                          # a failed round (AI limit, no internet) is tried again half an hour later
            long = max(0, min(left, s['long'] - sum(paths.is_wide(paths.OUTPUT / n) for n in st['made'])))
            args = ['daily', '--count', str(left), '--long', str(long), '--long-length', str(s['long_length']), '--language', s['language'], '--length', str(s['length']), '--day', day, *(['--clips'] if s['clips'] else []), *(['--cuts', str(s['cuts'])] if s['cuts'] and long else [])]
            for f in s['formats']:
                args += ['--format', f]
            st['jobs'].append(jobs.add('daily', args))
    finally:
        if repr(st) != before:
            _keep(day, st)


def go_on(day=None):
    """after Stop: continue today."""
    day = day or datetime.date.today().isoformat(); st = day_state(day); st.update(stopped=False, jobs=[], next=0, runs=min(st['runs'], 3)); _keep(day, st)


# ---------------------------------------------------------------- deciding
def choice(p):
    return read_json(p / 'publish.json', {})


def decide(p, state, how='now', **own):
    c = {**choice(p), **{k: str(v)[:5000] for k, v in own.items() if k in ('title', 'text') and str(v or '').strip()}, 'state': state, 'at': time.time(), 'by': own.get('by', 'you')}
    if state == 'approved':
        c['how'] = how; c['to'] = [k for k in own.get('to') or targets() if k in publish.fits(p)]
        if not c['to']:
            raise ValueError('long 16:9 films go to YouTube only: connect YouTube first' if paths.is_wide(p) else 'connect YouTube or Instagram first')
        d = publish.posted(p); fresh = {k: ({**v, 'tries': 0, 'next': 0, 'state': 'new'} if v.get('state') == 'failed' else v) for k, v in d.items() if v.get('state') != 'gone' or k not in c['to']}
        if fresh != d:
            write_json(p / 'posted.json', fresh)
    write_json(p / 'publish.json', c); return c


def collect(s, day):
    """finished automatic videos nobody decided on yet: into the waiting list, or straight on in full auto when every check is green."""
    if s['mode'] != 'full':                                     # full auto was switched off: what it had planned waits for a yes again
        for p, c in queue():
            if c.get('by') == 'auto' and not any(v.get('tries') for v in publish.posted(p).values()) and not jobs.busy(p.name):
                decide(p, 'waiting')
    for d in (day, (datetime.date.fromisoformat(day) - datetime.timedelta(days=1)).isoformat()):
        tries = day_state(d)['tries']
        for p in mine(d):
            if (p / 'publish.json').exists() or not finished(p) or jobs.busy(p.name):
                continue
            wrong = [t for hard, t in publish.checks(p) if hard]
            if wrong and voice.about(p)['sync'] == 'estimated' and tries.get(p.name, 0) < 3 and s['mode'] != 'off' and d == day:
                continue                                        # it is listened to once more first
            if s['mode'] == 'full' and not wrong and [k for k in targets(s) if k in publish.fits(p)]:
                decide(p, 'approved', 'slot', by='auto')
            else:
                decide(p, 'waiting')


# ---------------------------------------------------------------- posting
def items():
    return [p for p in sorted(paths.OUTPUT.glob('*/')) if (p / 'publish.json').exists()]


def missing(p, c=None):
    d = publish.posted(p); return [k for k in (c or choice(p)).get('to', []) if d.get(k, {}).get('state') not in ('live', 'gone')]


def taken():
    """posting times that belong to videos YouTube already has and makes public by itself."""
    return [t for p in items() if (t := publish.posted(p).get('youtube', {}).get('publish_at'))]


def queue():
    """approved and not online everywhere: those for right now first, then those that wait for a posting time, oldest first."""
    q = [(p, choice(p)) for p in items()]; q = [(p, c) for p, c in q if c.get('state') == 'approved' and missing(p, c)]
    q.sort(key=lambda x: (x[1].get('how') == 'slot', x[1].get('at', 0))); byname = {p.name: (p, c) for p, c in q}
    for s in series.all_():                                          # the parts of a series keep their order, whatever was clicked first
        L = [x['project'] for x in s['parts'] if x.get('project') in byname and byname[x['project']][1].get('how') == 'slot']; at = sorted(i for i, (p, _) in enumerate(q) if p.name in L)
        for i, n in zip(at, L):
            q[i] = byname[n]
    return q


def also():
    """{project: [platforms]}: finished videos that are online on one platform and could go to another connected one as well."""
    out = {}
    for f in paths.OUTPUT.glob('*/posted.json'):
        p = f.parent; d = publish.posted(p)
        if any(v.get('state') == 'live' for v in d.values()) and finished(p) and not (choice(p).get('state') == 'approved' and missing(p)) and (L := [k for k in vault.connected() if k in publish.fits(p) and d.get(k, {}).get('state') not in ('live', 'gone')]):
            out[p.name] = L
    return out


def slots_open(s, now, st):
    return sum(t <= now.strftime('%H:%M') for t in s['times']) - st['slots'] - sum(datetime.datetime.fromtimestamp(t).date() == now.date() and t <= now.timestamp() for t in taken())


def may_catch_up(c, s, now):
    """a posting time that passed while the PC was off is made up for. A video the user sent to "the next posting time" waits for one that comes after that click."""
    since = datetime.datetime.fromtimestamp(c.get('at', 0)); return c.get('by') == 'auto' or since.date() < now.date() or any(since.strftime('%H:%M') < t <= now.strftime('%H:%M') for t in s['times'])


def plan_times(s, now, cards):
    """when the videos of the queue go out, in their order."""
    st = day_state(now.date().isoformat()); late = max(0, slots_open(s, now, st)); at = max(now.timestamp(), st['last_post'] + GAP); clock = now.strftime('%H:%M'); out = []; coming = []; d = now.date(); full = taken()
    while len(coming) < len(cards):
        coming += [datetime.datetime.combine(d, datetime.time.fromisoformat(t)).timestamp() for t in s['times'] if (d > now.date() or t > clock) and not any(abs(datetime.datetime.combine(d, datetime.time.fromisoformat(t)).timestamp() - x) < 60 for x in full)]; d += datetime.timedelta(days=1)
    for c in cards:
        if late and may_catch_up(c, s, now):
            out.append(at); at += GAP; late -= 1
        else:
            out.append(coming.pop(0))
    return out


def post(s, now, day):
    if jobs.posting():
        return
    st = day_state(day); q = queue(); fresh = [(p, c) for p, c in q if c.get('how') == 'slot' and not any(v.get('tries') for v in publish.posted(p).values())]; when = dict(zip([p.name for p, _ in fresh], plan_times(s, now, [c for _, c in fresh])))
    for p, c in q:
        if jobs.busy(p.name):
            continue
        d = publish.posted(p); todo = missing(p, c); begun = any(d.get(k, {}).get('tries') for k in c['to'])
        due = [k for k in todo if vault.ready(k) and (d.get(k, {}).get('state') != 'failed' or 0 < d[k].get('next', 0) <= time.time())]
        if not due or time.time() - st['asked'].get(p.name, [0])[0] < 600 and st['asked'][p.name][1] == c.get('at'):      # a job that died at once is not started again every few seconds
            continue
        yt = d.get('youtube', {}); aim = yt.get('aim') or 0; soon = time.time() + 900
        if yt.get('publish_at', 0) > time.time():                   # Instagram has no such timer: it follows when YouTube shows the video
            due = [k for k in due if k != 'instagram']
            if not due:
                continue
        if c.get('how') == 'slot' and s['ahead'] and s['privacy'] == 'public' and 'youtube' in due and (aim if begun else when.get(p.name, 0)) > soon:
            st['asked'][p.name] = [time.time(), c.get('at')]; _keep(day, st)
            jobs.add('publish', ['publish', p.name, '--privacy', 'public', '--to', 'youtube', '--at', str(int(aim if begun else when[p.name]))], p.name); return
        if c.get('how') == 'slot' and not begun:
            if slots_open(s, now, st) <= 0 or time.time() - st['last_post'] < GAP or not may_catch_up(c, s, now):
                continue
            st['slots'] += 1
        st['last_post'] = time.time(); st['asked'][p.name] = [time.time(), c.get('at')]; _keep(day, st)
        jobs.add('publish', ['publish', p.name, '--privacy', s['privacy'], *[a for k in due for a in ('--to', k)]], p.name); return


def tidy(s):
    """only when the user chose it: automatic videos that are online everywhere, or got a no, leave this PC after some days. The links stay in the history."""
    if not s['keep']:
        return
    from . import drive
    for p in items():
        c = choice(p); d = publish.posted(p); old = lambda t: time.time() - t > s['keep'] * 86400
        gone = c.get('state') == 'no' and old(c.get('at', time.time())) or c.get('state') == 'approved' and c.get('to') and not missing(p, c) and old(max(d[k].get('live', time.time()) for k in c['to']))
        if gone and read_json(p / 'request.json', {}).get('auto') and not jobs.busy(p.name) and drive.safe(p):        # in Drive as a whole, when that is on
            shutil.rmtree(p, ignore_errors=True)


def tell(s, day):
    """once a day: today's videos are ready and somebody has to say yes. Opens the page unless it is open already."""
    st = day_state(day)
    if s['mode'] != 'ask' or not s['open'] or st['told'] or jobs.making() or len(st['made']) < s['count'] and st['runs'] < 5 and not st['stopped']:
        return
    if any(choice(p).get('state') == 'waiting' for p in mine(day)):
        st['told'] = True; _keep(day, st)
        if time.time() - page_seen > 60:
            webbrowser.open(f'http://127.0.0.1:{int(os.environ.get("VSTUDIO_PORT") or 8770)}/#channel')


_numbers = 0.0


_copy = 0.0


def tick(now=None):
    global _numbers, _copy
    now = now or datetime.datetime.now(); day = now.date().isoformat(); s = settings()
    with _lock:
        make(s, now, day); collect(s, day); post(s, now, day); tell(s, day); tidy(s)
    if time.time() - _copy > 3600:
        _copy = time.time()
        try:
            if config.recheck():
                jobs.release()                                  # the Gemini key works again
            pool.daily(); backup.daily()
        except Exception as e:
            log(f'no safety copy: {e}', 'backup', 'warn')
    if vault.info() and time.time() - _numbers > (4 * 3600 if not any(a.get('problem') for a in vault.info().values()) else 1800) and not jobs.posting():
        _numbers = time.time(); threading.Thread(target=numbers, daemon=True).start()
    from . import drive
    if drive.connected():
        threading.Thread(target=drive.tick, daemon=True).start()


def numbers():
    """followers and views, then what the viewers watched and wrote. Each looks at the clock itself."""
    publish.refresh_numbers()
    for part in (learn, viewers, hits, titles, growth):
        try:
            part.refresh()
        except Exception as e:                                  # statistics are never worth a crash
            print(f'{part.__name__}: {type(e).__name__} {e}'[:200], flush=True)


last_error = ''


def loop():
    global last_error
    while True:
        try:
            if not jobs.held():
                tick()
            last_error = ''
        except Exception as e:                                  # one bad file must not end auto mode
            last_error = f'{type(e).__name__}: {e}'[:200]
        time.sleep(float(os.environ.get('VSTUDIO_TICK') or 15))


def start():
    threading.Thread(target=loop, daemon=True).start()


# ---------------------------------------------------------------- start with Windows
def _startup():
    base = os.environ.get('VSTUDIO_STARTUP') or (os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup') if os.name == 'nt' else '')
    return Path(base) / 'Video Studio.cmd' if base else None


def with_windows(on=None):
    f = _startup()
    if not f:
        return False
    if on is True:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f'@echo off\r\nchcp 65001 >nul\r\nset VSTUDIO_QUIET=1\r\nstart "Video Studio" /min "{paths.V2 / "start_app.bat"}"\r\nexit\r\n', encoding='utf-8', newline='')
    elif on is False:
        f.unlink(missing_ok=True)
    return f.exists()


# ---------------------------------------------------------------- for the page
def card(p, c=None, when=None):
    c = c or choice(p); f = read_json(p / 'final.json', {}); r = read_json(p / 'request.json', {}); t = publish.texts(p); st = paths.final(p)
    show = {k: {a: v.get(a) for a in ('state', 'url', 'error', 'note', 'privacy', 'next', 'live', 'auth', 'pct', 'cover', 'publish_at', 'was')} for k, v in publish.posted(p).items()}
    return {'id': p.name, 'title': t['title'], 'text': t['text'], 'caption': t['caption'], 'description': t['description'], 'english': t.get('english'), 'state': c.get('state', ''), 'how': c.get('how', ''), 'to': c.get('to', []), 'when': when, 'posted': show, 'busy': jobs.busy(p.name), 'duration': f.get('duration'), 'wide': paths.is_wide(p), 'file': st.name, 'thumbs': thumbs.info(p), 'fits': publish.fits(p),
            'insta': insta.FILE if insta.ready(p) else '', 'test': growth.tested(p), 'format': r.get('format'), 'auto': r.get('auto', ''), 'mtime': st.stat().st_mtime if st.exists() else 0, 'can': [k for k in vault.connected() if k in publish.fits(p)], 'checks': [{'hard': h, 'text': x} for h, x in publish.checks(p)]}


def scores(n=8):
    """the last finished videos: what the check thought of their pictures, how much it repaired, how long they took."""
    out = []
    for p in sorted(paths.OUTPUT.glob('*/check.json'), key=lambda f: f.stat().st_mtime, reverse=True)[:n]:
        c, p = read_json(p, {}), p.parent; f = read_json(p / 'final.json', {})
        if f and not c.get('open'):
            sb = read_json(p / 'storyboard.json', {}); out.append({'id': p.name, 'title': sb.get('yt_title') or sb.get('title') or p.name, 'score': c.get('score'), 'fixed': max(0, len(c.get('found') or []) - len(c.get('left') or [])), 'open': len(c.get('left') or []), 'secs': f.get('seconds')})
    return out


def overview():
    now = datetime.datetime.now(); day = now.date().isoformat(); s = settings(); st = day_state(day); q = queue(); wait = [p for p in items() if choice(p).get('state') == 'waiting']
    slot = [(p, c) for p, c in q if c.get('how') == 'slot' and not any(v.get('tries') for v in publish.posted(p).values())]; when = dict(zip([p.name for p, _ in slot], plan_times(s, now, [c for _, c in slot])))
    run = next((j for j in jobs.recent(20) if j['status'] == 'running' and j['kind'] in ('daily', 'build') and j['id'] in st['jobs']), None); made = len([p for p in mine(day) if finished(p)])
    return {'settings': s, 'scores': scores(), 'learn': learn.card(), 'viewers': viewers.card(), 'hits': hits.card(), 'titles': titles.card(), 'growth': growth.card(), 'series': next(({'name': x['name'], 'part': (series.upcoming(x) or 0) + 1, 'of': len(x['parts'])} for x in [series.active()] if x), None), 'accounts': vault.info(), 'waiting': [card(p) for p in wait], 'no_cover': [f.parent.name for f in paths.OUTPUT.glob('*/posted.json') if (y := read_json(f, {}).get('youtube', {})).get('state') == 'live' and y.get('cover') != 'set'], 'queue': [card(p, c, when.get(p.name)) for p, c in q], 'history': publish.history()[-60:][::-1], 'also': also(), 'error': last_error, 'with_windows': with_windows(), 'can_start': _startup() is not None,
            'today': {'disk': disk_full(), 'charger': power.rest() and made < s['count'] and not run, 'voice': voice_wait(s) if made < s['count'] and not run else 0, 'made': made, 'runs': st['runs'], 'stopped': st['stopped'], 'job': {'id': run['id'], 'pct': run['pct'], 'stage': run['stage'], 'project': run['project']} if run else None,
                      'next': st['next'] if st['runs'] and made < s['count'] and st['runs'] < 5 else 0, 'gave_up': st['runs'] >= 5 and made < s['count'] and not run, 'shelf': made < s['count'] and shelf_full(s)}}


def spare():
    """finished videos in the library that were never offered for posting."""
    out = []
    for p in sorted(paths.OUTPUT.glob('*/'), reverse=True):
        if finished(p) and choice(p).get('state') in (None, 'no') and not any(v.get('state') == 'live' for v in publish.posted(p).values()):
            sb = read_json(p / 'storyboard.json', {}); out.append({'id': p.name, 'title': sb.get('yt_title') or sb.get('title') or p.name, 'no': choice(p).get('state') == 'no', 'duration': read_json(p / 'final.json', {}).get('duration'), 'checks': [t for h, t in publish.checks(p) if h]})
    return out
