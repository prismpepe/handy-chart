// README・説明書用の画面写真を撮る（dist/HandyChart.exe を、一時の設定フォルダーで動かす）。
//   node tools/make_screenshots.mjs        → docs/images/HandyChart-*.png
//   node tools/make_screenshots.mjs bar,search,settings   （種類の名前のほか、search（図を探す）・fav（よく使う）・settings（設定欄）も撮れる）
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
  for (const k of (process.argv[2] ? process.argv[2].split(',') : ['bar', 'combo', 'line', 'area', 'scatter', 'pie', 'histogram', 'boxplot', 'heatmap', 'candle', 'waterfall', 'errorbar', 'dumbbell', 'polar', 'funnel', 'gantt', 'parallel', 'bump', 'calendar', 'radar', 'pareto', 'pyramid', 'slope', 'bullet', 'violin', 'ridge', 'strip', 'band', 'splom', 'mosaic', 'search', 'settings'])) {
    if (k === 'search') {            // 「図を探す」に打ったところ（カテゴリーをまたいで絞られる）
      await ev(`document.querySelector('#tabs .tab[data-k=bar]').click(); null`); await sleep(800);
      await ev(`(() => { const e = document.getElementById('tabSearch'); e.value = '順位'; e.dispatchEvent(new Event('input')); })(); null`); await sleep(600);
      await shot('menu-search');
      await ev(`(() => { const e = document.getElementById('tabSearch'); e.value = ''; e.dispatchEvent(new Event('input')); })(); null`);
      continue;
    }
    if (k === 'fav') {               // 「★ よく使う」: 未登録の案内と、登録した図だけが並んだところ
      await ev(`document.querySelector('#cats .cat[data-g="★ よく使う"]').click(); null`); await sleep(800);
      await shot('fav-empty');
      await ev(`['bar', 'pie', 'radar', 'violin', 'gantt'].forEach(k => toggleFav(k)); null`); await sleep(300);
      await ev(`document.querySelector('#cats .cat[data-g="★ よく使う"]').click(); null`); await sleep(2500);
      await shot('fav');
      await ev(`['bar', 'pie', 'radar', 'violin', 'gantt'].forEach(k => toggleFav(k)); document.querySelector('#cats .cat').click(); null`); await sleep(500);
      continue;
    }
    if (k === 'settings') {          // 設定欄が全部入る高さで撮る
      await send('Emulation.setDeviceMetricsOverride', { width: W, height: 1250, deviceScaleFactor: 1, mobile: false });
      await ev(`document.querySelector('#tabs .tab[data-k=line]').click(); null`); await sleep(1800);
      await shot('settings');
      await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
      continue;
    }
    await ev(`document.querySelector('#tabs .tab[data-k=${k}]').click(); null`);
    await sleep(1800);
    await shot(k);
  }
} finally {
  try { ws.close(); } catch { }
  spawn('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore' });
}
