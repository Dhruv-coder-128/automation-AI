"""Proven short-video formats (the kinds that routinely reach millions of views), each with its default style,
hook patterns, story beats and a bank of evergreen ideas used when no live trend fits."""
import random

FORMATS = {
    'body': {
        'label': 'Body Diagnosis', 'emoji': '🫀', 'style': 'body-diagnosis',
        'blurb': 'What happens inside your body when...', 'topics': 'health, sleep, food, habits, organs, fitness, aging',
        'hooks': ['Your body sends this warning 3 days before it breaks down.', 'What really happens inside you 24 hours after {habit}.', 'Doctors see this in your {organ} long before you feel anything.'],
        'beats': 'Hook with a surprising symptom or number. One organ per shot, in the order it is affected (hour 1, day 3, day 30). Twist: the organ nobody expects. Payoff: what to do instead. General education only, no diagnosis or cure claims; end by telling viewers to ask a doctor.',
        'ideas': ['What happens to your body when you stop eating sugar for 30 days', 'What 4 hours of sleep does to your brain and heart', 'What happens inside your body when you fast for 24 hours',
                  'The first signs your liver is overworked', 'What drinking water first thing in the morning really does', 'What happens to your lungs 24 hours after you quit smoking',
                  'What scrolling your phone all night does to your eyes and brain', 'What happens to your body if you walk 10,000 steps every day', 'Why your heart skips a beat',
                  'What happens in your body in the first minute of a cold shower']},
    'map': {
        'label': 'Map Explainer', 'emoji': '🗺️', 'style': 'geo-map-callout',
        'blurb': 'Why this place controls the world', 'topics': 'tiny places on which something huge depends (straits, corridors, passes, islands, single roads and bridges), borders that look like a mistake and the true reason, towns and islands that belong to the wrong country, empty and unclaimed land, rivers and deserts that decide who is rich, true sizes of countries, capitals and roads in strange places',
        'hooks': ['This tiny strip of land holds a whole country together.', 'Look at this border. Somebody drew it in five weeks.', '{number} million people hang on this one road.', 'This village belongs to two countries at once.'],
        'beats': 'Hook with the thing on the map that cannot be right: a strip a few kilometres wide, a hole in a country, a line through a house. Say at once how much hangs on it (people, trade, water). Fall from the world to the exact spot. Then the human story: who drew it, who fought for it, with a name, a year and one hard number. Turn: the day it nearly went wrong. Payoff: what it means for people living there now, and back to the first picture.',
        'ideas': ['Why the Strait of Malacca decides the price of everything you buy', 'Why a village in Belgium has a border running through its front doors', 'Why Lesotho is a whole country inside another country', 'Why no country wants Bir Tawil, a piece of land nobody claims',
                  'Why 90 percent of Egypt lives on 5 percent of its land', 'Why Alaska belongs to America and not to Russia', 'Why the Suwalki Gap is the most nervous 65 kilometres of Europe', 'Why Afghanistan has a thin finger that touches China', 'Why Namibia has a long arm that reaches into the middle of Africa',
                  'Why India and Bangladesh once had a piece of India inside Bangladesh inside India inside Bangladesh', 'Why two islands 4 kilometres apart have a time difference of 21 hours', 'Why Kaliningrad is Russia without touching Russia', 'Why the Strait of Hormuz decides the petrol price in your town', 'Why Greenland looks as big as Africa on your map but is 14 times smaller',
                  'Why you cannot drive from North to South America: the Darien Gap', 'Why Point Nemo is so lonely that astronauts are the nearest people', 'Why Bolivia still has a navy without having a sea', 'Why Ladakh used to be cut off from the rest of India every winter', 'Why Pamban Bridge was the only thread between Rameswaram and India',
                  'Why Indira Point, the southern tip of India, sank in a few minutes', 'Why Australia is wider than the Moon and still almost empty', 'Why the Dead Sea coast is the lowest road on Earth and keeps sinking', 'Why Chile is 4,300 kilometres long and so thin', 'Why Spain owns two cities in Africa',
                  'Why the Panama Canal lifts ships 26 metres and what happens when it does not rain', 'Why Istanbul is one city on two continents', 'Why Sri Lanka and India are joined by a line of shoals that ships cannot cross', 'Why the Aral Sea vanished from the map in one lifetime', 'Why a ship stuck in the Suez Canal held up trade worth billions every day',
                  'Why Mawsynram gets more rain than any other place on Earth', 'Why the Sentinelese island is closed to everybody', 'Why France has its longest land border with Brazil', 'Why Mount Everest changed its height and who measured it first', 'Why Canada and Denmark fought over a bare rock with whisky bottles',
                  'Why Nepal and India share an open border that millions cross without a passport', 'Why Djibouti rents its land to rival armies side by side', 'Why the Himalaya makes a desert on one side and a jungle on the other', 'Why Jakarta is sinking and Indonesia builds a new capital', 'Why Singapore grew by a quarter without conquering anything',
                  'Why Wagah and Attari became the most watched border gate in the world', 'Why the Khyber Pass decided who could invade India']},
    'history': {
        'label': 'History Documentary', 'emoji': '🏛️', 'style': 'history-doc',
        'blurb': 'Untold stories with real paintings and photos', 'topics': 'ancient and modern history, empires, battles, inventors, mysteries',
        'hooks': ['The man who changed history and nobody remembers his name.', 'In {year}, one decision ended an empire.', 'They buried this for 2,000 years.'],
        'beats': 'Open mid-action with a date and place. Every shot has a real archive image (painting, photo, coin, map). Escalate stakes, give one counter-intuitive fact at 70 percent, end with the consequence that still exists today.',
        'ideas': ['The day Pompeii disappeared', 'How Genghis Khan built the largest empire in history', 'Hannibal crosses the Alps with elephants', 'The real reason the Roman Empire fell',
                  'Why the Library of Alexandria really burned', 'The secret behind the Great Pyramid', 'Napoleon\'s retreat from Moscow', 'The man who saved a million people and nobody knows his name',
                  'The mystery of the Terracotta Army', 'How the Mughal empire fell apart']},
    'roblox': {
        'label': 'Roblox Story', 'emoji': '🏘️', 'style': 'roblox-cinematic',
        'blurb': 'In this town / school, one strange rule...', 'topics': 'strange rules, small towns, school, mystery, social experiments',
        'hooks': ['In this town, nobody is allowed to say no.', 'Rule number one of this school: never look at the clock at 3:03.', 'He broke the only rule of the village.'],
        'beats': 'State the rule in the first line. A hero breaks or discovers it. Escalate across 3 different locations. Twist: the reason for the rule. Payoff: the consequence, with a final one-line moral or cliffhanger.',
        'ideas': ['In this town, everyone must tell the truth or the lights go out', 'In this school, nobody is allowed to be late even by one second', 'In this village, you can only speak in questions',
                  'In this city, every lie makes your house shrink', 'In this town, laughing is illegal', 'The restaurant where you pay with a secret', 'The bus that only stops for people who are lying']},
    'engineering': {
        'label': 'How It Is Built', 'emoji': '🌉', 'style': 'engineering-explainer',
        'blurb': 'Megastructures, scale and the physics', 'topics': 'bridges, dams, towers, tunnels, trains, rockets, mega projects, India infrastructure',
        'hooks': ['This bridge survives 260 km/h winds, and here is why.', 'How do you build a tunnel under a river without it flooding?', 'This building has a giant ball inside so it never falls.'],
        'beats': 'Hook with the extreme number. Show scale against something familiar (tower, floors, football fields). Explain ONE clever trick per shot with a cutaway. Twist: the counter-intuitive part. Payoff: a final comparison number.',
        'ideas': ['How the Chenab bridge survives earthquakes and 260 km/h winds', 'How the Burj Khalifa stands in 50 degree heat and strong wind', 'How the Hoover Dam holds back 35 trillion litres',
                  'How Japan\'s bullet trains never crash', 'How the Channel Tunnel was dug from both sides and met in the middle', 'Why skyscrapers do not fall in earthquakes', 'How the Statue of Unity was built']},
    'whatif': {
        'label': 'What If', 'emoji': '🤯', 'style': 'zach-3d-whatif',
        'blurb': 'What if the impossible happened tomorrow', 'topics': 'science, planet, space, absurd hypotheticals, survival',
        'hooks': ['What if you could walk to the bottom of the ocean?', 'What if the Moon vanished tonight?', 'What if everyone on Earth jumped at once?'],
        'beats': 'One named character experiences it step by step, each stage worse and more surprising, with a number on screen per stage. Twist at 70 percent. Ends with the human verdict.',
        'ideas': ['What if the Mariana Trench was drained and you walked to the bottom', 'What if the Moon vanished for one night', 'What if you fell into a hole through the center of the Earth',
                  'What if the sun went out for 24 hours', 'What if all the ice on Earth melted', 'What if you could stay awake for 30 days', 'What if you shrank to the size of an ant']},
    'scale': {
        'label': 'Scale & Space', 'emoji': '🪐', 'style': 'kurzgesagt',
        'blurb': 'How big is it really, flat animated', 'topics': 'space, planets, size comparisons, nature, deep sea, numbers',
        'hooks': ['You think the Sun is big? Watch this.', 'This is how small you really are.', 'The loneliest place in the universe.'],
        'beats': 'Start at a familiar size and keep zooming out or in, each shot 10x bigger or smaller with a label. Twist: the final comparison that breaks the viewer\'s intuition.',
        'ideas': ['How big is the Sun really compared to Earth', 'A day on Venus is longer than its year', 'The biggest star ever found', 'How far is the nearest star', 'How deep is the deepest part of the ocean']},
    'stickman': {
        'label': 'Stickman Comedy', 'emoji': '😂', 'style': 'stickman-2d',
        'blurb': 'Relatable chaos in 30 seconds', 'topics': 'relatable humour, habits, school, work, family, small disasters',
        'hooks': ['Day 1 of waking up at 5 AM.', 'When your phone is at 1 percent and the charger is in another room.', 'Me pretending to be busy when the boss walks by.'],
        'beats': 'Relatable setup in 2 seconds, each shot makes the mess bigger (day 1, day 2...), a physical gag per shot, final shot is the punchline that flips the setup.',
        'ideas': ['I tried to wake up at 5 AM for a week', 'My phone at 1 percent', 'The group project where nobody did anything', 'Trying to diet for one day', 'When mom says we need to talk', 'Ordering food at 3 AM']},
    'money': {
        'label': 'Money & Mindset', 'emoji': '💰', 'style': 'graph',
        'blurb': 'One chart, one number, one idea', 'topics': 'money, saving, inflation, habits, success, how companies earn, AI and tech',
        'hooks': ['Rich people do this and poor people never notice.', 'Why 1 rupee doubled every day beats a million.', 'How a bank really makes money from your savings.'],
        'beats': 'Open with the shocking number. One line chart or bar chart reveals the idea step by step. Twist: the hidden cost. Payoff: the one habit or rule.',
        'ideas': ['Why inflation quietly eats your savings', 'The 1 rupee doubling trick', 'How a bank makes money from your savings account', 'Why the rich buy time and not things', 'How Google earns money while search is free']},
    'case': {
        'label': 'Case File', 'emoji': '🕵️', 'style': 'isometric-diorama',
        'blurb': 'Unsolved cases on a 3D evidence table', 'topics': 'mysteries, true cases, disappearances, heists, unsolved events',
        'hooks': ['In 1971 a man vanished from a plane with 200,000 dollars.', 'The ship was found perfectly fine. Every person was gone.', 'One clue in this case still has no answer.'],
        'beats': 'Case file open: date, place, the one fact that makes no sense. Build the evidence one object per shot on a turntable with labels. Twist: the clue that breaks the main theory. End on the unanswered question.',
        'ideas': ['The ghost ship Mary Celeste', 'D. B. Cooper vanished with 200,000 dollars', 'The Dyatlov Pass incident', 'The vanishing of the Roanoke colony', 'The Voynich manuscript nobody can read', 'Amelia Earhart\'s last flight']},
    'versus': {
        'label': 'This vs That', 'emoji': '⚔️', 'style': 'graph',
        'blurb': 'Two sides, one race of numbers', 'topics': 'then and now, two countries, two machines, two animals, old money and new money, legends of engineering',
        'hooks': ['The Titanic was a giant. Next to this ship it looks like a boat.', 'One rupee in 1947 bought this. Today it buys this.', 'One of these two would win, and it is not the one you think.'],
        'beats': 'Name both sides in the first line and make the viewer pick one. Round after round one measurable thing, the lead changes. Twist: the round nobody expects. Payoff: who wins, and why it matters.',
        'ideas': ['Titanic vs the biggest cruise ship of today', 'What 1 rupee could buy in 1947 and what it buys today', 'Cheetah vs falcon: who is really faster', 'Vande Bharat vs the Japanese bullet train', 'Great Pyramid vs Burj Khalifa', 'INS Vikrant 1961 vs INS Vikrant today', 'Everest vs the Mariana Trench', 'The first mobile phone vs the one in your pocket', 'Blue whale vs the biggest dinosaur', 'The Apollo computer vs a calculator']},
    'quiz': {
        'label': 'Quiz', 'emoji': '❓', 'style': 'graph',
        'blurb': '3 seconds to answer', 'topics': 'India, the world map, the human body, animals, space, inventions, history, food, money',
        'hooks': ['Three questions, three seconds each. The last one starts arguments.', 'You learned this in school. Let us see what is left.', 'Everybody gets the second one wrong.'],
        'beats': 'Dare the viewer. Question, three answers, three seconds, the answer with a surprising reason. Harder every time. The last question stays open for the comments.',
        'ideas': ['How well do you really know India', 'World map quiz: countries and borders', 'Quiz about your own body', 'Animal records quiz', 'Space quiz for curious people', 'Which country invented it', 'Quiz about Indian history everybody should pass', 'Food quiz: where does it really come from', 'Quiz about money and banknotes', 'Ocean quiz: what lies below', 'Everyday science quiz', 'Quiz about famous monuments']},
}

