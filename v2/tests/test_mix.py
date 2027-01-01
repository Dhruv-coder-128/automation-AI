"""The factory of animations, the kinds that stand on others, and the helper in the corner."""
import json, random, re, shutil, subprocess, unittest
from unittest import mock
from vstudio import cta, formats, helper, jobs, looks, paths, publish, schema, story, voice_gemini

TYPES = ['photo'] * 9 + ['words', 'list', 'map_zone', 'year', 'versus', 'meter', 'portrait', 'globe', 'cause', 'clip', 'clip', 'money', 'choice', 'map_route']


def film(fmt='any'):
    return {'format': fmt, 'engine': 'scenes', 'shots': [{'id': f's{i}', 'scene': {'type': t, 'year': '1900', 'value': '5', 'title': 'x'}} for i, t in enumerate(TYPES)]}


class Factory(unittest.TestCase):
    def test_no_animation_ever_comes_back(self):
        rng = random.Random(3); rows, pairs = [], []
        for n in range(30):
            sb = film(('map', 'history', 'any')[n % 3]); self.assertEqual(looks.cast(sb, looks.shown(rows, sb['format']), rng), []); v = [(s['scene']['type'], s['scene']['v']) for s in sb['shots']]
            self.assertEqual(len(set(v)), len(v)); self.assertFalse([x for x in v if any(x in r['v'] for r in rows)], n); self.assertTrue(all(looks.known(*x) for x in v)); self.assertEqual(looks.again(sb), [])
            two = {tuple(x[1][4:].split('.')[:2]) for x in v if x[1].startswith('mix:') and looks.family(x[0]) == 'pic'}; self.assertLessEqual(len(two & set().union(*pairs[:4])) if pairs else 0, 1); pairs.insert(0, two); rows.insert(0, {'v': set(v), 'format': sb['format']})

    def test_a_recipe_stays_and_a_wrong_one_is_replaced(self):
        v = looks.recipe('photo', {}, {}, random.Random(1)); self.assertTrue(looks.known('photo', v)); self.assertFalse(looks.known('words', v)); self.assertFalse(looks.known('photo', 'mix')); self.assertFalse(looks.known('photo', 'mix:whole.fly'))
        sc, bad = story.clean_scene({'type': 'photo', 'title': 'T', 'v': v}, 'any'); self.assertEqual(sc['v'], v); self.assertNotIn('v', story.clean_scene({'type': 'photo', 'title': 'T', 'v': 'mix:evil'}, 'any')[0])
        sb = film(); looks.cast(sb, {}, random.Random(2)); old = [s['scene']['v'] for s in sb['shots']]; looks.cast(sb, {}, random.Random(5)); self.assertEqual(old, [s['scene']['v'] for s in sb['shots']])
        with mock.patch.object(looks, 'history', return_value=[]):
            self.assertNotEqual(looks.restage(sb, 's0', 1), old[0])
        cut = {'type': 'map_route', 'blocked': True}; self.assertEqual(looks.options(cut), ['severed'])

    def test_the_lists_are_the_ones_of_the_engine(self):
        js = (paths.ENGINE / 'kit' / 'variants_mix.js').read_text(encoding='utf-8')
        for f, x in looks.parts().items():
            self.assertTrue(all('mix' in looks.variants()[t] for t in x['types']), f)
            for axis, L in x.items():
                self.assertEqual(len(L), len(set(L))); self.assertTrue(axis == 'types' or all(re.fullmatch(r'[a-z]+', i) for i in L))
        rt = (paths.ENGINE / 'runtime.js').read_text(encoding='utf-8'); self.assertTrue(all(re.search(rf"\\b{t}: 1", rt) or f"'{t}'" in rt for t in looks.TRANS)); self.assertTrue(set(looks.TRANS) < set(schema.TRANSITIONS)); self.assertFalse({'iris', 'dots', 'rings'} & set(looks.TRANS)); self.assertGreaterEqual(len(looks.TRANS), 30)
        self.assertNotIn('ring', js.split('const MIX = ')[1].split('\n')[0])

    def test_transitions_rest_too(self):
        rows = []
        for n in range(6):
            sb = looks.assign({'engine': 'scenes', 'format': 'any', 'shots': film()['shots']}, rows, n); t = set(sb['art']['trans']); self.assertFalse(any(t & set(r['trans']) for r in rows)); rows.insert(0, looks.row(sb))


