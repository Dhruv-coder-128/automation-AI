// Body-diagnosis kit: a translucent human with real organ shapes that glow, pulse and can be pointed at.
// Procedural only (no assets). Body is ~12 units tall, feet at y=0, front faces +z.
'use strict';
KIT.body = (() => {
  const std = (color, o = {}) => new THREE.MeshStandardMaterial({ color: new THREE.Color(color), roughness: o.rough ?? .55, metalness: o.metal ?? 0, transparent: true, opacity: o.opacity ?? 1,
    emissive: new THREE.Color(o.emissive || color), emissiveIntensity: o.glow ?? .12, depthWrite: o.depthWrite ?? true });
  const ell = (r, sx, sy, sz, mat, seg = 28) => { const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.round(seg * .7)), mat); m.scale.set(sx, sy, sz); m.castShadow = true; return m; };
  const tube = (pts, r, mat, seg = 60) => new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => V(...p))), seg, r, 8), mat);

  function brainMesh(mat) {
    const g = new THREE.IcosahedronGeometry(.78, 4), p = g.attributes.position, v = new THREE.Vector3();
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const n = Math.sin(v.x * 9 + v.y * 5) * Math.sin(v.z * 8 - v.y * 6) + Math.sin(v.y * 11 + v.z * 4) * .5; v.multiplyScalar(1 + n * .045); v.x *= 1.12; v.y *= .86; p.setXYZ(i, v.x, v.y, v.z); }
    g.computeVertexNormals(); return new THREE.Mesh(g, mat);
  }

  function make(o = {}) {
    const S = KIT.ctx.scene, root = new THREE.Group(), organs = {}, shells = [];
    const shellMat = std(o.color || '#7ed9ac', { opacity: o.solid ? .55 : .14, glow: .55, rough: .3, depthWrite: false }); shells.push(shellMat);
    const part = (m) => { root.add(m); return m; };
    part(M.put(ell(.98, 1, 1.06, .95, shellMat), 0, 11.15, 0));
    part(M.put(new THREE.Mesh(new THREE.CylinderGeometry(.36, .42, .9, 16), shellMat), 0, 10.2, 0));
    part(M.put(ell(1, 1.95, 2.55, 1.05, shellMat, 32), 0, 7.35, 0));
    part(M.put(ell(1, 1.55, 1.15, 1, shellMat), 0, 4.6, 0));
    for (const s of [-1, 1]) {
      const arm = new THREE.Mesh(new THREE.CapsuleGeometry(.42, 3.7, 8, 16), shellMat); arm.position.set(s * 2.55, 7.0, 0); arm.rotation.z = s * .1; part(arm);
      const leg = new THREE.Mesh(new THREE.CapsuleGeometry(.68, 4.4, 8, 16), shellMat); leg.position.set(s * .88, 2.35, 0); part(leg);
    }
    const add = (name, obj, mats, base) => { obj.userData.base = obj.scale.clone(); root.add(obj); organs[name] = { obj, mats, base: (base || '#ffffff') }; return obj; };
    // skeleton hints
    const bone = std('#e8e3d2', { glow: .25, rough: .7 });
    const spine = new THREE.Group(); for (let i = 0; i < 15; i++) { const v = new THREE.Mesh(new THREE.CylinderGeometry(.2, .24, .3, 10), bone); v.position.set(0, 4.5 + i * .4, -.72 - Math.sin(i / 14 * Math.PI) * .12); spine.add(v); } add('spine', spine, [bone], '#e8e3d2');
    const ribs = new THREE.Group(); for (let i = 0; i < 7; i++) for (const sd of [-1, 1]) { const y = 9.1 - i * .4, w = 1.25 + Math.sin(i / 6 * Math.PI) * .45; ribs.add(tube([[sd * .22, y, -.78], [sd * w * .62, y - .04, -.62], [sd * w, y - .14, -.05], [sd * w * .8, y - .3, .62], [sd * .4, y - .5, .98]], .05, bone, 24)); } add('ribs', ribs, [bone], '#e8e3d2');
    // organs
    const brain = std('#f2baa6', { glow: .15, rough: .45 }); add('brain', M.put(brainMesh(brain), 0, 11.3, 0), [brain], '#f2baa6');
    const eyeM = std('#ffffff', { glow: .1 }); const eyes = new THREE.Group(); for (const x of [-.36, .36]) { eyes.add(M.put(ell(.17, 1, 1, 1, eyeM, 14), x, 11.05, .84)); eyes.add(M.put(ell(.07, 1, 1, 1, std('#313e38', { glow: 0 }), 10), x, 11.05, 1.0)); } add('eyes', eyes, [eyeM], '#ffffff');
    const lung = std('#f4bda9', { glow: .12, rough: .5 }); const lungs = new THREE.Group(); for (const s of [-1, 1]) { const l = ell(.8, .72, 1.5, .55, lung); l.position.set(s * .98, 8.35, -.22); l.rotation.z = -s * .09; lungs.add(l); } lungs.add(M.put(new THREE.Mesh(new THREE.CylinderGeometry(.13, .13, 1.7, 10), std('#ecdcb2', { glow: .3 })), 0, 9.35, -.1)); add('lungs', lungs, [lung], '#f4bda9');
    const heartM = std('#d93428', { glow: .2, rough: .35 }); const heart = new THREE.Group(); heart.add(ell(.52, 1, 1.2, .95, heartM)); for (const [x, r] of [[-.15, .13], [.2, .1]]) heart.add(M.put(new THREE.Mesh(new THREE.CylinderGeometry(r, r, .8, 10), heartM), x, .6, 0)); heart.position.set(.36, 8.0, .32); heart.rotation.z = -.35; add('heart', heart, [heartM], '#d93428');
    const liverM = std('#9a4630', { glow: .12, rough: .5 }); add('liver', M.put(ell(.8, 1.25, .62, .72, liverM), -.78, 6.85, .15), [liverM], '#9a4630');
    const stM = std('#e98b8b', { glow: .14, rough: .45 }); const st = ell(.62, .95, .72, .6, stM); st.rotation.z = .55; add('stomach', M.put(st, .72, 6.75, .2), [stM], '#e98b8b');
    const kidM = std('#b03c34', { glow: .14 }); const kids = new THREE.Group(); for (const s of [-1, 1]) { const k = ell(.3, .9, 1.45, .8, kidM, 18); k.position.set(s * .85, 6.2, -.4); k.rotation.z = s * .25; kids.add(k); } add('kidneys', kids, [kidM], '#b03c34');
    const gutM = std('#f1b6a2', { glow: .12, rough: .5 }); const pts = []; for (let r = 0; r < 5; r++) for (let i = 0; i <= 8; i++) { const x = (r % 2 ? 1 - i / 8 : i / 8) * 2.2 - 1.1; pts.push([x, 4.55 + r * .32 + Math.sin(i * 1.8) * .1, .25 + Math.sin(i + r) * .12]); } add('intestines', tube(pts, .2, gutM, 160), [gutM], '#f1b6a2');
    const blM = std('#e8c25a', { glow: .15 }); add('bladder', M.put(ell(.34, 1, 1, 1, blM, 16), 0, 3.95, .25), [blM], '#e8c25a');
    // blood vessels: aorta + legs
    const vein = std('#c41f13', { glow: .35 }); const vessels = new THREE.Group(); vessels.add(tube([[.3, 8.6, .1], [.1, 9.6, 0], [0, 10, 0]], .08, vein, 20)); vessels.add(tube([[.15, 7.4, -.3], [0, 5.5, -.4], [-.4, 3.8, -.1], [-.7, 1.2, 0]], .07, vein, 30)); vessels.add(tube([[.15, 7.4, -.3], [0, 5.5, -.4], [.4, 3.8, -.1], [.7, 1.2, 0]], .07, vein, 30)); add('vessels', vessels, [vein], '#c41f13');
    const sc = o.scale || 1; root.scale.setScalar(sc); root.position.set(...(o.pos || [0, 0, 0])); S.add(root);

    // scan ring
    const ringM = new THREE.MeshBasicMaterial({ color: '#e5cf95', transparent: true, opacity: .0, toneMapped: false, side: THREE.DoubleSide });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(3.6, .04, 8, 80), ringM); ring.rotation.x = Math.PI / 2; root.add(ring);

    const api = {
      group: root, organs, names: Object.keys(organs),
      point(name, up = 0) { const og = organs[name]; root.updateMatrixWorld(true); const p = og ? new THREE.Box3().setFromObject(og.obj).getCenter(V()) : root.getWorldPosition(V()); p.y += up * sc; return p; },
      /** emissive highlight 0..1 + gentle swell */
      glow(name, k = 1, color) { const og = organs[name]; if (!og) return api; const c = new THREE.Color(color || og.base); og.mats.forEach((m) => { m.emissive.copy(c); m.emissiveIntensity = .14 + k * .85; }); const s = 1 + .07 * k; og.obj.scale.set(og.obj.userData.base.x * s, og.obj.userData.base.y * s, og.obj.userData.base.z * s); return api; },
      tint(name, color, k = 1) { const og = organs[name]; if (!og) return api; og.mats.forEach((m) => { m.color.lerp(new THREE.Color(color), clamp(k)); m.emissive.lerp(new THREE.Color(color), clamp(k) * .6); }); return api; },
      pulse(name, t, bpm = 72, amt = .12) { const og = organs[name]; if (!og) return api; const ph = (t * bpm / 60) % 1, b = Math.max(0, Math.sin(ph * Math.PI * 2 * 2)) * (ph < .5 ? 1 : .55); const s = 1 + amt * b * b; const base = og.obj.userData.base; og.obj.scale.set(base.x * s, base.y * s, base.z * s); return api; },
      breathe(t, rate = 14, amt = .08) { const og = organs.lungs; const s = 1 + amt * Math.sin(t * rate / 60 * Math.PI * 2) * .5 + amt * .5; const b = og.obj.userData.base; og.obj.scale.set(b.x * (1 + (s - 1) * .8), b.y * s, b.z * (1 + (s - 1) * .6)); return api; },
      /** dim everything except `keep` (string or array): 0..1 */
      spotlight(keep, k = 1) { const keepSet = new Set([].concat(keep)); for (const [n, og] of Object.entries(organs)) og.mats.forEach((m) => { m.opacity = keepSet.has(n) ? 1 : 1 - .82 * k; m.transparent = true; }); return api; },
      shell(k = 1) { shells.forEach((m) => { m.opacity = (o.solid ? .55 : .14) * k; }); return api; },
      scan(t, speed = .35) { const f = (t * speed) % 1; ring.position.y = .2 + 11.6 * f; ringM.opacity = Math.sin(f * Math.PI) * .9; return api; },
      show(names) { const set = new Set([].concat(names)); for (const [n, og] of Object.entries(organs)) og.obj.visible = set.has(n); return api; },
      showAll() { for (const og of Object.values(organs)) og.obj.visible = true; return api; },
    };
    return api;
  }

  /** ready-made diagnostic stage: dark clinical studio, cyan rim light, floor grid, the body */
  function stage(o = {}) {
    const { world, scene } = { world: KIT.world, scene: KIT.ctx.scene };
    world.studio({ color: o.bg || '#14261d', floor: o.floor || '#16261e' });
    world.lamp('#74d7a6', 60, 40, [-7, 9, -5]); world.lamp('#f5a284', 28, 30, [7, 6, 6]);
    const grid = new THREE.GridHelper(40, 40, '#2fa8e0', '#16406b'); grid.position.y = .02; grid.material.transparent = true; grid.material.opacity = .35; scene.add(grid);
    const body = make(o); return body;
  }
  return { make, stage };
})();
