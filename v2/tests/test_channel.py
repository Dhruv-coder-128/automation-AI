"""Auto mode and uploads, against a stand-in for YouTube and Instagram. Run: <kit venv python> -m unittest tests.test_channel"""
import datetime, json, subprocess, sys, tempfile, time, unittest, urllib.parse
from pathlib import Path
from unittest import mock

V2 = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(V2), str(V2 / 'tests')]
from vstudio import auto, brand, jobs, paths, pipeline, publish, trending, vault, voice  # noqa: E402
from vstudio.util import read_json, write_json  # noqa: E402
from vstudio import vox  # noqa: E402
from fake_sites import Sites  # noqa: E402
vox.ready = lambda: False
from vstudio import power  # noqa: E402
power.battery = lambda: {'has': False, 'in': True, 'pct': None}                  # the tests are the same with and without a charger

CREDITS = '\n\nCredits:\n- Hammer.jpg - unknown, CC0, https://x/1\n- Road, old.jpg - Asha <b>Patel</b>, CC BY-SA 4.0, https://x/2\n- Moon - Ravi, by 2.0, https://x/3\n- Old gate.jpg - unknown, CC BY 3.0, https://x/4\n'


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.mp4 = Path(cls.tmp.name) / 'v.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=216x384:r=30', '-f', 'lavfi', '-i', 'sine=440:r=48000', '-t', '3', '-c:v', 'libx264', '-b:v', '3M', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', str(cls.mp4)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.sites = Sites(); self.addCleanup(self.sites.close); d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name); T = self.sites.url
        net = {'yta': T + '/yta', 'g_auth': T + '/g/auth', 'g_token': T + '/g/token', 'yt': T + '/yt', 'yt_up': T + '/ytup', 'fb_auth': T + '/fb/dialog', 'fb': T + '/fb', 'fb_up': T + '/fbup'}
        for obj, name, v in ((paths, 'DATA', self.d / 'data'), (paths, 'OUTPUT', self.d / 'out'), (vault, 'FILE', self.d / 'data' / 'accounts.json'), (publish, 'HISTORY', self.d / 'data' / 'posted.json'), (publish, 'NET', net), (publish, '_T', T), (publish, 'WAIT', .001), (publish, 'CHUNK', 1 << 18),
                             (auto, 'SETTINGS', self.d / 'data' / 'auto.json'), (auto, 'DAYS', self.d / 'data' / 'auto_days.json'), (publish, 'log', lambda *a, **k: None), (publish, '_tok', {}), (publish, '_pending', {})):
            m = mock.patch.object(obj, name, v); m.start(); self.addCleanup(m.stop)
        (self.d / 'out').mkdir(); jobs.init()

    def project(self, name='2026-12-23-a-aaaaaa', **req):
        p = paths.OUTPUT / name; p.mkdir(); (p / 'final_9x16.mp4').write_bytes(self.mp4.read_bytes())
        write_json(p / 'request.json', {'idea': 'idea ' + name, 'format': 'history', 'language': 'hinglish', **req}); write_json(p / 'final.json', {'ok': True, 'duration': 44.0}); write_json(p / 'qa.json', {'passed': True, 'critical': {}})
        write_json(p / 'storyboard.json', {'title': 'T', 'yt_title': 'Sach <kya> hai? ' + name[-6:], 'description': 'Ek kahani.', 'tags': ['Itihas', 'India Facts', 'x', 'y', 'z', 'w'], 'language': 'hinglish', 'shots': []})
        write_json(p / 'words.json', {'_voice': 'gemini:x', '_take': 1, '_sync': voice.SYNC, '_how': 'heard', '_heard': .99}); (p / 'metadata.md').write_text('# x\n\nEk kahani.\n\n#a\n\nNarration voice and visuals are computer generated.' + CREDITS, encoding='utf-8'); return p

    def google(self):
        url = publish.begin('youtube', '123-abc.apps.googleusercontent.com', 'GOCSPX-secret-value', 8770); q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)); publish.finish({'state': q['state'], 'code': '4/abc'}); return q

    def meta(self, more=False):
        url = publish.begin('instagram', '123456789012', 'app-secret-value-1', 8770, more); q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)); publish.finish({'state': q['state'], 'code': 'AQ'}); return q


