"""What the user can choose for one video (the "Customize" panel) or for all daily videos (My channel). Kept as request['opts'] and sb['opts'];
only what differs from the normal way is stored, so an older film without them behaves as before."""

CHOICES = {'visuals': ('mixed', 'real', 'drawn'), 'pace': ('normal', 'calm', 'fast'), 'question': (True, False), 'captions': (True, False), 'cta': (True, False), 'ends': (True, False), 'ending': ('loop', 'card'), 'mascot': (True, False), 'cuts': (True, False), 'two': (True, False), 'talk': (False, True)}
SPEED = {'calm': .92, 'normal': 1.0, 'fast': 1.1}


def clean(raw):
    from . import looks
    from .schema import MOODS
    raw = raw if isinstance(raw, dict) else {}; out = {k: raw[k] for k, v in CHOICES.items() if k in raw and raw[k] in v and raw[k] != v[0] and type(raw[k]) is type(v[0])}
    if raw.get('music') in ('off', *MOODS):
        out['music'] = raw['music']
    if raw.get('look') in looks.looks():
        out['look'] = raw['look']
    from . import talk
    if raw.get('friend') in talk.FRIENDS:
        out['friend'] = raw['friend']
    return out


def of(x):
    """every choice of a request or a storyboard, with the normal way filled in."""
    return {**{k: v[0] for k, v in CHOICES.items()}, 'music': '', 'look': '', 'friend': '', **(((x or {}).get('opts')) or {})}


def brief(req):
    """what the writer has to know about them."""
    o = of(req); out = []
    if not o['question']:
        out.append('NO QUESTIONS: the creator wants no question anywhere: not in the hook, the story, the titles, the cover texts or "ask" (leave "ask" empty). Make curiosity with statements that leave something unsaid.')
    return '\n'.join(out)
