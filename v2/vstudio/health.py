"""Preflight: everything the pipeline needs, with a plain fix for whatever is missing."""
import shutil, subprocess, sys
from pathlib import Path
from . import paths, llm, config
from .util import run, read_json


def chrome_path():
    for p in [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
              r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
              shutil.which('google-chrome') or '', shutil.which('chromium') or '', shutil.which('chromium-browser') or '']:
        if p and Path(p).exists():
            return p
    return ''


def check(gpu=False):
    out = []
    def add(name, ok, detail='', fix='', critical=True):
        out.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:200], 'fix': '' if ok else fix, 'critical': critical})
    for tool in ('ffmpeg', 'ffprobe', 'node'):
        p = shutil.which(tool); add(tool, p, p or '', f'install {tool} and add it to PATH')
    add('Chrome/Edge', chrome_path(), chrome_path(), 'install Google Chrome')
    add('playwright (node)', (paths.KIT / 'node_modules' / 'playwright').exists(), paths.KIT / 'node_modules', f'npm ci in {paths.KIT}')
    add('three.js', (paths.KIT / 'node_modules' / 'three' / 'build' / 'three.module.js').exists(), '', f'run {paths.KIT / "setup.ps1"}')
    py = paths.venv_python()
    for mod, crit in (('numpy', True), ('jsonschema', True), ('aiohttp', False), ('edge_tts', False)):
        r = subprocess.run([py, '-c', f'import {mod}'], capture_output=True)
        add(f'python: {mod}', r.returncode == 0, py, f'"{py}" -m pip install {mod.replace("_", "-")}', crit)
    free = shutil.disk_usage(paths.V2).free / 1e9
    add('disk space', free > 3, f'{free:.0f} GB free', 'free at least 3 GB')
    av = llm.available(); name = config.load()['LLM_PROVIDER']
    add(f'LLM provider: {name}', av.get(name), ', '.join(k for k, v in av.items() if v) + ' available',
        'pick another provider in Settings (antigravity needs `agy` logged in; gemini needs a key)')
    key = config.load().get('GEMINI_API_KEY')
    add('AI voice (Gemini)', key, 'free key saved; when the daily limit is used up, videos wait and go on by themselves' if key else 'Google does not accept the saved key any more' if config.refused() else 'no key', 'paste a free key from aistudio.google.com/apikey in Settings: every video is read by this voice')
    add('3D body + maps', all((paths.ASSETS / x).exists() for x in ('anatomy/body.bin', 'geo/countries.json', 'geo/world.jpg')), paths.ASSETS, 'the v2/assets folder is incomplete: restore it from a copy')
    nv = shutil.which('ffmpeg') and subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=640x640:d=0.1', '-c:v', 'h264_nvenc', '-f', 'null', '-'], capture_output=True, text=True)
    add('NVENC encoder', nv and nv.returncode == 0, 'hardware H.264' if nv and nv.returncode == 0 else (nv.stderr.strip().splitlines()[0] if nv and nv.stderr else ''), 'optional (update the NVIDIA driver): libx264 is used instead', False)
    if gpu and chrome_path():
        try:
            r = run(['node', paths.ENGINE / 'render.mjs', 'gpu', paths.KIT, chrome_path()], timeout=60)
            name_ = r.strip().splitlines()[-1]
            add('WebGL GPU', 'SwiftShader' not in name_, name_, 'optional: software rendering is slower', False)
        except Exception as e:
            add('WebGL GPU', False, e, 'check Chrome install', False)
    return {'ok': all(c['ok'] for c in out if c['critical']), 'checks': out}
