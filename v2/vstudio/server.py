"""Local web server (127.0.0.1 only). Run: python -m vstudio.server"""
import json, mimetypes, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser, zlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from . import growth, agy, alerts, alike, helper, opening, show, backup, desk, drive, limits, chirp, home_voice, market, mascot, phone, power, workshop, insta, voice_gemini, doctor, dub, paths, pipeline, script, story, looks, styles, voice, health, config, llm, jobs, formats, trending, schema, director, auto, brand, publish, thumbs, vault, quiz, learn, viewers, hits, titles, series, shorts, presets, themes, toon, vox, front, paint, live, pool
from .util import read_json, write_json

IDEAS, PARTS = threading.Lock(), threading.Lock()

PORT = int(os.environ.get('VSTUDIO_PORT') or 8770)
SERVE = ('.mp4', '.mp3', '.srt', '.jpg', '.png', '.json', '.md', '.js')
URL = f'http://127.0.0.1:{PORT}'
RESTART = 75                    # exit code of a studio that wants to come back with its new code


def stamp(files=None):
    """a short code that changes whenever the program's own files change."""
    h = 0
    for f in files or sorted((paths.V2 / 'vstudio').glob('*.py')):
        st = f.stat(); h = zlib.crc32(f'{f.name}|{st.st_mtime_ns}|{st.st_size}'.encode(), h)
    return f'{h:08x}'


BOOT, PAGE = stamp(), (paths.WEB / 'index.html').read_bytes()


def page():
    """the page that belongs to the running code: after an update the new one waits until the studio has started again (never in the middle of a video)."""
    return (paths.WEB / 'index.html').read_bytes() if stamp() == BOOT else PAGE


def project_info(p, full=False):
    req = read_json(p / 'request.json', {}); sb = read_json(p / 'storyboard.json')
    info = {'id': p.name, 'idea': req.get('idea', ''), 'style': req.get('style'), 'language': req.get('language'), 'mode': req.get('mode'), 'created': req.get('created'),
            'title': (sb or {}).get('title') or req.get('idea', '')[:60], 'state': pipeline.state(p), 'wide': bool(req.get('wide')), 'thumb': (p / 'thumb.jpg').exists(), 'mtime': p.stat().st_mtime,
            'busy': jobs.busy(p.name), 'wait': {'job': w['id'], 'until': w['resume'], 'why': w['error'], 'spare': home_voice.ready() or vox.usable()} if (w := jobs.waiting(p.name)) else None, 'posted': {k: v.get('url', '') for k, v in publish.posted(p).items() if v.get('state') == 'live'}}
    if full:
        md = p / 'metadata.md'
        info.update(series=series.place(p, (read_json(p / 'final.json', {}) or {}).get('sign')), post=auto.card(p) if info['state'] == 'done' else None, sound=voice.about(p), check=doctor.about(p), quiz=quiz.answer(sb or {}), opening=opening.about(p, sb), cuts=None if shorts.possible(p) else len(shorts.made(p)), thumbs=thumbs.info(p), dub=dub.about(p), file=paths.final(p).name, drive={'url': d.get('url', ''), 'small': drive.is_small(p)} if (d := drive.where(p)) else None, insta=insta.FILE if insta.ready(p) else '', look=(looks.looks().get((sb or {}).get('look')) or {}).get('label', ''), request=req, storyboard=sb, qa=read_json(p / 'qa.json'), final=read_json(p / 'final.json'), media=read_json(p / 'media' / 'manifest.json', {}),
                    metadata=md.read_text(encoding='utf-8') if md.exists() else '', custom=[f.stem[5:] for f in (p / 'scene').glob('shot_*.js')] if (p / 'scene').exists() else [], toys=len(story.toys(sb or {})))
    return info


def size_of(d):
    return sum(f.stat().st_size for f in d.rglob('*') if f.is_file()) if d.exists() else 0


def delete_project(pid):
    p = pipeline.project_dir(pid)
    if jobs.busy(pid):
        raise ValueError('cancel the running job first')
    if w := jobs.waiting(pid):
        jobs.cancel(w['id'])
    if p.is_dir():
        shutil.rmtree(p)
        for f in (paths.CACHE / 'shots').glob(f'{pid[-6:]}_*'):
            f.unlink(missing_ok=True)


