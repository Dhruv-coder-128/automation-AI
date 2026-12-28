"""The first seconds: a bright picture that fills the screen, a second opening the user can choose, the number that says who stayed, and the series of the mascot."""
import datetime, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vstudio import ends, learn, mascot, opening, options, paths, publish, render, series, show, story, util, voice

NOW = ['Papa har subah ek rupya maangte hain.', 'Ghar mein crore rupaye pade hain.', 'Aaj bete ne mana kar diya aur chala gaya.']
ALT = ['Is bete ne crore rupaye nadi mein phenke.', 'Papa sirf muskuraye.', 'Phir unhone usse ek purana sikka diya aur roye.']
REST = [f'Kahani ki line number {i} yahan se aage badhti hai.' for i in range(1, 9)]


def shot(i, line, t='photo', q='Coin'):
    return {'id': f's{i:02d}', 'line': line, 'speech': line, 'scene': {'type': t}, 'media_query': q, 'transition': 'cut'}


def film(alt=True):
    sb = {'title': 'x', 'language': 'hinglish', 'format': 'history', 'engine': 'scenes', 'style': 'x', 'shots': [shot(i + 1, t) for i, t in enumerate([*NOW, *REST])], 'opening': {'cuts': True, 'way': 'b'}, 'see': 'father begging', 'chapters': [{'title': 'a', 'shot': 0}, {'title': 'b', 'shot': 6}]}
    if alt:
        L = [shot(i + 1, t) for i, t in enumerate(ALT)]; sb['shots'] += L; opening.split(sb, 3, {'k': 3, 'see': 'coins in a river', 'way': 'a', 'lines': ALT, 'now': NOW})
    return sb


class Pictures(unittest.TestCase):
    def test_bright_beginning(self):
        sb = film(False); S = sb['shots']; S[0]['scene'] = {'type': 'meter'}; S[1]['scene'] = {'type': 'hidden'}; S[4]['scene'] = {'type': 'words'}; S[5].update(scene={'type': 'money'}, media_query=''); sb['subject'] = 'Coin of Akbar'; opening.show(sb); self.assertEqual(S[5]['media_query'], 'Coin of Akbar')
        self.assertEqual([S[i]['scene']['type'] for i in (0, 1, 4, 5)], ['photo', 'photo', 'words', 'photo']); self.assertTrue(sb['opening']['cuts'])
        for x in ({'format': 'cartoon'}, {'format': 'machine'}, {'engine': 'custom'}):
            self.assertFalse(opening.works({**sb, **x}))
        mine = film(False); mine.update(own=True); mine['shots'][0].update(scene={'type': 'year'}, visual='the year 1983 in red'); opening.show(mine); self.assertEqual(mine['shots'][0]['scene']['type'], 'year')
        self.assertFalse(opening.show({**film(False), 'opts': {'cuts': False}})['opening']['cuts'])

    def test_only_the_same_subject_flashes(self):
        sb = film(False); M = lambda q, **k: {'file': q + '.jpg', 'url': q, 'query': q, 'light': 120, **k}; sb['shots'][3]['media_query'] = 'Sea lion'
        man = {'s01': M('Coin'), 's02': M('Coin mint'), 's03': M('Coin at night', light=20), 's04': M('Sea lion'), 's05': M('Coin seller', people=True), 's11': M('Coin at the end'), 'front1': M('Gold coin')}
        self.assertEqual(sorted(opening.cuts(sb, man)), ['front1', 's02']); self.assertTrue(opening.drawn(sb, man)['full']); self.assertEqual(opening.drawn({**sb, 'opening': None}, man), {}); self.assertGreater(opening.drawn(sb, {'s01': M('Coin', light=50)})['lift'], 1.5)


    def test_a_missing_photo_is_no_card(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t); (p / 'media').mkdir(); have = {}
            for k, q in (('s01', 'Coin'), ('front1', 'Gold coin'), ('front2', 'Coin mint'), ('front3', 'Salami')):
                (p / 'media' / f'{k}.jpg').write_text(k); have[k] = {'file': f'media/{k}.jpg', 'url': k, 'query': q, 'light': 120}
            sb = film(False); S = sb['shots']; S[2]['scene'] = {'type': 'portrait'}; S[3]['scene'] = {'type': 'map'}; got = opening.rescue(p, sb, have)
            self.assertEqual((got['s02']['url'], got['s03']['url'], S[2]['scene']['type'], 's04' in got, 's05' in got), ('front1', 'front2', 'photo', False, False)); self.assertEqual(opening.cuts(sb, got), [])


