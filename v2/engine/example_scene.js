// "A farmer pulls a rope and lifts a bucket of water out of an old stone well at sunset."
KIT.shot('s00', (K, p) => {
  const S = KIT.studio(K, p); S.set('sunset', { ground: '#7a5a3c' });
  const stone = ['#a79a8c', '#94887b', '#b7ab9d'].map((c) => S.M(c, { r: .9, cc: .05 })), wood = S.M('#6d452a', { r: .75, cc: .15 }), dark = S.M('#4a2d1b', { r: .8, cc: .1 }), rope = S.M('#d9bd86', { r: .9, cc: 0 }), iron = S.M('#8d959c', { m: .8, r: .35 });
  const well = S.group();
  for (let r = 0; r < 4; r++) for (let i = 0; i < 14; i++) { const a = (i + (r % 2) / 2) / 14 * Math.PI * 2; S.put(well, S.box(.62, .4, .46, .09), stone[(i * 5 + r) % 3], Math.sin(a) * 1.35, .22 + r * .41, Math.cos(a) * 1.35, 0, a, 0); }
  S.put(well, S.cyl(1.1, 1.1, .06), new THREE.MeshBasicMaterial({ color: '#0b1418' }), 0, 1.1, 0);
  for (const x of [-1.45, 1.45]) { S.put(well, S.box(.24, 3.9, .24, .05), wood, x, 1.95, 0); S.put(well, S.box(.16, .9, .16, .04), dark, x * .82, 3.35, 0, 0, 0, x > 0 ? .7 : -.7); }
  const roll = S.put(well, S.cyl(.2, .2, 2.9), dark, 0, 3.1, 0, 0, 0, Math.PI / 2);
  for (let i = 0; i < 6; i++) S.put(well, S.tor(.22, .035), rope, -.2 + i * .08, 3.1, 0, 0, Math.PI / 2, 0);
  for (const s of [-1, 1]) for (let i = 0; i < 5; i++) S.put(well, S.box(3.7, .09, .42, .03), i % 2 ? wood : dark, 0, 4.95 - i * .24, s * (.12 + i * .3), s * .62, 0, 0);
  const bucket = new THREE.Group(); well.add(bucket);
  S.put(bucket, new THREE.CylinderGeometry(.46, .36, .72, 24, 1, true), Object.assign(wood.clone(), { side: 2 }), 0, .36, 0); S.put(bucket, S.cyl(.42, .42, .03), S.M('#3fa3d8', { r: .05, cc: 1, e: .15 }), 0, .62, 0);
  for (const y of [.14, .58]) S.put(bucket, S.tor(y > .3 ? .455 : .39, .03), iron, 0, y, 0, Math.PI / 2); S.put(bucket, S.tor(.44, .025, Math.PI), iron, 0, .72, 0);
  const line = S.put(well, S.cyl(.035, .035, 1), rope, 0, 2, 0);
  const man = S.person('farmer', { shirt: '#e8dcc3', pants: '#f3efe4', hair: 'bald', mustache: true, skin: '#a8714a', hat: true }); man.at(-3.1, .2).turn(80);
  for (let i = 0; i < 6; i++) { const t = S.tree(4 + S.rng() * 2, '#55702f'); t.position.set(-13 + i * 5.2, 0, -9 - S.rng() * 6); S.back.add(t); }
  const pull = K.when('rope', .5);
  return (t, k) => {
    const up = ease.inOut(clamp((t - pull) / Math.max(1.2, K.dur - pull - .5))), y = lerp(-.4, 1.95, up); bucket.position.y = y; bucket.rotation.z = .07 * Math.sin(t * 3.1); roll.rotation.x = -up * 9;
    line.scale.y = Math.max(.05, 3.1 - y - 1.1); line.position.y = y + 1.12 + line.scale.y / 2;
    man.pose('reach', t); man.face('smile'); man.root.position.x = -3.1 - .12 * Math.sin(t * 4) * (up > 0 && up < 1 ? 1 : 0);
    S.tick(t); S.frame(t, k, { az: [-30, 8], el: 10, zoom: [1.2, .95] }); S.text(t);
  };
});
