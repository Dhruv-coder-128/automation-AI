// Chrome driver.  node render.mjs gpu <kit> <chrome>   |   node render.mjs run <job.json>
// Page resources are served from disk by request interception; every other request is blocked (sandbox).
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ENGINE = path.dirname(fileURLToPath(import.meta.url));
const say = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const [, , cmd, a1, a2] = process.argv;
const job = cmd === 'run' ? JSON.parse(fs.readFileSync(a1, 'utf8')) : { kit: a1, chrome: a2 };
const { chromium } = createRequire(path.join(job.kit, 'package.json'))('playwright');

const GPU_ARGS = process.platform === 'win32' ? ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--force_high_performance_gpu'] : ['--enable-gpu', '--ignore-gpu-blocklist'];
const SW_ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const launch = (gpu) => chromium.launch({ executablePath: job.chrome, headless: true, args: [...(gpu ? GPU_ARGS : SW_ARGS), '--disable-background-networking', '--no-first-run'] });
const rendererName = (page) => page.evaluate(() => { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return ''; const e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'webgl'; });

let browser = await launch(true);
{ const p = await browser.newPage(); const n = await rendererName(p); await p.close(); if (!n) { await browser.close(); browser = await launch(false); } }
if (cmd === 'gpu') { const p = await browser.newPage(); console.log((await rendererName(p)) || 'SwiftShader'); await browser.close(); process.exit(0); }

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.woff2': 'font/woff2', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.bin': 'application/octet-stream' };
const inside = (base, rel) => { const f = path.resolve(base, rel); return f.startsWith(path.resolve(base) + path.sep) ? f : null; };
const ROOTS = [['/three/', path.join(job.kit, 'node_modules', 'three')], ['/fonts/', path.join(job.kit, 'fonts')], ['/styles/', path.join(ENGINE, '..', 'styles')], ['/assets/', path.join(ENGINE, '..', 'assets')], ['/project/', job.project], ['/', ENGINE]];
const data = JSON.parse(fs.readFileSync(job.data, 'utf8'));
const context = await browser.newContext({ viewport: data.wide ? { width: 1920, height: 1080 } : { width: 1080, height: 1920 }, deviceScaleFactor: 1, serviceWorkers: 'block' });
await context.route('**/*', (route) => {
  const u = new URL(route.request().url());
  if (u.hostname !== 'vs.local') return route.abort();
  const p = decodeURIComponent(u.pathname);
  for (const [prefix, base] of ROOTS) if (p.startsWith(prefix)) {
    const f = inside(base, p.slice(prefix.length));
    return f && fs.existsSync(f) ? route.fulfill({ body: fs.readFileSync(f), contentType: TYPES[path.extname(f)] || 'application/octet-stream' }) : route.fulfill({ status: 404, body: '' });
  }
  return route.abort();
});
const jpg = (url) => Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
// a frame that never returns (GPU stall, runaway scene loop) once froze a render for 29 minutes: every page call gets a deadline
const timed = (p, ms, what) => Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error(`${what} took longer than ${ms / 1000}s`)), ms))]);
async function boot() {
  const page = await context.newPage();
  page.on('pageerror', (e) => say({ ev: 'pageerror', msg: String(e.message).slice(0, 300) }));
  await page.addInitScript((d) => { window.__DATA = d; }, data);
  await page.goto('https://vs.local/index.html');                      // https: WebCodecs needs a secure page
  await page.waitForFunction('window.__ready === true', null, { timeout: 90000 });
  const errs = await page.evaluate(() => window.__errors); if (errs.length) say({ ev: 'load_errors', errors: errs });
  return page;
}
const ffmpeg = (args) => { const ff = spawn('ffmpeg', ['-v', 'error', '-y', ...args], { stdio: ['pipe', 'ignore', 'pipe'] }); let err = ''; ff.stderr.on('data', (d) => { err += d; }); ff.stdin.on('error', () => {}); ff.done = new Promise((ok, no) => ff.on('close', (c) => (c === 0 ? ok() : no(new Error('ffmpeg: ' + err.slice(-400)))))); return ff; };
const send = async (ff, buf) => { if (!ff.stdin.write(buf)) await new Promise((ok) => ff.stdin.once('drain', ok)); };
const MUX = (out) => ['-video_track_timescale', '15360', '-an', out];

