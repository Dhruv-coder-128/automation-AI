"""Cartoons, and everything the user makes without a programmer: presets, characters, themes, and the voices of this PC."""
import json, re, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vstudio import auto, home_voice, llm, looks, paths, pipeline, presets, publish, render, story, themes, toon, trending, vox, voice, voice_gemini as g, paint

vox.ready = lambda: False
CAST = [{'id': 'kaka', 'name': 'Kaka', 'kind': 'human', 'age': 'old', 'gender': 'male'}, {'id': 'gadhedo', 'name': 'Gadhedo', 'kind': 'donkey'}]


class Own(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); d = Path(self.t.name); (d / 'data').mkdir()
        self.p = [mock.patch.object(presets, 'FILE', d / 'data/presets.json'), mock.patch.object(presets, 'USED', d / 'data/preset_ideas.json'), mock.patch.object(themes, 'FILE', d / 'data/themes.json'), mock.patch.object(toon, 'FILE', d / 'data/characters.json'), mock.patch.object(paths, 'OUTPUT', d / 'out')]
        (d / 'out').mkdir(); [x.start() for x in self.p]

    def tearDown(self):
        [x.stop() for x in self.p]; self.t.cleanup()

    def test_a_preset_shapes_the_video(self):
        p = presets.keep({'name': 'Mari Comedy', 'base': 'cartoon', 'how': 'Two uncles quarrel about a phone. ' * 3, 'ideas': ['The phone rings in the well', 'The goat eats the charger'], 'length': 60, 'language': 'gu', 'toon': {'art': 'comic', 'tone': 'funny', 'told': 'narrator'}, 'opts': {'music': 'playful', 'nonsense': 'x'}})
        r = presets.apply({'preset': p['id'], 'idea': 'x', 'toon': {'art': 'soft'}}); self.assertEqual((r['format'], r['toon']['art'], r['toon']['tone'], r['opts']['music']), ('cartoon', 'soft', 'funny', 'playful')); self.assertIn('Two uncles', presets.brief(r)); self.assertNotIn('nonsense', r['opts'])
        q = pipeline.new({**r, 'language': 'gu', 'length': 30}); d = json.loads((q / 'request.json').read_text(encoding='utf-8')); self.assertEqual((d['format'], d['toon']['told'], d['preset']['name']), ('cartoon', 'narrator', 'Mari Comedy'))
        presets.forget(p['id']); self.assertIsNone(presets.get(p['id'])); self.assertIn('Two uncles', presets.brief(d))          # the video keeps its recipe

    def test_presets_travel_and_built_ones_stay(self):
        n = len(presets.all_()); presets.keep({'name': 'A', 'base': 'money', 'how': 'x' * 60, 'ideas': ['How salt became money']}); toon.keep({'name': 'Kaka', 'kind': 'human'}); themes.keep({'name': 'Neem', 'bg': '#1f3d2b', 'accent': '#ff9f2e'}); box = json.dumps(presets.export())
        for x in [*presets.all_()]:
            presets.forget(x['id'])
        self.assertEqual(len(presets.all_()), n); toon.forget(toon.mine()[0]['id']); self.assertGreaterEqual(presets.bring(box), 2); self.assertEqual(len(presets.all_()), n + 1); self.assertEqual(len(toon.mine()), 1)
        for bad in ('', '[]', '{"presets": [{"name": 5}]}', 'x'):
            with self.assertRaises(ValueError):
                presets.bring(bad)

    def test_ideas_of_a_preset(self):
        self.enterContext(mock.patch.object(llm, 'complete_json', side_effect=llm.LLMError('no'))); i = presets.ideas('jungle'); self.assertEqual(len(i['ideas']), 8); self.assertTrue(all(x['preset'] == 'jungle' for x in i['ideas'])); self.assertNotEqual(presets.ideas('jungle', more=True)['ideas'][:3], i['ideas'][:3]); self.assertTrue(presets.take('jungle'))
        self.assertEqual(presets.ideas('gone'), {'ideas': [], 'low': False})

    def test_a_theme_can_always_be_read(self):
        for bg, ink, acc in (('#ffffff', '#ffffff', '#ffff00'), ('#000000', '#111111', '#000033'), ('#808080', '#808080', '#808080')):
            t = themes.look(themes.clean({'name': 'x', 'bg': bg, 'ink': ink, 'accent': acc})); lum = lambda c: sum(k * int(c[i:i + 2], 16) for k, i in ((.3, 1), (.59, 3), (.11, 5))) / 255
            self.assertGreater(abs(lum(t['ink']) - lum(t['th']['in'])), .3, (bg, ink))
        k = themes.keep({'name': 'Mine', 'bg': '#1f3d2b', 'accent': '#ff9f2e'}); self.assertTrue([x for x in looks.looks() if k['id'] in x])

    def test_the_daily_mode_can_use_presets(self):
        self.assertNotIn('cartoon', trending.formats.TRUE)
        with mock.patch.object(auto, 'SETTINGS', Path(self.t.name) / 'data/auto.json'):
            s = auto.save({'formats': ['my:jungle', 'history', 'my:nothing', 'bad']}); self.assertIn('my:jungle', auto.settings()['formats']); self.assertNotIn('bad', auto.settings()['formats'])


