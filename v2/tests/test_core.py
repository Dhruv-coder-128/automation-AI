"""Run:  <kit venv python> -m unittest discover -s tests   (from the v2 folder)"""
import unicodedata
import http.client, json, re, shutil, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock

V2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(V2))
from vstudio import paths, schema, voice, util, sandbox, llm, server  # noqa: E402
from vstudio.util import read_json, write_json  # noqa: E402
from vstudio import vox  # noqa: E402
READY, vox.ready = vox.ready, lambda: False                     # the graphics card is not needed for the tests


def board(lines):
    return {'title': 'T', 'shots': [{'line': l, 'set': 'street', 'visual': l} for l in lines]}


HINGLISH = ['Seedha science to yahi kahega, है ना?', 'કોઈને ના કહેવાની છૂટ નથી!', 'Yeh bridge 260 km/h hawa jhel sakta hai']


class Schema(unittest.TestCase):
    def test_unicode_survives(self):
        sb = schema.normalize(board(HINGLISH), language='hinglish')
        self.assertEqual([s['line'] for s in sb['shots']], HINGLISH)
        self.assertEqual([s['id'] for s in sb['shots']], ['s01', 's02', 's03'])

    def test_control_chars_removed(self):
        self.assertEqual(schema.clean('a\x00b\x07  c'), 'ab c')

    def test_rejects_garbage(self):
        for bad in ({}, {'shots': []}, {'title': 'x', 'shots': [{'line': ''}]}, 'text'):
            with self.assertRaises(ValueError):
                schema.normalize(bad)

    def test_bad_enums_are_repaired(self):
        raw = board(HINGLISH); raw['shots'][0].update(caption_mode='huge', transition='explode', sfx=['boom', 'nope'], caption_y=5000)
        s = schema.normalize(raw)['shots'][0]
        self.assertEqual((s['caption_mode'], s['transition'], [c['name'] for c in s['sfx']], s['caption_y']), ('2-3-word', 'cut', ['boom'], 1440))


class Timeline(unittest.TestCase):
    def test_alignment_keeps_script_spelling(self):
        heard = [['seedha', 0.1, 0.4], ['signs', 0.4, 0.8], ['to', 0.8, 0.9], ['yahi', 0.9, 1.2]]
        out = voice._fit_to_script(heard, 'Seedha science to yahi', 1.3)
        self.assertEqual([w for w, _, _ in out], ['Seedha', 'science', 'to', 'yahi'])
        self.assertTrue(all(a <= b for _, a, b in out))
        self.assertEqual(out, sorted(out, key=lambda x: x[1]))

    def test_no_match_at_all(self):
        out = voice._fit_to_script([['zzz', 0.0, 0.5]], 'કોઈને ના કહેવાની છૂટ', 2.0)
        self.assertEqual(len(out), 4)
        self.assertLessEqual(out[-1][2], 2.0)

    def test_frames_are_contiguous(self):
        sb = schema.normalize(board(HINGLISH), language='hinglish')
        words = {s['id']: {'dur': 2.013, 'wav': 'x.wav', 'words': voice._proportional(s['line'], 2.0)} for s in sb['shots']}
        tl = voice.timeline(sb, words)
        frames = 0
        for s in tl['shots']:
            self.assertAlmostEqual(s['start'], frames / 30, places=2)
            frames += s['frames']
        self.assertAlmostEqual(tl['duration'], frames / 30, places=2)
        self.assertEqual(tl['shots'][1]['words'][0][0], 'કોઈને')


