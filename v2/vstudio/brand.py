"""Channel kit: name ideas with a check whether the handle is free on YouTube, the texts for the profile, and logo + banner drawn on this PC."""
import json, re, shutil, subprocess, tempfile, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import formats, llm, paths, publish, schema
from .health import chrome_path
from .util import read_json, write_json

DIR = paths.DATA / 'channel'
KIT = DIR / 'kit.json'
MARKS = ('story', 'eye', 'path', 'orbit')                                       # own shapes: nothing that looks like the sign of a known company
PALETTES = {'night': ('#141b2e', '#f2c14e', '#f7f3e8'), 'sun': ('#f3b72f', '#1f1a12', '#fff6dc'), 'forest': ('#1f4d3a', '#f4e9d0', '#e8a15b'), 'plum': ('#4a2545', '#f6d6c8', '#f08a5d'), 'paper': ('#f1ebdd', '#b3402e', '#22201c')}


def handle_free(h):
    """True / False / None (not known): a public channel page answers 404 when nobody has the handle."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f'https://www.youtube.com/@{h}', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}, method='HEAD'), timeout=12):
            return False
    except urllib.error.HTTPError as e:
        return True if e.code == 404 else None
    except OSError:
        return None


def free_handle(name, wish):
    """the shortest handle that nobody has: the bare name first."""
    bare = re.sub(r'[^a-z0-9]', '', name.lower()); known = None
    for h in dict.fromkeys(x for x in (bare, wish, bare + 'daily', bare + 'stories', 'the' + bare) if 4 <= len(x) <= 28):
        free = handle_free(h)
        if free:
            return h, True
        known = known or (h, free)
    return known or (wish, None)


def suggest(language='hinglish', kinds=(), wish=''):
    kinds = [k for k in kinds if k in formats.FORMATS] or list(formats.PRO); past = [e.get('title', '') for e in publish.history()[-8:]]
    prompt = f'''Name a faceless short-video channel (YouTube Shorts and Instagram Reels) that tells true stories and explains things with animated scenes.
Subjects: {'; '.join(formats.FORMATS[k]['label'] + ' (' + formats.FORMATS[k]['blurb'] + ')' for k in kinds)}. Narration language: {language}. Audience: India first, then the world.
{"The owner wishes: " + schema.clean(wish, 200) if wish else ""}{" Recent videos: " + "; ".join(past) if past else ""}
Rules: 10 DIFFERENT names, 1 or 2 words, at most 16 letters, easy to say for a Hindi speaker, easy to spell after hearing it once, works for every subject above. Mix English, Hindi and Gujarati roots in Latin letters.
No existing brand, channel, app or company name, no person's name, nothing with "AI", "Facts", "Tube", "TV", "Official".
handle: 6 to 24 characters, only a-z 0-9 and dots or underscores inside; add a short natural word when the bare name is surely taken.
why: at most 9 words. Then write for the best name, in {'Hindi written in Latin letters mixed with English' if language == 'hinglish' else language}: youtube_about (2 or 3 sentences, what a viewer gets; new videos come every day) and instagram_bio (at most 140 characters, no hashtags). Use {{name}} where the channel name belongs. Never promise anything untrue.
Reply JSON only: {{"names": [{{"name": "", "handle": "", "why": ""}}], "youtube_about": "", "instagram_bio": ""}}'''

    def ok(d):
        n = [{'name': schema.clean(x.get('name'), 24), 'handle': re.sub(r'[^a-z0-9._]', '', str(x.get('handle', '')).lower().lstrip('@')).strip('._')[:28], 'why': schema.clean(x.get('why'), 80)} for x in d.get('names', []) if isinstance(x, dict)]
        n = [x for x in n if x['name'] and len(x['handle']) >= 4]
        if len(n) < 5 or not d.get('youtube_about') or not d.get('instagram_bio'):
            raise ValueError('need at least 5 names with handles, youtube_about and instagram_bio')
        return {'names': n[:10], 'about': schema.clean(d['youtube_about'], 700), 'bio': schema.clean(d['instagram_bio'], 150)}
    r = llm.complete_json(prompt, ok, fast=True, stage='channel')
    with ThreadPoolExecutor(5) as ex:
        for x, free in zip(r['names'], ex.map(lambda x: free_handle(x['name'], x['handle']), r['names'])):
            x['handle'], x['free'] = free
    r['names'].sort(key=lambda x: x['free'] is not True)
    write_json(KIT, {**read_json(KIT, {}), **r}); return r


def _mark(kind, a, b):
    """simple shapes on a 100 x 100 field: they must still read at the size of a fingernail."""
    if kind == 'story':                                                           # a speech bubble that plays
        return f'<path d="M24 10 H76 Q92 10 92 26 V56 Q92 72 76 72 H48 L26 92 V72 H24 Q8 72 8 56 V26 Q8 10 24 10 Z" fill="{a}"/><path d="M41 26 L64 41 L41 56 Z" fill="{b}" stroke="{b}" stroke-width="5" stroke-linejoin="round"/>'
    if kind == 'eye':
        return f'<path d="M8 50 Q50 8 92 50 Q50 92 8 50 Z" fill="none" stroke="{a}" stroke-width="9" stroke-linejoin="round"/><circle cx="50" cy="50" r="17" fill="{a}"/><circle cx="56" cy="44" r="5.5" fill="{b}"/>'
    if kind == 'path':
        return f'<path d="M18 82 C18 52 82 62 82 32" fill="none" stroke="{a}" stroke-width="10" stroke-linecap="round" stroke-dasharray="2 17"/><circle cx="18" cy="82" r="10" fill="{a}"/><path d="M82 8 a17 17 0 0 1 17 17 c0 13 -17 27 -17 27 s-17 -14 -17 -27 a17 17 0 0 1 17 -17 z" transform="translate(-6 0)" fill="{b}"/>'
    return f'<circle cx="50" cy="50" r="19" fill="{a}"/><ellipse cx="50" cy="50" rx="43" ry="16" fill="none" stroke="{a}" stroke-width="6" transform="rotate(-24 50 50)"/><circle cx="87" cy="30" r="8.5" fill="{b}"/>'


def _svg(kind, a, b, size, style=''):
    return f'<svg viewBox="0 0 100 100" width="{size}" height="{size}" style="{style}">{_mark(kind, a, b)}</svg>'


def _html(name, line, kind, pal, what, letters):
    bg, a, b = PALETTES[pal]; b = bg if kind == 'story' else b; esc = lambda t: str(t).replace('&', '&amp;').replace('<', '&lt;').replace('"', '&quot;')
    font = "@font-face{font-family:N;src:url(/fonts/Newsreader-500-normal.woff2)}@font-face{font-family:I;src:url(/fonts/inter-600-normal.woff2)}*{margin:0;box-sizing:border-box}"
    if what == 'logo':                                                          # shown as a circle everywhere: keep clear of the corners
        inner = f'<div style="font:500 {520 if len(letters) == 1 else 380}px/1 N;color:{a};letter-spacing:-.03em;margin-top:-40px">{esc(letters)}</div>' if kind == 'letter' else _svg(kind, a, b, 520)
        return f'<style>{font}body{{width:1024px;height:1024px;background:{bg};display:grid;place-items:center}}</style>{inner}'
    big = min(190, int(1450 / max(6, len(name)) * 1.55))                         # everything important stays inside the middle 1546 x 423, which every device shows
    deco = ''.join(_svg(MARKS[(i + len(name)) % 4] if kind == 'letter' else kind, a, b, s, f'position:absolute;left:{x}px;top:{y}px;opacity:{o}') for i, (x, y, s, o) in enumerate([(120, 180, 420, .13), (2010, 830, 460, .13), (1960, 120, 260, .09), (260, 1010, 280, .09)]))
    icon = '' if kind == 'letter' else _svg(kind, a, b, 200, 'flex:none')
    return f'''<style>{font}body{{width:2560px;height:1440px;background:{bg};position:relative;overflow:hidden}}.c{{position:absolute;left:507px;top:508px;width:1546px;height:424px;display:flex;align-items:center;justify-content:center;gap:52px}}
h1{{font:500 {big}px/1 N;color:{a};letter-spacing:-.02em;white-space:nowrap}}p{{font:600 44px/1.3 I;color:{a};opacity:.8;margin-top:24px;max-width:1200px}}</style>{deco}<div class="c">{icon}<div><h1>{esc(name)}</h1><p>{esc(line)}</p></div></div>'''


def draw(name, line='', kind='story', palette='night'):
    """logo.png (1024 x 1024) and banner.png (2560 x 1440), without any AI."""
    name = schema.clean(name, 30); line = schema.clean(line, 70)
    if not name:
        raise ValueError('type or pick a name first')
    kind = kind if kind in (*MARKS, 'letter') else 'story'; palette = palette if palette in PALETTES else 'night'; words = name.split()
    letters = (words[0][0] + words[1][0] if len(words) > 1 else name[0]).upper(); DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        job = {'kit': str(paths.KIT), 'chrome': chrome_path(), 'pages': [{'html': _html(name, line, kind, palette, 'logo', letters), 'w': 1024, 'h': 1024, 'out': str(DIR / 'logo.png')}, {'html': _html(name, line, kind, palette, 'banner', letters), 'w': 2560, 'h': 1440, 'out': str(DIR / 'banner.png')}]}
        f = Path(d) / 'job.json'; f.write_text(json.dumps(job), encoding='utf-8')
        r = subprocess.run(['node', str(paths.ENGINE / 'still.mjs'), str(f)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90)
    if r.returncode:
        raise RuntimeError('the pictures could not be drawn: ' + (r.stderr or r.stdout)[-200:])
    write_json(KIT, {**read_json(KIT, {}), 'name': name, 'line': line, 'kind': kind, 'palette': palette, 'drawn': int((DIR / 'logo.png').stat().st_mtime)}); return kit()


def kit():
    k = read_json(KIT, {}); k['drawn'] = k.get('drawn', 0) if (DIR / 'logo.png').exists() else 0
    return {**k, 'marks': [*MARKS, 'letter'], 'palettes': {n: list(c) for n, c in PALETTES.items()}, 'svg': {m: _mark(m, 'currentColor', 'var(--clay)') for m in MARKS}}
