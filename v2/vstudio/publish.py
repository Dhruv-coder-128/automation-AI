"""Puts finished videos on YouTube (Shorts) and Instagram (Reels) through the official free APIs. Standard library only.
A post is never made twice: every step is written to <project>/posted.json before it is taken, and an unclear answer is checked with the platform first."""
import datetime, base64, hashlib, io, json, os, re, secrets, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from . import insta, paths, vault, voice
from .util import log, read_json, run, sha, write_json

_T = os.environ.get('VSTUDIO_TEST_NET', '')
_T = _T if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', _T) else ''              # tests talk to a stand-in on this PC, never to the real sites
NET = {'g_auth': _T + '/g/auth' if _T else 'https://accounts.google.com/o/oauth2/v2/auth', 'g_token': _T + '/g/token' if _T else 'https://oauth2.googleapis.com/token',
       'yt': _T + '/yt' if _T else 'https://www.googleapis.com/youtube/v3', 'yt_up': _T + '/ytup' if _T else 'https://www.googleapis.com/upload/youtube/v3',
       'yta': _T + '/yta' if _T else 'https://youtubeanalytics.googleapis.com/v2',
       'fb_auth': _T + '/fb/dialog' if _T else 'https://www.facebook.com/v27.0/dialog/oauth', 'fb': _T + '/fb' if _T else 'https://graph.facebook.com/v27.0',
       'fb_up': _T + '/fbup' if _T else 'https://rupload.facebook.com/ig-api-upload/v27.0'}
WAIT = .05 if _T else 1.0                                                        # tests do not sit through the waiting times
YT_SCOPES = ('https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.readonly')
YT_MORE = ('https://www.googleapis.com/auth/youtube.force-ssl', 'https://www.googleapis.com/auth/yt-analytics.readonly')      # only after "Connect with comments": reading comments and keeping playlists need the first one
IG_SCOPES = ('instagram_basic', 'instagram_content_publish', 'pages_show_list', 'pages_read_engagement')
NAMES = {'youtube': 'YouTube', 'instagram': 'Instagram'}
STALL = 60                                                                       # seconds without a single byte going through: ask where it stopped and go on from there
CHUNK = 8 << 20                                                                  # a multiple of 256 KB, as Google asks


class PostError(Exception):
    """msg is for the user. retry: worth trying again by itself; auth: the account has to be connected again."""
    def __init__(self, msg, retry=False, auth=False, code=0, reason='', wait=0):
        super().__init__(msg); self.retry, self.auth, self.code, self.reason, self.wait = retry, auth, code, reason, wait


BLOCKED = 'Meta has blocked your app on its developer page. Connecting again does not help: open that page, look for a red notice and ask for a review'


def _explain(code, raw):
    try:
        e = json.loads(raw or b'{}').get('error', {}) or {}
    except (ValueError, AttributeError):
        e = {}
    if not e:                                                                    # the upload address of Instagram answers in its own way
        try:
            d = json.loads(raw or b'{}').get('debug_info') or {}
        except (ValueError, AttributeError):
            d = {}
        if isinstance(d, dict) and d.get('type'):
            return PostError(f'Instagram: {d.get("message") or d["type"]}'[:300], retry=True, code=code, reason=d['type'])
    if isinstance(e, str):                                                       # Google sign-in: {"error": "invalid_grant", "error_description": ...}
        d = json.loads(raw).get('error_description', ''); return PostError(d or e, auth=e in ('invalid_grant', 'invalid_client', 'unauthorized_client', 'deleted_client'), code=code, reason=e)
    msg = str(e.get('error_user_msg') or e.get('message') or f'the site answered with error {code}')[:300]; reason = ((e.get('errors') or [{}])[0] or {}).get('reason', '') or str(e.get('code', ''))
    meta = e.get('type') == 'OAuthException' or 'fbtrace_id' in e
    if code == 401 or meta and e.get('code') in (102, 190):
        return PostError('the sign-in has expired or was taken back', auth=True, code=code, reason=reason)
    if reason in ('quotaExceeded', 'rateLimitExceeded', 'userRateLimitExceeded', 'dailyLimitExceeded'):
        return PostError('the free daily limit of the YouTube API is used up; it is tried again later', retry=True, code=code, reason=reason, wait=6 * 3600)
    if reason == 'uploadLimitExceeded':
        return PostError('YouTube does not accept more uploads from this channel today; it is tried again later', retry=True, code=code, reason=reason, wait=8 * 3600)
    if reason == 'accessNotConfigured' or 'has not been used in project' in msg:
        return PostError('the YouTube API is not switched on yet: open the link in step 3 of the YouTube steps and press Enable', code=code, reason='accessNotConfigured')
    if reason == 'youtubeSignupRequired':
        return PostError('this Google account has no YouTube channel yet: make one first', code=code, reason=reason)
    if meta and (e.get('error_subcode') == 5258005 or 'api access blocked' in str(e.get('message')).lower()):     # code 200 like a missing permission, but connecting again cannot help
        return PostError(BLOCKED, auth=True, code=code, reason='appBlocked')
    if meta and (e.get('code') in (4, 9, 17, 32) or e.get('error_subcode') == 2207042):
        return PostError('Instagram does not accept more posts right now; it is tried again later', retry=True, code=code, reason=reason, wait=6 * 3600)
    if meta and e.get('code') in (10, 200) or reason == 'insufficientPermissions':
        return PostError('a permission is missing: connect the account again and leave every box ticked', auth=True, code=code, reason=reason)
    return PostError(msg, retry=code >= 500 or code in (408, 429) or code == 400 and not e or bool(e.get('is_transient')), code=code, reason=reason)


def call(url, data=None, headers=None, method=None, timeout=60, full=False):
    """JSON in, JSON out. Raises PostError with a sentence the user can act on; addresses and tokens never appear in it."""
    h = {'User-Agent': 'VideoStudio/2', **(headers or {})}
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=timeout) as r:
            raw = r.read(); out = json.loads(raw) if raw.strip().startswith((b'{', b'[')) else {}
            return (r.status, r.headers, out) if full else out
    except urllib.error.HTTPError as e:
        with e:
            raw = e.read()
        if full and e.code == 308:
            return 308, e.headers, {}
        raise _explain(e.code, raw) from None
    except (OSError, ValueError) as e:
        raise PostError(f'no connection to the site ({type(e).__name__})', retry=True) from None


# ---------------------------------------------------------------- connecting an account
_pending = {}                                                                    # state -> what the sign-in page was opened with; lives only in memory


