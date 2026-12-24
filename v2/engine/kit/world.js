// Worlds. All sets keep the area in front of the subject (positive z) open so cameras never start inside a wall.
'use strict';
const LIGHTS = {
  day: ['#63b4f4', '#cfeaff', '#fff3df', 2.3, '#cfe8ff', '#b59c7a', 1.15], golden: ['#f5a45d', '#ffe0b0', '#ffc27d', 2.6, '#ffd9b0', '#8a6a55', .95],
  sunset: ['#7a663a', '#f29a6b', '#ff9a5c', 2.2, '#d3c9ad', '#4e4b46', .9], night: ['#16281f', '#3c6651', '#f0e4c3', 1.6, '#dacba2', '#384c42', 1.5],
  overcast: ['#8f9da6', '#c9d3d6', '#eef4f6', 1.25, '#dfe9ee', '#6d7566', 1.35], storm: ['#2b343d', '#6b7780', '#c4d2de', 1.0, '#93a4b2', '#2f342f', 1.05],
  indoor: ['#d9c7a8', '#f2e6cf', '#fff0d6', 1.5, '#fff4e0', '#a4886a', 1.35], studio: ['#0a0a0c', '#2b2b30', '#ffffff', 2.2, '#cfd6e6', '#22222a', .9],
  neon: ['#18130d', '#483b29', '#f49471', 1.3, '#71d6a4', '#211b13', 1.0], dawn: ['#93c2ab', '#ffd9c4', '#ffdcc0', 1.9, '#e8e3d6', '#7a6a60', 1.0],
};
function skyTexture(top, horizon) { return canvasTex(8, 512, (g) => { const gr = g.createLinearGradient(0, 0, 0, 512); gr.addColorStop(0, top); gr.addColorStop(.55, horizon); gr.addColorStop(1, horizon); g.fillStyle = gr; g.fillRect(0, 0, 8, 512); }); }
function lighting(name = 'day', o = {}) {
  const S = KIT.ctx.scene, key = LIGHTS[name] ? name : /night|dark/.test(name) ? 'night' : /sun|dusk|eve/.test(name) ? 'sunset' : /in|room|warm/.test(name) ? 'indoor' : 'day';
  const [top, hor, sunC, sunI, hemiSky, hemiGround, hemiI] = LIGHTS[key];
  S.background = skyTexture(o.top || top, o.horizon || hor);
  S.fog = o.fog === false ? null : new THREE.Fog(o.horizon || hor, o.near ?? (key === 'studio' ? 40 : 45), o.far ?? (key === 'overcast' || key === 'storm' ? 170 : 260));
  S.children.filter((c) => c.userData.kitLight).forEach((c) => S.remove(c));
  const hemi = new THREE.HemisphereLight(hemiSky, hemiGround, hemiI); const sun = new THREE.DirectionalLight(sunC, sunI);
  const pos = o.sunPos || (key === 'golden' || key === 'sunset' ? [-22, 14, 16] : [-14, 30, 18]); sun.position.set(...pos); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); const d = o.shadow || 30; Object.assign(sun.shadow.camera, { left: -d, right: d, top: d, bottom: -d, near: 1, far: 120 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .03;
  const fill = new THREE.DirectionalLight('#ffffff', key === 'night' ? .25 : .45); fill.position.set(10, 8, 20);
  for (const l of [hemi, sun, fill]) { l.userData.kitLight = true; S.add(l); }
  KIT.ctx.lit = true; KIT.ctx.night = key === 'night' || key === 'neon';
  return { sun, hemi };
}
function lamp(color = '#ffcc77', intensity = 14, dist = 14, pos = [0, 3, 0]) { const l = new THREE.PointLight(color, intensity, dist, 1.6); l.position.set(...pos); KIT.ctx.scene.add(l); return l; }
function ground(color = '#6fae4e', o = {}) { const map = o.map || noiseTex(color, o.dots || ['#ffffff', '#000000'], o.seed || 2, 900, 256, o.repeat || 30); const m = mesh(new THREE.PlaneGeometry(o.size || 500, o.size || 500), '#ffffff', { map, cast: false, rough: .95 }); m.rotation.x = -Math.PI / 2; m.position.y = o.y || 0; m.userData.floor = true; KIT.ctx.scene.add(m); return m; }
const add = (o) => { KIT.ctx.scene.add(o); return o; };
const winColor = () => KIT.ctx.night ? '#ffd98a' : '#8fc3e8';
function windowPane(w, h, frame = '#f4efe6', lit = false) { const g = M.group(M.box(w + .18, h + .18, .08, frame, { cast: false })); g.add(M.put(M.box(w, h, .06, winColor(), { emissive: lit ? '#ffc966' : null, glow: .9, rough: .2, cast: false }), 0, 0, .04)); g.add(M.put(M.box(.06, h, .03, frame), 0, 0, .09), M.put(M.box(w, .06, .03, frame), 0, 0, .09)); return g; }
function awning(w, c1 = '#d8342c', c2 = '#fff3e0') { const g = new THREE.Group(), n = Math.max(4, Math.round(w / .5)); for (let i = 0; i < n; i++) { const s = M.box(w / n, .1, 1.5, i % 2 ? c2 : c1, { r: 0 }); s.position.set(-w / 2 + (i + .5) * w / n, 0, .7); s.rotation.x = .38; g.add(s); const f = M.cyl(w / n / 2, w / n / 2, .08, i % 2 ? c2 : c1, { seg: 16 }); f.rotation.x = Math.PI / 2; f.position.set(s.position.x, -.3, 1.38); g.add(f); } return g; }
function stringLights(from, to, n = 12, sag = .9) { const a = v3(from), b = v3(to), pts = []; for (let i = 0; i <= 16; i++) { const k = i / 16; const p = a.clone().lerp(b, k); p.y -= Math.sin(k * Math.PI) * sag; pts.push(p); } const g = M.group(M.tube(pts, .025, '#2b2b2b', { seg: 32, radial: 4, cast: false })); for (let i = 1; i < n; i++) { const k = i / n, p = a.clone().lerp(b, k); p.y -= Math.sin(k * Math.PI) * sag + .16; const bulb = M.sphere(.13, '#ffe4a0', { basic: true, seg: 8, cast: false }); bulb.position.copy(p); g.add(bulb); } return add(g); }

function house(o = {}) {
  const R = rng(o.seed || 4), w = o.w || 6, h = o.h || 7 + R() * 4, d = o.d || 5, wall = o.color || ['#f2dcb6', '#e9c7a3', '#d9e2e8', '#f0b9a0', '#cfe0c3'][Math.floor(R() * 5)], roof = o.roof || ['#a8432f', '#6e634a', '#4c6d5d', '#8a3b2e'][Math.floor(R() * 4)];
  const g = new THREE.Group(); g.add(M.put(M.box(w, h, d, wall, { r: .1 }), 0, h / 2, 0));
  const sh = new THREE.Shape(); sh.moveTo(-w / 2 - .35, 0); sh.lineTo(0, w * .34); sh.lineTo(w / 2 + .35, 0); const r = mesh(new THREE.ExtrudeGeometry(sh, { depth: d + .5, bevelEnabled: false }), roof); r.position.set(0, h, -d / 2 - .25); g.add(r);
  if (o.timber !== false && R() > .45) for (const x of [-w / 2 + .12, -w / 6, w / 6, w / 2 - .12]) g.add(M.put(M.box(.18, h * .55, .08, '#6a4330'), x, h * .72, d / 2 + .03));
  for (let fl = 1; fl * 2.6 + 1 < h; fl++) for (let c = -1; c <= 1; c += 2) { g.add(M.put(windowPane(1.1, 1.35, '#f4efe6', KIT.ctx.night && R() > .3), c * w * .23, fl * 2.6 + 1.1, d / 2 + .05)); if (R() > .5) { g.add(M.put(M.box(1.4, .26, .34, '#7a4a30'), c * w * .23, fl * 2.6 + .28, d / 2 + .2)); for (let i = 0; i < 4; i++) g.add(M.put(M.sphere(.15, ['#ff745c', '#ffd23f', '#ff8c42'][i % 3], { seg: 8 }), c * w * .23 - .45 + i * .3, fl * 2.6 + .52, d / 2 + .24)); } }
  g.add(M.put(M.box(1.5, 2.7, .14, '#6e4a36'), -w * .2, 1.35, d / 2 + .05), M.put(M.sphere(.09, '#e8b84a'), -w * .2 + .48, 1.3, d / 2 + .16));
  g.add(M.put(windowPane(w * .34, 1.7, '#5b4636', KIT.ctx.night), w * .22, 1.7, d / 2 + .05));
  if (o.awning !== false) g.add(M.put(awning(w * .8, ['#d8342c', '#1f8a5b', '#e8a31c', '#2a6fb0'][Math.floor(R() * 4)]), 0, 3.15, d / 2));
  if (o.sign) g.add(M.put(sign(o.sign, { w: w * .66, h: .9 }), 0, 4.05, d / 2 + .1));
  return g;
}
// cobblestone lane along -z with houses on both sides, awnings, string lights and lamps
function street(o = {}) {
  const R = rng(o.seed || 11), half = o.width ? o.width / 2 : 6;
  ground('#63a046', { seed: 4 }); const road = mesh(new THREE.PlaneGeometry(half * 2, 120), '#ffffff', { map: cobbleTex(o.seed || 5, 5), cast: false, rough: .9 }); road.material.map.repeat.set(2, 20); road.material.map.anisotropy = 8; road.rotation.x = -Math.PI / 2; road.position.set(0, .03, -36); add(road);
  const names = o.shops || ['BAKERY', 'CAFE', 'BOOKS', 'TOYS', 'MARKET', 'BARBER', 'PHARMACY'];
  for (let i = 0; i < 9; i++) for (const s of [-1, 1]) { const w = 5.6, z = 8 - i * 6 - (s > 0 ? 2 : 0); const h = house({ seed: i * 7 + s + 20, w, d: 4.6, h: 7.2 + R() * 4, sign: R() > .45 ? names[(i * 2 + (s > 0)) % names.length] : null }); h.position.set(s * (half + 2.3), 0, z - 4); h.rotation.y = -s * Math.PI / 2; add(h); }
  for (let i = 0; i < 6; i++) stringLights([-half, 6.6, -4 - i * 9], [half, 6.6, -8 - i * 9]);
  for (let i = 0; i < 6; i++) for (const s of [-1, 1]) { const z = -2 - i * 9; add(M.put(M.cyl(.09, .14, 4.2, '#2f3138'), s * (half - .5), 2.1, z)); add(M.put(M.box(.5, .6, .5, '#ffdd99', { basic: KIT.ctx.night }), s * (half - .5), 4.45, z)); add(M.put(M.cone(.42, .35, '#2f3138', { seg: 4 }), s * (half - .5), 4.93, z)); }
  if (KIT.ctx.night) for (let i = 0; i < 3; i++) lamp('#ffbb66', 30, 16, [(i % 2 ? 1 : -1) * 3, 4.5, -3 - i * 9]);
  if (o.backdrop !== false) add(M.put(house({ seed: 99, w: 14, h: 15, d: 4, awning: false }), 0, 0, -68));
}
// open-front interior: floor, back wall, two side walls; furniture by type
function room(type = 'office', o = {}) {
  const W = o.w || 24, D = o.d || 22, H = o.h || 11, R = rng(o.seed || 6);
  const themes = { office: ['#c9b08a', '#dfe4e8'], cafeteria: ['#e3d3b4', '#efe3cc'], classroom: ['#c59a6b', '#e9ecd8'], bedroom: ['#b98a62', '#c9d6ee'], vault: ['#9ea2a8', '#c8cbd0'], shop: ['#b4825a', '#f2e2c4'], lab: ['#cfd6da', '#e4eef2'], hall: ['#b9433d', '#e8d6b4'], kitchen: ['#d9c6a0', '#f4ead2'] };
  const [fc, wc] = themes[type] || themes.office;
  const tiles = canvasTex(256, 256, (g) => { g.fillStyle = fc; g.fillRect(0, 0, 256, 256); g.strokeStyle = 'rgba(0,0,0,.18)'; g.lineWidth = 3; for (let i = 0; i <= 256; i += 128) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 256); g.moveTo(0, i); g.lineTo(256, i); g.stroke(); } }); tiles.wrapS = tiles.wrapT = THREE.RepeatWrapping; tiles.repeat.set(10, 10);
  ground('#777777', { map: tiles, size: 120 });
  add(M.put(M.box(W, H, .5, o.wall || wc), 0, H / 2, -D * .6)); for (const s of [-1, 1]) add(M.put(M.box(.5, H, D, o.wall || wc), s * W / 2, H / 2, -D * .6 + D / 2));
  add(M.put(M.box(W, .5, .12, '#7b6650'), 0, .25, -D * .6 + .3));
  const bz = -D * .6 + .35, desk = (x, z, ry = 0) => { const g = M.group(M.put(M.box(2.6, .14, 1.3, '#b9834f'), 0, 1.45, 0)); for (const lx of [-1.15, 1.15]) for (const lz of [-.5, .5]) g.add(M.put(M.box(.12, 1.42, .12, '#5d5f66'), lx, .72, lz)); return add(M.put(g, x, 0, z, ry)); };
  const chair = (x, z, c, ry = 0) => add(M.put(M.group(M.put(M.box(1, .14, 1, c), 0, .9, 0), M.put(M.box(1, 1.1, .14, c), 0, 1.5, .45), ...[-.4, .4].flatMap((a) => [-.4, .4].map((b) => M.put(M.box(.1, .86, .1, '#50525a'), a, .43, b)))), x, 0, z, ry));
  const fan = (x, z) => { add(M.put(M.cyl(.05, .05, 1.4, '#3b3d44'), x, H - .7, z)); for (let i = 0; i < 4; i++) add(M.put(M.box(1.9, .06, .42, '#6e4c36'), x + Math.cos(i * Math.PI / 2) * .95, H - 1.4, z + Math.sin(i * Math.PI / 2) * .95, -i * 90)); };
  const pendant = (x, z) => { add(M.put(M.cyl(.02, .02, 2, '#222222', { cast: false }), x, H - 1, z)); add(M.put(M.cone(.55, .5, '#d8742c'), x, H - 2.1, z)); add(M.put(M.sphere(.18, '#fff0c0', { basic: true }), x, H - 2.35, z)); };
  const bunting = (z) => { const cs = ['#e8453c', '#ffd23f', '#57b888', '#22a86b', '#f2c25a']; for (let i = 0; i < 26; i++) { const t = M.cone(.28, .55, cs[i % 5], { seg: 3, cast: false }); t.rotation.x = Math.PI; add(M.put(t, -W / 2 + .8 + i * (W - 1.6) / 25, H - 2.6 - Math.sin(i / 25 * Math.PI) * .5, z)); } };
  if (type === 'classroom') { add(M.put(M.box(11, 4.2, .2, '#1f5a43'), 0, 4.6, bz)); add(M.put(sign(o.text || "TODAY'S LESSON", { w: 8, h: 1.2, bg: '#1f5a43', color: '#f4f4e8', edge: '#8a5a34' }), 0, 5.6, bz + .25)); for (const x of [-6, 0, 6]) for (const z of [-6, -10]) { desk(x, z); chair(x, z + 1.5, '#2f7be0'); } }
  else if (type === 'cafeteria') { for (const x of [-7, 0, 7]) for (let z = -5; z > -13; z -= 3.6) { desk(x, z); chair(x - .7, z + 1.3, '#c98a4b'); chair(x + .7, z - 1.3, '#c98a4b', 180); } add(M.put(M.box(W * .8, 4.4, .1, '#8fc3e8', { emissive: '#6fa8d8', glow: .35 }), 0, 5.4, bz)); for (let i = -4; i <= 4; i++) add(M.put(M.box(.14, 4.4, .14, '#4a4e57'), i * 2.2, 5.4, bz + .1)); for (const x of [-7, 0, 7]) { pendant(x, -6); } fan(-4, -10); fan(5, -11); bunting(-9); }
  else if (type === 'office') { desk(-6, -7, 8); desk(6, -9, -8); chair(-6, -5.6, '#3a4a6b'); chair(6, -7.6, '#3a4a6b'); for (const x of [-7, 0, 7]) add(M.put(windowPane(3.4, 3.2), x, 5.6, bz)); for (let i = 0; i < 4; i++) add(M.put(M.box(1.6, 4, 1.1, '#8b9096'), -10 + i * 1.7, 2, -D * .6 + 1)); }
  else if (type === 'bedroom') { add(M.put(M.box(5.4, 1.1, 7, '#e06e5a', { r: .3 }), -7, .9, -8)); add(M.put(M.box(5.4, .9, 1.6, '#ffffff', { r: .4 }), -7, 1.7, -11)); add(M.put(windowPane(5, 3.6), 3, 5.2, bz)); add(M.put(M.box(3, 6.4, 1.2, '#8a5a3a'), 8.5, 3.2, -D * .6 + 1)); add(M.put(M.cyl(3, 3, .08, '#60b68b'), 2, .05, -6)); }
  else if (type === 'vault') { const ring = mesh(new THREE.TorusGeometry(3.4, .55, 16, 56), '#6c7078', { metal: .7, rough: .35 }); add(M.put(ring, 0, 4.2, bz + .3)); add(M.put(mesh(new THREE.CylinderGeometry(3.1, 3.1, .4, 48), '#8b9099', { metal: .6, rough: .35 }), 0, 4.2, bz + .1)).rotation.x = Math.PI / 2; for (let i = 0; i < 3; i++) { const s = M.box(3.6, .24, .24, '#c23a30'); s.rotation.z = i * Math.PI / 3; add(M.put(s, 0, 4.2, bz + .65)); } for (let i = -9; i <= 9; i++) { const s = M.box(.55, 1.6, .1, i % 2 ? '#1c1c1f' : '#ffcc00', { r: 0 }); s.rotation.z = -.6; add(M.put(s, i * .62, .9, bz + .2)); } add(M.put(sign(o.text || 'DO NOT OPEN', { w: 7, h: 1.6 }), 0, 8.9, bz + .3)); }
  else if (type === 'shop' || type === 'kitchen') { add(M.put(M.box(10, 1.7, 1.6, '#9c6b45'), 0, .85, -7)); add(M.put(M.box(10.4, .18, 1.9, '#e9dcc3'), 0, 1.78, -7)); for (let row = 0; row < 3; row++) { add(M.put(M.box(W * .8, .18, 1, '#8a5a3a'), 0, 3.2 + row * 1.8, bz + .5)); for (let i = 0; i < 22; i++) { const c = ['#d9933d', '#c8553d', '#5b8c5a', '#e8c15a', '#b09a6a'][Math.floor(R() * 5)]; add(M.put(R() > .5 ? M.cyl(.28, .28, .8, c) : M.box(.6, .55 + R() * .4, .5, c), -W * .38 + i * W * .036, 3.7 + row * 1.8, bz + .6)); } } add(M.put(sign(o.text || (type === 'shop' ? 'FRESH TODAY' : 'KITCHEN'), { w: 6, h: 1.2 }), 0, 8.8, bz + .3)); }
  else if (type === 'lab') { for (const x of [-6, 6]) { desk(x, -8); for (let i = 0; i < 4; i++) add(M.put(M.cyl(.18, .32, .8, ['#4fe3c1', '#f38e69', '#ffd23f', '#8ddeb6'][i], { opacity: .85 }), x - .9 + i * .6, 1.95, -8)); } add(M.put(M.box(9, 4.4, .2, '#16201b'), 0, 5.2, bz)); add(M.put(sign(o.text || 'ANALYSIS', { w: 8, h: 3.6, bg: '#15221c', color: '#4fe3c1', border: '#4fe3c1', edge: '#222833' }), 0, 5.2, bz + .25)); }
  else if (type === 'hall') { for (let i = 0; i < 16; i++) add(M.put(M.box(4, .3, .9, '#b4302b'), 0, i * .28 + .15, -6 - i * .85)); for (const y of [4.4, 8]) { add(M.put(M.box(W, .35, 2.4, '#d8c9a8'), 0, y, bz + 1.2)); for (let i = 0; i < 24; i++) add(M.put(M.box(.12, 1, .12, '#2f8f86'), -W / 2 + .5 + i * W / 23.5, y + .65, bz + 2.3)); for (let i = 0; i < 7; i++) add(M.put(M.box(1.6, 2.4, .1, ['#e8453c', '#57b888', '#f2b01e', '#22a86b'][i % 4]), -9 + i * 3, y - 1.6, bz + .1)); } bunting(-8); for (const x of [-6, 6]) pendant(x, -5); }
  KIT.ctx.bounds = { x: W / 2 - 1, zBack: -D * .6 + 1, yMax: H - .6 };
}
function tree(o = {}) { const R = rng(o.seed || 2), s = o.scale || 1, g = M.group(M.put(M.cyl(.22, .34, 2.2, '#7a5236'), 0, 1.1, 0)); const c = o.color || ['#3f8f3a', '#55a83e', '#2f7d45'][Math.floor(R() * 3)]; for (let i = 0; i < 4; i++) g.add(M.put(M.sphere(1.05 - i * .1, c, { seg: 12 }), (R() - .5) * 1.1, 2.6 + i * .42, (R() - .5) * 1.1)); g.scale.setScalar(s); return g; }
function forestPatch(n, area, o = {}) { const R = rng(o.seed || 7), geo = new THREE.IcosahedronGeometry(1, 1), inst = new THREE.InstancedMesh(geo, mat(o.color || '#3f7f35', { rough: .95 }), n), d = new THREE.Object3D(), col = new THREE.Color();
  for (let i = 0; i < n; i++) { const x = area[0] + R() * (area[1] - area[0]), z = area[2] + R() * (area[3] - area[2]), s = (o.size || 1.3) * (.6 + R() * .8); d.position.set(x, (o.height ? o.height(x, z) : 0) + s * .75, z); d.scale.set(s, s * (.9 + R() * .5), s); d.updateMatrix(); inst.setMatrixAt(i, d.matrix); inst.setColorAt(i, col.setHSL(.26 + R() * .07, .5, .7 + R() * .3)); }
  inst.castShadow = inst.receiveShadow = true; return add(inst); }
