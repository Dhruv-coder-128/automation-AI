// Broadcast-style overlay system + shared stage helpers for the scene library. One look, fixed zones, nothing overlaps:
//   y 190-560 headline zone   |   560-1290 the picture   |   1310-1500 captions (runtime)
'use strict';
KIT.scenes = {};                                   // type -> (K, params) => update(t, k);  meta in KIT.sceneMeta
KIT.sceneMeta = {};
KIT.vars = {}; KIT.varMeta = {};                    // other ways to stage the same scene type: KIT.vars.photo.gallery; the director rotates them so films never look alike
KIT.variant = (type, name, meta, build) => { (KIT.vars[type] ||= {})[name] = build; KIT.varMeta[`${type}.${name}`] = meta; };
KIT.scene = (type, meta, build) => { KIT.scenes[type] = build; KIT.sceneMeta[type] = meta; };

KIT.ui = (() => {
  const g = () => KIT.ctx.hud, F = KIT.FONT, W = 1080;
  // the look of this film (engine/looks.json) sets these; scenes only ever use T.*
  const T = { accent: '#e5cf95', ink: '#ffffff', sub: 'rgba(255,255,255,.72)', halo: '0,0,0', veil: '0,0,0', chip: 'rgba(8,12,22,.78)', chipInk: '#ffffff', head: "'Inter Tight'", num: "'Inter Tight'", label: 'Inter', weight: 800, upper: false, align: 'center', kick: 'pill', anims: ['rise'], size: 1, track: -1.5, light: false };
  const apply = (a) => { if (!a) return; const y = a.type || {}; Object.assign(T, { accent: a.th.c, ink: a.ink, sub: a.light ? a.ink + 'c4' : 'rgba(255,255,255,.76)', halo: a.halo, veil: a.veil, chip: a.chip, chipInk: a.chipInk, light: !!a.light, head: y.head || T.head, num: y.num || T.num, weight: y.weight || 800, upper: !!y.upper, align: y.align || 'center', kick: y.kick || 'pill', anims: y.anims || ['rise'], size: y.size || 1, track: y.track ?? -1.5 }); };
  const box = (x, y, w, h, kind, text) => KIT.ctx.boxes.push({ x, y, w, h, kind, text: String(text) });
  const S = (fn) => (...a) => { const c = g(); c.save(); try { return fn(c, ...a); } finally { c.restore(); } };
  const shade = (c, a = .55, b = 22) => { c.shadowColor = `rgba(${T.halo},${T.light ? Math.min(1, a * 1.5) : a})`; c.shadowBlur = b; c.shadowOffsetY = T.light ? 0 : 4; };
  const track = (c, px) => { c.letterSpacing = px + 'px'; };
  const latin = (s) => /^[\x00-\x7f\u2010-\u2027\u20b9\u20ac\u00a3]*$/.test(s), caps = (s) => T.upper && latin(s) ? s.toUpperCase() : s;
  const seg = typeof Intl !== 'undefined' && Intl.Segmenter ? new Intl.Segmenter('hi', { granularity: 'grapheme' }) : null, letters = (s) => seg ? [...seg.segment(s)].map((x) => x.segment) : Array.from(s);     // never cuts a Hindi or Gujarati letter in half
  let lane = null;                                  // set while a headline is drawn into the column the layout gives it
  const left = () => lane ? lane.align !== 'center' : T.align === 'left';
  /** headline-zone drawing: the layout of the film (runtime frame) moves it to its own place; everything else stays where the scene put it */
  const zone = (fn, y0) => (text, o = {}) => {
    const q = KIT.fr?.head, c = q && (o.y ?? y0) <= 610 ? KIT.ctx.top : g(); if (c === g()) return S(fn)(text, o);
    const keep = { ink: T.ink, sub: T.sub, accent: T.accent, halo: T.halo }; if (q.color) { const dark = q.color === '#ffffff'; Object.assign(T, { ink: q.color, sub: q.color + 'd0', accent: q.color, halo: dark ? '0,0,0' : '255,255,255' }); }
    c.save(); lane = q; try { c.setTransform(q.s, 0, 0, q.s, q.align === 'center' ? q.x - 540 * q.s : q.x - 100 * q.s, q.y - 226 * q.s); return fn(c, text, { ...o, maxW: Math.min(o.maxW || q.w / q.s, q.w / q.s), center: q.align === 'center' && o.center }); } finally { lane = null; Object.assign(T, keep); c.restore(); }
  };

  /** a colour that comes from the picture, made dark or light enough for the ground the words stand on (a mint label on a beige page cannot be read) */
  const clear = (col) => { if (!lane) return col; const l = (x) => new THREE.Color(x).getHSL({}, THREE.SRGBColorSpace), ink = l(T.ink).l, q = l(col); if (ink < .4 && q.l > .46) q.l = .34; else if (ink > .7 && q.l < .4) q.l = .62; else return col; return '#' + new THREE.Color().setHSL(q.h, q.s, q.l, THREE.SRGBColorSpace).getHexString(); };

  /** small tracked label, e.g. "DAY 7" / "ADEN, 1949". Its shape belongs to the look */
  const kicker = zone((c, text, o = {}) => {
    const k = clamp(o.k ?? 1); if (!text || k <= 0) return; const s = o.size || 34, up = latin(text) ? text.toUpperCase() : text, kind = o.kind || T.kick, col = kind === 'tape' || kind === 'pill' ? o.color || T.accent : clear(o.color || T.accent), mono = /Mono/.test(T.head);
    const f = fitText(c, up, 700, s, 1, 700, mono ? T.head : T.label); track(c, 3); c.font = f.font; const tw = c.measureText(f.lines[0] || '').width, pad = kind === 'pill' ? 74 : kind === 'tape' || kind === 'stamp' ? 52 : kind === 'bar' ? 30 : 0, w = tw + pad, h = s * 1.95, x = left() ? 100 : (W - w) / 2, y = o.y ?? 226, e = ease.out(k), tx = x + (kind === 'pill' ? 54 : kind === 'bar' ? 30 : pad / 2), ty = y + h / 2 + 2;
    c.textBaseline = 'middle'; c.textAlign = 'left'; c.globalAlpha = Math.min(1, e * 1.4);
    if (kind === 'pill') { c.translate(0, (1 - e) * -18); c.fillStyle = o.bg || (T.light ? T.chip : 'rgba(8,12,22,.62)'); c.beginPath(); c.roundRect(x, y, w, h, h / 2); c.fill(); c.lineWidth = 2; c.strokeStyle = o.line || (T.light ? T.ink + '30' : 'rgba(255,255,255,.18)'); c.stroke(); c.fillStyle = col; c.beginPath(); c.arc(x + 32, y + h / 2, 8, 0, 7); c.fill(); c.fillStyle = T.light ? T.chipInk : '#fff'; }
    else if (kind === 'tape') { c.beginPath(); c.rect(x, y, w * e, h); c.clip(); c.fillStyle = col; c.fillRect(x, y, w, h); c.fillStyle = new THREE.Color(col).getHSL({}, THREE.SRGBColorSpace).l > .56 ? '#0b0b0d' : '#fff'; }
    else if (kind === 'stamp') { c.translate(x + w / 2, y + h / 2); c.scale(1 + (1 - e) * .5, 1 + (1 - e) * .5); c.translate(-x - w / 2, -y - h / 2); shade(c, .5, 10); c.lineWidth = 3; c.strokeStyle = col; c.strokeRect(x + 2, y + 6, w - 4, h - 12); c.fillStyle = col; }
    else if (kind === 'bar') { c.fillStyle = col; const bh = (h - 18) * e; c.fillRect(x, y + h / 2 - bh / 2, 9, bh); shade(c, .7, 14); c.fillStyle = T.ink; c.translate((1 - e) * -20, 0); }
    else if (kind === 'line') { shade(c, .6, 12); const L = 74 * e; c.fillStyle = col; c.fillRect(x - 24 - L, y + h / 2, L, 3); if (!left()) c.fillRect(x + w + 24, y + h / 2, L, 3); c.fillStyle = col; }
    else { shade(c, .6, 14); c.fillStyle = col; c.translate(0, (1 - e) * 14); }
    c.fillText(f.lines[0] || '', tx, ty); box(x, y, w, h, 'badge', text);
  }, 226);

  /** one huge number that counts up, with a unit and a label under it */
  const big = zone((c, value, o = {}) => {
    const k = clamp(o.k ?? 1); if (value == null || value === '' || k <= 0) return; const raw = String(value), m = raw.match(/^([^\d]*)([\d][\d,]*\.?\d*)(.*)$/); let txt = raw;
    if (m && !o.static) { const n = parseFloat(m[2].replace(/,/g, '')), dec = (m[2].split('.')[1] || '').length, year = /^\d{4}$/.test(m[2]) && !m[2].includes(',') && n > 999 && n < 2200 && !m[3].trim(); const q = ease.out(k * 1.05), v = year ? Math.round(n - (1 - q) * 40) : n * q; txt = m[1] + (year ? String(v) : v.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec })) + m[3]; }
    const size = (o.size || 190) * (T.size > 1 ? 1.06 : T.size), fin = fitText(c, raw, (lane ? lane.w / lane.s : 860) * (o.unit ? .76 : 1), size, 1, T.weight, T.num); track(c, -size * .02); c.font = fin.font; const w0 = c.measureText(txt).width; let uw = 0; const us = fin.size * .38;
    if (o.unit) { track(c, 0); c.font = `${T.weight} ${us}px ${T.num}, ${F}`; uw = c.measureText(o.unit).width + 18; track(c, -size * .02); }
    const y = o.y ?? 312, x = left() ? 100 : (W - w0 - uw) / 2, ox = left() ? 100 : W / 2, a = ease.out(k * 4); c.globalAlpha = a; const sc = 1 + (1 - ease.out(k * 3)) * .12; c.translate(ox, y + fin.size / 2); c.scale(sc, sc); c.translate(-ox, -y - fin.size / 2);
    shade(c, .6, 30); c.textBaseline = 'alphabetic'; c.textAlign = 'left'; c.font = fin.font; c.fillStyle = o.color && !T.light ? o.color : T.ink; c.fillText(txt, x, y + fin.size * .82); if (o.unit) { track(c, 0); c.font = `${T.weight} ${us}px ${T.num}, ${F}`; c.fillStyle = o.unitColor || T.accent; c.fillText(o.unit, x + w0 + 18, y + fin.size * .82); }
    let h = fin.size; if (o.label) { track(c, 0); const l = fitText(c, o.label, lane ? lane.w / lane.s : 800, o.labelSize || 42, 2, 700, T.label); c.font = l.font; c.textAlign = left() ? 'left' : 'center'; c.textBaseline = 'top'; c.fillStyle = o.labelColor || T.sub; l.lines.forEach((s, i) => c.fillText(s, left() ? 104 : W / 2, y + fin.size * 1.07 + i * l.lh)); h += l.lines.length * l.lh; }
    box(Math.max(100, x), y, Math.min(880, w0 + uw), h, 'stat', raw);
  }, 312);

  /** headline: 1-2 strong lines, brought in the way the look moves (rise, wipe, pop, type, blur, slam) */
  const head = zone((c, text, o = {}) => {
    const k = clamp(o.k ?? 1); if (!text || k <= 0) return; text = caps(String(text)); const fam = o.font || T.head, wt = o.font ? 800 : T.weight, size = (o.size || 92) * (o.font ? 1 : T.size); let f = fitText(c, text, o.maxW || 860, size, o.lines || 2, wt, fam);
    if (f.lines.length > 1) for (let w = f.width; w > 260; w -= 24) { const q = fitText(c, text, w, f.size, f.lines.length, wt, fam); if (q.size < f.size) break; f = q; }
    track(c, o.font ? -1.5 : T.track); c.font = f.font; c.textAlign = 'left'; c.textBaseline = 'top'; const y = o.y ?? 322, L = left() && !o.center, anim = o.anim || T.anims[hash(KIT.ctx.shotId + text) % T.anims.length], col = o.color && !T.light ? o.color : T.ink, x0 = f.lines.map((l) => L ? 100 : (W - c.measureText(l).width) / 2); let n = 0; const total = f.lines.reduce((a, l) => a + (anim === 'pop' ? l.split(' ').length : letters(l).length), 0);
    f.lines.forEach((l, i) => {
      const q = ease.out(k * 1.6 - i * .25), Y = y + i * f.lh; c.save(); shade(c, .65, 28); c.fillStyle = col;
      if (anim === 'type') { const S2 = letters(l), shown = clamp(k * 1.15 * total - n, 0, S2.length); n += S2.length; c.fillText(S2.slice(0, Math.floor(shown)).join(''), x0[i], Y); if (k < 1 && shown > 0 && shown < S2.length) { c.fillStyle = T.accent; c.fillRect(x0[i] + c.measureText(S2.slice(0, Math.floor(shown)).join('')).width + 6, Y + f.size * .08, f.size * .09, f.size * .86); } }
      else if (anim === 'pop') { let x = x0[i]; for (const w of l.split(' ')) { const e = ease.back(clamp(k * 1.7 * total / 2.4 - n * .55)), ww = c.measureText(w).width; n++; if (e > .01) { c.save(); c.globalAlpha = clamp(e * 1.5); c.translate(x + ww / 2, Y + f.size / 2); c.scale(e, e); c.fillText(w, -ww / 2, -f.size / 2); c.restore(); } x += c.measureText(w + ' ').width; } }
      else if (anim === 'wipe') { const ww = c.measureText(l).width; c.beginPath(); c.rect(x0[i] - 40, Y - 30, (ww + 80) * q, f.lh + 60); c.clip(); c.fillText(l, x0[i], Y); }
      else if (anim === 'blur') { c.globalAlpha = q; if (q < .99) c.filter = `blur(${((1 - q) * 20).toFixed(1)}px)`; const ww = c.measureText(l).width, s = 1 + (1 - q) * .12; c.translate(x0[i] + ww / 2, Y); c.scale(s, 1); c.fillText(l, -ww / 2, 0); }
      else if (anim === 'slam') { const ww = c.measureText(l).width, s = 1 + (1 - q) * .7; c.globalAlpha = clamp(q * 1.6); c.translate(x0[i] + ww / 2, Y + f.size / 2); c.scale(s, s); c.fillText(l, -ww / 2, -f.size / 2); }
      else { c.globalAlpha = q; c.fillText(l, x0[i], Y + (1 - q) * 34); }
      c.restore();
    });
    const w = Math.min(880, f.width); box(L ? 100 : (W - w) / 2, y, w, f.lines.length * f.lh, 'title', text);
  }, 322);

  /** thin leader line from a 3D point to a clean label */
  const tag = S((c, target, title, o = {}) => {
    const k = clamp(o.k ?? 1); if (!title || k <= 0) return; let px, py; if (Array.isArray(target)) [px, py] = target; else { const v = v3(target).project(KIT.ctx.camera); if (v.z > 1) return; px = (v.x + 1) / 2 * W; py = (1 - v.y) / 2 * 1920; }
    px = clamp(px, 70, 1010); py = clamp(py, 420, 1290); const col = o.color || T.accent, f = fitText(c, title, 400, (o.size || 44) * Math.min(1.08, T.size), 1, T.weight, T.head), sf = o.sub ? fitText(c, o.sub, 400, 30, 2, 500, T.label) : null;
    const w = Math.max(f.width, sf?.width || 0) + 48, h = f.lh + (sf ? sf.lines.length * sf.lh : 0) + 30, side = o.side || (px < 540 ? 'right' : 'left'); const x = side === 'right' ? clamp(980 - w, 100, 980) : 100, y = clamp((o.y ?? py - 250), 430, 1270 - h), ax = side === 'right' ? x : x + w, ay = y + h / 2, q = ease.inOut(clamp(k * 1.8));
    c.lineWidth = 3; c.strokeStyle = col; shade(c, .5, 8); const bx = side === 'right' ? Math.min(ax - 26, Math.max(px + 20, ax - 90)) : Math.max(ax + 26, Math.min(px - 20, ax + 90)); c.beginPath(); c.moveTo(px, py); const q1 = clamp(q / .7), q2 = clamp((q - .7) / .3); c.lineTo(lerp(px, bx, q1), lerp(py, ay, q1)); if (q2) c.lineTo(lerp(bx, ax, q2), ay); c.stroke();
    c.fillStyle = col; c.beginPath(); c.arc(px, py, 8, 0, 7); c.fill(); c.globalAlpha = .5 * (1 - (k * 3 % 1)); c.beginPath(); c.arc(px, py, 12 + (k * 3 % 1) * 26, 0, 7); c.stroke();
    const a = ease.out((k - .4) * 2.4); if (a <= 0) return; c.globalAlpha = a; c.fillStyle = T.chip; c.beginPath(); c.roundRect(x, y, w, h, T.kick === 'pill' ? 14 : 4); c.fill(); c.fillStyle = col; c.beginPath(); c.roundRect(side === 'right' ? x : x + w - 7, y + 12, 7, h - 24, 4); c.fill();
    c.shadowColor = 'transparent'; c.textAlign = 'left'; c.textBaseline = 'top'; c.font = f.font; c.fillStyle = T.chipInk; c.fillText(f.lines[0], x + 26, y + 17); if (sf) { c.font = sf.font; c.fillStyle = T.sub; sf.lines.forEach((l, i) => c.fillText(l, x + 26, y + 15 + f.lh + i * sf.lh)); } box(x, y, w, h, 'callout', title);
  });

  /** plain label chip at a fixed place */
  const chip = S((c, text, x, y, o = {}) => { const k = clamp(o.k ?? 1); if (!text || k <= 0) return; const f = fitText(c, text, 420, (o.size || 42) * Math.min(1.08, T.size), 1, T.weight, T.head), w = f.width + 74, h = f.lh + 26; if (o.center) x -= w / 2; const q = KIT.wide, a = q ? q.x0 + 60 : 100, z = q ? q.x1 - 60 : 980; if (x <= a - w * .7 || x >= z - w * .3) return; x = clamp(x, a, z - w); y = clamp(y, 224, 1496 - h); c.globalAlpha = ease.out(k); c.translate((1 - ease.out(k)) * -30, 0); c.fillStyle = T.chip; c.beginPath(); c.roundRect(x, y, w, h, T.kick === 'pill' ? 14 : 4); c.fill(); c.fillStyle = o.color || T.accent; c.beginPath(); c.arc(x + 30, y + h / 2, 9, 0, 7); c.fill(); c.font = f.font; c.fillStyle = T.chipInk; c.textBaseline = 'middle'; c.fillText(f.lines[0], x + 52, y + h / 2 + 2); box(x, y, w, h, 'callout', text); });

  /** animated line graph with a glowing head; values are any numbers */
  const graph = S((c, vals, o = {}) => {
    const k = ease.inOut(clamp(o.k ?? 1)), x = 130, w = 820, y = o.y ?? 330, h = o.h || 330, col = o.color || T.accent; if ((o.k ?? 1) <= 0) return; const mx = Math.max(...vals), mn = Math.min(...vals), P = (u) => { const i = Math.min(vals.length - 2, Math.floor(u)), f = u - i, s = f * f * (3 - 2 * f); return [x + u / (vals.length - 1) * w, y + h - 20 - (lerp(vals[i], vals[i + 1], s) - mn) / (mx - mn || 1) * (h - 60)]; };
    c.globalAlpha = Math.min(1, (o.k ?? 1) * 6); c.strokeStyle = T.light ? T.ink + '26' : 'rgba(255,255,255,.14)'; c.lineWidth = 2; for (let i = 0; i < 4; i++) { c.beginPath(); c.moveTo(x, y + 20 + i * (h - 40) / 3); c.lineTo(x + w, y + 20 + i * (h - 40) / 3); c.stroke(); }
    const N = 90, end = k * (vals.length - 1); c.beginPath(); for (let i = 0; i <= N; i++) { const p = P(end * i / N); i ? c.lineTo(...p) : c.moveTo(...p); } const tip = P(end); c.save(); c.lineTo(tip[0], y + h); c.lineTo(x, y + h); const gr = c.createLinearGradient(0, y, 0, y + h); gr.addColorStop(0, col + '66'); gr.addColorStop(1, col + '00'); c.fillStyle = gr; c.fill(); c.restore();
    c.beginPath(); for (let i = 0; i <= N; i++) { const p = P(end * i / N); i ? c.lineTo(...p) : c.moveTo(...p); } c.lineWidth = 9; c.lineCap = c.lineJoin = 'round'; c.strokeStyle = col; c.shadowColor = col; c.shadowBlur = 22; c.stroke(); c.fillStyle = T.light ? T.ink : '#fff'; c.beginPath(); c.arc(...tip, 13, 0, 7); c.fill(); box(x, y, w, h, 'graph', o.label || 'graph');
  });

  const shadeWide = (c, top, bot) => { const v = T.veil, w = KIT.wide; if (w.veil === 'none') return; const a = Math.min(.94, top * (T.light ? 1.3 : 1.12)); c.setTransform(1, 0, 0, 1, 0, 0); if (w.side) { const x0 = w.side < 0 ? 0 : w.W, x1 = w.side < 0 ? 1180 : w.W - 1180, q = c.createLinearGradient(x0, 0, x1, 0); q.addColorStop(0, `rgba(${v},${a})`); q.addColorStop(.55, `rgba(${v},${a * .72})`); q.addColorStop(1, `rgba(${v},0)`); c.fillStyle = q; c.fillRect(Math.min(x0, x1), 0, 1180, w.H); } const q = c.createLinearGradient(0, 700, 0, w.H); q.addColorStop(0, `rgba(${v},0)`); q.addColorStop(1, `rgba(${v},${Math.min(.9, bot * 1.1)})`); c.fillStyle = q; c.fillRect(0, 700, w.W, w.H - 700); };
  /** soft darkening behind the headline and caption zones so text always reads */
  const veil = S((c, top = .5, bot = .55) => { const kind = KIT.fr?.veil || 'top'; if (kind === 'none') return; if (kind === 'low' || kind === 'foot') { const v = T.veil, fr = KIT.fr, y0 = kind === 'low' ? fr.H * .4 : fr.H * .62; c.setTransform(1, 0, 0, 1, 0, 0); const q = c.createLinearGradient(0, y0, 0, fr.H); q.addColorStop(0, `rgba(${v},0)`); q.addColorStop(kind === 'low' ? .3 : .6, `rgba(${v},${kind === 'low' ? .74 : bot * .8})`); q.addColorStop(1, `rgba(${v},${Math.min(.95, bot * 1.3)})`); c.fillStyle = q; c.fillRect(0, y0, fr.W, fr.H - y0); return; } if (KIT.wide) return shadeWide(c, top, bot); const v = T.veil, z = T.light ? 1.25 : 1, E = T.light ? 740 : 620; let q = c.createLinearGradient(0, 0, 0, E); q.addColorStop(0, `rgba(${v},${Math.min(.96, top * z)})`); q.addColorStop(T.light ? .68 : .5, `rgba(${v},${top * (T.light ? .95 : .5)})`); q.addColorStop(1, `rgba(${v},0)`); c.fillStyle = q; c.fillRect(-700, -700, W + 1400, E + 700); q = c.createLinearGradient(0, 1180, 0, 1920); q.addColorStop(0, `rgba(${v},0)`); q.addColorStop(1, `rgba(${v},${bot})`); c.fillStyle = q; c.fillRect(-700, 1180, W + 1400, 1500); });

  return { T, apply, kicker, big, head, tag, chip, graph, veil, shade, letters, S, box, get ctx() { return g(); } };
})();

