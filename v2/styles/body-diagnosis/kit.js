// Body Diagnosis helpers (KIT.pack.*)
'use strict';
KIT.pack = {
  stage: (K, o = {}) => KIT.body.stage(o),
  // slow clinical camera around the torso (k 0..1); focus = organ name or null for whole body
  cam: (K, body, k, o = {}) => { const f = o.focus ? body.point(o.focus) : K.V(0, 6.0, 0), near = o.focus ? 11 : 19.5; K.cam.move({ from: [f.x + (o.side || 3), f.y + 1.2, f.z + near + 2], to: [f.x - (o.side || 3) * .4, f.y + .2, f.z + near - 1.5], look: [f.x, f.y, f.z], lookTo: [f.x, f.y, f.z], fov: o.focus ? 34 : 38 }, k); },
};
