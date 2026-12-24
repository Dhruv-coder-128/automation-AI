"""Verified media pipeline: search open archives -> vision relevance gate -> (AI image) -> procedural plate in-scene.
Cache keys are SHA-256. Every used file is credited. Also prepares the public-domain world map for geo styles."""
import json, re, shutil, subprocess, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import llm, paths, config
from .util import log, run, sha, read_json, write_json, backoff

UA = 'VideoStudio/2.0 (local personal video tool) python-urllib'
WIKI = ('wikimedia.org', 'wikipedia.org')


def _ua():
    link = str(config.load().get('CONTACT_URL') or '').strip()                 # only what the user typed in Settings, never anything automatic
    return f'VideoStudio/2.0 ({link}) python-urllib' if re.fullmatch(r'https?://[^\s()<>]{4,200}', link) else UA


def _wiki_slot():
    """waits until a request to Wikimedia fits in this minute's allowance. The log is a file, so back-to-back videos share it."""
    limit = 150 if _ua() != UA else 9; f = paths.CACHE / 'wiki_requests.json'
    while True:
        with _HLOCK:
            now = time.time(); t = [x for x in read_json(f, []) if now - 61 < x <= now]
            if len(t) < limit:
                write_json(f, t + [now]); return
            wait = t[0] + 61 - now
        time.sleep(min(20, max(.2, wait)))
OK_LIC = re.compile(r'public domain|^pd\b|cc0|^cc[ -]by([ -]sa)?[ -]?[\d.]*|no restrictions|^godl', re.I)       # GODL-India: photos of the Indian government, commercial use allowed with name and link


_HOSTS = {}; _HLOCK = threading.Lock()


def _polite(host, gap=0.45):
    """archives rate-limit bursts (HTTP 429): at most one request per host every `gap` seconds, across threads."""
    with _HLOCK:
        lock, last = _HOSTS.setdefault(host, [threading.Lock(), 0.0])
    with lock:
        wait = _HOSTS[host][1] + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _HOSTS[host][1] = time.monotonic()


def _get(url, timeout=60, headers=None, tries=4):
    host = urllib.parse.urlsplit(url).hostname or ''
    for attempt in range(tries):
        if host.endswith(WIKI):
            _wiki_slot()
        elif host.endswith('openverse.org'):
            _polite(host)
        req = urllib.request.Request(url, headers={'User-Agent': _ua() if host.endswith(WIKI) else UA, **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == tries - 1:
                raise
            ra = e.headers.get('Retry-After', '')
            time.sleep(min(20, float(ra)) if ra.replace('.', '', 1).isdigit() else 3 * (attempt + 1))


def _calm(url, timeout, tries=4):
    """the answer of a Wikipedia address. "Search is currently too busy" comes as a normal answer without pages: wait a moment and ask again."""
    for i in range(tries):
        j = json.loads(_get(url, timeout)); code = str((j.get('error') or {}).get('code', '')) if isinstance(j, dict) else ''
        if not re.search('busy|maxlag|readonly|timeout', code):
            return j
        time.sleep(1.5 * (i + 1))
    raise RuntimeError('the search of Wikipedia is too busy right now')


def _json(url):
    return backoff(lambda: _calm(url, 60), tries=2)


def search_commons(q, n=8):
    u = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({
        'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': f'{q} filetype:bitmap', 'gsrnamespace': 6, 'gsrlimit': n,
        'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size', 'iiurlwidth': 1280})
    pages = sorted((_json(u).get('query', {}).get('pages') or {}).values(), key=lambda p: p.get('index', 99))
    for p in pages:
        ii = p.get('imageinfo', [{}])[0]; md = ii.get('extmetadata', {})
        lic = md.get('LicenseShortName', {}).get('value', '')
        if not OK_LIC.search(lic) or ii.get('width', 0) < 600:
            continue
        artist = re.sub(r'<[^>]+>', '', md.get('Artist', {}).get('value', '')).strip()[:60] or 'unknown'
        yield {'url': ii.get('thumburl') or ii['url'], 'w': ii['width'], 'h': ii['height'], 'title': p['title'][5:], 'credit': f'{p["title"][5:]} - {artist}, {lic}, {ii.get("descriptionurl", "")}'}


def search_wikipedia(q, n=4):
    """lead images of the best-matching Wikipedia articles: the most reliable picture of a person / place / event.
    Only files hosted on Commons with a free licence are used (fair-use enwiki files are skipped)."""
    u = 'https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({
        'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': q, 'gsrlimit': n, 'prop': 'pageimages', 'piprop': 'name'})
    pages = sorted((_json(u).get('query', {}).get('pages') or {}).values(), key=lambda p: p.get('index', 99))
    names = [p['pageimage'] for p in pages if p.get('pageimage') and not p['pageimage'].lower().endswith(('.svg', '.gif'))]
    if not names:
        return
    u = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({
        'action': 'query', 'format': 'json', 'titles': '|'.join('File:' + x for x in names), 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size', 'iiurlwidth': 1280})
    got = {p.get('title', '')[5:].replace(' ', '_'): p for p in (_json(u).get('query', {}).get('pages') or {}).values() if p.get('imageinfo')}
    for name in names:
        p = got.get(name.replace(' ', '_'))
        if not p:
            continue
        ii = p['imageinfo'][0]; md = ii.get('extmetadata', {}); lic = md.get('LicenseShortName', {}).get('value', '')
        if OK_LIC.search(lic) and ii.get('width', 0) >= 400:
            artist = re.sub(r'<[^>]+>', '', md.get('Artist', {}).get('value', '')).strip()[:60] or 'unknown'
            yield {'url': ii.get('thumburl') or ii['url'], 'w': ii['width'], 'h': ii['height'], 'title': p['title'][5:], 'credit': f'{p["title"][5:]} - {artist}, {lic}, {ii.get("descriptionurl", "")}'}


_down = {}                      # an extra photo library that refused once is left alone for the rest of this video


def search_openverse(q, n=8):
    if 'openverse' in _down:
        return
    u = 'https://api.openverse.org/v1/images/?' + urllib.parse.urlencode({'q': q, 'license': 'pdm,cc0,by,by-sa', 'page_size': n, 'mature': 'false'})
    try:
        found = json.loads(_get(u, 12, tries=1)).get('results', [])
    except (OSError, ValueError) as e:
        _down['openverse'] = str(e); raise RuntimeError(f'the second photo library does not answer ({str(e)[:60]}), going on without it')
    for r in found:
        about = ' '.join([str(r.get('title') or ''), str(r.get('creator') or ''), *(str(t.get('name') or '') for t in r.get('tags') or [] if isinstance(t, dict))])
        if (r.get('width') or 0) >= 600 and not MADE.search(about):
            yield {'url': r['url'], 'w': r['width'], 'h': r['height'], 'title': r.get('title', ''), 'credit': f'{r.get("title", "")} - {r.get("creator", "unknown")}, {r.get("license", "")} {r.get("license_version", "")}, {r.get("foreign_landing_url", "")}'}


def search_nasa(q, n=6):
    u = 'https://images-api.nasa.gov/search?' + urllib.parse.urlencode({'q': q, 'media_type': 'image', 'page_size': n})
    for it in _json(u).get('collection', {}).get('items', [])[:n]:
        d = it['data'][0]; links = it.get('links') or []
        if links:
            href = links[0]['href'].replace('~thumb', '~medium').replace(' ', '%20')
            yield {'url': href, 'w': 1200, 'h': 900, 'title': d.get('title', ''), 'credit': f'{d.get("title", "")} - NASA ({d.get("center", "")}), public domain, https://images.nasa.gov/details/{d.get("nasa_id", "")}'}


MADE = re.compile(r'dall[\W_]?e\b|midjourney|stable[\W_]?diffusion|\b(ai|a\.i\.)[\W_]?(generated|art|image|created)|generative ai|generated (by|with|using) (an? )?(ai\b|artificial)|artificial intelligence|firefly image|imagen ?\d|craiyon|nightcafe|\bflux\.1', re.I)
SQUARES = ((255, 255, 102), (66, 255, 255), (81, 218, 76), (255, 110, 60), (60, 70, 255))      # the five little squares DALL-E leaves in the lower right corner


def painted_by_ai(f):
    """an invented picture that a photo library lists as a photo: it must never stand for the real thing."""
    try:
        w, h = (int(x) for x in run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f]).strip().split(',')[:2]); a, b = round(w * 80 / 1024), round(w * 16 / 1024)
        px = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', f'crop={a}:{b}:{w - a}:{h - b},scale=5:1:flags=area', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=20).stdout
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False
    return len(px) >= 15 and all(abs(px[i * 3 + k] - c[k]) < 45 for i, c in enumerate(SQUARES) for k in range(3))