def begin(platform, client, secret, port, more=False):
    """address of the official sign-in page. The site sends the user back to this program on this PC."""
    client, secret = str(client or '').strip(), str(secret or '').strip()
    if not client and not secret:                                                # connect again with what is already saved
        old = vault.secret(platform); client, secret = old.get('client', ''), old.get('secret', '')
    if platform == 'youtube' and not re.fullmatch(r'[\w-]+\.apps\.googleusercontent\.com', client):
        raise ValueError('the Client ID ends with .apps.googleusercontent.com: copy it from the Google page')
    if platform == 'instagram' and not re.fullmatch(r'\d{8,20}', client):
        raise ValueError('the App ID is a long number: copy it from App settings, Basic')
    if len(secret) < 12:
        raise ValueError('the secret is missing or too short')
    for k in [k for k, v in _pending.items() if time.time() - v['at'] > 1800]:
        _pending.pop(k)
    state = ('yt-' if platform == 'youtube' else 'ig-') + secrets.token_urlsafe(24); check = secrets.token_urlsafe(48)
    back = f'http://127.0.0.1:{port}' if platform == 'youtube' else f'http://localhost:{port}/'
    _pending[state] = {'platform': platform, 'client': client, 'secret': secret, 'check': check, 'back': back, 'at': time.time()}
    if platform == 'youtube':
        more = more or bool((vault.info('youtube') or {}).get('rights'))                     # connecting again keeps what was allowed before
        q = {'client_id': client, 'redirect_uri': back, 'response_type': 'code', 'scope': ' '.join(YT_SCOPES + (YT_MORE if more else ())), 'access_type': 'offline', 'prompt': 'consent', 'state': state,
             'code_challenge': base64.urlsafe_b64encode(hashlib.sha256(check.encode()).digest()).rstrip(b'=').decode(), 'code_challenge_method': 'S256'}
        return NET['g_auth'] + '?' + urllib.parse.urlencode(q)
    q = {'client_id': client, 'redirect_uri': back, 'response_type': 'code', 'scope': ','.join(IG_SCOPES + (('business_management',) if more else ())), 'state': state}
    return NET['fb_auth'] + '?' + urllib.parse.urlencode(q)


def finish(q):
    """the user came back from the sign-in page. q = the query of that address."""
    s = _pending.pop(q.get('state', ''), None)
    if not s:
        raise ValueError('this sign-in is too old or did not start here: press Connect again')
    if q.get('error') or not q.get('code'):
        raise ValueError('the permission was not given' if 'denied' in q.get('error', 'denied') else str(q.get('error_description') or q.get('error'))[:200])
    if s['platform'] == 'youtube':
        t = call(NET['g_token'], {'code': q['code'], 'client_id': s['client'], 'client_secret': s['secret'], 'redirect_uri': s['back'], 'grant_type': 'authorization_code', 'code_verifier': s['check']})
        if YT_SCOPES[0] not in t.get('scope', '') or YT_SCOPES[1] not in t.get('scope', ''):
            raise ValueError('a box was not ticked on the Google page: press Connect again and tick both boxes')
        if not t.get('refresh_token'):
            raise ValueError('Google did not give a lasting sign-in: press Connect again')
        me = _yt_me(t['access_token'])
        rights = ['comments'] if YT_MORE[0] in t.get('scope', '').split() else []; vault.put('youtube', {**me, 'at': time.time(), 'problem': '', 'rights': rights}, {'client': s['client'], 'secret': s['secret'], 'refresh': t['refresh_token']}); _tok.pop('youtube', None)
        return 'youtube', me['name']
    t = call(NET['fb'] + '/oauth/access_token?' + urllib.parse.urlencode({'client_id': s['client'], 'redirect_uri': s['back'], 'client_secret': s['secret'], 'code': q['code']}))
    return 'instagram', ig_connect(s['client'], s['secret'], t['access_token'])


def _yt_me(token):
    r = call(NET['yt'] + '/channels?part=snippet,statistics&mine=true', headers={'Authorization': 'Bearer ' + token}).get('items') or []
    if not r:
        raise ValueError('this Google account has no YouTube channel yet: make one first, then press Connect again')
    c, st = r[0], r[0].get('statistics', {})
    return {'id': c['id'], 'name': c['snippet']['title'], 'handle': c['snippet'].get('customUrl', ''), 'url': f'https://www.youtube.com/channel/{c["id"]}', 'followers': int(st.get('subscriberCount') or 0), 'views': int(st.get('viewCount') or 0), 'posts': int(st.get('videoCount') or 0)}


def ig_connect(app, secret, user_token, pick=''):
    """short sign-in -> lasting one -> the Facebook Page -> the Instagram account behind it."""
    auth = lambda t: {'Authorization': 'Bearer ' + t}
    app, secret, user_token = str(app or '').strip(), str(secret or '').strip(), str(user_token or '').strip()
    if len(user_token) < 20 or not re.fullmatch(r'\d{8,20}', app) or len(secret) < 12:
        raise ValueError('App ID, App secret and token are all needed')
    long = call(NET['fb'] + '/oauth/access_token?' + urllib.parse.urlencode({'grant_type': 'fb_exchange_token', 'client_id': app, 'client_secret': secret, 'fb_exchange_token': user_token}))['access_token']
    given = {p['permission'] for p in call(NET['fb'] + '/me/permissions', headers=auth(long)).get('data', []) if p.get('status') == 'granted'}
    if missing := [p for p in IG_SCOPES if p not in given]:
        raise ValueError('these permissions are missing: ' + ', '.join(missing) + '. Connect again and leave everything ticked')
    pages = call(NET['fb'] + '/me/accounts?limit=50&fields=' + urllib.parse.quote('id,name,access_token,instagram_business_account{id,username,followers_count,media_count}'), headers=auth(long)).get('data', [])
    found = [p for p in pages if p.get('instagram_business_account') and p.get('access_token')]
    if not found:
        raise ValueError(f'no Instagram account is linked to your Facebook Page{"s" if len(pages) > 1 else ""} ({", ".join(p["name"] for p in pages[:4])}). Link it as in step 2, then connect again' if pages
                         else 'no Facebook Page was found. Make one as in step 2. If you have one, use "Connect with more rights"')
    p = next((x for x in found if x['instagram_business_account']['id'] == pick), found[0]); ig = p['instagram_business_account']; until = 0
    try:
        until = int(call(NET['fb'] + '/debug_token?input_token=' + urllib.parse.quote(p['access_token']), headers=auth(f'{app}|{secret}')).get('data', {}).get('data_access_expires_at') or 0)
    except PostError:
        pass
    vault.put('instagram', {'id': ig['id'], 'name': ig.get('username', ''), 'handle': '@' + ig.get('username', ''), 'url': f'https://www.instagram.com/{ig.get("username", "")}/', 'page': p['name'], 'followers': int(ig.get('followers_count') or 0),
                            'posts': int(ig.get('media_count') or 0), 'until': until, 'at': time.time(), 'problem': '', 'choices': [{'id': x['instagram_business_account']['id'], 'name': x['instagram_business_account'].get('username', '')} for x in found]},
              {'client': app, 'secret': secret, 'user': long, 'token': p['access_token']})
    return '@' + ig.get('username', '')


def ig_pick(ig_id):
    s = vault.secret('instagram'); return ig_connect(s.get('client'), s.get('secret'), s.get('user'), str(ig_id))


_tok = {}


