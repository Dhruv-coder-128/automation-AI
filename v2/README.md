# Video Studio v2

One sentence in, a finished video out: an upright short (1080x1920) or a wide 16:9 film (1920x1080) with chapters, 30 fps, -14 LUFS. No paid API needed.

## Start

| What | How |
|---|---|
| Web app | double-click **start_app.bat** -> http://127.0.0.1:8770 |
| 3 videos every day by themselves | in the app: **My channel** -> Ask me first, or Full auto |
| 3 videos now | the "Make today's videos" button, or double-click **daily_3_videos.bat** |
| CLI | `vstudio health`, `vstudio new "idea" --format history --auto` |

**Updates:** `start_app.bat` always opens the newest version. If an older one is still running it is replaced, but never while a video is being made; an open app also restarts itself after an update as soon as it has nothing to do. The page says so in an orange bar when it and the program do not match.

The first launch needs nothing to install: it reuses the venv, voices, three.js and fonts in `..\_repos\claude-animation-skills\kit`.

## Make a video from a topic: three picks
1. **Kind of video.** How Machines Work and 3D Story (see below), Body Diagnosis, History, Life Story, How It Works (machines, science, why things happen), What If, Scale & Space, Animals & Nature, Map Explainer, Money & Mindset, Case File, This vs That, Quiz. These use the built-in scene library, which is fast.
2. **Topics.** Tick as many as you like (each becomes its own video, made one after another), or type your own in any language. "Trending today" reads live Google Trends and Wikipedia. **Other ideas** always brings new ones: a topic you have passed over, or one you already made a video about (even a deleted one), never comes back.
3. **Language, voice, length.** 30 s to 3 min gives an upright video for Shorts and Reels; 5, 8 or 10 min gives a wide film with chapters for YouTube. Press the play button to hear a voice. (3 minutes is the limit for Shorts and Reels, so "3 min" aims a little lower.)

**Customize** (open it below the length) holds what you may want to decide yourself. Without it everything is automatic, which is best for a channel:

| Choice | What it does |
|---|---|
| Pictures | mixed, mostly real photos, or mostly animation |
| Voice speed | calm, normal or fast; inside a video and from video to video it stays even |
| Music | fits the story, one mood of your choice, or none |
| Questions to the viewer | off: no question in the opening, the story, the titles and the description |
| Subtitles, subscribe animation, intro and outro | each on or off |
| Colours and letters | new every time, or one fixed look |

Your choices are remembered. The daily videos have their own under **My channel > What is made, and when > Customize the daily videos**.

The viewer is always addressed with respect: **aap** (Hindi, Hinglish) and **tame** (Gujarati), never tu or tum. Your own script is not changed.

The story is written as one whole text first: hook, who and where, what is at stake, what happens step by step, the turn, the decisive moment, what became of it, payoff. A text with a missing part or the wrong length is sent back. A second pass checks facts and holes in the story, and a story that is still too short is written longer. Only then are the pictures chosen. The number of words follows from the one speed at which every video is told, so it fits the length you picked.

An upright video always stays under three minutes, whichever voice reads it; a longer one would not be a Short.

**Long films** are planned as 5 to 8 chapters first, each chapter is written from several Wikipedia articles, and then the whole text is checked once more. Chapter times and sources go into the YouTube description. Long films go to YouTube only.

## Any Topic: when no kind fits
You have an idea ("history of Junagadh") and do not want the History look for it? Pick the card **Any Topic**. Type anything; the studio reads what the topic is about and mixes freely from everything it has: real photos and clips, maps, numbers, timelines, comparisons, lists, lettering. It may use every one of the 24 looks.
Nine more kinds that stand on their own: **City & Place**, **Top 5**, **True or False**, **Where It Comes From**, **Rise & Fall**, **One Day In...**, **Hidden In Plain Sight**, **Why We Do It** and **The Near Future**. Each has its own way of telling, its own opening, voice, topics and hashtags. All ten work from 30 seconds to 10 minutes, in Series, in presets and in the daily videos.

## The helper in the corner
The round button at the bottom right answers questions about the app and about your videos, in the language you type: "limit pati jay to shu thay?", "how do I post this video?", "Junagadh par kevo video banavu?". It knows this guide and what the app is doing right now (videos being made, what waits for your yes, what is left of the limits, what needs attention).
- It can put buttons under an answer: open the right page, or lay a topic ready with the fitting kind and length. **Nothing is made, uploaded, deleted or changed until you press the button yourself.**
- The small free Gemini model answers first, then the other free ones, so questions hardly touch the Antigravity limit. When no AI answers, it shows the fitting part of this guide.
- Never type a password or a key there. If it looks like one, it is not sent to any AI.
- Switch it off: Settings > This app.

## Drawn 3D films: How Machines Work, and 3D Story
The look of the big explainer channels: one drawn world, cut-open machines that really move, simple people with real feelings, and one camera that glides through it and arrives on the word that names what it shows.
- **How Machines Work**: how a lift, a parachute, a lock, a fridge works. It starts with the impossible moment and then lets you build the thing.
- **3D Story**: a true story that nobody believes, played by the same people from beginning to end.

For every film the AI builds new machines and a new world, then looks at its own pictures, gives marks and repairs what is weak. A film that stays bad is not finished at all. This takes about 20 minutes for a Short and more of the Antigravity limit than the other kinds. Best up to 3 minutes. On My channel you choose how many of the daily videos are made this way (**Drawn 3D films among them**).

