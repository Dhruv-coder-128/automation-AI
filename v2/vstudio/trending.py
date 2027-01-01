"""Live trending signals (free, no keys) + the LLM turns them into unique video ideas in proven formats.
Sources: Google Trends daily RSS (India, US), Wikipedia most-read (English, Hindi). Cached once a day in data/trending.json."""
import datetime, json, random, re, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from . import llm, formats, paths, schema
from .util import log, read_json, write_json

UA = 'VideoStudio/2 (local personal tool)'
CACHE = paths.DATA / 'trending.json'
SKIP = re.compile(r'^(Main_Page|Special:|Wikipedia:|Portal:|Help:|File:|Category:|Template:|Talk:|User:|-$|मुखपृष्ठ|विशेष:|विकिपीडिया:|Deaths_in|List_of)', re.I)


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def google_trends(geo):
    ns = {'ht': 'https://trends.google.com/trending/rss'}
    root = ET.fromstring(_get(f'https://trends.google.com/trending/rss?geo={geo}'))
    out = []
    for it in root.iter('item'):
        title = (it.findtext('title') or '').strip()
        news = [n.findtext('ht:news_item_title', namespaces=ns) for n in it.findall('ht:news_item', ns)][:2]
        if title:
            out.append({'topic': title, 'traffic': it.findtext('ht:approx_traffic', namespaces=ns) or '', 'news': [n for n in news if n]})
    return out[:25]


def wiki_top(lang='en'):
    for back in (1, 2, 3):
        d = datetime.date.today() - datetime.timedelta(days=back)
        try:
            j = json.loads(_get(f'https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{lang}.wikipedia/all-access/{d:%Y/%m/%d}'))
            arts = [a['article'].replace('_', ' ') for a in j['items'][0]['articles'] if not SKIP.match(a['article'])]
            return arts[:30]
        except Exception:
            continue
    return []


def signals():
    sig = {}
    for name, fn in (('google_india', lambda: google_trends('IN')), ('google_us', lambda: google_trends('US')), ('wikipedia_en', lambda: wiki_top('en')), ('wikipedia_hi', lambda: wiki_top('hi'))):
        try:
            sig[name] = fn()
        except Exception as e:
            log(f'trend source {name} unavailable: {str(e)[:80]}', 'trending', 'warn'); sig[name] = []
    return sig


def _used():
    """every idea that was ever made, also when its project is gone: the list of posted videos remembers them."""
    old = [e.get('idea') or e.get('title', '') for e in read_json(paths.DATA / 'posted.json', [])]
    return list(dict.fromkeys(i for i in old + [read_json(f, {}).get('idea', '') for f in sorted(paths.OUTPUT.glob('*/request.json'))] if i))


TOPICS, STOCK, KEEP_DAYS, SHOW = paths.DATA / 'topics.json', paths.DATA / 'ideas.json', 3, 8


def squash(t):
    """"Koh-i-Noor", "Kohinoor" and "KOH I NOOR" are the same word."""
    return re.sub(r'(.)\1+', r'\1', re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', re.sub(r'\([^)]*\)', '', str(t))).lower()))


def subjects():
    """what every video ever made was about (its Wikipedia article and the names in its title). Kept in topics.json, so a deleted video is remembered too."""
    T = read_json(TOPICS, {}); n = len(T)
    for f in paths.OUTPUT.glob('*/storyboard.json'):
        if f.parent.name not in T and (sb := read_json(f, {})).get('shots'):
            T[f.parent.name] = [x for x in dict.fromkeys(schema.clean(x, 120) for x in ((sb.get('sources') or [''])[0], (sb.get('hashtags') or sb.get('tags') or [''])[0], sb.get('title'), sb.get('yt_title'))) if x]
    if len(T) != n:
        write_json(TOPICS, T)
    return T


def taken(idea, used, topics=None):
    """was there already a video about this? idea: {'idea', 'subject'}. The same subject from another angle counts as made."""
    text = idea['idea'] if isinstance(idea, dict) else str(idea); sub = idea.get('subject') if isinstance(idea, dict) else ''; whole = squash(text) + '|' + squash(sub or '')
    if any(similar(text, u) or sub and similar(sub, u) for u in used):
        return True
    for names in (subjects() if topics is None else topics).values():
        for i, x in enumerate(names):
            k = squash(x)
            if i < 2 and len(k) >= 6 and k not in BROADEST and k in whole or similar(text, x):       # the first two are the subject itself, the others are whole titles
                return True
    return False


