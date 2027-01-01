// Deterministic frame server: VS.seek(shotId, frame) renders exactly that frame. No clocks, no accumulation.
'use strict';
// the satellite picture with a calm green sea instead of a loud blue one, which would not go with the looks
function greenSea(im) {
  const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); const I = g.getImageData(0, 0, c.width, c.height), d = I.data;
  for (let i = 0; i < d.length; i += 4) { const a = d[i], b = d[i + 1], e = d[i + 2], w = Math.max(0, Math.min(1, (e - Math.max(a, b * .96)) / (e * .22 + 1))); if (w > 0) { const l = .25 * a + .45 * b + .3 * e; d[i] += (l * .34 - a) * w; d[i + 1] += (l * .92 + 6 - b) * w; d[i + 2] += (l * .74 + 5 - e) * w; } }
  g.putImageData(I, 0, 0); return c;
}
// printed in one or two inks a red turns into dusty pink wherever it is thin: those prints use ochre instead
function inkOf(medium, c, light) {
  const k = new THREE.Color(c), h = k.getHSL({}, THREE.SRGBColorSpace); if (!['riso', 'duotone'].includes(medium) || (h.h > .085 && h.h < .92) || h.s < .25) return c;
  return '#' + k.setHSL(.098, .74, light ? .4 : .52, THREE.SRGBColorSpace).getHexString();
}
window.VS = (() => {
  const D = window.__DATA, WIDE = !!D.wide, W = WIDE ? 1920 : 1080, H = WIDE ? 1080 : 1920;
  // Long videos are 1920x1080. Scenes are always staged on the same 1080x1920 field; a wide film looks at that field through a wider window
  // (2400 x 1350 of its units, at .8 px each), so the set goes on to the left and right. The headline stands beside the picture instead of above it.
  const PX = .8, TOP = 170, FIT = { flow: [.7, 90], 'versus.plain': [.68, 100] }, MIDDLE = /^(title|quote|document)\.|^photo\.newspaper$|^portrait\.(dossier|poster)$/;
  if (WIDE) { const o = document.getElementById('out'); o.width = W; o.height = H; }
  const out = document.getElementById('out').getContext('2d');
  const mk = (w = W, h = H) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  const art = mk(), hud = mk(), top = mk(), small = mk(), glow = mk(W / 4, H / 4), copy = mk(), tiny = mk(27, 48), dimmed = mk(), mixed = mk();
  for (const c of [out.canvas, art, hud, top, small, glow, copy, tiny, dimmed, mixed]) c.plain = true;
  let renderer, gl, cur = null;
  const noise = mk(540, 960);
  { const g = noise.getContext('2d'), im = g.createImageData(540, 960), R = rng(99); for (let i = 0; i < im.data.length; i += 4) { const v = R() * 255; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; } g.putImageData(im, 0, 0); }

  async function ready() {
    KIT.style = D.style; KIT.seed = D.seed; KIT.cast = Object.fromEntries((D.cast || []).map((c) => [c.id, c]));
    KIT.data = { images: {}, main: D.main || null, focus: D.focus || {}, geo: D.geo || null, tone: D.tone || {}, toon: D.toon || null }; KIT.shots_info = D.shots; KIT.era = D.era || 0; KIT.brand = D.brand || null; KIT.look = D.style.art || null; KIT.ui.apply(KIT.look);
    KIT.recipes?.(D.shots); const lib = D.shots.map((s) => s.scene?.type).filter((x) => KIT.scenes[x]);
    await Promise.all(Object.entries(D.images || {}).map(([k, url]) => new Promise((ok) => { const i = new Image(); i.onload = () => { KIT.data.images[k] = k === '__world' ? greenSea(i) : i; ok(); }; i.onerror = () => { window.__errors.push('missing image ' + k); ok(); }; i.src = url; })));
    for (const f of ['800 60px Montserrat', '700 40px Inter', '500 40px Inter', "60px 'Archivo Black'", "500 30px 'JetBrains Mono'", '500 50px Newsreader', "700 50px 'Pixelify Sans'", '600 40px Poppins', "800 60px 'Inter Tight'"]) await document.fonts.load(f);
    await document.fonts.load("800 50px 'Nirmala UI'", 'अ ગ');
    gl = mk();
    renderer = new THREE.WebGLRenderer({ canvas: gl, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    renderer.setSize(W, H, false); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = D.style.look.exposure ?? 1; KIT.renderer = renderer;
    if (lib.some((x) => KIT.sceneMeta[x].anatomy)) await KIT.anatomy.load();
    if (lib.some((x) => KIT.sceneMeta[x].geo)) KIT.geo = await (await fetch('/assets/geo/countries.json')).json();
    if (lib.some((x) => KIT.sceneMeta[x].world) || D.shots.some((s) => KIT.varMeta[`${s.scene?.type}.${s.scene?.v}`]?.world)) await new Promise((ok) => { const i = new Image(); i.onload = () => { KIT.world_img = greenSea(i); ok(); }; i.onerror = ok; i.src = '/assets/geo/world.jpg'; });
  }

  function camApi(camera, ctx) {
    const set = (pos, look, fov) => {
      const p = v3(pos), b = ctx.bounds; if (b) { p.x = clamp(p.x, -b.x, b.x); p.z = Math.max(p.z, b.zBack + 2); p.y = Math.min(p.y, b.yMax); }
      camera.position.copy(p); if (fov) camera.fov = fov; camera.lookAt(v3(look)); camera.updateProjectionMatrix();
    };
    return {
      set,
      move(o, k, e = 'inOut') { const q = ease[e](k); set(v3(o.from).lerp(v3(o.to ?? o.from), q), v3(o.look ?? [0, 2, 0]).lerp(v3(o.lookTo ?? o.look ?? [0, 2, 0]), q), lerp(o.fov ?? 40, o.fovTo ?? o.fov ?? 40, q)); },
      orbit(center, o = {}, k = 0) { const c = v3(center), a = lerp(o.a0 ?? -20, o.a1 ?? 20, ease.inOut(k)) * Math.PI / 180, r = o.r ?? 14; set([c.x + Math.sin(a) * r, c.y + (o.h ?? 4), c.z + Math.cos(a) * r], c, o.fov ?? 40); },
      // keeps a person (or object/point) in frame: size xclose|close|medium|full|wide
      frame(target, o = {}, k = 0) {
        const isP = !!target.root, base = v3(isP ? target.root : target), s = isP ? target.root.scale.x : 1;
        const spec = { xclose: [1.9, 2.95], close: [2.8, 2.75], medium: [4.6, 2.25], full: [6.8, 1.8], wide: [12, 2.3] }[o.size || 'medium'] || [4.6, 2.25];
        const fov = o.fov ?? 38, a = (o.angle || 0) * Math.PI / 180;
        const dist = (o.dist ?? spec[0] / (2 * Math.tan(fov * Math.PI / 360))) * (1 + (o.pull || 0)) * s * (1 - (o.push ?? .08) * ease.inOut(k));
        const look = base.clone(); look.y += (o.lookY ?? spec[1]) * s - (isP ? 0 : spec[1]);
        set([look.x + Math.sin(a) * dist, look.y + (o.elev ?? .5) * s, look.z + Math.cos(a) * dist], look, fov);
      },
      shake(amp, t, from = 0, dur = .5) { const e = t - from; if (e < 0 || e > dur) return; const a = amp * (1 - e / dur); camera.position.x += Math.sin(e * 71) * a; camera.position.y += Math.cos(e * 59) * a; },
    };
  }

  // ---------------------------------------------------------------- the layout of a film
  // Scenes are staged on a 1080x1920 field. A frame says which part of that field is seen where (px = scale, x0/y0 = field point at the corner,
  // rect = window on the screen), where the headline column stands and where the captions run. D.style.dir.layout picks one per film (long films: one per chapter).
  let dir = D.style.dir || {};                       // the direction of the film; a chapter of a long film may bring its own (shot.dir)
  const CLEAN = !!D.clean;                           // a picture without a word on it, for the thumbnails
  const layoutOf = (shot) => shot.layout || dir.layout || (WIDE ? 'beside' : 'full');
  const wordy = (p) => ['kicker', 'title', 'value', 'label', 'sub', 'years', 'year'].some((k) => p[k] != null && p[k] !== '');
  // the scenes that show an organ inside the whole body: each one in a film looks from another side [degrees around, degrees up, distance]
  const TORSO = /^(organ\.(plain|dive|monitor)|travel\.(plain|ride)|body_graph\.(plain|gauge))$/, EYES = [[0, 0, 1], [54, -5, .84], [-24, 33, 1.04], [-68, 5, .94], [22, -25, .9], [-40, 14, 1.16], [80, 9, 1]];
  const OWN_TEXT = ['words', 'ratio', 'list', 'chat', 'news', 'cause', 'choice', 'hidden', 'meter'];            // they write in the picture themselves: no headline over them
  const HEADED = /^(list\.pillars|cause\.plain|hidden\.\w+)$/;            // and these write the name of the thing just shown as a headline
  function frame(shot, index, meta) {
    const p = shot.scene || {}, id = `${p.type}.${p.v || 'plain'}`, mid = MIDDLE.test(id), words = !mid && (wordy(p) || HEADED.test(id)), strong = words && (HEADED.test(id) || ['title', 'value', 'label', 'sub', 'years', 'year'].some((k) => p[k] != null && p[k] !== '')); let L = layoutOf(shot);
    if (meta?.brand || meta?.whole) return { L: 'full', px: 1, x0: 0, y0: 0, x1: W, veil: 'none', head: null, side: 0, cap: WIDE ? { x: 960, y: 1000, w: 1500 } : { x: 540, y: 0, w: 820 }, W, H };        // the channel's own cards draw the whole frame themselves
    if (WIDE) {
      const [px, y0] = FIT[id] || FIT[p.type] || [PX, TOP], full = meta?.full === true; if ((full || words && !strong) && (L === 'card' || L === 'split')) L = 'beside'; if ((!words || OWN_TEXT.includes(p.type)) && L === 'low') L = 'beside';
      const flip = index % 5 === 3 && !full && (L === 'beside' || L === 'cinema'), cx = !words && L !== 'card' && L !== 'split' || full || L === 'low' ? 960 : flip ? 670 : 1250, F = { L, px, W, H, x0: 540 - cx / px, y0, side: words ? (flip ? 1 : -1) : 0, veil: 'side', head: { x: flip ? 1170 : 140, y: 268, s: 1, align: 'left', w: 640 }, cap: { x: 960, y: 962, w: 1500 } };
      if (L === 'cinema') Object.assign(F, { rect: [0, 116, 1920, 848], bars: true, y0: y0 + 60, cap: { x: 960, y: 1022, w: 1500 }, head: { ...F.head, y: 300 } });
      if (L === 'card') { const q = words ? [800, 90, 1030, 780] : [330, 90, 1260, 780], s = px * .97; Object.assign(F, { rect: q, r: 34, back: true, px: s, x0: 540 - (q[0] + q[2] / 2) / s, y0: 860 - 480 / s, veil: 'none', cap: { x: 960, y: 975, w: 1600 }, head: { ...F.head, x: 110, y: 290 } }); }
      if (L === 'split') { const w = words ? 700 : 90; Object.assign(F, { rect: [w, 0, 1920 - w, 1080], panel: [0, 0, w, 1080], x0: 540 - (w + (1920 - w) / 2) / px, veil: 'none', cap: { x: w + (1920 - w) / 2, y: 975, w: 980 }, head: { ...F.head, x: 80, y: 300, w: 560 } }); }
      if (L === 'low') Object.assign(F, { veil: 'low', y0: y0 + 110, head: { x: 120, y: 640, s: .92, align: 'left', w: 900 }, side: -1 });
      if (CLEAN) { F.veil = 'none'; F.x0 = 540 - (shot.cx || 960) / F.px; }
      F.x1 = F.x0 + W / F.px; return F;
    }
    if (CLEAN) return { L: 'clean', px: 1, x0: 0, y0: shot.cy || 0, x1: 1080, veil: 'none', head: null, cap: { x: 540, y: 0, w: 820 }, W, H };
    const F = { L: 'full', px: 1, x0: 0, y0: 0, x1: 1080, veil: 'top', head: null, cap: { x: 540, y: 0, w: 820 }, W, H }; if (!s_lib(p) || L === 'full') return F;
    const s = .84, head = (x, y, k, align, w = 860, ink) => ({ x: align === 'center' ? 540 : x, y, s: k, align, w, ink }), al = KIT.ui.T.align === 'left' ? 'left' : 'center'; F.L = L;
    if (L === 'low') { if (meta?.full || !words || ['bars', 'split', 'chart', 'versus', 'duel', 'travel', 'organ_compare', 'scale', 'flow', 'steps', 'body_graph', 'body_clock', 'calendar', 'document', ...OWN_TEXT].includes(p.type)) return { ...F, L: 'full' }; return Object.assign(F, { y0: 215, veil: 'low', head: head(100, 960, .98, 'left') }); }
    if (L === 'card') return Object.assign(F, { px: .87, x0: 540 - 540 / .87, y0: -22, rect: strong ? [70, 402, 940, 876] : [70, 200, 940, 1078], r: 46, back: true, veil: 'none', head: head(82, 122, s, al) });
    if (L === 'tilt') return Object.assign(F, { px: .85, x0: 540 - 540 / .85, y0: -24, rect: strong ? [90, 424, 900, 840] : [90, 230, 900, 1034], r: 6, border: 18, rot: (index % 2 ? 1 : -1) * .042, back: 'blur', veil: 'none', head: head(82, 122, s, al) });
    if (L === 'cinema') return Object.assign(F, { y0: 60, rect: strong ? [0, 396, 1080, 876] : [0, 300, 1080, 972], bars: true, veil: 'none', head: head(90, 130, .8, al) });
    if (L === 'split') return strong && !meta?.full ? Object.assign(F, { px: .9, x0: -60, y0: -103, rect: [0, 560, 1080, 1360], panel: [0, 0, 1080, 560], veil: 'foot', head: head(100, 196, 1, 'left', 860, 'panel') }) : { ...F, L: 'full' };
    if (L === 'page') return Object.assign(F, { px: .9, x0: -60, y0: -72, rect: [54, 118, 972, 1500], page: true, back: true, head: head(120, 196, .92, 'left', 820) });
    if (L === 'rail') return Object.assign(F, { px: .92, x0: -108, y0: -108, rect: [112, 0, 968, 1920], rail: true, back: true, head: head(168, 214, .94, 'left', 800), cap: { x: 596, y: 0, w: 780 } });
    return F;
  }
  const s_lib = (p) => !!KIT.scenes[p.type];
  /** draws the whole frame itself, on a dark ground and with its own text near the edge */
  const isWhole = (p) => !!p && !KIT.sceneMeta[p.type]?.brand && !!(KIT.varMeta[`${p.type}.${p.v}`]?.whole || KIT.sceneMeta[p.type]?.whole);
  const onPicture = (c, F) => c.setTransform(F.px, 0, 0, F.px, -F.x0 * F.px, -F.y0 * F.px);

  // ---------------------------------------------------------------- how the camera and the edit behave
  /** moves the finished picture inside its window: {s: scale, r: roll, x, y, blur} */
  function move(s, t) {
    const m = dir.motion, d = s.index % 2 ? 1 : -1, dur = s.shot.dur, o = { s: 1, r: 0, x: 0, y: 0, blur: 0 }; if (!s.lib) return o;
    if (m === 'hand') { const n = (a, b) => Math.sin(t * a + s.index * 7) * .6 + Math.sin(t * b + s.index * 3) * .4; o.s = 1.055; o.x = n(1.7, 3.9) * 13; o.y = n(2.1, 4.7) * 11; o.r = n(1.3, 2.9) * .0085; }
    if (m === 'dutch') { const e = ease.inOut(t / dur); o.r = d * lerp(.075, .022, e); o.s = 1.13 - .03 * e; }
    if (m === 'punch') { const hit = s.hit ??= (() => { const w = s.shot.words.find(([x, a]) => a > dur * .35 && a < dur * .8 && (/\d/.test(x) || s.shot.highlight.some((h) => h && x.toLowerCase().includes(h.toLowerCase())))); return w ? w[1] : dur * .55; })(), q = clamp((t - hit) / .16); o.s = 1 + .26 * (1 - ease.out(clamp(t / .34))) + (dur > 2.4 ? .13 * ease.out(q) : 0); }
    if (m === 'rack') { o.blur = 26 * (1 - ease.out(clamp(t / .55))); o.s = 1 + .07 * ease.inOut(t / dur); }
    if (m === 'stop') { const R = rng(Math.floor(t * 8) * 31 + s.index); o.s = 1.012; o.x = (R() - .5) * 5; o.y = (R() - .5) * 5; o.r = (R() - .5) * .004; }
    if (m === 'slide') { const e = 1 - ease.out(clamp(t / .5)), v = s.index % 3; o.x = v === 0 ? d * e * W : 0; o.y = v === 1 ? d * e * H * .6 : 0; o.s = v === 2 ? 1 - e * .5 : 1; if (e <= 0) o.s = 1 + .05 * ease.inOut((t - .5) / Math.max(.1, dur - .5)); }
    if (dur > 4.8 && m !== 'punch' && !s.shot.hook) {                           // a long line is never one long look: the picture is cut closer (or wider) at a word, like a second camera
      const at = s.angles ??= (dur > 8.4 ? [.36, .68] : [.54]).map((q) => s.shot.words.map((w) => w[1]).filter((a) => a > 1.6 && a < dur - 1.3).sort((a, b) => Math.abs(a - q * dur) - Math.abs(b - q * dur))[0]).filter((a) => a !== undefined), n = at.filter((a) => t >= a).length + (s.index % 3 === 1 ? 1 : 0);
      if (n % 2) { const p = s.shot.scene || {}, text = isWhole(p) && ['title', 'value', 'label', 'kicker', 'tag', 'year', 'items'].some((k) => p[k]); o.s *= text ? 1.035 : 1.12; o.y += text ? 0 : H * .008; }
    }
    return o;
  }

  /** the first three seconds decide whether a stranger stays: the picture jumps closer or further at two words of the first line. Four ways, another one in every film. */
  function hookMove(s, t, m) {
    const W0 = s.shot.words, at = s.beats ??= [1.15, 2.35].map((x) => W0.map((w) => w[1]).filter((a) => a > .6 && a < s.shot.dur - .5).sort((a, b) => Math.abs(a - x) - Math.abs(b - x))[0]).filter((a, i, l) => a !== undefined && l.indexOf(a) === i).sort((a, b) => a - b);
    const J = (a) => (a === undefined ? 0 : ease.out(clamp((t - a) / .1))), a = J(at[0]), b = J(at[1]), hit = 1 - ease.out(clamp(t / .28)), v = s.shot.hook.v % 4, P = [[[1.02, 0, 0], [1.13, 0, .02], [1.24, 0, .05]], [[1.3, 0, .04], [1.15, 0, .02], [1.0, 0, 0]], [[1.16, -.05, 0], [1.16, .05, 0], [1.02, 0, 0]], [[1.0, 0, 0], [1.22, 0, .05], [1.06, 0, 0]]][v];
    const q = [0, 1, 2].map((i) => P[0][i] + (P[1][i] - P[0][i]) * a + (P[2][i] - P[1][i]) * b), sh = at.reduce((n, x) => n + (t > x ? Math.exp(-(t - x) * 16) : 0), Math.exp(-t * 11));
    m.s *= q[0] + .1 * hit; m.x += q[1] * W + Math.sin(t * 95) * 11 * sh; m.y += q[2] * H * .6 + Math.cos(t * 83) * 11 * sh; return m;
  }

  /** the first shot of a film: the photo of the thing itself over the whole screen from the first frame, bright, cut fast against other pictures of the same film
      at words of the first sentence. Without other pictures it jumps between three crops of its own. Built instead of the scene when shot.hook.full is set (vstudio/opening.py). */
  function opener(K) {
    const hook = K.shot.hook, own = K.shot.id, L = [own, ...(hook.cut || []).filter((k) => KIT.data.images[k])], on = K.words.map((w) => w[1]), at = [0]; for (const x of [1.05, 2.0, 3.0, 4.3]) { const a = on.filter((v) => v > at[at.length - 1] + .65 && v < K.dur - .55).sort((p, q) => Math.abs(p - x) - Math.abs(q - x))[0]; if (a !== undefined && Math.abs(a - x) < .6) at.push(a); }
    const crop = [[1.02, 0, 0], [1.42, .1, -.06], [1.22, -.12, .05], [1.55, 0, -.1], [1.1, .06, .04]], seq = at.map((_, i) => (L.length > 1 && i && i < L.length ? L[i] : own)); K.shot.cutsAt = at;
    return (t) => { const g = KIT.ctx.art, i = Math.max(0, at.filter((a) => t >= a).length - 1), id = seq[i], im = KIT.data.images[id], f = D.focus?.[id] || [.5, .42], u = (t - at[i]) / Math.max(.8, (at[i + 1] ?? K.dur) - at[i]), c = id === own ? crop[i % crop.length] : [1.04, 0, 0], z = c[0] + (i % 2 ? .1 * (1 - u) : .1 * u), s = Math.max(W / im.width, H / im.height) * z, sw = W / s, sh = H / s;
      g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.filter = `brightness(${id === own ? hook.lift || 1 : 1.04}) contrast(1.05) saturate(1.1)`; g.imageSmoothingQuality = 'high';
      g.drawImage(im, clamp(im.width * (f[0] + c[1] * .3) - sw / 2, 0, im.width - sw), clamp(im.height * (f[1] + c[2] * .3) - sh / 2, 0, im.height - sh), sw, sh, 0, 0, W, H); g.filter = 'none'; g.restore(); };
  }

  /** the question of the film in very large letters, there from the first frame: most people see a Short without sound first */
  const painting = (s) => s.shot.scene?.type === 'toon' && (KIT.PAINTED || []).includes(D.toon?.art) && !!D.images?.[s.shot.id];      // a painted cartoon keeps its own colours: no drawing effect, no lines over it
  function hookText(s, t) {
    if (s.hookFree === false) return; const T = KIT.ui.T, g = top.getContext('2d'), X = WIDE ? 96 : 100, Y = WIDE ? 92 : 236, w = WIDE ? 1080 : 860, end = Math.min(s.shot.dur - .15, 2.7), o = ease.in(clamp((t - end + .22) / .22)); if (o >= 1) return;
    const v = s.shot.hook.v, up = v % 3 !== 1, f = fitText(g, up ? String(s.shot.hook.text).toUpperCase() : s.shot.hook.text, w, WIDE ? 132 : 138, 3, T.weight || 800, T.head), n = f.lines.length, lh = f.size * 1.12, dark = lum1(T.accent) > .45 ? '#0b0b0d' : '#ffffff', top_ = !WIDE && painting(s) ? 1330 - n * lh : Y, E = (d) => ease.out(clamp(((s.begins ? .32 : .17) + t - d) / .26));
    g.save(); g.globalAlpha = 1 - o; g.font = f.font; g.textBaseline = 'middle'; g.textAlign = 'left'; g.lineJoin = 'round'; g.translate(X, top_ - o * 60);
    if (v % 4 === 0) { const z = 1 + .3 * (1 - E(0)); g.translate(w / 2, n * lh / 2); g.rotate(-.022); g.scale(z, z); g.translate(-w / 2, -n * lh / 2); }
    if (v % 4 === 3) g.rotate(.014);
    f.lines.forEach((line, i) => {
      const y = lh * (i + .5), tw = g.measureText(line).width, last = i === n - 1, e = E(i * .07), side = v % 4 === 2 ? (i % 2 ? 1 : -1) * (1 - e) * 420 : v % 4 === 1 ? -(1 - e) * 500 : 0; g.save(); g.translate(side, 0);
      if (v % 4 === 1 || v % 4 === 3) { g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = 26; g.shadowOffsetY = 8; g.fillStyle = last ? T.accent : v % 4 === 3 ? '#ffffff' : '#0b0d14'; g.beginPath(); g.roundRect(-20, y - lh * .5 + 2, (tw + 40) * (v % 4 === 3 ? e : 1), lh - 4, v % 4 === 3 ? 4 : 14); g.fill(); g.shadowColor = 'transparent'; g.fillStyle = last ? dark : v % 4 === 3 ? '#0b0d14' : '#ffffff'; g.fillText(line, 0, y + f.size * .04); }
      else { g.lineWidth = f.size * .2; g.strokeStyle = '#08090e'; g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = 24; g.shadowOffsetY = 8; g.strokeText(line, 0, y); g.shadowColor = 'transparent'; g.fillStyle = last ? (lum1(T.accent) > .2 ? T.accent : '#ffd84a') : '#ffffff'; g.fillText(line, 0, y); }
      g.restore();
    });
    g.restore();
  }

  function open(id) {
    if (cur?.id === id) return cur;
    if (cur?.scene) { cur.scene.background?.dispose?.(); cur.scene.traverse((o) => { if (!o.geometry?.userData?.shared) o.geometry?.dispose?.(); if (cur.lib) for (const m of [].concat(o.material || [])) if (!m.userData.keep) { if (m.map && !m.map.userData?.shared) m.map.dispose(); m.dispose(); } }); }
    MATS.forEach((m) => m.dispose()); MATS.clear();
    const shot = D.shots.find((s) => s.id === id), index = (dir = { ...(D.style.dir || {}), ...(D.shots.find((s) => s.id === id)?.dir || {}) }, D.shots.indexOf(shot)), type = (KIT.sceneMeta[shot.scene?.type]?.brand || KIT.sceneMeta[shot.scene?.type]?.film ? dir = {} : (KIT.sceneMeta[shot.scene?.type]?.whole || KIT.varMeta[`${shot.scene?.type}.${shot.scene?.v}`]?.whole) && (dir = { caption: dir.caption }), shot.scene?.type), lib = KIT.scenes[type] ? KIT.sceneMeta[type] : type === 'custom' && KIT.shots[id] ? { dim: '3d', shadows: true, own: true } : null, begins = !index && type === 'photo' && shot.hook?.full && !!KIT.data.images[id], dim = begins ? (dir = { caption: dir.caption }, '2d') : lib ? KIT.varMeta[`${type}.${shot.scene?.v}`]?.dim || lib.dim || '3d' : D.style.dimension;
    KIT.look = shot.look || D.style.art || null; if (D.toon && shot.scene?.type === 'toon') KIT.look = { ...(KIT.look || {}), light: false, cap: { ...(KIT.look?.cap || {}), color: '#ffffff', stroke: '#150d20', hi: '#ffd23c', pill: null } }; if (KIT.sceneMeta[shot.scene?.type]?.film) KIT.look = { ...(KIT.look || {}), light: false, grade: null, cap: { font: "'Archivo Black'", weight: 400, size: 74, color: '#ffffff', stroke: '#1a1013', hi: D.film?.ink?.hi || '#ffd23c', pill: null } }; KIT.ui.apply(KIT.look);          // a chapter may have colours and letters of its own
    KIT.eye = EYES[D.shots.slice(0, index).filter((x) => TORSO.test(`${x.scene?.type}.${x.scene?.v || 'plain'}`)).length % EYES.length];
    const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(40, 1080 / 1920, .1, 1200);
    const ctx = { shotId: id, scene, camera, people: [], fx: [], boxes: [], pips: [], art: art.getContext('2d'), hud: hud.getContext('2d'), top: top.getContext('2d'), dur: shot.dur, index, motion: dir.motion || 'glide', bounds: null, lit: false };
    ctx.track = (e) => { ctx.fx.push(e); return e; }; KIT.ctx = ctx; KIT.words = shot.words;
    const norm = (s) => s.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, '');
    const K = {
      THREE, shot, index, total: D.shots.length, dim, scene, camera, style: D.style, palette: D.style.palette, dur: shot.dur, words: shot.words, rng: rng(hash(id) + D.seed), seed: D.seed, cast: KIT.cast,
      world: KIT.world, chars: KIT.chars, props: KIT.props, fx: KIT.fx, body: KIT.body, map: KIT.map, hud: KIT.hud, d: KIT.d, mesh: M, sign, ease: Object.assign((k) => ease.inOut(k), ease), clamp, lerp, win, V, cam: camApi(camera, ctx),
      image: KIT.data.images[id] ? id : null,
      when: (word, fallback = 0) => { const w = shot.words.find(([x]) => norm(x).startsWith(norm(word))); return w ? w[1] : fallback; },
    };
    camera.position.set(0, 4, 12); camera.lookAt(0, 2, 0);
    const fr = KIT.fr = frame(shot, index, begins ? { whole: true } : lib && { ...lib, ...(KIT.varMeta[`${type}.${shot.scene.v}`] || {}) }); if (WIDE) KIT.wide = fr;
    let update = null, failed = null, vfail = null;
    const alt = lib && KIT.vars[type]?.[shot.scene.v], vm = lib && KIT.varMeta[`${type}.${shot.scene.v}`] || {}, run_ = (fn) => (k) => { KIT.ui.apply(KIT.look); return fn(k, shot.scene); };
    const custom = begins ? opener : lib ? run_(alt || (lib.own ? KIT.shots[id] : KIT.scenes[type])) : KIT.shots[id], plain = alt ? run_(KIT.scenes[type]) : null;          // a variant that breaks falls back to the plain version of the same scene
    renderer.toneMappingExposure = lib ? lib.exposure ?? 1 : D.style.look.exposure ?? 1; renderer.shadowMap.enabled = !lib || !!(alt ? vm.shadows ?? lib.shadows : lib.shadows); renderer.localClippingEnabled = !!vm.clip;
    for (const build of [custom, plain, KIT.compose(shot, index)]) {
      if (!build) continue;
      try { update = build(K); if (typeof update !== 'function') throw new Error('build() must return an update(t,k) function'); update(0, 0); update(shot.dur * .6, .6); break; }
      catch (e) {
        if (build !== custom && build !== plain) throw e;
        if (build === custom && plain) vfail = `${type}.${shot.scene.v}: ${String(e.stack || e).split('\n').slice(0, 2).join(' | ')}`; else failed = String(e.stack || e).split('\n').slice(0, 3).join(' | ');
        scene.clear(); ctx.people.length = 0; ctx.fx.length = 0; ctx.bounds = null; ctx.lit = false; camera.position.set(0, 4, 12); camera.lookAt(0, 2, 0);
      }
    }
    if (dim === '3d' && !lib && !ctx.lit) KIT.world.lighting(shot.lighting || 'day');
    KIT.fr = fr; if (fr.head?.ink === 'panel' || WIDE && fr.panel) fr.head.color = lum1(panelColor({ index })) > .45 ? '#0b0b0d' : '#ffffff';
    cur = { id, shot, index, scene, camera, fr, ctx, update, failed, vfail, begins, lib: lib && { ...lib, ...(alt ? vm : {}) }, uses3d: dim === '3d' };
    if (!index && shot.hook) cur.hookFree = begins || vm?.whole ? type === 'photo' : !['versus', 'duel', 'document', 'quote', 'title', 'year', 'chart', 'bars', 'board', 'body_graph', 'body_clock', 'flow', 'organ_compare', 'money'].includes(shot.scene?.type) && !ctx.boxes.some((b) => b.y < (WIDE ? 420 : 560) && b.h > 60 && ['title', 'stat', 'card', 'plaque', 'dimension', 'bars', 'graph'].includes(b.kind));       // a scene with a headline of its own needs no second one
    return cur;
  }

  function chunks(shot) {
    const mode = shot.caption_mode, own = KIT.scenes[shot.scene?.type] ? dir.caption : null; if (mode === 'none') return [];
    const [most, long] = mode === '1-word' || own === 'one' ? [1, 1] : { line: [6, 30], type: [6, 30], ribbon: [4, 20], stack: [2, 20] }[own] || [3, 15];
    const list = []; let c = [];
    shot.words.forEach((w) => { c.push(w); const len = c.reduce((a, x) => a + x[0].length, 0); if (c.length >= most || len > long || /[.,!?;:।]$/.test(w[0])) { list.push(c); c = []; } });
    if (c.length) list.push(c);
    if (own === 'one') for (let i = 1; i < list.length; i++) if (list[i][0][0].length < 3 && list[i - 1].length < 2 && list[i - 1].map((x) => x[0]).join('').length < 9) { list[i - 1].push(...list[i]); list.splice(i--, 1); }      // "is", "ka": never alone on the screen
    return list;
  }
  function heads(s) {
    const res = [];
    for (const p of s.ctx.people) {
      const hp = p.head.localToWorld(V(0, .5, 0)); const v = hp.clone().project(s.camera); if (v.z > 1) continue;
      const dist = hp.distanceTo(s.camera.position); const r = .62 * p.root.scale.x / (dist * Math.tan(s.camera.fov * Math.PI / 360)) * H / 2;
      const x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H; if (x > -r && x < W + r && y > -r && y < H + r) res.push({ x, y, r, p, pos: hp });
    }
    return res;
  }
  function captions(s, t) {
    const shot = s.shot, list = chunks(shot); if (!list.length) return;
    let i = list.findIndex((c, k) => t < (list[k + 1]?.[0][1] ?? 1e9)); if (i < 0) i = list.length - 1;
    const c = list[i]; if (t < c[0][1] - .06) return;
    const cp = KIT.look?.cap, dark = (s.ctx.night || isWhole(s.shot.scene)) && KIT.look?.light, st = s.lib || KIT.look ? { y: 1400, size: 78, weight: 800, font: 'Montserrat', color: '#ffffff', stroke: 'rgba(0,0,0,.82)', ...(cp || {}), hi: cp?.hi || KIT.ui.T.accent, ...(dark ? { color: '#ffffff', stroke: 'rgba(0,0,0,.82)', hi: KIT.ui.T.accent, pill: null } : {}) } : D.style.captions, g = top.getContext('2d'), own = s.lib ? dir.caption || 'pop' : 'pop', one = shot.caption_mode === '1-word' || own === 'one', C = s.fr.cap;
    if (s.lib && own !== 'pop' && own !== 'one') return styled(s, t, c, st, g, own);
    const clean = (w) => (st.upper ? w.toUpperCase() : w).replace(/["“”]+/g, '').replace(/[.,;:।]+$/, '');
    const hi = (w) => shot.highlight.some((h) => h && w.toLowerCase().includes(h.toLowerCase())) || /\d/.test(w);
    const text = c.map((w) => clean(w[0])).join(' ');
    g.save();
    const f = fitText(g, text, C.w, st.size * (one ? 1.5 : 1), 2, st.weight || 800, st.font || 'Montserrat');
    const h = f.lines.length * f.lh;
    s.capY ??= {};
    let y = s.capY[i]; if (s.lib) y = s.capY[i] = clamp((s.lib.capY ?? 1400) - h / 2, 1300, KIT.SAFE.y1 - h);
    const covered = (yy) => s.ctx.boxes.some((o) => 540 - f.width / 2 < o.x + o.w && 540 + f.width / 2 > o.x && yy < o.y + o.h && yy + h > o.y);
    if (!s.lib && (y == null || covered(y))) {       // choose a height that avoids faces and HUD, once per chunk so captions never jitter
      const hds = s.uses3d ? heads(s) : [];
      const hit = (yy) => { const b = { x: 540 - f.width / 2, y: yy, w: f.width, h }; return s.ctx.boxes.some((o) => b.x < o.x + o.w && b.x + b.w > o.x && b.y < o.y + o.h && b.y + b.h > o.y) || hds.some((q) => b.x < q.x + q.r && b.x + b.w > q.x - q.r && b.y < q.y + q.r && b.y + b.h > q.y - q.r); };
      const pref = shot.caption_y || st.y;
      const cands = [pref, 1270, 1390, 330, 1130, 460].map((v) => clamp(v, KIT.SAFE.y0, KIT.SAFE.y1 - h));
      y = cands.find((v) => !hit(v)) ?? cands[0]; s.capY[i] = y;
    }
    const sc = .78 + .22 * ease.back((t - c[0][1] + .05) / .18); g.translate(C.x, y + h / 2); g.scale(sc, sc); g.translate(-C.x, -(y + h / 2));
    g.font = f.font; g.textBaseline = 'top'; g.textAlign = 'left'; g.lineJoin = 'round';
    let k = 0;
    f.lines.forEach((line, li) => {
      let x = C.x - g.measureText(line).width / 2;
      for (const word of line.split(' ')) {
        const raw = c[k++] || [word, 0, 0];
        const spoken = t >= raw[1] - .04, active = spoken && t < raw[2] + .08;
        const color = hi(word) || (one && st.oneColor) || (!one && active) ? st.hi : st.color;
        if (st.pill && active && !one) { g.fillStyle = st.pill; g.beginPath(); g.roundRect(x - 10, y + li * f.lh - 4, g.measureText(word).width + 20, f.lh - 6, 12); g.fill(); }
        if (st.stroke) { g.lineWidth = f.size * .2; g.strokeStyle = st.stroke; g.strokeText(word, x, y + li * f.lh); }
        g.shadowColor = s.lib && KIT.ui.T.light ? `rgba(${KIT.ui.T.halo},.9)` : 'rgba(0,0,0,.55)'; g.shadowBlur = st.stroke ? 12 : 24; g.shadowOffsetY = 4; g.fillStyle = color; g.globalAlpha = spoken || one ? 1 : .55; g.fillText(word, x, y + li * f.lh); if (!st.stroke && spoken) { g.shadowColor = s.lib && KIT.ui.T.light ? `rgba(${KIT.ui.T.halo},1)` : 'rgba(0,0,0,.9)'; g.fillText(word, x, y + li * f.lh); } g.globalAlpha = 1; g.shadowColor = 'transparent';
        x += g.measureText(word + ' ').width;
      }
    });
    g.restore();
    s.capBox = { x: 540 - f.width / 2, y, w: f.width, h, kind: 'caption', text };
  }

  /** the other ways to show the spoken words. One per film, so films never share their captions */
  function styled(s, t, c, st, g, own) {
    const T = KIT.ui.T, C = s.fr.cap, wide = WIDE, light = lum1(st.color) < .5, base = wide ? 54 : own === 'stack' ? 92 : own === 'ribbon' ? 66 : 64, W1 = (wide ? C.w : C.w + 40) - (own === 'ribbon' ? 110 : 0);
    const clean = (w) => (st.upper || own === 'stack' ? w.toUpperCase() : w).replace(/["“”]+/g, '').replace(/[.,;:।]+$/, ''), hi = (w) => s.shot.highlight.some((h) => h && w.toLowerCase().includes(h.toLowerCase())) || /\d/.test(w);
    const L = c.map((w) => clean(w[0])), text = L.join(' '), fam = own === 'type' ? "'JetBrains Mono'" : st.font || 'Montserrat', wt = own === 'type' ? 500 : st.weight || 800; g.save(); g.textBaseline = 'top'; g.textAlign = 'left'; g.lineJoin = 'round';
    const f = own === 'stack' ? null : fitText(g, text, W1, base, wide ? 1 : 2, wt, fam), rows = own === 'stack' ? L.map((w) => [w]) : (() => { let k = 0; return f.lines.map((l) => l.split(' ').map(() => L[k++]).filter((x) => x != null)); })();
    const floor = 1300, room = KIT.SAFE.y1 - floor;       // subtitles never climb into the headline above them
    let fs = own === 'stack' ? L.map((w) => fitText(g, w, wide ? 700 : W1, wide ? 64 : hi(w) ? 128 : base, 1, wt, fam)) : rows.map(() => f); const tall = fs.reduce((a, q) => a + q.lh, 0); if (own === 'stack' && !wide && tall > room) fs = L.map((w, i) => fitText(g, w, W1, fs[i].size * room / tall, 1, wt, fam));
    const H1 = fs.reduce((a, q) => a + q.lh * (own === 'ribbon' ? 1.16 : 1), 0), y0 = wide ? C.y - H1 / 2 : clamp(1400 - H1 / 2, 1300, KIT.SAFE.y1 - H1), since = t - c[0][1] + .06; let y = y0, k = 0, wmax = 0;
    const put = (w, x, yy, col, size, a = 1) => { g.globalAlpha = a; if (st.stroke && own !== 'ribbon') { g.lineWidth = size * .19; g.strokeStyle = st.stroke; g.strokeText(w, x, yy); } g.shadowColor = own === 'ribbon' ? 'transparent' : light ? 'rgba(255,255,255,.9)' : 'rgba(0,0,0,.55)'; g.shadowBlur = st.stroke ? 14 : 26; g.shadowOffsetY = 3; g.fillStyle = col; if (!st.stroke && own !== 'ribbon') { g.shadowColor = light ? 'rgba(255,255,255,1)' : 'rgba(0,0,0,.95)'; g.fillText(w, x, yy); g.fillText(w, x, yy); } g.fillText(w, x, yy); g.shadowColor = 'transparent'; g.globalAlpha = 1; };
    rows.forEach((row, ri) => {
      const q = fs[ri]; g.font = q.font; const line = row.join(' '), lw = g.measureText(line).width, x0 = C.x - lw / 2; wmax = Math.max(wmax, lw); let x = x0;
      if (own === 'ribbon') { const e = ease.out(clamp((since - ri * .07) / .2)), acc = ri % 2 ? (T.light ? T.ink : '#ffffff') : T.accent, ink = lum1(acc) > .45 ? '#0b0b0d' : '#ffffff', pad = 24, h = q.lh * 1.06; g.save(); g.translate((ri % 2 ? 1 : -1) * (1 - e) * 90, 0); g.globalAlpha = e; g.fillStyle = acc; g.beginPath(); g.moveTo(x0 - pad, y - 6); g.lineTo(x0 + lw + pad + 14, y - 6); g.lineTo(x0 + lw + pad, y + h - 6); g.lineTo(x0 - pad - 14, y + h - 6); g.fill(); for (const w of row) { const r = c[k++]; put(w, x, y, ink, q.size, e * (t >= r[1] - .04 ? 1 : .42)); x += g.measureText(w + ' ').width; } g.restore(); y += q.lh * 1.16; return; }
      for (const w of row) {
        const r = c[k++], said = t >= r[1] - .04, now = said && (c[k] ? t < c[k][1] - .04 : t < r[2] + .08), ww = g.measureText(w).width;
        if (own === 'line') { if (now) { const e = ease.out(clamp((t - r[1] + .04) / .12)); g.fillStyle = st.hi; g.globalAlpha = .95 * clamp(.35 + e); g.beginPath(); g.roundRect(x - 12, y - 4 - (1 - e) * 8, ww + 24, q.lh * .98 + (1 - e) * 16, 10); g.fill(); g.globalAlpha = 1; g.fillStyle = lum1(st.hi) > .45 ? '#0b0b0d' : '#ffffff'; g.fillText(w, x, y); } else put(w, x, y, hi(w) && said ? st.hi : st.color, q.size, said ? 1 : .6); }
        else if (own === 'under') { put(w, x, y, hi(w) ? st.hi : st.color, q.size, said ? 1 : .5); if (said) { const e = ease.out(clamp((t - r[1] + .04) / .2)); g.fillStyle = st.hi; g.fillRect(x, y + q.lh * .96, ww * e, wide ? 6 : 9); } }
        else if (own === 'type') { const S2 = KIT.ui.letters(w), n = Math.floor(clamp((t - r[1] + .05) / Math.max(.08, Math.min(.3, r[2] - r[1]))) * S2.length); if (n > 0) put(S2.slice(0, n).join(''), x, y, hi(w) ? st.hi : st.color, q.size); if (n > 0 && n < S2.length || now) { g.fillStyle = st.hi; g.fillRect(x + g.measureText(S2.slice(0, n).join('')).width + 5, y + q.size * .1, q.size * .1, q.size * .9); } }
        else if (own === 'stack') { const e = ease.back(clamp((t - r[1] + .06) / .2)); if (said || since > 0 && ri === 0) { g.save(); g.translate(C.x, y + q.lh / 2); g.scale(lerp(1.5, 1, e), lerp(1.5, 1, e)); g.translate(-C.x, -y - q.lh / 2); put(w, x, y, hi(w) || ri % 2 ? st.hi : st.color, q.size, clamp(e)); g.restore(); } }
        x += g.measureText(w + ' ').width;
      }
      y += q.lh;
    });
    g.restore(); s.capBox = { x: C.x - wmax / 2, y: y0, w: wmax, h: H1, kind: 'caption', text };
  }
  const lum1 = (c) => { const q = new THREE.Color(c); return .3 * q.r ** .45 + .59 * q.g ** .45 + .11 * q.b ** .45; };

  /** wide films: one calm line at the bottom, the spoken word lights up */
  function subtitles(s, t) {
    const shot = s.shot; if (shot.caption_mode === 'none' || !shot.words.length) return;
    s.lines ??= (() => { const list = []; let c = []; shot.words.forEach((w) => { c.push(w); const len = c.reduce((a, x) => a + x[0].length + 1, 0); if (c.length >= 7 || len > 34 || /[.!?।]$/.test(w[0]) || (len > 18 && /[,;:]$/.test(w[0]))) { list.push(c); c = []; } }); if (c.length) { if (c.length === 1 && list.length && list.at(-1).length < 7) list.at(-1).push(...c); else list.push(c); } return list; })();
    let i = s.lines.findIndex((c, k) => t < (s.lines[k + 1]?.[0][1] ?? 1e9)); if (i < 0) i = s.lines.length - 1; const c = s.lines[i], C = s.fr.cap; if (t < c[0][1] - .06) return;
    const cp = KIT.look?.cap, dark = (s.ctx.night || isWhole(s.shot.scene)) && KIT.look?.light, st = { weight: 800, font: 'Montserrat', color: '#ffffff', stroke: 'rgba(0,0,0,.82)', ...(cp || {}), hi: cp?.hi || KIT.ui.T.accent, ...(dark ? { color: '#ffffff', stroke: 'rgba(0,0,0,.82)', hi: KIT.ui.T.accent, pill: null } : {}) }, g = top.getContext('2d'), own = s.lib ? dir.caption : null; if (own && !['pop', 'one', 'stack'].includes(own)) return styled(s, t, c, st, g, own);
    const clean = (w) => (st.upper ? w.toUpperCase() : w).replace(/["“”]+/g, '').replace(/[.,;:।]+$/, ''), hi = (w) => shot.highlight.some((h) => h && w.toLowerCase().includes(h.toLowerCase())) || /\d/.test(w);
    g.save(); const text = c.map((w) => clean(w[0])).join(' '), f = fitText(g, text, C.w, 54, 1, st.weight || 800, st.font || 'Montserrat'), y = C.y - f.lh / 2, e = ease.out((t - c[0][1] + .06) / .14);
    g.font = f.font; g.textBaseline = 'top'; g.textAlign = 'left'; g.lineJoin = 'round'; g.globalAlpha = e; let x = C.x - g.measureText(f.lines[0] || '').width / 2, k = 0;
    for (const word of (f.lines[0] || '').split(' ')) {
      const raw = c[k++] || [word, 0, 0], spoken = t >= raw[1] - .04, active = spoken && t < raw[2] + .08, w = g.measureText(word).width;
      if (st.pill && active) { g.fillStyle = st.pill; g.beginPath(); g.roundRect(x - 9, y - 4, w + 18, f.lh - 2, 10); g.fill(); }
      if (st.stroke) { g.lineWidth = f.size * .2; g.strokeStyle = st.stroke; g.strokeText(word, x, y); }
      g.shadowColor = KIT.ui.T.light ? `rgba(${KIT.ui.T.halo},.9)` : 'rgba(0,0,0,.6)'; g.shadowBlur = st.stroke ? 10 : 20; g.shadowOffsetY = 3; g.fillStyle = hi(word) || active ? st.hi : st.color; g.globalAlpha = e * (spoken ? 1 : D.toon ? .88 : .6); g.fillText(word, x, y); g.globalAlpha = e; g.shadowColor = 'transparent'; x += g.measureText(word + ' ').width;
    }
    g.restore(); s.capBox = { x: C.x - f.width / 2, y, w: f.width, h: f.lh, kind: 'caption', text };
  }

  /** wide films: the name of a chapter, for the first seconds of it */
  function chapterTag(s, t) {
    const c = s.shot.chapter; if (!c) return; const T = KIT.ui.T, g = top.getContext('2d'), a = Math.min(ease.out(clamp(t / .4)), 1 - ease.in(clamp((t - 3.4) / .4))); if (a <= 0) return;
    g.save(); g.globalAlpha = a; const f = fitText(g, String(c.title), 620, 34, 1, T.weight, T.head), n = String(c.n), w = f.width + 118, x = 1830 - w, y = 54 - (1 - a) * 20; g.fillStyle = T.light ? '#ffffff' : 'rgba(8,10,16,.82)'; g.beginPath(); g.roundRect(x, y, w, 66, 33); g.fill(); g.fillStyle = T.accent; g.beginPath(); g.arc(x + 33, y + 33, 24, 0, 7); g.fill(); g.textBaseline = 'middle'; g.textAlign = 'center'; g.font = `800 28px 'Inter Tight'`; g.fillStyle = lum1(T.accent) > .45 ? '#0b0b0d' : '#fff'; g.fillText(n, x + 33, y + 35); g.textAlign = 'left'; g.font = f.font; g.fillStyle = T.light ? T.ink : '#fff'; g.fillText(f.lines[0], x + 72, y + 35); g.restore();
  }
  const panelColor = (s) => { const T = KIT.ui.T, P = KIT.look?.pal; return P && dir.panel !== 'accent' ? P[s.index % Math.min(3, P.length)] : s.index % 4 === 2 ? (T.light ? T.ink : '#f4efe6') : T.accent; };

  // transitions made of the look's own colours: k = 1 covers the whole frame, 0 is gone
  const COVER = { wipe: 1, iris: 1, blinds: 1, tear: 1, dots: 1, blocks: 1, doors: 1, stripes: 1, rings: 1, ink: 1, slats: 1, shutter: 1, clock: 1, page: 1, brush: 1, curtain: 1, teeth: 1, planks: 1, checker: 1, corner: 1 };
  const mixc = (c, k) => { const o = new THREE.Color(c); return `rgb(${[o.r, o.g, o.b].map((v) => Math.round(Math.pow(v, 1 / 2.2) * k * 255)).join()})`; };
  function cover(kind, k, seed, dir) {
    const T = KIT.ui.T, a = T.accent, b = T.light ? T.ink : '#0a0a0c', e = ease.inOut(k); out.save();
    if (kind === 'wipe') { [[b, 1], [a, .86]].forEach(([c, w], i) => { const v = clamp(e * 1.16 - i * .16) * (H + 420), side = seed % 2; out.fillStyle = i ? a : b; out.beginPath(); if ((dir > 0) !== !!side) { out.moveTo(0, H + 1); out.lineTo(W, H + 1); out.lineTo(W, H - v + 210); out.lineTo(0, H - v); } else { out.moveTo(0, -1); out.lineTo(W, -1); out.lineTo(W, v - 210); out.lineTo(0, v); } out.fill(); }); }
    if (kind === 'iris') { out.fillStyle = b; out.beginPath(); out.rect(0, 0, W, H); out.moveTo(W / 2 + Math.max(.1, (1 - e) * 1420), H * .417); out.arc(W / 2, H * .417, Math.max(.1, (1 - e) * 1420), 0, Math.PI * 2); out.fill('evenodd'); }
    if (kind === 'blinds') { const N = 8, h = H / N; for (let i = 0; i < N; i++) { const q = clamp(e * 1.7 - (seed % 2 ? i : N - 1 - i) / N * .7); out.fillStyle = i % 3 === 1 ? a : b; out.fillRect(i % 2 ? W * (1 - q) : 0, i * h - 1, W * q, h + 2); } }
    if (kind === 'dots') { const g = 120, m = g * .78; for (let i = 0; i <= W / g; i++) for (let j = 0; j <= H / g; j++) { const q = clamp(e * 1.9 - (dir > 0 ? j * g / H : 1 - j * g / H) * .9); if (q <= 0) continue; out.fillStyle = (i + j) % 5 === 2 ? a : b; out.beginPath(); out.arc((i + (j % 2) * .5) * g, j * g, m * q, 0, 7); out.fill(); } if (e > .97) { out.fillStyle = b; out.fillRect(0, 0, W, H); } }
    if (kind === 'blocks') { const P = rng(41 + seed), nx = WIDE ? 12 : 7, ny = WIDE ? 7 : 12, w = W / nx, h = H / ny; for (let i = 0; i < nx * ny; i++) { const at = P() * .55, q = clamp((e - at) / .4), x = (i % nx) * w, y = Math.floor(i / nx) * h; if (q <= 0) continue; out.fillStyle = P() > .82 ? a : b; out.fillRect(x + w * (1 - q) / 2 - 1, y + h * (1 - q) / 2 - 1, w * q + 2, h * q + 2); } }
    if (kind === 'doors') { const v = e * W / 2 + 2; out.shadowColor = 'rgba(0,0,0,.5)'; out.shadowBlur = 40; out.fillStyle = b; out.fillRect(-10, 0, v + 8, H); out.fillRect(W - v, 0, v + 10, H); out.shadowColor = 'transparent'; out.fillStyle = a; out.fillRect(v - 20, 0, 14, H); out.fillRect(W - v + 6, 0, 14, H); }
    if (kind === 'stripes') { const N = 9, w = (W + H * .45) / N; out.transform(1, 0, -.45, 1, H * .45, 0); for (let i = 0; i < N; i++) { const q = ease.out(clamp(e * 1.9 - (dir > 0 ? i : N - 1 - i) / N * .9)), up = i % 2; out.fillStyle = i % 4 === 1 ? a : b; out.fillRect(-H * .02 + i * w - 1, up ? H * (1 - q) : 0, w + 2, H * q); } }
    if (kind === 'rings') { const R0 = Math.hypot(W, H) / 2 + 40, N = 7; for (let i = N; i > 0; i--) { const q = clamp(e * 1.7 - (N - i) / N * .7); out.strokeStyle = i % 3 === 1 ? a : b; out.lineWidth = R0 / N * q + (q ? 3 : 0); if (q <= 0) continue; out.beginPath(); out.arc(W / 2, H * .45, R0 * (i - .5) / N, 0, 7); out.stroke(); } if (e > .98) { out.fillStyle = b; out.fillRect(0, 0, W, H); } }
    if (kind === 'ink') { const P = rng(19 + seed); out.fillStyle = b; for (let i = 0; i < 26; i++) { const x = P() * W, y = P() * H, at = P() * .35, q = ease.out(clamp((e - at) / .65)), r = (WIDE ? 420 : 380) * (.7 + P() * .6) * q; if (q <= 0) continue; out.beginPath(); for (let j = 0; j <= 26; j++) { const an = j / 26 * 6.283, rr = r * (1 + .09 * Math.sin(an * 5 + i) + .05 * Math.sin(an * 11 + i * 2)); out[j ? 'lineTo' : 'moveTo'](x + Math.cos(an) * rr, y + Math.sin(an) * rr); } out.fill(); } if (e > .97) out.fillRect(0, 0, W, H); }
    if (kind === 'slats') { const N = 10, L = W + H, w = L / N; out.translate(W / 2, H / 2); out.rotate(dir * .6); for (let i = 0; i < N; i++) { const q = ease.out(clamp(e * 1.8 - i / N * .8)); out.fillStyle = i % 4 === 2 ? a : b; out.fillRect(-L / 2 + i * w + w * (1 - q) / 2 - 1, -L, w * q + 2, 2 * L); } }
    if (kind === 'shutter') { const v = e * H / 2 + 2; out.fillStyle = b; for (const s of [0, 1]) { const y = s ? H - v : 0; out.fillRect(0, y, W, v); out.fillStyle = a; out.globalAlpha = .9; for (let j = 1; j < 6; j++) out.fillRect(0, s ? H - v + j * v / 6 : j * v / 6, W, 4); out.globalAlpha = 1; out.fillStyle = b; } }
    if (kind === 'clock') { const R = Math.hypot(W, H), a0 = -Math.PI / 2 + (seed % 4) * Math.PI / 2; for (const [c, o] of [[a, .05], [b, 0]]) { out.fillStyle = c; out.beginPath(); out.moveTo(W / 2, H / 2); out.arc(W / 2, H / 2, R, a0, a0 + dir * Math.min(1, e + (e > 0 ? o : 0)) * Math.PI * 2, dir < 0); out.fill(); } if (e > .99) out.fillRect(0, 0, W, H); }
    if (kind === 'page') { const d = e * (W + H) * 1.04, l = out.createLinearGradient(W - d / 2, H - d / 2, W - d / 2 + 150, H - d / 2 + 150); l.addColorStop(0, '#ffffff'); l.addColorStop(.35, '#d9d2c4'); l.addColorStop(1, b); out.fillStyle = l; out.shadowColor = 'rgba(0,0,0,.6)'; out.shadowBlur = 50; out.beginPath(); out.moveTo(W + 2, H + 2); out.lineTo(W + 2, H - d); out.quadraticCurveTo(W - d * .42, H - d * .42, W - d, H + 2); out.fill(); if (e > .97) { out.fillStyle = b; out.fillRect(0, 0, W, H); } }
    if (kind === 'brush') { const P = rng(61 + seed), N = 7, h = H / N; out.lineCap = 'round'; for (let i = 0; i < N; i++) { const q = ease.out(clamp(e * 1.9 - i / N * .9)), y = (i + .5) * h, l = i % 2, L = (W + 300) * q; if (q <= 0) continue; out.strokeStyle = i % 3 === 1 ? a : b; for (let j = 0; j < 9; j++) { out.lineWidth = h * .2; out.beginPath(); const yy = y - h * .52 + j * h * .13, o = P() * 110; if (l) { out.moveTo(W + 150, yy); out.lineTo(W + 150 - L - o, yy + 8); } else { out.moveTo(-150, yy); out.lineTo(-150 + L + o, yy + 8); } out.stroke(); } } if (e > .97) { out.fillStyle = b; out.fillRect(0, 0, W, H); } }
    if (kind === 'curtain') { const N = 6, w = W / 2 / N; for (const s of [0, 1]) for (let i = 0; i < N; i++) { const x = (i + 1) * w * e, xx = s ? W - x : x - w * e, l = out.createLinearGradient(xx, 0, xx + w * e + 1, 0); l.addColorStop(0, mixc(a, .55)); l.addColorStop(.5, a); l.addColorStop(1, mixc(a, .5)); out.fillStyle = l; out.fillRect(xx - 1, 0, w * e + 3, H); } }
    if (kind === 'teeth') { const N = WIDE ? 14 : 8, w = W / N, v = e * (H / 2 + 80); for (const s of [0, 1]) { out.fillStyle = s ? a : b; out.beginPath(); out.moveTo(-2, s ? H + 2 : -2); for (let i = 0; i <= N * 2; i++) { const t = (i + s) % 2 ? 0 : 130; out.lineTo(i * w / 2, s ? H - v + t - 20 : v - t + 20); } out.lineTo(W + 2, s ? H + 2 : -2); out.fill(); } if (e > .97) { out.fillStyle = b; out.fillRect(0, 0, W, H); } }
    if (kind === 'planks') { const P = rng(23 + seed), N = WIDE ? 12 : 7, w = W / N; for (let i = 0; i < N; i++) { const q = ease.out(clamp((e - P() * .45) / .55)); out.fillStyle = i % 4 === 1 ? a : b; out.fillRect(i * w - 1, -H + H * q * 1.001, w + 2, H); } }
    if (kind === 'checker') { const nx = WIDE ? 8 : 5, ny = WIDE ? 5 : 9, w = W / nx, h = H / ny; for (let i = 0; i < nx * ny; i++) { const x = i % nx, y = Math.floor(i / nx), q = clamp(e * 2 - ((x + y) % 2 ? 1 : 0)); if (q <= 0) continue; out.fillStyle = (x + y) % 2 ? b : a; out.globalAlpha = 1; out.fillRect(x * w - 1, y * h - 1, w * q + 2, h + 2); } if (e > .97) { out.fillStyle = b; out.fillRect(0, 0, W, H); } }
    if (kind === 'corner') { const q = e * 1.02; out.fillStyle = b; out.fillRect(0, 0, W * q, H * q); out.fillStyle = a; out.fillRect(W * q - 8, 0, 16, H * q); out.fillRect(0, H * q - 8, W * q, 16); }
    if (kind === 'tear') { const P = rng(77 + seed), v = e * (H * .5 + 90), col = T.light ? '#fffaf0' : '#efe6d4'; for (const up of [1, 0]) { out.fillStyle = col; out.shadowColor = 'rgba(0,0,0,.45)'; out.shadowBlur = 40; out.beginPath(); out.moveTo(-20, up ? -20 : H + 20); for (let x = -20; x <= W + 20; x += 27) out.lineTo(x, up ? v - 40 + P() * 44 : H - v + 40 - P() * 44); out.lineTo(W + 20, up ? -20 : H + 20); out.fill(); } }
    out.restore();
  }

  // transitions that move the new picture itself: q = 1 at the cut, 0 when it is at rest
  const MOVES = { push: 1, fall: 1, stretch: 1, pixel: 1, burn: 1, shake: 1, fold: 1, split2: 1 };
  function moved(kind, q, seed) {
    const c = copy.getContext('2d'), e = q * q, d = seed % 2 ? 1 : -1; c.globalCompositeOperation = 'copy'; c.drawImage(out.canvas, 0, 0); out.save();
    if (kind === 'push') { const N = 6; for (let i = 0; i < N; i++) { out.globalAlpha = 1 / (i + 1); const x = d * W * e * (1 - i * .035); out.drawImage(copy, x, 0); out.drawImage(copy, x - d * W, 0); } }
    if (kind === 'fall') { const N = 6; for (let i = 0; i < N; i++) { out.globalAlpha = 1 / (i + 1); const y = -H * e * (1 - i * .035); out.drawImage(copy, 0, y); out.drawImage(copy, 0, y + H); } }
    if (kind === 'stretch') { const z = 1 + e * 3; out.drawImage(copy, W / 2 - W * z / 2, 0, W * z, H); }
    if (kind === 'pixel') { const s = Math.max(1, Math.round(q * 90)), w = Math.max(6, Math.round(W / s)), h = Math.max(6, Math.round(H / s)), g = glow.getContext('2d'); if (s > 1) { g.globalCompositeOperation = 'copy'; g.filter = 'none'; const a = Math.min(w, glow.width), b = Math.min(h, glow.height); g.drawImage(copy, 0, 0, a, b); out.imageSmoothingEnabled = false; out.drawImage(glow, 0, 0, a, b, 0, 0, W, H); out.imageSmoothingEnabled = true; } }
    if (kind === 'burn') { const P = rng(seed * 7 + 3); out.globalCompositeOperation = 'screen'; for (let i = 0; i < 4; i++) { const x = W * (P() * 1.2 - .1) + d * (1 - q) * W * .5, y = H * P(), r = Math.max(W, H) * (.35 + P() * .5), l = out.createRadialGradient(x, y, 0, x, y, r); l.addColorStop(0, `rgba(255,${150 + Math.round(P() * 80)},70,${q})`); l.addColorStop(.5, `rgba(230,70,20,${q * .6})`); l.addColorStop(1, 'rgba(0,0,0,0)'); out.fillStyle = l; out.fillRect(0, 0, W, H); } }
    if (kind === 'shake') { const x = Math.sin(q * 26) * 70 * q, y = Math.cos(q * 21) * 50 * q, z = 1 + q * .16; out.translate(W / 2 + x, H / 2 + y); out.rotate(Math.sin(q * 18) * .03 * q); out.scale(z, z); out.drawImage(copy, -W / 2, -H / 2); }
    if (kind === 'fold') { const N = 6, w = W / N; for (let i = 0; i < N; i++) { const k = ease.out(clamp(1.7 * (1 - q) - i / N * .7)), x = i * w; out.fillStyle = '#08080a'; out.fillRect(x - 1, 0, w + 2, H); if (k > .02) { out.drawImage(copy, x, 0, w, H, x + w * (1 - k) / 2, 0, w * k + .6, H); out.fillStyle = `rgba(0,0,0,${.6 * (1 - k)})`; out.fillRect(x, 0, w, H); } } }
    if (kind === 'split2') { const o = e * H * .5; out.drawImage(copy, 0, 0, W / 2, H, 0, -o, W / 2, H); out.drawImage(copy, 0, 0, W / 2, H, 0, H - o, W / 2, H); out.drawImage(copy, W / 2, 0, W / 2, H, W / 2, o, W / 2, H); out.drawImage(copy, W / 2, 0, W / 2, H, W / 2, o - H, W / 2, H); }
    out.restore();
  }

  /** what is seen around the picture window: paper, dots, a grid, stripes or the picture itself, far out of focus */
  function behind(s, t) {
    const F = s.fr, T = KIT.ui.T, th = KIT.look?.th || { in: '#1a2030', out: '#05070c', c: T.accent }, light = T.light; out.save();
    if (F.back === 'blur' || !light) { const g = glow.getContext('2d'); g.globalCompositeOperation = 'copy'; g.filter = light ? 'blur(9px) brightness(1.12) saturate(.7)' : 'blur(9px) brightness(.62) saturate(1.15)'; g.drawImage(s.base, 0, 0, glow.width, glow.height); g.filter = 'none'; out.imageSmoothingQuality = 'high'; out.drawImage(glow, -W * .12, -H * .12, W * 1.24, H * 1.24); out.fillStyle = light ? `rgba(${T.veil},.55)` : 'rgba(0,0,0,.22)'; out.fillRect(0, 0, W, H); if (F.back === 'blur') { out.restore(); return; } }
    else { out.fillStyle = th.in; out.fillRect(0, 0, W, H); } const col = light ? T.ink : '#ffffff', kind = dir.backdrop || ['dots', 'grid', 'stripes', 'plain', 'waves'][D.seed % 5]; out.fillStyle = out.strokeStyle = col; out.globalAlpha = light ? .1 : .075;
    if (kind === 'dots') { const o = (t * 14) % 54; for (let x = -54; x < W + 54; x += 54) for (let y = -54; y < H + 54; y += 54) { out.beginPath(); out.arc(x + o, y + o, 4.5, 0, 7); out.fill(); } }
    if (kind === 'grid') { const o = (t * 12) % 72; out.lineWidth = 2; out.beginPath(); for (let x = -72; x < W + 72; x += 72) { out.moveTo(x + o, 0); out.lineTo(x + o, H); } for (let y = -72; y < H + 72; y += 72) { out.moveTo(0, y + o); out.lineTo(W, y + o); } out.stroke(); }
    if (kind === 'stripes') { const o = (t * 30) % 120; out.lineWidth = 34; out.beginPath(); for (let x = -H - 120; x < W + 120; x += 120) { out.moveTo(x + o, H + 40); out.lineTo(x + o + H + 40, 0); } out.stroke(); }
    if (kind === 'waves') { out.lineWidth = 3; for (let j = 0; j < H / 46 + 2; j++) { out.beginPath(); for (let x = -20; x <= W + 20; x += 24) out[x < 0 ? 'moveTo' : 'lineTo'](x, j * 46 + Math.sin(x * .011 + j * .6 + t * .8) * 16); out.stroke(); } }
    out.restore();
  }
  const PICTURE = /^(photo|portrait|newspaper)$/;
  /** how far the edit has moved the picture at this moment, and the window it is seen through */
  /** the opener cuts by itself: the edit only adds a knock at every cut */
  function shake(s, t, m) { const q = (s.shot.cutsAt || [0]).reduce((n, a) => n + (t >= a ? Math.exp(-(t - a) * 15) : 0), 0); return { ...m, s: 1.03 + .05 * q, x: Math.sin(t * 95) * 10 * q, y: Math.cos(t * 83) * 10 * q, r: 0, blur: 0 }; }
  function moveAt(s, now, t) {
    const R = s.fr.rect || [0, 0, W, H], cx = R[0] + R[2] / 2, cy = R[1] + R[3] / 2, first = s.lib && s.shot.hook && !s.lib.film, m = s.begins ? shake(s, now, move(s, now)) : first ? hookMove(s, now, move(s, now)) : move(s, t);
    if (s.lib && !WIDE && (s.shot.scene?.type === 'portrait' && s.shot.scene.sub || !PICTURE.test(s.shot.scene?.type || ''))) m.y -= Math.max(0, cy + (1285 - cy) * (1 + (m.s - 1) * .5) - 1290 + (first ? m.y : 0));            // a zoom never pushes a label under the subtitles
    return [m, R, cx, cy];
  }
  /** the words of a scene that stand on 3D surfaces, or in a flat drawing, in picture pixels around the middle of the window, before the edit moves it: [key, x0, y0, x1, y1, words] */
  function written(s) {
    const F = s.fr, R = F.rect || [0, 0, W, H], cx = R[0] + R[2] / 2, cy = R[1] + R[3] / 2, plain = (x) => String(x).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim(), said = s.said ??= new Set(plain(JSON.stringify(Object.values(s.shot.scene || {}))).split(' ')), ours = (w) => w && w.split(' ').every((x) => said.has(x)), v = new THREE.Vector3(), all = [];
    if (!s.uses3d) { (art.texts || []).forEach(([x0, y0, x1, y1, str], n) => { const w = plain(str); if (ours(w) && (y1 - y0) * H >= 18) all.push([n + str, x0 * W - cx, y0 * H - cy, x1 * W - cx, y1 * H - cy, str]); }); return all; }
    s.scene.updateMatrixWorld(true); s.camera.updateMatrixWorld(true);
    s.scene.traverseVisible((o) => {
      const mat = o.isMesh && !o.isInstancedMesh && !Array.isArray(o.material) && o.material, T = mat && mat.map?.image?.texts, g = T && o.geometry.parameters; if (!T?.length || o.geometry.type !== 'PlaneGeometry' || mat.opacity < .4) return;
      const P = o.geometry.attributes.position, ws = (g.widthSegments || 1) + 1, hs = g.heightSegments || 1, [TL, TR, BL] = [0, ws - 1, hs * ws].map((i) => new THREE.Vector3().fromBufferAttribute(P, i)); TR.sub(TL); BL.sub(TL);          // the sheet may have been turned or bent
      T.forEach(([u0, v0, u1, v1, str], n) => {
        const w = plain(str); if (!ours(w)) return;
        const Q = [[u0, v0], [u1, v0], [u1, v1], [u0, v1]].map(([u, y]) => { v.copy(TL).addScaledVector(TR, u).addScaledVector(BL, y).applyMatrix4(o.matrixWorld).project(s.camera); return [((v.x + 1) * 540 - F.x0) * F.px - cx, ((1 - v.y) * 960 - F.y0) * F.px - cy, v.z]; });
        if (Q.some((q) => q[2] > 1)) return; const area = (Q[1][0] - Q[0][0]) * (Q[3][1] - Q[0][1]) - (Q[1][1] - Q[0][1]) * (Q[3][0] - Q[0][0]); if (area <= 0 && mat.side === 0) return;
        const X = Q.map((q) => q[0]), Y = Q.map((q) => q[1]), y0 = Math.min(...Y), y1 = Math.max(...Y); if (y1 - y0 >= 18) all.push([o.id + '.' + n, Math.min(...X), y0, Math.max(...X), y1, str]);
      });
    }); return all;
  }
  /** what a word may fill: the window, and above the subtitles where these lie on the picture */
  const room = (s, m, R) => { const hw = R[2] / 2, hh = R[3] / 2, foot = (WIDE ? (s.fr.cap.y > 1000 ? 1080 : 925) : 1290) - R[1] - hh, r = Math.abs(m.r) * .5; return [(-hw - m.x) / m.s + 14 + hh * r, (-hh - m.y) / m.s + 14 + hw * r, (hw - m.x) / m.s - 14 - hh * r, (Math.min(hh, foot) - m.y) / m.s - 14 - hw * r]; };
  const seenPart = ([, x0, y0, x1, y1], [a, b, c, d]) => Math.min(Math.max(0, Math.min(x1, c) - Math.max(x0, a)) / (x1 - x0), Math.max(0, Math.min(y1, d) - Math.max(y0, b)) / (y1 - y0));
  const PANS = /^(board|news|crowd|move|newspaper|cause|globe|map_route|map_zone)$/;            // here the camera travels from one card to the next: only what it rests on has to be whole
  /** the camera comes closer, and a small window cuts: before its first frame a scene is played at four moments, and its view is widened or shifted just enough for every word to stay whole */
  function fit(s, play) {
    s.fitted = true; const own = { ...KIT.sceneMeta[s.shot.scene?.type], ...KIT.varMeta[`${s.shot.scene?.type}.${s.shot.scene?.v}`] }; if (own?.brand || own?.whole) return; const F = s.fr, D0 = s.shot.dur, need = [], pans = PANS.test(s.shot.scene?.type || ''); let q = 1;
    for (const at of [.42, .6, .8, .985]) {
      const now = D0 * at, t = play(now), [m, R] = moveAt(s, now, t), A = room(s, m, R), here = written(s); if (!here.length) continue; play(Math.max(0, now - .1)); const then = new Map(written(s).map((x) => [x[0], x]));
      for (const x of here) { const b = then.get(x[0]); if (!b || Math.hypot(b[1] - x[1], b[2] - x[2]) > 28 || Math.hypot(b[3] - x[3], b[4] - x[4]) > 28) continue; if (seenPart(x, A) < (pans ? .6 : 0)) continue; const mx = .25 * (x[4] - x[2]), my = .5 * (x[4] - x[2]); need.push([[x[0], x[1] - mx, x[2] - my, x[3] + mx, x[4] + my], A]); }          // the card around the words belongs to them. Still flying in: not yet to be read
    }
    if (!need.length || need.every(([x, A]) => seenPart(x, A) > .999)) return;
    const Z = F.rect || [0, 0, W, H], free = (i, k) => (1.05 - k) * Z[2 + i] / 2;          // whatever was in view before stays in view
    const span = (i, k) => [Math.max(-free(i, k), ...need.map(([x, A]) => A[i] - k * x[i + 1])), Math.min(free(i, k), ...need.map(([x, A]) => A[i + 2] - k * x[i + 3]))], near = ([a, b]) => (a > b ? (a + b) / 2 : clamp(0, a, b));
    while (q > .64) { const [a, b] = span(0, q), [c, d] = span(1, q); if (a <= b && c <= d) break; q -= .02; }
    const R = F.rect || [0, 0, W, H], cx = R[0] + R[2] / 2, cy = R[1] + R[3] / 2, X = F.x0 + cx / F.px, Y = F.y0 + cy / F.px, dx = near(span(0, q)), dy = near(span(1, q)); F.px *= q; F.x0 = X - (cx + dx) / F.px; F.y0 = Y - (cy + dy) / F.px; if (WIDE) F.x1 = F.x0 + W / F.px;
  }
  const HEAVY = { halftone: 1, engrave: 1, pencil: 1, led: 1, cutout: 1, ink: 1 };

  function render(id, frame) {
    const s = open(id), now = frame / D.fps, k_ = clamp(now / s.shot.dur), L = s.lib ? { vignette: .42, grain: .05, ...(s.lib.look || {}), ...(KIT.look?.grade || {}), ...(s.begins ? { vignette: .2, grain: .03, bloom: 0, filter: '', scanlines: false, pixelate: 0 } : {}) } : D.style.look, F = s.fr;
    const first = s.lib && s.shot.hook && !s.lib.film, stop = s.lib && dir.motion === 'stop', t0 = stop ? Math.floor(now * 12) / 12 : now, t = first && !s.begins ? Math.min(s.shot.dur, t0 + .55 * clamp(1 - now / 1.8)) : t0, k = stop || first ? clamp(t / s.shot.dur) : k_, medium = s.lib && dir.medium && dir.medium !== 'film' && !painting(s) ? dir.medium : '', T = KIT.ui.T;
    const a = art.getContext('2d'), h = hud.getContext('2d'), u = top.getContext('2d');
    KIT.ctx = s.ctx; KIT.words = s.shot.words; s.ctx.boxes = []; s.ctx.pips = []; s.capBox = null; KIT.fr = F; if (WIDE) KIT.wide = F;
    if (s.begins) s.fitted = true; if (s.lib && !s.fitted) { art.plain = s.uses3d; fit(s, (x) => { art.texts = []; a.globalAlpha = h.globalAlpha = 1; onPicture(a, F); onPicture(h, F); const y = first ? Math.min(s.shot.dur, x + .55 * clamp(1 - x / 1.8)) : x; s.ctx.fx.forEach((e) => e.update(y)); s.scene.traverse((o) => { if (o.userData.tick) o.userData.tick(y); if (o.userData.spin) o.rotation.y = y * 1.6; }); s.update(y, clamp(y / s.shot.dur)); s.ctx.boxes = []; s.ctx.pips = []; return y; }); art.plain = true; }
    for (const c of [a, h, u]) { c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.filter = 'none'; c.clearRect(0, 0, W, H); } onPicture(a, F); onPicture(h, F);
    a.save(); s.ctx.fx.forEach((e) => e.update(t)); s.scene.traverse((o) => { if (o.userData.tick) o.userData.tick(t); if (o.userData.spin) o.rotation.y = t * 1.6; });
    s.update(t, k); a.restore();
    out.setTransform(1, 0, 0, 1, 0, 0); out.filter = 'none'; out.globalAlpha = 1; out.clearRect(0, 0, W, H);
    let base = art;
    if (s.uses3d) { renderer.setViewport(0, 0, W, H); renderer.setScissorTest(false);
      if (F.px !== 1 || F.x0 || F.y0) { const v = s.camera.view, oy = v?.enabled ? v.offsetY : 0, ox = v?.enabled ? v.offsetX : 0; s.camera.setViewOffset(1080, 1920, F.x0 + ox, F.y0 + oy, W / F.px, H / F.px); renderer.render(s.scene, s.camera); s.camera.setViewOffset(1080, 1920, ox, oy, 1080, 1920); }
      else if (s.ctx.paint) s.ctx.paint(renderer); else renderer.render(s.scene, s.camera);
      base = gl; }
    const raw = base; if (medium) { const th = KIT.look?.th || {}, light = !!KIT.look?.light && !s.ctx.night;
      if (!light) {                                                            // a dark look turns everything bright into plain white: a sunny scene is dimmed first, so its shapes stay
        const c = tiny.getContext('2d', { willReadFrequently: true }); c.globalCompositeOperation = 'copy'; c.drawImage(base, 0, 0, 27, 48); const q = c.getImageData(0, 0, 27, 48).data; let n = 0; for (let i = 0; i < q.length; i += 4) n += (q[i] * .3 + q[i + 1] * .59 + q[i + 2] * .11) / 255 * (q[i + 3] / 255);
        const l = n / (27 * 48), g = l > .36 ? (.36 / l) ** .85 : 1; if (g < .98) { const d = dimmed.getContext('2d'); d.globalCompositeOperation = 'copy'; d.filter = `brightness(${g.toFixed(3)}) contrast(1.12)`; d.drawImage(base, 0, 0); d.filter = 'none'; base = dimmed; } }
      base = KIT.medium.apply(medium, base, { t, seed: D.seed, light, ink: light ? T.ink : '#f6ead2', paper: light ? th.in : KIT.look?.light ? '#12141c' : new THREE.Color(th.out || '#0a0a10').lerp(new THREE.Color(th.in || '#1a1a22'), .35).getStyle(), acc: inkOf(medium, T.accent, light), acc2: inkOf(medium, KIT.look?.pal?.[1] || th.rim || T.accent, light) }); }
    if (medium && raw !== base && PICTURE.test(s.shot.scene?.type || '') && !{ film: 1, duotone: 1, riso: 1 }[medium]) {          // a real photo stays recognisable under the drawing
      const c = mixed.getContext('2d'); c.globalCompositeOperation = 'copy'; c.globalAlpha = 1; c.drawImage(base, 0, 0); c.globalCompositeOperation = 'source-over'; c.globalAlpha = .66; c.drawImage(raw, 0, 0); c.globalAlpha = 1; base = mixed; }
    s.base = base; const [m, R, cx, cy] = moveAt(s, now, t);
    s.move = m; s.window = R;
    if (F.back || m.x || m.y || F.bars || F.panel || F.rail) behind(s, now);
    // ---- the picture, inside its window
    out.save();
    if (F.rot) { out.translate(cx, cy); out.rotate(F.rot + Math.sin(now * .6) * .004); out.translate(-cx, -cy); }
    if (F.border) { out.save(); out.shadowColor = 'rgba(0,0,0,.55)'; out.shadowBlur = 60; out.shadowOffsetY = 26; out.fillStyle = T.light ? '#ffffff' : '#f4efe6'; out.fillRect(R[0] - F.border, R[1] - F.border, R[2] + 2 * F.border, R[3] + 2 * F.border); out.restore(); }
    else if (F.back && F.rect && !F.page) { out.save(); out.shadowColor = `rgba(0,0,0,${T.light ? .28 : .6})`; out.shadowBlur = 50; out.shadowOffsetY = 18; out.fillStyle = '#000'; out.beginPath(); out.roundRect(...R, F.r || 0); out.fill(); out.restore(); }
    if (F.rect || F.rail) { out.beginPath(); out.roundRect(...R, F.r || 0); out.clip(); }
    out.save(); if (m.s !== 1 || m.r || m.x || m.y) { out.translate(cx + m.x, cy + m.y); out.rotate(m.r); out.scale(m.s, m.s); out.translate(-cx, -cy); }
    if (L.filter || m.blur > .4) out.filter = `${L.filter || ''} ${m.blur > .4 ? `blur(${m.blur.toFixed(1)}px)` : ''}`.trim();
    if (L.pixelate > 1) { small.width = Math.round(W / L.pixelate); small.height = Math.round(H / L.pixelate); const sg = small.getContext('2d'); sg.drawImage(base, 0, 0, small.width, small.height); out.imageSmoothingEnabled = false; out.drawImage(small, 0, 0, W, H); out.imageSmoothingEnabled = true; }
    else out.drawImage(base, 0, 0);
    if (s.uses3d) out.drawImage(art, 0, 0);
    out.filter = 'none';
    const bloom = L.bloom ?? (s.lib && s.uses3d ? .34 : 0);
    if (bloom && !HEAVY[medium]) { const g = glow.getContext('2d'); g.globalCompositeOperation = 'copy'; g.filter = 'brightness(.74) contrast(2) saturate(1.25) blur(7px)'; g.drawImage(base, 0, 0, glow.width, glow.height); g.filter = 'none'; out.save(); out.globalCompositeOperation = 'screen'; out.globalAlpha = bloom; out.imageSmoothingQuality = 'high'; out.drawImage(glow, 0, 0, W, H); out.restore(); }
    for (const p of s.ctx.pips) {
      const cam2 = new THREE.PerspectiveCamera(p.view.fov || 40, p.w / p.h, .1, 1200); cam2.position.copy(v3(p.view.pos)); cam2.lookAt(v3(p.view.look));
      renderer.setScissorTest(true); renderer.setViewport(0, H - p.h, p.w, p.h); renderer.setScissor(0, H - p.h, p.w, p.h); renderer.render(s.scene, cam2); renderer.setScissorTest(false); renderer.setViewport(0, 0, W, H);
      out.save(); out.globalAlpha = ease.out(p.k); out.shadowColor = 'rgba(0,0,0,.6)'; out.shadowBlur = 30; out.fillStyle = '#fff'; out.beginPath(); out.roundRect(p.x - 6, p.y - 6, p.w + 12, p.h + 12, 20); out.fill(); out.shadowColor = 'transparent'; out.beginPath(); out.roundRect(p.x, p.y, p.w, p.h, 16); out.clip(); out.drawImage(gl, 0, 0, p.w, p.h, p.x, p.y, p.w, p.h); out.restore();
    }
    out.restore();
    if (L.scanlines && !painting(s)) { out.fillStyle = 'rgba(0,0,0,.16)'; for (let y = 0; y < H; y += 6) out.fillRect(0, y, W, 2); }
    if (L.vignette && medium !== 'pencil') { const r0 = Math.min(620, R[3] * .5), v = out.createRadialGradient(cx, cy, r0, cx, cy, Math.hypot(R[2], R[3]) * .568); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, `rgba(0,0,0,${L.vignette * (F.rect ? .7 : 1)})`); out.fillStyle = v; out.fillRect(0, 0, W, H); }
    out.save(); if (m.s !== 1 || m.r || m.x || m.y) { const z = 1 + (m.s - 1) * .5; out.translate(cx + m.x, cy + m.y); out.rotate(m.r * .5); out.scale(z, z); out.translate(-cx, -cy); } s.hudM = out.getTransform(); if (!CLEAN) out.drawImage(hud, 0, 0); out.restore();
    out.restore();
    if (CLEAN) return s;
    // ---- what the layout adds around it
    if (F.bars) { out.fillStyle = T.light ? (KIT.look?.th?.in || '#fff') : '#000'; if (!WIDE && !T.light) out.globalAlpha = .5;       // upright: the pattern behind shines through, a third of the picture must not be plain black
      out.fillRect(0, 0, W, R[1]); out.fillRect(0, R[1] + R[3], W, H); out.fillStyle = T.accent; out.globalAlpha = .9; out.fillRect(0, R[1] - 3, W * k_, 3); out.globalAlpha = 1; }
    if (F.panel) { const [x, y, w, hh] = F.panel, e = first || s.index && s.prevPanel !== false ? 1 : ease.out(clamp(now / .4)); out.fillStyle = panelColor(s); out.shadowColor = 'rgba(0,0,0,.4)'; out.shadowBlur = 36; if (WIDE) out.fillRect(x, y, w * e, hh); else { out.beginPath(); out.moveTo(0, 0); out.lineTo(W, 0); out.lineTo(W, (hh - (s.index % 2 ? 46 : 0)) * e); out.lineTo(0, (hh - (s.index % 2 ? 0 : 46)) * e); out.fill(); } out.shadowColor = 'transparent'; }
    if (F.page) { out.strokeStyle = T.accent; out.lineWidth = 3; const c = 46, [x, y, w, hh] = R; for (const [px, py, dx, dy] of [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + hh, 1, -1], [x + w, y + hh, -1, -1]]) { out.beginPath(); out.moveTo(px + dx * -14, py + dy * (c - 14)); out.lineTo(px - dx * 14, py - dy * 14); out.lineTo(px + dx * (c - 14), py - dy * 14); out.stroke(); } out.fillStyle = T.ink; out.globalAlpha = .8; out.font = "500 26px 'JetBrains Mono', 'Nirmala UI'"; out.textBaseline = 'middle'; out.textAlign = 'left'; out.fillText(String(s.index + 1).padStart(2, '0') + ' / ' + String(D.shots.length).padStart(2, '0'), x, y - 48); out.textAlign = 'right'; const tt = new Date(Math.round((s.shot.start || 0) * 1000 + now * 1000)).toISOString().slice(14, 21).replace('.', ':'); out.fillText(tt, x + w, y - 48); out.globalAlpha = 1; }
    if (F.rail) { const rc = KIT.look?.pal?.[D.seed % 3] || T.accent; out.fillStyle = rc; out.fillRect(0, 0, R[0], H); const ink = lum1(rc) > .45 ? '#0b0b0d' : '#ffffff', n = D.shots.length; out.save(); out.translate(R[0] / 2, H * .62); out.rotate(-Math.PI / 2); out.fillStyle = ink; out.textAlign = 'left'; out.textBaseline = 'middle'; const f = fitText(out, String(D.title || '').toUpperCase(), 1000, 44, 1, T.weight, T.head); out.font = f.font; out.fillText(f.lines[0] || '', 0, 2); out.restore(); out.fillStyle = ink; const y0 = 1260, y1 = 1500; out.globalAlpha = .28; out.fillRect(R[0] / 2 - 3, y0, 6, y1 - y0); out.globalAlpha = 1; out.fillRect(R[0] / 2 - 3, y0, 6, (y1 - y0) * (s.index + k_) / n); }
    if (L.grain) { out.globalAlpha = L.grain; out.globalCompositeOperation = 'overlay'; const ox = (frame * 137) % 540, oy = (frame * 251) % 960; for (let x = -ox * 2; x < W; x += 1080) for (let y = -oy * 2; y < H; y += 1920) out.drawImage(noise, x, y, 1080, 1920); out.globalCompositeOperation = 'source-over'; out.globalAlpha = 1; }
    if (L.letterbox) { out.fillStyle = '#000'; out.fillRect(0, 0, W, L.letterbox); out.fillRect(0, H - L.letterbox, W, L.letterbox); }
    u.setTransform(1, 0, 0, 1, 0, 0); if (WIDE) { subtitles(s, now); chapterTag(s, now); } else captions(s, now);
    if (first || s.lib?.film && s.shot.hook && D.film?.ink?.hook) hookText(s, now);
    if (s.shot.guest && KIT.toon?.guest) { u.setTransform(1, 0, 0, 1, 0, 0); KIT.toon.guest(u, s.shot.guest, { t: now, dur: s.shot.dur, words: s.shot.words, W, H }); }
    if (D.names && s.index === D.shots.length - 1) {           // whose photos were seen: the free licences ask for the names. Small, in the last picture of the film
      out.save(); out.font = `500 ${WIDE ? 15 : 17}px Inter, 'Nirmala UI', sans-serif`; out.textAlign = 'center'; out.textBaseline = 'alphabetic'; const L = []; let cur = '';
      for (const w of String(D.names).split(' ')) { const t = cur ? cur + ' ' + w : w; if (out.measureText(t).width > W - (WIDE ? 320 : 130) && cur) { L.push(cur); cur = w; } else cur = t; }
      L.push(cur); const n = Math.min(L.length, WIDE ? 9 : 14), lh = WIDE ? 20 : 23; out.globalAlpha = .82 * clamp((now - .3) / .4); out.shadowColor = 'rgba(0,0,0,.85)'; out.shadowBlur = 5; out.fillStyle = '#fff';
      for (let i = 0; i < n; i++) { out.fillText(L[i], W / 2, H - 22 - (n - 1 - i) * lh); out.fillText(L[i], W / 2, H - 22 - (n - 1 - i) * lh); } out.restore();
    }
    out.drawImage(top, 0, 0);
    const tr = s.shot.transition, q = 1 - now / (COVER[tr] ? .3 : .22);
    if (q > 0 && s.index > 0) {
      if (tr === 'flash') { out.fillStyle = `rgba(255,255,255,${q * .85})`; out.fillRect(0, 0, W, H); }
      if (tr === 'fade') { out.fillStyle = `rgba(${KIT.ui.T.light ? KIT.ui.T.veil : '0,0,0'},${q})`; out.fillRect(0, 0, W, H); }
      if (tr === 'whip' || tr === 'zoom' || tr === 'spin') { const c = copy.getContext('2d'), e = q * q, N = 10; c.globalCompositeOperation = 'copy'; c.drawImage(out.canvas, 0, 0); out.save(); for (let i = 0; i < N; i++) { out.globalAlpha = 1 / (i + 1); out.setTransform(1, 0, 0, 1, 0, 0); if (tr === 'whip') { const x = (.3 + i / N) * e * 380, z = 1 + e * .75; out.translate(W / 2 + x, H / 2); out.scale(z, z); } else if (tr === 'spin') { const z = 1 + e * (1.0 + i / N * .3); out.translate(W / 2, H / 2); out.rotate((s.index % 2 ? -1 : 1) * e * (.35 + i / N * .3)); out.scale(z, z); } else { const z = 1 + e * (.1 + i / N * .22); out.translate(W / 2, H / 2); out.scale(z, z); } out.drawImage(copy, -W / 2, -H / 2); } out.restore(); }   // true motion blur: averaged copies, no ghost edges
      if (tr === 'glitch') { const c = copy.getContext('2d'), G = rng(frame * 13 + s.index); c.globalCompositeOperation = 'copy'; c.drawImage(out.canvas, 0, 0); for (let i = 0; i < 14; i++) { const y = G() * H, h = 20 + G() * 150, x = (G() - .5) * 340 * q; out.drawImage(copy, 0, y, W, h, x, y, W, h); } out.save(); out.globalCompositeOperation = 'screen'; out.globalAlpha = .5 * q; out.drawImage(copy, 26 * q, 0); out.drawImage(copy, -26 * q, 0); out.restore(); }
      if (MOVES[tr]) moved(tr, q, s.index);
      if (COVER[tr]) cover(tr, q, s.index, 1);
    }
    if (COVER[s.shot.out]) { const e = 1 - (s.shot.dur - t) / .2; if (e > 0) cover(s.shot.out, ease.inOut(e), s.index + 1, -1); }          // the shape closes over this shot, the next shot opens it again
    return s;
  }
  const seek = (id, frame, quality = .92) => { render(id, frame); return out.canvas.toDataURL('image/jpeg', quality); };

  // hardware encoding inside the page: frames never leave the GPU as pictures
  let enc = null;
  const b64 = (list) => { const n = list.reduce((a, x) => a + x.length, 0), all = new Uint8Array(n); let o = 0; for (const x of list) { all.set(x, o); o += x.length; } let s = ''; for (let i = 0; i < n; i += 32768) s += String.fromCharCode.apply(null, all.subarray(i, i + 32768)); return btoa(s); };
  async function canEncode() {
    if (!('VideoEncoder' in window)) return null;
    for (const hw of ['prefer-hardware', 'prefer-software']) { const cfg = { codec: 'avc1.640033', width: W, height: H, bitrate: 26e6, framerate: D.fps, hardwareAcceleration: hw, latencyMode: 'quality', avc: { format: 'annexb' } }; try { if ((await VideoEncoder.isConfigSupported(cfg)).supported) return cfg; } catch {} }
    return null;
  }
  async function encode(id, from, to, last) {
    if (from === 0) { const cfg = await canEncode(); enc = { parts: [], err: null }; const me = enc; enc.e = new VideoEncoder({ output: (c) => { const u = new Uint8Array(c.byteLength); c.copyTo(u); me.parts.push(u); }, error: (x) => { me.err = String(x); } }); enc.e.configure(cfg); }
    for (let f = from; f < to; f++) { render(id, f); const v = new VideoFrame(out.canvas, { timestamp: Math.round(f * 1e6 / D.fps), duration: Math.round(1e6 / D.fps) }); enc.e.encode(v, { keyFrame: f % 60 === 0 }); v.close(); while (enc.e.encodeQueueSize > 3 && !enc.err) await new Promise((r) => setTimeout(r, 1)); if (enc.err) throw new Error('encoder: ' + enc.err); }
    if (last) { await enc.e.flush(); enc.e.close(); if (enc.err) throw new Error('encoder: ' + enc.err); }
    return b64(enc.parts.splice(0));
  }

  /** which written words does the edge of the picture, or the subtitle zone, cut off? */
  function cut(s) {
    let worst = '', most = .08; const pans = PANS.test(s.shot.scene?.type || ''), A = room(s, s.move, s.window).map((v, i) => v + (i < 2 ? -8 : 8));
    for (const x of written(s)) { const out = 1 - seenPart(x, A); if (out > most && !(pans && out > .4)) { most = out; worst = `${x[5].slice(0, 40)} (${Math.round(out * 100)}%)`; } } return worst;
  }

  // programmatic QA for one frame
  function check(id, frame) {
    const h = hud.getContext('2d'), seen = [], write = h.fillText; h.fillText = function (str, x, y, ...r) {              // every word the scene writes, and where it lands on the finished picture
      if (String(str).trim() && h.globalAlpha > .4) { const q = h.measureText(str); seen.push([h.getTransform(), x - q.actualBoundingBoxLeft, y - q.actualBoundingBoxAscent, x + q.actualBoundingBoxRight, y + q.actualBoundingBoxDescent, String(str)]); }
      return write.call(h, str, x, y, ...r); };
    let s; try { s = render(id, frame); } finally { delete h.fillText; }
    const issues = [];
    if (s.capBox && s.hudM) for (const [m, x0, y0, x1, y1, str] of seen) {
      const p = s.hudM.multiply(m), a = p.transformPoint({ x: x0, y: y0 }), b = p.transformPoint({ x: x1, y: y1 }), c = s.capBox, w = Math.min(b.x, c.x + c.w) - Math.max(a.x, c.x), hh = Math.min(b.y, c.y + c.h) - Math.max(a.y, c.y);
      if (w > 0 && hh > 0 && w * hh > .2 * (b.x - a.x) * (b.y - a.y)) { issues.push({ code: 'covered', critical: false, msg: `the subtitle covers "${str.slice(0, 40)}"` }); break; }
    }
    for (const [code, msg] of s.ctx.faults?.() || []) issues.push({ code, critical: false, msg });
    const lost = s.lib && s.uses3d ? cut(s) : '';          // (a flat drawing is measured in fit()) if (lost) issues.push({ code: 'cut', critical: false, msg: `the edge of the picture cuts "${lost}"` });
    const sw = WIDE ? 96 : 54, sh = 150 - sw, sm = mk(sw, sh), g = sm.getContext('2d', { willReadFrequently: true }); g.drawImage(s.base, 0, 0, sw, sh);
    const px = g.getImageData(0, 0, sw, sh).data, hist = new Map(); let sum = 0, sum2 = 0; const n = 54 * 96;
    for (let i = 0; i < px.length; i += 4) { const key = (px[i] >> 4) << 8 | (px[i + 1] >> 4) << 4 | (px[i + 2] >> 4); hist.set(key, (hist.get(key) || 0) + 1); const l = .3 * px[i] + .59 * px[i + 1] + .11 * px[i + 2]; sum += l; sum2 += l * l; }
    const dominant = Math.max(...hist.values()) / n, std = Math.sqrt(Math.max(0, sum2 / n - (sum / n) ** 2));
    if (std < 6 && !s.ctx.boxes.length) issues.push({ code: 'blank', critical: true, msg: 'frame is blank or a single flat colour' });
    else if (dominant > .88 && s.uses3d) issues.push({ code: 'flat', critical: false, msg: `one colour fills ${Math.round(dominant * 100)}% of the frame` });
    let occlusion = 0;
    if (s.uses3d && !s.lib) {
      const rc = new THREE.Raycaster(); s.scene.updateMatrixWorld(true);
      const solid = []; s.scene.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && !o.userData.floor && !o.material.transparent && o.visible) solid.push(o); });
      const top = (o) => { while (o.parent && o.parent !== s.scene) o = o.parent; return o; };
      const near = new Map(); let total = 0;
      for (let ix = 0; ix < 7; ix++) for (let iy = 0; iy < 11; iy++) { rc.setFromCamera(new THREE.Vector2((ix + .5) / 7 * 2 - 1, (iy + .5) / 11 * 2 - 1), s.camera); total++; const hit = rc.intersectObjects(solid, false)[0]; if (hit && hit.distance < 2.4) { const o = top(hit.object); if (!o.userData.person) near.set(o, (near.get(o) || 0) + 1); } }
      occlusion = near.size ? Math.max(...near.values()) / total : 0;
      if (occlusion > .45) issues.push({ code: 'occluded', critical: true, msg: `camera is blocked: one nearby object covers ${Math.round(occlusion * 100)}% of the view` });
      const hd = heads(s);
      if (s.ctx.people.length && !hd.some((q) => q.x > 0 && q.x < W && q.y > 60 && q.y < H - 120)) issues.push({ code: 'subject_offscreen', critical: true, msg: 'no character head is inside the frame' });
      const main = s.ctx.people[0], mh = hd.find((q) => q.p === main);
      if (mh) {
        rc.set(s.camera.position, mh.pos.clone().sub(s.camera.position).normalize()); const hit = rc.intersectObjects(solid, false)[0];
        if (hit && hit.distance < s.camera.position.distanceTo(mh.pos) - 1.1) { let o = hit.object, mine = false; while (o) { if (o === main.root) mine = true; o = o.parent; } if (!mine) issues.push({ code: 'subject_blocked', critical: true, msg: 'the main character is hidden behind an object' }); }
      }
      if (s.ctx.people.length < 6) for (let i = 0; i < hd.length; i++) for (let j = i + 1; j < hd.length; j++) if (Math.hypot(hd[i].x - hd[j].x, hd[i].y - hd[j].y) < (hd[i].r + hd[j].r) * .55) issues.push({ code: 'overlap', critical: false, msg: `characters ${hd[i].p.id} and ${hd[j].p.id} overlap each other` });
    }
    const boxes = [...s.ctx.boxes, ...(s.capBox && !WIDE ? [s.capBox] : [])]; if (WIDE && s.capBox && (s.capBox.x < 90 || s.capBox.x + s.capBox.w > 1830)) issues.push({ code: 'overflow', critical: true, msg: 'caption leaves the frame' });
    const X0 = WIDE ? s.fr.x0 + 20 : KIT.SAFE.x0 - 4, X1 = WIDE ? s.fr.x1 - 20 : KIT.SAFE.x1 + 4;                 // a film shows more to the left and right than a short
    for (const b of boxes) if (b.x < X0 || b.x + b.w > X1 || b.y < KIT.SAFE.y0 - 4 || b.y + b.h > KIT.SAFE.y1 + 4) issues.push({ code: 'overflow', critical: true, msg: `${b.kind} "${String(b.text).slice(0, 40)}" leaves the safe zone` });
    const solidBoxes = s.ctx.boxes.filter((b) => ['title', 'stat', 'callout', 'card', 'plaque', 'badge', 'dimension', 'bars', 'graph', 'pip', 'route'].includes(b.kind));
    for (let i = 0; i < solidBoxes.length; i++) for (let j = i + 1; j < solidBoxes.length; j++) {
      const A = solidBoxes[i], B = solidBoxes[j], ov = Math.max(0, Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x)) * Math.max(0, Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y));
      if (ov > .3 * Math.min(A.w * A.h, B.w * B.h)) issues.push({ code: 'hud_collision', critical: true, msg: `HUD elements "${A.text}" and "${B.text}" overlap` });
    }
    if (s.vfail) issues.push({ code: 'variant_error', critical: false, msg: s.vfail });
    if (s.failed) issues.push({ code: 'script_error', critical: true, msg: s.failed });
    return { id, frame, dominant: +dominant.toFixed(2), occlusion: +occlusion.toFixed(2), issues };
  }
  /** the single pictures of a real clip, only while its shot is being drawn */
  async function load(id) {
    const c = D.shots.find((s) => s.id === id)?.clip; KIT.data.clips = {}; if (!c) return; const L = new Array(c.n); let next = 0;
    await Promise.all(Array.from({ length: 8 }, async () => { while (next < c.n) { const i = next++, im = new Image(); im.src = `${c.url}${String(i + 1).padStart(4, '0')}.jpg`; await im.decode().then(() => { L[i] = im; }, () => {}); } })); KIT.data.clips[id] = L.filter(Boolean);
  }
  return { ready, load, seek, check, encode, canEncode };
})();