def token(platform):
    if platform == 'instagram':
        t = vault.secret('instagram').get('token')
        if not t:
            raise PostError('Instagram is not connected', auth=True)
        return t
    t, until = _tok.get('youtube', ('', 0))
    if time.time() < until - 120:
        return t
    s = vault.secret('youtube')
    if not s.get('refresh'):
        raise PostError('YouTube is not connected', auth=True)
    r = call(NET['g_token'], {'client_id': s['client'], 'client_secret': s['secret'], 'refresh_token': s['refresh'], 'grant_type': 'refresh_token'})
    _tok['youtube'] = (r['access_token'], time.time() + int(r.get('expires_in') or 3600)); return r['access_token']


def mark_gone(pf, ids):
    """the user deleted these posts on the site itself: the app says so and offers the video again, but never uploads it by itself."""
    if not ids:
        return
    write_json(HISTORY, [{**e, 'gone': True} if e['platform'] == pf and e['id'] in ids else e for e in history()])
    for f in paths.OUTPUT.glob('*/posted.json'):
        d = read_json(f, {}); st = d.get(pf) or {}
        if st.get('id') in ids:
            write_json(f, {**d, pf: {'state': 'gone', 'was': st.get('url', ''), 'at': time.time()}}); c = read_json(f.with_name('publish.json'), {})
            if c and not any(v.get('state') == 'live' for k, v in d.items() if k != pf):
                write_json(f.with_name('publish.json'), {**c, 'state': 'no', 'at': time.time()})


def refresh_numbers():
    """followers and views for the page (a few free calls, a few times a day)."""
    if vault.ready('youtube'):
        late_covers()
    for pf in [k for k in NAMES if vault.info(k)]:                               # also an account with a problem: only so the app notices that it works again
        try:
            if pf == 'youtube':
                vault.put('youtube', {**_yt_me(token('youtube')), 'seen': time.time(), **({'problem': ''} if 'permission' not in str((vault.info('youtube') or {}).get('problem')) else {})}); ids = [e for e in history() if e['platform'] == 'youtube'][-50:]
                if ids:
                    r = call(NET['yt'] + '/videos?part=statistics&id=' + ','.join(e['id'] for e in ids), headers={'Authorization': 'Bearer ' + token('youtube')}).get('items', [])
                    views = {v['id']: int(v.get('statistics', {}).get('viewCount') or 0) for v in r}
                    write_json(HISTORY, [{**e, 'views': views[e['id']]} if e['id'] in views else e for e in history()])
                    lost = [e['id'] for e in ids if e['id'] not in views and not e.get('gone')]
                    if lost and (views or len(ids) == 1):                         # asked once more by itself before it counts as deleted
                        there = {v['id'] for v in call(NET['yt'] + '/videos?part=id&id=' + ','.join(lost), headers={'Authorization': 'Bearer ' + token('youtube')}).get('items', [])}; mark_gone('youtube', [k for k in lost if k not in there])
            else:
                a = vault.info('instagram'); r = call(f'{NET["fb"]}/{a["id"]}?fields=username,followers_count,media_count', headers={'Authorization': 'Bearer ' + token('instagram')})
                for e in [e for e in history() if e['platform'] == 'instagram' and not e.get('gone')][-25:]:
                    try:
                        call(f'{NET["fb"]}/{e["id"]}?fields=id', headers={'Authorization': 'Bearer ' + token('instagram')})
                    except PostError as x:
                        if x.reason == '100':
                            mark_gone('instagram', [e['id']])
                q = {}
                try:                                                              # answers only when the app may post: then nothing is wrong any more
                    x = (call(f'{NET["fb"]}/{a["id"]}/content_publishing_limit?fields=quota_usage,config', headers={'Authorization': 'Bearer ' + token('instagram')}).get('data') or [{}])[0]
                    q = {'problem': '', 'quota': {'used': int(x.get('quota_usage') or 0), 'limit': int((x.get('config') or {}).get('quota_total') or 0), 'at': time.time()}}
                except PostError as x:
                    if x.auth:
                        raise
                vault.put('instagram', {'followers': int(r.get('followers_count') or 0), 'posts': int(r.get('media_count') or 0), 'seen': time.time(), **q})
        except (PostError, ValueError, KeyError) as e:
            if getattr(e, 'auth', False):
                vault.put(pf, {'problem': str(e)})


# ---------------------------------------------------------------- what is written under the video, and whether it may go out
HISTORY = paths.DATA / 'posted.json'                                              # outlives the projects: titles, ideas and links of everything that was posted


def history():
    return read_json(HISTORY, [])


def clean(t, n):
    t = re.sub(r'[ \t]+', ' ', str(t or '').replace('<', '(').replace('>', ')')).strip()
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0].rstrip(' ,.;:-') + '…'


# the feeds a video of each kind belongs to, the biggest first
BROAD = {'body': ('humanbody', 'health', 'science', 'healthfacts', 'anatomy', 'bodyfacts', 'biology', 'healthtips'), 'history': ('history', 'truestory', 'indianhistory', 'historyfacts', 'itihas', 'documentary', 'storytelling', 'historical'),
         'map': ('geography', 'maps', 'worldmap', 'geopolitics', 'geographyfacts', 'world', 'upsc', 'worldfacts'), 'money': ('money', 'business', 'finance', 'economy', 'businessstory', 'paisa', 'moneyfacts', 'businesscasestudy'),
         'case': ('mystery', 'truestory', 'unsolved', 'rahasya', 'truecrime', 'unsolvedmystery', 'casestudy', 'suspense'), 'scale': ('science', 'space', 'universe', 'sciencefacts', 'astronomy', 'comparison', 'antariksh', 'brahmand'),
         'versus': ('comparison', 'facts', 'versus', 'vs', 'thenandnow', 'factsinhindi', 'interestingfacts', 'compare'), 'quiz': ('quiz', 'generalknowledge', 'gk', 'gkquiz', 'gkinhindi', 'quiztime', 'brainteaser', 'upsc'),
         'decide': ('truestory', 'whatwouldyoudo', 'survival', 'suspense', 'sachikahani', 'storytime', 'decision', 'thriller'),
         'machine': ('howitworks', 'engineering', '3danimation', 'mechanical', 'science', 'engineeringfacts', 'explained', 'technology'), 'tale': ('truestory', 'animatedstory', '3danimation', 'history', 'storytime', 'unbelievable', 'sachikahani', 'historyfacts'),
         'cartoon': ('cartoon', 'animation', 'animatedstory', 'cartoonstory', 'kahani', 'hindikahani', 'hindistory', 'animatedshorts', 'storytime', 'cartoonvideo'), 'how': ('howitworks', 'science', 'engineering', 'sciencefacts', 'technology', 'explained', 'knowledge', 'education'),
         'imagine': ('whatif', 'science', 'sciencefacts', 'kyahogaagar', 'imagination', 'universe', 'knowledge', 'facts'), 'life': ('biography', 'inspiration', 'truestory', 'lifestory', 'motivation', 'indianheroes', 'realstory', 'inspiring'),
         'nature': ('wildlife', 'nature', 'animals', 'animalfacts', 'wildlifefacts', 'junglelife', 'amazinganimals', 'naturefacts')}