class Accounts(Base):
    def test_youtube_sign_in(self):
        q = self.google(); a = vault.info('youtube')
        self.assertEqual((a['name'], a['handle'], a['followers'], vault.connected()), ('Kahani Lab', '@kahanilab', 12, ['youtube']))
        self.assertEqual((q['redirect_uri'], q['access_type'], q['code_challenge_method']), ('http://127.0.0.1:8770', 'offline', 'S256')); self.assertTrue(self.sites.last_code['code_verifier'])
        raw = vault.FILE.read_text(encoding='utf-8')
        for hidden in ('GOCSPX-secret-value', '1//refresh'):
            self.assertNotIn(hidden, raw if sys.platform == 'win32' else ''); self.assertNotIn(hidden, json.dumps(auto.overview()))

    def test_sign_in_problems_are_explained(self):
        with self.assertRaisesRegex(ValueError, 'too old'):
            publish.finish({'state': 'yt-foreign', 'code': 'x'})
        self.sites.channel = False
        with self.assertRaisesRegex(ValueError, 'no YouTube channel'):
            self.google()
        self.sites.channel = True; self.sites.scope = 'https://www.googleapis.com/auth/youtube.upload'
        with self.assertRaisesRegex(ValueError, 'box was not ticked'):
            self.google()
        for bad in (('youtube', '123', 'x' * 20), ('instagram', 'abc', 'x' * 20), ('youtube', '1-a.apps.googleusercontent.com', '')):
            with self.assertRaises(ValueError):
                publish.begin(*bad, 8770)
        self.assertEqual(vault.connected(), [])

    def test_instagram_sign_in(self):
        self.meta(); a = vault.info('instagram'); self.assertEqual((a['handle'], a['page'], a['id']), ('@kahani1', 'Page 1', '17841')); self.assertGreater(a['until'], time.time() + 80 * 86400)
        self.sites.pages = 2; self.meta(); self.assertEqual(len(vault.info('instagram')['choices']), 2); publish.ig_pick('17842'); self.assertEqual(vault.info('instagram')['handle'], '@kahani2')
        self.sites.pages = -1
        with self.assertRaisesRegex(ValueError, 'no Instagram account is linked'):
            self.meta()
        self.sites.pages = 0
        with self.assertRaisesRegex(ValueError, 'no Facebook Page'):
            self.meta()
        self.sites.granted.remove('instagram_content_publish')
        with self.assertRaisesRegex(ValueError, 'instagram_content_publish'):
            self.meta()


