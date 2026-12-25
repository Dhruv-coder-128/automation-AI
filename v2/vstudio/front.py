"""The front of the YouTube channel: a real banner, the shelves of the Home tab, the trailer, the text and the search words. Nothing is changed on YouTube until the user
presses the button; what was there before is kept in data/channel/before.json and can be put back."""
import base64, json, re, subprocess, tempfile, time, urllib.request
from pathlib import Path
from . import brand, llm, paths, publish, schema, vault
from .health import chrome_path
from .util import log, read_json, write_json

BEFORE, SAVED = brand.DIR / 'before.json', brand.DIR / 'front.json'
ART, BANNER, OLD = brand.DIR / 'art.jpg', brand.DIR / 'banner2.jpg', brand.DIR / 'before_banner.jpg'
SHELVES = {'popularUploads': 'Popular videos', 'recentUploads': 'New videos', 'allPlaylists': 'All series'}
PARTS = {'banner': 'Banner', 'text': 'Description and search words', 'home': 'Home page', 'trailer': 'Trailer for new viewers'}
SCENES = ('A sweeping panoramic key visual of an Indian storytelling world at golden dusk: on the far left an old fort with torches and a king on a horse, then a steam train on a bridge, on the far right a rocket rising beside a stormy sea with an old sailing ship and a great whale under the water. The centre is calm empty evening sky with a few stars.',
          'A sweeping panoramic key visual: on the far left a mysterious haveli in moonlight with one lit window and a boy with a lantern, on the far right a mountain cut open like a doll house showing gears, a glowing heart and tiny people working inside. The centre is calm dark teal night sky with soft clouds.',
          'A sweeping panoramic key visual: on the far left a giant open book from which an Indian village, a banyan tree and an elephant grow, on the far right the same book pages turn into a city, a satellite and planets. The centre is a calm warm glowing sky with floating paper sheets.')


def _h():
    return {'Authorization': 'Bearer ' + publish.token('youtube'), 'Content-Type': 'application/json; charset=UTF-8'}


def _yt(path, data=None, method=None):
    return publish.call(publish.NET['yt'] + path, json.dumps(data, ensure_ascii=False).encode() if data is not None else None, _h(), method)


def allowed():
    return 'comments' in ((vault.info('youtube') or {}).get('rights') or [])


def card():
    d = read_json(SAVED, {}); return {'ok': bool(vault.info('youtube')), 'allowed': allowed(), 'parts': PARTS, 'text': d.get('text', ''), 'words': d.get('words', []), 'line': d.get('line', ''), 'banner': int(BANNER.stat().st_mtime) if BANNER.exists() else 0, 'done': d.get('done', {}), 'undo': BEFORE.exists()}


# ---------------------------------------------------------------- the banner
def _pictures(n=6):
    """pictures of the channel's own films, the most seen first."""
    out = []
    for e in sorted(publish.history(), key=lambda e: -(e.get('views') or 0)):
        p = paths.OUTPUT / str(e.get('project') or '-')
        for f in sorted((p / 'media').glob('*.jpg'))[:40]:
            if min(brand_size(f)) >= 600:
                out.append(f); break
        if len(out) == n:
            break
    return out


def brand_size(f):
    from . import thumbs
    return thumbs._size(f)


def _url(f):
    return 'data:image/jpeg;base64,' + base64.b64encode(Path(f).read_bytes()).decode()


