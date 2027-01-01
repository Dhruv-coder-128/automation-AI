"""The beginning and the end of a film: a long film gets a short title card after its opening (the first sentences stay in front, because they hold
the viewer), and every film ends with the card of the channel. Both are ordinary shots with a spoken sentence, so voice, subtitles, timing,
checks and the script page treat them like all others; the pictures are engine/kit/variants_brand.js. Only new storyboards get them:
a video that was made without them is never changed.

A Short ends differently since January 2027. The channel's own numbers: with the card (4 seconds, one more sentence) half of those who were still watching left
at once and hardly anybody saw the Short twice; Shorts without it kept them, and were played again. So the channel now signs on the picture of the last
sentence (cta.py: logo, button, next part), and the last word runs into the first picture: sb['loop'] = {'ask': words or ''}. The card is still a choice
(option "ending").
"""
import random, re, time
from . import cta, looks, script, options
from .util import log

TYPES = ('intro', 'outro')
PRESS = 1.35                         # seconds into the outro when its button is pressed (PRESS in variants_brand.js)
HOLD = {True: 10.0, False: 2.4}      # shortest outro: YouTube's end screen can lie over the last 5 to 20 seconds of a film; a Short ends at once
SECONDS = {True: 9.0, False: 3.0}    # what the spoken sentences take from the wanted length
SPOKEN = {'katha scope': {'hi': 'कथा स्कोप', 'gu': 'કથા સ્કોપ'}}         # names the narrator should read in the letters of the language

# (shown, spoken when the narration has other letters)
INTRO = {
    'en': [('This is {n}. Let us start at the very beginning.',), ('You are watching {n}. Here is the whole story.',), ('Welcome to {n}. Now, step by step.',), ('This is {n}, and this is how it really happened.',)],
    'hinglish': [('Aap dekh rahe hain {n}. Chaliye, shuru se samajhte hain.', 'आप देख रहे हैं {n}। चलिए, शुरू से समझते हैं।'), ('Yeh hai {n}. Ab poori kahani suniye.', 'यह है {n}। अब पूरी कहानी सुनिए।'),
                 ('{n} mein aapka swagat hai. Chaliye, ek ek karke dekhte hain.', '{n} में आपका स्वागत है। चलिए, एक-एक करके देखते हैं।'), ('Yeh hai {n}, aur yeh hai iski asli kahani.', 'यह है {n}, और यह है इसकी असली कहानी।')],
    'hi': [('आप देख रहे हैं {n}। चलिए, शुरू से समझते हैं।',), ('यह है {n}। अब पूरी कहानी सुनिए।',), ('{n} में आपका स्वागत है। चलिए, एक-एक करके देखते हैं।',), ('यह है {n}, और यह है इसकी असली कहानी।',)],
    'gu': [('તમે જોઈ રહ્યા છો {n}. ચાલો, શરૂઆતથી સમજીએ.',), ('આ છે {n}. હવે આખી વાત સાંભળો.',), ('{n} માં તમારું સ્વાગત છે. ચાલો, એક પછી એક જોઈએ.',), ('આ છે {n}, અને આ છે આની સાચી વાત.',)]}
SHORT = {
    'en': [('Subscribe to {n} for the next story.',), ('More like this, only on {n}. Subscribe.',), ('Want the next one? Subscribe to {n}.',), ('Follow {n}. The next one is even better to know.',)][:3],
    'hinglish': [('Aisi aur kahaniyon ke liye, {n} ko subscribe karein.', 'ऐसी और कहानियों के लिए, {n} को सब्सक्राइब करें।'), ('Agli kahani miss na ho, {n} ko subscribe karein.', 'अगली कहानी मिस ना हो, {n} को सब्सक्राइब करें।'), ('Kuch naya seekha? {n} ko subscribe karein.', 'कुछ नया सीखा? {n} को सब्सक्राइब करें।')],
    'hi': [('ऐसी और कहानियों के लिए, {n} को सब्सक्राइब करें।',), ('अगली कहानी छूट न जाए, {n} को सब्सक्राइब करें।',), ('कुछ नया सीखा? {n} को सब्सक्राइब करें।',)],
    'gu': [('આવી વધુ વાતો માટે, {n} ને સબ્સ્ક્રાઇબ કરો.',), ('આગળની વાત ચૂકી ન જાઓ, {n} ને સબ્સ્ક્રાઇબ કરો.',), ('કંઈક નવું જાણ્યું? {n} ને સબ્સ્ક્રાઇબ કરો.',)]}
