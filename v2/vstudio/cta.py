"""The channel inside its own films: a small logo in the corner and one short, drawn moment that asks for a like and a subscription.
Everything is laid over the finished picture while the film is put together, so no scene is rendered again. Every film gets another
design (looks.AXES['cta']), other words and its own colours; the moment is placed where the picture has the least writing."""
import base64, contextlib, json, os, random, shutil, subprocess, tempfile, threading, time
from pathlib import Path
from . import formats, looks, options, paths
from .health import chrome_path
from .util import log, read_json, run, sha

LEN, FPS, W, H = 3.6, 30, 800, 260          # seconds, and the field the moment is drawn on
LIKE, SUB = 1.15, 1.85                      # when the two buttons are pressed
WORDS = {       # what the channel offers, never a promise it cannot keep and never "sub for sub"
    'en': {'cartoon': ['More cartoons like this', 'Who was your favourite?', 'The next story is funnier'], 'body': ['More body secrets', 'Know your own body', 'Your body, explained'], 'history': ['More true stories', 'History, told like a film', 'Real people, real stories'], 'map': ['The world on a map', 'More stories from the map', 'See the world differently'],
           'money': ['Money, made simple', 'Where the money goes', 'More money stories'], 'case': ['More real cases', 'Next case: soon', 'Do you love a mystery?'], 'scale': ['More mind-bending scale', 'Think bigger', 'Space, made simple'],
           'versus': ['Who should fight next?', 'More battles like this', 'Pick your side'], 'quiz': ['Next quiz soon', 'Beat the next quiz', 'Was that too easy?'],
           'how': ['More things, explained', 'Now you know how it works', 'Curious about more?'], 'imagine': ['More impossible questions', 'What should we try next?', 'Keep wondering'], 'life': ['More real lives', 'People worth knowing', 'Whose story is next?'], 'nature': ['More wild secrets', 'Nature is stranger than fiction', 'Meet the next animal']},
    'hinglish': {'cartoon': ['Aur mazedaar kahaniyan', 'Aapko kaun pasand aaya?', 'Agli kahani aur mazedaar'], 'body': ['Body ke aur raaz', 'Apni body ko samjhiye', 'Sharir ke andar ki kahani'], 'history': ['Aur sachchi kahaniyan', 'Itihaas, film ki tarah', 'Asli log, asli kahani'], 'map': ['Duniya, map par', 'Map ki aur kahaniyan', 'Duniya ko alag dekhiye'],
                 'money': ['Paisa, simple bhasha mein', 'Paisa kahan jaata hai?', 'Paise ki aur kahaniyan'], 'case': ['Aur asli cases', 'Agla case bhi dekhiye', 'Mystery pasand hai?'], 'scale': ['Aur bade sawaal', 'Soch se bhi bada', 'Space, simple bhasha mein'],
           'versus': ['Agla muqabla kiska?', 'Aur aise muqable', 'Aap kiski taraf?'], 'quiz': ['Agla quiz jald', 'Kya aap agla quiz jeetenge?', 'Zyada aasaan tha?'],
           'how': ['Aur cheezein, aasaan bhasha mein', 'Ab aap jaante hain kaise', 'Aur jaanna hai?'], 'imagine': ['Aur anokhe sawaal', 'Agla sawaal kya ho?', 'Sochte rahiye'], 'life': ['Aur asli zindagiyan', 'Aise log jaanne chahiye', 'Agli kahani kiski?'], 'nature': ['Jungle ke aur raaz', 'Kudrat sabse anokhi hai', 'Agle jaanwar se miliye']},
    'hi': {'cartoon': ['और मज़ेदार कहानियाँ', 'आपको कौन पसंद आया?', 'अगली कहानी और मज़ेदार'], 'body': ['शरीर के और राज़', 'अपने शरीर को समझिए', 'शरीर के अंदर की कहानी'], 'history': ['और सच्ची कहानियाँ', 'इतिहास, फ़िल्म की तरह', 'असली लोग, असली कहानी'], 'map': ['दुनिया, नक्शे पर', 'नक्शे की और कहानियाँ', 'दुनिया को अलग देखो'],
           'money': ['पैसा, आसान भाषा में', 'पैसा कहाँ जाता है?', 'पैसे की और कहानियाँ'], 'case': ['और असली केस', 'अगला केस भी देखिए', 'रहस्य पसंद है?'], 'scale': ['और बड़े सवाल', 'सोच से भी बड़ा', 'अंतरिक्ष, आसान भाषा में'],
           'versus': ['अगला मुक़ाबला किसका?', 'और ऐसे मुक़ाबले', 'आप किसकी तरफ़?'], 'quiz': ['अगला क्विज़ जल्द', 'क्या आप अगला क्विज़ जीतेंगे?', 'ज़्यादा आसान था?'],
           'how': ['और चीज़ें, आसान भाषा में', 'अब आप जानते हैं कैसे', 'और जानना है?'], 'imagine': ['और अनोखे सवाल', 'अगला सवाल क्या हो?', 'सोचते रहिए'], 'life': ['और असली ज़िंदगियाँ', 'ऐसे लोग जानने चाहिए', 'अगली कहानी किसकी?'], 'nature': ['जंगल के और राज़', 'कुदरत सबसे अनोखी है', 'अगले जानवर से मिलिए']},
    'gu': {'cartoon': ['વધુ મજેદાર વાર્તાઓ', 'તમને કોણ ગમ્યું?', 'આગળની વાર્તા વધુ મજેદાર'], 'body': ['શરીરના વધુ રહસ્યો', 'તમારા શરીરને સમજો', 'શરીરની અંદરની વાત'], 'history': ['વધુ સાચી વાર્તાઓ', 'ઇતિહાસ, ફિલ્મની જેમ', 'સાચા લોકો, સાચી વાત'], 'map': ['દુનિયા, નકશા પર', 'નકશાની વધુ વાતો', 'દુનિયાને અલગ જુઓ'],
           'money': ['પૈસા, સરળ ભાષામાં', 'પૈસા ક્યાં જાય છે?', 'પૈસાની વધુ વાતો'], 'case': ['વધુ સાચા કેસ', 'આગળનો કેસ જોવો છે?', 'રહસ્ય ગમે છે?'], 'scale': ['વધુ મોટા સવાલ', 'વિચારથી પણ મોટું', 'અવકાશ, સરળ ભાષામાં'],
           'versus': ['આગળનો મુકાબલો કોનો?', 'આવા વધુ મુકાબલા', 'તમે કોની તરફ?'], 'quiz': ['આગળની ક્વિઝ જલ્દી', 'આગળની ક્વિઝ જીતશો?', 'બહુ સહેલું હતું?'],
           'how': ['વધુ વાતો, સરળ ભાષામાં', 'હવે તમને ખબર છે કેવી રીતે', 'વધુ જાણવું છે?'], 'imagine': ['વધુ અનોખા સવાલ', 'આગળનો સવાલ શું હોય?', 'વિચારતા રહો'], 'life': ['વધુ સાચાં જીવન', 'આવા લોકોને જાણો', 'આગળની વાત કોની?'], 'nature': ['જંગલનાં વધુ રહસ્યો', 'કુદરત સૌથી અનોખી છે', 'આગળના પ્રાણીને મળો']}}
