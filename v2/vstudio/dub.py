"""The film once more with an English narrator, for viewers from other countries. The result is a sound file of exactly the same length
(voice, the same music and effects) and subtitles, for YouTube Studio > Languages. YouTube dubs Hindi into English by itself when
"Automatic dubbing" is on; it does not know Gujarati (support.google.com/youtube/answer/15569972), and an own track sounds better."""
import re, shutil, wave
from pathlib import Path
from . import llm, paths, render, schema, styles, voice
from .util import log, media_duration, read_json, run, sha, write_json

NAME, SUBS = 'english_audio.mp3', 'english_subtitles.srt'
PACE = 2.75                          # words a second an English narrator says without hurry


def groups(sb, tl):
    """sentences with the time the film has for them: a sentence may run over several scenes, and English needs its own word order."""
    out, cur = [], None; times = {t['id']: t for t in tl['shots']}
    for s in sb['shots']:
        t = times[s['id']]
        if cur is None:
            cur = {'start': t['start'] + t['lead'], 'text': []}
        cur['text'].append(s['line'].strip()); end = t['start'] + t['dur']
        if re.search(r'[.!?।…]["\'”’)]*$', s['line'].strip()) and end - cur['start'] >= 1.6 or end - cur['start'] > 14:
            out.append({**cur, 'end': end, 'text': ' '.join(cur['text'])}); cur = None
    if cur:
        out.append({**cur, 'end': tl['duration'], 'text': ' '.join(cur['text'])})
    out[-1]['end'] = tl['duration'] - .25; return out


def translate(sb, G):
    rows = '\n'.join(f'{i + 1}. [at most {max(3, int((g["end"] - g["start"]) * PACE))} words] {g["text"]}' for i, g in enumerate(G))
    def ok(d):
        L = [schema.clean(x, 600) for x in d.get('lines') or []]
        if len(L) != len(G) or not all(len(x) > 1 for x in L):
            raise ValueError(f'lines must have exactly {len(G)} entries')
        long = [i + 1 for i, (x, g) in enumerate(zip(L, G)) if len(x.split()) > max(4, (g['end'] - g['start']) * PACE * 1.25)]
        if long:
            raise ValueError(f'lines {long[:8]} are too long for their time; say them in fewer words')
        return L
    return llm.complete_json(f'''Translate the narration of this video for an English narrator. Natural spoken English of a good documentary, one flowing story, same facts, names, numbers and the same surprise; nothing added. Each numbered sentence gets exactly one entry in the same order and keeps to its word limit, because it is spoken over the same pictures. Write every number in digits and round long decimals (8,849 meters, 6.4 billion dollars); explain an Indian word in passing when a foreigner would not know it (crore = ten million).
TITLE: {sb.get("yt_title") or sb.get("title")}
{rows}

Return ONLY JSON: {{"lines": ["...", "..."]}}''', ok, stage='english')


def place(G, durs, total):
    """(start, tempo) for each sentence: at its own pictures; a longer one is spoken a little faster, and the next one waits for it."""
    out, free = [], 0.0
    for i, (g, d) in enumerate(zip(G, durs)):
        at = max(g['start'], free); room = max(.4, (g['end'] if i < len(G) - 1 else total - .15) - at); k = min(1.24, max(1.0, d / room)); out.append((round(at, 3), round(k, 4))); free = at + d / k + .05
    return out


def _clock(t):
    ms = round(t * 1000); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def make(p: Path):
    sb, tl = read_json(p / 'storyboard.json'), read_json(p / 'timeline.json')
    if not sb or not tl or not paths.final(p).exists():
        raise ValueError('make the video first')
    if sb.get('language', 'en') == 'en':
        raise ValueError('this video is in English already')
    G = groups(sb, tl); k = sha([g['text'] for g in G])[:16]; f = p / 'english.json'; have = read_json(f, {})
    if have.get('lines_k') != k:
        log('writing the narration in English', 'english', pct=5); have = {**have, 'lines': translate(sb, G), 'lines_k': k}; write_json(f, {**read_json(f, {}), **have})
    d = p / 'english'; d.mkdir(exist_ok=True); shots = [{'id': f's{i + 1:02d}', 'line': x} for i, x in enumerate(have['lines'])]
    write_json(d / 'request.json', {'script': 'english', 'length': None, 'wide': True}); art = {a: b for a, b in (sb.get('art') or {}).items() if a in ('narrator', 'tone')}
    log('recording the English narrator', 'english', pct=25); w = voice.synth(d, {'title': sb['title'], 'language': 'en', 'engine': 'scenes', 'format': sb.get('format'), 'art': art, 'shots': shots}, voice.BEST if str(read_json(p / 'words.json', {}).get('_model')) not in voice_gemini.AT_HOME else 'home:auto')
    durs = [w[s['id']]['dur'] for s in shots]; at = place(G, durs, tl['duration']); tracks, subs = [], []
    for s, (t, x), n in zip(shots, at, durs):
        src = d / 'audio' / w[s['id']]['wav']
        if x > 1.005:
            fast = src.with_suffix('.x.wav'); run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', f'atempo={x}', '-ar', '24000', '-ac', '1', fast]); src = fast
        tracks.append({'wav': str(src.resolve()), 'at': t}); words = w[s['id']]['words']
        m = -(-len(words) // 8); cuts = [round(j * len(words) / m) for j in range(m + 1)]          # even pieces of at most eight words
        for a, z in zip(cuts, cuts[1:]):
            c = words[a:z]; subs.append((t + c[0][1] / x, t + max(c[-1][2], c[0][1] + .3) / x, ' '.join(q[0] for q in c)))
    log('mixing it with the music of the film', 'english', pct=80); mix = render.mix_audio(p, sb, tl, styles.load(sb['style']), tracks, d / 'mix.wav')
    run(['ffmpeg', '-v', 'error', '-y', '-i', mix, '-af', render._loudnorm(mix), '-t', f'{tl["duration"]:.3f}', '-c:a', 'libmp3lame', '-b:a', '192k', p / NAME])
    (p / SUBS).write_text('\n'.join(f'{i + 1}\n{_clock(a)} --> {_clock(min(z, subs[i + 1][0]) if i + 1 < len(subs) else z)}\n{t}\n' for i, (a, z, t) in enumerate(subs)), encoding='utf-8')
    late = max([t - g['start'] for (t, _), g in zip(at, G)] or [0]); end = at[-1][0] + durs[-1] / at[-1][1]
    if late > 1.5 or end > tl['duration'] + .2:
        log(f'the English voice runs up to {max(late, end - tl["duration"]):.1f}s behind the pictures', 'english', 'warn')
    write_json(f, {**read_json(f, {}), 'audio': NAME, 'final': paths.final(p).stat().st_mtime, 'voice': w.get('_voice', ''), 'late': round(late, 2), 'dur': round(media_duration(p / NAME), 2)}); shutil.rmtree(d, ignore_errors=True)
    log(f'the English voice is ready: {NAME}', 'english', pct=100); return read_json(f)


def about(p: Path):
    d = read_json(p / 'english.json', {}); f = p / NAME; v = paths.final(p)
    return {'can': (read_json(p / 'storyboard.json', {}).get('language') or 'en') != 'en', 'file': NAME if f.exists() else '', 'subs': SUBS if (p / SUBS).exists() else '', 'old': bool(f.exists() and v.exists() and abs(v.stat().st_mtime - d.get('final', 0)) > 2)}