class SafeZone(unittest.TestCase):
    def test_wrapping_never_exceeds_width(self):
        """the real fitText from engine/kit/core.js with a fake canvas that measures 0.6em per character."""
        js = """
const fs = require('fs'); global.window = global; global.THREE = {};
const src = fs.readFileSync(process.argv[1], 'utf8'); (0, eval)(src + ';global.fitText = fitText;');
const g = { font: '', measureText(t) { return { width: [...t].length * parseInt(this.font.split(' ')[1]) * 0.6 }; } };
const cases = ['short', 'A very long title that definitely has to wrap onto several lines and shrink', 'Supercalifragilisticexpialidocious'.repeat(2), 'यह पुल 260 km/h की हवा झेल सकता है'];
for (const text of cases) { const f = fitText(g, text, 800, 90, 2); g.font = f.font; const widest = Math.max(...f.lines.map((l) => g.measureText(l).width));
  if (widest > 800 || f.lines.length > 2) { console.log('FAIL', text, widest, f.lines.length); process.exit(1); } }
console.log('OK');
"""
        r = subprocess.run(['node', '-e', js, str(paths.ENGINE / 'kit' / 'core.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.stdout.strip(), 'OK', r.stdout + r.stderr)


class Hashing(unittest.TestCase):
    def test_stable_and_order_independent(self):
        self.assertEqual(util.sha({'a': 1, 'b': 'ગુ'}), util.sha({'b': 'ગુ', 'a': 1}))
        self.assertEqual(util.sha('x'), util.sha('x'))

    def test_boundaries_matter(self):
        self.assertNotEqual(util.sha('ab', 'c'), util.sha('a', 'bc'))


class Sandbox(unittest.TestCase):
    ok = "KIT.shot('s01', (K) => { const w = K.world; w.window(1, 2); K.d.text('fetch the water from window', 1, 2); return () => {}; });"

    def test_accepts_kit_code_with_innocent_words(self):
        self.assertEqual(sandbox.check(self.ok, 's01'), [])

    def test_rejects_escapes(self):
        for bad in ("fetch('http://x')", 'window.location', 'eval("1")', 'Math.random()', 'this.constructor', 'import("x")', 'setTimeout(f, 1)', 'while (true) {}', 'new Function("a")'):
            code = f"KIT.shot('s01', (K) => {{ {bad}; return () => {{}}; }});"
            self.assertTrue(sandbox.check(code, 's01'), bad)

    def test_requires_registration_and_valid_syntax(self):
        self.assertTrue(sandbox.check("const a = 1;", 's01'))
        self.assertTrue(sandbox.check("KIT.shot('s01', (K) => { const = ; });", 's01'))


class Json(unittest.TestCase):
    def test_extracts_from_chatter(self):
        self.assertEqual(llm.extract_json('Sure!\n```json\n{"a": "x}y"}\n```\nDone'), {'a': 'x}y'})
        with self.assertRaises(ValueError):
            llm.extract_json('no json here')


class PathGuard(unittest.TestCase):
    def test_safe_path(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            self.assertEqual(paths.safe_path(base, 'a', 'b.mp4'), (base / 'a' / 'b.mp4').resolve())
            for parts in (['..'], ['..', 'x'], ['a', '..', '..', 'x'], ['C:\\Windows'], ['/etc/passwd'], ['\\\\host\\share'], [''], ['a\x00b']):
                with self.assertRaises(ValueError, msg=parts):
                    paths.safe_path(base, *parts)

    def test_server_routes(self):
        srv = server.Server(('127.0.0.1', 0), server.H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        port = srv.server_address[1]

        def req(method, url, body=None, headers=None):
            c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
            c.request(method, url, body, headers or {})
            r = c.getresponse(); r.read(); c.close()
            return r.status
        try:
            for url in ('/files/..%2F..%2Fx/a.json', '/files/abc/..%2F..%2F..%2FREADME.md', '/files/abc/%2e%2e/%2e%2e/x.json', '/thumbs/..%2Fx.jpg'):
                self.assertIn(req('GET', url), (400, 404), url)
            self.assertEqual(req('POST', '/api/delete', '{"project":"x"}'), 403)          # no CSRF header
            self.assertEqual(req('GET', '/', headers={'Host': 'evil.example'}), 403)       # DNS rebinding
            for pid in ('..', '../..', 'C:\\x', '.'):
                self.assertEqual(req('POST', '/api/delete', json.dumps({'project': pid}), {'X-VStudio': '1'}), 400, pid)
        finally:
            srv.shutdown(); srv.server_close()


class TreeTimeout(unittest.TestCase):
    def test_timeout_returns_even_if_a_grandchild_holds_the_pipe(self):
        import subprocess, sys, time
        from vstudio.util import run_tree
        code = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(40)']); time.sleep(40)"
        t = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            run_tree([sys.executable, '-c', code], '', 2)
        self.assertLess(time.monotonic() - t, 20)


class VoiceAndFormats(unittest.TestCase):
    def test_native_script_voice_maps_back_to_latin_captions(self):
        from vstudio.voice import _map_by_index
        heard = [['चौबीस', 0.1, 0.5], ['घंटे', 0.5, 0.9], ['बिना', 0.9, 1.2], ['खाए', 1.2, 1.6]]
        out = _map_by_index(heard, '24 ghante bina khaye')
        self.assertEqual([w[0] for w in out], ['24', 'ghante', 'bina', 'khaye'])
        self.assertTrue(all(a[2] <= b[1] + 1e-6 for a, b in zip(out, out[1:])))
        self.assertAlmostEqual(out[-1][2], 1.6)

    def test_speech_kept_for_indian_languages_only(self):
        from vstudio import schema
        raw = {'title': 't', 'shots': [{'line': 'ek do', 'speech': 'एक दो', 'set': 's', 'visual': 'v'}] * 3}
        self.assertEqual(schema.normalize(raw, 'stickman-2d', 'hinglish')['shots'][0]['speech'], 'एक दो')
        self.assertNotIn('speech', schema.normalize(raw, 'stickman-2d', 'en')['shots'][0])

    def test_every_format_points_at_a_real_style(self):
        from vstudio import formats, styles
        for k, f in formats.FORMATS.items():
            self.assertIn(f['style'], styles.ids(), k)
            self.assertGreaterEqual(len(f['ideas']), 5)

    def test_question_mark_survives_into_speech(self):
        self.assertTrue(voice.spoken({'line': 'Body kya karti hai?', 'speech': 'बॉडी क्या करती है.'}).endswith('?'))
        self.assertTrue(voice.spoken({'line': 'Bas', 'speech': 'बस'}).endswith('.'))

    def test_one_take_is_split_at_shot_boundaries(self):
        texts = ['चौबीस घंटे, body क्या करती है?', 'पहले stomach खाली होता है.', 'फिर liver fat जलाता है!']
        heard = [[w, i * .4, i * .4 + .3] for i, w in enumerate('चौबीस घंटे body क्या करती है पहले stomach खाली होता है फिर liver fat जलाता है'.split())]
        self.assertEqual(voice.split_by_shot(texts, heard), [0, 6, 11, 16])
        heard.pop(7)                                       # a word the engine merged / dropped
        b = voice.split_by_shot(texts, heard)
        self.assertEqual((b[0], b[1], b[-1]), (0, 6, 15)); self.assertTrue(b[1] < b[2] < b[3])


class VoiceChain(unittest.TestCase):
    def test_only_googles_voice_reads_a_video(self):
        """no other voice ever takes over: when Google's is used up the video waits for it."""
        from unittest import mock
        from vstudio import config, voice_gemini as g
        for asked in ('auto:best', 'edge:hi-IN-MadhurNeural', 'kokoro:am_michael', 'eleven:x', None):
            self.assertEqual(voice.choose(asked) if asked else voice.choose(voice.BEST), 'gemini:auto')
        sb = {'language': 'en', 'engine': 'scenes', 'title': 'T', 'format': 'history', 'shots': [{'id': f's{i:02d}', 'line': f'This is the line number {i} here.'} for i in range(3)]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, 'load', return_value={**config.DEFAULTS, 'GEMINI_API_KEY': 'k'}), mock.patch.object(g, 'LIMIT', Path(d) / 'limit.json'):
            p = Path(d); util.write_json(p / 'request.json', {'length': 30}); back = __import__('time').time() + 3000
            with mock.patch.object(voice, '_synth_whole', side_effect=g.DailyLimit('used up')):
                util.write_json(g.LIMIT, {m: back for m in g.MODELS})
                with self.assertRaises(g.Later) as e:
                    voice.synth(p, sb)
            self.assertAlmostEqual(e.exception.until, back, delta=2); self.assertFalse((p / 'words.json').exists())
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, 'load', return_value=dict(config.DEFAULTS)):
            util.write_json(Path(d) / 'request.json', {'length': 30})
            with mock.patch('vstudio.home_voice.ready', return_value=False), self.assertRaises(RuntimeError) as e:
                voice.synth(Path(d), sb)
            self.assertNotIsInstance(e.exception, g.Later); self.assertIn('key', str(e.exception).lower())

    def test_a_job_waits_for_the_voice_and_goes_on(self):
        from unittest import mock
        from vstudio import jobs
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)):
            jobs.init(); a = jobs.add('build', ['build', 'x'], 'proj-1'); jobs._exec("UPDATE jobs SET status='waiting', resume=? WHERE id=?", (9e9, a))
            self.assertEqual(jobs.waiting('proj-1')['id'], a); self.assertIsNone(jobs.waiting('proj-2')); self.assertFalse(jobs.busy('proj-1'))
            jobs.go_now(a); self.assertEqual(jobs.get(a)['resume'], 0); b = jobs.add('build', ['build', 'x'], 'proj-1')              # a new job for the same video replaces the waiting one
            self.assertEqual((jobs.get(a)['status'], jobs.get(b)['status']), ('cancelled', 'queued')); self.assertIsNone(jobs.waiting())



    def test_timing_reference_pieces_keep_every_word_in_order(self):
        from unittest import mock
        from vstudio import voice
        lines = [f'Line {i} has exactly seven words here.' for i in range(30)]
        self.assertEqual(' '.join(voice._groups(lines)), ' '.join(lines)); self.assertTrue(all(len(g.split()) <= 70 for g in voice._groups(lines)))
        used = []
        def fake(text, v, speed, mp3, timeout=None):
            used.append(v)
            if v == voice.REFS['en'][0]:
                raise TimeoutError()                                   # this voice hangs today
            util.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=d=2', mp3]); n = text.split()
            return [[w, i * 2 / len(n), (i + 1) * 2 / len(n)] for i, w in enumerate(n)]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(voice, '_edge', side_effect=fake), mock.patch.dict(voice._stalled, clear=True):
            got = voice._reference(lines, 'en', Path(d) / 'a.ref.wav'); self.assertEqual(used[-1], voice.REFS['en'][1])
            used.clear(); voice._reference(lines, 'en', Path(d) / 'a.ref.wav'); self.assertEqual(set(used), {voice.REFS['en'][1]})      # remembered
            self.assertEqual([w for w, _, _ in got], ' '.join(lines).split()); self.assertTrue(all(a[1] < b[1] for a, b in zip(got, got[1:])))
            self.assertEqual([x.name for x in Path(d).iterdir()], ['a.ref.wav']); self.assertGreaterEqual(util.media_duration(Path(d) / 'a.ref.wav'), got[-1][2] - .1)

    def test_the_video_gets_the_length_that_was_chosen(self):
        from vstudio import voice
        def length(total, req, ends=20, **k):
            speed, gap = voice.fit(total, req, ends, **k); return (total + gap * ends) / speed + voice.EDGES
        for want in (30, 60, 90, 120, 180):
            goal = min(want, voice.LIMIT)
            for part in (.985, 1.0, 1.05):
                self.assertAlmostEqual(length((goal - voice.EDGES) * part, {'length': want}, ends=want // 5), goal, delta=goal * .02 + .1, msg=f'{want} s, recording {part}')
        self.assertLess(length(190, {'length': 180}), 180); self.assertEqual(voice.fit(40, {'length': 120}, 9), (1.0, 0.0))                # cut short on purpose: no slow motion
        self.assertEqual(voice.fit(110, {'length': 120}, 0)[1], 0.0); self.assertGreaterEqual(voice.fit(95, {'length': 120}, 0)[0], .98)

    def test_every_film_is_told_at_one_speed(self):
        """a recording that starts slowly and ends in a hurry comes out even, and the words stay where they are heard."""
        import numpy as np
        from vstudio import voice
        sr = 24000; secs = [6, 6, 5.5, 4, 3.6, 3.6]; lines = ['Yeh kahani ek chhote se gaon ki hai jahan sab kuch badal gaya.'] * 6; at, seg, cut, pcm = 0.0, [], [], b''
        for s in secs:
            seg.append((at + .05, at + s - .05)); cut.append({'words': [['Yeh', at + .1, at + .4], ['gaya.', at + s - .5, at + s - .1]]}); at += s
        pcm = (np.sin(np.arange(int(at * sr)) * .05) * 9000).astype('<i2').tobytes(); rate = lambda S: [voice.syllables(t) / (z - a) for t, (a, z) in zip(lines, S)]
        with tempfile.TemporaryDirectory() as d:
            new, out = voice._even(Path(d) / 't.wav', pcm, sr, seg, cut, lines, lines, voice.TEMPO['hinglish'])
        a, b = rate(seg), rate(out); self.assertLess(max(b) / min(b), max(a) / min(a) - .1); self.assertAlmostEqual(len(new) / 2 / sr, out[-1][1] + .05, delta=.2)
        for (x, y), c in zip(out, cut):
            self.assertTrue(x - .01 <= c['words'][0][1] < c['words'][1][2] <= y + .01)
        self.assertTrue(all(p[1] <= q[0] + .01 for p, q in zip(out, out[1:]))); self.assertEqual(voice.syllables('1912'), 6); self.assertGreater(voice.tempo('hinglish', {'pace': 'fast'}), voice.tempo('hinglish', {'pace': 'calm'}))

    def test_photo_choices_in_any_shape(self):
        from vstudio import media
        num = lambda n: int(n) if str(n).strip().isdigit() else 0; ids = ['s01', 's02', 's03', 's04', 's05']
        self.assertEqual(media.choices({'picks': {'s01': [3], 's02': '#4', 's03': {'choices': [5, 6]}, 's04': [{'file': 7}], 's05': []}}, ids, num), {'s01': [3], 's02': [4], 's03': [5, 6], 's04': [7], 's05': []})
        with self.assertRaises(ValueError):
            media.choices({'picks': dict.fromkeys(ids, [])}, ids, num)

    def test_always_aap(self):
        from vstudio import options, story
        sb = lambda **k: {'language': 'hinglish', 'title': 'Tumhara dil', 'shots': [{'line': 'Kya tum jaante ho?', 'speech': 'क्या तुम जानते हो?', 'scene': {'type': 'title', 'title': 'Tera dil'}, 'highlight': ['tum']}], **k}
        with mock.patch.object(llm, 'complete_json', side_effect=RuntimeError('offline')):
            a = story.polite(sb()); self.assertEqual((a['title'], a['shots'][0]['scene']['title'], a['shots'][0]['highlight']), ('Aapka dil', 'Aapka dil', [])); self.assertFalse(story.RUDE.search(json.dumps(a, ensure_ascii=False)))
            b = story.polite(sb(own=True)); self.assertEqual(b['shots'][0]['line'], 'Kya tum jaante ho?')                          # the user's own words are never changed
        self.assertFalse(any(story.RUDE.search(t) for t in ('Titanic ka tumour', 'Teri-Tara nahi, aap', 'તે ઘરે ગયો', 'तेरह साल', 'He saw a statue') if t[0] != 'T' or 'tumour' in t))
        self.assertEqual(options.clean({'pace': 'fast', 'question': False, 'music': 'off', 'captions': True, 'visuals': 'x', 'cta': 0}), {'pace': 'fast', 'question': False, 'music': 'off'}); self.assertIn('NO QUESTIONS', story.manners({'language': 'en', 'opts': {'question': False}}))

    def test_only_pictures_of_the_subject_stand_behind_other_sentences(self):
        from vstudio import render
        sb = {'title': 'The Tacoma bridge', 'shots': [{'id': 'a', 'media_query': 'Tacoma Narrows Bridge'}, {'id': 'b', 'media_query': 'Steering wheel'}, {'id': 'c', 'media_query': 'Cocker Spaniel'}]}
        self.assertEqual(render.main_pictures(sb, {'a': {}, 'b': {}, 'c': {}, 'front1': {}}), ['a', 'front1'])

    def test_worn_scenes_never_come_back(self):
        """peg people, coins, domino, iceberg, speedometer and orbit rings are not chosen for any new video."""
        from vstudio import looks, story
        for f in story.SCENES:
            self.assertFalse(set(story.library(f)) & set(looks.GONE), f)
        for t, off in looks.RETIRED.items():
            if off != '*':
                self.assertTrue(looks.alive(t), t); self.assertFalse(set(looks.alive(t)) & set(off.split()), t); self.assertFalse(set(looks.options({'type': t, 'items': [{'label': 'a'}] * 3, 'title': 'a b'})) & set(off.split()), t)

    def test_an_own_script_keeps_its_length(self):
        from vstudio import voice
        self.assertEqual(voice.fit(300, {'length': 180, 'script': 'mine'}, 30), (1.0, 0.0)); self.assertGreater(voice.fit(182, {'script': 'mine'}, 30)[0], 1); self.assertEqual(voice.fit(30, {'length': 60, 'script': 'mine'}, 5, 2.9, 'en'), (1.0, 0.0))

    def test_the_same_word_in_two_alphabets(self):
        from vstudio.voice_sync import key, like
        for a, b in (('degree', 'डिग्री'), ('clerk', 'क्लर्क'), ('nahi', 'नहीं'), ('Ramanujan', 'रामानुजन'), ('formulas', 'फार्मूलास'), ('George', 'जॉर्ज'), ('company', 'કંપની'), ('mein', 'में'), ('1913', '१९१३'), ('1,500', '1500')):
            self.assertGreaterEqual(like(key(a), key(b)), .6, (a, b))
        self.assertLess(like(key('Hardy'), key('कागज')), .5); self.assertLess(like(key('1913'), key('1976')), .5)

    def test_captions_follow_what_is_heard(self):
        from vstudio import voice_sync as V
        heard = [['जनवरी', 1.0, 1.5], ['उन्नीस', 1.5, 1.8], ['सौ', 1.8, 2.0], ['तेरह', 2.0, 2.5], ['है', 2.5, 2.7], ['और', 2.7, 2.9], ['आप', 2.9, 3.1], ['मद्रास', 3.1, 3.6], ['में', 3.6, 3.8], ['हैं', 3.8, 4.0]]
        got = V.times('January 1913 hai aur aap Madras mein hain.'.split(), heard)
        self.assertEqual([(w, a, b) for w, a, b, _ in got[:3]], [('January', 1.0, 1.5), ('1913', 1.5, 2.5), ('hai', 2.5, 2.7)]); self.assertEqual(got[5][1], 3.1); self.assertGreater(V.sure(got), .95)

    def test_a_skipped_sentence_is_noticed(self):
        from vstudio import voice_sync as V
        script = 'The ship left the harbour. Nobody checked the lifeboats that morning. Then the fog came down.'.split()
        said = [w for w in script if w not in 'Nobody checked the lifeboats that morning.'.split() or w == 'the'][:4] + script[4:5] + script[11:]; heard = [[w, i * .3, i * .3 + .28] for i, w in enumerate(said)]
        self.assertTrue(V.left_out(V.times(script, heard))); full = [[w, i * .3, i * .3 + .28] for i, w in enumerate(script)]; self.assertEqual(V.left_out(V.times(script, full)), [])

    def test_every_scene_gets_the_sound_of_its_own_line(self):
        import numpy as np
        from vstudio import voice_sync as V
        sr = 24000; lines = ['One two three.', 'Four five six.', 'Seven eight nine.']; heard, x, t = [], np.zeros(sr * 12, np.int16), .5; starts = []
        for n, l in enumerate(lines):                                          # a long pause after the first line, a breath before the second
            starts.append(t)
            for w in l.split():
                x[int(t * sr):int((t + .35) * sr)] = 8000; heard.append([w, t, t + .4]); t += .4
            heard[-1][2] = t + 1.0; t += 1.6 if n == 0 else .5                  # the listener lets the last word reach far into the pause
        got, rows = V.scenes(lines, heard, x.tobytes(), sr)
        for c, s0 in zip(got, starts):
            self.assertAlmostEqual(c['a'], s0, delta=.13); self.assertAlmostEqual(c['z'], s0 + 1.15, delta=.4 if c is got[-1] else .06)
        self.assertGreater(got[0]['pause'], 1.4)

    def test_somebody_elses_face_is_never_borrowed(self):
        from vstudio import story
        shot = lambda i, t, q, line: {'id': i, 'line': line, 'media_query': q, 'scene': {'type': t, 'title': q}}
        sb = {'format': 'history', 'shots': [shot('s01', 'portrait', 'Ken Ono', 'Ken Ono looked again.'), shot('s02', 'year', '', 'In 1920.'), shot('s03', 'photo', "Ramanujan's lost notebook", 'His papers were lost.'), shot('s04', 'photo', 'RMS Titanic', 'The ship.'), shot('s05', 'year', '', 'Then.'), shot('s06', 'photo', 'Sinking of the RMS Titanic', 'It sank.')]}
        self.assertEqual(story.repair_media(sb, {'s01': {}, 's04': {}}), {'s06': 's04'}); self.assertNotEqual(sb['shots'][2]['scene']['type'], 'photo')

    def test_a_view_of_the_region_is_not_a_picture_of_the_sentence(self):
        from vstudio import media
        shot = {'line': 'aur khet jaate waqt pahaad se fisal kar ghayal ho gayin.', 'media_query': 'Bihar', 'scene': {'type': 'photo'}}; v = {'ok': True, 'fit': 6, 'kind': 'building', 'shows': 'a college', 'text': ''}
        self.assertIn('area', media.objection(v, shot, set())); self.assertEqual(media.objection({**v, 'fit': 9}, shot, set()), ''); self.assertEqual(media.objection(v, {**shot, 'line': 'Bihar ka ek gaon.'}, set()), '')

    def test_a_silent_photo_library_does_not_hold_up_the_video(self):
        import urllib.error
        from unittest import mock
        from vstudio import media
        asked = []
        def busy(url, *a, **k): asked.append((url, a, k)); raise urllib.error.HTTPError(url, 429, 'busy', {}, None)
        with mock.patch.object(media, '_get', side_effect=busy), mock.patch.dict(media._down, clear=True):
            with self.assertRaises(RuntimeError): list(media.search_openverse('hammer'))
            self.assertEqual(list(media.search_openverse('chisel')), [])
        self.assertEqual(len(asked), 1); self.assertEqual(asked[0][2].get('tries'), 1)

    def test_a_missing_photo_gets_a_fitting_scene(self):
        from vstudio import story
        shot = lambda i, t, q, line: {'id': i, 'line': line, 'media_query': q, 'scene': {'type': t, 'title': 'Ek'}}
        make = lambda: {'format': 'history', 'language': 'hinglish', 'title': 'x', 'shots': [shot('s01', 'year', '', 'In 1920.'), shot('s02', 'photo', 'Government of Bihar', 'The state honoured him.'), shot('s03', 'photo', 'Bihar', 'The land.'), shot('s04', 'portrait', 'Dashrath Manjhi', 'He began.')]}
        sb = make(); got = story.repair_media(sb, {'s03': {}}, lambda sb, ids: {i: {'type': 'globe' if i == 's02' else 'document', 'title': 'Naya'} for i in ids})
        self.assertEqual(got, {}); self.assertEqual([s['scene']['type'] for s in sb['shots']], ['year', 'globe', 'photo', 'document'])
        def broken(sb, ids): raise RuntimeError('quota')
        sb = make(); story.repair_media(sb, {'s03': {}}, broken); self.assertNotIn(sb['shots'][1]['scene']['type'], ('photo', 'portrait'))

    def test_an_entrance_is_not_a_blank_scene(self):
        from vstudio import critic
        blank = {'issues': [{'code': 'blank', 'critical': True, 'msg': 'blank'}]}; fine = {'issues': []}
        self.assertEqual(list(critic.programmatic({'s01': [blank, fine], 's02': [blank, blank]})[0]), ['s02'])

    def test_the_year_of_a_story_is_a_year_and_not_a_number(self):
        from vstudio import render
        era = lambda *lines, **sc: render.era({'shots': [{'line': x, 'scene': sc} for x in lines]})
        self.assertEqual(era('1872 mein ek jahaaz mila.', 'November 1872 mein wo nikla.', '2006 mein ek test hua.'), 1872); self.assertEqual(era('In 1912 the ship sank.', type='photo'), 1912)
        self.assertEqual(era('Upar se 1202 alarm bajne laga.', '1000 guna zyada taqat', 'usme 1,701 barrels the', 'sirf 1500 rupaye bache'), 0); self.assertEqual(era('2020 mein crude gira', '1950 mein kuch nahi hua'), 0); self.assertEqual(era('Ek raat', type='year', year='1908'), 1908)

    def test_countries_on_two_sides_of_the_world_are_joined_by_a_line(self):
        from vstudio import story
        for given, kind in ((['USA', 'India'], 'map_route'), (['India', 'Pakistan'], 'map_zone'), (['Russia', 'India'], 'map_zone')):
            sc, bad = story.clean_scene({'type': 'map_zone', 'title': 'Two', 'countries': given}, 'map', 'a line')[:2]
            self.assertEqual((sc['type'], bad), (kind, []))
            self.assertEqual(kind == 'map_route', [p['name'] for p in sc.get('points', [])] == ['United States', 'India'])

    def test_titles_use_the_letters_of_the_script(self):
        from vstudio import story
        self.assertEqual(story.one_alphabet({'type': 'board', 'kicker': 'Navo upay', 'names': ['જૂની સાયકલ', 'Dynamo']}, 'Chhokra e dynamo kadhyo.'), ['names'])
        self.assertEqual(story.one_alphabet({'type': 'object', 'title': 'દીવો'}, 'તે રાતે દીવો સળગાવતો.'), []); self.assertNotIn('action', story.clean_scene({'type': 'object', 'object': 'bulb', 'action': 'fill', 'title': 'Bulb'}, 'history', '', True)[0])

    def test_a_journey_needs_two_places(self):
        from vstudio import story
        clean = lambda *v: story.clean_scene({'type': 'depth', 'unit': 'ly', 'medium': 'space', 'items': [{'label': f'P{i}', 'value': x} for i, x in enumerate(v)]}, 'scale')[1]
        self.assertEqual(clean(0, 4.2), []); self.assertTrue(clean(4.2, 4.2)); self.assertTrue(clean(4.2))

    def test_initials_and_no_do_not_break_a_sentence(self):
        from vstudio import script
        self.assertEqual(len(script.sentences('Ramanujan ne G.H. Hardy ko chitthi bheji. Woh chaunk gaye.')), 2); self.assertEqual(len(script.sentences('Captain E. J. Smith said no. Nobody listened. He was No. 7 on the list.')), 3)

    def test_the_studio_knows_when_it_was_updated(self):
        import tempfile
        from vstudio import server
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'a.py'; f.write_text('x = 1'); one = server.stamp([f]); self.assertEqual(one, server.stamp([f])); f.write_text('x = 22'); self.assertNotEqual(one, server.stamp([f]))
        self.assertTrue(server.compiles()); self.assertEqual(server.BOOT, server.stamp())

    def test_words_wait_for_the_pause_before_them(self):
        from vstudio.voice_align import settle
        w = [['the', .4, .6], ['substance', .6, 1.3], ['penicillin.', 1.1, 2.9], ['But', 3.0, 3.2]]; settle(w, [(1.15, 1.95), (2.7, 3.0)])
        self.assertEqual(w[1], ['substance', .6, 1.15]); self.assertEqual(w[2], ['penicillin.', 1.95, 2.7]); self.assertEqual(w[3], ['But', 3.0, 3.2])

    def test_one_job_is_taken_by_one_worker_only(self):
        from unittest import mock
        from vstudio import jobs, paths
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)):
            jobs.init(); j = jobs.add('build', ['build', 'x'], 'x'); j = j if isinstance(j, str) else j['id']
            self.assertEqual([jobs._claim(j), jobs._claim(j)], [True, False])

    def test_photo_choices_in_any_shape_but_never_silent(self):
        from vstudio.media import choices as c
        num = lambda n: int(n) if str(n).isdigit() else 0; want = {'s01': [3, 8], 's02': []}
        self.assertEqual(c({'picks': {'s01': [3, '8'], 's02': []}}, ['s01', 's02'], num), want); self.assertEqual(c([{'id': 's01', 'files': [3, 8]}, {'id': 's02', 'files': []}], ['s01', 's02'], num), want); self.assertEqual(c({'s01': 3, 's02': [1]}, ['s01', 's02'], num), {'s01': [3], 's02': [1]})
        for bad in ({}, {'picks': {}}, {'picks': {'1': [3], '2': [4]}}):
            self.assertRaises(ValueError, c, bad, ['s01', 's02'], num)
        six = [f's{i:02d}' for i in range(6)]; self.assertRaises(ValueError, c, {'picks': {k: [] for k in six}}, six, num); self.assertEqual(c({'picks': {'s01': []}}, ['s01'], num), {'s01': []})

    def test_photo_verdicts_in_any_shape_but_never_silent(self):
        from vstudio.media import verdicts as v
        ids = ['s01', 's02']; want = {'s01': True, 's02': False}; got = lambda j: {k: x['ok'] for k, x in v(j, ids).items()}
        self.assertEqual(got({'s01': {'ok': True}, 's02': {'ok': False}}), want); self.assertEqual(got({'s01': True, 's02': False}), want)
        self.assertEqual(got({'photos': {'s01': {'ok': True}, 's02': {'ok': False}}}), want); self.assertEqual(got([{'id': 's01', 'ok': True}, {'id': 's02', 'ok': False}]), want)
        for bad in ({}, {'s01': {'ok': True}}, {'s01': {'focus': [0, 1]}, 's02': {}}):
            self.assertRaises(ValueError, v, bad, ids)

    def test_wrong_pictures_are_refused_by_rule(self):
        from vstudio.media import objection as no
        told = {'titanic', 'lookout', 'bell', 'fleet'}; S = lambda line, t='photo': {'line': line, 'media_query': '', 'scene': {'type': t}}; V = lambda kind, text='', ok=True: {'ok': ok, 'kind': kind, 'text': text}
        self.assertIn('EDMUND', no(V('object', 'EDMUND FITZGERALD'), S('He rang the bell'), told)); self.assertEqual(no(V('ship', 'TITANIC 401'), S('The ship'), told), ''); self.assertEqual(no(V('scene', '471'), S('The ship'), told), '')
        self.assertEqual(no(V('painting', 'Willy Stower'), S('She sank'), told), '')
        self.assertTrue(no(V('diagram'), S('Without wind to stir waves'), told)); self.assertEqual(no(V('map'), S('The map was wrong'), told), '')
        self.assertTrue(no(V('grave'), S('Reginald Lee looked out', 'portrait'), told)); self.assertTrue(no(V('group'), S('Lee', 'portrait'), told)); self.assertEqual(no(V('portrait'), S('Lee', 'portrait'), told), '')
        self.assertTrue(no(V('scene', ok=False), S('x'), told)); self.assertIn('stars', no({**V('scene'), 'fit': 3, 'shows': 'stars in space'}, S('42 tons of gas'), told)); self.assertEqual(no({**V('scene'), 'fit': 8}, S('x'), told), '')

    def test_a_portrait_must_carry_the_name_of_the_person(self):
        from vstudio.media import names_person as ok
        smith = {'title': 'EJ Smith2.jpg', 'about': 'Captain Edward John Smith of the Titanic'}
        self.assertFalse(ok(smith, 'David Blair (mariner)')); self.assertTrue(ok({'title': 'David Blair Navy - RMS Titanic Officer.jpg'}, 'David Blair (mariner)'))
        self.assertTrue(ok({'title': 'FrederickFleet.April1912.jpg'}, 'Frederick Fleet')); self.assertFalse(ok({'title': 'David Livingstone.jpg'}, 'David Blair (mariner)'))
        self.assertTrue(ok({'title': 'Bahadur Shah II.jpg'}, 'Bahadur Shah Zafar')); self.assertTrue(ok({'title': 'Portrait 1912.jpg'}, 'David Blair (mariner)', lead=True))

    def test_a_globe_must_know_its_place(self):
        from vstudio import story
        self.assertTrue(story.clean_scene({'type': 'globe', 'title': 'x'}, 'history', None)[1]); self.assertFalse(story.clean_scene({'type': 'globe', 'points': [{'name': 'Cuba', 'lat': 22, 'lon': -79}]}, 'history', None)[1])

    def test_a_card_never_shows_half_a_sentence(self):
        from vstudio import story
        s = {'line': 'Because the high-pressure calm erased every breaking wave,', 'highlight': ['calm'], 'scene': {'type': 'globe', 'kicker': 'Sea surface'}}
        got = story.fallback(s, 'history'); self.assertEqual((got['title'], got.get('kicker', '')), ('Sea surface', '')); self.assertEqual(story.fallback({**s, 'scene': {'type': 'globe'}}, 'history')['title'], 'Calm')

    def test_a_true_face_is_used_again_but_never_twice_in_a_row(self):
        from vstudio import story
        P = lambda i, t='portrait', q='Frederick Fleet': {'id': f's{i:02d}', 'line': 'He looked into the dark night', 'media_query': q, 'scene': {'type': t, 'title': 'Frederick Fleet'}}
        sb = {'format': 'history', 'shots': [P(1), P(2), P(3, 'photo', 'Iceberg'), P(4), P(5, q='David Blair (mariner)')]}
        self.assertEqual(story.repair_media(sb, {'s01', 's03'}), {'s04': 's01'}); self.assertNotIn(sb['shots'][1]['scene']['type'], ('portrait', 'photo')); self.assertNotEqual(sb['shots'][4]['scene']['type'], 'portrait')

    def test_long_scripts_are_recorded_in_parts_without_losing_a_word(self):
        from vstudio import voice_gemini as g
        lines = [f'Line {i} tells the next part of the story,' if i % 3 else f'And that was number {i}.' for i in range(60)]
        parts = g.split(lines); self.assertEqual(' '.join(parts), ' '.join(lines)); self.assertEqual(len(parts), 2); self.assertTrue(parts[0].endswith('.'))
        self.assertEqual(g.split(lines[:9]), [' '.join(lines[:9])])
        made = []
        def fake(text, wav, voice, style, key, timeout=None, models=None, patient=False):
            made.append(models[0])
            if models[0] == g.MODELS[0]:
                raise g.DailyLimit('used up')
            import array, wave
            with wave.open(str(wav), 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(array.array('h', [0] * 9600 + [5000, -5000] * 12000 + [0] * 9600).tobytes())
            return models[0]
        from unittest import mock
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, 'speak', side_effect=fake):
            f = Path(d) / 'a.wav'; self.assertEqual(g.record(lines, f, 'v', 's', 'k'), g.MODELS[1])           # both parts by the same model
            import wave
            with wave.open(str(f), 'rb') as w:
                self.assertAlmostEqual(w.getnframes() / 24000, 2.6, delta=.12)
            self.assertEqual([x.name for x in Path(d).glob('[!p]*')], ['a.wav'])          # the parts stay until the film has its voice (voice._gemini)


class OneVoice(unittest.TestCase):
    """the narrator never changes in the middle of a film."""
    LINES = [f'Line {i} tells the next part of the story,' if i % 3 else f'And that was number {i}.' for i in range(90)]

    def run_with(self, fails, hz=None, models=None, folder=None):
        """fails: (model, nth request) -> error to raise. hz: pitch of the nth recording. -> (model, [(model, text)])"""
        import threading, wave
        import numpy as np
        from unittest import mock
        from vstudio import voice_gemini as g
        made, lock = [], threading.Lock()

        def speak(text, wav, voice, style, key, timeout=None, models=None, patient=False):
            with lock:
                made.append((models[0], text)); n = len(made); e = fails(models[0], n)
            if e:
                raise e
            t = np.arange(24000 * 3) / 24000; p = (hz or (lambda text, n: 120))(text, n); x = sum(np.sin(2 * np.pi * p * k * t) / k for k in range(1, 30)) * 5000
            with wave.open(str(wav), 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(x.astype(np.int16).tobytes())
            return models[0]
        with mock.patch.object(g, 'speak', side_effect=speak), mock.patch.object(g, 'used_up', lambda m, k: False):
            try:
                return g.record(self.LINES, Path(folder) / 'a.wav', 'v', 's', 'k', models), made
            except RuntimeError as e:
                return e, made

    def test_a_timeout_does_not_bring_in_another_model(self):
        from vstudio import voice_gemini as g
        with tempfile.TemporaryDirectory() as d:
            got, made = self.run_with(lambda m, n: RuntimeError('timed out') if n == 3 else None, folder=d)
            self.assertEqual(got, g.MODELS[0]); self.assertEqual({m for m, _ in made}, {g.MODELS[0]}); self.assertEqual(len(made), len(g.split(self.LINES)) + 1)

    def test_a_limit_in_the_middle_means_everything_by_the_next_model(self):
        from vstudio import voice_gemini as g
        n = len(g.split(self.LINES))
        with tempfile.TemporaryDirectory() as d:
            got, made = self.run_with(lambda m, k: g.DailyLimit('x') if m == g.MODELS[0] and k > 1 else None, folder=d)
            self.assertEqual(got, g.MODELS[1]); self.assertEqual(sum(m == g.MODELS[1] for m, _ in made), n)
        with tempfile.TemporaryDirectory() as d:                                            # nobody can read all of it today: tomorrow only the missing parts are read
            got, made = self.run_with(lambda m, k: g.DailyLimit('x') if k > 1 else None, folder=d); self.assertIsInstance(got, g.DailyLimit); self.assertFalse((Path(d) / 'a.wav').exists())
            got, more = self.run_with(lambda m, k: None, folder=d); self.assertEqual(got, made[0][0]); self.assertEqual(len(more), n - 1)

    def test_a_part_that_sounds_different_is_read_again(self):
        from vstudio import voice_gemini as g
        last = g.split(self.LINES)[-1]
        with tempfile.TemporaryDirectory() as d:
            got, made = self.run_with(lambda m, n: None, hz=lambda text, n: 90 if text == last and n <= len(g.split(self.LINES)) else 121, folder=d)
            self.assertEqual(len(made), len(g.split(self.LINES)) + 1); self.assertEqual(made[-1][1], last)
            self.assertIsNone(g.odd(sorted(Path(d).glob('part_*.wav'))))


class SaidOnce(unittest.TestCase):
    """the narrator of Google sometimes says a sentence twice or adds one, and the listener does not write that down."""
    SR = 24000

    def take(self, words, slow=1.0):
        import numpy as np
        x, at = [np.zeros(int(.1 * self.SR))], []; t = .1
        for i, w in words:                                                      # word number i has its own loudness, so the fake listener can read it back; every fifth is followed by a pause
            n = int(.34 * self.SR); x += [np.full(n, 4000 + 60 * i), np.zeros(int((.3 if i % 5 == 4 else .04) * self.SR))]; at.append([w, t, t + .34]); t += .34 + (.3 if i % 5 == 4 else .04)
        return np.concatenate(x).astype(np.int16).tobytes(), at

    def ask(self, S):
        import wave
        import numpy as np

        def listen(f, key, timeout=0, waits=()):
            with wave.open(str(f), 'rb') as w:
                x = np.frombuffer(w.readframes(w.getnframes()), np.int16)
            v = np.where(x > 3500, np.round((x - 4000.0) / 60), -1).astype(int); edges = [0, *(np.flatnonzero(np.diff(v)) + 1), len(v)]
            return [[S[v[a]], a / self.SR, b / self.SR] for a, b in zip(edges, edges[1:]) if v[a] >= 0 and b - a > 1000]
        return listen

    def test_a_sentence_said_twice_is_cut_out(self):
        from vstudio import voice_sync as v
        S = [a + b for a in ('ba', 'ki', 'mor', 'tul', 'des', 'gan') for b in ('rat', 'lim', 'pun', 'sod', 'vek', 'jah', 'fil', 'nor', 'tam', 'gus')]; W = list(enumerate(S)); say = W[:30] + W[20:30] + W[30:]
        pcm, real = self.take(say); whole, _ = self.take(W); heard = real[:30] + real[40:]                                                           # the listener writes it down once
        H = v.closer(pcm, self.SR, heard, 'k', self.ask(S)); self.assertGreater(len(H), 66); H, cut, gone = v.once(S, H, pcm, self.SR)
        self.assertEqual([w[0] for w in H], S); self.assertEqual(len(gone), 1); self.assertAlmostEqual(len(cut) / len(whole), 1, delta=.02)
        rows = v.scenes([' '.join(S[i:i + 10]) for i in range(0, 60, 10)], H, cut, self.SR)[0]; self.assertLess(max(r['z'] - r['a'] for r in rows), 5)
        self.assertEqual(v.once(S, real[:30] + real[40:], whole, self.SR)[2], [])                                                                      # nothing extra was heard: nothing is touched

    def test_times_that_run_ahead_are_heard_again(self):
        from vstudio import voice_sync as v
        S = [a + b for a in ('ba', 'ki', 'mor', 'tul', 'des', 'gan') for b in ('rat', 'lim', 'pun', 'sod', 'vek', 'jah', 'fil', 'nor', 'tam', 'gus')]; pcm, real = self.take(list(enumerate(S)))
        wrong = [[w, a * .5, b * .5] if i < 16 else [w, a, b] for i, (w, a, b) in enumerate(real)]; H = v.closer(pcm, self.SR, wrong, 'k', self.ask(S)); H, cut, gone = v.once(S, H, pcm, self.SR)
        self.assertEqual(gone, []); self.assertEqual(cut, pcm); self.assertEqual([w[0] for w in H], S); self.assertLess(max(abs(a[1] - b[1]) for a, b in zip(H, real)), .1)
        broken = v.closer(pcm, self.SR, wrong, 'k', mock.Mock(side_effect=RuntimeError('busy'))); self.assertEqual(broken, wrong)                    # nobody there to listen: as before

    def test_what_is_extra(self):
        from vstudio import voice_sync as v
        S = 'us din sirf 5359 meter upar hawa patli thi aur saans phool rahi thi'.split(); self.assertEqual(v.added(S, S), [])
        self.assertEqual(v.added(S, S[:3] + 'paanch hazaar teen sau unsath'.split() + S[4:]), [])                                                     # a number heard as words
        self.assertEqual(v.added(S, S[:7] + 'yeh baat kisi ko pata nahi'.split() + S[7:]), [(7, 13)]); self.assertEqual(v.added(S, ['yeh'] + S), []); (a, b), = v.added(S, S + S[-6:]); self.assertEqual((S + S[-6:])[:a] + (S + S[-6:])[b:], S)
        self.assertTrue(voice.doubled({'_take': 'x', 's01': {'dur': 9, 'words': [['a', 0, .3], ['b', 8, 8.4]]}})); self.assertFalse(voice.doubled({'_take': 'x', '_once': True, 's01': {'dur': 9, 'words': [['a', 0, .3]]}}))


class BetterVoice(unittest.TestCase):
    def test_a_plain_voice_can_be_replaced_when_the_good_one_is_back(self):
        from vstudio import config, voice_gemini
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, 'load', return_value={'GEMINI_API_KEY': 'k'}), mock.patch.object(voice_gemini, 'used_up', return_value=False) as gone:
            d = Path(d); put = lambda n, x: (d / n).write_text(json.dumps(x)); put('words.json', {'_voice': 'edge:hi-IN-MadhurNeural', '_take': 'x'}); put('storyboard.json', {'language': 'hi'})
            put('request.json', {'voice': 'auto:best'}); self.assertTrue(voice.about(d)['better'])
            gone.return_value = True; self.assertFalse(voice.about(d)['better']); gone.return_value = False
            put('request.json', {'voice': 'auto:best'}); put('words.json', {'_voice': 'gemini:auto', '_take': 'x'}); self.assertFalse(voice.about(d)['better'])


class ChannelInside(unittest.TestCase):
    """the logo, the like and subscribe moment, the opening and the English narrator."""
    def film(self, d, n=None, wide=False):
        n = n or round(d / 3); tl = {'fps': 30, 'duration': float(d), 'shots': [{'id': f's{i:02d}', 'start': round(i * d / n, 3), 'dur': d / n, 'lead': 0.0} for i in range(n)]}
        return {'title': 'T', 'engine': 'scenes', 'format': 'case', 'language': 'hinglish', 'look': 'archive', 'wide': wide, 'art': {'seed': 5, 'cta': 'keys'}, 'shots': [{'id': s['id'], 'line': f'line {i}.', 'sfx': [], 'transition': 'cut'} for i, s in enumerate(tl['shots'])]}, tl

    def test_the_moment_never_disturbs_the_beginning_or_the_end(self):
        from vstudio import cta
        for d, wide, times in ((15, False, 0), (30, False, 1), (45, False, 1), (90, False, 1), (120, False, 2), (178, False, 2), (490, True, 3)):
            sb, tl = self.film(d, wide=wide); at = cta.moments(sb, tl); self.assertEqual(len(at), times, d)
            for t in at:
                self.assertGreaterEqual(t, 9); self.assertLess(t + cta.LEN, d - 1.5); self.assertTrue(any(abs(t - .3 - s['start']) < .01 for s in tl['shots']))
        self.assertEqual(cta.moments({**self.film(45)[0], 'engine': 'custom'}, self.film(45)[1]), [])

    def test_words_and_designs_exist_for_every_kind_and_language(self):
        from vstudio import cta, looks
        from vstudio.director import LANGS
        for lang in LANGS:
            self.assertEqual({f: len(w) for f, w in cta.WORDS[lang].items()}, dict.fromkeys(__import__('vstudio.formats', fromlist=['x']).PRO, 3))
        for kind in looks.AXES['cta']:
            self.assertIn(f' {kind}(t){{', cta.PAGE)
        d = cta.design(self.film(45)[0]); self.assertEqual(d['kind'], 'keys'); self.assertRegex(d['acc'], '^#[0-9a-f]{6}$'); pages = cta._pages(self.film(490, wide=True)[0], 3, Path('.'), 'Katha', None); self.assertEqual(len({p['html'] for p in pages}), 3)

    def test_drawn_over_the_finished_picture_and_switched_off(self):
        import shutil
        from vstudio import cta, paths, render
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); sb, tl = self.film(30, 6); files = []
            for i, s in enumerate(tl['shots']):
                f = d / f'{i}.mp4'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x203040:s=1080x1920:r=30:d=5', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(f)], check=True); files.append(f)
            wav = d / 'a.wav'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=f=300:d=30', str(wav)], check=True); (d / 'data/channel').mkdir(parents=True); (d / 'data/channel/kit.json').write_text('{"name": "Katha Scope"}')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0xf0c040:s=256x256', '-frames:v', '1', str(d / 'data/channel/logo.png')], check=True)
            def spot(f, t, x, y):
                return list(subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(f), '-frames:v', '1', '-vf', f'crop=8:8:{x}:{y},scale=1:1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True).stdout)
            with mock.patch.object(paths, 'DATA', d / 'data'):
                at = cta.moments(sb, tl)[0]; out = render.assemble(d, files, wav, tl, sb); self.assertAlmostEqual(render.media_duration(out), 30, delta=.1)
                self.assertGreater(spot(out, 2, 1028, 274)[0], 110); self.assertLess(spot(out, 2, 540, 890)[0], 60)                       # the logo is there all the time, the button is not
                reds = [c for y in range(560, 1240, 20) if (c := spot(out, at + 1.5, 640, y)) and c[0] > 200 and c[1] < 90]; self.assertTrue(reds)
                self.assertEqual(len(cta.sounds(sb, tl)), 4); (d / 'data/auto.json').write_text('{"logo": false, "ask": false}'); self.assertEqual(cta.layers(sb, tl, files, d), ([], '')); self.assertEqual(cta.sounds(sb, tl), [])

    def test_the_english_voice_stays_with_its_pictures(self):
        from vstudio import dub
        sb, tl = self.film(30, 10); L = ['Ek din', 'raja aaya.', 'Phir', 'kya', 'hua?', 'Kuch nahi.', 'Sab', 'khatam.', 'Aur', 'ab?']
        for s, t in zip(sb['shots'], L):
            s['line'] = t
        G = dub.groups(sb, tl); self.assertEqual([g['text'] for g in G], ['Ek din raja aaya.', 'Phir kya hua?', 'Kuch nahi.', 'Sab khatam.', 'Aur ab?']); self.assertEqual([g['start'] for g in G], [0, 6, 15, 18, 24])
        at = dub.place(G, [7.0, 5.0, 2.0, 9.0, 4.0], 30); self.assertEqual([round(t, 1) for t, _ in at], [0, 6.0, 15, 18, 25.3]); self.assertTrue(all(1 <= k <= 1.24 for _, k in at)); self.assertLessEqual(at[-1][0] + 4.0 / at[-1][1], 30)


class SoundEffects(unittest.TestCase):
    def test_few_meaningful_cues(self):
        from vstudio.render import sfx_plan
        shots = [{'id': f's{i:02d}', 'transition': 'whip', 'sfx': [{'name': 'pop', 'at': 0}, {'name': 'impact', 'at': .2}]} for i in range(1, 29)]
        tl = {'duration': 90.0, 'shots': [{'id': s['id'], 'start': i * 3.2, 'dur': 3.2} for i, s in enumerate(shots)]}
        cues = sfx_plan({'shots': shots}, tl)
        self.assertLessEqual(len(cues), 9)
        self.assertNotIn('pop', {c['name'] for c in cues})
        self.assertTrue(all(b['at'] - a['at'] >= 3.5 for a, b in zip(cues, cues[1:])))
        self.assertLess(cues[0]['at'], 1.0)                # the hook gets its hit



class ProMode(unittest.TestCase):
    REQ = {'idea': 'x', 'format': 'body', 'style': 'body-diagnosis', 'language': 'hinglish', 'length': 30}

    LINE = 'Raat ko tumhara dimaag ek galat faisla leta hai'

    def raw(self, **over):
        types = ['habit', 'organ', 'neurons', 'blood', 'cells', 'body_scan', 'organ', 'body_clock']
        shots = [{'n': i + 1, 'speech': 'रात को तुम्हारा दिमाग एक गलत फैसला लेता है', 'scene': {'type': t, 'organ': 'brain', 'title': 'Raat', 'state': 'stress'}, 'sfx': ''} for i, t in enumerate(types)]
        shots[0].update(over); return {'shots': shots}

    def finish(self, raw, strict=True, notes=None, own=False):
        from vstudio import story
        n = len(raw['shots']); rows = [(i + 1, self.LINE, (notes or {}).get(i, '')) for i in range(n)]
        shots = story.read_scenes(raw, rows, n, 'hinglish', 'body', own, strict)
        return schema.normalize({'title': 'T', 'shots': shots, 'format': 'body', 'engine': 'scenes'}, 'body-diagnosis', 'hinglish')

    def test_every_offered_scene_exists_in_the_engine(self):
        from vstudio import formats, story
        cat = story.catalogue()
        for fmt, scenes in story.SCENES.items():
            self.assertIn(fmt, formats.FORMATS); self.assertEqual([x for x in scenes if x not in cat and x not in ('toon', 'film')], [], fmt)
        self.assertEqual(set(formats.PRO), set(story.SCENES))
        self.assertTrue(all(use and params for use, params in cat.values()))

    def test_good_story_passes_and_survives_the_editor(self):
        sb = self.finish(self.raw())
        self.assertEqual((sb['engine'], sb['format'], len(sb['shots'])), ('scenes', 'body', 8))
        again = schema.normalize(json.loads(json.dumps(sb)), 'body-diagnosis', 'hinglish')          # what the browser sends back
        self.assertEqual([s['scene'] for s in again['shots']], [s['scene'] for s in sb['shots']]); self.assertEqual(again['engine'], 'scenes')

    def test_mistakes_are_sent_back_or_repaired(self):
        for bad in ({'scene': {'type': 'explode_planet'}}, {'scene': {'type': 'organ', 'organ': 'wing'}}, {'scene': {'type': 'travel', 'from': 'brain', 'to': 'brain'}}):
            with self.assertRaises(ValueError, msg=bad):
                self.finish(self.raw(**bad))
            self.assertEqual(self.finish(self.raw(**bad), strict=False)['shots'][0]['scene']['type'], 'body_scan')
        roman = self.raw()
        for x in roman['shots']:
            x['speech'] = self.LINE                                                                     # Latin letters would be read with an English accent
        with self.assertRaises(ValueError):
            self.finish(roman)
        lost = self.raw(); lost['shots'].pop(3)
        with self.assertRaises(ValueError):
            schema_rows = [(i + 1, self.LINE, '') for i in range(8)]; from vstudio import story; story.read_scenes(lost, schema_rows, 8, 'hinglish', 'body', False, True)

    def test_scene_params_are_cleaned(self):
        from vstudio import story
        sc, bad = story.clean_scene({'type': 'map_route', 'points': [{'name': 'Delhi', 'lat': '28.6', 'lon': 77.2}, {'name': 'Nowhere', 'lat': 900, 'lon': 1}, {'name': 'Rangoon', 'lat': 16.8, 'lon': 96.2}], 'countries': ['India', 'USA'], 'onload': 'x', 'kicker': 'k' * 90}, 'history')
        self.assertEqual(bad, []); self.assertEqual([p['name'] for p in sc['points']], ['Delhi', 'Rangoon']); self.assertNotIn('onload', sc); self.assertLessEqual(len(sc['kicker']), 26); self.assertEqual(sc['countries'][0], 'India'); self.assertEqual(len(sc['countries']), 2)
        self.assertTrue(story.clean_scene({'type': 'photo'}, 'history', '')[1])                      # a photo scene without a subject

    def test_objects_are_matched_to_real_models(self):
        import re
        from vstudio import story
        js = (V2 / 'engine' / 'kit' / 'scenes_money.js').read_text(encoding='utf-8')
        built = set(re.findall(r'^    (\w+): \(g\) => \{', js, re.M))
        self.assertEqual(set(story.PROPS) - built, set()); self.assertEqual(built - set(story.PROPS), set())
        self.assertEqual(story.prop('Bank vault'), 'bank'); self.assertEqual(story.prop('UPI payment'), 'phone'); self.assertEqual(story.prop('zebra'), '')
        self.assertEqual(story.kind_of({'label': 'Statue of Unity', 'kind': 'spire'}), {'kind': 'human'}); self.assertEqual(story.kind_of({'label': 'ઘરની છત', 'kind': 'house'}), {'kind': 'house'})
        sc, bad = story.clean_scene({'type': 'flow', 'items': [{'object': 'customer', 'label': 'You', 'value': '$10,000'}, {'object': 'xyz', 'label': 'Bank'}]}, 'money')
        self.assertEqual(bad, []); self.assertEqual([i['object'] for i in sc['items']], ['person', 'bank']); self.assertEqual(sc['items'][0]['value'], '$10,000')
        self.assertTrue(story.clean_scene({'type': 'chart', 'values': [1, 1, 1, 1]}, 'money')[1])                # a flat line is not a chart
        self.assertEqual(story.clean_scene({'type': 'map_route', 'points': [{'name': 'A', 'lat': 61.75, 'lon': 59.46}, {'name': 'B', 'lat': 61.74, 'lon': 59.43}]}, 'case')[0]['type'], 'globe')

    def test_shot_cache_stays_small(self):
        import os, tempfile, time
        from unittest import mock
        from vstudio import paths, render
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'CACHE', Path(d)):
            (Path(d) / 'shots').mkdir()
            def shot(name, age):
                f = Path(d) / 'shots' / name; f.write_bytes(b'0' * 600_000); os.utime(f, (time.time() - age,) * 2); return f
            cur, old = shot('aaaaaa_s01_new.mp4', 0), shot('aaaaaa_s01_old.mp4', 99); busy, a, b = shot('bbbbbb_s01_x.mp4', 60), shot('cccccc_s01_x.mp4', 9000), shot('dddddd_s01_x.mp4', 99999)
            render.trim_cache(Path('x-aaaaaa'), [cur], cap_mb=1.3)
            self.assertEqual([f.exists() for f in (cur, old, busy, a, b)], [True, False, True, True, False])

    def test_a_photo_is_only_reused_for_the_same_subject(self):
        from vstudio import story
        shot = lambda i, q, **k: {'id': i, 'line': 'Egypt took control', 'media_query': q, 'scene': {'type': 'photo', 'label': 'Canal', **k}}
        sb = {'format': 'map', 'shots': [shot('s01', '2021 Suez Canal obstruction'), shot('s02', 'Suez Canal 1956 nationalization', value='1956')]}
        self.assertEqual(story.repair_media(sb, {'s01'}), {}); self.assertEqual(sb['shots'][1]['scene']['type'], 'year')

    def test_missing_photos_never_leave_an_empty_frame(self):
        from vstudio import story
        shot = lambda i, t, q: {'id': i, 'line': 'Dilli ka aakhiri badshah', 'media_query': q, 'scene': {'type': t, 'title': 'Zafar'}}
        sb = {'format': 'history', 'shots': [shot('s01', 'photo', 'Red Fort'), shot('s02', 'photo', 'Red Fort Delhi'), shot('s03', 'portrait', 'Hodson')]}
        self.assertEqual(story.repair_media(sb, {'s01'}), {'s02': 's01'}); self.assertEqual(sb['shots'][2]['scene']['type'], 'title')


