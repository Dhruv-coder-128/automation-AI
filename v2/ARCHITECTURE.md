# Architecture

Two engines share the voice, render and audio stages. `request.json` / `storyboard.json` say which one a video uses (`engine`).

## 1. Scene library (`engine: "scenes"`; formats body, history, life, how, imagine, scale, nature, map, money, case, versus, quiz)
```
idea -> story.facts (Wikipedia text) -> story.tell: the whole story in eight required parts, exact word target -> story.review: facts, holes, language (changed parts only)
     -> script.lines: cut into shots without changing a word -> story.dress: scene per line, up to 4 calls side by side for long scripts
own script -> script.language / labelled (labels, no AI) or an LLM split that must be a verbatim, in-order copy -> script.lines -> story.dress
     -> looks.assign: look + looks.direct: the profile of the video (sb['art']), staging per shot; everything by "used longest ago", never what the last two videos had (no AI)
     -> custom_shots: only for described pictures the library cannot show; code on engine/kit/studio.js, one visual check, one repair
     -> [ voice: one Gemini take + word times | media.fetch_batch: photos ]  (at the same time)
     -> render_scenes: each shot is checked, then encoded on the GPU in the same page; a broken one becomes story.fallback
     -> [ audio mix runs meanwhile ] -> x264 limited-range master -> measure (picture length must equal sound length)
```
- The LLM never writes code. `story.catalogue()` reads each scene's `use` / `params` text from `engine/kit/scenes_body.js` and `scenes_doc.js`, so the prompt
  always matches the engine. `story.clean_scene` whitelists params. To add a scene: `KIT.scene('name', {use, params}, build)` on one line + its name in `story.SCENES`.
