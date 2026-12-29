"""The painter of the cartoons: FLUX.2 klein 4B (Black Forest Labs, Apache 2.0) on this PC's graphics card, run by stable-diffusion.cpp. No key, no limit, no internet.
First every character gets one portrait in the art of the film; each shot is then painted with the portraits of those who are in it as reference, so the same face
returns in every picture. In a series the portraits come back in every part. The writer describes every picture in one sentence (toon.py), the art comes from here."""
import base64, hashlib, json, re, shutil, socket, subprocess, threading, time, urllib.error, urllib.request, zipfile
from pathlib import Path
from . import paths, vox
from .util import log, read_json, run, sha, swap, write_json

DIR = paths.KIT.parent.parent / 'pictures'
MODEL, LLM, VAE, EXE = DIR / 'model' / 'flux-2-klein-4b-Q4_0.gguf', DIR / 'model' / 'Qwen3-4B-Q4_0.gguf', DIR / 'model' / 'flux2-vae.safetensors', DIR / 'bin' / 'sd' / 'sd-server.exe'
HF = 'https://huggingface.co/'
GET = [(HF + 'leejet/FLUX.2-klein-4B-GGUF/resolve/main/flux-2-klein-4b-Q4_0.gguf', MODEL, 2460378560, 'd1023499ef3f2f82ff7c50e6778495195c1b6cc34835741778868428111f9ff4'), (HF + 'unsloth/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_0.gguf', LLM, 2375773472, '92f4a83cdfe691b216a949f915e47f35f0ed85b833aa03490c719160ac5cdf7a'),
       (HF + 'Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/vae/flux2-vae.safetensors', VAE, 336211292, '868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3'),
       ('https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1307-0a45f1e/sd-master-0a45f1e-bin-win-vulkan-x64.zip', DIR / 'bin' / 'sd.zip', 32977078, 'c5243240d92027d2b59e835e8e863d83bfad5494b2ba551707189767ef56b8f8')]
FACES = paths.DATA / 'faces'                            # the portraits, kept small, for the next part of a series
SIZE = {False: (576, 1024), True: (1024, 576)}
STEPS = 4
# what makes the art of a film; the first half stands before the picture, the second behind it
LOOKS = {
    'movie': ('A still from a high-end 3D animated feature film', 'Soft rounded 3D characters with big expressive eyes and exaggerated faces, detailed cloth and hair, cinematic lighting with a warm key light and a cool rim light, rich real-looking set, shallow depth of field.'),
    'painted': ('A frame from a hand-painted 2D animated feature film', 'Clean hand-drawn characters with simple expressive faces, lush detailed gouache background, golden natural light, gentle nostalgic colours, soft clouds and greenery, visible brush texture.'),
    'clay': ('A frame from a stop-motion clay animation film', 'Handmade plasticine characters with fingerprints and big round eyes, miniature handmade set of cardboard, wood and cloth, warm studio lamps, shallow focus, playful proportions.'),
    'ink': ('A panel of a premium graphic novel', 'Bold black ink lines, dramatic shadows, flat strong colours with fine halftone texture, dynamic angle, expressive faces, high contrast.'),
    'storybook': ('A double page of a classic illustrated picture book', 'Loose ink outline with transparent watercolour, white paper shining through, charming expressive characters, small loving details everywhere.'),
    'dark': ('A still from a dark animated horror film', 'Stylised animated characters with expressive frightened faces, deep blue moonlight against one small warm lamp, long shadows, mist, film grain, strong silhouettes, unsettling but without blood.'),
}
LIGHT = {'day': 'bright daylight', 'morning': 'early morning light', 'evening': 'golden evening light', 'night': 'at night', 'rain': 'in heavy rain'}
VIEW = {'wide': 'Wide shot, the characters small in a great place', 'full': 'Full shot, whole bodies visible', 'two': 'Medium wide shot from the knees up', 'medium': 'Medium shot from the waist up', 'close': 'Close-up of the face, the background out of focus', 'extreme': 'Extreme close-up of eyes and mouth, very strong emotion'}
ANGLE = ('at eye level', 'from slightly below, heroic', 'from a high angle', 'over the shoulder of somebody in front', 'from the side, in profile', 'low from the ground', 'through a doorway or between things in the foreground')
_srv, _lock, _get = {'p': None, 'port': 0, 'broken': '', 'when': 0.0}, threading.RLock(), {'share': 0, 'on': False, 'error': ''}