class Two(unittest.TestCase):
    def test_plan(self):
        meta = {'alt': {'lines': ALT, 'now': NOW, 'see': 's', 'way': 'a'}}; req = {'format': 'history', 'language': 'hinglish', 'length': 60}
        L, a = opening.plan(dict(meta), [*NOW, *REST], req); self.assertEqual((' '.join(L), a['k']), (' '.join(ALT), 3))
        for x, r in (([NOW[0], NOW[1] + ' ' + NOW[2] + ' Aur.', *REST], req), ([*NOW, *REST], {**req, 'opts': {'two': False}}), ([*NOW, *REST], {**req, 'script': 'mine'})):
            self.assertEqual(opening.plan(dict(meta), x, r), ([], None))

    def test_there_and_back(self):
        sb = film(); self.assertEqual([s['id'] for s in opening.both(sb)['shots']][-4:], ['s11', 'x01', 'x02', 'x03']); b, ids = opening.swapped(sb)
        self.assertEqual([s['line'] for s in b['shots']], [*ALT, *REST]); self.assertEqual([s['id'] for s in b['shots']], [f's{i:02d}' for i in range(1, 12)]); self.assertEqual((ids['x01'], ids['s01'], b['see'], b['opening']['way']), ('s01', 'x01', 'coins in a river', 'a'))
        c, _ = opening.swapped(opening.sure(b)); self.assertEqual([s['line'] for s in c['shots']], [*NOW, *REST]); self.assertEqual(c['alt']['lines'], ALT)
        sb['shots'][1]['line'] = 'Kuch aur.'; self.assertNotIn('alt', opening.sure(sb))
        d = film(); a = d['alt']; a['shots'].append(shot(9, 'Ek aur.')); e, _ = opening.swapped(d); self.assertEqual((len(e['shots']), e['chapters'][1]['shot'], e['shots'][7]['line']), (12, 7, d['shots'][6]['line']))

    def test_the_voice_stays(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t); (p / 'audio').mkdir(); (p / 'media').mkdir(); sb = film(); asked = []

            def speak(texts, lines, full, *a):
                asked.append(len(lines)); at, W = 0.0, []
                for x in lines:
                    for w in x.split():
                        W.append([w, round(at, 2), round(at + .25, 2)]); at += .3
                    at += .3
                voice._write(full, b'\x10\x00' * int(at * 24000), 24000); return [voice_word(w) for w in W], 'heard', 'm'
            voice_word = lambda w: w
            util.write_json(p / 'request.json', {'length': 60}); full = opening.both(sb)
            with mock.patch.object(voice, '_gemini', speak):
                W = voice._synth_whole(p, full, 'gemini:auto', {})
            self.assertEqual(asked, [14]); self.assertIn('x03', W); self.assertEqual(W['_take'], voice.take_key(full, 'gemini:auto')); self.assertEqual(voice.timeline(sb, W)['shots'][-1]['id'], 's11')
            for i in ('s01', 'x01', 's05'):
                (p / 'media' / f'{i}.jpg').write_text(i)
            util.write_json(p / 'media' / 'manifest.json', {i: {'file': f'media/{i}.jpg'} for i in ('s01', 'x01', 's05')}); util.write_json(p / 'storyboard.json', sb); util.write_json(p / 'final.json', {'ok': True})
            with mock.patch.object(publish, 'posted', lambda p: {}):
                b = opening.swap(p)
            N = util.read_json(p / 'words.json'); self.assertEqual((N['s01'], N['x01']), (W['x01'], W['s01'])); self.assertEqual([(p / 'media' / f'{i}.jpg').read_text() for i in ('s01', 'x01', 's05')], ['x01', 's01', 's05']); self.assertTrue(util.read_json(p / 'final.json')['stale'])
            with mock.patch.object(voice, '_gemini', side_effect=AssertionError('nothing is recorded again')):
                self.assertEqual(voice._synth_whole(p, opening.both(b), 'gemini:auto', N)['s01'], W['x01'])
            with mock.patch.object(publish, 'posted', lambda p: {'youtube': {'state': 'live'}}), self.assertRaises(ValueError):
                opening.swap(p)

    def test_not_a_part_of_the_length(self):
        seen = []
        with mock.patch.object(voice, 'fit', lambda T, *a: seen.append(round(T, 1)) or (1.0, 0.0)), tempfile.TemporaryDirectory() as t:
            p = Path(t); (p / 'audio').mkdir(); util.write_json(p / 'request.json', {'length': 60})
            say = lambda texts, lines, full, *a: (voice._write(full, b'\x10\x00' * 24000 * 60, 24000), ([[w, round(i * .3, 2), round(i * .3 + .25, 2)] for i, w in enumerate(' '.join(lines).split())], 'heard', 'm'))[1]
            with mock.patch.object(voice, '_gemini', say):
                voice._synth_whole(p, film(False), 'gemini:auto', {}); voice._synth_whole(p, opening.both(film()), 'gemini:auto', {})
        self.assertAlmostEqual(seen[0], seen[1], delta=1.0)


