"""The phone test (who swiped when) and the card "How your channel grows"."""
import datetime, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from vstudio import auto, growth, paths, publish, vault
from vstudio.util import read_json, write_json


class Board(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name); self.subs = 40
        for p in (mock.patch.object(growth, 'FILE', self.d / 'growth.json'), mock.patch.object(publish, 'HISTORY', self.d / 'posted.json'), mock.patch.object(paths, 'OUTPUT', self.d / 'out'), mock.patch.object(vault, 'info', lambda k=None: {'followers': self.subs} if k == 'youtube' else None), mock.patch.object(auto, 'SETTINGS', self.d / 'auto.json')):
            p.start(); self.addCleanup(p.stop)
        (self.d / 'out').mkdir()

    def post(self, *views):
        now = time.time(); write_json(publish.HISTORY, [{'platform': 'youtube', 'id': f'v{i}', 'project': f'p{i}', 'title': f'T{i}', 'at': now - i * 86400, 'views': v, 'url': 'u'} for i, v in enumerate(views)])

    def video(self, name, state='', sb=None):
        p = self.d / 'out' / name; p.mkdir(); (p / 'final_9x16.mp4').write_bytes(b'x'); write_json(p / 'final.json', {'duration': 45}); write_json(p / 'storyboard.json', {'title': name, **(sb or {})})
        return p

    def test_numbers_are_kept_and_compared(self):
        self.assertIsNone(growth.card()); self.post(1200, 900, 300); growth.note(); self.assertTrue(all(v == 0 for v in read_json(growth.FILE)['won'].values())); c = growth.card()
        self.assertEqual((c['won'], c['streak'], c['today'], c['over'], c['week']['views']), ([], 3, True, 1, None)); self.assertNotIn('days', c['goals'][0])          # the first look celebrates and compares nothing
        d = read_json(growth.FILE); day = lambda n: (datetime.date.today() - datetime.timedelta(n)).isoformat(); d['days'].update({day(7): {'all': 1400, 'subs': 30}, day(14): {'all': 900, 'subs': 20}}); write_json(growth.FILE, d)
        self.subs = 52; self.post(2100, 900, 300); growth.note(); growth.note(); c = growth.card()
        self.assertEqual(c['week'], {'views': 1900, 'before': 500, 'subs': 22}); self.assertEqual({x['key'] for x in c['won']}, {'short2000', 'subs50'}); g = {x['what']: x for x in c['goals']}
        self.assertEqual(g['subscribers']['next'], 100); self.assertEqual(g['subscribers']['days'], 15); self.assertEqual(c['best']['title'], 'T0')
        with mock.patch.object(auto, 'settings', return_value={'board': False}):
            self.assertIsNone(growth.card())

    def test_days_in_a_row(self):
        t = datetime.date(2027, 1, 10); e = lambda n, **k: {'platform': 'youtube', 'at': datetime.datetime(2027, 1, 10 - n, 12).timestamp(), **k}
        self.assertEqual(growth.streak([e(0), e(1), e(3)], t), (2, True)); self.assertEqual(growth.streak([e(1), e(2)], t), (2, False)); self.assertEqual(growth.streak([e(2)], t), (0, False)); self.assertEqual(growth.streak([e(0, gone=True)], t), (0, False))

    def test_who_swiped_when(self):
        p = self.video('2027-01-01-a'); q = self.video('2027-01-02-b')
        write_json(p / 'choice.json', {'state': 'waiting'})
        with mock.patch.object(auto, 'choice', lambda x: {'state': 'waiting'} if x.name.endswith('a') else {}):
            self.assertIsNone(growth.tested(p)); growth.swiped(p, 1.2); growth.swiped(p, 40); self.assertEqual(growth.swiped(p, 44.96), {'n': 3, 'gone': 1, 'stay': 40})
            L = growth.feed(); self.assertEqual([x['id'] for x in L], ['2027-01-01-a', '2027-01-02-b']); self.assertEqual((L[0]['test']['n'], L[1]['test'], L[0]['other']), (3, None, False))
        for bad in (-1, 'x', float('nan')):
            with self.assertRaises(ValueError):
                growth.swiped(p, bad)
        import os
        os.utime(p / 'final_9x16.mp4', (1, 1)); self.assertIsNone(growth.tested(p)); self.assertEqual(growth.swiped(p, 5)['n'], 1)          # built anew, judged anew
