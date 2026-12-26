"""The phone line, the app that changes itself, and the diagram scene."""
import json, os, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vstudio import cta, formats, jobs, looks, paths, phone, power, rescue, story, thumbs, util, voice_gemini, workshop


class Phone(unittest.TestCase):
    def test_only_the_owner_gets_in(self):
        me = {'Host': 'pc.tail1.ts.net:8770', 'Tailscale-User-Login': 'Me@example.com', 'X-Forwarded-For': '100.1.1.1'}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)):
            self.assertTrue(phone.allowed({'Host': '127.0.0.1:8770'})); self.assertTrue(phone.allowed({'Host': 'localhost'}))
            self.assertFalse(phone.allowed({'Host': 'evil.example'})); self.assertFalse(phone.allowed({})); self.assertFalse(phone.allowed(me))      # off until it is switched on
            util.write_json(Path(d) / 'phone.json', {'on': True, 'owner': 'me@example.com', 'hosts': ['pc.tail1.ts.net', 'pc', '100.1.1.2']})
            self.assertTrue(phone.allowed(me)); self.assertTrue(phone.allowed({**me, 'Host': 'pc:8770'}))
            for bad in ({'Tailscale-User-Login': 'other@example.com'}, {'Tailscale-User-Login': ''}, {'Host': 'evil.example'}, {'Host': '127.0.0.1', 'Tailscale-User-Login': 'other@example.com'}):
                self.assertFalse(phone.allowed({**me, **bad}), bad)
            util.write_json(Path(d) / 'phone.json', {'on': False, 'owner': 'me@example.com', 'hosts': ['pc']}); self.assertFalse(phone.allowed({**me, 'Host': 'pc'}))

    def test_without_the_program_it_says_so(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)), mock.patch.object(phone, 'exe', return_value=''):
            c = phone.card(); self.assertFalse(c['installed'] or c['on']); self.assertEqual(c['url'], ''); self.assertRaises(ValueError, phone.switch, True)


class Code(unittest.TestCase):
    def test_the_camera_reads_the_address(self):
        import subprocess
        url = 'http://my-pc.tail1234.ts.net:8770'
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'CACHE', Path(d)), mock.patch.object(phone, 'card', return_value={'url': url}):
            f = phone.picture(); self.assertTrue(f)
            out = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', str(f), '-vf', 'scale=720:-1,quirc,metadata=print', '-f', 'null', '-'], capture_output=True, text=True).stderr
        self.assertIn('payload: ' + url, out)


class Power(unittest.TestCase):
    def test_windows_gets_its_own_setting_back(self):
        now = {'v': 2}
        def cfg(*a):
            if a[0] == '/setacvalueindex':
                now['v'] = int(a[-1])
            return f'Possible 0x00000009\nAC: 0x{now["v"]:08x}\nDC: 0x00000003\n'
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)), mock.patch.object(power, '_cfg', side_effect=cfg), mock.patch.object(power.os, 'name', 'nt'):
            self.assertEqual(power.value('lid'), 2); self.assertTrue(power.switch('lid', True)['lid']); self.assertEqual(now['v'], 0)
            power.switch('lid', True); self.assertFalse(power.switch('lid', False)['lid']); self.assertEqual(now['v'], 2)
            power.switch('lid', True); now['v'] = 1; power.switch('lid', False); self.assertEqual(now['v'], 1)                # changed by hand in between
            self.assertRaises(ValueError, power.switch, 'other', True)

    def test_the_alarm_rings_for_the_next_thing_to_do(self):
        import datetime
        from vstudio import auto
        n = datetime.datetime(2026, 12, 25, 13, 0); s = {'mode': 'ask', 'start': '08:00', 'times': ['12:30', '17:30']}; hour = lambda t: datetime.datetime.fromtimestamp(t).strftime('%d %H:%M')
        with mock.patch.object(auto, 'settings', return_value=s), mock.patch.object(jobs, 'waiting', return_value=None):
            self.assertEqual(hour(power.due(n)), '25 17:30'); self.assertEqual(hour(power.due(n.replace(hour=20))), '26 08:00')
            with mock.patch.object(jobs, 'waiting', return_value={'resume': n.replace(minute=31).timestamp()}):
                self.assertEqual(hour(power.due(n)), '25 13:31')
            s['mode'] = 'off'; self.assertIsNone(power.due(n))


