"""Real moving pictures inside a film, only when the creator switches them on (request.clips, off by default). They come from archives whose
films may be used on a channel that earns money: Wikimedia Commons (public domain, CC0, CC BY, CC BY-SA, with the name in the description), NASA
and the Prelinger Archives. Never from YouTube, Instagram or a browser: other people's videos bring copyright claims, and YouTube does not pay
for reused ones. Two requests for a whole video: which sentences and what to look for, then one look at the frames that were found.
A clip replaces the scene of its shot; when nothing fits, the scene stays as it is. The sound of a clip is never used."""
import json, re, shutil, tempfile, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import ends, llm, media, schema
from .util import log, read_json, run, write_json, swap

FPS, SECONDS = 24, 9.0
HAVE = {}                                      # films fetched for the video in work, so that a long one can serve several sentences
SLOTS = threading.Semaphore(1)                 # Wikimedia answers "too many requests" to more
TAG = {'en': 'File footage', 'hinglish': 'File footage', 'hi': 'फ़ाइल फ़ुटेज', 'gu': 'ફાઇલ ફૂટેજ'}          # as on TV news: a real film, not claimed to be the very moment
FILM = re.compile(r'\.(webm|ogv|mpe?g|mp4|mov)$', re.I); BAD = re.compile(r'pronunciation|\blecture|webinar|interview|podcast|\btalk\b|conference|tutorial|screencast|\btrailer|sign language|wikimania|wikipedia|animation|simulation|gameplay|timelapse of edit', re.I)
COMMONS = 'https://commons.wikimedia.org/w/api.php?'


def _safe(u):
    return urllib.parse.quote(u.replace('http:', 'https:', 1), safe="%/:?=&~+,;@()!$*'")


def _ask(url, timeout=14):
    return json.loads(media._get(url, timeout, tries=1))


def _commons(titles):
    """film files -> candidates that may be used."""
    out = []
    for n in range(0, len(titles), 40):
        j = _ask(COMMONS + urllib.parse.urlencode({'action': 'query', 'format': 'json', 'titles': '|'.join(titles[n:n + 40]), 'prop': 'videoinfo', 'viprop': 'url|size|extmetadata|derivatives'}))
        for p in (j.get('query', {}).get('pages') or {}).values():
            v = (p.get('videoinfo') or [{}])[0]; md = v.get('extmetadata') or {}; lic = (md.get('LicenseShortName') or {}).get('value', ''); about = re.sub(r'<[^>]+>', ' ', (md.get('ImageDescription') or {}).get('value', '')); name = p['title'][5:]
            if not media.OK_LIC.search(lic) or not 4 <= float(v.get('duration') or 0) <= 300 or min(v.get('width') or 0, v.get('height') or 0) < 230 or BAD.search(name) or media.MADE.search(name + ' ' + about):
                continue
            want = 720 if float(v['duration']) <= 45 else 480 if float(v['duration']) <= 150 else 360; D = sorted((d for d in v.get('derivatives') or [] if d.get('height') and FILM.search(str(d.get('src')).split('?')[0])), key=lambda d: abs(d['height'] - want)); artist = re.sub(r'<[^>]+>', '', (md.get('Artist') or {}).get('value', '')).strip()[:60] or 'unknown'
            url = D[0]['src'] if D else v['url']; out.append({'url': url, 'small': url, 'secs': float(v['duration']), 'title': name, 'about': ' '.join(about.split())[:110], 'credit': f'{name} - {artist}, {lic}, {v.get("descriptionurl", "")}'})
    return out


