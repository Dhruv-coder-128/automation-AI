// Exploded View Breakdown style helpers (KIT.pack.*)
'use strict';
KIT.pack = { layers: (K, specs) => specs.map(([w, h, d, color], i) => { const m = K.mesh.box(w, h, d, color, { r: .1 }); K.scene.add(m); return { m, set: (gap, y0 = 4.5) => m.position.set(0, y0 + (specs.length / 2 - i) * (.18 + gap), 0) }; }) };