FORMATS.update({
    'how': {
        'label': 'How It Works', 'emoji': '⚙️', 'style': 'graph',
        'blurb': 'Machines, science and why things happen', 'topics': 'power plants, machines, engines, internet, phones, satellites, planes, electricity, weather, light, sound, gravity, why the Earth rotates, everyday technology',
        'hooks': ['A nuclear plant does not make electricity from atoms. It boils water.', 'You use this every day and nobody ever told you how it works.', 'The Earth has been spinning for billions of years. Nothing is pushing it.'],
        'beats': 'Open with the thing everybody gets wrong. Then one step after another, each caused by the one before, in plain words. Twist: the step that sounds impossible. Payoff: the viewer can explain it to a friend.',
        'ideas': ['How a nuclear power plant really makes electricity', 'Why does the Earth rotate and never stop', 'How the internet crosses the ocean', 'How a plane weighing 400 tonnes stays in the air', 'How your phone knows exactly where you are', 'Why the sky is blue but the sunset is red',
                  'How a fridge makes cold out of heat', 'How noise cancelling headphones delete sound', 'How a UPI payment reaches in two seconds', 'Why the Moon always shows us the same face', 'How an MRI machine looks inside you', 'How lightning is born inside a cloud', 'Why ice floats and what would happen if it did not', 'How a vaccine teaches your body']},
    'imagine': {
        'label': 'What If', 'emoji': '🤯', 'style': 'graph',
        'blurb': 'One impossible change, step by step', 'topics': 'Earth, the Moon, the Sun, gravity, oceans, humans, animals, technology, India, survival, thought experiments',
        'hooks': ['The Sun goes out. You will not notice it for eight minutes.', 'Imagine the internet stops tonight, everywhere, for one day.', 'If the Moon vanished, the first thing to change would be the sea.'],
        'beats': 'Change exactly one thing. First second, first hour, first day, first year: every step follows from real science. Twist: the consequence nobody thinks of. Payoff: why it is good that it is as it is.',
        'ideas': ['What if the Moon vanished tonight', 'What if the Sun went out for 24 hours', 'What if the internet stopped for one day', 'What if all the ice on Earth melted', 'What if you fell into a tunnel through the Earth', 'What if the Earth stopped rotating for one second',
                  'What if humans could photosynthesize', 'What if bees disappeared', 'What if gravity became half as strong', 'What if the Himalayas had never formed', 'What if everybody on Earth jumped at once', 'What if we never slept']},
    'life': {
        'label': 'Life Story', 'emoji': '👤', 'style': 'history-doc',
        'blurb': 'One person who did not give up', 'topics': 'inventors, scientists, athletes, founders, artists, soldiers, ordinary people who did something extraordinary, Indian heroes nobody knows',
        'hooks': ['He was rejected again and again. Then he bought the company.', 'She was told girls do not do this. She did it alone.', 'Nobody in the village believed him for twenty-two years.'],
        'beats': 'Open at the lowest or strangest moment of a real life. What this person wanted, what stood in the way, the one decision, the price of it. Twist: what almost nobody knows. Payoff: what is left of it today.',
        'ideas': ['The boy from Rameswaram who became the missile man', 'Srinivasa Ramanujan and the notebook nobody understood', 'The nurse who carried a lamp and changed every hospital', 'Milkha Singh ran away from a massacre and never stopped', 'The woman whose cells never died', 'Nikola Tesla lit the world and died alone',
                  'Kalpana Chawla from Karnal to space', 'Marie Curie carried the thing that killed her', 'The clerk who saw the universe in a tram', 'Arunima Sinha lost a leg and then climbed Everest', 'The forest man who planted a jungle alone', 'The potter who built a fridge without electricity']},
    'nature': {
        'label': 'Animals & Nature', 'emoji': '🐾', 'style': 'graph',
        'blurb': 'The strangest things that are alive', 'topics': 'animals, birds, insects, oceans, forests, plants, survival tricks, migration, hunters and prey, Indian wildlife, extreme places',
        'hooks': ['This animal has three hearts, and two of them stop when it swims.', 'It freezes solid in winter. In spring it simply walks away.', 'The most dangerous animal in India weighs less than a gram.'],
        'beats': 'Open with an ability that sounds invented. Follow one animal or place through one dangerous moment and show how the trick works. Twist: what it pays for the gift. Payoff: what we learned or copied from it.',
        'ideas': ['The octopus has three hearts and nine brains', 'The frog that freezes and comes back to life', 'How an elephant finds water nobody can see', 'The bird that flies from Alaska to New Zealand without a stop', 'Why crows never forget a face', 'How ants build bridges out of themselves', 'The tree that is older than every empire',
                  'How the Asiatic lion came back from almost zero', 'The fish that lives where no light has ever been', 'Why flamingos stand on one leg', 'The animal that cannot die of old age', 'How a mongoose survives a cobra']},
    'cartoon': {
        'label': 'Cartoon Story', 'emoji': '🎭', 'style': 'graph',
        'blurb': 'Funny, moral and spooky stories with characters', 'topics': 'village comedy, talking animals, clever riddles, family, school, friends, office, small lies, greed, kindness, funny ghosts, vegetables and phones that talk',
        'hooks': ['The lion opened a shop. Nobody dared to ask the price.', 'My phone has started to lie to me.', 'Grandmother sold the haunted house to the ghost.'],
        'beats': 'A wish or a lie, a mess that grows with every step, a twist nobody expects, a last line that turns the beginning around.',
        'ideas': ['A lazy donkey becomes boss of the farm for one day', 'A miser hides his gold in a pot, and the pot begins to talk', 'A tomato runs away from the kitchen on the day of the wedding', 'A ghost rents a room and is afraid of the grandmother', 'A crow opens a school for lying', 'The boy who sold his shadow to a shopkeeper',
                  'The village where nobody was allowed to laugh', 'A fox applies for the job of guarding the hens', 'The mobile phone that answers its owner back', 'A clever girl beats the king with one single question', 'The barber who knew the secret of the king', 'A robot learns to make tea like grandmother',
                  'Two friends find one umbrella in the rain', 'The mouse who wanted a certificate of being a lion', 'The mango tree that asked for rent', 'The thief who stole from his own house by mistake']},
})