// ---------------------------------------------------------------- stage helpers
KIT.stage = (() => {
  let env = null, dotTex = null;
  /** soft studio reflections, built once per page */
  const environment = () => { if (!env) { const p = new THREE.PMREMGenerator(KIT.renderer); env = p.fromScene(new THREE.RoomEnvironment(), .04).texture; env.userData = { shared: true }; } return env; };
  const dot = () => dotTex || (dotTex = canvasTex(64, 64, (g) => { const r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.35, 'rgba(255,255,255,.55)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64); }));
  /** radial gradient backdrop */
  const backdrop = (inner, outer, cx = .5, cy = .42) => { KIT.ctx.scene.background = canvasTex(270, 480, (g) => { const r = g.createRadialGradient(270 * cx, 480 * cy, 0, 270 * cx, 480 * cy, 330); r.addColorStop(0, inner); r.addColorStop(1, outer); g.fillStyle = r; g.fillRect(0, 0, 270, 480); }); };
  /** key + rim + fill, colours per theme */
  const lights = (o = {}) => { const s = KIT.ctx.scene; s.environment = environment(); s.environmentIntensity = o.env ?? .5; const add = (c, i, p) => { const l = new THREE.DirectionalLight(c, i); l.position.set(...p); s.add(l); s.add(l.target); return l; }; const L = { key: add(o.key || '#fff1e2', o.keyI ?? 2.4, [4, 7, 9]), rim: add(o.rim || '#7ed9ac', o.rimI ?? 3.2, [-7, 4, -7]), rim2: add(o.rim2 || o.rim || '#7ed9ac', o.rimI ?? 2.2, [8, 2, -6]) }; KIT.ctx.lit = true; return L; };
  /** drifting dust / bokeh: a field that follows the camera target */
  const dust = (n, o = {}) => {
    const R = rng(o.seed || 7), sp = o.spread || [16, 22, 12], base = new Float32Array(n * 3), ph = [], pos = new Float32Array(n * 3); for (let i = 0; i < n; i++) { for (let j = 0; j < 3; j++) base[i * 3 + j] = (R() - .5) * sp[j] + (o.at?.[j] || 0); ph.push([R() * 7, R() * 7, .3 + R()]); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); const m = new THREE.Points(g, new THREE.PointsMaterial({ size: o.size || .09, map: dot(), color: o.color || '#9fdcff', transparent: true, opacity: o.opacity ?? .55, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true })); m.frustumCulled = false; KIT.ctx.scene.add(m);
    const up = (t) => { for (let i = 0; i < n; i++) { pos[i * 3] = base[i * 3] + Math.sin(t * .22 * ph[i][2] + ph[i][0]) * .5; pos[i * 3 + 1] = base[i * 3 + 1] + ((t * (o.rise ?? .12) * ph[i][2] + ph[i][1]) % 2 - 1) * .8; pos[i * 3 + 2] = base[i * 3 + 2] + Math.cos(t * .19 * ph[i][2] + ph[i][1]) * .5; } g.attributes.position.needsUpdate = true; }; KIT.ctx.track({ update: up }); up(0); return m;
  };
  /** glowing particles running along a curve: blood, sugar, signals */
  const stream = (curve, n, o = {}) => {
    const R = rng(o.seed || 5), A = Array.from({ length: n }, () => [R(), (R() - .5), (R() - .5), .7 + R() * .6]), pos = new Float32Array(n * 3), g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const m = new THREE.Points(g, new THREE.PointsMaterial({ size: o.size || .16, map: dot(), color: o.color || '#ffcf5a', transparent: true, opacity: o.opacity ?? .95, depthWrite: false, depthTest: o.depthTest ?? false, blending: THREE.AdditiveBlending })); m.frustumCulled = false; m.renderOrder = 60; KIT.ctx.scene.add(m); const w = o.width ?? .22, p = V();
    return (t, k = 1) => { for (let i = 0; i < n; i++) { const u = (A[i][0] + t * (o.speed ?? .28) * A[i][3]) % 1; curve.getPointAt(Math.min(.9999, u * Math.max(.001, k)), p); const s = w * Math.sin(Math.min(1, u * 5) * Math.PI / 2); pos[i * 3] = p.x + A[i][1] * s; pos[i * 3 + 1] = p.y + A[i][2] * s; pos[i * 3 + 2] = p.z + (A[i][1] - A[i][2]) * s; } g.attributes.position.needsUpdate = true; m.material.opacity = (o.opacity ?? .95) * clamp(k * 4); };
  };
  /** camera with a little human drift; the picture centre sits above the captions */
  const cam = (pos, look, fov, t, o = {}) => { const c = KIT.ctx.camera, d = o.drift ?? .5; const p = v3(pos), l = v3(look), dist = p.distanceTo(l) * .006 * d; const mo = KIT.ctx.motion, u = clamp(t / (KIT.ctx.dur || 4)), sd = KIT.ctx.index % 2 ? 1 : -1; if (mo === 'orbit') { const q = ease.inOut(u), a = sd * lerp(-.3, .2, q), v = p.clone().sub(l), up = Math.abs(v.y) > Math.hypot(v.x, v.z) * 1.6; v.applyAxisAngle(up ? V(0, 0, 1) : V(0, 1, 0), up ? a * .8 : a); p.copy(l).add(v); } if (mo === 'drop') { const e = 1 - ease.out(clamp(t / .8)), v = p.clone().sub(l); p.addScaledVector(v, e * .55 - .06 * u); p.y += e * v.length() * .32; } if (mo === 'creep') { const v = p.clone().sub(l); p.addScaledVector(v, -.16 * u + .06); } p.x += Math.sin(t * .9 + 1) * dist + Math.sin(t * 2.3) * dist * .3; p.y += Math.cos(t * .7) * dist; c.position.copy(p); c.fov = fov; c.near = .05; c.far = 900; c.lookAt(l); c.setViewOffset(1080, 1920, 0, o.shift ?? 70, 1080, 1920); c.updateProjectionMatrix(); c.updateMatrixWorld(true); };
  /** orbit placement: azimuth/elevation in degrees around a point */
  const orbit = (at, az, el, r) => { const a = az * Math.PI / 180, e = el * Math.PI / 180, c = v3(at); return V(c.x + Math.sin(a) * Math.cos(e) * r, c.y + Math.sin(e) * r, c.z + Math.cos(a) * Math.cos(e) * r); };
  return { environment, dot, backdrop, lights, dust, stream, cam, orbit };
})();
