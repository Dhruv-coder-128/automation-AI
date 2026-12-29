"""The first seconds. On YouTube half of all viewers of this channel swiped away at once, and the first picture was often a dark card. So every new film opens with
a bright photo of the thing itself over the whole screen, cut fast against other pictures of the same film (engine/runtime.js, opener), and it gets a second,
quite different opening: the same narrator speaks it in the same recording, and the user can choose it on the page of the video (swap).
sb['opening'] = {'cuts', 'way'}; sb['alt'] = {'k': how many first shots it replaces, 'shots': [...] with ids x01.., 'see', 'way', 'lines'}."""
import copy, re, shutil, subprocess
from . import ends, looks, options, paths, script
from .util import log, read_json, swap as move, write_json

WAYS = {'a': 'the worst moment, already happening', 'b': 'a sentence that contradicts itself', 'c': 'something from the viewer\'s own day', 'd': 'a small detail that cannot be explained', 'e': 'a decision nobody sane would make', 'f': 'something else'}
FIRST = {'photo'}                               # what may be the very first picture
BODY = {'photo', 'organ', 'body_scan', 'travel'}
DIM = {'meter', 'hidden', 'money', 'duel', 'choice', 'versus', 'habit', 'flow', 'diagram', 'depth', 'scale', 'blood', 'cells', 'neurons', 'organ_compare'}       # drawn on a dark ground: not in the first two shots
QUIET = {'versus', 'meter', 'hidden', 'money', 'duel', 'choice', 'chat', 'list', 'words', 'year', 'quote', 'document', 'news', 'cause', 'ratio', 'title'}      # little to see: never two in a row
DRAWN = ('machine', 'tale', 'cartoon', 'quiz')         # these have an opening of their own
NAME = 'opening_b.mp4'


def first_types(fmt):
    return BODY if fmt == 'body' else FIRST


def works(sb):
    return sb.get('engine') == 'scenes' and sb.get('format') not in DRAWN and not sb.get('film') and not sb.get('toon')


# ---------------------------------------------------------------- the pictures of the first seconds
def show(sb, see=''):
    """the first shot is a photo of the thing itself, the second is no dark card, and nowhere are two quiet cards next to each other. What the creator asked for stays."""
    S = sb.get('shots') or []; fmt = sb.get('format'); theirs = lambda s: sb.get('own') and s.get('visual')
    if not works(sb) or len(S) < 3:
        return sb
    def photo(s, wish=''):
        q = s.get('media_query') or wish
        if q:
            s['scene'], s['media_query'] = {'type': 'photo'}, q
        return bool(q)
    if S[0]['scene']['type'] not in first_types(fmt) and not theirs(S[0]):
        photo(S[0], sb.get('subject') or see)
    if S[1]['scene']['type'] in DIM | QUIET and not theirs(S[1]):
        photo(S[1])
    for a, b in zip(S, S[1:]):
        if a['scene']['type'] in QUIET and b['scene']['type'] in QUIET and not theirs(b) and not ends.is_card(b):
            photo(b, sb.get('subject'))
    sb['opening'] = {**(sb.get('opening') or {}), 'cuts': options.of(sb)['cuts'] and not theirs(S[0])}
    return sb


def light(f):
    """how bright a picture is, 0 to 255; None when it cannot be read."""
    try:
        b = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', 'scale=24:24', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, timeout=20).stdout; return round(sum(b) / len(b)) if b else None
    except (OSError, subprocess.SubprocessError):
        return None


def rescue(p, sb, have):
    """no photo for the first moment, not even a painted one: the best other picture of the subject opens the film instead of words on a dark ground."""
    from .render import main_pictures
    for s in heads(sb):
        if s['id'] in have or s['scene']['type'] != 'photo':
            continue
        L = [k for k in sorted(main_pictures(sb, have), key=lambda k: not k.startswith('front')) if not have[k].get('people') and have[k].get('file')]; L = [k for k in L if k not in {h['id'] for h in heads(sb)}] or L
        if L:
            m = have[L[0]]; f = p / 'media' / f'{s["id"]}.jpg'; shutil.copy(p / m['file'], f); have = {**have, s['id']: {**m, 'file': f'media/{f.name}'}}
    return lend(p, sb, have)


