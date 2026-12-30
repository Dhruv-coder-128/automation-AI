"""The cover of a video. Every film gets three different ones, drawn from its own strongest pictures and its own words; the best is chosen
and can be changed on the page. 1280x720 for long films, 1080x1920 for Shorts and Reels. Designs rotate like everything else (looks.AXES['thumb'])."""
import base64, time, colorsys, json, random, re, subprocess, tempfile
from pathlib import Path
from . import llm, looks, media, paths, render, schema, styles
from .health import chrome_path
from .util import log, read_json, run, sha, write_json

STRONG = {'portrait': 10, 'organ': 9, 'photo': 8.5, 'organ_compare': 7, 'habit': 7, 'object': 7, 'diagram': 6.5, 'map_zone': 7, 'body_scan': 6.5, 'money': 6.5, 'depth': 1, 'scale': 6, 'travel': 6, 'globe': 6, 'place': 6.5, 'nature': 6.5, 'move': 6, 'crowd': 5.5, 'duel': 6.5, 'cells': 5, 'neurons': 5, 'blood': 5, 'map_route': 5, 'map_gap': 5, 'map_size': 6, 'flow': 4, 'board': 3, 'split': 3, 'body_clock': 2}
PLAIN = {'depth': 'plain', 'scale': 'plain', 'money': 'storm', 'map_zone': 'plain', 'globe': 'plain'}                    # stagings without writing in the picture
WORDS = ('kicker', 'title', 'value', 'label', 'sub', 'years', 'unit', 'boom')
OWN = {'body': ('organ', 'organ_compare', 'body_scan', 'habit', 'cells', 'neurons', 'blood'), 'money': ('money',), 'scale': ('depth', 'scale'), 'map': ('map_zone', 'map_route', 'map_gap', 'map_size', 'globe'), 'versus': ('duel', 'versus', 'scale', 'bars'), 'how': ('diagram',)}      # drawings that show their own kind of topic
NEED = {'number': 'number', 'split': 'two', 'strip': 'two'}


def cover_shots(sb):
    """the wish for up to three photos made only for the thumbnails. Films about the body keep their 3D organs."""
    L = [q for q in (sb.get('thumb') or {}).get('pictures') or [] if q] if sb.get('format') not in ('body', 'cartoon', 'machine', 'tale') else []
    return [{'id': f'front{i + 1}', 'line': f'{sb.get("yt_title") or sb.get("title")} ({q})', 'media_query': q, 'scene': {'type': 'photo'}} for i, q in enumerate(L[:3])]


def same(a, b):
    """note and notes are one word, magnitude and magnifier are not."""
    return a == b or abs(len(a) - len(b)) <= 2 and (a.startswith(b) or b.startswith(a))


ART = (('Dramatic illustrated movie poster art, highly detailed digital painting', 'Strong rim light, deep shadows, rich saturated colours, crisp focus on the subject, dark simple background.'),
       ('Premium 3D rendered illustration, cinematic', 'Glossy detailed materials, strong coloured key light and a contrasting rim light, volumetric haze, dark background, very sharp subject.'),
       ('Bold graphic novel cover art, painted', 'Heavy ink shadows, two strong colours against black, dynamic low angle, motion and debris in the air.'))


def painted(p, sb, wide, again=False):
    """the one moment of the story that no photo shows, painted on this PC for the cover alone. None when there is no painter, no idea for it, or the switch is off."""
    from . import auto, paint
    q = (sb.get('thumb') or {}).get('scene'); f = p / 'media' / 'cover_art.jpg'; note = p / 'media' / 'cover_art.json'; old = read_json(note, {})
    if not q or sb.get('toon') or llm.provider_name() == 'offline' or not paint.usable() or not auto.settings()['art_cover']:
        return None
    key = sha(q, wide)
    if f.exists() and old.get('key') == key and not again:
        return f
    n = int(old.get('n', -1)) + 1; a, z = ART[(int(sha(p.name)[:4], 16) + n) % len(ART)]
    try:
        f.parent.mkdir(exist_ok=True); log('painting the cover', 'thumbs')
        paint.picture(f'{a}. {q} {z} {"Subject on the right side, empty dark space on the left." if wide else "Subject large in the upper two thirds, the lower third dark and empty."} No text, no letters, no logo, no watermark.', f, paint.SIZE[wide], seed=int(sha(key, n)[:6], 16) % 10 ** 6); write_json(note, {'key': key, 'n': n}); return f
    except (OSError, RuntimeError) as e:
        log(f'no painted cover ({str(e)[:80]})', 'thumbs', 'warn'); return None
    finally:
        paint.stop()


def opener(p, sb, have):
    """the first shot decides whether a stranger stays. No real photo of it anywhere: that moment is painted, instead of words on a plain ground."""
    from . import auto, paint
    s = sb['shots'][0]; q = sb.get('see') or (sb.get('thumb') or {}).get('scene'); wide = bool(sb.get('wide'))
    if s['id'] in have or not q or s['scene']['type'] != 'photo' or sb.get('own') or sb.get('toon') or llm.provider_name() == 'offline' or not paint.usable() or not auto.settings()['art_cover']:
        return have
    try:
        a, z = ART[int(sha(p.name)[:4], 16) % len(ART)]; f = p / 'media' / f'{s["id"]}.jpg'; log('no real photo of the first moment: painting it', 'assets')
        paint.picture(f'{a}. Close view: {q}. This is what is happening: {(sb.get("thumb") or {}).get("scene") or q} {z} Correct anatomy, correct number of things. No text, no letters, no logo, no watermark.', f, paint.SIZE[wide], seed=int(sha(p.name, q)[:6], 16) % 10 ** 6)
        return {**have, s['id']: {'file': f'media/{s["id"]}.jpg', 'query': s.get('media_query', ''), 'kind': 'painted', 'source': 'painted', 'focus': [.5, .45]}}
    except (OSError, RuntimeError) as e:
        log(f'the first moment was not painted ({str(e)[:80]})', 'assets', 'warn'); return have
    finally:
        paint.stop()