def _page(name, line, topics, art, pics):
    """2560 x 1440. A television shows all of it, a computer the middle strip of 423 lines, a phone only 1546 x 423 in the middle: name and line stand in there, the art fills the strip."""
    esc = lambda t: str(t).replace('&', '&amp;').replace('<', '&lt;'); size = min(168, int(1180 / max(6, len(name)) * 1.75))
    back = f'<div class="a" style="background-image:url({_url(art)})"></div>' if art else ''.join(f'<div class="s" style="left:{x}px;background-image:url({_url(f)})"></div>' for f, x in zip(pics, (-60, 330, 1830, 2220, 0, 0)))
    return f'''<style>@font-face{{font-family:M;src:url(/fonts/montserrat-latin-800-normal.woff2)}}@font-face{{font-family:I;src:url(/fonts/inter-600-normal.woff2)}}*{{margin:0;box-sizing:border-box}}body{{width:2560px;height:1440px;background:#0d1420;position:relative;overflow:hidden}}
.a{{position:absolute;left:0;top:293px;width:2560px;height:854px;background-size:cover;background-position:50% 50%}}.s{{position:absolute;top:360px;width:470px;height:720px;background-size:cover;background-position:50% 30%;transform:skewX(-7deg);box-shadow:0 0 0 10px #0d1420}}
.f{{position:absolute;left:0;width:2560px;height:330px}}.m{{position:absolute;inset:0;background:radial-gradient(ellipse 900px 330px at 50% 50%,rgba(9,14,24,.8),rgba(9,14,24,.5) 55%,rgba(9,14,24,0) 100%)}}
.c{{position:absolute;left:507px;top:508px;width:1546px;height:424px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}h1{{font:800 {size}px/1 M;color:#fff;letter-spacing:-.035em;white-space:nowrap;text-shadow:0 6px 34px rgba(0,0,0,.6)}}h1 b{{color:#ffc23d;font-weight:800}}
p{{font:600 47px/1.25 I;color:#fff;margin-top:22px;text-shadow:0 3px 16px rgba(0,0,0,.8)}}.t{{display:flex;gap:16px;margin-top:28px}}.t span{{font:600 32px/1 I;color:#10151f;background:#ffc23d;border-radius:10px;padding:13px 22px}}</style>
{back}<div class="f" style="top:290px;background:linear-gradient(#0d1420,rgba(13,20,32,0) 65%)"></div><div class="f" style="top:820px;background:linear-gradient(rgba(13,20,32,0) 35%,#0d1420)"></div><div class="m"></div>
<div class="c"><h1>{' '.join(f'<b>{esc(w)}</b>' if i and i == len(name.split()) - 1 else esc(w) for i, w in enumerate(name.split()))}</h1><p>{esc(line)}</p><div class="t">{''.join(f'<span>{esc(t)}</span>' for t in topics)}</div></div>'''