class Cartoon(unittest.TestCase):
    JS = (paths.ENGINE / 'kit' / 'toon.js').read_text(encoding='utf-8')

    def test_everything_offered_can_be_drawn(self):
        for name, words in (('kinds', toon.kinds()), ('places', toon.PLACES), ('acts', toon.ACTS), ('moods', toon.MOODS), ('props', toon.PROPS), ('sets', toon.SETS), ('fx', toon.FX), ('arts', toon.ARTS), *toon.LOOK.items()):
            self.assertEqual([w for w in words if w not in ('human', 'male', 'normal') and not re.search(rf'\b{re.escape(w)}\b', self.JS)], [], name)

    def test_nonsense_becomes_a_scene(self):
        sc, bad = toon.scene({'place': 'moon base', 'camera': 'x', 'who': [{'id': 'kaka', 'act': 'fly', 'mood': 'zzz'}, {'id': 'nobody'}], 'fx': 'x'}, CAST); self.assertEqual([w['id'] for w in sc['who']], ['kaka']); self.assertIn(sc['who'][0]['act'], toon.ACTS); self.assertIn(sc['place'], toon.PLACES); self.assertNotIn('fx', sc)

    def shots(self, n=12):
        return [{'id': f's{i:02}', 'line': f'line {i}', 'transition': 'cut', 'scene': toon.scene({'place': 'home', 'camera': 'close', 'boom': 'ARRE', 'speaker': 'kaka', 'who': [{'id': 'kaka', 'act': 'talk'}, *([{'id': 'gadhedo', 'act': 'laugh'}] if i % 3 else [])]}, CAST)[0]} for i in range(n)]

    def test_the_camera_never_stays(self):
        L = toon.film(self.shots()); c = [s['scene']['camera'] for s in L]; self.assertNotIn(c[0], ('close', 'extreme', 'medium')); self.assertNotIn('boom', L[0]['scene']); self.assertFalse(any(c[i] == c[i + 1] == c[i + 2] == c[i + 3] for i in range(len(c) - 3))); self.assertFalse(any(a['scene'] == b['scene'] for a, b in zip(L, L[1:])))

    def test_typed_lines_get_a_picture_even_without_the_ai(self):
        sb = {'title': 'T', 'format': 'cartoon', 'language': 'hinglish', 'toon': {'art': 'bold', 'cast': CAST}, 'shots': self.shots(5)}
        for s in sb['shots']:
            s['speech'] = 'एक'
        sb['shots'][2].update(line='Kaka so gaye', fresh='new', scene={'type': 'toon', 'who': []}); sb['shots'][2].pop('speech')
        with mock.patch.object(llm, 'complete_json', side_effect=llm.LLMError('quota')):
            story.complete(sb)
        s = sb['shots'][2]; self.assertTrue(s['scene']['who']); self.assertNotIn('fresh', s); self.assertEqual(s['line'], 'Kaka so gaye')
        sb['shots'][2].update(fresh='new', scene={'type': 'toon', 'who': []}); say = {'shots': [{'n': 3, 'speech': 'काका सो गए', 'place': 'bedroom', 'who': [{'id': 'kaka', 'act': 'sleep', 'mood': 'tired'}]}]}
        with mock.patch.object(llm, 'complete_json', lambda p, ok, **k: ok(say)):
            story.complete(sb)
        self.assertEqual((sb['shots'][2]['scene']['place'], sb['shots'][2]['speech']), ('bedroom', 'काका सो गए'))

    def test_every_character_has_a_voice_of_its_own(self):
        P = vox.cast([*CAST, {'id': 'ben', 'kind': 'human', 'gender': 'female'}, {'id': 'dikri', 'kind': 'human', 'age': 'kid', 'gender': 'female'}], 'Algieba'); self.assertEqual(len(set(P.values())), 4); self.assertTrue(all(vox.who(v) == v for v in P.values())); self.assertTrue(all((vox.REFS / f'{v}.mp3').exists() for v in P.values()))
        sb = {'toon': {'art': 'bold', 'cast': CAST}, 'art': {}, 'shots': self.shots(3)}
        with mock.patch.object(vox, 'ready', lambda: True):
            self.assertEqual(len(voice.roles(None, sb, 'gemini:auto')), 3); self.assertEqual(len(voice.roles(None, sb, 'gemini:Charon')), 3); self.assertEqual(voice.roles(None, {**sb, 'toon': {**sb['toon'], 'told': 'narrator'}}, 'gemini:auto'), {})

    def test_a_father_is_no_boy(self):
        self.assertEqual(vox.cast([{'id': 'papa', 'gender': 'male', 'age': 'adult'}])['papa'], 'uncle'); self.assertNotEqual(vox.cast([{'id': 'rahul', 'gender': 'male'}])['rahul'], 'uncle')

    def test_one_take_is_cut_at_the_silences(self):
        import numpy as np
        from vstudio import actors
        sr = 8000; r = np.random.default_rng(1); tone = lambda s: r.normal(0, 5000, int(s * sr)); gap = lambda s: np.zeros(int(s * sr)); x = np.concatenate([gap(.2), tone(1.0), gap(.25), tone(.8), gap(1.3), tone(1.2), gap(1.3), tone(.7), gap(.2)]).astype('float32')
        L = actors.cut(x, sr, ['ek do teen char paanch', 'chhe saat aath', 'nau das']); self.assertEqual(len(L), 3); self.assertGreater(len(L[0]), len(L[1])); self.assertGreater(len(L[1]), len(L[2]))

    def test_the_painter_gets_the_faces_and_every_picture_differs(self):
        cast = [{'id': 'dadi', 'name': 'Dadi', 'looks': 'old Indian woman, white hair, red saree', 'kind': 'human'}, {'id': 'chintu', 'name': 'Chintu', 'looks': 'small Indian boy, spiky hair', 'kind': 'human'}]
        sc = {'type': 'toon', 'place': 'kitchen', 'time': 'night', 'camera': 'two', 'who': [{'id': 'chintu', 'act': 'sneak'}, {'id': 'dadi', 'act': 'sleep'}], 'picture': '[chintu] reaches for the last samosa while [dadi] sleeps in a chair.'}
        q, ids = paint.words('movie', sc, cast, 0); self.assertEqual(ids, ['chintu', 'dadi']); self.assertIn('small Indian boy from image 1 reaches', q); self.assertIn('old Indian woman from image 2 sleeps', q); self.assertNotIn('[', q)
        self.assertNotEqual(q, paint.words('movie', {**sc, 'take': 1}, cast, 0)[0]); old, _ = paint.words('clay', {k: v for k, v in sc.items() if k != 'picture'}, cast, 1); self.assertIn('sneaks on tiptoe', old); self.assertEqual(paint.tone('#d96b27'), 'orange')
        self.assertTrue(set(toon.PAINTED) == set(paint.LOOKS) == set(toon.PLAIN)); self.assertTrue(set(toon.PLAIN.values()) <= set(toon.DRAWN))