class Stories(unittest.TestCase):
    PARTS = {'hook': 'Ek aadmi ne duniya ko kaise bachaya?', 'setup': 'Petrov ek bunker mein akela baitha tha, saal 1983 tha.', 'stakes': 'Agar wo galat hota to sab khatam ho jata.', 'rise': 'Phir screen laal hui kyunki computer ne paanch missiles dekhi.',
             'turn': 'Lekin usne phone nahi uthaya.', 'climax': 'Usne kaha ki ye computer ki galti hai aur chup baitha raha.', 'after': 'Baad mein pata chala ki wo sahi tha.', 'payoff': 'Us raat duniya ek insaan ke shak ne bachayi.'}

    def raw(self, **over):
        d = {**self.PARTS, **over}; return {'story': [{'part': k, 'text': v} for k, v in d.items() if v is not None]}

    def test_an_unfinished_story_is_refused(self):
        from vstudio import story
        n = story.count(story.read_story(self.raw(), 60, 90)); self.assertGreater(n, 55)
        for gap in ('setup', 'climax', 'after', 'payoff'):
            with self.assertRaisesRegex(ValueError, gap):
                story.read_story(self.raw(**{gap: None}), 60, 90)
        with self.assertRaisesRegex(ValueError, 'words'):
            story.read_story(self.raw(), 200, 230)                                       # far too short for the wanted length

    def test_every_length_gets_its_words(self):
        from vstudio import pipeline, story
        last = 0
        for secs in (30, 45, 60, 90, 120, 180):
            self.assertIn(secs, pipeline.LENGTHS); lo, hi = story.target({'length': secs, 'language': 'hinglish'}, 'body'); self.assertGreater(lo, last); last = lo
            self.assertLessEqual(hi / story.pace('hinglish', 'body'), 181)               # three minutes is the limit of Shorts and Reels

    def test_shapes_and_looks_change_from_video_to_video(self):
        import random
        from vstudio import looks, story
        rows, seen = [], []
        for i in range(6):
            sb = {'engine': 'scenes', 'format': 'history', 'shots': [{'id': f's{k:02}', 'transition': 'cut', 'scene': {'type': t, 'title': 'x', 'year': '1912', 'names': ['a', 'b'], 'countries': ['India']}} for k, t in enumerate(['photo', 'map_zone', 'photo', 'year', 'board', 'photo', 'portrait'])]}
            looks.assign(sb, rows, seed=i); seen.append(sb['look'])
            if rows:
                self.assertNotEqual(sb['look'], rows[0]['look'])
                last = rows[0]['v']; same = [s for s in sb['shots'] if (s['scene']['type'], s['scene']['v']) in last]; self.assertLessEqual(len(same), 1, 'the next video repeats the animations of the last one')
            self.assertEqual(len({s['scene']['v'] for s in sb['shots'] if s['scene']['type'] == 'photo'}), 3)
            self.assertTrue(any(s['transition'] != 'cut' for s in sb['shots']))
            rows.insert(0, looks.row(sb))
        self.assertGreaterEqual(len(set(seen)), 5)
        shape = story.SHAPES['any']; self.assertNotIn(looks.freshest(list(shape), list(shape)[:-1], random.Random(1)), list(shape)[:-1])

    def test_no_animation_comes_twice_in_a_video(self):
        """the promise to the viewer: whatever the planner sends, a Short never shows an animation twice, and a long film brings one back only much later."""
        import random
        from vstudio import looks, story
        def scene(t, r):
            return {'type': t, 'title': 'two words', 'value': '1200', 'year': '1912', 'names': ['a', 'b'], 'countries': ['India'], 'organ': r.choice(['heart', 'lungs']), 'from': 'heart', 'to': 'brain', 'object': r.choice(['bank', 'car', 'key', 'ship']), 'what': r.choice(list(looks.variants().get(t, {'x': 1}))),
                    'items': [{'label': 'one', 'object': 'car', 'value': 3}, {'label': 'two', 'object': 'key', 'value': 5}], 'top_label': 'a b', 'bottom_label': 'c d', 'shape': r.choice(['message', 'search', 'alert'])}
        def free(sb, ids, why=''):                       # stands in for the AI: takes whatever is still free
            left = looks.room(sb, set(ids)); out = {}; at = {s['id']: i for i, s in enumerate(sb['shots'])}
            for i in ids:
                near = {sb['shots'][j]['scene']['type'] for j in (at[i] - 1, at[i] + 1) if 0 <= j < len(at)}
                t = next(t for t in sorted(left, key=lambda t: -(len(left[t]) if isinstance(left[t], list) else left[t])) if left[t] and t in story.SCENES[sb['format']] and t not in near and t not in story.NEEDS_MEDIA)
                sc = scene(t, random.Random(1)); sc.update(what=left[t].pop(0)) if isinstance(left[t], list) else left.update({t: left[t] - 1}); out[i] = story.clean_scene(sc, sb['format'])[0]
            return out
        for fmt in [k for k in story.SCENES if k not in ('cartoon', 'machine', 'tale')]:                    # a cartoon has its own rules: toon.film
            for n, wide in ((9, False), (24, False), (45, False), (108, True)):
                r = random.Random(n); lazy = [*story.SCENES[fmt][:3], *['photo'] * 3]; sb = {'engine': 'scenes', 'format': fmt, 'language': 'en', 'title': 'T', 'music': 'tense', 'wide': wide, 'shots': [{'id': f's{i:03}', 'line': 'x', 'transition': 'cut', 'media_query': 'Red Fort', 'scene': story.clean_scene(scene(r.choice(lazy), r), fmt, 'Red Fort')[0]} for i in range(n)]}
                for s in sb['shots']:                                             # as schema.normalize leaves a line without a wish of the creator
                    s['visual'] = s['line']
                with mock.patch.object(story, 'redraw', free), mock.patch.object(llm, 'provider_name', return_value='x'):
                    story.vary(sb)
                self.assertLessEqual(len(looks.surplus(sb)), 3 if wide else 0, (fmt, n)); looks.assign(sb, [], seed=n); at = {}
                for i, s in enumerate(sb['shots']):
                    at.setdefault((s['scene']['type'], s['scene']['v']), []).append(i)
                gaps = [b - a for v in at.values() for a, b in zip(v, v[1:])]
                if wide:                                                          # a hundred shots and more: hardly ever sooner than about three minutes later
                    self.assertLessEqual(sum(g < looks.FAR for g in gaps), 3, (fmt, n)); self.assertGreaterEqual(min(gaps, default=99), 15, (fmt, n))
                else:
                    self.assertEqual(gaps, [], (fmt, n))
                self.assertFalse(looks.twice(sb) and not wide, (fmt, n)); mine = {**sb, 'shots': [{**s, 'visual': 'a red door, half open'} for s in sb['shots'][:4] * 2]}; self.assertEqual(looks.surplus(mine), [])          # what the creator asked for stays
                parts = sb['art'].get('chapters') or sb['art']['sections']; self.assertEqual(bool(parts), n > 14)
                if not wide and parts:
                    self.assertEqual(parts[0]['layout'], sb['art']['layout']); self.assertTrue(all(a['layout'] != b['layout'] and b['from'] - a['from'] > 4 for a, b in zip(parts, parts[1:]))); self.assertLessEqual(sum(x['layout'] in looks.SMALL for x in parts), 1)
                    self.assertTrue(all(sb['shots'][x['from']]['transition'] != 'cut' for x in parts[1:]))

    def test_an_older_video_loses_its_repeats_once(self):
        """from the file on the disk to the file on the disk: the voice stays, the repeated scenes go, and a second rebuild changes nothing."""
        from vstudio import looks, pipeline
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); sb = schema.normalize({'title': 'T', 'format': 'money', 'engine': 'scenes', 'shots': [{'line': f'Line number {i} about the bank.', 'scene': {'type': ('object', 'flow')[i % 2], 'object': 'bank', 'items': [{'label': 'one'}, {'label': 'two'}], 'v': 'plain'}} for i in range(20)]}, 'graph', 'en'); looks.assign(sb, [], seed=1); sb['art'].update(narrator='Puck', tone='dry')
            util.write_json(p / 'storyboard.json', sb); util.write_json(p / 'timeline.json', {'shots': []}); self.assertGreater(len(looks.surplus(sb)), 5)
            with mock.patch.object(llm, 'provider_name', return_value='offline'):
                pipeline.vary_old(p); one = util.read_json(p / 'storyboard.json'); pipeline.vary_old(p)
            self.assertLess(len(looks.surplus(one)), len(looks.surplus(sb))); self.assertEqual((one['art']['narrator'], one['art']['tone']), ('Puck', 'dry')); self.assertEqual([s['line'] for s in one['shots']], [s['line'] for s in sb['shots']]); self.assertEqual(util.read_json(p / 'storyboard.json'), one)

    def test_one_repeat_does_not_change_the_whole_video(self):
        from vstudio import looks, pipeline
        with tempfile.TemporaryDirectory() as d, mock.patch.object(llm, 'provider_name', return_value='offline'):
            p = Path(d); sb = schema.normalize({'title': 'T', 'format': 'money', 'engine': 'scenes', 'shots': [{'line': f'Line number {i} about the bank.', 'scene': {'type': t, 'object': 'bank', 'items': [{'label': 'one'}, {'label': 'two'}]}} for i, t in enumerate(('object', 'flow', 'versus', 'object', 'photo', 'money', 'year', 'words'))]}, 'graph', 'en'); looks.assign(sb, [])
            sb['shots'][3]['scene']['v'] = sb['shots'][0]['scene']['v']; self.assertEqual(looks.again(sb), [3]); sb.pop('varied', None); bare = {k: v for k, v in sb.items() if k != 'art'}
            for old in (sb, bare):                               # with a director's profile and from the days before there was one
                util.write_json(p / 'storyboard.json', old); util.write_json(p / 'timeline.json', {'shots': []}); pipeline.vary_old(p); new = util.read_json(p / 'storyboard.json')
                self.assertEqual((new['look'], new.get('art')), (old['look'], old.get('art'))); self.assertEqual([i for i, (a, b) in enumerate(zip(old['shots'], new['shots'])) if a['scene'] != b['scene']], [3]); self.assertFalse(looks.twice(new))

    def test_the_check_really_replaces_a_repeated_animation(self):
        from vstudio import doctor, looks
        with tempfile.TemporaryDirectory() as d, mock.patch.object(llm, 'provider_name', return_value='offline'):
            p = Path(d); L = ('money', 'words', 'money', 'year', 'money', 'title', 'money', 'list', 'money', 'versus', 'object')          # money has four animations and comes five times
            sb = schema.normalize({'title': 'T', 'format': 'money', 'engine': 'scenes', 'wide': True, 'shots': [{'line': f'Price number {i} was 32 rupees.', 'highlight': [f'price {i}'], 'scene': {'type': t, 'object': 'bank', 'title': f'T {i}', 'value': f'{i}2', 'label': 'per litre', 'items': [{'label': 'one'}, {'label': 'two'}]}} for i, t in enumerate(L)]}, 'graph', 'en'); looks.assign(sb, []); sb['varied'] = True
            one = next(v for v in looks.variants()['money'] if v != 'mix'); [s['scene'].update(v=one) for s in [s for s in sb['shots'] if s['scene']['type'] == 'money'][:4]]      # an old film: one animation four times
            util.write_json(p / 'storyboard.json', sb); util.write_json(p / 'timeline.json', {'shots': []}); bad = looks.again(sb); self.assertTrue(bad)
            self.assertTrue(doctor.repair(p, [('repeat', sb['shots'][i]['id'], '') for i in bad])); new = util.read_json(p / 'storyboard.json'); self.assertEqual(looks.again(new), []); self.assertEqual((new['look'], new['art'], new['varied']), (sb['look'], sb['art'], True))
            self.assertEqual([s['line'] for s in new['shots']], [s['line'] for s in sb['shots']]); self.assertLessEqual(sum(a['scene'] != b['scene'] for a, b in zip(sb['shots'], new['shots'])), len({sb['shots'][i]['id'] for i in bad} | set(looks.surplus(sb))))

    def test_every_chapter_is_told_in_another_way(self):
        from vstudio import story
        req = {'idea': 'x', 'length': 480, 'language': 'en', 'format': 'history', 'wide': True}; asked = []; ways = [];
        def reply(prompt, check, **k):
            asked.append(prompt)
            if '"chapters"' in prompt:
                return check({'subject': 'S', 'thesis': 't', 'title': 'T', 'chapters': [{'title': f'c{i}', 'tells': ['a', 'b'], 'open': 'q', 'way': 'detective'} for i in range(7)]})
            return check({'text': ' '.join(['word'] * int(re.search(r'LENGTH: (\d+)', prompt)[1])) + '.'})
        with mock.patch.object(llm, 'complete_json', reply), mock.patch.object(story, 'article', lambda *a: ''), mock.patch.object(story, 'polish', lambda parts, *a: parts):
            for _ in range(2):
                meta, texts = story.tell_long(req, 'history', rows=[{'ways': w} for w in ways[::-1]]); ways.append(meta['ways'])
        self.assertEqual([len(set(w)) for w in ways], [6, 6]); self.assertTrue(set(ways[0]) <= set(story.WAYS)); self.assertLess(len(set(ways[0]) & set(ways[1])), 3)                  # the next film is told differently
        chapters = [p for p in asked[1:8]]; self.assertTrue(all(any(story.WAYS[w] in p for p in chapters) for w in ways[0])); self.assertGreater(len({len(t) for t in texts}), 3)

    def test_scenes_for_every_story(self):
        from vstudio import looks, story
        ok = lambda sc, **k: story.clean_scene(sc, 'history', **k); self.assertEqual(bool(ok({'type': 'place', 'what': 'harbour town'})[1]), True); self.assertTrue(ok({'type': 'move', 'what': 'horse'})[1])
        self.assertTrue(ok({'type': 'ratio', 'value': '70', 'of': '10'})[1]); self.assertFalse(ok({'type': 'ratio', 'value': '7', 'of': 10})[1]); self.assertEqual(ok({'type': 'choice', 'top_label': 'a', 'bottom_label': 'b', 'mark': 'Top'})[0]['mark'], 'top')
        for t in looks.WORLDS:
            use = story.catalogue()[t][1]; self.assertEqual(set(use.split('(required): ')[1].split(',')[0].split('|')), set(looks.variants()[t]), t)               # what the planner is offered is what can be drawn
            self.assertEqual(set(story.WHAT_ELSE.values()) - {w for k in looks.WORLDS for w in looks.variants()[k]}, set())
        self.assertEqual(looks.options({'type': 'chat', 'shape': 'search'}), ['search']); self.assertNotIn('alert', looks.options({'type': 'chat', 'shape': 'message'})); self.assertNotIn('pillars', looks.options({'type': 'list', 'items': [{'label': 'x'}]}))

    def test_no_video_is_like_the_one_before(self):
        """forty videos in a row of every kind: look, technique, layout, letters, camera, music, narrator and thumbnail all change every time."""
        from vstudio import looks
        keys = ('look', 'caption', 'motion', 'narrator', 'tone', 'thumb')
        for wide in (False, True):
            for fmt in looks.NARRATORS:
                rows = []
                for i in range(40):
                    sb = {'engine': 'scenes', 'format': fmt, 'language': 'hinglish', 'music': ('cinematic', 'mystery', 'tense', 'news', 'epic')[i % 5], 'wide': wide, 'shots': [{'id': f's{k:02}', 'scene': {'type': 'photo', 'title': 'x'}, 'transition': 'cut'} for k in range(10)]}
                    r = looks.row(looks.assign(sb, rows, seed=i))
                    for old in rows[:2]:
                        self.assertEqual([k for k in keys if old[k] == r[k]], [], (fmt, wide, i))
                    self.assertFalse(rows and set(rows[0]['trans']) & set(r['trans'])); rows.insert(0, r)
        a = {'engine': 'scenes', 'format': 'body', 'music': 'epic', 'shots': [{'id': 's01', 'scene': {'type': 'organ', 'organ': 'heart'}}]}; looks.assign(a, []); voice_ = (a['art']['narrator'], a['art']['tone']); looks.assign(a, [], new_look=True)
        self.assertEqual((a['art']['narrator'], a['art']['tone']), voice_)                        # a new look never changes the recorded voice

    def test_a_new_look_is_really_saved(self):
        from unittest import mock
        from vstudio import looks
        with tempfile.TemporaryDirectory() as d, mock.patch.object(looks, 'history', return_value=[]):
            p = Path(d); util.write_json(p / 'request.json', {'style': 'history-doc', 'language': 'en'})
            sb = looks.assign(schema.normalize({'title': 'T', 'engine': 'scenes', 'format': 'history', 'shots': [{'line': f'Line number {i}', 'scene': {'type': 'photo', 'title': 'x'}, 'media_query': 'Red Fort'} for i in range(4)]}, 'history-doc', 'en'), []); util.write_json(p / 'storyboard.json', sb)
            new = looks.assign(util.read_json(p / 'storyboard.json'), [], new_look=True); self.assertNotEqual(new['look'], sb['look'])
            server.save_storyboard(p, new); got = util.read_json(p / 'storyboard.json')
            self.assertEqual((got['look'], [s['scene']['v'] for s in got['shots']]), (new['look'], [s['scene']['v'] for s in new['shots']]))
            server.save_storyboard(p, {**got, 'look': 'nonsense'}); self.assertEqual(util.read_json(p / 'storyboard.json')['look'], new['look'])

    def test_looks_use_what_the_engine_has(self):
        from vstudio import formats, looks, story
        cat = story.catalogue()
        self.assertEqual([t for t in looks.variants() if t not in cat], ['intro', 'outro', 'clip', 'decide', 'quiz'])  # quiz questions come from quiz.py, the decision from decide.py, clips are chosen by clips.py; the channel's own cards are not offered to the writer
        for k, L in looks.looks().items():
            self.assertEqual([t for t in L['trans'] if t not in schema.TRANSITIONS], [], k); self.assertEqual([m for m in L['music'] if m not in schema.MOODS], [], k); self.assertEqual([f for f in L['formats'] if f not in formats.PRO], [], k)
        for f in formats.PRO:
            self.assertGreaterEqual(len(looks.for_format(f)), 5, f)


