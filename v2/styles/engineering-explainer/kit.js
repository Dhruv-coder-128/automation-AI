// Engineering Explainer style helpers (KIT.pack.*)
'use strict';
KIT.pack = {
  floors: (K, x, z, height, c = '#d9d2c2') => { const g = K.mesh.group(); const n = Math.round(height / 1.1); for (let i = 0; i < n; i++) { g.add(K.mesh.put(K.mesh.box(3, .95, 3, c, { r: 0 }), 0, i * 1.1 + .5, 0)); g.add(K.mesh.put(K.mesh.box(3.04, .4, 3.04, '#5c7894', { r: 0 }), 0, i * 1.1 + .55, 0)); } g.position.set(x, 0, z); K.scene.add(g); return g; },
  windTunnel: (K) => { K.world.studio({ color: '#20262b' }); const M = K.mesh; const deck = M.group(M.box(6.4, .45, 3, '#c9ced4'), M.put(M.box(6.6, .14, .14, '#8a9098'), 0, .42, 1.45)); deck.position.set(0, 5, 0); K.scene.add(deck); for (const x of [-3.6, 3.6]) K.scene.add(M.put(M.box(.3, 9, .3, '#70767e'), x, 4.5, -1.8)); K.scene.add(M.put(M.box(10, .5, 5, '#2b3036'), 0, .25, -1)); K.fx.airflow({ center: [0, 5, .4], span: 15, height: 4.6, radius: 1.5 }); return deck; },
};
