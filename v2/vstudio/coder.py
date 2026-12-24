"""Scene Coder: the LLM writes a real three.js / canvas module for every shot; each one is statically checked."""
import json, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import llm, paths, sandbox, styles
from .util import log

BATCH = 4
SEG = re.compile(r'//\s*===\s*(s\d{2,3})\s*===')


def _brief(shot, t, images):
    keys = ('id', 'line', 'set', 'visual', 'lighting', 'camera', 'blocking', 'held_props', 'custom_props', 'actions', 'hud', 'caption_mode', 'caption_y')
    b = {k: shot[k] for k in keys if shot.get(k)}
    b['duration'] = t['dur']
    b['words'] = [[w, a] for w, a, _ in t['words']]
    if shot['id'] in images:
        b['verified_image'] = 'available: use K.d.photo(K.shot.id, ...)'
    return b


def _studio_prompt(sb, briefs, extra=''):
    """scenes for a fast film: the kit in engine/kit/studio.js brings light, colours, lettering and camera, the model only builds and animates."""
    shots = {s['id']: s for s in sb['shots']}; example = (paths.ENGINE / 'example_scene.js').read_text(encoding='utf-8')
    todo = [{'id': b['id'], 'spoken line': b['line'], 'WHAT MUST BE SEEN': b.get('visual', ''), 'params p (written on screen by S.text)': {k: v for k, v in shots[b['id']]['scene'].items() if k not in ('type', 'v')}, 'duration': b['duration'], 'words': b['words']} for b in briefs]
    return f'''You are a world-class 3D motion designer. Build one three.js scene per shot for a premium vertical short, with the scene kit below.

{(paths.ENGINE / 'API_SCENE.md').read_text(encoding='utf-8')}

A COMPLETE EXAMPLE OF THE QUALITY WANTED
```js
{example}
```

VIDEO: {sb['title']}
SCRIPT (for continuity; the same person or object must look the same in every shot):
{chr(10).join(f'{s["id"]} {s["line"]}' for s in sb['shots'])}

BUILD THESE SHOTS
{json.dumps(todo, ensure_ascii=False, indent=1)}

RULES
- Show exactly what "WHAT MUST BE SEEN" describes: every object, person, place and action in it. Nothing important may be missing, nothing may be invented: no numbers, currencies, charts, maps, flags or text that the description, the line or p do not contain.
- Every main object is a real model of 15 to 60 parts with the details people know it by (a fridge has two doors, handles, feet, shelves, a warm coil at the back), right proportions, sitting on the ground or on something. No plain boxes as stand-ins. Break big things into helper functions.
- One clear subject in S.hero, 3 to 9 units wide; surroundings in S.back, at least 4 behind it and never between it and the camera.
- Something visible happens the whole time and hits the spoken words (K.when): things open, light up, fill, move, fall. Use S.pop, S.flame, S.stream, S.smoke, P.pose where they fit.
- Choose the place (S.set) that the description asks for. In dark places light the subject well: people watch on a phone in daylight, so its shape, colour and details must be easy to see.
- Call S.tick(t), S.frame(t, k, ...) and S.text(t) at the end of every update, in this order. Move things only as a function of t.
- Every frame must draw fast: at most 400 meshes, no loops over more than 5000 items per frame.
{extra}
OUTPUT FORMAT, nothing else: for each shot a marker line, then its code:
// === s01 ===
KIT.shot('s01', (K, p) => {{ ... }});
'''


def _prompt(sb, style, briefs, extra=''):
    if sb.get('engine') == 'scenes':
        return _studio_prompt(sb, briefs, extra)
    api = (paths.ENGINE / 'API.md').read_text(encoding='utf-8')
    outline = '\n'.join(f'{s["id"]} [{s["set"]}] {s["line"]}' for s in sb['shots'])
    return f'''You are a world-class creative coder who makes viral animated shorts with three.js and canvas. Write one scene module per shot.

{api}

STYLE: {style['name']} ({style['dimension']}; default character type: {style['look']['character']})
{style['prompt']}
Style helpers available as KIT.pack:
```js
{style['kit']}
```
Palette: {json.dumps(style['palette'])}

VIDEO: {sb['title']}
CAST (use these ids): {json.dumps([{'id': c['id'], 'name': c['name'], 'role': c['role']} for c in sb['cast']], ensure_ascii=False)}
{('GEO: ' + json.dumps(sb['geo'])) if sb.get('geo') else ''}
FULL SCRIPT (for continuity):
{outline}

WRITE THESE SHOTS:
{json.dumps(briefs, ensure_ascii=False, indent=1)}

QUALITY BAR - this is judged frame by frame:
- BUILD what the line talks about. If it says bakery, deed, red bike, wind tunnel, radar, vault: make those objects (props.make or mesh primitives, 10-60 parts) and animate them. Generic person-standing-in-street is a failure.
- A readable composition in the first 0.3 seconds: subject large and centred between y 450 and 1500, background with depth.
- Something visibly happens in every shot, synced with K.when('word').
- Vary camera distance and angle from shot to shot.
- SPACING: characters stand at least 2.4 apart in x (or 3 in z). At most 2-3 people near the subject; extras stay 6+ behind. No arm, table or prop may cross the main subject's face. For close shots, move other characters out of frame.
- The key object or action named in the line must be clearly visible and big on screen.
- SPEED: every frame must draw in well under 100 ms. Never use ctx.filter blur(), shadowBlur above 20, getImageData or per-pixel loops in the update function; build heavy things once in setup.
- LESS IS MORE: one hero subject, at most 2 HUD elements (one label + one number), nothing overlapping. A clean frame beats a busy one.
- When verified_image is available, the real photo IS the shot: full frame, slow Ken Burns push or pan, gentle grade. Add at most one small badge or label. NEVER draw cards, panels, diagrams, stick figures or icons on top of the photo.
- {'This is a 2D style: draw with K.d only; do not create 3D objects. Redraw the whole frame every update, starting with a background.' if style['dimension'] == '2d' else 'This is a 3D style: create the set in build, call one K.cam function every update.'}
{extra}
OUTPUT FORMAT, nothing else: for each shot a marker line then its code:
// === s01 ===
KIT.shot('s01', (K) => {{ ... }});
'''