BROADEST = {squash(x) for x in ('history', 'science', 'earthquake', 'india', 'indian history', 'money', 'human body', 'geography', 'mystery', 'space', 'universe', 'health', 'business', 'economy', 'united states', 'brain', 'heart', 'stomach', 'sleep', 'ocean')}
STOP = set('a an the of in on at to for from by with and or how why what when who which is are was were be do does did it its his her their your you i we that this these those one real actually inside happens happened story secret mystery world years man woman people day history became become made make makes'.split())


def _key(t):
    return {re.sub(r'(ing|ed|es|s)$', '', w) for w in re.findall(r'[^\W_]+', str(t).lower()) if w not in STOP and len(w) > 1}


def similar(a, b):
    """the same subject in other words: "The Dyatlov Pass incident" and "Dyatlov Pass mystery: nine hikers"."""
    a, b = _key(a), _key(b); n = len(a & b)
    return bool(a and b) and (n / len(a | b) >= .5 or n >= 2 and n / min(len(a), len(b)) >= .6)


def fresh(ideas, used):
    out, T = [], subjects()
    for i in ideas:
        if not taken(i, used, T) and not any(similar(i['idea'], o['idea']) for o in out):
            out.append(i)
    return out


def learned():
    """what the viewers of this channel really watched, from the numbers of its own YouTube videos. '' until there are enough of them."""
    rows = [e for e in read_json(paths.DATA / 'posted.json', []) if e.get('platform') == 'youtube' and e.get('views') is not None and datetime.datetime.now().timestamp() - e.get('at', 0) > 2 * 86400]
    if len(rows) < 6:
        return ''
    rows.sort(key=lambda e: -e['views']); name = lambda e: f'"{(e.get("title") or e.get("idea", ""))[:70]}" ({e.get("format")}, {e["views"]} views)'
    return f'WHAT THIS CHANNEL\'S VIEWERS WATCHED\nMost: {"; ".join(map(name, rows[:5]))}\nLeast: {"; ".join(map(name, rows[-3:]))}\nAbout half of the ideas should share what made the first ones work (kind of subject, kind of question, not the same topic); the others try something new.\n'


def measured():
    from . import learn
    x = learn.ideas(); return x + '\n' if x else ''


def market():
    from . import market as m
    return m.signals()


def _fmt_table():
    return '\n'.join(f'- {k}: {v["label"]} ({v["blurb"]}); topics: {v["topics"]}; example: "{random.choice(v["ideas"])}"' for k, v in formats.FORMATS.items())


NEAR = '''NEAR THE VIEWER (measured on this channel: 9 of 10 viewers live in India, most are men of 25 to 44. Its five most watched Shorts are about the Siliguri corridor, Amul, coffee on an empty stomach and cricket; stories about Nvidia, a Soviet officer, Edison and the inventor of the web got a third of that or less.)
- The thing itself is known to nearly every Indian before the video begins: eaten, used, paid, worn, ridden, played, feared, seen at home, on the road or on a rupee note, or an Indian place, brand, building or person everybody has heard of. The story behind it is what nobody knows.
- A foreign thing only when it reaches into the viewer's own day (petrol, the phone in his hand, a medicine, a neighbour of India). A border village in Europe, an African enclave, a foreign company or inventor whose name has to be explained first: no.
- "near": 1 to 10, how many of ten people at an Indian tea stall know this thing without one word of explanation. Be honest; everything under 7 is thrown away.'''


def near(i):
    """is this topic close enough to the people who watch here?"""
    try:
        return float(i.get('near') or 0) >= 7
    except (TypeError, ValueError):
        return False


HOME = re.compile(r'\b(India|Indian|Hindu|Hindi|Mughal|Maratha|Gujarat|Mumbai|Bombay|Delhi|Kolkata|Chennai|Kashmir|Ladakh|Himalaya|Ganga|Assam|Kerala|Punjab|Rajasthan|Bengal|Tata|Amul|Parle|Maggi|UPI|rupee|cricket|chai|tea|coffee|onion|salt|sugar|rice|milk|petrol|phone|train|railway|ATM|SIM|LPG|sleep|heart|brain|stomach|snake|monsoon|lightning|gold)s?\b', re.I)