def pictures(p, sb, tl, wide, out):
    """up to four pictures of this film without any writing on them, the strongest first."""
    man = read_json(p / 'media' / 'manifest.json', {}); shots = sb['shots']; n = len(shots); rows = []; seen = set()
    names = lambda *t: {w for w in re.findall(r'[^\W\d_]{4,}', ' '.join(str(x or '') for x in t).lower())} - {'video', 'kahani', 'story', 'kaise', 'kyun', 'what', 'when', 'with', 'from', 'that', 'this', 'mein', 'hota'}; fits = (sb.get('thumb') or {}).get('fits') or None; topic = names(sb.get('title'), sb.get('yt_title'), sb.get('subject'), *(sb.get('sources') or [])[:1])
    for i, s in enumerate(shots):
        sc = s.get('scene') or {}; t = sc.get('type'); m = man.get(s['id'], {}); f = p / m['file'] if m.get('file') else None; pic = t in ('photo', 'portrait') and f and f.exists()
        if t == 'film':                                                            # a drawn world: the machine or a face that feels something, near the beginning
            c = (sc.get('cam') or [{}])[-1]; q = 5 + {'face': 2, 'half': 2.5, 'close': 2, 'full': 2.5, 'wide': .5, 'world': 1}.get(c.get('size'), 0) + 2 * any(w.get('face') in ('shock', 'scared', 'angry', 'laugh', 'cry') for w in sc.get('people') or []) + 1.5 * any('.' in x or x in sb['film']['models'] for x in c.get('on') or []) - (3 if i > n * .8 else 0); rows.append((q, i, s, None, [.5, .4], True)); continue
        if t == 'toon':                                                            # a cartoon: big faces with a strong feeling, and the moment in the middle, not the end
            mood = {w.get('feel') or w.get('mood') for w in sc.get('who') or []}; q = 5 + {'extreme': 1, 'close': 2.5, 'medium': 2.5, 'two': 2}.get(sc.get('camera'), 0) + 2.5 * bool(mood & {'shock', 'scared', 'angry', 'laugh', 'cry', 'love'}) + (1 if len(sc.get('who') or []) > 1 else 0) - (3 if i > n * .8 else 0); own = m.get('kind') == 'painted' and f and f.exists(); rows.append((q, i, s, f if own else None, m.get('focus') or [.5, .4] if own else [.5, .5], True)); continue
        if t not in STRONG or t in ('photo', 'portrait') and not pic:
            continue
        who = str(f) if pic else str(sc.get('organ') or sc.get('object') or t); q = STRONG[t] + (2.5 if i == 0 else 1.2 if abs(i / n - .7) < .12 else 0) - (3 if who in seen else 0); seen.add(who)
        about = any(same(a, b) for a in topic for b in names(s.get('media_query'), sc.get('place'), sc.get('object'), sc.get('organ'))); score = m.get('cover') if pic else None
        clear = s['id'] in fits if fits is not None else score >= 6 if isinstance(score, (int, float)) else about or t in OWN.get(sb.get('format'), ())
        q += (3.5 if clear else 0) + ((score - 6) * .6 if isinstance(score, (int, float)) else 0) - (3 if t in ('map_zone', 'map_route', 'map_gap', 'map_size', 'globe') and sb.get('format') != 'map' else 0)          # what the video is about comes before what only looks good
        if pic:
            w = _size(f); q += (0 if min(w) >= 700 else -2 if min(w) >= 450 else -5) - (9 if dull(f) else 0)
        rows.append((q, i, s, f if pic else None, m.get('focus') or [.5, .4], clear))
    for k in range(3):                                                             # the photos looked for just for this
        m = man.get(f'front{k + 1}', {}); f = p / m['file'] if m.get('file') else None; score = m.get('cover')
        if f and f.exists() and min(_size(f)) >= 450 and not dull(f) and (not isinstance(score, (int, float)) or score >= 5):
            rows = [r for r in rows if not (r[3] and man.get(r[2]['id'], {}).get('url') == m.get('url'))] + [(30 - k * .5 + (score or 7) * .3, -1, {'id': f'front{k + 1}', 'scene': {'type': 'photo'}}, f, m.get('focus') or [.5, .4], True)]
    rows = [r[:5] for r in rows if r[5]] or [r[:5] for r in rows]                  # a picture that does not show the topic stays away, however pretty it is
    rows.sort(key=lambda r: -r[0]); best, kinds = [], []
    for r in rows:                                                                # not four times the same kind of picture
        t = r[2]['scene']['type']
        if kinds.count(t) < (4 if t in ('toon', 'film') else 2) and not (t in ('toon', 'film') and any(abs(r[1] - b[1]) < 2 for b in best)) or r[2]['id'].startswith('front'):
            best.append(r); kinds.append(t)
        if len(best) == 4:
            break
    draw = [r for r in best if not r[3]]
    if draw:
        style = styles.load(sb['style']); data = render.page_data(p, {**sb, 'art': {}, 'chapters': [], 'wide': wide}, tl, style, read_json(p / 'geo.json'), man); data['clean'] = True; ids = {r[2]['id'] for r in draw}
        for s in data['shots']:
            if s['id'] in ids:
                t = s['scene']['type']; s['scene'] = {k: v for k, v in s['scene'].items() if k not in WORDS and (k != 'v' or t not in PLAIN)}; s['transition'] = 'cut'; s.pop('out', None); s['cx'] = 1260 if wide else None; s['cy'] = None if wide else -120
                if t in PLAIN and PLAIN[t] != 'plain':
                    s['scene']['v'] = PLAIN[t]
        times = {t['id']: t for t in tl['shots']}; job = [{'id': i, 'frames': [max(1, int(times[i]['dur'] * data['fps'] * .72))]} for i in ids]; got = {}
        for ev in render._node(p, data, {'mode': 'snap', 'out': str(out.resolve()), 'shots': job, 'workers': 2 if len(job) > 1 else 1}, 100):
            if ev['ev'] == 'snap' and not any(x.get('critical') for r in ev['results'] for x in r['issues']):
                got[ev['id']] = Path(ev['results'][0]['file'])
        best = [(q, i, s, f or got.get(s['id']), [.66, .5] if not f and wide else [.5, .5] if not f else fo) for q, i, s, f, fo in best]
    good = [r for r in best if r[3] and (r[2]['scene']['type'] in ('photo', 'portrait') or not dull(r[3]))]; best = [r for r in good if r[0] > 0] or good
    best = [(q, i, s, f, [fo[0], min(fo[1], .31)] if s['scene']['type'] == 'portrait' else fo) for q, i, s, f, fo in best]
    return [{'file': f, 'focus': fo, 'photo': s['scene']['type'] in ('photo', 'portrait') or s['scene']['type'] == 'toon' and man.get(s['id'], {}).get('kind') == 'painted', 'type': s['scene']['type'], 'id': s['id']} for _, _, s, f, fo in best if f]