class Voices(unittest.TestCase):
    def order(self, spare, drama, simple=True):
        with mock.patch.object(vox, 'usable', lambda: drama), mock.patch.object(home_voice, 'ready', lambda: simple):
            g.allow_spare(spare)
            try:
                return g.readers()
            finally:
                g.allow_spare(None)

    def test_who_reads(self):
        self.assertEqual(self.order('only', True), [g.DRAMA, g.HOME]); self.assertEqual(self.order('only', False), [g.HOME]); self.assertEqual(self.order('plain', True), [g.HOME]); self.assertNotIn(self.order('play', True)[0], g.AT_HOME); self.assertIn(g.DRAMA, self.order('play', True)); self.assertNotIn(g.DRAMA, self.order('play', False))
        L = self.order(True, True); self.assertLess(L.index(g.DRAMA), L.index(g.HOME)); self.assertNotIn(L[0], g.AT_HOME)



class Limits(unittest.TestCase):
    """what is left of the free limits, the user's own models, the safety copy, and an Instagram app that works again."""
    def setUp(self):
        import shutil, tempfile
        from unittest import mock
        from vstudio import backup, limits, voice_gemini
        self.d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.d, True); (self.d / 'data').mkdir()
        for o, k, v in ((limits, 'FILE', self.d / 'l.json'), (limits, 'MINE', self.d / 'data' / 'my_models.json'), (backup, 'WHERE', self.d / 'b'), (backup, 'SW', self.d / 'data' / 'backup.json'), (voice_gemini, 'LIMIT', self.d / 'v.json')):
            p = mock.patch.object(o, k, v); p.start(); self.addCleanup(p.stop)

    def test_google_names_the_limit(self):
        from unittest import mock
        from vstudio import limits
        body = lambda n, id_='GenerateRequestsPerDayPerProjectPerModel-FreeTier': json.dumps({'error': {'details': [{'violations': [{'quotaId': id_, 'quotaValue': str(n)}]}, {'retryDelay': '9s'}]}})
        m = limits.model_of('https://generativelanguage.googleapis.com/v1beta/models/gemini-9-flash:generateContent'); self.assertEqual(m, 'gemini-9-flash'); self.assertIsNone(limits.row(m)['limit'])
        for _ in range(3):
            limits.used(m)
        limits.refused(m, 429, body(15, 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier')); self.assertEqual((limits.row(m)['used'], limits.row(m)['minute'], limits.row(m)['out']), (3, 15, False))
        limits.refused(m, 429, body(20)); r = limits.row(m); self.assertEqual((r['limit'], r['left'], r['out'], r['free']), (20, 0, True, True))
        with mock.patch.object(limits, '_day', lambda: '2099-01-01'):
            r = limits.row(m); self.assertEqual((r['used'], r['left'], r['out']), (0, 20, False))                  # a new day: full again, the number stays known
        limits.refused('gemini-paid', 429, body(0)); self.assertFalse(limits.row('gemini-paid')['free']); limits.refused(m, 429, 'not json')

    def test_an_own_model_helps_and_a_wrong_one_is_not_kept(self):
        from unittest import mock
        from vstudio import limits, llm
        with mock.patch.object(limits, 'ask', lambda *a, **k: 'OK'), mock.patch.object(limits, 'look', lambda *a: None):
            self.assertRaises(ValueError, limits.add, {'service': 'openrouter', 'model': 'a/b', 'key': 'k'}); self.assertRaises(ValueError, limits.add, {'service': 'groq', 'model': 'a/b'}); self.assertRaises(ValueError, limits.add, {'service': 'other', 'model': 'x', 'url': 'http://far.example', 'key': 'k'})
            L = limits.add({'service': 'groq', 'model': 'a/b', 'key': 'geheim-123', 'use': 'after'}); self.assertTrue(L[0]['key']); self.assertNotIn('geheim', json.dumps(L) + (self.d / 'data' / 'my_models.json').read_text('utf-8'))
        with mock.patch.object(llm.config, 'load', lambda: {**llm.config.DEFAULTS, 'LLM_PROVIDER': 'antigravity'}):
            self.assertEqual(llm.chain()[-1], 'own:' + L[0]['id']); limits.change(L[0]['id'], use='first'); self.assertEqual(llm.chain()[1], 'own:' + L[0]['id'])
            limits._heads(L[0], {'x-ratelimit-limit-requests': '100', 'x-ratelimit-remaining-requests': '0', 'x-ratelimit-reset-requests': '2m59.5s'}); self.assertTrue(limits.public()[0]['left']['out']); self.assertNotIn('own:' + L[0]['id'], llm.chain())
        with mock.patch.object(limits, 'ask', side_effect=llm.LLMError('HTTP 404: no such model')):
            self.assertRaises(ValueError, limits.add, {'service': 'groq', 'model': 'nope', 'key': 'other'})
        self.assertEqual(len(limits.mine()), 1); self.assertEqual(limits._keys(), {'groq': 'geheim-123'}); limits.change(L[0]['id'], drop=True); self.assertEqual((limits.mine(), limits._keys()), ([], {}))

    def test_the_safety_copy_has_no_secrets_and_comes_back(self):
        import zipfile
        from unittest import mock
        from vstudio import backup, paths
        D = self.d / 'data'; put = lambda n, d: (D / n).write_text(json.dumps(d), 'utf-8')
        put('presets.json', {'a': 1}); put('accounts.json', {'x': 'SECRET'}); put('my_models.json', {'models': [], '_': 'SECRET'})
        with mock.patch.object(paths, 'DATA', D), mock.patch.object(backup.config, 'load', lambda: {'GEMINI_API_KEY': 'SECRET', 'AI_IMAGES': 'off'}), mock.patch.object(backup.config, 'save') as saved:
            n = backup.make()
            with zipfile.ZipFile(backup.WHERE / n) as z:
                self.assertNotIn(b'SECRET', b''.join(z.read(i) for i in z.namelist())); self.assertNotIn('accounts.json', z.namelist())
            put('presets.json', {'a': 2})
            with zipfile.ZipFile(backup.WHERE / n, 'a') as z:
                z.writestr('../evil.json', '{}'); z.writestr('accounts.json', '{}')
            with mock.patch.object(backup.time, 'strftime', lambda *a: 'studio-20990101-000000.zip'):
                backup.back(n)
            self.assertEqual(json.loads((D / 'presets.json').read_text('utf-8')), {'a': 1}); self.assertFalse((self.d / 'evil.json').exists()); self.assertIn('SECRET', (D / 'accounts.json').read_text('utf-8')); self.assertEqual(json.loads((D / 'my_models.json').read_text('utf-8'))['_'], 'SECRET')
            self.assertEqual(len(backup.card()['list']), 2); self.assertRaises(ValueError, backup.back, '../x.zip'); saved.assert_called_once_with({'AI_IMAGES': 'off'})

    def test_the_red_goes_away_when_instagram_works_again(self):
        from unittest import mock
        from vstudio import publish
        A = {'instagram': {'id': '1', 'problem': publish.BLOCKED}}; info = lambda p=None: A if p is None else A.get(p); put = lambda p, d, s=None: A[p].update(d); no = publish.PostError(publish.BLOCKED, auth=True)
        with mock.patch.object(publish.vault, 'info', info), mock.patch.object(publish.vault, 'put', put), mock.patch.object(publish, 'token', lambda p: 't'), mock.patch.object(publish, 'history', lambda: []):
            with mock.patch.object(publish, 'call', side_effect=no):
                publish.refresh_numbers(); self.assertEqual(A['instagram']['problem'], publish.BLOCKED)
            with mock.patch.object(publish, 'call', lambda u, **k: {'data': [{'quota_usage': 2, 'config': {'quota_total': 100}}]} if 'publishing' in u else {'followers_count': 2, 'media_count': 7}):
                publish.refresh_numbers()
        self.assertEqual((A['instagram']['problem'], A['instagram']['posts'], A['instagram']['quota']['used']), ('', 7, 2))

class Whole(unittest.TestCase):
    """a cartoon is one complete story, and a blocked Instagram app is called by its name."""
    def test_the_editor_repairs_and_never_breaks(self):
        from unittest import mock
        from vstudio import llm, toon
        cast = [toon.character(c) for c in CAST]; who = [{'id': cast[0]['id'], 'act': 'talk', 'mood': 'happy'}]
        shots = [{'line': f'Yeh line number {i} hai dosto.', 'speech': 'यह लाइन है दोस्तों।', 'scene': toon.scene({'who': who, 'place': 'home'}, cast)[0]} for i in range(8)]; new = lambda t: {'line': t, 'speech': 'यह नई लाइन है।', 'who': who, 'place': 'street'}
        req = {'idea': 'x', 'language': 'hinglish', 'length': 45, 'toon': {}}; reply = {'fixes': [{'n': 1, 'shot': new('Papa ne mujhse kya chhupaya tha.')}], 'add': [{'after': 8, 'shot': new('Ab main roz rukta hoon.')}]}
        with mock.patch.object(llm, 'complete_json', lambda ask, check, **k: check(reply)):
            out = toon.edit(shots, cast, {}, req, 'hinglish', toon_native(), 40, 60, ''); self.assertEqual((out[0]['line'], out[-1]['line'], len(out)), ('Papa ne mujhse kya chhupaya tha.', 'Ab main roz rukta hoon.', 9))
            self.assertEqual(len(toon.edit(shots, cast, {}, {**req, 'wide': True}, 'hinglish', toon_native(), 40, 60, '')), 8)
        with mock.patch.object(llm, 'complete_json', side_effect=llm.LLMError('silent')):
            self.assertEqual(toon.edit(shots, cast, {}, req, 'hinglish', toon_native(), 40, 60, ''), shots)

    def test_a_blocked_app_is_not_a_missing_permission(self):
        from vstudio import publish
        e = publish._explain(400, json.dumps({'error': {'message': 'API access blocked.', 'type': 'OAuthException', 'code': 200, 'error_subcode': 5258005}}).encode()); self.assertEqual((str(e), e.auth), (publish.BLOCKED, True))
        self.assertIn('permission', str(publish._explain(400, json.dumps({'error': {'message': 'x', 'type': 'OAuthException', 'code': 200}}).encode())))


class Pull(unittest.TestCase):
    """what people watch, the first three sentences, and the first pictures."""
    def test_topics_that_pull(self):
        from unittest import mock
        from vstudio import market, trending
        rows = [{'vid': f'v{i}', 'title': f'Title {i}', 'channel': 'c', 'views': 10 ** 6 * (i + 1), 'subs': 1000, 'days': 5, 'seconds': 60, 'times': 1000.0} for i in range(6)]; words = ['Pipelines in Alaska', 'Helicopter seats', 'Damascus steel', 'Printed banknotes', 'Quicksand rescue', 'Watch springs']
        reply = {'picks': [{'n': i, 'format': 'how', 'idea': words[i], 'subject': words[i], 'twin': words[i][::-1], 'twin_subject': '', 'why': 'w', 'pull': 9} for i in range(6)] + [{'n': 77, 'format': 'how', 'idea': 'no such row'}]}
        with mock.patch.object(market.llm, 'complete_json', lambda ask, check, **k: check(reply)):
            got = market.choose(rows)
        self.assertEqual((len(got), got[0]['idea']), (6, words[0])); self.assertEqual(market.seconds('PT2M50S'), 170); self.assertTrue(market.JUNK.search('Rangbaaz | Official Trailer'))
        import datetime
        with mock.patch.object(market, 'read_json', lambda f, d=None: {'items': [{**g, 'wide': False, 'seen': datetime.date.today().isoformat()} for g in got]}), mock.patch.object(trending, '_used', lambda: [words[5]]), mock.patch.object(trending, 'subjects', lambda: {}):
            L = market.items(False); self.assertEqual((L[0]['idea'], L[0]['twin'] != ''), ('', True)); self.assertIn('Title 1', market.brief({'idea': words[1]}, 'how')); self.assertNotIn('THIS TOPIC', market.brief({'idea': 'another'}, 'how'))

    def test_the_first_sentences(self):
        from unittest import mock
        from vstudio import story
        self.assertTrue(story.dated('Yeh 26 September 1983 ki raat thi.')); self.assertFalse(story.dated('Paanch missiles aa rahi thi, par usne 1983 mein report nahi ki.'))
        parts = [{'part': 'hook', 'text': 'Pehla vaakya yahan hai. Doosra vaakya yahan hai.'}, {'part': 'setup', 'text': '1959 mein ek gaon tha. Wahan ek aadmi rehta tha.'}, {'part': 'rise', 'text': 'Phir kuch hua. Aur sab badal gaya.'}]; req = {'idea': 'x', 'language': 'hinglish', 'length': 60}; new = {'openings': [{'one': 'Haath se khoon beh raha tha', 'two': 'Phir bhi hathoda nahi ruka.', 'three': 'Saamne pura pahaad khada tha.', 'see': 'hands on a hammer', 'stay': 9}], 'best': 1}; meta = {}
        with mock.patch.object(story.llm, 'complete_json', lambda ask, check, **k: check(new)):
            out = story.openings(parts, meta, req, 'history')
        self.assertEqual((out[0]['text'], out[1]['text'], meta['see']), ('Haath se khoon beh raha tha. Phir bhi hathoda nahi ruka.', 'Saamne pura pahaad khada tha. Wahan ek aadmi rehta tha.', 'hands on a hammer')); self.assertEqual(out[2], parts[2])
        with mock.patch.object(story.llm, 'complete_json', side_effect=story.llm.LLMError('silent')):
            self.assertEqual(story.openings(parts, {}, req, 'history'), parts)

    def test_no_map_in_the_first_seconds(self):
        from vstudio import story
        rows = [(i, f'This is line number {i} of it.', None) for i in range(1, 7)]; raw = {'shots': [{'n': i, 'scene': {'type': 'year', 'year': '1959'} if i == 2 else {'type': 'photo'}, 'media_query': f'Thing {i}'} for i in range(1, 7)]}
        with self.assertRaisesRegex(ValueError, 'first three lines'):
            story.read_scenes(raw, rows, 6, 'en', 'history', False)


def toon_native():
    from vstudio import story
    return story.native('hinglish')


if __name__ == '__main__':
    unittest.main()
