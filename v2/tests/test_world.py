"""drawn 3D films (world.py) and Google Drive (drive.py), without AI and without the internet."""
import hashlib, json, os, re, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from vstudio import desk, doctor, drive, power, formats, looks, paths, publish, schema, story, trending, world

RAW = {'places': {'Yard 1': {'kind': 'village', 'time': 'noon', 'props': [{'name': 'cart', 'at': [3, -1]}, {'name': 'ufo', 'at': [0, 0]}]}, 'room': {'kind': 'office', 'time': 'night'}},
       'cast': {'ravi': {'who': 'man', 'wear': 'kurta', 'color': 'red', 'hat': 'turban'}, 'meena': {'who': 'woman', 'wear': 'saree', 'color': '#2f7d6b'}},
       'models': {'lift': {'place': 'Yard 1', 'at': [0, -3], 'dims': '2 x 8 x 2', 'what': 'a cut-away lift', 'parts': {'cab': 'the box', 'weight': 'the counterweight'}, 'states': {'height': '0 down, 1 up'}}}}
CODE = "KIT.model('lift', (m) => { const g = m.group([0, 0, 0]); m.box(1, 1, 1, '#aa5533', [0, .5, 0], { to: g }); m.name('cab', g); m.name('weight', m.ball(.3, '#333333', [1, 1, 0])); return (s, t) => { g.position.y = s.height * 3; }; });"