function park(o = {}) { ground('#6cae47', { seed: 8 }); const path = mesh(new THREE.PlaneGeometry(5, 90), '#d9c49a', { cast: false }); path.rotation.x = -Math.PI / 2; path.position.set(0, .02, -30); add(path); const R = rng(o.seed || 12);
  for (let i = 0; i < 34; i++) { const s = i % 2 ? 1 : -1; add(M.put(tree({ seed: i, scale: 1 + R() * .7 }), s * (7 + R() * 16), 0, 4 - R() * 55)); }
  for (const [x, z] of [[-4.2, -6], [4.2, -14]]) add(M.put(M.group(M.put(M.box(3, .18, .9, '#9a6234'), 0, .9, 0), M.put(M.box(3, .8, .14, '#9a6234'), 0, 1.5, -.42), M.put(M.box(.14, .9, .8, '#333333'), -1.3, .45, 0), M.put(M.box(.14, .9, .8, '#333333'), 1.3, .45, 0)), x, 0, z, x < 0 ? 60 : -60));
  for (let i = 0; i < 90; i++) add(M.put(M.sphere(.14, ['#f49a7a', '#ffd23f', '#ffffff'][i % 3], { seg: 6, cast: false }), (R() > .5 ? 1 : -1) * (3 + R() * 9), .14, 3 - R() * 30)); }
