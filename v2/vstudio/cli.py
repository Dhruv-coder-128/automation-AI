"""vstudio command line. Every command prints JSON log lines; `-h` on any command for options."""
import argparse, json, sys, traceback
from . import pipeline, paths, health, styles, formats, jobs, voice_gemini, speed
from .util import log, read_json


def parser():
    ap = argparse.ArgumentParser(prog='vstudio', description='Video Studio v2: prompt to finished 9:16 short')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('health').add_argument('--gpu', action='store_true')
    n = sub.add_parser('new', help='create a project (and build it with --build)')
    n.add_argument('idea', help='topic, or the title when --script is given'); n.add_argument('--script', help='text file with your own narration (and scene descriptions)'); n.add_argument('--format', choices=list(formats.FORMATS)); n.add_argument('--style', default='', choices=[''] + styles.ids() + list(styles.ALIASES))
    n.add_argument('--language', default='en', choices=['en', 'hi', 'gu', 'hinglish']); n.add_argument('--voice'); n.add_argument('--length', type=int, default=30)
    n.add_argument('--clips', action='store_true', help='real film clips from free archives'); n.add_argument('--auto', action='store_true', help='no approval stops'); n.add_argument('--build', action='store_true'); n.add_argument('--allow-template', action='store_true')
    for name in ('dub', 'check', 'plan', 'voice', 'assets', 'code', 'snap', 'critic', 'render', 'build'):
        s = sub.add_parser(name); s.add_argument('project')
        if name == 'plan':
            s.add_argument('--force', action='store_true')
        if name in ('code', 'snap', 'render'):
            s.add_argument('--shot', action='append', help='limit to shot id (repeatable)')
        if name == 'code':
            s.add_argument('--note', default='', help='extra instruction for the scene coder')
        if name == 'build':
            s.add_argument('--auto', action='store_true')
    d = sub.add_parser('daily', help='make N unique videos, hands off')
    d.add_argument('--count', type=int, default=3); d.add_argument('--language', default='en', choices=['en', 'hi', 'gu', 'hinglish'])
    d.add_argument('--length', type=int, default=60); d.add_argument('--style', action='append', choices=styles.ids())
    d.add_argument('--format', action='append', choices=list(formats.PRO), help='only these kinds (repeatable)'); d.add_argument('--day', help='set by auto mode'); d.add_argument('--long', type=int, default=0, help='how many of them are 16:9 films'); d.add_argument('--long-length', type=int, default=480); d.add_argument('--cuts', type=int, default=0, help='how many of the Shorts are cut from the long film'); d.add_argument('--clips', action='store_true', help='real film clips from free archives')
    u = sub.add_parser('publish', help='upload a finished video'); u.add_argument('project'); u.add_argument('--to', action='append', choices=['youtube', 'instagram']); u.add_argument('--at', type=float, default=0); u.add_argument('--privacy', default='public', choices=['public', 'unlisted', 'private'])
    h = sub.add_parser('shorts', help='cut Shorts out of a finished long film'); h.add_argument('project'); h.add_argument('--count', type=int, default=2)
    t = sub.add_parser('trending', help='collect live trends and plan today\'s ideas'); t.add_argument('--refresh', action='store_true')
    sub.add_parser('change', help='make a change of the app that was asked for on the page').add_argument('id')
    c = sub.add_parser('clean'); c.add_argument('--all', action='store_true')
    return ap


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='replace')
    a = parser().parse_args(argv); speed.keep()
    try:
        if a.cmd == 'health':
            r = health.check(gpu=a.gpu)
            print(json.dumps(r, indent=1)); sys.exit(0 if r['ok'] else 1)
        if a.cmd == 'new':
            p = pipeline.new({'idea': a.idea, 'clips': a.clips, 'style': a.style, 'language': a.language, 'voice': a.voice, 'length': a.length, 'format': a.format, 'script': open(a.script, encoding='utf-8').read() if a.script else '',
                              'mode': 'auto' if a.auto else 'guided', 'allow_template': a.allow_template})
            log('project created', 'new', project=p.name)
            if a.build or a.auto:
                log(pipeline.build(p), 'result', project=p.name)
            return
        if a.cmd == 'trending':
            from . import trending
            print(json.dumps(trending.refresh() if a.refresh else trending.load(True), ensure_ascii=False, indent=1)); return
        if a.cmd == 'daily':
            pipeline.daily(max(1, min(10, a.count)), a.language, a.length, a.style, a.format or (), a.day, a.long, a.long_length, a.clips, a.cuts); return
        if a.cmd == 'clean':
            log(pipeline.clean_cache(), 'clean'); return
        if a.cmd == 'change':
            from . import workshop
            workshop.make(a.id); return
        p = pipeline.project_dir(a.project)
        if a.cmd == 'publish':
            from . import publish, thumbs
            if not (p / 'thumbs.json').exists():                         # a video from before thumbnails gets its own cover before it goes online
                try:
                    thumbs.make(p)
                except Exception as e:
                    log(f'no thumbnail drawn ({str(e)[:140]})', 'thumbs', 'warn')
            publish.english(p, make=True); publish.publish(p, a.to, a.privacy, a.at)
        elif a.cmd == 'shorts':
            from . import shorts
            for q in shorts.cut(p, a.count):
                jobs.add('build', ['build', q.name, '--auto'], q.name)
            log('the Shorts are being built one after the other', 'result', project=p.name, pct=100)
        elif a.cmd == 'plan':
            pipeline.plan(p, a.force)
        elif a.cmd == 'voice':
            pipeline.do_voice(p)
        elif a.cmd == 'assets':
            pipeline.assets(p)
        elif a.cmd == 'code':
            if a.shot:
                for sid in a.shot:
                    (p / 'scene' / f'shot_{sid}.js').unlink(missing_ok=True)
            pipeline.code(p, set(a.shot) if a.shot else None, a.note)
        elif a.cmd == 'snap':
            res = pipeline.snap(p, a.shot)
            log('snapshots', 'snap', issues={k: [i['msg'] for f in v for i in f['issues']] for k, v in res.items()})
        elif a.cmd == 'critic':
            pipeline.qa(p)
        elif a.cmd == 'dub':
            from . import dub
            log(dub.make(p), 'result', project=p.name)
        elif a.cmd == 'check':
            from . import doctor
            log(doctor.check(p, 2, full=True), 'result', project=p.name)
        elif a.cmd == 'render':
            pipeline.build_video(p, set(a.shot) if a.shot else None)
        elif a.cmd == 'build':
            log(pipeline.build(p, True if a.auto else None), 'result', project=p.name)
    except KeyboardInterrupt:
        sys.exit(130)
    except voice_gemini.Later as e:
        log(str(e), 'voice', 'warn', wait=e.until); sys.exit(jobs.WAIT)
    except Exception as e:
        log(str(e), 'error', 'error', kind=type(e).__name__, trace=traceback.format_exc()[-1200:])
        sys.exit(1)
