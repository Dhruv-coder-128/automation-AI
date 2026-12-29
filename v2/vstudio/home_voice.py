"""The narrator that lives on this PC: Supertonic 3 (Supertone, OpenRAIL-M: videos may be sold and monetized, and have to say that the voice is an AI).
400 MB, no key, no limit, no internet, no graphics card; it reads about twice as fast as it speaks. Hindi and English are its own languages. Gujarati it reads
from the same letters in Devanagari, so it has a Hindi accent there. It takes no stage directions: punctuation, speed and the choice of one of ten people is all."""
import json, re, threading, unicodedata, urllib.request, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import paths
from .util import log, swap

MODEL = 'supertonic-3'
DIR = paths.KIT.parent.parent / 'voices' / MODEL
URL = 'https://huggingface.co/Supertone/supertonic-3/resolve/3cadd1ee6394adea1bd021217a0e650ede09a323/'
ONNX = {'duration_predictor.onnx': 3700147, 'text_encoder.onnx': 36416150, 'vector_estimator.onnx': 256534781, 'vocoder.onnx': 101424195, 'tts.json': 8253, 'unicode_indexer.json': 277676}
PEOPLE = ['M1', 'M2', 'M3', 'M4', 'M5', 'F1', 'F2', 'F3', 'F4', 'F5']
NAMES = {'M5': 'warm man, storyteller', 'M4': 'calm man', 'M1': 'clear man', 'M2': 'young man', 'M3': 'quick man', 'F1': 'warm woman', 'F3': 'calm woman', 'F2': 'clear woman', 'F4': 'young woman', 'F5': 'bright woman'}
LIKE = {'Charon': 'M5', 'Algenib': 'M4', 'Algieba': 'M1', 'Fenrir': 'M2', 'Orus': 'M5', 'Puck': 'M2', 'Sulafat': 'F1', 'Kore': 'F3', 'Aoede': 'F2', 'Leda': 'F4'}      # who reads here for one of Google's narrators
STEPS, PAUSE = 12, .24                                    # more steps: cleaner sound; silence between two pieces
_lock, _work, _have = threading.Lock(), threading.Lock(), {}
_get = {'share': 0, 'on': False, 'error': ''}


def who(name):
    return name if name in PEOPLE else LIKE.get(name, 'M5')


def card():
    return {'ready': ready(), 'getting': _get['on'], 'share': round(_get['share'], 3), 'error': _get['error']}


def start():
    """the download, in the background; the page asks how far it is."""
    if _get['on'] or ready():
        return
    _get.update(on=True, share=0, error='')

    def go():
        try:
            fetch(lambda x: _get.update(share=x))
        except Exception as e:
            _get['error'] = f'The download stopped ({type(e).__name__}). Press the button again, what is there stays.'
        finally:
            _get['on'] = False
    threading.Thread(target=go, daemon=True).start()


def files():
    return {**{f'onnx/{k}': v for k, v in ONNX.items()}, **{f'voice_styles/{p}.json': 0 for p in PEOPLE}, 'LICENSE': 0}


def ready():
    return all((DIR / f).is_file() and (not n or (DIR / f).stat().st_size == n) for f, n in files().items())


