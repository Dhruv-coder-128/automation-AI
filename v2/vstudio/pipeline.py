"""Stages. Every stage is idempotent and resumable: it reads project files, writes project files."""
import datetime, json, random, re, shutil, time, unicodedata
from pathlib import Path
from . import agy, clips, cta, hits, insta, jobs, voice_gemini, paths, styles, story, script, looks, thumbs, series, show, shorts, director, schema, voice, coder, media, critic, render, llm, formats, trending, opening, options, power, presets, toon, paint, world
from .util import log, read_json, write_json

LENGTHS = (30, 45, 60, 90, 120, 180)             # three minutes is the limit for YouTube Shorts and Instagram Reels
LONG = (300, 480, 600)                           # 16:9 films for YouTube only


def slugify(t):
    s = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:36] or 'video'


def project_dir(pid) -> Path:
    if not re.fullmatch(r'[A-Za-z0-9._-]{3,90}', pid or '') or pid.startswith('.'):
        raise ValueError('bad project id')
    return paths.safe_path(paths.OUTPUT, pid)


def script_info(text, fmt=None):
    """what a pasted script is, without asking the AI: language, length, and whether it holds scene directions."""
    text = script.tidy(text); shots = script.labelled(text) if script.directed(text) else None; said = ' '.join(s['line'] for s in shots) if shots else text
    lang = script.language(said or text); n = len(script.words(said)); secs = round(n / story.pace(lang, fmt if fmt in story.SCENES else 'scale')) if lang != 'gu' or not re.search('[a-z]{3}', said) else round(len(re.findall('[aeiouy]+|[0-9]', said.lower())) / 4.5)      # Gujarati in English letters is written with many small words
    return {'words': n, 'seconds': secs, 'language': lang, 'directed': script.directed(text), 'scenes': len(shots or []), 'silent': bool(shots) and not said.strip(), 'wide': n > 620}


def _narrator():
    from . import auto as daily
    return daily.settings()['narrator']


def new(req: dict, auto=None) -> Path:
    req = presets.apply(req); text = script.tidy(req.get('script'))
    if len(text) > 45000:
        raise ValueError('the text is too long: at most 45,000 characters, about fifteen minutes of video')
    if text:                                                    # the user's own script: its language and length decide, its words are never changed
        info = script_info(text, req.get('format')); n = info['words']
        if not info['directed'] and n < 12:
            raise ValueError('the script is too short: write at least three sentences')
        wide = bool(req.get('wide')) or n > 620 and not info['silent']           # more than three minutes: a 16:9 film
        if not info['silent'] and (n > 2300 or info['seconds'] > 900):
            raise ValueError(f'the script has {n} words (about {round(info["seconds"] / 60, 1)} minutes). The longest film is 15 minutes: keep it under 2,200 words')
        own = {'script': text, 'format': req.get('format') if req.get('format') in story.SCENES else 'auto', 'language': info['language'] if not info['silent'] else req.get('language'), 'length': req.get('length') if info['silent'] else max(15, min(900 if wide else 180, info['seconds'])), 'wide': wide}
        req = {**req, **own, 'style': '', 'idea': req.get('idea') or ' '.join(text.split()[:14])}
    idea = schema.clean(req.get('idea'), 4000)
    style = styles.load(req.get('style') or (formats.FORMATS['scale']['style'] if text else 'roblox-cinematic'))
    if not idea:
        raise ValueError('idea is empty')
    lang = req.get('language') if req.get('language') in director.LANGS else 'en'
    fmt = req.get('format') if req.get('format') in formats.FORMATS else formats.format_for_style(style['id'])
    if req.get('format') in formats.FORMATS and not req.get('style'):
        style = styles.load(formats.FORMATS[fmt]['style'])
    if not text and not req.get('allow_template') and (req.get('style') or not story.is_pro(fmt)) and not (story.is_pro(fmt) and style['id'] == formats.FORMATS[fmt]['style']):      # the kinds in which the AI built 3D figures are gone
        fmt = formats.NOW.get(fmt, 'history'); style = styles.load(formats.FORMATS[fmt]['style'])
    pro = story.is_pro(fmt) and style['id'] == formats.FORMATS[fmt]['style'] and not req.get('allow_template')      # scene library; any other style = AI-coded scenes
    if text and fmt not in story.SCENES or text and req.get('format') == 'auto':
        fmt = 'auto'
    pro = pro or bool(text); voices = voice.VOICES[lang]
    length = int(req.get('length') or 30); wide = pro and fmt not in formats.SHORT_ONLY and (bool(req.get('wide')) or length > 180); length = min(900 if text else 600, max(60 if text else 300, length)) if wide else min(180, max(15, length))
    r = {'idea': idea, 'style': style['id'], 'language': lang, 'voice': req.get('voice') if req.get('voice') in voices else 'home:auto' if auto and _narrator() == 'home' else voice.default_voice(lang),
         'length': length, 'mode': 'auto' if req.get('mode') == 'auto' else 'guided',
         'format': fmt, 'engine': 'scenes' if pro else 'custom', 'allow_template': bool(req.get('allow_template')), 'created': datetime.datetime.now().isoformat(timespec='seconds'), **({'wide': True} if wide else {}), **({'script': text} if text else {}), **({'auto': auto} if auto else {}), **({'clips': True} if req.get('clips') and pro and fmt != 'cartoon' else {}), **({'opts': o} if (o := options.clean(req['opts'] if isinstance(req.get('opts'), dict) else read_json(paths.DATA / 'auto.json', {}).get('opts') if auto else None)) and pro else {}), **({'preset': req['preset']} if isinstance(req.get('preset'), dict) else {}), **({'toon': t} if fmt == 'cartoon' and (t := toon.wishes(req.get('toon'))) else {}), **({'series': req['series']} if isinstance(req.get('series'), dict) and not text else {})}
    pid = f'{datetime.date.today():%Y-%m-%d}-{slugify(idea)}-{random.randrange(1 << 24):06x}'
    p = paths.OUTPUT / pid; p.mkdir(parents=True)
    write_json(p / 'request.json', r)
    return p