def lend(p, sb, have):
    """seconds 3 to 12, where most of the others leave: a shot whose photo was not found gets another real picture of the same subject instead of becoming a card with words. Every picture once."""
    if not works(sb) or not sb.get('opening') or not sb['shots'][0]['id'] in have:
        return have
    used = set()
    for s in [*sb['shots'][1:5], *((sb.get('alt') or {}).get('shots') or [])[1:]]:
        if s['id'] in have or s['scene']['type'] not in ('photo', 'portrait') or sb.get('own') and s.get('visual'):
            continue
        k = next((k for k in cuts(sb, have, 9) if k.startswith('front') and k not in used), None)
        if k:
            used.add(k); m = have[k]; f = p / 'media' / f'{s["id"]}{(p / m["file"]).suffix}'; shutil.copy(p / m['file'], f); s['scene'] = {'type': 'photo'}; have = {**have, s['id']: {**m, 'file': f'media/{f.name}', 'lent': True}}
    return have


def heads(sb):
    """the first shot, and the first shot of the other opening."""
    return [*sb['shots'][:1], *((sb.get('alt') or {}).get('shots') or [])[:1]] if works(sb) and sb.get('opening') else []


def cuts(sb, media, most=2):
    """the ids of up to two other pictures that flash up in the first seconds: they show the same subject, are bright, nobody's face and nothing from the ending.
    A picture of something else would only puzzle: the opener then jumps between crops of its own photo."""
    S = sb['shots']; media = media or {}; first = media.get(S[0]['id'], {}); n = len(S); near = {s['id']: i for i, s in enumerate(S)}; seen = {first.get('url') or first.get('file'), *(m.get('url') for m in media.values() if m.get('lent'))}; out = []
    W = lambda *t: {re.sub(r's$', '', w) for x in t for w in re.findall(r'[^\W\d_]{4,}', str(x or '').lower())} - {'photo', 'picture', 'image', 'close', 'with', 'from', 'that', 'this', 'inside', 'history', 'indian', 'india', 'people', 'person', 'hand', 'their', 'about', 'when', 'what'}
    topic = W(sb.get('subject'), sb.get('title'), sb.get('yt_title'), S[0].get('media_query'), first.get('query')); ask = lambda k: W(media[k].get('query'), S[near[k]].get('media_query') if k in near else '')
    ok = lambda k, m: k != S[0]['id'] and (k.startswith('front') or k in near and 0 < near[k] < n * .7 and S[near[k]]['scene']['type'] not in ('portrait', 'clip')) and not m.get('people') and (m.get('light') or 128) >= 55 and topic & ask(k)
    for k in sorted((k for k, m in media.items() if m.get('file') and ok(k, m)), key=lambda k: (near.get(k, 99) < 4, -len(topic & ask(k)), not k.startswith('front'), near.get(k, 0))):
        key = media[k].get('url') or media[k]['file']
        if key not in seen:
            seen.add(key); out.append(k)
    return out[:most]


def drawn(sb, media):
    """what the renderer needs to know about the first shot, {} for films from before."""
    s = sb['shots'][0]; o = sb.get('opening')
    if not o or not works(sb) or s['scene'].get('type') != 'photo' or s['id'] not in (media or {}):
        return {}
    b = media[s['id']].get('light') or 110; return {'full': True, 'cut': cuts(sb, media) if o.get('cuts') else [], 'lift': round(min(1.7, max(1.0, 92 / max(b, 20))), 2)}


# ---------------------------------------------------------------- the other opening
def wanted(req):
    """only where somebody looks at the video before it goes online, and never for the user's own words."""
    from . import auto
    return options.of(req)['two'] and not req.get('script') and req.get('format') not in DRAWN and not (req.get('auto') and auto.settings()['mode'] == 'full')