class OwnScript(unittest.TestCase):
    LABELS = 'Scene 1: Dark bunker, red light\nNarration: "In 1983 the world almost ended in one single night."\n\nScene 2\nVisual: Map with missiles flying\nVO: Five missiles were on their way, or so the computer said.\n\n**Scene 3**\n[A man at a desk]\nNarrator: He did not press the button.'

    def test_lines_joined_are_the_script(self):
        from vstudio import script
        for t in ('Dr. Rao ne D. B. Cooper ka case dekha. Kyun? Usne kaha ki 3.5 km door, jungle ke beech, ek purana parachute mila tha, lekin paisa kahin nahi tha!', 'રાત્રે બે વાગ્યે તમારું હૃદય ધીમું પડે છે. પણ કેમ? કારણ કે મગજ, ફેફસાં અને લોહી બધું એકસાથે આરામ કરે છે, અને શરીર પોતાને સાજું કરે છે.', 'रात के दो बजे दिल धीमा हो जाता है। क्यों? क्योंकि शरीर आराम कर रहा है।', 'One. Two. Three words here. And then a very long sentence that keeps going and going because nobody ever told the writer that a sentence, however beautiful, needs an end.'):
            L = script.lines(t); self.assertEqual(' '.join(L), ' '.join(t.split())); self.assertTrue(all(len(x.split()) <= 21 for x in L), L)
        self.assertEqual(script.lines('Dr. Rao aaye the aur unhone sab dekha.'), ['Dr. Rao aaye the aur unhone sab dekha.'])

    def test_language_is_recognised(self):
        from vstudio import script
        for t, l in (('The night was cold and nobody was awake in the city.', 'en'), ('Raat ko tumhara dimaag kya karta hai jab tum so rahe ho?', 'hinglish'), ('Raate tamaru magaj shu kare che jyare tame ungho cho?', 'gu'), ('રાત્રે શું થાય છે?', 'gu'), ('रात को क्या होता है?', 'hi')):
            self.assertEqual(script.language(t), l, t)

    def test_scene_directions_are_not_spoken(self):
        from vstudio import script
        self.assertTrue(script.directed(self.LABELS)); self.assertFalse(script.directed('It was cold. He waited: nobody came.\nThen the phone rang.'))
        got = script.labelled(self.LABELS)
        self.assertEqual([s['line'] for s in got], ['In 1983 the world almost ended in one single night.', 'Five missiles were on their way, or so the computer said.', 'He did not press the button.'])
        self.assertEqual([s['note'] for s in got], ['Dark bunker, red light', 'Map with missiles flying', 'A man at a desk'])
        self.assertEqual(script.verbatim(['Five missiles were on their way', 'He did not press'], self.LABELS), ''); self.assertEqual(script.verbatim(['Six missiles were on their way'], self.LABELS), 'Six missiles were on their way')

    def test_the_words_of_the_user_reach_the_video_unchanged(self):
        from unittest import mock
        from vstudio import llm, looks, story
        def fake(ask, check, **k):
            if 'art director' in ask:
                rows = [int(n) for n in __import__('re').search(r'lines (\d+) to (\d+)', ask).groups()]
                return check({'shots': [{'n': i, 'line': 'SOMETHING ELSE', 'scene': {'type': ('photo', 'portrait')[i % 2], 'title': 'x'}, 'media_query': f'Topic {i}'} for i in range(rows[0], rows[1] + 1)]})
            return check({'format': 'history', 'title': 'T', 'yt_title': 'T', 'description': 'd', 'tags': ['a'], 'music': 'tense'})
        with mock.patch.object(llm, 'complete_json', side_effect=fake), mock.patch.object(looks, 'history', return_value=[]):
            sb = story.write({'script': self.LABELS, 'format': 'auto', 'language': 'en', 'length': 30, 'style': ''})
        self.assertEqual([s['line'] for s in sb['shots']], ['In 1983 the world almost ended in one single night.', 'Five missiles were on their way, or so the computer said.', 'He did not press the button.'])
        self.assertEqual((sb['format'], sb['own'], sb['shots'][0]['scene']['type'], sb['shots'][0]['visual']), ('history', True, 'portrait', 'Dark bunker, red light'))

    def test_no_scene_is_built_as_a_toy(self):
        from unittest import mock
        from vstudio import formats, llm, looks, pipeline, story, trending
        self.assertTrue(story.clean_scene({'type': 'custom'}, 'history', '', True)[1]); self.assertNotIn('custom', story.scene_prompt([(1, 'A line', 'a village at night')], [(1, 'A line', 'a village at night')], {'title': 'T'}, 'en', 'history', True, None))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'OUTPUT', Path(d)):
            for fmt, now in (('roblox', 'history'), ('whatif', 'imagine'), ('engineering', 'machine'), ('', 'history'), ('case', 'case')):
                r = read_json(pipeline.new({'idea': 'A strange town', 'format': fmt, 'language': 'en'}) / 'request.json'); self.assertEqual((r['engine'], r['format']), ('scenes', now))
            r = read_json(pipeline.new({'idea': 'A strange town', 'style': 'stickman-2d', 'language': 'en'}) / 'request.json'); self.assertEqual((r['engine'], r['format']), ('scenes', 'history'))
            p = Path(d) / 'old'; (p / 'scene').mkdir(parents=True); (p / 'media').mkdir(); (p / 'media' / 'clips.json').write_text('[]'); sb = schema.normalize({'title': 'T', 'format': 'case', 'engine': 'scenes', 'own': True, 'shots': [{'line': f'Sentence number {i} about the lake', 'visual': 'men at the lake', 'scene': {'type': 'custom'} if i in (2, 3) else {'type': 'photo', 'v': 'plain'}, 'media_query': 'Lake Nyos'} for i in range(8)]}, 'history-doc', 'en'); sb.update(format='case', engine='scenes', own=True)
            for i in ('s03', 's04'):
                (p / 'scene' / f'shot_{i}.js').write_text('x')
            write_json(p / 'storyboard.json', sb); self.assertEqual(story.toys(sb), ['s03', 's04']); pipeline.complete(p); self.assertEqual(story.toys(read_json(p / 'storyboard.json')), ['s03', 's04'])      # untouched until its creator asks
            pipeline.real_pictures(p, sb); self.assertFalse((p / 'scene' / 'shot_s03.js').exists() or (p / 'media' / 'clips.json').exists()); asked = []
            def fake(ask, check, **k):
                asked.append(ask); return check({'lines': {i: {'scene': {'type': 'photo'}, 'media_query': q} for i, q in (('s03', 'Nyos'), ('s04', 'Fumarole'))}})
            with mock.patch.object(llm, 'complete_json', side_effect=fake), mock.patch.object(looks, 'history', return_value=[]):
                pipeline.complete(p)
            got = read_json(p / 'storyboard.json'); self.assertEqual([(s['scene']['type'], s['media_query']) for s in got['shots'][2:4]], [('photo', 'Nyos'), ('photo', 'Fumarole')]); self.assertEqual([s['line'] for s in got['shots']], [s['line'] for s in sb['shots']]); self.assertIn('men at the lake', asked[0]); self.assertEqual(story.toys(got), [])
        self.assertTrue(set(formats.NOW.values()) < set(formats.PRO)); self.assertNotIn('roblox|', trending._prompt({}, 5))

    def test_the_example_scene_is_allowed(self):
        self.assertEqual(sandbox.check((V2 / 'engine' / 'example_scene.js').read_text(encoding='utf-8'), 's00'), [])


