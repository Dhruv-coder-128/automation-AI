// Deterministic primitives: rng, easing, materials, meshes, crisp text textures. Nothing here reads a clock.
'use strict';
const KIT = window.KIT = { shots: {}, W: 1080, H: 1920, SAFE: { x0: 100, x1: 980, y0: 220, y1: 1500 } };
KIT.shot = (id, build) => { KIT.shots[id] = build; };
KIT.FONT = "'Nirmala UI', 'Noto Sans Devanagari', 'Noto Sans Gujarati', sans-serif";
const rng = (seed = 1) => { let a = (seed >>> 0) || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
const hash = (s) => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.codePointAt(0), 16777619); return h >>> 0; };
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const lerp = (a, b, k) => a + (b - a) * k;
const ease = {
  linear: (k) => clamp(k), in: (k) => clamp(k) ** 3, out: (k) => 1 - (1 - clamp(k)) ** 3, inOut: (k) => { k = clamp(k); return k < .5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2; },
  back: (k) => { k = clamp(k); return 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2; }, bounce: (k) => { k = clamp(k); const n = 7.5625, d = 2.75; if (k < 1 / d) return n * k * k; if (k < 2 / d) return n * (k -= 1.5 / d) * k + .75; if (k < 2.5 / d) return n * (k -= 2.25 / d) * k + .9375; return n * (k -= 2.625 / d) * k + .984375; },
  elastic: (k) => { k = clamp(k); return k === 0 || k === 1 ? k : 2 ** (-10 * k) * Math.sin((k * 10 - .75) * (2 * Math.PI) / 3) + 1; },
};
const win = (t, a, d = .4) => ease.out((t - a) / d);       // 0..1 reveal starting at time a
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const v3 = (a) => Array.isArray(a) ? V(a[0], a[1], a[2]) : a.isVector3 ? a.clone() : a.isObject3D ? a.getWorldPosition(V()) : a.root ? a.root.position.clone() : V(a.x, a.y, a.z);

// ---------------- materials: one factory so a style can switch the whole look
const MATS = new Map();
let GRAD = null;
function gradientMap() { if (GRAD) return GRAD; GRAD = new THREE.DataTexture(new Uint8Array([90, 90, 90, 255, 170, 170, 170, 255, 255, 255, 255, 255]), 3, 1); GRAD.minFilter = GRAD.magFilter = THREE.NearestFilter; GRAD.needsUpdate = true; return GRAD; }
function mat(color = '#cccccc', o = {}) {
  const mode = KIT.style?.look?.material || 'std';
  const key = JSON.stringify([mode, color, o.rough, o.metal, o.emissive, o.glow, o.opacity, o.side, o.map?.uuid, o.basic]);
  if (MATS.has(key)) return MATS.get(key);
  const base = { color: new THREE.Color(color), map: o.map || null };
  if (o.opacity != null && o.opacity < 1) { base.transparent = true; base.opacity = o.opacity; base.depthWrite = false; }
  if (o.side === 'double') base.side = THREE.DoubleSide;
  let m;
  if (o.basic) m = new THREE.MeshBasicMaterial({ ...base, toneMapped: false });
  else if (mode === 'toon') m = new THREE.MeshToonMaterial({ ...base, gradientMap: gradientMap() });
  else if (mode === 'flat') m = new THREE.MeshLambertMaterial({ ...base, flatShading: true });
  else m = new THREE.MeshStandardMaterial({ ...base, roughness: o.rough ?? .62, metalness: o.metal ?? 0 });
  if (o.emissive && m.emissive) { m.emissive = new THREE.Color(o.emissive); m.emissiveIntensity = o.glow ?? 1; }
  MATS.set(key, m); return m;
}
function mesh(geo, color, o = {}) { const m = new THREE.Mesh(geo, color && color.isMaterial ? color : mat(color, o)); m.castShadow = o.cast !== false; m.receiveShadow = o.receive !== false; return m; }
const M = {
  box: (w, h, d, c, o = {}) => mesh(o.r === 0 || Math.min(w, h, d) < .08 ? new THREE.BoxGeometry(w, h, d) : new THREE.RoundedBoxGeometry(w, h, d, 2, Math.min(o.r ?? .08, Math.min(w, h, d) * .45)), c, o),
  cyl: (rt, rb, h, c, o = {}) => mesh(new THREE.CylinderGeometry(rt, rb, h, o.seg || 20), c, o),
  sphere: (r, c, o = {}) => mesh(new THREE.SphereGeometry(r, o.seg || 24, o.seg ? Math.ceil(o.seg * .7) : 18), c, o),
  cone: (r, h, c, o = {}) => mesh(new THREE.ConeGeometry(r, h, o.seg || 20), c, o),
  torus: (r, t, c, o = {}) => mesh(new THREE.TorusGeometry(r, t, 10, o.seg || 48, o.arc || Math.PI * 2), c, o),
  capsule: (r, len, c, o = {}) => mesh(new THREE.CapsuleGeometry(r, len, 6, 14), c, o),
  plane: (w, h, c, o = {}) => mesh(new THREE.PlaneGeometry(w, h), c, o),
  tube: (pts, r, c, o = {}) => mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(v3)), o.seg || 64, r, o.radial || 8, false), c, o),
  line: (pts, c = '#ffffff', opacity = 1) => new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts.map(v3)), new THREE.LineBasicMaterial({ color: c, transparent: opacity < 1, opacity })),
  group: (...kids) => { const g = new THREE.Group(); kids.forEach((k) => k && g.add(k)); return g; },
  put: (obj, x = 0, y = 0, z = 0, ry = 0) => { obj.position.set(x, y, z); obj.rotation.y = ry * Math.PI / 180; return obj; },
};