## Quiz, and This vs That
Two kinds of their own next to the first six.
- **Quiz:** a dare, then questions with three answers and a 3 second countdown. A second AI solves every question blind with Wikipedia open; when it does not find the same answer, the question is thrown away. The last question stays open, so people write their guess. Its answer stands on the page of the video: post it a day later as a pinned comment. A quiz is always a Short, and no question is asked twice on your channel.
- **This vs That:** two things against each other, with a race of the real numbers. Six different stagings.

## Cartoon stories
Pick **Cartoon Story** or one of the cartoon presets. The first six follow what small Hindi channels had success with in December 2026: Parivar ka Sach, Gaon ka Bhoot, 90s ka Gaon, Ajeeb Sheher, Ab Kya Karein?, Mahabharat ke Veer.
- **Look:** every scene is painted new, like a picture of an animated film (3D film, hand-painted film, clay, inked comic, watercolour, dark film). The painter works on this PC, without a key or a limit. Get it once under **Settings > Cartoon painter on this PC** (5.2 GB, needs a graphics card with 6 GB). A Short of 15 scenes takes about 4 minutes longer than a drawn one. Without the painter, or when a game uses the card, the cartoon is drawn in one of the simple styles.
- **Voices:** every character has a voice of its own, the voice you choose tells the story. An older cartoon with one narrator has the button **Give every character a voice of its own** on its page.
- **Cartoon** (the box under the topics): look, kind of story, whether the characters speak themselves or one storyteller tells it, the lesson, and your own characters.
- In parts: open **Series**, choose Cartoon Story or a preset. The characters stay the same through all parts.
- Your own script works too: write the names in front of the lines or simply tell the story.

## Aap Hote To? (the viewer decides)
Choose **Aap Hote To?** as the kind of video. The viewer is the person in a true story. Just before the decision the film stops, A and B are on the screen, three seconds run, and then the story tells what really happened. The question also goes into the first comment, so people write A or B. A Short stops once, a film of 90 seconds or more twice, a long one up to three times. Your own pasted script never gets such a card.

## Told by two
**Customize > Told by two**: a friend sits beside the narrator, asks what every listener wants to know, and the narrator answers. The story itself does not change, only short lines are added. The friend's voice can be chosen; with a mascot it is the mascot who asks. It takes one more Google recording per video. Not for cartoons, quizzes and your own scripts.

## The mascot of the channel
**My styles > Mascot**: one character that jumps into every new video for a few seconds. Choose a ready one, one of your characters, or draw a new one, and decide how often, which side, how big, with or without a speech bubble, and which words. Off until you switch it on; under **Customize** it can be left out of a single video. Videos that exist never change.

**A series of his own** (same page, below): cartoons in which the mascot is always the hero. The AI plans four episodes at a time, you can change every idea, choose how often (once a week, twice a week, every day), the day, the kind of story, the drawing style, language and length, or press **Make episode now**. It needs auto mode to run by itself and is off until you switch it on.

## My styles: new kinds of video without a programmer
Open **My styles**. Everything here belongs to you, needs no Claude, and stays through every update.
- **Presets:** write one sentence ("Gujarati gaam na be kaka ni comedy") and press **Make preset**. The studio writes the recipe: how it is told, sixteen topics, style, music. Change what you like and save. It appears on the start page, in Series, and under **Kinds of video** in My channel, so the daily mode can use it. New topics are found when the list runs low.
- **Characters:** put together a person, an animal, a thing or a ghost, watch it move, give it a habit and a voice. Tick it in any cartoon.
- **Colours:** background, strong colour, letters. Choose the theme under Customize or inside a preset. Colours that could not be read are corrected.
- **New animation:** describe it; Antigravity programs it in a copy of the app, tests it and shows it. It goes in only when you say so.
- **Save mine as a file** and **Import a file** carry all of it to another PC.

## A series in parts
Home > **Series**: write one big subject, choose the kind and 3 to 6 parts, press **Plan the parts**. You can change every part before it is made. Each part is a full story of its own; its last sentence asks the question of the next part, and the last card says to subscribe for it. The title says "Part 1", "Part 2" ...
Press **Make part 1**, or tick **Auto mode makes one part a day**. With the extra permission (see My channel) the parts also go into one playlist.

## Shorts from a long film
Open a finished long film and press **Make 1, 2 or 3** under *Shorts from this film*. The AI looks for the strongest moments and writes one new opening sentence for each; the words, the recorded voice and the photos are the film's own, so it needs only one small voice request. The pictures are drawn again upright in another look. The last card says that the whole story is on the channel, and when the film is online its link stands in the text.
Auto mode does this too (**My channel** > What is made, and when > *Shorts cut from the long film*), counted inside the videos of the day.
After the upload, open the Short in YouTube Studio and choose the film under **Related video**. Only you can do that; then one tap leads to the film.

