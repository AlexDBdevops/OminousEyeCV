// Genera static/og.png (1200x630) y static/eye.webp (el ojo sin 3D) a partir de la propia portada, y los iconos apple-touch-icon / favicon-32.
// Sin dependencias: habla con un Chromium ya abierto por su puerto de depuración.
// Uso: chromium --headless=new --remote-debugging-port=9333 &
//      go run . && python3 -m http.server -d dist 8099 &
//      node tools/render-assets.js
const fs = require('fs'), path = require('path');
const chrome = process.env.CHROME || 'http://127.0.0.1:9333', site = process.env.SITE || 'http://127.0.0.1:8099/';
const dir = path.resolve(__dirname, '../static'), wait = ms => new Promise(r => setTimeout(r, ms));
async function shot(file, width, height, url, css, ms, clip) {
  const tab = await (await fetch(`${chrome}/json/new?about:blank`, { method: 'PUT' })).json();
  const ws = new WebSocket(tab.webSocketDebuggerUrl), open = {};
  let id = 0;
  await new Promise(r => { ws.onopen = r });
  ws.onmessage = e => { const d = JSON.parse(e.data); if (open[d.id]) open[d.id](d.result) };
  const call = (method, params) => new Promise(r => { open[++id] = r; ws.send(JSON.stringify({ id, method, params })) });
  await call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  await call('Page.navigate', { url });
  await wait(ms);
  if (clip) await call('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await call('Runtime.evaluate', { expression: `document.documentElement.lang='en';document.documentElement.insertAdjacentHTML('beforeend',${JSON.stringify(`<style>${css}</style>`)})` });
  await wait(300);
  const { data } = await call('Page.captureScreenshot', clip ? { format: 'webp', quality: 82, clip } : { format: 'png' });
  fs.writeFileSync(path.join(dir, file), Buffer.from(data, 'base64'));
  await fetch(`${chrome}/json/close/${tab.id}`);
}
(async () => {
  await shot('og.png', 1200, 630, site, '::-webkit-scrollbar,.top,.go{display:none}', 8000);
  await shot('eye.webp', 1440, 900, site, '::-webkit-scrollbar,.top,.hero>*,.board{visibility:hidden}html{background:none!important}', 8000, { x: 690, y: 60, width: 750, height: 780, scale: 1.2 });
  const icon = 'data:image/svg+xml;base64,' + fs.readFileSync(path.join(dir, 'favicon.svg')).toString('base64');
  const page = p => 'data:text/html,' + encodeURIComponent(`<body style="margin:0;background:#0c0f10"><img src="${icon}" style="position:fixed;inset:${p}%;width:${100 - 2 * p}%">`);
  await shot('apple-touch-icon.png', 180, 180, page(12), '', 500);
  await shot('favicon-32.png', 32, 32, page(0), '', 500);
})();