def commons(W):
    """{shot id: candidates}: the films in the article about the subject and in the category "Videos of ..." (for all shots together, because
    Wikimedia wants few requests). The search of Commons is often too busy, so it is only asked for what is still missing."""
    T = {w['id']: [] for w in W}; films = lambda rows: [r['title'] for r in rows if FILM.search(r['title']) and not BAD.search(r['title'])]
    try:
        q = _ask('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', 'redirects': 1, 'titles': '|'.join(dict.fromkeys(w['article'] for w in W)), 'prop': 'images', 'imlimit': 500})).get('query') or {}
        to = {r['from']: r['to'] for k in ('normalized', 'redirects') for r in q.get(k, [])}; page = {p.get('title'): films(p.get('images') or []) for p in (q.get('pages') or {}).values()}
        for w in W:
            x = w['article']; x = to.get(x, x); T[w['id']] += page.get(to.get(x, x), [])
    except Exception as e:
        log(f'Wikipedia: {str(e)[:80]}', 'assets', 'warn')

    asked = [0]

    def more(w):
        for kind in ('category', 'search'):
            if T[w['id']] if kind == 'category' else (T[w['id']] or asked[0] > 0):      # Wikimedia allows nine requests a minute
                return
            asked[0] += kind == 'search'
            try:
                p = {'list': 'categorymembers', 'cmtitle': 'Category:Videos of ' + w['things'], 'cmtype': 'file', 'cmlimit': 50} if kind == 'category' else {'list': 'search', 'srsearch': w['find'] + ' filetype:video', 'srnamespace': 6, 'srlimit': 10}
                q = _ask(COMMONS + urllib.parse.urlencode({'action': 'query', 'format': 'json', **p})).get('query') or {}; T[w['id']] += films(q.get('categorymembers') or q.get('search') or [])
            except Exception:
                pass
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(more, W))
    for w in W:
        words = set(re.findall(r'\w{4,}', (w['find'] + ' ' + w['things']).lower())); T[w['id']] = sorted(dict.fromkeys(T[w['id']]), key=lambda t: -sum(x in t.lower() for x in words))[:8]
    info = {c['title']: c for c in _commons(list(dict.fromkeys(t for L in T.values() for t in L)))}; return {k: [info[t[5:]] for t in L if t[5:] in info][:2] for k, L in T.items()}


def nasa(w):
    out = []
    for it in _ask('https://images-api.nasa.gov/search?' + urllib.parse.urlencode({'q': w['find'], 'media_type': 'video', 'page_size': 6})).get('collection', {}).get('items', [])[:4]:
        d = it['data'][0]
        if BAD.search(d.get('title', '')):
            continue
        files = [_safe(f) for f in _ask(_safe(it['href']))]; best = [f for k in ('~medium.mp4', '~mobile.mp4', '~large.mp4', '~orig.mp4') for f in files if f.endswith(k)]
        if best:
            small = [f for k in ('~mobile.mp4', '~small.mp4', '~preview.mp4') for f in files if f.endswith(k)]; out.append({'url': best[0], 'small': (small or best)[0], 'secs': 0, 'title': d.get('title', ''), 'about': d.get('description', '')[:110], 'credit': f'{d.get("title", "")} - NASA ({d.get("center", "")}), public domain, https://images.nasa.gov/details/{urllib.parse.quote(d.get("nasa_id", ""))}'})
    return out


def prelinger(w):
    """American films of 1920 to 1970, given to the public domain."""
    out = []; q = f'({w["find"]}) AND collection:prelinger AND mediatype:movies AND licenseurl:*publicdomain*'
    for d in _ask('https://archive.org/advancedsearch.php?' + urllib.parse.urlencode({'q': q, 'fl[]': 'identifier', 'rows': 2, 'output': 'json'}))['response']['docs']:
        m = _ask(f'https://archive.org/metadata/{d["identifier"]}'); F = [f for f in m.get('files', []) if f['name'].lower().endswith('.mp4') and f.get('length')]; F.sort(key=lambda f: abs(int(f.get('height') or 480) - 480)); t = m.get('metadata', {})
        if F:
            L = str(F[0]['length']); secs = sum(float(x) * 60 ** i for i, x in enumerate(reversed(L.split(':')))); about = t.get('description', ''); about = ' '.join(about) if isinstance(about, list) else about
            out.append({'url': f'https://archive.org/download/{d["identifier"]}/{urllib.parse.quote(F[0]["name"])}', 'secs': secs, 'title': str(t.get('title', '')), 'about': re.sub(r'<[^>]+>', ' ', about)[:110], 'credit': f'{t.get("title", "")} - Prelinger Archives, public domain, https://archive.org/details/{d["identifier"]}'})
    return out


