// Voxel Blocks style helpers (KIT.pack.*)
'use strict';
KIT.pack = { build: (K, cells, o = {}) => { const g = K.mesh.group(); K.scene.add(g); const items = cells.map(([x, y, z, color], i) => { const b = K.mesh.box(1, 1, 1, color, { r: 0 }); b.position.set(x, y + .5, z); g.add(b); return { b, y: y + .5, i }; }); return (t) => items.forEach(({ b, y, i }) => { const k = K.clamp((t - (o.delay || 0) - i * (o.step || .012)) / .45); b.visible = k > 0; b.position.y = y + (1 - K.ease.bounce(k)) * 9; }); } };
