"""A stand-in for the Google and Meta servers, on this PC only. `trouble` makes it misbehave once per entry."""
import json, re, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

now = lambda: time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime())


class Sites:
    def __init__(self):
        self.videos, self.sessions, self.boxes, self.media, self.calls, self.trouble, self.thumbs = {}, {}, {}, {}, [], [], []
        self.stats, self.curves, self.comments, self.lists, self.asked = [], {}, [], {}, []; self.captions = []; self.channel = True; self.pages = 1; self.scope = 'https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly'; self.granted = ['instagram_basic', 'instagram_content_publish', 'pages_show_list', 'pages_read_engagement']
        me = self

        class H(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            log_message = lambda *a: None

            def out(self, code, body=None, **head):
                b = json.dumps(body or {}).encode(); self.send_response(code); [self.send_header(k.replace('_', '-'), v) for k, v in head.items()]
                self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

            def drop(self):
                self.close_connection = True; self.connection.close()

            def go(self):
                u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query)); n = int(self.headers.get('Content-Length') or 0); raw = self.rfile.read(n) if n else b''
                me.calls.append((self.command, u.path)); me.handle(self, u.path, q, raw)
            do_GET = do_POST = do_PUT = go
        self.srv = ThreadingHTTPServer(('127.0.0.1', 0), H); self.srv.daemon_threads = True; self.url = f'http://127.0.0.1:{self.srv.server_port}'
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown(); self.srv.server_close()

    def hit(self, name):
        if name in self.trouble:
            self.trouble.remove(name); return True
        return False

    def handle(self, h, path, q, raw):
        gerr = lambda code, reason, msg='no': h.out(code, {'error': {'code': code, 'message': msg, 'errors': [{'reason': reason}]}}); merr = lambda code, c, msg: h.out(code, {'error': {'message': msg, 'type': 'OAuthException', 'code': c, 'fbtrace_id': 'x'}})
        form = dict(urllib.parse.parse_qsl(raw.decode('utf-8', 'replace'))) if raw[:1] not in (b'{', b'') and len(raw) < 20000 else {}; auth = h.headers.get('Authorization', '')
        if path == '/g/token':
            if self.hit('revoked'):
                return h.out(400, {'error': 'invalid_grant', 'error_description': 'Token has been expired or revoked.'})
            if form['grant_type'] == 'authorization_code':
                self.last_code = form
            return h.out(200, {'access_token': 'ya29.test', 'expires_in': 3599, 'scope': self.scope, **({'refresh_token': '1//refresh'} if form['grant_type'] == 'authorization_code' else {})})
        if path.startswith(('/yt', '/ytup')) and auth != 'Bearer ya29.test' and not path.startswith('/ytup/session/'):
            return gerr(401, 'authError')
        if path == '/yt/channels':
            return h.out(200, {'items': [{'id': 'UC1', 'snippet': {'title': 'Kahani Lab', 'customUrl': '@kahanilab'}, 'statistics': {'subscriberCount': '12', 'viewCount': '345', 'videoCount': '6'}, 'contentDetails': {'relatedPlaylists': {'uploads': 'UU1'}}}] if self.channel else []})
        if path == '/yta/reports':
            self.asked.append(q)
            if self.hit('no analytics'):
                return gerr(403, 'accessNotConfigured', 'YouTube Analytics API has not been used in project 1')
            M = q['metrics'].split(',')
            if 'engagedViews' in M and self.hit('old metric'):
                return gerr(400, 'badRequest')
            rows = [[v['id'], *(v.get(m, 0) for m in M)] for v in self.stats] if q['dimensions'] == 'video' else self.curves.get(q['filters'][7:], [])
            return h.out(200, {'columnHeaders': [{'name': n} for n in (q['dimensions'], *M)], 'rows': rows})
        if path == '/yt/commentThreads':
            if 'force-ssl' not in self.scope:
                return gerr(403, 'insufficientPermissions')
            return h.out(200, {'items': [{'snippet': {'topLevelComment': {'id': i, 'snippet': {'textDisplay': t, 'authorDisplayName': '@secret-name', 'authorChannelId': {'value': a}}}}} for i, t, a in self.comments]})
        if path == '/yt/playlists':
            i = f'PL{len(self.lists) + 1}'; self.lists[i] = {**json.loads(raw), 'videos': []}; return h.out(200, {'id': i})
        if path == '/yt/playlistItems' and h.command == 'POST':
            s = json.loads(raw)['snippet']; self.lists[s['playlistId']]['videos'].append(s['resourceId']['videoId']); return h.out(200, {'id': 'x'})
        if path == '/ytup/videos':
            if self.hit('api off'):
                return gerr(403, 'accessNotConfigured', 'YouTube Data API v3 has not been used in project 1')
            if self.hit('quota'):
                return gerr(403, 'quotaExceeded')
            sid = f's{len(self.sessions) + 1}'; self.sessions[sid] = {'meta': json.loads(raw), 'size': int(h.headers['X-Upload-Content-Length']), 'got': b'', 'id': None}
            return h.out(200, {}, Location=f'{self.url}/ytup/session/{sid}')
        if m := re.fullmatch(r'/ytup/session/(\w+)', path):
            s = self.sessions[m[1]]; rng = h.headers['Content-Range']
            if self.hit('expired'):
                return gerr(404, 'notFound')
            if self.hit('stall'):
                time.sleep(2.5); return h.drop()                 # nothing comes back: the old 10 minute wait
            if self.hit('503'):
                return h.out(503, {})
            if a := re.match(r'bytes (\d+)-(\d+)/', rng):
                assert int(a[1]) == len(s['got']), 'wrong place'
                s['got'] += raw
            if len(s['got']) < s['size']:
                if self.hit('drop'):
                    return h.drop()
                return h.out(308, None, **({'Range': f'bytes=0-{len(s["got"]) - 1}'} if s['got'] else {}))
            if not s['id']:
                s['id'] = f'vid{len(self.videos) + 1}'; self.videos[s['id']] = {**s['meta'], 'bytes': s['got'], 'at': now(), 'polls': 0}
            if self.hit('lost answer'):
                return h.drop()
            return h.out(200, {'id': s['id'], 'snippet': s['meta']['snippet'], 'status': {**s['meta']['status'], 'uploadStatus': 'uploaded'}})
        if path == '/ytup/captions':
            head, text = raw.decode().split('\r\n\r\n', 2)[1:]; s = json.loads(head.split('\r\n--')[0])['snippet']; self.captions.append((s['videoId'], s['language'], text)); return gerr(403, 'quotaExceeded') if self.hit('no captions') else h.out(200, {'id': 'c'})
        if path == '/yt/videos' and h.command == 'PUT':
            d = json.loads(raw); self.videos[d['id']]['snippet'] = d['snippet']; return h.out(200, d)
        if path == '/yt/videos' and q['part'] == 'snippet':
            return h.out(200, {'items': [{'id': v, 'snippet': self.videos[v]['snippet']} for v in q['id'].split(',') if v in self.videos]})
        if path == '/yt/videos':
            items = []
            for v in q['id'].split(','):
                if x := self.videos.get(v):
                    x['polls'] += 1; items.append({'id': v, 'status': {'uploadStatus': 'rejected', 'rejectionReason': 'duplicate'} if self.hit('rejected') else {'uploadStatus': 'uploaded' if x['polls'] < 2 else 'processed', 'privacyStatus': 'private' if self.hit('kept private') else x['status']['privacyStatus']}, 'statistics': {'viewCount': '77'}})
            return h.out(200, {'items': items})
        if path == '/yt/playlistItems':
            return h.out(200, {'items': [{'snippet': {'title': v['snippet']['title'], 'publishedAt': v['at'] + 'Z'}, 'contentDetails': {'videoId': k}} for k, v in self.videos.items()]})
        if path == '/ytup/thumbnails/set':
            self.thumbs.append((q['videoId'], len(raw))); return gerr(403, 'forbidden') if self.hit('no cover') else h.out(200, {})
        if path == '/fb/oauth/access_token':
            return h.out(200, {'access_token': 'EAAuser-short-token-12345' if q.get('code') else 'EAAuser-long-token-123456', 'expires_in': 5183944})
        if path == '/fb/me/permissions':
            return h.out(200, {'data': [{'permission': p, 'status': 'granted'} for p in self.granted]})
        if path == '/fb/me/accounts':
            return h.out(200, {'data': [{'id': f'p{i}', 'name': f'Page {i}', 'access_token': f'EAApage{i}-token-1234567890', **({'instagram_business_account': {'id': f'1784{i}', 'username': f'kahani{i}', 'followers_count': 5, 'media_count': 2}} if self.pages > 0 else {})} for i in range(1, abs(self.pages) + 1)]})
        if path == '/fb/debug_token':
            return h.out(200, {'data': {'data_access_expires_at': int(time.time()) + 90 * 86400}})
        if self.hit('190'):
            return merr(400, 190, 'Error validating access token')
        if m := re.fullmatch(r'/fb/(1784\d+)/media', path):
            if h.command == 'GET':
                return h.out(200, {'data': [{'id': k, **v} for k, v in self.media.items()]})
            if self.hit('ig busy'):
                return h.out(400, {'error': {'message': 'Application request limit reached', 'type': 'OAuthException', 'code': 4, 'fbtrace_id': 'x'}})
            box = f'box{len(self.boxes) + 1}'; self.boxes[box] = {**form, 'bytes': b'', 'polls': 0, 'code': 'IN_PROGRESS'}; return h.out(200, {'id': box, 'uri': 'https://rupload.facebook.com/x'})
        if m := re.fullmatch(r'/fbup/(\w+)', path):
            assert auth.startswith('OAuth EAApage'); b = self.boxes[m[1]]
            if h.command == 'GET':
                return h.out(200, {'offset': len(b['bytes'])})
            assert int(h.headers['offset']) == len(b['bytes']), 'wrong place'
            if self.hit('fb drop'):
                return h.drop()
            b['bytes'] += raw; self.pieces = getattr(self, 'pieces', 0) + 1
            if len(b['bytes']) < int(h.headers['file_size']):
                return h.out(206, {'debug_info': {'retriable': True, 'type': 'PartialRequestError', 'message': 'Partial request'}})
            if self.hit('ig slow'):
                return h.out(400, {'debug_info': {'retriable': False, 'type': 'ProcessingFailedError', 'message': 'Request processing failed'}})
            if self.hit('ig stuck'):
                b['stuck'] = True; return h.out(400, {'debug_info': {'retriable': False, 'type': 'ProcessingFailedError', 'message': 'Request processing failed'}})
            return h.out(200, {'success': True, 'message': 'Upload successful.'})
        if path.endswith('/media_publish'):
            b = self.boxes[form['creation_id']]; assert b['code'] == 'FINISHED', b['code']
            b['code'] = 'PUBLISHED'; mid = f'9{len(self.media) + 1:03d}'; self.media[mid] = {'permalink': f'https://www.instagram.com/reel/{mid}/', 'caption': b['caption'], 'timestamp': now() + '+0000'}
            return h.drop() if self.hit('ig lost answer') else h.out(200, {'id': mid})
        if m := re.fullmatch(r'/fb/(box\d+)', path):
            b = self.boxes[m[1]]; b['polls'] += 1
            if b['code'] == 'IN_PROGRESS' and b['bytes'] and b['polls'] > 1 and not b.get('stuck'):
                b['code'] = 'ERROR' if self.hit('ig error') else 'FINISHED'
            return h.out(200, {'status_code': b['code'], 'status': b['code']})
        if m := re.fullmatch(r'/fb/(9\d+)', path):
            return h.out(200, {'permalink': self.media[m[1]]['permalink']})
        if re.fullmatch(r'/fb/1784\d+', path):
            return h.out(200, {'username': 'kahani1', 'followers_count': 9, 'media_count': 3})
        h.out(404, {'error': {'message': 'unknown ' + path}})