def wishes(sb, most, man=None):
    """which sentences a real film could show, and how to find it."""
    ok = [s for i, s in enumerate(sb['shots']) if i and s.get('scene') and not ends.is_card(s) and s['scene'].get('type') not in ('custom', 'clip', 'quote', 'portrait') and not (s['scene'].get('type') == 'photo' and s['id'] in (man or {}))]            # a photo that was checked is truer than a film of something similar
    if not ok:
        return []
    ask = f'''Documentary "{sb["title"]}". For which of these sentences could a short piece of REAL film from a free archive (Wikimedia Commons, NASA, American public domain films of 1920 to 1970) truthfully show what is said? Think of machines, places, animals, nature, weather, factories, traffic, crowds, rockets, historic newsreels, medical imaging. Not for feelings, numbers, private moments or events nobody filmed. A film of another country, climate or event is never right for a story that happened in one particular place.
SENTENCES
{chr(10).join(f'{s["id"]}: {s["line"]}' for s in ok)}
Choose at most {most}, the best first, never two neighbours. For each: "article" = exact English Wikipedia article of the thing to be seen; "things" = the plural as in the Commons category "Videos of ..." (for example "steam locomotives", "Mumbai"); "find" = 1 to 3 English search words; "source" = nasa for space and rockets, prelinger for everyday life, factories, banks, cars and housing of old America when any such film fits the sentence, otherwise commons; "label" = 1 to 4 words for the screen that name what is seen, in the language and letters of the sentences.
JSON only: {{"shots": [{{"id": "s04", "article": "...", "things": "...", "find": "...", "source": "commons", "label": "..."}}]}}'''
    ids = {s['id']: i for i, s in enumerate(sb['shots'])}; good = {s['id'] for s in ok}

    def check(j):
        out = []
        for w in j['shots']:
            if isinstance(w, dict) and w.get('id') in good and w.get('find') and all(abs(ids[w['id']] - ids[o['id']]) > 1 for o in out):
                out.append({'id': w['id'], 'label': schema.clean(w.get('label'), 40), 'source': str(w.get('source')), **{k: schema.clean(w.get(k) or w['find'], 80) for k in ('article', 'things', 'find')}})
        return out[:most]
    return llm.complete_json(ask, check, fast=True, stage='assets', repairs=1)


def _strip(c, out: Path):
    """four moments of one film side by side. -> the moments. Wikimedia films are short: the film is fetched once instead of asking for every moment."""
    T = [round(c['secs'] * (k + (0, -.09, .08)[c.get('turn', 0)]), 1) for k in (.14, .38, .62, .86)]; src = c.get('small') or c['url']; key = (str(out.parent), src)
    if 'wikimedia.org' in src:
        with SLOTS:
            f = HAVE.get(key) or out.with_suffix('.webm')
            if key not in HAVE:
                f.write_bytes(media._get(src, 40, tries=2)); HAVE[key] = f
            src = c['file'] = f
    net = [] if isinstance(src, Path) else ['-user_agent', media._ua(), '-rw_timeout', '12000000']; ins = [x for t in T for x in (*net, '-ss', str(t), '-i', src)]
    run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ''.join(f'[{i}:v]scale=300:170:force_original_aspect_ratio=decrease,pad=300:170:(ow-iw)/2:(oh-ih)/2,setsar=1[a{i}];' for i in range(4)) + '[a0][a1][a2][a3]hstack=4', '-frames:v', '1', '-q:v', '4', out], timeout=45); return T


def _length(url):
    try:
        return float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', *(['-user_agent', media._ua()] if str(url).startswith('http') else []), url], timeout=25).strip() or 0)
    except Exception:
        return 0


def _cut(c, t, out: Path):
    """up to nine seconds around t without a cut of the old film in between; False when nothing calm is long enough."""
    a = max(0, t - 4); raw = out.with_suffix('.raw.mp4')
    run(['ffmpeg', '-v', 'error', '-y', *([] if c.get('file') else ['-user_agent', media._ua(), '-rw_timeout', '20000000']), '-ss', f'{a:.2f}', '-i', c.get('file') or c['url'], '-t', '14', '-an', '-vf', "yadif=deint=interlaced,scale='min(1280,iw)':-2,fps=" + str(FPS), '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', raw], timeout=90)
    seen = run(['ffmpeg', '-v', 'error', '-i', raw, '-vf', "select='gt(scene,0.3)',metadata=print:file=-", '-f', 'null', '-'], timeout=40); cuts = [float(x) for x in re.findall(r'pts_time:([\d.]+)', seen)]; end = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', raw]).strip() or 0)
    m = min(t - a, max(0, end - .1)); lo = max([x for x in cuts if x <= m] or [0]) + (.08 if cuts else 0); hi = min([x for x in cuts if x > m] or [end]) - .08
    if hi - lo < 2.2:
        raw.unlink(missing_ok=True); return False
    lo = max(lo, min(m - 1.0, hi - SECONDS)); run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{lo:.2f}', '-i', raw, '-t', f'{min(SECONDS, hi - lo):.2f}', '-an', '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], timeout=40); raw.unlink(missing_ok=True)
    D = [float(x) for x in re.findall(r'YDIF=([\d.]+)', run(['ffmpeg', '-v', 'error', '-i', out, '-vf', 'scale=320:-2,signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=-', '-f', 'null', '-'], timeout=40))]
    if sum(D) / max(1, len(D)) < .12:                      # a still picture that was saved as a film
        out.unlink(missing_ok=True); return False
    return True


