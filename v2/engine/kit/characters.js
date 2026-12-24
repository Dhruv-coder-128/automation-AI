// People with joints, faces, outfits, poses and hand slots. types: block | smooth | lowpoly | voxel
'use strict';
const SKINS = ['#ffd2a6', '#f1b98a', '#d99a6c', '#b4764c', '#8a5536', '#ffcf7d'];
const HAIRS = ['#2b1c17', '#5a3420', '#a0521f', '#d99a2b', '#17151a', '#8c8c94'];
const SHIRTS = ['#5ed097', '#e8453c', '#22a86b', '#f2c25a', '#ff7a2d', '#3a9c6b', '#e86b3e', '#f2b01e', '#465a50', '#2f8f5b'];

function faceTexture(name, look) {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const g = c.getContext('2d'), ink = '#241714';
  const eye = (x, y, o) => {
    if (o === 'closed') { g.strokeStyle = ink; g.lineWidth = 9; g.beginPath(); g.arc(x, y + 8, 20, Math.PI * 1.15, Math.PI * 1.85); g.stroke(); return; }
    const r = o === 'wide' ? 29 : o === 'narrow' ? 19 : 23;
    g.fillStyle = '#fff'; g.beginPath(); g.ellipse(x, y, r, o === 'narrow' ? r * .55 : r * 1.12, 0, 0, 7); g.fill(); g.lineWidth = 5; g.strokeStyle = ink; g.stroke();
    g.fillStyle = ink; g.beginPath(); g.arc(x, y + (o === 'wide' ? 0 : 3), o === 'wide' ? 9 : 13, 0, 7); g.fill(); g.fillStyle = '#fff'; g.beginPath(); g.arc(x + 4, y - 3, 4, 0, 7); g.fill();
  };
  const brow = (x, dy, tilt) => { g.strokeStyle = look.hairColor; g.lineWidth = 11; g.lineCap = 'round'; g.beginPath(); g.moveTo(x - 22, 62 + dy + tilt); g.lineTo(x + 22, 62 + dy - tilt); g.stroke(); };
  const E = { happy: ['open', -4, 0], smile: ['open', 0, 0], neutral: ['open', 2, 0], shock: ['wide', -20, 0], scared: ['wide', -12, 8], angry: ['narrow', 14, -12], sad: ['open', 0, 11], think: ['open', -6, -7], laugh: ['closed', -8, 0], smug: ['narrow', -2, -8], cry: ['closed', -2, 12], talk: ['open', 0, 0], surprised: ['wide', -16, 0] }[name] || ['open', 0, 0];
  eye(82, 108, E[0]); eye(174, 108, E[0]); brow(82, E[1], name === 'think' ? -E[2] : E[2]); brow(174, name === 'think' ? E[1] - 10 : E[1], -E[2]);
  g.fillStyle = ink; g.strokeStyle = ink; g.lineWidth = 9; g.lineCap = 'round';
  const mouth = (fn) => { g.beginPath(); fn(); };
  if (['shock', 'surprised', 'scared'].includes(name)) { mouth(() => g.ellipse(128, 188, 24, 32, 0, 0, 7)); g.fill(); g.fillStyle = '#e06c57'; g.beginPath(); g.ellipse(128, 205, 15, 10, 0, 0, 7); g.fill(); }
  else if (['happy', 'laugh'].includes(name)) { mouth(() => g.arc(128, 168, 40, 0, Math.PI)); g.closePath(); g.fill(); g.fillStyle = '#fff'; g.fillRect(96, 169, 64, 11); }
  else if (name === 'talk') { mouth(() => g.ellipse(128, 184, 24, 17, 0, 0, 7)); g.fill(); }
  else if (name === 'angry') { mouth(() => g.roundRect(96, 172, 64, 28, 8)); g.fill(); g.fillStyle = '#fff'; g.fillRect(100, 176, 56, 9); }
  else if (['sad', 'cry'].includes(name)) { mouth(() => g.arc(128, 208, 30, Math.PI * 1.15, Math.PI * 1.85)); g.stroke(); }
  else if (name === 'smug') { mouth(() => { g.moveTo(100, 184); g.quadraticCurveTo(140, 196, 164, 168); }); g.stroke(); }
  else if (name === 'think' || name === 'neutral') { mouth(() => { g.moveTo(104, 186); g.lineTo(152, 182); }); g.stroke(); }
  else { mouth(() => g.arc(128, 162, 36, Math.PI * .15, Math.PI * .85)); g.stroke(); }
  if (name === 'cry') { g.fillStyle = '#5ec8ff'; [[70, 150], [186, 156]].forEach(([x, y]) => { g.beginPath(); g.ellipse(x, y, 9, 17, 0, 0, 7); g.fill(); }); }
  if (look.blush || ['happy', 'laugh'].includes(name)) { g.fillStyle = 'rgba(235,90,90,.3)'; [[52, 158], [204, 158]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 17, 0, 7); g.fill(); }); }
  if (look.mustache) { g.strokeStyle = look.hairColor; g.lineWidth = 13; g.beginPath(); g.moveTo(84, 168); g.quadraticCurveTo(108, 148, 128, 160); g.quadraticCurveTo(148, 148, 172, 168); g.stroke(); }
  if (look.glasses) { g.strokeStyle = '#22222c'; g.lineWidth = 8; [[82, 108], [174, 108]].forEach(([x, y]) => { g.beginPath(); g.roundRect(x - 36, y - 31, 72, 62, 18); g.stroke(); }); g.beginPath(); g.moveTo(118, 100); g.lineTo(138, 100); g.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

const POSES = {   // [lShoulder x,z, rShoulder x,z, lElbow, rElbow, lHip, rHip, lKnee, rKnee, torso lean, head x, head y, bob]
  stand: () => ({ ls: [0, .09], rs: [0, -.09], le: -.08, re: -.08 }),
  idle: (t) => ({ ls: [Math.sin(t * 1.7) * .03, .1], rs: [-Math.sin(t * 1.7) * .03, -.1], le: -.12, re: -.12, bob: Math.sin(t * 2.2) * .018, hy: Math.sin(t * .9) * .1 }),
  talk: (t) => ({ ls: [-.35 - Math.sin(t * 5) * .2, .2], rs: [-.55 - Math.sin(t * 4.1 + 1) * .3, -.2], le: -.8, re: -.9 - Math.sin(t * 6) * .25, bob: Math.sin(t * 7) * .012, hx: Math.sin(t * 6) * .045 }),
  walk: (t, s = 1) => { const a = Math.sin(t * 6.5 * s); return { ls: [a * .6, .08], rs: [-a * .6, -.08], le: -.25, re: -.25, lh: -a * .6, rh: a * .6, lk: Math.max(0, a) * .7, rk: Math.max(0, -a) * .7, bob: Math.abs(Math.cos(t * 6.5 * s)) * .08 }; },
  run: (t) => { const a = Math.sin(t * 11); return { ls: [a * 1.25, .12], rs: [-a * 1.25, -.12], le: -1.3, re: -1.3, lh: -a * 1.05, rh: a * 1.05, lk: Math.max(0, a) * 1.3, rk: Math.max(0, -a) * 1.3, lean: .24, bob: Math.abs(Math.cos(t * 11)) * .17 }; },
  point: (t) => ({ ls: [0, .1], rs: [-1.5, -.12], le: -.1, re: -.04, lean: .04, hx: -.03 }),
  wave: (t) => ({ ls: [0, .1], rs: [0, -2.5 - Math.sin(t * 9) * .3], le: -.1, re: -.4 }),
  cheer: (t) => ({ ls: [0, 2.6 + Math.sin(t * 10) * .14], rs: [0, -2.6 - Math.sin(t * 10) * .14], le: -.2, re: -.2, bob: Math.abs(Math.sin(t * 7)) * .3, lk: .1, rk: .1 }),
  shock: (t, k) => ({ ls: [-.5, .95], rs: [-.5, -.95], le: -1.25, re: -1.25, lean: -.14, bob: Math.max(0, .25 - t) * 1.2, hx: -.08 }),
  yell: (t) => ({ ls: [-.3, .7], rs: [-.3, -.7], le: -.9, re: -.9, lean: .13, hx: -.18, bob: Math.sin(t * 22) * .012 }),
  think: () => ({ ls: [-.5, -.25], rs: [-1.05, .25], le: -1.3, re: -2.1, hx: .1, hy: .18 }),
  shrug: () => ({ ls: [-.15, .62], rs: [-.15, -.62], le: -1.55, re: -1.55, hx: .08 }),
  sit: (t) => ({ ls: [-.55, .15], rs: [-.55, -.15], le: -.5, re: -.5, lh: -1.55, rh: -1.55, lk: 1.55, rk: 1.55, bob: -.62, hy: Math.sin(t) * .1 }),
  sneak: (t) => { const a = Math.sin(t * 4); return { ls: [-1.0, .4], rs: [-1.0, -.4], le: -1.4, re: -1.4, lh: -a * .45 - .35, rh: a * .45 - .35, lk: .8, rk: .8, lean: .34, bob: -.22, hy: Math.sin(t * 2) * .5 }; },
  hold: () => ({ ls: [-.85, .02], rs: [-.85, -.02], le: -.85, re: -.85 }),
  binoculars: () => ({ ls: [-1.35, -.22], rs: [-1.35, .22], le: -1.75, re: -1.75, hx: -.02 }),
  reach: (t) => ({ ls: [0, .12], rs: [-1.9, -.1], le: -.1, re: -.12, lean: .16 }),
  cry: (t) => ({ ls: [-1.15, -.25], rs: [-1.15, .25], le: -2.05, re: -2.05, hx: .3, bob: Math.sin(t * 13) * .025 }),
  dance: (t) => ({ ls: [0, 1.4 + Math.sin(t * 8)], rs: [0, -1.4 + Math.sin(t * 8)], le: -.6, re: -.6, lh: Math.sin(t * 8) * .25, rh: -Math.sin(t * 8) * .25, bob: Math.abs(Math.sin(t * 8)) * .17 }),
  fall: (t) => ({ ls: [-2.4 + Math.sin(t * 14) * .4, .5], rs: [-2.4 - Math.sin(t * 14) * .4, -.5], le: -.3, re: -.3, lh: -.6 + Math.sin(t * 12) * .4, rh: -.2 - Math.sin(t * 12) * .4, lk: .7, rk: .3, lean: -.45 }),
  kneel: () => ({ ls: [-.3, .1], rs: [-.3, -.1], le: -.4, re: -.4, lh: -1.45, rh: .15, lk: 1.55, rk: 1.6, bob: -.62, hx: .2 }),
};

function person(id, o = {}) {
  const look = { ...(KIT.cast?.[id]?.look || {}), ...(o.look || {}), ...o };
  const R = rng(hash(id) + (KIT.seed || 0)), pick = (a) => a[Math.floor(R() * a.length)];
  const type = look.type || KIT.style?.look?.character || 'block';
  const L = { skin: look.skin || pick(SKINS), hairColor: look.hairColor || pick(HAIRS), hair: look.hair || pick(['spiky', 'swoop', 'bob', 'curly', 'long', 'bun']), shirt: look.shirt || pick(SHIRTS), pants: look.pants || pick(['#3a4461', '#5a5e6b', '#2b4a78', '#6b5138', '#24252c']), shoes: look.shoes || pick(['#ffffff', '#2a2a30', '#d8352f']), glasses: look.glasses, mustache: look.mustache, beard: look.beard, blush: look.blush, hat: look.hat, jacket: look.jacket, star: look.star, backpack: look.backpack, tie: look.tie };
  const sm = type === 'smooth', flat = type === 'lowpoly' || type === 'voxel';
  const part = (w, h, d, c) => sm ? M.capsule(Math.min(w, d) * .5, Math.max(.05, h - Math.min(w, d)), c, { rough: .45 }) : M.box(w, h, d, c, { r: flat ? 0 : .11 });
  const root = new THREE.Group(), body = new THREE.Group(), torso = new THREE.Group(), headG = new THREE.Group();
  root.add(body); torso.position.y = 1.28; body.add(torso);
  // torso + outfit
  const chest = sm ? M.capsule(.5, .42, L.shirt, { rough: .5 }) : M.box(1.22, 1.14, .68, L.shirt, { r: flat ? 0 : .13 }); chest.position.y = .57; if (sm) chest.scale.set(1.08, 1, .72); torso.add(chest);
  const front = sm ? .37 : .345;
  if (L.jacket) { torso.add(M.put(M.box(.34, 1.0, .03, L.jacket === true ? '#f2e6c8' : L.jacket), 0, .58, front)); for (const x of [-.2, .2]) torso.add(M.put(M.box(.035, 1.0, .03, '#20232c'), x, .58, front + .012)); for (const x of [-.4, .4]) torso.add(M.put(M.box(.3, .24, .05, L.shirt), x, .36, front)); }
  if (L.tie) torso.add(M.put(M.box(.16, .7, .03, L.tie === true ? '#c6342a' : L.tie), 0, .72, front + .02));
  if (L.star) { const s = new THREE.Shape(); for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 + Math.PI / 2, r = i % 2 ? .085 : .2; s[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); } torso.add(M.put(mesh(new THREE.ExtrudeGeometry(s, { depth: .04, bevelEnabled: false }), '#ffd23f'), 0, .72, front)); }
  torso.add(M.put(M.box(sm ? .84 : 1.24, .15, sm ? .6 : .7, '#2a2326'), 0, .07, 0)); torso.add(M.put(M.box(.17, .12, .05, '#e2b13c'), 0, .07, sm ? .31 : .36));
  if (L.backpack) torso.add(M.put(M.box(.86, .86, .34, L.backpack === true ? '#c94b3a' : L.backpack, { r: .14 }), 0, .6, -.5));
  // head
  headG.position.y = 1.16; torso.add(headG);
  const HW = sm ? 1.04 : .96, HH = sm ? 1.06 : .9, hy = HH / 2 + (sm ? .08 : .05);
  const skull = sm ? M.sphere(.54, L.skin, { rough: .42, seg: 40 }) : M.box(HW, HH, .86, L.skin, { r: flat ? 0 : .2 }); skull.position.y = hy; if (sm) skull.scale.set(.98, 1.02, .94); headG.add(skull);
  if (sm) { for (const x of [-.52, .52]) headG.add(M.put(M.sphere(.13, L.skin), x, hy - .02, 0)); const nose = M.sphere(.085, L.skin); nose.position.set(0, hy - .07, .53); headG.add(nose); }
  const faces = {}; const faceMat = new THREE.MeshBasicMaterial({ transparent: true, toneMapped: false, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4 });
  let faceGeo;
  if (sm) { faceGeo = new THREE.SphereGeometry(.548, 40, 30, Math.PI / 2 - .78, 1.56, Math.PI / 2 - .7, 1.45); } else faceGeo = new THREE.PlaneGeometry(HW * .93, HH * .97);
  const faceMesh = new THREE.Mesh(faceGeo, faceMat); faceMesh.position.set(0, hy - .01, sm ? 0 : .436); if (sm) faceMesh.scale.set(.985, 1.025, .95); headG.add(faceMesh);
  let cur = '';
  const setFace = (name) => { if (name === cur) return; cur = name; faceMat.map = faces[name] ||= faceTexture(name, L); faceMat.needsUpdate = true; };
  setFace(o.face || 'smile');
  // hair: chunky clumps, never covering the face
  const H = L.hairColor, top = hy + HH / 2;
  const clump = (x, y, z, s, sp) => { const m = flat ? M.box(s, s, s, H, { r: 0 }) : sp ? M.cone(s * .52, s * 1.35, H, { seg: 7 }) : M.sphere(s * .62, H, { seg: 14 }); m.position.set(x, y, z); if (sp) m.rotation.set(z * -.7, 0, x * -.8); headG.add(m); };
  if (L.hair !== 'bald' && !L.hat) {
    const cap = sm ? mesh(new THREE.SphereGeometry(.575, 32, 20, 0, Math.PI * 2, 0, Math.PI * .34), H) : M.box(HW + .07, .24, .93, H, { r: flat ? 0 : .11 }); cap.position.set(0, sm ? hy + .015 : top - .07, sm ? -.02 : -.015); if (sm) cap.rotation.x = -.24; headG.add(cap);
    headG.add(M.put(M.box(HW + .02, HH * .72, .2, H, { r: .09 }), 0, hy + .06, sm ? -.44 : -.43));
    if (L.hair === 'spiky') for (let i = 0; i < 14; i++) clump((i % 5 - 2) * .2 + (R() - .5) * .07, top + .06 + R() * .07, (Math.floor(i / 5) - 1) * .26, .28, true);
    if (L.hair === 'swoop') for (let i = 0; i < 6; i++) clump(-.36 + i * .15, top + .02 + Math.sin(i / 5 * 3) * .1, .26, .26);
    if (L.hair === 'curly') for (let i = 0; i < 18; i++) { const a = i / 18 * Math.PI * 2; clump(Math.cos(a) * (.2 + (i % 2) * .27), top + .03 + (i % 3) * .06, Math.sin(a) * (.2 + (i % 2) * .22) - .08, .27); }
    if (L.hair === 'bob' || L.hair === 'long') { const len = L.hair === 'long' ? 1.35 : .82; for (const x of [-1, 1]) headG.add(M.put(M.box(.17, len, .66, H, { r: .08 }), x * (HW / 2 + .02), top - len / 2 - .04, -.11)); headG.add(M.put(M.box(HW, len, .2, H, { r: .09 }), 0, top - len / 2 - .08, -.46)); }
    if (L.hair === 'bun') clump(0, top + .24, -.2, .56);
  }
  if (L.hat) { const c = L.hat === true ? '#d83a34' : L.hat; headG.add(M.put(M.cyl(.55, .57, .34, c), 0, top + .08, 0), M.put(M.cyl(.78, .78, .07, c), 0, top - .08, 0)); }
  if (L.beard) headG.add(M.put(M.box(HW * .8, .28, .2, H, { r: .09 }), 0, hy - HH * .42, sm ? .34 : .38));
  // limbs
  const limb = (side, isArm) => {
    const j = new THREE.Group(), mid = new THREE.Group(), end = new THREE.Group();
    if (isArm) { j.position.set(side * (sm ? .66 : .8), 1.02, 0); torso.add(j); } else { j.position.set(side * .31, 1.28, 0); body.add(j); }
    const len1 = isArm ? .58 : .66, len2 = isArm ? .56 : .62;
    const a = part(isArm ? .37 : .54, len1 + .1, isArm ? .42 : .56, isArm ? L.shirt : L.pants); a.position.y = -len1 / 2 + .02; j.add(a);
    mid.position.y = -len1; j.add(mid);
    const b = part(isArm ? .34 : .52, len2, isArm ? .38 : .54, isArm ? L.skin : L.pants); b.position.y = -len2 / 2; mid.add(b);
    end.position.y = -len2; mid.add(end);
    if (isArm) { const h = sm ? M.sphere(.18, L.skin) : M.box(.33, .25, .37, L.skin, { r: flat ? 0 : .1 }); h.position.y = -.07; end.add(h); }
    else { end.add(M.put(M.box(.56, .24, .74, L.shoes, { r: flat ? 0 : .1 }), 0, .1, .09)); }
    return { j, mid, end };
  };
  const armL = limb(-1, true), armR = limb(1, true), legL = limb(-1, false), legR = limb(1, false);
  const shadowFix = o.scale || (look.child ? .78 : 1); root.scale.setScalar(shadowFix);
  const P = {
    id, root, head: headG, hands: { left: armL.end, right: armR.end }, type, height: 3.45 * shadowFix,
    face: (name) => { setFace(name); return P; },
    pose: (name, t = 0, arg) => {
      const p = (POSES[name] || POSES.idle)(t, arg);
      armL.j.rotation.set(p.ls?.[0] || 0, 0, -(p.ls?.[1] || 0)); armR.j.rotation.set(p.rs?.[0] || 0, 0, -(p.rs?.[1] || 0));
      armL.mid.rotation.x = p.le || 0; armR.mid.rotation.x = p.re || 0;
      legL.j.rotation.x = p.lh || 0; legR.j.rotation.x = p.rh || 0; legL.mid.rotation.x = p.lk || 0; legR.mid.rotation.x = p.rk || 0;
      torso.rotation.x = p.lean || 0; headG.rotation.set(p.hx || 0, p.hy || 0, 0); body.position.y = p.bob || 0;
      return P;
    },
    // lip flap while this shot's narration is running (only if the director made this character the speaker)
    talk: (t, base = 'smile') => { const w = (KIT.words || []).some(([, a, b]) => t >= a && t <= b); setFace(w && Math.floor(t * 9) % 2 ? 'talk' : base); return P; },
    at: (x, y, z) => { if (z === undefined) root.position.set(x, 0, y); else root.position.set(x, y, z); return P; },
    turn: (deg) => { root.rotation.y = deg * Math.PI / 180; return P; },
    faceTo: (target) => { const q = v3(target); root.rotation.y = Math.atan2(q.x - root.position.x, q.z - root.position.z); return P; },
    walk: (from, to, k, t, style = 'walk') => { const a = v3(from), b = v3(to); root.position.lerpVectors(a, b, clamp(k)); if (k < 1) { P.faceTo(b); P.pose(style, t); } else P.pose('idle', t); return P; },
    hold: (obj, hand = 'right') => { const h = P.hands[hand] || P.hands.right; obj.position.set(0, -.2, .14); h.add(obj); return obj; },
  };
  root.userData.person = P; P.pose(o.pose || 'stand');
  KIT.ctx?.people.push(P); KIT.ctx?.scene.add(root);
  if (o.pos) P.at(...o.pos); if (o.ry != null) P.turn(o.ry);
  return P;
}
function crowd(n, o = {}) {
  const R = rng(o.seed || 9), out = [], cols = Math.ceil(Math.sqrt(n * 1.6)), sx = o.spacing || 2.3, c = o.center || [0, 0, -9];
  for (let i = 0; i < n; i++) { const p = person(`extra${o.seed || 0}_${i}`, { ...(o.look || {}) }); p.at(c[0] + (i % cols - (cols - 1) / 2) * sx + (R() - .5), c[1] || 0, c[2] - Math.floor(i / cols) * sx + (R() - .5)); p.turn((R() - .5) * 40); out.push(p); }
  out.pose = (name, t) => out.forEach((p, i) => p.pose(name, t + i * .37)); out.face = (f) => out.forEach((p) => p.face(f));
  return out;
}
KIT.chars = { person, crowd, POSES: Object.keys(POSES) };