def draw(fresh=False):
    from . import paint
    d = read_json(SAVED, {}); k = read_json(brand.KIT, {}); name = (vault.info('youtube') or {}).get('name') or k.get('name') or ''; brand.DIR.mkdir(parents=True, exist_ok=True)
    if not name:
        raise ValueError('connect YouTube first, or draw a logo with a name')
    if paint.ready() and (fresh or not ART.exists()):
        n = int(d.get('scene', -1)) + 1; a, z = paint.LOOKS[('movie', 'painted')[(n // len(SCENES)) % 2]]
        try:
            paint.picture(f'{a}. {SCENES[n % len(SCENES)]} {z} Very wide composition. Trains, ships and rockets look real and have no faces. No text, no letters, no watermark.', ART, (1536, 512), seed=int(time.time()) % 10 ** 6)
        finally:
            paint.stop()
        d['scene'] = n
    line = d.get('line') or 'Sachchi kahaniyan. Bade raaz. Roz naya video.'; topics = d.get('topics') or ['History', 'Mystery', 'Science', 'Cartoon kahani']; tmp = BANNER.with_name('banner2.new.jpg')
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / 'job.json'; f.write_text(json.dumps({'kit': str(paths.KIT), 'chrome': chrome_path(), 'pages': [{'html': _page(name, line, topics, ART if ART.exists() else None, _pictures(4)), 'w': 2560, 'h': 1440, 'out': str(tmp)}]}), encoding='utf-8')
        r = subprocess.run(['node', str(paths.ENGINE / 'still.mjs'), str(f)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90)
    if r.returncode or not tmp.exists():
        raise RuntimeError('the banner could not be drawn: ' + (r.stderr or r.stdout)[-200:])
    tmp.replace(BANNER); write_json(SAVED, {**read_json(SAVED, {}), **d}); return card()


# ---------------------------------------------------------------- the words
def write():
    """description and search words, written from what the channel really shows."""
    me = vault.info('youtube') or {}; L = [f'- {e.get("title")} ({e.get("views") or 0} views)' for e in sorted(publish.history(), key=lambda e: -(e.get('views') or 0))[:14]]
    prompt = f'''The YouTube channel "{me.get('name', '')}" shows animated Shorts and films in Hinglish for India. Its videos so far:
{chr(10).join(L)}
Write what makes a stranger subscribe. Reply JSON only: {{"text": "...", "words": ["..."], "line": "...", "topics": ["...", "...", "..."]}}
text: the channel description in Hinglish (Hindi in Latin letters, easy English words mixed in), 450 to 800 characters. The first 100 characters are what people see in search: say there what they get, with a pull. Then 3 or 4 short lines, one per kind of video, each naming a concrete thing from the list above. Address the viewer with "aap". Then one line that asks to subscribe. No hashtags, no promise that is not true, no numbers about the channel.
words: 15 to 22 search words and short phrases people in India really type to find such videos, Hindi in Latin letters, Devanagari and English mixed. No names of other channels.
line: at most 44 characters for the banner, Hinglish, a promise with a pull, no full sentence needed.
topics: 3 or 4 topics of one or two words, at most 15 letters each.'''

    def ok(d):
        t = str(d.get('text') or '').strip(); w = [schema.clean(x, 40) for x in d.get('words') or [] if schema.clean(x, 40)]
        if not 250 <= len(t) <= 950 or len(w) < 8:
            raise ValueError('text needs 450 to 800 characters and words needs 15 to 22 entries')
        return {'text': re.sub(r'\n{3,}', '\n\n', t), 'words': list(dict.fromkeys(w))[:22], 'line': schema.clean(d.get('line'), 46), 'topics': [schema.clean(x, 16) for x in d.get('topics') or []][:4]}
    r = llm.complete_json(prompt, ok, fast=True, stage='channel'); d = {**read_json(SAVED, {}), **r}; write_json(SAVED, d); return card()


def save(d):
    s = read_json(SAVED, {})
    if 'text' in d:
        s['text'] = str(d['text'] or '').strip()[:1000]
    if 'line' in d:
        s['line'] = schema.clean(d['line'], 46)
    if 'words' in d:
        s['words'] = list(dict.fromkeys(schema.clean(w, 40) for w in (d['words'] if isinstance(d['words'], list) else str(d['words']).split(',')) if schema.clean(w, 40)))[:30]
    write_json(SAVED, s); return card()


def _words(L):
    out, n = [], 0
    for w in L:
        w = w.replace('"', ''); w = f'"{w}"' if ' ' in w else w
        if n + len(w) + 1 > 490:
            break
        out.append(w); n += len(w) + 1
    return ' '.join(out)


# ---------------------------------------------------------------- onto YouTube, only after the user's click
def _trailer():
    """the best video for somebody who has never been here: the most seen one that is online."""
    L = [e for e in publish.history() if e.get('platform') == 'youtube' and e.get('id') and not e.get('gone') and (e.get('at') or 0) < time.time()]; return max(L, key=lambda e: e.get('views') or 0, default={}).get('id')


def put(which):
    which = [w for w in PARTS if w in (which or [])]
    if not which:
        raise ValueError('tick at least one thing')
    if not allowed():
        raise ValueError('YouTube has not given the permission for this yet: press "Give the permission" under Viewers on this page')
    s = read_json(SAVED, {}); me = _yt('/channels?part=brandingSettings&mine=true')['items'][0]; old = me['brandingSettings']; done, bad = [], []
    if not BEFORE.exists():
        if u := (old.get('image') or {}).get('bannerExternalUrl'):
            try:                                                                 # the old picture itself: its address alone may not be accepted again
                with urllib.request.urlopen(urllib.request.Request(u + '=w2560-nd', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as r:
                    OLD.write_bytes(r.read())
            except (OSError, ValueError) as e:
                log(f'the old banner could not be kept ({type(e).__name__})', 'youtube', 'warn')
        write_json(BEFORE, {'at': time.time(), 'branding': old, 'made': []})
    new = json.loads(json.dumps(old)); ch = new.setdefault('channel', {}); touched = False
    if 'text' in which:
        if s.get('text'):
            ch['description'] = s['text']; ch['keywords'] = _words(s.get('words') or []) or ch.get('keywords', ''); touched = True; done.append('text')
        else:
            bad.append('There is no text yet: press "Write the text"')
    if 'trailer' in which:
        if t := _trailer():
            ch['unsubscribedTrailer'] = t; touched = True; done.append('trailer')
        else:
            bad.append('There is no video online that could be the trailer')
    if 'banner' in which:
        if BANNER.exists():
            try:
                url = _up(BANNER); new.setdefault('image', {})['bannerExternalUrl'] = url; touched = True; done.append('banner')
            except (publish.PostError, KeyError) as e:
                bad.append(f'Banner: {e}')
        else:
            bad.append('There is no banner yet: press "Draw a banner"')
    if touched:
        _yt('/channels?part=brandingSettings', {'id': me['id'], 'brandingSettings': new}, 'PUT'); log('the channel page has new texts and pictures', 'youtube')
    if 'home' in which:
        there = _yt('/channelSections?part=snippet,contentDetails&mine=true').get('items', []); kinds = {x['snippet']['type'] for x in there}; lists = {y for x in there for y in (x.get('contentDetails') or {}).get('playlists') or []}; pos = len(there); b = read_json(BEFORE, {}); fine = 0
        want = [(k, None) for k in ('popularUploads', 'recentUploads')] + [('singlePlaylist', p['id']) for p in _yt('/playlists?part=snippet,contentDetails,status&mine=true&maxResults=25').get('items', []) if p['contentDetails']['itemCount'] > 1 and p['status']['privacyStatus'] == 'public'][:6]
        for k, pl in want:
            if k in kinds and not pl or pl in lists or pos >= 10:
                fine += 1; continue
            try:
                r = _yt('/channelSections?part=snippet,contentDetails', {'snippet': {'type': k, 'position': pos}, **({'contentDetails': {'playlists': [pl]}} if pl else {})}, 'POST'); pos += 1; fine += 1; b.setdefault('made', []).append(r['id'])
            except publish.PostError as e:
                bad.append(f'Home page, {SHELVES.get(k, "a series")}: {e}')
        write_json(BEFORE, b)
        if fine:
            done.append('home')
    write_json(SAVED, {**s, 'done': {**s.get('done', {}), **{k: time.time() for k in done}}}); return {**card(), 'did': [PARTS[k] for k in done], 'bad': bad}


def _up(f):
    return publish.call(publish.NET['yt_up'] + '/channelBanners/insert', f.read_bytes(), {**_h(), 'Content-Type': 'image/jpeg'}, 'POST', timeout=120)['url']


def undo():
    """everything as it was before the first click."""
    b = read_json(BEFORE, {})
    if not b:
        raise ValueError('nothing was changed yet')
    if OLD.exists():
        b['branding'].setdefault('image', {})['bannerExternalUrl'] = _up(OLD)
    me = _yt('/channels?part=id&mine=true')['items'][0]; _yt('/channels?part=brandingSettings', {'id': me['id'], 'brandingSettings': b['branding']}, 'PUT')
    for i in b.get('made', []):
        try:
            _yt(f'/channelSections?id={i}', method='DELETE')
        except publish.PostError as e:
            if e.code != 404:
                raise
    BEFORE.unlink(); s = read_json(SAVED, {}); s['done'] = {}; write_json(SAVED, s); return card()
