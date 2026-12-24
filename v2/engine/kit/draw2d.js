// 2D vector world on a 1080x1920 canvas for flat / stickman / collage / graph / documentary styles.
'use strict';
KIT.d = (() => {
  const g = () => KIT.ctx.art;
  const style = (fill, stroke, lw) => { const c = g(); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw || 8; c.lineJoin = c.lineCap = 'round'; c.stroke(); } };
  const d = {
    get ctx() { return g(); }, W: 1080, H: 1920,
    bg(c1, c2) { const c = g(); if (c2) { const gr = c.createLinearGradient(0, 0, 0, 1920); gr.addColorStop(0, c1); gr.addColorStop(1, c2); c.fillStyle = gr; } else c.fillStyle = c1; c.fillRect(-300, -300, 1680, 2520); },
    rect(x, y, w, h, fill, o = {}) { const c = g(); c.beginPath(); c.roundRect(x, y, w, h, o.r || 0); style(fill, o.stroke, o.lw); },
    circle(x, y, r, fill, o = {}) { const c = g(); c.beginPath(); c.arc(x, y, Math.max(0, r), 0, 7); style(fill, o.stroke, o.lw); },
    ellipse(x, y, rx, ry, fill, o = {}) { const c = g(); c.beginPath(); c.ellipse(x, y, Math.max(0, rx), Math.max(0, ry), o.rot || 0, 0, 7); style(fill, o.stroke, o.lw); },
    line(pts, stroke, lw = 8, o = {}) { const c = g(), k = o.k ?? 1; if (k <= 0) return; const len = []; let total = 0; for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); len.push(l); total += l; } let left = total * clamp(k); c.beginPath(); c.moveTo(...pts[0]); for (let i = 1; i < pts.length && left > 0; i++) { const q = Math.min(1, left / (len[i - 1] || 1)); c.lineTo(lerp(pts[i - 1][0], pts[i][0], q), lerp(pts[i - 1][1], pts[i][1], q)); left -= len[i - 1]; } if (o.dash) c.setLineDash(o.dash); style(null, stroke, lw); c.setLineDash([]); },
    poly(pts, fill, o = {}) { const c = g(); c.beginPath(); pts.forEach((p, i) => i ? c.lineTo(...p) : c.moveTo(...p)); c.closePath(); style(fill, o.stroke, o.lw); },
    // auto-wrapped, auto-shrunk, clamped to the safe zone; y is the vertical centre
    text(text, x, y, o = {}) { const c = g(); const f = fitText(c, text, Math.min(o.maxW || 860, 880), o.size || 64, o.lines || 3, o.weight || 800, o.font || 'Montserrat'); const align = o.align || 'center'; const left = align === 'center' ? x - f.width / 2 : align === 'right' ? x - f.width : x; const sl = clamp(left, KIT.SAFE.x0, Math.max(KIT.SAFE.x0, KIT.SAFE.x1 - f.width)); const th = f.lines.length * f.lh; const yy = clamp(y - th / 2, KIT.SAFE.y0, KIT.SAFE.y1 - th); c.font = f.font; c.textAlign = 'left'; c.textBaseline = 'top'; f.lines.forEach((l, i) => { const lw = c.measureText(l).width; const lx = sl + (align === 'center' ? (f.width - lw) / 2 : align === 'right' ? f.width - lw : 0); if (o.stroke) { c.lineWidth = o.lw || 10; c.strokeStyle = o.stroke; c.lineJoin = 'round'; c.strokeText(l, lx, yy + i * f.lh); } c.fillStyle = o.color || '#fff'; c.fillText(l, lx, yy + i * f.lh); }); KIT.ctx.boxes.push({ x: sl, y: yy, w: f.width, h: th, kind: 'text', text }); },
    save() { g().save(); }, restore() { g().restore(); },
    camera(t, o = {}) { const c = g(), k = ease.inOut(o.k ?? 0); const z = lerp(o.zoomFrom ?? 1, o.zoomTo ?? 1.08, k), x = lerp(o.from?.[0] ?? 540, o.to?.[0] ?? 540, k), y = lerp(o.from?.[1] ?? 960, o.to?.[1] ?? 960, k); c.translate(540, 960); c.scale(z, z); c.translate(-x, -y); },
    // stick person with a big head; (x, y) is between the feet, s=1 is ~580px tall
    stick(x, y, o = {}) {
      const c = g(), s = o.s ?? 1, t = o.t || 0, color = o.color || '#2f6bff', ink = o.ink || KIT.style.palette.ink || '#221c22', fill = o.head || '#fff', pose = o.pose || 'idle', flip = o.flip || 1;
      const sw = Math.sin(t * (pose === 'run' ? 12 : 7)), bob = pose === 'cheer' ? -Math.abs(Math.sin(t * 8)) * 40 : ['walk', 'run'].includes(pose) ? -Math.abs(Math.cos(t * (pose === 'run' ? 12 : 7))) * 16 : Math.sin(t * 3) * 4;
      c.save(); c.translate(x, y); c.scale(s * flip, s); c.lineCap = c.lineJoin = 'round';
      c.fillStyle = 'rgba(0,0,0,.18)'; c.beginPath(); c.ellipse(0, 6, 110, 20, 0, 0, 7); c.fill(); c.translate(0, bob);
      const hip = -170, sh = -300, hy = -440;
      let la = [[-70, -250], [-92, -180]], ra = [[70, -250], [92, -180]], ll = [[-38, -90], [-50, 0]], rl = [[38, -90], [50, 0]];
      if (pose === 'walk' || pose === 'run') { const a = sw * (pose === 'run' ? 90 : 55); ll = [[-a * .5 - 8, -90], [-a, Math.max(0, sw) * -30]]; rl = [[a * .5 + 8, -90], [a, Math.max(0, -sw) * -30]]; la = [[a * .7 - 30, -240], [a, -190]]; ra = [[-a * .7 + 30, -240], [-a, -190]]; }
      if (pose === 'cheer') { la = [[-100, -350], [-125, -440 + sw * 20]]; ra = [[100, -350], [125, -440 - sw * 20]]; }
      if (pose === 'point') ra = [[95, -300], [200, -318]];
      if (pose === 'wave') ra = [[100, -320], [120 + sw * 34, -420]];
      if (pose === 'shrug') { la = [[-80, -250], [-140, -320]]; ra = [[80, -250], [140, -320]]; }
      if (pose === 'think') ra = [[92, -250], [36, -350]];
      if (pose === 'shock' || pose === 'yell') { la = [[-110, -300], [-118, -400]]; ra = [[110, -300], [118, -400]]; }
      if (pose === 'sit') { ll = [[-110, -150], [-112, 0]]; rl = [[110, -150], [112, 0]]; }
      if (pose === 'talk') ra = [[86, -262], [138, -310 + sw * 22]];
      const limb = (a, b, w = 26) => { for (const [col, lw] of [[ink, w + 10], [color, w - 6]]) { c.strokeStyle = col; c.lineWidth = lw; c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0][0], b[0][1]); c.lineTo(b[1][0], b[1][1]); c.stroke(); } };
      limb([0, hip], ll); limb([0, hip], rl); limb([0, sh], [[0, -240], [0, hip]], 40); limb([0, sh + 14], la); limb([0, sh + 14], ra);
      c.fillStyle = fill; c.strokeStyle = ink; c.lineWidth = 14; c.beginPath(); c.arc(0, hy, 130, 0, 7); c.fill(); c.stroke();
      const face = o.face || 'smile'; c.scale(flip, 1); c.fillStyle = c.strokeStyle = ink; c.lineWidth = 12;
      const wide = face === 'shock' || face === 'scared';
      const eye = (ex) => { if (face === 'laugh') { c.beginPath(); c.arc(ex, hy - 6, 20, Math.PI * 1.1, Math.PI * 1.9); c.stroke(); return; } c.fillStyle = ink; c.beginPath(); c.arc(ex, hy - 16, wide ? 24 : 16, 0, 7); c.fill(); if (wide) { c.fillStyle = '#fff'; c.beginPath(); c.arc(ex + 5, hy - 21, 8, 0, 7); c.fill(); c.fillStyle = ink; } };
      eye(-46); eye(46);
      if (['angry', 'sad', 'scared', 'think'].includes(face)) { const v = face === 'angry' ? 20 : -16; c.beginPath(); c.moveTo(-76, hy - 60 - v / 2); c.lineTo(-24, hy - 56 + v / 2); c.moveTo(76, hy - 60 - v / 2); c.lineTo(24, hy - 56 + v / 2); c.stroke(); }
      const talking = o.talk && (KIT.words || []).some(([, a, b]) => t >= a && t <= b) && Math.floor(t * 9) % 2;
      c.beginPath();
      if (talking || wide) { c.ellipse(0, hy + 48, 24, talking ? 20 : 34, 0, 0, 7); c.fill(); }
      else if (face === 'sad') { c.arc(0, hy + 72, 36, Math.PI * 1.15, Math.PI * 1.85); c.stroke(); }
      else if (face === 'angry' || face === 'think') { c.moveTo(-32, hy + 48); c.lineTo(34, hy + 40); c.stroke(); }
      else { c.arc(0, hy + 22, 46, Math.PI * .12, Math.PI * .88); if (face === 'laugh' || face === 'happy') { c.closePath(); c.fill(); } else c.stroke(); }
      c.restore();
    },
    cloud(x, y, s = 1, color = '#fff') { const c = g(); c.fillStyle = color; c.beginPath(); for (const [dx, dy, r] of [[-70, 10, 55], [0, -18, 78], [76, 8, 58], [20, 28, 60], [-30, 28, 52]]) { c.moveTo(x + dx * s + r * s, y + dy * s); c.arc(x + dx * s, y + dy * s, r * s, 0, 7); } c.fill(); },
    stars(t = 0, n = 140, color = '#fff') { const R = rng(31), c = g(); for (let i = 0; i < n; i++) { const x = R() * 1080, y = R() * 1920, r = 1 + R() * 3; c.globalAlpha = .45 + .55 * Math.abs(Math.sin(t * (1 + R() * 2) + i)); d.circle(x, y, r, color); } c.globalAlpha = 1; },
    hills(y, color, amp = 90, phase = 0) { const pts = [[-300, 2200]]; for (let x = -300; x <= 1380; x += 40) pts.push([x, y + Math.sin(x / 230 + phase) * amp]); pts.push([1380, 2200]); d.poly(pts, color); },
    city(y, color = '#35463e', seed = 8, lit = true) { const R = rng(seed); for (let x = -40; x < 1120; x += 130) { const h = 220 + R() * 480; d.rect(x, y - h, 118, h + 500, color, { r: 6 }); if (lit) for (let yy = y - h + 30; yy < y - 30; yy += 56) for (let xx = x + 18; xx < x + 100; xx += 36) if (R() > .45) d.rect(xx, yy, 20, 28, '#ffd98a'); } },
    planet(x, y, r, color = '#4f8fe0', o = {}) { const c = g(); c.save(); c.shadowColor = color; c.shadowBlur = r * .35; d.circle(x, y, r, color); c.shadowBlur = 0; c.beginPath(); c.arc(x, y, r, 0, 7); c.clip(); const R = rng(o.seed || 5); for (let i = 0; i < 9; i++) d.ellipse(x + (R() - .5) * r * 1.8, y + (R() - .5) * r * 1.8, r * (.12 + R() * .25), r * (.07 + R() * .14), o.spots || 'rgba(255,255,255,.18)'); d.circle(x + r * .55, y + r * .25, r * 1.05, 'rgba(0,0,30,.38)'); c.restore(); if (o.ring) { c.strokeStyle = o.ring; c.lineWidth = r * .09; c.beginPath(); c.ellipse(x, y, r * 1.6, r * .36, -.3, -.12, Math.PI + .12); c.stroke(); } },
    paper(color = '#e9dfc8', seed = 6) { d.bg(color); const R = rng(seed), c = g(); for (let i = 0; i < 2600; i++) { c.fillStyle = R() > .5 ? 'rgba(90,70,40,.08)' : 'rgba(255,255,255,.14)'; c.fillRect(R() * 1080, R() * 1920, 2 + R() * 5, 1 + R() * 3); } },
    cutout(x, y, w, h, o = {}) { const c = g(), R = rng(o.seed || hash(`${x},${y},${w}`)); c.save(); c.translate(x + w / 2, y + h / 2); c.rotate((o.rot || 0) * Math.PI / 180); c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = 24; c.shadowOffsetY = 14; c.beginPath(); const n = 14; for (let i = 0; i <= n; i++) c.lineTo(-w / 2 + w * i / n, -h / 2 + (R() - .5) * 12); for (let i = 0; i <= n; i++) c.lineTo(w / 2 + (R() - .5) * 12, -h / 2 + h * i / n); for (let i = n; i >= 0; i--) c.lineTo(-w / 2 + w * i / n, h / 2 + (R() - .5) * 12); for (let i = n; i >= 0; i--) c.lineTo(-w / 2 + (R() - .5) * 12, -h / 2 + h * i / n); c.closePath(); c.fillStyle = o.color || '#fff'; c.fill(); c.restore(); },
    hasPhoto(name) { return !!KIT.data.images[name || KIT.ctx.shotId]; },
    // ken-burns photo around a focal point; very wide art is shown whole-ish over a blurred fill instead of a brutal zoom
    photo(name, o = {}) {
      const img = KIT.data.images[name]; if (!img) return false;
      const c = g(), r = o.rect || [0, 0, 1080, 1920], k = ease.inOut(o.k ?? 0), z = lerp(o.zoomFrom ?? 1.04, o.zoomTo ?? 1.16, k); const meta = KIT.data.focus[name] || [.5, .45];
      const fx = lerp(o.focusFrom?.[0] ?? meta[0], o.focusTo?.[0] ?? meta[0], k), fy = lerp(o.focusFrom?.[1] ?? meta[1], o.focusTo?.[1] ?? meta[1], k);
      /* up to 4:3 fills the frame (cropped around the focus); only panoramas float over a blur */ const wide = img.width / img.height > Math.max(1.45, (r[2] / r[3]) * 2.6) && !o.cover; c.save(); c.beginPath(); c.rect(r[0], r[1], r[2], r[3]); c.clip(); const filter = o.filter || 'none';
      const draw = (scale, cx, cy) => { const w = img.width * scale, h = img.height * scale; const x = clamp(r[0] + r[2] / 2 - cx * w, r[0] + r[2] - w, r[0]), y = clamp(r[1] + r[3] / 2 - cy * h, r[1] + r[3] - h, r[1]); c.drawImage(img, x, y, w, h); };
      if (wide) {
        // the blurred backdrop is made ONCE per image at low resolution (a per-frame 34px canvas blur cost ~17 s a frame)
        if (!img.__blur) { const b = document.createElement('canvas'); b.width = 96; b.height = Math.max(8, Math.round(96 * img.height / img.width)); const bc = b.getContext('2d'); bc.filter = 'blur(3px) brightness(.45)'; bc.drawImage(img, 0, 0, b.width, b.height); img.__blur = b; }
        const bs = Math.max(r[2] / img.width, r[3] / img.height) * 1.15, bw = img.width * bs, bh = img.height * bs;
        c.imageSmoothingQuality = 'high'; c.drawImage(img.__blur, clamp(r[0] + r[2] / 2 - fx * bw, r[0] + r[2] - bw, r[0]), clamp(r[1] + r[3] / 2 - fy * bh, r[1] + r[3] - bh, r[1]), bw, bh); c.filter = filter; const s = Math.min(r[3] * .62 / img.height, r[2] / img.width * 1.55) * z, w = img.width * s, h = img.height * s; c.drawImage(img, clamp(r[0] + r[2] / 2 - fx * w, r[0] + r[2] - w, r[0]), r[1] + r[3] * .46 - h / 2, w, h); }
      else { c.filter = filter; draw(Math.max(r[2] / img.width, r[3] / img.height) * z, fx, fy); }
      c.restore(); return true;
    },
  };
  return d;
})();
