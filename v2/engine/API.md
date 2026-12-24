# Shared Kit API (what a scene module may use)

Each shot is one call. `build` runs once, the returned `update(t, k)` draws ANY frame:
`t` = seconds since the shot started, `k` = t/duration (0..1).

```js
KIT.shot('s01', (K) => {
  const { world, chars, props, cam, fx, hud, mesh, d, ease, clamp, lerp, win, V } = K;
  world.lighting('golden'); world.street({ shops: ['BAKERY', 'BANK'] });
  const hero = chars.person('max', {}); hero.at(0, 0, -2);
  const loaf = props.make('bread', { held: true }); hero.hold(loaf, 'right');
  return (t, k) => { hero.pose('hold', t).talk(t, 'smile'); cam.frame(hero, { size: 'medium', angle: -15 }, k); };
});
```

## Hard rules
- PURE FUNCTION OF t. Set absolute values in update (`obj.position.x = -5 + t * 2`), never `+=`. No Math.random (random: in build only, `const r = K.rng; r()` gives 0..1; `K.rng` IS the generator, never `const r = K.rng()`), no Date, timers, fetch, DOM, window.
- Create objects in build, only move/show them in update. Never create meshes, lights or materials inside update.
- Units: a person is about 3.4 tall and faces +z (toward a camera at positive z). Ground is y=0.
- Keep the area between camera and subject empty. Subject near x=0. Never put walls or big objects at z greater than the subject.
- On-screen text must go through `hud.*` or `d.text` (they stay inside the safe zone). Captions of the narration are automatic: never draw the narration yourself.
- Do not put HUD text where the caption goes (caption_y of the shot, default lower-middle).

## K.world (3D sets; call lighting first)
- `lighting(name)`: day, golden, sunset, night, overcast, storm, indoor, studio, neon, dawn
- `street({shops:[...], width})`, `room(type, {text})` type: office, cafeteria, classroom, bedroom, vault, shop, kitchen, lab, hall (room spans x -11..11, z 8..-12; keep people at z -2..-7)
- `park()`, `city({water:true})`, `ocean({color})`, `terrain({amp, valley, trees}) -> {height(x,z)}`, `space()`, `planet({r,color,ring}) -> mesh (add with K.scene.add)` (for an Earth globe call `planet({r})` with no color: map projects get real continents; never build your own globe)
- `bridge({type:'arch'|'cable', span, deck, rise, color}) -> {deck, top, towers, foot, crown, archSpan}` (match the real structure: 'arch' is the default steel arch, 'cable' is cable-stayed; use foot/deck for height dimensions), `road({z, len, w})`, `ground(color)`, `studio({color})`, `plinth({label, w, d})`
- `house({w,h,color,sign})`, `building({w,h,d,label})`, `tree({scale})` -> object you add with K.scene.add; `stringLights(a,b)`, `lamp(color, intensity, dist, [x,y,z])`

## K.chars
- `person(id, look?)` -> P. Use cast ids from the storyboard so people look the same in every shot. look: {shirt, pants, hair:'spiky'|'swoop'|'bob'|'curly'|'long'|'bun'|'bald', hairColor, skin, glasses, mustache, beard, hat, jacket, star, backpack, tie, type:'block'|'smooth'|'lowpoly'|'voxel', child}
- `crowd(n, {center:[x,0,z], seed, spacing})` -> array with .pose(name,t) .face(f)
- P: `.at(x,z)` or `.at(x,y,z)`, `.turn(deg)`, `.faceTo(target)`, `.pose(name,t)`, `.face(name)`, `.talk(t, baseFace)`, `.walk(from,to,k,t,'walk'|'run'|'sneak')`, `.hold(obj,'left'|'right')`, `.root` (THREE.Group), `.head`
- poses: stand, idle, talk, walk, run, point, wave, cheer, shock, yell, think, shrug, sit, sneak, hold, binoculars, reach, cry, dance, fall, kneel
- faces: smile, happy, laugh, neutral, shock, surprised, scared, angry, sad, cry, think, smug

## K.props
`make(name, {pos:[x,y,z], ry, scale, color, text, label, held})` -> THREE.Group (already added to the scene unless held:true).
Names: car, truck, bus, train, bike, plane, jet, missile, ship, radar, tree, house, building, cloud, crane, desk, chair, table, bed, sign, banner, crate, box, barrel, vaultdoor, binoculars, clipboard, deed, bread, phone, hammer, megaphone, torch, sword, coin, coins, money, books, barchart, piechart, arrow, flag, pyramid, column, temple, agency.