def recent_titles(exclude, n=20):
    items = sorted(paths.OUTPUT.glob('*/storyboard.json'), key=lambda f: f.stat().st_mtime, reverse=True)
    return [read_json(f, {}).get('title', '') for f in items if f.parent != exclude][:n]


def _need(p, name, hint):
    d = read_json(p / name)
    if d is None:
        raise RuntimeError(f'{name} missing: run "{hint}" first')
    return d


def state(p: Path):
    if paths.final(p).exists():
        return 'done'
    if (p / 'qa.json').exists():
        return 'awaiting_snaps'
    if (p / 'storyboard.json').exists():
        return 'awaiting_script'
    return 'new'


def plan(p: Path, force=False):
    if (p / 'storyboard.json').exists() and not force:
        return read_json(p / 'storyboard.json')
    req = _need(p, 'request.json', 'new')
    log('writing script and storyboard', 'plan', pct=5)
    if req.get('engine') == 'scenes':
        sb = story.write(req, recent_titles(p), exclude=p)
        if req.get('format') == 'auto':                         # the script itself decided what kind of video this is
            req.update(format=sb['format'], style=formats.FORMATS[sb['format']]['style']); sb['style'] = req['style']; write_json(p / 'request.json', req)
    else:
        sb = director.write(req, recent_titles(p))
    write_json(p / 'storyboard.json', sb)
    log(f'storyboard ready: "{sb["title"]}", {len(sb["shots"])} shots', 'plan', pct=14)
    return sb


def complete(p: Path):
    """lines typed in by hand since the last build (see story.complete)."""
    sb = read_json(p / 'storyboard.json', {})
    if any(not (p / 'scene' / f'shot_{i}.js').exists() for i in story.toys(sb)):
        real_pictures(p, sb)
    if sb.get('engine') == 'scenes' and any(s.get('fresh') for s in sb['shots']):
        story.complete(sb); looks.assign(sb, looks.history(p)); write_json(p / 'storyboard.json', sb)