## What people watch right now
**New video > What people watch** asks YouTube which Shorts (or long videos) of the last three weeks were watched most, in every kind this app can make. It shows the views and how many times more that is than the channel has subscribers: a small channel with millions of views was carried by its topic. For each one there are two topics to tick: the same one, and a similar one nobody linked to it yet. Only titles and numbers are read; the story, voice and pictures are made new, so nothing is copied.
- A new list comes once a day, **Look again** asks up to three times a day (about 1,700 of YouTube's 10,000 free units each time).
- **I saw a good reel or video** takes a link. YouTube tells the title; Instagram tells apps nothing about other people's reels, so add a few words.
- The daily mode takes most of its topics from this list. Switch: **My channel** > Where ideas come from.
Every day the page shows other videos, and **Show new ones** brings the next ones at once. What was shown before stays away for 150 days. New searches at YouTube are limited to three a day, because the free quota is also needed for uploads.

## More like your best videos

At the top of Home stand your Shorts that got the most views in the shortest time (at least 100 views, not older than 45 days). Under each are new topics that pull the same people for the same reason: after "Siliguri Corridor" for example other narrow places on which something huge depends. Tick one, press Create video. **Other topics** turns the shown ones down for good.
The daily videos use this too: My channel > settings > **Of these, topics like my best videos** (None, 1, 2 or All; at first 1). The others stay mixed, so that you find out what else works.
**Map Explainer** has 41 topics of its own and 17 new map animations: measuring a narrow place, the true size of two countries, a road that is cut, a flight from the world down to the spot, and more. A map never shows a measure that does not fit the real distance.

## Make a video from your own script
Open the **My own script** tab and paste:
- **Only the narration.** It is used word for word, in the language you wrote it; a matching scene is chosen for every sentence.
- **Narration and scenes.** Write `Scene 1`, `Visual: ...`, `Narration: ...` (or VO, Voice-over, [picture in brackets], time codes). Your pictures are used. What the library cannot show is built as a new 3D scene, which takes a few minutes more.
- **Only scene descriptions.** The narration is written for you.

A script of more than about 620 words becomes a wide film (up to 15 minutes).

The page shows the language it found, the number of words and the expected length before you start. If the button stays grey, the text next to it says why (for example fewer than 12 words).

**Several videos at once:** the list *Being made* at the left shows every video that is being made or waits, each with its own bar. Click one to see its steps; the others go on. With more than three, the first two are shown and *+ 2 more* opens the rest, so that *Recents* below always keeps its place.

## Every video looks different
Before a video is made it gets its own "director". All of this is chosen anew, and nothing may be the same as in the two videos before it of that kind:
- **look** (24: colours, lettering, map style; warm, green and neutral ones, no pink, blue or purple)
- **layout** (8 upright, 3 wide), **subtitles** (7 upright, 5 wide), **camera** (10) and transitions
- **music** (composed on this PC, another tune for every video) and sound effects
- **narrator and way of speaking** (5 voices for each kind of video, 6 tones)
- the first picture, and the animation of every shot (the one used longest ago is taken)
- the design of the **thumbnail**, of the opening, and of the like and subscribe moment (6 designs)

**No animation comes back in a later video either** (since January 1, 2027). Photos, clips, portraits, big words, numbers, years, quotes, lists, comparisons and the main maps are put together anew for every shot, from a shape, an entrance, a movement, a ground, a colouring and details; there are thousands of mixtures of each, over 200,000 for photos. Each video keeps its list, and a mixture from the last 150 videos is never used again. The rarer scenes (bars, charts, scale, flow, document, body, diagram, the width and size maps) have a fixed number of animations: there the one used longest ago is taken. The outro is the sign of your channel and stays similar on purpose.
**Changes between two scenes:** 18 more (slats, shutter, clock hand, page, brush, curtain, planks, burn, pixels, fold ...). One video uses a few of them, and the next ones take others.
**Inside one video no animation comes twice.** In a Short (up to 3 minutes) every one is used once; in an 8 minute film one may come back no sooner than about two minutes later. When the story planner asks for the same kind of picture too often, those sentences get another scene before the video is made.
**Real photos carry the film.** About half of the shots show the real thing, person or place, in 27 different ways (it slides in as layers, opens through shutters, is scanned, developed, torn into strips ...). The graphics in between are built from the photos of the same film.
**Gone for good** since the update of December 24, 2026: peg people and other toy models, coins, dominoes, the iceberg, speedometers, conveyor belts, all orbit, pulse and target rings, and paper or paint effects over the picture. Older videos keep them until you rebuild them with **New look**.
**The picture changes its face on the way.** A Short of a minute or more has 2 to 4 sections and a film has its chapters, each with another layout, camera and colours. A shot of more than about 5 seconds gets a second camera angle at a word.
**Every chapter of a film is told in its own way** (detective, eyewitness, duel, countdown, wrong guess, what if ... 12 ways), and the next film gets other ones.
**Things fit the time and place:** a story from 1872 gets a sailing ship and wooden barrels, one from 1912 a steamer. An organ that comes back is seen from another side. Two countries far apart are joined by a flying line, because one map cannot show both.
A video from before December 24, 2026 gets all this the first time it is built again (**Fix the timing** or **Rebuild video**). Its words and voice stay.
Not happy? In **Script and scenes** press **New look** (whole video) or **Other animation** (one shot), then **Rebuild video**. Neither uses AI quota, and the voice stays.

## The first three seconds, and your channel in the film
- **Opening:** the first frame is already a full picture with the question of the film in large letters (most people see a Short without sound first), and the picture jumps at two words of the first line. The story writer must put the shock into the first three words.
- **Like and subscribe:** one short drawn moment with your logo, your channel name and soft clicks: once in a Short (twice from 2 minutes on), twice in a long film. Never in the first 9 seconds, never over the intro or the outro, and always where the picture has the least writing.
- **Intro (long films):** the film still opens with its strongest sentences, because these hold the viewer. After 10 to 20 seconds comes a short title card: your logo, your channel name, the title of the film and one spoken sentence.
- **End of a Short (since January 1, 2027):** your logo, your channel name and the button come over the picture of the last sentence, and the last word runs straight into the beginning again. Why: on this channel about half of the viewers who were still watching left when the outro card came, and Shorts without it were played again more often. A part of a series names the next part there. You want the card back? **Customize** > **End of a Short** > **Outro card of its own** (for the daily videos: My channel > Customize the daily videos). Videos that exist stay as they are.
- **Outro (long films):** a last card with your logo, your channel name and the subscribe button, and one spoken sentence. It stays 10 seconds or more and has a field for the next video on the right: in YouTube Studio open the film > **End screen**, put a video element on that field and a subscribe element on your logo (YouTube allows this only by hand, in the last 5 to 20 seconds: [YouTube Help](https://support.google.com/youtube/answer/6388789)).
- **Every length is a whole story** (30 s to 10 min): the size of the story is chosen to fit the time, so who it is about, what they want and why, what happens, the turn and the end are always there. Cartoons plan the story first, and an editor reads the lines once more, writes five openings and takes the strongest. Your own script is never changed.
- **Your own numbers decided this:** half of all strangers left in the first seconds, and one in six more when the third sentence was a date, a village or a map. So a second writer makes six different openings for every story and the strongest is taken; no opening sentence begins with a date; the first three pictures show the thing itself in action, never a map, a year or a text; and the answer is kept until the last quarter. When no real photo of the first moment exists, that moment is painted on this PC.
- **The first three seconds:** the first sentence has 5 to 9 words and starts in the strangest moment; painted cartoons cut to a second picture frame within 1.3 seconds.
- **Drawn 3D films use the free limit most.** A film whose pictures do not get good enough is no longer tried again and again: the next topic of the day gets real photos. When little of the limit is left, no drawn film is started. How many a day: My channel, setting for drawn films (0 = none).
- **Only good videos are offered:** My channel, setting "Only offer videos with a score of at least" (any, 4.5, 5, 6), with the scores of the last videos below it. A video under your line stays in the Library and another topic is made.
- **A bright picture first:** every new film opens with a real photo of the thing itself over the whole screen, never with a dark card or a text. Two other pictures of the same subject flash up within the first three seconds. Films that exist stay as they are.
- **Two openings:** the second-best opening is written, spoken in the same recording and drawn as a short preview. On the page of the video you see A and B; **Use B instead** puts the other one in without a new recording. Not for your own scripts, and not in full auto, where nobody would look. Both things have a switch under **Customize**.
- **Who stayed:** My channel shows how many of the people who were shown a Short did not swipe on at once (YouTube's "engaged views" divided by its views), and which way of beginning keeps the most. The next openings are written with that. There is no official limit at 1,000 views; YouTube shows a Short to a first group and goes on when enough of them stay.
- Every new long film ends with the outro, after a short silence for the last sentence of the story; a Short signs on its last picture.
- Intro and outro have 4 designs each, in the colours of the film. They are ordinary lines on the script page: change the words or delete the line there. Videos made before this keep their old beginning and end. Switch: **My channel** > What is made, and when.
- **Logo:** small in the corner, outside the area where text stands. Both come from the **Channel kit** and can be switched off under **My channel** > What is made, and when.
Older videos get them when they are rebuilt.

## Thumbnails
One of the three thumbnails is painted on this PC (when the free painter of the cartoons is installed): the most dangerous or impossible moment of the story, which no photo shows, with two or three huge words. The other two use real photos. Switch: **My channel** > Where ideas come from.
Every video gets three thumbnails in three of eleven designs, with its own words and with real photos looked up only for them (the person, place or event itself). Each photo gets a mark for how well it shows the topic without a word; pictures that are only a comparison are not used. Videos about the body use the 3D organs. The app looks at them and marks the best; click another one on the page of the video or on **My channel**, type your own words, or press **3 new designs**. The chosen one goes online with the video.
YouTube takes thumbnails from this app only after the phone number of the channel is verified (youtube.com/verify, free). Thumbnails refused before that are sent again by themselves twice a day for two weeks.
Older videos get theirs with **Draw 3 thumbnails**, or by themselves just before they are uploaded.

When it is done, the page has the video, the title, a YouTube description and an Instagram caption, each with a Copy button. The description is short: what the video is about (the first sentence is written for the part people see before they tap on more), a question for the comments, the chapters of a long film, your channel (below a long film as a link that asks to subscribe), one line of names for photos whose free licence asks for it (CC BY, CC BY-SA, GODL-India), and at the end 20 to 25 hashtags that fit the video, the subject first (Instagram allows five, so it gets the best five). The tags hold the searches people type, also in Hindi or Gujarati letters and with a common misspelling; YouTube says that is what tags are for, and that title, picture and description matter more ([YouTube Help](https://support.google.com/youtube/answer/146402)). YouTube shows up to three of them beside the title and ignores or punishes long, unrelated lists ([YouTube Help](https://support.google.com/youtube/answer/6390658)).
## Change the script of a finished video
Open **Script and scenes** on the page of the video. There is one box per scene: what stands there is what the narrator says and what appears on the screen.
- **Change a line**, press **+ Add a line here**, or **Remove** one, then **Rebuild video**. A new line gets its voice text and a fitting scene by itself; several sentences in one box become several scenes.
- Only what changed is recorded, by the same narrator, and only changed shots are rendered again.
- What you typed is not lost when the page refreshes itself.

## Google Drive
The whole folder of every finished video (film, photos, sound, story) goes into the folder "AI videos" in your own Drive. It can be the Drive of another account than the one of the channel, for example your main one with the big storage.

**The easy way: Settings > Google Drive > Install Google Drive.** That is Google's own free program (275 MB). Sign in to it with your main account, come back and press **Use this Drive**. No key and no Google project. The program does the uploading, so it has to run on this PC.

**A video is gone from the PC?** Settings > Google Drive lists what is in Drive but not here: press **Bring back**. Or copy its folder from Drive into `v2/output` yourself, without changing its name; it is in the Library again. Deleting a video in the Library never deletes it in Drive. Changes (a new cover, new sound) are copied to Drive within about ten minutes.

In Windows, G: often shows the size of this PC's own disk instead of your plan. The real numbers: https://one.google.com/storage

(With a key, only the film itself is sent, not its folder.)

**The other way: With a key.** A Google project for personal use only lets in the account that made it, so that account gets a small free key of its own; the card shows the steps, once, about 3 minutes. It also shows which account is connected, and **Use another account** changes it. You choose how long the full video also stays on this PC: until it is posted (at most 2 days), only until Drive has it, or always. The PC then keeps a small preview, only after size and checksum of the copy in Drive were compared. For posting, the full film is fetched back by itself. Older videos are only moved when you tick it. The studio sees nothing in your Drive except its own files.

## When something needs you
A yellow-edged box at the top of every page says what is wrong in plain words and has the button that helps: the Gemini key is refused, Antigravity is used up, YouTube or Instagram want a new sign-in, Google Drive is closed or stands still, the disk is full. Google can switch off a key at any time, for example when its project is deleted. Then videos do not fail any more: the voice of this PC reads them (or they wait, when you chose only Google's voice), and a new key is tested the moment you paste it.

## Battery
**Settings > Battery.** The daily videos are only made while the charger is in: one video takes about a tenth of a full battery. Pull the charger out and the video being made is finished, the others wait and go on by themselves later. Videos you start yourself are always made. Slower rendering was measured too and is not offered: it needed more energy for the same video, not less.

## On your phone, from anywhere
**Settings > On your phone.** Install Tailscale on the PC and on the phone, sign in with the same account on both, press **On**, and scan the code with the camera. It is the same app: a video started on the phone is on the PC and the other way round. The PC has to be on with Video Studio open; the switch *Keep this PC awake* helps. **Go on working with the lid closed** lets you close the laptop (charger in, on a hard surface) and use everything from the phone. **Get up from sleep by itself** wakes a sleeping PC for the daily videos, for a voice that is back and at posting times. Both change one Windows setting and put it back when switched off. A PC that is shut down can do nothing; videos already sent to YouTube still go public at their time. Nobody else can open it: the app still listens on this PC only, and lets in only your own Tailscale account. (Tailscale's free plan is for personal, non-commercial use.) Signing in to YouTube, Instagram and Antigravity is done on the PC.

## Change the app without a programmer
**Change the app** (left side): write a wish or a mistake in your own words, in Gujarati too. Antigravity changes a copy of the program. Then the copy has to start and pass all tests. Only when it does, you get the button **Put it in**, and later **Take it back**. If the app does not open after a change, double-click **undo_last_change.bat**. Your videos, keys and sign-ins are never in the copy. It uses your Antigravity limit.

## Check and fix
The last look at every finished film also gives marks (0 to 10) for how watchable the pictures are, and has the weakest scenes made again: only words in a box, a photo that does not fit, the same picture twice. A daily video below 4.5 stays in the Library and is not offered for posting; another topic takes its place.

After every build the app watches and listens to the finished video from start to end and repairs what it finds. The same thing is behind the button **Check and fix** on the page of every video, also of older ones. It looks for
- a subtitle where nobody speaks, a word the voice left out, a sentence said twice, voice and subtitle more than half a second apart, a long silence;
- an empty picture, a picture that contradicts its sentence, cut-off text;
- an animation that comes twice, wrong loudness, picture and sound of different length.

Wrong sentences are recorded again, wrong scenes are replaced, and the video is built once more. The box says what was found and repaired, or what could not be repaired. An AI does the watching: it finds most mistakes, not every one, and it does not check facts, so look at the video yourself before you post it.


## Voice
Two narrators, both free. You choose under **Voice** when you make a video, and for the daily videos under **My channel > Narrator**: Google only (waits when the daily limit is used up), Google first and then this PC, or always this PC. One film is always read by one voice.
- **Google Gemini:** the most expressive one. It needs your free Gemini key (Settings) and has a daily limit.
- **This PC, dramatic (VoxCPM2):** seven storytellers with real feeling (a gravelly man, an epic one, a thriller one, a warm one, a young one, an emotional woman, a lively woman) and nine character voices for cartoons (boy, girl, grandfather, grandmother, beast, small animal, villain, sarcastic woman, funny uncle). Free, without a key, a limit or the internet, licence Apache 2.0. Hindi, Hinglish and English; Gujarati with a Hindi accent. Needs a graphics card with 6 GB; while a game uses it the simple voices read. Download it once in Settings: 3.6 GB, about 2.7 GB stay in `_repos/voices`. No voice imitates a real person: the model invented all of them.
- **This PC, simple (Supertonic 3):** ten people, men and women, without a key, a limit or the internet. Hindi, Hinglish and English; Gujarati has a Hindi accent. Downloaded once in Settings (about 400 MB, into `_repos/voices`). Its licence (OpenRAIL-M) allows commercial use and wants viewers to know that the voice is made by a machine; the description of the video says so.
- A video that waits for Google has the button **Make it now with the voice of this PC**.

How Google's voice is used:
- It reads the whole script in one take (long scripts in parts, by the same voice), directed for the kind of video. The finished recording is then listened to by a second free Google model that writes down when every word is said. Scenes are cut and subtitles are placed from that, so every scene has its own sentence. A take that left out words is recorded again.
- **Said twice:** now and then Google's narrator says a sentence twice or adds one of its own. That is found and cut out, so no picture stands still for ten seconds.
- **Length:** the story is written long enough, so the voice is never slowed down (that made it sound dull). It may be played up to 6 percent faster at the same pitch to fit the length. Your own script keeps its natural length.
- **One speed:** Google reads one film quickly and the next one slowly. Every recording is measured in syllables per second, and stretches that are too fast or too slow are brought to the same speed, at the same pitch.
- **Studio sound:** the voice is cleaned and evened out like in a documentary (less rumble and hiss, every line equally loud), and the music stays clearly below it, a little higher in the pauses.
- **Daily limit:** Google gives about 10 recordings a day per model, and four recording models are used one after the other. A Short needs 1 or 2 recordings, an 8 minute film 5 or 6. The day at Google begins at about 13:30 in India (12:30 in summer). Google's two live models are not used any more: they are made for conversation, sounded different every time and added words.
- **When all of it is used up the video waits.** Its story and scenes are kept, the page says when the voice is back, and the video goes on by itself as long as the app is open. **Try now** and **Do not wait** are next to it.

Under a finished video the page says which voice was used and how many words were heard in the right place. **Fix the timing** appears when an older video has scenes and voice apart, or a sentence said twice: same voice and words, a few minutes. When Google's listener is busy the timing is an estimate, the page says so, and the same button repeats the check later.
Older videos that were read by a plain voice or by a live model have the button **Record it with the best voice**.

For Hindi, Hinglish and Gujarati the narrator reads the line in native script; the app writes that text itself.

**Voicebox** (if installed) is not used: its Hindi voices were rated lower than Google's in a blind comparison, and it has no Gujarati.

## In English, for viewers from other countries
- Title and description are written in the language of the video. They also go to YouTube in English; people who use YouTube in English see that.
- **YouTube speaks English by itself:** Hindi and Hinglish videos are sent as Hindi, which YouTube's automatic dubbing turns into English ([YouTube Help](https://support.google.com/youtube/answer/15569972)). Switch it on once: YouTube Studio > Settings > Content > Automatic dubbing. If the switch is missing, YouTube has not opened it for the channel yet. Gujarati is not supported.
- **Make the English voice** on the page of a video: the same story told by an English narrator, exactly as long as the video, with the same music, plus subtitles. Upload it in YouTube Studio > Languages > the video > Add language > English > Dub > Add ([YouTube Help](https://support.google.com/youtube/answer/13338784); the channel needs "Advanced features").

## Real video clips (off until you switch it on)

Tick **Use real video clips (free archives)** when you make a video, or **Real video clips from free archives** in **My channel** for the automatic ones. The app then looks for real film that fits single sentences, checks four moments of every film, and shows the good ones in one of four stagings (full picture, film reel, old TV, projector).

- Up to 4 clips in a Short, up to 10 in a long film; a long archive film can serve three sentences, each time with another moment. When nothing fits, the drawn scene or the photo stays. A story about something nobody filmed gets none.
- Sources: Wikimedia Commons, NASA and the Prelinger Archives: only films that may be used on a channel that earns money. The names go into the description by themselves.
- Never from YouTube, Instagram, films or TV news. Those belong to somebody: a claim takes the money of the video, three strikes close the channel, and YouTube does not pay for reused clips.
- It takes about 1 to 2 minutes longer per video, and two more questions to the AI.

## Sound and pictures
- Sound effects are rationed: a hit on the hook, the strongest cues at the twist and payoff, about one every 10 seconds, never pops or clicks on every shot.
- Real pictures: the pictures of the matching Wikipedia articles, then every picture on Wikimedia Commons that carries the name, then Openverse. Photos of the Indian government (licence GODL-India: earning allowed, with name and link) are used too, so Indian people and events get real photos. A face is framed by a box the AI marks around the head. The AI picks by title and description, then looks at each one and says what it shows, what is written in it and how well it fits the sentence; fixed rules refuse a wrong subject, a face without that person's name, another ship's or shop's name, maps, diagrams and graves. A photo of a person is only used for that person, and a view of a town or region only when the sentence is about it. A refused picture gets one replacement, then the same true photo is used again in another animation, then the AI picks a drawn scene that fits the sentence. It is still worth a look before posting. Pictures made by an AI that libraries list as photos are refused.
- Wikipedia allows an unnamed app 10 requests a minute. Put a public link to you (for example your YouTube channel) in Settings and it allows 200; the link is sent to Wikipedia only.
- AI pictures (Pollinations) are **off** by default because they looked fake; when no real picture fits, a drawn scene is used. You can turn AI pictures back on in Settings.

## What costs money: nothing

| Part | Uses | Limit |
|---|---|---|
| Story, fact check and choice of pictures (3 to 6 short calls per video), scene code for scenes you describe and for the slower styles | Antigravity CLI (`agy`, your login) | your Antigravity quota (not unlimited): **Settings** shows what is left, for every account you have signed in with, and has a button to change the account. When it is used up, the free Gemini key goes on by itself |
| Backup when quota ends | free Gemini key (optional) -> local LM Studio model | LM Studio has no limit; it is slower and weaker |
| Voice | Gemini free key | daily limit set by Google |
| Images (history) | Wikipedia, Wikimedia Commons, Openverse, NASA (Pollinations AI art only if turned on) | free services, rate limited |
| Rendering, music, sound effects | your PC | none |

Paid providers are in Settings for completeness and are never picked automatically.

## Modes
Everything runs by itself. Tick **Show me the script before the video is made** to read and change it first.

## CLI stages (each is resumable)
`health` `new` `plan` `voice` `assets` `code [--shot s03]` `snap` `critic` `render [--shot s03]` `build` `daily` `publish` `clean`

## Time per video
While a video is made, the app tells Windows not to put its helpers on the power-saving part of the processor, as it does with programs in the background; the last encoding takes about a third of the time then. What you do in front keeps its priority.
Measured on this PC (December 2026), from pressing Create to the finished file, fast formats: 30 to 45 s video about 3 to 4 minutes, 60 s about 4 minutes, 2 min video about 5 to 9 minutes, 3 min video about 6 to 10 minutes. Your own script with scenes you describe: about 5 to 8 minutes, because those scenes are built new. The slower formats, where the AI builds every scene, take about 8 to 16 minutes. Making several videos one after another, or using the PC for other heavy work, makes each one slower.

## My channel: videos made and posted by themselves
Open **My channel** on the left (or **Settings**) and pick one:

| Mode | Every day | Upload |
|---|---|---|
| **Off** | nothing | only what you send yourself |
| **Ask me first** | 3 videos are made (1 to 5, you choose): 1 long film and 2 Shorts | only after your **Yes, upload now** |
| **Full auto** | the same | by itself, one video at each posting time (12:30, 17:30, 20:30 unless you change them) |

- **What is made, and when** sets number, how many of them are long films, language, lengths, kinds of video, start time, posting times, who can see the videos, and how long automatic videos stay on this PC.
- Topics that were already used or posted are not taken again. From about six uploads on, the app also looks at which of your videos were watched most and least, and lets that guide half of the new topics.
- In full auto a video that failed a check (picture check, voice and scenes not checked together, longer than 3 minutes) is not uploaded: it waits for your yes.
- A video is never posted twice. When the connection breaks, the upload goes on where it stopped; when the platform is busy or the daily limit is reached, it is tried again later.
- The PC must be on, and this app open, while videos are made and uploaded. **Start with Windows** opens it in a small window after every start.
- **Give YouTube the videos early, with their posting time** (on by default): a video with your yes is uploaded at once as private, and YouTube itself makes it public at 12:30, 17:30 or 20:30, also when the PC is off by then. Instagram has no such timer, so its part follows when the PC is on.
- A video you delete on YouTube or Instagram is marked as deleted there after the next check (every few hours). The app never uploads it again by itself; its page offers to put it on the channel again.
- Older videos: **+ From my library**, or **Put it on my channel** on the page of the video.
- One 8 minute film and two 45 s Shorts a day are about 0.5 GB, so about 16 GB a month. "Delete after 7 days" removes only automatic videos that are online or got a no. With less than 4 GB free on the disk no new automatic videos are started, and the page says so.
- Google's good free voice has a daily limit that starts again at about 13:30 (India). When it is used up, automatic videos wait up to 6 hours for it instead of taking a plainer voice; the page says so.

### Swipe test, and how your channel grows
- **Swipe test** (My channel, beside "Waiting for your yes"): your newest Shorts one below the other, as on a phone, with the title and buttons lying over them. Swipe on as soon as you are bored. At the end you see where you left each one; who leaves within 3 seconds says that the beginning is weak, and **Put the second opening in** swaps it while the video is not online yet. Best on your phone, in the hands of somebody who has not seen the videos. The result stays beside the video, for everybody who tested it.
- **How your channel grows:** days in a row with a video, Shorts over 1,000 views, views and subscribers of the last 7 days (after the app has kept numbers for a week), the next round number with the pace of this week, and your record. A number reached for the first time is celebrated once. Switch: My channel, settings, "Show how my channel grows". The pace is arithmetic, not a promise.
- Both need no AI and use no limit.

### Why a Short stops
My channel shows the reasons in plain words, measured on your own Shorts, each with what the app does about it: how much of the views come in the first two days, how many swipe away at once, how many leave between second 3 and 10 and at the end, and whether the newest four Shorts do better than the ones before. It appears after three Shorts with 100 views and updates itself. YouTube publishes no limit at 1,000 or 1,200 views; what it says is that a Short is shown to a first group while its audience is looked for.

Two rules follow from these numbers: sentences 2 and 3 of a Short are short and carry on with the moment of the first one, and topics are things most people in India know before the video begins (food, brands, places, cricket, railway, money), unless you type your own.

### What your viewers like
- **Learn from what my viewers watch:** a few times a day the app reads YouTube's own statistics of your videos: how much is watched, how many are still there after 3 seconds, and at which sentence most people leave. From three videos with 100 views or more on, it draws conclusions and uses them for new topics and stories. Before that it says so and guesses nothing.
  One time only: open [YouTube Analytics API](https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com), choose the same project as before, press **Enable**, then **Look now** on the channel page. Free.
- **Topics my viewers ask for in comments:** needs one more permission from Google (**Give the permission**). Google's text for it is broad ("See, edit, and permanently delete ..."), because there is no smaller one that can read comments. The app only reads comments and fills the playlist of a series; it never answers, changes or deletes anything. Wishes appear on Home as **Viewer asked**, and auto mode makes at most one a day. Names of viewers are not stored and not sent to the AI.
- **Next part of a Short that did well:** My channel shows Shorts with more views than usual and an idea for their next part. Press the button, change the text or say no; auto mode makes at most one a day (switch in the settings there).
- **Other titles for long films few people click:** after two days with few views the page shows three other titles. Nothing changes on YouTube until you press **Use this title**.
- **Subtitles:** every new upload to YouTube gets subtitles in its own language and in English (needs the permission for comments and captions).
- **Voice:** only Google's three best voices read a video. When they are used up for the day, the video waits and goes on by itself; **Use the simpler voice now** in the waiting box is there if you are in a hurry.
- **Second narrator, Google Chirp 3 HD (optional, off at first):** Settings > *Second narrator*. It needs a key from a **new** Google project with billing (a card); 1,000,000 letters a month are free and the app stops before that. You choose when it reads (when the others are used up, first, always), which narrator, the accent and the monthly limit, and you can listen before you switch it on.
- **Instagram has its own version of every Short:** the buttons, the last card and the last spoken sentence say *Follow* instead of *Subscribe*, and there is no logo in the corner (Instagram shows reels with a watermark to fewer people). Its caption begins with the title and asks people to follow and to send the video on. Switch: My channel > settings. The YouTube file stays as it is.

### Real pictures, no toy models
Nothing is built as a 3D figure or toy landscape any more, also not for a script with scene directions: a direction like "a village at night" becomes a real photo, a real clip, a map or a clear graphic. The kinds of video that were made of such figures (Roblox story, stickman, what if, the style gallery) are gone. A video from before has a button on its page: **Use real pictures instead**. Words, voice and length stay.

### Which part is it, and where does it go
- A part of a series says so everywhere: **Part 1/3** stands at the top of the picture for the whole video (with the name of the series in the first 5 seconds), on the covers, in the title and in the text, together with links to the parts that are online. The last card shows the parts as boxes with the next one lit; the last part sends people back to part 1. A part made before this existed has a button for it on its page.
- The page of a part lists the whole series: **Make part 2**, or **Make all missing parts**. Parts are posted in their order, also when you say yes in another one.
- **Recreate** next to a finished part makes it once more from the same idea. The app asks first: a new video next to the old one, or overwrite the old one (it is deleted only when the new one is ready; what is online stays online).
- Other Shorts end with the title of another video that is already on the channel, and its link stands in the text.
- **One video, one place:** every video that waits for your yes has ticks for YouTube and Instagram. A video that is online on one of them has a button **+ Instagram** (or **+ YouTube**) under *Online* and on its own page; **Put all on Instagram too** sends them one at each posting time. If a connected account is switched off for new videos, the channel page says so.

### Connect the accounts (one time, free)
Press **Connect YouTube** or **Connect Instagram**: the window lists the steps with the right links. You make the accounts and type the keys yourself; the app only keeps them, locked to your Windows user, in `data/accounts.json`.
- **YouTube**: a channel, and a free key from Google ("Personal use", type Desktop app) with the YouTube Data API switched on.
- **AI and limits** (in the menu): which AI is working at this moment, the last answers, what is resting and until when. Under **Free AI services** you paste a free key of OpenRouter, Groq or Ollama Cloud once; the app finds the free models itself, asks the best one and goes on to the next when it is used up. You choose when they help: together with Antigravity (small jobs, and stories when the others are used up), only at the end, or first. Groq also listens to recordings when Google cannot. Mistral (its free plan has no API any more) and NVIDIA (free for testing only) stay off until you switch them on. Google's key is still needed for the Google narrator: no other service has a free Hindi or Gujarati voice of that kind in this app.
- **Free limits** (same page): what is left of Antigravity, the Google voices, the listener, every other free Google model and Instagram, and when it is full again. The app counts its own requests; a limit Google does not publish appears when it is reached the first time.
- **One more model by hand** (same page): add one certain Google model or any OpenAI-like service, and choose whether it only shows its limit or helps with writing when the others are used up.
- **Safety copy** (Settings): styles, series, topics, history and channel page in one small file in `Video Studio backup` in your user folder; every day by itself if you want. Videos, sign-ins and keys are not in it.
- When Meta opens a blocked app again, the red message goes away by itself within half an hour, or at once with **Check again**.
- **Instagram says "Meta has blocked your app"**: that is a decision of Meta about the app you made at Meta for Developers, and connecting again does not change it. Press **Open my Meta app**, follow the red notice there (verify the account or ask for a review), then **Check again**. Until then every finished Short has its Instagram version and caption for posting by hand.
- **Instagram**: a professional account (Creator), a Facebook Page linked to it, and a free app at Meta for Developers. Instagram asks for a new sign-in about every 90 days; the page says so in time. The file is sent in small pieces, and a slow answer from Instagram is waited for. When its computer gets stuck on a video, the app sends it afresh at once, up to 6 times (720 lines for Shorts up to 75 seconds, 540 for longer ones: larger files got stuck in tests).
- After the first Reel, look at it from another phone or account. Meta's own notes say that things made by an app in development mode can be hidden from others. If that happens, switch the app to Live in the Meta dashboard (for a later new sign-in switch it back to Development first, because only then Meta accepts an address on your own PC).

### Name, logo, banner
**Channel page** (My channel) draws a banner that also reads well on a phone, writes the description and the search words, fills the Home page (popular videos, new videos, one row for every series) and sets a trailer. Nothing changes on YouTube until you press **Put it on my YouTube channel**; **Take it back** restores what was there before. It needs the permission under Viewers.

The **Channel kit** at the bottom of the page suggests names (and looks up which handle is free on YouTube), writes the two profile texts, and draws a logo and a banner on this PC.

## Earning money: what the platforms ask for
- **YouTube, ad money**: 1,000 subscribers together with 4,000 hours watched on long videos in 12 months, or 10 million Shorts views in 90 days. **From 1 February 2027 new channels need 8,000 hours or 20 million Shorts views** ([YouTube's announcement](https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/)). A first step (memberships, Super Thanks, not ads) opens at 500 subscribers, 3 uploads in 90 days, and 3,000 hours or 3 million Shorts views.
- Views in the Shorts feed do not count as watched hours. That is why one long film a day is in the plan; films of 8 minutes or more can also carry ads in the middle.
- People at YouTube then look at the whole channel. Channels with repetitive or template-like videos are refused; using AI is allowed. So watch the videos, choose good topics and correct what is wrong: "Ask me first" is the better mode for this.
- **Instagram** has no fixed share for everybody; most accounts earn with brand deals and links.
- Photos come only under licences that allow earning (public domain, CC0, CC BY, CC BY-SA, GODL-India). The names those licences ask for stand small in the last picture of the film, not in the description.
- Instagram uploads carry the AI label, because Meta requires it for realistic AI voices.
- Facts in AI scripts can be wrong. Look at the video before you say yes.

Pictures on the cards of the start page: wood frog by W-van ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Ranasylvatica.JPG), CC BY 3.0); Kalpana Chawla and Earth from the Moon: NASA, public domain.