class FinishedFile(unittest.TestCase):
    def make(self, d, picture, sound, rate=30):
        f = Path(d) / 'v.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=red:s=1080x1920:r={rate}:d={picture}', '-f', 'lavfi', '-i', f'sine=f=300:d={sound}', '-af', 'loudnorm=I=-14:TP=-1.5', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', f], check=True)
        return f

    def test_picture_and_sound_must_have_the_same_length(self):
        from vstudio.render import measure
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(measure(self.make(d, 4, 4))['ok'])
            self.assertFalse(measure(self.make(d, 2, 4))['ok'])                                       # the double-speed bug: 17 s of picture under 37 s of voice
            self.assertFalse(measure(self.make(d, 4, 4, 60))['ok'])


class JobOutput(unittest.TestCase):
    def test_only_events_are_events(self):
        from vstudio import jobs
        self.assertEqual(jobs.event('{"stage": "voice", "pct": 5}'), {'stage': 'voice', 'pct': 5})
        for line in ('"school holiday"', '12', 'null', '[1, 2]', '{', 'text'):
            self.assertIsNone(jobs.event(line), line)


class Photos(unittest.TestCase):
    def test_side_photos_do_not_stand_behind_other_sentences(self):
        run, doc = ((V2 / 'engine' / n).read_text(encoding='utf-8') for n in ('runtime.js', 'kit/scenes_doc.js'))
        self.assertIn('main: D.main', run); self.assertIn('KIT.data.main.includes(k)', doc.split('const others =')[1].split('\n')[0])          # the list of main photos really reaches the page and is used there

    def test_nothing_from_another_place_or_event(self):
        from vstudio import media, story
        shot = {'id': 's02', 'line': 'The lake looked calm that evening.', 'media_query': 'Crater lake', 'scene': {'type': 'photo'}}; v = {'ok': True, 'fit': 9, 'kind': 'object', 'shows': 'a lake in Oregon'}
        self.assertEqual(media.objection(v, shot, set()), ''); self.assertIn('another place', media.objection({**v, 'elsewhere': True}, shot, set()))
        self.assertEqual(media.objection({**v, 'text': 'USGS'}, shot, {'lake'}), ''); self.assertIn('TITANIC', media.objection({**v, 'text': 'TITANIC'}, shot, {'lake'}))      # the mark of an archive is not a wrong name
        make = lambda: {'format': 'history', 'title': 'T', 'language': 'en', 'shots': [{'id': f's{i:02}', 'line': f'Line {i}', 'media_query': 'Wum village', 'scene': {'type': 'photo'}} if i in (1, 4) else {'id': f's{i:02}', 'line': f'Line {i}', 'media_query': '', 'scene': {'type': 'year', 'year': '1986'}} for i in range(1, 6)]}
        self.assertEqual(story.repair_media(make(), {'s01': {}}), {'s04': 's01'}); self.assertEqual(story.repair_media(make(), {'s01': {'people': True}}), {})                    # a stranger is never shown under a second sentence

    def test_pictures_made_by_an_ai_are_not_photos(self):
        import subprocess, tempfile
        from vstudio import media
        for name, bad in (('Dall-E Eiffel tower', True), ('Midjourney v5', True), ('AI generated castle', True), ('Air India 1970', False), ('Said Ali, 1950', False), ('Taj Mahal', False)):
            self.assertEqual(bool(media.MADE.search(name)), bad, name)
        shot = {'line': 'The tower stands in Paris', 'media_query': 'Eiffel Tower', 'scene': {'type': 'photo'}}
        self.assertEqual(media.objection({'ok': True, 'fit': 9, 'kind': 'object', 'ai': True}, shot, 'tower paris'), 'made by an AI')
        self.assertEqual(media.objection({'ok': True, 'fit': 9, 'kind': 'object', 'ai': False}, shot, 'tower paris'), '')
        with tempfile.TemporaryDirectory() as d:
            for mark in (True, False):
                boxes = ','.join(f'drawbox=x={944 + i * 16}:y=1008:w=16:h=16:color=0x{r:02x}{g:02x}{b:02x}:t=fill' for i, (r, g, b) in enumerate(media.SQUARES)) if mark else 'null'
                f = f'{d}/{mark}.png'; subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=gray:s=1024x1024', '-vf', 'format=rgb24,' + boxes, '-frames:v', '1', f], check=True)
                self.assertEqual(media.painted_by_ai(f), mark)

    def test_only_a_link_typed_by_the_user_is_sent(self):
        from unittest import mock
        from vstudio import config, media
        for link, sent in (('', False), ('me@example.com', False), ('https://youtube.com/@x', True), ('https://a.b/ (x)', False)):
            with mock.patch.object(config, 'load', return_value={'CONTACT_URL': link}):
                self.assertEqual(media._ua() != media.UA, sent, link)

    def test_photos_of_the_indian_government_may_be_used_with_their_link(self):
        from vstudio import media
        page = lambda lic, w=900: {'title': 'File:Team.jpg', 'imageinfo': [{'url': 'u', 'width': w, 'height': 700, 'descriptionurl': 'https://long', 'descriptionshorturl': 'https://short', 'extmetadata': {'LicenseShortName': {'value': lic}, 'Artist': {'value': '<b>PIB</b>'}}}]}
        self.assertEqual(media._usable([page('GODL-India')])['Team.jpg']['credit'], 'Team.jpg - Government of India, GODL-India, https://short')
        self.assertEqual(media._usable([page('CC BY 4.0')])['Team.jpg']['credit'], 'Team.jpg - PIB, CC BY 4.0, https://long')
        self.assertEqual(media._usable([page('Fair use'), page('All rights reserved'), page('CC BY 4.0', 300)]), {})

    def test_the_face_is_found_on_the_contact_sheet(self):
        from vstudio import media
        with mock.patch.object(media, 'image_size', return_value=[1000, 2000]):                       # an upright picture stands in the middle of its square
            box = lambda x, y, cols, rows, k: [round(1000 * v) for v in ((k // cols + y - .02) / rows, (k % cols + .25 + x / 2 - .02) / cols, (k // cols + y + .02) / rows, (k % cols + .25 + x / 2 + .02) / cols)]
            for n, k in ((1, 0), (2, 1), (5, 4), (6, 2)):
                cols = min(3, n); x, y = media.focus_point({'box': box(.7, .57, cols, -(-n // cols), k)}, 'f', k, n, 560); self.assertAlmostEqual(x, .7, delta=.02); self.assertAlmostEqual(y, .57, delta=.02)
            self.assertEqual(media.focus_point({'box': [0, 0, 100, 100], 'focus': [.6, .3]}, 'f', 4, 5, 560), [.6, .3])                    # a box on another picture
            self.assertEqual(media.focus_point({'box': 'x', 'focus': None}, 'f', 0, 1, 560), [.5, .4]); self.assertEqual(media.focus_point({'focus': [323, 179]}, 'f', 0, 1, 560), [.5, .4])
            self.assertEqual(media.focus_point({'head': [100, 400, 300, 600], 'box': [0, 0, 1000, 1000]}, 'f', 0, 1, 560), [.5, .2])

    def test_a_busy_search_is_asked_again(self):
        from vstudio import media
        said = [b'{"error": {"code": "cirrussearch-too-busy-error"}}', b'{"query": {"pages": {}}}']
        with mock.patch.object(media, '_get', side_effect=lambda *a, **k: said.pop(0)), mock.patch.object(media.time, 'sleep'):
            self.assertEqual(media._wiki('commons.wikimedia.org', list='search'), {'pages': {}})
        with mock.patch.object(media, '_get', return_value=b'{"error": {"code": "cirrussearch-too-busy-error"}}'), mock.patch.object(media.time, 'sleep'), self.assertRaises(RuntimeError):
            media._wiki('commons.wikimedia.org', list='search')

    def test_junk_files_are_skipped(self):
        from vstudio.media import JUNK
        for f in ('Flag of India.svg', 'Commons-logo.png', 'Zafar signature.jpg', 'Report.pdf'):
            self.assertTrue(JUNK.search(f), f)
        self.assertFalse(JUNK.search('Capture of Bahadur Shah Zafar.jpg'))





class Thumbnails(unittest.TestCase):
    def board(self, d, wide=False, **more):
        import subprocess as sp
        from vstudio import looks
        p = Path(d); (p / 'media').mkdir(); shots = []; man = {}
        for i, c in enumerate(('testsrc2', 'smptebars', 'mandelbrot', 'color=c=black')):
            sp.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'{c}{":" if "=" in c else "="}s=900x1100', '-frames:v', '1', str(p / 'media' / f's0{i + 1}.jpg')], check=True)
            shots.append({'id': f's0{i + 1}', 'line': f'Line {i}', 'scene': {'type': 'photo', 'title': f'Photo {i}'}, 'transition': 'cut'}); man[f's0{i + 1}'] = {'file': f'media/s0{i + 1}.jpg', 'focus': [.5, .4]}
        sb = looks.assign({'engine': 'scenes', 'format': 'history', 'style': 'history-doc', 'language': 'hinglish', 'wide': wide, 'title': 'Asli Kahani: The Lie', 'yt_title': 'T', 'music': 'epic', 'shots': shots, 'thumb': {'words': ['Bika hua tower', 'Do baar becha', 'Sabse bada thug'], 'number': '2 baar'}, **more}, [], seed=3)
        util.write_json(p / 'request.json', {'wide': wide}); util.write_json(p / 'storyboard.json', sb); util.write_json(p / 'timeline.json', {'duration': 16, 'shots': [{'id': s['id'], 'start': i * 4, 'dur': 4} for i, s in enumerate(shots)]}); util.write_json(p / 'media' / 'manifest.json', man); return p, sb

    def test_three_designs_and_the_choice(self):
        from vstudio import thumbs
        for wide, size in ((False, (1080, 1920)), (True, (1280, 720))):
            with tempfile.TemporaryDirectory() as d:
                p, sb = self.board(d, wide); t = thumbs.make(p, judge=False); L = [i['design'] for i in t['items']]
                self.assertEqual((len(set(L)), t['pick'], [i['words'] for i in t['items']]), (3, 0, ['Bika hua tower', 'Do baar becha', 'Sabse bada thug'])); self.assertEqual(L[0], sb['art']['thumb'] if sb['art']['thumb'] != 'question' else L[0])
                self.assertEqual({thumbs._size(p / i['file']) for i in t['items']}, {size}); self.assertFalse(any(thumbs.dull(p / i['file']) for i in t['items'])); self.assertEqual(thumbs._size(p / 'cover.jpg'), size)
                self.assertEqual(thumbs.make(p, judge=False), t); one = (p / 'cover.jpg').read_bytes(); self.assertEqual(thumbs.use(p, 2)['pick'], 2); self.assertNotEqual((p / 'cover.jpg').read_bytes(), one)      # nothing drawn twice, a click changes the cover
                new = thumbs.make(p, own=['Mera <b> text'], again=True, judge=False); self.assertEqual({i['words'] for i in new['items']}, {'Mera <b> text'}); self.assertEqual(len(list((p / 'thumbs').glob('*.jpg'))), 3)
                with self.assertRaises(ValueError):
                    thumbs.use(p, 7)

    def test_night_photos_are_not_chosen(self):
        from vstudio import thumbs
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as o:
            p, sb = self.board(d); got = thumbs.pictures(p, sb, util.read_json(p / 'timeline.json'), False, Path(o)); self.assertNotIn('s04', [q['id'] for q in got]); self.assertTrue(got)

    def test_only_pictures_that_show_the_topic(self):
        from vstudio import thumbs
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as o:
            p, sb = self.board(d); tl = util.read_json(p / 'timeline.json'); man = util.read_json(p / 'media' / 'manifest.json'); ids = lambda: [q['id'] for q in thumbs.pictures(p, sb, tl, False, Path(o))]
            man['s01']['cover'] = 2; man['s02']['cover'] = 9; man['s03']['cover'] = 3; util.write_json(p / 'media' / 'manifest.json', man); self.assertEqual(ids(), ['s02'])          # pasta stays out of a film about earthquakes
            man['front1'] = {**man['s03'], 'url': 'x', 'cover': 8}; man['s03']['url'] = 'x'; util.write_json(p / 'media' / 'manifest.json', man); self.assertEqual(ids(), ['front1', 's02'])            # its own photo comes first, and only once
            sb['thumb']['fits'] = ['s01']; self.assertEqual(ids(), ['front1', 's01'])
        self.assertTrue(thumbs.same('note', 'notes')); self.assertFalse(thumbs.same('magnitude', 'magnifier'))
        self.assertEqual(thumbs.cover_shots({'format': 'body', 'title': 'T', 'thumb': {'pictures': ['Heart']}}), []); self.assertEqual([(s['id'], s['media_query']) for s in thumbs.cover_shots({'format': 'map', 'title': 'T', 'thumb': {'pictures': ['Siachen Glacier', 'Saltoro']}})], [('front1', 'Siachen Glacier'), ('front2', 'Saltoro')])

    def test_words_when_the_writer_gave_none(self):
        from vstudio import thumbs
        self.assertEqual(thumbs.words_for({'title': 'Titanic: why nobody saw it', 'shots': []}), ['Titanic'] * 3); self.assertEqual(thumbs.words_for({'title': 'x', 'thumb': {'words': ['a']}, 'shots': []}, ['mine', '']), ['mine'] * 3)


class HandMadeChanges(unittest.TestCase):
    """the user types into the script of a finished video: nothing breaks, the voice says what the subtitle shows, and only what changed is made again."""
    LINES = ['In 1960 a man lost his wife.', 'The mountain was in the way,', 'so he took a hammer.', 'People laughed at him.', 'He worked for 22 years.', 'Today the road is there.']

    def shots(self, lines, **k):
        return [{'id': f's{i + 1:02d}', 'line': t, 'visual': t, 'scene': {'type': 'title', 'title': f'T{i}'}, 'media_query': '', **k} for i, t in enumerate(lines)]

    def test_the_script_from_the_page(self):
        from vstudio import script
        old = [{**s, 'speech': 'बोल ' + s['id'], 'highlight': ['wife']} for s in self.shots(self.LINES)]; page = [dict(s) for s in old]
        page[1]['line'] = 'The big mountain was in the way,'; page.insert(3, {'line': 'Nobody helped him.'}); page[5]['line'] = ''        # changed, added, emptied (worked for 22 years: index 5 now)
        out, at = script.edited(old, page, 'hinglish'); self.assertEqual([s['line'] for s in out], [self.LINES[0], page[1]['line'], self.LINES[2], 'Nobody helped him.', self.LINES[3], self.LINES[5]])
        self.assertEqual(out[0]['speech'], 'बोल s01'); self.assertNotIn('speech', out[1]); self.assertEqual((out[1]['fresh'], out[3]['fresh']), ('edited', 'new')); self.assertNotIn('fresh', out[2]); self.assertEqual(out[1]['scene'], old[1]['scene'])
        self.assertEqual(at, {'s01': 0, 's02': 1, 's03': 2, 's04': 4, 's06': 5})
        long = 'He sold his goats to buy a hammer. The people of the village called him mad. For twenty two years he broke the stone every single day, and nobody ever paid him for it.'
        out, _ = script.edited(old, [{'line': long}, *old], 'en'); new = [s for s in out if s.get('fresh')]; self.assertGreater(len(new), 2); self.assertEqual(' '.join(s['line'] for s in new), long)                   # nothing is lost, nothing is one endless picture

    def test_saving_moves_the_photos_along(self):
        from vstudio import server
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); sb = {'title': 'T', 'format': 'history', 'engine': 'scenes', 'language': 'en', 'style': 'ink-history', 'shots': self.shots(self.LINES)}; sb['shots'][3].update(scene={'type': 'photo', 'title': 'Road'}, media_query='road')
            st = __import__('vstudio.styles', fromlist=['x']).ids()[0]; util.write_json(p / 'request.json', {'style': st, 'language': 'en'}); util.write_json(p / 'storyboard.json', sb); (p / 'media').mkdir(); (p / 'media/s04.jpg').write_bytes(b'road'); (p / 'media/s05.jpg').write_bytes(b'years'); (p / 'media/front1.jpg').write_bytes(b'cover')
            util.write_json(p / 'media/manifest.json', {'s04': {'file': 'media/s04.jpg', 'query': 'road'}, 's05': {'file': 'media/s05.jpg', 'query': 'x'}, 'front1': {'file': 'media/front1.jpg'}})
            page = [sb['shots'][0], {'line': 'A new line comes here.'}, *sb['shots'][1:]]; got = server.save_storyboard(p, {**sb, 'shots': page}); man = util.read_json(p / 'media/manifest.json')
            self.assertEqual(len(got['shots']), 7); self.assertEqual(got['shots'][4]['scene']['type'], 'photo'); self.assertEqual((p / man['s05']['file']).read_bytes(), b'road'); self.assertEqual((p / man['s06']['file']).read_bytes(), b'years'); self.assertNotIn('s04', man); self.assertIn('front1', man)
            self.assertEqual(got['shots'][1]['fresh'], 'new'); self.assertTrue(got['shots'][1]['scene']['type'])
            with self.assertRaises(ValueError):
                server.save_storyboard(p, {**sb, 'shots': [{'line': 'one'}]})
            with self.assertRaises(ValueError):
                server.save_storyboard(p, {})

    def test_new_lines_get_a_voice_text_and_a_scene(self):
        from vstudio import story, llm
        sb = {'title': 'T', 'format': 'history', 'engine': 'scenes', 'language': 'hinglish', 'look': 'paper', 'shots': [{**s, 'speech': 'एक'} for s in self.shots(self.LINES)]}
        for i, k in ((2, 'new'), (4, 'edited')):
            sb['shots'][i].pop('speech'); sb['shots'][i]['fresh'] = k
        ok = {'lines': {'s03': {'scene': {'type': 'words', 'title': 'Ek hathoda'}, 'media_query': '', 'speech': 'तो उसने हथौड़ा उठाया यार।'}, 's05': {'scene': {'type': 'year', 'year': '1982'}, 'media_query': '', 'speech': 'उसने बाईस साल काम किया।'}}}; seen = []
        def ask(prompt, validate, **k):
            seen.append(prompt); return validate(ok)
        with mock.patch.object(llm, 'complete_json', ask):
            story.complete(sb)
        self.assertEqual(sum('THE SENTENCES' in x for x in seen), 1); self.assertIn('so he took a hammer', seen[0]); self.assertEqual(sb['shots'][2]['scene']['type'], 'words'); self.assertEqual(sb['shots'][4]['scene']['year'], '1982'); self.assertIn('बाईस', sb['shots'][4]['speech']); self.assertFalse(any('fresh' in s for s in sb['shots'])); self.assertEqual([s['line'] for s in sb['shots']], self.LINES)
        sb['shots'][1]['fresh'] = 'new'; sb['shots'][1].pop('speech')
        with mock.patch.object(llm, 'complete_json', side_effect=llm.LLMError('quota')):                      # no AI today: it still works
            story.complete(sb)
        self.assertNotIn('fresh', sb['shots'][1]); self.assertTrue(sb['shots'][1]['scene']['type'])

    def test_only_the_changed_sentence_is_recorded(self):
        import numpy as np
        from vstudio import voice, voice_gemini as g
        asked = []; by = []; busy = []; sr = 24000
        def take(texts, lines, wav, name, lang, fmt, art=None, only=None):                    # a narrator: every word is .3 s of noise, .5 s between the lines
            by.append(only)
            if only in busy:
                raise g.DailyLimit('used up')
            asked.append(list(lines)); r = np.random.default_rng(len(asked)); t = .2; heard = []; x = np.zeros(int(60 * sr))
            for l in lines:
                for w in l.split():
                    i = int(t * sr); x[i:i + 7200] = r.standard_normal(7200) * 4000; heard.append([w, t, t + .3]); t += .34
                t += .5
            voice._write(wav, x[:int((t + .3) * sr)].astype(np.int16).tobytes(), sr); return heard, 'heard', g.MODELS[0]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(voice, '_gemini', take):
            p = Path(d); (p / 'audio').mkdir(); util.write_json(p / 'request.json', {'length': 30, 'script': 'mine'}); art = {'narrator': 'Charon', 'tone': 'close'}
            go = lambda L: voice._synth_whole(p, {'format': 'history', 'language': 'en', 'art': art, 'shots': [{'id': f's{i + 1:02d}', 'line': t} for i, t in enumerate(L)]}, 'gemini:auto', util.read_json(p / 'words.json', {}))
            sound = lambda w, i: (p / 'audio' / w[i]['wav']).read_bytes(); L = list(self.LINES); a = go(L); first = {k: sound(a, k) for k in a if k[0] != '_'}; self.assertEqual(len(asked), 1); go(L); self.assertEqual(len(asked), 1)
            L.insert(3, 'Nobody helped him.'); b = go(L); self.assertEqual(asked[1], ['Nobody helped him.']); self.assertEqual([sound(b, 's03'), sound(b, 's05'), sound(b, 's07')], [first['s03'], first['s04'], first['s06']]); self.assertEqual([w[0] for w in b['s04']['words']], ['Nobody', 'helped', 'him.'])
            L[1] = 'The big mountain was in the way,'; c = go(L); self.assertEqual(asked[2], [L[1], L[2]])                       # a sentence over two scenes is spoken as one
            del L[3]; e = go(L); self.assertEqual(len(asked), 3); self.assertEqual(sound(e, 's04'), first['s04']); self.assertEqual(len([k for k in e if k[0] != '_']), 6)      # taking a line out needs no recording
            self.assertEqual(sorted(x.name for x in (p / 'audio').glob('*.wav')), sorted(v['wav'] for k, v in e.items() if k[0] != '_'))
            e['s05']['bad'] = True; util.write_json(p / 'words.json', e); h = go(L); self.assertEqual(asked[3], [L[4]]); self.assertNotIn('bad', h['s05'])
            h['_model'] = 'gemini-3.8-live'; util.write_json(p / 'words.json', h); go(L); self.assertEqual(asked[4], L)                     # a flat take is recorded again completely
            go([x.replace('.', ' now.') for x in L]); self.assertEqual(len(asked[5]), 6); self.assertEqual([by[0], by[1], by[4]], [None, g.MODELS[0], None])          # changed lines: only the model that read the film
            L = [x.replace('.', ' now.') for x in L]; L[4] = 'He never gave up at all.'; busy.append(g.MODELS[0]); go(L); self.assertEqual(asked[6], L)                      # it is not free: all of it again, never a second narrator


@unittest.skipUnless(sys.platform == 'win32', 'Windows only')
class FullSpeed(unittest.TestCase):
    def test_helpers_are_found_and_taken_off_the_slow_lane(self):
        import os
        from vstudio import speed
        k, Entry, Throttle = speed._api(); p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'])
        try:
            time.sleep(.3); self.assertIn(p.pid, speed.family(os.getpid(), k, Entry)); self.assertTrue(speed.boost(p.pid, k, Throttle)); self.assertFalse(speed.boost(4, k, Throttle))         # never a program of Windows
        finally:
            p.kill(); p.wait()


class LongTake(unittest.TestCase):
    def test_only_the_sentence_with_missing_words_is_recorded_again(self):
        """an 8 minute film costs six of the day's free recordings: it is not read twice because of five words."""
        import numpy as np
        from vstudio import config, voice_gemini, voice_sync
        W = lambda i: [f'{a}{i:02d}' for a in 'kamal rukhi bengal tamba golu mitra sanju pavan'.split()]; lines = [' '.join(W(i)) + '.' for i in range(40)]; asked = []
        def record(texts, wav, *a, **k):
            asked.append(len(texts)); heard = []; at = .2; r = np.random.default_rng(3); parts = [np.zeros(4800)]
            for t in texts:
                ws = [w.strip('.') for w in t.split()]
                if len(asked) == 1 and t == lines[7]:
                    ws = ws[:2]
                for w in ws:
                    parts += [r.standard_normal(7200) * 4000, np.zeros(1200)]; heard.append([w, round(at, 3), round(at + .3, 3)]); at += .35
                parts.append(np.zeros(9600)); at += .4
            voice._write(wav, np.concatenate(parts).astype(np.int16).tobytes(), 24000); record.heard = heard; return 'gemini-tts'
        with tempfile.TemporaryDirectory() as d, mock.patch.object(voice_gemini, 'record', record), mock.patch.object(voice, '_heard', lambda *a, **k: ([list(x) for x in record.heard], 'heard')), mock.patch.object(config, 'load', return_value={'GEMINI_API_KEY': 'k'}), mock.patch.object(voice, 'better', return_value=False):
            p = Path(d); (p / 'audio').mkdir(); util.write_json(p / 'request.json', {'length': 0, 'wide': True}); sb = {'language': 'en', 'format': 'map', 'shots': [{'id': f's{i + 1:02d}', 'line': l} for i, l in enumerate(lines)]}
            r = voice._synth_whole(p, sb, 'gemini:Charon', {})
            self.assertEqual(asked[0], 40); self.assertEqual(asked[1:], [1]); self.assertEqual([w[0].strip('.') for w in r['s08']['words']], W(7)); self.assertFalse([k for k, v in r.items() if isinstance(v, dict) and v.get('bad')])


class Vehicles(unittest.TestCase):
    def test_a_truck_is_not_a_shopping_bag(self):
        from vstudio import story
        sc, bad = story.clean_scene({'type': 'object', 'v': 'float', 'object': 'bag', 'title': 'Heavy-duty trucks', 'kicker': 'Trade'}, 'history'); self.assertTrue(bad)      # toy models are no longer offered at all
        self.assertEqual(story.fallback({'line': 'Heavy trucks roll', 'scene': {'type': 'photo', 'title': 'Trucks'}, 'media_query': 'Truck'}, 'money')['type'], 'title')


class LastLook(unittest.TestCase):
    """the finished film is watched and heard once more, and what is wrong is repaired."""
    def film(self, d, quiet=()):
        import numpy as np
        from vstudio import voice
        p = Path(d); (p / 'audio').mkdir(); shots, tl, words, at = [], [], {'_voice': 'gemini:auto', '_take': 'k', '_how': 'heard'}, 0.0; r = np.random.default_rng(1); W = 'alpha bravo charlie delta echo foxtrot'.split()
        for i in range(4):
            x = np.zeros(int(2.6 * 24000)); ws = []
            for k, w in enumerate(W):
                a = .1 + k * .4; ws.append([w + str(i), round(a, 3), round(a + .35, 3)])
                if (i, k) not in quiet:
                    x[int(a * 24000):int(a * 24000) + 8400] = r.standard_normal(8400) * 5000
            sid = f's{i + 1:02d}'; voice._write(p / 'audio' / f'{sid}.wav', x.astype(np.int16).tobytes(), 24000); shots.append({'id': sid, 'line': ' '.join(w[0] for w in ws), 'scene': {'type': ('title', 'words', 'year', 'object')[i], 'title': 'x'}}); words[sid] = {'wav': f'{sid}.wav', 'dur': 2.6, 'words': ws, 'gap': 0}
            tl.append({'id': sid, 'start': at, 'dur': 2.7, 'lead': 0.0, 'wav': f'{sid}.wav', 'words': ws}); at += 2.7
        util.write_json(p / 'storyboard.json', {'title': 'T', 'engine': 'scenes', 'format': 'history', 'language': 'en', 'shots': shots}); util.write_json(p / 'timeline.json', {'fps': 30, 'duration': round(at, 2), 'shots': tl}); util.write_json(p / 'words.json', words); return p

    def test_a_subtitle_without_voice_is_found(self):
        from vstudio import doctor
        with tempfile.TemporaryDirectory() as d:
            p = self.film(d, {(1, 2), (1, 3), (1, 4)}); got = doctor.subtitles(p, util.read_json(p / 'storyboard.json'), util.read_json(p / 'timeline.json')); self.assertEqual([x[:2] for x in got if x[0] == 'silent'], [('silent', 's02')]); self.assertIn('charlie1', got[0][2])
        with tempfile.TemporaryDirectory() as d:
            p = self.film(d); self.assertEqual(doctor.subtitles(p, util.read_json(p / 'storyboard.json'), util.read_json(p / 'timeline.json')), [])

    def test_voice_and_subtitles_are_compared_word_by_word(self):
        from vstudio import doctor, voice_sync
        with tempfile.TemporaryDirectory() as d:
            p = self.film(d); sb, tl = util.read_json(p / 'storyboard.json'), util.read_json(p / 'timeline.json'); right = [[w, t['start'] + a, t['start'] + b] for t in tl['shots'] for w, a, b in t['words']]
            with mock.patch.object(doctor, 'run'):
                ask = lambda heard: (mock.patch.object(voice_sync, 'listen_long', return_value=heard))
                with ask(right):
                    self.assertEqual(doctor.listen(p, sb, tl, 'k')[0], [])
                with ask([[w, a + (3 if i < 6 else 0), b + (3 if i < 6 else 0)] for i, (w, a, b) in enumerate(right)]):                # the subtitles of the first scene run ahead
                    self.assertIn(('late', 's01'), [x[:2] for x in doctor.listen(p, sb, tl, 'k')[0]])
                twice = right[:12] + [[w, a + 2.4, b + 2.4] for w, a, b in right[6:12]] + [[w, a + 2.4, b + 2.4] for w, a, b in right[12:]]
                with ask(twice):
                    self.assertIn('extra', [x[0] for x in doctor.listen(p, sb, tl, 'k')[0]])

    def test_the_pictures_are_looked_at_before_the_film_is_joined(self):
        from vstudio import doctor, pipeline
        with tempfile.TemporaryDirectory() as d, mock.patch.dict('os.environ', {'LLM_PROVIDER': 'offline'}):
            p = self.film(d); (p / 'final_9x16.mp4').write_bytes(b'x'); sb, tl = util.read_json(p / 'storyboard.json'), util.read_json(p / 'timeline.json'); looked = []
            def look(q, sb, tl, fresh=False, files=None):
                looked.append((fresh, bool(files))); doctor.SCORE[q.name] = [6 if fresh else 4]; return [] if fresh else [('weak', 's02', 'only words')]
            with mock.patch.object(doctor, 'look', look), mock.patch.object(doctor, 'subtitles', lambda *a: []), mock.patch.object(doctor.looks, 'again', lambda sb: []), mock.patch.object(doctor, 'repair', lambda *a: True), \
                    mock.patch.object(doctor, 'find', lambda q, eyes, ears, full: ([], .9) if not eyes else self.fail('looked twice')), mock.patch.object(doctor, 'least', lambda: 4.5):
                self.assertTrue(doctor.early(p, sb, tl, {'s02': Path('x.mp4')})); r = doctor.check(p, 1, seen=True)
            self.assertEqual(looked, [(False, True), (True, False)]); self.assertEqual((r['score'], len(r['found']), r['left']), (6, 1, []))           # the old score belonged to the weak scene

    def test_it_repairs_and_looks_again(self):
        from vstudio import doctor, pipeline
        with tempfile.TemporaryDirectory() as d:
            p = self.film(d); (p / 'final_9x16.mp4').write_bytes(b'x'); built = []; answers = [([('silent', 's02', 'a b c'), ('blank', 's03', '')], .9), ([], .99)]
            def build(q, **k):
                self.assertFalse(k['check']); built.append(util.read_json(q / 'words.json')['s02'].get('bad'))
            with mock.patch.object(doctor, 'find', side_effect=lambda *a: answers.pop(0)), mock.patch.object(pipeline, 'build_video', build), mock.patch.dict('os.environ', {'LLM_PROVIDER': 'offline'}):
                r = doctor.check(p, 1)
            self.assertEqual(built, [True]); self.assertEqual(r['left'], []); self.assertEqual(len(r['found']), 2); self.assertIn('Scene 2', r['found'][0]); self.assertEqual(doctor.about(p)['heard'], 99); self.assertEqual(util.read_json(p / 'words.json')['s01'].get('bad'), None)
            with mock.patch.object(doctor, 'find', return_value=([('late', 's01', '+2 s')], .9)), mock.patch.object(pipeline, 'build_video', build):
                self.assertEqual(len(doctor.check(p, 1)['left']), 1)
            from vstudio import publish
            util.write_json(p / 'final.json', {'ok': True}); self.assertTrue([1 for b, t in publish.checks(p) if b and 'could not repair' in t])      # and full auto leaves it alone
            self.assertEqual(doctor.texts([('repeat', 's02', ''), ('repeat', 's03', ''), ('blank', 's01', '')]), ['Scene 1: an empty picture', '2 scenes use an animation that was already shown'])                                    # honest when it could not be repaired


class PlainErrors(unittest.TestCase):
    def test_nobody_sees_a_command_line(self):
        from vstudio import jobs
        for raw in ("ffmpeg failed: [out#0/mp4 @ 000001] Error\nConversion failed!", "renderer crashed: at boot TimeoutError Node.js v24.18.0", "'NoneType' object has no attribute 'get'", 'exit code 3221225786', 'x' * 400, ''):
            self.assertEqual(jobs.plain(raw), jobs.SORRY, raw)
        self.assertIn('internet', jobs.plain('<urlopen error [Errno 11001] getaddrinfo failed>')); self.assertIn('disk', jobs.plain('OSError: [Errno 28] No space left on device')); self.assertIn('limit', jobs.plain('gemini 429 RESOURCE_EXHAUSTED'))
        self.assertEqual(jobs.plain('the script is too short: write at least three sentences'), 'The script is too short: write at least three sentences')

    def test_a_hiccup_is_tried_again_and_a_closed_app_goes_on(self):
        from vstudio import jobs
        class P:
            pid = 1
            def __init__(s, out, code): s.stdout = iter(out); s.code = code
            def wait(s): return s.code
            def poll(s): return s.code
        bad = lambda kind: P([json.dumps({'level': 'error', 'msg': 'ffmpeg failed: x', 'kind': kind}) + '\n'], 1)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'DATA', Path(d)):
            jobs.init(); a = jobs.add('build', ['build', 'x'], 'x'); b = jobs.add('build', ['build', 'y'], 'y'); c = jobs.add('trending', ['trending'])
            with mock.patch.object(jobs.subprocess, 'Popen', side_effect=lambda *k, **z: bad('RuntimeError')):
                jobs._run(jobs.get(a)); self.assertEqual(jobs.get(a)['status'], 'queued'); jobs._run(jobs.get(a)); self.assertEqual((jobs.get(a)['status'], jobs.get(a)['error']), ('failed', jobs.SORRY))
            with mock.patch.object(jobs.subprocess, 'Popen', side_effect=lambda *k, **z: bad('ValueError')):
                jobs._run(jobs.get(b)); self.assertEqual(jobs.get(b)['status'], 'failed')                         # something only the user can change
            jobs._exec("UPDATE jobs SET status='running', again=0 WHERE id IN (?,?)", (b, c)); jobs.init(); self.assertEqual((jobs.get(b)['status'], jobs.get(c)['status']), ('queued', 'failed'))


class Colours(unittest.TestCase):
    def test_no_theme_is_pink_blue_or_purple(self):
        """the user's taste: warm, green and neutral themes only."""
        import colorsys
        def walk(x):
            for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()):
                yield from walk(v)
            if isinstance(x, str) and re.fullmatch('#[0-9a-fA-F]{6}', x):
                yield x, .07
            elif isinstance(x, str) and re.match(r'(rgba?\()?\d+, ?\d+, ?\d+', x):                                    # veils, halos and chips: a hint of pink is already visible there
                yield '#' + ''.join(f'{int(n):02x}' for n in re.findall(r'\d+', x)[:3]), .035
        for k, look in util.read_json(paths.ENGINE / 'looks.json').items():
            for c, much in walk(look):
                r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)); h = colorsys.rgb_to_hls(r, g, b)[0] * 360
                if c in (look.get('pal') or []) and max(r, g, b) - min(r, g, b) > .1:
                    self.assertGreaterEqual(h, 20, f'{k}: {c} turns pink where it is mixed with white')
                self.assertFalse(max(r, g, b) - min(r, g, b) > much and 178 <= h <= 347, f'{k}: {c}')