# ---------------------------------------------------------------- is it there
def ready():
    return EXE.is_file() and all(f.is_file() and f.stat().st_size == size for _, f, size, _ in GET[:3])


def usable():
    return ready() and not (_srv['broken'] and time.time() - _srv['when'] < 600)


def card():
    return {'ready': ready(), 'getting': _get['on'], 'share': round(_get['share'], 3), 'error': _get['error'] or _srv['broken']}


def start():
    if _get['on'] or ready():
        return
    _get.update(on=True, share=0, error='')

    def go():
        try:
            fetch(lambda x: _get.update(share=x))
        except Exception as e:
            _get['error'] = f'The download stopped ({type(e).__name__}: {str(e)[:90]}). Press the button again, what is there stays.'
        finally:
            _get['on'] = False
    threading.Thread(target=go, daemon=True).start()


def fetch(say=lambda share: None):
    """the four files from their makers' pages, each checked against its fingerprint."""
    todo = [g for g in GET if not (g[1].is_file() and g[1].stat().st_size == g[2]) and not (g[1].suffix == '.zip' and EXE.is_file())]; whole = sum(g[2] for g in todo) or 1; got = 0
    for url, out, size, want in todo:
        out.parent.mkdir(parents=True, exist_ok=True); tmp = out.with_name(out.name + '.part'); h = hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r, open(tmp, 'wb') as w:
            while b := r.read(1 << 20):
                w.write(b); h.update(b); got += len(b); say(min(.99, got / whole))
        if tmp.stat().st_size != size or h.hexdigest() != want:
            tmp.unlink(missing_ok=True); raise OSError(f'{out.name} did not arrive whole')
        swap(tmp, out)
    if not EXE.is_file():
        with zipfile.ZipFile(GET[3][1]) as z:
            z.extractall(EXE.parent)
        GET[3][1].unlink(missing_ok=True)
    say(1)


