// A piece of real film from a free archive (vstudio/clips.py): scene "clip". Its pictures are loaded shot by shot (VS.load in runtime.js).
// Drawn flat over the whole frame, without the medium and the layout of the film, so real footage stays real. Old films are small, so an upright video shows them in a
// window in front of their own blurred picture instead of blowing them up. Four stagings.
'use strict';
(() => {
  const PI = Math.PI, up = (x) => ease.out(clamp(x)), soft = document.createElement('canvas'); soft.width = 54; soft.height = 54;
  const setup = (K) => { const g = KIT.ctx.art, W = g.canvas.width, H = g.canvas.height, T = KIT.ui.T, F = KIT.data.clips?.[K.shot.id], still = KIT.data.images[K.shot.id]; if (!F?.length && !still) throw new Error('no clip'); return { g, W, H, wide: W > H, T, F, still, dir: (K.index + KIT.seed) % 2 ? 1 : -1, dur: K.dur, fps: K.shot.clip?.fps || 24 }; };
  /** the picture of this moment. A clip that is shorter than its sentence runs a little slower instead of standing still */
  const now = (c, t) => { if (!c.F?.length) return c.still; const v = Math.max(.6, Math.min(1, c.F.length / c.fps / c.dur)); return c.F[Math.min(c.F.length - 1, Math.floor(t * v * c.fps))]; };
  const cover = (c, im, x, y, w, h, z = 1, px = .5, py = .45) => { const s = Math.max(w / im.width, h / im.height) * z, a = im.width * s, b = im.height * s; c.g.drawImage(im, x - (a - w) * px, y - (b - h) * py, a, b); };
  const behind = (c, im, k = .42) => { const q = soft.getContext('2d'); q.filter = 'blur(1.5px)'; q.drawImage(im, 0, 0, 54, 54); q.filter = 'none'; c.g.imageSmoothingQuality = 'high'; c.g.drawImage(soft, 0, 0, c.W, c.H); c.g.fillStyle = `rgba(8,8,10,${1 - k})`; c.g.fillRect(0, 0, c.W, c.H); };
  /** name of what is seen, and the small sign that this is no drawing */
  const label = (c, p, t, x, y, w, left) => { const { g, T } = c, k = up((t - .15) / .4); if (k <= 0) return; g.save(); g.globalAlpha = k; g.textBaseline = 'middle'; g.textAlign = 'left'; g.font = `700 ${c.wide ? 28 : 34}px Inter, 'Nirmala UI'`; const tag = String(p.tag || 'File footage'), tw = g.measureText(tag).width, full = tw + 40, x0 = left ? x : x - full / 2; g.fillStyle = '#e8b23a'; g.beginPath(); g.arc(x0 + 11, y, 9 + 2 * Math.sin(t * 5), 0, 2 * PI); g.fill(); g.fillStyle = '#ffffff'; g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 10; g.fillText(tag, x0 + 34, y + 1);
    if (p.title) { const f = fitText(g, p.title, w, c.wide ? 74 : 86, 2, T.weight, T.head); g.font = f.font; f.lines.forEach((l, i) => { const m = g.measureText(l).width; g.fillText(l, (left ? x : x - m / 2) + (1 - k) * 60 * c.dir, y + (c.wide ? 66 : 80) + i * f.size * 1.12); }); } g.restore(); };
  const inside = (c, x, y, w, h, r, draw) => { const { g } = c; g.save(); g.beginPath(); g.roundRect(x, y, w, h, r); g.clip(); draw(); g.restore(); };
  const box = (c) => c.wide ? [500, 100, 1240, 770] : [50, 440, 980, 740];
  const make = (draw) => (K, p) => { const c = setup(K); return (t, k) => { const { g } = c; g.save(); g.setTransform(1, 0, 0, 1, 0, 0); draw(c, p, t, k, now(c, t)); g.restore(); }; };

  const plain = make((c, p, t, k, im) => {              // full width; upright: a tall window over the blurred picture
    const { g, W, H } = c; if (c.wide) cover(c, im, 0, 0, W, H, 1.02 + .05 * k); else { behind(c, im); const y = 330, h = 900; g.save(); g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 60; g.fillStyle = '#000'; g.fillRect(0, y, W, h); g.restore(); inside(c, 0, y, W, h, 0, () => cover(c, im, 0, y, W, h, 1.03 + .06 * k, c.dir > 0 ? .42 + .16 * k : .58 - .16 * k)); }
    const q = g.createLinearGradient(0, H * (c.wide ? .55 : 0), 0, H * (c.wide ? 1 : .2)); q.addColorStop(c.wide ? 0 : 1, 'rgba(0,0,0,0)'); q.addColorStop(c.wide ? 1 : 0, 'rgba(0,0,0,.6)'); g.fillStyle = q; g.fillRect(0, 0, W, H); label(c, p, t, c.wide ? 110 : W / 2, c.wide ? 110 : 190, c.wide ? 1000 : 860, c.wide);
  });
  const reel = make((c, p, t, k, im) => {               // a strip of film that runs through and stops
    const { g, W, H } = c; behind(c, im, .3); let [x, y, w, h] = box(c); const e = up(t / .7), o = (1 - e) * (h + 60) * 2, hole = 34, side = 78; g.save(); g.translate(W / 2, H / 2); g.rotate(.018 * c.dir + Math.sin(t * 9) * .0012); g.translate(-W / 2, -H / 2 + Math.sin(t * 21) * 1.6); g.fillStyle = '#0b0a09'; g.fillRect(x - side + 40, -80, w + 2 * side - 80, H + 160);
    for (let i = -1; i < 2; i++) inside(c, x + 40, y + i * (h + 60) + o, w - 80, h, 14, () => { g.globalAlpha = i ? .4 : 1; cover(c, im, x + 40, y + i * (h + 60) + o, w - 80, h, 1.02 + .04 * k); g.globalAlpha = 1; });
    g.fillStyle = '#e9e2d2'; for (let yy = -90 + (o % 74); yy < H + 90; yy += 74) for (const xx of [x - side + 58, x + w + side - 58 - hole]) { g.beginPath(); g.roundRect(xx, yy, hole, 44, 8); g.fill(); } g.restore(); label(c, p, t, c.wide ? 60 : W / 2, c.wide ? 70 : 190, c.wide ? 330 : 860, c.wide);
  });
  const tube = make((c, p, t, k, im) => {               // an old television that is switched on
    const { g, W, H } = c; behind(c, im, .22); const [x, y, w, h] = box(c), on = up((t - .05) / .35), hh = Math.max(6, h * on), b = 46; g.save(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 70; g.shadowOffsetY = 26; g.fillStyle = '#3a2b1f'; g.beginPath(); g.roundRect(x - b, y - b, w + 2 * b, h + 2 * b + 30, 60); g.fill(); g.restore(); g.strokeStyle = '#6a5040'; g.lineWidth = 5; g.beginPath(); g.roundRect(x - b + 9, y - b + 9, w + 2 * b - 18, h + 2 * b + 12, 52); g.stroke(); g.fillStyle = '#0a0a0b'; g.beginPath(); g.roundRect(x - 8, y - 8, w + 16, h + 16, 70); g.fill();
    inside(c, x, y + (h - hh) / 2, w, hh, Math.min(64, hh / 2), () => { cover(c, im, x, y, w, h, 1.04); g.fillStyle = 'rgba(0,0,0,.17)'; for (let yy = y; yy < y + h; yy += 7) g.fillRect(x, yy, w, 2.5); const s = g.createRadialGradient(x + w / 2, y + h / 2, h * .35, x + w / 2, y + h / 2, w * .68); s.addColorStop(0, 'rgba(0,0,0,0)'); s.addColorStop(1, 'rgba(0,0,0,.55)'); g.fillStyle = s; g.fillRect(x, y, w, h); g.fillStyle = `rgba(255,255,255,${.07 * (1 - on) * 12 > 1 ? 1 : .84 * (1 - on)})`; g.fillRect(x, y, w, h); const yy = y + (t * 160) % (h + 160) - 160; g.fillStyle = 'rgba(255,255,255,.045)'; g.fillRect(x, yy, w, 150); });
    label(c, p, t, c.wide ? 60 : W / 2, c.wide ? 70 : 170, c.wide ? 330 : 860, c.wide);
  });
  const screen = make((c, p, t, k, im) => {             // thrown on a wall by a projector, dust in the light
    const { g, W, H } = c, [x, y, w, h] = box(c), f = .94 + .06 * Math.sin(t * 31) * Math.sin(t * 13), e = up((t - .1) / .5); g.fillStyle = '#17130f'; g.fillRect(0, 0, W, H); const L = g.createRadialGradient(x + w / 2, y + h / 2, 100, x + w / 2, y + h / 2, Math.max(W, H) * .62); L.addColorStop(0, 'rgba(255,226,170,.34)'); L.addColorStop(1, 'rgba(255,226,170,0)'); g.fillStyle = L; g.fillRect(0, 0, W, H); g.save(); g.globalAlpha = .1; g.fillStyle = '#ffe6b5'; g.beginPath(); g.moveTo(W * (c.dir > 0 ? 1 : 0), H); g.lineTo(x, y); g.lineTo(x + w, y); g.fill(); g.restore();
    g.save(); g.globalAlpha = e * f; g.filter = `sepia(.35) contrast(1.05) blur(${((1 - e) * 14).toFixed(1)}px)`; inside(c, x, y, w, h, 10, () => cover(c, im, x, y, w, h, 1.03 + .05 * k)); g.restore(); const R = rng(Math.floor(t * 12) + 5); g.fillStyle = 'rgba(255,245,220,.5)'; for (let i = 0; i < 5; i++) g.fillRect(x + R() * w, y + R() * h, 2, 6 + R() * 30); const D = rng(8); for (let i = 0; i < 40; i++) { const a = D() * 6.3; g.globalAlpha = .12 + .3 * D(); g.beginPath(); g.arc((D() * W + Math.sin(t * .5 + a) * 40 + t * 12) % W, (D() * H - t * 14 * D() + H) % H, 1.5 + 2.5 * D(), 0, 2 * PI); g.fill(); } g.globalAlpha = 1; label(c, p, t, c.wide ? 60 : W / 2, c.wide ? 70 : 190, c.wide ? 330 : 860, c.wide);
  });
  KIT.scene('clip', { dim: '2d', whole: true }, plain);
  KIT.variant('clip', 'full', { dim: '2d' }, plain);
  KIT.variant('clip', 'reel', { dim: '2d' }, reel);
  KIT.variant('clip', 'tube', { dim: '2d' }, tube);
  KIT.variant('clip', 'screen', { dim: '2d' }, screen);
})();
