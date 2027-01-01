"""Pro mode. First the whole story is written as one text and checked (complete, true, long enough); then it is cut into shots and each shot
picks a scene from the hand-built library in engine/kit/scenes_*.js. No code is generated: fast, few tokens. looks.py gives every video another look.
A script pasted by the user skips the first half and is used word for word."""
import json, math, random, re
from collections import Counter
from functools import lru_cache
from . import decide, ends, mascot, options, talk, llm, paths, quiz, schema, formats, styles, looks, script, voice
from .director import LANGS
from .schema import MOODS
from .util import log, read_json

SCENES = {
    'body': ['habit', 'body_scan', 'organ', 'travel', 'blood', 'neurons', 'cells', 'body_graph', 'body_clock', 'organ_compare'],
    'history': ['photo', 'portrait', 'board', 'document', 'year', 'map_route', 'map_zone', 'quote', 'versus', 'chart', 'money', 'globe'],
    'map': ['globe', 'map_zone', 'map_route', 'map_gap', 'map_size', 'bars', 'chart', 'photo', 'document', 'versus', 'year', 'money', 'flow', 'split', 'object'],
    'money': ['object', 'flow', 'money', 'split', 'bars', 'chart', 'versus', 'photo', 'portrait', 'year', 'map_zone', 'globe'],
    'case': ['photo', 'object', 'board', 'document', 'map_route', 'globe', 'year', 'portrait', 'versus', 'quote'],
    'scale': ['depth', 'scale', 'object', 'globe', 'bars', 'photo', 'chart', 'year', 'versus', 'map_zone', 'duel'],
    'versus': ['duel', 'versus', 'photo', 'object', 'scale', 'bars', 'chart', 'year', 'portrait', 'money', 'map_zone', 'globe'],
    'quiz': ['photo', 'object', 'globe', 'map_zone', 'portrait', 'year', 'bars', 'scale', 'duel', 'versus', 'depth', 'money'],
    'how': ['diagram', 'photo', 'depth', 'bars', 'chart', 'duel', 'scale', 'portrait', 'year', 'versus', 'map_zone', 'document'],
    'imagine': ['photo', 'diagram', 'depth', 'scale', 'bars', 'chart', 'duel', 'map_zone', 'year', 'versus'],
    'life': ['photo', 'portrait', 'board', 'document', 'year', 'map_route', 'map_zone', 'quote', 'versus', 'chart', 'money', 'globe'],
    'nature': ['photo', 'map_zone', 'map_route', 'globe', 'diagram', 'depth', 'scale', 'duel', 'bars', 'chart', 'portrait', 'year', 'versus'],
}
for _k in ('history', 'case', 'life', 'nature', 'scale', 'versus', 'how', 'imagine', 'money'):
    SCENES[_k].append('map_gap')
for _k in ('scale', 'versus', 'nature'):
    SCENES[_k].append('map_size')
for _k, _v in {'any': ('history', 'how', 'map', 'money'), 'city': ('history', 'map'), 'rank': ('scale', 'nature'), 'myth': ('how', 'history'), 'origin': ('history', 'how'), 'rise': ('money', 'history'), 'day': ('life', 'how'), 'secret': ('how', 'case'), 'ritual': ('history',), 'future': ('imagine', 'map')}.items():          # kinds that stand on others (formats.KIN)
    SCENES[_k] = list(dict.fromkeys(x for b in _v for x in SCENES[b]))
SCENES['scale'].append('diagram'); SCENES['map'].append('duel'); SCENES['money'].append('duel')
ANY = ['words', 'ratio', 'list', 'cause', 'choice', 'hidden', 'meter', 'chat', 'news', 'place', 'nature', 'crowd', 'move']         # engine/kit/scenes_show.js: these fit every kind of story
for _k, _v in SCENES.items():
    _v += [x for x in (['object'] if _k in ('body', 'history') else []) + (['photo', 'portrait', 'chart', 'bars', 'versus', 'document', 'year'] if _k == 'body' else []) + ANY if x not in _v]
for _v in SCENES.values():
    _v[:] = [x for x in _v if x not in looks.GONE]
SCENES['decide'] = list(SCENES['case'])
SCENES['machine'] = SCENES['tale'] = ['film']                              # one drawn 3D world, staged by world.py
SCENES['cartoon'] = ['toon']                                         # drawn by toon.js, written by toon.py; none of the scenes above
WHAT_ELSE = {'town': 'city', 'street': 'city', 'skyline': 'city', 'castle': 'fort', 'palace': 'fort', 'harbour': 'port', 'harbor': 'port', 'bazaar': 'market', 'shop': 'market', 'field': 'farm', 'laboratory': 'lab', 'classroom': 'school', 'clinic': 'hospital', 'station': 'railway',
             'fence': 'border', 'wall': 'border', 'tunnel': 'mine', 'ocean': 'sea', 'wave': 'sea', 'waves': 'sea', 'flood': 'river', 'tsunami': 'sea', 'rain': 'storm', 'cyclone': 'storm', 'lightning': 'storm', 'ice': 'snow', 'winter': 'snow', 'mountains': 'mountain', 'stars': 'night', 'moon': 'night',
             'jungle': 'forest', 'trees': 'forest', 'earthquake': 'quake', 'protest': 'march', 'parade': 'march', 'line': 'queue', 'escape': 'panic', 'running': 'panic', 'celebration': 'cheer', 'audience': 'cheer', 'workers': 'work', 'construction': 'work', 'office': 'meeting', 'army': 'soldiers', 'war': 'soldiers',
             'lonely': 'alone', 'lorry': 'truck', 'boat': 'ship', 'aeroplane': 'plane', 'airplane': 'plane', 'motorcycle': 'bike', 'scooter': 'bike'}
ORGANS = ['brain', 'heart', 'lungs', 'airway', 'liver', 'stomach', 'kidneys', 'intestines', 'colon', 'pancreas', 'spleen', 'bladder', 'bones', 'arteries', 'veins']
STATES = ['healthy', 'normal', 'active', 'stress', 'inflamed', 'damage', 'fatty', 'dark', 'slow', 'heal', 'burning', 'frozen']
CRAFT = {        # what the story is made of
    'body': 'Speak to "you". Real organs and what really happens inside them and why, in the order it happens, with the time (minute 20, hour 2, day 7) where it helps. Also what happens when you stop, or when it goes on for years.',
    'history': 'One person, one decision, one irreversible moment. Names, places and dates, what people saw, heard and feared, and what it changed. The listener learns what finally happened to that person.',
    'map': 'A question about a place that sounds impossible, and the hidden reason. Say where it is, what makes it special, who wants it, one or two hard numbers, and what it means for people today.',
    'money': 'One shocking number, then why. Follow the money step by step; a real person or company makes it human. End with a rule the viewer can use.',
    'case': 'The one fact that makes no sense, then the night it happened, then clue after clue, each one killing the obvious theory. Say what investigators concluded and what is still open.',
    'scale': 'Start with something the viewer has touched, then keep going bigger, deeper or further until it feels impossible, each step compared with the one before. End by returning to the viewer.',
    'versus': 'Two sides the viewer can picture, compared in rounds: size, speed, price, power, people, time. Every round is one measurable thing with BOTH true numbers in the same unit, said out loud. The lead changes at least once. Between the numbers the people and the reason behind them. The last round decides, and the winner is not simply the bigger one.',
    'quiz': 'The dare, and after every question its answer with the reason nobody expects.',
    'how': 'An honest explanation for a curious friend who knows nothing about it. Begin with what nearly everybody gets wrong. Then the true chain of causes, one small step at a time, every step with something the viewer has seen or touched (a kettle, a bicycle, a swing); every technical word is explained in the same breath. Exact and correct like a good physics teacher: name the parts and what moves through them. End with the moment it clicks.',
    'imagine': 'Exactly one thing changes, everything else obeys real science. Go forward in time: the first second, hour, day, month, year. Every consequence is caused by the one before and is what scientists really expect; say "probably" where nobody knows. The viewer is standing in it. End with what this says about the world as it is.',
    'life': 'One real person from childhood to the end or today. What they wanted, who laughed, what it cost, the decision that cannot be taken back, one small human detail (a letter, a habit, a last sentence that is documented). Only what is known; no invented dialogue. The listener feels it could have been them.',
    'machine': 'One machine or structure and the one clever trick inside it. First line: what it does that sounds impossible or wrong, as a flat statement, never a question and never a year. Then the obvious idea and why it fails; then part after part, always one that can be SEEN moving (a wheel, a rope, a wedge, a valve), what pushes or pulls it and how hard, with a comparison from daily life. Somebody is always in it or next to it: the passenger, the pilot, the inventor who was laughed at. Correct physics, simple words: a new word is explained by what it does. Say what happens on the day it breaks. End with the trick in one short sentence that throws the first line back.',
    'tale': 'One true, documented, almost unknown story that can be SEEN: a person does something strange with a real thing. First line: a sentence that contradicts itself, no name, no year, no place ("The government declared him dead. He was standing right there."). Everybody laughs; it gets worse in three steps; then it turns out why it was right, or what it cost. Small exact numbers (17 years, 3 metres, 8 dragons), one object that comes back at the end. Every sentence is something a camera can film; no opinions, no morals. The last line turns the first one around.',
    'cartoon': 'A made-up story with characters: a wish, a mess that grows, a twist, a last line that turns the beginning around.',
    'decide': 'The listener IS the real person in one true, documented moment of decision, spoken to directly ("aap"). The hook puts them into the second itself: what they see, how much time is left. Setup and stakes stay inside their skin: what they know, what they do not know, who dies if they are wrong. Rise builds the case for the one way and then, just as strong, for the other, until nobody can be sure. The part "turn" begins with what the real person did, and here the name, the place and the year are told for the first time. Climax and after: what happened then, minute by minute, what it cost this person, and what would have happened on the other way. Until "turn" not one word gives away which way was taken. Never ask the listener to choose in the narration itself: the film does that with a card of its own just before "turn".',
    'nature': 'One animal, plant or place and the thing it can do that sounds invented. Tell one dangerous moment of its life like a thriller, then how the trick really works inside its body, and what it has to pay for it. True behaviour only, never human feelings as facts.',
}
TRUE = ('Use what is real: "photo" for every place, thing, animal, machine, group of people or event (a village, a night, scientists at work, the sleeping valley), "portrait" for a named person, a map scene for where it is or where something moves, '
        'an organ scene for the body, and a drawn scene (cause, depth, meter, bars, year) only for a process or a number. Nothing is built as a toy model. For a photo, media_query is the exact title of the English Wikipedia article whose pictures come closest: '
        'first the very subject of the story, then the real place or people around it, then the real natural thing (Fumarole, Fog, Research vessel), every time another one where possible. Never a stranger as a victim: show their place, their things or the landscape.')
CRAFT.update({
    'any': 'Whatever the topic is: first decide for yourself what it is (a place, a thing, a person, an event, a word, an idea) and which single question a curious person has about it. Tell exactly that, never an encyclopedia article and never a list of years. Somebody one can picture, something one can see, one hard number, one turn nobody expects. If the topic is a place, show it and let people live in it; if it is a thing, let it be made, used and broken; if it is a person, show a decision; if it is an idea, let it happen to somebody. The listener can tell it to a friend in two sentences afterwards.',
    'city': 'A walk through one real place with somebody who knows its secrets. Every stop is a spot that exists today and can be found on a map; say its name, what one sees, and the one thing that happened there. The stops hang together: each answers a question of the last one and opens the next. Legends are called legends.',
    'rank': 'Five real things, ranked by one measurable quality that is named in the first lines, from the fifth to the first. Say the rank aloud ("number four") every time. Each gets its name, its true number and one detail nobody forgets. Never mix units. If sources differ, say "about". The first place is a surprise and gets the most time.',
    'myth': 'One belief that nearly everybody holds, quoted the way people really say it. Be fair: why it feels true. Then the evidence, told as a small story (who tried it, how, what they saw). A clear verdict: true, false or half true. Only topics on which science or history is settled; nothing about a living religion and no health advice beyond general knowledge.',
    'origin': 'The birth of one everyday thing: the accident, the quarrel or the need behind it, the person, the place, and how it travelled until it reached the hand of the viewer. Say "probably" where historians are not sure, and which popular story about it is wrong.',
    'rise': 'The climb and the fall of one real company, brand, empire or team. The one clever idea that made it great, and how just that idea blinded it. True figures at the height and at the end. People who decide, not "the company". End with the rule that holds for everybody.',
    'day': 'The listener IS this person for one day, spoken to directly ("aap"). Everything that is said is documented for such people: hours, food, tools, rules, pay, dangers. Smells, sounds and small objects instead of explanations. No invented names, no invented dialogue.',
    'secret': 'One small detail on a thing everybody owns or sees, and its real reason. Let the listener look and guess first. The reason is explained with something they can try at once. If there are several explanations, say which one is proven.',
    'ritual': 'One custom, festival or gesture, told with warmth and respect by somebody who loves it. What one sees and hears, what people say, what is known about its beginning, how another region or country does it. Never "superstition", never better or worse, no politics; belief is called belief.',
    'future': 'One thing that is really planned, tested or being built now. What exists today and can be seen, how it works in plain words, what is unsolved, who doubts it. Everything that has not happened yet is "planned" or "expected"; no date that is not official. No advertising for a company.'})
REAL = {         # how much of a video is real footage: the user's choice
    'mixed': 'About half of the shots are "photo" (or "portrait", "organ", a map): the real thing, place, machine, animal or person of that very line, every time another one.',
    'real': 'The creator wants a film of REAL pictures: at least two of three shots are "photo" or "portrait" of the real thing, place, machine, animal or person of that very line, every time another one.',
    'drawn': 'The creator wants mostly animated graphics: at most one shot in four is a "photo"; use the whole rest of the library.',
}
PICTURES = {     # what it is shown with
    'body': 'Follow the story through the real organs: they and the other body scenes carry about half of the shots; real photos show the everyday side (the food, the sleeper, the runner, the doctor who found it out). Every time marker goes in "kicker".',
    'history': 'Real photos and paintings carry it: "photo" and "portrait" on about 40 percent of the shots; between them maps, documents, years and causes.',
    'map': 'At least half of the shots are maps (globe, map_zone, map_route, map_gap, map_size), each doing something else: fall from the world to the place, colour the countries, run along the way, measure the narrow place; real photos of the place between them. Every number gets its own picture. Points are exact to 0.05 degrees.',
    'money': 'Real photos of the people, places, goods and companies behind the money carry it; "flow" when it changes hands, "cause" when one thing leads to the next, "ratio" for shares, "money" for the one big sum.',
    'case': 'Photos of the real place, people and clues carry it; the map where it happened, the document that proves it.',
    'scale': 'For depth or height, "depth" (submarine, rocket or drill with a live counter) carries the film: use it 2 times, each time going further.',
    'versus': '"duel" is the scene for every round in which two numbers are spoken; between the rounds real photos of both sides, and the people and reasons behind them.',
    'cartoon': 'Drawn characters on a stage.',
    'decide': 'Seen through the eyes of the person: "photo" of the real place, machine, control panel, weather and people of that very moment on more than half of the shots, close and tense; the map for where it is, "depth" or one strong number for what is running out. The "portrait" of the real person only after his name was spoken.',
    'quiz': 'These lines are the dare at the start and the answers of a quiz; show the answer itself: a real photo of the thing, person or place, the country on the map, or one strong number.',
    'how': '"diagram" is the heart: use it 2 or 3 times (long film: once in every part), each time for another stretch of the explanation, its items in the order they are spoken. Between them real photos of the real machine, place or thing, and a number as "bars", "duel" or "ratio".',
    'imagine': 'Real photos of the places and things that would change carry it; "diagram" for a chain of consequences or a process, the map for where, "depth", "bars" or "meter" for the number that runs away.',
    'life': 'Real photos carry it: "portrait" of the person, "photo" of the real places, things and people of that life on about half of the shots; between them years, documents, maps and causes.',
    'nature': 'Real photos of this very animal, plant or place carry more than half of the shots (media_query: its own Wikipedia article, then its relatives, its prey, its home); "diagram" for how the trick works, the map for where it lives or travels, "duel" or "scale" for size and speed.',
}
PICTURES.update({
    'any': 'Choose the pictures by what the sentence says, as mixed as possible: real photos of the thing, the place and the people on about half of the shots; between them a map when a place is named, a number when one is spoken, a diagram when something works, two sides when something is compared. Never two neighbours of the same type.',
    'city': 'Real photos of exactly these spots on more than half of the shots, each from another distance (from above, the gate, a detail); a map first to find the place, and again when the walk changes its direction; years and numbers between them.',
    'rank': 'The thing of every rank as a real photo, its number as duel, bars, scale or meter right after it. Put the rank into "kicker" ("Number 4"). Maps where the places are far apart.',
    'future': 'Real photos of what stands today (the site, the machine, the test); diagram for how it will work; map for where; numbers as bars, meter or ratio. Never show an artist\'s picture as if it were real.'})