class Uploads(Base):
    def setUp(self):
        super().setUp(); self.google(); self.meta(); self.p = self.project()

    def state(self, k):
        return publish.posted(self.p)[k]

    def test_both_platforms(self):
        publish.publish(self.p); v = self.sites.videos['vid1']
        self.assertEqual(v['bytes'], self.mp4.read_bytes()); self.assertEqual(v['status'], {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': False, 'embeddable': True, 'license': 'youtube'})
        self.assertNotRegex(v['snippet']['title'] + v['snippet']['description'], '[<>]'); self.assertNotIn('Ravi', v['snippet']['description']); self.assertNotIn('computer generated', v['snippet']['description']); self.assertRegex(v['snippet']['description'].splitlines()[-1], '^#Itihas .*#shorts '); self.assertNotIn('localizations', v); self.assertEqual(v['snippet']['defaultLanguage'], 'hi')
        b = self.sites.boxes['box1']; self.assertEqual((b['media_type'], b['upload_type'], b['is_ai_generated']), ('REELS', 'resumable', 'true')); self.assertNotIn('CC BY', b['caption']); self.assertNotIn('unknown', b['caption']); self.assertNotIn('Old gate', b['caption'])
        self.assertLessEqual(b['caption'].count('#'), 5); self.assertEqual(self.sites.thumbs[0][0], 'vid1')
        self.assertEqual((self.state('youtube')['url'], self.state('instagram')['url']), ('https://www.youtube.com/shorts/vid1', 'https://www.instagram.com/reel/9001/')); self.assertEqual(len(publish.history()), 2)
        publish.publish(self.p); self.assertEqual((len(self.sites.videos), len(self.sites.media)), (1, 1))        # a second yes never posts twice
        f = self.d / 'ig.mp4'; f.write_bytes(b['bytes']); r = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(f)], capture_output=True, text=True).stdout)['streams']
        self.assertLess(int(next(s for s in r if s['codec_type'] == 'audio')['bit_rate']), 140000); self.assertNotIn(b'elst', b['bytes']); self.assertLess(b['bytes'].index(b'moov'), b['bytes'].index(b'mdat')); self.assertFalse(list(self.p.glob('*.part.mp4')))

    def test_bad_connection(self):
        self.sites.trouble = ['drop', '503', 'no cover'] + ['fb drop'] * 5
        with self.assertRaisesRegex(RuntimeError, 'Instagram'):
            publish.publish(self.p)
        self.assertEqual(self.sites.videos['vid1']['bytes'], self.mp4.read_bytes()); self.assertEqual(self.state('youtube')['state'], 'live'); self.assertGreater(self.state('instagram')['next'], time.time())
        publish.publish(self.p); self.assertEqual((len(self.sites.videos), len(self.sites.media)), (1, 1))

    def test_instagram_that_needs_longer(self):
        self.sites.trouble = ['ig slow']
        with mock.patch.object(publish, 'PIECE', 2000):
            publish.publish(self.p, ['instagram'])                                # sent in pieces; "Request processing failed" at the end is no failure
        self.assertEqual(self.state('instagram')['state'], 'live'); self.assertGreater(self.sites.pieces, 2)
        q = self.project('2026-12-23-b-bbbbbb'); n = len(self.sites.boxes); self.sites.trouble = ['ig stuck'] * 2; publish.publish(q, ['instagram'])
        self.assertEqual((publish.posted(q)['instagram']['state'], len(self.sites.boxes), len(self.sites.media)), ('live', n + 3, 2))        # stuck twice: sent afresh at once, posted once
        r = self.project('2026-12-23-c-cccccc'); self.sites.trouble = ['ig stuck'] * 6
        with self.assertRaisesRegex(RuntimeError, 'known trouble'):
            publish.publish(r, ['instagram'])
        self.assertEqual(len(self.sites.media), 2); publish.publish(r, ['instagram']); self.assertEqual((publish.posted(r)['instagram']['state'], len(self.sites.media)), ('live', 3))

    def test_what_was_deleted_on_youtube_is_not_shown_as_online(self):
        publish.publish(self.p); auto.decide(self.p, 'approved', 'now'); q = self.project('2026-12-23-b-bbbbbb'); publish.publish(q, ['youtube']); self.sites.videos.pop('vid1'); publish.refresh_numbers()
        self.assertEqual([self.state(k)['state'] for k in ('youtube', 'instagram')], ['gone', 'live']); self.assertEqual(publish.posted(q)['youtube']['state'], 'live'); self.assertEqual([bool(e.get('gone')) for e in publish.history()], [True, False, False])
        self.assertEqual(auto.missing(self.p), []); auto.decide(self.p, 'approved', 'now', to=['youtube']); self.assertEqual(auto.missing(self.p), ['youtube'])        # never again by itself, only after a new yes
        publish.publish(self.p, ['youtube']); self.assertEqual(self.state('youtube')['state'], 'live')

    def test_youtube_gets_the_publishing_time(self):
        at = int(time.time()) + 7200; publish.publish(self.p, ['youtube'], 'public', at); s = self.sites.videos['vid1']['status']; self.assertEqual(s['privacyStatus'], 'private'); self.assertTrue(s['publishAt'].endswith('Z'))
        self.assertEqual((self.state('youtube')['publish_at'], self.state('youtube')['state']), (at, 'live'))

    def test_lost_answers_never_post_twice(self):
        self.sites.trouble = ['lost answer', 'ig lost answer']; publish.publish(self.p)
        self.assertEqual((len(self.sites.videos), len(self.sites.media)), (1, 1)); self.assertEqual([self.state(k)['state'] for k in ('youtube', 'instagram')], ['live', 'live'])

    def test_window_closed_in_the_middle(self):
        real = publish.call; n = [0]

        def cut(url, *a, **k):
            if '/session/' in url:
                n[0] += 1
                if n[0] == 3:
                    raise KeyboardInterrupt
            return real(url, *a, **k)
        with mock.patch.object(publish, 'call', cut), self.assertRaises(KeyboardInterrupt):
            publish.publish(self.p, ['youtube'])
        self.assertTrue(self.state('youtube')['session']); publish.publish(self.p, ['youtube']); self.assertEqual((len(self.sites.sessions), len(self.sites.videos)), (1, 1)); self.assertEqual(self.sites.videos['vid1']['bytes'], self.mp4.read_bytes())

    def test_old_upload_address(self):
        self.sites.trouble = ['expired']; publish.publish(self.p, ['youtube']); self.assertEqual((len(self.sites.sessions), len(self.sites.videos)), (2, 1))

    def test_answers_for_the_user(self):
        for trouble, words, again, auth in (('quota', 'daily limit', True, False), ('api off', 'press Enable', False, False), ('rejected', 'duplicate', False, False), ('revoked', 'Token has been', False, True)):
            p = self.project(f'2026-12-23-b-{abs(hash(trouble)) % 10**6:06d}'); self.sites.trouble = [trouble]; publish._tok.clear()
            with self.assertRaisesRegex(RuntimeError, words):
                publish.publish(p, ['youtube'])
            st = publish.posted(p)['youtube']; self.assertEqual((st['state'], bool(st['next']), st['auth']), ('failed', again, auth))
        self.assertTrue(vault.info('youtube')['problem']); self.assertEqual(vault.connected(), ['instagram'])
        for trouble, again, auth in (('ig busy', True, False), ('ig error', True, False), ('190', False, True)):
            p = self.project(f'2026-12-23-c-{abs(hash(trouble)) % 10**6:06d}'); self.sites.trouble = [trouble]
            with self.assertRaises(RuntimeError):
                publish.publish(p, ['instagram'])
            st = publish.posted(p)['instagram']; self.assertEqual((st['state'], bool(st['next']), st['auth']), ('failed', again, auth), trouble)

    def film(self, name='2026-12-23-l-aaaaaa', secs=490.0):
        p = self.project(name, wide=True); (p / 'final_9x16.mp4').rename(p / 'final_16x9.mp4'); write_json(p / 'final.json', {'ok': True, 'duration': secs}); sb = read_json(p / 'storyboard.json')
        shots = [{'id': f's{i:02}', 'line': f'Line {i}'} for i in range(12)]; write_json(p / 'timeline.json', {'duration': secs, 'shots': [{'id': s['id'], 'start': i * 40.4, 'dur': 40.4} for i, s in enumerate(shots)]})
        write_json(p / 'storyboard.json', {**sb, 'engine': 'scenes', 'wide': True, 'shots': shots, 'chapters': [{'title': 'The first lie', 'shot': 0}, {'title': 'The buyer', 'shot': 4}, {'title': 'The arrest', 'shot': 9}], 'sources': ['Victor Lustig']}); return p

    def test_hashtags_are_many_and_about_the_video(self):
        sb = {'format': 'money', 'language': 'hinglish', 'tags': ['#IPL', 'ipl business', 'viral', 'trending', 'a very long phrase nobody ever types', 'Money', 'BCCI']}
        H = publish.hashtags(sb, 'shorts'); self.assertEqual(H[0], '#IPL'); self.assertIn('#shorts', H[:3]); self.assertTrue(12 <= len(H) <= 25, H); self.assertEqual(len({h.lower() for h in H}), len(H)); self.assertFalse({'#viral', '#trending'} & {h.lower() for h in H}); self.assertLessEqual(len(publish.hashtags(sb, '', 5)), 5)
        self.assertIn('#shorts', publish.hashtags({'tags': []}, 'shorts')); self.assertEqual(publish.names(['Moon - NASA, Public domain, https://x', 'Hammer.jpg - unknown, CC0, https://x/1']), '')
        self.assertEqual(publish.names(['Fish.png - Gerringer M. E., Linley T. D., Jamieson A. J., Dr, CC BY 3.0, https://x']), 'Photos: Gerringer M. E. and others (CC BY 3.0)'); self.assertEqual(publish.names(['A.jpg - https://www.flickr.com/photos/x/, CC BY 2.0, https://y']), 'Photos: flickr.com/photos/x (CC BY 2.0)')
        self.assertEqual(publish.names(['Team.jpg - Government of India, GODL-India, https://commons.wikimedia.org/w/index.php?curid=7']), 'Photos: Government of India (GODL-India, commons.wikimedia.org/w/index.php?curid=7)')

    def test_an_english_title_for_viewers_from_other_countries(self):
        from unittest import mock
        from vstudio import llm
        p = self.p; asked = []
        with mock.patch.object(llm, 'complete_json', lambda prompt, ok, **k: asked.append(1) or ok({'title': 'One Man Against a Mountain', 'text': 'A true story from Bihar.'})):
            publish.english(p, make=True); publish.english(p, make=True)
        self.assertEqual(len(asked), 1); publish.publish(p, ['youtube']); v = self.sites.videos['vid1']; en = v['localizations']['en']
        self.assertEqual(en['title'], 'One Man Against a Mountain'); self.assertTrue(en['description'].startswith('A true story from Bihar.')); self.assertIn('More stories like this: @', en['description']); self.assertTrue(v['snippet']['description'].startswith('Ek kahani.'))
        write_json(p / 'publish.json', {**read_json(p / 'publish.json', {}), 'title': 'Navo title'}); self.assertNotIn('english', publish.texts(p))               # another title: the old translation no longer fits

    def test_a_long_film_goes_to_youtube_with_chapters(self):
        p = self.film(); publish.publish(p); v = self.sites.videos['vid1']; d = v['snippet']['description']
        self.assertIn('0:00 The first lie\n2:41 The buyer\n6:03 The arrest', d); self.assertNotIn('#shorts', d); self.assertEqual(publish.posted(p)['youtube']['url'], 'https://www.youtube.com/watch?v=vid1'); self.assertEqual(len(self.sites.media), 0)
        self.assertEqual([h for h, _ in publish.checks(p) if h], []); self.assertTrue(any('phone number' in t for _, t in publish.checks(self.film('2026-12-23-l-bbbbbb', 899.0))))

    def test_a_dead_line_is_noticed_quickly(self):
        self.sites.trouble = ['stall']; t = time.time()
        with mock.patch.object(publish, 'STALL', .8):
            publish.publish(self.p, ['youtube'])
        self.assertLess(time.time() - t, 8); self.assertEqual(self.sites.videos['vid1']['bytes'], self.mp4.read_bytes()); self.assertEqual(self.state('youtube')['pct'], 100)

    def test_a_refused_thumbnail_is_sent_later(self):
        self.sites.trouble = ['no cover']; publish.publish(self.p, ['youtube']); self.assertEqual((self.state('youtube')['state'], self.state('youtube')['cover']), ('live', 'refused'))
        self.assertIn(self.p.name, auto.overview()['no_cover']); publish.late_covers(); self.assertEqual(len(self.sites.thumbs), 1)          # not again at once
        st = publish.posted(self.p); st['youtube']['live'] -= 12 * 3600; write_json(self.p / 'posted.json', st); publish.late_covers(); self.assertEqual((len(self.sites.thumbs), self.state('youtube')['cover'], self.state('youtube')['state']), (2, 'set', 'live')); self.assertEqual(auto.overview()['no_cover'], [])

    def test_kept_private_is_said(self):
        self.sites.videos.clear(); self.sites.trouble = ['kept private', 'kept private']; publish.publish(self.p, ['youtube']); self.assertIn('private', self.state('youtube')['note'])

    def test_numbers(self):
        publish.publish(self.p); publish.refresh_numbers(); self.assertEqual([e['views'] for e in publish.history()], [77, 0]); self.assertEqual(vault.info('instagram')['followers'], 9)