BROAD.update({'any': ('facts', 'knowledge', 'didyouknow', 'interestingfacts', 'storytime', 'explained', 'truestory', 'gk'), 'city': ('travel', 'incredibleindia', 'heritage', 'history', 'places', 'indianhistory', 'hiddenplaces', 'travelindia'), 'rank': ('top5', 'facts', 'countdown', 'worldrecord', 'top5facts', 'amazingfacts', 'comparison', 'gk'),
              'myth': ('mythvsfact', 'facts', 'mythbusting', 'science', 'sciencefacts', 'truth', 'factcheck', 'knowledge'), 'origin': ('originstory', 'history', 'invention', 'facts', 'historyfacts', 'didyouknow', 'explained', 'truestory'), 'rise': ('business', 'casestudy', 'businessstory', 'startup', 'riseandfall', 'brand', 'finance', 'businesscasestudy'),
              'day': ('history', 'storytime', 'dayinthelife', 'truestory', 'historyfacts', 'immersive', 'life', 'facts'), 'secret': ('facts', 'didyouknow', 'hiddendetails', 'everydayfacts', 'science', 'design', 'amazingfacts', 'knowledge'), 'ritual': ('culture', 'festival', 'tradition', 'indianculture', 'sanskriti', 'india', 'history', 'facts'), 'future': ('future', 'technology', 'science', 'futuretech', 'innovation', 'engineering', 'space', 'tech')})
EVERYWHERE = {'hindi': ('hindishorts', 'factsinhindi', 'hindifacts', 'india', 'kahani'), 'gujarati': ('gujaratishorts', 'gujarat', 'gujju', 'india', 'varta'), None: ('facts', 'learn', 'storytime', 'explained', 'didyouknow')}
MOST = 25                                              # hashtags under a YouTube video. Above 60 YouTube ignores all of them (support.google.com/youtube/answer/6390658)
FILM = {'en': 'Full film', 'hinglish': 'Poori film', 'hi': 'पूरी फ़िल्म', 'gu': 'આખી ફિલ્મ'}
MORE = {'en': 'More stories like this', 'hinglish': 'Aisi aur kahaniyan', 'hi': 'ऐसी और कहानियाँ', 'gu': 'આવી વધુ વાર્તાઓ'}


SEND = {'en': ('Follow {h} for the next story, and send this one to a friend who should know it.', 'Send this to someone who does not know it yet. Follow {h} for more.'),
        'hinglish': ('Agli kahani ke liye {h} ko follow karein, aur yeh video us dost ko bhejiye jise yeh pata hona chahiye.', 'Yeh video use bhejiye jise yeh abhi tak nahi pata. Aur kahaniyon ke liye {h} ko follow karein.'),
        'hi': ('अगली कहानी के लिए {h} को फ़ॉलो करें, और यह वीडियो उस दोस्त को भेजिए जिसे यह पता होना चाहिए।', 'यह वीडियो उसे भेजिए जिसे यह अभी तक नहीं पता। और कहानियों के लिए {h} को फ़ॉलो करें।'),
        'gu': ('આગળની વાત માટે {h} ને ફોલો કરો, અને આ વિડિયો એ મિત્રને મોકલો જેને આ ખબર હોવી જોઈએ.', 'આ વિડિયો એને મોકલો જેને આ હજી ખબર નથી. વધુ વાતો માટે {h} ને ફોલો કરો.')}


def hashtags(sb, end, most=MOST):
    """20 to 25 for YouTube, all of them about this video: first its subject and its topic (the first three are shown beside the title), then its searches in one
    word, then the feeds of its kind and language. Instagram takes five and shows no more, so it gets the best five."""
    lang = {'hi': 'hindi', 'hinglish': 'hindi', 'gu': 'gujarati'}.get(sb.get('language')); join = lambda t: ''.join(w[:1].upper() + w[1:] if ' ' in str(t).strip() else w for w in re.findall(r'[\w\u0900-\u097f\u0a80-\u0aff]+', str(t)))
    broad = BROAD.get(sb.get('format'), ('facts',)); film = [x for x in (lang, *EVERYWHERE[lang]) if x and not (sb.get('format') == 'cartoon' and 'fact' in x)]; bad = ('reels', 'viral', 'trending', 'fyp', 'foryou'); own = [t for t in map(join, [*(sb.get('hashtags') or []), *(sb.get('tags') or [])]) if 2 < len(t) <= 26 and t.lower() not in bad]
    if most <= 5:                                      # no two that say the same
        own = own[:1] + [t for t in own[1:] if not (t.lower() in own[0].lower() or own[0].lower() in t.lower()) and t.lower() not in ('shorts', *broad, lang)]; pool = [*own[:2], broad[0], lang, end, *own[2:], *broad[1:]]
    else:
        pool = [*own[:2], end, broad[0], lang, *own[2:most - 11], *broad[1:], *film, *own[most - 11:], *(['ytshorts', 'youtubeshorts'] if end == 'shorts' else [])]
    out = []
    for t in pool:
        if t and '#' + t.lower() not in [x.lower() for x in out]:
            out.append('#' + t)
    return out[:most]


def names(credits):
    """one line with the people whose licence asks to be named (CC BY, CC BY-SA); public domain and CC0 need nobody."""
    who_all = []
    for c in credits:                                                            # "Title - Author, LICENCE, address"
        m = re.match(r'(.*?),\s*((?:CC[ -])?BY(?:-SA)?[ -][\d.]+)', c, re.I)
        if m:
            what, _, who = m[1].rpartition(' - '); who = who if who.strip().lower() not in ('', 'unknown', 'anonymous') else re.sub(r'\.\w{3,4}$', '', what)
            who = re.sub(r'^The original uploader was (.*?)(?: at .*)?\.?$', r'\1', who); who = re.sub(r'^https?://(?:www\.)?(.*?)/?$', r'\1', who); team = who.split(', ')
            who = f'{team[0]} and others' if len(team) > 2 else who; who_all.append(f'{clean(who, 60)} ({m[2].upper() if m[2].upper().startswith("CC") else "CC " + m[2].upper()})')
        elif g := re.search(r'Government of India, GODL-India, (?:https://)?(\S+)', c):
            who_all.append(f'Government of India (GODL-India, {g[1]})')
        elif 'HuBMAP' in c:
            who_all.append('3D organs: HuBMAP (CC BY 4.0)')
        elif 'ElevenLabs' in c:
            who_all.append('Voice: ElevenLabs.io')
    return 'Photos: ' + ', '.join(dict.fromkeys(who_all)) if who_all else ''


