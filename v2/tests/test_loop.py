"""Shorts stopped at about 1,200 views: the end that runs into the beginning, the first ten seconds, topics close to the viewer, and the card that says why."""
import json, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from vstudio import alike, cta, ends, formats, hits, insta, learn, looks, options, schema, story, trending, voice
from vstudio.util import write_json


def film(n=14, wide=False, **kw):
    return {'title': 'T', 'format': 'history', 'engine': 'scenes', 'language': 'hinglish', 'wide': wide, 'shots': [{'id': f's{i + 1:02d}', 'line': f'Line number {i} is here.', 'scene': {'type': 'photo', 'title': 'x'}} for i in range(n)], **kw}


def words(sb, dur=5.0):
    return {s['id']: {'dur': dur, 'wav': 'x', 'gap': .2, 'words': [['a', 0, .5]]} for s in sb['shots']}


class Loop(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.object(cta, 'channel', return_value=('Katha Scope', None)), mock.patch.object(cta, 'wanted', return_value={'logo': True, 'ask': True, 'ends': True}), mock.patch.object(ends, 'other', return_value=None)):
            p.start(); self.addCleanup(p.stop)

    def test_a_short_signs_on_its_last_picture(self):
        sb = ends.add(film()); self.assertEqual(len(sb['shots']), 14); self.assertEqual(sb['loop'], {'ask': ''}); self.assertEqual(ends.seconds({'length': 45}), 0); self.assertEqual(ends.seconds({'length': 45, 'opts': {'ending': 'card'}}), 3.0)
        self.assertEqual(len(ends.add(sb)['shots']), 14); tl = voice.timeline(sb, words(sb)); at = cta.asked(sb, tl)
        self.assertAlmostEqual(at[-1] + cta.LEN, tl['duration'], delta=.1); self.assertLess(tl['shots'][-1]['dur'], 5.5); self.assertEqual(len(at), 2); self.assertGreater(at[-1] - at[0], 13); self.assertEqual(len(cta.sounds(sb, tl)), 8)
        kurz = ends.add(film(8)); self.assertEqual(len(cta.asked(kurz, voice.timeline(kurz, words(kurz)))), 1)
        card = ends.add(film(opts={'ending': 'card'})); self.assertEqual(card['shots'][-1]['scene']['type'], 'outro'); self.assertNotIn('loop', card); long = ends.add(film(40, True)); self.assertEqual(long['shots'][-1]['scene']['type'], 'outro'); self.assertNotIn('loop', long)
        self.assertNotIn('loop', ends.add(film(opts={'ends': False}))); self.assertEqual(options.clean({'ending': 'card'}), {'ending': 'card'}); self.assertEqual(options.clean({'ending': 'loop'}), {})

    def test_an_old_film_keeps_its_end(self):
        sb = film(); tl = voice.timeline(sb, words(sb)); self.assertEqual(cta.asked(sb, tl), cta.moments(sb, tl)); self.assertGreater(tl['shots'][-1]['dur'], 5.9)

    def test_the_next_part_is_named_and_instagram_says_follow(self):
        sb = ends.add(film(), req={'series': {'name': 'X', 'part': 1, 'of': 3, 'next': True}}); self.assertEqual(sb['loop']['ask'], 'Part 2 channel par'); sb['look'] = next(iter(looks.looks()))
        last = ends.add(film(), req={'series': {'name': 'X', 'part': 3, 'of': 3}}); self.assertEqual(last['loop']['ask'], 'Part 1 channel par')
        P = cta._pages(sb, 2, Path('.'), 'Katha Scope', None); self.assertIn('Part 2 channel par', P[1]['html']); self.assertNotIn('Part 2 channel par', P[0]['html'])
        with tempfile.TemporaryDirectory() as d:
            write_json(Path(d) / 'storyboard.json', sb); self.assertTrue(insta.needs(Path(d))); ig, at = insta.board(Path(d), sb); self.assertIsNone(at); self.assertEqual(ig['loop']['ask'], 'Part 2 page par'); self.assertIn('Following', cta._pages(ig, 1, Path('.'), 'K', None)[0]['html']); self.assertEqual(sb['loop']['ask'], 'Part 2 channel par')


class Words(unittest.TestCase):
    def test_the_first_ten_seconds(self):
        def raw(*first):
            return {'story': [{'part': 'hook', 'text': ' '.join(first)}] + [{'part': p, 'text': 'Phir ek aur kadam aage badha aur sab badal gaya. Kisi ne yeh socha nahi tha.'} for p in story.PARTS[1:]]}
        story.read_story(raw('Amul banane waale ne kabhi doodh nahi piya.', 'Aur marne tak ek bhi share nahi rakha.'), 60, 130)
        with self.assertRaisesRegex(ValueError, 'too long for the first ten'):
            story.read_story(raw('Free web kisne banaya?', 'Geneva ke CERN laboratory mein hazaron scientist roz subah se shaam tak chhote particles ko aapas mein takra rahe the.'), 60, 130)


class Near(unittest.TestCase):
    def test_far_away_topics_are_dropped(self):
        self.assertEqual([i['idea'] for i in trending.close([{'idea': 'a', 'near': 9}, {'idea': 'b', 'near': 3}, {'idea': 'c'}, {'idea': 'd', 'near': 'x'}])], ['a', 'c']); self.assertIn('NEAR THE VIEWER', trending._prompt({}, 5)); self.assertIn('NEAR THE VIEWER', alike.prompt([{'title': 'T', 'format': 'map', 'views': 5}], []))
        self.assertTrue(trending.HOME.search('Why every train in India stops at night')); self.assertFalse(trending.HOME.search('Why Cabinda is cut off from Angola'))

    def test_old_far_topics_no_longer_wait(self):
        import datetime
        day = datetime.date.today().isoformat(); d = {'ideas': [{'idea': 'Why Cabinda is cut off', 'format': 'map', 'of': 'x', 'day': day}, {'idea': 'Why the Siachen glacier eats soldiers', 'format': 'map', 'of': 'x', 'day': day, 'near': 9}]}
        with mock.patch.object(trending, '_used', return_value=[]), mock.patch.object(trending, 'subjects', return_value={}):
            self.assertEqual([i['idea'][:15] for i in alike._open(d)], ['Why the Siachen'])


class Why(unittest.TestCase):
    def test_curve(self):
        d = 50; w = learn.watched([(i / 100, 1.5 - .5 * min(1, i / 6) - .006 * i - (.15 if i > 91 else 0)) for i in range(1, 101)], d); self.assertLess(w['last'], .8); self.assertLess(w['ten'], 1); self.assertGreater(w['again'], 1.3)

    def test_reasons_come_from_numbers(self):
        V = {str(i): {'views': 900, 'engagedViews': 450, 'seconds': 60, 'day': .96, 'ten': .74, 'last': .4 if i < 5 else .97, 'again': 1.08 if i < 5 else 1.5, 'card': i < 5} for i in range(8)}; now = time.time()
        H = [{'platform': 'youtube', 'id': str(i), 'at': now - (20 - i) * 86400, 'views': 400 if i < 8 else 1600} for i in range(12)]
        with mock.patch.object(learn, 'read_json', return_value={'videos': V}), mock.patch.object(hits, '_shorts', return_value=H):
            W = learn.why(); self.assertEqual(len(W), 5); t = ' '.join(a for a, _ in W); [self.assertIn(x, t) for x in ('96%', '50 of 100', '26 of 100', '60 of 100', '1,600')]; self.assertIn('work', W[-1][1])
        with mock.patch.object(learn, 'read_json', return_value={}):
            self.assertEqual(learn.why(), [])