## K.mesh (BUILD the story's own props from primitives: do this for anything not in the list)
`box(w,h,d,color,{r,metal,rough,emissive,opacity,basic})`, `cyl(rTop,rBottom,h,color)`, `sphere(r,color)`, `cone(r,h,color)`, `torus(r,tube,color)`, `capsule(r,len,color)`, `plane(w,h,color,{side:'double'})`, `tube([[x,y,z],...],radius,color)`, `line(points,color)`, `group(...kids)`, `put(obj,x,y,z,ryDeg)`.
Meshes are centred on their position. Add the finished group with `K.scene.add(g)`. `K.sign(text,{w,h,bg,color})` makes a crisp wrapped signboard.

## K.cam (call exactly one per frame in update)
- `frame(personOrPoint, {size:'xclose'|'close'|'medium'|'full'|'wide', angle:deg, elev, push, fov}, k)` — safest for characters
- `move({from, to, look, lookTo, fov, fovTo}, k, 'inOut'|'out'|'linear')`
- `orbit(center, {r, h, a0, a1, fov}, k)` (angles in degrees)
- `set(pos, look, fov)`, `shake(amount, t, startTime, duration)` (call after another cam call)

## K.fx (create in build; they animate themselves)
`particles('rain'|'snow'|'dust'|'confetti'|'sparks'|'embers'|'leaves', {center, area})`, `airflow({center, span, height, radius, color})`, `shockwave(pos, t0, {radius,color})`, `debris(pos, t0, {n,color})`, `smoke(pos)`, `ring(target, {radius,color})`, `glow(pos,color,size)`, `beams(origin,{n,len,dir})`, `curvedGround({radius}) -> {yAt(x)}`

## K.body (3D human anatomy; only for body / health topics)
`const body = K.body.make({pos, scale, solid})` or `K.body.stage()` (clinical studio + body). ~12 units tall, feet y=0, front +z. Organs: brain, eyes, lungs, heart, liver, stomach, kidneys, intestines, bladder, spine, ribs, vessels.
`body.glow(name,k,color)`, `.pulse(name,t,bpm)`, `.breathe(t,rate)`, `.spotlight(nameOrNames,k)` (dim the rest), `.tint(name,color,k)`, `.shell(k)`, `.scan(t)`, `.show([...])`, `.showAll()`, `.point(name,up)` -> Vector3 for hud.callout / cam.

## K.map (satellite relief, only when the storyboard has geo)
`const m = K.map.relief({highlight:['India'], lat, lon, span})`; `m.at(lat,lon) -> Vector3`, `m.pin(lat,lon)`, `m.arc([lat,lon],[lat,lon]).draw(k)`. The map plane is about 60 wide and 90 deep: camera height 30..70.

## K.hud (call in update; k is a 0..1 reveal, use win(t, startSeconds, fadeSeconds))
`title(text,{y,size,k})`, `stat(value,{unit,label,y,size,k})`, `counter(from,to,k,{unit,label,y})`, `callout(point3D, ['NAME','detail'], {side,k,t})`, `dimension(a3D,b3D,'182 m',{k})`, `route(['A','B'], progress, {y})`, `card({title,body,y,k})`, `plaque(text,{y,k})`, `badge(text,{x,y,k})`, `bars(values,labels,{k,y,suffix})`, `graph(values,{k,y,prefix,suffix})`, `pip({pos,look,fov},{y,w,h,k})`, `flash(alpha,color)`, `speedlines(t,alpha)`, `letterbox(h)`
Safe zone: x 100..980, y 220..1500. Never stack two HUD elements on the same y.

## K.d (2D styles only: full-frame 1080x1920 drawing)
`bg(c1,c2)`, `rect(x,y,w,h,fill,{r,stroke,lw})`, `circle(x,y,r,fill,o)`, `ellipse`, `line(points,color,lw,{k})`, `poly(points,fill,o)`, `text(str,x,y,{size,color,maxW,font,stroke})`, `camera(t,{k,zoomTo,from,to})`, `stick(x,y,{s,pose,face,color,t,flip,talk})` (feet at x,y; s=1 is ~580px tall), `cloud(x,y,s)`, `stars(t)`, `hills(y,color,amp)`, `city(y,color,seed)`, `planet(x,y,r,color,{ring})`, `paper(color)`, `cutout(x,y,w,h,{rot,color})`, `photo(K.shot.id,{k,zoomFrom,zoomTo,rect,filter})` (returns false if no image), `ctx` (raw CanvasRenderingContext2D).
2D poses: idle, walk, run, talk, point, wave, cheer, shock, yell, think, shrug, sit. 2D faces: smile, happy, laugh, shock, scared, angry, sad, think.

## Other
`K.shot` (storyboard entry), `K.index`, `K.total`, `K.dur`, `K.palette` {bg,bg2,ground,primary,accent,alert,ink,paper}, `K.words` [[word,start,end]], `K.when('word', fallbackSeconds)` -> time that word is spoken (sync actions to it!), `K.rng()`.
