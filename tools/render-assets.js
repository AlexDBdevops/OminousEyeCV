// Renders images and documents from the real page, so they always show the site as it is.
// Without dependencies: talks to a headless Chromium through its debugging port.
//
//   node tools/render-assets.js site     → dist/og.jpg (social preview), dist/cv-en.pdf, dist/cv-es.pdf,
//                                          and fails if the page throws or the CSP blocks anything.
//                                          CI runs this on every build.
//   node tools/render-assets.js static   → static/eye.webp (the eye without 3D), static/og.jpg (local copy)
//                                          and the icons. Run by hand, then commit.
//
// Before: go run . && node tools/serve.js &
//         chromium --headless=new --remote-debugging-port=9333 --use-angle=swiftshader --enable-unsafe-swiftshader &
const fs = require('fs'), path = require('path');
const chrome = process.env.CHROME || 'http://127.0.0.1:9333', site = process.env.SITE || 'http://127.0.0.1:8099';
const repo = path.resolve(__dirname, '..'), wait = ms => new Promise(r => setTimeout(r, ms));
const problems = [];

async function open(width, height) {
  const tab = await (await fetch(`${chrome}/json/new?about:blank`, { method: 'PUT' })).json();
  const ws = new WebSocket(tab.webSocketDebuggerUrl), pending = {};
  let id = 0;
  await new Promise(r => { ws.onopen = r });
  ws.onmessage = e => {
    const d = JSON.parse(e.data);
    if (pending[d.id]) { pending[d.id](d); return }
    // What the page complains about: uncaught errors and anything the CSP blocked
    if (d.method === 'Runtime.exceptionThrown') problems.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
    if (d.method === 'Log.entryAdded' && /Content.Security.Policy|Refused to/i.test(d.params.entry.text)) problems.push(d.params.entry.text);
  };
  const call = (method, params) => new Promise((resolve, reject) => {
    pending[++id] = d => d.error ? reject(new Error(`${method}: ${d.error.message}`)) : resolve(d.result);
    ws.send(JSON.stringify({ id, method, params }));
  });
  await call('Runtime.enable'); await call('Log.enable');
  // Runs code in the page and fails loudly if it throws
  const run = async expression => {
    const r = await call('Runtime.evaluate', { expression, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(`${expression.slice(0, 60)}…: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
    return r.result.value;
  };
  await call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  return { call, run, close: () => fetch(`${chrome}/json/close/${tab.id}`) };
}

// Loads a page and waits until the loader is gone and the eye has had time to fade in
async function load(tab, url) {
  await tab.call('Page.navigate', { url });
  for (let t = 0; t < 40; t++) {
    await wait(500);
    if (await tab.run(`document.readyState==='complete'&&!document.documentElement.classList.contains('booting')`)) break;
  }
  // The eye closes up after it appears; on a CI runner without a GPU that takes several seconds
  await wait(Number(process.env.SETTLE_MS || 8000));
}

const save = (file, data) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, Buffer.from(data, 'base64')); console.log('wrote', path.relative(repo, file)) };
// The CSP forbids inline <style>, so the tweaks for the pictures go in through the CSSOM
const hide = css => `{const s=new CSSStyleSheet();s.replaceSync(${JSON.stringify(css)});document.adoptedStyleSheets=[...document.adoptedStyleSheets,s]}`;

async function preview(file) {
  const tab = await open(1200, 630);
  await load(tab, site + '/');
  await tab.run(`document.documentElement.lang='en';` + hide('::-webkit-scrollbar,.top,.go,.skip{display:none}'));
  await wait(400);
  const { data } = await tab.call('Page.captureScreenshot', { format: 'jpeg', quality: 86 });
  save(file, data);
  await tab.close();
}

async function pdf(lang) {
  const tab = await open(1240, 1754);
  await load(tab, site + (lang === 'es' ? '/es/' : '/'));
  await tab.run(`document.documentElement.lang='${lang}'`);
  const { data } = await tab.call('Page.printToPDF', { printBackground: true, preferCSSPageSize: true, displayHeaderFooter: false, generateTaggedPDF: true, generateDocumentOutline: true });
  save(path.join(repo, 'dist', `cv-${lang}.pdf`), data);
  await tab.close();
}

async function still() {
  const tab = await open(1440, 900);
  await load(tab, site + '/');
  await tab.call('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await tab.run(hide('::-webkit-scrollbar,.top,.hero>*,.board,.skip{visibility:hidden}html{background:none!important}'));
  await wait(400);
  const { data } = await tab.call('Page.captureScreenshot', { format: 'webp', quality: 82, clip: { x: 690, y: 60, width: 750, height: 780, scale: 1.2 } });
  save(path.join(repo, 'static/eye.webp'), data);
  await tab.close();
}

async function icons() {
  const icon = 'data:image/svg+xml;base64,' + fs.readFileSync(path.join(repo, 'static/favicon.svg')).toString('base64');
  for (const [file, size, inset] of [['apple-touch-icon.png', 180, 12], ['favicon-32.png', 32, 0]]) {
    const tab = await open(size, size);
    await tab.call('Page.navigate', { url: 'data:text/html,' + encodeURIComponent(`<body style="margin:0;background:#0e0b13"><img src="${icon}" style="position:fixed;inset:${inset}%;width:${100 - 2 * inset}%">`) });
    await wait(500);
    save(path.join(repo, 'static', file), (await tab.call('Page.captureScreenshot', { format: 'png' })).data);
    await tab.close();
  }
}

(async () => {
  const mode = process.argv[2] || 'site';
  if (mode === 'site') {
    await preview(path.join(repo, 'dist/og.jpg'));
    await pdf('en'); await pdf('es');
  } else if (mode === 'static') {
    await still();
    await preview(path.join(repo, 'static/og.jpg'));
    await icons();
  } else throw new Error('mode is "site" or "static"');
  if (problems.length) {
    console.error('The page reported problems:\n- ' + [...new Set(problems)].join('\n- '));
    process.exit(1);
  }
})().catch(e => { console.error(e); process.exit(1) });
