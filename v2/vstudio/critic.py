"""Visual critic: programmatic frame checks + a vision model reviewing a labelled contact sheet with safe-zone guides."""
import json
from pathlib import Path
from . import llm
from .media import contact_sheet
from .util import log, run

PER_SHEET = 8          # frames per sheet: fewer, denser sheets keep the AI quota low


def labelled_sheet(frames, out: Path, cols=4, wide=False):
    """frames = [(path, label)]. Each cell 270x480 with safe-zone guide and shot id."""
    inputs, chains = [], []; W, H = (480, 270) if wide else (270, 480)
    font = "fontfile='C\\:/Windows/Fonts/arialbd.ttf':" if Path('C:/Windows/Fonts/arialbd.ttf').exists() else ''
    for i, (f, label) in enumerate(frames):
        inputs += ['-i', str(f)]
        chains.append(f"[{i}]scale={W}:{H},{'' if wide else 'drawbox=x=25:y=55:w=220:h=320:color=red@0.35:t=1,'}drawtext={font}text='{label}':fontsize=22:fontcolor=white:box=1:boxcolor=black@0.85:boxborderw=6:x=6:y={H - 28}[c{i}]")
    n = len(frames)
    if n == 1:
        fc = chains[0].replace('[c0]', '[o]')
    else:
        layout = '|'.join(f'{(i % cols) * (W + 6)}_{(i // cols) * (H + 6)}' for i in range(n))
        fc = ';'.join(chains) + ';' + ''.join(f'[c{i}]' for i in range(n)) + f'xstack=inputs={n}:layout={layout}:fill=white[o]'
    run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', fc, '-map', '[o]', '-frames:v', '1', '-q:v', '3', out])
    return out


def programmatic(snaps):
    """{shot: [problem strings]} split into critical and warnings."""
    crit, warn = {}, {}
    for sid, frames in snaps.items():
        empty = all(any(i.get('code') == 'blank' for i in fr['issues']) for fr in frames)      # something that only enters a moment later is not broken
        for fr in frames:
            for i in fr['issues']:
                box = crit if i['critical'] and (i.get('code') != 'blank' or empty) else warn
                if i['msg'] not in box.setdefault(sid, []):
                    box[sid].append(i['msg'])
    return crit, warn


def vision(project: Path, sb, snaps):
    """returns (score or None, {shot: [critical defects]}, [all defects])."""
    frames = [(fr['file'], f'{sid} {"a" if i == 0 else "b"}') for sid, fs in snaps.items() for i, fr in enumerate(fs) if fr.get('file')]
    if not frames or llm.provider_name() == 'offline':
        return None, {}, []
    shots = {s['id']: s for s in sb['shots']}
    scores, crit, all_defects = [], {}, []
    for n in range(0, len(frames), PER_SHEET):
        chunk = frames[n:n + PER_SHEET]
        sheet = labelled_sheet(chunk, project / 'snaps' / f'qa_sheet_{n // PER_SHEET + 1}.jpg')
        ids = sorted({lab.split()[0] for _, lab in chunk})
        brief = '\n'.join(f'{i}: line="{shots[i]["line"]}" intended="{shots[i]["visual"][:220]}"' for i in ids)
        ask = f'''You are a strict art director reviewing frames of a vertical short before rendering. Each cell is labelled with its shot id (a = early frame, b = later frame). The thin red rectangle is a guide added by the reviewer, not part of the video.
{brief}
Report real defects only: subject obstructed or cut off, camera inside an object or a huge shape blocking the view, characters intersecting ("extra arms"), illegible / clipped / overlapping text, empty dead composition, image that is irrelevant or from the wrong era, the thing the line talks about being absent, two shots that look identical.
"critical" = a viewer would notice it is broken or confusing. "minor" = polish.
Reply JSON: {{"score": 0-100, "defects": [{{"shot": "s01", "severity": "critical|minor", "problem": "...", "fix": "concrete code-level advice"}}]}}'''
        try:
            r = llm.complete_json(ask, images=[sheet], fast=True, stage='critic')
        except Exception as e:
            log(f'vision critic unavailable: {str(e)[:120]}', 'critic', 'warn'); continue
        scores.append(float(r.get('score', 0)))
        for d in r.get('defects', []):
            if isinstance(d, dict) and d.get('shot') in shots:
                all_defects.append(d)
                if d.get('severity') == 'critical':
                    crit.setdefault(d['shot'], []).append(f'{d.get("problem")} (advice: {d.get("fix")})')
    return (round(sum(scores) / len(scores)) if scores else None), crit, all_defects