FORMATS.update({
    'machine': {
        'label': 'How Machines Work', 'emoji': '🛗', 'style': 'graph',
        'blurb': 'Cut-away machines in a drawn 3D world', 'topics': 'lifts, parachutes, brakes, locks, engines, bridges, trains, planes, ships, clocks, pumps, dams, cranes, helmets, escalators, submarines, ejection seats, everyday machines with one clever trick inside',
        'hooks': ['Cut the rope of an empty lift, and it does not fall. It shoots up.', 'A parachute has a hole in the middle. Without it, you die.', 'A train has no differential, and that is exactly why it stays on the rails.'],
        'beats': 'Open with what the machine does that sounds impossible. Show the obvious idea and why it fails. Then the one clever part, moving, and the force on it. Twist: what happens when it breaks. Payoff: the trick in one sentence.',
        'ideas': ['Why an empty lift falls up when its rope is cut', 'How a parachute stops a falling human in two seconds', 'Why train wheels are not round like you think', 'How a lift catches itself when every rope snaps', 'How an ejection seat saves a pilot in four seconds', 'Why bridges are built with gaps in them',
                  'How a pressure cooker whistle saves your kitchen', 'How a tiny key moves the pins of a lock', 'How a crane builds itself taller', 'How a submarine sinks and comes back up', 'Why aeroplane windows have a tiny hole', 'How a seat belt knows that you are crashing', 'How a ship weighing thousands of tonnes floats', 'How a hand pump pulls water from deep below', 'Why roller coaster loops are never perfect circles', 'How a jet engine swallows air and does not melt', 'How an escalator hides its own stairs', 'How a dam holds back a whole lake']},
    'tale': {
        'label': '3D Story', 'emoji': '🎬', 'style': 'graph',
        'blurb': 'A true, strange story in a drawn 3D world', 'topics': 'forgotten inventions, strange jobs, clever tricks of history, people nobody believed, laws with absurd results, small mistakes with enormous results, Indian true stories, ancient engineering',
        'hooks': ['The government declared him dead. He was standing right in front of them.', 'Sailors poured oil into the storm. The sea went flat.', 'Eight dragons sat on a jar. One dropped its ball, and an empire woke up.'],
        'beats': 'A sentence that contradicts itself. Somebody does something strange, everybody laughs, it gets worse, and then he was right all along. Small exact numbers. The last line turns the first one around.',
        'ideas': ['The man who had to prove that he was alive', 'The ancient jar that warned an empire of earthquakes', 'Why sailors poured oil into a storm', 'The job in which people push passengers into trains', 'The doctor who was laughed at for washing his hands', 'The clerk who sold the Eiffel Tower twice', 'The village that moved a mountain with hammers', 'The town where the shadow of one hill stole the sun, until they built a mirror',
                  'The bird that delivered the message and won a medal', 'The war that was fought over a bucket', 'The man who counted the dead and found a poisoned pump', 'The step wells that hid a palace under the ground', 'The bank note that burned the thieves', 'The island where the post office is a barrel', 'The night one switch darkened half a country', 'The elephant that was put on trial', 'The bridge that sang before it fell', 'The boy who stopped the flood with a red cloth']},
})


