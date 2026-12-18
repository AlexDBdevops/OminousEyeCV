// Serves dist/ the way Cloudflare Pages does: the headers of dist/_headers (CSP included), /es/ as
// a folder, and 404.html with a real 404. Without dependencies.
// Use: node tools/serve.js [port]   (default 8099)
const http = require('http'), fs = require('fs'), path = require('path');
const root = path.resolve(__dirname, '../dist'), port = Number(process.argv[2] || 8099);
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml', '.pdf': 'application/pdf' };

// _headers: a line with a path pattern, then indented "Name: value" lines
const rules = [];
for (const line of fs.readFileSync(path.join(root, '_headers'), 'utf8').split('\n')) {
  if (!line.trim() || line.trim().startsWith('#')) continue;
  if (!/^\s/.test(line)) rules.push({ match: new RegExp('^' + line.trim().replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$'), headers: [] });
  else { const i = line.indexOf(':'); rules.at(-1).headers.push([line.slice(0, i).trim(), line.slice(i + 1).trim()]) }
}

http.createServer((req, res) => {
  const url = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  let file = path.join(root, url.endsWith('/') ? url + 'index.html' : url), status = 200;
  if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { file = path.join(root, '404.html'); status = 404 }
  for (const r of rules) if (r.match.test(url)) for (const [k, v] of r.headers) res.setHeader(k, v);
  res.setHeader('Content-Type', types[path.extname(file)] || 'application/octet-stream');
  res.writeHead(status);
  fs.createReadStream(file).pipe(res);
}).listen(port, '127.0.0.1', () => console.log(`dist/ on http://127.0.0.1:${port}/`));
