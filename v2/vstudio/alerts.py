"""What needs the user himself, in one place: every page shows it at the top, with the one button that helps. Reads only what is known already (no request)."""
import shutil, time
from . import config, drive, limits, paths, pool, vault

KEY_PAGE = 'https://aistudio.google.com/apikey'


def listing():
    out = []; key = config.refused(); left = limits.short(); say = lambda k, text, **x: out.append({'id': k, 'text': text, **x})
    if key:
        from . import auto, home_voice, vox
        here = (vox.usable() or home_voice.ready()) and auto.settings()['narrator'] != 'google'
        say('key', 'Google does not accept your Gemini key any more. ' + ('Until there is a new one, the voice of this PC reads your videos.' if here else 'Videos wait until there is a new one.') + ' A new key is free and takes a minute: make it, copy it, paste it in Settings.', link=KEY_PAGE, button='Make a new key', go='c_GEMINI_API_KEY')
    helps = pool.ready()
    for s in pool.card()['services']:
        if s['state'] == 'bad':
            say('ai_' + s['id'], f'{s["name"]} does not accept your key any more. The other services go on working; make a new key when you like.', link=s['site'], button='Make a new key', page='limits', paste='Paste it here')
    if left['ai'] == 0 and not helps:
        say('ai', 'The free limit of Antigravity is used up for now. ' + ('Nothing can write new stories until it is back or you change the account.' if key or not config.load()['GEMINI_API_KEY'] else 'Gemini writes until it is back, or change the account.'), go='aiBox', button='Change account')
    for k, name in (('youtube', 'YouTube'), ('instagram', 'Instagram')):
        a = vault.info(k) or {}
        if a.get('problem'):
            say(k, f'{name} needs you: {str(a["problem"])[:200]}', page='channel', button='Connect again')
    d = drive.read_json(drive.FILE, {})
    if d.get('how') == 'app' and drive.settings()['on']:
        w = d.get('wait') or {}
        if not drive.connected():
            say('drive', 'Google Drive is closed or signed out, so new videos are only on this PC.', go='gdBox', button='Open the card')
        elif w.get('n') and time.time() - w.get('at', 0) > 2 * 3600:
            say('drive', f'{w["n"]} videos still have to reach Google Drive, and nothing moved for two hours. Click the Google Drive icon next to the clock: syncing may be paused there, or the storage is full.')
    elif d.get('problem'):
        say('drive', f'Google Drive: {str(d["problem"])[:200]}', go='gdBox', button='Open the card')
    free = shutil.disk_usage(paths.OUTPUT if paths.OUTPUT.exists() else paths.V2).free / 1e9
    if free < 6:
        say('disk', f'Only {free:.1f} GB are free on the disk of the videos. Below 4 GB no new daily videos are made.', page='library', button='Open the Library')
    return out
