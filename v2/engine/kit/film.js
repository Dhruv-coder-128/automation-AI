// A drawn film: ONE world for the whole video. Places, people and machines stay where they are from scene to scene; one camera travels between them and lands on the spoken words.
// The description comes from vstudio/film.py (D.film), the machines from code the AI writes with KIT.model(id, (m) => { build; return (s, t) => { move } }).
// Everything is a function of the time T of the whole film, so any scene can be drawn on its own and still fits to the one before.
'use strict';
KIT.models = {}; KIT.model = (id, build) => { KIT.models[id] = build; };
KIT.film = (() => {
  const D2 = Math.PI / 180, V3 = THREE.Vector3; let W0 = null, gpu = null;
  const soft = (k) => { k = clamp(k); const a = .4; return k < a ? .5 * (k / a) ** 2 * a / .5 : 1 - (1 - a) * ((1 - k) / (1 - a)) ** 2.4 * 1; };          // quick start, long settle: fastest after 40 % of the way
  const ez = (k) => { k = clamp(k); return k * k * (3 - 2 * k); }, norm = (x) => String(x).toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, '');

  // ---------------------------------------------------------------- what happens when, taken from the description
  function compile(F, shots) {
    let at = 0; const seg = [], S = shots.map((s, i) => {
      const f = s.scene?.type === 'film' ? s.scene : null, o = { id: s.id, i, start: at, end: at + s.dur, f, words: s.words || [] }; at += s.dur; if (!f) return o; o.place = F.places[f.place] ? f.place : Object.keys(F.places)[0];
      o.when = (w, d) => { if (!w) return o.start + d; const q = String(w).split(/\s+/).map(norm).filter(Boolean)[0], hit = q && o.words.find(([x]) => norm(x).startsWith(q)); return hit ? o.start + hit[1] : o.start + d; }; return o;
    });
    for (const o of S) { const last = seg.at(-1); if (o.f && last && last.place === o.place && last.shots.at(-1).i === o.i - 1 && !o.f.cut) last.shots.push(o); else if (o.f) seg.push({ place: o.place, shots: [o] }); }
    for (const g of seg) {
      g.start = g.shots[0].start; g.end = g.shots.at(-1).end; g.people = {}; g.keys = [];
      for (const o of g.shots) {
        for (const p of o.f.people || []) {
          const T = g.people[p.id] ||= { id: p.id, moves: [], acts: [], shots: new Set() }, xz = (a) => [+a[0] || 0, +(a.length > 2 ? a[2] : a[1]) || 0], prev = T.moves.at(-1); T.shots.add(o.i); let here = Array.isArray(p.at) ? xz(p.at) : prev?.to || [0, 0];
          if (!prev) { T.moves.push({ t0: g.start - 1, t1: g.start - 1, from: here, to: here }); if (Array.isArray(p.from)) { const a = xz(p.from), d = Math.hypot(a[0] - here[0], a[1] - here[1]); T.moves = [{ t0: g.start - 1, t1: g.start - 1, from: a, to: a }, { t0: o.start, t1: o.start + clamp(d / 2.4, .4, (o.end - o.start) * .75), from: a, to: here, run: p.do === 'run' }]; } }
          else if (Math.hypot(prev.to[0] - here[0], prev.to[1] - here[1]) > .25) { const d = Math.hypot(prev.to[0] - here[0], prev.to[1] - here[1]); T.moves.push({ t0: o.start, t1: o.start + clamp(d / 2.6, .35, (o.end - o.start) * .7), from: prev.to, to: here, run: p.do === 'run' }); }
          if (Array.isArray(p.to)) { const a = xz(p.to), t0 = Math.max(T.moves.at(-1).t1, o.when(p.word, .15)), d = Math.hypot(a[0] - here[0], a[1] - here[1]), run = p.do === 'run'; if (d > .2) T.moves.push({ t0, t1: Math.min(o.end, t0 + Math.max(.4, d / (run ? 4.4 : 1.9))), from: here, to: a, run }); }
          const act = (q, t) => T.acts.push({ t, do: q.do || 'stand', face: q.face || 'neutral', look: q.look ?? 'camera', hold: q.hold || '', on: q.on ?? p.on, y: +(q.y ?? p.y) || 0 }); act(p, o.start); for (const a of p.acts || []) act({ ...p, ...a }, o.when(a.word, (o.end - o.start) * .5));
        }
        const C = (o.f.cam || []).length ? o.f.cam : [{ on: (o.f.people || [])[0]?.id || 'place', size: 'full' }];
        C.slice(0, 3).forEach((c, j) => { const t = j ? o.when(c.word, (o.end - o.start) * j / C.length) : o.start, k = { ...c, on: [].concat(c.on || 'place'), t, o, first: !g.keys.length }; if (!o.i && !j && ['wide', 'world'].includes(k.size)) k.size = 'full';          // the very first picture is seen large
          const last = g.keys.at(-1); if (last && t - last.t < .5) { if (j) return; } g.keys.push(k); });
      }
      for (const T of Object.values(g.people)) T.acts.sort((a, b) => a.t - b.t);
    }
    const states = {}; for (const o of S) for (const c of o.f?.set || []) { const [id, st] = c.state ? [c.model, c.state] : String(c.model || '').split('.'), l = (states[id] ||= {})[st || 'on'] ||= []; l.push({ t: o.when(c.word, .1), d: clamp(+c.take || .8, .05, 30), v: Number.isFinite(+c.to) ? +c.to : 1 }); }
    for (const m of Object.values(states)) for (const l of Object.values(m)) l.sort((a, b) => a.t - b.t);
    return { S, seg, states };
  }
  const valueAt = (l, T, d = 0) => { let v = d; for (const c of l || []) { if (T < c.t) break; v = lerp(v, c.v, ez((T - c.t) / c.d)); } return v; };

  // ---------------------------------------------------------------- the world
  function world(D) {
    if (W0) return W0; const F = D.film, ink = F.ink || {}, C = compile(F, D.shots), W = D.wide ? 1920 : 1080, H = D.wide ? 1080 : 1920, ss = D.wide ? 1.5 : 1.5; KIT.sets.reset({ hatch: ink.hatch ?? 1, px: ss * (ink.fine ? .8 : 1) });
    const cast = {}; Object.entries(F.cast || {}).forEach(([id, d], n) => { cast[id] = KIT.people.person(id, d, n); }); const places = {};
    function place(id) {
      if (places[id]) return places[id]; const spec = F.places[id] || { kind: 'street' }, seed = (hash(id) + (D.seed || 0)) % 97, scene = new THREE.Scene(), p = KIT.sets.place(spec, seed); p.id = id; p.spec = spec; p.scene = scene; scene.add(p.group);
      let time = ['day', 'sunset', 'night', 'overcast', 'dawn'].includes(spec.time) ? spec.time : 'day'; p.time = time; const sky = p.space ? 'space' : p.plain ? null : time; const col = sky ? KIT.sets.SKY[sky] : [KIT.sets.mat && new THREE.Color(p.plain).lerp(new THREE.Color('#fff'), .35).getStyle(), p.plain]; p.sky = col.map((c) => new THREE.Color(c));
      const inside = !!p.inside, dim = p.light === 'dim' || inside && time === 'night', L = { day: ['#fff0d0', 2.5, '#eef3ea', '#c79a68', 1.5], sunset: ['#ffc98a', 2.35, '#ffe0bd', '#8a5a40', 1.25], night: ['#a9d0cf', 1.15, '#5d8a90', '#2a3236', 1.0], overcast: ['#eef0ea', 1.3, '#dfe6e2', '#93897a', 1.7], dawn: ['#ffdca0', 2.1, '#dfe9df', '#a98a66', 1.45] }[time], q = dim ? ['#ffce86', 1.7, '#8b9a90', '#4a3a2c', .95] : inside ? ['#fff0d2', 1.9, '#f3efe2', '#b99468', 1.65] : L; if (p.space) q.splice(0, 5, '#fff6e2', 2.9, '#4d6468', '#1c2428', .8);
      const sun = new THREE.DirectionalLight(q[0], q[1]), a = ink.sun ?? -1; sun.position.set(inside ? a * 4.5 : a * 13, inside ? 9 : time === 'sunset' || time === 'dawn' ? 9 : 17, inside ? 9 : 13); sun.castShadow = true; sun.shadow.mapSize.set(3072, 3072); const e = inside ? 7 : 17; Object.assign(sun.shadow.camera, { left: -e, right: e, top: e, bottom: -e, near: .5, far: 70 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .035; sun.shadow.radius = 1.6; scene.add(sun, sun.target); p.sun = sun; p.reach = e; scene.add(new THREE.HemisphereLight(q[2], q[3], q[4])); p.tint = new THREE.Color(time === 'night' && !inside ? '#8fb0b0' : dim ? '#d8bf9c' : time === 'sunset' ? '#ffe0bd' : '#ffffff'); p.dark = time === 'night' && !inside || dim || p.space;
      p.models = {}; for (const [mid, m] of Object.entries(F.models || {})) if ((m.place || Object.keys(F.places)[0]) === id && KIT.models[mid]) {
        const g = new THREE.Group(), at = m.at || [0, 0]; g.position.set(+at[0] || 0, +m.y || 0, +at[at.length > 2 ? 2 : 1] || 0); g.rotation.y = (+m.turn || 0) * D2; if (m.size) g.scale.setScalar(clamp(+m.size, .05, 20)); const T = KIT.sets.tools(g), parts = {}; T.name = (n, o) => { parts[String(n).toLowerCase()] = o; return o; }; T.rng = rng(hash(mid) + 1); T.noise = (x) => Math.sin(x * 12.9) * .5 + Math.sin(x * 7.3) * .5;
        let up; try { up = KIT.models[mid](T); } catch (e) { throw new Error(`model ${mid} while building: ${e.message}`); } if (up != null && typeof up !== 'function') throw new Error(`model ${mid} must return (s, t) => { ... }`); for (const n of Object.keys(m.parts || {})) if (!parts[n]) throw new Error(`model ${mid}: the part "${n}" is not named with m.name`); scene.add(g); const l = C.states[mid] || {}, start = m.start || {}; p.models[mid] = { group: g, parts, spec: m, run: (TT) => { if (up) try { up(new Proxy({}, { get: (_, k) => (typeof k === 'string' ? valueAt(l[k], TT, +start[k] || 0) : 0) }), TT); } catch (e) { throw new Error(`model ${mid} while moving: ${e.message}`); } } };
      }
      if (D.film.clear !== false) clearRoom(id, p); p.ticks = []; scene.traverse((o) => { if (o.userData.tick) p.ticks.push(o); }); let n = 0; scene.traverse((o) => { if (o.isMesh && !o.isSky) { const id_ = o.userData.ground ? 1 : 2 + (n++ * 37) % 250; o.onBeforeRender = (r, sc, cam, geo, mat) => { if (mat.isIdMat) { mat.uniforms.no.value = id_ / 255; mat.uniformsNeedUpdate = true; } }; } });
      p.solid = []; scene.traverse((o) => { if (o.isMesh && !o.userData.ground && !o.material.transparent) p.solid.push(o); }); return places[id] = p;
    }
    /** the furniture of a place knows nothing of the machines: what stands inside one, right in front of one or around a standing person is taken away, with everything that lies on it */
    function clearRoom(id, p) {
      p.scene.updateMatrixWorld(true); const B = (o) => { const b = new THREE.Box3(), c = new THREE.Box3(); o.traverseVisible((m) => { if (m.isMesh && !m.userData.ground) { m.geometry.boundingBox || m.geometry.computeBoundingBox(); b.union(c.copy(m.geometry.boundingBox).applyMatrix4(m.matrixWorld)); } }); return b; };
      const things = p.group.children.map((o) => ({ o, b: B(o) })).filter(({ o, b }) => !o.userData.ground && !b.isEmpty() && b.max.x - b.min.x < 5.5 && b.max.z - b.min.z < 4 && b.max.y - b.min.y > .1 && !(p.inside && b.max.z < p.back + .2)), over = (a, b, k, by) => Math.min(a.max[k], b.max[k]) - Math.max(a.min[k], b.min[k]) > by, gone = new Set();
      for (const m of Object.values(p.models)) {
        const g = m.group.position, d = String(m.spec.dims || '').match(/[\d.]+/g), b = d && d.length >= 3 ? new THREE.Box3(new V3(g.x - d[0] / 2, g.y, g.z - d[2] / 2), new V3(g.x + d[0] / 2, g.y + +d[1], g.z + d[2] / 2)) : B(m.group); if (b.isEmpty() || b.max.x - b.min.x > 9) continue; const h = b.max.y - b.min.y;
        for (const t of things) {
          if (t.b.max.y <= b.min.y + .06) continue; const x = over(t.b, b, 'x', .08);                     // what the machine stands on stays
          if (x && over(t.b, b, 'z', .08) && over(t.b, b, 'y', .05) || x && t.b.min.z > b.min.z && t.b.min.z < b.max.z + 2.2 && t.b.max.y > b.min.y + h * .22 && t.b.min.y < b.max.y) gone.add(t);
        }
      }
      for (const s of C.S) if (s.f && s.place === id) for (const q of s.f.people || []) if (!/sit|drive|lie|sleep|ride/.test(q.do || '') && q.y == null) for (const at of [q.at, q.from, q.to]) if (Array.isArray(at)) for (const t of things) { const [x, z] = [+at[0], +at[at.length > 2 ? 2 : 1]]; if (t.b.max.y - t.b.min.y > .3 && t.b.min.y < 1.2 && x > t.b.min.x + .1 && x < t.b.max.x - .1 && z > t.b.min.z + .1 && z < t.b.max.z - .1) gone.add(t); }
      for (let k = 0; k < 2; k++) for (const g of [...gone]) for (const t of things) { const c = t.b.getCenter(new V3()); if (!gone.has(t) && Math.abs(t.b.min.y - g.b.max.y) < .22 && t.b.min.y > .15 && c.x > g.b.min.x - .05 && c.x < g.b.max.x + .05 && c.z > g.b.min.z - .05 && c.z < g.b.max.z + .05) gone.add(t); }
      for (const t of gone) p.group.remove(t.o);
    }
    // where a person is and what it does at time T
    const partOf = (p, name) => { const [a, b] = String(name).split('.'), m = p.models[a]; return m ? (b && m.parts[b.toLowerCase()]) || m.group : null; };
    function person(g, p, id, T) {
      const q = g.people[id]; if (!q) return null; let m = q.moves[0]; for (const x of q.moves) if (T >= x.t0) m = x; const k = m.t1 > m.t0 ? clamp((T - m.t0) / (m.t1 - m.t0)) : 1, moving = k < 1 && m.t1 > m.t0, x = lerp(m.from[0], m.to[0], k), z = lerp(m.from[1], m.to[1], k); let a = q.acts[0]; for (const y of q.acts) if (T >= y.t - .02) a = y;
      if (a.on && !q.shots.has((g.shots.find((s) => T < s.end) || g.shots.at(-1)).i)) return null;                 // passengers are only there while the story has them on board
      const pos = new V3(x, a.y, z), on = a.on && partOf(p, a.on); if (p.inside && !on) { pos.x = clamp(x, .5 - p.x, p.x - .5); pos.z = clamp(z, p.back + .7, p.front - 1.2); } if (on) { on.updateWorldMatrix(true, false); const b = on.getWorldPosition(new V3()); pos.add(b); } else if (p.group.wave) pos.y += p.group.wave(x, z, T); if (p.air && !on) pos.y += .1 * Math.sin(T * 1.3 + x);
      const run = moving && (m.run || a.do === 'run'); return { id, c: cast[id] || (cast[id] = KIT.people.person(id, {}, 9)), pos, pose: moving && !on && !p.air ? (['push', 'pull'].includes(a.do) ? a.do : run ? 'run' : 'walk') : a.do === 'walk' || a.do === 'run' && !on ? (T - a.t < 60 && a.do === 'run' ? 'run' : 'stand') : a.do, face: a.face, look: a.look, hold: a.hold, go: moving ? Math.sign(m.to[0] - m.from[0]) : 0, since: T - a.t, T };
    }
    function apply(g, p, T) { for (const o of p.ticks) o.userData.tick(T); for (const m of Object.values(p.models)) m.run(T); p.scene.updateMatrixWorld(true); const t0 = C.S.find((s) => T < s.end) || C.S.at(-1), said = t0.words.some(([, a, b]) => T - t0.start >= a && T - t0.start < b); p.now = Object.keys(g.people).map((id) => person(g, p, id, T)).filter(Boolean); for (const q of p.now) q.mouth = said && ['talk', 'explain', 'phone'].includes(q.pose) ? .25 + .75 * Math.abs(Math.sin(T * 15 + q.c.n)) : 0; return p.now; }

    // ---------------------------------------------------------------- the camera
    const box = new THREE.Box3(), b2 = new THREE.Box3();
    function target(p, on, size) {                                          // what has to be seen: its box, a point that moves with it
      box.makeEmpty(); let follow = null; const own = new Set(), small = ['face', 'close', 'half'].includes(size);
      for (const n of on) {
        const q = p.now.find((x) => x.id === n), o = !q && partOf(p, n); if (q) { const h = KIT.people.height(q.c), sit = ['sit', 'sitwork', 'drive'].includes(q.pose) ? .16 : 0, y0 = size === 'face' ? h * .56 - sit : size === 'close' || size === 'half' ? h * .38 - sit : 0, w = size === 'face' ? .3 : .42; b2.min.set(q.pos.x - w, q.pos.y + y0, q.pos.z - .1); b2.max.set(q.pos.x + w, q.pos.y + h - sit, q.pos.z + .1); box.union(b2); follow ||= { q: n }; own.add('@' + n); }
        else if (o) { b2.makeEmpty(); o.traverseVisible((m) => { if (m.isMesh) { own.add(m); m.geometry.boundingBox || m.geometry.computeBoundingBox(); const y = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld); if (y.getSize(new V3()).length() < 60) b2.union(y); } }); if (!b2.isEmpty()) { box.union(b2); follow ||= { o }; } }
        else if (n !== 'place') { const y = p.group.children.find((m) => m.userData.prop === norm(n)); if (y) { b2.setFromObject(y); box.union(b2); y.traverse((m) => own.add(m)); follow ||= { o: y }; } }
      }
      if (box.isEmpty()) { const M = Object.values(p.models); if (M.length) for (const m of M) box.union(b2.setFromObject(m.group)); for (const q of p.now) { b2.min.set(q.pos.x - .5, q.pos.y, q.pos.z - .1); b2.max.set(q.pos.x + .5, q.pos.y + 1.8, q.pos.z + .1); box.union(b2); } if (box.isEmpty()) box.set(new V3(-2.4, 0, -2.6), new V3(2.4, 3, -.4)); }
      return { c: box.getCenter(new V3()), h: box.getSize(new V3()).multiplyScalar(.5), follow, own, person: on.length === 1 && own.has('@' + on[0]) };
    }
    const anchor = (p, f) => (!f ? new V3() : f.q ? (p.now.find((x) => x.id === f.q)?.pos || new V3()).clone() : f.o.getWorldPosition(new V3())), asp = W / H, FOV = D.wide ? 30 : 34, tv = Math.tan(FOV * D2 / 2), ray = new THREE.Raycaster();
    function pose(k, side, up) { const { c, h } = k.tg, a = side * D2, e = up * D2, hw = h.x * Math.abs(Math.cos(a)) + h.z * Math.abs(Math.sin(a)), hd = h.x * Math.abs(Math.sin(a)) + h.z * Math.abs(Math.cos(a)), hh = h.y * Math.cos(e) + hd * Math.sin(Math.abs(e)); const m = { face: 1.0, close: .8, half: 1.12, full: 1.12, wide: 1.4, world: 1.9 }[k.size] || 1.12; let d = (Math.max(hw / (tv * asp * (D.wide ? .62 : .86)), hh / (tv * (D.wide ? .74 : .55))) + hd * Math.cos(e) * .8) * m; const far = { wide: 15, world: 23 }[k.size]; if (far) d = Math.max(d / m, Math.min(d, far)); return { d: clamp(d, .7, 90), a, e, c }; }        // far shots stay near enough to see the people
    const spot = (q, c, d = q.d) => new V3(c.x + Math.sin(q.a) * Math.cos(q.e) * d, c.y + Math.sin(q.e) * d, c.z + Math.cos(q.a) * Math.cos(q.e) * d);
    const keep = (p, v) => { let hit = 0; if (p.inside) { const x = clamp(v.x, -p.x, p.x), z = clamp(v.z, p.back + .5, p.front), y = clamp(v.y, .25, p.top - .1); hit = Math.abs(x - v.x) + Math.abs(z - v.z) + Math.abs(y - v.y); v.set(x, y, z); } else if (!p.air && v.y < .3) { hit = .3 - v.y; v.y = .3; } return hit; };
    /** the wanted angle, or the nearest one from which the subject is not hidden and the camera is not inside something */
    function aim(p, k) {
      const want = clamp(Number.isFinite(+k.side) ? +k.side : 0, -85, 85), up = clamp(Number.isFinite(+k.up) ? +k.up : k.tg.person ? 4 : 13, p.air ? -40 : -8, 72); let best = null; if (p.water) k.tg.c.y += 0;
      for (const de of [0, 9, 20]) for (const da of [0, -14, 14, -28, 28, -44, 44, -62, 62]) {
        const side = clamp(want + da, -88, 88), q = pose(k, side, Math.min(74, up + de)), eye = spot(q, k.tg.c), moved = keep(p, eye); let cost = Math.abs(da) / 55 + de / 40 + moved * .9; if (best && cost >= best.cost) continue;
        const R = new V3(Math.cos(q.a), 0, -Math.sin(q.a)), h = k.tg.h; let bad = 0, n = 0;
        for (const [u, v] of [[0, 0], [0, .72], [0, -.55], [.62, .3], [-.62, .3]]) { const to = k.tg.c.clone().addScaledVector(R, u * Math.min(h.x + h.z, 1.4 + h.x)).add(new V3(0, v * h.y, 0)), dir = to.clone().sub(eye), len = dir.length(); ray.set(eye, dir.normalize()); ray.near = .02; ray.far = Math.max(.05, len - (k.tg.person ? .12 : Math.max(h.x, h.z) * .9)); n++; const hits = ray.intersectObjects(p.solid.filter((m) => m.visible), false).filter((x) => !k.tg.own.has(x.object)); if (hits.length || p.now.some((o) => { if (k.tg.own.has('@' + o.id)) return false; const w = o.pos.clone().sub(eye), s = clamp(w.dot(ray.ray.direction), 0, len); const f = eye.clone().addScaledVector(ray.ray.direction, s); return s < len - .3 && Math.hypot(f.x - o.pos.x, f.z - o.pos.z) < .3 && f.y > o.pos.y && f.y < o.pos.y + 1.7; })) bad++; }
        cost += bad / n * 7; q.tv = clamp(tv * q.d / Math.max(.4, eye.distanceTo(k.tg.c)), tv, k.o.i ? .54 : .44); if (!best || cost < best.cost) best = { cost, q, bad: bad / n, side }; if (cost < .02) return best;
      }
      return best;
    }
    function solve(g, p, k) { if (k.view) return k; apply(g, p, k.t + .35); k.tg = target(p, k.on, k.size || 'full'); const b = aim(p, k); k.view = b.q; k.bad = b.bad; k.a0 = anchor(p, k.tg.follow); return k; }
    /** eye, look-at and distance of one stop of the camera at time T: it follows its subject and never stands still */
    function stop(p, k, T, i) { const c = k.tg.c.clone().add(anchor(p, k.tg.follow).sub(k.a0)), q = { ...k.view }, dt = Math.max(0, T - k.t), s = i % 2 ? 1 : -1; const c0 = k.creep ?? (k.size === 'wide' || k.size === 'world' ? .03 : .022); q.d *= 1 - Math.min(.17, c0 * dt); q.a += s * Math.min(9, 1.35 * dt) * D2; const eye = spot(q, c); keep(p, eye); return { eye, c, d: q.d, tv: q.tv || tv }; }          // in a small room the camera cannot step back: its lens gets wider instead
    const cam = new THREE.PerspectiveCamera(FOV, asp, .08, 260);
    function look(g, p, T) {
      const K = g.keys; let i = 0; const lead = (k) => (k.first ? 0 : k.t === k.o.start ? .12 : .34); while (i + 1 < K.length && T >= K[i + 1].t - lead(K[i + 1])) i++;
      for (const j of [i - 1, i]) if (j >= 0) solve(g, p, K[j]); apply(g, p, T); const b = stop(p, K[i], T, i), k = K[i]; let eye = b.eye, c = b.c, lens = b.tv;
      if (i > 0) { const a = stop(p, K[i - 1], T, i - 1), far = a.c.distanceTo(b.c) + Math.abs(a.d - b.d), dur = clamp(.55 + far * .045, .6, Math.min(1.5, Math.max(.6, (K[i + 1]?.t ?? g.end) - k.t))), e = soft((T - (k.t - lead(k))) / dur); if (e < 1) { eye = a.eye.clone().lerp(b.eye, e); c = a.c.clone().lerp(b.c, e); lens = lerp(a.tv, b.tv, e); const s = Math.sin(e * Math.PI), away = eye.clone().sub(c).normalize(); eye.addScaledVector(away, s * Math.min(7, far * .4)); eye.y += s * Math.min(1.2, far * .05); keep(p, eye); } }
      const o = k.o, j = o.f.jolt && T >= o.when(o.f.jolt, .3) ? T - o.when(o.f.jolt, .3) : -1; if (j >= 0 && j < .6) { const q = (1 - j / .6) ** 2 * .035 * eye.distanceTo(c) * .5; eye.x += Math.sin(j * 88) * q; eye.y += Math.cos(j * 71) * q; }
      cam.fov = 2 * Math.atan(lens) / D2; cam.position.copy(eye); cam.lookAt(c); cam.setViewOffset(W, H, 0, D.wide ? H * .03 : H * .075, W, H); cam.updateMatrixWorld(true); cam.key = k; return cam;
    }
    return W0 = { D, F, C, W, H, ss, ink, place, apply, look, cam, cast, person, target, solve };
  }

  // ---------------------------------------------------------------- drawing: colour, then ink lines from shape edges, then the people in front of what is behind them
  const quad = 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }';
  function setup(w, renderer) {
    if (gpu) return gpu; const X = Math.round(w.W * w.ss), Y = Math.round(w.H * w.ss), rt = (o = {}) => new THREE.WebGLRenderTarget(X, Y, { minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...o });
    const color = rt({ type: THREE.HalfFloatType, samples: 0 }), id = rt({ minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); id.depthTexture = new THREE.DepthTexture(X, Y); id.depthTexture.type = THREE.UnsignedIntType;
    const idMat = new THREE.ShaderMaterial({ uniforms: { no: { value: 0 } }, side: THREE.DoubleSide, vertexShader: 'varying vec3 n; void main(){ n = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'uniform float no; varying vec3 n; void main(){ vec3 q = normalize(gl_FrontFacing ? n : -n); gl_FragColor = vec4(q.xy * .5 + .5, no, 1.); }' }); idMat.isIdMat = true;
    const post = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { c: { value: color.texture }, i: { value: id.texture }, z: { value: id.depthTexture }, px: { value: new THREE.Vector2(1 / X, 1 / Y) }, near: { value: .08 }, far: { value: 260 }, s0: { value: new THREE.Color() }, s1: { value: new THREE.Color() }, ink: { value: new THREE.Color('#1e1418') }, lw: { value: w.ss * (w.ink.line || 1.25) }, sat: { value: w.ink.sat ?? 1.12 }, fog: { value: 0 }, h: { value: new THREE.Vector2(0, 0) } }, vertexShader: quad, fragmentShader: `
      uniform sampler2D c, i, z; uniform vec2 px, h; uniform float near, far, lw, sat, fog; uniform vec3 s0, s1, ink; varying vec2 u;
      float D(vec2 p){ float d = texture2D(z, p).x; return near * far / (far - d * (far - near)); }
      float line(vec2 p, float r){ vec4 a = texture2D(i, p); float d0 = D(p), e = 0.; for (int k = 0; k < 8; k++) { float an = float(k) * .7854; vec2 o = vec2(cos(an), sin(an)) * px * r; vec4 b = texture2D(i, p + o); float d1 = D(p + o); float q = step(.002, abs(a.z - b.z)); vec2 n = a.xy - b.xy; q = max(q, smoothstep(.22, .42, length(n))); q = max(q, step(.05 * d0 + .05, abs(d1 - d0)) * step(.5, a.z * 255.)); e = max(e, q); } return e; }
      vec3 enc(vec3 v){ return mix(v * 12.92, 1.055 * pow(max(v, vec3(0.)), vec3(1. / 2.4)) - .055, step(.0031308, v)); }
      void main(){ vec2 wob = vec2(sin(u.y * 61. + u.x * 17.), cos(u.x * 53. + u.y * 23.)) * px * .9; vec4 id = texture2D(i, u); float d = D(u); vec3 col = texture2D(c, u).rgb; vec3 sky = mix(s1, s0, smoothstep(h.x, h.y, u.y)); bool none = id.z < .002; if (none) col = sky; else col = mix(col, s1, fog * smoothstep(24., 90., d));
        float m = min(d, D(u + px * lw)); m = min(m, D(u - px * lw)); float r = lw * mix(1.25, .62, smoothstep(6., 40., m)); float e = 0.; e += line(u + wob, r) ; e += line(u + wob + px * .5, r); e *= .5; e *= mix(1., .3, smoothstep(22., 80., m));
        col = mix(col, ink, e * .95); vec3 g = enc(clamp(col, 0., 1.)); float l = dot(g, vec3(.3, .59, .11)); g = mix(vec3(l), g, sat); g = mix(g, g * g * (3. - 2. * g), .28); gl_FragColor = vec4(g, 1.); }` });
    const tri = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), post), flat = new THREE.Scene(); tri.frustumCulled = false; flat.add(tri); const ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); return gpu = { color, id, idMat, post, flat, ortho, X, Y, front: new THREE.Scene(), cards: [], casts: {} };
  }
  const CARD = { vertexShader: 'varying vec2 u; varying float d; void main(){ u = uv; vec4 p = modelViewMatrix * vec4(position, 1.); d = -p.z; gl_Position = projectionMatrix * p; }', fragmentShader: 'uniform sampler2D m, z; uniform vec2 r; uniform vec3 tint; uniform float near, far, a; varying vec2 u; varying float d; void main(){ vec4 c = texture2D(m, u); if (c.a < .01) discard; float q = texture2D(z, gl_FragCoord.xy / r).x, s = near * far / (far - q * (far - near)); if (s < d - .12) discard; gl_FragColor = vec4(c.rgb * tint, c.a) * a; }' };
  const MW = 2.4, MH = 2.5;                                                 // a card is 2.4 x 2.5 metres, the feet 0.25 above its lower edge
  function card(w, i) { const c = document.createElement('canvas'); c.plain = true; const tex = new THREE.CanvasTexture(c); tex.premultiplyAlpha = true; tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter; tex.anisotropy = 4; const m = new THREE.Mesh(new THREE.PlaneGeometry(MW, MH), new THREE.ShaderMaterial({ ...CARD, transparent: true, premultipliedAlpha: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, depthTest: false, depthWrite: false, side: THREE.DoubleSide, uniforms: { m: { value: tex }, z: { value: null }, r: { value: new THREE.Vector2(w.W, w.H) }, tint: { value: new THREE.Color() }, near: { value: .08 }, far: { value: 260 }, a: { value: 1 } } })); m.frustumCulled = false;
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(MW, MH), new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false })); sh.castShadow = true; sh.isShade = true; sh.frustumCulled = false; sh.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, alphaTest: .4, map: tex, side: THREE.DoubleSide }); return { c, tex, m, sh, size: 0 }; }
  function paint(w, g, p, T, renderer) {
    const G = setup(w, renderer), cam = w.cam, tone = renderer.toneMapping, sm = renderer.shadowMap.enabled; renderer.toneMapping = THREE.NoToneMapping; renderer.shadowMap.enabled = true; renderer.shadowMap.autoUpdate = true; const foc = cam.key.tg.c;
    if (!p.inside) { const a = w.ink.sun ?? -1, low = ['sunset', 'dawn'].includes(p.time); p.sun.position.set(foc.x + a * 13, foc.y + (low ? 9 : 17), foc.z + 13); p.sun.target.position.copy(foc); const e = clamp(cam.position.distanceTo(foc) * 1.05, 6, 26); if (Math.abs(e - p.reach) > .4) { Object.assign(p.sun.shadow.camera, { left: -e, right: e, top: e, bottom: -e }); p.sun.shadow.camera.updateProjectionMatrix(); p.reach = e; } p.sun.target.updateMatrixWorld(); }
    const L = p.now.map((q) => ({ q, d: q.pos.distanceTo(cam.position) })).sort((a, b) => b.d - a.d).slice(-14); while (G.cards.length < L.length) G.cards.push(card(w, G.cards.length)); const right = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), yaw = Math.atan2(cam.matrixWorld.elements[8], cam.matrixWorld.elements[10]);
    G.cards.forEach((c, i) => {
      const it = L[i]; c.m.visible = !!it; c.sh.visible = !!it; c.sh.removeFromParent(); if (!it) return; const { q, d } = it, big = w.H / (2 * Math.tan(cam.fov * D2 / 2) * Math.max(.5, d)) * MH * 1.15, size = big > 1500 ? 2048 : big > 760 ? 1536 : big > 380 ? 1024 : 512; if (c.size !== size) { c.c.width = Math.round(size * MW / MH); c.c.height = size; c.size = size; c.tex.dispose(); }
      const o = c.c.getContext('2d'), s = size / MH; o.setTransform(1, 0, 0, 1, 0, 0); o.clearRect(0, 0, c.c.width, c.c.height); o.setTransform(s, 0, 0, s, c.c.width / 2, size - .25 * s);
      let look = 0, dir = 1; const lk = q.look, them = typeof lk === 'string' && p.now.find((x) => x.id === lk) || null, obj = !them && typeof lk === 'string' && !['camera', 'left', 'right'].includes(lk) ? (() => { const [a] = lk.split('.'), m = p.models[a]; return m && { pos: m.group.getWorldPosition(new V3()) }; })() : null; if (q.go) { look = Math.sign(right.x * q.go) * .85; } else if (lk === 'left') look = -.75; else if (lk === 'right') look = .75; else if (them || obj) { const v = (them || obj).pos.clone().sub(q.pos).dot(right); look = Math.abs(v) < .2 ? 0 : Math.sign(v) * .7; } dir = look < -.1 ? -1 : 1;
      KIT.people.draw(o, q.c, { t: T + q.c.n * .37, pose: q.pose, face: q.face, look, dir, hold: q.hold, mouth: q.mouth }); c.tex.needsUpdate = true;
      c.m.position.set(q.pos.x, q.pos.y + MH / 2 - .25, q.pos.z); c.m.rotation.set(0, yaw, 0); const u = c.m.material.uniforms; u.z.value = G.id.depthTexture; u.tint.value.copy(p.tint); { const e = cam.position, near = Math.hypot(q.pos.x - e.x, q.pos.z - e.z, e.y - clamp(e.y, q.pos.y, q.pos.y + 1.7)), r = near / Math.max(.5, e.distanceTo(cam.key.tg.c)); u.a.value = cam.key.tg.own.has('@' + q.id) ? 1 : Math.min(soft((r - .62) / .08), soft((near - 1.5) / .25)); c.m.visible = u.a.value > .02; }       // somebody standing right before the lens is left out
      c.m.renderOrder = i; if (c.m.parent !== G.front) G.front.add(c.m);
      c.sh.position.copy(c.m.position); c.sh.rotation.set(0, p.inside ? yaw : Math.atan2(p.sun.position.x - foc.x, p.sun.position.z - foc.z), 0); p.scene.add(c.sh);
    });
    const sh = G.cards.map((c) => c.sh), U = G.post.uniforms, pitch = Math.asin(clamp(cam.getWorldDirection(new V3()).y, -1, 1)), mid = .5 - pitch / (cam.fov * D2) + (w.D.wide ? .03 : .075); U.s0.value.copy(p.sky[0]); U.s1.value.copy(p.sky[1]); U.h.value.set(mid - .02, mid + .62); U.fog.value = p.inside || p.space ? 0 : .42; U.sat.value = (w.ink.sat ?? 1.12);
    p.scene.background = null; renderer.setClearColor(0x000000, 1); renderer.setRenderTarget(G.color); renderer.clear(); renderer.render(p.scene, cam);
    sh.forEach((m) => { m.visible = false; }); const clear = []; p.scene.traverse((o) => { if (o.isMesh && o.visible && o.material.transparent) { o.visible = false; clear.push(o); } }); p.scene.overrideMaterial = G.idMat; renderer.shadowMap.enabled = false; renderer.setClearColor(0x808000, 1); renderer.setRenderTarget(G.id); renderer.clear(); renderer.render(p.scene, cam); p.scene.overrideMaterial = null; clear.forEach((o) => { o.visible = true; });
    renderer.setRenderTarget(null); renderer.setClearColor(0x000000, 1); renderer.clear(); renderer.render(G.flat, G.ortho); const ac = renderer.autoClear; renderer.autoClear = false; if (L.length) renderer.render(G.front, cam); renderer.autoClear = ac; renderer.toneMapping = tone; renderer.shadowMap.enabled = sm;
  }

  // ---------------------------------------------------------------- one scene of the film
  const onScreen = (w, v) => { const q = v.clone().project(w.cam); return [(q.x + 1) / 2 * w.W, (1 - q.y) / 2 * w.H, q.z]; };
  function tags(w, g, p, o, T, h, ctx) {
    (o.f.tag || []).slice(0, 3).forEach((c, i) => {
      const t0 = o.when(c.word, .3), k = clamp((T - t0) / .16); if (k <= 0 || !c.text) return; const tg = w.target(p, [].concat(c.on || 'place'), 'full'), top = tg.c.clone(); top.y += tg.h.y; const a = onScreen(w, top), b = onScreen(w, tg.c), foot = tg.c.clone(); foot.y -= tg.h.y; const z0 = onScreen(w, foot); if (a[2] > 1 || b[0] < w.W * .06 || b[0] > w.W * .94 || b[1] < w.H * .06 || b[1] > w.H * .72 || Math.abs(z0[1] - a[1]) < w.H * .045 || !w.cam.key.on.some((n) => String(n).split('.')[0] === String([].concat(c.on)[0]).split('.')[0]) || (w.cam.key.size !== 'full' || w.cam.key.on.length === 1) && w.cam.key.on.length && String(w.cam.key.on[0]).includes('.') && String(c.on).includes('.') && !w.cam.key.on.includes([].concat(c.on)[0])) return; const wide = w.D.wide, f = fitText(h, String(c.text), wide ? 760 : 820, wide ? 58 : 68, 2, 400, "'Archivo Black'"), hh = f.lines.length * f.lh, lo = Math.max(wide ? 90 : 250, KIT.SAFE.y0 + 6), hi = (wide ? 860 : 1290) - hh; let y = clamp(a[1] - hh - 26, lo, hi), x = clamp(a[0], f.width / 2 + 110, w.W - f.width / 2 - 110);
      for (const m of ctx.boxes) if (m.kind === 'tag' && y < m.y + m.h + 8 && y + hh > m.y - 8) y = m.y + m.h + 14 > hi ? m.y - hh - 14 : m.y + m.h + 14; h.save(); h.translate(x, y + hh / 2); const z = .7 + .3 * ease.back(k); h.scale(z, z); h.font = f.font; h.textAlign = 'center'; h.textBaseline = 'middle'; h.lineJoin = 'round'; f.lines.forEach((l, j) => { const yy = (j - (f.lines.length - 1) / 2) * f.lh; h.lineWidth = f.size * .26; h.strokeStyle = '#fffaf0'; h.strokeText(l, 0, yy); h.fillStyle = '#1e1418'; h.fillText(l, 0, yy); }); h.restore(); ctx.boxes.push({ x: x - f.width / 2, y, w: f.width, h: hh, kind: 'tag', text: String(c.text) });
    });
  }
  /** what a viewer would call broken in this frame: [code, sentence] */
  function faults(w, g, p, T) {
    const out = [], k = w.cam.key, on = k.on; if (T < k.t + 1.1 && !k.first) return out; for (const n of on) { const q = p.now.find((x) => x.id === n); if (!q) continue; const h = KIT.people.height(q.c), a = onScreen(w, q.pos.clone().add(new V3(0, h * .98, 0))), b = onScreen(w, q.pos.clone().add(new V3(0, h * .62, 0))); if (a[2] < 1 && (a[1] < -90 || b[1] > w.H || a[0] < 0 || a[0] > w.W)) out.push(['cut', `the face of ${n} is outside the picture`]); }
    if (k.bad > .7 && T > k.t + .8) out.push(['hidden', `${on.join(', ')} is hidden behind something from every side`]); return out;
  }
  KIT.scene('film', { whole: true, own: false, film: true, capY: 1400, look: { vignette: .2, grain: .035, bloom: 0, letterbox: 0 }, use: 'drawn film (vstudio/film.py)', params: '' }, (K) => {
    const w = world(window.__DATA), o = w.C.S.find((s) => s.id === K.shot.id), g = w.C.seg.find((x) => x.shots.includes(o)); if (!g) throw new Error('this scene is not in the film description'); const p = w.place(o.place), ctx = KIT.ctx; ctx.lit = true;
    w.look(g, p, o.start); ctx.paint = (r) => paint(w, g, p, ctx.T, r); ctx.faults = () => faults(w, g, p, ctx.T);
    return (t) => { ctx.T = o.start + Math.min(t, o.end - o.start - .001); w.look(g, p, ctx.T); if (!window.__DATA.clean) tags(w, g, p, o, ctx.T, ctx.hud, ctx); };
  });
  return { compile, world: () => W0 };
})();