class Workshop(unittest.TestCase):
    def shop(self, d):
        """a tiny program with one finished change of it."""
        v, s = Path(d) / 'v2', Path(d) / 'shop'
        for root, text in ((v, 'x = 1\n'), (s / '20260101-000000-abcd' / 'app', 'x = 2\n')):
            (root / 'vstudio').mkdir(parents=True); (root / 'vstudio' / 'a.py').write_text(text)
        app = s / '20260101-000000-abcd' / 'app'; (app / 'vstudio' / 'new.py').write_text('y = 1\n'); (v / 'vstudio' / 'phone.py').write_text('door\n'); (app / 'vstudio' / 'phone.py').write_text('open door\n')
        return v, s, app

    def test_in_and_back_again(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)):
            v, s, app = self.shop(d); cid = '20260101-000000-abcd'; jobs.init()
            with mock.patch.object(paths, 'V2', v), mock.patch.object(workshop, 'SHOP', s), mock.patch.object(rescue, 'SHOP', s):
                files = workshop.changed(app); self.assertEqual([f['name'] for f in files], ['vstudio/a.py', 'vstudio/new.py']); self.assertEqual((app / 'vstudio/phone.py').read_text(), 'door\n')      # the door is put back
                util.write_json(s / cid / 'card.json', {'id': cid, 'wish': 'more', 'state': 'ready', 'files': files, 'at': 0, 'say': ''})
                jobs.add('build', ['build', 'x'], 'x'); self.assertRaises(ValueError, workshop.install, cid); jobs._exec("UPDATE jobs SET status='done'")      # never while a video is made
                workshop.install(cid); self.assertEqual((v / 'vstudio/a.py').read_text(), 'x = 2\n'); self.assertTrue((v / 'vstudio/new.py').exists())
                (v / 'vstudio/a.py').write_text('x = 3\n'); self.assertRaises(ValueError, rescue.undo, cid, v); (v / 'vstudio/a.py').write_text('x = 2\n')
                rescue.undo(cid, v); self.assertEqual((v / 'vstudio/a.py').read_text(), 'x = 1\n'); self.assertFalse((v / 'vstudio/new.py').exists()); self.assertEqual(workshop.card(cid)['state'], 'undone')
                self.assertRaises(ValueError, workshop.folder, '../..')

    def test_broken_code_never_gets_through(self):
        with tempfile.TemporaryDirectory() as d:
            a = Path(d); (a / 'x.py').write_text('def f(:\n'); (a / 'y.html').write_text('<script>let a = ;</script>'); (a / 'z.json').write_text('{')
            for n in ('x.py', 'y.html', 'z.json'):
                self.assertIn(n, workshop.gate(a, [{'name': n}]))


class NewKinds(unittest.TestCase):
    def test_every_kind_is_complete(self):
        self.assertEqual(len(formats.PRO), 15)
        for k in formats.PRO:
            self.assertIn(k, story.SCENES); self.assertIn(k, story.CRAFT); self.assertTrue(k in story.PICTURES or k in ('machine', 'tale')); self.assertIn(k, voice_gemini.AUTO); self.assertIn(k, voice_gemini.STYLE); self.assertGreaterEqual(len(formats.FORMATS[k]['ideas']), 5)
            self.assertTrue(all(k in w for w in cta.WORDS.values()), k); self.assertGreaterEqual(sum(k in v['formats'] for v in looks.looks().values()), 0 if k in ('cartoon', 'machine', 'tale') else 5, k); self.assertTrue(looks.assign({'engine': 'scenes', 'format': k, 'language': 'en', 'title': 'T', 'music': 'tense', 'shots': [{'id': 's01', 'line': 'x', 'scene': {'type': 'title', 'title': 'x'}}]}, [], seed=3) or True)
            self.assertTrue((paths.WEB / 'thumbs' / f'pro-{k}.jpg').exists() and (paths.WEB / 'thumbs' / f'pro-{k}.mp4').exists(), k)

    def test_a_diagram_gets_its_drawings(self):
        sc, bad = story.clean_scene({'type': 'diagram', 'title': 'Power', 'shape': 'zigzag', 'items': [{'label': 'Uranium splits', 'icon': 'ATOM'}, {'label': 'Water boils', 'icon': 'kettle'}, {'label': 'Qwerty'}]}, 'how')
        self.assertFalse(bad); self.assertEqual([i['icon'] for i in sc['items']], ['atom', 'water', '']); self.assertEqual(sc['shape'], 'chain')
        self.assertTrue(story.clean_scene({'type': 'diagram', 'items': [{'label': 'One'}]}, 'how')[1])
        js = (paths.ENGINE / 'kit' / 'variants_flat.js').read_text(encoding='utf-8'); self.assertTrue(all(f'{k}:' in js or f"'{k}'" in js for k in story.ICONS))


if __name__ == '__main__':
    unittest.main()
