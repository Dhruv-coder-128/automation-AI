// Satellite relief map from a public-domain world texture + Natural Earth borders. Plane lies on y=0, north = -z.
'use strict';
function mapRelief(o = {}) {
  const geo = KIT.data.geo, lat = o.lat ?? geo?.focus?.lat ?? 22, lon = o.lon ?? geo?.focus?.lon ?? 79, spanLon = o.span ?? geo?.focus?.span ?? 40, W = o.size || 60, H = W * 1.5;
  const spanLat = spanLon * 1.5 * Math.cos(lat * Math.PI / 180) * 1.0;
  const project = (la, ln) => [(ln - lon) / spanLon * W, -(la - lat) / spanLat * H];
  const tex = canvasTex(1365, 2048, (g, w, h) => {
    const img = KIT.data.images.__world;
    const px = (ln) => (ln - (lon - spanLon / 2)) / spanLon * w, py = (la) => ((lat + spanLat / 2) - la) / spanLat * h;
    g.fillStyle = '#12314f'; g.fillRect(0, 0, w, h);
    if (img) g.drawImage(img, px(-180), py(90), px(180) - px(-180), py(-90) - py(90));
    const path = (ring) => { ring.forEach(([ln, la], i) => i ? g.lineTo(px(ln), py(la)) : g.moveTo(px(ln), py(la))); g.closePath(); };
    for (const f of geo?.features || []) {
      const hi = (o.highlight || []).findIndex((n) => n.toLowerCase() === f.name.toLowerCase());
      g.beginPath(); f.polys.forEach((rings) => rings.forEach(path));
      if (!img) { g.fillStyle = hi >= 0 ? '#c9803a' : '#54744a'; g.fill('evenodd'); }
      if (hi >= 0) { g.fillStyle = (o.colors || ['rgba(255,138,30,.45)', 'rgba(70,200,120,.42)', 'rgba(230,60,70,.42)', 'rgba(80,150,255,.42)'])[hi % 4]; g.fill('evenodd'); }
      g.strokeStyle = hi >= 0 ? '#ffffff' : 'rgba(255,255,255,.55)'; g.lineWidth = hi >= 0 ? 5 : 2; g.stroke();
    }
    g.textAlign = 'center'; g.fillStyle = 'rgba(255,255,255,.92)'; g.shadowColor = '#000'; g.shadowBlur = 12;
    for (const f of geo?.features || []) if ((o.labels || o.highlight || []).some((n) => n.toLowerCase() === f.name.toLowerCase())) { g.font = `800 46px Montserrat, ${KIT.FONT}`; g.fillText(f.name.toUpperCase().split('').join(' '), px(f.label[0]), py(f.label[1])); }
  });
  const pg = new THREE.PlaneGeometry(W, H, 180, 270); pg.rotateX(-Math.PI / 2);
  const m = new THREE.Mesh(pg, new THREE.MeshStandardMaterial({ map: tex, roughness: .95 })); m.receiveShadow = true; m.userData.floor = true;
  // gentle relief from the texture's own brightness so mountains/snow lift off the sea
  // height comes from the satellite picture alone (downsampled = smoothed), so labels and borders never turn into spikes
  const p = pg.attributes.position, raw = KIT.data.images.__world;
  if (raw) {
    const hc = document.createElement('canvas'); hc.width = 181; hc.height = 271; const hg = hc.getContext('2d', { willReadFrequently: true });
    const sx = (ln) => (ln - (lon - spanLon / 2)) / spanLon * 181, sy = (la) => ((lat + spanLat / 2) - la) / spanLat * 271;
    hg.drawImage(raw, sx(-180), sy(90), sx(180) - sx(-180), sy(-90) - sy(90));
    const c = hg.getImageData(0, 0, 181, 271).data;
    for (let i = 0; i < p.count; i++) { const u = clamp(p.getX(i) / W + .5), v = clamp(p.getZ(i) / H + .5), k = (Math.round(v * 270) * 181 + Math.round(u * 180)) * 4; const r = c[k], gg = c[k + 1], bb = c[k + 2]; if (bb < r + 25) p.setY(i, Math.max(0, (r + gg + bb) / 3 - 70) / 185 * (o.relief ?? 1.6)); }
  }
  pg.computeVertexNormals(); KIT.ctx.scene.add(m);
  const at = (la, ln, up = .6) => { const [x, z] = project(la, ln); return V(x, up, z); };
  const pin = (la, ln, color = '#ff4d2d') => { const g = M.group(M.put(M.sphere(.55, color, { emissive: color, glow: .5 }), 0, 1.9, 0), M.put(M.cone(.28, 1.5, color), 0, .85, 0).rotateX(Math.PI), M.put(M.torus(1, .08, color, { basic: true }), 0, .2, 0).rotateX(Math.PI / 2)); g.position.copy(at(la, ln, 1)); KIT.ctx.scene.add(g); return g; };
  const arc = (a, b, color = '#ffd23f') => { const p0 = at(...a, 1.2), p1 = at(...b, 1.2), mid = p0.clone().lerp(p1, .5); mid.y += p0.distanceTo(p1) * .3; const curve = new THREE.QuadraticBezierCurve3(p0, mid, p1); const pts = curve.getPoints(80); const tube = mesh(new THREE.TubeGeometry(curve, 80, .14, 8), color, { basic: true, cast: false }); KIT.ctx.scene.add(tube); const total = tube.geometry.index.count; return { curve, mesh: tube, draw: (k) => tube.geometry.setDrawRange(0, Math.floor(clamp(k) * total / 6) * 6), point: (k) => curve.getPoint(clamp(k)), pts }; };
  return { mesh: m, at, pin, arc, project, W, H };
}
KIT.map = { relief: mapRelief };