def texts(p: Path):
    """title, YouTube description and Instagram caption: what the video is about, the chapters of a long film, where to find more, and the
    hashtags at the very end. The names of the photographers stand small in the last picture of the film itself (render.py), not here."""
    sb = read_json(p / 'storyboard.json', {}); own = read_json(p / 'publish.json', {})
    text = own.get('text') or sb.get('description', ''); title = clean(own.get('title') or sb.get('yt_title') or sb.get('title') or 'Video', 100); lang = sb.get('language', 'en')
    wide = bool(sb.get('wide')); ch = chapters(p); who = 'Narration: AI voice (Supertonic 3).' if read_json(p / 'words.json', {}).get('_model') == 'supertonic-3' else ''; at = str((vault.info('youtube') or {}).get('handle') or ''); more = f'{MORE.get(lang, MORE["en"])}: {at}' if at.startswith('@') else ''
    tags = hashtags(sb, '' if wide else 'shorts'); ask = clean(sb.get('ask'), 160)
    if more and wide and sb.get('hashtags'):                  # below a film an address can be tapped: it opens the channel with the subscribe question
        more = f'{MORE.get(lang, MORE["en"])}: https://www.youtube.com/{at}?sub_confirmation=1'
    from . import ends, series, shorts
    film = shorts.film_link(read_json(p / 'request.json', {})); also = sb.get('also') or {}; part = series.lines(p, read_json(p / 'request.json', {}), lang)
    if also and not any(e.get('id') == also.get('id') and not e.get('gone') for e in history()):
        also = {}
    more = '\n'.join(x for x in (*part, ask, also and f'{ends.NEXT.get(lang, ends.NEXT["en"])}: {also["url"]}', film and f'{FILM.get(lang, FILM["en"])}: {film}', more) if x)
    def body(first, more):
        rest = '\n\n'.join(x for x in ('\n'.join(ch), more) if x); end = ' '.join(tags); room = 4850 - len(clean_lines(first, 1500)) - len(rest) - len(end)
        return '\n\n'.join(x for x in (clean_lines(first, 1500), rest, clean(who, max(0, room)), end) if x)
    # Instagram: the first line is all people see before "more"; then the story, a question, one line that asks to follow and to send it on (reshares count most there)
    me = str((vault.info('instagram') or {}).get('handle') or ''); go = SEND.get(lang, SEND['en'])[int(sha(p.name)[:4], 16) % 2].format(h=me) if me.startswith('@') else ''; head = re.sub(r'\s*#\S+', '', title).strip(); text1 = clean_lines(text, 1200)
    low = [x for x in ('\n'.join(series.lines(p, read_json(p / 'request.json', {}), lang, False)), '' if ask and ask in text1 else ask, go, clean(who, 800), ' '.join(hashtags(sb, '', 5))) if x]
    cap = '\n\n'.join(x for x in ('' if text1.lower().startswith(head.lower()[:30]) else head, clean_lines(text, max(200, 2100 - len(head) - sum(len(x) + 2 for x in low))) if len(text1) + len(head) + sum(len(x) + 2 for x in low) > 2100 else text1, *low) if x)
    used, keep = 0, []
    for t in dict.fromkeys(clean(str(t).lstrip('#'), 60) for t in sb.get('tags') or []):      # YouTube: all tags together at most 500 characters, those with spaces count two more
        used += len(t) + 3
        if t and used <= 450:
            keep.append(t)
    en = english(p); out = {'title': title, 'text': text, 'description': body(text, more), 'caption': cap, 'tags': keep, 'language': 'hi' if lang == 'hinglish' else lang}
    if en:
        out['english'] = {'title': en['title'], 'description': body(en['text'], f'{MORE["en"]}: {at}' if at.startswith('@') else '')}
    return out


def english(p: Path, make=False):
    """the title and the text in English, for viewers who use YouTube in English. Written once, when the video is finished; kept in english.json."""
    sb = read_json(p / 'storyboard.json', {}); own = read_json(p / 'publish.json', {})
    if sb.get('language', 'en') == 'en':
        return None
    title = own.get('title') or sb.get('yt_title') or sb.get('title') or ''; text = own.get('text') or sb.get('description', ''); f = p / 'english.json'; k = sha(title, text)[:16]; d = read_json(f, {})
    if d.get('k') == k:
        return d
    if not make or not title:
        return None
    from . import llm
    def ok(d):
        t, x = clean(d.get('title'), 100), clean_lines(str(d.get('text') or ''), 1200)
        if len(t) < 8 or not t.isascii() and sum(c.isascii() for c in t) < .8 * len(t):
            raise ValueError('title must be English')
        return {'title': t, 'text': x}
    try:
        d = llm.complete_json(f'Rewrite this YouTube title and description in natural English for viewers outside India. Same facts and same curiosity, nothing added, no clickbait lies. Title at most 65 characters, the subject in the first words.\nTITLE: {title}\nDESCRIPTION: {text}\nReturn ONLY JSON: {{"title": "...", "text": "..."}}', ok, fast=True, stage='english', repairs=1)
    except Exception as e:
        log(f'no English title this time ({str(e)[:100]})', 'publish', 'warn'); return None
    d['k'] = k; write_json(f, {**read_json(f, {}), **d}); return d


def clean_lines(t, n):
    return clean('\n'.join(clean(l, 4000) for l in t.splitlines()), n) if len(t) > n else '\n'.join(clean(l, 4000) for l in t.splitlines()).strip()


def fits(p: Path):
    """where this video can go: Instagram takes upright videos of up to three minutes."""
    return ['youtube'] if paths.is_wide(p) else ['youtube', 'instagram']


def chapters(p: Path):
    """"0:00 Title" lines; YouTube turns them into chapters when there are at least three of ten seconds or more."""
    sb = read_json(p / 'storyboard.json', {}); at = {t['id']: t['start'] for t in read_json(p / 'timeline.json', {}).get('shots', [])}
    rows = [(0 if not i else at.get(sb['shots'][c['shot']]['id'], 0), c['title']) for i, c in enumerate(sb.get('chapters') or []) if c['shot'] < len(sb['shots']) and c['title']]
    return [f'{int(t // 60)}:{int(t % 60):02d} {n}' for t, n in rows] if len(rows) > 2 and all(b[0] - a[0] >= 10 for a, b in zip(rows, rows[1:])) else []