for _w in WORDS.values():
    _w.update({'machine': _w['how'], 'tale': _w['history'], 'decide': _w['case']}); formats.kin(_w)


def wanted():
    s = read_json(paths.DATA / 'auto.json', {}); return {'logo': s.get('logo', True), 'ask': s.get('ask', True), 'ends': s.get('ends', True)}


def channel():
    """(name, logo file) of the channel kit; an empty name and None before the user has made one."""
    k = read_json(paths.DATA / 'channel' / 'kit.json', {}); f = paths.DATA / 'channel' / 'logo.png'; return str(k.get('name') or ''), f if f.exists() else None


def moments(sb, tl):
    """when to ask: never in the first seconds and never in the last ones, always at the start of a scene. A Short is asked once
    (twice from two minutes on), when the story is well under way; a long film three times."""
    d = tl['duration']; art = sb.get('art') or {}; full = {t['start'] + .3 for s, t in zip(sb['shots'], tl['shots']) if s.get('guest') or (s.get('scene') or {}).get('type') in ('diagram', 'list', 'cause', 'bars', 'chart', 'ratio', 'duel', 'versus', 'split', 'document')}
    if d < (60 if sb.get('loop') else 20) or sb.get('engine') != 'scenes' or not options.of(sb)['cta']:       # a short Short with a loop is asked once, at its end
        return []
    from . import ends
    cards = [(t['start'], t['start'] + t['dur']) for s, t in zip(sb['shots'], tl['shots']) if ends.is_card(s)]; d = next((t['start'] for s, t in zip(sb['shots'], tl['shots']) if s.get('scene', {}).get('type') == 'outro'), d)      # the last card asks by itself
    goals = [.3, .66] if d > 200 and cards else [.24, .56, .87] if d > 200 else [.42, .8] if d >= 115 else [.62]; out = []
    for g in goals:
        ok = [t['start'] + .3 for t in tl['shots'] if (not sb.get('loop') or t['start'] < d - LEN - 14) and max(9, .3 * d if len(goals) == 1 else .12 * d) <= t['start'] <= d - LEN - 2.2 and all(abs(t['start'] - o) > 20 for o in out) and not any(a - LEN - .4 < t['start'] < b for a, b in cards)]
        if ok:
            out.append(round(min(ok, key=lambda x: abs(x - g * d) + (.12 * d if x in full else 0)), 3))
    return sorted(out)


