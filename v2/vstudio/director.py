"""Director agent: one request -> retention-structured, shot-by-shot storyboard.json."""
import random, re
from . import llm, schema, styles, formats
from .util import log

LANGS = {'en': ('English', 2.7), 'hi': ('Hindi written in Devanagari script', 2.75), 'gu': ('Gujarati written in Gujarati script', 2.1),
         'hinglish': ('Hinglish: casual spoken Hindi written in Latin letters, the way Indian Reels captions are typed', 2.75)}


class NeedsProvider(RuntimeError):
    pass


def prompt_for(req, style, avoid):
    lang, wps = LANGS.get(req['language'], LANGS['en'])
    secs = req['length']; words = int(secs * wps); shots = max(6, round(secs / 4.2))
    geo = ('\n"geo": {"highlight": ["Country names exactly as in Natural Earth, e.g. India"], "focus": {"lat": 0, "lon": 0, "span": 30}},   // map centre + width in degrees' if style.get('geo') else '')
    script = {'gu': 'Gujarati', 'hi': 'Devanagari', 'hinglish': 'Devanagari'}.get(req['language'])
    native = 'Gujarati' if req['language'] == 'gu' else 'Hindi'
    speech_rule = speech_field = ''
    if script:
        speech_rule = f'''
VOICE TEXT (critical, it is sent to a text-to-speech engine and read as ONE continuous take): every shot also has "speech" = exactly what the narrator says. Same meaning and word order as "line".
- {native} words in {script} script. English words that Indians say in English (body, stomach, liver, phone, insulin, bridge, missile, company) stay in normal English spelling in Latin letters: the voice pronounces them correctly that way. NEVER transliterate English into {script} script.
- Spell numbers out in {native} words (no digits), expand units and symbols (kilometre, percent, rupees, dollars).
- Keep "?" on every question and "!" on surprises; commas where a speaker breathes. No emoji, no quotes, no brackets.
- Sound like a top Indian YouTube narrator talking to a friend: everyday spoken words (par/lekin, pet, dil, dimaag), never bookish or shuddh words (kintu, udar, hriday, mastishk), never word-for-word translation from English. Lines must flow into each other as one story, not a list of facts.
'''
        speech_field = f'\n  "speech": "narrator text in {script} script for the voice engine",'
    fmt = req.get('format') or formats.format_for_style(style['id'])
    fmt_guide = formats.guide(fmt)
    return f'''You are an elite short-form video director. Write the script and shot list for ONE vertical video.

REQUEST: {req['idea']}
STYLE: {style['name']} ({style['dimension']})
STYLE DIRECTION:
{style['prompt']}
{fmt_guide}

NARRATION LANGUAGE: {lang}. Total about {words} words ({secs} seconds). About {shots} shots, one narration line per shot: one or two spoken sentences, 8 to 22 words.
All on-screen text and narration in that language; every other field in English.{speech_rule}

THIS IS A STORY, NOT A LIST OF FACTS (most important rule).
First plan it in "story": who or what the story is about, what they want or what is at stake, what goes wrong, the turning point, and how it ends. Then tell it shot by shot like a great storyteller talking to one friend:
1. Hook (shot 1): a clear, gripping question or bold claim a stranger understands instantly. Plain words, correct grammar, no riddles.
2. Setup: put the viewer in the moment: who, where, when, and why it matters to THEM.
3. Rising tension: every line causes the next (so, but, then, that is when...). Each line adds a new step or raises the stakes. Never two lines that could swap places.
4. Turn: a twist or reveal around 65-75% of the way that changes how we see everything before it.
5. Payoff: a satisfying ending that answers the hook, plus one line that makes people comment or share.
Lines connect with spoken connectors (aur phir, lekin, tabhi, isiliye / so, but, then) so the narration flows as one continuous story when read aloud.
Change set, camera distance or visual idea every shot.
SOUND: voice and music carry the video. "sfx" is [] on almost every shot; only the hook, the twist and the payoff may get ONE cue (boom, impact, riser, heartbeat or ding). Never pop, click or glitch.
VISUALS: one clear, beautiful idea per shot that a viewer understands in half a second. Big subject, clean background, at most one label or one number on screen. Never stack cards, diagrams and pictures on top of each other.
Facts, names, dates and numbers must be accurate. If unsure, do not state them. Invent fresh, specific character names and details.
{('Recently made videos, do NOT repeat their plot or title: ' + "; ".join(avoid)) if avoid else ''}
Variation seed: {random.randrange(10**9)}

Return ONLY this JSON:
{{
"story": {{"subject": "...", "stakes": "...", "conflict": "...", "turn": "...", "ending": "..."}},
"title": "...", "yt_title": "...", "description": "...", "tags": ["..."], "music": "one of {"|".join(schema.MOODS)}",{geo}
"cast": [{{"id": "short_lowercase_id", "name": "...", "role": "...", "look": {{"shirt": "#hex", "pants": "#hex", "hair": "spiky|swoop|bob|curly|long|bun|bald", "hairColor": "#hex", "jacket": false, "glasses": false, "hat": false}}}}],
"shots": [{{
  "line": "narration spoken during this shot (also shown as the caption)",{speech_field}
  "set": "short location name",
  "visual": "exactly what we SEE: subjects, objects, what moves and changes, composition. Concrete and buildable from simple 3D/2D shapes",
  "lighting": "day|golden|sunset|night|overcast|storm|indoor|studio|neon|dawn",
  "camera": "distance and movement",
  "blocking": "where each character stands and what they do",
  "held_props": ["..."], "custom_props": ["objects the story needs that must be built"],
  "actions": ["beat 1", "beat 2"], "hud": ["on-screen numbers or labels, only when useful"],
  "caption_mode": "{style['captions']['mode']}", "highlight": ["1-2 key words copied from the line"],
  "sfx": [{{"name": "{"|".join(schema.SFX)}", "at": 0.0}}], "transition": "cut|flash|fade|whip|zoom",
  "media_query": "{'2-5 words naming the real subject of this line as an encyclopedia would (Bahadur Shah Zafar / Red Fort Delhi / Siege of Delhi 1857); no words like photo, painting, close up' if style.get('media') else ''}"
}}]
}}
Cast: 0 to 4 recurring characters (none for pure infrastructure/map videos).'''


