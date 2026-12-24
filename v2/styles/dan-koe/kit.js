// Minimal Mono Line Art style helpers (KIT.pack.*)
'use strict';
KIT.pack = { tree: (K, x, y, len, ang, depth, k) => { const q = K.clamp(k * 6 - (6 - depth)); if (depth <= 0 || q <= 0) return; const x2 = x + Math.cos(ang) * len * q, y2 = y + Math.sin(ang) * len * q; K.d.line([[x, y], [x2, y2]], '#fff', 3); if (q >= 1) { KIT.pack.tree(K, x2, y2, len * .76, ang - .42, depth - 1, k); KIT.pack.tree(K, x2, y2, len * .76, ang + .42, depth - 1, k); } else K.d.circle(x2, y2, 6, '#fff'); } };