def asked(sb, tl):
    """every moment that is drawn; the last one of a Short that loops lies on the picture of its last sentence and is the outro."""
    return (moments(sb, tl) if wanted()['ask'] else []) + ([round(tl['duration'] - LEN - .05, 3)] if sb.get('loop') and tl['duration'] > LEN + 8 else [])


def sounds(sb, tl):
    """two quiet clicks and a soft bell: the buttons of the moment."""
    from . import ends
    end = [c for s, t in zip(sb['shots'], tl['shots']) if s.get('scene', {}).get('type') == 'outro' for c in ({'name': 'click', 'at': t['start'] + ends.PRESS, 'gain': .5}, {'name': 'ding', 'at': t['start'] + ends.PRESS + .08, 'gain': .3})]
    return end + [c for at in asked(sb, tl) for c in ({'name': 'pop', 'at': at + .1, 'gain': .3}, {'name': 'click', 'at': at + LIKE, 'gain': .5}, {'name': 'click', 'at': at + SUB, 'gain': .5}, {'name': 'ding', 'at': at + SUB + .08, 'gain': .28})]


def _quiet(files, tl, at, spots, size):
    """the spot whose picture has the fewest edges while the moment is on screen: writing and faces are full of edges."""
    import numpy as np
    w, h = size; tot = np.zeros(len(spots))
    for t in (at + .5, at + 1.8, at + LEN - .5):
        i = max(k for k, s in enumerate(tl['shots']) if s['start'] <= t); s = tl['shots'][i]; q = 4
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, min(t - s["start"], s["dur"] - .1)):.2f}', '-i', str(files[i]), '-frames:v', '1', '-vf', f'scale={w // q}:{h // q}', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], capture_output=True, timeout=60).stdout
        if len(raw) < w // q * (h // q):
            continue
        g = np.frombuffer(raw[:w // q * (h // q)], np.uint8).reshape(h // q, w // q).astype(np.int16)
        e = np.zeros(g.shape); e[:, 1:] += np.abs(np.diff(g, axis=1)) > 40; e[1:] += np.abs(np.diff(g, axis=0)) > 40
        tot += [e[y // q:(y + H) // q, x // q:(x + W) // q].mean() + cost for x, y, cost in spots]
    return spots[int(tot.argmin())][:2]


ICON = {'like': 'M1 21h4V9H1v12zm22-11c0-1.1-.9-2-2-2h-6.31l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L14.17 1 7.59 7.59C7.22 7.95 7 8.45 7 9v10c0 1.1.9 2 2 2h9c.83 0 1.54-.5 1.84-1.22l3.02-7.05c.09-.23.14-.47.14-.73v-2z',
        'check': 'M9 16.2 4.8 12l-1.7 1.7L9 19.6 21 7.6l-1.7-1.7z', 'bell': 'M12 22c1.1 0 2-.9 2-2h-4c0 1.1.9 2 2 2zm6-6v-5c0-3.07-1.63-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68C7.64 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2z', 'hand': 'M5 2 5 19 9.6 15 12.6 21.6 15.6 20.3 12.7 13.9 19 13.6Z'}

PAGE = '''<style>@font-face{font-family:M;src:url(/fonts/montserrat-latin-800-normal.woff2)}@font-face{font-family:I;src:url(/fonts/inter-700-normal.woff2)}@font-face{font-family:P;src:url(/fonts/poppins-latin-600-normal.woff2)}@font-face{font-family:T;src:url(/fonts/inter-tight-latin-800-normal.woff2)}
*{margin:0;box-sizing:border-box}html,body{background:transparent;overflow:hidden}body{width:%(W)dpx;height:%(H)dpx;position:relative;font-family:%(font)s,'Nirmala UI',sans-serif;font-weight:700}
.a{position:absolute}.r{border-radius:999px}.c{display:flex;align-items:center;justify-content:center}.n{white-space:nowrap}svg{display:block}.sh{box-shadow:0 14px 40px rgba(0,0,0,.38)}img{display:block;border-radius:50%%;width:100%%;height:100%%}</style><body><script>
const D=%(data)s,ICON=%(icons)s,L=%(LIKE)s,S=%(SUB)s,END=%(LEN)s;
const cl=(x)=>Math.max(0,Math.min(1,x)),E=(t,a,b)=>cl((t-a)/(b-a)),out=(x)=>1-(1-x)**3,io=(x)=>x<.5?4*x**3:1-(-2*x+2)**3/2,back=(x)=>x<=0?0:x>=1?1:1+2.2*(x-1)**3+1.2*(x-1)**2,mix=(a,b,k)=>a+(b-a)*k;
const ic=(n,s,c,st='')=>`<svg width="${s}" height="${s}" viewBox="0 0 24 24" style="${st}"><path d="${ICON[n]}" fill="${c}"/></svg>`;
const press=(t,at)=>1-.13*Math.sin(Math.PI*E(t,at-.09,at+.16)),RED='#ff2a3c',GREY='#3b4150';
const logo=(s,x='')=>D.logo?`<div class="a sh r" style="width:${s}px;height:${s}px;${x}"><img src="${D.logo}"></div>`:`<div class="a sh r c" style="width:${s}px;height:${s}px;background:${D.acc};color:${D.on};${x}">${ic('bell',s*.55,D.on)}</div>`;
const mark=(t,z)=>ic(D.btn[2],z,'#fff',D.btn[2]==='bell'?`transform-origin:50%% 10%%;transform:rotate(${Math.sin((t-S)*26)*20*Math.max(0,1-(t-S)/.9)}deg)`:'');
const sub=(t,x,y,w,h,fs,r=999)=>{const k=E(t,S,S+.22),done=t>=S;return `<div class="a c n" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;border-radius:${r}px;overflow:hidden;background:${RED};color:#fff;font-size:${fs}px;transform:scale(${press(t,S)});box-shadow:0 10px 26px rgba(0,0,0,.3)"><div class="a r" style="left:50%%;top:50%%;width:${w*1.3}px;height:${w*1.3}px;transform:translate(-50%%,-50%%) scale(${out(k)});background:${GREY}"></div><div style="position:relative;display:flex;align-items:center;gap:${fs*.3}px">${done?mark(t,fs*1.05)+D.btn[1]:D.btn[0]}</div></div>`};
const burst=(t,x,y,r)=>{const k=E(t,L,L+.5);if(k<=0||k>=1)return'';let s='';for(let i=0;i<9;i++){const a=i/9*6.283+.3,d=r*(.75+.75*out(k)),z=9*(1-k)+2;s+=`<div class="a r" style="left:${x+Math.cos(a)*d-z/2}px;top:${y+Math.sin(a)*d-z/2}px;width:${z}px;height:${z}px;background:${i%%2?D.acc:RED}"></div>`}return s};
const like=(t,x,y,s,bg,off)=>{const on=t>=L,j=on?-16*Math.sin(Math.PI*E(t,L,L+.42)):0;return burst(t,x+s/2,y+s/2,s*.62)+`<div class="a r c" style="left:${x}px;top:${y}px;width:${s}px;height:${s}px;background:${on?D.acc:bg};transform:scale(${press(t,L)*(1+.16*Math.sin(Math.PI*E(t,L+.05,L+.4)))})">${ic('like',s*.54,on?D.on:off,`transform:rotate(${j}deg)`)}</div>`};
const hand=(t,p)=>{const a=p[0],b=p[1],k=t<L+.25?out(E(t,L-.5,L-.08)):1,m=io(E(t,L+.25,S-.1)),x=t<L+.25?mix(a[0]+120,a[0],k):mix(a[0],b[0],m),y=t<L+.25?mix(a[1]+130,a[1],k):mix(a[1],b[1],m),dn=Math.max(Math.sin(Math.PI*E(t,L-.09,L+.16)),Math.sin(Math.PI*E(t,S-.09,S+.16))),o=E(t,L-.5,L-.3)*(1-E(t,S+.45,S+.7));return `<div class="a" style="left:${x}px;top:${y}px;opacity:${o};transform:scale(${1-.16*dn});filter:drop-shadow(0 4px 8px rgba(0,0,0,.5))">${`<svg width="66" height="66" viewBox="0 0 24 24"><path d="${ICON.hand}" fill="#fff" stroke="#12141c" stroke-width="1.5" stroke-linejoin="round"/></svg>`}</div>`};
const fit=(s,w,max)=>{const c=document.createElement('canvas').getContext('2d');c.font=`700 100px ${getComputedStyle(document.body).fontFamily}`;return Math.min(max,Math.floor(w/c.measureText(s).width*100))};
const DRAW={
 pill(t){const i=back(E(t,0,.5)),o=io(E(t,END-.35,END)),f1=fit(D.name||D.ask,250,36),f2=fit(D.ask,250,25);return `<div class="a" style="inset:0;transform:translateY(${(1-i)*150+o*170}px);opacity:${cl(i*1.6)*(1-o)}"><div class="a sh r" style="left:8px;top:62px;width:784px;height:136px;background:${D.paper}"></div>${logo(108,'left:22px;top:76px')}<div class="a n" style="left:148px;top:${D.name?88:112}px;color:${D.ink};font-size:${f1}px">${D.name||D.ask}</div>${D.name?`<div class="a n" style="left:148px;top:136px;color:${D.ink};opacity:.66;font-size:${f2}px">${D.ask}</div>`:''}${like(t,416,88,84,D.soft,D.ink)}${sub(t,516,88,260,84,33)}${hand(t,[[462,128],[690,136]])}</div>`},
 unfold(t){const a=back(E(t,0,.4)),k=io(E(t,.35,.85)),o=io(E(t,END-.45,END)),w=mix(128,784,k*(1-o)),x=400-w/2,q=E(t,.72,.95)*(1-E(t,END-.45,END-.25)),f=fit(D.ask,262,31);return `<div class="a sh r" style="left:${x}px;top:66px;width:${w}px;height:128px;background:${D.dark};border:3px solid ${D.acc};transform:scale(${a*(1-E(t,END-.12,END))})"></div><div style="opacity:${q}"><div class="a n" style="left:148px;top:${130-f*.62}px;color:#fff;font-size:${f}px">${D.ask}</div>${like(t,424,89,82,'rgba(255,255,255,.14)','#fff')}${sub(t,520,89,250,82,32)}</div>${logo(108,`left:${x+10}px;top:76px;transform:scale(${a*(1-E(t,END-.12,END))}) rotate(${(1-k)*-30}deg)`)}<div style="opacity:${q}">${hand(t,[[468,128],[680,134]])}</div>`},
 flip(t){const i=out(E(t,0,.45)),r=io(E(t,L+.22,S-.28))*180,o=io(E(t,END-.35,END)),b=r>90,f=fit(D.ask,380,42),g=fit(D.name||D.ask,300,38);return `<div class="a" style="inset:0;perspective:1100px"><div class="a sh" style="left:90px;top:44px;width:620px;height:172px;border-radius:34px;background:${b?D.dark:D.paper};transform:rotateX(${mix(-85,0,i)+(b?r-180:r)+o*85}deg);opacity:${cl(i*2)*(1-o)}">${b?logo(116,'left:26px;top:28px')+`<div class="a n" style="left:166px;top:22px;color:#fff;font-size:${g}px">${D.name||D.ask}</div>`+sub(t,166,76,420,76,38,22):`<div class="a n" style="left:176px;top:${86-f*.62}px;color:${D.ink};font-size:${f}px">${D.ask}</div>`+like(t,30,30,112,D.soft,D.ink)}</div></div>`},
 bar(t){const a=out(E(t,0,.4)),b=out(E(t,.12,.55)),c=back(E(t,.35,.75)),o=io(E(t,END-.4,END)),m=(k)=>(1-k)*-900-o*900,f=fit(D.ask,500,36),g=fit(D.name||' ',270,34);return `<div class="a" style="left:26px;top:34px;width:570px;height:74px;background:${D.acc};transform:translateX(${m(a)}px) skewX(-10deg)"></div><div class="a n" style="left:62px;top:${71-f*.62}px;color:${D.on};font-size:${f}px;transform:translateX(${m(a)}px)">${D.ask}</div><div class="a sh" style="left:14px;top:108px;width:760px;height:112px;background:${D.dark};transform:translateX(${m(b)}px) skewX(-10deg)"></div><div style="position:absolute;inset:0;transform:translateX(${m(b)}px)">${logo(88,'left:44px;top:120px')}<div class="a n" style="left:148px;top:${164-g*.62}px;color:#fff;font-size:${g}px">${D.name}</div><div style="position:absolute;inset:0;transform:scale(${c});transform-origin:80%% 62%%">${like(t,D.name?430:300,124,80,'rgba(255,255,255,.16)','#fff')}${sub(t,528,126,220,76,29,12)}</div></div>`},
 keys(t){const i=back(E(t,0,.42)),j=back(E(t,.14,.56)),o=io(E(t,END-.35,END)),d1=out(E(t,L-.1,L))*(1-out(E(t,L+.12,L+.3))),d2=out(E(t,S-.1,S))*(1-out(E(t,S+.12,S+.3))),f=fit(D.ask,520,29),key=(x,w,d,k,bg,lo,body)=>`<div style="position:absolute;inset:0;transform:translateY(${(1-k)*190+o*220}px);opacity:${cl(k*1.5)*(1-o)}"><div class="a sh" style="left:${x}px;top:104px;width:${w}px;height:138px;border-radius:30px;background:${lo}"></div><div class="a c n" style="left:${x}px;top:${82+16*d}px;width:${w}px;height:138px;border-radius:30px;background:${bg};color:#fff;font-size:44px;gap:16px;box-shadow:inset 0 4px 0 rgba(255,255,255,.28)">${body}</div></div>`;return `<div class="a n c" style="left:50%%;top:4px;height:58px;padding:0 26px;border-radius:16px;background:${D.dark};color:#fff;font-size:${f}px;transform:translateX(-50%%) translateY(${(1-i)*60}px);opacity:${cl(i)*(1-o)}">${D.ask}</div>`+key(84,186,d1,i,t>=L?D.acc:'#f4f5f8',t>=L?D.accd:'#b9becb',ic('like',82,t>=L?D.on:'#1b2030',`transform:rotate(${t>=L?-14*Math.sin(Math.PI*E(t,L,L+.4)):0}deg)`))+burst(t,177,150,120)+key(294,422,d2,j,t>=S?GREY:RED,t>=S?'#20242f':'#a30f1f',t>=S?mark(t,50)+D.btn[1]:D.btn[0])},
 ring(t){const a=back(E(t,0,.42)),g=E(t,.2,S),k=out(E(t,.4,.85)),o=io(E(t,END-.35,END)),z=a*(1-o),C=2*Math.PI*84,w=D.name||D.ask,f=fit(w,196,32);return `<div class="a sh c n" style="left:${mix(300,8,k)}px;top:86px;width:${mix(200,372,k)}px;height:92px;padding-right:72px;border-radius:46px;background:${D.paper};opacity:${k*(1-o)}"></div><div style="opacity:${E(t,.7,.9)*(1-o)}">${like(t,18,94,76,D.soft,D.ink)}<div class="a n" style="left:106px;top:${132-f*.62}px;color:${D.ink};font-size:${f}px">${w}</div></div><div style="position:absolute;inset:0;transform:translateX(${(1-k)*-140}px);opacity:${k*(1-o)}">${sub(t,440,86,352,92,36).replace('justify-content','x').replace('display:flex;align-items:center;gap','margin-left:56px;display:flex;align-items:center;gap')}</div><div class="a" style="left:300px;top:32px;width:200px;height:200px;transform:scale(${z})"><div class="a r sh" style="inset:6px;background:${D.dark}"></div><svg class="a" width="200" height="200" style="transform:rotate(-90deg)"><circle cx="100" cy="100" r="84" fill="none" stroke="rgba(255,255,255,.18)" stroke-width="10"/><circle cx="100" cy="100" r="84" fill="none" stroke="${t>=S?'#38d17a':D.acc}" stroke-width="10" stroke-linecap="round" stroke-dasharray="${C*g} ${C}"/></svg>${logo(138,`left:31px;top:31px;transform:scale(${1+.1*Math.sin(Math.PI*E(t,S,S+.35))})`)}</div>`},
};
window.draw=(t)=>{document.body.innerHTML=DRAW[D.kind](t)};window.ready=()=>Promise.all([...document.fonts].map(f=>f.load())).then(()=>{draw(1);return Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))});
</script>'''


def _lum(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); return .3 * r + .59 * g + .11 * b


def _shade(h, k):
    return '#' + ''.join(f'{max(0, min(255, round(int(h[i:i + 2], 16) * k))):02x}' for i in (1, 3, 5))


def design(sb):
    """kind, words, colours and typeface of this film's moment."""
    art = sb.get('art') or {}; L = looks.looks().get(sb.get('look')) or {}; th = L.get('th') or {}; rng = random.Random(art.get('seed') or int(sha(sb['title'])[:6], 16)); fmt = sb.get('format') if sb.get('format') in WORDS['en'] else 'history'
    acc = th.get('c') if str(th.get('c', '')).startswith('#') and len(th['c']) == 7 else '#f6bd4b'; dark = th.get('out') if len(str(th.get('out', ''))) == 7 and _lum(th['out']) < .2 else '#10131c'
    return {'kind': art.get('cta') if art.get('cta') in looks.AXES['cta'] else rng.choice(looks.AXES['cta']), 'asks': rng.sample(WORDS.get(sb.get('language'), WORDS['en'])[fmt], 3), 'acc': acc, 'accd': _shade(acc, .62), 'on': '#12141c' if _lum(acc) > .5 else '#ffffff',
            'dark': dark, 'paper': '#ffffff', 'ink': '#12141c', 'soft': '#e9ebf1', 'font': rng.choice(['M', 'I', 'P', 'T'])}


def _pages(sb, n, folder, name, logo):
    d = design(sb); font = d.pop('font'); asks = d.pop('asks'); src = 'data:image/png;base64,' + base64.b64encode(logo.read_bytes()).decode() if logo else ''; kinds = looks.AXES['cta']; pages = []
    d['btn'] = ['Follow', 'Following', 'check'] if sb.get('platform') == 'instagram' else ['Subscribe', 'Subscribed', 'bell']
    for i in range(n):                                       # a film that asks more than once does it in another way each time
        data = {**d, 'kind': kinds[(kinds.index(d['kind']) + 2 * i) % len(kinds)], 'ask': (sb.get('loop') or {}).get('ask') if i == n - 1 and (sb.get('loop') or {}).get('ask') else asks[i % 3], 'name': name, 'logo': src}
        pages.append({'html': PAGE % {'W': W, 'H': H, 'font': font, 'data': json.dumps(data).replace('</', '<\\/'), 'icons': json.dumps(ICON), 'LIKE': LIKE, 'SUB': SUB, 'LEN': LEN}, 'w': W, 'h': H, 'frames': round(LEN * FPS), 'fps': FPS, 'out': str(folder / f'ask{i}_%04d.png')})
    return pages


SIGN = 5.0                           # seconds the name of the series stands beside "Part 1/3"


def _signs(sb, folder):
    """the sign of a series at the top of the picture: "Part 1/3" for the whole film, with the name of the series in the first seconds."""
    from . import series
    s, d, lang = sb['series'], design(sb), sb.get('language', 'en'); esc = lambda t: str(t).replace('&', '&amp;').replace('<', '&lt;'); n = esc(series.number(s, lang)); out = []
    for k, more in (('big', f'<span class="n">{esc(s["name"])}</span>'), ('small', '')):
        out.append({'html': f"""<style>@font-face{{font-family:I;src:url(/fonts/inter-tight-latin-800-normal.woff2)}}*{{margin:0;box-sizing:border-box}}html,body{{background:transparent}}
body{{width:1000px;height:84px;display:flex;align-items:center;justify-content:center;font-family:I,'Nirmala UI',sans-serif}}div{{display:flex;height:64px;border-radius:14px;overflow:hidden;background:#10131c;box-shadow:0 3px 14px rgba(0,0,0,.45);max-width:960px}}
span{{display:flex;align-items:center;padding:0 24px;white-space:nowrap;font-weight:800;font-size:38px}}.k{{background:{d['acc']};color:{d['on']}}}.n{{color:#fff;font-weight:700;font-size:33px}}</style><div><span class="k">{n}</span>{more}</div>
<script>window.ready=()=>{{const n=document.querySelector('.n');let z=33;while(n&&document.querySelector('div').scrollWidth>960&&z>18)n.style.fontSize=--z+'px'}}</script>""", 'w': 1000, 'h': 84, 'clear': True, 'out': str(folder / f'sign_{k}.png')})
    return out


_lock = threading.Lock()


def _drawn(sb, tl):
    """draws the button, the logo and the sign of a series once -> (its moments, logo?, sign?, the folder of pictures). The same drawing is used again when the film is put together again."""
    want = wanted(); name, logo = channel(); at = asked(sb, tl); mark = logo if want['logo'] and sb.get('platform') != 'instagram' else None         # Instagram shows reels with a watermark to fewer people
    sign = sb.get('series') if (sb.get('series') or {}).get('part') else None
    if not at and not mark and not sign:
        return at, mark, sign, None
    F = Path('.'); pages = _pages(sb, len(at), F, name, logo) if at else []
    if mark:
        z = 84; src = base64.b64encode(mark.read_bytes()).decode()
        pages.append({'html': f'<style>*{{margin:0}}html,body{{background:transparent}}img{{display:block;width:{z - 8}px;height:{z - 8}px;margin:4px;border-radius:50%;box-shadow:0 0 0 2px rgba(255,255,255,.5),0 1px 5px rgba(0,0,0,.45)}}</style><img src="data:image/png;base64,{src}"><script>window.ready=()=>document.images[0].decode()</script>', 'w': z, 'h': z, 'clear': True, 'out': str(F / 'mark.png')})
    if sign:
        pages += _signs(sb, F)
    home = paths.CACHE / 'cta'; d = home / sha(pages, (paths.ENGINE / 'still.mjs').read_bytes())[:20]
    with _lock:
        if not (d / 'ok').exists():
            home.mkdir(parents=True, exist_ok=True)
            for x in sorted(home.glob('*/'), key=lambda x: x.stat().st_mtime)[:-7]:
                if time.time() - x.stat().st_mtime > 3600:                    # another film may be using it
                    shutil.rmtree(x, ignore_errors=True)
            shutil.rmtree(d, ignore_errors=True); d.mkdir(); job = d / 'cta.json'
            job.write_text(json.dumps({'kit': str(paths.KIT), 'chrome': chrome_path(), 'pages': [{**x, 'out': str(d / Path(x['out']).name)} for x in pages]}), encoding='utf-8')
            for again in (1, 0):                                  # on a very busy PC the browser may fail to start once
                try:
                    run(['node', str(paths.ENGINE / 'still.mjs'), str(job)], timeout=240); break
                except RuntimeError:
                    if not again:
                        raise
            job.unlink(missing_ok=True); (d / 'ok').touch()
        else:
            os.utime(d)
    return at, mark, sign, d


def prepare(sb, tl):
    """ahead of time, while the scenes render. A trouble is told by layers()."""
    with contextlib.suppress(Exception):
        _drawn(sb, tl)


def layers(sb, tl, files, folder: Path):
    """(more ffmpeg inputs, filter graph from [base] to [v]) for the final assembly, or ([], ''). Never stops a film: without the drawing it is finished plain."""
    w, h = (1920, 1080) if sb.get('wide') else (1080, 1920)
    try:
        at, mark, sign, folder = _drawn(sb, tl)
        if not folder:
            return [], ''
        rgb = 'format=rgba,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p'; ins, graph, last, k = [], [], 'base', 2
        if mark:                                              # Shorts: right of the area that holds writing, above the buttons of the app; films: the upper right corner
            x, y = (w - 84 - 30, 30) if sb.get('wide') else (w - 84 - 6, 236)
            ins += ['-i', folder / 'mark.png']; graph.append(f'[{k}:v]{rgb},colorchannelmixer=aa=.62[m];[{last}][m]overlay={x}:{y}[o{k}]'); last = f'o{k}'; k += 1
        if sign:                                              # the last card has its own row of parts
            end = next((t['start'] for s, t in zip(sb['shots'], tl['shots']) if (s.get('scene') or {}).get('type') == 'outro' and s['scene'].get('of')), tl['duration'] + 1); y = 24 if sb.get('wide') else 70
            for name_, a, b in (('big', 0, SIGN), ('small', SIGN, end)):
                ins += ['-i', folder / f'sign_{name_}.png']; graph.append(f"[{k}:v]{rgb}[s{k}];[{last}][s{k}]overlay=(W-w)/2:{y}:enable='gte(t,{a})*lt(t,{b:.3f})'[o{k}]"); last = f'o{k}'; k += 1
        for i, t in enumerate(at):
            spots = [(x, y, c) for x, y, c in ([(560, 420, 0), (560, 560, .004), (560, 260, .01), (90, 420, .008), (1030, 420, .008)] if sb.get('wide') else [(140, 640, .006), (140, 760, 0), (140, 880, .002), (140, 980, .008), (140, 520, .012)])]
            x, y = _quiet(files, tl, t, spots, (w, h)); log(f'like and {"follow" if sb.get("platform") else "subscribe"} at {t:.1f}s', 'audio')
            ins += ['-framerate', str(FPS), '-itsoffset', f'{t:.3f}', '-i', folder / f'ask{i}_%04d.png']; graph.append(f"[{k}:v]{rgb}[a{k}];[{last}][a{k}]overlay={x}:{y}:eof_action=pass[o{k}]"); last = f'o{k}'; k += 1
        return ins, ';'.join(graph)[:-len(f'[{last}]')] + '[v]'
    except Exception as e:
        log(f'the film is finished without logo and subscribe button ({str(e)[:160]})', 'audio', 'warn'); return [], ''