def _split(reply, ids):
    text = re.sub(r'^```\w*\s*$', '', reply, flags=re.M)
    marks = list(SEG.finditer(text))
    out = {}
    for i, m in enumerate(marks):
        body = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)].strip()
        if m[1] in ids and body:
            out[m[1]] = body
    if not out and len(ids) == 1 and 'KIT.shot' in text:
        out[ids[0]] = text[text.index('KIT.shot'):].strip()
    return out


def _autofix(code):
    """K.rng is the generator itself; `const r = K.rng(); ... r()` is a common slip."""
    for name in re.findall(r'\b(?:const|let|var)\s+(\w+)\s*=\s*K\.rng\(\s*\)\s*;', code):
        if re.search(rf'\b{name}\s*\(', code):
            code = re.sub(rf'\b({name}\s*=\s*K\.rng)\(\s*\)\s*;', r'\1;', code)
    return code


def _save(project, sid, code):
    code = _autofix(code)
    d = project / 'scene'; d.mkdir(exist_ok=True)
    (d / f'shot_{sid}.js').write_text(f"'use strict';\n(() => {{\n{code}\n}})();\n", encoding='utf-8')


def _write_batch(project, sb, style, briefs, extra=''):
    ids = [b['id'] for b in briefs]
    good, bad = {}, {}
    for attempt in range(2):
        todo = [b for b in briefs if b['id'] not in good]
        note = extra + (('\nYour previous code was rejected:\n' + '\n'.join(f'{k}: {"; ".join(v)}' for k, v in bad.items())) if bad else '')
        try:
            reply = llm.complete(_prompt(sb, style, todo, note), stage='code', timeout=900)
        except llm.LLMError as e:
            log(f'scene coder failed for {", ".join(b["id"] for b in todo)}: {e}', 'code', 'warn'); break
        for sid, code in _split(reply, ids).items():
            problems = sandbox.check(code, sid)
            if problems:
                bad[sid] = problems; log(f'{sid} rejected by sandbox: {problems[0]}', 'code', 'warn')
            else:
                good[sid] = code; bad.pop(sid, None); _save(project, sid, code)
        if len(good) == len(ids):
            break
    return good


def write(project: Path, sb: dict, timeline: dict, images: set, only=None, extra=''):
    """writes scene/shot_<id>.js; shots the model fails on are left to the deterministic composer (and reported)."""
    style = styles.load(sb['style'])
    if llm.provider_name() == 'offline':
        log('offline mode: shots are built by the deterministic composer, not custom code', 'code', 'warn'); return []
    times = {t['id']: t for t in timeline['shots']}
    shots = [s for s in sb['shots'] if (s['id'] in only if only else not (project / 'scene' / f'shot_{s["id"]}.js').exists())]
    briefs = [_brief(s, times[s['id']], images) for s in shots]
    batches = [briefs[i:i + BATCH] for i in range(0, len(briefs), BATCH)]
    done = []
    if briefs:
        log(f'writing custom scene code for {len(briefs)} shots ({len(batches)} batches)', 'code')
    with ThreadPoolExecutor(max_workers=4) as pool:
        for good in pool.map(lambda b: _write_batch(project, sb, style, b, extra), batches):
            done += list(good); log(f'scene code ready: {", ".join(good) or "none"}', 'code')
    missing = [b['id'] for b in briefs if b['id'] not in done]
    if missing:
        log(f'no custom code for {", ".join(missing)} - composer scene used for these', 'code', 'warn')
    return done


def patch(project: Path, sb: dict, timeline: dict, images: set, defects: dict):
    """defects = {shot_id: [problem, ...]}: rewrite only those shots, showing the model its old code and the defects."""
    style = styles.load(sb['style'])
    times = {t['id']: t for t in timeline['shots']}
    done = []
    items = list(defects.items())

    def one(chunk):
        briefs = [_brief(next(s for s in sb['shots'] if s['id'] == sid), times[sid], images) for sid, _ in chunk]
        parts = []
        for sid, probs in chunk:
            f = project / 'scene' / f'shot_{sid}.js'
            old = f.read_text(encoding='utf-8') if f.exists() else '(composer fallback, no custom code yet)'
            parts.append(f'--- {sid} current code ---\n{old}\n--- {sid} DEFECTS to fix ---\n- ' + '\n- '.join(probs))
        return _write_batch(project, sb, style, briefs, '\nThis is a FIX pass. Keep what works, fix every defect listed. If the subject was hidden or blocked, move the objects that cover it away or behind it.\n' + '\n\n'.join(parts))

    with ThreadPoolExecutor(max_workers=3) as pool:
        for good in pool.map(one, [items[i:i + 3] for i in range(0, len(items), 3)]):
            done += list(good)
    return done
