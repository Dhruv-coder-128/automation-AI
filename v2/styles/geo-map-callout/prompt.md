# Geopolitics / Map Callout

Reference look: satellite relief map intro, then low-altitude 3D terrain flyover, then a side-view radar cross-section over a curved earth, then leader-line callouts.
Map shots: const m = K.map.relief({highlight:['India','Pakistan']}); m.pin(lat,lon); m.arc([lat,lon],[lat,lon]).draw(k); hud.callout(m.at(lat,lon), ['NAME','detail']).
Terrain shots: world.terrain({trees:2600}) with props.make('missile'/'jet'). Radar shots: fx.curvedGround(), fx.beams([x,y,0]), props.make('radar'). Big date/count hud.stat on the map.
Stay factual and neutral; label unconfirmed things as "reported".