def fetch(say=lambda share: None):
    """gets the missing files from the maker's page, each one whole or not at all."""
    todo = [(f, n) for f, n in files().items() if not (DIR / f).is_file() or n and (DIR / f).stat().st_size != n]; whole = sum(n or 300_000 for _, n in todo) or 1; got = [0]

    def one(x):
        f, n = x; out = DIR / f; out.parent.mkdir(parents=True, exist_ok=True); tmp = out.with_name(out.name + '.part')
        with urllib.request.urlopen(urllib.request.Request(URL + f, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r, open(tmp, 'wb') as w:
            while b := r.read(1 << 20):
                w.write(b); got[0] += len(b); say(min(1, got[0] / whole))
        if n and tmp.stat().st_size != n:
            tmp.unlink(missing_ok=True); raise OSError(f'{f} did not arrive whole')
        swap(tmp, out)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(one, todo))


def _load():
    with _lock:
        if not _have:
            import onnxruntime as ort
            o = ort.SessionOptions(); o.log_severity_level = 3
            for k in ('duration_predictor', 'text_encoder', 'vector_estimator', 'vocoder'):
                _have[k] = ort.InferenceSession(str(DIR / 'onnx' / f'{k}.onnx'), o, providers=['CPUExecutionProvider'])
            _have['cfg'] = json.loads((DIR / 'onnx' / 'tts.json').read_text(encoding='utf-8')); _have['index'] = json.loads((DIR / 'onnx' / 'unicode_indexer.json').read_text(encoding='utf-8'))
    return _have


def _person(p):
    import numpy as np
    d = json.loads((DIR / 'voice_styles' / f'{p}.json').read_text(encoding='utf-8')); return [np.array(d[k]['data'], dtype=np.float32).reshape(d[k]['dims']) for k in ('style_ttl', 'style_dp')]


def tidy(t):
    """letters and signs the model knows; Gujarati letters become the Devanagari ones that sound the same."""
    t = ''.join(chr(ord(c) - 0x180) if '\u0a80' <= c <= '\u0aff' else c for c in t); t = t.replace('।', '.').replace('…', '...').replace('₹', ' रुपये ' if re.search('[\u0900-\u097f]', t) else ' rupees ')
    t = re.sub(r'[–—‑]', '-', t); t = re.sub('[“”]', '"', t); t = re.sub('[‘’´`]', "'", t); t = re.sub(r'[_\[\]|/#→←♥☆♡©\\*]', ' ', t); t = re.sub(r'\s+([,.!?;:])', r'\1', t)
    t = ' '.join(unicodedata.normalize('NFKD', t).split()); return t if re.search(r'[.!?;:,\'")]$', t) else t + '.'


def pieces(t, most=220):
    """whole sentences, together up to about 220 letters: long enough for a melody, short enough to stay exact."""
    out = []
    for s in re.findall(r'.+?(?:[.!?]+["\')]*(?=\s|$)|$)', t):
        s = s.strip()
        while len(s) > most * 1.4 and (k := max(s.rfind(', ', 0, most), s.rfind(' ', 0, most) if ', ' not in s[:most] else -1)) > 0:
            out.append(s[:k + 1].strip()); s = s[k + 1:].strip()
        if s and out and len(out[-1]) + len(s) < most:
            out[-1] += ' ' + s
        elif s:
            out.append(s)
    return out


def _one(t, lang, person, speed, seed):
    import numpy as np
    h = _load(); index, cfg = h['index'], h['cfg']; ids = np.array([[i for i in (index[ord(c)] if ord(c) < len(index) else -1 for c in f'<{lang}>{t}</{lang}>') if i >= 0]], dtype=np.int64); ttl, dp = person; mask = np.ones((1, 1, ids.shape[1]), np.float32)
    dur = h['duration_predictor'].run(None, {'text_ids': ids, 'style_dp': dp, 'text_mask': mask})[0] / speed; emb = h['text_encoder'].run(None, {'text_ids': ids, 'style_ttl': ttl, 'text_mask': mask})[0]
    sr = cfg['ae']['sample_rate']; chunk = cfg['ae']['base_chunk_size'] * cfg['ttl']['chunk_compress_factor']; n = int((float(dur.max()) * sr + chunk - 1) / chunk)
    x = np.random.default_rng(seed).standard_normal((1, cfg['ttl']['latent_dim'] * cfg['ttl']['chunk_compress_factor'], n)).astype(np.float32); lm = np.ones((1, 1, n), np.float32); total = np.array([STEPS], np.float32)
    for k in range(STEPS):
        x = h['vector_estimator'].run(None, {'noisy_latent': x, 'text_emb': emb, 'style_ttl': ttl, 'text_mask': mask, 'latent_mask': lm, 'current_step': np.array([k], np.float32), 'total_step': total})[0]
    return h['vocoder'].run(None, {'latent': x})[0].reshape(-1)[:int(float(dur.max()) * sr)], sr


def speak(text, wav, person='M5', lang='', speed=1.0, seed=7):
    """writes wav (24 kHz, mono)."""
    import numpy as np
    from scipy import signal
    if not ready():
        raise RuntimeError('the voice of this PC is not downloaded yet')
    p = _person(who(person)); out = []; lang = lang or ('hi' if re.search('[\u0900-\u097f\u0a80-\u0aff]', text) else 'en')
    for i, t in enumerate(pieces(tidy(text))):
        with _work:                                                         # one piece at a time already keeps every core busy
            x, sr = _one(t, lang, p, speed, seed + i)
        loud = np.flatnonzero(np.abs(x) > .012)
        if len(loud):
            x = x[max(0, loud[0] - int(.03 * sr)):loud[-1] + int(.09 * sr)]
        k = min(len(x) // 2, int(.012 * sr)); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k); out += [x, np.zeros(int(PAUSE * sr), np.float32)]
    y = signal.resample_poly(np.concatenate(out[:-1]).astype(np.float64), 24000, sr) if sr != 24000 else np.concatenate(out[:-1]); y = y / max(1e-6, np.abs(y).max()) * .8
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((y * 32767).astype(np.int16).tobytes())
    return MODEL