class Director(unittest.TestCase):
    def setUp(self):
        self.F = world.bible(RAW, 'machine')

    def test_unknown_things_are_replaced(self):
        F = self.F; self.assertEqual(set(F['places']), {'yard_1', 'room'}); self.assertEqual(F['places']['yard_1']['time'], 'day'); self.assertEqual([p['name'] for p in F['places']['yard_1']['props']], ['cart'])
        self.assertNotIn('color', F['cast']['ravi']); self.assertEqual(F['models']['lift']['place'], 'yard_1')
        with self.assertRaises(ValueError):
            world.bible({**RAW, 'models': {}}, 'machine')

    def test_a_shot_points_only_at_what_is_there(self):
        r = {'n': 1, 'place': 'yard_1', 'people': [{'id': 'ravi', 'at': [0, 0], 'do': 'dance', 'face': 'shock', 'on': 'lift.cab'}, {'id': 'meena', 'at': [.1, 0], 'do': 'panic', 'on': 'lift.cab'}], 'cam': [{'on': ['lift.cab'], 'size': 'close'}, {'on': ['ravi'], 'size': 'face', 'word': 'girti'}],
             'set': [{'model': 'lift.height', 'to': 1, 'word': 'neeche', 'take': 99}], 'tag': [{'on': 'lift.weight', 'text': 'Aadha load', 'word': 'xyz'}], 'sfx': {'name': 'boom', 'word': 'girti'}}
        s = world.shot(r, self.F, 'Khali lift neeche nahi girti'); a, b = s['people']
        self.assertEqual(a['do'], 'stand'); self.assertGreaterEqual(abs(a['at'][0] - b['at'][0]), .55); self.assertEqual(s['cam'][1]['word'], 'girti'); self.assertEqual(s['set'][0], {'model': 'lift', 'state': 'height', 'to': 1.0, 'take': 12.0, 'word': 'neeche'}); self.assertNotIn('word', s['tag'][0]); self.assertEqual(s['sound'][0], 'boom')
        for bad in ({'place': 'moon'}, {'place': 'yard_1', 'cam': [{'on': ['lift.engine_x', 'nobody']}]}, {'place': 'yard_1', 'set': [{'model': 'lift.speed'}]}):
            if bad.get('cam'):
                bad['cam'][0]['on'] = ['nobody']
            with self.assertRaises(ValueError):
                world.shot(bad, self.F, 'eins zwei')
            self.assertEqual(world.shot(bad, self.F, 'eins zwei', strict=False)['type'], 'film')

    def test_machine_code_is_checked_before_it_runs(self):
        self.assertEqual(world.check_code(CODE, 'lift'), [])
        for bad in (CODE.replace("'lift'", "'x'"), CODE.replace('return', 'fetch("http://a"); return'), CODE.replace('return', 'KIT.models = 1; return'), CODE.replace('return', 'VS.seek(1); return'), CODE[:-4]):
            self.assertTrue(world.check_code(bad, 'lift'), bad[:60])

    def test_whole_story_becomes_one_film(self):
        texts = ['Khali lift neeche nahi girti.', 'Upar ek bhaari vajan latka hai.', 'Yahi hai sabse bada sach.']; shots = [{'n': i + 1, 'place': 'yard_1', 'people': [{'id': 'ravi', 'at': [1, 1]}], 'cam': [{'on': ['lift.cab'], 'size': 'full'}]} for i in range(3)]

        def ai(prompt, check, **k):
            if '"speech"' in prompt:
                return check({'speech': ['खाली लिफ्ट नीचे नहीं गिरती।', 'ऊपर एक भारी वज़न लटका है।', 'यही है सबसे बड़ा सच।']})
            return check({**RAW, 'shots': shots})
        req = {'idea': 'lift', 'format': 'machine', 'language': 'hinglish', 'length': 30}
        with mock.patch.object(world.llm, 'complete_json', ai):
            sb = story.finish(world.speak(world.stage(texts, {'title': 'Lift', 'yt_title': 'Lift ka sach', 'music': 'tense'}, req, 'machine', [])), req, [])
        film = [s for s in sb['shots'] if world.is_film(s)]; self.assertEqual([s['line'] for s in film], texts); self.assertTrue(all(s['transition'] == 'cut' and s['speech'] for s in film)); self.assertIn('hatch', sb['film']['ink']); self.assertEqual(looks.again(sb), [])
        again = schema.normalize(json.loads(json.dumps(sb)), sb['style'], 'hinglish'); self.assertEqual(again['shots'][0]['scene'], film[0]['scene'])
        self.assertEqual(world.guess(sb)['shots'][0]['id'], 's01'); self.assertEqual(looks.row(sb)['ink'], sb['film']['ink']['n'])

    def test_kinds_are_known_everywhere(self):
        from vstudio import cta, voice_gemini
        for k in world.KINDS:
            self.assertIn(k, formats.PRO); self.assertIn(k, story.CRAFT); self.assertIn(k, voice_gemini.AUTO); self.assertIn(k, looks.NARRATORS); self.assertTrue(all(k in w for w in cta.WORDS.values())); self.assertGreaterEqual(len(formats.FORMATS[k]['ideas']), 12)

    def test_daily_mode_takes_drawn_topics(self):
        pool = {'date': '', 'ideas': [{'idea': f'topic number {w}', 'format': f, 'style': 'graph'} for w, f in (('alpha', 'history'), ('beta', 'case'), ('gamma', 'money'))]}
        with mock.patch.object(trending, 'load', lambda **k: pool), mock.patch.object(trending, '_used', list), mock.patch('vstudio.viewers.ideas', lambda *a: []), mock.patch('vstudio.market.take', lambda *a, **k: []):
            self.assertEqual(sum(i['format'] in world.KINDS for i in trending.take(3, drawn=2)), 2); self.assertEqual(sum(i['format'] in world.KINDS for i in trending.take(3, drawn=0)), 0)