LONG = {
    'en': [('If you liked this story, subscribe to {n}. The next one is waiting for you right here.',), ('Tell me in the comments what surprised you most, subscribe to {n}, and watch this one next.',), ('That was the whole story. Subscribe to {n}, and I will see you in the next one.',)],
    'hinglish': [('Kahani pasand aayi ho, toh {n} ko subscribe kar lijiye. Agli kahani yahin aapka intezaar kar rahi hai.', 'कहानी पसंद आई हो, तो {n} को सब्सक्राइब कर लीजिए। अगली कहानी यहीं आपका इंतज़ार कर रही है।'),
                 ('Aapko sabse zyada kis baat ne chaunkaya? Comment mein bataiye, aur {n} ko subscribe kar lijiye.', 'आपको सबसे ज़्यादा किस बात ने चौंकाया? कमेंट में बताइए, और {n} को सब्सक्राइब कर लीजिए।'), ('Toh yeh thi poori kahani. {n} ko subscribe karein, milte hain agli kahani mein.', 'तो यह थी पूरी कहानी। {n} को सब्सक्राइब करें, मिलते हैं अगली कहानी में।')],
    'hi': [('कहानी पसंद आई हो, तो {n} को सब्सक्राइब कर लीजिए। अगली कहानी यहीं आपका इंतज़ार कर रही है।',), ('आपको सबसे ज़्यादा किस बात ने चौंकाया? कमेंट में बताइए, और {n} को सब्सक्राइब कर लीजिए।',), ('तो यह थी पूरी कहानी। {n} को सब्सक्राइब करें, मिलते हैं अगली कहानी में।',)],
    'gu': [('વાત ગમી હોય, તો {n} ને સબ્સ્ક્રાઇબ કરી લો. આગળની વાત અહીં જ તમારી રાહ જોઈ રહી છે.',), ('તમને સૌથી વધુ કઈ વાતે ચોંકાવ્યા? કમેન્ટમાં લખો, અને {n} ને સબ્સ્ક્રાઇબ કરી લો.',), ('તો આ હતી આખી વાત. {n} ને સબ્સ્ક્રાઇબ કરો, મળીએ આગળની વાતમાં.',)]}
ALSO = {        # a Short ends with the title of another video that is really on the channel: an open question pulls more than "subscribe" alone
    'en': [('This one is on the channel too. Subscribe to {n}.',)], 'hinglish': [('Ab yeh bhi dekhiye, aur {n} ko subscribe karein.', 'अब यह भी देखिए, और {n} को सब्सक्राइब करें।')],
    'hi': [('अब यह भी देखिए, और {n} को सब्सक्राइब करें।',)], 'gu': [('હવે આ પણ જુઓ, અને {n} ને સબ્સ્ક્રાઇબ કરો.',)]}
OVER = {'en': 'Also on the channel', 'hinglish': 'Channel par yeh bhi hai', 'hi': 'चैनल पर यह भी है', 'gu': 'ચેનલ પર આ પણ છે'}
NEXT = {'en': 'Watch this next', 'hinglish': 'Ab yeh dekhiye', 'hi': 'अब यह देखिए', 'gu': 'હવે આ જુઓ'}
PART = {'en': 'Part {k} on the channel', 'hinglish': 'Part {k} channel par', 'hi': 'भाग {k} चैनल पर', 'gu': 'ભાગ {k} ચેનલ પર'}
ASKS = re.compile(r'subscrib|सब्सक्राइब|સબ્સ્ક્રાઇબ|follow (us|me|for|the)|फ़?ॉलो|ફોલો', re.I)


def is_card(s):
    """scenes that are drawn over the whole frame and never exchanged for another: the channel's cards and the questions of a quiz."""
    return (s.get('scene') or {}).get('type') in (*TYPES, 'quiz', 'decide')


def wanted():
    """(is the switch on, name of the channel)"""
    name = cta.channel()[0]; return bool(name) and cta.wanted()['ends'], name