SHAPES = {       # how it is told: the shape used longest ago is taken, so two videos never have the same skeleton
    'any': {
        'cold open': 'Start inside the most dramatic second and stop there. Go back to how it began, then run forward until the viewer meets that second again and now understands it.',
        'one question': 'The first line asks one question. Every part gives a clue or a half answer that turns out to be wrong. The real answer comes only at the end.',
        'two sides': 'Two people, forces or places want opposite things. Go back and forth: every move makes the other side answer. One wins, and it costs something.',
        'one object': 'Follow one physical thing (a letter, a ship, a coin, a button) from the first line to the last. Everything is seen through where it goes next.',
        'countdown': 'Something will happen at a known moment. Count towards it (three years, three days, three hours, three minutes). Every step closes one way out.',
        'you are there': 'Put the viewer inside it as "you": what you see, what you know, what you have to decide. Then tell what the real people did.',
        'the mistake': 'Everybody believed one simple thing. Show why it was reasonable, then the small detail that broke it, and what it cost.',
        'domino': 'One tiny event causes the next bigger one, and the next. Say exactly how each caused the following one.'},
    'body': {
        'clock': 'The clock drives it: minute 5, minute 40, hour 3, the next morning. At every stop another organ reacts to what the last one did.',
        'passenger': 'Follow one molecule, bite or breath as if it were a traveller: where it enters, whom it meets, what it breaks or repairs, where it ends.',
        'detective': 'Start with a strange symptom. Question the suspects one by one; the obvious organ is innocent. The real culprit is a surprise.',
        'battle': 'An attacker and the defenders of the body. Every defence costs something, the attacker adapts, one organ decides the battle.',
        'the night city': 'The body is a city that never closes: organs are workers on a shift. Tonight something is different, and the whole city has to react.',
        'two people': 'Two people, the same day, one single difference between them. Compare what happens inside both, hour by hour, until they are far apart.',
        'the myth': 'Start with what everybody believes about this. It is nearly right, and then the body does something else. End with what is really going on.',
        'point of no return': 'Up to a certain moment the body can repair everything. Move towards that line, cross it, and show what changes for good and what can still come back.'},
    'how': {
        'wrong first': 'Say what everybody believes, let it fail in one simple test, then build the true explanation step by step on the ruins.',
        'ride along': 'Follow one thing through the whole machine: one atom, one drop, one signal, one photon. Everything is explained when it gets there.',
        'take it apart': 'Remove one part after the other. Every missing part shows what it was there for, until only the secret in the middle is left.',
        'the kitchen': 'Everything is explained with what is in a kitchen: a kettle, a fan, a magnet on the fridge. Then the real machine turns out to be exactly that, only enormous.',
        'one problem after another': 'Engineers or nature had a problem. Every solution makes the next problem. The last solution is the thing as we know it.',
        'the last second': 'Freeze the moment it happens (the light goes on, the plane lifts). Go back second by second to the first cause, then let time run again.'},
    'imagine': {
        'countdown': 'Second one, minute eight, day three, year one: the clock drives it, every stop is stranger than the last.',
        'one witness': 'One ordinary person lives through it from breakfast to night. What they see, then why it happens.',
        'the domino': 'One change, and every consequence tips over the next. The last one is far away from the first.',
        'three guesses': 'Three things everybody expects. Two of them would not happen at all; the third is much worse than expected.',
        'the good side': 'At first it seems to be wonderful. Then the bill comes, item by item.'},
    'versus': {
        'round by round': 'A boxing match: name the round, both numbers, the winner of the round, the score. The underdog wins a round nobody expected.',
        'the underdog': 'Everybody bets on the famous one. Show round by round why the other one is still in it, until the last number turns the whole thing over.',
        'then and now': 'The same thing in two times. Walk through both as if with one foot in each: what it cost, how long it took, what it felt like. End with what was better then.',
        'guess first': 'Before every number the viewer has to guess. The first guess is easy, the second one wrong for nearly everybody, the last one hard to believe.',
        'one day in both': 'One morning to evening in both worlds at the same moment, hour by hour; every hour one number apart.',
        'the hidden round': 'Size, speed and price are quickly decided. Then the one question nobody asks, and it decides who really wins.'},
}
SHAPES['decide'] = {
    'the clock': 'A clock runs through it: how many minutes, then seconds are left. Time runs out sentence by sentence, but only times that are documented are named, the rest is felt.',
    'eyes only': 'Only what this person sees, hears and feels at that moment, one sense after the other. The world outside is told only after the decision.',
    'two voices': 'Two voices argue in the head of the person, one for each way; each has an experience or a rule on its side. Then it is silent.',
    'everybody says': 'Everybody around, the rules and the machines say one thing; one small detail does not fit. The whole decision hangs on that detail.',
    'the price': 'Go through who pays for which mistake, one by one, from strangers to the own family, until both ways seem impossible.'}
SHAPES['machine'] = {**SHAPES['how'], 'the day it breaks': 'Begin in the second in which it fails with people in it. Go through the machine backwards from there: what should catch them, and does it?', 'build it with me': 'The viewer builds it: the first, obvious version kills somebody or falls apart, the second almost works, the third is the real one with the clever part.'}
TEXT = {'kicker': 26, 'title': 60, 'label': 44, 'sub': 60, 'value': 14, 'unit': 14, 'year': 6, 'from_year': 6, 'years': 24, 'highlight': 40, 'top_label': 24, 'bottom_label': 24, 'top_value': 18, 'bottom_value': 18, 'from_label': 14, 'to_label': 14, 'prefix': 3, 'of': 8}
# drawings of the diagram scene (engine/kit/variants_flat.js), with the words that lead to each one
ICONS = {'atom': 'uranium nuclear nucleus neutron electron fission fusion molecule particle quantum', 'flame': 'fire burn combustion fuel gas explosion', 'drop': 'oil blood liquid rain sweat', 'steam': 'vapour vapor boil boils evaporation smoke', 'turbine': 'fan propeller blades rotor spins compressor', 'gear': 'engine machine motor gears mechanism pump wheel', 'sun': 'sunlight solar light star photon', 'moon': 'lunar night tide', 'earth': 'planet world globe rotation gravity', 'bolt': 'electricity electric current power energy voltage lightning charge spark', 'magnet': 'magnetic generator coil field magnetism', 'house': 'home building room city houses', 'tower': 'grid pylon transmission wires cable line', 'battery': 'cell lithium stored storage', 'chip': 'computer processor server software data cpu code bank', 'signal': 'wifi radio waves wave antenna network sound satellite microwave', 'water': 'sea ocean river lake cooling coolant flood', 'phone': 'mobile app screen upi', 'leaf': 'plant photosynthesis leaves nature oxygen food', 'rock': 'mountain stone crust soil ground volcano', 'cloud': 'clouds sky atmosphere storm', 'wind': 'air breeze pressure lift flow', 'eye': 'see vision look camera', 'heart': 'pulse life love beat', 'factory': 'plant reactor industry', 'person': 'you human body people user man woman brain', 'clock': 'time second hours wait', 'heat': 'temperature hot warm cold thermometer', 'gauge': 'speed pressure measure meter', 'rocket': 'space launch thrust', 'tree': 'forest wood trees', 'fish': 'fishes marine animal prey shark', 'snow': 'ice frozen freeze winter', 'car': 'vehicle wheels road', 'plane': 'aircraft flight wing airplane', 'lens': 'search sensor detector mirror glass microscope', 'down': 'falls fall sinks pulls', 'up': 'rises rise climbs grows'}


def icon(x, label=''):
    """the drawing for one part of a diagram: the one the AI named, or the one its words lead to, or '' (its number is shown)."""
    x = str(x or '').lower().strip()
    if x in ICONS:
        return x
    W = [w.rstrip('s') for w in re.findall(r'[a-z]+', f'{label} {x}'.lower())]; return next((k for w in W for k, v in ICONS.items() if w and (w == k or w in {q.rstrip('s') for q in v.split()})), '')


WORD = ('organ', 'state', 'from', 'to', 'what', 'particle', 'level', 'cell', 'change', 'object', 'mood', 'top_state', 'bottom_state', 'shape', 'trend', 'by', 'medium')
NEEDS_MEDIA = {'photo', 'portrait'}
# 3D models in scenes_money.js, with the words that lead to each one
PROPS = {'bank': 'loan lender rbi fed treasury', 'house': 'home mortgage rent property building ghar makaan', 'car': 'vehicle taxi auto gaadi', 'piggy': 'savings saving bachat piggybank', 'safe': 'vault locker tijori', 'card': 'credit debit', 'phone': 'mobile app upi smartphone', 'cash': 'money notes bills paisa rupees dollars salary', 'coins': 'coin gold profit interest', 'shop': 'store seller market dukaan business restaurant', 'factory': 'company manufacturer plant industry', 'bag': 'shopping product buy purchase', 'calendar': 'month year date days', 'clock': 'time hour watch', 'person': 'you customer man woman user worker investor borrower people', 'lock': 'security locked', 'bulb': 'idea light electricity', 'plane': 'flight airline travel', 'laptop': 'computer software website stock google', 'tv': 'screen ads advertising netflix video', 'trophy': 'win winner success', 'document': 'contract paper tax bill policy insurance law', 'barrel': 'oil petrol fuel', 'ship': 'shipping cargo container trade boat', 'tent': 'camp camping camps tambu', 'torch': 'flashlight', 'camera': 'photograph photographer film', 'key': 'chaabi clue access', 'magnifier': 'detective investigation evidence search'}


def is_pro(fmt):
    return fmt in SCENES


def catalogue():
    """scene name -> (use, params), read from the engine so the prompt can never drift from the code."""
    out = {}
    for f in ('scenes_body.js', 'scenes_doc.js', 'scenes_money.js', 'scenes_show.js', 'variants_quiz.js', 'variants_decide.js', 'variants_flat.js', 'variants_map.js'):
        for m in re.finditer(r"KIT\.scene\('(\w+)', \{[^\n]*?use: (['\"])(.*?)\2, params: (['\"])(.*?)\4", (paths.ENGINE / 'kit' / f).read_text(encoding='utf-8')):
            out[m[1]] = (m[3], m[5])
    return out


@lru_cache(1)
def countries():
    return {c['name'].lower(): c['name'] for c in read_json(paths.ASSETS / 'geo' / 'countries.json', [])}


@lru_cache(1)
def _middle():
    return {c['name']: c['label'] for c in read_json(paths.ASSETS / 'geo' / 'countries.json', []) if c.get('label')}


def far(sc: dict):
    """two countries on opposite sides of the world do not fit into one map: neither would be seen. A line flies from one to the other instead."""
    if sc.get('type') != 'map_zone':
        return False
    L = [(c, _middle()[c]) for c in sc.get('countries') or [] if c in _middle()]
    if len(L) < 2 or max(q[0] for _, q in L) - min(q[0] for _, q in L) < 75:
        return False
    a, b = max(((x, y) for i, x in enumerate(L) for y in L[i + 1:]), key=lambda d: abs(d[0][1][0] - d[1][1][0]))
    sc.update(type='map_route', points=[{'name': c[:20], 'lat': round(q[1], 2), 'lon': round(q[0], 2)} for c, q in (a, b)]); sc.pop('countries', None); sc.pop('v', None)
    return True


def gap(sc):
    """the picture measures between two points: when they lie much closer or farther apart than the number that is spoken, the measure would be a lie. Then the map only shows the place."""
    a, b = sc['points']; r = math.radians; d = 12742 * math.asin(min(1, math.sqrt(math.sin(r(b['lat'] - a['lat']) / 2) ** 2 + math.cos(r(a['lat'])) * math.cos(r(b['lat'])) * math.sin(r(b['lon'] - a['lon']) / 2) ** 2)))
    n = re.search(r'\d[\d,]*(?:\.\d+)?', str(sc.get('value') or '')); u = str(sc.get('unit') or sc.get('value') or '').lower(); km = float(n[0].replace(',', '')) * (1.609 if 'mi' in u else .001 if re.search(r'\bm(et|\b)', u) else 1) if n and re.search(r'k\.?m|kilo|mi|\bm(et|\b)|कि|કિ', u) else None
    if d > 1500:
        return {**sc, 'type': 'map_route'}
    if d < 4 or km and not .5 <= d / km <= 2:
        return {**sc, 'type': 'globe', 'points': sc['points'][:1]}
    return sc


ALIAS = {'usa': 'united states', 'us': 'united states', 'america': 'united states', 'united states of america': 'united states', 'uk': 'united kingdom', 'britain': 'united kingdom', 'great britain': 'united kingdom', 'england': 'united kingdom', 'uae': 'united arab emirates',
         'south korea': 'republic of korea', 'north korea': 'dem. rep. korea', 'burma': 'myanmar', 'persia': 'iran', 'holland': 'netherlands', 'ussr': 'russia', 'soviet union': 'russia', 'czech republic': 'czechia', 'ceylon': 'sri lanka'}


def facts(idea, limit=5200):
    """a short reference from Wikipedia so names, dates and numbers are real. Empty when nothing fits or offline."""
    from . import media
    clean = lambda t: re.sub(r'\s*\n+\s*', ' ', re.sub(r'==+[^=]+==+', ' ', t or ''))
    try:
        q = media._wiki('en.wikipedia.org', generator='search', gsrsearch=re.sub(r'[^\w\s]', ' ', idea)[:140], gsrlimit=2, prop='extracts', explaintext=1, exintro=1, exlimit='max')
        pages = sorted((q.get('pages') or {}).values(), key=lambda p: p.get('index', 9))
        if not pages:
            return ''
        full = next(iter((media._wiki('en.wikipedia.org', prop='extracts', explaintext=1, titles=pages[0]['title'], redirects=1).get('pages') or {}).values()), {})
        return '\n'.join([f'[{pages[0]["title"]}] ' + clean(full.get('extract') or pages[0].get('extract'))[:int(limit * .75)]] + [f'[{p["title"]}] ' + clean(p.get('extract'))[:int(limit * .25)] for p in pages[1:]])
    except Exception as e:
        log(f'no reference text ({str(e)[:70]})', 'plan', 'warn'); return ''


GOOD = {
    'hinglish': """- GOOD (copy this flow, not the words): "1983 ki ek thandi raat thi. Moscow ke paas ek underground bunker mein Stanislav Petrov apni screen dekh raha tha, jab achanak laal battiyan jal uthin. Computer keh raha tha ki America ne paanch missiles chhod di hain. Petrov ke paas sochne ke liye sirf kuch minute the, kyunki agar wo phone uthata, to jawab mein hazaron missiles udne wali thin."
- BAD: "Petrov bunker mein tha. Screen laal hui. Missiles aayi. Waqt kam tha." (chopped, no story) / "Dimaag ko BDNF milta, focus sharp hota." (words dropped, textbook) / "Twist ye hai..." (announcing it)""",
    'en': """- GOOD (copy this flow, not the words): "It was a cold night in 1983. In a bunker near Moscow, Stanislav Petrov was watching his screen when every light turned red. The computer said America had just launched five missiles. He had only minutes to think, because if he picked up that phone, thousands of missiles would fly back."
- BAD: "Petrov was in a bunker. The screen went red. Missiles were coming. Time was short." (chopped, no story) / "Glycogen is depleted for energy." (textbook) / "Here is the twist..." (announcing it)"""}
GOOD['hi'] = GOOD['gu'] = GOOD['hinglish'] + '\n(same level of flow, but written in the narration language)'


def library(fmt, own=False):
    """the scenes a shot may use. The user's own script can be about anything, so it gets the whole library."""
    kinds = SCENES.get(fmt) or list(catalogue()); return list(dict.fromkeys(kinds + [k for v in SCENES.values() for k in v])) if own else kinds


def _num(x):
    try:
        return float(str(x).replace(',', ''))
    except ValueError:
        return None


def prop(name, *hints):
    """the 3D model that fits a word; '' when nothing does."""
    for text in (name, *hints):
        ws = re.findall(r'[a-z]+', str(text or '').lower())
        for w in ws:
            for p, also in PROPS.items():
                if w == p or w.rstrip('s') == p.rstrip('s') or w in also.split():
                    return p
    return ''