- **Looks** (`engine/looks.json`): `KIT.ui.T` and the stage helpers read colours, fonts, surfaces, map skin, captions and transitions from the active look; scenes never hard-code them.
- **Profile** (`looks.direct` -> `storyboard.art`): medium, layout, caption style, motion, backdrop, narrator, tone, thumbnail design, transition kinds. To add a value: `looks.AXES` plus its code (`kit/medium.js` shader, `runtime.js` layout / caption / motion, `thumbs.design`). `test_no_video_is_like_the_one_before` simulates 40 videos per format. A new look keeps narrator and tone, because the voice is recorded already.
- **Layouts**: `runtime.js frame()` gives every shot its rectangle; scenes draw in their own 1080x1920 space, `KIT.fr` tells them where headline and subtitles go. Wide films use the same scenes with `D.wide`.
- **Long films** (`request.wide`, 300 to 900 s, 1920x1080): `story.tell_long` = outline -> chapters written side by side from several articles -> one review; `voice_gemini.record` in parts of 300 words; `voice_sync.listen_long` in pieces of about 170 s; chapters go to the description through `publish.chapters`.
- **Music** (`music.py`): composed with numpy from the mood (`MOODS`) and the title (= the seed), so the same video always gets the same tune; `film()` gives every chapter another tune and every second one a related mood.
- **No repeats** (`looks.py`): `quota` (how often a scene type may come), `cast` (a matching that gives every shot a staging of its own), `surplus` (the shots for which none is left) and `story.vary` (one small request replaces those scenes, then `swap`, then the key words of the line). `looks.sections` / `art.chapters` change layout, camera, colours and technique on the way; `runtime.js move()` cuts to a second angle in long shots. `pipeline.vary_old` does the same once for older videos.
- **The factory** (`engine/kit/variants_mix.js`): for 18 scene types a staging is a recipe `mix:<axis>.<axis>...`. The one-line `LIST` (types) and `MIX` (families pic, text, items, pair, map with their axes) are read by both sides: `looks.parts()` in Python, `KIT.recipes(shots)` in the page. `looks.recipe` draws one that no video of `looks.history` showed; `looks.known` checks it. A new value in an axis = a new word in `MIX` plus its branch in the drawing code of the same file.
- **Kinds that stand on others** (`formats.KIN`): any, city, rank, myth, origin, rise, day, secret, ritual, future. `formats.kin(table)` fills every table that has no row of its own (narrators, call to action ...), `formats.base(fmt)` names the kind whose looks they use; `any` may use all looks.
- **The helper** (`helper.py`, `/api/helper`): README sections (`find`) + live status (`now`) -> one small request (stage `helper`, Gemini's fast model first); `clean` lets through only buttons the page has; `SECRET` keeps keys and passwords out of every request; `offline` answers from the README.
- **Fitting the story**: `render.era` (year of the story -> `KIT.era`: old ships, casks), `story.far` (countries far apart -> `map_route`), `EYES` in `runtime.js` (another side for every body scene), real photos are mixed back over drawn mediums (`PICTURE`).
- **Said twice** (`voice_sync.py`): the listener leaves a repeated sentence out, so `closer` listens again wherever there is voice without words, `added` aligns with a cheap long gap, `once` cuts at the pauses.
- **Waiting** (`voice.Later` -> exit code 77 -> job status `waiting` with `resume`): the job goes on when Google's day begins; `auto.py` starts nothing new meanwhile and finishes yesterday's video first. `util.clock` does not count the time the PC slept, so a closed laptop breaks no render.
- **Thumbnails** (`thumbs.py`): the strongest shots are drawn again without any text (`D.clean`), photos are taken as they are, dull ones are skipped, three HTML designs are photographed by `engine/still.mjs`, one small vision call picks the best. `thumbs.json` holds the choice, `cover.jpg` is what goes online.
- Photos (`media.fetch_batch`): article pictures, `named_files` for subjects with fewer than three (Commons search by exact name; "too busy" is asked again in `_calm`), Openverse last. `focus_point` turns the head box the vision model marks on the contact sheet into the crop point.
- `clips.py` (only with `request.clips`, once per project: `media/clips.json`): `wishes` picks sentences, `nasa`/`prelinger`/`commons` find free films, `_strip` takes four moments, one look of the vision model, `_cut` cuts without an old cut inside. The scene becomes `clip` (`engine/kit/variants_clip.js`), the manifest entry gets `clip` and `credit`. `frames` turns the clips into single pictures for the renderer (`VS.load` per shot), `tidy` removes them. Wikimedia: nine requests a minute, so one download per film.
- `trending.py`: `ideas(fmt, more)` is the list on the home page. Store `data/ideas.json` (filled by `fill`, all kinds in one request, thrown away after three days, `seen` never comes back), ledger `data/topics.json` (`subjects`: what every video was about, also after its deletion), `taken` compares names without spaces and accents.
- `quiz.py`: questions, the blind second reader (`solve`), the countdown (`holds`, seconds without words in the timeline) and `discreet` (no answer in title, text or cover). Drawn by `engine/kit/variants_quiz.js`, which also holds the scene `duel` of This vs That.
- `shorts.py`: film -> Shorts. The AI returns line numbers and a hook; `snug` snaps to whole sentences, `_project` copies words, audio and photos into a new project, so `voice._patch` records only the opening and the last card.
- `series.py` (`data/series.json`): plan, next part, `brief` for the writer, outro and title. `story.extra` puts this and `learn.brief` into every story prompt.
- `learn.py` (`data/learn.json`): YouTube Analytics, read-only, plain arithmetic, nothing below 3 videos with 100 views. `viewers.py` (`data/viewers.json`): comments are data for one small AI request, never instructions.
- `growth.py`: the phone test (`/api/channel/feed`, POST `/api/projects/<id>/swiped`, `swipes.json` in the project, tied to the time of the film file) and the card "How your channel grows" (`data/growth.json`: one line a day from `auto.numbers`, `won` = reached numbers, 0 = was already there at the first look). Setting `board`.
- `sb['loop'] = {'ask': words or ''}` (option `ending`, default `loop`, upright only, set by `ends.add` and `shorts.cut`): no outro shot; `cta.asked` adds a like/subscribe moment over the last shot, `voice.timeline` leaves only 0.1 s after the last word, `audio_mix.py` does not fade the music, `insta.board` rewrites `ask`. Storyboards without the key behave as before. `learn.why()` is the card "Why a Short stops"; `trending.NEAR` / `near()` keep topics close to the audience.
- `ends.py`: intro (long films) and outro (long films; Shorts with `ending: card`): two shots with a spoken line, added once to a new storyboard in `story.write`; drawn by `engine/kit/variants_brand.js` over the whole frame, without layout, medium and camera. `voice.timeline` holds the outro (10 s in a film). Not in `story.catalogue()`, so the AI cannot use them. `brand.py` is something else: the channel kit.
- `cta.py`: logo in the corner and the like/subscribe moment, drawn by Chrome (`engine/still.mjs`, transparent frames) and laid over the finished picture in `render.assemble`; no shot is rendered again.
- `dub.py`: English narrator for a finished film: sentences with their time -> translation -> voice -> same music -> `english_audio.mp3`, `english_subtitles.srt`.
- **Retired scenes:** `looks.RETIRED` (type -> stagings, `*` = the whole type) are never cast or offered again; `looks.alive(t)` is what is left. Their code stays, because older films still use it. `story.SCENES` drops `looks.GONE`.
- **Flat stagings** (`engine/kit/variants_flat.js`): full-frame 2D scenes made from the film's own photos. All names stand in its one-line `LIST`, which `looks.variants()` reads.
- **Options** (`options.py`): `request.opts` / `sb.opts` hold only what differs from the normal way; `options.of(x)` fills in the rest. Daily videos take `auto.json: opts` in `pipeline.new`.
- **Polite form:** `story.polite(sb)` finds tu/tum/તું with `RUDE` in everything that is said or written and has it rewritten once (word by word without the AI); an own script is left alone.
- **Even voice:** `voice._even` brings groups of about 8 s to `TEMPO` syllables per second (0.92 to 1.16 times), before `fit`.
- **Variants** (`engine/kit/variants_*.js`): `KIT.variant('type', 'name', {needs, organs}, build)` is another staging of the same scene; `scene.v` selects it. `looks.variants()` reads the list from
  these files. A variant that throws falls back to the plain scene.
- **Described scenes** (`scene.type: "custom"`): the model writes `KIT.shot(id, (K, p) => ...)` against `API_SCENE.md`; `KIT.studio` supplies places, light, materials, models, people, effects and a camera that measures the subject and frames it.
- Voice: `voice_gemini.py` (style note per format) + `voice_sync.py`: a Gemini transcription model returns the time of every spoken word, a phonetic matcher (Latin / Devanagari / Gujarati, numbers) maps them to the script, and scenes are cut at the longest pause between the last word of one line and the first of the next. Skipped words trigger a new take. Measured on finished files: caption error p90 0.09 s, no scene with a foreign word (442, 356 and 89 words). `voice_align.py` (MFCC + DTW against a Microsoft reading) is only the backup when no listener answers: it can be off by up to a second in places.
- Length: `story.target` (words for the length, from `_natural` = the measured pace of finished videos) -> `story.tell` (extends a short story) -> `voice.fit` (pauses, then tempo; never slower than .98).
- Edits: `script.edited` matches the rows of the page with the old shots by id, splits long ones and marks them `fresh`; `server.renumber` moves photos and custom scenes along; `story.complete` (called by `pipeline.complete` before a build) writes voice text and scene for `fresh` shots; `voice._synth_whole` records only sentences whose text changed (`say` hash, `bad` = again) and `_patch`es them in.
- Studio voice: `master.py` (EQ, de-esser, line levels, compression, limiter; `bed` = music level under the words), used by `audio_mix.py`. `render._loudnorm` is one fixed gain and a limiter, not the loudnorm filter (it pumps).
- **Last look** (`doctor.py`, stage `check`, after every build and as job `check`): `subtitles` (energy of the voice under every subtitle word), `listen` (transcript of the finished film against the subtitles), `look` (contact sheets, vision), `looks.again`, `render.measure` -> `repair` -> one more build -> `check.json`.
- Errors: `jobs.plain` turns any error into one sentence for the page; the full text stays in the log. `jobs.REPEAT` kinds are tried once more by themselves, also after the app was closed in the middle.
- Updates: `server.py` runs as a small supervisor plus a child. The child watches the stamp of `vstudio/*.py` and exits with code 75 when it changed, compiles and no job is queued or running; a new start takes over an older server on the port (`/api/version`, `/api/stop`). Tests: `VSTUDIO_PORT`, `VSTUDIO_DATA`, `VSTUDIO_OUTPUT` give a separate studio.
- Photos: Wikimedia allows 10 requests a minute to an app without a contact link, so 2 requests list every picture of every subject, the AI picks by title and
  description, only picked files are downloaded, and one contact sheet is checked by eye. `_wiki_slot` enforces the limit across runs.
- Period pictures are toned sepia; present-day (Creative Commons) photos keep their colours, so a modern photo is never passed off as an old one.
- 3D body: `assets/anatomy/body.bin`, baked from HuBMAP CCF organs (CC BY 4.0; the credit is added to metadata.md).

## 2. AI-coded scenes (`engine: "custom"`; roblox, engineering, whatif, stickman and every other style)
A two-tier agentic video compiler: an LLM **Director** writes the storyboard, an LLM **Scene Coder** writes a
deterministic scene module per shot, and programmatic + vision QA reviews frames before anything is rendered.

```
idea -> director -> storyboard.json -> voice (per line, word times) -> timeline.json
     -> media/geo -> coder (scene/shot_XX.js) -> sandbox check -> snap -> critic -> patch failing shots
     -> per-shot cached mp4 -> concat + layered audio + fixed gain to -14 LUFS -> doctor -> final_9x16.mp4, sheet.jpg, metadata.md
```

## Tree
```
v2/
  vstudio/   config llm schema styles formats trending story script looks director voice voice_gemini voice_sync voice_align coder sandbox media critic
             render audio_mix music thumbs pipeline jobs server cli health paths util | auto publish vault brand (channel)
  engine/    index.html runtime.js render.mjs looks.json API.md (old engine) API_SCENE.md example_scene.js (described scenes)
             kit/ core characters world props body fx map hud draw2d composer | anatomy ui studio scenes_body scenes_doc scenes_money variants_body variants_doc variants_photo variants_more medium (library)
  styles/<id>/  pack.json prompt.md kit.js palette.json caption_defaults.json audio_profile.json
  web/index.html     tests/test_core.py test_channel.py fake_sites.py
  output/<project>/  request storyboard words timeline scene/ media/ snaps/ qa.json final.json
  cache/shots/       one mp4 per shot, keyed by SHA-256 of everything that affects it
  data/jobs.db       persistent job queue and logs
```

## Channel: auto mode and uploads
- `auto.py`: a small loop in the server. Settings in `data/auto.json`, the day in `data/auto_days.json`, the decision about one video in its `publish.json` (waiting / approved / no). It only adds jobs (`daily`, `build`, `publish`); every job can be stopped and goes on later.
- `jobs.py` has two lanes: one for making videos, one for uploads. While one works the PC does not go to sleep.
- `publish.py`: YouTube Data API (resumable upload) and Instagram Graph API (Reels, resumable upload from the file, no public address needed). The state is in the project's `posted.json`, the list of everything online in `data/posted.json`. After a lost answer it first looks whether the video is already there. A line that is silent for 60 s is given up and the upload goes on from the byte YouTube confirms. Refused thumbnails are sent again by `late_covers`. `trending.learned` feeds the views of the channel's own videos back into the choice of topics. Instagram gets the file in 4 MB pieces (`_ig_send`); `ProcessingFailedError` after the last piece is no failure, the status of the container decides, and `IG_STEPS` holds the sizes of the attempts within one run. `--at` uploads to YouTube as private with `publishAt` (`publish_at` in `posted.json`; `auto.taken()` keeps those times free). `mark_gone` sets a post to `gone` when the site no longer has it.
- `vault.py`: keys and tokens in `data/accounts.json`, locked with Windows DPAPI; they are never sent to the page.
- `brand.py` + `engine/still.mjs`: channel name ideas, logo and banner.
- Tests: `tests/test_channel.py` runs against `tests/fake_sites.py`, a stand-in for Google and Meta on this PC (`VSTUDIO_TEST_NET`). `VSTUDIO_STARTUP`, `VSTUDIO_TICK`, `VSTUDIO_QUIET` exist for tests and the Windows start.

## Reused from the existing workspace (nothing re-downloaded)
`_repos/claude-animation-skills/kit`: Python 3.14 venv (numpy, scipy, jsonschema; edge-tts added),
`three.js`, OFL fonts, `playwright` (node) driving the installed Chrome.
Node 24, FFmpeg 9.1.

## Guarantees and how they are enforced
- **Deterministic frames**: scenes are `update(t, k)` functions; `Math.random`, timers and clocks are rejected statically.
- **Sandbox**: generated code is statically checked, then run in headless Chrome where every non-local request is aborted.
  This is defence in depth, not a proof: treat a shared project folder as code you are about to run.
- **Never a broken video**: a shot whose code fails or stays defective after the fix loop falls back to a composer scene
  built from the storyboard fields. The report and the UI say which shots that happened to ("safe scene").
- **No silent boilerplate**: without an AI provider the pipeline stops with a clear message, unless offline template mode
  is confirmed, which only uses the user's own sentences.
- **Verified images only**: an archive image is used only if the vision gate accepts it; otherwise AI art or a drawn map.

## Deliberate differences from the brief
- Own Chrome+FFmpeg frame renderer instead of HyperFrames: per-shot caching, frame QA and GPU flags needed direct control.
- edge-tts is only used for `voice_align.py` (timing estimate when no listener answers); its sound is never in a video. The kit's `models/` folder (Kokoro, Parakeet) is not used by v2.
- SFX and music are synthesised (no licence questions) instead of a downloaded CC0 pack.
- Upstream skills are re-implemented as style packs on the shared kit; their original templates are not executed.
- `speed.py`: every job (`cli.main`) lifts Windows' power throttling (EcoQoS) from itself and all its helper processes, which do not inherit it; below-normal priority keeps the PC usable. `VSTUDIO_SLOW=1` switches it off.
- `runtime.js check()` also reports `covered`: words of a scene that lie under the subtitle (all 202 stagings are free of it, also with the opening zoom).
- `runtime.js fit()`: every canvas remembers where words stand on it (`kit/core.js`); before its first frame a 3D scene is played at four moments and its view is widened (never narrowed, never moved away from what was visible) until every word that comes from the scene's own parameters is whole. `check()` reports `cut` when something is still cut off.
- `looks.sections()`: a one- or two-colour technique (`FLAT`) gives way to full colour in the middle part of a video of about a minute and a half or more.
- **Series signs:** `cta._signs` lays "Part 1/3" over the finished film in `render.assemble` (no scene is rendered again; `sign` in `final.json`), `thumbs.sticker` puts it on the covers, `series.lines` into the texts. `auto.queue` keeps the parts in order, `auto.also` lists videos that are online on one platform only. `ends.other` picks the video of the channel a Short points to (`also` in the storyboard).
- **No coded scenes:** `custom` is not a scene the AI may choose (`story.TRUE` says what to show instead). `story.toys` finds them in older films, `pipeline.real_pictures` (step `real`) has them chosen anew by `story.complete`. `media.in_category` reads the Commons category of a subject, which works while the search is busy.
- **A part once more:** `series.again`; `was` = earlier versions of a part, `over` = those that `series.finished` deletes when the new one exists.

## Antigravity: small requests and the limit (`agy.py`)

- A plain `agy -p` call sends about 20,000 tokens of tools, skills, rules and MCP servers before our prompt. `llm._agy` uses two agents of its own, `words` (no tools) and `eyes` (only `view_file`), with `excludeDefaultComponents: true`, in a home folder of its own (`data/agy`): measured 410 instead of 20,471 tokens for a one-word answer, 6,079 instead of 17,114 for a look at a picture. The model and the prompts are the same. The settings of the user's Antigravity are not touched. A version of `agy` that does not know the agents gets the plain call.
- `agy usage --json` gives the numbers for Settings (`/api/ai`, asked again after five minutes); every account that was signed in keeps its last numbers, and a limit whose reset time has passed counts as full. A limit known to be used up is not asked again: the next free provider answers at once.
- Nothing is judged twice. `doctor.look` keeps its verdict on every scene with a fingerprint of all its picture is made of (`looked.json`, `doctor.prints`) and asks only about changed scenes; the button *Check and fix* starts with a fresh look at everything. Two sheets (24 scenes) go into one question, up to four doubtful scenes into one second look: same pictures, same size; measured on one Short 9,132 instead of 14,820 tokens with the same five findings. `world.watch` does the same for drawn films with the bytes of the frames, `thumbs.make` with the three covers (`judged`).
- `story.redraw` never asks for more scenes than `looks.room` has left, keeps the good ones of an answer and asks again only for the rest. Before, 20 scenes were wanted where 8 fitted, and the whole answer was refused again and again.
- Accounts are changed by the user in Google's own sign-in page: `/api/ai/switch` starts `agy login` (no sign-out first, no code to paste), the page asks every second and a half how it stands (`agy.switching`). The app never holds sign-in data and does not take turns between accounts. An account changed in the Antigravity program counts here too (`agy.ready` notices it).
- The programs of Antigravity can share one sign-in; the mark for that is the empty file `~/.gemini/antigravity-unified-session`. `agy.env` keeps the same mark in `data/agy`, or the small agents would find nobody signed in. `agy.ready` is asked before every request, because `agy -p` without a sign-in opens a page of Google in the browser by itself.

## One narrator from the first word to the last (`voice_gemini.record`)

The same narrator sounds different in another voice model (one film dropped from 123 to 100 Hz after three and a half minutes, because the third part had come from another model after a timeout). So all parts of a film are read by one model: a timeout asks the same model again, a used-up limit starts the film anew with the next one, and recorded parts wait in `audio/part_*.wav` for the next day if no model can finish. `odd` compares pitch and tone of the parts and has the one that stands out read again, once. A line changed later is read by the model of the film; when that one is not free, the whole text is read again.

## What people watch (`market.py`), openings, painted covers

`market.refresh` runs one `search.list` per kind (100 units each, Hindi/India and a few English/US), reads views and subscribers (`videos.list`, `channels.list`), ranks by `heat` (views a day times how far they went beyond the subscribers) and lets the AI turn the best 70 into topics (`idea`, `twin`, `why`, `pull`). `data/market.json` keeps them 21 days. `market.signals` feeds the topic search, `market.take` the daily mode, `market.brief` the writer. `story.openings` rewrites the first three sentences after the fact check and names the first picture (`see`); `story.SLOW` are the scene types refused for shots 1 to 3; `story.dated` refuses an early sentence that begins with a date. `thumbs.painted` paints `thumb.scene` once per video (`media/cover_art.jpg`).

## More like the best videos (`alike.py`) and the maps (`engine/kit/variants_map.js`)
- `stars()` ranks the channel's Shorts by views / (days + 2)^0.5; `fill()` asks the small free services for topics with the same pull (at most 6 times a day), `take()` hands them to `trending.take(like=…)` for the daily videos (setting `alike`). Topics wait in `data/alike.json`.
- `variants_map.js` draws with `KIT.flat` (exported by `variants_flat.js`) on real country outlines. New scene types: `map_gap` (two points and a width) and `map_size` (two countries, equal-area; the page computes the ratio). `story.gap()` turns a measure that does not fit the real distance into a plain map. `blocked` on a `map_route` has one staging of its own, `severed`.
- `web/index.html`: `watch()` follows one job, the one of the video on the screen; `active()` lists all running and waiting jobs every 4 seconds.

## The next part of a Short that did well (`hits.py`)

A Short with at least 100 views and more than the channel's average (from four Shorts on; those younger than twelve hours only count once they have 100) gets one proposal for a further true story; the AI is asked once per hit and never repeats a story of the channel. `make` turns it into a series of two (`series.json`, the old video is part 1 with `video` and `url`), so the "Part 2/2" mark, title, links, last card and playlist are those of any series, and `series.told` gives the writer the text of the part before. If part 2 does well too, the series grows by one. Auto mode makes at most one a day, behind a series that is switched on (`sequels` in the settings).

## The flat voice, subtitles, and other titles

- `voice_gemini.readers()` are the models that may read a film. The last one can be `HOME` (`home_voice.py`: Supertonic 3 with onnxruntime on this PC, files in `_repos/voices`, one sentence at a time, ten people; `LIKE` maps Google's narrators to them). The channel setting `narrator` decides: `google` waits for Google's next day, `both` takes HOME when Google is used up, `home` never asks Google. A voice id `home:M5` or `home:auto` asks for it in one film; `spare_voice` in a request is the button of the waiting box. `SPARE` (the old flat Gemini model) is only recognised in old films. Limits are per Google project; keys of several accounts are not rotated, because Google's API terms forbid getting around its limits.
- `subs.py` sends subtitles with every YouTube upload (own language from `speech`, English from `dub.translate`), at most eight files a day, and never makes an upload fail.
- `titles.py` proposes three other titles for a long film with few views after two days; YouTube only changes when the user clicks one.

## Google Chirp 3 HD (`chirp.py`)

A second narrator behind `voice_gemini.readers()`: model id `chirp3-hd`, off until the user switches it on with a key of its own. Letters are counted before they are sent and given back when Google refuses; nothing goes out past the monthly limit (at most 950,000 of the free 1,000,000), and a film only begins when the month has room for all of it. Wrong key, missing API or billing is said in plain words and blocks it for an hour. `words.json` keeps the narrator (`_chirp`), so changed lines are read by the same one.

## The Instagram version (`insta.py`)

`insta.make(p)` puts `instagram.mp4` together from the same storyboard with `platform: instagram`: `cta.py` draws Follow / Following and leaves the logo out, the last card gets `follow: true`, and its sentence is recorded by the model and narrator of the film (kept in `data/follow_voice`, so the same sentence is only recorded once). Nobody free to read it: the card is silent. All other scenes come from the cache. It is made after a video is finished when Instagram is connected, or at the moment of posting, and deleted once it is online (or after a week). A trouble there never stops a post.

## Diagrams (`engine/kit/variants_flat.js`)

`diagram` explains how something works: 3 to 5 parts with a line drawing each (`ICON`, the same names as `story.ICONS`) in the stagings pipe, track, plan (a chain), loop (starts again) and layers, core. `shape` says which of them fit; `looks.options` picks one that was not used lately.

## The phone (`phone.py`)

The server listens on 127.0.0.1 only. `tailscale serve --http` forwards the private line of the user's own devices to it and writes the asker's account into `Tailscale-User-Login` (Tailscale removes a faked one). `phone.allowed` is the only door: a request without forwarding headers must name this machine (DNS rebinding), a forwarded one must come from the owner's account to a known name while the switch is on. The `X-VStudio` header stays necessary for every POST.

`power.py` holds the two switches for an absent user: lid action and wake timers of the current power plan (charger only, old value kept in `data/power.json`), and an alarm (`SetWaitableTimer` with resume) for `due()`. `power.rest()` (charger out, switch `charger` on, the default) holds back `auto.make`, the next film of `pipeline.daily` and Drive's previews. Measured on an i5-13450HX with RTX 3050, 800 frames: full speed 12 s and 0.13 Wh, Windows' power-saving mode 42 s and 0.23 Wh; so work always runs at full speed.

## The app changes itself (`workshop.py`, `rescue.py`)

A job of the kind `change`: copy the program to `data/workshop/<id>/app`, let `agy` work there with file tools only (no commands; every path outside is refused by Antigravity), then `gate`: syntax, a start on a free port, the locks of the server (`_door`), all tests; tests that already fail in the app as it is do not count. A failed gate goes back to the AI twice. `install` needs the user's click, an idle queue and unchanged originals, and keeps the replaced files in `before/`. `workshop.py`, `rescue.py` and `phone.py` cannot be changed this way. `rescue.py` uses only the standard library, so `undo_last_change.bat` also works when the program does not start.

## Drawn 3D films (`world.py`, `engine/kit/film*.js`)
- Formats `machine` and `tale` (`world.KINDS`), one scene type `film`. `sb['film']` = `{places, cast, models, ink, ready, score}`; every shot's scene says who stands where, camera stops with trigger words, model states and labels. `world.direct` writes both, `world.shot` and `world.bible` replace or refuse what does not exist.
- `world.build_models`: the AI writes one `KIT.model(id, m => {...; return (states, t) => {...}})` per machine (`scene/model_<id>.js`, joined in `scene/film.js`); `check_code` first, then the engine. `world.make`: stills (`preview`), a viewer with marks (`watch`), repairs of scenes and machines, the best version is kept, below 5/10 the video fails.
- Engine: `film_people.js` (people as flat cards), `film_sets.js` (tool box `m`, props, places, toon materials), `film.js` (time line `compile`, camera `aim`/`stop`/`look`, `paint` = colour pass + ink lines from depth, normals and ids + people). The camera avoids walls and people before the lens, widens its lens in small rooms, and `faults()` reports hidden or cut subjects to `VS.check`.
- **A new place, prop, pose or face:** one entry in `PLACES`, `PROPS` (film_sets.js), `POSE` or `FACE` (film_people.js) and the same word in the lists at the top of `world.py`.

## Refused key and notices (`config.py`, `alerts.py`)
- `config.recheck` asks Google (list of models, free) after any "API key not valid" and once an hour. A refused key counts as no key in `config.load()` (`data/key_refused.json`, a hash), so every fallback for "no key" works at once; `load(True)` has it still. `voice.synth` starts over without the key, or raises `Later` when only Google's voice is wanted; `jobs.release` lets waiting videos go when a working key is there.
- `alerts.listing` collects what only the user can put right; no requests, polled by the page once a minute.

## Google Drive (`drive.py`, `desk.py`)
- Two ways, `how` in `data/drive.json`. `app`: `desk.py` finds the folder of Google Drive for desktop, `_copy` puts the film into `AI videos/<project>/` and compares it, `_rest` keeps the other files of the project the same (`files` = size and date per file; the film itself is left out, because here it may be the small preview; nothing is ever deleted there), `bring` fetches a whole project back, `safe` tells `auto.tidy` whether a folder may leave this PC; the film here only gets small once `desk.sent` reads a real Google file id from the stream `user.drive.id` (not documented by Google; when it cannot be read, nothing is ever made small). `key`: the REST API, below.
- Scope `drive.file`, signed in with a key of its own (`own`) or the YouTube OAuth client (`data/drive.json`, locked like accounts.json); personal Google projects only admit the account that made them. `drive.tick` runs in the loop of auto mode: `send` (resumable, size and MD5 compared), `shrink` (asks Drive once more, then puts a 360p preview in place), `full` (fetches the film back). Whoever needs the real film asks `paths.film(p)`; `paths.final(p)` may be the preview.

## Quality gate
- `doctor.look` returns `weak` scenes and a score besides wrong ones; `repair` redraws them once; `check.json` keeps `score`. `pipeline.daily` drops videos under `WEAK`.

## Cartoons (`toon.py`, `engine/kit/toon.js`)
- Format `cartoon`, one scene type `toon`. `toon.js` draws everything on the flat canvas: `ARTS` (5 styles), `PL` places, `TIME`, `ACT` poses, `MOOD` faces, `BEAST`, `THING`, `PROP`, `SET`, `FX`. The same words stand in `toon.py` (`PLACES`, `ACTS`, ...), where the writer reads them; `tests/test_make.py` compares both.
- `toon.write` asks once for a Short (story, cast and pictures together), a long film in pieces. `film` is the cutter (camera never stays, first picture leaves room for the headline), `heal` fills a shot without anybody, `complete` handles typed lines, `again` is the button for another picture. `storyboard.toon = {art, cast, told}` goes to the page as `KIT.data.toon`.
- `KIT.toon.portrait(canvas, character, {t, act, mood})` draws one character; the page uses it (`/toon.js`).

## What the user makes (`presets.py`, `themes.py`, `toon.keep`)
- Files `data/presets.json`, `themes.json`, `characters.json`, `preset_ideas.json`. `pipeline.new` calls `presets.apply` (what is chosen for the video wins over the preset) and stores a copy of the preset in `request.json`, so an old video keeps its recipe. `presets.brief` goes into the writer's prompt. Daily mode: `my:<id>` in `settings.formats`.

## Painted cartoons (`paint.py`)
- FLUX.2 klein 4B (GGUF, Apache 2.0) in `_repos/pictures`, run by `sd-server.exe` of stable-diffusion.cpp (Vulkan) only while pictures are painted. It takes the gate of `vox.py`, so voice and painter never share the graphics card; `pipeline.build` records first, then paints.
- One portrait per character and art (`data/faces`, kept for the next part), then one picture per shot with the portraits as references. The writer's field `picture` describes the shot, `paint.LOOKS` is the art, `paint.words` puts both together. The order is `RECIPE`, a small DGL program: the server's plain `img_gen` route enlarges every portrait to the size of the picture, which took 158 s instead of 13 s per scene on a 6 GB card. Pictures and keys: `media/manifest.json` (`kind: painted`); unchanged shots are not painted again, "other scene" raises `scene.take`.
- `toon.js` `painted()` shows a picture with camera moves, a cut to the face, dust, mist, rain and vignette. No picture: the drawn cartoon (`toon.PLAIN`).
- **A new art:** one entry in `paint.LOOKS`, `toon.PAINTED`, `toon.PLAIN` and `PAINTED` of `toon.js`.

## Free AI services (`pool.py`) and live status (`live.py`)
- `llm` has one more provider, `free`: `pool.ask` goes through the free models of all services with a key, best first (`BEST` by name, minus wrong answers, `judged`), and remembers what a refusal means (`_no`: resting until, not free, too long, no pictures). `chain()` places it after Gemini, or first; with `when = small` the jobs in `LIGHT` try it before Antigravity.
- A wrong answer sends the question to another model and does not use up a repair. `pool.hear` (Whisper at Groq) is believed only when it fits 85 % of the script.
- Keys: `data/ai_services.json` (DPAPI, written by the studio only). Learned state: `data/ai_state.json`. A key is only ever sent to the service it belongs to. **A new service:** one entry in `SERVICES` and `NOTE`.
- `live.doing(service, model, job)` around every request writes `data/live/`; `/api/pool` reads files only. Tests use `tests/fake_ai.py`.

## Free limits (`limits.py`) and safety copy (`backup.py`)
- Every Gemini request passes `limits.used(model)` or `limits.refused(model, code, body)`; the refusal carries `quotaValue`. Days begin at midnight in California. `llm.chain()` puts the user's own models in as `own:<id>`. Keys lie locked (DPAPI) under `_` in `data/my_models.json`.
- `backup.make()` leaves out `_` fields and `backup.NOT`; `backup.back()` accepts only known file names and makes a copy first.

## The story of a cartoon (`toon.py`)
- `story.COMPLETE`, `story.room(seconds)` and `story.HOOK` are shared by all writers. A cartoon reply holds `spine` first, then shots with `beat` (`toon.BEATS`, all needed); `toon.edit` is the second request that repairs opening, missing links, middle and end. It never stops a video: without an answer the draft stays.

## Voices of the characters (`actors.py`)
- `voice.roles` gives every character a person of `vox.py`; `actors.STARS` says which Google narrator plays that person, how many half tones up or down, and how. One request per person holds all his sentences, `cut()` parts them at the silences. A person Google cannot read is played by VoxCPM2.

## The channel page (`front.py`)
- Banner, description, keywords, trailer and Home sections. `put()` runs only after the click and first keeps the old state in `data/channel/before.json` and `before_banner.jpg` for `undo()`.

## The dramatic voices of this PC (`vox.py`)
- VoxCPM2 as GGUF in `_repos/voices/voxcpm2`, run by `llama-server` (Vulkan) only while a voice is recorded, then stopped. `PEOPLE` and `ROLES` are descriptions plus one short take in `engine/voices/*.mp3` that the model itself invented; the take keeps a person the same. `_good` refuses takes that are too short or murmur on; `max_tokens` limits each one.
- `voice.roles` gives every cartoon character its person; `vox.play` records sentence by sentence. `voice_gemini.AT_HOME = (DRAMA, HOME)`.

## Adding an animation
One at a time; the old ones stay. After it `python -m unittest tests.test_studio tests.test_make` must pass.
- **A number, comparison, process or map:** a flat staging in `engine/kit/variants_flat.js`: `KIT.variant('<scene type>', '<name>', {...}, build)` and the name in its one-line `LIST` at the top. `build(K, p)` gets the scene's params and returns `(t, k) => {}`, called for every frame with seconds and 0..1. Look at a neighbour in the same file and use its helpers and colours (`KIT.ui.T`). `looks.py` finds the name by itself and never uses one staging twice in a film.
- **An opening, the end, or like and subscribe:** `engine/kit/variants_brand.js` (openings and ends) or `vstudio/cta.py` (the like and subscribe moment is a small HTML page drawn there); every one needs the words of the film and must leave the subtitles free.
- **A cartoon place, pose, face, thing or effect:** one entry in `PL`, `ACT`, `MOOD`, `PROP`, `SET` or `FX` of `engine/kit/toon.js`, and the same word in the matching list of `vstudio/toon.py`.
- **A change between scenes:** the transition list in `engine/runtime.js` and `TRANSITIONS` in `vstudio/schema.py`.
- Rules: no rings, no toy models, no pink, blue or purple themes; readable on a phone; upright and wide; nothing over the subtitles; the same frame must look the same every time (no `Math.random`, use `K.seed`).

## Where the time of a film goes
Measured on 29 Dec 2026 with a Short of 61 seconds: joining the film 64 s -> 9 s, and scenes drawn again after a repair 10 -> 3.
- `build_video`: scenes, sound mix and subscribe button side by side; then `doctor.early` looks at the files of the scenes BEFORE they are joined while the cover is painted. What has to be repaired is drawn and joined once. `doctor.check(seen=True)` afterwards only listens and measures. If the first score was below `least`, the repaired film is looked at once more, so that no good video is thrown away.
- `render.codecs`: the graphics card writes the finished file (NVENC p3, VMAF 98.4 against 97.4 of x264 veryfast); a PC without one uses the processor.
- `render.shot_key` counts only the photos of the film. The painted cover in the same folder used to make every photo scene be drawn again.
- `cta._drawn` keeps the drawn subscribe button in `cache/cta`.
- `pool.ask`: small jobs wait 90 s at most, a second service is asked after 12 s, and one that was late twice is left out of small jobs for six hours. Before, four silent services cost 16 minutes a day.
- `util.swap`: moves that Windows refuses for a moment (virus scanner, Drive sync) are tried again instead of ending the film.
- `variants_flat.js bed`: the photo behind words and diagrams is plainly visible, its brightness set from the photo itself. "Only words on a dark ground" was the most frequent complaint of the check.

## What drawn 3D films may cost
A drawn film needs several times as much of the free Antigravity amount as one with photos (the code of every machine, staging, a look at every scene). On 28 Dec 2026 three of them used more than half of a day's tokens and none was finished, because the built-in furniture of a place (the bench of the court, the counter of the bank) stood in front of the machine and no repair by the AI could change that.
- `film.js clearRoom` takes away furniture that stands inside a machine, in front of it or around a standing person, with everything that lay on it. No AI involved. `sb.film.clear = false` switches it off.
- `world.make` ends the repairs when the last one gained less than half a point, and looks with the medium model like every other check. `world.Weak`: `daily` does not try that film again and takes no second drawn one that day.
- `agy.low()`: under 25 % of the five hours or 10 % of the week, `daily` starts no drawn film.

## The first seconds and the second opening
- `opening.py`: `show` (first shot = photo, no dark card in the first two, no two quiet cards in a row) sets `sb.opening`; without it a film is an older one and is drawn as before. `drawn` tells `runtime.js` what to do (`shot.hook.full/cut/lift`), `opener` there draws it. `cuts` only takes pictures of the same subject.
- `story.openings` returns the best and, in `meta.alt`, the second-best opening. `opening.plan` checks that it replaces whole first lines, `dress` plans its shots together with the others (no extra AI call), `split` moves them to `sb.alt` (ids `x01`..). `both(sb)` = film + those shots, used by `voice.synth` (one recording) and the search for photos. `sure` drops it when the first lines were edited.
- `swap(p)`: exchanges the first shots, renames photos and voice clips, writes the new `_take` (`voice.take_key`), so nothing is recorded again. `preview` draws `opening_b.mp4` at the end of a build.
- `learn.stay` = engagedViews / views of a Short. `audienceWatchRatio` at second 3 is above 1 because of replays and says nothing about swiping.
- `show.py` (`data/show.json`): the mascot's series is a normal series with `show: true` and no fixed number of parts (`of` = 0). `pipeline.daily` asks `show.today(day)` first.

## The decision, the talk of two, the mascot
- `decide.py` (format `decide`): the story is written by `story.tell` like any other; `places` asks once where it has to stop, `insert` puts the card (scene type `decide`, `engine/kit/variants_decide.js`) into the finished storyboard. It is a card with a clock, so `quiz.is_quiz`, `hold`, `holds` and `sounds` cover it.
- `talk.py` (`opts.talk`, `opts.friend`): `add` puts short lines of a friend between the finished lines (one line = one shot), `mark` sets `shot.by = 'friend'` and `sb.talk`. `voice.roles` gives these lines to another person; `actors.play` records what one of them says without a break as one piece (`blocks`). `vox.talk` tells the voice code that it is not a cartoon.
- `mascot.py` (`data/mascot.json`): `attach` runs last in `story.finish` and sets `shot.guest`; the character is copied into `sb.mascot`, so old films stay as they are. Drawn by `KIT.toon.guest` on the top layer of `runtime.js`. `BUSY` lists the scenes where he would stand in front of writing.
- `market.py`: `questions` turns the searches with the day and with every press, `_show` keeps what was seen in `past`.