class EveryLook(unittest.TestCase):
    def test_a_longer_video_is_not_one_colour_from_start_to_end(self):
        from vstudio import looks
        import random
        sb = {'shots': [{'id': f's{i}'} for i in range(31)]}; go = lambda m: looks.sections(sb, {'medium': m, 'layout': 'tilt', 'motion': 'creep'}, ['full', 'split', 'low'], ['punch', 'glide'], ['ember'], 'film', lambda: 'plain')
        self.assertEqual([x.get('medium') for x in go('duotone')], [None, 'film', None]); self.assertFalse(any(x.get('medium') for x in go('film') + go('ink')))

    def test_body_scenes_do_not_need_the_colours_of_a_body_look(self):
        looks_ = util.read_json(paths.ENGINE / 'looks.json').values(); self.assertTrue([1 for l in looks_ if not l.get('body')])          # so nothing may read them without asking
        for f in (paths.ENGINE / 'kit').glob('*.js'):
            self.assertNotRegex(f.read_text(encoding='utf-8'), r'look\??\.body\.', f.name)


class WholeWords(unittest.TestCase):
    def test_the_camera_never_cuts_words_off(self):
        """small windows and a camera that comes closer: the view is widened until every word on a card, a note or a calendar is whole."""
        from vstudio import render, styles
        st = styles.load('body-diagnosis'); look = util.read_json(paths.ENGINE / 'looks.json')['royal']; words = [[w, .2 + i * .25, .42 + i * .25] for i, w in enumerate('these words are spoken here right now by a voice'.split())]
        S = [{'type': 'document', 'kicker': 'Lab notes', 'title': 'A mould juice that killed bacteria, named penicillin', 'v': 'telegram'}, {'type': 'list', 'kicker': 'Rules', 'title': 'Three reasons', 'items': [{'label': x} for x in ('Cheap oil', 'Bad roads', 'No insurance')]}, {'type': 'choice', 'kicker': 'Her choice', 'top_label': 'Stay silent', 'bottom_label': 'Tell the truth', 'mark': 'bottom'}, {'type': 'list', 'title': 'Four rules', 'items': [{'label': x} for x in ('Pay early', 'Never borrow', 'Keep proof', 'Ask twice')], 'v': 'tower'}]
        shots = [{'id': f's{i:02}', 'scene': s, 'dur': 4, 'words': words, 'caption_mode': 'chunks', 'hook': None, 'highlight': [], 'caption_y': None, 'transition': 'cut', 'actions': [], 'hud': [], 'set': {}, 'blocking': [], 'camera': {}, 'custom_props': [], 'held_props': [], 'lighting': 'day', 'visual': '', 'line': 'words', 'media_query': ''} for i, s in enumerate(S, 1)]
        for wide, layout, motion in ((False, 'tilt', 'creep'), (True, 'split', 'punch')):
            with tempfile.TemporaryDirectory(prefix='vs_t_') as d:
                data = {'wide': wide, 'fps': 30, 'seed': 7, 'cast': [], 'geo': None, 'images': {}, 'focus': {}, 'tone': {}, 'scripts': [], 'style': {k: st[k] for k in ('id', 'name', 'dimension', 'look', 'palette', 'captions')} | {'format': 'history', 'art': look, 'dir': {'medium': 'film', 'layout': layout, 'motion': motion, 'caption': 'line'}}, 'shots': shots}
                seen = [ev for ev in render._node(Path(d), data, {'mode': 'snap', 'out': d, 'shots': [{'id': s['id'], 'frames': [70, 117]} for s in shots], 'workers': 1}, 90) if ev['ev'] == 'snap']
            self.assertEqual(len(seen), len(shots)); self.assertEqual([(ev['id'], i['msg']) for ev in seen for r in ev['results'] for i in r['issues']], [], layout)


