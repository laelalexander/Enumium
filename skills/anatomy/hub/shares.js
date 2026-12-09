// Private presentation links: https://<host>/p/<token>/ serves ONLY a project's present/site/ folder,
// to anyone holding the link, with no sign-in. Nothing else in the project is reachable through a link.
// A link is a random 32-character token (192 bits); revoking it makes it answer 410 at once.
//
//   $HUB_DATA/shares/<token>.json  { token, id, label, created, by, expires, revoked, revokedAt, views, lastView }
//
// Signed-in API (bearer token, from the Anatomy app):
//   POST   /api/projects/<id>/shares   {label?, days?}  -> new link
//   GET    /api/projects/<id>/shares                    -> this project's links
//   DELETE /api/shares/<token>                          -> revoke
// Public:  GET /s/<token>/<path>   (nginx maps /p/ -> /s/)
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.pdf': 'application/pdf', '.ico': 'image/x-icon', '.txt': 'text/plain; charset=utf-8' };
const TOKEN_RE = /^[A-Za-z0-9_-]{32}$/;
const HEADERS = {
  'X-Robots-Tag': 'noindex, nofollow, noarchive', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff',
  'Content-Security-Policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
};

function create({ DATA, PROJ, ID_RE, send, readBody, readJson, writeJsonAtomic }) {
  const DIR = path.join(DATA, 'shares');
  fs.mkdirSync(DIR, { recursive: true });
  const file = t => path.join(DIR, t + '.json');
  const get = t => TOKEN_RE.test(t || '') ? readJson(file(t), null) : null;
  const live = s => s && !s.revoked && !(s.expires && Date.now() > Date.parse(s.expires));
  const pending = new Map(); // view counts are written at most once a minute per link

  function list(id) {
    const out = [];
    for (const f of fs.readdirSync(DIR)) {
      if (!f.endsWith('.json')) continue;
      const s = readJson(path.join(DIR, f), null);
      if (s && (!id || s.id === id)) out.push({ ...s, live: live(s) });
    }
    return out.sort((a, b) => (b.created || '').localeCompare(a.created || ''));
  }

  function countView(s) {
    let p = pending.get(s.token);
    if (!p) {
      p = { n: 0, last: null };
      pending.set(s.token, p);
      setTimeout(() => {
        pending.delete(s.token);
        const cur = get(s.token); if (!cur) return;
        cur.views = (cur.views || 0) + p.n; cur.lastView = p.last;
        try { writeJsonAtomic(file(s.token), cur); } catch {}
      }, 60000).unref();
    }
    p.n++; p.last = new Date().toISOString();
  }

  // GET /s/<token>/<rest>
  function servePublic(req, res, parts) {
    const token = parts[1];
    const s = get(token);
    const gone = (code, msg) => { res.writeHead(code, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', ...HEADERS });
      res.end(`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Link unavailable</title><body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0d11;color:#cfcac2;font:16px/1.6 system-ui,Segoe UI,sans-serif"><div style="max-width:440px;padding:24px;text-align:center"><h1 style="font-size:22px;color:#ece9e3">${msg}</h1><p>If you were expecting a presentation here, please ask the person who sent you the link for a new one.</p></div>`); };
    if (!s) return gone(404, 'This presentation link does not exist.');
    if (!live(s)) return gone(410, s.revoked ? 'This presentation link has been turned off.' : 'This presentation link has expired.');
    if (req.method !== 'GET' && req.method !== 'HEAD') return gone(405, 'Not allowed.');
    if (parts.length === 2 && !req.url.split('?')[0].endsWith('/')) { res.writeHead(301, { Location: token + '/', 'Cache-Control': 'no-store' }); return res.end(); }
    if (!ID_RE.test(s.id)) return gone(404, 'This presentation link does not exist.');
    const site = path.join(PROJ, s.id, 'present', 'site');
    const rel = parts.slice(2);
    if (rel.some(p => !p || p === '.' || p === '..' || p.startsWith('.') || /[\x00-\x1f\\]/.test(p))) return gone(400, 'Bad address.');
    let f = path.join(site, ...(rel.length ? rel : ['index.html']));
    if (!f.startsWith(site + path.sep)) return gone(400, 'Bad address.');
    let st; try { st = fs.statSync(f); if (st.isDirectory()) { f = path.join(f, 'index.html'); st = fs.statSync(f); } } catch { return gone(404, rel.length ? 'That file is not part of this presentation.' : 'This presentation has not been uploaded yet. Please try again in a few minutes.'); }
    const isPage = path.basename(f) === 'index.html';
    if (isPage) countView(s);
    const etag = `"${st.size.toString(36)}-${Math.round(st.mtimeMs).toString(36)}"`;
    const hdr = { 'Content-Type': TYPES[path.extname(f).toLowerCase()] || 'application/octet-stream', 'Content-Length': st.size, ETag: etag,
      'Cache-Control': isPage ? 'no-cache' : 'private, max-age=3600', ...HEADERS };
    if (req.headers['if-none-match'] === etag) { res.writeHead(304, hdr); return res.end(); }
    res.writeHead(200, hdr);
    if (req.method === 'HEAD') return res.end();
    fs.createReadStream(f).pipe(res);
  }

  // Signed-in API. Returns true when it handled the request.
  async function api(req, res, parts, pc) {
    if (parts[1] === 'projects' && parts[3] === 'shares') {
      const id = parts[2];
      if (!ID_RE.test(id)) { send(res, 400, { error: 'bad project id' }); return true; }
      if (req.method === 'GET') { send(res, 200, list(id)); return true; }
      if (req.method === 'POST') {
        let body = {}; try { body = JSON.parse((await readBody(req, 8192)).toString('utf8') || '{}'); } catch {}
        if (!fs.existsSync(path.join(PROJ, id, 'present', 'site', 'index.html'))) { send(res, 409, { error: 'The presentation site has not reached the hub yet. Sync the project, then try again.' }); return true; }
        const token = crypto.randomBytes(24).toString('base64url');
        const days = Number(body.days) > 0 ? Math.min(Number(body.days), 3650) : 0;
        const s = { token, id, label: String(body.label || '').slice(0, 120), created: new Date().toISOString(), by: pc,
          expires: days ? new Date(Date.now() + days * 864e5).toISOString() : null, revoked: false, views: 0 };
        writeJsonAtomic(file(token), s);
        send(res, 200, s); return true;
      }
    }
    if (parts[1] === 'shares' && parts[2] && req.method === 'DELETE') {
      const s = get(parts[2]);
      if (!s) { send(res, 404, { error: 'no such link' }); return true; }
      s.revoked = true; s.revokedAt = new Date().toISOString(); s.revokedBy = pc;
      writeJsonAtomic(file(s.token), s);
      send(res, 200, { ok: true, ...s }); return true;
    }
    if (parts[1] === 'shares' && !parts[2] && req.method === 'GET') { send(res, 200, list(null)); return true; }
    return false;
  }

  return { servePublic, api, list };
}

module.exports = { create };