FORMATS['decide'] = {
    'label': 'Aap Hote To?', 'emoji': '⏱️', 'style': 'history-doc',
    'blurb': 'A true moment: the viewer must choose A or B in 3 seconds', 'topics': 'disasters survived, pilots, ship captains, soldiers, doctors in an emergency, mountaineers, rescue missions, engineers before a launch, spies, train drivers, ordinary people in danger',
    'hooks': ['Five missiles are coming towards you. You have a few minutes.', 'Both engines are dead, and below you is a city.', 'Cut your own arm, or die here. Nobody will come.'],
    'beats': 'The viewer is the person: what you see, what you know, how much time is left. Both ways have a good reason. The film stops, the viewer chooses. Then what the real person did, what it cost, and what would have happened on the other way.',
    'ideas': ['1983: your screen shows five American missiles, do you report them', 'Both engines are dead over New York, back to the airport or into the river', 'Your arm is trapped under a rock in a canyon and nobody knows where you are', 'The submarine is out of contact and the captain wants to fire the nuclear torpedo', 'A gas is leaking at the station in Bhopal and a full train is about to arrive',
              'The plane crashed in the Andes, wait for help or walk over the mountains', 'Oxygen is running out on the way to the Moon, turn round or fly on', 'The roof of your plane has torn off at 7000 metres', 'You are a doctor in Antarctica and it is your own appendix', 'The mine is flooded and the rescue capsule has never been tested',
              'Your ship is on fire next to a harbour full of people', 'The engineer says the rocket must not fly, everybody else wants to launch', 'Your climbing partner hangs on the rope and pulls you down', 'The cave is filling with water and twelve boys cannot dive']}