def save_storyboard(p, data):
    req = read_json(p / 'request.json')
    old = read_json(p / 'storyboard.json', {})
    style = styles.load(req['style']); at = {}
    if not isinstance(data.get('shots'), list):
        raise ValueError('the script did not arrive completely; reload the page and try again')
    if old.get('engine') == 'scenes':
        shots, at = script.edited(old['shots'], data['shots'], req['language']); data = {**data, 'shots': shots}
    else:                                                               # AI-built scenes: only the words can change, and then the old voice text is wrong
        was = {s['id']: s for s in old.get('shots', [])}
        for s in data['shots']:
            o = was.get(s.get('id')) if isinstance(s, dict) else None
            if o and s.get('line') != o['line'] and s.get('speech') == o.get('speech'):
                s.pop('speech', None)
    if len(data['shots']) < 3:
        raise ValueError('a video needs at least three lines')
    sb = schema.normalize(data, style['id'], req['language'], style['captions']['mode'])
    sb.update({k: old[k] for k in ('format', 'engine', 'shape', 'own', 'wide', 'varied', 'sources', 'ways', 'toon', 'film', 'talk', 'mascot', 'opening', 'alt', 'see', 'subject', *(k for k in ('art', 'thumb', 'hashtags', 'ask', 'also') if not sb.get(k))) + (() if sb.get('look') in looks.looks() else ('look',)) if old.get(k)})
    if old.get('chapters'):                                             # lines were added or removed: a chapter still starts at its own first line
        where = {s['line']: i for i, s in reversed(list(enumerate(sb['shots'])))}; begins = [(c, old['shots'][c['shot']]['line']) for c in old['chapters'] if c['shot'] < len(old['shots'])]
        sb['chapters'] = [{**c, 'shot': where[line]} if c['shot'] >= len(sb['shots']) or sb['shots'][c['shot']]['line'] != line else c for c, line in begins if line in where]
    if sb.get('engine') == 'scenes':                                    # scene params from the browser pass the same gate as the AI's
        built = {s['line'] for s in old['shots'] if (s.get('scene') or {}).get('type') == 'custom'}
        for s in sb['shots']:
            if (s.get('scene') or {}).get('type') == 'custom' and s['line'] in built:      # an old film keeps what it has until its creator changes it
                s['scene'] = {'type': 'custom'}; continue
            sc, bad = story.clean_scene(s.get('scene'), sb['format'], s.get('media_query'), sb.get('own')); s['scene'] = story.fallback({**s, 'scene': sc}, sb['format']) if bad else sc
        if sb.get('toon'):
            toon.heal(sb)
        opening.renumber(p, {k: sb['shots'][i]['id'] for k, i in at.items()})
        looks.assign(sb, looks.history(p)); opening.sure(sb)
    if old.get('geo'):
        sb['geo'] = old['geo']
    write_json(p / 'storyboard.json', sb)
    # scene code and QA of shots whose content changed are stale
    before = {s['line'] + s['visual']: s['id'] for s in old.get('shots', [])}
    for s in sb['shots']:
        if s.get('fresh') if sb.get('engine') == 'scenes' else before.get(s['line'] + s['visual']) != s['id']:
            (p / 'scene' / f'shot_{s["id"]}.js').unlink(missing_ok=True)
    (p / 'qa.json').unlink(missing_ok=True); done = read_json(p / 'final.json')
    if sb.get('engine') == 'scenes' and done and paths.final(p).exists():
        write_json(p / 'final.json', {**done, 'stale': True})                    # the old video stays until the new one replaces it
    else:
        paths.final(p).unlink(missing_ok=True)
    return sb


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store'); self.send_header('X-Content-Type-Options', 'nosniff'); self.end_headers(); self.wfile.write(body)

    def local_only(self):
        """blocks DNS rebinding and strangers: this PC itself, or the owner's phone on the private line (phone.py)."""
        if not phone.allowed(self.headers):
            self.send(403, {'error': 'forbidden host'}); return False
        return True

    def file(self, f):
        if not f.is_file():
            return self.send(404, {'error': 'not found'})
        size = f.stat().st_size; a, b = 0, size - 1
        m = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range') or '')
        if m and (m[1] or m[2]):
            if m[1]:
                a = int(m[1]); b = min(size - 1, int(m[2])) if m[2] else size - 1
            else:
                a = max(0, size - int(m[2]))
            if a > b:
                return self.send(416, {'error': 'bad range'})
            self.send_response(206); self.send_header('Content-Range', f'bytes {a}-{b}/{size}')
        else:
            self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(f.name)[0] or 'application/octet-stream'); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(b - a + 1)); self.send_header('X-Content-Type-Options', 'nosniff'); self.end_headers()
        with open(f, 'rb') as fh:
            fh.seek(a); left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 20, left))
                if not chunk:
                    break
                self.wfile.write(chunk); left -= len(chunk)

    def events(self, jid):
        """Server-sent events: live log lines + job state, no polling in the browser."""
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Cache-Control', 'no-store'); self.send_header('Connection', 'close'); self.end_headers()
        self.close_connection = True
        last = int(self.headers.get('Last-Event-ID') or 0); state = None
        while True:
            j = jobs.get(jid)
            if not j:
                return
            for row in jobs.logs(jid, last):
                last = row['n']; self.wfile.write(f'id: {row["n"]}\ndata: {row["line"]}\n\n'.encode())
            cur = {k: j[k] for k in ('id', 'status', 'stage', 'pct', 'project', 'error', 'kind')}
            if cur != state:
                state = cur; self.wfile.write(f'event: state\ndata: {json.dumps(cur)}\n\n'.encode())
            else:
                self.wfile.write(b': ping\n\n')
            self.wfile.flush()
            if j['status'] not in ('queued', 'running') and not jobs.logs(jid, last, 1):
                self.wfile.write(b'event: end\ndata: {}\n\n'); return
            time.sleep(.7)

    def do_GET(self):
        if not self.local_only():
            return
        path = urllib.parse.unquote(self.path.split('?')[0])
        try:
            if path == '/' and 'state=' in self.path and ('code=' in self.path or 'error=' in self.path):      # back from the sign-in page of Google or Facebook
                return self.signed_in(dict(urllib.parse.parse_qsl(self.path.partition('?')[2])))
            if path == '/':
                return self.send(200, page(), 'text/html; charset=utf-8')
            if path == '/api/version':
                auto.page_seen = time.time()
                return self.send(200, {'app': 'Video Studio', 'code': BOOT, 'page': f'{zlib.crc32(page()):08x}', 'pid': os.getpid()})
            if path == '/api/pool':                                          # polled while the page is open: files only, no request
                return self.send(200, {**pool.card(), 'live': live.card(), 'main': limits.mains()})
            if path == '/api/alerts':
                return self.send(200, alerts.listing())
            if path == '/api/options':
                st = [styles.load(s) for s in styles.ids()]
                return self.send(200, {'styles': [{k: s[k] for k in ('id', 'name', 'tagline', 'dimension', 'thumb')} | {'palette': s['palette']} for s in st],
                                       'voices': voice.VOICES, 'home': home_voice.ready() or vox.ready(), 'drama': vox.ready(), 'languages': {k: v[0] for k, v in director.LANGS.items()}, 'formats': formats.listing(), 'looks': looks.listing(), 'moods': schema.MOODS, 'provider': llm.provider_name(), 'eta': pipeline.eta()})
            if path == '/api/helper':                                        # what the helper says before the first question
                return self.send(200, helper.hello())
            if path == '/api/alike':
                return self.send(200, alike.card())
            if path == '/api/ideas':
                q = urllib.parse.parse_qs(self.path.partition('?')[2])
                k = (q.get('format') or ['body'])[0]; return self.send(200, presets.ideas(k[3:]) if k.startswith('my:') else trending.ideas(k))
            if path == '/api/market':
                return self.send(200, market.card('long=1' in self.path))
            if path == '/api/series':
                return self.send(200, series.listing())
            if path == '/api/presets':                                      # everything the page "My styles" works with
                return self.send(200, {'presets': presets.all_(), 'toon': toon.options(), 'themes': themes.options(), 'mascot': mascot.card()})
            if path == '/api/presets/export':
                return self.send(200, presets.export())
            if path == '/api/trending':
                return self.send(200, trending.load() or {'date': None, 'ideas': [], 'signals': {}})
            if path == '/api/health':
                return self.send(200, health.check(gpu='gpu=1' in self.path))
            if path == '/api/backup':
                return self.send(200, backup.card())
            if path == '/api/drive':
                return self.send(200, drive.card())
            if path == '/api/limits':
                return self.send(200, limits.card('now=1' in self.path))
            if path == '/api/ai':
                return self.send(200, agy.status(0 if 'now=1' in self.path else 60))
            if path == '/api/home_voice':
                return self.send(200, {**home_voice.card(), 'drama': vox.card()})
            if path == '/api/painter':
                return self.send(200, paint.card())
            if path == '/api/channel/front':
                return self.send(200, front.card())
            if path == '/api/chirp':
                return self.send(200, chirp.card())
            if path == '/api/ai/switch':
                return self.send(200, agy.switching())
            if path == '/api/config':
                return self.send(200, {**config.masked(), 'available': llm.available()})
            if path == '/api/projects':
                items = [project_info(p) for p in paths.OUTPUT.glob('*/') if (p / 'request.json').exists()]
                return self.send(200, sorted(items, key=lambda x: x['created'] or '', reverse=True))
            if m := re.fullmatch(r'/api/projects/([^/]+)', path):
                p = pipeline.project_dir(m[1])
                return self.send(200, project_info(p, True)) if p.is_dir() else self.send(404, {'error': 'no such project'})
            if path == '/api/phone':
                return self.send(200, {**phone.card(), 'power': power.card()})
            if path == '/api/phone/qr.png':
                f = phone.picture(); return self.file(f) if f else self.send(404, {'error': 'no picture'})
            if path == '/api/change':
                return self.send(200, workshop.listing())
            if path == '/api/jobs':
                return self.send(200, jobs.recent())
            if m := re.fullmatch(r'/api/jobs/([0-9a-f]{10})/events', path):
                return self.events(m[1])
            if path == '/api/channel':
                auto.page_seen = time.time(); return self.send(200, auto.overview())
            if path == '/api/channel/feed':                                  # the phone test
                return self.send(200, growth.feed())
            if path == '/api/channel/spare':
                return self.send(200, auto.spare())
            if path == '/api/channel/kit':
                return self.send(200, brand.kit())
            if m := re.fullmatch(r'/channel-kit/((?:logo|banner)\.png|banner2\.jpg)', path):
                return self.file(brand.DIR / m[1])
            if path == '/api/disk':
                return self.send(200, {'output_mb': round(size_of(paths.OUTPUT) / 1e6), 'cache_mb': round(size_of(paths.CACHE) / 1e6), 'free_gb': round(shutil.disk_usage(paths.V2).free / 1e9), **limits.short()})
            if m := re.fullmatch(r'/files/([^/]+)/(.+)', path):
                f = paths.safe_path(pipeline.project_dir(m[1]), *m[2].split('/'))
                return self.file(f) if f.suffix in SERVE else self.send(404, {'error': 'not found'})
            if m := re.fullmatch(r'/ui-fonts/((?:Newsreader|inter)-[A-Za-z0-9-]+\.woff2)', path):
                return self.file(paths.safe_path(paths.KIT / 'fonts', m[1]))
            if path == '/toon.js':                                          # the pencil of the cartoons draws the user's characters on the page too
                return self.send(200, (paths.ENGINE / 'kit' / 'toon.js').read_bytes(), 'text/javascript; charset=utf-8')
            if m := re.fullmatch(r'/voice-samples/([\w-]+\.mp3)', path):
                return self.file(paths.safe_path(paths.DATA / 'voice_samples', m[1]))
            if m := re.fullmatch(r'/thumbs/([^/]+\.(?:jpg|mp4))', path):
                own = paths.safe_path(paths.WEB / 'thumbs', m[1])
                return self.file(own if own.exists() else paths.safe_path(paths.REFS, m[1]))
            self.send(404, {'error': 'not found'})
        except ValueError as e:
            self.send(400, {'error': str(e)})
        except (BrokenPipeError, ConnectionError):
            pass
        except Exception as e:
            self.send(500, {'error': str(e)[:300]})

    def signed_in(self, q):
        try:
            name = drive.finish(q) if str(q.get('state')).startswith('gd-') else publish.finish(q)[1]; auto._numbers = 0.0; head, text, ok = 'Connected', f'{name} is connected. You can close this tab.', True
        except (ValueError, KeyError, publish.PostError) as e:
            head, text, ok = 'Not connected yet', str(e)[:400] or 'please try again', False
        safe = lambda t: t.replace('&', '&amp;').replace('<', '&lt;')
        page = f'''<!DOCTYPE html><meta charset="utf-8"><title>{head}</title><style>body{{font:16px/1.6 Inter,"Segoe UI",sans-serif;background:#faf9f5;color:#141413;display:grid;place-items:center;height:95vh}}div{{max-width:520px;text-align:center}}h1{{font:400 34px Georgia,serif;color:{"#3f8a5a" if ok else "#c4453a"}}}a{{color:#c6613f;font-weight:600}}</style><div><h1>{head}</h1><p>{safe(text)}</p><p><a href="{URL}/#channel">Back to Video Studio</a></p></div><script>history.replaceState(null,'','/connected');try{{window.opener&&window.opener.postMessage('vs-connected','{URL}')}}catch(e){{}}</script>'''
        return self.send(200 if ok else 400, page, 'text/html; charset=utf-8')

    def channel(self, path, d):
        """everything of the Channel page that changes something."""
        if path == '/api/channel/settings':
            return {'settings': auto.save(d)}
        if path == '/api/channel/drive':                                    # finished films in the user's Google Drive
            if d.get('do') == 'connect':
                return {'url': drive.begin(PORT, 'channel' if d.get('who') == 'channel' else 'own', d.get('client'), d.get('secret'))}
            if d.get('do') == 'install':                                      # Google's own program, on the PC itself
                desk.install()
            elif d.get('do') == 'start':
                desk.start()
            elif d.get('do') == 'use':
                drive.use(str(d.get('base') or '')); threading.Thread(target=drive.tick, daemon=True).start()
            elif d.get('do') == 'bring':                                      # a whole video back from Drive
                drive.bring(str(d.get('id') or ''))
            elif d.get('do') == 'open':
                os.startfile(str(drive.home()))
            elif d.get('do') == 'drop':
                drive.drop()
            elif d.get('do') == 'now':
                drive.again(); threading.Thread(target=drive.tick, daemon=True).start(); time.sleep(1.5)
            else:
                drive.save(d)
            return drive.card()
        if path == '/api/channel/continue':
            auto.go_on(); return {'ok': True}
        if path == '/api/channel/windows':
            return {'on': auto.with_windows(bool(d.get('on')))}
        if path == '/api/channel/connect':
            pf = d.get('platform')
            if pf not in publish.NAMES:
                raise ValueError('unknown platform')
            return {'url': publish.begin(pf, d.get('client'), d.get('secret'), PORT, bool(d.get('more')))}
        if path == '/api/channel/token':                                    # Instagram without the sign-in page: a token from Meta's Graph API Explorer
            old = vault.secret('instagram'); return {'name': publish.ig_connect(d.get('client') or old.get('client'), d.get('secret') or old.get('secret'), d.get('token'))}
        if path == '/api/channel/pick':
            return {'name': publish.ig_pick(d.get('id'))}
        if path == '/api/channel/disconnect':
            vault.drop(str(d.get('platform'))); publish._tok.clear(); return {'ok': True}
        if path == '/api/channel/names':
            s = auto.settings(); return brand.suggest(s['language'], s['formats'], str(d.get('wish') or ''))
        if path == '/api/channel/front':
            return {'write': front.write, 'draw': lambda: front.draw(True), 'save': lambda: front.save(d), 'put': lambda: front.put(d.get('parts')), 'undo': front.undo}[d.get('do') if d.get('do') in ('write', 'draw', 'put', 'undo') else 'save']()
        if path == '/api/channel/draw':
            return brand.draw(d.get('name'), d.get('line'), d.get('kind'), d.get('palette'))
        if path == '/api/channel/thumbnail':                                # the video is online already: send its thumbnail (again)
            return {'cover': publish.send_cover(pipeline.project_dir(str(d.get('project') or '')))}
        if path == '/api/channel/decide':
            how = {'yes': ('approved', 'now'), 'later': ('approved', 'slot'), 'no': ('no', ''), 'wait': ('waiting', '')}.get(d.get('answer'))
            if not how:
                raise ValueError('unknown answer')
            done = 0
            for pid in [str(x) for x in (d.get('projects') or [])][:200]:
                p = pipeline.project_dir(pid)
                if not auto.finished(p):
                    raise ValueError('this video is not finished')
                if jobs.busy(pid):
                    raise ValueError('this video is being worked on right now')
                to = [k for k in (d.get('to') or auto.targets()) if vault.ready(k)]
                auto.decide(p, how[0], how[1], title=d.get('title'), text=d.get('text'), to=to); done += 1
            threading.Thread(target=self.kick, daemon=True).start(); return {'ok': True, 'n': done}
        return None

    @staticmethod
    def kick():
        try:
            auto.tick()
        except Exception as e:
            auto.last_error = str(e)[:200]

    def do_POST(self):
        if not self.local_only():
            return
        path = self.path.split('?')[0]
        try:
            # a custom header forces a CORS preflight, which we never answer: other websites cannot post here
            if self.headers.get('X-VStudio') != '1':
                self.close_connection = True; return self.send(403, {'error': 'missing X-VStudio header'})
            n = int(self.headers.get('Content-Length') or 0)
            if n > 2_000_000:
                self.close_connection = True; return self.send(413, {'error': 'too large'})
            d = json.loads(self.rfile.read(n) or b'{}')
            if path == '/api/phone':                                        # the studio on the user's phone
                for k in ('lid', 'wake', 'charger'):
                    if k in d:
                        power.switch(k, bool(d[k])); return self.send(200, {**phone.card(), 'power': power.card()})
                return self.send(200, {**(phone.switch(bool(d['on'])) if 'on' in d else phone.keep_awake(d.get('awake'))), 'power': power.card()})
            if path == '/api/change':                                       # the app changes itself, see workshop.py
                return self.send(200, workshop.install(d['install']) if d.get('install') else workshop.undo(d['undo']) if d.get('undo') else workshop.drop(d['drop']) if d.get('drop') else workshop.new(d.get('wish'), bool(d.get('trouble'))))
            if path == '/api/painter':                                      # get the painter of the cartoons
                paint.start(); return self.send(200, paint.card())
            if path == '/api/home_voice':                                   # get the narrator that lives on this PC
                (vox if d.get('what') == 'drama' else home_voice).start(); return self.send(200, {**home_voice.card(), 'drama': vox.card()})
            if path == '/api/mascot':
                return self.send(200, mascot.save(d))
            if path == '/api/show':                                        # the mascot's own series
                if d.get('plan'):
                    show.plan()
                elif d.get('make'):
                    p = show.make(opts=auto.settings()['opts']); return self.send(200, {'project': p.name, 'job': jobs.add('build', ['build', p.name], p.name)})
                else:
                    show.save(d)
                return self.send(200, mascot.card())
            if path == '/api/presets':
                return self.send(200, presets.keep(d['save']) if isinstance(d.get('save'), dict) else presets.dream(d['dream']) if d.get('dream') else {'n': presets.bring(d['bring'])} if d.get('bring') else presets.forget(str(d.get('delete'))) or {'ok': True})
            if path == '/api/characters':
                return self.send(200, toon.keep(d['save']) if isinstance(d.get('save'), dict) else toon.forget(str(d.get('delete'))) or {'ok': True})
            if path == '/api/themes':
                return self.send(200, themes.keep(d['save']) if isinstance(d.get('save'), dict) else themes.forget(str(d.get('delete'))) or {'ok': True})
            if path == '/api/chirp':                                        # Google Cloud's narrator: key, switch, choices, a sentence to hear
                if d.get('sample'):
                    return self.send(200, {'url': '/voice-samples/' + chirp.sample(str(d['sample'])).name, **chirp.card()})
                if 'key' in d:
                    chirp.set_key(d['key'])
                chirp.save(d); w = jobs.waiting() if chirp.ready() else None
                if w and (w.get('resume') or 0) > time.time():               # a video that waits for a voice need not wait any more
                    jobs.go_now(w['id'])
                return self.send(200, chirp.card())
            if path == '/api/config':
                was = config.load()['GEMINI_API_KEY']; config.save({k: v for k, v in d.items() if k != 'GOOGLE_TTS_KEY'}); now = config.load()['GEMINI_API_KEY']
                if now and now != was:                                      # videos that waited for the old key go on
                    jobs.release()
                return self.send(200, {'ok': True, 'released': bool(now and now != was)})
            if path == '/api/ai/switch':
                return self.send(200, agy.stop() or {'ok': True} if d.get('stop') else agy.switch())
            if path == '/api/stop':                                        # a newer studio wants to take over
                if not jobs.hold():
                    return self.send(409, {'error': 'a video is being made'})
                self.send(200, {'ok': True}); threading.Thread(target=self.server.shutdown, daemon=True).start(); return
            if path.startswith('/api/channel/') and path != '/api/channel/refresh':
                out = self.channel(path, d)
                return self.send(200, out) if out is not None else self.send(404, {'error': 'not found'})
            if path == '/api/projects':
                p = pipeline.new(d)
                return self.send(200, {'project': p.name, 'job': jobs.add('build', ['build', p.name], p.name)})
            if path == '/api/series':                                      # plan a new one with the AI
                with PARTS:
                    return self.send(200, series.plan(d.get('wish'), d.get('format'), d.get('language') if d.get('language') in director.LANGS else 'hinglish', int(d.get('length') or 60), d.get('parts'), str(d.get('preset') or ''), d.get('toon')))
            if m := re.fullmatch(r'/api/series/([0-9a-f]{8})', path):
                return self.send(200, {'series': series.change(m[1], **{k: d[k] for k in ('on', 'name', 'parts', 'delete') if k in d})})
            if m := re.fullmatch(r'/api/series/([0-9a-f]{8})/next', path):
                own = {'mode': 'auto' if d.get('mode') == 'auto' or d.get('all') else 'guided', 'clips': bool(d.get('clips')), 'voice': d.get('voice'), 'opts': d.get('opts') if isinstance(d.get('opts'), dict) else {}}; p = series.start(m[1], **own); first = {'project': p.name, 'job': jobs.add('build', ['build', p.name], p.name)}
                for _ in range(5 if d.get('all') else 0):                       # the other parts wait in line behind it
                    if series.upcoming(next(x for x in series.all_() if x['id'] == m[1])) is None:
                        break
                    q = series.start(m[1], **own); jobs.add('build', ['build', q.name], q.name)
                return self.send(200, first)
            if m := re.fullmatch(r'/api/series/([0-9a-f]{8})/again', path):              # one part once more: next to the old video, or in its place
                s = next((x for x in series.all_() if x['id'] == m[1]), None); k = int(d.get('part') or 0) - 1; old = s['parts'][k].get('project') if s and 0 <= k < len(s['parts']) else ''
                if old and jobs.busy(old):
                    raise ValueError('this part is in work right now: wait until it is finished')
                req = read_json(paths.OUTPUT / old / 'request.json', {}) if old else {}; p = series.again(m[1], k, bool(d.get('over')), mode='auto', clips=bool(req.get('clips')), voice=req.get('voice'), opts=req.get('opts') or {})
                return self.send(200, {'project': p.name, 'job': jobs.add('build', ['build', p.name], p.name)})
            if path == '/api/backup':
                if d.get('do') == 'back':
                    if jobs.making():
                        raise ValueError('a video is in work: put the copy back when it is finished')
                    backup.back(d.get('name'))
                elif d.get('do') == 'make':
                    backup.make()
                else:
                    backup.switch(d.get('on'))
                return self.send(200, backup.card())
            if path == '/api/pool':
                return self.send(200, pool.when(d.get('when')) if d.get('when') else pool.add(d))
            if m := re.fullmatch(r'/api/pool/([a-z]+)', path):
                return self.send(200, pool.change(m[1], d))
            if path == '/api/limits/add':
                return self.send(200, {'mine': limits.add(d)})
            if path == '/api/limits/check':
                limits.check_free(); return self.send(200, {'ok': True})
            if m := re.fullmatch(r'/api/limits/([0-9a-f]{8})', path):
                return self.send(200, {'mine': limits.change(m[1], use=d.get('use'), drop=bool(d.get('drop')))})
            if path == '/api/channel/refresh':                                # look now instead of a few times a day
                publish.refresh_numbers(); learn.refresh(True); viewers.refresh(True); hits.refresh(True); titles.refresh(True); return self.send(200, {'learn': learn.card(), 'viewers': viewers.card(), 'hits': hits.card()})
            if m := re.fullmatch(r'/api/titles/([\w-]{6,20})', path):                     # another title for a film few people click
                if d.get('do') == 'use':
                    titles.use(m[1], d.get('title'))
                else:
                    titles.dismiss(m[1])
                return self.send(200, {'titles': titles.card()})
            if m := re.fullmatch(r'/api/hits/([\w-]{6,20})', path):                       # the next part of a video that did well: make it, another idea, or no
                if d.get('do') == 'make':
                    p = hits.make(m[1], d.get('idea'), clips=bool(d.get('clips')), voice=d.get('voice'), opts=d.get('opts') if isinstance(d.get('opts'), dict) else {})
                    return self.send(200, {'project': p.name, 'job': jobs.add('build', ['build', p.name], p.name)})
                hits.change(m[1], no=d.get('do') == 'no'); return self.send(200, {'hits': hits.card()})
            if path == '/api/script_info':
                return self.send(200, pipeline.script_info(str(d.get('script') or ''), d.get('format')))
            if path == '/api/voice_sample':
                return self.send(200, {'url': '/voice-samples/' + voice.sample(str(d.get('voice')), str(d.get('language')), str(d.get('format') or 'body')).name})
            if path == '/api/open':
                p = pipeline.project_dir(d.get('project', ''))
                if os.name != 'nt' or not p.is_dir():
                    return self.send(404, {'error': 'folder not found'})
                os.startfile(p); return self.send(200, {'ok': True})
            if path == '/api/daily':
                args = ['daily', '--count', str(min(10, max(1, int(d.get('count') or 3)))), '--length', str(min(180, max(15, int(d.get('length') or 45))))]
                if int(d.get('long') or 0) > 0:
                    args += ['--long', str(min(10, int(d['long']))), '--long-length', str(min(600, max(300, int(d.get('long_length') or 480))))]
                if d.get('language') in director.LANGS:
                    args += ['--language', d['language']]
                return self.send(200, {'job': jobs.add('daily', args)})
            if path == '/api/helper':
                return self.send(200, helper.ask(d.get('messages') or [], str(d.get('page') or ''), str(d.get('project') or '')))
            if path == '/api/alike':                                     # new topics like the videos that did well; with "not": the shown ones of this video are not wanted
                with IDEAS:
                    if d.get('not'):
                        alike.more(str(d['not']))
                    if not d.get('not') or alike.card()['low']:
                        alike.fill()
                    return self.send(200, alike.card())
            if path in ('/api/ideas/more', '/api/ideas/fill') and str(d.get('format')).startswith('my:'):
                mine = d['format'][3:]
                if path.endswith('more'):
                    return self.send(200, presets.ideas(mine, more=True))
                with IDEAS:
                    return self.send(200, {'new': presets.fill(mine) if presets.ideas(mine)['low'] else 0})
            if path in ('/api/ideas/more', '/api/ideas/fill'):
                fmt = d.get('format') if d.get('format') in formats.FORMATS else 'body'
                if path.endswith('more'):
                    return self.send(200, trending.ideas(fmt, more=True))
                with IDEAS:                                       # two open pages must not ask twice
                    return self.send(200, {'new': trending.fill(fmt) if trending.ideas(fmt)['low'] else 0})
            if path == '/api/market':                                    # look again at what people watch, or one video by its link
                if d.get('link') or d.get('note'):
                    item = market.add(d.get('link'), d.get('note')); return self.send(200, {**market.card(bool(d.get('long'))), 'added': item['vid']})
                market.refresh(bool(d.get('long')), force=True, stay=bool(d.get('day'))); return self.send(200, market.card(bool(d.get('long'))))
            if path == '/api/trending/refresh':
                return self.send(200, {'job': jobs.add('trending', ['trending', '--refresh'])})
            if path == '/api/delete':
                delete_project(d.get('project', '')); return self.send(200, {'ok': True})
            if path == '/api/cache/prune':
                return self.send(200, pipeline.clean_cache())
            if m := re.fullmatch(r'/api/jobs/([0-9a-f]{10})/now', path):
                jobs.go_now(m[1]); return self.send(200, {'ok': True})
            if m := re.fullmatch(r'/api/jobs/([0-9a-f]{10})/cancel', path):
                return self.send(200, {'ok': jobs.cancel(m[1])})
            if m := re.fullmatch(r'/api/projects/([^/]+)/(storyboard|run|line|shot|scene|look|thumb|dub|check|shorts|opening|swiped)', path):
                p = pipeline.project_dir(m[1]); action = m[2]
                if not p.is_dir():
                    return self.send(404, {'error': 'no such project'})
                if jobs.busy(p.name):
                    return self.send(409, {'error': 'a job is already running for this video'})
                if action == 'storyboard':
                    return self.send(200, save_storyboard(p, d))
                if action == 'line':
                    sb = director.rewrite_line(read_json(p / 'storyboard.json'), d['shot'], str(d.get('note', ''))[:200])
                    return self.send(200, save_storyboard(p, sb))
                if action == 'scene':
                    sb = read_json(p / 'storyboard.json')
                    if sb.get('engine') != 'scenes':
                        raise ValueError('this video uses AI-built scenes; use Redo visual')
                    sb = save_storyboard(p, story.other_scene(sb, str(d.get('shot', '')))); return self.send(200, {'type': next(s for s in sb['shots'] if s['id'] == d['shot'])['scene']['type']})
                if action == 'look':                                     # no AI call: another look for the whole video, or another animation for one shot
                    sb = read_json(p / 'storyboard.json')
                    if sb.get('engine') != 'scenes':
                        raise ValueError('looks are for the fast video kinds')
                    name = looks.restage(sb, str(d['shot'])) if d.get('shot') else looks.looks()[looks.assign(sb, looks.history(p), new_look=True)['look']]['label']
                    save_storyboard(p, sb); return self.send(200, {'name': name})
                if action == 'thumb':                                    # pick one of the three, or draw three others, with the user's own words when there are any
                    if 'pick' in d:
                        return self.send(200, thumbs.use(p, d['pick']))
                    own = [schema.clean(w, 40) for w in d['words'] if str(w or '').strip()][:3] if isinstance(d.get('words'), list) else None
                    return self.send(200, thumbs.make(p, own=own, again=True, judge=False))
                if action == 'check':                                    # watch the finished film and repair every mistake in it
                    if not paths.final(p).exists() or not read_json(p / 'timeline.json') or (read_json(p / 'storyboard.json') or {}).get('engine') != 'scenes':
                        raise ValueError('make the video first')
                    return self.send(200, {'job': jobs.add('check', ['check', p.name], p.name)})
                if action == 'swiped':                                   # how long somebody stayed in the phone test
                    return self.send(200, growth.swiped(p, d.get('sec', -1)))
                if action == 'opening':                                  # the other opening takes the place of the first one
                    if jobs.busy(p.name):
                        raise ValueError('this video is in work right now: wait until it is finished')
                    opening.swap(p); return self.send(200, {'job': jobs.add('build', ['build', p.name], p.name)})
                if action == 'shorts':                                   # two or three new projects out of this film
                    if why := shorts.possible(p):
                        raise ValueError(why)
                    return self.send(200, {'job': jobs.add('shorts', ['shorts', p.name, '--count', str(min(3, max(1, int(d.get('count') or 2))))], p.name)})
                if action == 'dub':                                      # the same film with an English narrator, as a sound file for YouTube Studio
                    return self.send(200, {'job': jobs.add('dub', ['dub', p.name], p.name)})
                if action == 'shot':
                    sid = str(d.get('shot', ''))
                    if not re.fullmatch(r's\d{2,3}', sid):
                        raise ValueError('bad shot id')
                    note = schema.clean(d.get('note'), 300)
                    (p / 'qa.json').unlink(missing_ok=True)
                    args = ['code', p.name, '--shot', sid] + ([f'--note={note}'] if note else [])
                    jobs.add('code', args, p.name)
                    return self.send(200, {'job': jobs.add('build', ['build', p.name], p.name)})
                step = d.get('step')
                if step == 'replan':
                    for name in ('storyboard.json', 'qa.json', 'final_9x16.mp4', 'final_16x9.mp4'):
                        (p / name).unlink(missing_ok=True)
                    shutil.rmtree(p / 'scene', ignore_errors=True); shutil.rmtree(p / 'media', ignore_errors=True)
                if step == 'real':                                       # 3D toy scenes -> real photos, clips and maps
                    pipeline.real_pictures(p, read_json(p / 'storyboard.json'))
                if step == 'cast':                                       # a cartoon that one narrator read: now every character by his own voice
                    write_json(p / 'request.json', {**read_json(p / 'request.json', {}), 'recast': True})
                if step in ('best', 'spare'):                            # record it with a better voice model, or do not wait for one
                    r = read_json(p / 'request.json', {}); write_json(p / 'request.json', {**r, 'best_voice': step == 'best', 'spare_voice': step == 'spare', **({'voice': voice.BEST} if step == 'best' and str(r.get('voice') or '').startswith('home:') else {})})
                    if w := jobs.waiting(p.name):
                        jobs.go_now(w['id']); return self.send(200, {'job': w['id']})
                args = ['render', p.name] if step == 'render' else ['build', p.name]
                return self.send(200, {'job': jobs.add(args[0], args, p.name)})
            self.send(404, {'error': 'not found'})
        except (ValueError, publish.PostError) as e:
            self.send(400, {'error': jobs.plain(e)})
        except (KeyError, StopIteration, TypeError, AttributeError, IndexError) as e:      # the page and the video do not fit together any more
            print(f'{self.path}: {type(e).__name__} {e}', flush=True); self.send(400, {'error': 'This page is older than the video. Reload the page and try again.'})
        except Exception as e:
            print(f'{self.path}: {type(e).__name__} {e}', flush=True); self.send(500, {'error': jobs.plain(e)})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'          # on Windows SO_REUSEADDR lets two servers share a port
    code = 0


