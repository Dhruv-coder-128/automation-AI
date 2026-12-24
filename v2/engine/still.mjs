// node still.mjs <job.json>: a few HTML pages -> PNG files. Nothing is loaded from the internet, only the fonts of the kit.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const { chromium } = createRequire(path.join(job.kit, 'package.json'))('playwright');
const browser = await chromium.launch({ executablePath: job.chrome, headless: true, args: ['--disable-background-networking', '--no-first-run'] });
for (const p of job.pages) {
  const page = await browser.newPage({ viewport: { width: p.w, height: p.h }, deviceScaleFactor: 1 });
  await page.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'vs.local') return route.abort();
    if (u.pathname === '/') return route.fulfill({ body: '<!doctype html><meta charset="utf-8">' + p.html, contentType: 'text/html; charset=utf-8' });
    const f = path.join(job.kit, 'fonts', path.basename(u.pathname));
    return u.pathname.startsWith('/fonts/') && fs.existsSync(f) ? route.fulfill({ body: fs.readFileSync(f), contentType: 'font/woff2' }) : route.fulfill({ status: 404, body: '' });
  });
  await page.goto('https://vs.local/'); await page.evaluate(() => document.fonts.ready.then(() => window.ready ? window.ready() : 1));
  if (p.frames) {                                                       // a small animation with a transparent background: window.draw(seconds) for every frame
    for (let i = 0; i < p.frames; i++) { await page.evaluate((t) => window.draw(t), i / p.fps); await page.screenshot({ path: p.out.replace('%04d', String(i).padStart(4, '0')), omitBackground: true }); }
    await page.close(); continue;
  }
  await page.screenshot(p.out.endsWith('.jpg') ? { path: p.out, type: 'jpeg', quality: 90 } : { path: p.out, omitBackground: !!p.clear }); await page.close();
}
await browser.close();