function building(o = {}) { const w = o.w || 6, h = o.h || 16, d = o.d || 6, R = rng(o.seed || 3), c = o.color || ['#b9c4d4', '#d8c3a5', '#9fb3c8', '#c9a99a', '#dfe3ea'][Math.floor(R() * 5)];
  const tex = canvasTex(256, 512, (g) => { g.fillStyle = c; g.fillRect(0, 0, 256, 512); for (let y = 16; y < 500; y += 34) for (let x = 14; x < 240; x += 34) { g.fillStyle = R() < (KIT.ctx.night ? .45 : .12) ? '#ffd98a' : KIT.ctx.night ? '#27362f' : '#7fa893'; g.fillRect(x, y, 22, 22); } });
  const g = M.group(M.put(mesh(new THREE.BoxGeometry(w, h, d), '#ffffff', { map: tex }), 0, h / 2, 0), M.put(M.box(w * .5, .9, d * .5, '#8a8f99'), 0, h + .45, 0)); if (o.label) g.add(M.put(sign(o.label, { w: w * .9, h: w * .28 }), 0, h * .8, d / 2 + .12)); return g; }
function city(o = {}) { const R = rng(o.seed || 21); ground(o.water ? '#3a78b0' : '#8d9096', { seed: 9, dots: o.water ? ['#4a88bc', '#316a9e'] : ['#989ba1', '#83868c'] }); for (let i = 0; i < (o.count || 46); i++) { const x = (R() - .5) * 110, z = -(o.near || 22) - R() * 70; const b = building({ seed: i + 40, w: 4 + R() * 5, d: 5, h: 8 + R() * R() * 30 }); b.position.set(x, 0, z); add(b); } if (o.water) ocean({ y: .25, z0: -18, z1: 30 }); }
function ocean(o = {}) { const geo = new THREE.PlaneGeometry(o.size || 500, o.size || 500, 120, 120); geo.rotateX(-Math.PI / 2); const m = mesh(geo, o.color || '#1f6f9e', { rough: .25, metal: .25, cast: false }); m.position.y = o.y || 0; if (o.z0 != null) { m.scale.z = (o.z1 - o.z0) / (o.size || 500); m.position.z = (o.z0 + o.z1) / 2; }
  const base = geo.attributes.position.array.slice(); m.userData.floor = true; m.userData.tick = (t) => { const p = geo.attributes.position; for (let i = 0; i < p.count; i++) { const x = base[i * 3], z = base[i * 3 + 2]; p.setY(i, Math.sin(x * .25 + t * 1.6) * .18 + Math.sin(z * .4 + t * 1.1) * .14); } p.needsUpdate = true; geo.computeVertexNormals(); }; m.userData.tick(0); return add(m); }