class AutoMode(Base):
    def test_videos_wait_for_the_good_voice(self):
        from vstudio import voice_gemini as g
        s = {**auto.DEFAULT, 'mode': 'ask'}; now = datetime.datetime(2026, 12, 24, 9, 0); jobs_made = []
        with mock.patch.object(g, 'LIMIT', self.d / 'data' / 'voice_limit.json'), mock.patch.object(auto.config, 'load', lambda: {'GEMINI_API_KEY': 'k'}), mock.patch.object(auto.jobs, 'waiting', lambda *a: None), mock.patch.object(auto.jobs, 'add', lambda *a: jobs_made.append(a) or 'j'), mock.patch.object(auto.jobs, 'making', lambda: False):
            write_json(g.LIMIT, {m: time.time() + 4 * 3600 for m in g.MODELS}); auto.make(s, now, '2026-12-24'); self.assertEqual(jobs_made, []); self.assertGreater(auto.voice_wait(s), 0)
            write_json(g.LIMIT, {m: time.time() + 20 * 3600 for m in g.MODELS}); self.assertGreater(auto.voice_wait(s), 0)                  # however long it takes: no other voice
            write_json(g.LIMIT, {m: time.time() - 5 for m in g.MODELS}); auto.make(s, now, '2026-12-24'); self.assertEqual(len(jobs_made), 1)

    def test_nothing_is_made_on_a_full_disk(self):
        import collections
        use = collections.namedtuple('U', 'total used free'); now = datetime.datetime(2026, 12, 24, 9, 0); s = {**auto.DEFAULT, 'mode': 'ask'}
        for free, n in ((2e9, 0), (50e9, 1)):
            self.added.clear()
            with mock.patch.object(auto.shutil, 'disk_usage', lambda *a: use(100e9, 0, free)), mock.patch.object(auto, 'voice_wait', lambda s: 0):
                auto.make(s, now, '2026-12-24')
            self.assertEqual(len(self.added), n)

    DAY = '2026-12-24'

    def setUp(self):
        super().setUp(); self.added = []
        for name, fn in (('making', lambda: False), ('posting', lambda: False), ('add', lambda kind, args, project='': (self.added.append((kind, args)), jobs_add(kind, args, project))[1])):
            jobs_add = jobs.add; m = mock.patch.object(jobs, name, fn); m.start(); self.addCleanup(m.stop)
        for name in ('busy',):
            m = mock.patch.object(jobs, name, lambda p: False); m.start(); self.addCleanup(m.stop)
        m = mock.patch.object(auto.webbrowser, 'open', lambda u: self.added.append(('page', u))); m.start(); self.addCleanup(m.stop); auto._numbers = float('inf'); auto.page_seen = 0          # no background thread that lives on into the next test

    def test_the_charger_is_out(self):
        s = auto.save({'mode': 'ask', 'count': 2}); now = datetime.datetime(2026, 12, 24, 12); got = []
        with mock.patch.object(jobs, 'add', lambda *a: got.append(a) or 'j1'), mock.patch.object(jobs, 'making', lambda: False), mock.patch.object(jobs, 'waiting', lambda *a: None), mock.patch.object(auto, 'voice_wait', lambda s: 0), mock.patch.object(power, 'saved', lambda: {'charger': want[0]}):
            want = [True]; bat = {'has': True, 'in': False, 'pct': 50}
            with mock.patch.object(power, 'battery', lambda: bat):
                auto.make(s, now, '2026-12-24'); self.assertEqual(got, []); self.assertEqual(auto.day_state('2026-12-24')['runs'], 0)
                with mock.patch.object(pipeline, 'build', side_effect=AssertionError):
                    self.assertEqual(pipeline.daily(2, 'hi', 45, day='2026-12-24'), [])
                want[0] = False; auto.make(s, now, '2026-12-24'); self.assertEqual(len(got), 1)                        # the user does not want to wait

    def at(self, clock, day=None):
        now = datetime.datetime.fromisoformat(f'{day or self.DAY}T{clock}'); self.added.clear()
        with mock.patch.object(auto.time, 'time', now.timestamp):
            auto.tick(now)
        return list(self.added)

    def batch(self, n, first=0, **kw):
        return [self.project(f'{self.DAY}-v{i}-{i:06x}', auto=self.DAY, **kw) for i in range(first, first + n)]

    def test_off_does_nothing(self):
        self.assertEqual(self.at('12:00'), [])

    def test_a_day_with_ask(self):
        self.google(); auto.save({'mode': 'ask', 'count': 3, 'language': 'gu', 'length': 60, 'formats': ['history', 'nonsense']}); self.assertEqual(self.at('07:59'), [])
        k, a = self.at('08:00')[0]; self.assertEqual(k, 'daily'); self.assertEqual(a, ['daily', '--count', '3', '--long', '1', '--long-length', '480', '--language', 'gu', '--length', '60', '--day', self.DAY, '--cuts', '1', '--format', 'history'])
        self.batch(2); self.assertEqual(self.at('08:10'), [])                                   # the round is over with 2 of 3: wait half an hour, then only the missing one
        self.assertEqual(self.at('08:45')[0][1][:3], ['daily', '--count', '1']); self.batch(1, 2); got = self.at('09:00'); self.assertEqual([x[0] for x in got], ['page'])
        self.assertEqual({auto.choice(p)['state'] for p in auto.mine(self.DAY)}, {'waiting'}); self.assertEqual(self.at('23:00'), [])        # nothing is ever uploaded without a yes
        p = auto.mine(self.DAY)[1]; auto.decide(p, 'approved', 'now', title='Mera title'); got = self.at('23:01'); self.assertEqual(got[0][1], ['publish', p.name, '--privacy', 'public', '--to', 'youtube']); self.assertEqual(publish.texts(p)['title'], 'Mera title'); self.assertEqual(self.at('23:02'), [])
        self.done(p, 'youtube')
        self.assertEqual(self.at('07:00', '2026-12-25'), []); self.assertEqual(self.at('08:00', '2026-12-25')[0][0], 'daily')

    def test_the_day_has_one_long_film(self):
        self.google(); s = auto.save({'mode': 'ask', 'count': 3, 'long': 5, 'long_length': 600}); self.assertEqual((s['long'], s['long_length']), (2, 600)); self.assertEqual(auto.save({'long': 1, 'long_length': 777})['long_length'], 600)
        self.assertEqual(auto.save({'count': 1, 'long': 2})['long'], 1)
        made = []
        with mock.patch.object(trending, 'take', lambda n, tried, only, drawn=0, like=0: [{'idea': f'idea {len(tried)}-{i}', 'format': 'history', 'style': 'history-doc'} for i in range(n)]), mock.patch.object(pipeline, 'build', lambda p, auto=False: made.append(read_json(p / 'request.json'))):
            pipeline.daily(3, 'hinglish', 45, long=1, long_length=480)
            self.assertEqual([(bool(r.get('wide')), r['length']) for r in made], [(True, 480), (False, 45), (False, 45)])
            made.clear(); real = pipeline.build

            def no_long(p, auto=False):
                if read_json(p / 'request.json').get('wide'):
                    raise RuntimeError('too long today')
                real(p, auto)
            with mock.patch.object(pipeline, 'build', no_long):                          # the long one does not work: the day still gets its three videos
                self.assertEqual(len(pipeline.daily(3, 'hinglish', 45, long=1)), 3)
            self.assertEqual([bool(r.get('wide')) for r in made], [False] * 3)

    def test_full_auto_posts_at_the_times(self):
        self.google(); self.meta(); auto.save({'ahead': False, 'mode': 'full'}); self.at('08:00'); a, b, c = self.batch(3); self.assertEqual(self.at('09:00'), [])
        self.assertEqual({auto.choice(p)['state'] for p in (a, b, c)}, {'approved'}); first = self.at('12:30'); self.assertEqual(first[0][1], ['publish', a.name, '--privacy', 'public', '--to', 'youtube', '--to', 'instagram'])
        self.done(a); self.assertEqual(self.at('17:29'), []); self.assertEqual(self.at('17:30')[0][1][1], b.name); self.done(b)
        self.assertEqual(self.at('20:00', '2026-12-25')[0][0], 'daily'); self.assertEqual([x for x in self.at('20:01', '2026-12-25') if x[0] == 'publish'], [])         # late start: catches up, but not in one burst
        self.done(c); self.assertEqual([x for x in self.at('20:40', '2026-12-25') if x[0] == 'publish'], [])

    def test_youtube_gets_videos_ahead_of_time(self):
        self.google(); self.meta(); auto.save({'mode': 'full'}); self.at('08:00'); a, b, c = self.batch(3); T = lambda x: int(datetime.datetime.fromisoformat(f'{self.DAY}T{x}').timestamp())
        for p, x in ((a, '12:30'), (b, '17:30'), (c, '20:30')):
            self.assertEqual(self.at('09:00')[0][1], ['publish', p.name, '--privacy', 'public', '--to', 'youtube', '--at', str(T(x))]); write_json(p / 'posted.json', {'youtube': {'state': 'live', 'url': 'u', 'live': T('09:00'), 'publish_at': T(x), 'tries': 1}})
        self.assertEqual(self.at('12:00'), []); self.assertEqual(self.at('12:31')[0][1], ['publish', a.name, '--privacy', 'public', '--to', 'instagram']); d = self.project('2026-12-24-w-dddddd')
        self.assertEqual(auto.plan_times(auto.settings(), datetime.datetime.fromisoformat(self.DAY + 'T12:40'), [{'at': 0}])[0], datetime.datetime.fromisoformat('2026-12-25T12:30').timestamp())        # those times are taken

    def done(self, p, *k):
        write_json(p / 'posted.json', {x: {'state': 'live', 'url': 'u', 'live': time.time(), 'tries': 1} for x in (k or ('youtube', 'instagram'))})

    def test_next_posting_time_is_really_the_next_one(self):
        self.google(); p = self.project(); auto.save({'ahead': False, 'mode': 'off'})
        with mock.patch.object(auto.time, 'time', datetime.datetime.fromisoformat(self.DAY + 'T18:00').timestamp):
            auto.decide(p, 'approved', 'slot')
        now = datetime.datetime.fromisoformat(self.DAY + 'T18:01'); self.assertEqual(self.at('18:01'), []); self.assertEqual(auto.plan_times(auto.settings(), now, [auto.choice(p)] * 2), [datetime.datetime.fromisoformat(x).timestamp() for x in (self.DAY + 'T20:30', '2026-12-25T12:30')])
        self.assertEqual(self.at('20:29'), []); self.assertEqual(self.at('20:30')[0][0], 'publish')

    def test_full_auto_holds_back_what_failed_a_check(self):
        self.google(); auto.save({'mode': 'full', 'count': 1}); self.at('08:00'); p, = self.batch(1); write_json(p / 'qa.json', {'critical': {'s01': ['empty']}}); self.at('09:00'); self.assertEqual(auto.choice(p)['state'], 'waiting')

    def test_leaving_full_auto_stops_its_uploads(self):
        self.google(); auto.save({'ahead': False, 'mode': 'full', 'count': 1}); self.at('08:00'); p, = self.batch(1); self.at('09:00'); auto.save({'mode': 'ask'}); self.at('18:30'); self.assertEqual((auto.choice(p)['state'], [x[0] for x in self.added]), ('waiting', ['page']))

    def test_unfinished_and_unheard_videos(self):
        auto.save({'mode': 'ask', 'count': 1}); self.at('08:00'); p, = self.batch(1); (p / 'final.json').unlink(); self.assertEqual(self.at('09:00')[0], ('build', ['build', p.name, '--auto']))
        write_json(p / 'final.json', {'ok': True, 'duration': 40}); w = read_json(p / 'words.json'); write_json(p / 'words.json', {**w, '_how': 'estimated'}); self.assertEqual(self.at('10:00')[0][0], 'build'); self.assertEqual(auto.choice(p), {})
        write_json(p / 'words.json', w); self.at('10:20'); self.assertEqual(auto.choice(p)['state'], 'waiting')

    def test_stop_means_stop(self):
        auto.save({'mode': 'ask'}); self.at('08:00'); jid = auto.day_state(self.DAY)['jobs'][0]; jobs.cancel(jid); self.assertEqual(self.at('10:00') + self.at('15:00'), []); auto.go_on(self.DAY); self.assertEqual(self.at('15:01')[0][0], 'daily')

    def test_failed_upload_is_tried_again(self):
        self.google(); p = self.project(); auto.decide(p, 'approved', 'now'); t = datetime.datetime.fromisoformat(self.DAY + 'T10:00').timestamp()
        write_json(p / 'posted.json', {'youtube': {'state': 'failed', 'next': t, 'tries': 1}}); self.assertEqual(self.at('09:59'), []); self.assertEqual(self.at('10:00')[0][0], 'publish')
        write_json(p / 'posted.json', {'youtube': {'state': 'failed', 'next': 0, 'tries': 5}}); self.assertEqual(self.at('10:59'), []); auto.decide(p, 'approved', 'now'); self.assertEqual(self.at('11:01')[0][0], 'publish')

    def test_a_pile_of_waiting_videos_pauses_the_making(self):
        auto.save({'mode': 'ask', 'count': 1}); [auto.decide(self.project(f'2026-12-2{i}-w-{i:06x}', auto=f'2026-12-2{i}'), 'waiting') for i in range(4)]; self.assertEqual([x for x in self.at('09:00') if x[0] == 'daily'], [])

    def test_only_old_automatic_videos_are_removed(self):
        old, own, new = self.project('2026-12-01-o-000001', auto='2026-12-01'), self.project('2026-12-01-o-000002'), self.project('2026-12-23-o-000003', auto='2026-12-23')
        for p, t in ((old, '2026-12-02'), (own, '2026-12-02'), (new, '2026-12-23')):
            write_json(p / 'publish.json', {'state': 'approved', 'to': ['youtube'], 'at': 1}); write_json(p / 'posted.json', {'youtube': {'state': 'live', 'live': datetime.datetime.fromisoformat(t).timestamp()}})
        self.at('09:00'); self.assertTrue(old.exists()); auto.save({'keep': 7}); self.at('09:01'); self.assertEqual((old.exists(), own.exists(), new.exists()), (False, True, True))

    def test_settings_are_checked(self):
        s = auto.save({'mode': 'evil', 'count': 99, 'length': 7, 'language': 'xx', 'start': '25:99', 'times': ['9:5', 'x'], 'privacy': 'x', 'keep': 3}); self.assertEqual((s['mode'], s['count'], s['length'], s['language'], s['start'], s['times'], s['privacy'], s['keep']), ('off', 5, 45, 'hinglish', '08:00', ['09:05'], 'public', 0))
        self.assertEqual(len(auto.save({'count': 2})['times']), 2)

    def test_start_with_windows(self):
        with mock.patch.dict(auto.os.environ, {'VSTUDIO_STARTUP': str(self.d / 'Startup')}):
            self.assertTrue(auto.with_windows(True)); t = (self.d / 'Startup' / 'Video Studio.cmd').read_text(encoding='utf-8'); self.assertIn('start_app.bat', t); self.assertIn('VSTUDIO_QUIET=1', t); self.assertFalse(auto.with_windows(False))


