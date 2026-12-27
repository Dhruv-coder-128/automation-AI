"""Reading a script: language, narration against directions, and cutting narration into shots. Nothing here ever changes a word:
the lines, joined together, are exactly the text that came in."""
import re

ABBR = re.compile(r'(?:^|[\s("\'])(?:(?:[A-Za-z]\.\s?)*[A-Za-z]|Dr|Mr|Mrs|Ms|St|Sr|Jr|vs|No|Lt|Col|Gen|Prof|Rs|a\.m|p\.m|e\.g|i\.e|डॉ|ડૉ)\.$', re.I)
# only words that always start a new part: "par", "to", "pan" also mean "on", "then", "also" and would cut a phrase in half
JOIN = {'and', 'but', 'because', 'when', 'while', 'which', 'until', 'aur', 'lekin', 'kyunki', 'kyonki', 'jab', 'jabki', 'taki', 'magar', 'ane', 'jyare', 'etle', 'jethi', 'parantu',
        'और', 'लेकिन', 'क्योंकि', 'जब', 'जबकि', 'ताकि', 'मगर', 'અને', 'જ્યારે', 'એટલે', 'જેથી', 'પરંતુ'}
EN = set('the a an is are was were of and to in that it he she they you your for with on this but from by not have had has as at his her their one what when who how if would could did do then so we'.split())
HI = set('hai hain tha thi aur nahi nahin ka ki ke mein me kya kyunki lekin ko se ne ek ye wo woh yeh jab tab kar raha rahe rahi tum tumhara tumhari aap aapka apne uska uske iska hota hoti hote gaya gayi gaye sirf bhi phir agar kaise kyu kyun ho hua hui'.split())
GU = set('che chhe chho hatu hati hato hata ane nathi nahi mate shu su kem ane pan tame tamara tamari tamaru ema ene eni enu ena thayu thay thai gayu gayo gai aa e hova hoy karyu kare kari ma thi pachi jyare tyare etle ek badha badhu saru'.split())
LABEL = re.compile(r'^\W*(?P<k>narration|narrator|voice\s?-?over|voice|vo|v\.o\.?|line|dialogue|audio|spoken|script|says?|awaaj|awaj|avaj|bolvanu)\s*(?:\([^)]*\))?\s*[:\-–—]\s*(?P<v>.*)$', re.I)
NOTE = re.compile(r'^\W*(?P<k>visuals?|scene(?:\s+description)?|shot|video|camera|image|picture|prompt|action|screen|on[- ]screen(?:\s+text)?|text|b-?roll|background|drashya|dekhay|animation|music|sound|sfx|mood|transition)\s*(?:\([^)]*\))?\s*[:\-–—]\s*(?P<v>.*)$', re.I)
HEAD = re.compile(r'^\W*(?:scene|shot|part|drashya|clip|segment)\s*#?\s*\d+\b[^:\w]*(?P<v>.*)$|^\W*[\[(]?\d{1,2}:\d{2}\s*(?:[-–—]|to)\s*\d{1,2}:\d{2}[\])]?\W*(?P<w>.*)$|^\W*[\[(]?\d{1,3}\s*(?:[-–—]|to)\s*\d{1,3}\s*(?:s|sec|seconds)[\])]?\W*(?P<x>.*)$', re.I)


def tidy(t):
    """layout only: line breaks, tabs, bullets, markdown marks. Every word and every punctuation mark stays."""
    t = re.sub(r'\r\n?', '\n', str(t or '')); t = re.sub(r'[\u200b\ufeff]', '', t)
    t = re.sub(r'^\s*(?:[-*•▪►]|#{1,6}|\d{1,2}[.)])\s+', '', t, flags=re.M); t = re.sub(r'\*\*|__|`', '', t)
    return t.strip()


def words(t):
    return [w for w in re.split(r'\s+', t or '') if re.search(r'\w', w)]


def language(text):
    """en | hi | gu | hinglish, from the letters and the small everyday words."""
    letters = len(re.findall(r'[^\W\d_]', text)) or 1
    if len(re.findall(r'[\u0A80-\u0AFF]', text)) / letters > .15:
        return 'gu'
    if len(re.findall(r'[\u0900-\u097F]', text)) / letters > .15:
        return 'hi'
    ws = re.findall(r"[a-z']+", text.lower()); score = {k: sum(w in s for w in ws) for k, s in (('en', EN), ('hinglish', HI), ('gu', GU))}
    return max(score, key=lambda k: (score[k], k == 'en'))


def sentences(text):
    out, start = [], 0; text = re.sub(r'\s+', ' ', text).strip()
    for m in re.finditer(r'(?:[.!?।]+|…)["\'”’)]*\s+(?=[^\sa-z])', text):
        piece = text[start:m.end()].strip()
        if ABBR.search(piece) and not (re.search(r'\bno\.$', piece, re.I) and not text[m.end():m.end() + 1].isdigit()):      # 'No. 7' goes on, 'he said no.' ends
            continue
        out.append(piece); start = m.end()
    if text[start:].strip():
        out.append(text[start:].strip())
    return out


