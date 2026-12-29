"""The free AI services as one helper: keys, choosing, going on to the next one."""
import json, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake_ai import Fake
from vstudio import config, live, llm, pool, voice

OR, GQ, OL = 'sk-or-v1-' + 'a' * 40, 'gsk_' + 'b' * 40, '0123456789abcdef' * 2 + '.' + 'c' * 24


class Pool(unittest.TestCase):
    def setUp(self):
        self.f = Fake(); self.addCleanup(self.f.web.server_close); self.addCleanup(self.f.web.shutdown); d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name)
        self.cfg = {**config.DEFAULTS, 'LLM_PROVIDER': 'antigravity'}
        for x in (mock.patch.object(pool, 'FILE', self.d / 'k.json'), mock.patch.object(pool, 'STATE', self.d / 's.json'), mock.patch.object(live, 'WHERE', self.d / 'live'), mock.patch.object(pool, 'SERVICES', self.f.services(pool.SERVICES)),
                  mock.patch.object(config, 'load', lambda *a: self.cfg), mock.patch.object(llm, 'lms_exe', lambda: None), mock.patch.object(llm.shutil, 'which', lambda n: 'agy' if n == 'agy' else None), mock.patch.object(llm, '_dead', {})):
            x.start(); self.addCleanup(x.stop)
        pool.begin()

    def models(self):
        return [m for _, m, _ in self.f.asked]

    def test_a_slow_service_does_not_hold_up_small_jobs(self):
        import threading
        asked = []; go = threading.Event(); self.addCleanup(go.set)
        def one(sid, mid, *a, **k):
            asked.append(sid)
            if sid == 'nvidia':
                go.wait(20); raise RuntimeError('too slow just now')
            return 'quick'
        with mock.patch.object(pool, '_ask', one), mock.patch.object(pool, 'choice', lambda *a, **k: [('nvidia', 'big'), ('nvidia', 'other'), ('groq', 'small')]), mock.patch.object(pool.queue.Queue, 'get', lambda q, timeout=None, get=pool.queue.Queue.get: get(q, timeout=min(timeout, .4))):
            t = time.time(); self.assertEqual(pool.ask('Hi', job='trending'), 'quick'); self.assertLess(time.time() - t, 5)
        self.assertEqual(asked, ['nvidia', 'groq'])                                          # the second one from another service, and the first good answer counts
        pool.add({'key': OR}); L = pool.choice(light=True); self.assertGreater(len(L), 1); pool._late(*L[0]); self.assertEqual(len(pool.choice(light=True)), len(L) - 1); pool._late(*L[1]); pool._put(*L[0], until=0); self.assertEqual(pool.choice(light=True), []); self.assertTrue(pool.choice())      # late twice: only for big jobs, for some hours

    def test_a_key_is_checked_and_never_shown(self):
        self.assertRaises(ValueError, pool.add, {'key': 'gsk_wrong' + 'x' * 30}); self.assertRaises(ValueError, pool.add, {'key': 'AIza' + 'x' * 35}); self.assertRaises(ValueError, pool.add, {'key': 'z' * 32}); self.assertRaises(ValueError, pool.add, {'key': OR, 'service': 'groq'})
        self.assertRaises(ValueError, pool.add, {'key': '0123456789abcdef' * 2 + '.wrong' + 'c' * 24}); self.assertEqual(pool._keys(), {}); self.assertFalse(pool.ready())           # Ollama's list is open, its answer is not
        c = pool.add({'key': f' "{OR}" '}); self.assertTrue(c['ok']); pool.add({'key': GQ}); s = {x['id']: x for x in pool.card()['services']}
        self.assertEqual([m['model'] for m in s['openrouter']['models']], ['z-ai/glm-5.3:free', 'google/gemma-4-31b-it:free']); self.assertEqual((s['openrouter']['limit'], s['openrouter']['left']), (50, 40)); self.assertEqual({m['model'] for m in s['groq']['models']}, {'openai/gpt-oss-120b', 'whisper-large-v3'})
        for t in (json.dumps(pool.card()), json.dumps(live.card()), *(p.read_text(encoding='utf-8') for p in self.d.rglob('*') if p.is_file())):
            self.assertNotIn(OR, t); self.assertNotIn(GQ, t)
        self.assertNotIn('b' * 20, live.clean(f'Bearer {GQ} refused')); pool.change('groq', {'drop': True}); self.assertEqual(set(pool._keys()), {'openrouter'})

    def test_only_what_is_free_and_allowed(self):
        self.f.say = {'glm-5.4': (403, 'this model requires a subscription, upgrade for access'), 'kimi-k3': (402, 'add credits')}
        self.assertTrue(pool.add({'key': OL})['ok']); self.assertEqual(self.models(), ['glm-5.4', 'kimi-k3', 'gpt-oss:120b']); self.f.asked.clear(); pool.ask('Hi'); self.assertEqual(self.models(), ['gpt-oss:120b'])
        c = pool.add({'key': 'm' * 32, 'service': 'mistral'}); self.assertIn('switched off', c['said']); self.assertNotIn('mistral', {s for s, _ in pool.choice()}); pool.change('mistral', {'on': True}); self.assertEqual(pool.choice()[0][0], 'mistral')
        self.f.say['mistral'] = (402, 'code 2314'); c = pool.add({'key': 'm' * 32, 'service': 'mistral'}); self.assertFalse(c['ok']); self.assertIn('does not include the API', c['said'])

    def test_the_next_one_goes_on(self):
        for k in (OR, GQ):
            pool.add({'key': k})
        self.f.asked.clear(); self.f.say = {'z-ai/glm-5.3:free': (429, 'temporarily rate-limited upstream')}; self.assertEqual(pool.ask('Hi'), 'OK'); self.assertEqual(self.models(), ['z-ai/glm-5.3:free', 'openai/gpt-oss-120b'])
        self.f.asked.clear(); pool.ask('Hi'); self.assertEqual(self.models(), ['openai/gpt-oss-120b'])                                                         # the busy one is left alone for a while
        self.f.asked.clear(); pool.ask('x' * 40000); self.assertEqual(self.models(), ['google/gemma-4-31b-it:free'])                                             # too long for Groq's free plan: not even asked
        self.f.say = {'openrouter': (429, 'Rate limit exceeded: free-models-per-day')}; self.assertRaises(llm.LLMError, pool.ask, 'x' * 40000); s = {x['id']: x for x in pool.card()['services']}; self.assertEqual(s['openrouter']['state'], 'rest'); self.assertGreater(s['openrouter']['until'], time.time())
        self.f.say = {'groq': (500, 'oops')}; self.assertRaises(llm.LLMError, pool.ask, 'Hi'); self.assertFalse(pool.ready()); self.f.say = {'groq': (401, 'no')}
        L = live.card(); self.assertEqual(L['now'], []); self.assertTrue(L['last'][-1]['ok']); self.assertFalse(L['last'][0]['ok'])

    def test_pictures_go_to_a_model_that_sees(self):
        p = self.d / 'a.jpg'; p.write_bytes(b'x' * 50); pool.add({'key': OR}); pool.add({'key': GQ}); self.f.asked.clear(); self.f.say = {'openai/gpt-oss-120b': (400, 'content must be a string')}
        pool.ask('Hi', [p]); self.assertEqual(self.models(), ['google/gemma-4-31b-it:free']); pool.change('openrouter', {'on': False}); self.assertRaises(llm.LLMError, pool.ask, 'Hi', [p]); self.assertFalse(pool.ready(sees=True)); self.assertTrue(pool.ready())

    def test_a_wrong_answer_goes_to_another_model(self):
        pool.add({'key': OR}); pool.add({'key': GQ}); self.f.asked.clear(); self.f.say = {'z-ai/glm-5.3:free': 'I cannot do that', 'openai/gpt-oss-120b': '{"a": 1}'}; pool.when('first')
        self.assertEqual(llm.complete_json('Hi'), {'a': 1}); self.assertEqual(self.models(), ['z-ai/glm-5.3:free', 'openai/gpt-oss-120b'])

    def test_wrong_answers_never_end_a_job(self):
        pool.add({'key': OR}); pool.add({'key': GQ}); self.f.asked.clear(); self.f.say = {'openrouter': 'no', 'groq': 'no'}; used = []
        with mock.patch.dict(llm.PROVIDERS, {'antigravity': (lambda *a, **k: used.append(1) or '{"a": 2}', 'ANTIGRAVITY_MODEL', 'ANTIGRAVITY_MODEL')}):
            self.assertEqual(llm.complete_json('Hi', stage='ideas', repairs=0), {'a': 2}); self.assertEqual((len(self.f.asked), len(used)), (1, 1))
        with mock.patch.dict(llm.PROVIDERS, {'antigravity': (lambda *a, **k: '-', 'ANTIGRAVITY_MODEL', 'ANTIGRAVITY_MODEL')}):
            self.assertRaises(llm.LLMError, llm.complete_json, 'Hi', stage='ideas', repairs=1)

    def test_together_with_antigravity(self):
        self.assertEqual(llm.chain(), ['antigravity']); pool.add({'key': GQ}); self.assertEqual(llm.chain(), ['antigravity', 'free']); used = []
        with mock.patch.dict(llm.PROVIDERS, {'antigravity': (lambda *a, **k: used.append('agy') or 'agy', 'ANTIGRAVITY_MODEL', 'ANTIGRAVITY_MODEL')}):
            self.assertEqual(llm.complete('Hi', stage='trending'), 'OK'); self.assertEqual(llm.complete('Hi', stage='plan'), 'agy')                       # small jobs save Antigravity, stories stay with it
            pool.when('after'); self.assertEqual(llm.complete('Hi', stage='trending'), 'agy'); pool.when('first'); self.assertEqual(llm.complete('Hi', stage='plan'), 'OK')
            self.f.say = {'groq': (429, 'per day (RPD) try again in 7m12s')}; self.assertEqual(llm.complete('Hi', stage='plan'), 'agy'); self.assertEqual(live.card()['last'][0]['service'], 'Antigravity') if live.card()['last'][0]['ok'] else None

    def test_groq_listens_when_google_cannot(self):
        import wave
        pool.add({'key': GQ}); w = self.d / 'a.wav'
        with wave.open(str(w), 'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(24000); f.writeframes(b'\1\0' * 24000)
        long = 'In 1977 a big company left India because the law asked for its secret recipe and forty percent'
        with mock.patch.object(voice, '_estimate', lambda *a: 'guess'):
            self.assertEqual(voice._heard(['Hello world'], ['Hello world'], w, 'en'), ([['Hello', .1, .4], ['world', .5, .9]], 'heard'))
            self.assertEqual(voice._heard([long], [long], w, 'en'), ('guess', 'estimated'))                       # what does not fit the script is not believed


if __name__ == '__main__':
    unittest.main()