def _jpg(data: bytes, out: Path, extra_vf=''):
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / 'in.bin'; src.write_bytes(data)
        try:
            run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', f'{extra_vf}scale=1600:1920:force_original_aspect_ratio=decrease', '-frames:v', '1', '-q:v', '3', out], timeout=120)
        except Exception:
            return False
    return out.exists() and out.stat().st_size > 5000


STOP = re.compile(r'\b(photo(graph)?|painting|engraving|historical|illustration|image|picture|close up|portrait|\d{3,4}s?)\b', re.I)


def candidates(query, workdir: Path, limit=6):
    """pool from several free archives, best sources first; short queries work far better than long ones."""
    core = re.sub(r'\s+', ' ', STOP.sub(' ', query)).strip() or query
    words = core.split()
    queries = list(dict.fromkeys([core] + ([' '.join(words[:3])] if len(words) > 3 else []) + ([' '.join(words[:2])] if len(words) > 2 else [])))
    found = []; seen = set()
    space = re.search(r'\b(nasa|space|planet|moon|mars|rocket|astronaut|galaxy|satellite|apollo)\b', query, re.I)
    sources = ([search_nasa] if space else []) + [search_wikipedia, search_commons, search_openverse]
    for qi, q in enumerate(queries):
        for src in sources:
            if src is search_openverse and qi:
                continue
            try:
                pool = list(src(q))
            except Exception as e:
                log(f'{src.__name__}: {str(e)[:100]}', 'assets', 'warn'); continue
            pool.sort(key=lambda c: c['w'] / c['h'] > 1.5)          # portrait / square first
            for c in pool:
                if c['url'] in seen or len(found) >= limit:
                    continue
                seen.add(c['url'])
                f = workdir / f'cand_{len(found)}.jpg'
                try:
                    if _jpg(_get(c['url']), f) and not painted_by_ai(f):
                        found.append({**c, 'file': f})
                except Exception:
                    pass
            if len(found) >= limit:
                return found
        if len(found) >= 3:
            return found
    return found