def real_pictures(p: Path, sb):
    """3D toy scenes of an older film -> real photos, clips and maps (the button on its page). The next build fills them in."""
    ids = story.real(sb); (p / 'media' / 'clips.json').unlink(missing_ok=True)
    for i in ids:
        (p / 'scene' / f'shot_{i}.js').unlink(missing_ok=True)
    write_json(p / 'storyboard.json', sb); return ids


def vary_old(p: Path, same_look=False):
    """a video from before every animation had to be a different one: the first time it is built again, scenes that come twice get another one. Its words, its voice and what its creator asked for stay."""
    sb = read_json(p / 'storyboard.json', {})
    if sb.get('engine') != 'scenes' or sb.get('varied') or read_json(p / 'timeline.json') is None:
        return
    apart = any([story.far(s['scene']) for s in sb['shots'] if s.get('scene')]); worn = looks.again(sb)
    if apart or worn or looks.surplus(sb):
        art = sb.get('art') or {}; keep = {k: art[k] for k in ('narrator', 'tone') if k in art}; few = same_look or len({sb['shots'][i]['id'] for i in worn} | set(looks.surplus(sb))) <= max(2, len(sb['shots']) // 8); past = looks.history(p)
        if few:                                                  # one or two scenes: the video keeps the look it is known by
            for i in worn:
                sb['shots'][i]['scene'].pop('v', None)
        story.vary(sb); looks.assign(sb, past, new_look=not few)
        if few and looks.again(sb):                                # it can only be told apart when all scenes are staged anew; colours and director stay
            for s in sb['shots']:
                (s.get('scene') or {}).pop('v', None)
            looks.cast(sb, looks.shown(past, sb.get('format')))
        if sb.get('art'):
            sb['art'] = {**{k: v for k, v in sb['art'].items() if k not in ('narrator', 'tone')}, **keep}
    sb['varied'] = True; write_json(p / 'storyboard.json', sb)


def do_voice(p: Path):
    sb = schema.validate(_need(p, 'storyboard.json', 'plan'))
    req = read_json(p / 'request.json', {})
    log('recording narration', 'voice', pct=18)
    words = voice.synth(p, sb, req.get('voice'))
    tl = voice.timeline(sb, words)
    write_json(p / 'timeline.json', tl)
    log(f'narration ready: {tl["duration"]:.1f}s', 'voice', pct=26)
    return tl


def assets(p: Path):
    sb = _need(p, 'storyboard.json', 'plan')
    if sb.get('toon'):
        if toon.painted(sb):
            log('painting the pictures of the cartoon', 'assets', pct=28); t0 = time.time()

            def say(i, n):
                left = (time.time() - t0) / i * (n - i); log(f'picture {i} of {n} is painted' + (f', about {max(1, round(left / 60))} min left' if left > 45 else ''), 'assets', pct=28 + round(14 * i / n))
            try:
                paint.film(p, sb, say)
            except RuntimeError as e:
                if read_json(p / 'request.json', {}).get('mode') != 'auto':
                    raise RuntimeError(f'{e}. Close games and other AI programs, then press the button again: what is painted stays. Or choose one of the drawn styles') from e
                log(f'{str(e)[:140]}; this cartoon is drawn in the simple style', 'assets', 'warn'); sb['toon']['art'] = toon.PLAIN[sb['toon']['art']]; write_json(p / 'storyboard.json', sb)
        return
    if sb.get('film'):
        if not sb['film'].get('ready') or not (p / 'scene' / 'film.js').exists():
            world.make(p, sb)
        return
    if sb.get('engine') == 'scenes':
        cover = thumbs.cover_shots(sb)                             # the thumbnails get photos of their own, chosen and checked together with the others
        if cover or any(s.get('media_query') for s in sb['shots']):
            log('finding and checking real photos', 'assets', pct=28)
            full = opening.both(sb); have = opening.rescue(p, sb, thumbs.opener(p, sb, media.fetch_batch(p, {**sb, 'shots': full['shots'] + cover})))
            for sid, src in story.repair_media(full, {k: v for k, v in have.items() if not k.startswith('front')}, None if llm.provider_name() == 'offline' else story.redraw).items():      # same subject, another crop
                m = have[src]; shutil.copy(p / m['file'], p / 'media' / f'{sid}.jpg'); have[sid] = {**m, 'file': f'media/{sid}.jpg', 'query': next(s['media_query'] for s in full['shots'] if s['id'] == sid)}
            if sb.get('opening'):
                near = {s['id'] for s in [*sb['shots'][:12], *full['shots'][len(sb['shots']):]]}; have = {k: {**m, 'light': opening.light(p / m['file'])} if k in near or k.startswith('front') else m for k, m in have.items()}
            write_json(p / 'media' / 'manifest.json', have); opening.stage(looks.assign(sb, looks.history(p))); write_json(p / 'storyboard.json', sb)
        if read_json(p / 'request.json', {}).get('clips') and not (p / 'media' / 'clips.json').exists():       # real film, only when the creator switched it on; looked for once
            got = clips.fetch(p, sb); (p / 'media').mkdir(exist_ok=True); write_json(p / 'media' / 'clips.json', got)
            if got:
                looks.assign(sb, looks.history(p)); write_json(p / 'storyboard.json', sb)
        return
    style = styles.load(sb['style'])
    if style.get('media'):
        log('finding and verifying real images', 'assets', pct=28)
        media.fetch(p, sb)
    if style.get('geo'):
        log('preparing map data', 'assets', pct=30)
        write_json(p / 'geo.json', media.geo_data(sb, p))


def code(p: Path, only=None, extra=''):
    sb = _need(p, 'storyboard.json', 'plan'); tl = _need(p, 'timeline.json', 'voice')
    log('scene coder is building the shots', 'code', pct=36)
    coder.write(p, sb, tl, set(read_json(p / 'media' / 'manifest.json', {})), only=only, extra=extra)
    log('scene code done', 'code', pct=55)


def data_for(p: Path):
    sb = _need(p, 'storyboard.json', 'plan'); tl = _need(p, 'timeline.json', 'voice')
    style = styles.load(sb['style'])
    return render.page_data(p, sb, tl, style, read_json(p / 'geo.json'), read_json(p / 'media' / 'manifest.json', {})), sb, tl, style


def snap(p: Path, ids=None):
    data, sb, *_ = data_for(p)
    ids = ids or [s['id'] for s in sb['shots']]
    log(f'snapping {len(ids)} shots', 'snap', pct=58)
    return render.snap(p, data, set(ids))


def qa(p: Path, max_loops=1):
    """snap -> programmatic + vision checks -> patch only failing shots -> re-snap."""
    sb = _need(p, 'storyboard.json', 'plan'); tl = _need(p, 'timeline.json', 'voice')
    images = set(read_json(p / 'media' / 'manifest.json', {}))
    snaps = snap(p)
    score, vdef, vall = critic.vision(p, sb, snaps)
    history = []
    for loop in range(max_loops + 1):
        crit, warn = critic.programmatic(snaps)
        bad = {k: crit.get(k, []) + vdef.get(k, []) for k in set(crit) | set(vdef)}
        # speed: fix the worst shots only (broken frames first, then the most vision defects)
        bad = dict(sorted(bad.items(), key=lambda kv: (kv[0] not in crit, -len(kv[1])))[:4])
        history.append({'loop': loop, 'score': score, 'failing': bad})
        if not bad or loop == max_loops or llm.provider_name() == 'offline':
            break
        log(f'QA: fixing {len(bad)} shots ({", ".join(sorted(bad))})', 'critic', 'warn', pct=62 + loop * 6)
        fixed = coder.patch(p, sb, tl, images, bad)
        if not fixed:
            break
        resnap = snap(p, fixed)
        snaps.update(resnap)
        new_score, new_def, new_all = critic.vision(p, sb, resnap)
        vdef = {**{k: v for k, v in vdef.items() if k not in fixed}, **new_def}
        vall = [d for d in vall if d['shot'] not in fixed] + new_all
        score = new_score if new_score is not None else score
    # quality floor: a shot that is still broken goes back to the deterministic composer scene
    crit, warn = critic.programmatic(snaps)
    broken = [k for k in crit if (p / 'scene' / f'shot_{k}.js').exists()]
    if broken:
        log(f'still broken after fixes, using the safe composer scene for: {", ".join(broken)}', 'critic', 'warn')
        for k in broken:
            (p / 'scene' / f'shot_{k}.js').rename(p / 'scene' / f'shot_{k}.rejected')
        snaps.update(snap(p, broken))
        crit, warn = critic.programmatic(snaps)
        vdef = {k: v for k, v in vdef.items() if k not in broken}
    report = {'score': score, 'passed': not crit, 'critical': crit, 'warnings': warn, 'vision_critical': vdef, 'vision_defects': vall, 'history': history,
              'snaps': {k: [f'snaps/{Path(fr["file"]).name}' for fr in v if fr.get('file')] for k, v in sorted(snaps.items())}}
    write_json(p / 'qa.json', report)
    log(f'QA done: {"passed" if report["passed"] else "needs attention"}' + (f', art score {score}/100' if score is not None else ''), 'critic', pct=74)
    return report


def render_scenes(p: Path, data, sb):
    """library scenes: every shot is checked and rendered in one go; a broken one is swapped for a safe scene and rendered again."""
    snaps = {}; files = render.render_shots(p, data, snaps=snaps); crit, warn = critic.programmatic(snaps); replaced = []
    for round_ in range(3):                                                  # a film is never lost for one shot: safe scene, then the plainest title there is
        ids = [s['id'] for s in sb['shots']]
        for i, f in zip(ids, files):
            if not f.exists():
                crit.setdefault(i, ['it could not be drawn'])
        if not crit:
            break
        replaced += sorted(crit); log(f'replacing {", ".join(replaced)}: {"; ".join(m for v in crit.values() for m in v)[:200]}', 'critic', 'warn')
        for s in sb['shots']:
            if s['id'] in crit:
                s['scene'] = world.safe(s['scene']) if world.is_film(s) and not round_ else story.fallback(s, sb.get('format')); (p / 'scene' / f'shot_{s["id"]}.js').unlink(missing_ok=True)
        looks.assign(sb); write_json(p / 'storyboard.json', sb); data = data_for(p)[0]; again = {}
        files = render.render_shots(p, data, snaps=again); snaps.update(again); crit, warn = critic.programmatic(snaps)
    old = read_json(p / 'qa.json', {}).get('snaps', {})                      # shots that came from the cache keep their earlier frames
    new = {k: [f'snaps/{Path(fr["file"]).name}' for fr in v if fr.get('file')] for k, v in snaps.items()}
    write_json(p / 'qa.json', {'score': None, 'passed': not crit, 'critical': crit, 'warnings': warn, 'vision_critical': {}, 'vision_defects': [], 'history': [{'replaced': replaced}],
                               'snaps': dict(sorted({**{k: v for k, v in old.items() if k in {s['id'] for s in sb['shots']}}, **new}.items()))})
    if [f for f in files if not f.exists()]:
        raise RuntimeError(f'could not render {", ".join(sorted(crit)) or "some shots"}: ' + '; '.join(m for v in crit.values() for m in v)[:200])
    return files


def eta():
    """median real build time of the last videos on this PC, per engine (seconds, for a 45 s video; about a minute of it is the same for every length), or None."""
    out = {'scenes': [], 'custom': []}
    for f in sorted(paths.OUTPUT.glob('*/final.json'), key=lambda f: f.stat().st_mtime, reverse=True)[:12]:
        s, r = read_json(f, {}).get('seconds'), read_json(f.with_name('request.json'), {})
        if s and s < 3600:
            out['scenes' if r.get('engine') == 'scenes' else 'custom'].append(s * 105 / (60 + max(15, read_json(f).get('duration') or 45)))
    return {k: round(sorted(v)[len(v) // 2]) if v else None for k, v in out.items()}


def build_video(p: Path, only=None, started=None, check=True, seen=False):
    """seen: the pictures were looked at and repaired just now; this is the second pass, in which only the repaired scenes are drawn."""
    do_voice(p)                        # cheap when unchanged; picks up edited lines
    clips.tidy(p); data, sb, tl, style = data_for(p); from . import doctor
    from concurrent.futures import ThreadPoolExecutor
    log('rendering shots', 'render', pct=55 if sb.get('engine') == 'scenes' else 76); watch = check and not only and not seen and sb.get('engine') == 'scenes'; again = False
    with ThreadPoolExecutor(3) as ex:                       # the sound is mixed and the subscribe button drawn while the pictures render
        mix = ex.submit(render.mix_audio, p, sb, tl, style); s = read_json(p / 'request.json', {}).get('series'); ex.submit(cta.prepare, {**sb, **({'series': s} if s else {})}, tl)
        files = render_scenes(p, data, sb) if sb.get('engine') == 'scenes' and not only else render.render_shots(p, data, only)
        if watch:
            cover = ex.submit(thumbs.painted, p, sb, bool(sb.get('wide')))      # the graphics card has nothing to do while somebody looks at the pictures
            try:
                again = doctor.early(p, sb, tl, {s['id']: f for s, f in zip(sb['shots'], files)}); seen = True
            except Exception as e:                           # then the finished film is looked at
                log(f'the pictures could not be looked at early ({str(e)[:140]})', 'check', 'warn')
            try:
                cover.result()
            except Exception as e:
                log(f'no painted cover ({str(e)[:80]})', 'thumbs', 'warn')
        if not again:
            log('mixing audio', 'audio', pct=92)
        wav = mix.result()
    if again:
        return build_video(p, only, started, check, True)
    render.assemble(p, files, wav, tl, sb)
    render.extras(p, sb, tl, read_json(p / 'media' / 'manifest.json', {}))
    try:
        thumbs.make(p)
    except Exception as e:                                   # a video without a drawn cover is still a finished video
        log(f'no thumbnails this time ({str(e)[:140]})', 'thumbs', 'warn')
    from . import publish
    publish.english(p, make=True)
    info = render.measure(paths.final(p))
    if (was := read_json(p / 'final.json', {}).get('seconds')) and not started:
        info['seconds'] = was                                # put together again after a repair
    if read_json(p / 'request.json', {}).get('series'):
        info['sign'] = True                                  # "Part 1/3" is in the picture
    write_json(p / 'final.json', info); render.trim_cache(p, files); clips.tidy(p); series.finished(p.name)
    shutil.rmtree(p / 'audio' / 'tmp', ignore_errors=True); (p / 'audio' / 'mix.wav').unlink(missing_ok=True)
    if not info['ok']:
        log(f'the finished file failed its check: {info}', 'done', 'warn')
    if check and sb.get('engine') == 'scenes':
        try:
            doctor.check(p, 1, seen=seen); info = read_json(p / 'final.json')
        except voice_gemini.Later:                           # a sentence has to be recorded again: the film goes on when the voice is there
            raise
        except Exception as e:                               # the film itself is finished
            log(f'the last check could not be done ({str(e)[:140]})', 'check', 'warn')
    if check:
        with ThreadPoolExecutor(2) as ex:
            both = [ex.submit(opening.preview, p, read_json(p / 'storyboard.json'), style), ex.submit(insta.early, p)]
            for j in both:
                j.result()
        insta.tidy()
    if started:
        info['seconds'] = round(time.time() - started); write_json(p / 'final.json', {**read_json(p / 'final.json', {}), 'seconds': info['seconds']})
    log(f'video ready: {info["duration"]}s, {info["width"]}x{info["height"]}, {info["lufs"]} LUFS, peak {info["true_peak"]} dBTP', 'done', 'info' if info['ok'] else 'warn', pct=100)
    return info


def build(p: Path, auto=None):
    """runs as far as the mode allows. guided: stop after storyboard, then after QA snaps."""
    req = read_json(p / 'request.json', {})
    auto = req.get('mode') == 'auto' if auto is None else auto
    fresh = not (p / 'storyboard.json').exists(); started = time.time() if fresh and auto else None
    plan(p)
    if fresh and not auto:
        log('waiting for script approval', 'gate', pct=15); return 'awaiting_script'
    complete(p); vary_old(p)
    # the voice and the image search run at the same time
    from concurrent.futures import ThreadPoolExecutor
    if toon.painted(read_json(p / 'storyboard.json')):                      # both need the graphics card: first the voices, then the pictures
        do_voice(p); assets(p)
    else:
        with ThreadPoolExecutor(2) as pool:
            both = [pool.submit(do_voice, p), pool.submit(assets, p)]
            for j in both:
                j.result()
    if read_json(p / 'storyboard.json').get('engine') == 'scenes':
        build_video(p, started=started)
        return 'done'
    code(p)
    had_qa = (p / 'qa.json').exists()
    if not had_qa:
        report = qa(p)
        if not auto:
            log('waiting for snapshot approval', 'gate', pct=75); return 'awaiting_snaps'
    build_video(p, started=started)
    return 'done'


def daily(count=3, language='en', length=60, style_ids=None, only=(), day=None, long=0, long_length=480, clips_=False, cuts=0):
    """N fresh videos from today's live trends: one format per video where possible, never a repeated idea. `long` of them are 16:9 films, `cuts` of the
    Shorts come out of that film, and a series that is switched on gets its next part. day: set by auto mode, so the studio knows which videos belong to it.
    A video that fails is replaced by another topic."""
    made = []; tried = []; n = drawn = liked = 0; kinds = ['long'] * min(long, count) + ['short'] * (count - min(long, count)); trouble = later = 0; part = show.today(day) or series.active() or hits.today(day)      # the long one first, while the free voice of the day is still fresh

    def work(p):
        """-> made, later (it waits for the voice) or failed."""
        nonlocal later
        for attempt in (0, 1):
            try:
                from . import doctor; build(p, auto=True); score = read_json(p / 'check.json', {}).get('score')
                if day and isinstance(score, (int, float)) and score < doctor.least():      # finished, but nobody would watch it to the end: it stays in the Library and another topic takes its place
                    r = read_json(p / 'request.json'); r.pop('auto', None); r['weak'] = score; write_json(p / 'request.json', r); log(f'this video only got {score}/10 for its pictures, so it is not offered for posting; another one is made', 'daily', 'warn'); return 'failed'
                made.append(p.name); return 'made'
            except voice_gemini.Later as e:                   # auto mode goes on with exactly this video when the voice is back
                log(f"{e}; the rest is made {'when it is back at ' + time.strftime('%H:%M', time.localtime(e.until)) if e.until else 'in a few minutes'}", 'daily', 'warn')
                if not day:
                    jobs.add('build', ['build', p.name, '--auto'], p.name); later += 1      # story and pictures are ready; the video finishes itself when the voice is back
                return 'later'
            except world.Weak as e:                               # not once more: the next topic is told with real photos
                log(f'this video failed: {e}', 'daily', 'error'); return 'failed'
            except Exception as e:
                ready = (p / 'timeline.json').exists()          # story and voice are there: what is done stays done, so the same video is tried once more before it is given up
                log(f'{"trying again" if ready and not attempt else "this video failed"}: {e}', 'daily', 'warn' if ready and not attempt else 'error')
                if not ready or attempt:
                    return 'failed'
                time.sleep(20)

    own = [presets.get(x[3:]) for x in only if x.startswith('my:')]; own = [x for x in own if x]; only = [x for x in only if not x.startswith('my:')]; turn = [*own, *only]; random.shuffle(turn)
    while kinds and n < count + 2:
        if day and power.rest():                              # the charger was pulled out: the film that was running is finished, the next one waits
            log('the charger is out: the other videos are made when it is in again', 'daily', 'warn'); return made
        if kinds[0] == 'short' and part:                      # first the next part of the series people wait for; one that was left unfinished before a new one
            s, part = part, None
            try:
                p = show.make(auto=day, day=day) if s.get('show') and s['id'] == 'show' else hits.make(s['id'], auto=day, clips=clips_) if 'views' in s else series.unfinished(s) or series.start(s['id'], auto=day, mode='auto', clips=clips_)
            except (ValueError, llm.LLMError) as e:
                log(str(e), 'daily', 'warn'); continue
            log(f'video {len(made) + 1}/{count}: {f"part {s['part']} of a video that did well" if "views" in s else "next part of the series"} "{s.get("title") or s["name"]}"', 'daily', project=p.name); got = work(p); n += 1
            if got == 'later' and day:
                return made
            if got != 'failed':
                kinds.pop(0)
            continue
        mine = turn[n % len(turn)] if turn else None                 # the user's presets and the built-in kinds he ticked take turns
        if isinstance(mine, dict) and (idea := presets.take(mine['id'])) and idea not in tried:
            if mine['base'] in formats.SHORT_ONLY and kinds[0] == 'long' and 'short' in kinds:
                kinds.sort(reverse=True)
            wide = kinds[0] == 'long' and mine['base'] not in formats.SHORT_ONLY; tried.append(idea); n += 1; p = new({'idea': idea, 'preset': mine['id'], 'language': language, 'length': long_length if wide else length, 'mode': 'auto', 'wide': wide, 'clips': clips_}, auto=day)
            log(f'video {len(made) + 1}/{count}: [{mine["name"]}] {idea}', 'daily', project=p.name); got = work(p)
            if got == 'later' and day:
                return made
            if got != 'failed':
                kinds.pop(0)
            continue
        if own and not only:
            n += 1; continue
        from . import auto as day_; picks = trending.take(len(kinds), tried, only, max(0, day_.settings()['drawn'] - drawn) if not agy.low() else 0, day_.settings()['alike'] - liked)      # a drawn film needs several times as much of the free amount, and a failed one counts too
        if kinds[0] == 'long' and len(kinds) > 1:                 # a film of eight minutes lives from real pictures; the drawn world is for the Shorts
            picks.sort(key=lambda x: x['format'] in world.KINDS)
        if not picks:
            log('no new topic could be found right now', 'daily', 'warn'); break
        for pick in picks[:count + 2 - n]:
            if pick['format'] in formats.SHORT_ONLY and kinds[0] == 'long':      # a quiz is a Short: the film waits for the next topic
                if 'short' not in kinds and len(picks) > 1 and pick is not picks[-1]:
                    continue
                kinds.sort(reverse=True); kinds[0] = 'short'
            wide = kinds[0] == 'long'; tried.append(pick['idea']); style = style_ids[n % len(style_ids)] if style_ids and not wide else pick['style']; n += 1; drawn += pick['format'] in world.KINDS; liked += bool(pick.get('like'))
            p = new({'idea': pick['idea'], 'style': style, 'format': pick['format'], 'language': language, 'length': long_length if wide else length, 'mode': 'auto', 'wide': wide, 'clips': clips_}, auto=day)
            log(f'video {len(made) + 1}/{count}{" (long film)" if wide else ""}: [{formats.FORMATS[pick["format"]]["label"]}] {pick["idea"]} ({style})', 'daily', project=p.name)
            got = work(p)
            if got == 'later' and day:
                return made
            if got != 'failed':
                kinds.pop(0)
            else:
                trouble += wide
                if trouble == 2:                              # two long films failed: the day still gets its number of videos
                    trouble = 0; kinds = ['short'] * len(kinds)
            if got == 'made' and wide and min(cuts, kinds.count('short')) > 0:
                try:
                    out = shorts.cut(p, min(cuts, kinds.count('short')), auto=day)
                except Exception as e:
                    log(f'no Shorts from this film ({str(e)[:140]}); they get topics of their own', 'daily', 'warn'); out = []
                for q in out:
                    log(f'video {len(made) + 1}/{count}: a Short from the film', 'daily', project=q.name); got = work(q)
                    if got == 'later' and day:
                        return made
                    if got != 'failed':
                        kinds.remove('short')
            if not kinds or part and kinds[0] == 'short':
                break
    log(f'daily batch finished: {len(made)}/{count} videos in {paths.OUTPUT}', 'daily', pct=100)
    if not made and not later:
        raise RuntimeError('no video could be made; see log')
    return made


def clean_cache(keep_days=0):
    n = 0; size = 0
    for f in paths.CACHE.rglob('*'):
        if f.is_file():
            size += f.stat().st_size; f.unlink(); n += 1
    for p in paths.OUTPUT.glob('*/'):
        if paths.final(p).exists():
            for d in ('audio',):
                for f in (p / d).glob('*'):
                    size += f.stat().st_size; f.unlink(); n += 1
    return {'files': n, 'mb': round(size / 1e6, 1)}
