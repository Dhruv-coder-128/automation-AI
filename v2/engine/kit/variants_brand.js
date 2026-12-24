// The channel in its own films: the title card after the opening of a long film ("intro") and the card every film ends with ("outro").
// Drawn flat and over the whole frame, without the layout, the camera and the medium of the film, so logo and name are always whole and sharp.
// The storyboard gets these two from vstudio/ends.py; the story writer never sees them. Four stagings each, the freshest one is chosen like for every scene.
'use strict';
(() => {
  const PI = Math.PI, lum = (c) => { const q = new THREE.Color(c).convertLinearToSRGB(); return .3 * q.r + .59 * q.g + .11 * q.b; }, on = (c) => lum(c) > .52 ? '#111216' : '#ffffff', mix = (a, b, k) => new THREE.Color(a).lerp(new THREE.Color(b), k).getStyle(), back = (x) => ease.back(clamp(x)), up = (x) => ease.out(clamp(x));
  const seg = Intl.Segmenter ? new Intl.Segmenter('hi', { granularity: 'grapheme' }) : null, parts = (s) => seg ? [...seg.segment(s)].map((x) => x.segment) : Array.from(s);
  /** everything one card needs: canvas, size, colours of this film */
  const card = (K) => { const g = KIT.ctx.art, W = g.canvas.width, H = g.canvas.height, L = KIT.look || {}, T = KIT.ui.T, th = L.th || {}, light = !!L.light, acc = T.accent; return { g, W, H, wide: W > H, T, light, acc, ink: light ? T.ink : '#ffffff', a: light ? th.in || '#f4efe4' : mix(th.in || '#22252e', '#000000', .25), b: light ? mix(th.in || '#f4efe4', th.out || '#d8cfbd', .7) : mix(th.out || '#0b0c10', '#000000', .35), pal: (L.pal || [acc]).slice(0, 4), logo: KIT.data.images.__logo, name: KIT.brand?.name || '', dir: (K.index + KIT.seed) % 2 ? 1 : -1 }; };
  const font = (c, px, w = c.T.weight) => `${w} ${px}px ${c.T.head}, 'Nirmala UI', ${KIT.FONT}`;
  const ground = (c) => { const { g, W, H } = c, q = g.createRadialGradient(W / 2, H * .45, 0, W / 2, H * .45, Math.hypot(W, H) * .56); q.addColorStop(0, c.a); q.addColorStop(1, c.b); g.fillStyle = q; g.fillRect(0, 0, W, H); };
  // what moves slowly behind the card, one per staging
  const MOTIF = {
    rays(c, t, x, y, k) { const { g } = c, R = Math.hypot(c.W, c.H); g.save(); g.translate(x, y); g.rotate(t * .06 * c.dir); g.fillStyle = c.acc; g.globalAlpha = (c.light ? .1 : .08) * k; for (let i = 0; i < 14; i++) { g.rotate(PI / 7); g.beginPath(); g.moveTo(0, 0); g.lineTo(R, -R * .11); g.lineTo(R, R * .11); g.fill(); } g.restore(); },
    rings(c, t, x, y, k) { const { g } = c, R = Math.hypot(c.W, c.H) * .6; g.save(); g.strokeStyle = c.acc; for (let i = 0; i < 7; i++) { const u = (i / 7 + t * .05) % 1; g.globalAlpha = (1 - u) * .3 * k; g.lineWidth = 2 + 5 * (1 - u); g.beginPath(); g.arc(x, y, 140 + u * R, 0, 2 * PI); g.stroke(); } g.restore(); },
    bands(c, t, x, y, k) { const { g, W, H } = c, w = Math.max(W, H) * .16; g.save(); g.translate(W / 2, H / 2); g.rotate(-.5 * c.dir); g.globalAlpha = (c.light ? .13 : .1) * k; g.fillStyle = c.acc; const o = t * 26 % (w * 2); for (let i = -9; i < 9; i++) g.fillRect(i * w * 2 + o, -2200, w, 4400); g.restore(); },
    dots(c, t, x, y, k) { const { g, W, H } = c, s = 72; g.save(); g.fillStyle = c.acc; g.globalAlpha = .34 * k; for (let j = 0; j * s < H + s; j++) for (let i = 0; i * s < W + s; i++) { const r = 4 + 5 * Math.sin(Math.hypot(i * s - x, j * s - y) * .009 - t * 2.2); if (r > .6) { g.beginPath(); g.arc(i * s + (j % 2 ? s / 2 : 0), j * s, r, 0, 2 * PI); g.fill(); } } g.restore(); },
  };
  const logo = (c, x, y, r, k, turn = 0) => { const { g } = c; if (k <= 0) return; g.save(); g.translate(x, y); g.rotate(turn); g.scale(k, k); g.shadowColor = `rgba(0,0,0,${c.light ? .3 : .55})`; g.shadowBlur = 46; g.shadowOffsetY = 16; g.fillStyle = c.acc; g.beginPath(); g.arc(0, 0, r + 9, 0, 2 * PI); g.fill(); g.shadowColor = 'transparent'; g.beginPath(); g.arc(0, 0, r, 0, 2 * PI); g.clip(); if (c.logo) g.drawImage(c.logo, -r, -r, 2 * r, 2 * r); else { g.fillStyle = c.b; g.fillRect(-r, -r, 2 * r, 2 * r); g.fillStyle = c.ink; g.font = font(c, r); g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText((parts(c.name)[0] || '▶').toUpperCase(), 0, r * .06); } g.restore(); };
  /** one or two lines, as big as they fit; how: rise (letter by letter), slide, wipe, drop */
  const words = (c, text, x, y, w, size, k, o = {}) => {
    text = String(text || '').trim(); if (!text || k <= 0) return 0; const { g } = c, f = fitText(g, text, w, size, o.lines || 1, o.weight || c.T.weight, c.T.head), n = f.lines.length; g.save(); g.font = f.font; g.fillStyle = o.color || c.ink; g.textBaseline = 'middle'; const left = o.align === 'left';
    f.lines.forEach((line, i) => { const yy = y + (i - (n - 1) / 2) * f.size * 1.18, full = g.measureText(line).width, x0 = left ? x : x - full / 2; g.textAlign = 'left';
      if (o.how === 'rise' && line.length < 40) { const L = parts(line); let run = ''; L.forEach((ch, j) => { const u = back((k * (1 + L.length * .09) - j * .09)), px = g.measureText(run).width; run += ch; if (u <= 0 || !ch.trim()) return; g.globalAlpha = clamp(u * 1.4); g.fillText(ch, x0 + px, yy + (1 - u) * f.size * .8); }); return; }
      const u = up(k); g.globalAlpha = o.how === 'wipe' ? 1 : u; if (o.how === 'wipe') { g.save(); g.beginPath(); g.rect(x0 - 20, yy - f.size, (full + 40) * u, f.size * 2); g.clip(); g.fillText(line, x0, yy); g.restore(); } else g.fillText(line, x0 + (o.how === 'slide' ? (1 - u) * 130 * c.dir : 0), yy + (o.how === 'drop' ? (u - 1) * f.size : 0)); });
    g.restore(); return f.size * 1.18 * n;
  };
  const rule = (c, x, y, w, k, left) => { const { g } = c; g.fillStyle = c.acc; const q = w * up(k); g.fillRect(left ? x : x - q / 2, y - 3, q, 6); };
  const bell = (c, x, y, s, turn, color) => { const { g } = c; g.save(); g.translate(x, y - s * .5); g.rotate(turn); g.translate(0, s * .5); g.fillStyle = color; g.beginPath(); g.moveTo(-s * .46, s * .28); g.quadraticCurveTo(-s * .32, s * .12, -s * .32, -s * .12); g.arc(0, -s * .14, s * .32, PI, 0); g.quadraticCurveTo(s * .32, s * .12, s * .46, s * .28); g.closePath(); g.fill(); g.beginPath(); g.arc(0, s * .36, s * .11, 0, 2 * PI); g.arc(0, -s * .48, s * .07, 0, 2 * PI); g.fill(); g.restore(); };
  const PRESS = 1.35;      // when the button is pressed; vstudio/ends.py puts the click there
  /** the subscribe button: pops in, is pressed by a pointer, then the bell rings beside it */
  const button = (c, t, x, y, s, square, follow) => {
    const { g } = c, k = back((t - .55) / .4); if (k <= 0) return; const hit = Math.max(0, 1 - Math.abs(t - PRESS) / .14), done = t > PRESS, w = 470 * s, h = 126 * s; g.save(); g.translate(x, y); g.scale(k * (1 - .08 * hit), k * (1 - .08 * hit)); g.shadowColor = 'rgba(0,0,0,.35)'; g.shadowBlur = 34; g.shadowOffsetY = 12; g.fillStyle = done ? (c.light ? '#1b1c20' : '#ffffff') : c.acc; g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, square ? 18 * s : h / 2); g.fill(); g.shadowColor = 'transparent';
    const ink = done ? (c.light ? '#ffffff' : '#111216') : on(c.acc), text = follow ? (done ? 'Following' : 'Follow') : done ? 'Subscribed' : 'Subscribe'; g.fillStyle = ink; g.font = `800 ${58 * s}px 'Inter Tight', Inter`; g.textBaseline = 'middle'; g.textAlign = 'center'; g.fillText(text, done ? -34 * s : 0, 3 * s);
    if (done && follow) { const q = 24 * s, bx = w / 2 - 66 * s; g.strokeStyle = ink; g.lineWidth = 11 * s; g.lineCap = g.lineJoin = 'round'; g.beginPath(); g.moveTo(bx - q, 0); g.lineTo(bx - q * .25, q * .7); g.lineTo(bx + q, -q * .75); g.stroke(); } else if (done) bell(c, w / 2 - 62 * s, 0, 52 * s, Math.sin((t - PRESS) * 17) * .42 * Math.exp(-(t - PRESS) * 1.5), ink); g.restore();
    const r = clamp((t - PRESS) / .55); if (r > 0 && r < 1) { g.save(); g.strokeStyle = c.acc; g.globalAlpha = 1 - r; g.lineWidth = 8 * (1 - r) + 1; g.beginPath(); g.roundRect(x - w / 2 - 80 * r * s, y - h / 2 - 80 * r * s, w + 160 * r * s, h + 160 * r * s, square ? 18 * s + 50 * r : h); g.stroke(); g.restore(); }
    const a = up((t - .85) / .42), b = 1 - clamp((t - PRESS - .3) / .3); if (a > 0 && b > 0) { const px = x + w * .3 + (1 - a) * 260, py = y + h * .3 + (1 - a) * 240, z = (1 - .14 * hit) * 3.1 * s; g.save(); g.globalAlpha = a * b; g.translate(px, py); g.scale(z, z); g.fillStyle = '#ffffff'; g.strokeStyle = '#111216'; g.lineWidth = 2; g.lineJoin = 'round'; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, 25); g.lineTo(6, 19.5); g.lineTo(10.4, 29); g.lineTo(14.6, 27); g.lineTo(10.4, 18); g.lineTo(18.4, 18); g.closePath(); g.fill(); g.stroke(); g.restore(); }
  };
  /** colour that leaves the screen at the start of the card */
  const reveal = (c, kind, t) => {
    const { g, W, H } = c, C = [c.acc, ...c.pal]; g.save();
    if (kind === 'bands') for (let i = 0; i < 5; i++) { const u = ease.inOut(clamp((t - i * .06) / .5)); if (u < 1) { g.fillStyle = C[i % C.length]; g.fillRect(c.dir > 0 ? W * u : 0, H / 5 * i, W * (1 - u), H / 5 + 1); } }
    if (kind === 'iris') { const u = up((t - .05) / .55), R = Math.hypot(W, H) / 2 * 1.05 * u; if (u < 1) { g.fillStyle = c.acc; g.beginPath(); g.rect(0, 0, W, H); g.arc(W / 2, H / 2, R, 0, 2 * PI, true); g.fill(); } }
    if (kind === 'tiles') { const s = W > H ? 240 : 216; for (let y = 0, j = 0; y < H; y += s, j++) for (let x = 0, i = 0; x < W; x += s, i++) { const u = ease.inOut(clamp((t - (i + j) * .035) / .32)); if (u < 1) { g.fillStyle = C[(i + j) % C.length]; const q = s * (1 - u) + 1; g.fillRect(x + (s - q) / 2, y + (s - q) / 2, q, q); } } }
    if (kind === 'doors') { const u = ease.inOut(clamp(t / .5)); if (u < 1) { g.fillStyle = c.acc; if (W > H) { g.fillRect(0, 0, W / 2 * (1 - u), H); g.fillRect(W / 2 * (1 + u), 0, W, H); } else { g.fillRect(0, 0, W, H / 2 * (1 - u)); g.fillRect(0, H / 2 * (1 + u), W, H); } } } g.restore();
  };
  const whole = (K, draw) => { const c = card(K); return (t, k) => { c.g.save(); c.g.setTransform(1, 0, 0, 1, 0, 0); ground(c); draw(c, t, k); c.g.restore(); }; };

  KIT.brandKit = { card, whole, words, ground, MOTIF, up, back, font, mix, on, parts };            // for the quiz, which is drawn the same way

  // ------------------------------------------------------------ the title card: logo, name of the channel, title of the film
  const intro = (motif, open, how, side) => (K, p) => whole(K, (c, t, k) => {
    const { W, H } = c, wide = c.wide, x = W / 2, r = wide ? 150 : 190, z = 1 + .035 * k; c.g.translate(x, H / 2); c.g.scale(z, z); c.g.translate(-x, -H / 2);
    if (side && wide) {                                  // logo on the left, words beside it
      const lx = 470, tx = 690, y = H / 2; MOTIF[motif](c, t, lx, y, up(t / .6)); logo(c, lx, y, 176, back((t - .12) / .5), (1 - up((t - .12) / .7)) * -1.6 * c.dir); words(c, c.name, tx, y - 88, 1060, 124, clamp((t - .35) / .6), { how, align: 'left' }); rule(c, tx, y + 8, 520, (t - .6) / .5, true); words(c, p.title, tx, y + 104, 1060, 62, (t - .75) / .5, { align: 'left', lines: 2, color: c.acc, how: 'slide' });
    } else { const y = wide ? 330 : 690; MOTIF[motif](c, t, x, y, up(t / .6)); logo(c, x, y, r, back((t - .1) / .5), how === 'rise' ? 0 : (1 - up((t - .1) / .7)) * 1.4 * c.dir); words(c, c.name, x, y + r + (wide ? 122 : 170), W * .84, wide ? 128 : 136, clamp((t - .35) / .6), { how }); rule(c, x, y + r + (wide ? 212 : 282), wide ? 420 : 380, (t - .6) / .5); words(c, p.title, x, y + r + (wide ? 308 : 420), W * (wide ? .72 : .82), wide ? 62 : 74, (t - .75) / .5, { lines: wide ? 2 : 3, color: c.acc, how: 'slide' }); }
    c.g.setTransform(1, 0, 0, 1, 0, 0); reveal(c, open, t);
  });
  const I = { medal: ['rays', 'iris', 'rise', 0], banner: ['bands', 'bands', 'slide', 1], tiles: ['dots', 'tiles', 'drop', 0], doors: ['rays', 'doors', 'wipe', 1] };

  // ------------------------------------------------------------ the end: who made this, the button, and for a film the place of the next one
  /** wide: the frame where YouTube's end screen puts the next video (a 16:9 field on the right); a picture of this film fills it until then */
  const next = (c, K, p, t) => {
    const { g } = c, k = back((t - .35) / .5), w = 800, h = 450, x = 1410, y = 520; if (k <= 0) return; words(c, p.next, x, y - h / 2 - 62, w, 52, (t - .6) / .4, { how: 'slide' }); g.save(); g.translate(x, y); g.scale(k, k); g.shadowColor = 'rgba(0,0,0,.4)'; g.shadowBlur = 50; g.shadowOffsetY = 18; g.fillStyle = c.acc; g.beginPath(); g.roundRect(-w / 2 - 8, -h / 2 - 8, w + 16, h + 16, 30); g.fill(); g.shadowColor = 'transparent'; g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, 24); g.clip(); g.fillStyle = c.light ? '#23242a' : c.b; g.fillRect(-w / 2, -h / 2, w, h);
    const im = KIT.data.images.__end; if (im) { const s = Math.max(w / im.width, h / im.height) * (1.04 + .012 * t); g.globalAlpha = .62; g.drawImage(im, -im.width * s / 2, -im.height * s * .42, im.width * s, im.height * s); g.globalAlpha = 1; } else { g.save(); g.globalAlpha = .5; g.fillStyle = c.acc; for (let i = -6; i < 7; i++) { g.save(); g.translate(i * 130 + (t * 24) % 130, 0); g.rotate(.5); g.fillRect(-26, -500, 52, 1000); g.restore(); } g.restore(); }
    const q = 1 + .05 * Math.sin(t * 3.4); g.scale(q, q); g.fillStyle = c.acc; g.beginPath(); g.arc(0, 0, 66, 0, 2 * PI); g.fill(); g.fillStyle = on(c.acc); g.beginPath(); g.moveTo(-20, -30); g.lineTo(34, 0); g.lineTo(-20, 30); g.fill(); g.restore();
  };
  /** a series: one box for every part. Seen ones have a tick, the next one is lit */
  const row = (c, p, t, x, y) => {
    const { g } = c, n = p.of, s = c.wide ? 74 : 112, q = c.wide ? 18 : 26, x0 = x - (n * s + (n - 1) * q) / 2; for (let i = 0; i < n; i++) { const k = back((t - .5 - i * .09) / .35), lit = i === p.part, seen = i < p.part; if (k <= 0) continue; const z = k * (lit ? 1.08 + .06 * Math.sin(t * 6) : 1);
      g.save(); g.translate(x0 + i * (s + q) + s / 2, y); g.scale(z, z); g.fillStyle = lit ? c.acc : c.light ? 'rgba(20,20,24,.1)' : 'rgba(255,255,255,.14)'; g.beginPath(); g.roundRect(-s / 2, -s / 2, s, s, s * .22); g.fill(); g.fillStyle = lit ? on(c.acc) : c.ink; g.globalAlpha = seen ? .75 : 1; g.font = `800 ${s * .5}px 'Inter Tight', Inter`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(i + 1), 0, s * .03);
      if (seen) { g.globalAlpha = 1; g.strokeStyle = c.acc; g.lineWidth = s * .09; g.lineCap = g.lineJoin = 'round'; g.beginPath(); g.moveTo(s * .2, -s * .34); g.lineTo(s * .33, -s * .22); g.lineTo(s * .54, -s * .5); g.stroke(); } g.restore(); }
  };
  const outro = (motif, open, how, square) => (K, p) => whole(K, (c, t) => {
    const { W, H } = c, x = c.wide ? 520 : W / 2, y = c.wide ? 320 : 640, r = c.wide ? 146 : 188, w = c.wide ? 820 : W * .82; MOTIF[motif](c, t, x, y, up(t / .5)); const beat = 1 + .02 * Math.sin(t * 4);
    logo(c, x, y, r, back((t - .05) / .45) * beat, how === 'wipe' ? (1 - up(t / .7)) * 2 * c.dir : 0); words(c, c.name, x, y + r + (c.wide ? 104 : 140), w, c.wide ? 104 : 126, clamp((t - .22) / .5), { how }); const down = p.over ? 104 : 0; if (p.over) words(c, p.over, x, y + r + 250, w, 46, (t - .35) / .4, {}); words(c, p.title, x, y + r + (c.wide ? 192 : 258) + down, w, c.wide ? 46 : 60, (t - .4) / .4, { lines: 2, color: c.acc, how: 'slide' }); button(c, t, x, y + r + (c.wide ? 330 : 440) + down, c.wide ? .92 : 1.12, square, p.follow); if (p.of > 1) row(c, p, t, x, y + r + (c.wide ? 460 : 608)); if (c.wide) next(c, K, p, t);
    reveal(c, open, t * 1.25);
  });
  const O = { rays: ['rays', 'iris', 'rise', 0], bands: ['bands', 'bands', 'slide', 1], dots: ['dots', 'tiles', 'drop', 0], rings: ['bands', 'doors', 'wipe', 1] };

  KIT.scene('intro', { dim: '2d', brand: true }, intro(...I.medal));
  KIT.scene('outro', { dim: '2d', brand: true }, outro(...O.rays));
  KIT.variant('intro', 'medal', { dim: '2d' }, intro(...I.medal));
  KIT.variant('intro', 'banner', { dim: '2d' }, intro(...I.banner));
  KIT.variant('intro', 'tiles', { dim: '2d' }, intro(...I.tiles));
  KIT.variant('intro', 'doors', { dim: '2d' }, intro(...I.doors));
  KIT.variant('outro', 'rays', { dim: '2d' }, outro(...O.rays));
  KIT.variant('outro', 'bands', { dim: '2d' }, outro(...O.bands));
  KIT.variant('outro', 'dots', { dim: '2d' }, outro(...O.dots));
  KIT.variant('outro', 'rings', { dim: '2d' }, outro(...O.rings));
})();