class StudioSound(unittest.TestCase):
    """the voice is clear, even and always above the music."""
    def setUp(self):
        sys.path.insert(0, str(paths.V2 / 'vstudio'))
        import master, numpy as np
        self.m, self.np = master, np; r = np.random.default_rng(3); t = np.arange(48000 * 2) / 48000
        syll = np.clip(np.sin(2 * np.pi * 3 * t), 0, 1); self.clip = lambda g, s=0: g * syll * (sum(np.sin(2 * np.pi * 130 * k * t) / k for k in range(1, 30)) + s * np.diff(r.standard_normal(len(t) + 1)))

    def test_lines_get_the_same_level_and_keep_their_length(self):
        clips = [self.clip(.05, .2), self.clip(.02, .2), self.clip(.09, .2)]; out = self.m.narration(clips); self.assertEqual([len(c) for c in out], [len(c) for c in clips])
        L = [self.m.level(c) for c in out]; self.assertLess(max(L) - min(L), 5); self.assertAlmostEqual(self.m.level(self.np.concatenate(out)), self.m.LOUD, delta=1); self.assertLess(max(abs(c).max() for c in out), .72)
        self.assertEqual(self.m.narration([self.np.zeros(9000), self.np.zeros(0)])[1].size, 0)

    def test_sharp_sounds_are_tamed(self):
        x = self.clip(.05, .8); y = self.np.concatenate(self.m.narration([x, x])); self.assertLess(self.m.tone(y)[-1], self.m.tone(x)[-1] - 4)

    def test_music_stays_under_the_words(self):
        np = self.np; v = np.concatenate([self.clip(.05), np.zeros(48000 * 3), self.clip(.05)]); v = np.concatenate(self.m.narration([v])); mus = np.random.default_rng(5).standard_normal(len(v)) * .1
        g = self.m.bed(v, mus); out = mus * np.interp(np.arange(len(v)) / 480, np.arange(len(g)), g); talk, rest = self.m.level(out[24000:72000]), self.m.level(out[48000 * 3:48000 * 4])
        self.assertAlmostEqual(talk - self.m.LOUD, self.m.UNDER, delta=1.5); self.assertAlmostEqual(rest - self.m.LOUD, self.m.FREE, delta=1.5)

    def test_the_limiter_holds(self):
        x = self.np.random.default_rng(6).standard_normal((48000, 2)); self.assertLessEqual(abs(self.m.limit(x, .8)).max(), .8 + 1e-9)


class LongFilms(unittest.TestCase):
    def test_an_upright_film_always_stays_a_short(self):
        from vstudio import voice
        k = voice.fit(209.4, {'length': 180}, 40)[0]; self.assertLess(209.4 / k + voice.EDGES, 178.5); self.assertEqual(voice.fit(68, {'length': 60}, 9)[0], 1.06); self.assertEqual(voice.fit(700, {'length': 480, 'wide': True}, 40)[0], 1.06)

    def test_a_used_up_voice_is_not_asked_again(self):
        import io, urllib.error
        from vstudio import voice_gemini as g
        asked = []
        def no(model, *a):
            asked.append(model); raise urllib.error.HTTPError('u', 429, 'x', {}, io.BytesIO(b'{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier", "retryDelay": "7200s"}'))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, 'LIMIT', Path(d) / 'l.json'), mock.patch.object(g, '_request', no):
            for _ in range(2):
                with self.assertRaises(g.DailyLimit):
                    g.speak('one two', Path(d) / 'a.wav', 'Kore', '', 'key')
            self.assertEqual(asked, g.readers()); self.assertAlmostEqual(g.resets() - time.time(), 7290, delta=5)
            with self.assertRaises(g.DailyLimit):
                g.speak('one two', Path(d) / 'a.wav', 'Kore', '', 'another key')
            self.assertEqual(len(asked), 2 * len(g.readers()))

    def test_the_voice_of_this_pc_only_reads_when_the_user_wants_it(self):
        from vstudio import auto, config, home_voice, voice, voice_gemini as g
        self.addCleanup(g.allow_spare, None); r = mock.patch.object(home_voice, 'ready', return_value=True); r.start(); self.addCleanup(r.stop); on = {**auto.DEFAULT, 'narrator': 'both'}; asked = []
        with mock.patch.object(auto, 'settings', lambda: auto.DEFAULT):
            self.assertNotIn(g.HOME, g.readers()); self.assertEqual(len(g.readers()), 3); g.allow_spare(True); self.assertIn(g.HOME, g.readers())
        with mock.patch.object(auto, 'settings', lambda: on):
            g.allow_spare(None); self.assertIn(g.HOME, g.readers()); g.allow_spare(False); self.assertNotIn(g.HOME, g.readers()); g.allow_spare(None)
        def take(texts, lines, wav, *a, **k):
            asked.append(g.readers()); voice._write(wav, bytes(48000 * 4), 24000); return [[w, i * .3, i * .3 + .2] for i, w in enumerate(' '.join(lines).split())], 'heard', g.HOME if len(asked) == 1 else g.MODELS[0]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(voice, '_gemini', take), mock.patch.object(auto, 'settings', lambda: auto.DEFAULT), mock.patch.object(config, 'load', return_value={'GEMINI_API_KEY': 'k'}):
            p = Path(d); sb = {'format': 'history', 'language': 'en', 'shots': [{'id': 's01', 'line': 'He cut the mountain alone.'}, {'id': 's02', 'line': 'Nobody helped him.'}]}; go = lambda **r: (util.write_json(p / 'request.json', {'length': 30, **r}), voice.synth(p, sb, 'gemini:auto'))
            go(spare_voice=True); self.assertIn(g.HOME, asked[0]); go(); self.assertEqual(len(asked), 1); self.assertTrue(voice.about(p)['better'])       # it stays as it is until the user asks
            go(best_voice=True); self.assertEqual(len(asked), 2); self.assertNotIn(g.HOME, asked[1]); go(best_voice=True); self.assertEqual(len(asked), 2); self.assertFalse(voice.about(p)['better'])
            go(); asked.clear(); util.write_json(p / 'request.json', {'length': 30}); voice.synth(p, sb, 'home:M4'); self.assertEqual(asked, [[g.HOME]])          # chosen: Google is not asked at all
        with tempfile.TemporaryDirectory() as d, mock.patch.object(home_voice, 'speak', lambda text, wav, who='', **k: voice._write(wav, bytes(48000), 24000)), mock.patch.object(g, 'LIMIT', Path(d) / 'l.json'):
            g.allow_spare('only'); self.assertEqual(g.record(['A line.'], Path(d) / 'a.wav', 'Algenib', '', ''), g.HOME); self.assertEqual(g.resets(), 0)
        self.assertEqual(home_voice.tidy('કેમ છો?'), unicodedata.normalize('NFKD', 'केम छो?')); self.assertTrue(all(len(x) < 320 for x in home_voice.pieces('यह एक लंबी कहानी है, ' * 60)))

    def test_chirp_reads_only_as_the_user_wants_and_never_past_the_free_amount(self):
        import base64, io, urllib.error, wave
        from vstudio import auto, chirp, config, voice, voice_gemini as g
        keys = {'GEMINI_API_KEY': 'gemini-key-000000000000', 'GOOGLE_TTS_KEY': ''}; sent, wrong = [], []; b = io.BytesIO()
        with wave.open(b, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(bytes(4800))

        class Answer(io.BytesIO):
            pass
        def net(req, timeout=0):
            self.assertNotIn(keys['GOOGLE_TTS_KEY'], req.full_url); d = json.loads(req.data); sent.append(d); self.assertLessEqual(len(d['input']['text'].encode()), 5000)
            if wrong:
                raise urllib.error.HTTPError('u', 403, 'x', {}, io.BytesIO(json.dumps({'error': {'message': 'no', 'details': [{'reason': wrong[0]}]}}).encode()))
            return Answer(json.dumps({'audioContent': base64.b64encode(b.getvalue()).decode()}).encode())
        with tempfile.TemporaryDirectory() as t, mock.patch.object(chirp, 'FILE', Path(t) / 'c.json'), mock.patch.object(chirp, 'USE', Path(t) / 'u.json'), mock.patch.object(g, 'LIMIT', Path(t) / 'l.json'), mock.patch.object(config, 'load', lambda: dict(keys)), \
                mock.patch.object(config, 'save', keys.update), mock.patch.object(auto, 'settings', lambda: auto.DEFAULT), mock.patch.object(chirp.urllib.request, 'urlopen', net), mock.patch.object(g, 'log', lambda *a, **k: None):
            best = g.readers(); self.assertNotIn(g.CHIRP, best)
            with self.assertRaises(ValueError):
                chirp.save({'on': True})                                                             # no key yet
            with self.assertRaises(ValueError):
                chirp.set_key('gemini-key-000000000000')                                             # the free Gemini key must not get billing
            chirp.set_key('cloud-key-00000000000000'); self.assertNotIn(g.CHIRP, g.readers()); chirp.save({'on': True}); self.assertEqual(g.readers(), [*best, g.CHIRP])
            chirp.save({'when': 'first'}); self.assertEqual(g.readers()[0], g.CHIRP); chirp.save({'when': 'only'}); self.assertEqual(g.readers(), [g.CHIRP]); chirp.save({'when': 'nonsense', 'limit': 5_000_000}); self.assertEqual((chirp.settings()['when'], chirp.settings()['limit']), ('only', chirp.MOST))
            f = Path(t) / 'a.wav'; self.assertEqual(g.speak('यह एक वाक्य है।', f, 'Charon', 's', 'k'), g.CHIRP); self.assertEqual(sent[0]['voice'], {'languageCode': 'hi-IN', 'name': 'hi-IN-Chirp3-HD-Charon'}); self.assertEqual(chirp.card()['letters'], 15)
            chirp.save({'voice': 'Kore', 'accent': 'en-IN'}); g.speak('Hello there.', f, 'Charon', 's', 'k'); self.assertEqual(sent[-1]['voice']['name'], 'en-IN-Chirp3-HD-Kore'); self.assertEqual(chirp.place('ગુજરાતી'), 'gu-IN')
            chirp.save({'when': 'backup'}); util.write_json(g.LIMIT, {**{m: time.time() + 9999 for m in best}, 'k': util.sha('k')[:8]}); self.assertEqual(g.resets(), 0); self.assertEqual(g.speak('One two.', f, 'Charon', 's', 'k'), g.CHIRP)       # no waiting any more
            n = len(sent); wrong.append('BILLING_DISABLED')
            with self.assertRaises(g.DailyLimit):
                g.speak('One two.', f, 'Charon', 's', 'k')
            self.assertIn('billing', chirp.card()['problem']); self.assertFalse(chirp.ready()); self.assertGreater(g.resets(), 0); wrong.clear(); chirp.save({}); self.assertTrue(chirp.ready())
            used = chirp.card()['letters']; chirp.save({'limit': 10_000}); n = len(sent)
            with self.assertRaises(chirp.Trouble):
                chirp.synth('word ' * 2100, 'Charon')
            self.assertLessEqual(chirp.card()['letters'], 10_000); chirp._count(10_000 - chirp.card()['letters']); n = len(sent); self.assertFalse(chirp.ready()); self.assertGreater(chirp.back(), time.time())
            with self.assertRaises(chirp.Trouble):
                chirp.synth('One more.', 'Charon')
            self.assertEqual(len(sent), n); chirp.set_key(''); self.assertFalse(chirp.on()); self.assertEqual(g.readers(), best)

    def test_only_narrator_models_read_a_video(self):
        """the conversation models ("live") sounded flat and skipped words: they are never asked, and a take of theirs is recorded again."""
        from vstudio import voice_gemini as g, voice
        self.assertFalse([m for m in g.MODELS if 'live' in m or 'native-audio' in m]); self.assertFalse(hasattr(g, 'LIVE'))
        self.assertTrue(voice.plain({'_model': 'gemini-3.8-live'})); self.assertTrue(voice.plain({'_model': 'gemini-2.5-flash-native-audio-latest'})); self.assertFalse(voice.plain({'_model': 'gemini-3.8-flash-tts'})); self.assertFalse(voice.plain({}))

    def test_a_voice_is_never_dragged(self):
        from vstudio import voice
        for total, want in ((150, 180), (160, 180), (45, 60), (400, 480)):
            k, gap = voice.fit(total, {'length': want, 'wide': want > 200}, 30); self.assertGreaterEqual(k, .98); self.assertLessEqual(gap, .2)

    def test_long_silences_inside_a_take_become_short(self):
        import numpy as np
        from vstudio import voice_sync
        sr = 24000; r = np.random.default_rng(1); word = lambda: (r.standard_normal(int(.4 * sr)) * 5000).astype(np.int16); quiet = lambda s: np.zeros(int(s * sr), np.int16)
        pcm = np.concatenate([word(), quiet(.1), word(), quiet(1.6), word(), quiet(.3), word(), quiet(.9), word()]); starts = [0, .5, 2.5, 3.2, 4.5]; heard = [[c, a, a + .4] for c, a in zip('abcde', starts)]
        H, out = voice_sync.tighten(heard, pcm.tobytes(), sr); self.assertAlmostEqual(len(out) / 2 / sr, len(pcm) / sr - 1.05 - .35, delta=.06)
        self.assertAlmostEqual(H[2][1], 2.5 - 1.05, delta=.04); self.assertAlmostEqual(H[4][1], 4.5 - 1.4, delta=.06); e, floor = voice_sync.energy(out, sr)
        for w in H:                                                             # every word still lies on its own sound
            self.assertGreater(e[int((w[1] + .2) / .02)], floor)
        same, p = voice_sync.tighten(heard[:2], pcm[:sr].tobytes(), sr); self.assertEqual((same, p), (heard[:2], pcm[:sr].tobytes()))

    def test_what_becomes_a_wide_film(self):
        from unittest import mock
        from vstudio import pipeline, story
        with tempfile.TemporaryDirectory() as d, mock.patch.object(paths, 'OUTPUT', Path(d)):
            r = lambda **k: util.read_json(pipeline.new({'idea': 'The man who sold a tower', 'format': 'history', 'language': 'en', **k}) / 'request.json')
            self.assertEqual([(r(length=n)['length'], r(length=n).get('wide')) for n in (45, 180, 300, 480, 9999)], [(45, None), (180, None), (300, True), (480, True), (600, True)])
            own = r(script=' '.join(['He walked into the hotel and told them a story.'] * 80)); self.assertTrue(own['wide']); self.assertGreater(own['length'], 200)
            self.assertIsNone(r(script=' '.join(['He walked into the hotel and told them a story.'] * 20)).get('wide'))
            with self.assertRaises(ValueError):
                r(script=' '.join(['He walked into the hotel and told them a story.'] * 300))
        lo, hi = story.target({'length': 480, 'language': 'hinglish', 'wide': True}, 'history'); self.assertGreater(lo, 1000); self.assertGreaterEqual(story.TOP_LONG, 190)

    def test_chapters_follow_their_lines(self):
        from vstudio import looks
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); util.write_json(p / 'request.json', {'style': 'history-doc', 'language': 'en', 'wide': True})
            sb = schema.normalize({'title': 'T', 'engine': 'scenes', 'format': 'history', 'wide': True, 'chapters': [{'title': 'One', 'shot': 0}, {'title': 'Two', 'shot': 3}], 'shots': [{'line': f'Line number {i}', 'scene': {'type': 'title', 'title': 'x'}} for i in range(6)]}, 'history-doc', 'en'); looks.assign(sb, []); util.write_json(p / 'storyboard.json', sb)
            new = {**sb, 'shots': [sb['shots'][0], *sb['shots'][2:]]}; new.pop('wide'); got = server.save_storyboard(p, new); self.assertTrue(got['wide']); self.assertEqual([(c['title'], c['shot']) for c in got['chapters']], [('One', 0), ('Two', 2)]); self.assertEqual(got['art'], sb['art'])

    def test_a_long_film_may_have_many_scenes(self):
        self.assertEqual(len(schema.normalize({'title': 'T', 'shots': [{'line': f'Line {i}', 'scene': {'type': 'title', 'title': 'x'}} for i in range(190)]}, 'history-doc', 'en')['shots']), 190)

    def test_the_mix_of_a_long_film(self):
        from vstudio import music
        a, b, c = music.play('epic', 8, 1), music.play('epic', 8, 2), music.play('epic', 8, 1); self.assertEqual(len(a), len(b)); self.assertGreater(float(abs(a - b).mean()), .02); self.assertEqual(float(abs(a - c).max()), 0)      # the title is the seed: another video, another tune
        self.assertEqual(set(music.MOODS), set(schema.MOODS)); self.assertEqual({m for v in music.NEXT.values() for m in v} - set(music.MOODS), set()); x = music.film('tense', [0, 6, 12], 18, 3)
        self.assertEqual(len(x), 18 * music.SR); self.assertTrue(all(float(abs(x[int(t * music.SR):int((t + 2) * music.SR)]).max()) > .1 for t in (2, 8, 14))); self.assertLess(float(abs(x).max()), 1.6)



