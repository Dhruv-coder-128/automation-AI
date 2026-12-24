// Geopolitics / Map Callout style helpers (KIT.pack.*)
'use strict';
KIT.pack = { flyover: (K, o = {}) => { K.world.lighting(o.light || 'day'); return K.world.terrain({ amp: 8, trees: 2600, treeSize: 1.1, seed: o.seed || 2 }); } };