# ---------------------------------------------------------------- the little server
def _device():
    """the graphics card that is not a part of the processor, as this program calls it."""
    t = subprocess.run([str(EXE), '--list-devices'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=40, creationflags=vox.NO_WINDOW)
    d = next((m[1] for m in re.finditer(r'^(\w+\d+)\t(.+)$', t.stdout + t.stderr, re.M) if not re.search(r'Intel.*(UHD|HD|Iris)|Radeon\(TM\) Graphics|llvmpipe', m[2])), None)
    if not d:
        raise RuntimeError('this PC has no graphics card of its own; the cartoon is drawn in the simple style')
    return d


# What the painter does for one picture. The program's own way makes every portrait as big as the picture, which takes ten times as long; here they stay small.
RECIPE = '''fn latents(data, vae, rng) {
    return vae_to_dit_latents(vae, vae_encode(vae, image::to_f32(image::decode(data), channels = 3), rng = rng))
}

fn main(prompt%(names)s) {
    model = load_dit(%(model)s, family = "flux2_klein", params_backend = "cpu")
    text = load_text_encoder(%(llm)s, family = "flux2_klein", params_backend = "cpu")
    vae = load_vae(%(vae)s, family = "flux2_klein", params_backend = "cpu")
    base = tensor::zeros(latent_shape(vae, width = %(w)d, height = %(h)d))
    condition = encode_prompt(text, prompt, width = %(w)d, height = %(h)d)
    refs = map([%(list)s], process = latents, vae = vae, rng = make_rng("cuda", seed = %(seed)d))
    predict = predictor(model, condition, ref_latents = refs, ref_index_mode = "increase")
    sigmas = make_sigmas(predict, latent = base, steps = %(steps)d, scheduler = "flux2")
    rng = make_rng("cuda", seed = %(seed)d)
    start = add_noise(predict, base, tensor::randn_like(base, rng = rng), sigma = sigmas[0])
    latent = sample(start, sigmas, predict = predict, method = "euler", rng = rng)
    return image::encode(vae_decode(vae, dit_to_vae_latents(vae, latent)), format = "jpeg", quality = 94)
}'''
SMALL = (320, 480)                                      # the size of a portrait that goes along with a scene


def _ask(path, data=None, timeout=60):
    r = urllib.request.Request(f'http://127.0.0.1:{_srv["port"]}{path}', json.dumps(data).encode() if data is not None else None, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(r, timeout=timeout) as x:
        return json.loads(x.read())


def _up():
    if _srv['p'] and _srv['p'].poll() is None:
        return
    vox.stop(); vox._gate()                                                # voice and painter share the graphics card: one after the other
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close(); paths.DATA.mkdir(parents=True, exist_ok=True)
    with open(paths.DATA / 'paint_server.log', 'w', encoding='utf-8') as out:
        p = subprocess.Popen([str(EXE), '--model-dir', str(DIR / 'model'), '--backend', _device(), '--offload-to-cpu', '--attn-type', 'off,diffusion=flash', '--listen-port', str(port), '--log-level', 'info'], stdout=out, stderr=subprocess.STDOUT, cwd=str(EXE.parent), creationflags=vox.NO_WINDOW)
    vox._with_me(p); _srv.update(p=p, port=port); t0 = time.time()
    while time.time() - t0 < 120:
        if p.poll() is not None:
            break
        try:
            _ask('/sdcpp/v1/capabilities', timeout=5); return
        except (OSError, ValueError):
            time.sleep(.5)
    stop(); raise RuntimeError('the painter did not start')


def stop():
    p = _srv['p']; _srv.update(p=None, port=0)
    if p:
        if p.poll() is None:
            p.kill(); p.wait(20)
        vox._open()


def picture(prompt, out, size, refs=(), seed=1, steps=STEPS):
    """one picture as a jpg."""
    with _lock:
        for turn in (0, 1):
            _up()
            try:
                n = [f'ref{i}' for i in range(len(refs))]; src = RECIPE % {'names': ''.join(', ' + x for x in n), 'list': ', '.join(n), 'w': size[0], 'h': size[1], 'steps': steps, 'seed': seed, **{k: json.dumps(f.as_posix()) for k, f in (('model', MODEL), ('llm', LLM), ('vae', VAE))}}
                j = _ask('/sdcpp/v1/dgl/jobs', {'source': src, 'inputs': {'prompt': {'type': 'string', 'value': prompt}, **{k: {'type': 'bytes', 'value': base64.b64encode(Path(f).read_bytes()).decode()} for k, f in zip(n, refs)}}}); t0 = time.time()
                while time.time() - t0 < 420:
                    r = _ask('/sdcpp/v1/jobs/' + j['id'])
                    if r['status'] in ('completed', 'failed', 'cancelled', 'error'):
                        break
                    time.sleep(.25)
                img = next((x.get('b64_json') for x in (r.get('result') or {}).get('media') or [] if x.get('b64_json')), None)
                if not img:
                    raise RuntimeError(f'no picture ({r.get("status")}: {str(r.get("error"))[:140]})')
                tmp = Path(out).with_suffix('.new'); tmp.write_bytes(base64.b64decode(img)); swap(tmp, out); return
            except (OSError, ValueError, KeyError, RuntimeError) as e:
                stop()
                if turn:
                    _srv.update(broken=str(e)[:160], when=time.time()); raise RuntimeError(f'the painter stopped working ({str(e)[:140]})') from e


# ---------------------------------------------------------------- the words for the painter
def looks(c):
    """how a character looks, in words: what the writer or the user wrote, else from his choices on the page."""
    from . import toon
    if c.get('looks'):
        return c['looks'].rstrip('. ')
    kind = c.get('kind', 'human'); man = {('kid', 'male'): 'Indian boy', ('kid', 'female'): 'Indian girl', ('old', 'male'): 'old Indian man', ('old', 'female'): 'old Indian woman'}.get((c.get('age'), c.get('gender')), 'Indian woman' if c.get('gender') == 'female' else 'Indian man')
    who = man if kind == 'human' else f'{"small young " if c.get("age") == "kid" else "old " if c.get("age") == "old" else ""}{kind} standing on two legs like a person' if kind in toon.ANIMALS else f'friendly {kind} with a face, arms and legs'
    bits = [{'thin': 'thin', 'big': 'big and round'}.get(c.get('build')), f'{c["haircolor"]} {c.get("hair", "")} hair'.replace('  ', ' ') if c.get('haircolor') and kind == 'human' and c.get('hair') != 'bald' else 'bald' if c.get('hair') == 'bald' and kind == 'human' else '',
            f'{c["moustache"]} moustache' if c.get('moustache') else '', f'{c["beard"]} beard' if c.get('beard') else '', f'wearing a {tone(c.get("color"))} {c["outfit"]}' if c.get('outfit') else '', f'{c["hat"]} on the head' if c.get('hat') else '', *(k if k != 'tilak' else 'a tilak on the forehead' for k in ('glasses', 'scarf', 'tilak') if c.get(k))]
    return ', '.join(x for x in (who, *bits) if x)


def tone(h):
    """#d96b27 -> orange."""
    import colorsys
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', str(h or '')):
        return ''
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); u, l, s = colorsys.rgb_to_hls(r, g, b); u *= 360
    if s < .15 or l < .1 or l > .93:
        return 'black' if l < .2 else 'white' if l > .85 else 'grey'
    return ('dark ' if l < .28 else 'light ' if l > .72 else '') + next(n for a, n in ((14, 'red'), (40, 'orange'), (66, 'yellow'), (160, 'green'), (195, 'teal'), (255, 'blue'), (290, 'violet'), (335, 'magenta'), (361, 'red')) if u < a)


def face_words(art, c):
    a, z = LOOKS[art]; return f'{a}. Character design of one single character: {looks(c)}. Whole body from head to feet, standing, three-quarter view, looking at the viewer, natural expression, plain light grey background, nothing else in the picture. {z}'


NICE = {'neutral': 'calm', 'laugh': 'laughing out loud', 'cry': 'crying', 'evil': 'plotting with a sly smile', 'shock': 'shocked, mouth open', 'scared': 'terrified', 'think': 'thinking hard', 'smug': 'smug', 'love': 'full of love'}


def words(art, sc, cast, n=0):
    """the order for one shot -> (prompt, the ids whose portraits go along)."""
    a, z = LOOKS[art]; by = {c['id']: c for c in cast}; who = [w for w in sc.get('who') or [] if w['id'] in by][:3]; ids = [w['id'] for w in who]; num = {i: k + 1 for k, i in enumerate(ids)}
    short = lambda c: re.split(r'[,.;]| with | wearing ', looks(c))[0].strip(); name = lambda i: f'the {re.sub("^(an?|the) ", "", short(by[i]), flags=re.I)} from image {num[i]}' if i in num else looks(by[i]) if i in by else i; text = sc.get('picture') or ''
    if text:
        text = re.sub(r'\[?\b(' + '|'.join(sorted(map(re.escape, by), key=len, reverse=True)) + r')\b\]?', lambda m: name(m[1]), text) if by else text; text = re.sub(r'[\[\]]', '', text)
        missing = [i for i in ids if f'image {num[i]}' not in text]; text += ''.join(f' {name(i)[0].upper() + name(i)[1:]} is there too.' for i in missing)
    else:                                                                  # an older story, or a line typed in by hand
        text = f'{sc.get("place", "street").capitalize()} in India, {LIGHT.get(sc.get("time"), "")}. ' + ' '.join(f'{name(w["id"])[0].upper() + name(w["id"])[1:]} {ACT.get(w.get("act"), "stands")}, {NICE.get(w.get("mood"), w.get("mood", "calm"))}{", holding a " + w["prop"] if w.get("prop") else ""}.' for w in who)
    take = int(sc.get('take') or 0); view = VIEW.get(sc.get('camera'), VIEW['two']); view += ', ' + ANGLE[(n * 3 + take) % len(ANGLE)] if sc.get('camera') not in ('close', 'extreme') else ''
    if len(ids) < 2:                                                       # a look over somebody's shoulder paints a second copy of the only one there
        view = re.sub(r', [^,]*shoulder[^,]*', '', view)
    many = re.search(r'\b(crowd|people|villagers|guests|children|kids|others|men|women|boys|girls|family|soldiers|police|neighbou?rs|friends|students|shadows?|figures?|ghosts?|someone|stranger)\b', text, re.I)
    alone = '' if many or not ids else f'There {"is" if len(ids) == 1 else "are"} exactly {("one character", "two characters", "three characters")[len(ids) - 1]} in the whole picture, nobody else. '
    return f'{a}. {view}. {text} {LIGHT.get(sc.get("time"), "").capitalize()}. {z} {alone}Every person appears only once. No text, no letters, no signs, no watermark.', ids


ACT = {'talk': 'talks with lively hands', 'explain': 'explains something', 'point': 'points ahead', 'up': 'points up', 'wave': 'waves', 'cheer': 'cheers with raised arms', 'think': 'thinks with a hand at the chin', 'hips': 'stands with hands on the hips', 'cross': 'stands with crossed arms', 'walk': 'walks', 'run': 'runs', 'sneak': 'sneaks on tiptoe', 'jump': 'jumps', 'dance': 'dances', 'sit': 'sits',
       'kneel': 'kneels', 'sleep': 'sleeps', 'fall': 'falls over', 'cry': 'cries', 'facepalm': 'covers the face with a hand', 'shiver': 'shivers', 'back': 'turns away', 'give': 'holds something out', 'hold': 'holds something', 'push': 'pushes', 'fight': 'fights', 'bow': 'bows', 'dig': 'digs'}


# ---------------------------------------------------------------- a whole film
def film(p: Path, sb, say=lambda i, n: None):
    """paints what is not painted yet -> {shot id: its entry for media/manifest.json}. Raises RuntimeError when the painter cannot work."""
    from . import toon
    t = sb['toon']; art = t['art']; cast = t['cast']; wide = bool(sb.get('wide')); out = p / 'media'; out.mkdir(exist_ok=True); FACES.mkdir(parents=True, exist_ok=True); have = read_json(out / 'manifest.json', {}); shots = [s for s in sb['shots'] if toon.is_toon(s)]; faces = {}; seen = {w['id'] for s in shots for w in s['scene'].get('who') or []}
    try:
        for c in cast:
            if c['id'] in seen:
                q = face_words(art, c); faces[c['id']] = f = FACES / f'{sha(q, STEPS)[:16]}.jpg'
                if not f.exists():
                    big = f.with_name(f.stem + '_big.jpg'); picture(q, big, (512, 768), seed=int(sha(c['id'], c['name'])[:6], 16)); run(['ffmpeg', '-v', 'error', '-y', '-i', big, '-vf', f'scale={SMALL[0]}:{SMALL[1]}:flags=lanczos', '-q:v', '2', f]); log(f'{c["name"]} has a face', 'assets')
        done = 0
        for n, s in enumerate(shots):
            q, ids = words(art, s['scene'], cast, n); key = sha(q, *(faces[i].stem for i in ids), SIZE[wide], STEPS)[:16]; f = out / f'{s["id"]}.jpg'; old = have.get(s['id']) or {}
            if old.get('key') != key or not f.exists():
                twin = next((x for x in have.values() if isinstance(x, dict) and x.get('key') == key and (p / x.get('file', '-')).is_file()), None)          # scenes were moved: their pictures move along
                if twin and p / twin['file'] != f:
                    shutil.copy(p / twin['file'], f)
                else:
                    picture(q, f, SIZE[wide], [faces[i] for i in ids], seed=int(key[:6], 16) % 10 ** 6)
                have[s['id']] = {'file': f'media/{s["id"]}.jpg', 'key': key, 'kind': 'painted', 'focus': [.5, .4]}; write_json(out / 'manifest.json', have)
            done += 1; say(done, len(shots))
    finally:
        stop()
    return have