def plan(meta, texts, req):
    """after the story is cut into lines -> (its lines, what split needs). ([], None) when there is no other opening."""
    a = meta.pop('alt', None); words = lambda t: script.words(t)
    if not a or not wanted(req):
        return [], None
    now = words(' '.join(a['now'])); n = 0
    for k, t in enumerate(texts[:8]):
        n += len(words(t))
        if n == len(now) and words(' '.join(texts[:k + 1])) == now:
            return script.lines(' '.join(a['lines']), 5, 14), {'k': k + 1, **{x: a[x] for x in ('see', 'way', 'lines', 'now')}}
        if n > len(now):
            break
    return [], None


def split(sb, n, a):
    """takes the last n shots, which were planned together with the others, out of the film again."""
    sb.pop('alt', None)
    if not n or not a:
        return sb
    L = sb['shots'][-n:]; sb['shots'] = sb['shots'][:-n]
    for i, s in enumerate(L):
        s['id'] = f'x{i + 1:02d}'; s['transition'] = 'cut'
        if s['scene']['type'] in DIM | QUIET and (s.get('media_query') or not i):
            s['scene'], s['media_query'] = {'type': 'photo'}, s.get('media_query') or a['see']
    if L[0]['scene']['type'] not in first_types(sb.get('format')):
        L[0].update(scene={'type': 'photo'}, media_query=L[0].get('media_query') or a['see'])
    sb['alt'] = {**a, 'shots': L, 'said': [s['line'] for s in sb['shots'][:a['k']]]}; return sb


def sure(sb):
    """the other opening only fits as long as the first lines are the ones it was written against."""
    a = sb.get('alt')
    if a and [s['line'] for s in sb['shots'][:a['k']]] != a['said']:
        sb.pop('alt')
    return sb


def both(sb):
    """the film and, behind it, the shots of the other opening: for the voice and for the search for pictures."""
    a = sure(sb).get('alt') if works(sb) else None; return {**sb, 'shots': [*sb['shots'], *a['shots']]} if a else sb


def stage(sb):
    """the scenes of the other opening get animations the film does not show."""
    a = sb.get('alt')
    if a:
        looks.cast({**sb, 'shots': a['shots']}, {(s['scene'].get('type'), s['scene'].get('v')): 9 for s in sb['shots'] if s.get('scene')})
    return sb


def swapped(sb):
    """-> (the film with the other opening, {old id: new id}). The one it had becomes the other one, so the choice can be taken back."""
    sb = copy.deepcopy(sb); a = sb['alt']; k = a['k']; old, rest = sb['shots'][:k], sb['shots'][k:]; new = [*a['shots'], *rest]; d = len(a['shots']) - k
    ids = {s['id']: f's{i + 1:02d}' for i, s in enumerate(new)} | {s['id']: f'x{i + 1:02d}' for i, s in enumerate(old)}
    for s in [*new, *old]:
        s['id'] = ids[s['id']]
    for c in sb.get('chapters') or []:
        c['shot'] += d if c['shot'] >= k else 0
    for x in (sb.get('art') or {}).get('sections') or []:
        x['from'] += d if x['from'] >= k else 0
    o = sb.get('opening') or {}
    sb.update(shots=new, see=a['see'], opening={**o, 'way': a['way'], 'word': 1 - int(o.get('word') or 0)}, alt={'k': len(a['shots']), 'see': sb.get('see', ''), 'way': o.get('way', ''), 'lines': a['now'], 'now': a['lines'], 'shots': old, 'said': [s['line'] for s in a['shots']]}); return sb, ids


