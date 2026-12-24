# Body Diagnosis (viral "what happens to your body if..." / "warning signs" format)

Reference look: dark clinical studio, a translucent glowing human, real organ shapes (heart, lungs, liver, stomach, kidneys, intestines, brain, bones), cyan scan ring, red alert pulses. Think "Dr. body explainer" shorts with 10M+ views.
Structure of the story: hook = a scary or surprising symptom/number, then ONE organ per shot in the order it is affected (Day 1, Day 7, Day 30 ...), a twist (the organ that surprises people), then the fix / payoff.

Always build the shot like this (KIT.pack.stage creates studio + lights + grid + the body):
```js
const body = KIT.pack.stage(K);                 // K.body.make options: {solid:true} for a more opaque body
return (t, k) => {
  KIT.pack.cam(K, body, k, { focus: 'heart' }); // or no focus for a full-body view
  body.spotlight('heart', win(t, .1, .5));      // dims every other organ
  body.glow('heart', win(t, .2, .5), '#ff4d6d').pulse('heart', t, 96);   // beating, red alert
  body.scan(t);                                  // cyan scan ring sweeping up
  hud.callout(body.point('heart'), ['HEART', 'BP up 12%'], { k: win(t, .4, .6), t, side: 'left' });
  hud.stat('+12%', { y: 420, size: 150, label: 'BLOOD PRESSURE', k: win(t, .5) });
};
```
Organs: brain, eyes, lungs, heart, liver, stomach, kidneys, intestines, bladder, spine, ribs, vessels. Methods: glow(name,k,color), pulse(name,t,bpm), breathe(t,rate), spotlight(name|[names],k), tint(name,color,k), shell(k), scan(t), show([names]), showAll(), point(name,up).
Damage = tint toward '#5a2a2a' / '#3b2f12' (liver fatty), pulse faster, or hud.graph rising. Recovery = glow green '#4dff9a'.
Use hud.graph / hud.bars / hud.counter for numbers (days, mg, %). Keep the middle of the frame for the body; captions sit low (y 1340). Never show gore, only clean medical-diagram look.
