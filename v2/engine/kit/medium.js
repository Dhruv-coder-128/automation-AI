// The medium a film is made in: the finished picture (3D or drawn) goes through one shader, so the same scene can look like a film still,
// a comic print, a banknote engraving, a gouache painting, layered paper... Words are drawn later and always stay crisp.
'use strict';
KIT.medium = (() => {
  const HEAD = `#version 300 es
precision highp float; uniform sampler2D tex; uniform vec2 res; uniform float t, seed, dark; uniform vec3 ink, paper, acc, acc2; out vec4 o;
float lum(vec3 c) { return dot(c, vec3(.3, .59, .11)); }
vec3 at(vec2 p) { return texture(tex, vec2(p.x, res.y - p.y) / res).rgb; }
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float edge(vec2 p, float d) { float a = lum(at(p + vec2(-d, -d))), b = lum(at(p + vec2(0, -d))), c = lum(at(p + vec2(d, -d))), e = lum(at(p + vec2(-d, 0))), f = lum(at(p + vec2(d, 0))), g = lum(at(p + vec2(-d, d))), h = lum(at(p + vec2(0, d))), i = lum(at(p + vec2(d, d))); return length(vec2(c + 2. * f + i - a - 2. * e - g, g + 2. * h + i - a - 2. * b - c)); }
vec3 sat(vec3 c, float s) { return clamp(mix(vec3(lum(c)), c, s), 0., 1.); }
mat2 rot(float a) { return mat2(cos(a), -sin(a), sin(a), cos(a)); }
vec3 ramp(float l, vec3 a, vec3 b, vec3 c) { return l < .5 ? mix(a, b, smoothstep(0., .5, l)) : mix(b, c, smoothstep(.5, 1., l)); }
void main() { vec2 p = vec2(gl_FragCoord.x, res.y - gl_FragCoord.y); vec3 c = at(p); float l = lum(c);
`;
  const BODY = {
    // comic print: rotated dots, flat bright colour, a dark contour
    halftone: `float s = 9.; mat2 R = rot(.6); vec2 q = R * p / s, m = (floor(q) + .5) * s * R; vec3 k = sat(at(m), 1.45); float v = dark > .5 ? pow(lum(k), .72) : lum(k), r = sqrt(clamp(1. - v * 1.12, 0., 1.)) * .74, d = length(fract(q) - .5);
      vec3 hi = min(k * (1.5 + dark * .45) + .1, 1.), lo = k * (.3 + dark * .3); vec3 a = mix(hi, lo, smoothstep(r + .09, r - .09, d)); a *= 1. - .85 * smoothstep(.22, .6, edge(p, 1.8)); o = vec4(a, 1.);`,
    // drawn: few flat tones and an ink line
    ink: `vec3 b = (c * 2. + at(p + vec2(2, 0)) + at(p - vec2(2, 0)) + at(p + vec2(0, 2)) + at(p - vec2(0, 2))) / 6.; float v = max(max(b.r, b.g), b.b) + 1e-4, n = 5., f = v * n, w = floor(f) + smoothstep(.42, .58, fract(f)); vec3 a = sat(b / v * (w / n), 1.35);
      float e = smoothstep(.2, .5, edge(p, 2.2) * (.75 + .5 * noise(p * .05))); a = mix(a, dark > .5 ? vec3(.015, .012, .02) : ink * .7, e); o = vec4(a, 1.);`,
    // banknote engraving: one ink, the light decides how thick the lines are
    engrave: `float v = dark > .5 ? smoothstep(.02, .92, l * 1.08 + .02) : pow(smoothstep(.02, .99, l), 1.7); vec2 q = rot(.42) * p; float w = sin((q.y + sin(q.x * .012) * 7. + v * 15.) * 6.2832 / 7.4) * .5 + .5, x = sin((q.x * .86 + q.y * .5 - v * 9.) * 6.2832 / 8.2) * .5 + .5; float up = dark > .5 ? v : 1. - v;
      float a = smoothstep(1. - up * 1.16 - .16, 1. - up * 1.16 + .16, w); a = max(a, smoothstep(.62, .9, up) * smoothstep(1.25 - up, 1.5 - up, x)); a = max(a, smoothstep(.2, .55, edge(p, 1.6)) * .85);
      float ch = smoothstep(.22, .5, max(max(c.r, c.g), c.b) - min(min(c.r, c.g), c.b)); vec3 line = mix(ink, sat(c, 1.5) * (dark > .5 ? 1.5 : .8), ch * .75); o = vec4(mix(paper, line, a) * (1. - .07 * noise(p * .4)), 1.);`,
    // two printed colours that do not sit exactly on top of each other
    riso: `float g = hash(floor(p / 1.6) + 7.) - .5, l0 = dark > .5 ? .04 : .2, l1 = dark > .5 ? .9 : .99, v = smoothstep(l0, l1, l + g * .3 * (1. - .5 * l)), v2 = smoothstep(l0, l1, lum(at(p + vec2(9, -6))) + (hash(floor(p / 1.6) + 91.) - .5) * .34 * (1. - .6 * l));
      vec3 lo = dark > .5 ? paper : ink, hi = dark > .5 ? ink : paper; vec3 a = mix(lo, hi, v); float m = smoothstep(.1, .45, v2) * (1. - smoothstep(.55, .92, v2)); a = mix(a, acc, m * .82); float n = smoothstep(.62, .95, v2); a = mix(a, mix(acc2, hi, .55), n * .5 * dark); o = vec4(a * (1. - .06 * noise(p * .5)), 1.);`,
    // recorded from an old television
    crt: `vec2 u = p; u.x += sin(p.y * .012 + t * 5.) * 1.6 + (noise(vec2(p.y * .06, floor(t * 14.))) - .5) * 3.; float band = smoothstep(.0, .03, fract(p.y / res.y - t * .11)) ; u.x += (1. - band) * 26. * (noise(vec2(p.y * .3, t * 9.)) - .3);
      vec3 a = vec3(at(u + vec2(5, 0)).r, at(u).g, at(u - vec2(5, 0)).b); vec3 b = (at(u + vec2(8, 0)) + at(u - vec2(8, 0)) + at(u + vec2(0, 6)) + at(u - vec2(0, 6))) * .25; a = a * .82 + b * b * .55; a *= .8 + .28 * sin(p.y * 6.2832 / 5.); vec3 m = mod(floor(p.x / 2.), 3.) < 1. ? vec3(1.12, .94, .94) : mod(floor(p.x / 2.), 3.) < 2. ? vec3(.94, 1.12, .94) : vec3(.94, .94, 1.12);
      a *= m; a += (hash(p + floor(t * 30.)) - .5) * .07; o = vec4(clamp(a * 1.1, 0., 1.), 1.);`,
    // gouache: every spot takes the calmest of the four corners around it
    paint: `vec3 best = c; float low = 1e9; for (int q = 0; q < 4; q++) { vec2 s = vec2(q == 0 || q == 2 ? -1. : 1., q < 2 ? -1. : 1.); vec3 m = vec3(0), v = vec3(0); for (int i = 0; i <= 5; i++) for (int j = 0; j <= 5; j++) { vec3 k = at(p + s * vec2(i, j) * 1.7); m += k; v += k * k; } m /= 36.; v = abs(v / 36. - m * m); float z = v.r + v.g + v.b; if (z < low) { low = z; best = m; } }
      float br = noise(rot(.5) * p * vec2(.035, .22) + seed) - .5; vec3 a = sat(best, 1.32) * (1. + br * .26) + br * .022; float cv = (sin(p.x * 1.6) * sin(p.y * 1.6)) * .018; o = vec4(clamp(a + cv, 0., 1.), 1.);`,
    // sheets of cut paper on top of each other, each throws a shadow
    cutout: `vec3 b = (c + at(p + vec2(3, 0)) + at(p - vec2(3, 0)) + at(p + vec2(0, 3)) + at(p - vec2(0, 3)) + at(p + vec2(2, 2)) + at(p - vec2(2, 2))) / 7.; float n = 6., f = pow(lum(b), .7) * n, lv = floor(f), s = 0.; for (int i = 1; i <= 4; i++) { float g = floor(pow(lum(at(p + vec2(-3., -3.5) * float(i))), .7) * n); s += step(lv + .5, g) * .25; }
      float v = max(max(b.r, b.g), b.b) + 1e-4; vec3 a = sat(b / v * pow((lv + .62) / n, 1.36), 1.28); a *= 1. - s * .55; a *= .93 + .12 * noise(p * vec2(.9, .25)) + .05 * noise(p * .06); a += step(.5, abs(lv - floor(pow(lum(at(p + vec2(1.6, 1.8))), .7) * n))) * .05; o = vec4(clamp(a, 0., 1.), 1.);`,
    // a wall of small lamps
    led: `float s = 9.; vec2 q = floor(p / s) * s + s * .5; vec3 k = (at(q) * 2. + at(q + vec2(3, 0)) + at(q - vec2(3, 0))) / 4.; k = sat(k, 1.3); float d = length((p - q) / s), v = lum(k); float r = .3 + .17 * smoothstep(0., .6, v); vec3 a = k * 1.55 * smoothstep(r + .07, r - .07, d) + k * .3; o = vec4(clamp(a, 0., 1.), 1.);`,
    // pencil and a thin wash of colour on paper; chalk on a board when the look is dark
    pencil: `float j = noise(p * .02 + floor(t * 6.) * 3.) * 2.4, e = smoothstep(.1, .55, edge(p + j, 1.7) * (.7 + .6 * noise(p * .35))), ch = smoothstep(.06, .3, max(max(c.r, c.g), c.b) - min(min(c.r, c.g), c.b)); vec2 q = rot(.8) * p; vec3 k = sat(c, 1.5), k1 = k / (max(max(k.r, k.g), k.b) + .05);
      if (dark > .5) { float v = smoothstep(.03, .8, pow(l, .8)), dust = noise(p * .9) * .6 + noise(p * .13) * .4, h = smoothstep(.35, .9, sin(q.y * 6.2832 / 8. + noise(p * .04) * 4.) * .5 + .5) * v; vec3 board = paper * (.85 + .25 * noise(p * .006)) + .02 * dust; vec3 chalk = mix(vec3(.93, .92, .87), k1 * 1.05, ch * .85); o = vec4(mix(board, chalk, clamp((h * .55 + v * .3) * (.55 + .7 * dust) + e * (.55 + .6 * dust), 0., .96)), 1.); }
      else { float v = smoothstep(.02, .85, l), h1 = smoothstep(.45, .95, sin(q.y * 6.2832 / 6.5 + noise(p * .05) * 3.) * .5 + .5) * smoothstep(.62, .12, v), h2 = smoothstep(.5, .95, sin(q.x * 6.2832 / 7.) * .5 + .5) * smoothstep(.34, .04, v); vec3 a = mix(paper, paper * (k1 * .75 + .3), ch * .85) * (.97 + .06 * noise(p * .8)); o = vec4(mix(a, vec3(.13, .12, .14), clamp(e * .95 + (h1 * .5 + h2 * .5) * (.6 + .5 * noise(p * .5)), 0., .93)), 1.); }`,
    // a poster in the colours of the look
    duotone: `float v = smoothstep(.0, 1.02, pow(l, dark > .5 ? 1.35 : .86) * 1.08); vec3 lo = dark > .5 ? paper * .8 : ink, hi = dark > .5 ? mix(ink, vec3(1), .4) : paper; vec3 a = ramp(v, lo, mix(acc, acc2, smoothstep(0., res.y, p.y) * .75), hi); a += (hash(p) - .5) * .05; o = vec4(clamp(a, 0., 1.), 1.);`,
  };
  let gl = null, canvas = null, tex = null; const progs = {}, U = ['res', 't', 'seed', 'dark', 'ink', 'paper', 'acc', 'acc2'];
  function boot(w, h) {
    canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h; gl = canvas.getContext('webgl2', { alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }); if (!gl) throw new Error('no second graphics context');
    const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); gl.viewport(0, 0, w, h); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  }
  function program(name) {
    if (progs[name]) return progs[name]; const mk = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`${name}: ${gl.getShaderInfoLog(s)}`); return s; }, p = gl.createProgram();
    gl.attachShader(p, mk(gl.VERTEX_SHADER, '#version 300 es\nlayout(location=0) in vec2 a; void main() { gl_Position = vec4(a, 0., 1.); }')); gl.attachShader(p, mk(gl.FRAGMENT_SHADER, HEAD + BODY[name] + '}')); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return progs[name] = { p, u: Object.fromEntries(U.map((k) => [k, gl.getUniformLocation(p, k)])) };
  }
  const rgb = (c) => { const q = new THREE.Color(c).convertLinearToSRGB(); return [q.r, q.g, q.b]; };
  /** the picture `src` (a canvas) redrawn in the medium; returns a canvas of the same size */
  function apply(name, src, o) {
    if (!BODY[name]) return src; if (!gl) boot(src.width, src.height);
    const { p, u } = program(name); gl.useProgram(p); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, src);
    gl.uniform2f(u.res, src.width, src.height); gl.uniform1f(u.t, o.t); gl.uniform1f(u.seed, (o.seed || 1) % 97); gl.uniform1f(u.dark, o.light ? 0 : 1); for (const k of ['ink', 'paper', 'acc', 'acc2']) gl.uniform3fv(u[k], rgb(o[k])); gl.drawArrays(gl.TRIANGLES, 0, 3); return canvas;
  }
  return { apply, names: ['film', ...Object.keys(BODY)] };
})();
