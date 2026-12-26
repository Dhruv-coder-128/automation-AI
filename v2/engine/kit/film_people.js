// People of a drawn film: flat, inked figures (canvas) that stand as cards in the 3D world. One function draws a person in any pose, face and clothes.
// Units are metres, origin between the feet, y goes up. Everything is a function of the time given in `st`.
'use strict';
KIT.people = (() => {
  const INK = '#1e1418', SKIN = ['#f0c79c', '#e2ab7a', '#c98a5a', '#a86d44', '#f3d5b5'], TAU = Math.PI * 2, rad = (d) => d * Math.PI / 180;
  const shade = (c, k) => { const q = new THREE.Color(c); q.getRGB(q, THREE.SRGBColorSpace); const f = (v) => Math.round(255 * clamp(k < 0 ? v * (1 + k) : v + (1 - v) * k)); return `rgb(${f(q.r)},${f(q.g)},${f(q.b)})`; };
  // arm = [upper, fore] in degrees: 0 hangs down, 90 points outwards, 180 up, negative crosses the body. R = the person's arm on the right of the picture.
  const s = Math.sin, POSE = {
    stand: (t) => ({ L: [13, 9], R: [13, 9], bob: s(t * 2) * .006 }),
    talk: (t) => ({ L: [16, 20 + 10 * s(t * 3)], R: [38 + 12 * s(t * 4.2), 108 + 26 * s(t * 5.1)], tilt: 3 * s(t * 2.6), bob: s(t * 5) * .008 }),
    explain: (t) => ({ L: [40 + 9 * s(t * 3.1), 104 + 18 * s(t * 4)], R: [40 + 9 * s(t * 3.7 + 1), 104 + 18 * s(t * 4.4 + 2)], tilt: 3 * s(t * 2.3) }),
    wave: (t) => ({ L: [14, 8], R: [140, 168 + 24 * s(t * 9)], tilt: 4 }),
    cheer: (t) => ({ L: [146 + 8 * s(t * 9), 172], R: [146 - 8 * s(t * 9), 172], hop: Math.abs(s(t * 7)) * .07 }),
    point: (t) => ({ L: [14, 8], R: [86 + 2 * s(t * 3), 92 + 2 * s(t * 3)], lean: 2 }),
    pointup: () => ({ L: [48, -44], R: [60, 172] }),
    think: (t) => ({ L: [26, -66], R: [16, -158], tilt: 5 + 2 * s(t * 1.4) }),
    shrug: (t) => ({ L: [38, 118 + 4 * s(t * 3)], R: [38, 118 + 4 * s(t * 3)], tilt: 5, bob: .02 }),
    cross: () => ({ L: [20, -72], R: [20, -80] }),
    hips: () => ({ L: [48, -44], R: [48, -44], lean: -1 }),
    hold: (t) => ({ L: [18, -62], R: [18, -62], bob: s(t * 2) * .006 }),
    give: (t) => ({ L: [14, 8], R: [52, 84 + 3 * s(t * 3)], lean: 3 }),
    write: (t) => ({ L: [22, -58], R: [22, -56 + 7 * s(t * 13)], tilt: 7, down: 1 }),
    work: (t) => ({ L: [34, 62 + 16 * s(t * 7)], R: [34, 62 + 16 * s(t * 7 + 1.6)], lean: 5, bob: Math.abs(s(t * 7)) * .015 }),
    hammer: (t) => { const k = Math.max(0, s(t * 6)); return { L: [30, 60], R: [60 + 90 * k, 80 + 95 * k], lean: 6 - 5 * k }; },
    push: (t) => ({ L: [66, 86], R: [74, 90], lean: 13, step: t * 5 }),
    pull: (t) => ({ L: [62, 84], R: [70, 88], lean: -13 + 2 * s(t * 5), step: t * 4 }),
    lift: (t) => ({ L: [158, 176], R: [158, 176], bob: s(t * 6) * .01 }),
    phone: (t) => ({ L: [14, 10], R: [28, -166], tilt: -5 + 2 * s(t * 2) }),
    pray: () => ({ L: [16, -128], R: [16, -128] }),
    salute: () => ({ L: [8, 4], R: [96, -150] }),
    scared: (t) => ({ L: [32, -160 + 3 * s(t * 26)], R: [32, -160 + 3 * s(t * 26)], lean: -3, shake: .008 }),
    panic: (t) => ({ L: [128 + 26 * s(t * 12), 160], R: [128 - 26 * s(t * 12), 160], hop: Math.abs(s(t * 11)) * .05, shake: .006 }),
    cry: (t) => ({ L: [26, -166], R: [26, -166], tilt: 6, bob: s(t * 9) * .008, down: 1 }),
    laugh: (t) => ({ L: [30, -60], R: [30, -60], lean: -4 + 4 * s(t * 9), bob: s(t * 18) * .01 }),
    walk: (t) => ({ L: [26 * s(t * 8.5), 26 * s(t * 8.5) + 10], R: [-26 * s(t * 8.5), -26 * s(t * 8.5) + 10], step: t * 8.5, bob: Math.abs(s(t * 8.5)) * .02 }),
    run: (t) => ({ L: [58 * s(t * 14), 58 * s(t * 14) + 78], R: [-58 * s(t * 14), -58 * s(t * 14) + 78], step: t * 14, stride: 1.7, lean: 11, hop: Math.abs(s(t * 14)) * .05 }),
    sit: (t) => ({ L: [20, -50], R: [20, -50], sit: 1, bob: s(t * 2) * .005 }),
    sitwork: (t) => ({ L: [30, -64 + 5 * s(t * 11)], R: [30, -64 - 5 * s(t * 11)], sit: 1, down: 1, tilt: 4 }),
    drive: (t) => ({ L: [42, 58 + 5 * s(t * 2)], R: [42, 58 - 5 * s(t * 2)], sit: 1 }),
    fall: (t) => ({ L: [130 + 30 * s(t * 14), 150], R: [130 - 30 * s(t * 14), 150], step: t * 13, turn: 16 * s(t * 5) }),
    float: (t) => ({ L: [96 + 9 * s(t * 1.8), 104], R: [96 - 9 * s(t * 1.8), 104], bob: s(t * 1.6) * .05, turn: 7 * s(t * .9), step: .6 }),
    lie: () => ({ L: [12, 6], R: [12, 6], flat: 1 }),
    kneel: () => ({ L: [18, -60], R: [18, -60], sit: .6, down: 1 }),
  };
  // brow: [height, angle (+ worried, - angry)], eye: openness, lid, mouth kind
  const FACE = { neutral: [[0, 0], 1, 'line'], happy: [[.01, 4], 1, 'smile'], laugh: [[.02, 8], 0, 'laugh'], sad: [[.01, 20], .85, 'frown'], cry: [[.01, 24], 0, 'wail'], angry: [[-.03, -22], .8, 'grit'], shock: [[.06, 6], 1.3, 'o'], scared: [[.05, 22], 1.2, 'wave'],
    think: [[.02, -8], .75, 'side'], smug: [[-.01, -10], .55, 'smirk'], sleepy: [[0, 6], .35, 'line'], brave: [[-.03, -14], .9, 'line'], proud: [[.01, 2], 0, 'smile'], confused: [[.03, 14], 1, 'wave'] };
  const line = (g, w, c = INK) => { g.lineWidth = w; g.strokeStyle = c; g.lineCap = g.lineJoin = 'round'; g.stroke(); };
  const oval = (g, x, y, a, b, r = 0) => { g.beginPath(); g.ellipse(x, y, Math.max(.001, a), Math.max(.001, b), r, 0, TAU); };

  function limb(g, x0, y0, x1, y1, x2, y2, w, c, o = .017) { for (const [ww, cc] of [[w + 2 * o, INK], [w, c]]) { g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.lineTo(x2, y2); line(g, ww, cc); } }

  function held(g, name, x, y, t) {                                        // small things in a hand, drawn like the person
    const box = (w, h, c, r = .01) => { g.beginPath(); g.roundRect(x - w / 2, y - h / 2, w, h, r); g.fillStyle = c; g.fill(); line(g, .013); }, n = String(name || '').toLowerCase();
    if (/phone/.test(n)) { box(.08, .15, '#22242c', .015); g.fillStyle = '#9fe0d0'; g.fillRect(x - .03, y - .055, .06, .11); }
    else if (/paper|letter|document|file|map|ticket/.test(n)) { box(.17, .22, '#fbf5e2'); g.beginPath(); for (let i = 0; i < 4; i++) { g.moveTo(x - .055, y - .065 + i * .042); g.lineTo(x + .055 - (i === 3 ? .05 : 0), y - .065 + i * .042); } line(g, .008, '#7b6c60'); }
    else if (/money|cash|note|rupee|dollar/.test(n)) { box(.2, .11, '#7fb96f'); oval(g, x, y, .028, .028); g.fillStyle = '#d8efc8'; g.fill(); line(g, .008); }
    else if (/book/.test(n)) { box(.17, .22, '#b8452f'); g.fillStyle = '#f3d27a'; g.fillRect(x - .045, y - .05, .09, .03); }
    else if (/coin|gold/.test(n)) { oval(g, x, y, .055, .055); g.fillStyle = '#f2b631'; g.fill(); line(g, .013); }
    else if (/cup|tea|coffee|glass|bottle/.test(n)) { box(.09, .13, /bottle/.test(n) ? '#6fae8b' : '#f7efe0', .02); }
    else if (/hammer|axe|tool|wrench/.test(n)) { g.beginPath(); g.moveTo(x, y + .06); g.lineTo(x + .02, y - .3); line(g, .05); g.beginPath(); g.moveTo(x, y + .06); g.lineTo(x + .02, y - .3); line(g, .026, '#a8713c'); g.beginPath(); g.roundRect(x - .07, y - .37, .2, .09, .02); g.fillStyle = '#8d939b'; g.fill(); line(g, .013); }
    else if (/flag/.test(n)) { g.beginPath(); g.moveTo(x, y + .1); g.lineTo(x, y - .6); line(g, .022); g.beginPath(); g.moveTo(x, y - .6); g.quadraticCurveTo(x + .17, y - .66 + .02 * s(t * 6), x + .34, y - .58); g.lineTo(x + .34, y - .37); g.quadraticCurveTo(x + .17, y - .45 + .02 * s(t * 6), x, y - .38); g.closePath(); g.fillStyle = '#e2572b'; g.fill(); line(g, .013); }
    else if (/torch|lamp|lantern/.test(n)) { oval(g, x, y - .13, .055, .085 + .012 * s(t * 17)); g.fillStyle = '#ffb52e'; g.fill(); line(g, .011); g.beginPath(); g.moveTo(x, y - .05); g.lineTo(x, y + .13); line(g, .045); g.beginPath(); g.moveTo(x, y - .05); g.lineTo(x, y + .13); line(g, .022, '#a8713c'); }
    else if (/bag|case|suitcase/.test(n)) { g.translate(0, .13); box(.28, .2, '#9a5a2e', .03); g.beginPath(); g.arc(x, y - .1, .05, Math.PI, 0); line(g, .018); g.translate(0, -.13); }
    else if (/stick|sword|rod|gun|rifle/.test(n)) { for (const [w, c] of [[.045, INK], [.02, /sword/.test(n) ? '#d9dde2' : '#8a5a34']]) { g.beginPath(); g.moveTo(x, y + .12); g.lineTo(x + .1, y - .6); line(g, w, c); } }
    else if (n) box(.2, .18, '#c98f4e');
  }

  function clothes(g, c, hem, top, wT, wB) {
    const kind = c.wear, main = c.color, two = c.color2, shape = () => { g.beginPath(); g.moveTo(-wT, top + .02); g.quadraticCurveTo(-wT, top, -wT + .06, top - .012); g.lineTo(wT - .06, top - .012); g.quadraticCurveTo(wT, top, wT, top + .02); g.quadraticCurveTo(wB + .015, (top + hem) / 2, wB, hem - .03); g.quadraticCurveTo(wB, hem, wB - .05, hem); g.lineTo(-wB + .05, hem); g.quadraticCurveTo(-wB, hem, -wB, hem - .03); g.quadraticCurveTo(-wB - .015, (top + hem) / 2, -wT, top + .02); g.closePath(); };
    shape(); g.fillStyle = main; g.fill(); g.save(); shape(); g.clip();
    const poly = (p, f) => { g.beginPath(); p.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](x, y)); g.closePath(); g.fillStyle = f; g.fill(); line(g, .011); }, buttons = (n, y0 = top + .12, d = .11) => { for (let i = 0; i < n; i++) { oval(g, 0, y0 + i * d, .011, .011); g.fillStyle = '#f4ead6'; g.fill(); line(g, .006); } };
    if (kind === 'suit' || kind === 'coat') { poly([[-.09, top - .02], [.09, top - .02], [0, top + .3]], '#fbf7ee'); if (kind === 'suit') poly([[-.022, top + .01], [.022, top + .01], [.032, top + .22], [0, top + .27], [-.032, top + .22]], two); poly([[-.11, top - .02], [-.17, top + .1], [0, top + .34], [-.02, top + .24]], shade(main, -.14)); poly([[.11, top - .02], [.17, top + .1], [0, top + .34], [.02, top + .24]], shade(main, -.14)); g.beginPath(); g.moveTo(0, top + .33); g.lineTo(0, hem); line(g, .011); }
    else if (kind === 'uniform' || kind === 'army') { g.beginPath(); g.moveTo(0, top); g.lineTo(0, hem); line(g, .01); for (const d of [-1, 1]) { g.beginPath(); g.roundRect(d * .11 - .055, top + .14, .11, .11, .012); g.fillStyle = shade(main, -.1); g.fill(); line(g, .01); } g.fillStyle = '#3a2a20'; g.fillRect(-.4, hem - .15, .8, .055); g.beginPath(); g.rect(-.035, hem - .157, .07, .07); g.fillStyle = '#e8b93a'; g.fill(); line(g, .01); buttons(3, top + .1, .1); }
    else if (kind === 'saree') { poly([[-.3, top - .05], [-.1, top - .05], [.34, hem - .16], [.34, hem + .02], [.12, hem + .02], [-.3, top + .13]], two); g.beginPath(); g.moveTo(-.4, hem - .05); g.lineTo(.4, hem - .05); line(g, .03, two); }
    else if (kind === 'kurta') { g.beginPath(); g.moveTo(0, top); g.lineTo(0, top + .22); line(g, .01); buttons(2, top + .07, .09); if (two && c.vest) { poly([[-.4, top - .03], [-.07, top - .03], [-.05, hem - .22], [-.4, hem - .22]], two); poly([[.4, top - .03], [.07, top - .03], [.05, hem - .22], [.4, hem - .22]], two); } g.beginPath(); g.moveTo(-.4, hem - .04); g.lineTo(.4, hem - .04); line(g, .012); }
    else if (kind === 'dress') { g.fillStyle = two; g.fillRect(-.4, hem - .2, .8, .05); }
    else if (kind === 'stripes') { g.fillStyle = two; for (let i = 0; i < 6; i++) g.fillRect(-.4, top + .07 + i * .12, .8, .05); }
    else if (kind === 'apron') { poly([[-.12, top + .1], [.12, top + .1], [.17, hem - .02], [-.17, hem - .02]], '#fbf5e6'); }
    else if (kind === 'vest') { poly([[-.4, top - .03], [-.05, top - .03], [-.04, hem], [-.4, hem]], '#f28a1e'); poly([[.4, top - .03], [.05, top - .03], [.04, hem], [.4, hem]], '#f28a1e'); g.fillStyle = '#f7e36a'; g.fillRect(-.4, (top + hem) / 2, .8, .05); }
    else { poly([[-.07, top - .03], [0, top + .055], [.07, top - .03]], two); if (kind === 'shirt') { g.beginPath(); g.moveTo(0, top + .055); g.lineTo(0, hem); line(g, .009); buttons(3, top + .15, .12); } }
    g.globalAlpha = .17; g.fillStyle = '#2a1410'; g.beginPath(); g.moveTo(-.5, top - .1); g.lineTo(-wT + .07, top - .1); g.quadraticCurveTo(-wB + .1, (top + hem) / 2, -wB + .11, hem + .1); g.lineTo(-.5, hem + .1); g.fill(); g.globalAlpha = 1; g.restore(); shape(); line(g, .026);
  }

  function hair(g, c, R, look, back) {
    const h = c.hair, col = c.hairColor, sx = -look * R * .16, cap = (low, dip, col_ = col) => { g.save(); oval(g, 0, 0, R, R * .97); g.clip(); g.beginPath(); g.moveTo(-R * 1.3, -R * 1.3); g.lineTo(-R * 1.3, low + sx * .3); g.quadraticCurveTo(-R * .72 + sx, low * .75, -R * .5 + sx, dip); g.quadraticCurveTo(sx + R * .1, dip - R * .16, R * .52 + sx, dip + R * .02); g.quadraticCurveTo(R * .82 + sx, low * .8, R * 1.3, low); g.lineTo(R * 1.3, -R * 1.3); g.closePath(); g.fillStyle = col_; g.fill(); line(g, .014); g.restore(); };
    if (back) {
      if (h === 'long' || h === 'dupatta') { g.beginPath(); g.moveTo(-R * 1.05, -R * .1); g.quadraticCurveTo(-R * 1.22, R * 1.1, -R * .8, R * 1.72); g.lineTo(R * .8, R * 1.72); g.quadraticCurveTo(R * 1.22, R * 1.1, R * 1.05, -R * .1); g.quadraticCurveTo(R * .95, -R * 1.18, 0, -R * 1.14); g.quadraticCurveTo(-R * .95, -R * 1.18, -R * 1.05, -R * .1); g.fillStyle = h === 'dupatta' ? c.color2 : col; g.fill(); line(g, .024); }
      if (h === 'bun') { oval(g, sx * 2, -R * 1.12, R * .36, R * .32); g.fillStyle = col; g.fill(); line(g, .022); }
      return;
    }
    if (h === 'short' || h === 'long' || h === 'bun' || h === 'dupatta') cap(-R * .02, -R * .42);
    if (h === 'parted') { cap(-R * .02, -R * .5); g.save(); oval(g, 0, 0, R, R * .97); g.clip(); g.beginPath(); g.moveTo(-R * .35 + sx, -R * 1.1); g.quadraticCurveTo(-R * .2 + sx, -R * .3, R * 1.1, -R * .12); g.lineTo(R * 1.1, -R * 1.2); g.closePath(); g.fillStyle = col; g.fill(); line(g, .012); g.restore(); }
    if (h === 'curly') { for (let i = 0; i < 9; i++) { const a = rad(196 + i * 18.5); oval(g, Math.cos(a) * R * .93 + sx, Math.sin(a) * R * .93, R * .27, R * .27); g.fillStyle = col; g.fill(); line(g, .018); } g.save(); oval(g, sx, -R * .62, R * .74, R * .36); g.fillStyle = col; g.fill(); g.restore(); }
    if (h === 'old' && !c.hat) { for (const d of [-1, 1]) { oval(g, d * R * .95, -R * .02, R * .2, R * .34); g.fillStyle = col; g.fill(); line(g, .016); } }
    if (h === 'spiky') { g.beginPath(); g.moveTo(-R * .95, -R * .2); for (let i = 0; i <= 8; i++) { const a = rad(200 + i * 17.5); g.lineTo(Math.cos(a) * R * (i % 2 ? 1.28 : .98) + sx, Math.sin(a) * R * (i % 2 ? 1.28 : .98)); } g.lineTo(R * .95, -R * .2); g.quadraticCurveTo(sx, -R * .62, -R * .95, -R * .2); g.fillStyle = col; g.fill(); line(g, .02); }
    const hat = c.hat; if (!hat) return; g.translate(0, hat === 'space' ? 0 : -R * .1); const path = (p, f, w = .022) => { g.beginPath(); p.forEach((q, i) => (i ? q.length > 2 ? g.quadraticCurveTo(...q) : g.lineTo(...q) : g.moveTo(...q))); g.closePath(); g.fillStyle = f; g.fill(); line(g, w); }, hc = c.hatColor;
    if (hat === 'turban') { path([[-R * 1.02, -R * .28], [-R * 1.24, -R * 1.02, -R * .3, -R * 1.34], [R * .7, -R * 1.46, R * 1.08, -R * .72], [R * 1.12, -R * .4, R * 1.0, -R * .26], [0, -R * .66, -R * 1.02, -R * .28]], hc); for (const k of [.2, .5, .8]) { g.beginPath(); g.moveTo(-R * (1.0 - k * .2), -R * (.42 + k * .5)); g.quadraticCurveTo(R * .1, -R * (.9 + k * .34), R * (1.02 - k * .3), -R * (.4 + k * .72)); line(g, .012); } }
    if (hat === 'cap') { path([[-R * .98, -R * .36], [-R * .95, -R * 1.16, 0, -R * 1.18], [R * .95, -R * 1.16, R * .98, -R * .36], [0, -R * .62, -R * .98, -R * .36]], hc); path([[R * .1 + sx, -R * .55], [R * 1.1, -R * .7, R * 1.5, -R * .3], [R * .9, -R * .38, R * .1 + sx, -R * .42]], shade(hc, -.2)); }
    if (hat === 'topi') path([[-R * .92, -R * .4], [-R * .5, -R * 1.3], [R * .5, -R * 1.34], [R * .92, -R * .4], [0, -R * .7, -R * .92, -R * .4]], '#fbf6ea');
    if (hat === 'helmet') { path([[-R * 1.1, -R * .32], [-R * 1.1, -R * 1.3, 0, -R * 1.32], [R * 1.1, -R * 1.3, R * 1.1, -R * .32], [0, -R * .6, -R * 1.1, -R * .32]], hc); path([[-R * 1.25, -R * .3], [0, -R * .64, R * 1.25, -R * .3], [R * 1.2, -R * .18], [0, -R * .5, -R * 1.2, -R * .18]], shade(hc, -.18)); }
    if (hat === 'crown') path([[-R * .8, -R * .55], [-R * .95, -R * 1.4], [-R * .42, -R * 1.02], [0, -R * 1.55], [R * .42, -R * 1.02], [R * .95, -R * 1.4], [R * .8, -R * .55], [0, -R * .78, -R * .8, -R * .55]], '#f2b631');
    if (hat === 'police') { path([[-R * 1.02, -R * .5], [-R * 1.3, -R * 1.2, 0, -R * 1.3], [R * 1.3, -R * 1.2, R * 1.02, -R * .5], [0, -R * .8, -R * 1.02, -R * .5]], hc); path([[-R * .98, -R * .3], [0, -R * .58, R * .98, -R * .3], [R * 1.02, -R * .52], [0, -R * .8, -R * 1.02, -R * .52]], '#241c1c'); oval(g, sx, -R * .92, R * .13, R * .13); g.fillStyle = '#f2b631'; g.fill(); line(g, .012); }
    if (hat === 'brim') { path([[-R * .72, -R * .5], [-R * .7, -R * 1.34, 0, -R * 1.3], [R * .7, -R * 1.34, R * .72, -R * .5]], hc); path([[-R * 1.4, -R * .42], [0, -R * .82, R * 1.4, -R * .42], [0, -R * .4, -R * 1.4, -R * .42]], shade(hc, -.1)); }
    if (hat === 'space') { oval(g, 0, 0, R * 1.24, R * 1.22); g.globalAlpha = .22; g.fillStyle = '#d8f0ee'; g.fill(); g.globalAlpha = 1; line(g, .05); oval(g, 0, 0, R * 1.24, R * 1.22); line(g, .022, '#f1f1ec'); }
  }

  function head(g, c, st, R) {
    const lk = st.look, F = FACE[st.face] || FACE.neutral, blink = (st.t + c.n * 1.7) % 3.4 < .11, dy = (st.down ? .06 : 0), X = lk * R * .36, col = c.skin; hair(g, c, R, lk, true);
    if (Math.abs(lk) < .75) for (const d of [-1, 1]) { oval(g, d * R * .98 - X * .5, R * .1, R * .15, R * .2); g.fillStyle = col; g.fill(); line(g, .02); } else { }
    oval(g, 0, 0, R, R * .97); g.fillStyle = col; g.fill();
    g.save(); oval(g, 0, 0, R, R * .97); g.clip(); oval(g, R * .2, -R * .2, R * 1.12, R * 1.06); g.rect(R * 2, -R * 2, -R * 4, R * 4); g.globalAlpha = .16; g.fillStyle = '#5a2410'; g.fill('evenodd'); g.globalAlpha = 1; if (['happy', 'laugh', 'proud'].includes(st.face)) for (const d of [-1, 1]) { oval(g, X + d * R * .52, R * .3 + dy, R * .15, R * .09); g.fillStyle = 'rgba(214,86,40,.24)'; g.fill(); } g.restore();
    oval(g, 0, 0, R, R * .97); line(g, .028); if (Math.abs(lk) >= .75) { oval(g, -lk * R * .3, R * .1, R * .15, R * .2); g.fillStyle = col; g.fill(); line(g, .02); }
    const ex = R * .33, ey = -R * .04 + dy * 1.3, eo = F[1] * (blink ? .08 : 1);
    for (const d of [-1, 1]) {
      const x = X + d * ex * (1 - Math.abs(lk) * .22), r = R * .155;
      if (F[1] === 0 || blink) { g.beginPath(); g.arc(x, ey + r * .35, r * .8, Math.PI * 1.12, Math.PI * 1.88); line(g, .022); }
      else { oval(g, x, ey, r, r * 1.16 * Math.min(1.25, eo)); g.fillStyle = '#fffdf6'; g.fill(); line(g, .014); g.save(); oval(g, x, ey, r, r * 1.16 * Math.min(1.25, eo)); g.clip(); oval(g, x + lk * r * .45 + (st.eyeX || 0) * r * .4, ey + (st.down ? r * .4 : 0), r * .5, r * .56); g.fillStyle = '#20130f'; g.fill(); oval(g, x + lk * r * .45 + r * .16, ey - r * .2 + (st.down ? r * .4 : 0), r * .16, r * .16); g.fillStyle = '#fff'; g.fill(); if (eo < .9) { g.fillStyle = col; g.fillRect(x - r * 1.2, ey - r * 1.5, r * 2.4, r * (1.5 - eo * .7)); g.beginPath(); g.moveTo(x - r * 1.1, ey - r * eo * .7); g.lineTo(x + r * 1.1, ey - r * eo * .7); line(g, .018); } g.restore(); }
      if (c.glasses) { oval(g, x, ey, r * 1.42, r * 1.42); line(g, .02); }
      const [bh, ba] = F[0]; g.save(); g.translate(x, ey - R * .3 - bh); g.rotate(rad(ba) * d); g.beginPath(); g.moveTo(-r * 1.15 * d, -R * .035); g.quadraticCurveTo(0, -R * .1, r * 1.2 * d, 0); g.quadraticCurveTo(0, -R * .005, -r * 1.15 * d, R * .05); g.closePath(); g.fillStyle = c.hairColor === '#f1ece2' ? '#b9b0a4' : INK; g.fill(); g.restore();
    }
    if (c.glasses) { g.beginPath(); g.moveTo(X - R * .1, ey); g.lineTo(X + R * .1, ey); line(g, .018); }
    g.beginPath(); g.moveTo(X * 1.25 - R * .03, ey + R * .14); g.quadraticCurveTo(X * 1.25 + R * .1 * (lk < 0 ? -1 : 1), ey + R * .27, X * 1.25 - R * .01, ey + R * .28); line(g, .015);
    if (c.beard) { g.save(); oval(g, 0, 0, R, R * .97); g.clip(); g.beginPath(); g.moveTo(-R * 1.1, R * .12); g.quadraticCurveTo(-R * .62 + X, R * .3, -R * .36 + X, R * .36); g.quadraticCurveTo(X, R * .28, R * .36 + X, R * .36); g.quadraticCurveTo(R * .62 + X, R * .3, R * 1.1, R * .12); g.lineTo(R * 1.1, R * 1.2); g.lineTo(-R * 1.1, R * 1.2); g.closePath(); g.fillStyle = c.hairColor; g.fill(); line(g, .014); g.restore(); oval(g, 0, 0, R, R * .97); line(g, .028); }
    const my = R * .5 + dy * .6, mx = X * 1.12, w = R * .3, open = st.mouth || 0, skinned = c.beard; let kind = F[2]; g.save(); if (skinned) { oval(g, mx, my, w * .95, R * .13 + open * R * .1); g.fillStyle = col; g.fill(); }
    if (open > .12 && !['laugh', 'wail', 'o'].includes(kind)) { oval(g, mx, my + open * .012, w * .62, R * .06 + R * .15 * open); g.fillStyle = '#6d1f1a'; g.fill(); line(g, .018); g.save(); oval(g, mx, my + open * .012, w * .62, R * .06 + R * .15 * open); g.clip(); oval(g, mx, my + R * .16 * open + .02, w * .42, R * .08); g.fillStyle = '#e2705c'; g.fill(); g.restore(); }
    else if (kind === 'laugh' || kind === 'wail') { const up = kind === 'laugh'; g.beginPath(); if (up) { g.moveTo(mx - w, my - R * .1); g.quadraticCurveTo(mx, my + R * .02, mx + w, my - R * .1); g.quadraticCurveTo(mx + w * .8, my + R * .34, mx, my + R * .34); g.quadraticCurveTo(mx - w * .8, my + R * .34, mx - w, my - R * .1); } else { g.ellipse(mx, my + R * .1, w * .66, R * .2, 0, 0, TAU); } g.closePath(); g.fillStyle = '#6d1f1a'; g.fill(); g.save(); g.clip(); oval(g, mx, my + R * .34, w * .5, R * .13); g.fillStyle = '#e2705c'; g.fill(); if (up) { g.fillStyle = '#fffdf6'; g.fillRect(mx - w, my - R * .12, w * 2, R * .11); } g.restore(); line(g, .02); }
    else if (kind === 'o') { oval(g, mx, my + R * .05, R * .13, R * .19); g.fillStyle = '#6d1f1a'; g.fill(); line(g, .02); }
    else if (kind === 'grit') { g.beginPath(); g.roundRect(mx - w * .75, my - R * .07, w * 1.5, R * .17, .02); g.fillStyle = '#fffdf6'; g.fill(); line(g, .016); g.beginPath(); for (let i = -2; i <= 2; i++) { g.moveTo(mx + i * w * .3, my - R * .07); g.lineTo(mx + i * w * .3, my + R * .1); } line(g, .008); }
    else { g.beginPath(); if (kind === 'smile') { g.moveTo(mx - w * .8, my - R * .06); g.quadraticCurveTo(mx, my + R * .2, mx + w * .8, my - R * .06); } else if (kind === 'frown') { g.moveTo(mx - w * .6, my + R * .1); g.quadraticCurveTo(mx, my - R * .1, mx + w * .6, my + R * .1); } else if (kind === 'wave') { g.moveTo(mx - w * .7, my); g.quadraticCurveTo(mx - w * .35, my - R * .13, mx, my); g.quadraticCurveTo(mx + w * .35, my + R * .13, mx + w * .7, my); } else if (kind === 'smirk' || kind === 'side') { g.moveTo(mx - w * .5, my + R * .03); g.quadraticCurveTo(mx + w * .2, my + R * .08, mx + w * .7, my - R * .09); } else { g.moveTo(mx - w * .5, my); g.lineTo(mx + w * .5, my); } line(g, .02); }
    g.restore();
    if (c.mustache) { g.beginPath(); g.moveTo(mx, my - R * .2); g.quadraticCurveTo(mx - w * .5, my - R * .3, mx - w * 1.05, my - R * .06); g.quadraticCurveTo(mx - w * .4, my - R * .06, mx, my - R * .1); g.quadraticCurveTo(mx + w * .4, my - R * .06, mx + w * 1.05, my - R * .06); g.quadraticCurveTo(mx + w * .5, my - R * .3, mx, my - R * .2); g.fillStyle = c.hairColor; g.fill(); line(g, .008); }
    if (st.face === 'cry') for (const d of [-1, 1]) { const k = (st.t * 1.3 + (d > 0 ? .5 : 0)) % 1; oval(g, X + d * ex * 1.15, ey + R * (.2 + .7 * k), R * .06, R * .1); g.fillStyle = '#a9dfe6'; g.fill(); line(g, .01); }
    if (['scared', 'shock'].includes(st.face)) { const k = (st.t * .8) % 1; oval(g, R * .82, -R * (.5 - .5 * k), R * .06, R * .1); g.fillStyle = '#bfe8ea'; g.fill(); line(g, .01); }
    hair(g, c, R, lk, false);
  }

  /** g is already scaled to metres with y pointing down and the origin at the feet */
  function draw(g, c, st) {
    const t = st.t, P = (POSE[st.pose] || POSE.stand)(t), k = c.size, R = .3 * c.headSize, leg = .47, sit = P.sit || 0, long = ['kurta', 'saree', 'dress', 'coat'].includes(c.wear), hem = -(long ? .27 : .43) + sit * .1, bob = P.bob || 0, hop = P.hop || 0, mirror = st.dir < 0 ? -1 : 1;
    g.save(); g.scale(k, k); if (P.flat) { g.translate(-.7, -.22); g.rotate(rad(90)); g.translate(0, .1); } if (P.turn) { g.translate(0, -.8); g.rotate(rad(P.turn)); g.translate(0, .8); } if (P.shake) g.translate(Math.sin(t * 61) * P.shake, 0); g.translate(0, -hop); g.scale(mirror, 1);
    const L = { ...st, look: st.look * mirror, down: P.down, t }, drop = sit * .16, shoulder = -1.05 + drop - bob, w = c.wide;
    // legs
    const ph = P.step == null ? null : P.step, str = (P.stride || 1) * .17; for (const d of [-1, 1]) {
      const q = ph == null ? 0 : Math.sin(ph + (d > 0 ? Math.PI : 0)), up = ph == null ? 0 : Math.max(0, Math.cos(ph + (d > 0 ? Math.PI : 0))) * .08 * (P.stride || 1), x = d * .1 * w + q * str, hipY = -leg + drop, foot = -up - .012;
      if (sit) { limb(g, d * .11, hipY, d * .19, hipY + .07, d * .17, -.012, .085, c.legs); oval(g, d * .19 + .03, -.02, .075, .036); } else { limb(g, d * .1 * w, hipY, (d * .1 * w + x) / 2 + (ph == null ? 0 : .03 + up * .5), (hipY + foot) / 2, x, foot, .085, c.legs); oval(g, x + .03, foot, .078, .038); }
      g.fillStyle = c.shoes; g.fill(); line(g, .016);
    }
    g.save(); g.translate(0, hem); g.rotate(rad(P.lean || 0)); g.translate(0, -hem);
    const arm = (d, a) => { const up = .255, fo = .25, x0 = d * .185 * w, y0 = shoulder + .055, A = rad(a[0]), B = rad(a[1]), x1 = x0 + d * Math.sin(A) * up, y1 = y0 + Math.cos(A) * up, x2 = x1 + d * Math.sin(B) * fo, y2 = y1 + Math.cos(B) * fo, bare = ['saree', 'dress', 'stripes', 'tshirt', 'vest', 'apron'].includes(c.wear), sleeve = c.sleeve; limb(g, x0, y0, x1, y1, x2, y2, .078, bare ? c.skin : sleeve); if (bare) { limb(g, x0, y0, (x0 + x1) / 2, (y0 + y1) / 2, x0 * .3 + x1 * .7, y0 * .3 + y1 * .7, .09, sleeve); } oval(g, x2, y2, .054, .054); g.fillStyle = c.gloves || c.skin; g.fill(); line(g, .016); return [x2, y2]; };
    const front = { L: P.L[1] < -20, R: P.R[1] < -20 }, H = {}; if (!front.L) H.L = arm(-1, P.L); if (!front.R) H.R = arm(1, P.R);
    clothes(g, c, hem, shoulder, .2 * w, (long ? .27 : .235) * w); if (front.L) H.L = arm(-1, P.L); if (front.R) H.R = arm(1, P.R);
    g.save(); g.translate(Math.sin(rad(P.lean || 0)) * .05, shoulder - R * .86); g.rotate(rad(P.tilt || 0)); head(g, c, L, R); g.restore();
    if (st.hold) { const hand = ['hold', 'pray', 'sit', 'lift'].includes(st.pose) ? [(H.L[0] + H.R[0]) / 2, Math.min(H.L[1], H.R[1]) - (st.pose === 'lift' ? .1 : .03)] : H.R; held(g, st.hold, hand[0], hand[1], t); }
    g.restore(); g.restore();
  }

  const pick = (x, list, d) => (list.includes(x) ? x : d), HEX = /^#[0-9a-f]{6}$/i;
  /** the description of the director -> a complete person; anything missing or odd gets a sensible value, always the same one for the same id */
  function person(id, d = {}, n = 0) {
    const q = rng(hash(id) + 7), who = String(d.who || 'man').toLowerCase(), woman = /woman|girl|female|lady|mother|wife|queen|nurse/.test(who), child = /boy|girl|child|kid/.test(who), old = /old|grand/.test(who), wear = pick(String(d.wear || '').toLowerCase(), ['shirt', 'tshirt', 'kurta', 'suit', 'saree', 'uniform', 'army', 'coat', 'dress', 'stripes', 'apron', 'vest'], woman ? 'dress' : 'shirt');
    const warm = ['#c4472e', '#2f7d6b', '#e09a2b', '#7a8f3c', '#b5633a', '#3f6f80', '#8c5a3c', '#d8c9a4'], color = HEX.test(d.color || '') ? d.color : { suit: '#3d4048', uniform: '#b99a5e', army: '#6f7a45', coat: '#f4f1e8', kurta: '#f3ecdc' }[wear] || warm[Math.floor(q() * warm.length)], hairs = woman ? ['long', 'bun'] : ['short', 'parted', 'curly', 'spiky'];
    let hat = pick(String(d.hat || '').toLowerCase(), ['turban', 'cap', 'topi', 'helmet', 'crown', 'police', 'brim', 'space'], ''); const hair = pick(String(d.hair || '').toLowerCase(), ['short', 'parted', 'curly', 'long', 'bun', 'old', 'spiky', 'bald', 'dupatta'], old && !woman ? 'old' : hairs[Math.floor(q() * hairs.length)]);
    return { id, n, wear, color, color2: HEX.test(d.color2 || '') ? d.color2 : { saree: '#e8a33a', suit: '#b23a26', kurta: '#6a4a34' }[wear] || shade(color, -.35), vest: !!d.vest, sleeve: color, skin: HEX.test(d.skin || '') ? d.skin : SKIN[1 + Math.floor(q() * 3)], hair, hairColor: HEX.test(d.hairColor || '') ? d.hairColor : old ? '#f1ece2' : ['#1f1512', '#2b1a14', '#3a2217'][Math.floor(q() * 3)], hat, hatColor: HEX.test(d.hatColor || '') ? d.hatColor : { turban: '#e2772b', helmet: wear === 'army' ? '#5f6a3a' : '#f2b631', police: '#a98a52', brim: '#7a5230', cap: '#b5402a' }[hat] || '#b5402a',
      beard: !!d.beard, mustache: !!d.mustache && !woman, glasses: !!d.glasses, legs: HEX.test(d.legs || '') ? d.legs : wear === 'kurta' ? '#ece2cc' : wear === 'saree' ? color : wear === 'dress' ? shade(color, -.3) : ['uniform', 'army'].includes(wear) ? shade(color, -.18) : '#3b3a42', shoes: '#2c1c18', size: (child ? .74 : woman ? .96 : 1) * (d.tall ? 1.1 : 1), headSize: child ? 1.16 : 1, wide: d.fat ? 1.32 : 1, name: d.name || id };
  }
  const height = (c) => c.size * 1.7;
  return { draw, person, height, POSE, FACE };
})();