# Kinds that stand on the shoulders of another one: KIN says whose voice, colours and closing words they borrow where they have none of their own (kin() below fills the tables).
KIN = {'any': 'history', 'city': 'history', 'rank': 'scale', 'myth': 'how', 'origin': 'history', 'rise': 'money', 'day': 'life', 'secret': 'case', 'ritual': 'history', 'future': 'imagine'}
FORMATS.update({
    'any': {
        'label': 'Any Topic', 'emoji': '✨', 'style': 'graph',
        'blurb': 'Type anything. The story finds its own form', 'topics': 'anything at all that people are curious about: a town, a food, a word, a job, a sport, a building, a festival, a machine, an event, a person, a feeling',
        'hooks': ['{number} people walk past it every day. Nobody asks why it is there.', 'Everybody knows its name. Almost nobody knows this about it.', 'It should not exist. And yet it does.'],
        'beats': 'First decide what this topic really is (a place, a thing, a person, an event, an idea) and what a curious viewer wants to know about it most. Open with the single most surprising true thing. Then the story in the order that keeps one question open, with people, numbers and pictures one can see. Turn: what nobody expects. Payoff: the answer, and what it means today.',
        'ideas': ['The story of Junagadh, the state that joined two countries', 'Why the dabbawalas of Mumbai almost never lose a lunch box', 'The village in Maharashtra where houses have no doors', 'Why the Rann of Kutch turns white every winter', 'How one song became the most sung song on Earth',
                  'Why railway stations in India are written on yellow boards', 'The bridge in Meghalaya that is not built but grown', 'Why a cricket ball swings', 'The island where thousands of snakes live and nobody else', 'How the QWERTY keyboard got its strange order',
                  'Why the Gir forest is the last home of a whole kind of lion', 'The clock that has warned of the end of the world since 1947', 'The brick dock of Lothal and the traders of 4,500 years ago', 'The library book that came back after more than a hundred years']},
    'city': {
        'label': 'City & Place', 'emoji': '🏙️', 'style': 'graph',
        'blurb': 'Walk through one place, gate by gate', 'topics': 'towns, forts, streets, markets, stations, temples, ports, villages and their secrets, above all in India and Gujarat',
        'hooks': ['This gate was closed once, and the city behind it was never the same.', 'Under this market lies another city.', 'Stand here and turn around once. You see five hundred years.'],
        'beats': 'The viewer walks through the place. Every stop is a real spot one can visit (a gate, a stairwell, a wall, a shop) and gives one story that leads to the next stop. Say where we are and where we go. Turn: the spot everybody overlooks. Payoff: what the place still does today and what to look at when one stands there.',
        'ideas': ['A walk through Junagadh: the fort Uparkot and the stepwell cut out of one rock', 'The walled city of Ahmedabad and its hidden doors', 'Jaisalmer, the fort in which people still live', 'Fatehpur Sikri, the capital that was left empty', 'Hampi, the market street where traders sold jewels',
                  'Dholavira, the city that knew how to store water', 'Varanasi and the steps that are never empty', 'Dhanushkodi, the town the sea took in one night', 'Rani ki Vav, the stairwell that lay under mud for centuries', 'Champaner, the capital in the jungle', 'Cherrapunji, where it rains for weeks', 'Bhangarh, the fort nobody may enter at night']},
    'rank': {
        'label': 'Top 5', 'emoji': '🏆', 'style': 'graph',
        'blurb': 'A countdown nobody leaves before number 1', 'topics': 'the largest, oldest, rarest, most dangerous, strangest, most expensive real things on Earth and in India',
        'hooks': ['Number one on this list is smaller than your fingernail.', 'Four of these you will guess. Number one you will not.', 'Number three is in India, and nobody talks about it.'],
        'beats': 'Say what is ranked and by which measurable thing. Then five, four, three, two, one: each place with its name, its one number and the one detail that makes it unforgettable, each stronger than the last. Before number one a short pause and a wrong guess. Payoff: number one and why nobody has it in mind. Every rank must be true and measured in the same way.',
        'ideas': ['The 5 deadliest animals for people, counted in deaths', 'The 5 longest rivers of India', 'The 5 tallest statues in the world', 'The 5 highest motorable passes in Ladakh', 'The 5 hottest places ever measured', 'The 5 largest deserts, and the first one has no sand', 'The 5 fastest animals in air, land and water',
                  'The 5 oldest living trees', 'The 5 deepest places people have been to', 'The 5 busiest railway stations of the world', 'The 5 most expensive things ever built', 'The 5 loudest sounds ever recorded']},
    'myth': {
        'label': 'True or False', 'emoji': '🤥', 'style': 'graph',
        'blurb': 'Everybody believes it. Is it true?', 'topics': 'things everybody repeats: food, body, animals, space, history, electricity, school wisdom, household rules',
        'hooks': ['Your mother told you this. So did mine. It is wrong.', 'You have believed this since school.', 'Half of this is true. The dangerous half is not.'],
        'beats': 'State the belief exactly as people say it. Show why it sounds right. Then the test: who checked it, how, what came out. Say clearly whether it is true, false or half true. Turn: where the belief came from. Payoff: what is right instead, in one sentence one can repeat at dinner. Only beliefs that are really settled by evidence.',
        'ideas': ['Do we really use only ten percent of the brain', 'Can you see the Great Wall of China from space', 'Does a coin dropped from a tower kill somebody', 'Are bulls angry at the colour red', 'Does lightning never strike the same place twice', 'Do goldfish forget after three seconds', 'Does reading in dim light ruin the eyes',
                  'Does cold weather give you a cold', 'Did Napoleon really have tiny legs', 'Do bats see nothing', 'Does sugar make children wild', 'Does hair grow back thicker after shaving']},
    'origin': {
        'label': 'Where It Comes From', 'emoji': '🧬', 'style': 'graph',
        'blurb': 'The unlikely birth of an everyday thing', 'topics': 'food, clothes, words, games, money, symbols, tools, customs that everybody uses without knowing where they began',
        'hooks': ['It was an accident. Now it is in every kitchen.', 'The thing in your pocket was invented for a war.', 'Nobody wanted it for forty years.'],
        'beats': 'Begin with the thing in the hand of the viewer. Jump to the moment it did not exist and what people did instead. Who stumbled on it, where, what went wrong. How it travelled and changed on the way. Turn: it was meant for something else. Payoff: the next time the viewer holds it they see it differently.',
        'ideas': ['How the samosa came to India from far away', 'Who invented zero and how it travelled', 'Why chess was born in India and what it was called', 'How the potato conquered the Indian kitchen', 'Where the word shampoo comes from', 'How the safety pin was invented to pay a debt', 'Why jeans have tiny rivets', 'How chai became the drink of India',
                  'Where the @ sign comes from', 'How the rupee got its symbol', 'How bubble wrap began as wallpaper', 'How the microwave oven was found because of a melted snack']},
    'rise': {
        'label': 'Rise & Fall', 'emoji': '📉', 'style': 'graph',
        'blurb': 'From nothing to the top, and down again', 'topics': 'companies, brands, empires, cities, sports teams, technologies that ruled and then fell, or came back',
        'hooks': ['Four of every ten phones on Earth were theirs. Then one thing changed.', 'They invented the thing that killed them.', 'It had more money than some countries. Then it was gone in a weekend.'],
        'beats': 'Show the height first, with one number. Back to the small beginning and the one clever idea. The climb in steps, each with a figure. Then the warning sign somebody saw and nobody heard. The fall, faster than the climb. Turn: who profited. Payoff: the one mistake in one sentence, and what is left today.',
        'ideas': ['How Nokia lost the phone war', 'Kodak invented the digital camera and hid it', 'The rise and fall of Kingfisher Airlines', 'How Blockbuster laughed at Netflix', 'How Jio changed the price of data in India', 'The Vijayanagara empire, rich beyond belief and gone', 'How Ambassador ruled the roads of India', 'How Lego nearly died and came back',
                  'How BlackBerry lost the world it had made', 'How HMT stopped being the time of India', 'The fall of the East India Company', 'How Orkut vanished from India']},
    'day': {
        'label': 'One Day In…', 'emoji': '⏰', 'style': 'graph',
        'blurb': 'Morning to night in another life', 'topics': 'the day of people in other times and extreme jobs: soldiers, sailors, astronauts, miners, pilots, kings, workers, children long ago',
        'hooks': ['It is four in the morning, and somebody is already counting the dead rats.', 'You wake up. Sixteen sunsets are waiting for you today.', 'Breakfast is at five. After that nobody will speak for nine hours.'],
        'beats': 'The viewer wakes up as this person. The clock leads: every stop has its time, one thing to see, one to smell or hear, one rule one must not break. Small hardships become one big danger in the afternoon. Turn: what this person is never told. Payoff: the night, and one true fact about how many lived like this. Only documented habits; no invented names.',
        'ideas': ['One day on the International Space Station', 'One day as a worker building the Great Pyramid', 'One day on the Siachen glacier', 'One day as a sailor on a ship 300 years ago', 'One day in Mohenjo-daro', 'One day as a lighthouse keeper', 'One day in a submarine under the sea', 'One day as a Roman gladiator', 'One day as a loco pilot of the Indian Railways',
                  'One day at the south pole in winter', 'One day as a Mughal cook', 'One day as a Mumbai dabbawala']},
    'secret': {
        'label': 'Hidden In Plain Sight', 'emoji': '🔍', 'style': 'graph',
        'blurb': 'You see it every day and never noticed', 'topics': 'small details on notes, coins, bottles, phones, signs, buildings, roads, trains, clothes and packages that have a real reason',
        'hooks': ['Look at your keyboard. Two keys have a bump. Here is why.', 'You have had this in your hand a thousand times.', 'That tiny hole is not a mistake.'],
        'beats': 'Name the everyday thing and the small detail. Let the viewer look. The reason everybody guesses, and why it is wrong. Then the real reason with the accident, the cheat or the engineer behind it. Turn: without this detail something bad happened. Payoff: where else the viewer will find the same trick today.',
        'ideas': ['Why a plane window has a tiny hole', 'Why an Indian railway coach has lines at the end', 'Why a pen cap has a hole', 'Why there are bumps on the F and J keys', 'What the lines on the side of a 500 rupee note are for', 'Why manhole covers are round', 'Why the last coach of a train carries an X', 'Why stones lie under railway tracks',
                  'Why coins have ridges on the edge', 'Why milk packets and chips packets are filled the way they are', 'Why there is a small pocket inside the jeans pocket', 'Why aeroplane lights are dimmed before landing']},
    'ritual': {
        'label': 'Why We Do It', 'emoji': '🪔', 'style': 'graph',
        'blurb': 'The reason behind customs and festivals', 'topics': 'festivals, customs, greetings, wedding habits, food rules and gestures of India and the world, told with respect',
        'hooks': ['Millions do this every morning. Ask one of them why.', 'This festival began with a debt.', 'In one village they do the opposite, and they have a reason.'],
        'beats': 'Show the custom as one sees it. The answer people usually give. Then what sources really say: where it is first mentioned, how it changed, how another region does it differently. Turn: an unexpected meeting with another custom. Payoff: what it does for people who do it together. Respectful to every faith; say "it is believed" for belief and "it is known" for history; no claim that one is better.',
        'ideas': ['Why kites fill the sky of Gujarat on one day in January', 'Why Garba is danced around a lamp', 'Why we break a coconut at the start of something new', 'Why Diwali is celebrated for different reasons across India', 'Why people shake hands', 'Why a bride wears red in India and white elsewhere', 'Why candles are blown out on a birthday cake',
                  'Why Holi is played with colours', 'Why Onam lays flowers on the ground', 'Why the lamp is lit in the evening', 'Why Bihu is celebrated three times a year', 'Why Japan says something before every meal']},
    'future': {
        'label': 'The Near Future', 'emoji': '🚀', 'style': 'graph',
        'blurb': 'What is really being built right now', 'topics': 'projects that are announced or under construction: space stations, high speed trains, fusion, robots, medicine, cities, energy, farming',
        'hooks': ['It is not science fiction. The concrete is already dry.', 'By the time a child of today can vote, this should be running.', 'They are building a sun in the south of France.'],
        'beats': 'Begin with something one can see today (a building site, a test, a machine). What it should do one day, in plain words. How it works. What is still unsolved, honestly. Who doubts it. Turn: the problem nobody thinks of. Payoff: what would change in the day of the viewer, and when at the earliest. Say "planned" and "expected" wherever it is not done yet; no invented dates.',
        'ideas': ['The fusion reactor ITER and why it is so hard', 'How the Mumbai Ahmedabad bullet train will cross the sea', 'Why India wants its own space station', 'Can we really grow meat without animals', 'How a mission brings back stones from the Moon', 'The seed vault that is waiting for the worst day', 'Will batteries without lithium change the price of cars',
                  'How robots learn to fold clothes', 'Green hydrogen and the desert of Kutch', 'The telescope that looks at the first stars', 'How one day a paralysed person walks with a chip', 'The tunnel that is being dug between Denmark and Germany']},
})