def dull(f):
    """nearly one tone (a night photo, fog): nothing to look at on a small screen."""
    try:
        px = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', 'scale=40:40', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    if len(px) < 1600:
        return True
    m = sum(px) / len(px); return (sum((x - m) ** 2 for x in px) / len(px)) ** .5 < 20 or m < 24


def _size(f):
    try:
        w, h = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f]).strip().split(',')[:2]; return int(w), int(h)
    except (RuntimeError, ValueError, subprocess.SubprocessError):
        return 0, 0


# ---------------------------------------------------------------- drawing
FONTS = {'black': ("'Archivo Black'", 400, -.02), 'mont': ('Montserrat', 800, -.03), 'tight': ("'Inter Tight'", 800, -.045), 'serif': ('Newsreader', 500, -.03), 'pop': ('Poppins', 600, -.03)}
CSS = """@font-face{font-family:Montserrat;src:url(/fonts/montserrat-latin-800-normal.woff2)}@font-face{font-family:'Archivo Black';src:url(/fonts/archivo-black-400-normal.woff2)}@font-face{font-family:Newsreader;src:url(/fonts/Newsreader-500-normal.woff2)}
@font-face{font-family:'Inter Tight';src:url(/fonts/inter-tight-latin-800-normal.woff2)}@font-face{font-family:Poppins;src:url(/fonts/poppins-latin-600-normal.woff2)}
*{margin:0;box-sizing:border-box}body{overflow:hidden;position:relative}.p{position:absolute;background-size:cover;background-repeat:no-repeat}.a{position:absolute}.fit{position:absolute;display:flex;flex-direction:column;overflow:visible}.fit>div{line-height:.98;white-space:pre-wrap;overflow-wrap:normal}"""
FIT = """<script>window.ready=async()=>{await Promise.all(['Montserrat','Archivo Black','Newsreader','Inter Tight','Poppins'].map(f=>document.fonts.load("60px '"+f+"'")));for(const b of document.querySelectorAll('.fit')){const d=b.firstElementChild,W=b.clientWidth,H=b.clientHeight;let lo=20,hi=+b.dataset.max||400;
for(let i=0;i<14;i++){const m=(lo+hi)/2;d.style.fontSize=m+'px';const wide=[...d.querySelectorAll('span')].some(s=>s.offsetWidth>W);(d.scrollWidth<=W+1&&d.offsetHeight<=H&&!wide)?lo=m:hi=m}d.style.fontSize=lo+'px'}return 1}</script>"""


def _lum(c):
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)); return .3 * r + .59 * g + .11 * b


def _vivid(c):
    """the colour of the film's look, loud enough for a thumbnail."""
    h, l, s = colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))); l = min(.62, max(.5, l)); s = max(.85, s)
    while True:                                          # a deep blue is lost on black: lighter until it can be read
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        if .3 * r + .59 * g + .11 * b >= .4 or l > .8:
            return '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))
        l += .03


def _dark(c, k=.12):
    h, l, s = colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))); r, g, b = colorsys.hls_to_rgb(h, k, min(.7, s)); return '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))