class Stayed(unittest.TestCase):
    def test_lessons(self):
        V = [{'title': f't{i}', 'first': f'Line {i}', 'format': 'history', 'seconds': 50, 'views': 1000, 'engagedViews': e, 'averageViewPercentage': 60, 'way': w} for i, (e, w) in enumerate([(700, 'a'), (640, 'a'), (400, 'd'), (380, 'd')])]
        L = {x['kind']: x for x in learn.lessons(V)}; self.assertIn('53%', L['stay']['text']); self.assertEqual((L['opening']['best'], L['opening']['worst'], L['way']['best']), ('Line 0', 'Line 3', opening.WAYS['a'])); self.assertIsNone(learn.stay({'views': 100, 'engagedViews': 50, 'seconds': 400}))


class Show(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); r = Path(d.name)
        for m, k, f in ((show, 'FILE', 'show.json'), (series, 'FILE', 'series.json'), (mascot, 'FILE', 'mascot.json')):
            p = mock.patch.object(m, k, r / f); p.start(); self.addCleanup(p.stop)

    def test_when(self):
        D = datetime.date; self.assertFalse(show.due('2026-12-27')); show.save({'on': True, 'day': 6}, D(2026, 12, 23))          # a Wednesday
        self.assertEqual([show.due(f'2026-12-{d}') for d in (23, 26, 27, 28)], [False, False, True, True]); util.write_json(show.FILE, {**show.settings(), 'last': '2026-12-28'}); self.assertFalse(show.due('2027-01-02')); self.assertTrue(show.due('2027-01-03'))
        show.save({'every': 'day'}); self.assertEqual([show.due(d) for d in ('2026-12-28', '2026-12-29')], [False, True]); show.save({'on': False}); self.assertIsNone(show.today('2027-01-03'))

    def test_episodes(self):
        T = ['Kathu wants the last mango and hides it in his school bag until it leaks everywhere', 'Kathu tells grandmother that the exam was cancelled and she visits the headmaster herself', 'Kathu sells tickets for a ghost that is really the neighbour snoring behind a wall', 'Kathu repairs the village clock and everybody arrives at a wedding six hours early']; more = [t.replace('Kathu', 'Somebody') + ' again' for t in T]; got = []
        with mock.patch.object(show.llm, 'complete_json', lambda ask, check, **k: check({'name': 'Kathu ke kaarname', 'episodes': T})), mock.patch('vstudio.pipeline.new', lambda r, auto=None: got.append(r) or Path(f'p{len(got)}')):
            show.save({'tone': 'funny', 'length': 45}); show.make(day='2026-12-27')
            r = got[0]; self.assertEqual((r['format'], r['idea'], r['length'], r['toon']['cast'][0]['name'], r['toon']['tone'], r['series']['part'], r['series']['of']), ('cartoon', T[0], 45, 'Kathu', 'funny', 1, 0)); self.assertEqual(show.settings()['last'], '2026-12-27')
            with self.assertRaises(ValueError):
                show.plan()                                               # the same stories once more are refused
        s = r['series']; self.assertEqual(series.number(s, 'en'), 'Part 1'); self.assertIn('complete', series.brief({'series': s})); self.assertTrue(series.outro({'series': s}, 'hinglish')); self.assertIsNone(series.outro({'series': {**s, 'part': 9, 'next': ''}}, 'gu')); self.assertTrue(series.outro({'series': {**s, 'part': 12}}, 'gu'))
        self.assertEqual(len(show.card()['parts']), 4); mascot.save({'character': {'name': 'Bholu', 'kind': 'human'}}); self.assertEqual(show.card()['parts'], [])          # another hero begins anew


if __name__ == '__main__':
    unittest.main()