def seconds(req):
    """how much of the wanted length the cards will take."""
    return (SECONDS[bool(req.get('wide'))] if wanted()[0] and options.of(req)['ends'] and not req.get('script') and (req.get('wide') or options.of(req)['ending'] == 'card') else 0) + (4.5 if (req.get('series') or {}).get('teaser') else 0)      # the question of the next part


def _shot(kind, pair, name, lang, params, rng):
    said = SPOKEN.get(name.lower(), {}).get({'hinglish': 'hi'}.get(lang, lang), name); line = pair[0].format(n=name); say = pair[-1].format(n=said)
    return {'id': '', 'line': line, 'set': 'main', 'visual': line, 'lighting': 'day', 'camera': 'slow push in', 'blocking': '', 'held_props': [], 'custom_props': [], 'actions': [], 'hud': [], 'caption_mode': '2-3-word' if kind == 'intro' else 'none', 'highlight': [],
            'sfx': [{'name': 'whoosh', 'at': 0.0}], 'transition': 'cut', 'media_query': '', 'scene': {'type': kind, **params}, **({'speech': say} if say != line else {})}


def other(sb, rng):
    """another video of the channel in the same language, the well-liked ones first: {'title', 'url', 'id'} or None."""
    from . import paths, publish
    from .util import read_json
    L = [e for e in publish.history() if e['platform'] == 'youtube' and not e.get('gone') and e.get('at', 0) <= time.time() and (read_json(paths.OUTPUT / str(e.get('project')) / 'storyboard.json', {}) or {}).get('language') == sb.get('language')][-20:]
    L = [e for e in L if not re.search(r'part\s*\d|भाग|ભાગ', e['title'], re.I)]
    if not L:
        return None
    e = rng.choices(L, [1 + (x.get('views') or 0) for x in L])[0]; return {'title': re.sub(r'\s*#\S+', '', e['title']).strip()[:90], 'url': e['url'], 'id': e['id']}


def add(sb, rng=None, req=None):
    """puts the cards into a new storyboard (before looks.assign, which chooses their stagings)."""
    on, name = wanted(); shots = sb['shots']
    if not on or not options.of(sb)['ends'] or sb.get('engine') != 'scenes' or sb.get('loop') or any((s.get('scene') or {}).get('type') in TYPES for s in shots):
        return sb
    lang = sb.get('language') if sb.get('language') in INTRO else 'en'; rng = rng or random.Random(); wide = bool(sb.get('wide')); text = ' '.join(s['line'] for s in shots)
    if wide and len(shots) > 30 and name.lower() not in text.lower():
        said, at = 0, None
        for i, s in enumerate(shots[:-8]):                                      # after the first sentence that ends when 10 to 20 seconds are told
            said += len(script.words(s['line']))
            if said >= 26 and re.search(r'[.!?।…]["”\')]*$', s['line']):
                at = i + 1; break
            if said > 70:
                break
        if at:
            shots.insert(at, _shot('intro', rng.choice(INTRO[lang]), name, lang, {'title': sb['title']}, rng))
            for c in sb.get('chapters') or []:
                c['shot'] += c['shot'] >= at
    if not sb.get('own') or not ASKS.search(' '.join(s['line'] for s in shots[-4:])):
        from . import series
        fmt = sb.get('format') if sb.get('format') in cta.WORDS['en'] else 'history'
        told = series.outro(req or {}, lang, rng); s = (req or {}).get('series'); also = None if told else other(sb, rng)
        if also:
            sb['also'] = also
        if not wide and options.of(sb)['ending'] == 'loop':
            n = (s['part'] + 1 if s.get('next') else 1) if told else 0; sb['loop'] = {'ask': PART[lang].format(k=n) if n else ''}
            return number(sb)
        card = {'title': rng.choice(cta.WORDS[lang][fmt]), **({'next': NEXT[lang]} if wide else {})}
        if also and not wide:
            card = {'title': also['title'], 'over': OVER[lang]}
        if told:
            card = {'title': s['name'][:60], **({'part': s['part'], 'of': s['of']} if s.get('of') else {}), **({'next': NEXT[lang]} if wide else {})}
        shots.append(_shot('outro', told or rng.choice((LONG if wide else ALSO if also else SHORT)[lang]), name, lang, card, rng))
    return number(sb)


def number(sb):
    for i, s in enumerate(sb['shots']):
        s['id'] = f's{i + 1:02d}'
    return sb
