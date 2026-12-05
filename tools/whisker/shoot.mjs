#!/usr/bin/env node
// Photographs whisker.html in headless Chrome, the same views every pass, so passes can be compared.
// Needs the game's server running (python3 server.py 8765) and Google Chrome installed.
//
//   node tools/whisker/shoot.mjs --sheet hero,front,side,back,face,top --out pass.png
//   node tools/whisker/shoot.mjs --shot hero --w 1600 --h 1200 --out hero.png
//   options: --cols 3 --tw 640 --th 480 --set '{"clay":1}' --sculpt '{"head":{"r":[1.8,1.5,1.5]}}'
//            --q 'extra=1' (added to the page's query) --eval 'js run before the shots'
//   node tools/whisker/shoot.mjs --frames 96 --shot hero --w 960 --h 720 --orbit 0.12 --outdir frames/
//            records the stop-motion loop, one JPEG per frame (the camera drifts by --orbit radians)
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { tmpdir } from 'node:os';

const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, arr) => { if (a.startsWith('--')) acc.push([a.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : '1']); return acc; }, []));
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const base = args.url || 'http://localhost:8765/whisker.html';
const q = new URLSearchParams(args.q || '');
if (args.set) q.set('set', args.set);
if (args.sculpt) q.set('sculpt', args.sculpt);
const url = base + (q.toString() ? '?' + q.toString() : '');
const W = +(args.w || 1280), H = +(args.h || 960);

const profile = resolve(process.env.WHISKER_PROFILE || tmpdir(), 'whisker-chrome');
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist',
  '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--hide-scrollbars', `--window-size=${W},${H}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((res, rej) => {
  let buf = ''; const t = setTimeout(() => rej(new Error('chrome did not start')), 15000);
  chrome.stderr.on('data', (d) => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); res(m[1]); } });
});
const port = new URL(wsUrl).port;
const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const page = list.find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r, { once: true }));
let id = 0; const pending = new Map(); const logs = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  else if (m.method === 'Runtime.consoleAPICalled') logs.push(m.params.type + ': ' + m.params.args.map((a) => a.value ?? a.description ?? '').join(' '));
  else if (m.method === 'Runtime.exceptionThrown') logs.push('exception: ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const evaluate = async (expr) => {
  const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text);
  return r.result?.result?.value;
};
const done = (code) => { try { ws.close(); } catch {} chrome.kill('SIGKILL'); process.exit(code); };

try {
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url });
  const t0 = Date.now();
  for (;;) {
    await new Promise((r) => setTimeout(r, 250));
    const st = await evaluate('window.__whisker ? (window.__whisker.error ? "error:" + window.__whisker.error : window.__whisker.ready) : false').catch(() => false);
    if (st === true) break;
    if (typeof st === 'string' && st.startsWith('error:')) throw new Error(st);
    if (Date.now() - t0 > 90000) throw new Error('page never got ready');
  }
  const info = await evaluate('JSON.stringify({bakeMs: window.__whisker.bakeMs, stats: window.__whisker.stats, gl: (()=>{const g=document.createElement("canvas").getContext("webgl2");const e=g.getExtension("WEBGL_debug_renderer_info");return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):"?";})()})');
  if (args.eval) await evaluate(args.eval);
  if (args.frames) {
    const n = +args.frames, dir = resolve(args.outdir || 'frames'); mkdirSync(dir, { recursive: true });
    for (let i = 0; i < n; i++) {
      const dy = +(args.orbit || 0) * Math.sin((i / n) * Math.PI * 2);
      const url = await evaluate(`window.__whisker.shotFrame(${JSON.stringify(args.shot || 'hero')}, ${i}, ${W}, ${H}, ${dy})`);
      writeFileSync(resolve(dir, `f${String(i).padStart(3, '0')}.jpg`), Buffer.from(url.split(',')[1], 'base64'));
    }
    console.log('wrote', n, 'frames to', dir, `${((Date.now() - t0) / 1000).toFixed(1)}s`);
    done(0);
  }
  let dataUrl;
  if (args.sheet) dataUrl = await evaluate(`window.__whisker.sheet(${JSON.stringify(args.sheet.split(','))}, ${+(args.cols || 3)}, ${+(args.tw || 640)}, ${+(args.th || 480)})`);
  else dataUrl = await evaluate(`window.__whisker.shot(${JSON.stringify(args.shot || 'hero')}, ${W}, ${H})`);
  const out = resolve(args.out || 'shot.png');
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, Buffer.from(dataUrl.split(',')[1], 'base64'));
  console.log('wrote', out, info, `${((Date.now() - t0) / 1000).toFixed(1)}s`);
  if (logs.length) console.log(logs.slice(0, 20).join('\n'));
  done(0);
} catch (e) {
  console.error('failed:', e.message); if (logs.length) console.error(logs.slice(0, 30).join('\n'));
  done(1);
}