def fetch(project: Path, sb):
    """finds, checks and cuts the clips and changes the scenes of their shots. Returns the ids. Never stops a film."""
    n = len(sb['shots']); most = min(12, max(3, round(n * .14))) if sb.get('wide') else min(4, max(2, round(n * .25))); man = read_json(project / 'media' / 'manifest.json', {}); done = []
    try:
        most = max(1, most - sum((s.get('scene') or {}).get('type') == 'clip' for s in sb['shots'])); log('looking for real video clips in free archives', 'assets', pct=30); W = wishes(sb, most, man)
        if not W:
            log('no sentence of this story needs a real clip', 'assets'); return []

        def find(w):
            other = {'nasa': nasa, 'prelinger': prelinger}.get(w['source'])
            try:
                return other(w)[:2] if other else []
            except Exception as e:
                log(f'{w["source"]}: {str(e)[:80]}', 'assets', 'warn'); return []
        with ThreadPoolExecutor(5) as ex:
            first = list(ex.map(find, W))
        left = [w for w, a in zip(W, first) if not a]; wiki = commons(left) if left else {}
        found = [(a + wiki.get(w['id'], []))[:3] for w, a in zip(W, first)]
        for i, w in enumerate(W):                              # nothing found: a film that was found for another sentence and has the same name in its title
            words = set(re.findall(r'\w{4,}', w['find'].lower())); found[i] = found[i] or [c for L in found for c in L if len(words & set(re.findall(r'\w{4,}', c['title'].lower().replace('_', ' ')))) > 1][:1]
        rows, urls = [], {}
        for w, L in zip(W, found):
            for c in L:
                n = urls.get(c['url'], 0)
                if n < (3 if c['secs'] >= 100 else 1):                 # a long film shows another moment each time
                    urls[c['url']] = n + 1; rows.append((w, {**c, 'turn': n}))
        log('films to look at: ' + ', '.join(f'{w["id"]} {w["find"]} {len(L)}' for w, L in zip(W, found)), 'assets'); rows = rows[:24]; began = time.time()
        with tempfile.TemporaryDirectory(prefix='vs_clips_') as d:
            d = Path(d)

            def strip(k):
                c = rows[k][1]
                if time.time() - began > 90:                       # a slow archive must not hold up the film
                    return None
                try:
                    c['secs'] = c['secs'] or _length(c['url'])
                    if c['secs'] < 4:
                        return None
                    c['at'] = _strip(c, d / f'{k}.jpg'); return k
                except Exception as e:
                    log(f'film "{c["title"][:50]}" could not be opened: {str(e)[:90]}', 'assets', 'warn'); return None
            with ThreadPoolExecutor(6) as ex:
                ready = [k for k in ex.map(strip, range(len(rows))) if k is not None]
            if not ready:
                log('no free film was found for this story; the drawn scenes stay', 'assets'); return []
            sheets = []
            for q in range(0, len(ready), 8):
                f = d / f'sheet{q}.jpg'; part = ready[q:q + 8]; font = "drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='%s':fontsize=40:fontcolor=white:box=1:boxcolor=black@0.9:boxborderw=8:x=8:y=8"
                run(['ffmpeg', '-v', 'error', '-y', *[x for k in part for x in ('-i', d / f'{k}.jpg')], '-filter_complex', ''.join(f'[{i}]{font % (k + 1) if Path("C:/Windows/Fonts/arialbd.ttf").exists() else "null"}[r{i}];' for i, k in enumerate(part)) + ''.join(f'[r{i}]' for i in range(len(part))) + (f'vstack={len(part)}' if len(part) > 1 else 'null'), '-frames:v', '1', '-q:v', '3', f]); sheets.append(f)
            lines = {s['id']: s['line'] for s in sb['shots']}
            q = (f'Picture check for the documentary "{sb["title"]}". Every numbered row of the sheets shows four moments (1 to 4, left to right) of one archive film:\n' + '\n'.join(f'row {k + 1} = for {rows[k][0]["id"]}, sentence: "{lines[rows[k][0]["id"]]}", wanted: {rows[k][0]["find"]}. File: "{rows[k][1]["title"][:80]}" ({rows[k][1]["about"]})' for k in ready)
                 + '\nAnswer for every row: "shows" = what is really seen, 3 to 8 words; "moment" = the best of the four, 1 to 4: moving life or machines, clear, no title card, no person talking into the camera, no big text or logo of a TV station; "fit" = 0 to 10: would a viewer who hears the sentence find this film right and true (9 = the very thing the sentence speaks of, 7 = a fair example of it, 4 = only the same topic: a motorcycle being repaired for a sentence about deliveries, a foreign or old place for a sentence about India today); "elsewhere" = true if it was filmed at another particular place or event, or in another climate, than the one the story is about (a lake in California or a snowy forest for a story in Africa, the rescue after another disaster, an unrelated laboratory); "bad" = true for injured or dead people, violence, a private person in distress, a computer animation, an AI picture, or a black or unreadable picture.\nJSON only: {"rows": {"1": {"shows": "...", "moment": 2, "fit": 8, "elsewhere": false, "bad": false}}}')
            ans = llm.complete_json(q, lambda j: j['rows'], images=sheets, fast=True, stage='assets', prefer='gemini', repairs=1); (project / 'media').mkdir(exist_ok=True)

            def make(w):
                L = sorted((k for k in ready if rows[k][0] is w and isinstance(ans.get(str(k + 1)), dict)), key=lambda k: -float(ans[str(k + 1)].get('fit') or 0))
                for k in L:
                    v, c = ans[str(k + 1)], rows[k][1]
                    if float(v.get('fit') or 0) < 7 or v.get('bad') is not False or v.get('elsewhere') is True or re.search(r'animat|render|cgi|diagram|simulat|illustrat|title card|logo', str(v.get('shows')), re.I):
                        log(f'{w["id"]}: clip "{c["title"][:50]}" refused: {v.get("shows")}', 'assets'); continue
                    try:
                        out = project / 'media' / f'{w["id"]}.mp4'
                        if _cut(c, c['at'][max(0, min(3, int(v.get('moment') or 1) - 1))], out):
                            jpg = project / 'media' / f'{w["id"]}.jpg'; run(['ffmpeg', '-v', 'error', '-y', '-ss', '1', '-i', out, '-frames:v', '1', '-q:v', '3', jpg]); return w, c, v
                    except Exception as e:
                        log(f'{w["id"]}: clip failed ({str(e)[:80]})', 'assets', 'warn')
            with ThreadPoolExecutor(3) as ex:
                got = [g for g in ex.map(make, W) if g]
        for w, c, v in got:
            s = next(s for s in sb['shots'] if s['id'] == w['id']); s['scene'] = {'type': 'clip', 'title': w['label'], 'tag': TAG.get(sb.get('language'), TAG['en'])}; s['media_query'] = ''
            man[w['id']] = {'url': c['url'], 'focus': [.5, .45], 'credit': c['credit'], 'source': 'film', 'query': '', 'file': f'media/{w["id"]}.jpg', 'clip': f'media/{w["id"]}.mp4'}; done.append(w['id']); log(f'{w["id"]}: real clip - {v.get("shows")} - {c["credit"][:80]}', 'assets')
        write_json(project / 'media' / 'manifest.json', man)
        if not done:
            log('no free film fits these sentences well enough; the drawn scenes stay', 'assets')
    except Exception as e:
        log(f'no real clips this time ({str(e)[:140]})', 'assets', 'warn')
    return done


def frames(project: Path, sb, tl, man):
    """the single pictures of every clip for the renderer: shot id -> {n, fps}. They are removed again when the film is finished."""
    out = {}; T = {t['id']: t['dur'] for t in tl['shots']}
    for s in sb['shots']:
        f = project / str((man.get(s['id']) or {}).get('clip') or 'none')
        if (s.get('scene') or {}).get('type') != 'clip' or not f.is_file():
            continue
        d = project / 'media' / f'frames_{s["id"]}'
        if not d.exists():
            tmp = d.with_name(d.name + '.part'); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(); run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-t', f'{T[s["id"]] + .3:.2f}', '-q:v', '4', tmp / '%04d.jpg'], timeout=60); shutil.rmtree(d, ignore_errors=True); swap(tmp, d)
        out[s['id']] = {'n': len(list(d.glob('*.jpg'))), 'fps': FPS}
    return out


def tidy(project: Path):
    for d in (project / 'media').glob('frames_s*'):
        shutil.rmtree(d, ignore_errors=True)