class Kinds(unittest.TestCase):
    def test_every_new_kind_is_in_every_table(self):
        for k, b in formats.KIN.items():
            self.assertIn(k, formats.PRO); self.assertIn(b, formats.PRO); self.assertIn(k, story.CRAFT); self.assertIn(k, story.PICTURES); self.assertTrue(story.SCENES[k]); self.assertIn(k, publish.BROAD); self.assertIn(k, voice_gemini.STYLE); self.assertIn(k, voice_gemini.AUTO)
            self.assertTrue(all(k in w for w in cta.WORDS.values())); self.assertGreaterEqual(len(formats.FORMATS[k]['ideas']), 10); self.assertFalse(set(story.SCENES[k]) & set(looks.GONE))
        self.assertGreater(len(looks.for_format('any')), len(looks.for_format('history')))


class Helper(unittest.TestCase):
    def setUp(self):
        jobs.init()

    def test_it_offers_only_what_exists(self):
        a = helper.clean({'answer': 'Haa', 'buttons': [{'label': 'x', 'open': 'bank'}, {'label': 'My channel', 'open': 'channel'}, {'label': 'Go', 'topic': 'History of Junagadh', 'kind': 'nonsense', 'seconds': 61}, 'junk']})
        self.assertEqual(a['buttons'], [{'label': 'My channel', 'open': 'channel'}, {'label': 'Go', 'topic': 'History of Junagadh', 'kind': 'any'}]); self.assertRaises(ValueError, helper.clean, {'answer': ''})

    def test_a_key_or_password_is_never_sent(self):
        with mock.patch.object(helper.llm, 'complete_json') as ai:
            for t in ('password: abcdef', 'my key is AIza' + 'x' * 30, 'otp che 123456'):
                self.assertIn('did not send', helper.ask([{'me': True, 'text': t}])['answer'])
            ai.assert_not_called(); ai.return_value = {'answer': 'ok', 'buttons': []}; helper.ask([{'me': True, 'text': 'password: abcdef'}, {'me': False, 'text': 'no'}, {'me': True, 'text': 'how do I post'}]); self.assertNotIn('abcdef', ai.call_args[0][0]); self.assertEqual(ai.call_args[1]['stage'], 'helper')

    def test_gujarati_is_not_answered_in_hindi(self):
        for t, l in (('mare junagadh par video banavvo che', 'Gujarati in Latin'), ('mujhe video banana hai kaise karu', 'Hindi in Latin'), ('how do I post this', 'the language'), ('મારે વિડિયો', 'Gujarati in Guj')):
            self.assertTrue(helper.tongue(t).startswith(l), t)
        with mock.patch.object(helper.llm, 'complete_json') as ai:
            ai.side_effect = lambda p, check, **k: check({'answer': 'Aap yeh video bana sakte hain', 'buttons': []}); self.assertTrue(helper.ask([{'me': True, 'text': 'mare video kem banavvo che'}]).get('offline'))

    def test_it_knows_the_guide_and_speaks_without_an_ai(self):
        self.assertTrue(any('phone' in h.lower() for h, _ in helper.find('mobile ma kevi rite chalavu'))); self.assertTrue(any('voice' in h.lower() for h, _ in helper.find('avaj kharab che')))
        with mock.patch.object(helper.llm, 'complete_json', side_effect=RuntimeError('down')):
            r = helper.ask([{'me': True, 'text': 'google drive ma video kem jay'}]); self.assertTrue(r['offline']); self.assertIn('Drive', r['answer'])
        self.assertRaises(ValueError, helper.ask, []); h = helper.hello(); self.assertEqual(len(h['lines']), 4); self.assertNotIn('@', json.dumps(h))