def _cut(s, hi):
    """one long sentence into parts, at the comma or linking word nearest to an even split."""
    ws = s.split(); n = len(ws)
    if n <= hi:
        return [s]
    parts = -(-n // hi); aim = n / parts; best = None
    for i in range(4, n - 3):
        soft = 0 if re.search(r'[,;:–—]$|…$|\.\.\.$', ws[i - 1]) else 1.5 if ws[i].lower().strip('"\'') in JOIN else 6
        cost = soft + abs(i - aim) * .8 + 2 * max(0, 6 - min(i, n - i))
        if best is None or cost < best[0]:
            best = (cost, i, soft)
    if not best or best[2] == 6 and n <= hi + 5:         # no natural place to cut: a slightly longer shot is better than half a phrase
        return [s]
    i = best[1]; return _cut(' '.join(ws[:i]), hi) + _cut(' '.join(ws[i:]), hi)


def lines(text, lo=5, hi=16):
    """narration -> one line per shot (about 3 to 6 seconds each)."""
    out = []
    for s in sentences(text):
        for part in _cut(s, hi):
            n = len(words(part)); prev = len(words(out[-1])) if out else 0
            if out and (n < lo or prev < lo and len(out) > 1) and n + prev <= hi and not (len(out) == 1 and prev >= 3):
                out[-1] += ' ' + part                    # a very short sentence shares the picture of its neighbour; the hook stays alone
            elif out and len(out[-1]) + len(part) < 40 and n + prev <= hi and prev < 3:
                out[-1] += ' ' + part
            else:
                out.append(part)
    if len(out) > 1 and len(words(out[-1])) < 3:
        last = out.pop(); out[-1] += ' ' + last
    return [x for x in out if x]


def directed(text):
    """does the text hold directions (scene headings, labels, time codes, [visuals]) besides the narration?"""
    rows = [r for r in tidy(text).split('\n') if r.strip()]
    marks = sum(bool(LABEL.match(r) or NOTE.match(r) or HEAD.match(r)) for r in rows)
    boxed = len(re.findall(r'\[[^\]\n]{6,}\]|^\s*\([^)\n]{12,}\)\s*$', text, flags=re.M))
    return marks + boxed >= 2 or marks >= 1 and len(rows) <= 6 or bool(rows) and sum('|' in r for r in rows) >= 3


def labelled(text):
    """a cleanly labelled script (Scene 1 / Visual: … / Narration: …) -> [{line, note}], or None when any row is unclear.
    Quotes around a narration are layout, not words."""
    shots, cur, last = [], None, None; found = 0
    for row in (r.strip() for r in tidy(text).split('\n')):
        if not row:
            last = None; continue
        h, a, b = HEAD.match(row), LABEL.match(row), NOTE.match(row)
        if h and not (b and b['v'] and not re.match(r'\W*(scene|shot)\s*#?\s*\d', row, re.I)):
            rest = (h['v'] or h['w'] or h['x'] or '').strip(' :-–—').strip(); cur = {'line': '', 'note': rest}; shots.append(cur); last = 'note'; found += 1; continue
        if a or b:
            k, v = ('line', a['v']) if a else ('note', b['v'])
            if cur is None or k == 'line' and cur['line'] or k == 'note' and cur['line'] and not found:
                cur = {'line': '', 'note': ''}; shots.append(cur)
            cur[k] = (cur[k] + ' ' + v.strip()).strip() if v else cur[k]; last = k; continue
        if m := re.match(r'^\W*[\[(](.+)[\])]\W*$', row):
            if cur is None or cur['line']:
                cur = {'line': '', 'note': ''}; shots.append(cur)
            cur['note'] = (cur['note'] + ' ' + m[1]).strip(); last = 'note'; continue
        if last is None or cur is None:
            return None
        cur[last] = (cur[last] + ' ' + row).strip()
    for s in shots:
        s['line'] = re.sub(r'^[“"\'‘](.*)[”"\'’]$', r'\1', s['line'].strip()).strip()
    said = [s for s in shots if s['line']]
    if not shots or len(shots) < 2 or said and any(re.search(r'\[[^\]]+\]', s['line']) for s in said):
        return None
    return shots if len(said) >= len(shots) * .6 or not said else None


def flat(t):
    """for comparing texts: only letters and digits, lower case."""
    return re.sub(r'[\W_]+', '', str(t or '').lower())


def verbatim(parts, text):
    """every part must appear in the text, in the same order. Returns the first one that does not, or ''."""
    hay, at = flat(text), 0
    for p in parts:
        f = flat(p); i = hay.find(f, at)
        if f and i < 0:
            return p
        at = i + len(f) if f else at
    return ''


def edited(old, new, language='en'):
    """the script as it came back from the page -> its shots. old, new: lists of shots; a row of `new` that has the id of an old one is that shot.
    A changed line loses its old voice text (otherwise the voice says one thing and the subtitle another), a long new text becomes several shots,
    an emptied row disappears. -> (shots, {old id: position in the new list})"""
    was = {s['id']: s for s in old}; out, at = [], {}
    for s in new:
        if not isinstance(s, dict):
            continue
        text = re.sub(r'\s+', ' ', str(s.get('line') or '')).strip(); o = was.get(s.get('id')) if s.get('id') not in at else None
        if not words(text):
            continue
        if o and text == o['line']:
            s = {**{k: o[k] for k in ('by', 'guest') if k in o}, **s}; at[o['id']] = len(out); out.append({**s, 'speech': s.get('speech') or o.get('speech')} if s.get('speech') or o.get('speech') else {**s}); continue
        parts = [text] if o and (o.get('scene') or {}).get('type') in ('quiz', 'decide') else lines(text) if len(words(text)) > 16 or len(sentences(text)) > 1 and len(words(text)) > 9 else [text]
        own = s.get('speech') if o and s.get('speech') and s['speech'] != o.get('speech') and len(parts) == 1 else None        # the AI rewrote both together
        for k, part in enumerate(parts):
            keep = {a: b for a, b in (o or {}).items() if a not in ('speech', 'highlight', 'fresh', 'media_query' if k else '')} if o and not k else {}
            if o and not k:
                at[o['id']] = len(out)
            hl = [h for h in (s.get('highlight') or []) if h.lower() in part.lower()]
            out.append({**keep, 'line': part, 'visual': part, 'highlight': hl, 'fresh': 'edited' if keep.get('scene') else 'new', **({'speech': own} if own else {})})
    return out, at