class Drive(unittest.TestCase):
    """a stand-in for Google: keeps the bytes and answers like the real one."""
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); root = Path(self.d.name); self.p = root / 'out' / '2026-12-26-lift-abc123'; self.p.mkdir(parents=True); (self.p / 'request.json').write_text('{}'); self.film = self.p / 'final_9x16.mp4'; self.film.write_bytes(os.urandom(300000)); self.files, self.lie = {}, False
        P = [mock.patch.object(drive, 'FILE', root / 'drive.json'), mock.patch.object(paths, 'OUTPUT', root / 'out'), mock.patch.object(publish, 'texts', lambda p: {'title': 'Lift: ka/sach #shorts', 'description': 'Text'}), mock.patch.object(publish, 'call', self.google), mock.patch.object(publish, 'CHUNK', 1 << 18), mock.patch.object(drive, '_auth', lambda: {}), mock.patch.object(drive, '_done', lambda p: True)]
        for x in P:
            x.start(); self.addCleanup(x.stop)
        self.addCleanup(self.d.cleanup); drive.write_json(drive.FILE, {'_': 'x', 'on': True})

    def google(self, url, data=None, headers=None, method=None, timeout=60, full=False):
        import re
        if 'uploadType' in url:
            self.meta = json.loads(data); self.buf = b''; r = (200, {'Location': 'https://www.googleapis.com/up/1'}, {})
        elif '/up/1' in url:
            self.buf += data.read(); n = int(headers['Content-Range'].split('/')[1])
            if len(self.buf) < n:
                r = (308, {'Range': f'bytes=0-{len(self.buf) - 1}'}, {})
            else:
                self.files['F1'] = self.buf; r = (200, {}, self.about('F1'))
        elif '/files/F1' in url:
            r = (200, {}, self.about('F1'))
        else:
            r = (200, {}, {'files': []} if data is None else {'id': 'FOLDER'})
        return r if full else r[2]

    def about(self, i):
        return {'id': i, 'size': str(len(self.files[i])), 'md5Checksum': 'wrong' if self.lie else hashlib.md5(self.files[i]).hexdigest(), 'webViewLink': 'https://drive.google.com/x'}

    def test_sent_whole_and_checked(self):
        d = drive.send(self.p); self.assertEqual(self.files['F1'], self.film.read_bytes()); self.assertEqual(self.meta['parents'], ['FOLDER']); self.assertEqual(self.meta['name'], '2026-12-26 Lift  ka sach.mp4'); self.assertEqual(drive.where(self.p)['id'], d['id']); self.assertEqual(drive.due()[0], [])

    def test_a_wrong_copy_never_costs_the_film(self):
        self.lie = True; old = self.film.read_bytes()
        with self.assertRaises(publish.PostError):
            drive.send(self.p)
        self.assertEqual(drive.where(self.p), {}); self.assertFalse(drive.shrink(self.p)); self.assertEqual(self.film.read_bytes(), old)

    def test_small_here_whole_there_and_back(self):
        whole = self.film.read_bytes(); drive.send(self.p); t = self.film.stat().st_mtime

        def ffmpeg(cmd, **k):
            Path(cmd[-1]).write_bytes(b'preview')
        with mock.patch.object(drive.subprocess, 'run', ffmpeg):
            self.assertTrue(drive.shrink(self.p))
        self.assertEqual(self.film.read_bytes(), b'preview'); self.assertAlmostEqual(self.film.stat().st_mtime, t, 2); self.assertTrue(drive.is_small(self.p))
        import io
        with mock.patch('urllib.request.urlopen', lambda *a, **k: io.BytesIO(self.files['F1'])):
            self.assertEqual(paths.film(self.p).read_bytes(), whole)
        self.assertFalse(drive.is_small(self.p)); self.assertAlmostEqual(self.film.stat().st_mtime, t, 2)

    def test_a_film_made_again_is_sent_again(self):
        drive.send(self.p); time.sleep(.02); self.film.write_bytes(b'new version' * 9); self.assertEqual(drive.where(self.p), {}); self.assertEqual(drive.due()[0], [self.p])

    def test_another_account_gets_the_films_too(self):
        drive.write_json(drive.FILE, {**drive.read_json(drive.FILE), 'mail': 'a@x.test'}); drive.send(self.p); self.assertTrue(drive.where(self.p)); drive.write_json(drive.FILE, {**drive.read_json(drive.FILE), 'mail': 'b@x.test'}); self.assertEqual(drive.where(self.p), {}); self.assertEqual(drive.due()[0], [self.p])
        d = json.loads((self.p / 'drive.json').read_text()); d['small'] = self.film.stat().st_size; (self.p / 'drive.json').write_text(json.dumps(d))
        with self.assertRaisesRegex(publish.PostError, 'a@x.test'):
            drive.full(self.p)

    def test_googles_own_program(self):
        """no key: a folder on this PC. The film only gets small here when Google really has it."""
        base = Path(self.d.name) / 'G' / 'My Drive'; base.mkdir(parents=True); ids = {}; whole = self.film.read_bytes()
        with mock.patch.object(desk, 'find', lambda: [str(base)]), mock.patch.object(desk, 'sent', lambda f: ids.get(Path(f).name, '')), mock.patch.object(publish, 'call', side_effect=AssertionError('no key is used')), mock.patch.object(power, 'out', lambda: False):
            self.assertRaises(ValueError, drive.use, 'Z:/other'); drive.save({'keep': 'now', 'old': True}); drive.use(str(base)); self.assertTrue(drive.connected()); self.assertEqual(drive.due()[0], [self.p])
            drive.jobs.init(); (self.p / 'media').mkdir(); (self.p / 'media' / 'a.jpg').write_bytes(b'photo'); (self.p / 'storyboard.json').write_text('{"title": "Lift"}')
            d = drive.send(self.p); there = base / d['path']; box = there.parent; self.assertEqual(there.read_bytes(), whole); self.assertEqual(d['path'], 'AI videos/2026-12-26-lift-abc123/final_9x16.mp4')
            self.assertEqual((box / 'media' / 'a.jpg').read_bytes(), b'photo'); self.assertFalse((box / 'drive.json').exists()); self.assertAlmostEqual(there.stat().st_mtime, self.film.stat().st_mtime, 2)
            c = drive.card(); self.assertEqual((c['how'], c['going'], c['waiting'], c['connected'], c['away']), ('app', 1, 0, True, []))
            b = json.loads((self.p / 'drive.json').read_text()); b['at'] -= 9e5; (self.p / 'drive.json').write_text(json.dumps(b)); self.assertEqual(drive.due(), ([], [])); self.assertFalse(drive.shrink(self.p)); self.assertFalse(drive.safe(self.p)); self.assertEqual(self.film.read_bytes(), whole)
            ids[there.name] = '1AbCdEfGhIjKlMnOpQrStUv'; self.assertEqual(drive.due()[1], [self.p]); self.assertTrue(drive.safe(self.p))
            with mock.patch.object(drive.subprocess, 'run', lambda a, **k: Path(a[-1]).write_bytes(b'small')):
                self.assertTrue(drive.shrink(self.p))
            (self.p / 'media' / 'a.jpg').write_bytes(b'other photo'); self.assertFalse(drive.safe(self.p)); drive._rest(self.p); self.assertEqual((box / 'media' / 'a.jpg').read_bytes(), b'other photo'); self.assertEqual(there.read_bytes(), whole)      # the preview never replaces the film
            self.assertTrue(drive.is_small(self.p)); self.assertEqual(drive.full(self.p).read_bytes(), whole); self.assertFalse(drive.is_small(self.p)); self.assertTrue(drive.safe(self.p))
            # the folder is lost on this PC: once with the button, once by hand
            sh = __import__('shutil'); sh.rmtree(self.p); self.assertEqual(drive.card()['away'], [{'id': self.p.name, 'title': 'Lift'}]); self.assertRaises(ValueError, drive.bring, '../x'); drive.bring(self.p.name)
            self.assertEqual(self.film.read_bytes(), whole); self.assertEqual((self.p / 'media' / 'a.jpg').read_bytes(), b'other photo'); self.assertEqual((drive.card()['away'], drive.due()[0]), ([], [])); self.assertTrue(drive.safe(self.p))
            sh.rmtree(self.p); sh.copytree(box, self.p); self.assertEqual(drive.due()[0], [self.p])
            with mock.patch.object(drive, '_put', side_effect=AssertionError('it is there already')), mock.patch.object(drive, '_rest', lambda p: None):
                drive.send(self.p)
            self.assertEqual(drive.due()[0], [])
            time.sleep(.02); self.film.write_bytes(b'new' * 99); d = drive.send(self.p); self.assertEqual((base / d['path']).read_bytes(), b'new' * 99)       # built again: replaces the old one
            # a film an earlier version sent alone moves into its folder
            (base / d['path']).replace(base / 'AI videos' / 'Lift.mp4'); w = json.loads((self.p / 'drive.json').read_text()); w['path'] = 'AI videos/Lift.mp4'; (self.p / 'drive.json').write_text(json.dumps(w)); drive._tok.clear(); drive.tick()
            self.assertEqual([x.name for x in (base / 'AI videos').iterdir()], [self.p.name]); self.assertEqual((box / 'final_9x16.mp4').read_bytes(), b'new' * 99); self.assertTrue(drive.where(self.p))
            __import__('shutil').rmtree(base); self.assertFalse(drive.connected()); self.assertEqual(drive.card()['waiting'], 0)
            drive.drop(); self.assertEqual(drive.card()['how'], 'key')
        self.assertEqual(desk.sent(self.film), '')

    def test_the_drive_of_another_account_has_its_own_key(self):
        K = ('77-main.apps.googleusercontent.com', 'main-secret-123'); asked = []
        with mock.patch.object(drive.vault, 'secret', lambda k: {'client': '11-yt.apps.googleusercontent.com', 'secret': 'yt-secret-123'}), mock.patch.object(drive.vault, 'lock', json.dumps), mock.patch.object(drive.vault, 'unlock', lambda x: json.loads(x) if x and x != 'x' else {}), mock.patch.object(drive, 'space', lambda: None), \
                mock.patch.object(publish, 'call', lambda url, data=None, *a, **k: asked.append(data) or {'scope': drive.SCOPE, 'refresh_token': 'r'}):
            for bad in (('own', '', ''), ('own', 'abc', 'x' * 20), ('own', K[0], 'short')):
                with self.assertRaises(ValueError):
                    drive.begin(8770, *bad)
            url = drive.begin(8770, 'own', *K); self.assertIn(K[0], url); self.assertIn('prompt=select_account+consent', url); self.assertNotIn(K[1], url)
            drive.finish({'state': next(iter(drive._pending)), 'code': 'c'}); self.assertEqual((asked[-1]['client_id'], asked[-1]['client_secret']), K); self.assertTrue(drive.settings()['on'])
            drive.drop(); self.assertIn(K[0], drive.begin(8770, 'own')); self.assertIn('11-yt', drive.begin(8770, 'channel'))                   # the key stays for the next time

    def test_a_deleted_google_project_is_not_called_connected(self):
        def gone(*a, **k):
            raise publish.PostError('Project #123 has been deleted.', code=403, reason='forbidden')
        with mock.patch.object(drive, '_auth', lambda: {}), mock.patch.object(publish, 'call', gone):
            with self.assertRaises(publish.PostError) as e:
                drive._call('/about')
            self.assertTrue(e.exception.auth); drive._note(str(e.exception), True); self.assertTrue(drive.card()['gone']); self.assertFalse(drive.connected())
            drive.again(); self.assertTrue(drive.card()['gone'])
        with mock.patch.object(drive, 'space', lambda: None):
            drive.again(); self.assertTrue(drive.connected())

    def test_when_it_may_get_small(self):
        drive.send(self.p); self.assertEqual(drive.due()[1], []); d = json.loads((self.p / 'drive.json').read_text()); d['at'] -= 3 * 86400; (self.p / 'drive.json').write_text(json.dumps(d)); self.assertEqual(drive.due()[1], [self.p]); drive.save({'keep': 'always'}); self.assertEqual(drive.due()[1], [])


