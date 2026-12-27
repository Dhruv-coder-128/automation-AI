"""The viewer decides, a story told by two, the mascot of the channel, and new videos every day under "What people watch"."""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vstudio import actors, decide, looks, market, mascot, options, quiz, render, schema, script, story, talk, voice, vox

T = [f'Yeh line number {i} hai aur aap dekh rahe hain.' for i in range(1, 21)]
STOP = {'after': 13, 'question': 'Aap kya karenge?', 'a': 'Button dabayenge', 'b': 'Chup rahenge', 'real': 'b', 'speech': ['आप क्या करेंगे?', 'बटन दबाएंगे', 'चुप रहेंगे']}


def board(lines, **k):
    return {'title': 'x', 'language': 'hinglish', 'format': 'decide', 'engine': 'scenes', 'shots': [{'id': f's{i + 1:02d}', 'line': t, 'speech': 'आप', 'scene': {'type': 'photo'}} for i, t in enumerate(lines)], **k}


def ai(prompt, check, **k):
    return check({'friend': [{'after': a, 'say': f'Phir kya {a} hua?', 'speech': f'फिर क्या {a} हुआ?'} for a in (2, 6, 10, 14, 18)]} if 'curious friend' in prompt else {'stops': [STOP]})


class Decide(unittest.TestCase):
    req = {'format': 'decide', 'language': 'hinglish', 'length': 60}

    def test_card(self):
        for lang in decide.WORDS:
            s = decide.shot({'q': 'Aap kya karenge?', 'a': 'Rukenge', 'b': 'Bhaagenge', 'say': STOP['speech'] if lang == 'hinglish' else []}, lang, True); m = decide.PARTS.match(s['line'])
            self.assertEqual((m['a'], m['b']), ('Rukenge', 'Bhaagenge'), lang); sc, bad = story.clean_scene(s['scene'], 'decide'); self.assertFalse(bad); self.assertEqual(len(sc['items']), 2); self.assertTrue(quiz.is_quiz(s))
        s['line'] = decide.WORDS['gu'][2].format(q='હવે શું?', a='જઈશું', b='રોકાઈશું'); decide.reread(s); self.assertEqual([i['label'] for i in s['scene']['items']], ['જઈશું', 'રોકાઈશું'])

    def test_place(self):
        with mock.patch('vstudio.llm.complete_json', ai):
            L = decide.places(T, self.req)
        sb = decide.insert(board(T, chapters=[{'title': 'a', 'shot': 0}, {'title': 'b', 'shot': 13}]), L); self.assertEqual(sb['shots'][13]['scene']['type'], 'decide'); self.assertEqual([c['shot'] for c in sb['chapters']], [0, 14]); self.assertIn('A: Button dabayenge', sb['ask'])
        self.assertEqual([s['id'] for s in sb['shots']], [f's{i + 1:02d}' for i in range(21)])
        for bad in ({'after': 1}, {'after': 19}, {'b': 'Button dabayenge'}, {'speech': []}, {'a': 'x' * 40}):
            with self.assertRaises(ValueError):
                decide.read({'stops': [{**STOP, **bad}]}, T, 'hinglish', 1)

    def test_length(self):
        self.assertLess(story.target(self.req, 'decide')[1], story.target({**self.req, 'format': 'case'}, 'case')[1]); self.assertEqual(decide.many({**self.req, 'script': 'mine'}), 0); self.assertEqual(decide.many({**self.req, 'wide': True, 'length': 480}), 3)