def close(L):
    """drops what the writer itself called unknown to the viewer; topics from before this question was asked stay."""
    return [i for i in L if 'near' not in i or near(i)]


def _prompt(sig, n, only=()):
    def g(name):
        return '; '.join(f'{x["topic"]}' + (f' ({x["news"][0][:70]})' if x['news'] else '') for x in sig.get(name, [])[:18])
    return f'''You plan content for a faceless short-video channel (YouTube Shorts / Instagram Reels, mostly Indian audience) that makes educational explainers.
TODAY'S LIVE SIGNALS
Google Trends India: {g("google_india")}
Google Trends US: {g("google_us")}
Wikipedia most read (EN): {", ".join(sig.get("wikipedia_en", [])[:25])}
Wikipedia most read (HI): {", ".join(sig.get("wikipedia_hi", [])[:20])}

{learned()}{measured()}{market()}
AVAILABLE FORMATS (each is a proven viral shape):
{_fmt_table()}

Propose {n} DIFFERENT video ideas for today. Rules:
- {f"Use ONLY these formats, evenly: {', '.join(only)}." if only else f"Use at least 5 different formats."} Each idea is specific and curiosity-driven (a viewer must want to know the answer), not a vague topic.
- Before you write one down, ask: would a bored man on a bus, who knows nothing about it, stop for this? He stops for things he has touched, eaten, feared or wondered about (a car sinking with its doors shut, a pipe that never freezes, a coffee on an empty stomach), for danger, for a fact that must be wrong, for a person in an impossible situation. He does not stop for company results, reports, statistics, anniversaries, technical terms or a name he does not know. Drop everything he would swipe away, however important it is.
- Something must be SEEN happening in it, and there must be one answer nobody guesses.
{NEAR}
- Prefer an EVERGREEN EXPLAINER angle on something in the signals (a place, event, product, disease, structure, person from history, science topic) so the video still works next month. If a signal is a film, sport score, celebrity gossip, election, crime or tragedy, skip it or take the science/history/geography angle behind it.
- Never target a living private person, never spread unverified claims, no medical cures, no advice on treatment, law or investing, no hate or sensitive political content.
- At most 3 of the ideas may be pure evergreen (not tied to a signal).
- Do NOT repeat or closely resemble any of these, not even from another angle: {"; ".join([i[:70] for i in _used()[-60:]] + [n[0][:40] for n in list(subjects().values())[-90:] if n] + [i["idea"][:60] for i in shown_before()[-60:]]) or "nothing yet"}
- "subject" is the exact English Wikipedia article title of the one person, thing, place or event the idea is about; no two ideas share it.
- "why" says which signal inspired it (or "evergreen"). "hook" is the exact first line the narrator says (max 14 words).
Variation seed {random.randrange(10**9)}.
Reply JSON only: {{"ideas": [{{"idea": "...", "subject": "...", "format": "{"|".join(only or formats.TRUE)}", "why": "...", "hook": "...", "near": 9}}]}}'''


def shown_before():
    return read_json(STOCK, {}).get('seen', [])