class Gate(unittest.TestCase):
    def test_weak_scenes_and_the_score(self):
        shots = [{'id': f's{i:02d}', 'line': 'x', 'scene': {'type': t}} for i, t in enumerate(('photo', 'words', 'film', 'photo'), 1)]; tl = {'shots': [{'id': s['id'], 'start': 0, 'dur': 2} for s in shots]}
        with mock.patch.object(doctor, 'frames', lambda p, tl, d: {s['id']: 'x.jpg' for s in shots}), mock.patch.object(doctor, 'blank', lambda f: False), mock.patch.object(doctor.critic, 'labelled_sheet', lambda *a, **k: 'x.jpg'), mock.patch.object(doctor.llm, 'provider_name', lambda: 'antigravity'), \
                mock.patch.object(doctor.llm, 'complete_json', lambda prompt, check, **k: check({'wrong': [], 'weak': [{'shot': 's02', 'why': 'only words'}, {'shot': 's01', 'why': 'more than allowed'}], 'score': 4})):
            out = doctor.look(Path('proj'), {'shots': shots}, tl)
        self.assertEqual(out, [('weak', 's02', 'only words')]); self.assertEqual(doctor.SCORE.pop('proj'), [4])

    def test_a_picture_is_judged_only_once(self):
        shots = [{'id': f's{i:02d}', 'line': f'line {i}', 'scene': {'type': 'photo', 'title': str(i)}} for i in range(1, 31)]; tl = {'shots': [{'id': s['id'], 'start': 0, 'dur': 2} for s in shots]}; asked = []
        def llm_(prompt, check, images=(), **k):
            ids = re.findall(r'^(s\d\d)[: ]', prompt, re.M); asked.append((len(images), ids))
            return check({'right': {i: i == 's03' for i in ids}} if 'claims a mistake' in prompt else {'wrong': [{'shot': i, 'why': 'wrong'} for i in ids if i in ('s03', 's04')], 'weak': [], 'score': 6})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(doctor, 'frames', lambda p, tl, d: {s['id']: 'x.jpg' for s in shots}), mock.patch.object(doctor, 'blank', lambda f: False), mock.patch.object(doctor, 'run'), mock.patch.object(doctor.paths, 'film', lambda p: 'f.mp4'), \
                mock.patch.object(doctor.critic, 'labelled_sheet', lambda *a, **k: 'x.jpg'), mock.patch.object(doctor.llm, 'provider_name', lambda: 'antigravity'), mock.patch.object(doctor.llm, 'complete_json', llm_):
            p = Path(d); sb = {'shots': shots}
            self.assertEqual(doctor.look(p, sb, tl), [('picture', 's03', 'wrong')]); self.assertEqual(sorted((n, len(i)) for n, i in asked), [(1, 6), (2, 24), (4, 2)])             # 30 scenes: two sheets in one question, both doubts in one
            asked.clear(); self.assertEqual(doctor.look(p, sb, tl), [('picture', 's03', 'wrong')]); self.assertEqual(asked, [])                                              # nothing changed: nothing is asked, and nothing is forgotten
            shots[2]['scene'] = {'type': 'words', 'title': 'new'}; doctor.look(p, sb, tl); self.assertEqual(asked[0], (1, ['s03'])); self.assertEqual(doctor.SCORE.pop(p.name), [6])
            asked.clear(); doctor.look(p, sb, tl, True); self.assertEqual(sum(len(i) for n, i in asked if n < 3), 30)                                                         # the button looks at everything

    def test_a_drawn_scene_is_judged_again_only_when_it_changed(self):
        F = {'models': {'lift': {'what': 'a lift', 'parts': {}}, 'car': {'what': 'a car', 'parts': {}}}}; asked = []
        def llm_(prompt, check, images=(), **k):
            ids = re.findall(r'^(s\d\d): "', prompt, re.M); asked.append(ids); return check({'score': 6 if len(asked) == 1 else 9, 'shots': [{'id': 's01', 'why': 'too dark'}] if 's01' in ids else [], 'models': [{'id': 'car', 'why': 'no wheels'}] if len(asked) == 1 else []})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(world.llm, 'complete_json', llm_), mock.patch('vstudio.critic.labelled_sheet', lambda *a, **k: 'x.jpg'):
            sb = {'shots': [{'id': f's{i:02d}', 'line': 'x', 'scene': {'type': 'film', 'on': 'lift' if i < 3 else 'car'}} for i in range(1, 5)]}; pics = []
            for s in sb['shots']:
                for k in 'ab':
                    f = Path(d) / f'{s["id"]}{k}.jpg'; f.write_bytes((s['id'] + k).encode()); pics.append((str(f), s['id']))
            mem = {}; r = world.watch(sb, ['x.jpg'], pics, F, mem); self.assertEqual((r['score'], r['shots'], r['models']), (6, {'s01': 'too dark'}, {'car': ['no wheels']}))
            for i in (4, 5, 6, 7):
                Path(pics[i][0]).write_bytes(b'new car %d' % i)
            r = world.watch(sb, ['x.jpg'], pics, F, mem); self.assertEqual(asked[1:], [['s03', 's04']]); self.assertEqual((r['score'], r['shots'], r['models']), (7.5, {'s01': 'too dark'}, {}))


    def test_useless_repairs_end_early(self):
        for scores, looks_ in (([4, 4, 9], 2), ([4, 6, 8.2], 3), ([8.4], 1)):
            seen = iter(scores); n = []
            with tempfile.TemporaryDirectory() as d, mock.patch.object(world, 'build_models'), mock.patch.object(world, 'preview', lambda *a: ({}, ['x'], [])), mock.patch.object(world, 'direct', lambda *a: ({}, {})), \
                    mock.patch.object(world.llm, 'provider_name', lambda: 'antigravity'), mock.patch.object(world, 'watch', lambda *a: n.append(1) or {'score': next(seen), 'shots': {'s01': 'too small'}, 'models': {}}):
                sb = {'shots': [{'id': 's01', 'line': 'x', 'scene': {'type': 'film'}}], 'film': {'models': {'lift': {}}}, 'format': 'machine', 'language': 'en'}
                if max(scores[:looks_]) < 5:
                    self.assertRaises(world.Weak, world.make, Path(d), sb)
                else:
                    world.make(Path(d), sb); self.assertTrue(sb['film']['ready'])
            self.assertEqual(len(n), looks_)

    def test_little_left(self):
        from vstudio import agy
        for a, want in (({'hours': {'left': .1, 'reset': 9e9}}, True), ({'hours': {'left': .1, 'reset': 5}}, False), ({'hours': {'left': .8, 'reset': 9e9}, 'week': {'left': .05, 'reset': 9e9}}, True), ({}, False)):
            with mock.patch.object(agy, 'read_json', lambda *b: {'now': 'x', 'accounts': {'x': a}}):
                self.assertEqual(agy.low(), want)

    def test_after_a_weak_drawn_film_the_next_topic_gets_real_photos(self):
        from vstudio import pipeline
        asked, built = [], []
        def take(count, used, only, drawn, like=0):
            asked.append(drawn); return [{'idea': f'topic {len(asked)}', 'format': 'machine' if drawn else 'how', 'style': 'x'}]
        def build(p, auto):
            built.append(p.name)
            if len(built) == 1:
                raise world.Weak('4/10')
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pipeline.trending, 'take', take), mock.patch.object(pipeline, 'build', build), mock.patch.object(pipeline, 'new', lambda r, auto=None: Path(d) / r['idea']), mock.patch.object(pipeline.series, 'active', lambda: None), \
                mock.patch.object(pipeline.show, 'today', lambda d: None), mock.patch.object(pipeline.hits, 'today', lambda d: None), mock.patch.object(pipeline.agy, 'low', lambda: False), mock.patch('vstudio.auto.settings', lambda: {'drawn': 1, 'alike': 1}):
            self.assertEqual(pipeline.daily(1), ['topic 2'])
        self.assertEqual((asked, built), ([1, 0], ['topic 1', 'topic 2']))                   # one try, not two, and no second drawn film