def renumber(p, ids):
    """lines were added, removed or exchanged: the photos and hand-made scenes of the others move along with them. ids: {old id: new id}."""
    if all(a == b for a, b in ids.items()) and ids:
        return
    f = p / 'media' / 'manifest.json'; man = read_json(f)
    if man:
        shot = re.compile(r'[sx]\d{2,3}$'); new = {k: v for k, v in man.items() if not shot.match(k) or k[0] == 'x' and k not in ids}; moves = []
        for a, m in man.items():
            if shot.match(a) and a in ids and m.get('file') and (p / m['file']).exists():
                src = p / m['file']; dst = src.with_name(ids[a] + src.suffix); tmp = src.with_name(f'move_{ids[a]}{src.suffix}')
                shutil.copy(src, tmp); moves.append((tmp, dst)); new[ids[a]] = {**m, 'file': dst.relative_to(p).as_posix()}
                if m.get('clip') and (p / m['clip']).exists():
                    film = p / m['clip']; tmp = film.with_name(f'move_{ids[a]}.mp4'); shutil.copy(film, tmp); moves.append((tmp, film.with_name(ids[a] + '.mp4'))); new[ids[a]]['clip'] = f'media/{ids[a]}.mp4'
        for tmp, dst in moves:
            move(tmp, dst)
        write_json(f, new)
    old = {a: (p / 'scene' / f'shot_{a}.js') for a in ids}; code = {ids[a]: g.read_text(encoding='utf-8') for a, g in old.items() if g.exists()}
    for g in (p / 'scene').glob('shot_*.js'):
        g.unlink()
    for b, t in code.items():
        (p / 'scene' / f'shot_{b}.js').write_text(t, encoding='utf-8')


def swap(p):
    """the user wants the other opening: words, voice and pictures are there already, only the first shots are drawn again (the caller starts the build)."""
    from . import publish, voice
    sb = sure(read_json(p / 'storyboard.json', {}))
    if not sb.get('alt'):
        raise ValueError('this video has only one opening')
    if any(v.get('state') == 'live' for v in publish.posted(p).values()):
        raise ValueError('this video is online already: its opening can no longer be exchanged')
    sb, ids = swapped(sb); W = read_json(p / 'words.json', {}); W = {ids.get(k, k): v for k, v in W.items()}
    if W.get('_voice'):
        W['_take'] = voice.take_key(both(sb), W['_voice'])
    renumber(p, ids); write_json(p / 'storyboard.json', sb); write_json(p / 'words.json', W); (p / 'qa.json').unlink(missing_ok=True); (p / NAME).unlink(missing_ok=True)
    if done := read_json(p / 'final.json'):
        write_json(p / 'final.json', {**done, 'stale': True})
    return sb


def preview(p, sb, style):
    """a small film of the other opening, so that both can be watched. Never stops a video that is finished."""
    from . import render, voice
    out = p / NAME; out.unlink(missing_ok=True); a = sure(sb).get('alt') if works(sb) else None; W = read_json(p / 'words.json', {})
    if not a or any(s['id'] not in W for s in a['shots']):
        return None
    try:
        log('drawing the other opening', 'render', pct=96); man = read_json(p / 'media' / 'manifest.json', {}); b, ids = swapped(sb); n = len(a['shots']); b = {**b, 'shots': b['shots'][:max(n, round(len(b['shots']) * .7))]}; words = {ids.get(k, k): v for k, v in W.items()}; pics = {ids.get(k, k): {x: y for x, y in v.items() if x != 'clip'} for k, v in man.items()}
        tl = voice.timeline(b, words); data = render.page_data(p, b, tl, style, None, pics); data.update(shots=data['shots'][:n], names=''); files = render.render_shots(p, data)
        if any(not f.exists() for f in files):
            return None
        end = tl['shots'][n - 1]['start'] + tl['shots'][n - 1]['dur']; tl = {**tl, 'shots': tl['shots'][:n], 'duration': end}; b = {**b, 'shots': b['shots'][:n], 'chapters': []}
        render.assemble(p, files, render.mix_audio(p, b, tl, style, out=p / 'audio' / 'mix_b.wav'), tl, None, out=out)
        for f in files:
            f.unlink(missing_ok=True)
        return out
    except Exception as e:
        log(f'the other opening could not be drawn ({str(e)[:140]})', 'render', 'warn'); return None
    finally:
        (p / 'audio' / 'mix_b.wav').unlink(missing_ok=True)


def about(p, sb):
    """for the page of the video."""
    from . import publish
    a = (sb or {}).get('alt')
    if not a or not (p / NAME).exists():
        return None
    return {'now': ' '.join(a['now']), 'other': ' '.join(a['lines']), 'file': NAME, 'online': any(v.get('state') == 'live' for v in publish.posted(p).values())}
