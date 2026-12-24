// Deterministic fallback: builds a real scene from storyboard fields when no custom scene code exists (or it failed).
'use strict';
KIT.compose = (shot, index) => (K) => {
  const text = `${shot.set} ${shot.visual} ${shot.actions.join(' ')} ${shot.custom_props.join(' ')}`.toLowerCase(), has = (re) => re.test(text);
  const size = ['medium', 'wide', 'close', 'full'][index % 4], angle = [0, -22, 16, -10, 24][index % 5];
  const pose = [['point', /point|accus/], ['run', /run|chase|escape|flee/], ['walk', /walk|arriv|enter/], ['cheer', /cheer|celebrat|win|happy/], ['shock', /shock|gasp|froze|stare|surpris/], ['yell', /yell|shout|scream|angry/], ['think', /think|wonder|realiz/], ['cry', /cry|sad|lost/], ['sit', /\bsit|seated|waiting/], ['wave', /wave|greet|hello/], ['sneak', /sneak|hide|secret/], ['talk', /say|tell|talk|explain/]].find(([, re]) => re.test(text))?.[0] || 'idle';
  const face = { shock: 'shock', yell: 'angry', cheer: 'laugh', cry: 'cry', think: 'think', run: 'scared', point: 'angry', sneak: 'smug' }[pose] || 'smile';
  const names = Object.keys(KIT.cast), keys = Object.keys(KIT.data.images).filter((k) => k !== '__world');
  // documentary styles reuse a verified image of the same story rather than show placeholder figures
  const photo = KIT.data.images[shot.id] ? shot.id : ['history-doc', 'vox'].includes(K.style.id) && keys.length ? keys[index % keys.length] : null;
  const figure = (shot.hud.join(' ').match(/\d[\d,.]*\s?[%a-zA-Z/]*/) || [])[0];

  if (K.dim === '2d') {
    const night = /night|dark/.test(`${shot.lighting} ${text}`);
    return (t, k) => {
      const d = K.d, P = K.palette;
      if (photo && ['history-doc', 'vox'].includes(K.style.id)) {
        if (K.style.id === 'vox') { d.paper(P.paper); d.cutout(120, 420, 840, 880, { rot: index % 2 ? 2 : -2 }); d.photo(photo, { k, rect: [145, 445, 790, 830], filter: 'grayscale(1) contrast(1.15)', cover: true }); d.text(shot.highlight[0] || shot.set, 540, 320, { size: 70, color: P.ink }); }
        else d.photo(photo, { k, zoomFrom: index % 2 ? 1.22 : 1.04, zoomTo: index % 2 ? 1.05 : 1.2 });
        if (shot.hud[0]) K.hud.badge(shot.hud[0], { y: 250, k: K.win(t, .2) });
        return;
      }
      d.camera(t, { k, zoomTo: 1.08, to: [540 + (index % 3 - 1) * 40, 960] });
      if (has(/space|planet|moon|star|orbit/)) { d.bg('#0b1410', '#403425'); d.stars(t); d.planet(540, 620, 260, P.primary, { ring: index % 2 ? P.accent : null }); }
      else if (has(/graph|chart|percent|grow|statistic/) && !names.length) { d.bg(P.bg, P.bg2); K.hud.graph([3, 5, 4, 8, 12, 19], { k: k * 1.3, y: 520 }); }
      else { d.bg(night ? '#1c2e25' : P.bg, night ? '#564a3b' : P.bg2); if (night) d.stars(t, 90); else d.cloud(200 + t * 12, 420, 1.1); if (has(/city|street|town/)) d.city(1330, night ? '#273a31' : '#98baa9'); d.hills(1420, P.ground, 40, index); d.rect(-200, 1470, 1500, 700, P.ground); }
      if (photo) { d.cutout(110, 320, 860, 640, { rot: -1.5 }); d.photo(photo, { k, rect: [130, 340, 820, 600], cover: true }); }
      else if (shot.custom_props[0]) { d.cutout(300, 540, 480, 260, { rot: -3, color: P.paper }); d.text(shot.custom_props[0], 540, 670, { size: 56, color: P.ink, maxW: 420 }); }
      d.stick(names.length > 1 ? 380 : 540, 1460, { s: 1.05, pose, face, t, color: P.primary, talk: true });
      if (names.length > 1 && index % 2) d.stick(780, 1470, { s: .85, pose: 'idle', face: 'shock', t: t + 1, color: P.alert, flip: -1 });
      if (figure) K.hud.stat(figure, { y: 250, size: 130, k: K.win(t, .25) });
    };
  }

  const { world, chars, props, cam, fx } = K;
  const light = /night|dark/.test(shot.lighting + text) ? 'night' : /sunset|dusk|evening/.test(shot.lighting + text) ? 'sunset' : /golden/.test(shot.lighting) ? 'golden' : /storm|rain|overcast|fog/.test(shot.lighting + text) ? 'overcast' : 'day';
  let stage = [0, 0, 0];

  if (K.style.id === 'isometric-diorama') {
    world.studio(); world.plinth({ label: (shot.highlight[0] || shot.set).toUpperCase() });
    const a = props.make('agency', { label: (shot.highlight[0] || shot.set).slice(0, 8).toUpperCase() }); a.position.set(0, 0, -1.5);
    props.make(has(/truck|lorry/) ? 'truck' : 'car', { pos: [4.5, 0, 2.5], ry: -60, scale: .8, police: has(/police|crime/) });
    return (t, k) => cam.orbit([0, 1.6, 0], { r: 36, h: 17, a0: -26 + index * 9, a1: -4 + index * 9, fov: 34 }, k);
  }
  if (K.style.id === 'body-diagnosis') {
    const body = KIT.pack.stage(K), organ = ['heart', 'lungs', 'liver', 'stomach', 'kidneys', 'brain', 'intestines', 'eyes', 'bladder'].find((o) => text.includes(o)) || ['brain', 'heart', 'lungs', 'liver', 'stomach', 'kidneys'][index % 6];
    return (t, k) => { KIT.pack.cam(K, body, k, { focus: index % 3 === 0 ? null : organ, side: index % 2 ? 3 : -3 }); if (index % 3) body.spotlight(organ, K.win(t, .1, .5)); body.glow(organ, K.win(t, .2, .5), '#ff684d'); if (organ === 'heart') body.pulse('heart', t, 96); body.scan(t); K.hud.callout(body.point(organ), [(shot.highlight[0] || organ).toUpperCase()], { k: K.win(t, .4, .6), t }); if (figure) K.hud.stat(figure, { y: 420, size: 140, k: K.win(t, .5) }); };
  }
  if (K.style.id === 'geo-map-callout' && KIT.data.geo) {
    world.lighting('day', { fog: false }); const m = K.map.relief({ highlight: KIT.data.geo.highlight }); const f = KIT.data.geo.focus; const pin = m.pin(f.lat, f.lon);
    return (t, k) => { cam.move({ from: [-6 + index % 3 * 6, 66, 48], to: [0, 44, 32], look: [0, 0, 2], lookTo: [0, 0, 0] }, k); K.hud.callout(pin.position, [(shot.highlight[0] || shot.set).toUpperCase()], { k: K.win(t, .3, .8), t }); };
  }
  if (has(/bridge/)) {
    world.lighting(light === 'day' ? 'overcast' : light); world.terrain({ valley: 16, trees: 1500 }); const b = world.bridge(); const car = props.make('truck', { pos: [-20, b.deck, 0], ry: 90, scale: .6 });
    return (t, k) => { car.position.x = -20 + t * 5; cam.orbit([0, b.deck + 1, 0], { r: 64, h: 13, a0: -40 + index * 14, a1: -18 + index * 14, fov: 46 }, k); if (index % 2 && figure) K.hud.dimension([-17.5, -6, 2.4], [-17.5, b.deck, 2.4], figure, { k: K.win(t, .4, 1) }); else if (figure) K.hud.stat(figure, { y: 1180, size: 150, k: K.win(t, .3) }); };
  }
  const roomType = [['vault', /vault|bank/], ['cafeteria', /cafe|canteen|restaurant|lunch/], ['classroom', /class|school|teacher/], ['bedroom', /bedroom|sleep|inside (the|his|her|their) (home|house)/], ['office', /office|court|police station/], ['shop', /shop|bakery|store/], ['lab', /\blab\b|science|computer|control room/], ['hall', /mall|\bhall\b|atrium|stair/]].find(([, re]) => re.test(`${shot.set} ${shot.visual}`.toLowerCase()))?.[0];
  if (roomType) { world.lighting('indoor', { fog: false }); world.room(roomType); stage = [0, 0, -3]; }
  else if (has(/space|planet|moon surface|orbit/)) { world.space(); const p = world.planet({ r: 5, ring: index % 2 === 0 }); p.position.set(3, 9, -30); K.scene.add(p); const f = K.mesh.cyl(7, 7.4, .6, '#8fb8d8'); f.position.y = -.3; K.scene.add(f); }
  else { world.lighting(light); if (has(/park|garden|forest|field/)) world.park({ seed: index }); else if (has(/city|skyline|sea|water|river|harbour/)) world.city({ water: has(/sea|water|river|harbour/) }); else world.street({ seed: hash(shot.set) % 97 }); }

  const people = (names.length ? names : ['hero']).slice(0, 3);
  const mainId = people.length > 1 && index % 4 === 3 ? people[1] : people[0];
  const hero = chars.person(mainId, {}); hero.at(...stage);
  let second = null;
  const otherId = people.find((p) => p !== mainId);
  if (otherId && index % 3 !== 0) { second = chars.person(otherId, {}); second.at(stage[0] + (index % 2 ? 2.4 : -2.4), stage[1], stage[2] - 2); second.turn(index % 2 ? -30 : 30); }
  shot.held_props.slice(0, 1).forEach((p) => { const key = props.list.find((n) => p.toLowerCase().includes(n)); hero.hold(props.make(key || p, { held: true, scale: .8, text: p.toUpperCase() })); });
  shot.custom_props.slice(0, 2).forEach((p, i) => { const key = props.list.find((n) => p.toLowerCase().includes(n)); const obj = props.make(key || p, { text: p.toUpperCase() }); obj.position.set(stage[0] + (i ? -2.8 : 2.8), 0, stage[2] - 1.5); });
  if (has(/\brain|storm/)) fx.particles('rain'); if (has(/snow/)) fx.particles('snow'); if (has(/celebrat|confetti/)) fx.particles('confetti');
  if (has(/explo|crash|break|smash/)) { fx.debris([stage[0] + 2.5, 2, stage[2] - 2], .5); fx.shockwave([stage[0] + 2.5, 1, stage[2] - 2], .5); }
  return (t, k) => { hero.pose(pose, t); if (pose === 'idle' || pose === 'talk') hero.talk(t, face); else hero.face(face); second?.pose(index % 2 ? 'shock' : 'idle', t + .6).face(index % 2 ? 'shock' : 'neutral'); cam.frame(hero, { size, angle, push: .1 }, k); };
};
