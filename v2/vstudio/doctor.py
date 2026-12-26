"""Watches and listens to a finished film from the first to the last second, compares it with its script, and repairs what is wrong.
Runs by itself after every build, and behind the button "Check and fix" of every video. The result is kept in check.json."""
import re, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import critic, ends, llm, looks, paths, quiz, render, story, voice, voice_gemini, voice_sync
from .util import log, read_json, run, write_json

NAME = 'check.json'
SCORE = {}                           # project -> what the viewer thought of its pictures, while check() runs
SAY = {'weak': 'the picture was too weak and got a better one', 'silent': 'a subtitle without voice', 'missing': 'words the voice left out', 'extra': 'the voice says something twice or adds words', 'late': 'voice and subtitle are apart', 'hole': 'a long silence in the voice',
       'blank': 'an empty picture', 'picture': 'a picture that does not fit its sentence', 'repeat': 'an animation that comes twice', 'loud': 'the loudness is off', 'length': 'picture and sound have different lengths'}
SOUND = ('silent', 'missing', 'extra', 'late', 'hole')


def subtitles(p, sb, tl):
    """subtitle words with nothing to hear at their time, and silences inside a scene, measured in the voice itself. No AI needed."""
    import numpy as np
    out = []; E = []
    for t in tl['shots']:
        pcm, sr = voice._read(p / 'audio' / t['wav']); E.append((np.abs(np.frombuffer(pcm, np.int16).astype('i4')), sr))
    top = float(np.percentile(np.concatenate([e[::24] for e, _ in E if len(e)] or [np.ones(1)]), 95)); floor = max(250, .045 * top)
    for s, t, (x, sr) in zip(sb['shots'], tl['shots'], E):
        n = int(.02 * sr); e = x[:len(x) // n * n].reshape(-1, n).max(1) > floor if len(x) >= n else np.zeros(1, bool); run_, quiet = [], 0.0
        for w, a, b in [*t['words'], ['', 9e9, 9e9]]:
            i, j = int((a - t['lead']) / .02), int((b - t['lead']) / .02) + 1
            if w and re.search(r'\w', w) and e[max(0, i - 2):j + 2].sum() <= .12 * (j - i + 4):
                run_.append(w); quiet += b - a; continue
            if len(run_) >= 2 and quiet > .5:
                out.append(('silent', s['id'], ' '.join(run_)))
            run_, quiet = [], 0.0
        gap = best = 0
        for v in e:
            gap = 0 if v else gap + 1; best = max(best, gap)
        if best * .02 > 1.3:
            out.append(('hole', s['id'], f'{best * .02:.1f} s'))
    return out


def listen(p, sb, tl, key):
    """the sound of the finished film, written down by a listener and compared with the subtitles word by word."""
    with tempfile.TemporaryDirectory(prefix='vs_doctor_') as d:
        wav = Path(d) / 'film.wav'; run(['ffmpeg', '-v', 'error', '-y', '-i', paths.film(p), '-vn', '-ac', '1', '-ar', '24000', wav]); heard = voice_sync.listen_long(wav, key)
    said, shown, where = [], [], []
    for s, t in zip(sb['shots'], tl['shots']):
        for w, a, b in t['words']:
            if re.search(r'\w', w):
                said.append(w); shown.append(t['start'] + a); where.append(s['id'])
    rows = voice_sync.times(said, heard); sure = voice_sync.sure(rows); out = []
    if sure < .6:                                                          # numbers and names written very differently from how they are spoken: nothing can be said word by word
        return out, sure
    k = 0
    while k < len(rows):
        j = k
        while j < len(rows) and rows[j][3] < .3:
            j += 1
        if j - k >= 4 and (rows[j - 1][2] - rows[k][1]) / (j - k) < .16:
            out.append(('missing', where[k], ' '.join(said[k:j])))
        k = max(j, k + 1)
    for a, b in voice_sync.added(said, [w[0] for w in heard], 4):
        t = heard[a][1]; near = min(range(len(shown)), key=lambda q: abs(shown[q] - t)); out.append(('extra', where[near], ' '.join(w[0] for w in heard[a:b])))
    for s in sb['shots']:
        off = sorted(r[1] - v for r, v, i in zip(rows, shown, where) if i == s['id'] and r[3] >= .8)
        if len(off) >= 3 and abs(off[len(off) // 2]) > .6:
            out.append(('late', s['id'], f'{off[len(off) // 2]:+.1f} s'))
    return out, sure


def frames(p, tl, d):
    """one picture of every scene, taken out of the finished film."""
    film = paths.film(p)
    def one(t):
        f = Path(d) / f'{t["id"]}.jpg'; run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t["start"] + t["dur"] * .7:.2f}', '-i', film, '-frames:v', '1', '-vf', 'scale=540:-2', '-q:v', '3', f]); return t['id'], f
    with ThreadPoolExecutor(4) as ex:
        return {i: f for i, f in ex.map(one, tl['shots']) if f.exists()}


def blank(f):
    """True when a picture shows practically nothing."""
    import numpy as np
    g = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', 'scale=64:64', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout, np.uint8); return len(g) > 0 and float(g.std()) < 2.5


def _listed(r):
    if not isinstance(r.get('wrong'), list):
        raise ValueError('"wrong" must be a list')
    return r


def certain(p, s, t, why, d):
    """a second look at one suspicious scene, in large pictures: small ones on a sheet are easily misread."""
    two = []
    for n, k in enumerate((.5, .86)):
        f = Path(d) / f'{s["id"]}_{n}.jpg'; run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t["start"] + t["dur"] * k:.2f}', '-i', paths.film(p), '-frames:v', '1', '-vf', 'scale=900:-2', '-q:v', '3', f]); two.append(f)
    r = llm.complete_json(f'''Two frames of one scene of a finished video. The narrator says: "{s["line"]}"
A colleague who only saw a small picture claims: "{why}"
Look closely. The subtitle word at the bottom does not matter; drawn symbols and a modern drawing of an old thing are fine as long as they show what the sentence is about. Is the claim right AND would an ordinary viewer call this scene wrong?
Return JSON {{"right": true or false}}''', lambda r: r if isinstance(r.get('right'), bool) else (_ for _ in ()).throw(ValueError('"right" must be true or false')), images=two, fast=True, stage='critic', repairs=0)
    return r['right']


def look(p, sb, tl):
    """[(kind, shot, text)] for the pictures: empty ones, and those that plainly do not belong to their sentence."""
    out = []; shots = {s['id']: s for s in sb['shots']}
    with tempfile.TemporaryDirectory(prefix='vs_doctor_') as d:
        got = frames(p, tl, d); out += [('blank', i, '') for i, f in got.items() if blank(f)]
        if llm.provider_name() == 'offline':
            return out
        ids = [i for i in got if i not in {x[1] for x in out} and not quiz.is_quiz(shots[i]) and (shots[i].get('scene') or {}).get('type') != 'toon']; size = 12
        def ask(n):
            part = ids[n:n + size]; sheet = critic.labelled_sheet([(got[i], i) for i in part], Path(d) / f'sheet{n}.jpg'); rows = '\n'.join(f'{i}: "{shots[i]["line"]}"' for i in part)
            r = llm.complete_json(f'''Last look at a finished video, one frame per scene, each labelled with its id (the thin red rectangle and the label are ours, not part of the video). This is what the narrator says in each scene:
{rows}
The scenes are drawn, symbolic animations and archive photos; a symbol, a map, a chart or big words are fine. The word at the bottom is the subtitle and changes all the time, ignore it. Text on paper, screens and signs is being written letter by letter while the picture was taken, so an unfinished last word is no mistake.
Name ONLY scenes in which every viewer would see a plain mistake: a number, name, date or place on the screen that contradicts the sentence; a picture of something clearly different or of the wrong century; text cut off or unreadable; nothing to see. When in doubt leave it out; most videos have none.
Then name in "weak" the scenes that make a viewer swipe away, the worst first, at most {max(1, len(part) // 4)}: only words or a number in a box on an empty ground, a photo that has nothing to do with the sentence or shows only a pretty place, abstract blocks that explain nothing, nearly the same picture as the scene before. And give the whole sheet a "score" from 0 to 10 (2: slides with words, 5: an ordinary video that is fine, 7: one watches to the end, 9: nobody can stop watching).
Return JSON {{"wrong": [{{"shot": "s01", "why": "at most 15 words"}}], "weak": [{{"shot": "s02", "why": "at most 15 words"}}], "score": 7}}''', _listed, images=[sheet], fast=True, stage='critic', repairs=0)
            if isinstance(r.get('score'), (int, float)) and not isinstance(r['score'], bool):
                SCORE.setdefault(p.name, []).append(min(10, max(0, r['score'])))
            wrong = [('picture', w['shot'], str(w.get('why') or '')[:160]) for w in r['wrong'] if isinstance(w, dict) and w.get('shot') in part]; own = bool(sb.get('own'))
            weak = [('weak', w['shot'], str(w.get('why') or '')[:160]) for w in (r.get('weak') or [])[:max(1, len(part) // 4)] if isinstance(w, dict) and w.get('shot') in part and not own and not ends.is_card(shots[w['shot']]) and shots[w['shot']]['scene'].get('type') != 'film' and w['shot'] not in {x[1] for x in wrong}] if isinstance(r.get('weak') or [], list) else []
            return wrong + weak
        with ThreadPoolExecutor(3) as ex:
            for job in [ex.submit(ask, n) for n in range(0, len(ids), size)]:
                try:
                    out += job.result()
                except Exception as e:
                    log(f'nobody could look at some of the pictures ({str(e)[:90]})', 'check', 'warn')
            when = {t['id']: t for t in tl['shots']}; doubt = [x for x in out if x[0] == 'picture']; sure = [ex.submit(certain, p, shots[i], when[i], why, d) for _, i, why in doubt]
            for x, job in zip(doubt, sure):
                try:
                    if not job.result():
                        out.remove(x)
                except Exception:
                    out.remove(x)                                          # nobody confirmed it
    return out


def find(p, eyes=True, ears=True):
    """every mistake of the finished film: [(kind, shot or '', text)], and how much of the voice was understood."""
    from . import config
    sb, tl = read_json(p / 'storyboard.json'), read_json(p / 'timeline.json'); out = subtitles(p, sb, tl); sure = None; key = config.load().get('GEMINI_API_KEY')
    if ears and key and llm.provider_name() != 'offline' and read_json(p / 'words.json', {}).get('_voice') != 'own':
        try:
            more, sure = listen(p, sb, tl, key); known = {x[1] for x in out}; out += [x for x in more if x[1] not in known]
        except Exception as e:
            log(f'nobody could listen to the film ({str(e)[:90]})', 'check', 'warn')
    if eyes:
        out += look(p, sb, tl)
    if sb.get('engine') == 'scenes':
        out += [('repeat', sb['shots'][i]['id'], '') for i in looks.again(sb)]
    info = render.measure(paths.film(p))
    if not -16 <= info['lufs'] <= -12 or info['true_peak'] > 0:
        out.append(('loud', '', f'{info["lufs"]} LUFS'))
    if abs(info['picture'] - info['duration']) > .3 or abs(info['duration'] - tl['duration']) > .4:
        out.append(('length', '', f'{info["picture"]} s / {info["duration"]} s'))
    return out, sure


def repair(p, found):
    """prepares everything that is wrong for the next build. False when there is nothing it can do."""
    sb = read_json(p / 'storyboard.json'); words = read_json(p / 'words.json', {}); ids = lambda *k: list(dict.fromkeys(i for a, i, _ in found if a in k and i)); did = bool([1 for k, _, _ in found if k in ('loud', 'length')])
    bad = [i for i in ids(*SOUND) if isinstance(words.get(i), dict)]
    if bad and words.get('_voice') != 'own':
        for i in bad:
            words[i]['bad'] = True
        write_json(p / 'words.json', words); did = True
    if sb.get('engine') == 'scenes':
        pics = ids('blank', 'picture', 'weak'); why = {i: t for k, i, t in found if k in ('picture', 'weak')}; new = {}
        if pics:
            if llm.provider_name() != 'offline':
                try:
                    new = story.redraw(sb, pics, 'A reviewer found mistakes in the pictures of these sentences: ' + '; '.join(f'{i}: {why.get(i) or "nothing to see"}' for i in pics) + '. Choose another scene that shows exactly what the sentence says.')
                except Exception as e:
                    log(f'no other scenes ({str(e)[:90]})', 'check', 'warn')
            for s in sb['shots']:
                if s['id'] in pics and (s['id'] in new or any(k == 'blank' and i == s['id'] for k, i, _ in found)):
                    s['scene'], s['media_query'] = new.get(s['id']) or story.fallback(s, sb.get('format')), ''; (p / 'scene' / f'shot_{s["id"]}.js').unlink(missing_ok=True); did = True
        if pics:
            looks.assign(sb, looks.history(p)); write_json(p / 'storyboard.json', sb)
        if ids('repeat'):                                                      # words, voice and narrator stay
            from . import pipeline
            before = len(looks.again(sb)); sb.pop('varied', None); write_json(p / 'storyboard.json', sb); pipeline.vary_old(p, before <= max(3, len(sb['shots']) // 6)); did = did or len(looks.again(read_json(p / 'storyboard.json'))) < before
    return did


def text(x, sb=None):
    k, i, t = x; n = int(i[1:]) if re.fullmatch(r's\d+', i or '') else 0; return (f'Scene {n}: ' if n else '') + SAY[k] + (f' ("{t[:90]}")' if t else '')


def texts(found):
    """one line for every mistake; scenes with a repeated animation are one line together."""
    again = [x for x in found if x[0] == 'repeat']; out = [text(x) for x in found if x[0] != 'repeat']
    return out + ([text(again[0])] if len(again) == 1 else [f'{len(again)} scenes use an animation that was already shown'] if again else [])


def check(p, rounds=2, eyes=True, full=False):
    """watch, repair, watch again. full: asked for with the button. -> what check.json holds"""
    from . import pipeline
    SCORE.pop(p.name, None); old = read_json(p / NAME, {}); first = old.get('found') if old.get('open') else None; stop = False; sure = None
    for n in range(rounds + 1):
        log('watching and listening to the finished video' if not n else 'looking at the repaired video once more', 'check', pct=94 if not full else 12 + 60 * min(n, 1))
        found, sure2 = find(p, eyes and not stop, not stop); sure = sure2 or sure; first = texts(found) if first is None else first
        if not found or n == rounds:
            break
        say = texts(found); log('found: ' + '; '.join(say[:6]) + (f' and {len(say) - 6} more' if len(say) > 6 else ''), 'check', 'warn')
        write_json(p / NAME, {'open': True, 'found': first})
        if not repair(p, found):
            break
        pipeline.build_video(p, check=False)
        stop = not any(x[0] in (*SOUND, 'blank') for x in found) and not full          # after a small repair only what can be measured is measured again; a changed picture is looked at again when somebody asked for it
    left = texts(found); res = {'when': time.time(), 'final': paths.final(p).stat().st_mtime, 'found': first or [], 'left': left, 'heard': round(100 * sure) if sure else None, **({'score': round(sum(q) / len(q), 1)} if (q := SCORE.pop(p.name, None)) else {}), 'scenes': len(read_json(p / 'timeline.json')['shots'])}
    write_json(p / NAME, res); log('checked: everything is in its place' if not left else 'checked, still open: ' + '; '.join(left[:4]), 'check', 'warn' if left else 'info', pct=100); return res


def about(p):
    """for the page: the last check, if it belongs to the film that is there now."""
    c, f = read_json(p / NAME, {}), paths.final(p)
    return {k: c.get(k) for k in ('when', 'found', 'left', 'heard', 'scenes')} if c.get('final') and f.exists() and abs(f.stat().st_mtime - c['final']) < 2 else None
