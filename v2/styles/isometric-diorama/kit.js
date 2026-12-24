// Isometric 3D Diorama style helpers (KIT.pack.*)
'use strict';
KIT.pack = { turntable: (K, label, o = {}) => { K.world.studio(); K.world.plinth({ label, ...o }); return (k, i = 0) => K.cam.orbit([0, 1.6, 0], { r: 36, h: 17, a0: -28 + i * 8, a1: -6 + i * 8, fov: 34 }, k); } };
