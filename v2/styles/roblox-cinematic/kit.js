// Roblox Cinematic Story style helpers (KIT.pack.*)
'use strict';
KIT.pack = { hero: (K, id = Object.keys(K.cast)[0] || 'hero', extra = {}) => K.chars.person(id, { jacket: true, ...extra }) };
