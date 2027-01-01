"""Drives engine/render.mjs: snapshots, per-shot cached renders, concat, audio master, sheet/thumb/metadata."""
import json, re, subprocess, tempfile, time
from collections import Counter
from pathlib import Path
from . import cta, looks, mascot, opening, paths, quiz, styles
from .health import chrome_path
from .util import clock, log, run, sha, read_json, write_json, media_duration, swap


MONTH = r'(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*'
YEAR = re.compile(r'(?:\b(?:in|since|by|until|year|saal|san|around|' + MONTH + r')\s+(1[0-9]\d\d|20[0-4]\d)(?![\d,]))|(?:(?<![\d,.])(1[0-9]\d\d|20[0-4]\d)\s+(?:mein|me|ma|ke baad|se pehle|में|के बाद|માં)(?!\w))', re.I)


def era(sb):
    """the year a story plays in, 0 for today: old stories get the ships and barrels of their time."""
    years = []
    for s in sb['shots']:
        years += [int(a or b) for a, b in YEAR.findall(str(s.get('line', '')))]; y = re.fullmatch(r'(1[0-9]\d\d|20[0-4]\d)', str((s.get('scene') or {}).get('year') or '').strip()); years += [int(y[1])] if y else []
    mid = sorted(years)[(len(years) - 1) // 2] if years else 0; return mid if mid < 1950 else 0


def main_pictures(sb, media):
    """photos of what the whole film is about. Only these may stand behind other sentences: a steering wheel shown once must not turn up behind every graphic."""
    words = lambda s: {w for w in re.findall(r'[^\W\d_]{4,}', str(s or '').lower())} - {'this', 'that', 'with', 'from', 'what', 'history', 'story'}
    q = {s['id']: words(s.get('media_query')) for s in sb['shots']}; about = words(sb.get('title')) | words(sb.get('idea')) | words(sb.get('yt_title')); n = Counter(w for x in q.values() for w in x)
    return [k for k in media or {} if k.startswith('front') or any(w in about or n[w] > 2 for w in q.get(k, ()))]


def page_data(project: Path, sb, tl, style, geo=None, media=None):
    base = 'https://vs.local/project/'
    scripts = [f'/styles/{style["id"]}/kit.js']
    scripts += [f'/project/scene/shot_{s["id"]}.js' for s in sb['shots'] if (project / 'scene' / f'shot_{s["id"]}.js').exists()]
    images = {k: base + v['file'] for k, v in (media or {}).items() if (project / v['file']).exists()}
    if geo and (project / 'world.jpg').exists():
        images['__world'] = base + 'world.jpg'
    from . import ends
    if any(ends.is_card(s) for s in sb['shots']):          # the cards of the channel show its logo and, at the end of a film, one of its pictures
        _, logo = cta.channel(); pics = [v['file'] for k, v in sorted((media or {}).items()) if (project / v['file']).exists()]
        if logo:
            a, b = project / 'logo.png', logo.read_bytes()
            if not a.exists() or a.read_bytes() != b:                     # two versions of a film may be drawn at the same time
                a.write_bytes(b)
            images['__logo'] = base + 'logo.png'
        if pics and sb.get('wide'):
            images['__end'] = base + pics[len(pics) // 2]
    times = {t['id']: t for t in tl['shots']}
    art = (sb.get('art') or {}) if sb.get('engine') == 'scenes' else {}; seed = art.get('seed') or int(sha(sb['title'], project.name)[:8], 16); L = looks.looks().get(sb.get('look')) if sb.get('engine') == 'scenes' else None; nxt = [s['transition'] for s in sb['shots'][1:]] + ['cut']
    part, ch = {}, 0                                      # shot index -> (chapter number, its title, is it the first shot)
    for n, c in enumerate(sb.get('chapters') or []):
        end = sb['chapters'][n + 1]['shot'] if n + 1 < len(sb['chapters']) else len(sb['shots'])
        part.update({i: (n, c['title'], i == c['shot']) for i in range(c['shot'], end)})

    def own(i, s):
        out = {}; many = art.get('chapters'); turn = many[part[i][0] % len(many)] if i in part and many else next((x for x in reversed(art.get('sections') or []) if i >= x['from']), None)
        if turn:                                                          # this chapter or section has its own layout, camera, colours
            out['dir'] = {k: v for k, v in turn.items() if v and k not in ('from', 'look')}
            if turn.get('look') in looks.looks():
                out['look'] = looks.looks()[turn['look']]
        if i in part and part[i][2] and i and part[i][1]:
            out['chapter'] = {'n': part[i][0], 'title': part[i][1]}
        if (out.get('dir') or art).get('layout') == 'page':
            out['start'] = times[s['id']]['start']
        out.update(mascot.drawn(sb, s))
        if i == 0 and sb.get('engine') == 'scenes':                       # the first seconds: the thumbnail's words in large letters, and one of four ways to move
            w = [x for x in ((sb.get('thumb') or {}).get('words') or []) if x]; n = int((sb.get('opening') or {}).get('word') or 0); out['hook'] = {'text': (w[n:] or w)[0] if w else sb['title'], 'v': seed % 12, **opening.drawn(sb, media)}
            sc = s.get('scene') or {}
            if w and sc.get('type') in ('photo', 'portrait') and sc.get('title') and not sc.get('value') and (looks.variants().get(sc['type'], {}).get(sc.get('v')) or {}).get('needs') != 'title':
                out['scene'] = {**sc, 'title': '', 'sub': ''}           # one large line is stronger than two
        return out
    if sb.get('film'):
        scripts += ['/project/scene/film.js'] if (project / 'scene' / 'film.js').exists() else []
    from . import clips, publish
    film = clips.frames(project, sb, tl, media or {})
    return {
        'names': publish.names([v.get('credit') or '' for v in (media or {}).values()] + ([read_json(paths.ASSETS / 'anatomy' / 'body.json', {}).get('credit', '')] if any((s.get('scene') or {}).get('type') in ('organ', 'body_scan', 'travel', 'organ_compare', 'body_graph', 'body_clock') for s in sb['shots']) else [])) if sb.get('engine') == 'scenes' else '', 'toon': sb.get('toon'), 'film': sb.get('film'),
        'title': sb['title'], 'era': era(sb), 'brand': {'name': cta.channel()[0], 'end': images.get('__end', '')}, 'wide': bool(sb.get('wide')), 'fps': tl['fps'], 'seed': seed, 'cast': sb['cast'], 'geo': geo, 'images': images, 'main': main_pictures(sb, media), 'focus': {k: v.get('focus') for k, v in (media or {}).items()},
        'tone': {k: 'new' if re.search(r'cc[ -]?by|, by(-sa)? \d|cc0', v.get('credit', ''), re.I) else 'old' for k, v in (media or {}).items()}, 'scripts': scripts,
        'style': {k: style[k] for k in ('id', 'name', 'dimension', 'look', 'palette', 'captions')} | ({'format': sb.get('format'), 'art': L, 'dir': {k: art[k] for k in ('layout', 'medium', 'caption', 'motion', 'backdrop', 'panel') if art.get(k)}} if sb.get('engine') == 'scenes' else {}),
        'shots': [{**s, **own(i, s), **({'caption_mode': 'none'} if not (sb.get('opts') or {}).get('captions', True) else {}), 'dur': times[s['id']]['dur'], 'words': times[s['id']]['words'], **({'out': n} if n in looks.COVER else {}), **({'clip': {**film[s['id']], 'url': f'{base}media/frames_{s["id"]}/'}} if s['id'] in film else {})} for i, (s, n) in enumerate(zip(sb['shots'], nxt))],
    }


def _node(project: Path, data, job, timeout):
    """runs the renderer and yields its JSON events."""
    with tempfile.TemporaryDirectory(prefix='vs_job_') as d:
        data_f, job_f = Path(d) / 'data.json', Path(d) / 'job.json'
        data_f.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        job_f.write_text(json.dumps({**job, 'kit': str(paths.KIT), 'chrome': chrome_path(), 'project': str(project.resolve()), 'data': str(data_f)}), encoding='utf-8')
        p = subprocess.Popen(['node', str(paths.ENGINE / 'render.mjs'), 'run', str(job_f)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
        import threading
        err = []
        th = threading.Thread(target=lambda: err.extend(p.stderr), daemon=True); th.start()
        end, over = clock() + timeout, threading.Event()

        def watch():                                                      # a runaway scene script cannot hang the studio
            while not over.wait(5):
                if clock() > end:
                    p.kill(); return
        threading.Thread(target=watch, daemon=True).start()
        try:
            for line in p.stdout:
                try:
                    yield json.loads(line)
                except ValueError:
                    pass
            p.wait()
        finally:
            over.set()
        th.join(2)
        if p.returncode not in (0, 2):
            raise RuntimeError('renderer crashed: ' + ''.join(err)[-500:])


def snap(project: Path, data, ids):
    out = project / 'snaps'; out.mkdir(exist_ok=True)
    fps = data['fps']
    shots = []
    for s in data['shots']:
        if s['id'] in ids:
            n = max(1, round(s['dur'] * fps))
            shots.append({'id': s['id'], 'frames': [min(n - 1, int(.35 * fps)), min(n - 1, int(n * .68))]})
    results, problems = {}, []
    for ev in _node(project, data, {'mode': 'snap', 'out': str(out.resolve()), 'shots': shots, 'workers': 2 if len(shots) > 3 else 1}, 120 + 25 * len(shots)):
        if ev['ev'] == 'snap':
            results[ev['id']] = ev['results']
        elif ev['ev'] in ('error', 'load_errors', 'pageerror'):
            problems.append(ev)
    for s in shots:
        if s['id'] not in results:
            msg = next((e.get('msg') for e in problems if e.get('id') == s['id']), 'no snapshot produced')
            results[s['id']] = [{'issues': [{'code': 'script_error', 'critical': True, 'msg': msg}]}]
    for e in problems:
        if e['ev'] == 'load_errors':
            for m in e['errors']:
                log(f'scene load error: {m}', 'snap', 'warn')
    return results


def engine_hash():
    files = sorted(p for p in paths.ENGINE.rglob('*') if p.suffix in ('.js', '.mjs', '.html'))
    return sha(*[p.read_bytes() for p in files])


def shot_key(project: Path, data, shot, eh):
    scene = project / 'scene' / f'shot_{shot["id"]}.js'
    img = project / 'media' / f'{shot["id"]}.jpg'; film = project / 'media' / f'{shot["id"]}.mp4'
    board = sorted({project / 'media' / u.rsplit('/', 1)[-1] for u in data['images'].values() if '/project/media/' in u}) if (shot.get('scene') or {}).get('type') in ('board', 'versus', 'photo', 'decide') else []      # these show other shots' photos too
    index = [s['id'] for s in data['shots']].index(shot['id']); logo = project / 'logo.png'; card = [data.get('brand'), logo.read_bytes() if logo.exists() else b''] if (shot.get('scene') or {}).get('type') in ('intro', 'outro') else []
    world = [data.get('film'), [[s['id'], s['dur'], s['words'], s.get('scene')] for s in data['shots']], (project / 'scene' / 'film.js').read_bytes() if (project / 'scene' / 'film.js').exists() else b''] if (shot.get('scene') or {}).get('type') == 'film' else []          # one world: every scene depends on the whole description
    return sha(*card, *world, shot, index, data.get('era'), data['style'], data['wide'], data['title'] if 'rail' in str((data['style'].get('dir') or {}).get('layout')) else '', data['cast'], data['seed'], data['geo'] is not None, eh,
               scene.read_bytes() if scene.exists() else b'', img.read_bytes() if img.exists() else b'', *([film.read_bytes()] if shot.get('clip') and film.exists() else []), *[b.read_bytes() for b in board if b.exists()],
               (paths.STYLES / data['style']['id'] / 'kit.js').read_bytes())[:20]


def workers():
    """Chrome pages rendering side by side: 3 on a normal PC, fewer when memory or cores are short."""
    import ctypes, os
    gb = 8.0
    if os.name == 'nt':
        class M(ctypes.Structure):
            _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ('total', 'free', 'a', 'b', 'c', 'd', 'e')]
        m = M(n=ctypes.sizeof(M)); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); gb = m.free / 1e9
    return max(1, min(3, (os.cpu_count() or 4) // 3, int(gb // 1.5)))


def check_frames(n, fps):
    return [min(n - 1, int(.35 * fps)), min(n - 1, int(n * .68))]


def trim_cache(project, keep, cap_mb=400):
    """after a finished video: drop this project's outdated shots, then the oldest shots of other videos above the cap. They can always be rendered again."""
    keep = {Path(f).name for f in keep}; rest = []
    for f in (paths.CACHE / 'shots').glob('*.mp4'):
        if f.name in keep:
            continue
        if f.name.startswith(f'{project.name[-6:]}_'):
            f.unlink(missing_ok=True)
        else:
            rest.append((f.stat().st_mtime, f.stat().st_size, f))
    total = 0
    for m, size, f in sorted(rest, key=lambda x: x[0], reverse=True):
        total += size
        if total > cap_mb * 1e6 and time.time() - m > 3600:          # never touch what another running video may need
            f.unlink(missing_ok=True)


def render_shots(project: Path, data, only=None, snaps=None):
    """renders missing shots into the cache; returns the ordered list of mp4 paths. With `snaps` (a dict) every shot is checked right
    before it is encoded; a shot with a critical problem is not rendered and its file is missing from disk (the caller replaces the scene)."""
    cache = paths.CACHE / 'shots'; cache.mkdir(parents=True, exist_ok=True)
    eh = engine_hash(); files, todo = [], []; lo = 55 if 'format' in data['style'] else 76            # where this step starts on the progress bar
    for s in data['shots']:
        f = cache / f'{project.name[-6:]}_{s["id"]}_{shot_key(project, data, s, eh)}.mp4'
        files.append(f)
        if only and s['id'] in only:
            f.unlink(missing_ok=True)
        if not f.exists():
            todo.append({'id': s['id'], 'n': max(1, round(s['dur'] * data['fps'])), 'out': str(f.resolve())})
    log(f'rendering {len(todo)} shots, {len(files) - len(todo)} from cache', 'render', done=len(files) - len(todo), total=len(files), lo=lo)
    done = len(files) - len(todo)
    if todo:
        frames = sum(t['n'] for t in todo); (project / 'snaps').mkdir(exist_ok=True)
        if snaps is not None:
            for t in todo:
                t['frames'] = check_frames(t['n'], data['fps'])
        for ev in _node(project, data, {'mode': 'render', 'shots': todo, 'workers': workers(), 'out': str((project / 'snaps').resolve())}, 600 + frames * 2):
            if ev['ev'] == 'shot':
                done += 1
                log(f'{ev["id"]} rendered: {ev["frames"]} frames in {ev["sec"]}s ({ev["encoder"]})', 'render', done=done, total=len(files), lo=lo)
            elif ev['ev'] == 'snap' and snaps is not None:
                snaps[ev['id']] = ev['results']
            elif ev['ev'] == 'error':
                if snaps is not None:
                    snaps[ev['id']] = [{'issues': [{'code': 'script_error', 'critical': True, 'msg': ev['msg']}]}]
                log(f'{ev["id"]} failed to render: {ev["msg"]}', 'render', 'error')
    missing = [f for f in files if not f.exists()]
    if missing and snaps is None:
        raise RuntimeError(f'{len(missing)} shots failed to render; see log')
    return files


SFX_RANK = {'boom': 5, 'impact': 4, 'riser': 4, 'heartbeat': 3, 'ding': 2, 'whoosh': 2, 'splash': 2, 'footsteps': 1}   # pop/click/glitch/swish: never auto


def sfx_plan(sb, tl):
    """Few, meaningful sound effects: a hit on the hook, the director's strongest cues, one soft whoosh on big
    camera moves. At most ~1 per 10 s, at least 3.5 s apart, max one per shot. Everything else is voice + music."""
    times = {t['id']: t for t in tl['shots']}; n = len(sb['shots'])
    cues = []
    for i, s in enumerate(sb['shots']):
        t = times[s['id']]
        best = max((c for c in s['sfx'] if c['name'] in SFX_RANK), key=lambda c: SFX_RANK[c['name']], default=None)
        if best:
            bonus = 3 if i == 0 else 2 if i >= n - 1 or abs(i - round(n * .7)) <= 1 else 0     # hook, twist, payoff
            cues.append((SFX_RANK[best['name']] + bonus, {'name': best['name'], 'at': t['start'] + min(best['at'], max(0, t['dur'] - .4)), 'gain': .8}))
        elif i and s['transition'] in (*looks.MOVES, *looks.COVER):
            cues.append((1, {'name': 'whoosh', 'at': max(0, t['start'] - .2), 'gain': .45}))
    if not any(c['at'] < 1.5 for _, c in cues):
        cues.append((6, {'name': 'impact', 'at': 0.05, 'gain': .6}))
    film = bool(sb.get('film')); budget = max(2, round(tl['duration'] / (4.5 if film else 10 if tl['duration'] < 200 else 14))); picked = []
    for _, c in sorted(cues, key=lambda x: -x[0]):
        if len(picked) < budget and all(abs(c['at'] - p['at']) >= (2.2 if film else 3.5) for p in picked):
            picked.append(c)
    return sorted(picked, key=lambda c: c['at'])


def mix_audio(project: Path, sb, tl, style, voice=None, out=None):
    times = {t['id']: t for t in tl['shots']}
    voice = voice or [{'wav': str((project / 'audio' / times[s['id']]['wav']).resolve()), 'at': times[s['id']]['start'] + times[s['id']]['lead']} for s in sb['shots']]
    sfx = sfx_plan(sb, tl) + cta.sounds(sb, tl) + quiz.sounds(sb, tl)
    wav = out or project / 'audio' / 'mix.wav'; art = sb.get('art') or {}; o = (sb.get('opts') or {}).get('music'); mood = o if o and o != 'off' else sb.get('music') or style['audio']['music']; seed = art.get('seed') or int(sha(sb['title'])[:6], 16)
    starts = [times[sb['shots'][c['shot']]['id']]['start'] for c in sb.get('chapters') or [] if c['shot'] < len(sb['shots'])]
    spec = {'loop': bool(sb.get('loop')), 'parts': [0, *[x for x in starts if x > 20]], 'kit': seed % 4, 'duration': tl['duration'], 'voice': voice, 'sfx': sfx, 'music': mood, 'tune': int(sha(sb['title'])[:6], 16), 'music_gain': 0 if o == 'off' else style['audio']['music_gain'],
            'sfx_gain': style['audio']['sfx_gain'], 'seed': seed, 'out': str(wav.resolve())}
    run([paths.venv_python(), Path(__file__).with_name('audio_mix.py')], input=json.dumps(spec), timeout=600)
    return wav


def _loudnorm(wav: Path):
    """to -14 LUFS with one fixed gain and a peak limiter at -1.5 dB. (loudnorm changes its gain all the time when the peaks are high: the music pumps.)"""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(wav), '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    now = float(r.stderr[r.stderr.rindex('Summary:'):].split('I:')[1].split()[0]); g = max(-20.0, min(20.0, -14 - now)) if now > -60 else 0.0
    return f'volume={g:.2f}dB,aresample=192000,alimiter=limit=0.82:attack=4:release=70:level=disabled,aresample=48000'


_card = {'on': True}                                                        # does this PC's graphics card write videos? Found out by the first one


def codecs(secs, small=False):
    """the ways to write the finished film, the quickest first. Both give the same picture (VMAF 98.4 against 97.4); the card needs a third of the time and a third more space."""
    crf, cq, top = (22, 28, 5) if small else (21, 28, 7) if secs > 200 else (20, 27, 9) if secs > 75 else (19, 25, 12)        # both sites encode it again; above this nobody sees a difference
    rate = ['-maxrate', f'{top}M', '-bufsize', f'{2 * top}M']
    return ([['-c:v', 'h264_nvenc', '-preset', 'p3', '-tune', 'hq', '-rc', 'vbr', '-cq', str(cq), '-b:v', '0', *rate, '-spatial-aq', '1', '-temporal-aq', '1', '-bf', '3']] if _card['on'] else []) + [['-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), *rate]]


def assemble(project: Path, files, wav: Path, tl, sb=None, out=None):
    out = out or paths.final(project); secs = tl['duration']; ways = codecs(secs, out != paths.final(project))          # Instagram gets it smaller anyway, and it is only kept until it is posted
    with tempfile.TemporaryDirectory() as d:
        lst = Path(d) / 'list.txt'
        lst.write_text(''.join(f"file '{f.resolve().as_posix()}'\n" for f in files), encoding='utf-8')
        tmp = out.with_name('final.part.mp4' if out == paths.final(project) else out.stem + '.new.mp4'); tone = 'scale=in_range=auto:out_range=tv:out_color_matrix=bt709,format=yuv420p'
        s = (read_json(project / 'request.json', {}) or {}).get('series'); more, graph = cta.layers({**sb, **({'series': s} if s else {})}, tl, files, Path(d)) if sb else ([], ''); picture = ['-filter_complex', f'[0:v]{tone}[base];{graph}', '-map', '[v]', '-map', '1:a'] if graph else ['-map', '0:v', '-map', '1:a', '-vf', tone]
        loud = _loudnorm(wav)
        for n, way in enumerate(ways):
            try:
                run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', wav, *more, *picture,
                     *way, '-g', '60', '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-af', loud,
                     '-c:a', 'aac', '-b:a', '192k', '-t', f'{tl["duration"]:.3f}', '-movflags', '+faststart', tmp], timeout=max(1800, int(secs * 8))); break
            except RuntimeError as e:
                if n == len(ways) - 1:
                    raise
                _card['on'] = False; log(f'the graphics card cannot write this film ({str(e)[-90:]}); the processor does it', 'audio')
        swap(tmp, out)
    return out


def eval_rate(r):
    a, _, b = str(r).partition('/'); return float(a) / float(b or 1) if float(b or 1) else 0.0


def measure(video: Path):
    """ffprobe + integrated loudness of the finished file."""
    st = json.loads(run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name,width,height,avg_frame_rate,duration', '-of', 'json', video]))['streams']
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(video), '-af', 'ebur128=peak=true', '-vn', '-f', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    tail = r.stderr[r.stderr.rindex('Summary:'):]
    val = lambda k: float(tail.split(k)[1].split()[0])
    v = next(s for s in st if s['codec_type'] == 'video')
    info = {'width': v['width'], 'height': v['height'], 'fps': round(eval_rate(v['avg_frame_rate']), 2), 'picture': round(float(v.get('duration') or 0), 2), 'has_audio': any(s['codec_type'] == 'audio' for s in st),
            'duration': round(media_duration(video), 2), 'lufs': val('I:'), 'true_peak': val('Peak:')}
    info['ok'] = (info['width'], info['height']) in ((1080, 1920), (1920, 1080)) and info['has_audio'] and -16 <= info['lufs'] <= -12 and info['true_peak'] <= 0 \
        and abs(info['picture'] - info['duration']) < .25 and abs(info['fps'] - 30) < .1          # picture and sound must have the same length
    return info


def extras(project: Path, sb, tl, media):
    final = paths.film(project); wide = bool(sb.get('wide')); size = '640:360' if wide else '360:640'
    n = 8; dur = tl['duration']
    run(['ffmpeg', '-v', 'error', '-y', '-i', final, '-vf', f'fps={n}/{dur:.3f},scale={size},tile=4x2:padding=6', '-frames:v', '1', '-q:v', '3', project / 'sheet.jpg'])
    run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{min(1.2, dur / 3):.2f}', '-i', final, '-frames:v', '1', '-vf', f'scale={size}', '-q:v', '3', project / 'thumb.jpg'])
    credits = ''.join(f'- {c}\n' for c in dict.fromkeys(m['credit'] for m in (media or {}).values() if m.get('credit')))
    types = {(s.get('scene') or {}).get('type') for s in sb['shots']} if sb.get('engine') == 'scenes' else set()
    if types & {'body_scan', 'organ', 'travel', 'body_graph', 'body_clock', 'organ_compare', 'habit'}:
        credits += f'- {read_json(paths.ASSETS / "anatomy" / "body.json", {}).get("credit", "")}\n'
    if types & {'map_route', 'map_zone', 'map_gap', 'map_size', 'globe'}:
        credits += '- Map data: Natural Earth (public domain); Earth imagery: NASA (public domain)\n'
    from .publish import hashtags
    tags = ' '.join(hashtags(sb, '' if wide else 'shorts'))
    (project / 'metadata.md').write_text(f'# {sb["yt_title"]}\n\n{sb["description"]}\n\n{tags}\n' + (f'\nCredits:\n{credits}' if credits else ''), encoding='utf-8')