def compiles():
    try:
        for f in (paths.V2 / 'vstudio').glob('*.py'):
            compile(f.read_bytes(), f.name, 'exec')
        return True
    except (SyntaxError, ValueError, OSError):
        return False


def watch(srv):
    """the program was updated on disk: come back with the new code as soon as no video is being made."""
    while True:
        time.sleep(3); now = stamp()
        if now == BOOT:
            continue
        time.sleep(4)
        if stamp() == now and compiles() and jobs.hold():
            srv.code = RESTART; srv.shutdown(); return


def serve():
    paths.OUTPUT.mkdir(exist_ok=True)
    for i in range(20):
        try:
            srv = Server(('127.0.0.1', PORT), H); break
        except OSError:
            time.sleep(.5)
    else:
        print(f'Port {PORT} is used by another program.'); return 1
    jobs.start(); auto.start(); phone.start(); power.start(); threading.Thread(target=watch, args=(srv,), daemon=True).start()
    print(f'Video Studio is ready: {URL}   (keep this window open)', flush=True)
    if os.environ.get('VSTUDIO_OPEN') == '1':
        webbrowser.open(URL)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    srv.server_close(); return srv.code


def ask(path, body=None):
    """(status, answer) of the studio that already uses the port; (0, None) when nobody does."""
    req = urllib.request.Request(URL + path, None if body is None else json.dumps(body).encode(), {'X-VStudio': '1', 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, ValueError):
        return 0, None


def old_pid():
    """the process that listens on our port, and only when it really is a Video Studio."""
    if os.name != 'nt':
        return 0
    out = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace').stdout
    pid = next((int(r.split()[-1]) for r in out.splitlines() if re.search(rf'127\.0\.0\.1:{PORT}\s+0\.0\.0\.0:0\s', r)), 0)
    if not pid:
        return 0
    cmd = subprocess.run(['powershell', '-NoProfile', '-Command', f'(Get-CimInstance Win32_Process -Filter "ProcessId={pid}").CommandLine'], capture_output=True, text=True, errors='replace').stdout
    return pid if 'vstudio.server' in cmd else 0


def take_over(show):
    """True when this start may go on. The same version is already open: just show it. An older one: replace it, but never while it makes a video."""
    code, v = ask('/api/version')
    if v and v.get('code') == BOOT:
        print(f'Video Studio is already open: {URL}')
        if show:
            webbrowser.open(URL)
        return False
    if not code or not v and ask('/api/options')[0] != 200:                 # nobody there, or a different program (serve() reports that)
        return True
    print('An older version is still running. Replacing it with the new one ...', flush=True); told = False
    while any(j['status'] in ('queued', 'running') for j in ask('/api/jobs')[1] or []):
        if not told:
            print('A video is still being made. The new version starts by itself when it is finished; keep this window open.', flush=True); told = True
        time.sleep(4)
    if ask('/api/stop', {})[0] != 200 and (pid := old_pid()):
        subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
    for _ in range(30):
        if not ask('/api/version')[0]:
            return True
        time.sleep(.3)
    print('The older version could not be closed. Close its black window and start again.'); return False


def main():
    """the window the user sees: runs the studio and brings it back after an update."""
    if os.environ.get('VSTUDIO_CHILD') == '1':
        sys.exit(serve())
    show = '--open' in sys.argv and not os.environ.get('VSTUDIO_QUIET')           # started by Windows: no browser tab
    if not take_over(show):
        return
    while True:
        try:
            code = subprocess.call([sys.executable, '-m', 'vstudio.server'], cwd=paths.V2, env={**os.environ, 'VSTUDIO_CHILD': '1', 'VSTUDIO_OPEN': '1' if show else ''})
        except KeyboardInterrupt:
            return
        show = False
        if code != RESTART:
            sys.exit(code)
        print('Updated to the newest version.', flush=True)


if __name__ == '__main__':
    main()