async function shoot(page, s) {
  const call = (fn, arg, ms = 30000) => timed(page.evaluate(fn, arg), ms, 'a frame'); await call((id) => VS.load(id), s.id, 60000);
  if (job.mode === 'snap') {
    const results = [];
    for (const [i, f] of s.frames.entries()) {
      const res = await call(([id, fr]) => { const r = VS.check(id, fr); r.jpg = document.getElementById('out').toDataURL('image/jpeg', .85); return r; }, [s.id, f]);
      const file = path.join(job.out, `${s.id}_${i}.jpg`); fs.writeFileSync(file, jpg(res.jpg)); delete res.jpg; res.file = file; results.push(res);
    }
    return say({ ev: 'snap', id: s.id, results });
  }
  if (s.frames) {                                                       // check first, in the same page: a broken scene is reported, not rendered
    const results = [];
    for (const [i, f] of s.frames.entries()) {
      const res = await call(([id, fr]) => { const r = VS.check(id, fr); const o = document.getElementById('out'), c = document.createElement('canvas'), k = 540 / Math.max(o.width, o.height); c.width = o.width * k; c.height = o.height * k; c.getContext('2d').drawImage(o, 0, 0, c.width, c.height); r.jpg = c.toDataURL('image/jpeg', .8); return r; }, [s.id, f]);
      const file = path.join(job.out, `${s.id}_${i}.jpg`); fs.writeFileSync(file, jpg(res.jpg)); delete res.jpg; res.file = file; results.push(res);
    }
    say({ ev: 'snap', id: s.id, results }); s.frames = null;
    const empty = results.every((r) => r.issues.some((i) => i.code === 'blank'));      // the same rule as critic.programmatic: something that only enters a moment later is not broken
    if (results.some((r) => r.issues.some((i) => i.critical && (i.code !== 'blank' || empty)))) return;
  }
  const t0 = Date.now(), tmp = s.out.replace(/\.mp4$/, '.part.mp4'), hw = !s.soft && await call(() => VS.canEncode()); let ff;
  try {
    if (hw) {
      ff = ffmpeg(['-f', 'h264', '-framerate', String(data.fps), '-i', '-', '-c:v', 'copy', '-bsf:v', `setts=ts=N/(${data.fps}*TB):duration=1/(${data.fps}*TB)`, ...MUX(tmp)]);      // GPU encoders write their own (wrong) frame rate into the stream: number the frames ourselves
      for (let f = 0; f < s.n; f += 15) { const to = Math.min(s.n, f + 15); await send(ff, Buffer.from(await call((a) => VS.encode(...a), [s.id, f, to, to === s.n], 60000), 'base64')); }
    } else {
      ff = ffmpeg(['-f', 'image2pipe', '-framerate', String(data.fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuvj420p', '-r', String(data.fps), ...MUX(tmp)]);
      for (let f = 0; f < s.n; f++) await send(ff, jpg(await call(([id, fr]) => VS.seek(id, fr, .92), [s.id, f])));
    }
    ff.stdin.end(); await ff.done; fs.renameSync(tmp, s.out);
  } catch (e) { try { ff?.kill('SIGKILL'); } catch {} throw e; }
  say({ ev: 'shot', id: s.id, frames: s.n, sec: +((Date.now() - t0) / 1000).toFixed(1), encoder: hw ? hw.hardwareAcceleration.replace('prefer-', 'gpu-').replace('gpu-software', 'cpu') : 'x264' });
}

let failed = 0;
const queue = job.shots.map((s) => ({ s, tries: 0 })).sort((a, b) => (b.s.n || 0) - (a.s.n || 0));      // longest first keeps the workers even
async function worker() {
  let page = queue.length ? await boot() : null;
  while (queue.length) {
    const item = queue.shift();
    try { await shoot(page, item.s); } catch (e) {
      const msg = String(e.message || e).slice(0, 500);
      if (++item.tries < 2 && /longer than|encoder|ffmpeg/.test(msg)) { say({ ev: 'retry', id: item.s.id, msg }); if (!/longer than/.test(msg)) item.s.soft = true; queue.push(item); }
      else { failed++; say({ ev: 'error', id: item.s.id, msg }); }
      try { await timed(page.close(), 10000, 'closing the page'); } catch {} page = await boot();
    }
  }
}
await Promise.all(Array.from({ length: Math.min(job.workers || 1, queue.length) }, worker));
await timed(browser.close(), 2500, 'closing Chrome').catch(() => {});      // a hung GPU process must not cost a minute; exit kills it
process.exit(failed ? 2 : 0);