def contact_sheet(files, out: Path, labels=True, cell=420):
    """numbered grid via ffmpeg for the vision model."""
    inputs, chains = [], []
    for i, f in enumerate(files):
        inputs += ['-i', str(f)]
        lab = f",drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='{i + 1}':fontsize=54:fontcolor=white:box=1:boxcolor=red@0.9:boxborderw=12:x=14:y=14" if labels and Path('C:/Windows/Fonts/arialbd.ttf').exists() else ''
        chains.append(f'[{i}]scale={cell}:{cell}:force_original_aspect_ratio=decrease,pad={cell}:{cell}:(ow-iw)/2:(oh-ih)/2:color=black{lab}[c{i}]')
    n = len(files); cols = min(3, n)
    if n > 1:
        layout = '|'.join(f'{(i % cols) * cell}_{(i // cols) * cell}' for i in range(n))
        fc = ';'.join(chains) + ';' + ''.join(f'[c{i}]' for i in range(n)) + f'xstack=inputs={n}:layout={layout}:fill=black[o]'
    else:
        fc = chains[0].replace('[c0]', '[o]')
    run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', fc, '-map', '[o]', '-frames:v', '1', '-q:v', '3', out])


def judge(query, line, title, cands, workdir):
    """vision gate: returns (index or None, focus[x,y], reason)."""
    sheet = workdir / 'sheet.jpg'; contact_sheet([c['file'] for c in cands], sheet)
    ask = (f'A documentary titled "{title}" says: "{line}". We searched for: "{query}".\nThe attached sheet shows numbered candidate images (1-{len(cands)}). File titles: '
           + '; '.join(f'{i + 1}={c["title"][:70]}' for i, c in enumerate(cands))
           + '\nPick the image that best and truthfully shows the subject of this line: the right person, place, object or event. A period painting, engraving, map or historical photo of that subject is good; it does not have to be one specific famous picture. '
           'A modern photo of a place that still exists is fine when the line is about that place. Reject posters, album covers, book pages, logos, statues or reenactments standing in for a person, and anything showing a different subject or era. '
           'If several fit, prefer the clearest and most striking one. '
           'Reply JSON {"pick": number_or_0, "focus": [x, y], "reason": "..."} where focus is the main subject position inside the chosen image as fractions 0..1.')
    r = llm.complete_json(ask, images=[sheet], fast=True, stage='assets')
    p = int(r.get('pick') or 0)
    f = r.get('focus') or [.5, .45]
    return (p - 1 if 1 <= p <= len(cands) else None), [min(1, max(0, float(f[0]))), min(1, max(0, float(f[1])))], str(r.get('reason', ''))[:160]


def ai_image(prompt, out: Path):
    cfg = config.load()
    u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(prompt[:350]) + '?width=1024&height=1536&nologo=true' + (f'&key={cfg["POLLINATIONS_KEY"]}' if cfg['POLLINATIONS_KEY'] else '')
    data = backoff(lambda: _get(u, 120), tries=3, base=20, on_retry=lambda e, s: log(f'AI image busy, retry in {s:.0f}s', 'assets', 'warn'))
    return _jpg(data, out, 'crop=iw:ih*0.925:0:0,')


def fetch(project: Path, sb: dict, vision=True):
    """media for every shot with a media_query. returns {shot_id: {file, focus, credit, source}}."""
    mdir = project / 'media'; mdir.mkdir(exist_ok=True)
    manifest = read_json(mdir / 'manifest.json', {})
    store = paths.CACHE / 'media'; store.mkdir(parents=True, exist_ok=True)
    used = {m.get('url') for m in manifest.values()}
    ai_count = 0; ai_on = str(config.load().get('AI_IMAGES', 'off')).lower() in ('on', '1', 'true', 'yes')
    if not ai_on:
        for k in [k for k, m in manifest.items() if m.get('source') == 'ai']:
            manifest.pop(k); (mdir / f'{k}.jpg').unlink(missing_ok=True)
    lock = threading.Lock(); state = {'ai': 0}

    def one(s):
        q = s.get('media_query')
        out = mdir / f'{s["id"]}.jpg'; entry = None
        key = sha(q, s['line'], vision)[:24]
        hit = read_json(store / f'{key}.json')
        if hit and hit.get('source') == 'ai' and not ai_on:
            hit = None
        if hit and (store / f'{key}.jpg').exists() and hit.get('url') not in used:
            shutil.copy(store / f'{key}.jpg', out); entry = hit
        else:
            with tempfile.TemporaryDirectory(prefix='vs_media_') as d:
                cands = [c for c in candidates(q, Path(d)) if c['url'] not in used]
                if cands:
                    pick, focus, why = None, [.5, .45], 'vision gate unavailable'
                    if vision and llm.provider_name() != 'offline':
                        try:
                            pick, focus, why = judge(q, s['line'], sb['title'], cands, Path(d))
                        except Exception as e:
                            log(f'{s["id"]}: relevance gate failed ({str(e)[:100]}); not using unverified images', 'assets', 'warn')
                    if pick is not None:
                        c = cands[pick]; shutil.copy(c['file'], out)
                        entry = {'url': c['url'], 'focus': focus, 'credit': c['credit'], 'source': 'archive', 'why': why}
                    else:
                        log(f'{s["id"]}: rejected {len(cands)} candidates for "{q}" ({why})', 'assets')
            # AI pictures (pollinations) looked fake (modern faces in costume, warped hands): off unless AI_IMAGES=on in Settings
            with lock:
                try_ai = entry is None and ai_on and state['ai'] < 4 and llm.provider_name() != 'offline'
                state['ai'] += try_ai
            if try_ai:
                try:
                    if ai_image(f'historically accurate cinematic painting, {q}, {s["visual"]}, no text, no watermark', out):
                        entry = {'url': 'ai:' + key, 'focus': [.5, .4], 'credit': f'AI-generated illustration for "{q}" (pollinations.ai)', 'source': 'ai'}
                except Exception as e:
                    log(f'{s["id"]}: AI image unavailable ({str(e)[:80]})', 'assets', 'warn')
            if entry:
                shutil.copy(out, store / f'{key}.jpg'); write_json(store / f'{key}.json', entry)
        with lock:
            if entry and entry['url'] in used:            # another shot picked the same picture at the same time
                entry = None
            if entry:
                manifest[s['id']] = {**entry, 'query': q, 'file': f'media/{s["id"]}.jpg'}; used.add(entry['url'])
                log(f'{s["id"]}: image verified ({entry["source"]}) - {entry["credit"][:80]}', 'assets')
            else:
                out.unlink(missing_ok=True); manifest.pop(s['id'], None)
                log(f'{s["id"]}: no accurate image found; drawn illustration/map used instead', 'assets', 'warn')
            write_json(mdir / 'manifest.json', manifest)

    todo = [s for s in sb['shots'] if s.get('media_query') and not (s['id'] in manifest and manifest[s['id']].get('query') == s['media_query'])]
    with ThreadPoolExecutor(max_workers=4) as pool:      # searches + vision checks run 4 at a time (was one by one: ~10 min)
        list(pool.map(one, todo))
    return manifest


