// Locked Horizon Film style helpers (KIT.pack.*)
'use strict';
KIT.pack = { horizon: (K, t, ground, sky, figure = '#141413') => { K.d.bg(sky); K.d.ellipse(540, 2550, 1700, 1420, ground); K.d.stick(540, 1131, { s: .32, pose: 'walk', t: t + K.shot.index, color: figure, head: sky, ink: figure }); } };