class Topics(Base):
    def test_topics_learn_from_the_views(self):
        self.assertEqual(trending.learned(), ''); old = time.time() - 5 * 86400
        write_json(self.d / 'data' / 'posted.json', [{'platform': 'youtube', 'title': f'Video {i}', 'format': 'history', 'at': old, 'views': i * 100} for i in range(7)] + [{'platform': 'youtube', 'title': 'Brand new', 'format': 'map', 'at': time.time(), 'views': 9}, {'platform': 'instagram', 'title': 'Reel', 'at': old}])
        t = trending.learned(); self.assertIn('Most: "Video 6" (history, 600 views)', t); self.assertIn('"Video 0"', t); self.assertNotIn('Brand new', t); self.assertNotIn('Reel', t)

    def test_never_the_same_story_again(self):
        write_json(publish.HISTORY, [{'idea': 'The Dyatlov Pass incident', 'title': 'x', 'platform': 'youtube', 'project': 'gone', 'at': 1}])
        ideas = [{'idea': i, 'format': f, 'style': 's', 'why': ''} for i, f in (('Dyatlov Pass mystery of nine hikers', 'case'), ('How paper was invented in China', 'history'), ('Paper: how China invented it', 'history'), ('Why cats purr', 'body'))]
        write_json(self.d / 'data' / 'trending.json', {'date': datetime.date.today().isoformat(), 'source': 'ai', 'ideas': ideas})
        with mock.patch.object(trending, 'CACHE', self.d / 'data' / 'trending.json'), mock.patch.object(trending.llm, 'provider_name', lambda: 'offline'):
            self.assertEqual({i['idea'] for i in trending.take(2)}, {'How paper was invented in China', 'Why cats purr'}); self.assertEqual({i['format'] for i in trending.take(4, only=['money'])}, {'money'})

    def test_a_failed_video_is_replaced(self):
        n = iter(range(99)); fail = [True, False, False]
        with mock.patch.object(trending, 'take', lambda c, tried, only, drawn=0, like=0: [{'idea': f'topic {next(n)}', 'format': 'history', 'style': 'history-doc'} for _ in range(c)]), mock.patch.object(pipeline, 'log', lambda *a, **k: None), mock.patch.object(pipeline, 'build', lambda p, auto: (_ for _ in ()).throw(RuntimeError('x')) if fail.pop(0) else None):
            self.assertEqual(len(pipeline.daily(2, 'hi', 45, day='2026-12-24')), 2); self.assertEqual({read_json(p / 'request.json')['auto'] for p in paths.OUTPUT.glob('*/')}, {'2026-12-24'})