const heightAt = (x, z, amp = 6, seed = 1) => amp * (Math.sin(x * .061 + seed) * Math.cos(z * .047 + seed * 2) * .6 + Math.sin(x * .17 + z * .13 + seed) * .25 + Math.sin(x * .03 - z * .02) * .5);
function terrain(o = {}) { const amp = o.amp ?? 7, seed = o.seed || 1, size = o.size || 320, valley = o.valley || 0;
  const H = (x, z) => heightAt(x, z, amp, seed) - (valley ? valley * Math.exp(-((x - Math.sin(z * .05) * 6) ** 2) / 220) : 0);
  const geo = new THREE.PlaneGeometry(size, size, 160, 160); geo.rotateX(-Math.PI / 2); const p = geo.attributes.position, col = [], R = rng(seed + 3), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), y = H(x, z); p.setY(i, y); c.set(y > amp * .75 ? '#9b8f76' : y < -valley * .72 && valley ? '#4f9bb5' : '#62903f').offsetHSL(0, 0, (R() - .5) * .07); col.push(c.r, c.g, c.b); }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .95 })); m.receiveShadow = true; m.userData.floor = true; add(m);
  if (o.trees !== 0) forestPatch(o.trees || 1800, [-size * .32, size * .32, -size * .4, size * .12], { seed, size: o.treeSize || 1.25, height: (x, z) => { const y = H(x, z); return valley && y < -valley * .7 ? y - 50 : y; } });
  return { height: H }; }