class NewTopics(unittest.TestCase):
    def setUp(self):
        from vstudio import trending
        self.T = trending; self.d = Path(tempfile.mkdtemp()); (self.d / 'o').mkdir(); self.addCleanup(shutil.rmtree, self.d, True)
        for p in (mock.patch.object(trending, 'TOPICS', self.d / 'topics.json'), mock.patch.object(trending, 'STOCK', self.d / 'ideas.json'), mock.patch.object(paths, 'OUTPUT', self.d / 'o'), mock.patch.object(paths, 'DATA', self.d), mock.patch.object(trending, 'signals', dict)):
            p.start(); self.addCleanup(p.stop)

    def made(self, name, **sb):
        write_json(self.d / 'o' / name / 'storyboard.json', {'title': 'x', 'shots': [{'id': 's01'}], **sb}); write_json(self.d / 'o' / name / 'request.json', {'idea': sb.get('title', 'x')})

    def test_other_ideas_never_come_twice(self):
        for fmt in ('history', 'body'):
            seen = [i['idea'] for i in self.T.ideas(fmt)['ideas']]; self.assertEqual(seen, [i['idea'] for i in self.T.ideas(fmt)['ideas']])      # only the button changes them
            for _ in range(6):
                L = [i['idea'] for i in self.T.ideas(fmt, more=True)['ideas']]; self.assertFalse(set(L) & set(seen)); seen += L

    def test_the_store_is_filled_and_used_up(self):
        kinds = self.T.formats.PRO; words = 'amber basalt cedar dune ember fjord garnet harbor iris jade kelp lagoon maple nectar onyx pearl quartz reef saffron tulip umber velvet willow xenon yarrow zinc'.split()
        reply = {'ideas': [{'idea': f'Why {words[n % 26]}{words[n // 26]} met {words[(n * 7 + 3) % 26]}{n}', 'subject': f'{words[n % 26]} {words[n // 26 + 9]}', 'format': k, 'why': 'news'} for j, k in enumerate(kinds) for n in range(j * 8, j * 8 + 8)]}; asked = []
        def ai(prompt, check, **kw):
            asked.append(prompt); return check(reply)
        with mock.patch.object(self.T.llm, 'complete_json', ai):
            self.assertTrue(self.T.ideas('history')['low']); self.assertGreater(self.T.fill('history'), 40)
        a = self.T.ideas('history'); self.assertEqual(len(a['ideas']), 8); self.assertEqual({i['format'] for i in a['ideas']}, {'history'}); self.assertEqual(len(asked), 1)
        self.made('v1', title='Another', sources=[a['ideas'][0]['subject']]); self.assertNotIn(a['ideas'][0]['idea'], [i['idea'] for i in self.T.ideas('history')['ideas']])

    def test_a_made_topic_stays_away_even_when_its_video_is_deleted(self):
        self.made('v1', title='Kohinoor Ka Shraap', sources=['Koh-i-Noor'], hashtags=['#Kohinoor']); self.T.subjects(); shutil.rmtree(self.d / 'o' / 'v1')
        self.assertTrue(self.T.taken({'idea': 'How the Kohinoor left India'}, [])); self.assertTrue(self.T.taken({'idea': 'The diamond every king lost', 'subject': 'Koh-i-Noor'}, [])); self.assertFalse(self.T.taken({'idea': 'Why the Hope Diamond is blue', 'subject': 'Hope Diamond'}, []))


class RealClips(unittest.TestCase):
    def film(self):
        return schema.normalize({'title': 'Trains', 'engine': 'scenes', 'format': 'history', 'shots': [{'line': f'Sentence number {i} about trains.', 'scene': {'type': 'words', 'title': 'x'}} for i in range(12)]})

    def test_a_clip_replaces_its_scene_and_names_its_source(self):
        from vstudio import clips
        sb = self.film(); d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True); W = [{'id': 's04', 'label': 'Old train', 'source': 'nasa', 'article': 'Train', 'things': 'trains', 'find': 'train'}, {'id': 's07', 'label': 'Bad', 'source': 'nasa', 'article': 'Train', 'things': 'trains', 'find': 'bad'}]
        def cand(w):
            return [{'url': 'u' + w['id'], 'small': 'x', 'secs': 20, 'title': w['find'], 'about': '', 'credit': 'Train film - Somebody, CC BY 4.0, https://x'}]
        def strip(c, out):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=gray:s=1200x170', '-frames:v', '1', str(out)], check=True); return [1, 2, 3, 4]
        def cut(c, t, out):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=320x240:r=24:d=3', str(out)], check=True); return True
        with mock.patch.object(clips, 'wishes', lambda *a: W), mock.patch.object(clips, 'nasa', cand), mock.patch.object(clips, 'commons', lambda L: {}), mock.patch.object(clips, '_strip', strip), mock.patch.object(clips, '_cut', cut), \
             mock.patch.object(clips.llm, 'complete_json', lambda *a, **k: {'1': {'shows': 'a steam train', 'moment': 2, 'fit': 9, 'bad': False}, '2': {'shows': 'an animation of a train', 'moment': 1, 'fit': 9, 'bad': False}}):
            self.assertEqual(clips.fetch(d, sb), ['s04'])
        s = next(s for s in sb['shots'] if s['id'] == 's04'); self.assertEqual((s['scene']['type'], s['scene']['title']), ('clip', 'Old train')); man = json.loads((d / 'media' / 'manifest.json').read_text(encoding='utf-8')); self.assertIn('CC BY', man['s04']['credit']); self.assertNotIn('s07', man)
        tl = {'shots': [{'id': s['id'], 'dur': 2.0} for s in sb['shots']]}; got = clips.frames(d, sb, tl, man); self.assertGreaterEqual(got['s04']['n'], 48); clips.tidy(d); self.assertFalse((d / 'media' / 'frames_s04').exists()); self.assertTrue((d / 'media' / 's04.mp4').exists())

    def test_playlists_of_wikimedia_are_not_films_and_a_long_film_serves_three_times(self):
        from vstudio import clips
        page = lambda secs: {'query': {'pages': {'1': {'title': 'File:Bridge falls.ogv', 'videoinfo': [{'url': 'https://u/Bridge.ogv', 'duration': secs, 'width': 640, 'height': 480, 'extmetadata': {'LicenseShortName': {'value': 'Public domain'}},
            'derivatives': [{'src': 'https://u/a.480p.vp9.m3u8', 'height': 480}, {'src': 'https://u/a.360p.vp9.webm', 'height': 360}, {'src': 'https://u/a.144p.mjpeg.mov', 'height': 144}]}]}}}}
        with mock.patch.object(clips, '_ask', lambda *a, **k: page(149.9)):
            c = clips._commons(['File:Bridge falls.ogv'])[0]
        self.assertTrue(c['url'].endswith('.webm')); sb = self.film(); seen = []; W = [{'id': i, 'label': 'x', 'source': 'commons', 'article': 'B', 'things': 'b', 'find': 'bridge'} for i in ('s02', 's04', 's06', 's08')]; d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        def strip(c, out):
            seen.append(c['turn']); raise RuntimeError('enough')
        with mock.patch.object(clips, 'wishes', lambda *a: W), mock.patch.object(clips, 'commons', lambda L: {w['id']: [dict(c)] for w in L}), mock.patch.object(clips, '_strip', strip):
            self.assertEqual(clips.fetch(d, sb), [])
        self.assertEqual(sorted(seen), [0, 1, 2])

    def test_only_moving_pieces_without_a_cut_are_taken(self):
        from vstudio import clips
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        def film(name, *src):
            f = d / name; subprocess.run(['ffmpeg', '-v', 'error', '-y', *[x for s in src for x in ('-f', 'lavfi', '-i', s)], '-filter_complex', ''.join(f'[{i}]' for i in range(len(src))) + f'concat=n={len(src)}', '-pix_fmt', 'yuv420p', str(f)], check=True); return {'file': f, 'url': 'x'}
        still = film('still.mp4', 'color=gray:s=320x240:r=24:d=10'); two = film('two.mp4', 'testsrc=s=320x240:r=24:d=5', 'mandelbrot=s=320x240:r=24,trim=duration=6')
        self.assertFalse(clips._cut(still, 5, d / 'a.mp4')); self.assertFalse((d / 'a.mp4').exists()); self.assertTrue(clips._cut(two, 3, d / 'b.mp4')); self.assertLess(clips._length(d / 'b.mp4'), 5.1)

    def test_nothing_happens_when_the_archives_fail_or_it_is_off(self):
        from vstudio import clips
        sb = self.film(); before = json.dumps(sb); d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        with mock.patch.object(clips.llm, 'complete_json', side_effect=llm.LLMError('off')):
            self.assertEqual(clips.fetch(d, sb), [])
        self.assertEqual(json.dumps(sb), before)
        from vstudio import auto
        self.assertIs(auto.DEFAULT['clips'], False)


class BeginningAndEnd(unittest.TestCase):
    def film(self, n=60, wide=True, lang='hinglish', last='Aur pahaad haar gaya.'):
        L = [f'Yeh baat number {i} hai aur aage badhti hai.' for i in range(n - 1)] + [last]
        sb = schema.normalize({'title': 'Pahaad', 'engine': 'scenes', 'format': 'history', 'wide': wide, 'shots': [{'line': l, 'scene': {'type': 'words', 'title': 'x'}} for l in L], **({'chapters': [{'title': 'A', 'shot': 0}, {'title': 'B', 'shot': 20}]} if wide else {})}, language=lang); return sb

    def add(self, sb, name='Katha Scope', **auto):
        from vstudio import cta, ends
        with mock.patch.object(cta, 'channel', return_value=(name, None)), mock.patch.object(cta, 'wanted', return_value={'logo': True, 'ask': True, 'ends': True, **auto}):
            return ends.add(sb if sb.get('wide') else {**sb, 'opts': {'ending': 'card', **(sb.get('opts') or {})}})        # the card at the end of a Short is a choice; test_loop.py has the other way

    def test_a_film_gets_both_and_a_short_only_the_end(self):
        from vstudio import ends
        for lang in ('en', 'hinglish', 'hi', 'gu'):
            sb = self.film(lang=lang); before = [s['line'] for s in sb['shots']]; self.add(sb); schema.validate(sb); T = [(s['scene'] or {}).get('type') for s in sb['shots']]
            at = T.index('intro'); self.assertTrue(2 <= at <= 8, at); self.assertEqual(T[-1], 'outro'); self.assertEqual([s['line'] for s in sb['shots'] if not ends.is_card(s)], before); self.assertEqual(sb['chapters'][1]['shot'], 21)
            self.assertTrue(all('Katha Scope' in s['line'] and '{' not in s.get('speech', '') for s in sb['shots'] if ends.is_card(s)))
            if lang == 'hinglish':
                self.assertTrue(all('कथा स्कोप' in s['speech'] for s in sb['shots'] if ends.is_card(s)))
            n = len(sb['shots']); self.add(sb); self.assertEqual(len(sb['shots']), n)
            short = self.add(self.film(12, False, lang)); self.assertEqual([s['scene']['type'] for s in short['shots'] if ends.is_card(s)], ['outro']); self.assertLess(len(short['shots'][-1]['line'].split()), 13)

    def test_nothing_is_added_when_it_is_not_wanted(self):
        self.assertEqual(len(self.add(self.film(12, False), ends=False)['shots']), 12); self.assertEqual(len(self.add(self.film(12, False), name='')['shots']), 12)
        own = self.film(12, False, last='Channel ko subscribe karein.'); self.assertEqual(len(self.add({**own, 'own': True})['shots']), 12); self.assertEqual(len(self.add(self.film(12, False, last='Channel ko subscribe karein.'))['shots']), 13)        # only the user's own words are an outro already

    def test_the_end_stays_long_enough_and_nobody_is_asked_over_it(self):
        from vstudio import cta
        for wide, least in ((True, 10), (False, 2.4)):
            sb = self.add(self.film(60 if wide else 14, wide)); W = {s['id']: {'dur': 3.0, 'wav': 'x', 'words': [['a', 0, .5]]} for s in sb['shots']}; tl = voice.timeline(sb, W); end = tl['shots'][-1]
            self.assertGreaterEqual(end['dur'], least); self.assertAlmostEqual(tl['duration'], end['start'] + end['dur'], 2)
            for at in cta.moments(sb, tl):
                self.assertLess(at + cta.LEN, end['start']); card = [t for s, t in zip(sb['shots'], tl['shots']) if s['scene']['type'] == 'intro']
                self.assertFalse(any(t['start'] - cta.LEN < at < t['start'] + t['dur'] for t in card))

    def test_the_writer_cannot_use_them_and_edits_keep_them(self):
        from vstudio import looks, story
        self.assertFalse(set(story.library('history')) & {'intro', 'outro'}); sc, bad = story.clean_scene({'type': 'outro', 'v': 'dots', 'title': 'T', 'junk': 1}, 'history'); self.assertEqual((sc, bad), ({'type': 'outro', 'title': 'T', 'v': 'dots'}, []))
        sb = self.add(self.film(14, False)); looks.assign(sb, [], 1); self.assertIn(sb['shots'][-1]['scene']['v'], looks.variants()['outro'])
        s = sb['shots'][-1]; s['fresh'] = 'edited'; s['line'] = 'Katha Scope ko subscribe karein.'
        with mock.patch.object(llm, 'complete_json', side_effect=llm.LLMError('off')):
            story.complete(sb)
        self.assertEqual(sb['shots'][-1]['scene']['type'], 'outro')
        v = s['scene']['v']; story.other_scene(sb, s['id']); self.assertEqual(s['scene']['type'], 'outro'); self.assertNotEqual(s['scene']['v'], v)

    def test_hashtags_and_tags(self):
        from vstudio import publish
        sb = schema.normalize({'title': 'T', 'format': 'history', 'hashtags': ['#Dashrath Manjhi', 'IndianHistory', 'x'], 'ask': 'Aap kya karte?', 'tags': ['Dashrath Manjhi', 'why petrol price is not decreasing in india', 'y' * 70], 'shots': [{'line': 'a b c'}] * 3}, language='hinglish')
        self.assertEqual(sb['tags'], ['Dashrath Manjhi', 'why petrol price is not decreasing in india']); H = publish.hashtags(sb, 'shorts'); self.assertEqual(H[0], '#DashrathManjhi'); self.assertIn('#IndianHistory', H); self.assertEqual(schema.normalize({'title': 'T', 'hashtags': ['#पापा का प्यार'], 'shots': [{'line': 'a b c'}] * 3})['hashtags'], ['पापाकाप्यार']); self.assertIn('#shorts', H); self.assertLessEqual(len(H), 25)


class LibrarySearch(unittest.TestCase):
    def test_search_filters_library_videos_by_title(self):
        html = (paths.WEB / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="libSearch"', html)
        self.assertIn("$('libSearch').oninput=drawLib", html)
        esc_line = re.search(r'^const esc=.*$', html, re.M).group(0)
        lib_block = html.split('// library + recents\n', 1)[1].split('\nasync function loadLib()', 1)[0]
        js = f"""
const assert = require('assert');
const els = {{ libSearch: {{ value: '' }}, lib: {{ innerHTML: '', querySelectorAll: () => [] }} }};
const $ = (id) => els[id];
{esc_line}
{lib_block}
libItems = [
  {{ id: 'p1', title: "Ramanujan's Lost Notebook", style: 'history-doc', state: 'done' }},
  {{ id: 'p2', title: 'કોઈને ના કહેવાની છૂટ', style: 'body-2d', state: 'done' }},
  {{ id: 'p3', title: 'Titanic <1912>', style: 'history-doc', state: 'ready' }},
];
const shown = (q) => {{ els.libSearch.value = q; drawLib(); return els.lib.innerHTML; }};
assert.strictEqual((shown('').match(/class="vid/g) || []).length, 3);
assert(shown('ramanujan').includes('data-p="p1"') && !shown('ramanujan').includes('data-p="p2"'));
assert(shown('  LOST  ').includes('data-p="p1"'));
assert(shown('કોઈને'.normalize('NFD')).includes('data-p="p2"') && !shown('કોઈને').includes('data-p="p1"'));
assert(shown('nope').includes('No videos match "nope".'));
libItems = [];
assert(shown('').includes('No videos yet.'));
console.log('OK');
"""
        r = subprocess.run(['node', '-e', js], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.stdout.strip(), 'OK', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