def _finish(raw, req, style):
    sb = schema.normalize(raw, style['id'], req['language'], style['captions']['mode'])
    sb['format'], sb['engine'] = req.get('format') or '', 'custom'
    g = raw.get('geo')
    if style.get('geo') and isinstance(g, dict):
        f = g.get('focus') or {}
        sb['geo'] = {'highlight': [schema.clean(x, 40) for x in g.get('highlight', [])][:6],
                     'focus': {'lat': float(f.get('lat', 22)), 'lon': float(f.get('lon', 79)), 'span': min(160, max(8, float(f.get('span', 40))))}}
    return sb


def template(req, style):
    """Explicit offline mode: uses the user's own sentences as the script. Never pretends to be AI writing."""
    parts = [p.strip() for p in re.split(r'(?<=[.!?।])\s+|\n+', req['idea']) if len(p.split()) >= 2]
    if len(parts) < 3:
        raise NeedsProvider('Offline template mode needs your own script (at least 3 sentences). Type the script in the idea box, or pick an AI provider.')
    sets = ['street', 'park', 'office', 'city', 'bedroom', 'classroom', 'night street', 'shop']
    raw = {'title': ' '.join(parts[0].split()[:7]), 'shots': [{'line': p, 'set': sets[i % len(sets)], 'visual': p} for i, p in enumerate(parts)],
           'cast': [{'id': 'hero'}], 'music': 'cinematic'}
    return _finish(raw, req, style)


def write(req, avoid=()):
    style = styles.load(req['style'])
    if llm.provider_name() == 'offline':
        if not req.get('allow_template'):
            raise NeedsProvider('No AI provider selected. Pick one in Settings, or confirm "offline template" to use your own text as the script.')
        return template(req, style)
    log(f'writing storyboard with {llm.provider_name()}', 'plan')

    def validate(data):
        sb = _finish(data, req, style)
        if len(sb['shots']) < max(5, round(req['length'] / 6)):
            raise ValueError(f'only {len(sb["shots"])} shots; need more for {req["length"]}s')
        n, want = sum(len(s['line'].split()) for s in sb['shots']), min(req['length'], 171) * LANGS.get(req['language'], LANGS['en'])[1]
        if not want * .88 <= n <= want * 1.15:
            raise ValueError(f'the narration has {n} words; {req["length"]} seconds need {round(want * .95)} to {round(want * 1.05)}')
        return sb
    return llm.complete_json(prompt_for(req, style, list(avoid)), validate, stage='plan')


def rewrite_line(sb, shot_id, note=''):
    shot = next(s for s in sb['shots'] if s['id'] == shot_id)
    lang = LANGS.get(sb['language'], LANGS['en'])[0]
    script = '\n'.join(f'{s["id"]}: {s["line"]}' for s in sb['shots'])
    sp = ('' if sb['language'] == 'en' else ' Also return "speech": the same sentence written in ' + ('Gujarati' if sb['language'] == 'gu' else 'Devanagari') + ' script (English words stay in English letters, numbers spelled out, keep ? on questions), for the voice.')
    out = llm.complete_json(f'Script of a short video:\n{script}\n\nRewrite ONLY line {shot_id} in {lang}, punchier, same meaning and similar length. {note}{sp}\nReturn JSON {{"line": "...", "speech": "..."}}', stage='plan', fast=True)
    shot['line'] = schema.clean(out['line'], 300)
    if sb['language'] != 'en' and out.get('speech'):
        shot['speech'] = schema.clean(out['speech'], 500)
    return schema.validate(sb)
