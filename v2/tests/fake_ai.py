"""A stand-in for the free AI services, on this PC: the same addresses, headers and refusals, no internet."""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Fake:
    def __init__(self):
        self.asked, self.say, fake = [], {}, self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def out(self, code, d, **h):
                b = json.dumps(d).encode(); self.send_response(code)
                for k, v in {'Content-Type': 'application/json', 'Content-Length': str(len(b)), **{k.replace('_', '-'): v for k, v in h.items()}}.items():
                    self.send_header(k, v)
                self.end_headers(); self.wfile.write(b)

            def good(self):
                return 'wrong' not in self.headers.get('Authorization', '')

            def do_GET(self):
                sid = self.path.split('/')[1]
                if sid != 'ollama' and not self.good() and not (sid == 'openrouter' and self.path.endswith('/models')):
                    return self.out(401, {'error': {'message': 'Invalid API Key'}})
                if self.path.endswith('/key'):
                    return self.out(200, {'data': {'free_model_daily_requests': {'limit': 50, 'remaining': 41}}})
                free = {'prompt': '0', 'completion': '0'}
                self.out(200, {'data': {
                    'openrouter': [{'id': 'z-ai/glm-5.3:free', 'context_length': 1000000, 'architecture': {'input_modalities': ['text'], 'output_modalities': ['text']}, 'pricing': free}, {'id': 'google/gemma-4-31b-it:free', 'context_length': 262144, 'architecture': {'input_modalities': ['text', 'image'], 'output_modalities': ['text']}, 'pricing': free},
                                   {'id': 'z-ai/glm-5.4', 'architecture': {}, 'pricing': {'prompt': '0.001'}}, {'id': 'sneaky/model:free', 'architecture': {}, 'pricing': {'prompt': '0.5'}}],
                    'groq': [{'id': 'openai/gpt-oss-120b', 'context_window': 131072}, {'id': 'whisper-large-v3'}, {'id': 'meta-llama/llama-prompt-guard-2-22m'}],
                    'ollama': [{'id': 'glm-5.4'}, {'id': 'kimi-k3'}, {'id': 'gemma4:31b'}, {'id': 'gpt-oss:120b'}]}.get(sid, [{'id': 'mistral-large-4'}])})

            def do_POST(self):
                sid = self.path.split('/')[1]; raw = self.rfile.read(int(self.headers['Content-Length']))
                if self.path.endswith('/audio/transcriptions'):
                    fake.asked.append((sid, 'whisper', len(raw))); return self.out(200, {'words': [{'word': ' Hello', 'start': .1, 'end': .4}, {'word': 'world', 'start': .5, 'end': .9}]})
                d = json.loads(raw); mid = d['model']; fake.asked.append((sid, mid, len(raw)))
                if not self.good():
                    return self.out(401, {'error': {'message': 'unauthorized'}})
                x = fake.say.get(mid) or fake.say.get(sid)
                if isinstance(x, tuple):
                    return self.out(x[0], {'error': {'message': x[1]}}, **(x[2] if len(x) > 2 else {}))
                self.out(200, {'choices': [{'message': {'content': x if x is not None else 'OK'}, 'finish_reason': 'stop'}]}, **({'x_ratelimit_limit_requests': '100', 'x_ratelimit_remaining_requests': '97', 'x_ratelimit_limit_tokens': '8000'} if sid == 'groq' else {}))
        self.web = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=self.web.serve_forever, daemon=True).start(); self.url = f'http://127.0.0.1:{self.web.server_port}'

    def services(self, S):
        return {k: (v[0], f'{self.url}/{k}', *v[2:]) for k, v in S.items()}
