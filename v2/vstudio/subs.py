"""Subtitles for YouTube, sent with every upload: the words of the narrator in their own language, and an English translation, so that people from other
countries can follow and YouTube has the exact text instead of guessing it from the sound. Needs the permission for comments and captions; without it
nothing happens. A video never waits for its subtitles and never fails because of them."""
import datetime, json
from . import dub, llm, paths, story, vault
from .util import log, read_json, sha, write_json

CODE = {'hinglish': 'hi', 'hi': 'hi', 'gu': 'gu', 'en': 'en'}
FILE, A_DAY = paths.DATA / 'subs_sent.json', 8                       # YouTube allows a certain number of requests a day; the uploads come first


def wanted():
    from . import auto
    return auto.settings()['subtitles']


def srt(G, texts):
    """[(start, end)] with one text each -> pieces of at most nine words, each for as long as its share of the sentence."""
    out = []
    for g, t in zip(G, texts):
        w = t.split(); m = max(1, -(-len(w) // 9)); cuts = [round(i * len(w) / m) for i in range(m + 1)]; n = max(1, sum(map(len, w)) + len(w)); at = g['start']; end = max(g['end'], at + .6)
        for a, z in zip(cuts, cuts[1:]):
            if z > a:
                d = (end - g['start']) * (sum(map(len, w[a:z])) + z - a) / n; out.append((at, at + d, ' '.join(w[a:z]))); at += d
    return '\n'.join(f'{i + 1}\n{dub._clock(a)} --> {dub._clock(z)}\n{t}\n' for i, (a, z, t) in enumerate(out))


def tracks(p):
    """{language: srt}"""
    sb, tl = read_json(p / 'storyboard.json', {}), read_json(p / 'timeline.json', {}); lang = sb.get('language') or 'en'
    if not sb.get('shots') or not tl.get('shots') or not {s['id'] for s in sb['shots']} <= {t['id'] for t in tl['shots']}:
        return {}
    own = lang in ('hi', 'gu', 'hinglish'); G = dub.groups(sb, tl); said = dub.groups({**sb, 'shots': [{**s, 'line': s.get('speech') or s['line']} for s in sb['shots']]}, tl) if own else G
    out = {CODE.get(lang, 'en'): srt(said, [g['text'] for g in said])}
    if own:
        f = p / 'english.json'; k = sha([g['text'] for g in G])[:16]; d = read_json(f, {})
        try:
            if d.get('lines_k') != k:                                      # the same translation serves the English narrator (dub.py)
                L = dub.translate(sb, G); d = {**read_json(f, {}), 'lines': L, 'lines_k': k}; write_json(f, d)
            out['en'] = srt(G, d['lines'])
        except (llm.LLMError, ValueError, KeyError) as e:
            log(f'no English subtitles this time ({str(e)[:100]})', 'youtube', 'warn')
    return out


def send(p, vid):
    """-> the languages YouTube has now."""
    from . import publish
    day = datetime.date.today().isoformat(); n = read_json(FILE, {}); n = n if n.get('day') == day else {'day': day, 'n': 0}; done = []
    if not wanted() or 'comments' not in ((vault.info('youtube') or {}).get('rights') or []) or n['n'] >= A_DAY:
        return done
    try:
        for lang, text in tracks(p).items():
            meta = json.dumps({'snippet': {'videoId': vid, 'language': lang, 'name': '', 'isDraft': False}}); b = 'vs' + sha(text)[:24]
            body = f'--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{b}\r\nContent-Type: application/octet-stream\r\n\r\n{text}\r\n--{b}--\r\n'.encode()
            publish.call(publish.NET['yt_up'] + '/captions?uploadType=multipart&part=snippet', body, {'Authorization': 'Bearer ' + publish.token('youtube'), 'Content-Type': f'multipart/related; boundary={b}'}, 'POST')
            done.append(lang); n['n'] += 1; write_json(FILE, n)
        if done:
            log('subtitles sent: ' + ', '.join(done), 'youtube')
    except Exception as e:                                              # the video is online; that is what counts
        log(f'subtitles were not taken: {str(e)[:140]}', 'youtube', 'warn')
    return done
