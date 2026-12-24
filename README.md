# Video Studio

Makes narrated videos (Shorts, Reels, long films) by itself: topic, story, fact check, animated scenes, photos, optional real film clips, voice, music, captions, thumbnail, title, tags and description. It runs on your own PC, in the browser, with free services.

Double-click **v2/start_app.bat** -> http://127.0.0.1:8770. Full guide: [v2/README.md](v2/README.md). How it works inside: [v2/ARCHITECTURE.md](v2/ARCHITECTURE.md).

- `v2/` the app; its settings, keys and finished videos (`v2/data`, `v2/config.local.json`, `v2/output`) stay on the PC and are never in this repository
- `_repos/claude-animation-skills/kit/` needed by the app: Python, three.js, fonts (not in this repository)
- `references/sheets/` old style thumbnails (not in this repository, not needed)

To free space later: `v2\vstudio.bat clean` empties the render cache. It also deletes the separate voice files of finished videos; the finished videos stay.

## Set up on another PC

1. Install Python 3.14, Node.js 24, FFmpeg and Google Chrome.
2. Copy this repository. In its folder:
   ```
   git clone https://github.com/artemnovitckii/claude-animation-skills _repos/claude-animation-skills
   ```
   Then run `setup.ps1` (Windows) or `setup.sh` in `_repos/claude-animation-skills/kit`, and add `edge-tts` to the Python environment it makes.
3. Start `v2/start_app.bat`, open **Settings** and paste your own free Gemini API key. **Health check** says what is still missing.

The map borders and the picture of the Earth download themselves the first time a map is made.

## Used work of others

- 3D organs: Human Reference Atlas, HuBMAP Consortium, CC BY 4.0 (made smaller)
- Borders: Natural Earth. Picture of the Earth: NASA Blue Marble
- Photos and clips in the videos: Wikipedia, Wikimedia Commons, Openverse, NASA, Prelinger Archives; the names go into each video's description