def design(kind, w, h, pics, words, number, hot, seed):
    """one cover as a small web page."""
    R = random.Random(seed); wide = w > h; uri = lambda q: 'data:image/jpeg;base64,' + base64.b64encode(Path(q['file']).read_bytes()).decode(); esc = lambda t: str(t).replace('&', '&amp;').replace('<', '&lt;').replace('"', '&quot;')
    if kind == 'number' and number:                      # the number stands there large already
        words = re.sub(r'\s+', ' ', re.sub(re.escape(number), ' ', words, flags=re.I)).strip(' ,-–:') or words
    a = pics[0]; b = pics[1] if len(pics) > 1 else a; ink = '#0b0b0d' if _lum(hot) > .5 else '#ffffff'; font = R.choice(['black', 'mont', 'tight', 'pop'] if kind != 'poster' else ['serif', 'tight', 'black']); fam, wt, tr = FONTS[font]; latin = not re.search(r'[\u0900-\u0aff]', words); up = latin and font in ('black', 'mont', 'tight') and R.random() < .75
    ws = (words.upper() if up else words).split(); big = max(range(len(ws)), key=lambda i: (bool(re.search(r'\d', ws[i])), len(ws[i]) >= 4, i)) if ws else 0; u = min(w, h) / 720
    text = lambda c, mark, extra='': '<div style="font-family:%s,\'Nirmala UI\';font-weight:%d;letter-spacing:%sem;color:%s;%s">%s</div>' % (fam, wt if latin else 800, tr if latin else 0, c, extra, ' '.join(f'<span style="display:inline-block;{mark if i == big else ""}">{esc(x)}</span>' for i, x in enumerate(ws)))
    size = {q['file']: _size(q['file']) for q in pics}
    def at(q, box):                                      # like background-size:cover, with the subject in the middle of the box
        iw, ih = size[q['file']]; iw, ih = iw or 1, ih or 1; s = max(box[2] / iw, box[3] / ih) * 1.002; x = min(0, max(box[2] - iw * s, box[2] / 2 - q['focus'][0] * iw * s)); y = min(0, max(box[3] - ih * s, box[3] * .46 - q['focus'][1] * ih * s)); return f'background-size:{iw * s:.0f}px {ih * s:.0f}px;background-position:{x:.0f}px {y:.0f}px;'
    pic = lambda q, box, extra='': f'<div class="p" style="left:{box[0]}px;top:{box[1]}px;width:{box[2]}px;height:{box[3]}px;background-image:url({uri(q)});{at(q, box)}filter:{"contrast(1.14) saturate(1.2) brightness(1.06)" if not extra.startswith("!") else extra[1:].split(";")[0]};{extra.partition(";")[2] if extra.startswith("!") else extra}"></div>'
    def hero(q, look=''):                                # a picture behind everything; an upright photo stands on its side of a wide cover, so the face is never cut
        iw, ih = size[q['file']]
        if not wide and q['photo'] and iw > ih * 1.15:                               # a wide photo fills the upper part of a tall cover: twice as much of it is seen
            return pic(q, full, f'!brightness(.28) blur({26 * u}px);') + pic(q, (0, 0, w, h * .6), (look or '!contrast(1.14) saturate(1.2) brightness(1.06);') + '-webkit-mask-image:linear-gradient(180deg,#000 72%,transparent 100%);')
        if not wide or not q['photo'] or iw >= ih * 1.2:
            return pic(q, full, look)
        x = w * .4 if L else 0; fade = f'-webkit-mask-image:linear-gradient({"90deg" if L else "270deg"},transparent 0%,#000 30%);'
        return pic(q, full, f'!brightness(.35) blur({22 * u}px) saturate(1.1);') + pic(q, (x, 0, w * .6, h), (look or '!contrast(1.14) saturate(1.2) brightness(1.06);') + fade)
    fit = lambda box, inner, m=400, al='flex-start', extra='': f'<div class="fit" data-max="{m * u:.0f}" style="left:{box[0]:.0f}px;top:{box[1]:.0f}px;width:{box[2]:.0f}px;height:{box[3]:.0f}px;justify-content:{al};{extra}">{inner}</div>'
    shadow = f'text-shadow:0 {4 * u}px {22 * u}px rgba(0,0,0,.75),0 0 {60 * u}px rgba(0,0,0,.55);'; line = lambda c: f'-webkit-text-stroke:{9 * u}px {c};paint-order:stroke fill;'; full = (0, 0, w, h); flip = bool(a['photo'] and a['focus'][0] < .42); L = not flip      # words go where the subject is not
    side = (lambda k: f'<div class="a" style="inset:0;background:linear-gradient({"90deg" if L else "270deg"},rgba(4,4,8,.94) 0%,rgba(4,4,8,.78) {k - 16}%,rgba(4,4,8,0) {k + 16}%)"></div>') if wide else (lambda k: '<div class="a" style="inset:0;background:linear-gradient(180deg,rgba(4,4,8,.1) 30%,rgba(4,4,8,.55) 52%,rgba(4,4,8,.95) 72%)"></div>')
    col = (w * (.045 if L else .5), h * .1, w * .47, h * .8) if wide else (w * .07, h * .54, w * .86, h * .32); bar = f'<div class="a" style="left:0;top:0;width:{14 * u}px;height:100%;background:{hot}"></div>'; body = ''
    if kind == 'number' and number:
        N = f'<div style="font-family:\'Archivo Black\',\'Nirmala UI\';color:{hot};letter-spacing:-.045em;white-space:nowrap;{line("#050507")}{shadow}">{esc(number)}</div>'
        body = hero(a, '!contrast(1.15) saturate(1.1) brightness(.8);') + side(46) + (fit((col[0], h * .1, w * .56, h * .44), N, 330, 'flex-end') + fit((col[0], h * .57, w * .5, h * .32), text('#fff', '', shadow), 120) if wide else fit((w * .06, h * .46, w * .88, h * .22), N, 420, 'flex-end') + fit((w * .07, h * .69, w * .86, h * .17), text('#fff', '', shadow), 130))
    elif kind == 'split' and b is not a:
        cut = (f'polygon({"0 0,56% 0,44% 100%,0 100%"})', 'polygon(56% 0,100% 0,100% 100%,44% 100%)') if wide else ('polygon(0 0,100% 0,100% 44%,0 56%)', 'polygon(0 56%,100% 44%,100% 100%,0 100%)')
        half = [(0, 0, w * .56, h), (w * .44, 0, w * .56, h)] if wide else [(0, 0, w, h * .56), (0, h * .44, w, h * .56)]
        body = ''.join(f'<div class="a" style="inset:0;clip-path:{c}">{pic(q, bx)}</div>' for q, c, bx in zip((a, b), cut, half)) + f'<svg class="a" width="{w}" height="{h}" style="left:0;top:0"><line x1="{w * (.56 if wide else 0)}" y1="{0 if wide else h * .56}" x2="{w * (.44 if wide else 1)}" y2="{h if wide else h * .44}" stroke="{hot}" stroke-width="{16 * u}"/></svg>'
        body += f'<div class="a" style="left:0;right:0;bottom:0;height:{38 if wide else 40}%;background:linear-gradient(0deg,rgba(0,0,0,.92),rgba(0,0,0,0))"></div>' * wide + (fit((w * .06, h * .62, w * .88, h * .32), text('#fff', f'color:{hot}', line('#050507') + shadow + 'text-align:center;'), 150, 'flex-end') if wide else f'<div class="a" style="left:6%;top:42%;width:88%;height:16%;background:{hot};transform:rotate(-4deg);box-shadow:0 {12 * u}px {50 * u}px rgba(0,0,0,.6)">{fit((w * .04, h * .012, w * .8, h * .136), text(ink, "", "text-align:center;"), 170, "center")}</div>')
    elif kind == 'poster':
        k = .34 if wide else .27; y = h * (1 - k) if wide else h * .61; body = pic(a, (0, 0, w, h * (1 - k) + 2) if wide else (0, 0, w, h * .63)) + f'<div class="a" style="left:0;right:0;top:{y:.0f}px;bottom:0;background:{hot}"></div>' + (fit((w * .045, y + h * .03, w * .91, h * (k - .06)), text(ink, '', ''), 170, 'center') if wide else fit((w * .07, y + h * .03, w * .86, h * .24), text(ink, '', ''), 230, 'center'))
        body += f'<div class="a" style="left:0;right:0;top:{y - 10 * u:.0f}px;height:{10 * u:.0f}px;background:#fff"></div>'
    elif kind == 'circle':
        r = h * .33 if wide else w * .43; cx, cy = (w * (.72 if L else .28), h * .47) if wide else (w * .5, h * .29); dx = -1 if L else 1; back = b if b is not a else a
        arrow = f'<svg class="a" width="{w}" height="{h}" style="left:0;top:0;filter:drop-shadow(0 {6 * u}px {10 * u}px rgba(0,0,0,.6))"><g fill="none" stroke="{hot}" stroke-width="{17 * u}" stroke-linecap="round" stroke-linejoin="round">' + (f'<path d="M{cx + dx * r * 2.25:.0f} {h * .86:.0f} Q{cx + dx * r * 1.35:.0f} {h * .93:.0f} {cx + dx * r * .95:.0f} {cy + r * .78:.0f}"/><path d="M{cx + dx * r * 1.42:.0f} {cy + r * .86:.0f} L{cx + dx * r * .93:.0f} {cy + r * .74:.0f} L{cx + dx * r * .92:.0f} {cy + r * 1.26:.0f}"/>' if wide else '') + '</g></svg>'
        body = pic(back, full, f'!grayscale(.5) brightness(.42) blur({5 * u}px);') + f'<div class="a" style="left:{cx - r}px;top:{cy - r}px;width:{2 * r}px;height:{2 * r}px;border-radius:50%;overflow:hidden;border:{13 * u}px solid {hot};box-shadow:0 0 {90 * u}px rgba(0,0,0,.8),0 0 0 {5 * u}px #fff">{pic({**a, "focus": a["focus"] if a["photo"] else [.72 if wide else .5, .5]}, (0, 0, 2 * r, 2 * r))}</div>' + arrow + (fit((w * (.045 if L else .52), h * .12, w * .43, h * .62), text('#fff', f'color:{hot}', shadow), 190, 'center') if wide else fit((w * .07, h * .57, w * .86, h * .29), text('#fff', f'color:{hot}', shadow + 'text-align:center;'), 210, 'flex-start'))
    elif kind == 'strip':
        k = min(len(pics), 2 if not wide and any(q['type'] == 'portrait' for q in pics[:3]) else 3); cells = ''.join(pic(q, (w / k * i, 0, w / k + 1, h) if wide else (0, h * .66 / k * i, w, h * .66 / k + 1)) for i, q in enumerate(pics[:k])); gap = ''.join(f'<div class="a" style="{f"left:{w / k * i - 6 * u}px;top:0;width:{12 * u}px;height:100%" if wide else f"top:{h * .66 / k * i - 6 * u}px;left:0;height:{12 * u}px;width:100%"};background:#fff"></div>' for i in range(1, k))
        body = cells + gap + (f'<div class="a" style="left:-2%;top:56%;width:104%;height:34%;background:#0b0b0d;transform:rotate(-2deg);border-top:{9 * u}px solid {hot};border-bottom:{9 * u}px solid {hot}">{fit((w * .06, h * .03, w * .92, h * .25), text("#fff", f"color:{hot}", "text-align:center;"), 170, "center")}</div>' if wide else f'<div class="a" style="left:0;top:66%;width:100%;height:34%;background:#0b0b0d;border-top:{10 * u}px solid {hot}"></div>' + fit((w * .07, h * .685, w * .86, h * .2), text('#fff', f'color:{hot}', ''), 210, 'center'))
    elif kind == 'stamp':
        lines = f'<div style="border:{11 * u}px solid {hot};border-radius:{16 * u}px;padding:{16 * u}px {26 * u}px;display:inline-block;background:rgba(8,8,10,.72);transform:rotate({R.choice([-6, -5, 5])}deg)">'
        T = '<div style="font-family:\'Archivo Black\',\'Nirmala UI\';line-height:.98;color:%s">%s</div>'; body = hero(a, '!contrast(1.2) saturate(.75) brightness(.86);') + '<div class="a" style="inset:0;background:radial-gradient(circle at 60% 40%,rgba(0,0,0,0) 30%,rgba(0,0,0,.72) 100%)"></div>'
        bx = (w * (.05 if L else .47), h * .16, w * .48, h * .68) if wide else (w * .08, h * .55, w * .84, h * .28); body += f'<div class="a" style="left:{bx[0]}px;top:{bx[1]}px;width:{bx[2]}px;height:{bx[3]}px;border:{12 * u}px solid {hot};border-radius:{20 * u}px;background:rgba(8,8,10,.74);transform:rotate({R.choice([-5, -4, 4])}deg)">{fit((bx[2] * .06, bx[3] * .08, bx[2] * .84, bx[3] * .8), text(hot, "color:#fff", "text-align:center;" + ("text-transform:uppercase;" if latin else "")), 190, "center")}</div>'
    elif kind == 'giant':
        body = f'<div class="a" style="inset:0;background:{hot}"></div><div class="a" style="inset:0;background:radial-gradient(circle at {70 if L else 30}% 40%,rgba(255,255,255,.35),rgba(255,255,255,0) 60%)"></div>'; box = (w * (.47 if L else .03), h * .07, w * .5, h * .86) if wide else (w * .07, h * .07, w * .86, h * .49)
        body += f'<div class="a" style="left:{box[0]}px;top:{box[1]}px;width:{box[2]}px;height:{box[3]}px;border-radius:{34 * u}px;overflow:hidden;transform:rotate({3 if L else -3}deg);border:{12 * u}px solid #fff;box-shadow:0 {22 * u}px {70 * u}px rgba(0,0,0,.45)">{pic(a, (0, 0, box[2], box[3]))}</div>'
        body += fit((w * (.035 if L else .56), h * .1, w * .405, h * .8), text(ink, '', line(hot)), 230, 'center') if wide else fit((w * .07, h * .6, w * .86, h * .27), text(ink, '', ''), 240)
    elif kind == 'frame':
        dk = _dark(hot); tilt = R.choice([-5, 4]); body = f'<div class="a" style="inset:0;background:{dk};background-image:radial-gradient({hot}44 {2.4 * u}px,transparent {2.6 * u}px);background-size:{30 * u}px {30 * u}px"></div>'; s = (h * .78, h * .78) if wide else (w * .84, w * .9); x, y = (w * (.93 if L else .07) - (s[0] if L else 0), h * .1) if wide else (w * .07, h * .06)
        if b is not a:
            body += f'<div class="a" style="left:{x - (90 if L else -90) * u if wide else x + 40 * u}px;top:{y + 26 * u}px;width:{s[0]}px;height:{s[1]}px;background:#fff;padding:{18 * u}px;transform:rotate({-tilt * 1.7}deg);box-shadow:0 {16 * u}px {40 * u}px rgba(0,0,0,.5)"><div style="position:relative;width:100%;height:86%;overflow:hidden">{pic(b, (0, 0, s[0], s[1]), "!brightness(.7) grayscale(.6);")}</div></div>'
        body += f'<div class="a" style="left:{x}px;top:{y}px;width:{s[0]}px;height:{s[1]}px;background:#fff;padding:{18 * u}px;transform:rotate({tilt}deg);box-shadow:0 {22 * u}px {60 * u}px rgba(0,0,0,.6)"><div style="position:relative;width:100%;height:88%;overflow:hidden">{pic({**a, "focus": a["focus"] if a["photo"] else [.7 if wide else .5, .5]}, (0, 0, s[0], s[1]))}</div></div>'
        body += fit((w * (.04 if L else .585), h * .1, w * .375, h * .8), text('#fff', f'color:{hot}', shadow), 200, 'center') if wide else fit((w * .07, h * .6, w * .86, h * .26), text('#fff', f'color:{hot}', shadow), 230)
    elif kind == 'question':
        q = f'<div class="a" style="font:400 {(h * 1.12 if wide else w * 1.0):.0f}px/1 \'Archivo Black\';color:{hot};left:{(w * (.6 if L else .06)) if wide else w * .24:.0f}px;top:{-h * .06 if wide else h * .03:.0f}px;opacity:.94;text-shadow:0 0 {80 * u}px rgba(0,0,0,.7)">?</div>'
        body = hero(a, '!grayscale(.35) contrast(1.15) brightness(.55);') + q + side(50) + fit(col, text('#fff', f'color:{hot}', shadow), 200, 'center' if wide else 'flex-start')
    elif kind == 'bold':                                                            # the whole picture and two or three huge words
        big_ = lambda c, m: text(c, m, line('#050507') + shadow + 'line-height:.94;' + ('' if wide else 'text-align:center;'))
        body = pic({**a, 'focus': [.5, .5]}, full, '!contrast(1.1) saturate(1.18) brightness(1.05);') + (f'<div class="a" style="inset:0;background:linear-gradient(90deg,rgba(4,4,8,.82) 0%,rgba(4,4,8,.5) 38%,rgba(4,4,8,0) 62%)"></div>' if wide else '<div class="a" style="inset:0;background:linear-gradient(180deg,rgba(4,4,8,0) 46%,rgba(4,4,8,.62) 66%,rgba(4,4,8,.94) 100%)"></div>') + (fit((w * .04, h * .1, w * .5, h * .8), big_('#fff', f'color:{hot}'), 260, 'center') if wide else fit((w * .05, h * .575, w * .9, h * .285), big_('#fff', f'color:{hot}'), 300, 'center'))
    else:                                                                           # face: the picture does the work
        body = hero(a) + side(44) + bar * wide + fit(col, text('#fff', f'color:{hot}' if R.random() < .5 else f'background:{hot};color:{ink};padding:.02em .14em;margin:.05em 0;text-shadow:none', shadow), 200, 'center' if wide else 'flex-start')
    return f'<style>{CSS}body{{width:{w}px;height:{h}px;background:#0b0b0d}}</style>{body}{FIT}'