JUNK = re.compile(r'\.(svg|gif|webm|ogv|ogg|pdf|djvu|tiff?)$|\b(flag|logo|icon|coat of arms|emblem|signature|seal of|locator|location map|commons-|wikisource|question book|edit-|ambox|portal|symbol|crystal|padlock|text document|nuvola|graph\b|scorecard)', re.I)


def _wiki(host, **q):
    return _calm(f'https://{host}/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', **q}), 15).get('query', {})


def article_files(subjects, shots):
    """({subject: [file names]}, {subject: lead picture of its own article}): the lead picture and the other pictures of each subject's Wikipedia article, all subjects in ONE request.
    Subjects that are not an exact article title are searched (one request each, at most three)."""
    def names(page):
        files = [f['title'].split(':', 1)[1] for f in page.get('images', []) if not JUNK.search(f['title'])]; lead = page.get('pageimage', '').replace('_', ' ')
        return ([lead] if lead and not JUNK.search(lead) else []) + [f for f in files if f != lead]
    out, leads = {}, {}
    for k in range(0, len(subjects), 20):
        part = subjects[k:k + 20]; q = _wiki('en.wikipedia.org', titles='|'.join(part), redirects=1, prop='pageimages|images', piprop='name', pilimit='max', imlimit='max'); to = {}
        for m in q.get('normalized', []) + q.get('redirects', []):
            to[m['from']] = m['to']
        pages = {p.get('title'): p for p in (q.get('pages') or {}).values() if 'missing' not in p}
        for x in part:
            t = to.get(x, x); t = to.get(t, t)
            out[x] = names(pages[t]) if t in pages else []
            if t in pages and pages[t].get('pageimage'):
                leads[x] = pages[t]['pageimage'].replace('_', ' ')
    for x in [x for x in subjects if not out.get(x)][:3]:
        pages = sorted((_wiki('en.wikipedia.org', generator='search', gsrsearch=x, gsrlimit=2, prop='pageimages|images', piprop='name', imlimit='max').get('pages') or {}).values(), key=lambda p: p.get('index', 9))
        out[x] = [f for p in pages for f in names(p)]
    return out, leads


_HONORIFIC = {'king', 'queen', 'captain', 'sir', 'lady', 'lord', 'saint', 'emperor', 'president', 'general', 'the', 'and', 'von', 'van', 'mariner'}


def names_person(c, subject, lead=False):
    """may this file stand for this person? Its title or description must carry the surname or two parts of the name, or it is the lead picture of
    the person's own article. Articles also show other people (the captain in the article about his officer)."""
    parts = [w for w in re.findall(r'\w{3,}', re.sub(r'\(.*?\)', '', subject).lower()) if w not in _HONORIFIC]; text = f'{c["title"]} {c.get("about", "")}'.lower()
    return lead or bool(parts) and (parts[-1] in text or sum(w in text for w in parts) >= 2)


def _usable(pages):
    """{file name: {url, w, h, credit, about}} for the freely licensed pictures among these Commons pages, best match first."""
    out = {}
    for p in sorted(pages, key=lambda p: p.get('index', 0)):
        if not p.get('imageinfo'):
            continue
        ii = p['imageinfo'][0]; md = ii.get('extmetadata', {}); txt = lambda key, n: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', str(md.get(key, {}).get('value', '')))).strip()[:n]; lic = txt('LicenseShortName', 40)
        if OK_LIC.search(lic) and ii.get('width', 0) >= 400 and ii.get('height', 0) >= 300:
            name = p['title'].split(':', 1)[1]; india = lic.upper().startswith('GODL')
            out[name] = {'url': ii.get('thumburl') or ii['url'], 'w': ii['width'], 'h': ii['height'], 'title': name, 'about': txt('ImageDescription', 130), 'credit': f'{name} - {"Government of India" if india else txt("Artist", 60) or "unknown"}, {lic}, {india and ii.get("descriptionshorturl") or ii.get("descriptionurl", "")}'}
    return out


def file_info(files):
    """the same for file names, 50 per request."""
    out = {}
    for k in range(0, len(files), 50):
        out.update(_usable((_wiki('commons.wikimedia.org', titles='|'.join('File:' + f for f in files[k:k + 50]), prop='imageinfo', iiprop='url|extmetadata|size', iiurlwidth=1280).get('pages') or {}).values()))
    return out


