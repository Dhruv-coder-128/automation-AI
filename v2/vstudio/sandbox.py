"""Static check for generated scene code before it is ever executed. The browser also blocks all network access."""
import re, subprocess, tempfile
from pathlib import Path

FORBIDDEN = ['window', 'document', 'globalThis', 'fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource', 'Worker', 'importScripts', 'import', 'require', 'eval', 'Function',
             'localStorage', 'sessionStorage', 'indexedDB', 'navigator', 'setTimeout', 'setInterval', 'requestAnimationFrame', 'Date', 'performance', 'process', 'crypto']
FORBIDDEN_ANY = [r'\bMath\s*\.\s*random\b', r'__proto__', r'\.\s*constructor\b', r'\bconstructor\s*\[', r'Loader\s*\(', r'\bMath\s*\[', r'\bwhile\s*\(\s*(true|1)\s*\)', r'for\s*\(\s*;\s*;']


def _strip(code):
    """blank out comments and plain strings so words inside labels do not trigger; template literals stay visible."""
    return re.sub(r'//[^\n]*|/\*.*?\*/|\'(?:\\.|[^\'\\\n])*\'|"(?:\\.|[^"\\\n])*"', lambda m: '""' if m[0][0] in '\'"' else ' ', code, flags=re.S)


def check(code: str, shot_id: str) -> list:
    """returns a list of problems; empty means safe to run."""
    problems = []
    if len(code) > 40000:
        return ['code too long']
    if not re.search(r'KIT\.shot\(\s*[\'"]' + re.escape(shot_id) + r'[\'"]', code):
        problems.append(f"missing KIT.shot('{shot_id}', ...)")
    s = _strip(code)
    for name in FORBIDDEN:
        if re.search(r'(?<![.\w$])' + name + r'\b(?!\s*:)', s):
            problems.append(f'forbidden identifier: {name}')
    for pat in FORBIDDEN_ANY:
        if re.search(pat, s):
            problems.append(f'forbidden construct: {pat}')
    if not problems:
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'scene.js'; f.write_text(code, encoding='utf-8')
            r = subprocess.run(['node', '--check', str(f)], capture_output=True, text=True)
            if r.returncode:
                problems.append('syntax error: ' + ' '.join(r.stderr.split('\n')[1:6])[:300])
    return problems