function studio(o = {}) { lighting('studio', { top: o.top || '#050507', horizon: o.color || '#242429', fog: false }); const f = mesh(new THREE.CircleGeometry(80, 64), o.floor || '#1b1b20', { rough: .5, metal: .2, cast: false }); f.rotation.x = -Math.PI / 2; f.userData.floor = true; add(f); }
function space(o = {}) { const S = KIT.ctx.scene; lighting('night', { fog: false }); S.background = new THREE.Color(o.color || '#03040b'); const R = rng(o.seed || 5), pts = []; for (let i = 0; i < 2600; i++) { const a = R() * Math.PI * 2, b = Math.acos(2 * R() - 1), r = 220; pts.push(r * Math.sin(b) * Math.cos(a), r * Math.cos(b), r * Math.sin(b) * Math.sin(a)); } const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); add(new THREE.Points(geo, new THREE.PointsMaterial({ color: '#ffffff', size: 1.6, sizeAttenuation: false }))); }
function planet(o = {}) { const base = o.color || '#3f8fd0', tex = canvasTex(1024, 512, (g) => { const earth = KIT.data.images.__world; if (earth && !o.color && !o.patches) { g.drawImage(earth, 0, 0, 1024, 512); return; } g.fillStyle = base; g.fillRect(0, 0, 1024, 512); const R = rng(o.seed || 3); for (let i = 0; i < 260; i++) { g.fillStyle = (o.patches || ['#4fa84a', '#3d8a3a', '#c9b37a'])[i % (o.patches || [1, 2, 3]).length]; g.globalAlpha = .85; const x = R() * 1024, y = 60 + R() * 390; g.beginPath(); g.ellipse(x, y, 8 + R() * 46, 6 + R() * 26, R() * 3, 0, 7); g.fill(); } }); const m = mesh(new THREE.SphereGeometry(o.r || 4, 56, 40), '#ffffff', { map: tex, rough: .8, cast: false }); if (o.ring) { const r = M.torus((o.r || 4) * 1.7, (o.r || 4) * .08, o.ring === true ? '#c9b48a' : o.ring); r.rotation.x = Math.PI / 2.4; m.add(r); } return m; }
// turntable plinth for isometric diorama shots
function plinth(o = {}) { const w = o.w || 14, d = o.d || 11, g = new THREE.Group(); g.add(M.put(M.box(w + .6, 3, d + .6, '#17171c', { r: .2 }), 0, -1.75, 0)); g.add(M.put(M.box(w + .64, .16, d + .64, '#e8c84a', { r: 0 }), 0, -.34, 0)); g.add(M.put(M.box(w, .5, d, o.top || '#8d9096', { r: .1 }), 0, -.25, 0)); if (o.label) g.add(M.put(sign(o.label, { w: w * .7, h: 1.5, bg: '#17171c', color: '#f4f1e6', border: '#e8c84a', edge: '#17171c', font: 'Poppins' }), 0, -1.85, d / 2 + .42)); return add(g); }
// bridge over a gorge along x; deck top at y = deck. type: 'arch' (default, steel arch) | 'cable' (cable-stayed)
function bridge(o = {}) { const span = o.span || 70, deck = o.deck ?? 12, tower = o.tower || 17, c = o.color || '#dfe3e6', g = new THREE.Group(), type = o.type || 'arch';
  g.add(M.put(M.box(span, .7, 4, '#6f767c'), 0, deck - .35, 0)); g.add(M.put(M.box(span, .08, .15, '#ffd23f', { r: 0 }), 0, deck + .02, 0));
  for (const s of [-1, 1]) { g.add(M.put(M.box(span, .5, .18, c), 0, deck + .3, s * 2)); }
  const rise = o.rise || 15, half = (o.archSpan || span * .7) / 2, foot = deck - 1.3 - rise, archY = (x) => foot + rise * (1 - (x / half) ** 2);
  let towers = [];
  if (type === 'arch') {
    const steel = o.towerColor || '#8d99a6';
    for (const z of [-1.7, 1.7]) {
      for (const [lift, r] of [[0, .42], [-1.5, .28]]) g.add(mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(Array.from({ length: 25 }, (_, i) => { const x = -half + i * half / 12; return new THREE.Vector3(x, archY(x) + lift * (.5 + .5 * Math.abs(x / half)), z); })), 96, r, 8), steel));
      for (let i = -11; i <= 11; i++) { const x = i * half / 12, x2 = (i + 1) * half / 12; g.add(M.line([[x, archY(x), z], [x2, archY(x2) - 1.3, z]], '#c9d2dc', .9)); }
      for (let i = -6; i <= 6; i++) { const x = i * half / 6.4, y = archY(x), h = deck - .7 - y; if (h > .5) g.add(M.put(M.box(.34, h, .34, c, { r: 0 }), x, y + h / 2, z)); }
    }
    for (let i = -10; i <= 10; i += 2) { const x = i * half / 12; g.add(M.put(M.box(.22, .22, 3.4, steel, { r: 0 }), x, archY(x), 0)); }
    for (const s of [-1, 1]) g.add(M.put(M.box(3.4, 9, 6, '#7d776b'), s * (half + .6), foot - 3.5, 0));
  } else {
    towers = o.towers || [-span * .25, span * .25];
    for (const x of towers) { for (const s of [-1, 1]) g.add(M.put(M.box(.8, deck + tower + 10, .8, o.towerColor || c), x, (deck + tower - 10) / 2, s * 2.3)); g.add(M.put(M.box(1, .6, 5.4, o.towerColor || c), x, deck + tower * .8, 0));
      for (let i = 1; i <= 9; i++) for (const dir of [-1, 1]) for (const s of [-1, 1]) g.add(M.line([[x, deck + tower * (.45 + i * .06), s * 2.3], [x + dir * i * span * .024, deck + .3, s * 2]], '#ffffff', .85)); }
  }
  add(g); return { group: g, deck, top: type === 'arch' ? deck : deck + tower, towers, foot, crown: foot + rise, archSpan: half * 2 }; }
function road(o = {}) { const z = o.z || 0, len = o.len || 160, w = o.w || 7; add(M.put(M.box(len, .12, w, '#3d4046', { r: 0 }), 0, .05, z)); for (let x = -len / 2; x < len / 2; x += 4) add(M.put(M.box(2, .03, .18, '#f4f4f4', { r: 0 }), x, .13, z)); for (const s of [-1, 1]) add(M.put(M.box(len, .03, .2, '#ffd23f', { r: 0 }), 0, .13, z + s * (w / 2 - .4))); }
KIT.world = { lighting, lamp, ground, street, room, park, forestPatch, tree, house, building, city, ocean, terrain, studio, space, planet, plinth, bridge, road, stringLights, awning, window: windowPane };