def named_files(subject, n=16):
    """pictures on Commons that carry this exact name; the article itself often has only two or three."""
    q = _wiki('commons.wikimedia.org', generator='search', gsrsearch=f'"{subject}" filetype:bitmap', gsrnamespace=6, gsrlimit=n, prop='imageinfo', iiprop='url|extmetadata|size', iiurlwidth=1280)
    return [c for f, c in _usable((q.get('pages') or {}).values()).items() if not JUNK.search(f)]


def in_category(subject, n=60):
    """pictures in the Commons category with this very name (Category:Lake Nyos). No search, so it also works while the search is too busy."""
    q = _wiki('commons.wikimedia.org', generator='categorymembers', gcmtitle='Category:' + subject, gcmtype='file', gcmlimit=n, prop='imageinfo', iiprop='url|extmetadata|size', iiurlwidth=1280)
    return [c for f, c in _usable((q.get('pages') or {}).values()).items() if not JUNK.search(f)]


def choices(j, ids, number):
    """{id: [numbers]} from the model's answer, whatever its shape; too few shots answered = ask again."""
    j = j.get('picks', j) if isinstance(j, dict) else j
    if isinstance(j, list):
        j = {str(r.get('id') or r.get('shot')): next((v for k, v in r.items() if k not in ('id', 'shot')), []) for r in j if isinstance(r, dict)}
    def flat(v):                                                                # [3], "3", "#3", {"choices": [3]}, [{"file": 3}]
        if isinstance(v, dict):
            v = next((x for x in v.values() if isinstance(x, (list, int))), list(v.values()))
        return [n for x in v for n in flat(x)] if isinstance(v, (list, tuple)) else [n] if (n := number(v) or number(re.sub(r'^\D{0,6}(\d+)\D{0,2}$', r'\1', str(v)))) else []
    out = {str(k): flat(v) for k, v in j.items() if str(k) in ids}
    if len(out) < len(ids) * .7 or len(ids) > 4 and not any(out.values()):
        raise ValueError(f'answer every shot id, [] if nothing fits: {", ".join(i for i in ids if i not in out)}')
    return out


def verdicts(j, ids):
    """{id: {ok, focus, kind, text}} from the model's answer. An answer in another shape or with ids missing is asked again: silence is not a 'no'."""
    if isinstance(j, dict) and len(ids) == 1 and isinstance(j.get('ok'), bool):      # one picture: some models leave the id out
        j = {ids[0]: j}
    elif isinstance(j, dict) and len(ids) == 1 and len(j) == 1 and ids[0] not in j and isinstance(next(iter(j.values())), dict) and 'ok' in next(iter(j.values())):
        j = {ids[0]: next(iter(j.values()))}
    if isinstance(j, dict) and not any(k in j for k in ids):
        j = next((v for v in j.values() if isinstance(v, (dict, list))), j)
    if isinstance(j, list):
        j = {str(v.get('id')): v for v in j if isinstance(v, dict)}
    out = {k: v if isinstance(v, dict) else {'ok': v} for k, v in j.items() if k in ids and isinstance(v if not isinstance(v, dict) else v.get('ok'), bool)}
    if len(out) < len(ids) * .8:
        raise ValueError(f'answer every id with ok true or false: {", ".join(i for i in ids if i not in out)}')
    return out


def focus_point(v, file, k, n, cell):
    """where the face or the subject is, as fractions of the picture. The model marks a box on the whole contact sheet, which it does far more exactly than
    guessing a point inside one small picture (a guess once put a face outside the frame); k = place on the sheet, n = pictures on it. Without a usable box its guess is taken."""
    try:
        t, l, b, r = (float(x) / 1000 for x in v.get('head') or v['box']); cols = min(3, n); rows = -(-n // cols); w, h = image_size(file); z = cell / max(w, h)
        x = ((l + r) / 2 * cols * cell - k % cols * cell - (cell - w * z) / 2) / (w * z); y = ((t + b) / 2 * rows * cell - k // cols * cell - (cell - h * z) / 2) / (h * z)
        if t < b and l < r and 0 <= x <= 1 and 0 <= y <= 1:
            return [round(x, 3), round(y, 3)]
    except (KeyError, TypeError, ValueError):
        pass
    try:
        f = [float(x) for x in (v.get('focus') or [.5, .4])[:2]]; return f if len(f) == 2 and all(0 <= x <= 1 for x in f) else [.5, .4]
    except (TypeError, ValueError):
        return [.5, .4]


def image_size(f):
    return [int(x) for x in run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f]).strip().split(',')[:2]]


def objection(v, shot, told):
    """why a picture may not be used, or ''. The model says what it sees; these rules decide. told: every word of the story and its subjects."""
    kind, line = str(v.get('kind', '')).lower(), f'{shot["line"]} {shot.get("media_query", "")}'.lower(); face = (shot.get('scene') or {}).get('type') == 'portrait'
    if not v.get('ok'):
        return 'shows something else'
    if v.get('ai') is True:
        return 'made by an AI'
    if v.get('elsewhere') is True:
        return f'another place or event ({str(v.get("shows", ""))[:50]})'
    if isinstance(v.get('fit'), (int, float)) and v['fit'] < 6:
        return f'does not fit the sentence ({str(v.get("shows", ""))[:50]})'
    said = re.findall(r'[^\W\d_]{4,}', str(shot.get('media_query') or '').lower())                # a view of the region under a sentence about something else is only decoration
    if re.search('scene|building|landscape|place', kind) and said and not any(w in f'{shot["line"]} {shot.get("visual") or ""}'.lower() for w in said) and isinstance(v.get('fit'), (int, float)) and v['fit'] < 8:
        return f'only a view of the area ({str(v.get("shows", ""))[:50]})'
    if face and kind and not re.search('person|portrait|face', kind):
        return f'not a portrait ({kind})'
    if re.search('map|diagram|chart|graph', kind) and not re.search(r'\b(map|chart|graph|diagram|naksh)', line) or re.search('document|logo', kind) and not re.search('letter|paper|document|book|newspaper|note|log|diary|treaty|patent|khat|akhbar', line):
        return kind
    if re.search('grave|monument', kind) and not str(shot.get('id')).startswith('front') and not re.search('grave|tomb|buried|bur(y|ial)|memorial|monument|statue|temple|kabr|samadhi', line):
        return kind
    seen = [w for w in re.findall(r'[^\W\d_]{4,}', str(v.get('text', '')).lower()) if not re.fullmatch('usgs|nasa|noaa|esa|photos?|courtesy|copyright|library|congress|archives?|national|wikimedia|commons', w) and (w.isascii() or any(not t.isascii() for t in told))]      # a Hindi sign cannot be compared with a story in English letters
    if seen and 'painting' not in kind and not any(w in told for w in seen):                              # the bell of another ship, the sign of another town
        return f'it says "{str(v["text"])[:40]}"'
    return ''