class Quick(unittest.TestCase):
    def test_a_painted_cover_does_not_redraw_the_scenes(self):
        from vstudio import render
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); (p / 'media').mkdir(); sty = sorted(x.name for x in paths.STYLES.iterdir() if (x / 'kit.js').exists())[0]; (p / 'media/s01.jpg').write_bytes(b'1'); (p / 'media/s02.jpg').write_bytes(b'2')
            shot = {'id': 's01', 'scene': {'type': 'photo'}}; b = 'https://vs.local/project/media/'; data = {'shots': [shot], 'images': {'s01': b + 's01.jpg', 's02': b + 's02.jpg'}, 'style': {'id': sty}, 'wide': False, 'title': 'x', 'cast': [], 'seed': 1, 'geo': None}; key = lambda: render.shot_key(p, data, shot, 'e'); k = key()
            (p / 'media/cover_art.jpg').write_bytes(b'3'); self.assertEqual(key(), k); (p / 'media/s02.jpg').write_bytes(b'4'); self.assertNotEqual(key(), k)

    def test_without_a_graphics_card_the_processor_writes_the_film(self):
        from vstudio import render
        used = []
        def run(cmd, **k):
            used.append(cmd[cmd.index('-c:v') + 1])
            if used[-1] == 'h264_nvenc':
                raise RuntimeError('no device')
            Path(cmd[-1]).write_bytes(b'film')
        with tempfile.TemporaryDirectory() as d, mock.patch.object(render, 'run', run), mock.patch.object(render, '_loudnorm', lambda w: 'anull'), mock.patch.object(render, '_card', {'on': True}):
            for _ in (1, 2):
                self.assertEqual(render.assemble(Path(d), [Path(d) / 'a.mp4'], Path(d) / 'm.wav', {'duration': 45}).read_bytes(), b'film')
        self.assertEqual(used, ['h264_nvenc', 'libx264', 'libx264'])

    def test_a_file_somebody_looks_at_is_moved_a_moment_later(self):
        from vstudio import util
        n = []
        def move(a, b):
            n.append(1)
            if len(n) < 4:
                raise PermissionError(5, 'Access is denied')
        with mock.patch.object(util.os, 'replace', move):
            util.swap('a', 'b')
        self.assertEqual(len(n), 4)

    def test_the_line_for_posting(self):
        from vstudio import auto
        with tempfile.TemporaryDirectory() as d, mock.patch.object(auto, 'SETTINGS', Path(d) / 'a.json'):
            self.assertEqual(doctor.least(), 4.5); auto.save({'least': 6}); self.assertEqual(doctor.least(), 6); auto.save({'least': 11}); self.assertEqual(doctor.least(), 6); auto.save({'least': 0}); self.assertEqual(doctor.least(), 0)