KINDS = {'human', 'building', 'spire', 'lattice', 'pyramid', 'mountain', 'tree'}


def kind_of(i):
    k = str(i.get('kind') or '').lower().strip(); name = f"{k} {i.get('label') or i.get('name')}".lower()
    like = next((v for w, v in {'statue': 'human', 'murti': 'human', 'eiffel': 'lattice', 'everest': 'mountain', 'mount ': 'mountain', 'burj': 'spire', 'tower': 'building'}.items() if w in name), '')
    k = like or (k if k in KINDS else prop(k, i.get('label') or i.get('name')))
    return {'kind': k} if k else {}


def short(t, n):
    """a label of at most n letters that never ends in half a word."""
    t = re.sub(r'\s*\([^)]*\)', '', schema.clean(t, 200)).strip() or schema.clean(t, 200); return t if len(t) <= n else t[:n + 1].rsplit(' ', 1)[0][:n].rstrip(' ,;:-–')


def card(t, cat, free=None):
    """one line of the scene library for a prompt. free: how often the scene may still be used, or for the little worlds the ones not shown yet."""
    use, params = cat[t]; often = ''
    if isinstance(free, list):
        params = re.sub(r'(what \(required\): )[\w|]+', lambda m: m[1] + '|'.join(free), params); often = '; each "what" once'
    elif free is not None and free < 9:
        often = f'; at most {free}x'
    return f'- {t}: {use}{often}. PARAMS {params}'


def clean_scene(sc, fmt, media_query='', own=False):
    """(scene, problems). Only known params of a sane type survive; a wrong place or organ is a problem the model must fix."""
    allowed = library(fmt, own); bad = []
    if not isinstance(sc, dict):
        sc = {}
    t = str(sc.get('type') or '').strip()
    if t == 'toon':
        from . import toon
        return toon.scene(sc)[0], []
    if t in ends.TYPES:                                 # not offered to the AI; it comes from ends.py and only its words can be edited
        return {'type': t, **{k: schema.clean(sc[k], 90) for k in ('title', 'next', 'over') if sc.get(k)}, **{k: min(9, max(1, int(sc[k]))) for k in ('part', 'of') if str(sc.get(k) or '').isdigit()}, **({'v': sc['v']} if sc.get('v') in looks.variants()[t] else {})}, []
    if t == 'quiz':
        return quiz.scene(sc, looks.variants()[t])
    if t == decide.KIND:
        return decide.scene(sc, looks.variants()[t])
    if t == 'clip':                                      # real film, chosen by clips.py
        return {'type': t, **{k: schema.clean(sc[k], 40) for k in ('title', 'tag') if sc.get(k)}, **({'v': sc['v']} if looks.known(t, sc.get('v')) else {})}, []
    if t not in allowed:
        return {'type': 'body_scan' if fmt == 'body' else 'title', 'title': schema.clean(sc.get('title'), 60)}, [f'unknown scene type "{t}"']
    out = {'type': t}
    if looks.known(t, sc.get('v')):
        out['v'] = sc['v']
    for k, n in TEXT.items():
        if sc.get(k) not in (None, '', []) and not isinstance(sc[k], (dict, list)):
            out[k] = schema.clean(sc[k], n)
    for k in WORD:
        if isinstance(sc.get(k), str) and sc[k].strip():
            out[k] = schema.clean(sc[k], 24).lower()
    for k in ('mark', 'action'):
        if str(sc.get(k)).lower() in ('yes', 'no', 'fill', 'drain') or t in ('choice', 'duel') and str(sc.get(k)).lower() in ('top', 'bottom'):
            out[k] = str(sc[k]).lower()
    for k in ('top_object', 'bottom_object'):
        if t == 'versus' and 'object' in allowed and prop(sc.get(k)):
            out[k] = prop(sc[k])
    if t == 'object':
        out['object'] = prop(sc.get('object')); named = re.findall(r'[a-z]+', ' '.join(str(sc.get(k) or '') for k in ('object', 'title', 'label')).lower())
        ride = next((w.rstrip('s') for w in named if w.rstrip('s') in ('truck', 'train', 'bike', 'submarine', 'helicopter', 'satellite', 'rocket')), '')         # there is no single model of these, but a scene in which they drive
        if ride and 'move' in allowed:
            t = out['type'] = 'move'; out.pop('object', None); out['what'] = ride
    if t == 'object':
        if not out['object']:
            bad.append(f'object "{sc.get("object")}" does not exist (use {", ".join(PROPS)})')
    if t in looks.WORLDS:
        w = out.get('what', ''); known = looks.variants()[t]; w = next((x for x in (w, WHAT_ELSE.get(w), *(x for q in re.findall(r'[a-z]+', w) for x in (q, WHAT_ELSE.get(q)))) if x in known), '')
        out.pop('what', None); out.update({'what': w, 'v': w} if w else {})
        if not w:
            bad.append(f'{t} needs "what", one of: {", ".join(known)}')
    if t == 'chat':
        out['shape'] = out.get('shape') if out.get('shape') in ('search', 'alert') else 'message'
    if t == 'meter':
        out['level'] = out.get('level') if out.get('level') in ('low', 'medium', 'high', 'extreme') else 'high'
    if t == 'ratio':
        a, b = _num(re.sub(r'[^\d.]', '', out.get('value', ''))), _num(re.sub(r'[^\d.]', '', out.get('of', '100') or '100'))
        if not a or not b or a > b:
            bad.append('ratio needs "value" (a number) and "of" (the whole, at least as large)')
    if isinstance(sc.get('good'), bool):
        out['good'] = sc['good']
    if isinstance(sc.get('values'), list):
        out['values'] = [v for v in map(_num, sc['values']) if v is not None][:8]
    if isinstance(sc.get('items'), list):
        out['items'] = [{'label': schema.clean(i.get('label') or i.get('name'), 26), 'value': _num(re.sub(r'[^\d.\-]', '', str(i.get('value') or ''))) or 0, **kind_of(i)} for i in sc['items'] if isinstance(i, dict)][:5]
        if t == 'flow':
            out['items'] = [{'object': prop(i.get('object'), i.get('label')) or 'coins', 'label': schema.clean(i.get('label') or i.get('name'), 18), **({'value': schema.clean(i['value'], 12)} if i.get('value') not in (None, '', 0, '0') else {})} for i in sc['items'] if isinstance(i, dict)][:4]
        if t == 'diagram':
            out['items'] = [{'label': short(i.get('label') or i.get('name'), 24), 'icon': icon(i.get('icon'), i.get('label') or i.get('name'))} for i in sc['items'] if isinstance(i, dict) and (i.get('label') or i.get('name'))][:5]; out['shape'] = out.get('shape') if out.get('shape') in ('loop', 'layers') else 'chain'
        if t in ('list', 'cause'):
            out['items'] = [{'label': short(i.get('label') or i.get('name'), 24), **({'object': prop(i.get('object'))} if t == 'list' and prop(i.get('object')) else {})} for i in sc['items'] if isinstance(i, dict) and (i.get('label') or i.get('name'))][:4]
    if isinstance(sc.get('names'), list):
        out['names'] = [short(n.get('name') if isinstance(n, dict) else n, 22) for n in sc['names']][:4]
    if isinstance(sc.get('points'), list):
        out.pop('by', None) if out.get('by') not in ('sea', 'land', 'air') else None
        out['points'] = [{'name': schema.clean(p.get('name'), 20), 'lat': _num(p.get('lat')), 'lon': _num(p.get('lon'))} for p in sc['points'] if isinstance(p, dict) and _num(p.get('lat')) is not None and _num(p.get('lon')) is not None and abs(_num(p['lat'])) <= 85 and abs(_num(p['lon'])) <= 180][:5]
        P = out['points']
        if t == 'map_route' and P and max(q['lat'] for q in P) - min(q['lat'] for q in P) < 1 and max(q['lon'] for q in P) - min(q['lon'] for q in P) < 1:
            t = out['type'] = 'globe'; out['points'] = P[:1]                      # places next to each other are one dot on a map: zoom to it instead
    if isinstance(sc.get('countries'), list):
        known = countries(); got = [known.get(ALIAS.get(str(c).lower().strip(), str(c).lower().strip())) for c in sc['countries']]; out['countries'] = [c for c in got if c][:4]
        if t == 'map_zone' and None in got:
            bad.append(f'country not on the map: {[c for c, g in zip(sc["countries"], got) if not g]} (use modern country names)')
        elif far(out):
            t = out['type']
    if t == 'map_route' and str(sc.get('blocked')).lower() in ('true', 'yes', '1'):
        out['blocked'] = True
    if t == 'map_gap' and len(out.get('points') or []) == 2:
        out = gap(out); t = out['type']
    for k in ('organ', 'from', 'to'):
        if out.get(k) and out[k] not in ORGANS:
            alt = {'gut': 'intestines', 'intestine': 'intestines', 'small intestine': 'intestines', 'large intestine': 'colon', 'kidney': 'kidneys', 'lung': 'lungs', 'blood': 'arteries', 'vessels': 'arteries', 'throat': 'airway', 'bone': 'bones', 'spine': 'bones', 'eyes': 'brain', 'muscles': 'arteries', 'muscle': 'arteries'}.get(out[k])
            if alt:
                out[k] = alt
            else:
                bad.append(f'{k} "{out[k]}" does not exist (use {", ".join(ORGANS)})'); out.pop(k)
    for k in ('state', 'top_state', 'bottom_state'):
        if out.get(k) and out[k] not in STATES:
            out[k] = 'active'
    need = {'organ': ('organ',), 'travel': ('from', 'to'), 'organ_compare': ('organ',), 'map_zone': ('countries',), 'map_size': ('countries',), 'map_gap': ('points',), 'globe': ('points',), 'bars': ('items',), 'scale': ('items',), 'depth': ('items',), 'flow': ('items',), 'split': ('items',), 'map_route': ('points',), 'board': ('names',), 'document': ('title',), 'quote': ('title',), 'portrait': ('title',), 'body_clock': ('title',),
            'words': ('title',), 'chat': ('title',), 'news': ('title',), 'list': ('items',), 'cause': ('items',), 'diagram': ('items',), 'choice': ('top_label', 'bottom_label'), 'duel': ('top_label', 'bottom_label'), 'hidden': ('top_label', 'bottom_label')}.get(t, ())
    bad += [f'scene {t} needs "{k}"' for k in need if not out.get(k)]
    if t == 'duel':
        a, b = (re.search(r'\d', out.get(k, '')) for k in ('top_value', 'bottom_value'))
        if not (a and b):
            out.pop('top_value', None); out.pop('bottom_value', None)
    if t == 'chart' and len(set(out.get('values') or [])) < 2:
        bad.append('chart needs 4 or more values that really change; for one fixed number use money, object or bars')
    if t in ('bars', 'scale', 'depth', 'flow', 'split', 'list', 'cause', 'diagram') and len(out.get('items') or []) < 2 or t in ('map_route', 'map_gap') and len(out.get('points') or []) < 2 or t == 'map_size' and len(out.get('countries') or []) != 2:
        bad.append(f'scene {t} needs at least 2 entries')
    if t in ('depth', 'scale') and len({i['value'] for i in out.get('items') or [] if i['value'] > 0 or t == 'depth'}) < 2:
        bad.append(f'scene {t} needs at least 2 entries with different numbers')
    if t == 'object' and fmt not in ('money', 'map', 'case'):
        out.pop('action', None)                             # coins pour in or fly out: only where money is the subject
    if t == 'travel' and out.get('from') and out.get('from') == out.get('to'):
        bad.append('travel needs two different organs')
    if t in NEEDS_MEDIA and not media_query:
        bad.append(f'scene {t} needs a media_query')
    if out.get('value') and out.get('title') and t not in ('document', 'quote', 'portrait', 'year', 'words', 'chat', 'news'):
        out.pop('title')
    return out, bad


def fallback(shot, fmt):
    """a scene that always works, used when a picture is missing or a scene fails."""
    sc = shot.get('scene') or {}
    keep = {k: sc[k] for k in ('kicker', 'title', 'value', 'unit', 'label') if sc.get(k)}
    if fmt == 'cartoon':                                # who stands there is filled in by toon.heal()
        return {'type': 'toon', 'who': []}
    if fmt == 'body':
        return {**keep, 'type': 'body_scan', 'mood': 'calm'}
    y = str(sc.get('year') or sc.get('value') or '').strip()
    if re.fullmatch(r'1\d{3}|20\d\d', y):
        return {'type': 'year', 'year': y, 'label': keep.get('label') or keep.get('title', ''), 'kicker': keep.get('kicker', '')}
    if sc.get('type') == 'portrait' or keep.get('value') is None:
        keep['title'] = keep.get('title') or keep.get('label') or keep.pop('kicker', '') or ' '.join((shot.get('highlight') or shot['line'].split())[:2]).capitalize()      # never the first half of a sentence
        return {**keep, 'type': 'year' if re.fullmatch(r'\d{3,4}', str(sc.get('year', ''))) else 'title', **({'year': sc['year']} if sc.get('year') else {}), 'title': keep['title']}
    return {**keep, 'type': 'money' if re.search(r'[₹$€£]', str(keep['value'])) else 'title', 'title': str(keep['value']), 'label': keep.get('label', '')}


def other_scene(sb, shot_id):
    """one shot, another picture: a small reply with a different scene type for the same sentence."""
    fmt = sb['format']; s = next(x for x in sb['shots'] if x['id'] == shot_id)
    if ends.is_card(s):                                 # the channel's own card only has other stagings
        looks.restage(sb, shot_id); return sb
    if s['scene'].get('type') == 'toon':                # the same characters in another picture: no request needed
        from . import toon
        toon.again(s); return sb
    if sb.get('film') and s['scene'].get('type') == 'film':
        from . import world
        world.again(sb, [shot_id], {shot_id: 'the creator wants to see something else here: another action, other people or parts, another camera'}); return sb
    i = sb['shots'].index(s); cat = catalogue()
    ban = {s['scene']['type']} | {x['scene']['type'] for x in sb['shots'][max(0, i - 1):i + 2] if x is not s}; own = bool(sb.get('own')); free = looks.room(sb, {shot_id}); ban |= {k for k, n in free.items() if not n}; lib = '\n'.join(card(k, cat, free.get(k)) for k in library(fmt, own) if k not in ban and k in cat)

    def check(r):
        sc, bad = clean_scene(r.get('scene'), fmt, schema.clean(r.get('media_query'), 120), own)
        if bad or sc['type'] == s['scene']['type']:
            raise ValueError('; '.join(bad) or 'choose a different scene type')
        return sc, schema.clean(r.get('media_query'), 120)
    s['scene'], s['media_query'] = llm.complete_json(f'Short video "{sb["title"]}" ({LANGS[sb["language"]][0]}). Choose a better picture for this sentence: "{s["line"]}"\nPick ONE scene and fill its params; on-screen text in the narration language, 1 to 4 words.\n{lib}\nReturn JSON {{"scene": {{"type": "...", "...": "params"}}, "media_query": "2 to 5 English words naming the real subject, only for photo or portrait, else empty"}}', check, fast=True, stage='plan')
    return looks.assign(sb, looks.history())


NATIVE = r'[\u0900-\u097F\u0A80-\u0AFF]'


def one_alphabet(sc, line):
    """on-screen words use the letters of the narration: a script typed as 'aakhu gaam' never gets Gujarati or Devanagari titles beside its captions. -> the fields that do."""
    if re.search(NATIVE, line):
        return []
    flat = lambda v: ' '.join(flat(x) for x in (v.values() if isinstance(v, dict) else v)) if isinstance(v, (dict, list)) else str(v)
    return [k for k, v in sc.items() if re.search(NATIVE, flat(v))]