def checks(p: Path):
    """[(blocks, sentence)]: what somebody should know before this video goes out. Full auto posts only videos without a blocking line."""
    from . import doctor, series
    f = read_json(p / 'final.json', {}); qa = read_json(p / 'qa.json', {}); s = voice.about(p); out = []
    if not paths.final(p).exists() or not f:
        return [(True, 'The video is not finished.')]
    if not f.get('ok'):
        out.append((True, 'The finished file did not pass its technical check.'))
    if f.get('stale'):
        out.append((True, 'Your last changes are not in this video yet.'))
    if qa.get('critical') or qa.get('vision_critical'):
        out.append((True, 'A scene did not pass the picture check.'))
    if s['sync'] == 'twice':
        out.append((True, 'The voice says a sentence twice. Open the video and press Fix the timing.'))
    if s['sync'] in ('old', 'estimated'):
        out.append((True, 'Voice and scenes were not checked together. Open the video and press Fix the timing.'))
    if paths.is_wide(p) and (f.get('duration') or 0) > 895:
        out.append((False, 'Longer than 15 minutes: YouTube takes it only from a channel with a verified phone number.'))
    if not paths.is_wide(p) and (f.get('duration') or 0) > 180:
        out.append((True, 'Longer than 3 minutes: YouTube will not treat it as a Short.'))
    if s['voice'] and not s['voice'].startswith(('Gemini', 'your')):
        out.append((True, 'Not read by the Google voice. Open the video and press Record it with the best voice.'))
    for k, q in series.before(p.name):                                          # the parts of a series go out in their order
        if not any(v.get('state') == 'live' for v in posted(q).values()) and read_json(q / 'publish.json', {}).get('state') != 'approved':
            out.append((True, f'Part {k} of this series is not online yet. Upload it first, so that viewers can follow the story.')); break
    c = doctor.about(p)
    if c and c['left']:
        out.append((True, f'The last check found something it could not repair: {c["left"][0][:110]}'))
    return out


def ai_pictures(p: Path):
    return any(m.get('source') == 'ai' for m in read_json(p / 'media' / 'manifest.json', {}).values())