class Redraw(unittest.TestCase):
    def film(self, n, kind):
        return {'title': 'T', 'format': 'history', 'language': 'en', 'engine': 'scenes', 'wide': True, 'shots': [{'id': f's{i:02d}', 'line': f'sentence number {i} is here', 'scene': {'type': kind(i), 'title': 'x'}} for i in range(1, n + 1)]}

    def test_never_more_scenes_are_wanted_than_there_is_room_for(self):
        sb = self.film(20, lambda i: 'words'); asked = []; ids = [s['id'] for s in sb['shots']][5::2]
        def llm_(prompt, check, **k):
            got = re.findall(r'^(s\d\d): "', prompt, re.M); asked.append(got); return check({'scenes': {i: {'type': 'year', 'year': '1950', 'title': 'x'} for i in got}})
        with mock.patch.object(story.llm, 'complete_json', llm_), mock.patch.object(story.looks, 'room', lambda sb, skip=(): {'year': 3}), mock.patch.object(story, 'clean_scene', lambda raw, *a: (raw, None)):
            got = story.redraw(sb, ids); self.assertEqual(len(asked[0]), 3); self.assertEqual(sorted(got), sorted(asked[0]))
            with mock.patch.object(story.looks, 'room', lambda sb, skip=(): {'year': 0}):
                asked.clear(); self.assertEqual(story.redraw(sb, ids), {}); self.assertEqual(asked, [])                            # no room: no question

    def test_good_scenes_are_kept_and_only_the_rest_is_asked_again(self):
        sb = self.film(20, lambda i: 'words'); ids = ['s06', 's09', 's12', 's15']; said = []
        def llm_(prompt, check, repairs=1, **k):
            try:
                return check({'scenes': {'s06': {'type': 'year', 'n': 1}}})
            except ValueError as e:
                said.append(str(e)); return check({'scenes': {'s06': {'type': 'year', 'n': 2}, 's09': {'type': 'year', 'n': 2}}})
        with mock.patch.object(story.llm, 'complete_json', llm_), mock.patch.object(story.looks, 'room', lambda sb, skip=(): {'year': 9}), mock.patch.object(story, 'clean_scene', lambda raw, *a: (raw, None)):
            got = story.redraw(sb, ids)
        self.assertEqual({k: v['n'] for k, v in got.items()}, {'s06': 1, 's09': 2}); self.assertIn('Send ONLY these again: s09, s12, s15', said[0])


if __name__ == '__main__':
    unittest.main()