class Kit(Base):
    def test_shortest_free_handle(self):
        for taken, want in ((set(), ('kissalab', True)), ({'kissalab'}, ('kissalab.shorts', True)), ({'kissalab', 'kissalab.shorts', 'kissalabdaily', 'kissalabstories', 'thekissalab'}, ('kissalab', False))):
            with mock.patch.object(brand, 'handle_free', lambda h: h not in taken):
                self.assertEqual(brand.free_handle('Kissa Lab', 'kissalab.shorts'), want)

    def test_the_channel_page_changes_on_a_click_and_goes_back(self):
        from vstudio import front
        now = {'channel': {'title': 'K', 'description': 'old text', 'keywords': 'a'}, 'image': {}}; rows, calls = [], []

        def yt(path, data=None, method=None):
            calls.append((method or 'GET', path))
            if path.startswith('/channels?') and method == 'PUT':
                now.clear(); now.update(json.loads(json.dumps(data['brandingSettings']))); return {}
            if path.startswith('/channels?'):
                return {'items': [{'id': 'UC1', 'brandingSettings': json.loads(json.dumps(now))}]}
            if path.startswith('/playlists'):
                return {'items': [{'id': 'PL1', 'contentDetails': {'itemCount': 3}, 'status': {'privacyStatus': 'public'}}, {'id': 'PL2', 'contentDetails': {'itemCount': 1}, 'status': {'privacyStatus': 'public'}}]}
            if method == 'DELETE':
                rows[:] = [r for r in rows if not path.endswith('=' + r['id'])]; return {}
            if method == 'POST':
                rows.append({'id': f'S{len(rows)}', **data}); return rows[-1]
            return {'items': list(rows)}
        d = self.d / 'front'; d.mkdir(); (d / 'b.jpg').write_bytes(b'x'); K = {'BEFORE': d / 'before.json', 'SAVED': d / 'front.json', 'BANNER': d / 'b.jpg', 'OLD': d / 'old.jpg'}
        with mock.patch.multiple(front, **K), mock.patch.object(front, '_yt', yt), mock.patch.object(front, '_up', lambda f: 'https://banner'), mock.patch.object(front, '_trailer', lambda: 'vid9'), mock.patch.object(front.vault, 'info', lambda k: {'name': 'K', 'rights': ['comments']}):
            front.save({'text': 'New text', 'words': 'kahani, true story'}); self.assertEqual(calls, [])                      # writing alone changes nothing on YouTube
            r = front.put(['banner', 'text', 'home', 'trailer']); self.assertEqual((r['bad'], len(r['did'])), ([], 4)); self.assertEqual(now['channel'], {'title': 'K', 'description': 'New text', 'keywords': 'kahani "true story"', 'unsubscribedTrailer': 'vid9'}); self.assertEqual(now['image'], {'bannerExternalUrl': 'https://banner'})
            self.assertEqual([x['snippet']['type'] for x in rows], ['popularUploads', 'recentUploads', 'singlePlaylist']); front.put(['home']); self.assertEqual(len(rows), 3)          # a second click adds nothing twice
            front.undo(); self.assertEqual((now['channel']['description'], rows, front.card()['undo']), ('old text', [], False))
        with mock.patch.object(front.vault, 'info', lambda k: {'name': 'K', 'rights': []}), self.assertRaisesRegex(ValueError, 'permission'):
            front.put(['text'])

    def test_every_sign_and_letters(self):
        for k in brand.MARKS:
            self.assertIn('<svg', brand._html('Kahani Lab', 'x', k, 'night', 'logo', 'KL'))
        self.assertIn('&lt;b', brand._html('<b>x', '<i>', 'letter', 'night', 'banner', '<'))


if __name__ == '__main__':
    unittest.main()
