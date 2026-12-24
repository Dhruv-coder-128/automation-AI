// Life Sim (2004) style helpers (KIT.pack.*)
'use strict';
KIT.pack = { plumbob: (K, person) => { const m = K.mesh.put(new K.THREE.Mesh(new K.THREE.OctahedronGeometry(.42), new K.THREE.MeshStandardMaterial({ color: '#59ff3a', emissive: '#2a9a18', roughness: .2 })), 0, 1.9, 0); m.scale.y = 1.7; m.userData.spin = true; person.head.add(m); return m; } };