def fetch_batch(project: Path, sb: dict):
    """pro mode, made for a small request allowance: 2 requests list every picture of every subject, the AI picks by title and
    description, only the picked pictures are downloaded, and one look at a contact sheet confirms them and finds the focus point."""
    mdir = project / 'media'; mdir.mkdir(exist_ok=True); manifest = read_json(mdir / 'manifest.json', {}); store = paths.CACHE / 'media'; store.mkdir(parents=True, exist_ok=True)
    todo = [s for s in sb['shots'] if s.get('media_query') and manifest.get(s['id'], {}).get('query') != s['media_query']]
    if not todo:
        return manifest
    subjects = list(dict.fromkeys(s['media_query'] for s in todo)); pool, names, leads = {}, {}, {}
    try:
        names, leads = article_files(subjects, todo); per = max(6, 50 // max(1, len(subjects))); info = file_info(list(dict.fromkeys(names[x][i] for i in range(per) for x in subjects if i < len(names.get(x, []))))[:160 if len(subjects) > 24 else 100])      # best files of every subject first
        pool = {x: [info[f] for f in names.get(x, [])[:per] if f in info] for x in subjects}
    except Exception as e:
        log(f'Wikipedia is unavailable ({str(e)[:90]})', 'assets', 'warn')
    poor = sorted((x for x in subjects if len(pool.get(x) or []) < 3), key=lambda x: (len(pool.get(x) or []), subjects.index(x)))[:3]
    def more(x):
        have = {c['title'] for c in pool.get(x) or []}; new = []
        for ask_ in (in_category, named_files):                                  # the category first: it answers even while the search is too busy
            try:
                new += [c for c in ask_(x) if c['title'] not in have]; have |= {c['title'] for c in new}
            except Exception as e:
                log(f'Commons: {str(e)[:80]}', 'assets', 'warn')
            if len(new) > 2:
                break
        return new[:16]
    with ThreadPoolExecutor(3) as ex:
        for x, found in zip(poor, ex.map(more, poor)):
            pool[x] = (pool.get(x) or []) + found
    top = str(sb.get('subject') or Counter(s['media_query'] for s in todo).most_common(1)[0][0])           # what the film is about: every free picture with that name, not only those in the article
    if len(todo) > 5 and top not in poor:
        have = {c['title'] for L in pool.values() for c in L}; pool.setdefault(top, []).extend(c for c in more(top) if c['title'] not in have); subjects += [] if top in subjects else [top]
    for x in [x for x in subjects if not pool.get(x)][:4]:                       # another free library for what Wikipedia does not have
        try:
            pool[x] = [{**c, 'about': ''} for c in search_openverse(x, 6)]
        except Exception as e:
            log(f'openverse: {str(e)[:80]}', 'assets', 'warn')
    cands = []                                                                  # one numbered list for the whole film: a picture can serve any shot
    for x in subjects:
        for c in pool.get(x, []):
            if c['url'] not in {k['url'] for k in cands}:
                cands.append({**c, 'subject': x})
    if not cands:
        log('no photos found; drawn scenes are used instead', 'assets', 'warn'); return manifest
    ask = (f'Documentary "{sb["title"]}". Choose a real picture for each shot from this numbered list of archive files.\nFILES\n' + '\n'.join(f'{i + 1}. {c["title"][:80]} | {c["about"]} | {c["w"]}x{c["h"]}' for i, c in enumerate(cands)) + '\nSHOTS\n'
           + '\n'.join(f'{s["id"]}: "{s["line"]}" wanted: {s["media_query"]} ({s["scene"]["type"] if s.get("scene") else "photo"}).{(" Picture in mind: " + s["visual"][:120]) if s.get("visual") not in (None, "", s["line"]) else ""}' for s in todo)
           + '\nRules: the picture must truthfully show the "wanted" subject; for an everyday thing (a bank vault, a piggy bank, a ship) any clear real example is right, even if the sentence is negative; a portrait shot needs a picture of that very person; no recognisable stranger where viewers would take them for a victim, a culprit or a person of the story: show the place or the thing instead. A place must be in the same part of the world as the story: no European church or street for a village in Africa. Paintings, engravings and period photos are best. No maps, diagrams, charts, documents, coins, graves or modern statues unless the sentence is about them. Never a different ship, person, building or event than the one in the story. When the sentence is about an earlier time, nothing later may be in the picture: no modern cars, phones, banknotes, shops, signs or rooms (a year such as 2019 in the file name is a warning); a building or landscape that still looks as it did then is right. '
           'Never use one file twice as first choice (the shots "front" may repeat one of another shot, not of each other: they are the thumbnails and need the clearest, most striking picture of all, with one big subject). Give 2 choices per shot when two fit, best first; [] if nothing fits.\nReply JSON only, with these ids: {"picks": {"' + todo[0]['id'] + '": [3, 8]}}')
    byname = {c['title'].lower(): i + 1 for i, c in enumerate(cands)}; number = lambda n: int(n) if str(n).strip().isdigit() else byname.get(str(n).strip().lower(), 0)      # some models answer with the file name
    try:
        picks = llm.complete_json(ask, lambda j: choices(j, [s['id'] for s in todo], number), fast=True, stage='assets', prefer='gemini', repairs=1)
    except Exception as e:
        log(f'photo choice failed ({str(e)[:90]})', 'assets', 'warn'); picks = {}
    used = {m.get('url') for m in manifest.values()}; got, ok = {}, {}; face = lambda s: (s.get('scene') or {}).get('type') == 'portrait'
    wish = lambda s: f' The creator wants to see: {s["visual"][:160]}.' if s.get('visual') not in (None, '', s['line']) else ''
    told = set(re.findall(r'[^\W\d_]{4,}', ' '.join([str(sb.get('title')), str(sb.get('subject') or '')] + [f'{s["line"]} {s.get("media_query") or ""}' for s in sb['shots']]).lower()))
    with tempfile.TemporaryDirectory(prefix='vs_media_') as d:
        def grab(s):
            mine = [n for n in picks.get(s['id'], []) if 1 <= n <= len(cands)]; x = s['media_query']
            if face(s):                                                              # a face is only used under its own name
                mine = [n for n in mine if names_person(cands[n - 1], x, lead=cands[n - 1]['title'] == leads.get(x))] + [i + 1 for i, c in enumerate(cands) if c['subject'] == x and names_person(c, x)][:2]
            elif not mine:                                                           # the AI chose nothing: the main picture of the article and files that carry the name; they are looked at below like all others
                key = [w for w in re.findall(r'[^\W\d_]{4,}', x.lower())]; own = [i + 1 for i, c in enumerate(cands) if c['subject'] == x]
                mine = sorted((n for n in own if cands[n - 1]['title'] == leads.get(x) or any(w in cands[n - 1]['title'].lower() for w in key)), key=lambda n: cands[n - 1]['title'] != leads.get(x))[:3]
            if not face(s) and mine and not s['id'].startswith('front'):               # the chosen ones may be refused or taken: the other pictures of the same subject come next, looked at like all
                key = [w for w in re.findall(r'[^\W\d_]{4,}', x.lower())]; mine = mine + [i + 1 for i, c in enumerate(cands) if c['subject'] == x and i + 1 not in mine and any(w in c['title'].lower() for w in key)][:4]
            for n in mine:
                with _HLOCK:
                    front = s['id'].startswith('front'); mark = ('front', cands[n - 1]['url']) if front else cands[n - 1]['url']      # a thumbnail may show the best picture of the film
                    if mark in used:
                        continue
                    c = cands[n - 1]
                    used.add(mark)
                keep = store / f'f{sha(c["url"])[:22]}.jpg'; f = Path(d) / f'{s["id"]}.jpg'
                try:
                    if keep.exists() or _jpg(_get(c['url'], 30, tries=2), keep):
                        if painted_by_ai(keep):
                            log(f'{s["id"]}: "{c["title"][:50]}" refused: made by an AI', 'assets'); continue
                        shutil.copy(keep, f); got[s['id']] = {**c, 'file': f}; return
                except Exception as e:
                    log(f'{s["id"]}: download failed ({str(e)[:70]})', 'assets', 'warn')

        def check(have, turn):
            sheets = []
            for k in range(0, len(have), 6):
                f = Path(d) / f'sheet{turn}_{k}.jpg'; contact_sheet([got[s['id']]['file'] for s in have[k:k + 6]], f, cell=560); sheets.append(f)
            q = (f'Fact check for the documentary "{sb["title"]}". The {len(sheets)} contact sheet(s) show numbered pictures (each sheet restarts at 1, 6 per sheet):\n'
                 + '\n'.join(f'sheet {k // 6 + 1} picture {k % 6 + 1} = {s["id"]}: must show {s["media_query"]}{" (the person)" if face(s) else ""}. Sentence: "{s["line"]}".{wish(s)} File: "{got[s["id"]]["title"][:70]}" ({got[s["id"]].get("about", "")[:90]})' for k, s in enumerate(have))
                 + '\nLook at each picture and answer for every id:\n- shows: what is really in the picture, 3 to 8 words, from looking at it and not from the file name\n- text: every word readable inside the picture (on a ship, bell, sign, uniform, caption), "" if none\n- kind: portrait (one person) | group | scene | object | building | ship | painting | map | diagram | document | grave | monument | logo'
                 '\n- ok: false if it shows a different subject than it must show, belongs to another event or time than the sentence, shows something modern (a car, phone, banknote, sign, room) under a sentence about an earlier time, looks out of place under it, is recognisably in another part of the world or climate than the story, is unreadable, or shows a recognisable private person who has nothing to do with the story and would be taken for a victim, a culprit or somebody in it'
                 '\n- ai: true if it looks painted by an AI image generator (melted details, letters that are no letters, impossible structure, waxy faces) or is a computer picture passed off as a photo'
                 '\n- elsewhere: true if the picture or its file name belongs to another particular place, country, climate or event than the story and the thing it must show (an American lake or snow for a lake in Africa, the rescue after another disaster), false if it is the very thing or could be anywhere\n- fit: 0 to 10, would a viewer who hears the sentence find this picture right? 9 = the very thing, 6 = a fair example of it, 3 = only the same word or topic (stars for a chemical, a market for a factory)\n- cover: 0 to 10, how well would this picture alone, without a word, tell a stranger that the video is about "' + str(sb.get('yt_title') or sb['title']).replace('"', '') + '"\n- head: only when a person is the subject: a tight box around the head, from the top of the hair to the chin, never the body or the whole picture; null without a person\n- box: a tight box around the main subject, not the whole picture. Both boxes are [top, left, bottom, right], each from 0 to 1000 of the WHOLE contact sheet\nReply JSON only, with the ids given above: {"' + have[0]['id'] + '": {"shows": "", "text": "", "kind": "ship", "ok": true, "ai": false, "fit": 9, "cover": 7, "head": [120, 80, 260, 170], "box": [120, 60, 420, 210]}}')
            try:
                ans = llm.complete_json(q, lambda j: verdicts(j, [s['id'] for s in have]), images=sheets, fast=True, stage='assets', prefer='gemini', repairs=1)
            except Exception as e:
                log(f'photo check failed ({str(e)[:90]}); unverified photos are not used', 'assets', 'warn'); ans = {}
            for k, s in enumerate(have):
                v = ans.get(s['id']) or {}; no = objection(v, s, told)
                if not no:
                    v['focus'] = focus_point(v, got[s['id']]['file'], k % 6, min(6, len(have) - k // 6 * 6), 560)
                if no:
                    log(f'{s["id"]}: "{got.pop(s["id"])["title"][:50]}" refused: {no}', 'assets')
                else:
                    ok[s['id']] = v
        for turn in (0, 1):                                                          # a refused picture gets one replacement
            with ThreadPoolExecutor(3) as ex:
                list(ex.map(grab, [s for s in todo if s['id'] not in ok]))
            new = [s for s in todo if s['id'] in got and s['id'] not in ok]
            if not new:
                break
            check(new, turn)
        for s in todo:
            c, v = got.get(s['id']), ok.get(s['id'])
            if c and v:
                shutil.copy(c['file'], mdir / f'{s["id"]}.jpg')
                manifest[s['id']] = {'url': c['url'], 'focus': v['focus'], 'credit': c['credit'], 'source': 'archive', 'query': s['media_query'], 'file': f'media/{s["id"]}.jpg', **({'cover': v['cover']} if isinstance(v.get('cover'), (int, float)) else {}), **({'people': True} if re.search('portrait|group|person', str(v.get('kind', '')).lower()) else {})}; log(f'{s["id"]}: photo verified - {c["credit"][:80]}', 'assets')
            else:
                manifest.pop(s['id'], None); (mdir / f'{s["id"]}.jpg').unlink(missing_ok=True); log(f'{s["id"]}: no accurate photo of "{s["media_query"]}"', 'assets', 'warn')
    write_json(mdir / 'manifest.json', manifest)
    return manifest


# ---------------------------------------------------------------- world map for geo styles (public domain)
GEO_URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries_ind.geojson'
WORLD_URL = 'https://commons.wikimedia.org/wiki/Special:FilePath/Land_ocean_ice_2048.jpg'


def _simplify(ring, step=0.06):
    out = []
    for x, y in ring:
        p = [round(x, 2), round(y, 2)]
        if not out or abs(out[-1][0] - p[0]) + abs(out[-1][1] - p[1]) >= step:
            out.append(p)
    return out


def geo_assets():
    """downloads once (~2 MB kept): Natural Earth borders (India point-of-view edition) + NASA Blue Marble."""
    d = paths.ASSETS / 'geo'; d.mkdir(parents=True, exist_ok=True)
    cj, wj = d / 'countries.json', d / 'world.jpg'
    if not cj.exists():
        log('downloading Natural Earth borders (one time)', 'assets')
        raw = json.loads(backoff(lambda: _get(GEO_URL, 300), tries=3))
        feats = []
        for f in raw['features']:
            p = f['properties']; g = f['geometry']
            polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
            out = []
            for poly in polys:
                rings = [r for r in (_simplify(r) for r in poly) if len(r) >= 4]
                if rings:
                    out.append(rings)
            feats.append({'name': p.get('NAME') or p.get('ADMIN'), 'label': [p.get('LABEL_X', 0), p.get('LABEL_Y', 0)], 'polys': out})
        cj.write_text(json.dumps(feats, separators=(',', ':')), encoding='utf-8')
    if not wj.exists():
        log('downloading NASA Blue Marble (one time)', 'assets')
        if not _jpg(backoff(lambda: _get(WORLD_URL, 300), tries=3), wj):
            raise RuntimeError('world texture download failed')
        run(['ffmpeg', '-v', 'error', '-y', '-i', wj, '-vf', 'scale=1600:800', '-q:v', '3', str(wj) + '.tmp.jpg'])
        Path(str(wj) + '.tmp.jpg').replace(wj)
    return cj, wj


def geo_data(sb, project: Path):
    cj, wj = geo_assets()
    shutil.copy(wj, project / 'world.jpg')
    g = sb.get('geo') or {'highlight': [], 'focus': {'lat': 22, 'lon': 79, 'span': 40}}
    f = g['focus']; half = f['span'] * 1.6
    feats = [x for x in read_json(cj, []) if any(abs(lon - f['lon']) < half + 20 and abs(lat - f['lat']) < half + 20 for poly in x['polys'] for lon, lat in poly[0][::12])]
    return {**g, 'features': feats}