def sticker(p, sb, w, h):
    """"PART 1/3" on the covers of a series: in the grid of a channel the parts are seen to belong together."""
    from . import series
    s = (read_json(p / 'request.json', {}) or {}).get('series')
    if not s:
        return ''
    u = min(w, h) / 720; return f'<div class="a" style="left:{w * .035:.0f}px;top:{h * .045 if w > h else h * .1:.0f}px;background:#ffd21f;color:#0b0b0d;font:800 {58 * u:.0f}px/1 \'Inter Tight\',\'Nirmala UI\';padding:{13 * u:.0f}px {22 * u:.0f}px;border-radius:{12 * u:.0f}px;border:{5 * u:.0f}px solid #0b0b0d;box-shadow:0 {8 * u:.0f}px {24 * u:.0f}px rgba(0,0,0,.5);transform:rotate(-3deg)">{series.number(s, sb.get("language", "en")).upper()}</div>'


def draw(pages):
    with tempfile.TemporaryDirectory(prefix='vs_thumb_') as d:
        f = Path(d) / 'job.json'; f.write_text(json.dumps({'kit': str(paths.KIT), 'chrome': chrome_path(), 'pages': pages}), encoding='utf-8')
        for again in (0, 1):                                 # on a very busy PC the browser may fail to start once
            r = subprocess.run(['node', str(paths.ENGINE / 'still.mjs'), str(f)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
            if not r.returncode or again:
                break
            time.sleep(4)
    if r.returncode:
        raise RuntimeError('the thumbnails could not be drawn: ' + (r.stderr or r.stdout)[-200:])


def info(p):
    return read_json(p / 'thumbs.json', {})


def missing(sb):
    """the words for a film from the time before thumbnails: one small question to the writer."""
    if llm.provider_name() == 'offline':
        return sb.get('thumb') or {}
    from . import story
    L = [s['line'] for s in sb['shots']]; can = [(s['id'], s['scene']) for s in sb['shots'] if (s.get('scene') or {}).get('type') in STRONG]; q = {s['id']: s.get('media_query') for s in sb['shots']}
    seen = '\n'.join(f'{i}: {c["type"]} of {q[i] or c.get("object") or c.get("organ") or c.get("place") or "the scene"}' for i, c in can)
    try:
        return story.cover_words(llm.complete_json(f'The narration of a finished video:\n<<<\n{" ".join(L)[:6000]}\n>>>\nTitle: {sb.get("yt_title")}\nPictures in it:\n{seen}\nReturn ONLY JSON: {{{story.THUMB}, "fits": ["ids of the pictures that alone, without a word, show what the whole video is about; none that is only a comparison, a symbol or a side remark"]}}', lambda d: {**d['thumb'], 'fits': [x for x in d.get('fits') or d['thumb'].get('fits') or [] if x in q]} if d['thumb']['words'] else 1 / 0, fast=True, stage='thumbs', repairs=1), L)
    except Exception as e:
        log(f'no new words for the thumbnails ({str(e)[:60]})', 'thumbs', 'warn'); return sb.get('thumb') or {}


def words_for(sb, own=None):
    """three texts: the user's own, or the ones the writer made; the title when there is nothing better."""
    t = sb.get('thumb') or {}; W = [schema.clean(w, 40) for w in own or [] if str(w or '').strip()] or [w for w in t.get('words') or [] if w]
    if not W:
        first = next((s['scene'].get('title') for s in sb['shots'] if (s.get('scene') or {}).get('title')), ''); W = [re.sub(r'(\s+(the|a|an|of|to|in|is|was|and|for|ka|ke|ki|ko|se|mein|aur|hai|par|ne|ni|no|nu))+$', '', ' '.join(re.sub(r'[:,.!?|–—-].*', '', sb.get('title') or '').split()[:4]), flags=re.I) or first or 'Watch this']
    return [W[i % len(W)] for i in range(3)]


def make(p: Path, own=None, again=False, judge=True):
    """draws the three covers of a finished video. again: three other designs. own: words typed by the user."""
    sb = read_json(p / 'storyboard.json'); tl = read_json(p / 'timeline.json'); old = info(p); art = sb.get('art') or {}; wide = bool(sb.get('wide')); own = own if own is not None else old.get('own')
    key = sha([s.get('scene') for s in sb['shots']], sb.get('look'), sb.get('thumb'), own, wide, sb.get('title'), *([x] if (x := sticker(p, sb, 100, 100)) else []))[:16]
    if old.get('key') == key and not again and all((p / i['file']).exists() for i in old.get('items', [])) and old.get('items'):
        return old
    before = 'pictures' not in (sb.get('thumb') or {})                            # a film from before: its words, its own cover photos, and which scenes show the topic
    if before:
        t = old.get('texts') or {}; sb['thumb'] = t if 'pictures' in t else missing(sb)
    if (before or again) and sb.get('engine') == 'scenes' and cover_shots(sb) and llm.provider_name() != 'offline':
        if not any(k.startswith('front') for k in read_json(p / 'media' / 'manifest.json', {})):      # none yet, or the photo libraries did not answer last time
            man = media.fetch_batch(p, {**sb, 'shots': cover_shots(sb)}); md = p / 'metadata.md'; text = md.read_text(encoding='utf-8') if md.exists() else ''
            new = [c for c in dict.fromkeys(m.get('credit') for k, m in man.items() if k.startswith('front')) if c and c not in text]
            if new and text:                                                      # free photos ask for their maker's name
                md.write_text(text.rstrip() + ('\n' if '\nCredits:' in text else '\n\nCredits:\n') + ''.join(f'- {c}\n' for c in new), encoding='utf-8')
    w, h = (1280, 720) if wide else (1080, 1920); W = words_for(sb, own); num = (sb.get('thumb') or {}).get('number') or ''; rng = random.Random(None if again else art.get('seed') or p.name); out = p / 'thumbs'; out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='vs_pics_') as d:
        pics = pictures(p, sb, tl, wide, Path(d)) if sb.get('engine') == 'scenes' else []
        if not pics:                                                                 # a film of coded scenes: its own frames
            for i, k in enumerate((.12, .5, .8)):
                f = Path(d) / f'f{i}.jpg'; run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{tl["duration"] * k:.2f}', '-i', paths.film(p), '-frames:v', '1', '-q:v', '2', f]); pics.append({'file': f, 'focus': [.5, .4], 'photo': True, 'type': 'frame', 'id': str(i)})
        kinds = [k for k in looks.AXES['thumb'] if (NEED.get(k) != 'number' or num) and (NEED.get(k) != 'two' or len(pics) > 1) and not (sb.get('toon') and k in ('circle', 'question', 'strip') and any(q['photo'] for q in pics))]; used = [i['design'] for i in old.get('items', [])] if again else []
        first = art.get('thumb') if art.get('thumb') in kinds and not again else None; rest = [k for k in kinds if k != first]; rng.shuffle(rest); rest.sort(key=lambda k: k in used); picks = ([first] if first else []) + rest; picks = picks[:3]
        L = looks.looks().get(sb.get('look')) or {}; pal = [_vivid(c) for c in [(L.get('th') or {}).get('c') or '#ffc72c', *(L.get('pal') or []), '#ffd21f', '#ff3b30', '#19e3a1'] if re.fullmatch('#[0-9a-fA-F]{6}', c)]; hot = list(dict.fromkeys(pal))
        pages, items = [], []; art_ = painted(p, sb, wide, again)
        if art_:                                                                     # the painted moment is one of the three, the photos are the others
            picks = ['bold', *[k for k in picks if k != 'bold'][:2]]; pics = [{'file': art_, 'focus': [.5, .45], 'photo': True, 'type': 'painted', 'id': 'art'}, *pics]
        for i, k in enumerate(picks):
            order = pics[i % len(pics):] + pics[:i % len(pics)]
            if art_ and i:                                                           # only the first cover uses the painting
                order = [q for q in order if q['type'] != 'painted'] or order
            if k in ('question', 'circle') or k == 'poster' and wide:                          # no sign across a face, no face cut by a ring or a low wide frame
                order.sort(key=lambda q: q['type'] == 'portrait'); k = {'question': 'face', 'poster': 'frame'}.get(k, k) if order[0]['type'] == 'portrait' else k
            name = f'thumbs/{sha(key, k, i, rng.random())[:8]}.jpg'; pages.append({'html': design(k, w, h, order, W[i], num, hot[i % len(hot)], rng.randrange(10 ** 6)) + sticker(p, sb, w, h), 'w': w, 'h': h, 'out': str((p / name).resolve())}); items.append({'file': name, 'design': k, 'words': W[i]})
        draw(pages)
    same = sha(sb.get('yt_title'), *[(p / i['file']).read_bytes() for i in items])[:16]; best = old['judged'][1] if (old.get('judged') or [''])[0] == same else choose(p, sb, items) if judge else 0
    for f in out.glob('*.jpg'):
        if f'thumbs/{f.name}' not in [i['file'] for i in items]:
            f.unlink(missing_ok=True)
    write_json(p / 'thumbs.json', {'key': key, 'pick': best, 'by': 'ai', 'own': own, 'texts': sb.get('thumb'), 'items': items, **({'judged': [same, best]} if judge else {})}); use(p, best, 'ai'); log(f'3 thumbnails ready ({", ".join(i["design"] for i in items)})', 'thumbs'); return info(p)


def choose(p, sb, items):
    """a second pair of eyes on the three: readable on a phone, true, and the one people tap."""
    if llm.provider_name() == 'offline':
        return 0
    sheet = p / 'thumbs' / 'sheet.tmp.jpg'
    try:
        media.contact_sheet([p / i['file'] for i in items], sheet)
        ask = f'Three thumbnails for the video "{sb.get("yt_title")}" (it begins: "{" ".join(s["line"] for s in sb["shots"][:2])}"). On a phone they are as large as a stamp. Which one gets the most taps from strangers and is still true? A picture that shows the wrong thing (a baseball where the video is about cricket, a wrong flag, a broken hand) never wins. Look for: something is happening or clearly wrong in the picture (a building, a skyline or a calm landscape loses), one clear subject, words readable at a glance and not covering the face or subject, strong contrast, curiosity. Return ONLY JSON {{"best": 1, "why": "at most 10 words"}}.'
        return min(2, max(0, int(llm.complete_json(ask, lambda d: {'best': int(d['best'])}, images=[sheet], fast=True, stage='thumbs', repairs=1)['best']) - 1))
    except Exception as e:
        log(f'thumbnails not compared ({str(e)[:80]}); using the first', 'thumbs', 'warn'); return 0
    finally:
        sheet.unlink(missing_ok=True)


def use(p: Path, n, by='you'):
    """this one goes online with the video, and is the picture of the video in the library."""
    d = info(p); n = int(n)
    if not 0 <= n < len(d.get('items', [])):
        raise ValueError('there is no such thumbnail')
    f = p / d['items'][n]['file']; run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-q:v', '2', p / 'cover.jpg']); run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-vf', 'scale=640:360' if paths.is_wide(p) else 'scale=360:640', '-q:v', '3', p / 'thumb.jpg'])
    write_json(p / 'thumbs.json', {**d, 'pick': n, 'by': by}); return info(p)