def ideas(fmt, more=False):
    """the topics on the home page for one kind of video. Every idea is offered until "Other ideas" is pressed, then never again; the store is filled from
    today's trends, all kinds in one request, so pressing the button rarely has to wait. -> {'ideas': [...], 'low': is it time to call fill()}"""
    d = read_json(STOCK, {}); today = datetime.date.today(); used = _used(); T = subjects(); seen = d.get('seen', [])
    if fmt not in formats.PRO:
        pool = [{'idea': x, 'format': fmt} for x in formats.FORMATS.get(fmt, formats.FORMATS['whatif'])['ideas'] if not taken(x, used, T)]; random.shuffle(pool); return {'ideas': pool[:SHOW], 'low': False}
    L = [i for i in d.get('ideas', []) if i['format'] == fmt and (today - datetime.date.fromisoformat(i['day'])).days <= KEEP_DAYS and not taken(i, used, T)]
    if more:
        gone = [i['idea'] for i in L[:SHOW]] + list(d.get('bank', {}).get(fmt, [])); seen = (seen + [i for i in L[:SHOW]])[-600:]; L = L[SHOW:]
        d.update(ideas=[i for i in d.get('ideas', []) if i['idea'] not in gone], seen=[*seen, *({'idea': x} for x in d.get('bank', {}).get(fmt, []))][-600:], bank={**d.get('bank', {}), fmt: []}); write_json(STOCK, d); seen = d['seen']
    from . import viewers
    if more:
        viewers.dismiss([i['idea'] for i in viewers.ideas(fmt)[:3]])
    asked = [{k: i[k] for k in ('idea', 'subject', 'format', 'why', 'asked') if i.get(k)} for i in viewers.ideas(fmt)[:3]]; L = asked + [i for i in L if not any(similar(i['idea'], a['idea']) for a in asked)]; out = L[:SHOW]
    if len(out) < SHOW:                                                          # nothing new from the AI yet: hand-written topics nobody has seen or made
        old = {i['idea'] for i in seen}; bank = [x for x in formats.FORMATS[fmt]['ideas'] if x not in old and not taken(x, used, T)]; first = [x for x in d.get('bank', {}).get(fmt, []) if x in bank]
        add = (first + random.sample([x for x in bank if x not in first], len(bank) - len(first)))[:SHOW - len(out)]; out = out + [{'idea': x, 'format': fmt} for x in add]
        if add != d.get('bank', {}).get(fmt):
            d['bank'] = {**d.get('bank', {}), fmt: add}; write_json(STOCK, d)
    return {'ideas': out, 'low': len(L) <= SHOW}


def fill(fmt=None):
    """asks for new topics: for every kind at once, or many for one kind when its store is empty again the same day."""
    d = read_json(STOCK, {}); today = datetime.date.today().isoformat(); all_ = d.get('filled') != today or not fmt; only = formats.PRO if all_ else [fmt]; n = 60 if all_ else 24; asks = d['asks'][1] if (d.get('asks') or [''])[0] == today else 0
    if asks >= 8:                                                                # the free questions of a day are needed for the videos
        raise ValueError('That is enough searching for today. More new topics come tomorrow; you can type your own any time.')
    d['asks'] = [today, asks + 1]; write_json(STOCK, d)
    def ok(r):
        L = close([i for i in r.get('ideas', []) if isinstance(i, dict) and i.get('idea') and i.get('format') in only])
        if len(L) < n // 3:
            raise ValueError(f'need {n} ideas')
        return L
    got = llm.complete_json(_prompt(signals(), n, tuple(only)).replace('At most 3 of the ideas may', f'At most {n // 4} of the ideas may'), ok, fast=True, stage='trending', repairs=1)
    d = read_json(STOCK, {}); new = fresh([{'idea': schema.clean(i['idea'], 200), 'subject': schema.clean(i.get('subject'), 90), 'format': i['format'], 'why': schema.clean(i.get('why'), 120), 'day': today} for i in got], [*_used(), *(i['idea'] for i in d.get('seen', []) + d.get('ideas', []))])
    d.update(ideas=[*[i for i in d.get('ideas', []) if (datetime.date.today() - datetime.date.fromisoformat(i['day'])).days <= KEEP_DAYS], *new][-300:], **({'filled': today} if all_ else {})); write_json(STOCK, d); log(f'{len(new)} new topics ready', 'trending'); return len(new)


