// Static server for the twin: node server.js [port]  (serves the sim folder; no dependencies)
const http = require('http'), fs = require('fs'), path = require('path');
const root = __dirname, port = +process.argv[2] || 8812;
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png' };
http.createServer((q, r) => {
  let u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/' || u === '/sim/') u = '/index.html';
  u = u.replace(/^\/sim\//, '/');
  const f = path.normalize(path.join(root, u));
  if (!f.startsWith(root)) { r.writeHead(403); r.end(); return; }
  fs.readFile(f, (e, b) => {
    if (e) { r.writeHead(404, { 'content-type': 'text/plain' }); r.end('not found: ' + u); return; }
    r.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream', 'content-length': b.length, 'cache-control': 'no-cache' });
    r.end(b);
  });
}).listen(port, '127.0.0.1', () => console.log(`twin on http://127.0.0.1:${port}/sim/index.html`));
