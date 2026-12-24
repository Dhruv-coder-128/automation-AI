// Effects. Each returns an object with update(t) that is a pure function of t (no accumulation).
'use strict';
function particles(type = 'dust', o = {}) {
  const n = o.n || { rain: 900, snow: 500, dust: 220, confetti: 260, sparks: 160, embers: 180, leaves: 120 }[type] || 200, area = o.area || [30, 16, 30], c = o.center || [0, 0, -4], R = rng(o.seed || 4);
  const size = { rain: [.025, .7, .025], snow: [.09, .09, .09], dust: [.05, .05, .05], confetti: [.22, .12, .02], sparks: [.08, .08, .3], embers: [.09, .09, .09], leaves: [.3, .04, .2] }[type] || [.08, .08, .08];
  const col = { rain: '#bcd8f0', snow: '#ffffff', dust: '#fff2cc', sparks: '#ffcc44', embers: '#ff7a2a', leaves: '#c9822c' }[type] || '#ffffff';
  const inst = new THREE.InstancedMesh(new THREE.BoxGeometry(...size), new THREE.MeshBasicMaterial({ color: type === 'confetti' ? '#ffffff' : col, transparent: true, opacity: type === 'rain' ? .55 : .9, toneMapped: false }), n);
  const seeds = Array.from({ length: n }, () => [R(), R(), R(), R()]), d = new THREE.Object3D(), tmp = new THREE.Color();
  if (type === 'confetti') seeds.forEach((s, i) => inst.setColorAt(i, tmp.setHSL(s[3], .85, .6)));
  KIT.ctx.scene.add(inst);
  const speed = { rain: 18, snow: 1.6, dust: .25, confetti: 3, sparks: 0, embers: -1.4, leaves: 1.8 }[type] ?? 1;
  const update = (t) => { seeds.forEach((s, i) => {
      if (type === 'sparks') { const life = (t * 1.4 + s[3]) % 1, a = s[0] * Math.PI * 2, v = 3 + s[1] * 5; d.position.set(c[0] + Math.cos(a) * v * life, c[1] + (s[2] * 6 - 1) * life - 7 * life * life, c[2] + Math.sin(a) * v * life); d.rotation.set(0, -a, 0); d.scale.setScalar(1 - life); }
      else { const y = (((s[1] * area[1] - speed * (.7 + s[3] * .6) * t) % area[1]) + area[1]) % area[1]; d.position.set(c[0] + (s[0] - .5) * area[0] + Math.sin(t * (.6 + s[3]) + s[2] * 9) * (type === 'rain' ? 0 : .5), c[1] + y, c[2] + (s[2] - .5) * area[2]); d.rotation.set(type === 'rain' ? 0 : t * s[3] * 4, type === 'rain' ? 0 : t * s[0] * 3, type === 'rain' ? .12 : s[2] * 3); d.scale.setScalar(1); }
      d.updateMatrix(); inst.setMatrixAt(i, d.matrix); }); inst.instanceMatrix.needsUpdate = true; };
  update(0); return KIT.ctx.track({ mesh: inst, update });
}
// streamlines that flow along +x and bend around an obstacle (wind tunnel / airflow)
function airflow(o = {}) {
  const c = v3(o.center || [0, 4, 0]), span = o.span || 18, rows = o.rows || 12, height = o.height || 5, r = o.radius ?? 1.6, color = o.color || '#62ffc4', lines = [];
  const g = new THREE.Group(); KIT.ctx.scene.add(g);
  for (let i = 0; i < rows; i++) { const y0 = (i / (rows - 1) - .5) * height, z = (i % 3 - 1) * .7, pts = [];
    for (let k = 0; k <= 90; k++) { const x = (k / 90 - .5) * span, near = Math.exp(-(x * x) / (r * r * 1.6)), side = y0 >= 0 ? 1 : -1; const y = y0 + side * r * near * Math.exp(-Math.abs(y0) / r) + (x > r ? Math.sin(x * 2.3 + i) * .28 * clamp((x - r) / 4) : 0); pts.push(V(c.x + x, c.y + y, c.z + z)); }
    const curve = new THREE.CatmullRomCurve3(pts); g.add(M.tube(pts, .018, color, { basic: true, opacity: .35, seg: 90, radial: 4, cast: false }));
    const dots = Array.from({ length: 6 }, () => { const s = M.sphere(.085, color, { basic: true, seg: 8, cast: false }); g.add(s); return s; }); lines.push({ curve, dots, off: (i * .137) % 1 }); }
  const update = (t) => lines.forEach(({ curve, dots, off }) => dots.forEach((s, j) => { const u = (off + j / dots.length + t * (o.speed || .28)) % 1; s.position.copy(curve.getPointAt(u)); s.scale.set(3.2, .7, .7); }));
  update(0); return KIT.ctx.track({ group: g, update });
}
function shockwave(pos, t0 = 0, o = {}) {
  const color = o.color || '#ffffff', rings = [0, 1, 2].map(() => { const m = new THREE.Mesh(new THREE.TorusGeometry(1, o.thick || .06, 8, 72), new THREE.MeshBasicMaterial({ color, transparent: true, toneMapped: false, depthWrite: false })); m.rotation.x = Math.PI / 2; m.position.copy(v3(pos)); KIT.ctx.scene.add(m); return m; });
  const update = (t) => rings.forEach((m, i) => { const k = (t - t0 - i * .16) / (o.dur || .9); m.visible = k > 0 && k < 1; m.scale.setScalar(.3 + ease.out(k) * (o.radius || 10)); m.material.opacity = 1 - clamp(k); });
  update(0); return KIT.ctx.track({ update });
}
function debris(pos, t0 = 0, o = {}) {
  const p = v3(pos), n = o.n || 40, R = rng(o.seed || 13), g = new THREE.Group(), bits = [];
  for (let i = 0; i < n; i++) { const s = (o.size || .35) * (.5 + R()); const b = M.box(s, s, s, o.colors ? o.colors[i % o.colors.length] : o.color || '#b9895a', { r: 0 }); const a = R() * Math.PI * 2, v = 2 + R() * 6; bits.push({ b, vx: Math.cos(a) * v, vz: Math.sin(a) * v, vy: 3 + R() * 9, rx: R() * 9, rz: R() * 9, s }); g.add(b); }
  KIT.ctx.scene.add(g);
  const update = (t) => { const e = t - t0; g.visible = e >= 0; bits.forEach((q) => { const tt = Math.max(0, e), land = (q.vy + Math.sqrt(q.vy * q.vy + 2 * 18 * Math.max(0, p.y - q.s / 2))) / 18, u = Math.min(tt, land); q.b.position.set(p.x + q.vx * u, Math.max(q.s / 2, p.y + q.vy * u - 9 * u * u), p.z + q.vz * u); q.b.rotation.set(q.rx * u, 0, q.rz * u); }); };
  update(0); return KIT.ctx.track({ group: g, update });
}
function smoke(pos, o = {}) {
  const p = v3(pos), n = o.n || 18, R = rng(o.seed || 6), puffs = Array.from({ length: n }, () => { const m = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 1), new THREE.MeshBasicMaterial({ color: o.color || '#6b6b72', transparent: true, depthWrite: false })); KIT.ctx.scene.add(m); return { m, o: R(), dx: R() - .5, dz: R() - .5 }; });
  const update = (t) => puffs.forEach((q) => { const k = (t * (o.speed || .45) + q.o) % 1; q.m.position.set(p.x + q.dx * (1 + k * 3), p.y + k * (o.rise || 6), p.z + q.dz * (1 + k * 3)); q.m.scale.setScalar(.25 + k * (o.size || 1.3)); q.m.material.opacity = .55 * (1 - k) * clamp(k * 6); });
  update(0); return KIT.ctx.track({ update });
}
function ring(target, o = {}) { const m = M.torus(o.radius || 1.4, o.thick || .09, o.color || '#ff3b30', { basic: true, cast: false }); m.rotation.x = Math.PI / 2; KIT.ctx.scene.add(m); const update = (t) => { m.position.copy(v3(target)); m.position.y = (o.y ?? .12); m.scale.setScalar(1 + Math.sin(t * 6) * .08); }; update(0); return KIT.ctx.track({ mesh: m, update }); }
function glow(pos, color = '#62ffc4', size = 1) { const tex = canvasTex(128, 128, (g) => { const gr = g.createRadialGradient(64, 64, 2, 64, 64, 64); gr.addColorStop(0, color); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); }); const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })); s.position.copy(v3(pos)); s.scale.setScalar(size); KIT.ctx.scene.add(s); return s; }
// radar fan: beams from an origin; lowest beam bends with earth curvature
function beams(origin, o = {}) { const a = v3(origin), n = o.n || 9, g = new THREE.Group(), len = o.len || 40, dir = o.dir || 1; for (let i = 0; i < n; i++) { const ang = (o.min ?? .04) + i * (o.step ?? .09); g.add(M.line([a, V(a.x + Math.cos(ang) * len * dir, a.y + Math.sin(ang) * len, a.z)], o.color || '#e9d7a5', .75)); } KIT.ctx.scene.add(g); return g; }
function curvedGround(o = {}) { const r = o.radius || 160, g = new THREE.Group(); [['#6d9a3e', 0], ['#8a6a47', -1.1], ['#6b6f80', -3.2]].forEach(([c, dy], i) => { const m = mesh(new THREE.CylinderGeometry(r + dy, r + dy, 6 - i * .2, 240, 1, false, Math.PI - .5, 1), c, { cast: false }); m.rotation.x = Math.PI / 2; m.position.set(0, -r, i * .06); g.add(m); }); g.userData.floor = true; KIT.ctx.scene.add(g); return { group: g, yAt: (x) => Math.sqrt(r * r - x * x) - r }; }
KIT.fx = { particles, airflow, shockwave, debris, smoke, ring, glow, beams, curvedGround };