def refresh(n=9, only=()):
    """today's ideas. With `only` these kinds: a second helping for auto mode, added to today's list."""
    from . import market as m
    if m.wanted() and llm.provider_name() != 'offline':
        try:
            m.refresh()
        except Exception as e:                                                    # yesterday's list is good enough
            log(f'popular videos not read ({str(e)[:90]})', 'trending', 'warn')
    sig = signals()
    got = sum(len(v) for v in sig.values())
    log(f'{got} live trend signals collected', 'trending')
    ideas, source = [], 'ai'
    if llm.provider_name() != 'offline':
        def validate(d):
            items = close([i for i in d.get('ideas', []) if isinstance(i, dict) and i.get('idea') and i.get('format') in formats.FORMATS])
            if len(items) < min(4, n):
                raise ValueError(f'need at least {min(4, n)} valid ideas')
            return items
        try:
            ideas = llm.complete_json(_prompt(sig, n, only), validate, fast=True, stage='trending')
        except Exception as e:
            log(f'AI idea planning failed ({str(e)[:100]}); using the idea bank', 'trending', 'warn')
    if not ideas:
        source = 'bank'
        for k in random.sample(formats.TRUE, len(formats.TRUE)):
            ideas.append({'idea': random.choice(formats.FORMATS[k]['ideas']), 'format': k, 'why': 'evergreen', 'hook': ''})
    out = {'date': datetime.date.today().isoformat(), 'source': source, 'signals': {k: [x['topic'] if isinstance(x, dict) else x for x in v][:8] for k, v in sig.items()},
           'ideas': [{'idea': schema.clean(i['idea'], 200), 'format': i['format'], 'style': formats.FORMATS[i['format']]['style'], 'why': schema.clean(i.get('why'), 120), 'hook': schema.clean(i.get('hook'), 140), **({'subject': schema.clean(i['subject'], 90)} if i.get('subject') else {})} for i in fresh(ideas, _used())[:12]]}
    if only and (old := load()):
        out['ideas'] = [*[i for i in out['ideas'] if source == 'ai' and i['format'] in only], *old['ideas']][:40]; out['source'] = old['source']
    write_json(CACHE, out)
    log(f'{len(out["ideas"])} ideas ready ({source})', 'trending', pct=100)
    return out


def load(auto_refresh=False):
    d = read_json(CACHE)
    if d and d.get('ideas'):                                                     # a topic whose video exists by now is not offered again
        d['ideas'] = fresh(d['ideas'], _used())
    if d and d.get('date') == datetime.date.today().isoformat():
        return d
    if auto_refresh:
        return refresh()
    return d


def take(count, used=None, only=(), drawn=0, like=0):
    """unused ideas for the daily batch, one per format where possible. like: so many of them share what made the channel's best videos work. drawn: so many of them for the drawn 3D world, when the user chose no kinds. Asks for new ones when today's list has too few left."""
    from . import viewers
    from . import alike
    from .world import KINDS
    used = [*(used or []), *_used()]; best = alike.take(min(like, count), only, used); only = tuple(only); allow = only or tuple(k for k in formats.TRUE if k not in KINDS); asked = fresh([{**i, 'style': formats.FORMATS[i['format']]['style']} for i in viewers.ideas() if not only or i['format'] in only], used)[:1]      # one wish of a viewer a day
    pick = lambda d: fresh(sorted((i for i in (d or {}).get('ideas', []) if i['format'] in allow), key=lambda i: i.get('why') == 'evergreen'), used)
    pool = pick(load(auto_refresh=True)); from . import market as m; asked += fresh(m.take(only, max(1, count - 1)), [*used, *(i['idea'] for i in asked)])      # then what people watch now
    if len(pool) < count and llm.provider_name() != 'offline':
        pool = pick(refresh(count * 2 + 4, allow))
    if len(pool) < count:                                                          # the AI is not reachable: the idea bank, but never a repeat
        bank = [{'idea': x, 'format': k, 'style': formats.FORMATS[k]['style'], 'why': 'evergreen'} for k in allow for x in formats.FORMATS[k]['ideas']]; random.shuffle(bank); bank.sort(key=lambda i: not HOME.search(i['idea']))
        pool = fresh([*pool, *bank], used)
    pool = asked + [i for i in pool if not any(similar(i['idea'], a['idea']) for a in asked)]; seen, picked = set(), []
    for i in pool:
        if i['format'] not in seen:
            picked.append(i); seen.add(i['format'])
    picked += [i for i in pool if i not in picked]
    if not only:
        first = fresh([i for i in [*asked, *((load() or {}).get('ideas') or [])] if i['format'] in KINDS], used)[:min(drawn, count)]; rest = [k for k in KINDS if k not in {i['format'] for i in first}]
        for k in (rest + list(KINDS))[:max(0, min(drawn, count) - len(first))]:            # today's list has too few: from the bank of proven topics
            first += [{'idea': x, 'format': k, 'style': formats.FORMATS[k]['style'], 'why': 'evergreen'} for x in fresh([{'idea': x} for x in random.sample(formats.FORMATS[k]['ideas'], len(formats.FORMATS[k]['ideas']))], [*used, *(i['idea'] for i in picked + first)])[:1] for x in [x['idea']]]
        picked = first + [i for i in picked if i not in first and i['format'] not in KINDS]
    return (best + [i for i in picked if not any(similar(i['idea'], b['idea']) for b in best)])[:count]