def redraw(sb, ids, why='There is no real photo for these sentences, so each one needs a drawn scene that shows exactly what the sentence says.'):
    """shots whose photo does not exist anywhere, or that would repeat an animation -> {id: another scene}. One small request for all of them, so a film without photos does not turn into a slide show of titles."""
    if sb.get('film'):
        from . import world
        return {i: (next(s['scene'] for s in sb['shots'] if s['id'] == i), '') for i in world.again(sb, ids, {i: why[:900] for i in ids})}
    fmt, shots = sb['format'], sb['shots']; at = {s['id']: i for i, s in enumerate(shots)}; ids = [i for i in ids if i in at]; cat = catalogue(); count = lambda v: len(v) if isinstance(v, list) else v
    while ids:                                                                    # asking for more scenes than the film has room for only brings answers that are thrown away
        free = looks.room(sb, set(ids)); kinds = [k for k in library(fmt, bool(sb.get('own'))) if k not in NEEDS_MEDIA and k in cat and free.get(k)]; cap = sum(count(free[k]) for k in kinds)
        if len(ids) <= cap:
            break
        ids = [ids[n * len(ids) // cap] for n in range(cap)]
    if not ids:
        return {}
    used = lambda i: shots[i]['scene']['type'] if 0 <= i < len(shots) and shots[i]['id'] not in ids else ''; early = lambda i: at[i] < 3 and len(shots) > 5 and not sb.get('own')
    rows = '\n'.join(f'{i}: "{shots[at[i]]["line"]}"' + (f' (the neighbours are already: {", ".join(x for x in (used(at[i] - 1), used(at[i] + 1)) if x)})' if used(at[i] - 1) or used(at[i] + 1) else '') for i in ids)
    ask = f'''Short video "{sb.get('title')}" ({LANGS[sb['language']][0]}). {why}
{rows}

SCENES (pick one per sentence, fill its params):
{chr(10).join(card(k, cat, free[k]) for k in kinds)}

Rules: never the type of a neighbour, and use many different types.{f' {", ".join(i for i in ids if early(i))} are in the first eight seconds: something happens there, never {", ".join(sorted(slow(fmt) & set(kinds)))}.' if any(map(early, ids)) else ''} On-screen text in the language and letters of the sentences, 1 to 4 words. Only numbers, dates and places that are in the sentence or are certainly true; never invent data.
Return JSON {{"scenes": {{"{ids[0]}": {{"type": "...", "...": "params"}}}}}}'''

    got, tries = {}, []; left = {k: list(free[k]) if isinstance(free[k], list) else free[k] for k in kinds}

    def check(r):
        """good scenes are kept; only the others are asked for once more."""
        near = lambda i: {x for j in (at[i] - 1, at[i] + 1) if 0 <= j < len(shots) for x in (used(j), (got.get(shots[j]['id']) or {}).get('type')) if x}
        for i in ids:
            raw = (r.get('scenes') or {}).get(i)
            if i in got or not isinstance(raw, dict):
                continue
            sc, bad = clean_scene(raw.get('scene') if isinstance(raw.get('scene'), dict) else raw, fmt, '', bool(sb.get('own')))
            if not bad and not (early(i) and sc['type'] in slow(fmt)) and not one_alphabet(sc, shots[at[i]]['line']) and sc['type'] not in NEEDS_MEDIA and sc['type'] not in near(i) and left.get(sc['type']):
                if sc['type'] not in looks.WORLDS:
                    left[sc['type']] -= 1
                elif sc['what'] in left[sc['type']]:
                    left[sc['type']].remove(sc['what'])
                else:
                    continue
                got[i] = sc
        tries.append(1)
        if len(got) < len(ids) * .6 and len(tries) < 2 or not got:
            raise ValueError(f'{len(got)} of {len(ids)} scenes are good and kept. Send ONLY these again: {", ".join(i for i in ids if i not in got)}. Types still free: {", ".join(f"{k} {count(v)}x" for k, v in left.items() if v)}. Needed params filled, never the type of a neighbour')
        return got
    try:
        return llm.complete_json(ask, check, fast=True, stage='assets', repairs=1)
    except llm.LLMError:
        if got:
            return got
        raise


def toys(sb):
    """the shots of a film whose picture the AI once built as a 3D toy model."""
    return [s['id'] for s in sb.get('shots') or [] if (s.get('scene') or {}).get('type') == 'custom'] if sb.get('engine') == 'scenes' else []


def real(sb):
    """those shots are chosen anew by complete(): real photos, maps and graphics. Words and voice stay."""
    ids = set(toys(sb))
    for s in sb['shots']:
        if s['id'] in ids:
            s['scene'], s['media_query'], s['fresh'] = fallback({**s, 'scene': {}}, sb['format']), '', 'new'
    return ids


def complete(sb):
    """lines that were typed in by hand get what the others have: the text for the voice and a scene that shows them. The typed words are never touched.
    Always succeeds: without the AI the voice reads the line as it is written and a plain scene stays."""
    fmt, lang, shots = sb['format'], sb['language'], sb['shots']; todo = [s for s in shots if s.get('fresh')]; nat = native(lang)
    for s in todo:
        if quiz.is_quiz(s):
            (decide if decide.is_card(s) else quiz).reread(s)
    if not todo:
        return sb
    if fmt == 'cartoon':
        from . import toon
        return toon.complete(sb, todo)
    if sb.get('film'):
        from . import world
        return world.complete(sb, todo)
    log(f'{len(todo)} new or changed {"line" if len(todo) == 1 else "lines"}: writing the voice text and choosing the scene', 'plan', pct=10)
    for n in range(0, len(todo), 12):
        part = todo[n:n + 12]; ids = {s['id'] for s in part}; at = {s['id']: i for i, s in enumerate(shots)}; cat = catalogue(); free = looks.room(sb, ids); own = bool(sb.get('own')); kinds = [k for k in library(fmt, own) if k in cat and free.get(k)]
        beside = lambda i: {shots[j]['scene']['type'] for j in (i - 1, i + 1) if 0 <= j < len(shots) and shots[j]['id'] not in ids} - {'photo', 'portrait'}; wish = lambda s: s.get('visual') if s.get('visual') not in (None, '', s['line']) else ''; speak = [s['id'] for s in part if nat and not s.get('speech') and not re.search(nat[2], s['line'])]
        rows = '\n'.join(f'{s["id"]}: "{s["line"]}"' + (f' (changed by the creator; scene so far: {json.dumps(s["scene"], ensure_ascii=False)[:300]} - keep its type if it still shows this sentence, but correct every word and number in it)' if s['fresh'] == 'edited' else '') + (f' (neighbours: {", ".join(sorted(beside(at[s["id"]])))})' if beside(at[s['id']]) else '') + (f' WANTED: {wish(s)[:260]}' if wish(s) else '') for s in part)
        story_ = ' '.join(s['line'] for s in shots); near = story_ if len(story_) < 2600 else ' '.join(x['line'] for x in shots[max(0, at[part[0]['id']] - 6):at[part[-1]['id']] + 7])[:2600]
        ask = f'''The creator of the video "{sb.get('title')}" ({LANGS[lang][0]}) typed these sentences into its script. Choose the picture for each{f" and write how the narrator says it" if speak else ""}. Never change, correct or shorten the sentences.
THE SCRIPT AROUND THEM: {near}

THE SENTENCES
{rows}

SCENES (one per sentence, fill its params):
{chr(10).join(card(k, cat, free[k]) for k in kinds)}

Rules: never the type of a neighbour. On-screen text in the language and letters of the sentences, 1 to 4 words. Only numbers, dates and places that are in the sentence or certainly true; never invent data. media_query: the exact title of an English Wikipedia article about the thing to show, only for photo or portrait, else "".{(' WANTED is what the creator asked to see there. ' + TRUE) if any(wish(s) for s in part) else ''}{f"""
"speech" for {', '.join(speak)}: the very same sentence, word for word, in {nat[1]} letters (English words stay in English letters, numbers and years written out as they are spoken).""" if speak else ''}
Return JSON {{"lines": {{"{part[0]['id']}": {{"scene": {{"type": "...", "...": "params"}}, "media_query": ""{', "speech": "..."' if speak else ''}}}}}}}'''

        def check(r):
            got = {}
            for s in part:
                raw = (r.get('lines') or {}).get(s['id'])
                if not isinstance(raw, dict):
                    raise ValueError(f'{s["id"]} is missing')
                say = schema.clean(raw.get('speech'), 500); q = schema.clean(raw.get('media_query'), 120); sc, bad = clean_scene(raw.get('scene'), fmt, q, own)
                if s['id'] in speak and (not re.search(nat[2], say) or not .55 < len(say.split()) / max(1, len(s['line'].split())) < 2.2):
                    raise ValueError(f'speech of {s["id"]} must be the same sentence in {nat[1]} letters')
                got[s['id']] = (say if s['id'] in speak else '', None if bad or one_alphabet(sc, s['line']) or sc['type'] in beside(at[s['id']]) else sc, q)
            if sum(v[1] is not None for v in got.values()) < len(part) * .6:
                raise ValueError('too few scenes can be used: every sentence needs a type from the list with its needed params, different from its neighbours')
            return got
        try:
            got = llm.complete_json(ask, check, fast=True, stage='plan', repairs=2)
        except llm.LLMError as e:
            log(f'the AI did not answer ({str(e)[:100]}); the new lines get a simple scene', 'plan', 'warn'); got = {}
        for s in part:
            say, sc, q = got.get(s['id'], ('', None, ''))
            if say:
                s['speech'] = say
            if sc and not ends.is_card(s):
                if sc['type'] == s['scene'].get('type') and sc.get('what') == s['scene'].get('what') and s['scene'].get('v'):
                    sc['v'] = s['scene']['v']                                   # the same animation with the new words
                s['scene'], s['media_query'] = sc, q if sc['type'] in NEEDS_MEDIA or q else ''
            elif not ends.is_card(s) and (s['fresh'] == 'new' or s['scene'].get('type') in NEEDS_MEDIA and not s.get('media_query')):
                s['scene'] = fallback({**s, 'scene': {}}, fmt)
            s.pop('fresh', None)
    return vary(sb)


def swap(s, free, beside):
    """the same content in another scene, without asking anybody. None when nothing fits."""
    sc = s['scene']; L = [i for i in sc.get('items') or [] if i.get('label')]; keep = {k: sc[k] for k in ('kicker',) if sc.get(k)}; title = sc.get('title') or sc.get('label') or ''; out = []
    if len(L) > 1 and sc['type'] in ('flow', 'list', 'cause', 'diagram'):
        out += [{**keep, 'type': 'cause', 'items': [{'label': i['label']} for i in L[:4]]}, {**keep, 'type': 'list', 'items': [{k: i[k] for k in ('label', 'object') if i.get(k)} for i in L[:4]]}]
    if sc['type'] == 'versus' and sc.get('top_label') and sc.get('bottom_label') and not re.search(r'\d', str(sc.get('top_value', '')) + str(sc.get('bottom_value', ''))):
        out += [{**keep, 'type': 'list', 'items': [{'label': sc['top_label']}, {'label': sc['bottom_label']}]}]
    if not sc.get('value') and 1 < len(title.split()) < 7:
        out += [{**keep, 'type': 'words', 'title': title}, {**keep, 'type': 'title', 'title': title}]
    elif sc.get('value') and sc['type'] not in ('title', 'money'):
        out += [{**keep, 'type': 'title', 'title': f"{sc['value']} {sc.get('unit', '')}".strip(), 'label': sc.get('label', '')}]
    return next((c for c in out if free.get(c['type']) and c['type'] not in beside and c['type'] != sc['type']), None)


def vary(sb):
    """the whole video at once: no animation comes twice. Shots that would repeat one get another scene: first one small request for all of them, then simple swaps."""
    shots = sb['shots']; at = {s['id']: i for i, s in enumerate(shots)}; first = looks.surplus(sb); beside = lambda i: {shots[j]['scene']['type'] for j in (i - 1, i + 1) if 0 <= j < len(shots)}
    def ask(ids):
        try:
            new = redraw(sb, ids, 'The film already shows the usual pictures more often than it has different animations, so each of these sentences needs another scene that shows exactly what it says.')
        except Exception as e:
            log(f'no other scenes for repeated ones ({str(e)[:90]})', 'plan', 'warn'); return False
        kind = lambda j: (new.get(shots[j]['id']) or shots[j]['scene'])['type'] if 0 <= j < len(shots) else None      # the neighbours as they will be, not as they were
        while bad := next((i for i in new if new[i]['type'] in (kind(at[i] - 1), kind(at[i] + 1))), None):
            new.pop(bad)
        for i, sc in new.items():
            shots[at[i]]['scene'] = sc; shots[at[i]]['media_query'] = ''
        return True

    def simple():
        for i in looks.surplus(sb):
            s = shots[at[i]]; free = looks.room(sb, {i}); old = s['scene'], s.get('media_query', ''); num = f"{old[0].get('value') or ''} {old[0].get('unit') or ''}".strip()
            key = short(' '.join(s.get('highlight') or []) or s['line'], 34)      # when nothing else is at hand: the number, or the key words of the line
            for sc in (swap(s, free, beside(at[i])), fallback(s, sb['format']), num and {'type': 'title', 'title': num, 'label': old[0].get('label') or ''}, {'type': 'words', 'title': key}, {'type': 'title', 'title': key}):
                if not sc or not free.get(sc['type']) or sc['type'] in beside(at[i]) or sc['type'] in NEEDS_MEDIA:
                    continue
                s['scene'], s['media_query'] = sc, ''
                if i not in looks.surplus(sb):
                    break
                s['scene'], s['media_query'] = old                                # that one has been shown as well

    last, online = 10 ** 6, llm.provider_name() != 'offline'
    for _ in range(5):
        ids = looks.surplus(sb); last, before = len(ids), last; ids = ids[:45]
        if len(ids) < 2 or last >= before or not online or not ask(ids):
            break
    simple()
    if online and looks.surplus(sb) and ask(looks.surplus(sb)[:45]):              # the last one or two
        simple()
    if first:
        log(f'{len(first)} shots would have repeated an animation: {len(first) - len(looks.surplus(sb))} got another one', 'plan')
    sb['varied'] = True; return sb


def repair_media(sb, have, other=None):
    """a scene that needs a photo but got none borrows a related photo of this film, or becomes a drawn scene (other: asks for a fitting one)."""
    words = lambda s: {w.lower() for w in re.findall(r'\w{2,}', s.get('media_query') or '')} - {'the', 'of', 'and', 'in', 'at', 'de'}
    borrow, lost = {}, []; inside = lambda a, b: a <= b and (len(a) > 1 or a == b)                      # 'Bihar' says nothing about the 'Government of Bihar'
    for s in sb['shots']:
        if s['id'] in have or s['scene']['type'] not in NEEDS_MEDIA:
            continue
        near = [o for o in sb['shots'] if o['id'] in have and words(s) and words(o) and (inside(words(o), words(s)) or words(s) <= words(o)) and not re.search(r'\d', (o.get('media_query') or '') + (s.get('media_query') or ''))]      # the same subject only: never a 2021 photo under a 1956 line
        if s['scene']['type'] != 'portrait':                                   # somebody's face only under a line about exactly that person
            near = [o for o in near if o['scene']['type'] != 'portrait' or words(o) == words(s)]
        if s['scene']['type'] == 'portrait':                                   # the same face again, in another staging
            near = [o for o in near if o['scene']['type'] == 'portrait' and o['media_query'].lower() == s['media_query'].lower()]
        if isinstance(have, dict) and s['scene']['type'] != 'portrait':           # people are shown under their own sentence only: elsewhere a stranger would pass for a victim
            near = [o for o in near if not (have[o['id']] or {}).get('people')]
        at = {o['id']: i for i, o in enumerate(sb['shots'])}; uses = lambda o: [at[o['id']]] + [at[k] for k, v in borrow.items() if v == o['id']]
        near = [o for o in near if len(uses(o)) < 4]; apart = [o for o in near if all(abs(at[s['id']] - i) > 1 for i in uses(o))]
        near = apart or (near if s['scene']['type'] == 'photo' else [])        # never more than four times; twice in a row only as another crop of a thing
        if near:
            borrow[s['id']] = min(near, key=lambda o: len(uses(o)))['id']
        else:
            lost.append(s)
    try:
        new = other(sb, [s['id'] for s in lost]) if other and lost else {}
    except Exception as e:
        log(f'no other scenes ({str(e)[:90]}); using titles', 'assets', 'warn'); new = {}
    for i, s in enumerate(sb['shots']):
        if s in lost:
            sc = new.get(s['id']); s['scene'] = sc if sc and (not i or sb['shots'][i - 1]['scene']['type'] != sc['type']) else fallback(s, sb.get('format'))
    return borrow


PACE = {'history': .92}         # the history narrator reads a little slower
TOP = 60                        # shots per short
TOP_LONG = 190                  # shots per 16:9 film


def pace(lang, fmt=None, opts=None):
    """words per second of the narrator: every recording is brought to the same syllables per second (voice._even)."""
    return voice.tempo(lang, opts) / voice.PER_WORD.get(lang, 1.7)


def target(req, fmt):
    """(fewest, most) words for the wanted length. Three minutes is the limit for Shorts, so 180 s aims a little lower."""
    if req.get('wide'):
        n = (voice.goal(req) - ends.seconds(req) - decide.seconds(req)) * talk.part(req) * pace(req['language'], fmt, req.get('opts')); return round(n * 1.0), round(n * 1.1)          # rather a little too much: a voice can be hurried, but never stretched
    secs = min(req['length'], 171); n = (secs - ends.seconds(req) - decide.seconds(req)) * talk.part(req) * pace(req['language'], fmt, req.get('opts')); return round(n * .97), round(n * (1.08 if secs < 171 else 1.05))


# ---------------------------------------------------------------- 1. the story
def extra(req, fmt):
    """what this one video has to know besides its topic: its place in a series, and what the viewers of the channel did so far."""
    from . import learn, market, presets, series
    return ''.join(x + '\n' for x in (series.brief(req), presets.brief(req), market.brief(req, fmt), '' if fmt == 'cartoon' else learn.brief(fmt)) if x)


def native(lang):
    return {'gu': ('Gujarati', 'Gujarati', r'[\u0A80-\u0AFF]'), 'hi': ('Hindi', 'Devanagari', r'[\u0900-\u097F]'), 'hinglish': ('Hindi', 'Devanagari', r'[\u0900-\u097F]')}.get(lang)


def shown(lang):
    """the language of what people read on YouTube is the language they hear; an English title goes along by itself."""
    return f'"title", "yt_title" and "description" are written in {LANGS[lang][0]}' + ('' if lang == 'en' else ', also when the topic above is in English; well-known names and numbers may stay in Latin letters') + '.'


DECENT = 'No swear words, slurs or insults anywhere, not even as a quote or in another language ("he cursed his teacher" is enough); nothing graphic about wounds, sex or drugs. Advertisers must be happy to stand next to this video.'
THUMB = '"thumb": {"words": ["three different texts for the cover, 2 to 4 words each, in the narration language and letters: a true, concrete shock or open question that makes a stranger tap, never the title again; at least one of them names the main person, thing or place, so that everybody sees at once what the video is about"], "scene": "for the painter of the cover, in English, 20 to 40 words: the one most dangerous, strange or impossible moment of this true story as a single picture. One big subject in front, seen close, something visibly wrong or about to happen, strong light against dark, two strong colours. Real people only from behind or as a silhouette. No text, no blood, nothing the video does not tell", "number": "the one most astonishing number of the story with its unit, at most 9 characters, or empty", "pictures": ["three exact titles of English Wikipedia articles whose photos tell a stranger at one glance what this video is about, the most striking first: the person, place, ship, animal, building or event itself, or its visible result (1906 San Francisco earthquake, Collapsed building, Seismometer); never something the topic is only compared with, never a calm building from outside, a skyline, a stadium, an office, a district or a document unless it is being destroyed"]}'


POLITE = {'hinglish': 'Speak to the listener with respect, always "aap": aap, aapka, aapki, aapke, aapko, aapne, with the polite verb (dekhiye, sochiye, aap jaante hain). NEVER tu, tera, tujhe, tum, tumhara, tumhe and never "socho", "dekho", "karo"; also nobody inside the story says them.',
          'hi': 'Speak to the listener with respect, always "आप": आप, आपका, आपकी, आपके, आपको, आपने, with the polite verb (देखिए, सोचिए, आप जानते हैं). NEVER तू, तेरा, तुझे, तुम, तुम्हारा, तुम्हें and never "सोचो", "देखो", "करो"; also nobody inside the story says them.',
          'gu': 'Speak to the listener with respect, always "તમે": તમે, તમારું, તમારી, તમને, with the polite verb (જુઓ, વિચારો, તમે જાણો છો). NEVER તું, તારું, તારી, તને; also nobody inside the story says them.'}
_W = lambda *w: r'(?<![\w\u0900-\u097F\u0A80-\u0AFF])(?:' + '|'.join(w) + r')(?![\w\u0900-\u097F\u0A80-\u0AFF])'
RUDE = re.compile(_W('tu', 'tum', 'tumne', 'tune', 'tera', 'teri', 'tere', 'tujhe', 'tujhko', 'tujhse', 'tumhar[aie]', 'tumhe', 'tumhein?', 'tumko', 'tumse', 'socho', 'dekho', 'batao', 'samjho', 'तू', 'तूने', 'तुम', 'तुमने', 'तुमको', 'तुमसे', 'तेर[ाीे]', 'तुझे', 'तुझको', 'तुझसे', 'तुम्हार[ाीे]', 'तुम्हें', 'सोचो', 'देखो', 'बताओ', 'समझो',
                  'તું', 'તેં', 'તને', 'તાર[ાી]', 'તારું', 'તારાં', 'તારે'), re.I)
SWAP = [(a, b) for a, b in (('tumne|tune', 'aapne'), ('tum|tu', 'aap'), ('tera|tumhara', 'aapka'), ('teri|tumhari', 'aapki'), ('tere|tumhare', 'aapke'), ('tujhe|tujhko|tumhe|tumhein?|tumko', 'aapko'), ('tujhse|tumse', 'aapse'), ('socho', 'sochiye'), ('dekho', 'dekhiye'), ('batao', 'bataiye'), ('samjho', 'samjhiye'),
        ('तुमने|तूने', 'आपने'), ('तुम|तू', 'आप'), ('तेरा|तुम्हारा', 'आपका'), ('तेरी|तुम्हारी', 'आपकी'), ('तेरे|तुम्हारे', 'आपके'), ('तुझे|तुझको|तुम्हें|तुमको', 'आपको'), ('तुझसे|तुमसे', 'आपसे'), ('सोचो', 'सोचिए'), ('देखो', 'देखिए'), ('बताओ', 'बताइए'), ('समझो', 'समझिए'),
        ('તું', 'તમે'), ('તેં', 'તમે'), ('તને', 'તમને'), ('તારા', 'તમારા'), ('તારી', 'તમારી'), ('તારું', 'તમારું'), ('તારાં', 'તમારાં'), ('તારે', 'તમારે'))]


def polite(sb):
    """nobody is ever called tu or tum: whatever slipped through in the story, the voice text, the pictures or the titles is said again with aap. The user's own script stays as it is."""
    if sb.get('language') == 'en':
        return sb
    found = {}; own = bool(sb.get('own'))

    def walk(x, at):
        for k, v in list(x.items() if isinstance(x, dict) else enumerate(x)):
            if own and k in ('line', 'speech', 'shots') or k in ('media_query', 'id', 'type', 'own', 'subject', 'sources', 'tags', 'hashtags', 'highlight', 'opts'):
                continue
            if isinstance(v, str):
                if RUDE.search(v):
                    found['/'.join(map(str, (*at, k)))] = (x, k, v)
            elif isinstance(v, (dict, list)):
                walk(v, (*at, k))
    walk(sb, ())
    if not found:
        return sb
    ask = f'''These texts of a {LANGS[sb['language']][0]} video say tu or tum. Say each one again with the respectful form: the pronoun AND its verb (tum jaante ho -> aap jaante hain; socho -> sochiye). Change nothing else: same meaning, same facts, same letters and script, about the same number of words. If the word is not a pronoun there, return the text unchanged.
{json.dumps({k: v[2] for k, v in found.items()}, ensure_ascii=False, indent=1)}
Return ONLY JSON with the same keys and the new texts.'''

    def check(r):
        out = {k: schema.clean(r.get(k), 600) for k in found}; bad = [k for k, v in out.items() if not v or RUDE.search(v) or not .6 < len(v) / max(1, len(found[k][2])) < 1.7]
        if bad:
            raise ValueError('still not polite, missing or much longer: ' + ', '.join(bad[:6]))
        return out
    try:
        new = llm.complete_json(ask, check, fast=True, stage='plan', repairs=1)
    except Exception as e:
        log(f'the polite form was put in word by word ({str(e)[:80]})', 'plan', 'warn'); new = {}
    for k, (x, i, v) in found.items():
        t = new.get(k) or v
        for a, b in SWAP if k not in new else ():
            t = re.sub(_W(a), lambda m, b=b: b.capitalize() if m[0][0].isupper() else b, t, flags=re.I)
        x[i] = t
    for s in sb['shots']:
        s['highlight'] = [h for h in s.get('highlight') or [] if h.lower() in s['line'].lower()]
    log(f'{len(found)} texts now say aap', 'plan'); return sb


def manners(req):
    """rules of the channel that hold for every sentence of every video."""
    return '\n'.join('- ' + x for x in (POLITE.get(req['language']), options.brief(req)) if x)


HOOK = '''THE FIRST THREE SECONDS decide everything; most strangers leave there.
- Sentence 1 has 5 to 9 words and is spoken in under three seconds. It drops the viewer into the one moment nobody can look away from: something concrete that should be impossible, is about to go wrong, or is shocking to hear somebody say. A picture, never a statement about the topic.
- Sentence 2 (at most 10 words) makes it worse or stranger. It explains nothing and calms nobody. Neither begins with "he", "she" or "they" for somebody not named yet: say the name or who it is (a father, a pilot).
- Sentence 3 is still that moment: somebody does something, or it gets worse. This is where this channel lost every fourth viewer, each time with a date, a village, a year or "this is the story of". Place and time come later, inside a sentence in which something happens.
- The question these two open is answered only in the last quarter.
- Work it out: think of five different openings, throw away every one that would fit another video too, that needs knowledge the viewer does not have, or that could be answered with "so what?". Take the one that a bored person with no interest in the topic would stop for. It must be true to the story.
- Weak, because it is only normal life: "Son, give me one rupee today." Strong, because it contradicts itself: "My father is rich. Every morning he begs me for one rupee." Never use this example.'''


HOLD = '''KEEP THEM TO THE LAST WORD
- One secret carries the whole video: something the viewer can nearly guess, but not quite. Let him feel early that something does not fit, and never hint at the answer before the last quarter.
- Every 12 to 15 seconds one clue brings the answer closer and opens the next small question before the last one closes. After about a third the obvious answer turns out to be wrong.
- Seconds 4 to 9 lose the most people after the first moment: no background, no introduction, no year. The story simply goes on, and it gets worse.
- No sentence may be cut without loss. A sentence that only explains, repeats, praises or prepares ("aisa hi hua", "baat yeh hai", "kahani shuru hoti hai") goes out. After each sentence the listener asks "and then?" or "but why?", and the next one does not quite answer.
- The last sentence is the answer or its consequence, short, and there the film ends: no summary, no moral.
- Be fair: the answer is concrete, true, bigger than what he guessed, and explains the first sentence. He must leave satisfied, never cheated. Never promise what the story does not hold.'''


def room(secs):
    """how big a story may be, so that it is told completely in this time."""
    return next(t for most, t in (
        (35, 'ONE moment: one person or thing, one wish or question, one obstacle, one turn, the end. No side fact at all.'),
        (50, 'ONE small story: one person or thing, what they want and why, two steps that make it worse, one turn, the end and what it means.'),
        (75, 'One story: the wish or question and its reason, three steps, each worse than the last, the turn, what happened then, the end and what it means.'),
        (130, 'A full story: the reason behind it, a first try that fails, three to five steps, a low point, the turn, the decisive moment in detail, what became of everybody.'),
        (200, 'A rich story in three acts: people the viewer gets to know, a plan, its failure, a new danger half way, the low point, the turn, the decisive moment in detail, what became of everybody.'),
        (10 ** 6, 'A film in acts: every act has its own goal, trouble and turn, all of them push the ONE big question on; every thread that is opened is also closed, and the end is prepared from the beginning.')) if secs <= most)


COMPLETE = 'A stranger who hears it once must be able to answer without guessing: Who is it about? What do they want, and why? What stands in the way? What happens because of that, step by step? What turns it around? How does it end for them? What does the end say about the beginning? Choose a story so small that all of this fits; never cut the end to save the middle. The last quarter of the words belongs to the turn, the end and its meaning.'


def story_prompt(req, fmt, avoid, ref, shape, lo, hi):
    lang = LANGS[req['language']][0]; secs = req['length']; f = formats.FORMATS[fmt]; name, how = shape
    grow = {0: 'one or two sentences per part', 1: 'two to four sentences per part', 2: 'three to eight sentences per part, "rise" is the longest (three or more separate steps), and a fresh question or surprise every 20 to 25 seconds so nobody leaves. Change gear just as often: two or three quick short sentences, then one slow moment full of detail, then a question straight to the listener or a comparison with something they touched today. Never close a small question before the next one is open; the big one from the hook stays open until the climax'}[0 if secs <= 45 else 1 if secs <= 100 else 2]
    return f'''You are the head writer of a storytelling channel whose vertical shorts are watched to the last second and then again. Write the COMPLETE narration of one video as one flowing story with a beginning, a middle and an end.

TOPIC: {req['idea']}
KIND: {f['label']}. {CRAFT[fmt]}
THIS VIDEO IS TOLD AS "{name}": {how}
{extra(req, fmt)}NARRATION LANGUAGE: {lang}.{" Everyday spoken words of a top Indian YouTuber (lekin, dil, dimaag, paisa), never bookish words, never translated English." if native(req['language']) else ''}
LENGTH: {secs} seconds, that is {lo} to {hi} words in total. Count them: a shorter text is an unfinished story and is rejected. {grow.capitalize()}.
HOW BIG THE STORY IS: {room(secs)}
{COMPLETE}
{('REFERENCE (from Wikipedia; trust it for names, dates and numbers; ignore it if it is about something else):' + chr(10) + ref) if ref else ''}
{HOOK}
{HOLD}
THE PARTS (all eight, in this order; a listener must never notice them)
1 hook: the two sentences described above. Its first three words already carry the shock. No greeting, no "did you know", no "imagine", no date first, no "in this video".
2 setup: who, where, when, told while something happens. It never begins with a date or a place. The listener can now see the place and the person (or the body, the country, the money).
3 stakes: what they want or need, and what is lost if it fails. Why should I care?
4 rise: what happens next, step by step. Each step happens BECAUSE of the one before: "so", "but", "which is why", "and then".
5 turn: the thing nobody expected, at about two thirds.
6 climax: the decisive moment itself, told in detail: what exactly happened.
7 after: what became of it. The person's fate, the number of dead or saved, what your body looks like afterwards, who owns it today. Never leave the listener asking "and then?".
8 payoff: the answer to the hook in one line people repeat to a friend. {'It is the last thing that is said, and the video starts again at once: its last words must make the first sentence sound new, as if it were the next one.' if not req.get('wide') else 'Read again from the top, it leads back into the hook.'}
STYLE
- Tell it, do not list it. Every sentence grows out of the one before; if two sentences could swap places, rewrite them. Full, natural sentences of mixed length (mostly 9 to 16 words). A chain of tiny chopped sentences is the most common mistake.
- Somebody who knows nothing about the topic understands everything: explain each name or term in the same sentence, in passing.
- One specific, surprising detail (a number, an object, a sound, a name) in at least every second sentence. No filler, no moralising, no "here is the twist".
{GOOD[req['language']]}
- {DECENT}
{manners(req)}
- Only true, checkable facts, the right date next to the right number. Unsure of a number or a quote? Leave it out. No health advice, only what happens.
{('Already made, choose another angle: ' + '; '.join(avoid[:12])) if avoid else ''}
Variation seed {random.randrange(10**6)}.

{shown(req['language'])}
Return ONLY JSON:
{{"subject": "exact title of the English Wikipedia article this story is about", "secret": "the answer the viewer waits for, one sentence; it is told only in climax or payoff", "hooks": ["three different hooks, best first", "...", "..."], "title": "short title", {TITLE}, "description": "2 sentences. The first one alone (at most 140 characters) already makes a stranger curious and holds the name people search for, because only this is seen before a tap on more; the second leaves the open question. Never repeat the title", {FOUND}, "music": "{'|'.join(MOODS)}", {THUMB},
"story": [{{"part": "hook", "text": "..."}}, {{"part": "setup", "text": "..."}}, {{"part": "stakes", "text": "..."}}, {{"part": "rise", "text": "..."}}, {{"part": "turn", "text": "..."}}, {{"part": "climax", "text": "..."}}, {{"part": "after", "text": "..."}}, {{"part": "payoff", "text": "..."}}]}}'''


formats.kin(PICTURES)
SHAPES.update({
    'city': {'the walk': 'The viewer walks: every stop is a real spot, a few steps from the last one, and the story of each opens the door to the next.', 'layers': 'Dig down. Start on the street of today and go one age deeper with every part, until the first people who ever settled here.', 'one day, one gate': 'Everything is told from one single spot (a gate, a stairwell, a square): what this stone saw in one age after the other.', 'lost and found': 'Something here vanished or was forgotten. Search for it through the town until the last part shows where it is.'},
    'rank': {'the countdown': 'Five, four, three, two, one. Every place beats the one before in the same measured thing, and the story of each is a small surprise of its own.', 'the wrong guess': 'Say at once what everybody would put first, and that it is not even close. Count down and let that favourite fall out early.', 'the duel at the top': 'Three places quickly, then the last two against each other, detail after detail, until one wins.'},
    'myth': {'the trial': 'The belief stands in court: the strongest argument for it, then one piece of evidence after the other against it, then the verdict.', 'the experiment': 'Somebody really tested it. Follow the test step by step; the result is not what they hoped.', 'the source': 'Trace the sentence back from mouth to mouth to the one person, newspaper or advert that began it.', 'half true': 'Begin by proving it wrong, then find the small part that is right, and why just that part matters.'},
    'day': {'the clock': 'From waking to sleeping. Every part has its time of day, and the hours grow more dangerous.', 'the one rule': 'There is one rule nobody may break. The whole day circles around it, and in the evening it nearly happens.', 'last day': 'It is the last day before everything changes, and nobody knows it yet.'},
    'secret': {'look closer': 'The small thing first, then the wrong explanation everybody gives, then the real one, then where else it hides.', 'without it': 'Take the detail away in the mind and let the day run on: what goes wrong first, second, third. Then the day it really happened.', 'the inventor': 'Somebody was angry, bored or in debt. Follow this one person until the detail is born.'},
})
WAYS = {         # how one chapter of a long film is told: every chapter another way, so nobody can guess what the next minutes feel like
    'detective': 'Put one odd clue on the table, draw the conclusion everybody draws, then break it with the next clue.',
    'eyewitness': 'Only what one named person in that place could see, hear, smell and fear, minute by minute.',
    'duel': 'Two sides want opposite things. Every move is answered at once, and the stakes grow with every answer.',
    'countdown': 'A known moment is coming closer (three days, three hours, three minutes). Every beat closes one way out.',
    'experiment': 'Let the viewer try something in their head or with their hands right now, then explain why it ends the way it does and what that has to do with the story.',
    'wrong guess': 'Ask the viewer to guess one number or one answer, let them be wrong, then prove the real one step by step.',
    'follow the thing': 'Follow one single thing (a coin, a drop, a letter, a breath, a truck) from hand to hand and see everything through it.',
    'zoom': 'Start with something that fits into a hand and end at the size of a country or a planet, or the other way round, each step compared with the last.',
    'what if': 'Change one small thing and tell what would have happened. Then return to what really did happen, which now feels different.',
    'rapid fire': 'Five or six true facts in quick, short sentences, each one topping the last, then one long calm sentence that lands them.',
    'the mistake': 'Everybody believed one simple thing. Why that was reasonable, the tiny detail that broke it, and what it cost.',
    'then and now': 'The same place or the same moment of the day, long ago and today, cut against each other until one difference explains everything.',
}
PARTS = ('hook', 'setup', 'stakes', 'rise', 'turn', 'climax', 'after', 'payoff')


def count(parts):
    return sum(len(script.words(p['text'])) for p in parts)


DATE = re.compile(r'\b(1[0-9]\d\d|20\d\d)\b|[१२][०-९]{3}|[૧૨][૦-૯]{3}|\b(january|february|march|april|june|july|august|september|october|november|december|janwari|farvari|agast|sitambar|aktubar|navambar|disambar)\b', re.I)


def dated(line):
    """does this sentence begin with a year or a month? "Yeh 26 September 1983 ki raat thi": nothing happens yet."""
    return bool(DATE.search(' '.join(line.split()[:5])))


def openings(parts, meta, req, fmt):
    """the first three sentences once more, by somebody who thinks of nothing else: six different ones, judged as a stranger with his thumb on the screen. The story behind them stays."""
    S = script.sentences(' '.join(p['text'] for p in parts[:3])); lang = LANGS[req['language']][0]; own = len(script.sentences(parts[0]['text']))
    if len(S) < 4 or own < 3 and (len(parts) < 2 or len(script.sentences(parts[1]['text'])) < 3 - own):
        return parts
    from . import learn, market; tries = [0]
    ask = f'''Half of all strangers swipe this channel's videos away within three seconds. Your only job is the opening. Narration language: {lang}.
THE WHOLE STORY: {' '.join(p['text'] for p in parts)[:5000]}
ITS OPENING NOW: 1) {S[0]} 2) {S[1]} 3) {S[2]}
THEN COMES: {S[3]}
{HOOK}
{chr(10).join(x for x in (market.brief(req, fmt), learn.brief(fmt)) if x)}
Write six openings that have nothing in common: (a) the worst moment, already happening, (b) a sentence that contradicts itself and is true, (c) something the viewer did or touched today that suddenly is not harmless, (d) a small wrong detail nobody can explain, (e) somebody decides something no sane person would, (f) your own idea.
Each has three sentences: "one" 5 to 9 words, "two" at most 10 words and worse, "three" at most 14 words, still action, holding whatever of the old sentence 3 the listener needs for what comes next. No sentence begins with a date, a year or a place. Only facts of the story above. The answer is never given away. "THEN COMES" must follow naturally.
Then be the stranger on the bus: for each opening say honestly how many of ten would still be there after three seconds ("stay"). If none reaches 8, write better ones first.
"kind": the letter of the way, a to f.
"see": what the picture shows during sentence one, in English, 3 to 10 words: the thing itself, close, in the middle of it happening. Never a map, a date, a building from outside or a text.
{manners(req)}
Return ONLY JSON {{"openings": [{{"kind": "a", "one": "...", "two": "...", "three": "...", "see": "...", "stay": 8}}], "best": 1}}'''

    def check(d):
        tries[0] += 1; L = d['openings']; best = L[max(0, min(len(L) - 1, int(d.get('best') or 1) - 1))]; bad = 'the best opening is still weak' if int(best.get('stay') or 0) < 8 else ''; best = max(L, key=lambda x: (int(x.get('stay') or 0), x is best)) if bad else best; T = three(best)
        if bad and tries[0] < 2:
            raise ValueError(bad + ': think again about what in this story would stop somebody who does not care')
        return T, schema.clean(best.get('see'), 90), way(best, L), second(best, L)

    def three(x):
        """the sentences of one opening, or ValueError with what is wrong."""
        T = [schema.clean(re.sub(r'\*\*|[\[\]#]', '', str(x.get(k) or '')), 200) for k in ('one', 'two', 'three')]; n = [len(script.words(t)) for t in T]; T = [t if t[-1:] in '.?!।…"”' else t + '.' for t in T]
        if not (3 <= n[0] <= (10 if tries[0] < 2 else 11) and 2 <= n[1] <= 14 and 3 <= n[2] <= 20):
            raise ValueError(f'the sentences have {n} words; they must have 5 to 9, at most 10 and at most 14')
        if any(dated(t) for t in T):
            raise ValueError('no sentence of the opening may begin with a date')
        if len(re.findall(r'[\u0900-\u0aff]', ' '.join(T))) * 4 < len(re.findall(r'[\u0900-\u0aff]', ' '.join(S[:3]))):
            raise ValueError('write the opening in the same letters as the story')
        return T

    def way(x, L):
        k = str(x.get('kind') or '').strip(' ()').lower()[:1]; return k if k in 'abcdef' and k else 'abcdef'[min(5, L.index(x))]

    def second(best, L):
        """the strongest one that begins in another way: the user may choose it (see opening.py). None when no other is good enough."""
        for x in sorted((x for x in L if x is not best and way(x, L) != way(best, L)), key=lambda x: -int(x.get('stay') or 0)):
            try:
                return {'lines': three(x), 'see': schema.clean(x.get('see'), 90), 'way': way(x, L)}
            except ValueError:
                continue
    try:
        T, see, how, more = llm.complete_json(ask, check, fast='writer', stage='plan', repairs=2)
    except Exception as e:                                                      # the story has an opening already
        log(f'opening kept as it was ({str(e)[:90]})', 'plan', 'warn'); return parts
    meta.update(see=see, way=how, **({'alt': {**more, 'now': T}} if more and more['see'] else {})); out = [dict(p) for p in parts]; a = script.sentences(parts[0]['text'])
    if own >= 3:
        out[0]['text'] = ' '.join([*T, *a[3:]])
    else:                                                                       # two sentences of hook, the third one opens the next part
        out[0]['text'] = ' '.join(T[:max(1, own)]); out[1]['text'] = ' '.join([*T[max(1, own):], *script.sentences(parts[1]['text'])[3 - own:]])
    log(f'opening: {T[0]}', 'plan', pct=10); return out


def read_story(raw, lo, hi, strict=True):
    """the writer's reply -> clean parts, or ValueError with what is missing."""
    parts = []
    for p in raw.get('story') or []:
        name = str(p.get('part') or '').strip().lower(); text = schema.clean(re.sub(r'\*\*|[\[\]#]', '', str(p.get('text') or '')), 4000)
        if text and name in PARTS:
            text = text if text[-1] in '.?!।…"”' else text + '.'
            if parts and parts[-1]['part'] == name:
                parts[-1]['text'] += ' ' + text
            else:
                parts.append({'part': name, 'text': text})
    missing = [n for n in PARTS if n not in [p['part'] for p in parts]]; n = count(parts); bad = []
    if missing and (strict or len(missing) > 2):
        bad.append(f'the story is incomplete, these parts are missing or empty: {", ".join(missing)}')
    if n < lo * (.72 if strict else .5) or n > hi * 1.5:
        bad.append(f'the story has {n} words, it must have {lo} to {hi}')
    if parts and len(script.words(script.sentences(parts[0]['text'])[0])) > (13 if strict else 18):
        bad.append('the first sentence of the hook is too long: 5 to 9 words')
    early = script.sentences(' '.join(p['text'] for p in parts[:3]))[:4]
    if strict and (slow := next((x for x in early if dated(x)), None)):
        bad.append(f'"{slow[:60]}" begins with a date: viewers leave there. Begin with what somebody does and put the time later')
    if strict and not any(len(script.words(x)) > 30 for x in early) and (slow := next((x for x in early[1:3] if len(script.words(x)) > 14), None)):
        bad.append(f'"{slow[:60]}" is too long for the first ten seconds: sentences 2 and 3 have at most 12 words and go on with the moment of sentence 1, without background')
    if bad:
        raise ValueError('; '.join(bad))
    return parts


def review(parts, meta, req, fmt, ref, lo, hi, model=True):
    """the second pair of eyes: facts, missing links, language and length. Only the parts that change come back."""
    lang = LANGS[req['language']][0]; n = count(parts)
    size = f'The narration has {n} words and must have {lo} to {hi}. ' + ('Make the thin parts longer with concrete detail and the missing links of the story, not with filler. ' if n < lo else 'Cut the weakest sentences. ' if n > hi else 'Keep the length of each part. ')
    ask = f'''You are the toughest story editor of a top YouTube channel, and a fact checker. Narration language: {lang}. Kind: {formats.FORMATS[fmt]['label']}.
TOPIC: {req['idea']}
{('REFERENCE:' + chr(10) + ref) if ref else ''}
NARRATION:
{json.dumps([{'n': i + 1, **p} for i, p in enumerate(parts)], ensure_ascii=False)}

{size}Then read it aloud as a stranger and rewrite only the parts with a real problem:
1. A fact, date, age or number that is false or misleading: correct it. A famous, widely published estimate stays, called an estimate ("about", "an estimated"); never weaken a true number into "many" or "thousands". Something you have never heard of: replace it with something certain.
2. A hole in the story: somebody or something appears without a word of introduction, a step does not follow from the one before, or the end leaves "and then what happened?" open. {COMPLETE}
3. Chopped fragments, robotic, bookish or translated phrasing, a sentence a native speaker would not say.
4. An opening that would not stop a bored stranger within three seconds (first sentence 5 to 9 words, a concrete moment, no general statement), a second or third sentence that begins with a date or a place, a last line that does not answer the opening, or the answer given away before the last quarter{(' (the answer: ' + str(raw_secret)[:200] + ')') if (raw_secret := meta.get('secret')) else ''}.{(' Other openings the writer had: ' + ' | '.join(str(h)[:120] for h in meta['hooks'][:3]) + '. Use a better one if it is there.') if isinstance(meta.get('hooks'), list) else ''}{"""
5. A stretch of about sixty words without anything unexpected and without an open question: viewers leave exactly there. Put its most surprising true detail first, or cut it. Three sentences in a row that begin or are built the same way: change one.""" if req['length'] >= 90 else ''}{"""
6. The same fact, scene or phrase told in two chapters, a chapter that opens by repeating the end of the one before, or an ending that sums up chapter by chapter.""" if req.get('wide') else ''}
Return ONLY JSON {{"fixes": [{{"n": 3, "text": "the whole new text of that part, in the narration language"}}]}} or {{"fixes": []}} when nothing is wrong. The texts beside the video must say exactly the same as the narration after your fixes (same ages, dates, numbers, names).
TITLE: "{meta.get('yt_title')}"
DESCRIPTION: "{meta.get('description')}"
Where one of them differs or is false, add "yt_title": "a true one, under 60 characters, in the narration language" or "description": "the corrected text, otherwise unchanged".'''

    def check(d):
        if isinstance(d.get('yt_title'), str) and d['yt_title'].strip():
            meta['yt_title'] = d['yt_title']
        if isinstance(d.get('description'), str) and len(d['description'].split()) > 7:
            meta['description'] = d['description']
        new = [dict(p) for p in parts]
        for f in d['fixes']:
            i = int(f['n']) - 1; text = schema.clean(f.get('text'), 4000)
            if 0 <= i < len(new) and len(script.words(text)) >= 3:
                new[i]['text'] = text
        if count(new) < (lo * .95 if n < lo * .95 else min(lo, n) * .95) or count(new) > max(hi, min(n, hi * 1.12)) * 1.06:
            raise ValueError(f'with your changes the narration has {count(new)} words, it must have {lo} to {hi}')
        return new
    return llm.complete_json(ask, check, fast=model, stage='plan', repairs=1)


def polish(parts, raw, req, fmt, ref, lo, hi):
    """facts first; a second and third round only while the length is wrong."""
    for i in range(3):
        try:
            parts = review(parts, raw, req, fmt, ref, lo, hi, True if not i else 'writer')
        except Exception as e:                                                  # the draft is already a complete story; the review only makes it better
            log(f'story review skipped ({str(e)[:90]})', 'plan', 'warn')
        if lo * .95 <= count(parts) <= hi * 1.06:
            break
    if count(parts) < lo * .85:
        raise RuntimeError(f'the story stayed too short for {req["length"]} seconds ({count(parts)} of {lo} words); please try again')
    log(f'story checked: {count(parts)} words for {req["length"]} seconds', 'plan', pct=9); return parts


# how a video is found: YouTube goes by the title, the picture and the description; tags only catch other spellings (support.google.com/youtube/answer/146402)
TITLE = '"yt_title": "35 to 60 characters, because phones cut the rest: the name people search for within the first three words, then ONE thing that has to be known (the number that sounds wrong, the contradiction, the question a friend would ask); words everybody uses, no colon followed by a summary, no capitals only, nothing the video does not answer"'
FOUND = '"tags": ["10 to 12 phrases people really type into YouTube to find this topic, the most searched first: the subject alone, the subject with its question, the English and the Hindi or Gujarati way to say it in Latin letters, the subject once in its own Indian script, one common misspelling; nothing unrelated"], "hashtags": ["first the subject as one word, like DashrathManjhi", "then the wider topic that has a big feed of its own, like IndianHistory", "then 10 to 13 more, one word each, that people who love exactly this kind of video follow: people, places, things and feelings of this story, the genre, Hindi words in Latin letters and two in the Indian script; nothing that is not in the video, never viral, trending or fyp"], "ask": "one short question to the viewers about this very story that is easy and fun to answer in a comment, in the narration language"'
KEEP = ('title', 'yt_title', 'description', 'tags', 'hashtags', 'ask', 'music', 'thumb')


# a film of 5 to 10 minutes: first the plan, then every chapter in full, then one editor for all of it
def outline_prompt(req, fmt, avoid, ref, shape, n, words, ways=()):
    lang = LANGS[req['language']][0]; f = formats.FORMATS[fmt]; name, how = shape
    return f'''You are the head writer of a YouTube documentary channel people watch to the end. Plan ONE film of about {round(req['length'] / 60)} minutes ({words} words of narration) in {n} chapters.

TOPIC: {req['idea']}
KIND: {f['label']}. {CRAFT[fmt]}
THIS FILM IS TOLD AS "{name}": {how}
{extra(req, fmt)}NARRATION LANGUAGE: {lang}
{('REFERENCE (from Wikipedia; trust it for names, dates and numbers; ignore it if it is about something else):' + chr(10) + ref) if ref else ''}
RULES
- One idea of your own runs through the whole film ("thesis"): a point of view or a connection nobody makes, not "the history of X". Every chapter proves a piece of it.
- {COMPLETE}
- Chapter 1 is a cold open: the most gripping moment or claim, the question of the film, and why it matters to the viewer. Never a greeting or a table of contents.
- Every later chapter has its own place, person, event or experiment, its own surprise, and ends with something still open that only the next chapter answers. Nothing is told twice. About two thirds in everything turns over. The last chapter answers the question of chapter 1 and says what it means for us today.
- No two chapters feel alike. Each one is told in its own way: {'; '.join(f'chapter {i + 2} "{w}": {WAYS[w]}' for i, w in enumerate(ways))} When a way does not suit the facts of its chapter, swap it with another chapter, but never use one twice. Order the chapters so that calm and tense, big and small, people and numbers take turns.
- Around the middle of the film comes its strongest surprise so far, one that makes the viewer doubt what chapter 1 promised.
- "tells": 4 to 6 concrete beats in the right order, with the real names, dates, numbers and what people did and said. Only true, checkable facts; leave out what you are not sure about.
- {DECENT}
{manners(req)}
{('Already made, choose another angle: ' + '; '.join(avoid[:12])) if avoid else ''}
Variation seed {random.randrange(10**6)}.

{shown(req['language'])}
Return ONLY JSON:
{{"subject": "exact title of the main English Wikipedia article", "articles": ["2 to 4 more exact English Wikipedia titles that hold facts for the chapters"], "thesis": "one sentence", "title": "short title", {TITLE}, "description": "3 or 4 sentences. The first one alone (at most 140 characters) already makes a stranger curious and holds the name people search for, because only this is seen before a tap on more; then what the viewer finds out, with two or three more names or words people search for in natural sentences; last the open question. Never repeat the title", {FOUND}, "music": "{'|'.join(MOODS)}", {THUMB},
"chapters": [{{"title": "2 to 4 words, in the narration language and letters", "way": "the name of its way of telling, empty for chapter 1", "tells": ["beat", "beat"], "open": "the question that stays open at its end"}}]}}'''


def chapter_prompt(req, fmt, plan, i, ref, lo, hi):
    lang = LANGS[req['language']][0]; C = plan['chapters']; n = len(C); c = C[i]
    return f'''You are the head writer of a YouTube documentary channel people watch to the end. Write the COMPLETE narration of chapter {i + 1} of {n}, nothing else.

FILM: {plan.get('title')}. THESIS: {plan.get('thesis')}
ALL CHAPTERS (each written on its own; stay inside yours and never tell what belongs to another one):
{chr(10).join(f'{k + 1}. {x["title"]}: {"; ".join(x["tells"])}' + (f' [stays open: {x["open"]}]' if x.get('open') else '') for k, x in enumerate(C))}

YOUR CHAPTER: {i + 1}. {c['title']}{chr(10) + 'TOLD AS "' + c['way'] + '": ' + WAYS[c['way']] + ' Never name this way of telling; the viewer only feels it.' if c.get('way') in WAYS else ''}
{('REFERENCE (from Wikipedia; trust it for names, dates and numbers):' + chr(10) + ref) if ref else ''}
NARRATION LANGUAGE: {lang}.{" Everyday spoken words of a top Indian YouTuber (lekin, dil, dimaag, paisa), never bookish words, never translated English." if native(req['language']) else ''}
LENGTH: {lo} to {hi} words. Count them.
STYLE
- {HOOK + ' No greeting, no "in this video". End the chapter with the promise of the film.' if i == 0 else 'Begin in the middle of the action, as the direct continuation of chapter ' + str(i) + ', without repeating it and without announcing the chapter.'}{' Answer the question of chapter 1, then the last sentence is one line people repeat to a friend. No summary, no "subscribe".' if i == n - 1 else ' End on the open question or a turn, told as part of the story, never "but more on that later".'}
- Tell scenes, not lists: who, where, what they saw and did, then why it matters. Every sentence grows out of the one before; if two sentences could swap places, rewrite them. Full natural sentences of mixed length, mostly 9 to 18 words.
- Somebody who knows nothing understands everything: explain each name or term in passing. A surprising concrete detail in every second sentence. No filler, no moralising.
- A viewer decides every 20 seconds whether to stay. So a small question is always open, and the pace changes: a few quick short sentences, then one slow moment full of detail, once or twice a question straight to the viewer or a comparison with something from their own day.
{GOOD[req['language']]}
- {DECENT}
{manners(req)}
- Only true, checkable facts. Unsure of a number or a quote? Leave it out.{' No health advice, only what happens.' if fmt == 'body' else ''}
Return ONLY JSON {{"text": "the narration of chapter {i + 1}"}}'''


def tell_long(req, fmt, avoid=(), ref='', rows=()):
    """(meta, [chapter texts])"""
    from concurrent.futures import ThreadPoolExecutor
    lo, hi = target(req, fmt); n = {300: 5, 480: 7}.get(req['length'], 8 if req['length'] > 400 else 5); pool = SHAPES[fmt if fmt in SHAPES else 'any']; name = looks.freshest(list(pool), [r['shape'] for r in rows if r.get('shape')], random.Random())

    def planned(d):
        C = [{'title': short(c.get('title'), 34), 'tells': [schema.clean(x, 400) for x in (c.get('tells') if isinstance(c.get('tells'), list) else [c.get('tells')]) if x], 'open': schema.clean(c.get('open'), 200), 'way': str(c.get('way') or '').strip().strip('"').lower()} for c in d['chapters'] if isinstance(c, dict)]
        told = set()
        for k, c in enumerate(C):                                               # every way once; a missing or repeated one gets one that is still free
            if k and (c['way'] not in WAYS or c['way'] in told):
                c['way'] = next((w for w in [*ways, *WAYS] if w not in told and w not in {x['way'] for x in C}), '')
            c['way'] = c['way'] if k else ''; told.add(c['way'])
        if not n - 1 <= len(C) <= n + 1 or any(not c['title'] or len(c['tells']) < 2 for c in C):
            raise ValueError(f'{len(C)} chapters; the film needs exactly {n}, each with a title and 4 to 6 beats')
        return {**d, 'chapters': C}
    old = [w for r in [r for r in rows if r.get('ways')][:2] for w in r['ways']]; ways = sorted(random.sample(list(WAYS), len(WAYS)), key=old.count)[:n - 1]; random.shuffle(ways)
    plan = llm.complete_json(outline_prompt(req, fmt, list(avoid), ref, (name, pool[name]), n, f'{lo} to {hi}', ways), planned, fast='writer', stage='plan', repairs=2); C = plan['chapters']; n = len(C)
    log(f'film planned as "{name}": {n} chapters, {lo} to {hi} words', 'plan', pct=5)
    subject = schema.clean(plan.get('subject'), 90); more = [schema.clean(a, 90) for a in plan.get('articles') or [] if a][:4]
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(lambda a: article(a, 6000), [subject, *more]))
    ref = '\n'.join([x for x in got if x] or [ref])[:22000]; share = [.8] + [(1.12, .9, 1.05, .86)[(k + lo) % 4] for k in range(n - 1)]; each = [((lo + hi) / 2) * s / sum(share) for s in share]

    def one(i):
        def check(d):
            text = schema.clean(re.sub(r'\*\*|[\[\]#]', '', str(d.get('text') or '')), 9000); k = len(script.words(text))
            if not each[i] * .7 <= k <= each[i] * 1.5:
                raise ValueError(f'the chapter has {k} words, it must have {round(each[i] * .95)} to {round(each[i] * 1.1)}')
            return text if text[-1] in '.?!।…"”' else text + '.'
        text = llm.complete_json(chapter_prompt(req, fmt, plan, i, ref, round(each[i] * .97), round(each[i] * 1.1)), check, fast='writer', stage='plan', repairs=2); log(f'chapter {i + 1} of {n} written: {len(script.words(text))} words', 'plan', pct=6); return text
    with ThreadPoolExecutor(3) as ex:
        texts = list(ex.map(one, range(n)))
    parts = polish([{'part': c['title'], 'text': t} for c, t in zip(C, texts)], plan, req, fmt, ref, lo, hi); parts = openings(parts, plan, req, fmt)
    return {**{k: plan.get(k) for k in KEEP}, **{k: plan[k] for k in ('way', 'alt') if plan.get(k)}, 'see': plan.get('see') or '', 'shape': name, 'subject': subject, 'sources': [a for a, x in zip([subject, *more], got) if x], 'titles': [c['title'] for c in C], 'ways': [c['way'] for c in C if c['way']]}, [p['text'] for p in parts]


def article(title, limit):
    """the text of one English Wikipedia article, '' when it does not exist."""
    from . import media
    try:
        p = next(iter((media._wiki('en.wikipedia.org', prop='extracts', explaintext=1, titles=title, redirects=1).get('pages') or {}).values()), {}); t = re.sub(r'\s*\n+\s*', ' ', re.sub(r'==+[^=]+==+', ' ', p.get('extract') or '')); return f'[{p.get("title")}] {t[:limit]}' if len(t) > 200 else ''
    except Exception:
        return ''


def tell(req, fmt, avoid=(), ref='', rows=()):
    """(meta, narration): the whole story as one text, checked for completeness, facts and length."""
    lo, hi = target(req, fmt); pool = SHAPES[fmt if fmt in SHAPES else 'any']; rng = random.Random(); name = looks.freshest(list(pool), [r['shape'] for r in rows if r.get('shape')], rng); tries = [0]

    def check(raw):
        tries[0] += 1; return raw, read_story(raw, lo, hi, strict=tries[0] < 3)
    raw, parts = llm.complete_json(story_prompt(req, fmt, list(avoid), ref, (name, pool[name]), lo, hi), check, fast='writer', stage='plan', repairs=2)
    log(f'story written as "{name}": {count(parts)} words, wanted {lo} to {hi}', 'plan', pct=7)
    subject = schema.clean(raw.get('subject'), 90)
    if subject and (not ref or script.flat(subject) not in script.flat(ref[:200])):
        ref = facts(subject) or ref                      # check against the article the story is really about
    parts = openings(polish(parts, raw, req, fmt, ref, lo, hi), raw, req, fmt)
    return {**{k: raw.get(k) for k in KEEP}, **{k: raw[k] for k in ('way', 'alt') if raw.get(k)}, 'see': raw.get('see') or '', 'shape': name, 'subject': subject, 'sources': [subject] if subject else []}, ' '.join(p['text'] for p in parts)


# ---------------------------------------------------------------- 2. the pictures
def shares(kinds, n, groups, wide, real=.6):
    """how often one group of lines may use each scene type, so that the whole video never needs an animation twice."""
    return {k: max(1, -(-looks.quota(k, n, wide, real) // groups)) for k in kinds}


SLOW = {'year', 'quote', 'document', 'title', 'words', 'news', 'chat', 'list', 'globe', 'map_zone', 'map_route', 'map_gap', 'map_size', 'chart', 'bars', 'ratio', 'board', 'cause', 'body_graph'}      # to read or to understand: not for the first eight seconds
slow = lambda fmt: SLOW - ({'map_zone', 'map_route', 'map_gap', 'map_size', 'globe'} if fmt == 'map' else {'bars'} if fmt == 'versus' else set())


def scene_prompt(rows, every, meta, lang, fmt, own, notes, mem=None, groups=1):
    cat = catalogue(); kinds = library(fmt, own); nat = native(lang); a, z = rows[0][0], rows[-1][0]
    most = shares(kinds, len(every), groups, bool(meta.get('wide')), looks.real(meta)); lib = '\n'.join(card(k, cat, looks.variants()[k] and list(looks.variants()[k]) if k in looks.WORLDS else most[k]) for k in kinds if k in cat)
    sp = f'\n  "speech": "the same sentence for the voice engine",' if nat else ''
    sp_rule = f'''
- "speech" is read aloud by a voice actor: exactly the same words in the same order as the line, nothing added or left out. {nat[0]} words in {nat[1]} script; English words Indians say in English (body, stomach, company, phone) in English letters; numbers written out as {nat[0]} words; keep ? and !.''' if nat else ''
    want = {i: n for i, _, n in rows if n}
    note_rule = f'''
- Lines with WANTED come from the creator: the picture must show that thing. {TRUE} WANTED words that should be written on the screen go into title, label or value.''' if want else ''
    from . import opening
    mem = mem or {}; begin = sorted(opening.first_types(fmt) & set(kinds)); rare = sorted((k for k in kinds if k in cat), key=lambda k: (mem.get('used') or {}).get(k, 0))[:5] if mem.get('worn') else []
    return f'''You are the art director of a premium {'16:9 YouTube documentary' if meta.get('wide') else 'vertical short'}. The narration is finished and must not change. Choose the picture for each line.

VIDEO: {meta.get('title')}{(' (about: ' + meta['subject'] + ')') if meta.get('subject') else ''}
WHOLE NARRATION, one line per shot:
{chr(10).join(f'{i}. {t}' + (f'   WANTED: {want[i]}' if i in want else '') for i, t, _ in every)}

YOUR JOB: lines {a} to {z}, one shot each, none skipped.
SCENE LIBRARY: every shot picks ONE scene and fills its params (all optional unless marked).
{lib}
RULES
- First say in "about" what this line is about (2 to 6 words). The scene must show exactly that person, thing, place or number, not something else from the story. {PICTURES[fmt] if not own else 'Prefer real photos and portraits for real people and places, maps for places, organs for the body.'}
- Never the same scene type twice in a row (organ, photo and portrait may, with a different subject). "at most" counts for your lines; go through the whole library and use at least {min(len(rows) * 2 // 3, 11)} different types: a viewer who has seen a kind of picture before looks away. {'The first shot is the most striking picture. ' if a == 1 else ''}{'The last shot is a strong picture too, not a text scene. ' if z == len(every) else ''}Scenes that are only text or paper (words, year, quote, document, news, chat, list) are at most one in four and never next to each other. {REAL[options.of(meta)['visuals']]}{' The last videos of this channel leaned on ' + ', '.join(mem['worn']) + '. This one must feel different: use ' + ', '.join(rare) + ' wherever the line really allows it.' if rare and not own else ''}
{f'''- Lines 1 to 3 are the first eight seconds, in which half of all strangers leave. Line 1 is a {' or '.join(begin)}: one bright, real picture of the thing itself that fills the screen, without any text of its own. Line 2 is never {', '.join(sorted(opening.DIM & set(kinds)))}. Each shows the thing itself, close, while something happens to it: never {', '.join(sorted(slow(fmt) & set(kinds)))}, never a building from outside, a skyline or an empty landscape.{' Line 1 shows: ' + meta['see'] + '.' if meta.get('see') else ''}
''' if a == 1 and not own else ''}- On-screen text (kicker, title, label, sub) in the language and the same letters as the narration lines above, 1 to 4 words, adding to the voice instead of repeating it. Numbers as digits. "value" only for a number spoken in that very line. Use a title or a value, never both; many shots need neither. Never invent data: "chart", "bars" and "ratio" only when the line itself speaks about a rise, a fall or shares, with numbers that are true. "news" and "chat" never carry the name of a real newspaper, channel or person.
- "media_query": the exact title of the English Wikipedia article about the thing to show (Bahadur Shah Zafar / Red Fort / Siege of Delhi), required for {', '.join(sorted(NEEDS_MEDIA & set(kinds))) or 'none'}; otherwise "". Name the concrete thing of THIS story (RMS Titanic / SS Californian / Crow's nest), never a loose word (Horizon / Haze / Ocean). Different shots should ask for different articles where the story allows it.
- "sfx": "" on most shots; boom, impact, riser, heartbeat or ding only on the hook, the turn and the ending. "transition": mostly "cut"; "zoom" at the turning points of the story.{sp_rule}{note_rule}

Return ONLY JSON:
{{"shots": [{{"n": {a}, "about": "...",{sp}
  "scene": {{"type": "...", "...": "params"}}, "media_query": "", "highlight": ["1 or 2 key words copied from the line"], "sfx": "", "transition": "cut"}}]}}'''


def read_scenes(raw, rows, total, lang, fmt, own, strict=True, most=None):
    """the art director's reply for some lines -> shots. The line itself always comes from us, never from the reply."""
    by = {}; bad = []; out = []; nat = native(lang)
    for r in raw.get('shots') or []:
        if isinstance(r, dict) and str(r.get('n')).isdigit():
            by[int(r['n'])] = r
    for i, line, note in rows:
        r = by.get(i) or {}
        if not r:
            bad.append(f'line {i} is missing')
        q = schema.clean(r.get('media_query'), 120); sc, b = clean_scene(r.get('scene'), fmt, q, own); bad += [f'line {i}: {x}' for x in b]; odd = one_alphabet(sc, line)
        if odd:
            bad.append(f'line {i}: write {", ".join(odd)} with English letters, like the narration line ("{line[:30]}")')
        if odd and not strict:
            sc = {k: v for k, v in sc.items() if k not in odd}; b = b or clean_scene(sc, fmt, q, own)[1]
        if b and not strict:
            sc = fallback({'line': line, 'media_query': q, 'scene': sc}, fmt)
        s = {'line': line, 'scene': sc, 'media_query': q if sc['type'] in NEEDS_MEDIA or q else '', 'highlight': [h for h in r.get('highlight') or [] if isinstance(h, str) and h.lower() in line.lower()][:2],
             'sfx': [{'name': r['sfx'], 'at': .05}] if isinstance(r.get('sfx'), str) and r['sfx'] in schema.SFX else [], 'transition': r.get('transition') or 'cut'}
        if note or r.get('visual'):
            s['visual'] = schema.clean(r.get('visual'), 480) or schema.clean(note, 480)
        if nat:
            sp = schema.clean(r.get('speech'), 500); a, b_ = len(script.words(sp)), len(script.words(line))
            if len(re.findall(nat[2], line)) >= 6 and (not sp or not .6 <= a / max(1, b_) <= 1.7):
                sp = line                                # already in its own script: the line can be read as it is
            if len(re.findall(nat[2], sp)) < 4 and b_ > 2 or not .5 <= a / max(1, b_) <= 2 and sp != line:
                bad.append(f'line {i}: "speech" must be the same sentence written in {nat[1]} script')
            if sp:
                s['speech'] = sp
        out.append(s)
    types = [s['scene']['type'] for s in out]
    twins = [i for i in range(1, len(types)) if types[i] == types[i - 1] and not (types[i] in ('organ', 'photo', 'portrait') and [out[i]['scene'].get('organ'), out[i]['media_query']] != [out[i - 1]['scene'].get('organ'), out[i - 1]['media_query']])]
    if not own and rows[0][0] == 1 and total > 5 and (dull := [f'{r[0]} ({t})' for r, t in zip(rows[:3], types) if t in slow(fmt) and not r[2]]):
        bad.append(f'line {", ".join(dull)}: the first three lines show the thing itself in action, nothing to read and no map')
    if len(twins) > 1:
        bad.append(f'same scene type back to back at lines {", ".join(str(rows[i][0]) for i in twins)}: vary the scenes')
    for t, k in Counter(types).items():
        if most and t in most and k > most[t] + 1 and not own:
            bad.append(f'{k} "{t}" scenes, at most {most[t]}: show some of these lines in another way')
    paper = lambda c: c['type'] in ('year', 'quote', 'document', 'title', 'words', 'news', 'chat', 'list')
    if fmt != 'body' and rows[-1][0] == total and not rows[-1][2] and paper(out[-1]['scene']):
        bad.append(f'line {total}: the last shot must be a strong picture, not a {types[-1]} scene')
    if bad and strict:
        raise ValueError('; '.join(bad[:10]))
    return out


def dress(texts, meta, req, fmt, own=False, notes=None, mem=None):
    """narration lines -> finished storyboard. Long scripts are split over a few calls that run side by side."""
    from concurrent.futures import ThreadPoolExecutor
    lang = req['language']; every = [(i + 1, t, (notes or {}).get(i, '')) for i, t in enumerate(texts)]; n = len(every); top = TOP_LONG if req.get('wide') else TOP; mem = mem or {}; meta = {**meta, 'wide': bool(req.get('wide')), 'opts': req.get('opts') or {}}
    if n > top:
        raise ValueError(f'the script is too long: {n} shots, at most {top}')
    parts = max(1, round(n / (15 if req.get('wide') else 13))); size = -(-n // parts); groups = [every[i:i + size] for i in range(0, n, size)]; most = shares(library(fmt, own), n, len(groups), bool(req.get('wide')), looks.real(req))

    def one(rows):
        tries = [0]

        def check(raw):
            tries[0] += 1; return read_scenes(raw, rows, n, lang, fmt, own, strict=tries[0] < 3, most=most)       # third reply: repair it ourselves instead of failing
        return llm.complete_json(scene_prompt(rows, every, meta, lang, fmt, own, notes, mem, len(groups)), check, fast='writer', stage='plan', repairs=2)
    log(f'choosing the pictures for {n} shots', 'plan', pct=10)
    with ThreadPoolExecutor(4) as ex:
        shots = [s for g in ex.map(one, groups) for s in g]
    sb = schema.normalize({**meta, 'shots': shots, 'format': fmt, 'engine': 'scenes'}, formats.FORMATS[fmt]['style'], lang, '2-3-word')
    if meta['opts']:
        sb['opts'] = dict(meta['opts'])
    if own:
        sb['own'] = True
    if [s['line'] for s in sb['shots']] != [schema.clean(t, 300) for t in texts]:
        raise ValueError('a narration line was changed on the way')              # must never happen: the words belong to the story
    spoken_numbers(sb)
    return vary(sb)


def spoken_numbers(sb):
    """two numbers racing each other must both be numbers of the story: what nobody says is not shown."""
    said = re.sub(r'(?<=\d)[,\s](?=\d)', '', ' '.join(s['line'] for s in sb['shots']))
    for s in sb['shots']:
        sc = s['scene']
        if sc.get('type') == 'duel' and any(sc.get(k) and not all(re.search(rf'(?<![\d.]){re.escape(n)}(?![\d])', said) for n in re.findall(r'\d+(?:\.\d+)?', sc[k].replace(',', ''))) for k in ('top_value', 'bottom_value')):
            v = [float((re.findall(r'\d+(?:\.\d+)?', sc[k].replace(',', '')) or [0])[0]) for k in ('top_value', 'bottom_value')]; same = re.sub(r'[\d.,\s]', '', sc['top_value']) == re.sub(r'[\d.,\s]', '', sc['bottom_value'])
            sc.pop('top_value'); sc.pop('bottom_value')
            if same and v[0] != v[1]:
                sc['mark'] = 'top' if v[0] > v[1] else 'bottom'
    return sb


def write(req, avoid=(), ref=None, exclude=None):
    """request -> storyboard. A topic becomes a story first; the user's own script is used word for word."""
    rows = looks.history(exclude)
    if req['format'] == 'quiz' and not req.get('script'):
        return finish(quiz.write(req, rows, looks.memory('quiz', rows)), req, rows)
    if req['format'] == 'cartoon' and not req.get('script'):
        from . import toon
        return finish(toon.write(req, rows, looks.memory('cartoon', rows)), req, rows)
    from . import world
    if req.get('script'):
        fmt, meta, texts, notes = own_script(req); own = True
        if fmt in world.KINDS:
            return finish(world.speak(world.stage(texts, meta, req, fmt, rows, notes, own=True)), req, rows)
        if fmt == 'cartoon':
            from . import toon
            return finish(toon.stage(texts, meta, req, notes, rows), req, rows)
    else:
        fmt, own, notes = req['format'], False, None; ref = facts(req['idea'], 5200 if req['length'] <= 60 else 9000) if ref is None else ref
        if req.get('wide'):
            meta, chapters = tell_long(req, fmt, avoid, ref, rows); texts, starts = [], []
            for c in chapters:
                starts.append(len(texts)); texts += script.lines(c, 6, 15)
            meta['chapters'] = [{'title': t, 'shot': i} for t, i in zip(meta.pop('titles'), starts)]
        else:
            meta, text = tell(req, fmt, avoid, ref, rows); texts = script.lines(text, 5, 14)
    told, stops, theirs = texts, [], {}
    if not own:
        starts = [c['shot'] for c in meta.get('chapters') or []]; stops = decide.places(texts, req); texts, theirs = talk.add(texts, req, starts, stops)
        for c, i in zip(meta.get('chapters') or [], starts):
            c['shot'] = i
    from . import opening
    more, alt = opening.plan(meta, texts, req); way = meta.pop('way', '')
    if fmt in world.KINDS:
        return finish(world.speak(talk.mark(world.stage(texts, meta, req, fmt, rows), theirs, req)), req, rows)
    sb = opening.split(dress([*texts, *more], meta, req, fmt, own, notes, looks.memory(fmt, rows)), len(more), alt); sb['subject'] = meta.get('subject') or ''; opening.show(sb, meta.get('see') or ''); sb['opening'].update(way=way) if way and sb.get('opening') else None; sb = decide.insert(talk.mark(sb, theirs, req), stops); sb['thumb'] = cover_words(sb.get('thumb'), told)
    if meta.get('see'):
        sb['see'] = meta['see']
    return finish(sb, req, rows)


def finish(sb, req, rows):
    if req.get('opts'):
        sb['opts'] = dict(req['opts'])
    if sb.get('opts', {}).get('question') is False:
        sb['ask'] = ''
    from . import opening
    return opening.stage(mascot.attach(looks.assign(opening.sure(polite(ends.add(numbered(sb, req), req=req))), rows), req))


def numbered(sb, req):
    from . import series
    sb['yt_title'] = series.title(sb['yt_title'], req, sb['language']); return series.bait(sb, req)


def respell(words, texts):
    """a word on the cover that the narration knows with its letters in another order or with one letter more or less is a slip of the pen ("STADIMU")."""
    import difflib
    known = {w.lower(): w for t in texts for w in re.findall(r'[A-Za-z]{5,}', t)}

    def one(m):
        w = m[0].lower()
        if w in known:
            return m[0]
        near = next((k for k in known if sorted(k) == sorted(w)), None) or (difflib.get_close_matches(w, [k for k in known if len(k) >= 7 and k[0] == w[0] and k[-1] == w[-1]], 1, .9) or [None])[0]
        return m[0] if not near else near.upper() if m[0].isupper() else near.capitalize() if m[0][0].isupper() else near
    return re.sub(r'[A-Za-z]{5,}', one, words)


def cover_words(raw, texts):
    """the words for the thumbnails: at most four each, in the letters of the narration, the number only if the story really says it."""
    raw = raw if isinstance(raw, dict) else {}; W = raw.get('words') if isinstance(raw.get('words'), list) else [raw.get('words')]; line = ' '.join(texts[:3]); said = re.sub(r'[,\s]', '', ' '.join(texts))
    W = [short(respell(re.sub(r'["“”]', '', str(w)), texts), 30) for w in W if w]; W = [w for w in W if len(w.split()) <= 5 and not one_alphabet({'w': w}, line)]; num = schema.clean(raw.get('number'), 12)
    digits = re.sub(r'[^\d.]', '', num).strip('.'); return {'words': W[:3], 'number': num if digits and digits in said else '', 'pictures': [q for q in (schema.clean(x, 90) for x in (raw.get('pictures') if isinstance(raw.get('pictures'), list) else [])) if q][:3], **({'scene': schema.clean(raw['scene'], 420)} if isinstance(raw.get('scene'), str) and len(raw['scene'].split()) > 5 else {}), **({'fits': [str(x) for x in raw['fits']][:12]} if isinstance(raw.get('fits'), list) else {})}


# ---------------------------------------------------------------- the user's own script
def own_script(req):
    """(format, meta, lines, {line index: wanted picture}) from pasted text. Narration is never changed, only cut into shots."""
    text = script.tidy(req['script']); directed = script.directed(text); shots = script.labelled(text) if directed else None
    need = directed and not shots; fmt = req.get('format')
    ask = f'''A creator pasted this text to have a {'16:9 YouTube video' if req.get('wide') else 'vertical short video'} made from it.
TEXT
<<<
{text}
>>>
{shown(req['language'])}
Return ONLY JSON:
{{"format": "{'|'.join(k for k in SCENES if k not in ('quiz', 'cartoon', 'decide'))}", "subject": "English Wikipedia article title it is about, or empty", "title": "short title in the language of the text", {TITLE}, "description": "2 sentences", {FOUND}, "music": "{'|'.join(MOODS)}", {THUMB}{', "shots": [{"line": "spoken words", "note": "wanted picture"}]' if need else ''}}}
- format: body = health and organs; history = past events and people; map = countries and places; money = business and finance; case = crime and mysteries; versus = two things compared all the way through; scale = sizes, space, nature and everything else.{"""
- shots: go through the text from top to bottom, one entry per scene. "line" = the words the narrator speaks, COPIED CHARACTER BY CHARACTER from the text: never correct, translate, shorten or complete them; leave out labels, scene numbers and time codes; "" when that scene has no narration. "note" = everything the creator says about the picture, camera, mood and text on screen of that scene, in his words; "" when nothing. Orders about the whole video (style, length, "make a video") belong to no scene.""" if need else ''}'''

    def check(d):
        if need:
            rows = [{'line': schema.clean(s.get('line'), 3000), 'note': schema.clean(s.get('note'), 600)} for s in d['shots'] if isinstance(s, dict)]; rows = [r for r in rows if r['line'] or r['note']]
            wrong = script.verbatim([r['line'] for r in rows], text)
            if not rows or wrong:
                raise ValueError(f'this line is not copied exactly from the text, or is out of order: "{wrong[:120]}"')
            d['shots'] = rows
        return d
    log('reading your script', 'plan', pct=6)
    try:
        meta = llm.complete_json(ask, check, fast='writer' if need else True, stage='plan', repairs=2)
    except llm.LLMError:
        if need:
            raise RuntimeError('could not tell the narration from the scene directions. Write each scene as two rows: "Visual: ..." and "Narration: ..."')
        meta = {'title': ' '.join(text.split()[:6])}
    fmt = fmt if fmt in SCENES else meta.get('format') if meta.get('format') in SCENES else 'scale'
    shots = shots or meta.pop('shots', None) if directed else None
    if shots and not any(s['line'] for s in shots):      # only pictures: the narration has to be written
        shots = narrate(shots, req, fmt, meta)
    texts, notes = [], {}
    for s in shots or [{'line': text, 'note': ''}]:
        for k, part in enumerate(script.lines(s['line'])):
            if s['note']:
                notes[len(texts)] = s['note'] if k == 0 else f'same scene continues: {s["note"][:200]}'
            texts.append(part)
        if not s['line'] and s['note'] and texts:        # a silent scene belongs to the line before it
            notes[len(texts) - 1] = (notes.get(len(texts) - 1, '') + ' then: ' + s['note']).strip()
    if len(texts) < 3:
        raise ValueError('the script is too short: write at least three sentences')
    meta = {k: meta.get(k) for k in (*KEEP, 'subject')}; meta['shape'] = 'own script'
    log(f'script read: {len(texts)} shots, {sum(len(script.words(t)) for t in texts)} words, {len(notes)} with your own picture', 'plan', pct=8)
    return fmt, meta, texts, notes


def narrate(shots, req, fmt, meta):
    """scene descriptions without narration: one spoken line per scene, together one story."""
    lang = LANGS[req['language']][0]; each = max(6, round(min(req.get('length') or 45, 171) * pace(req['language'], fmt, req.get('opts')) / len(shots)))
    ask = f'''These are the scenes of a vertical short video, in order. Write the narration in {lang}: one entry per scene, together ONE flowing story with a hook in the first line and a payoff in the last. About {each} words per scene, natural spoken sentences, only true facts.
SCENES
{chr(10).join(f'{i + 1}. {s["note"]}' for i, s in enumerate(shots))}
{GOOD[req['language']]}
Return ONLY JSON {{"lines": ["exactly {len(shots)} texts"]}}'''

    def check(d):
        L = [schema.clean(x, 900) for x in d['lines']]
        if len(L) != len(shots) or any(len(script.words(x)) < 2 for x in L):
            raise ValueError(f'{len(L)} lines, need exactly {len(shots)}, none empty')
        return L
    return [{'line': a, 'note': s['note']} for a, s in zip(llm.complete_json(ask, check, fast='writer', stage='plan', repairs=2), shots)]