class Talk(unittest.TestCase):
    req = {'format': 'history', 'language': 'hinglish', 'length': 60, 'opts': {'talk': True, 'friend': 'dadi'}}

    def test_lines(self):
        starts = [0, 5, 12]
        with mock.patch('vstudio.llm.complete_json', ai):
            L, mine = talk.add(T, self.req, starts)
            stop = [dict(STOP, after=10)]; more, his = talk.add(T, self.req, None, stop); self.assertNotIn(more[stop[0]['after'] - 1], [more[i] for i in his]); self.assertEqual(more[stop[0]['after'] - 1], T[9])       # nobody speaks between the story and the decision
        self.assertEqual([t for i, t in enumerate(L) if i not in mine], T); self.assertEqual([L[i] for i in starts], [T[0], T[5], T[12]]); sb = talk.mark(board(L), mine, self.req)
        self.assertEqual(sb['talk'], {'who': 'dadi'}); R = voice.roles(Path('.'), sb, 'Charon'); self.assertEqual(len(R), 5); self.assertEqual(set(R.values()), {'dadi'})
        with mock.patch.multiple(vox, talk=True, roles=R):
            b, r = actors.blocks([voice.spoken(s) for s in sb['shots']]); self.assertEqual((len(b), len(r)), (11, 5)); self.assertEqual(sum(len(p.split()) for p in b), sum(len(voice.spoken(s).split()) for s in sb['shots']))

    def test_never(self):
        for x in ({'format': 'quiz'}, {'format': 'cartoon'}, {'script': 'mine'}, {'opts': {}}):
            self.assertFalse(talk.wanted({**self.req, **x}))


class Mascot(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); p = mock.patch.object(mascot, 'FILE', Path(d.name) / 'mascot.json'); p.start(); self.addCleanup(p.stop)

    def test_off_until_wanted(self):
        self.assertNotIn('mascot', mascot.attach(board(T))); mascot.save({'on': True}); self.assertNotIn('mascot', mascot.attach(board(T, opts={'mascot': False}))); self.assertNotIn('mascot', mascot.attach(board(T, format='cartoon')))

    def test_moments(self):
        mascot.save({'on': True, 'often': 'much', 'side': 'left', 'words': ['Arre!', ''], 'character': {'name': 'Bholu', 'kind': 'human', 'hair': 'curly'}}); sb = board(T + ['Subscribe karein.']); sb['shots'][-1]['scene'] = {'type': 'outro'}; sb['shots'][4]['scene'] = {'type': 'list'}; mascot.attach(sb)
        L = [i for i, s in enumerate(sb['shots']) if s.get('guest')]; self.assertGreaterEqual(len(L), 3); self.assertGreater(L[0], 1); self.assertNotIn(4, L); self.assertEqual(L[-1], 20); self.assertEqual({sb['shots'][i]['guest']['side'] for i in L[:-1]}, {-1}); self.assertEqual({sb['shots'][i]['guest'].get('say') for i in L[:-1]}, {'Arre!'})
        mascot.save({'character': {'name': 'Neu'}}); self.assertEqual(mascot.drawn(sb, sb['shots'][L[0]])['guest']['c']['name'], 'Bholu')          # a film that is made keeps its own
        back = schema.normalize(json.loads(json.dumps(sb)), language='hinglish')['shots']; self.assertEqual([i for i, s in enumerate(back) if s.get('guest')], L)
        same, _ = script.edited(sb['shots'], [{'id': s['id'], 'line': s['line']} for s in sb['shots']], 'hinglish'); self.assertEqual([i for i, s in enumerate(same) if s.get('guest')], L)

    def test_friend(self):
        mascot.save({'on': True}); sb = board(T); sb['shots'][6]['by'] = 'friend'; mascot.attach(sb); self.assertEqual([i for i, s in enumerate(sb['shots']) if s.get('guest')], [6]); self.assertTrue(sb['shots'][6]['guest']['speaks'])
        with self.assertRaises(ValueError):
            mascot.save({'character': {'name': ''}})


class Watch(unittest.TestCase):
    def test_new_questions(self):
        for wide in (False, True):
            a, b = (json.dumps(market.questions('US', wide, k, 20800)) for k in (0, 1)); self.assertNotEqual(a, b); self.assertNotEqual(a, json.dumps(market.questions('US', wide, 0, 20801)))


if __name__ == '__main__':
    unittest.main()