def kin(table):
    """gives every borrowed kind the entry of its relative where the table has none of its own."""
    for k, b in KIN.items():
        if b in table:
            table.setdefault(k, table[b])
    return table


def base(fmt):
    return KIN.get(fmt, fmt)


PRO = ('any', 'machine', 'tale', 'decide', 'body', 'history', 'life', 'how', 'imagine', 'scale', 'nature', 'map', 'money', 'case', 'versus', 'city', 'rank', 'myth', 'origin', 'secret', 'rise', 'day', 'ritual', 'future', 'quiz', 'cartoon')          # made from the built-in scene library (story.py): fast and always polished


TRUE = tuple(k for k in PRO if k != 'cartoon')                      # what the daily mode makes when no kind is chosen: a channel of true stories gets a cartoon only when its owner wants one


NOW = {'engineering': 'machine', 'whatif': 'imagine'}                   # kinds that are no longer offered (3D figures built by the AI) -> what is made instead; everything else becomes a history
SHORT_ONLY = ('quiz',)                                              # never a 16:9 film


def listing():
    return [{'id': k, 'label': v['label'], 'emoji': v['emoji'], 'style': v['style'], 'blurb': v['blurb'], 'pro': k in PRO, 'short': k in SHORT_ONLY} for k, v in sorted(FORMATS.items(), key=lambda x: PRO.index(x[0]) if x[0] in PRO else 99)]


def guide(fmt):
    f = FORMATS.get(fmt)
    if not f:
        return ''
    return f'FORMAT: {f["label"]}. Beats: {f["beats"]}\nProven hook patterns (adapt, do not copy): ' + ' | '.join(f['hooks'])


def ideas(fmt, n=8):
    pool = FORMATS.get(fmt, FORMATS['whatif'])['ideas']
    return random.sample(pool, min(n, len(pool)))


def format_for_style(style_id):
    return next((k for k, v in FORMATS.items() if v['style'] == style_id), None)