// ---------------- text that never overflows its box
function fitText(g, text, maxW, size, maxLines = 2, weight = 800, family = 'Montserrat') {
  text = String(text ?? '');
  for (let s = size; ; s -= 2) {
    g.font = `${weight} ${s}px ${family}, ${KIT.FONT}`;
    const lines = []; let cur = '';
    for (const w of text.split(/\s+/).filter(Boolean)) {
      const t = cur ? cur + ' ' + w : w;
      if (g.measureText(t).width <= maxW || !cur) cur = t; else { lines.push(cur); cur = w; }
    }
    if (cur) lines.push(cur);
    const widest = Math.max(0, ...lines.map((l) => g.measureText(l).width));
    if ((lines.length <= maxLines && widest <= maxW) || s <= 14) {
      while (s <= 14 && lines.length > maxLines) lines.pop();
      return { lines, size: s, width: Math.min(widest, maxW), lh: Math.round(s * 1.22), font: g.font };
    }
  }
}
// Every canvas remembers which words stand where on it (canvas.texts, in parts of its size), also while it is drawn again and again. The runtime uses this to
// keep the camera from cutting words off. The big picture layers (canvas.plain) do not need it.
if (typeof CanvasRenderingContext2D !== 'undefined') {
  const P = CanvasRenderingContext2D.prototype, { fillText, fillRect, drawImage } = P, whole = (c, x, y, w, h) => x <= 0 && y <= 0 && x + w >= c.width - 1 && y + h >= c.height - 1;
  P.fillText = function (str, x, y, ...r) {
    const c = this.canvas; if (c && !c.plain && this.globalAlpha > .4 && String(str).trim()) {
      const q = this.measureText(str), m = this.getTransform(), A = m.transformPoint({ x: x - q.actualBoundingBoxLeft, y: y - q.actualBoundingBoxAscent }), B = m.transformPoint({ x: x + q.actualBoundingBoxRight, y: y + q.actualBoundingBoxDescent }), L = c.texts ??= [];
      L.push([Math.min(A.x, B.x) / c.width, Math.min(A.y, B.y) / c.height, Math.max(A.x, B.x) / c.width, Math.max(A.y, B.y) / c.height, String(str)]); if (L.length > 300) L.shift(); }
    return fillText.call(this, str, x, y, ...r); };
  P.fillRect = function (x, y, w, h) { const c = this.canvas; if (c?.texts?.length && this.globalAlpha === 1 && this.globalCompositeOperation === 'source-over' && whole(c, x, y, w, h)) c.texts = []; return fillRect.call(this, x, y, w, h); };
  P.drawImage = function (im, ...a) { const c = this.canvas; if (c && !c.plain && (im.texts || c.texts) && this.globalAlpha === 1 && (a.length === 2 ? whole(c, a[0], a[1], im.width, im.height) : a.length === 4 && whole(c, ...a))) c.texts = [...im.texts || []]; return drawImage.call(this, im, ...a); };
}
function canvasTex(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
/** red turns pink as soon as it is mixed with white, and the user does not want pink: a red is moved to amber first */
KIT.warm = (c) => { const q = new THREE.Color(c), h = q.getHSL({}, THREE.SRGBColorSpace); return h.s > .25 && (h.h < .07 || h.h > .93) ? '#' + q.setHSL(.095, h.s, Math.max(h.l, .5), THREE.SRGBColorSpace).getHexString() : c; };
// sign(text) -> a flat board with crisp auto-wrapped lettering
function sign(text, o = {}) {
  const w = o.w || 4, h = o.h || 1.4, px = 200;
  const tex = canvasTex(Math.min(2048, w * px), Math.min(1024, h * px), (g, W, H) => {
    g.fillStyle = o.bg || '#fff8e8'; g.fillRect(0, 0, W, H);
    g.strokeStyle = o.border || o.color || '#a3231f'; g.lineWidth = H * .06; g.strokeRect(H * .05, H * .05, W - H * .1, H * .9);
    const f = fitText(g, text, W * .86, H * .46, o.lines || 2, 800, o.font || "'Archivo Black'");
    g.fillStyle = o.color || '#a3231f'; g.textAlign = 'center'; g.textBaseline = 'middle';
    f.lines.forEach((l, i) => g.fillText(l, W / 2, H / 2 + (i - (f.lines.length - 1) / 2) * f.lh));
  });
  return M.group(M.put(M.box(w, h, .14, o.edge || '#5b4636'), 0, 0, -.08), M.put(mesh(new THREE.PlaneGeometry(w * .97, h * .95), '#ffffff', { map: tex, cast: false }), 0, 0, .005));
}
function noiseTex(base, dots, seed = 3, n = 2600, size = 512, repeat = 1) {
  const t = canvasTex(size, size, (g) => { const R = rng(seed); g.fillStyle = base; g.fillRect(0, 0, size, size);
    for (let i = 0; i < n; i++) { g.fillStyle = dots[Math.floor(R() * dots.length)]; const s = 2 + R() * 9; g.globalAlpha = .25 + R() * .5; g.fillRect(R() * size, R() * size, s, s); } });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat, repeat); return t;
}
function cobbleTex(seed = 5, repeat = 6) {
  const t = canvasTex(512, 512, (g) => { const R = rng(seed); g.fillStyle = '#4c4a4e'; g.fillRect(0, 0, 512, 512);
    for (let y = 0; y < 8; y++) for (let x = -1; x < 8; x++) { const cx = x * 64 + (y % 2) * 32 + 32, cy = y * 64 + 32, l = 52 + R() * 24;
      g.fillStyle = `hsl(${30 + R() * 25},${6 + R() * 10}%,${l}%)`; g.beginPath();
      for (let k = 0; k < 7; k++) { const a = k / 7 * Math.PI * 2, r = 27 + R() * 8; g.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r * .95); }
      g.closePath(); g.fill(); } });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat, repeat * 2); return t;
}
