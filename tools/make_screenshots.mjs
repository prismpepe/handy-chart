// README・説明書用の画面写真を撮る（dist/HandyChart.exe を、一時の設定フォルダーで動かす）。
//   node tools/make_screenshots.mjs        → docs/images/HandyChart-*.png
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const PORT = 9372, W = 1400, H = 900;
const tmp = mkdtempSync(join(tmpdir(), 'hcshot_'));
const env = { ...process.env, APPDATA: tmp, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: `--remote-debugging-port=${PORT}` };
const proc = spawn(join(root, 'dist', 'HandyChart.exe'), [], { env, stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let page = null;
for (let i = 0; i < 60 && !page; i++) {
  await sleep(500);
  try { page = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find(p => p.type === 'page'); } catch { }
}
if (!page) { proc.kill(); throw new Error('アプリに接続できません'); }
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r));
let id = 0; const wait = new Map();
ws.addEventListener('message', e => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m); wait.delete(m.id); } });
const send = (method, params = {}) => new Promise(r => { const i = ++id; wait.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result.result.value;
const until = async (expr, s = 20) => { for (let i = 0; i < s * 4; i++) { if (await ev(expr)) return true; await sleep(250); } return false; };
const shot = async name => {
  const r = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(root, 'docs', 'images', `HandyChart-${name}.png`), Buffer.from(r.result.data, 'base64'));
  console.log('撮影:', name);
};
try {
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await until(`document.querySelectorAll('#tabs .tab').length > 5 && !!document.querySelector('#chart svg')`, 30);
  for (const k of (process.argv[2] ? process.argv[2].split(',') : ['bar', 'combo', 'line', 'area', 'scatter', 'pie', 'histogram', 'boxplot', 'heatmap'])) {
    await ev(`document.querySelector('#tabs .tab[data-k=${k}]').click(); null`);
    await sleep(1800);
    await shot(k);
  }
} finally {
  try { ws.close(); } catch { }
  spawn('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore' });
}