# ---------------------------------------------------------------- YouTube
def _yt_find(title, since):
    """a video of ours that arrived although the answer got lost."""
    a = {'Authorization': 'Bearer ' + token('youtube')}
    up = call(NET['yt'] + '/channels?part=contentDetails&mine=true', headers=a)['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    try:
        items = call(NET['yt'] + f'/playlistItems?part=snippet,contentDetails&maxResults=15&playlistId={up}', headers=a).get('items', [])
    except PostError as e:
        if e.code == 404:                                                        # a brand-new channel has no list yet
            return None
        raise
    for i in items:
        at = time.mktime(time.strptime(i['snippet']['publishedAt'][:19], '%Y-%m-%dT%H:%M:%S')) - time.timezone
        if i['snippet']['title'].strip() == title.strip() and at > since - 300:
            return i['contentDetails']['videoId']


def youtube(p: Path, t, st, save, privacy='public', aim=0):
    when = {'publishAt': datetime.datetime.fromtimestamp(aim, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} if aim else {}        # YouTube itself makes it public at that time, also when this PC is off
    from . import drive
    video = drive.full(p); size = video.stat().st_size; vid = st.get('id')
    if not vid and st.get('started'):                                            # an earlier try stopped half way
        vid = _yt_find(t['title'], st['started'])
    if not vid:
        meta = {'snippet': {'title': t['title'], 'description': t['description'], 'tags': t['tags'], 'categoryId': '27', 'defaultLanguage': t['language'], 'defaultAudioLanguage': t['language']},
                'status': {'privacyStatus': 'private' if aim else privacy, **when, 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': ai_pictures(p), 'embeddable': True, 'license': 'youtube'}}
        if t.get('english'):                                                     # shown to viewers who use YouTube in English
            meta['localizations'] = {'en': t['english']}
        sess = st.get('session') if st.get('size') == size and time.time() - st.get('started', 0) < 6 * 86400 else ''; at = -1 if sess else 0; slow = 0
        while not vid:
            try:
                auth = {'Authorization': 'Bearer ' + token('youtube')}
                if not sess:
                    save(started=time.time(), size=size)
                    _, h, _ = call(NET['yt_up'] + f'/videos?uploadType=resumable&part=snippet,status{",localizations" if t.get("english") else ""}', json.dumps(meta, ensure_ascii=False).encode(),
                                   {**auth, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': str(size), 'X-Upload-Content-Type': 'video/mp4'}, 'POST', full=True)
                    sess = h.get('Location') or ''; host = urllib.parse.urlsplit(sess)
                    if not (_T and sess.startswith(_T) or host.scheme == 'https' and host.hostname and host.hostname.endswith('.googleapis.com')):
                        raise PostError('YouTube gave no upload address', retry=True)
                    save(session=sess); at = 0
                if at < 0:                                                       # where did it stop?
                    code, h, r = call(sess, b'', {**auth, 'Content-Range': f'bytes */{size}'}, 'PUT', full=True)
                else:
                    with open(video, 'rb') as f:
                        f.seek(at); part = f.read(CHUNK)
                    save(pct=round(100 * at / size))
                    code, h, r = call(sess, _Counted(io.BytesIO(part), len(part)), {**auth, 'Content-Type': 'video/mp4', 'Content-Length': str(len(part)), 'Content-Range': f'bytes {at}-{at + len(part) - 1}/{size}'}, 'PUT', STALL, full=True)
                if code == 308:
                    m = re.search(r'-(\d+)', h.get('Range') or ''); at = int(m[1]) + 1 if m else 0; slow = 0
                    log(f'YouTube: {round(at / 1e6)} of {round(size / 1e6)} MB', 'youtube', pct=5 + int(75 * at / size)); continue
                vid = r.get('id')
                if not vid:
                    raise PostError('YouTube did not confirm the video', retry=True)
            except PostError as e:
                if e.code in (404, 410) and sess:                                # the upload address has expired
                    vid = _yt_find(t['title'], st.get('started', time.time())); sess = ''; at = 0; save(session='')
                    if vid:
                        break
                    slow += 1
                    if slow > 2:
                        raise
                    continue
                slow += 1
                if e.code == 401 and slow < 3:
                    _tok.pop('youtube', None); continue
                if not e.retry or e.wait or slow > 5:
                    raise
                time.sleep(WAIT * min(60, 3 * 2 ** slow)); at = -1 if sess else 0
    save(id=vid, url=f'https://www.youtube.com/watch?v={vid}' if paths.is_wide(p) else f'https://www.youtube.com/shorts/{vid}', state='checking', session='', pct=100); log('YouTube has the video, waiting for it to be processed', 'youtube', pct=85)
    s = {}
    for k in range(24):
        items = call(NET['yt'] + f'/videos?part=status&id={vid}', headers={'Authorization': 'Bearer ' + token('youtube')}).get('items') or [{}]; s = items[0].get('status', {})
        if s.get('uploadStatus') != 'uploaded' and s:
            break
        time.sleep(WAIT * 8)
    if s.get('uploadStatus') in ('rejected', 'failed', 'deleted'):
        raise PostError(f'YouTube refused the video: {s.get("rejectionReason") or s.get("failureReason") or s["uploadStatus"]}')
    save(cover=_cover(p, vid))
    if aim:
        return {'privacy': 'public', 'publish_at': aim, 'note': '' if s.get('publishAt') or s.get('privacyStatus') == 'public' else 'YouTube did not keep the publishing time: open YouTube Studio and make the video public'}
    real = s.get('privacyStatus') or privacy
    return {'privacy': real, 'note': '' if real == privacy else f'YouTube shows it as "{real}": open YouTube Studio to see why'}


def cover(p: Path):
    out = p / 'cover.jpg'
    if not out.exists():
        run(['ffmpeg', '-v', 'error', '-y', '-ss', '1.2', '-i', paths.film(p), '-frames:v', '1', '-q:v', '3', out])
    return out


def _cover(p, vid):
    """the chosen thumbnail -> 'set', or 'refused' while the channel's phone number is not verified."""
    try:
        call(NET['yt_up'] + f'/thumbnails/set?videoId={vid}', cover(p).read_bytes(), {'Authorization': 'Bearer ' + token('youtube'), 'Content-Type': 'image/jpeg'}, 'POST'); log('YouTube took the thumbnail', 'youtube'); return 'set'
    except (PostError, RuntimeError, OSError) as e:
        log(f'YouTube did not take the thumbnail: {e}. Verify the phone number of the channel on youtube.com/verify; the studio sends it again by itself', 'youtube', 'warn'); return 'refused' if getattr(e, 'code', 0) == 403 else 'failed'


def send_cover(p: Path):
    """for a video that is online already."""
    d = posted(p); st = d.get('youtube', {})
    if st.get('state') != 'live' or not st.get('id'):
        raise ValueError('this video is not on YouTube yet')
    r = _cover(p, st['id']); write_json(p / 'posted.json', {**posted(p), 'youtube': {**st, 'cover': r, 'cover_at': time.time()}})
    if r != 'set':
        raise ValueError('YouTube did not take the thumbnail. Verify the phone number of your channel on youtube.com/verify first, then try again')
    return r


def late_covers():
    """thumbnails YouTube refused before the phone number was verified: tried again twice a day for two weeks."""
    for f in paths.OUTPUT.glob('*/posted.json'):
        st = read_json(f, {}).get('youtube', {})
        if st.get('state') == 'live' and st.get('cover') != 'set' and time.time() - st.get('live', 0) < 14 * 86400 and time.time() - st.get('cover_at', st.get('live', 0)) > 11 * 3600:
            try:
                send_cover(f.parent)
            except (ValueError, PostError):
                return                                                            # still refused: the others would be too


# ---------------------------------------------------------------- Instagram
class _Counted:
    """a file that reports how much of it was sent."""
    def __init__(self, f, size):
        self.f, self.size, self.sent, self.told = f, size, 0, 0 if size > CHUNK else size

    def read(self, n=-1):
        b = self.f.read(1 << 18); self.sent += len(b)
        if self.sent - self.told > self.size / 8:
            self.told = self.sent; log(f'Instagram: {round(self.sent / 1e6)} of {round(self.size / 1e6)} MB', 'instagram', pct=5 + int(60 * self.sent / self.size))
        return b


def _ig_find(ig, caption, since, auth):
    for m in call(f'{NET["fb"]}/{ig}/media?fields=id,permalink,caption,timestamp&limit=10', headers=auth).get('data', []):
        at = time.mktime(time.strptime(m['timestamp'][:19], '%Y-%m-%dT%H:%M:%S')) - time.timezone
        if re.sub(r'\s+', '', m.get('caption') or '')[:200] == re.sub(r'\s+', '', caption)[:200] and at > since - 300:
            return m


# width, kbit/s, quality of the first, second ... attempt. Instagram's upload computer gives up when its work on a video takes more than about 30 s, and it is often slow (measured:
# a 2 minute film never got through in 1080 or 720 lines, in 540 about every second time). So: a file it can manage, and a fresh attempt at once instead of waiting for a stuck one.
IG_STEPS = {'short': ((720, 1600, 24),) * 3 + ((540, 900, 26),) * 3, 'long': ((540, 900, 26),) * 6}       # not more: Instagram counts the attempts
PIECE = 4 << 20


def _ig_send(box, part, size):
    """the file in pieces, so that a slow line never runs into a time limit. After the last piece Instagram works on the video; when that takes long it answers
    "Request processing failed" although the video is often ready a little later. So that answer is no failure yet: the state of the video decides."""
    at, slow, told = 0, 0, 0; url = f'{NET["fb_up"]}/{box}'; auth = {'Authorization': 'OAuth ' + token('instagram')}
    with open(part, 'rb') as f:
        while at < size:
            f.seek(at); b = f.read(PIECE); last = at + len(b) >= size
            try:
                call(url, b, {**auth, 'offset': str(at), 'file_size': str(size), 'Content-Length': str(len(b)), 'Content-Type': 'application/octet-stream'}, 'POST', 180); at += len(b); slow = 0
            except PostError as e:
                if e.auth or e.code in (401, 403):
                    raise
                if last and e.reason == 'ProcessingFailedError':
                    return False
                slow += 1
                if slow > 4:
                    raise
                time.sleep(WAIT * 3 * slow)
                try:                                                             # how much did it really get?
                    got = int(call(url, headers=auth, timeout=60).get('offset', at))
                    if last and at and not got:                                  # only the answer got lost: it is already at work
                        return True
                    at = got
                except (PostError, ValueError, TypeError):
                    pass
            if at - told > size / 8:
                told = at; log(f'Instagram: {round(at / 1e6)} of {round(size / 1e6)} MB', 'instagram', pct=5 + int(60 * at / size))
    return True


def instagram(p: Path, t, st, save, privacy='public', aim=0):
    ig = (vault.info('instagram') or {}).get('id'); auth = {'Authorization': 'Bearer ' + token('instagram')}; media = None; box = st.get('container')
    state = lambda c: call(f'{NET["fb"]}/{c}?fields=status_code,status', headers=auth)
    if box:                                                                      # an earlier try: ask Instagram how far it came
        try:
            code = state(box).get('status_code')
        except PostError as e:
            if e.auth or e.retry:
                raise
            code = 'EXPIRED'
        if code == 'PUBLISHED' or st.get('publishing'):
            media = _ig_find(ig, t['caption'], st.get('started', 0), auth)
            if not media and code == 'PUBLISHED':
                raise PostError('Instagram says it is published, but it is not in the list yet', retry=True)
        if not media and (code not in ('FINISHED', 'IN_PROGRESS') or not st.get('sent') or code == 'IN_PROGRESS' and time.time() - st.get('started', 0) > 900):       # stuck: a new one, with a lighter file
            box = None
    if not media:
        s = {}; steps = [None] if box else []                                       # None: the one Instagram already has
        dur = float((read_json(p / 'final.json', {}) or {}).get('duration') or 999); steps += IG_STEPS['short' if dur <= 75 else 'long']; part, made = p / 'instagram.part.mp4', None; src = None
        try:
            for n, step in enumerate(steps):
                if step:
                    src = src or insta.video(p)
                    if step != made:                                                 # Instagram asks for: no edit list, index at the front, sound up to 128 kbit/s
                        wide, rate, crf = made = step
                        run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-map', '0:v', '-map', '0:a', '-vf', f'scale={wide}:-2', '-c:v', 'libx264', '-preset', 'fast', '-crf', str(crf), '-maxrate', f'{rate}k', '-bufsize', f'{2 * rate}k', '-pix_fmt', 'yuv420p', '-g', '60', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-use_editlist', '0', '-movflags', '+faststart', part])
                    size = part.stat().st_size
                    if size > 300_000_000:
                        raise PostError('the file is larger than the 300 MB Instagram allows')
                    r = call(f'{NET["fb"]}/{ig}/media', {'media_type': 'REELS', 'upload_type': 'resumable', 'caption': t['caption'], 'share_to_feed': 'true', 'thumb_offset': '1200', 'is_ai_generated': 'true'}, auth); box = r['id']
                    save(container=box, started=time.time(), sent=False, publishing=False)
                    clean = _ig_send(box, part, size)
                    save(sent=True)
                else:
                    clean = False
                log('Instagram has the video, waiting for it to be processed', 'instagram', pct=70)
                for k in range(40 if clean else 5):                                  # not clean: it gave up. Sometimes the video is ready all the same, a moment later
                    s = state(box)
                    if s.get('status_code') in ('FINISHED', 'ERROR', 'EXPIRED', 'PUBLISHED'):
                        break
                    time.sleep(WAIT * 5)
                if clean or s.get('status_code') != 'IN_PROGRESS':
                    break
                if n < len(steps) - 1:
                    log(f'Instagram got stuck on the video; sending it afresh ({n + 2} of {len(steps)})', 'instagram')
        finally:
            part.unlink(missing_ok=True)
        if s.get('status_code') in ('ERROR', 'EXPIRED'):
            save(container='', sent=False); raise PostError(f'Instagram could not process the video: {str(s.get("status") or s["status_code"])[:200]}', retry=True)
        if s.get('status_code') == 'IN_PROGRESS':
            raise PostError('Instagram did not get this video processed; that is a known trouble on its side, and it is tried again later', retry=True)
        save(publishing=True)
        try:
            media = {'id': call(f'{NET["fb"]}/{ig}/media_publish', {'creation_id': box}, auth, timeout=180)['id']}
        except PostError as e:
            if not e.retry:
                save(publishing=False); raise
            time.sleep(WAIT * 10); media = _ig_find(ig, t['caption'], st.get('started', 0), auth)        # the answer got lost: look before trying again
            if not media:
                raise
    url = media.get('permalink')
    if not url:
        try:
            url = call(f'{NET["fb"]}/{media["id"]}?fields=permalink', headers=auth).get('permalink')
        except PostError:
            pass
    (p / insta.FILE).unlink(missing_ok=True)                                     # it is online: the copy is not needed any more
    save(id=media['id'], url=url or (vault.info('instagram') or {}).get('url', ''), container='', publishing=False)
    return {'privacy': 'public', 'note': ''}


# ---------------------------------------------------------------- one video, every platform that was asked for
TRY_AGAIN = (600, 1800, 7200, 21600)                                              # seconds until the next automatic try


def playlist(vid, s):
    """the parts of a series in one playlist, so that one leads to the next. Needs the extra permission; without it nothing happens."""
    from . import auto, series
    if 'comments' not in ((vault.info('youtube') or {}).get('rights') or []):
        return False
    try:
        h = {'Authorization': 'Bearer ' + token('youtube'), 'Content-Type': 'application/json; charset=UTF-8'}; body = lambda d: json.dumps(d, ensure_ascii=False).encode(); pid = series.playlist(s['id'])
        if not pid:
            pid = call(NET['yt'] + '/playlists?part=snippet,status', body({'snippet': {'title': clean(s['name'], 100)}, 'status': {'privacyStatus': auto.settings()['privacy']}}), h, 'POST')['id']; series.playlist(s['id'], pid)
            for q in next((x['parts'] for x in series.all_() if x['id'] == s['id']), [])[:max(0, s.get('part', 1) - 1)]:          # parts that were online before there was a list
                if (y := q.get('video') or posted(paths.OUTPUT / (series.version(q) or '-')).get('youtube', {}).get('id')) and y != vid:
                    call(NET['yt'] + '/playlistItems?part=snippet', body({'snippet': {'playlistId': pid, 'resourceId': {'kind': 'youtube#video', 'videoId': y}}}), h, 'POST')
        call(NET['yt'] + '/playlistItems?part=snippet', body({'snippet': {'playlistId': pid, 'resourceId': {'kind': 'youtube#video', 'videoId': vid}}}), h, 'POST'); log(f'added to the playlist "{s["name"]}"', 'youtube'); return True
    except (PostError, KeyError) as e:
        log(f'not added to the playlist: {e}', 'youtube', 'warn'); return False


def posted(p: Path):
    return read_json(p / 'posted.json', {})


def publish(p: Path, only=None, privacy='public', at=0):
    want = [k for k in only or read_json(p / 'publish.json', {}).get('to') or vault.connected() if k in fits(p)]; bad = []; t = texts(p)
    if not paths.final(p).exists():
        raise RuntimeError('the video is not finished')
    for pf in want:
        d = posted(p); st = d.get(pf, {})
        if pf not in NAMES or st.get('state') == 'live':
            continue

        def save(**kw):
            st.update(kw); write_json(p / 'posted.json', {**posted(p), pf: st})
        if st.get('state') == 'gone':                                            # taken off the site by the user, and now wanted again
            st = {}
        aim = at if pf == 'youtube' and privacy == 'public' and at > time.time() + 300 else 0
        save(state='uploading', aim=aim, error='', next=0, tries=st.get('tries', 0) + 1); log(f'uploading to {NAMES[pf]}: {t["title"]}', pf, project=p.name, pct=5)
        try:
            if not vault.ready(pf):
                raise PostError(f'{NAMES[pf]} is not connected', auth=True)
            r = {'youtube': youtube, 'instagram': instagram}[pf](p, t, st, save, privacy, aim)
            save(state='live', live=time.time(), **r); req = read_json(p / 'request.json', {})
            write_json(HISTORY, history() + [{'project': p.name, 'platform': pf, 'id': st['id'], 'url': st['url'], 'title': t['title'], 'idea': req.get('idea', ''), 'format': req.get('format', ''), 'wide': paths.is_wide(p), 'at': aim or time.time(), 'views': 0}])
            if pf == 'youtube':
                from . import subs; save(subs=subs.send(p, st['id']))
            if pf == 'youtube' and req.get('series'):
                playlist(st['id'], req['series'])
            log(f'{NAMES[pf]}: {"it goes public at its time" if aim else "it is online"}, {st["url"]}' + (f' ({r["note"]})' if r['note'] else ''), pf, pct=100)
        except Exception as e:
            pe = e if isinstance(e, PostError) else PostError(str(e)[:300])
            if pe.auth:
                vault.put(pf, {'problem': str(pe)}) if vault.info(pf) else None
            again = pe.retry and st['tries'] <= len(TRY_AGAIN)
            save(state='failed', error=str(pe)[:300], auth=pe.auth, next=time.time() + (pe.wait or TRY_AGAIN[st['tries'] - 1]) if again else 0); bad.append(f'{NAMES[pf]}: {pe}')
            log(f'{NAMES[pf]}: {pe}', pf, 'warn')
    if bad:
        raise RuntimeError('; '.join(bad)[:400])
