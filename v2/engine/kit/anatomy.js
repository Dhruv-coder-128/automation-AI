// Real human anatomy (HuBMAP / Visible Human male, CC BY 4.0) with living-tissue shading. Units: 10 = 1 metre.
// Body centre at the origin, front = +z, the body's own left = +x. Everything is a pure function of t.
'use strict';
KIT.anatomy = (() => {
  const S = 10, GEO = {}, CEN = {}, SIZE = {};
  let ready = null, credit = '';

  // organs: base colour, roughness, bump strength / scale, patch scale, best camera angle (deg) and height
  const LOOK = {
    brain: { c: '#cf8379', c2: '#8c3a38', bump: .5, bs: 9, az: 58, el: 10, name: 'Brain' }, heart: { c: '#a31f16', c2: '#c4604a', bump: .5, bs: 7, az: 8, el: 6, name: 'Heart' },
    lungs: { c: '#c97768', c2: '#7d3732', bump: .7, bs: 11, az: 0, el: 4, name: 'Lungs' }, airway: { c: '#e9d9c8', c2: '#c9a98f', bump: .3, bs: 12, az: 0, el: 4, name: 'Airways' },
    liver: { c: '#7d2316', c2: '#4e130d', bump: .35, bs: 9, az: -16, el: 6, name: 'Liver' }, stomach: { c: '#c25a4c', c2: '#7c2b27', bump: .6, bs: 6, az: 16, el: 6, name: 'Stomach' },
    kidneys: { c: '#8f2f2c', c2: '#5a1a1a', bump: .3, bs: 9, az: 172, el: 6, name: 'Kidneys' }, intestines: { c: '#cf7f6c', c2: '#93443a', bump: .5, bs: 8, az: 0, el: 6, name: 'Intestines' },
    colon: { c: '#b9604f', c2: '#77302a', bump: .6, bs: 7, az: 0, el: 6, name: 'Colon' }, pancreas: { c: '#e2b184', c2: '#a9713f', bump: 1.0, bs: 14, az: 10, el: 10, name: 'Pancreas' },
    spleen: { c: '#6b2722', c2: '#3c120f', bump: .4, bs: 9, az: 60, el: 6, name: 'Spleen' }, bladder: { c: '#e0b98a', c2: '#b0804f', bump: .3, bs: 8, az: 0, el: 10, name: 'Bladder' },
    bones: { c: '#e6dcc6', c2: '#b9a888', bump: .25, bs: 9, az: 24, el: 4, name: 'Bones' }, arteries: { c: '#d42c20', c2: '#7d140d', bump: .1, bs: 9, az: 12, el: 4, name: 'Blood vessels' },
    veins: { c: '#569a78', c2: '#375a48', bump: .1, bs: 9, az: 12, el: 4, name: 'Veins' },
  };
  const ALIAS = { smallint: 'intestines', intestine: 'intestines', gut: 'intestines', 'small intestine': 'intestines', 'large intestine': 'colon', kidney: 'kidneys', lung: 'lungs', vessels: 'arteries', blood: 'arteries', artery: 'arteries', vein: 'veins', bone: 'bones', skeleton: 'bones', spine: 'bones', ribs: 'bones', trachea: 'airway', throat: 'airway', eyes: 'brain', mind: 'brain', body: null, skin: null, muscles: null };
  const resolve = (n) => { n = String(n || '').toLowerCase().trim(); return n in LOOK ? n : ALIAS[n] ?? null; };

  // tube with a changing radius: stomach, ribs
  function vtube(pts, radii, seg = 90, rad = 26, squash = 1, cap = 0) {
    const c = new THREE.CatmullRomCurve3(pts.map((p) => V(...p))), g = new THREE.TubeGeometry(c, seg, 1, rad, false), p = g.attributes.position, v = V(), o = V();
    const R = (u) => { const x = u * (radii.length - 1), i = Math.min(radii.length - 2, Math.floor(x)), f = x - i, s = f * f * (3 - 2 * f); return lerp(radii[i], radii[i + 1], s); };
    for (let i = 0; i <= seg; i++) { c.getPointAt(i / seg, o); const cu = cap ? Math.min(1, i / seg / cap) : 1, r = Math.max(.004, R(i / seg) * Math.sqrt(1 - (1 - cu) ** 2)); for (let j = 0; j <= rad; j++) { const k = i * (rad + 1) + j; v.fromBufferAttribute(p, k).sub(o).multiplyScalar(r); v.z *= squash; v.add(o); p.setXYZ(k, v.x, v.y, v.z); } }
    g.computeVertexNormals(); return g;
  }
  function mergeGeo(list) {
    let n = 0, m = 0; list.forEach((g) => { n += g.attributes.position.count; m += g.index.count; });
    const P = new Float32Array(n * 3), N = new Float32Array(n * 3), I = new Uint32Array(m); let a = 0, b = 0;
    list.forEach((g) => { P.set(g.attributes.position.array, a * 3); N.set(g.attributes.normal.array, a * 3); for (let i = 0; i < g.index.count; i++) I[b + i] = g.index.array[i] + a; a += g.attributes.position.count; b += g.index.count; });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setIndex(new THREE.BufferAttribute(I, 1)); return g;
  }
  function boneGeo(pelvis) {
    const list = [pelvis];
    const spineZ = (y) => -.78 - .28 * Math.sin((y - 1.6) / 5.6 * Math.PI) + (y > 6.2 ? (y - 6.2) * .3 : 0);
    for (let i = 0; i < 25; i++) { const y = 1.35 + i * .262, w = lerp(.27, .15, i / 24); const g = new THREE.CylinderGeometry(w * .92, w, .19, 18); g.scale(1.15, 1, .95); g.translate(0, y, spineZ(y)); list.push(g); const q = new THREE.ConeGeometry(.05, .34, 8); q.rotateX(-Math.PI / 2 - .5); q.translate(0, y - .06, spineZ(y) - w - .1); list.push(q); const b = new THREE.CapsuleGeometry(.045, w * 2.3, 4, 8); b.rotateZ(Math.PI / 2); b.translate(0, y, spineZ(y) - w * .75); list.push(b); }
    for (let i = 0; i < 11; i++) for (const s of [-1, 1]) {
      const y = 6.35 - i * .335, u = i / 10, w = lerp(.72, 1.48, Math.sin(Math.min(1, u * 1.25) * Math.PI / 2)) * (u > .85 ? .95 : 1), d = lerp(.55, 1.12, Math.sin(Math.min(1, u * 1.2) * Math.PI / 2)), z0 = spineZ(y);
      const pts = [[s * .16, y, z0], [s * w * .55, y + .05, z0 - .16], [s * w * .95, y - .2, z0 + .35], [s * w, y - .5, z0 + .95]]; const rr = [.05, .062, .062, .055];
      if (i < 9) { pts.push([s * w * .72, y - .78, z0 + .82 + d * .85], [s * .16, y - .72 + Math.max(0, i - 5) * .16, z0 + 1.0 + d]); rr.push(.05, .04); }
      list.push(vtube(pts, rr, 40, 8));
    }
    const st = new THREE.CapsuleGeometry(.12, 1.35, 6, 12); st.scale(1.25, 1, .5); st.rotateX(-.16); st.translate(0, 4.98, .98); list.push(st);
    for (const s of [-1, 1]) list.push(vtube([[s * .14, 5.95, .78], [s * .7, 6.12, .62], [s * 1.25, 6.25, .05], [s * 1.72, 6.18, -.32]], [.075, .06, .06, .075], 30, 9));
    return mergeGeo(list);
  }

  async function load() {
    if (ready) return ready;
    ready = (async () => {
      const [j, b] = await Promise.all([fetch('/assets/anatomy/body.json').then((r) => r.json()), fetch('/assets/anatomy/body.bin').then((r) => r.arrayBuffer())]);
      credit = j.credit;
      const G = {};
      for (const [n, g] of Object.entries(j.groups)) {
        const q = new Uint16Array(b, g.pos, g.n * 3), p = new Float32Array(g.n * 3), d = [0, 1, 2].map((i) => (g.hi[i] - g.lo[i]) / 65535);
        for (let i = 0; i < p.length; i++) p[i] = (q[i] * d[i % 3] + g.lo[i % 3]) * S;
        const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(p, 3)); geo.setIndex(new THREE.BufferAttribute(g.u32 ? new Uint32Array(b, g.idx, g.ni) : new Uint16Array(b, g.idx, g.ni), 1)); geo.computeVertexNormals(); G[n] = geo;
      }
      Object.assign(GEO, G, { intestines: G.smallint, bones: boneGeo(G.pelvis) }); delete GEO.smallint; delete GEO.pelvis;
      // the scan set has no stomach: a J-shaped one is modelled to sit between the gullet, the spleen and the duodenum
      GEO.stomach = mergeGeo([vtube([[.08, 5.35, -.42], [.12, 4.9, -.34], [.22, 4.5, -.2], [.42, 4.22, -.06], [.6, 4.05, .03]], [.085, .09, .1, .16, .2], 50, 20), vtube([[.6, 4.78, -.16], [.68, 4.36, -.06], [.74, 3.9, .14], [.62, 3.46, .4], [.28, 3.2, .58], [-.06, 3.22, .57], [-.26, 3.36, .46], [-.36, 3.3, .3]], [.3, .4, .41, .36, .27, .17, .12, .13], 130, 44, .84, .12)]);
      for (const [n, g] of Object.entries(GEO)) { g.userData.shared = true; g.computeBoundingBox(); CEN[n] = g.boundingBox.getCenter(V()); SIZE[n] = g.boundingBox.getSize(V()); }
    })();
    return ready;
  }

  const NOISE = `
  float h13(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
  float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h13(i),h13(i+vec3(1,0,0)),f.x),mix(h13(i+vec3(0,1,0)),h13(i+vec3(1,1,0)),f.x),f.y),mix(mix(h13(i+vec3(0,0,1)),h13(i+vec3(1,0,1)),f.x),mix(h13(i+vec3(0,1,1)),h13(i+vec3(1,1,1)),f.x),f.y),f.z);}
  float fbm(vec3 p){return vn(p)*.55+vn(p*2.1+7.)*.28+vn(p*4.3+13.)*.17;}`;

  /** wet organ tissue: noise colour + micro bumps + rim light; uPatch = diseased patches, uGhost = x-ray glass */
  function tissue(l) {
    const m = new THREE.MeshPhysicalMaterial({ color: l.c, roughness: .46, metalness: 0, clearcoat: .5, clearcoatRoughness: .26, transparent: true, envMapIntensity: .75 });
    const u = { uC2: { value: new THREE.Color(l.c2) }, uBump: { value: l.bump }, uBs: { value: l.bs }, uRim: { value: new THREE.Color('#e5cf95') }, uRimK: { value: .35 }, uGlow: { value: 0 }, uGlowC: { value: new THREE.Color('#ff583b') }, uPatch: { value: 0 }, uPatchC: { value: new THREE.Color('#e8c56a') }, uPs: { value: 3.2 }, uGhost: { value: 0 }, uGhostC: { value: new THREE.Color('#71c69c') }, uGhostA: { value: .5 }, uSweep: { value: -99 } };
    m.userData.u = u;
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, u);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vObj;varying vec3 vWp;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj=position;vWp=(modelMatrix*vec4(position,1.)).xyz;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        varying vec3 vObj;varying vec3 vWp;uniform mat3 normalMatrix;uniform vec3 uC2,uRim,uGlowC,uPatchC,uGhostC;uniform float uBump,uBs,uRimK,uGlow,uPatch,uPs,uGhost,uGhostA,uSweep;${NOISE}`)
        .replace('#include <color_fragment>', `#include <color_fragment>
        float nz=fbm(vObj*uBs*.45);diffuseColor.rgb=mix(diffuseColor.rgb,uC2,smoothstep(.42,.78,nz)*.62);
        float pm=smoothstep(1.02-uPatch*.72,1.12-uPatch*.6,fbm(vObj*uPs+3.7)+.28*vn(vObj*uPs*5.));diffuseColor.rgb=mix(diffuseColor.rgb,uPatchC,pm*min(1.,uPatch*1.6)*.9);`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        {vec3 q=vObj*uBs;float e=.12;vec3 gr=vec3(fbm(q+vec3(e,0,0))-fbm(q-vec3(e,0,0)),fbm(q+vec3(0,e,0))-fbm(q-vec3(0,e,0)),fbm(q+vec3(0,0,e))-fbm(q-vec3(0,0,e)))/(2.*e);vec3 gv=normalMatrix*gr;gv-=normal*dot(gv,normal);normal=normalize(normal-gv*uBump*.55);}`)
        .replace('#include <opaque_fragment>', `
        float nv=clamp(abs(dot(normalize(normal),normalize(vViewPosition))),0.,1.);float fr=pow(1.-nv,2.4);outgoingLight*=mix(vec3(.50,.27,.27),vec3(1.),smoothstep(.05,.8,nv));
        outgoingLight+=uRim*fr*uRimK+uGlowC*uGlow*(.10+.9*fr)+uGlowC*pm*uPatch*uGlow*.35;
        float sw=exp(-pow((vWp.y-uSweep)*3.2,2.));outgoingLight+=uRim*sw*(.35+fr);
        vec3 gh=uGhostC*(.10+fr*1.05+sw*.8);outgoingLight=mix(outgoingLight,gh,uGhost);diffuseColor.a*=mix(1.,clamp(.05+fr*.8+sw*.4,0.,1.)*uGhostA,uGhost);
        #include <opaque_fragment>`);
    };
    m.customProgramCacheKey = () => 'tissue-v2'; m.userData.keep = true;
    return m;
  }

  function skinMat(color, pale) {                     // glows on dark looks; on paper looks it is a thin ink-coloured glass
    return new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: pale ? THREE.NormalBlending : THREE.AdditiveBlending, defines: pale ? { PALE: 1 } : {}, uniforms: { uC: { value: new THREE.Color(color) }, uK: { value: 1 }, uSweep: { value: -99 }, uFade: { value: 0 } },
      vertexShader: 'varying vec3 vN,vV,vW;void main(){vec4 m=modelViewMatrix*vec4(position,1.);vN=normalMatrix*normal;vV=-m.xyz;vW=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*m;}',
      fragmentShader: `varying vec3 vN,vV,vW;uniform vec3 uC;uniform float uK,uSweep,uFade;void main(){float f=1.-abs(dot(normalize(vN),normalize(vV)));float r=pow(f,2.6)*1.05+.035;float s=exp(-pow((vW.y-uSweep)*2.6,2.));
        float ln=smoothstep(.93,1.,sin(vW.y*26.))*.05;
#ifdef PALE
gl_FragColor=vec4(uC,clamp((r*.85+ln*.8+s*.5)*uK*(1.-uFade),0.,.92));
#else
gl_FragColor=vec4(uC*(r+ln+s*.75),uK*(1.-uFade));
#endif
}`,
    });
  }

  const STATES = {   // rim/glow colour, patch colour, patch amount, glow
    healthy: { glow: '#46ffa6', k: .28, patch: 0 }, normal: { glow: '#e5cf95', k: .18, patch: 0 }, active: { glow: '#ffb74a', k: .55, patch: 0 }, stress: { glow: '#ff583b', k: .75, patch: .25, pc: '#ff5a4a' },
    inflamed: { glow: '#ff3524', k: .95, patch: .55, pc: '#ff4a30' }, damage: { glow: '#ff583b', k: .5, patch: .7, pc: '#2a1513' }, fatty: { glow: '#ffc547', k: .3, patch: .85, pc: '#edcb74' }, dark: { glow: '#7a5a4a', k: .2, patch: .95, pc: '#1c1614' },
    slow: { glow: '#8cdeb5', k: .35, patch: .2, pc: '#648374' }, heal: { glow: '#46ffa6', k: .7, patch: 0 }, burning: { glow: '#ff8a1f', k: 1.0, patch: .4, pc: '#ffb02e' }, frozen: { glow: '#ecdcb2', k: .6, patch: .5, pc: '#f5eed9' },
  };

  /** the body: b.focus(organ, k), b.state(organ, state, k), b.beat(...), b.at(organ) */
  function body(o = {}) {
    const scene = KIT.ctx.scene, root = new THREE.Group(), org = {}, theme = o.theme || '#77d7a7', pale = !!KIT.look?.light, glass = KIT.look?.body?.skin || theme;
    for (const n of Object.keys(LOOK)) {
      const m = tissue(LOOK[n]), me = new THREE.Mesh(GEO[n], m), pv = new THREE.Group(); me.position.copy(CEN[n]).negate(); pv.position.copy(CEN[n]); pv.add(me); root.add(pv);
      m.userData.u.uRim.value.set(theme); m.userData.u.uGhostC.value.set(glass); if (pale) m.userData.u.uRimK.value = .12; org[n] = { pv, me, m, u: m.userData.u };
    }
    org.bones.m.clearcoat = .1; org.bones.m.roughness = .7;
    const sm = skinMat(glass, pale), skin = new THREE.Mesh(GEO.skin, sm); skin.renderOrder = 50; root.add(skin); scene.add(root);
    const api = {
      root, org, skin: sm, theme, resolve,
      reset() { for (const [n, g] of Object.entries(org)) { g.pv.scale.setScalar(1); g.pv.visible = true; g.u.uGlow.value = 0; g.u.uPatch.value = 0; g.u.uGhost.value = n === 'veins' ? .4 : 0; g.u.uSweep.value = -99; } sm.uniforms.uSweep.value = -99; sm.uniforms.uFade.value = 0; return api; },
      /** everything but `keep` turns to glass */
      focus(keep, k = 1) { const s = new Set([].concat(keep).map(resolve)); if (s.has('heart') && s.size === 1) { s.add('arteries'); s.add('veins'); } for (const [n, g] of Object.entries(org)) { const on = s.has(n); g.u.uGhost.value = on ? 0 : lerp(n === 'veins' ? .4 : 0, 1, k); g.u.uGhostA.value = on ? 1 : lerp(1, n === 'bones' ? .3 : .42, k); g.m.depthWrite = on || k < .5; g.me.renderOrder = on ? 1 : 10; } sm.uniforms.uK.value = lerp(1, .6, k); return api; },
      hide(names) { [].concat(names).forEach((n) => { n = resolve(n); if (n) org[n].pv.visible = false; }); return api; },
      state(n, st, k = 1, t = 0) { n = resolve(n); const g = org[n], s = STATES[st] || STATES.normal; if (!g) return api; g.u.uGlowC.value.set(s.glow); g.u.uGlow.value = s.k * k * (.82 + .18 * Math.sin(t * 5)); g.u.uPatch.value = s.patch * k; if (s.pc) g.u.uPatchC.value.set(s.pc); return api; },
      beat(n, t, bpm = 72, amt = .05) { n = resolve(n); if (!org[n]) return api; const p = (t * bpm / 60) % 1, f = (c, w) => Math.exp(-(((p - c) / w) ** 2)); org[n].pv.scale.setScalar(1 + amt * (f(.12, .06) + .6 * f(.34, .07))); return api; },
      breathe(t, rate = 15, amt = .035) { const s = Math.sin(t * rate / 60 * Math.PI * 2); org.lungs.pv.scale.set(1 + amt * s, 1 + amt * .8 * s, 1 + amt * 1.3 * s); return api; },
      churn(n, t, amt = .03, hz = .7) { n = resolve(n); if (org[n]) org[n].pv.scale.set(1 + amt * Math.sin(t * 6.28 * hz), 1 + amt * Math.sin(t * 6.28 * hz + 2.1), 1 + amt * Math.sin(t * 6.28 * hz + 4.2)); return api; },
      sweep(y, k = 1) { const v = k > 0 ? y : -99; sm.uniforms.uSweep.value = v; for (const g of Object.values(org)) g.u.uSweep.value = v; return api; },
      at(n) { n = resolve(n); return n ? CEN[n].clone().applyMatrix4(root.matrixWorld) : V(0, 3, 0); }, size: (n) => SIZE[resolve(n)] || V(3, 6, 2), look: (n) => { const l = LOOK[resolve(n)], e = KIT.eye || [0, 0, 1]; return l && { ...l, az: l.az + e[0], el: l.el + e[1] }; },
    };
    return api.reset();
  }
  return { load, body, resolve, tissue, vtube, mergeGeo, STATES, LOOK, NOISE, GEO, CEN, skinMat, get credit() { return credit; } };
})();
