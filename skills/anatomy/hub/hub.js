// Anatomy Hub: central project storage for every PC that runs the Anatomy app.
// No npm dependencies: run with `node hub.js`. Listens on 127.0.0.1 only; put it behind
// nginx (HTTPS) and give each PC the shared token from /etc/anatomy-hub.env.
//
// Storage layout: $HUB_DATA/projects/<id>/<files...>   (the same tree as C:\Anatomy\<id>)
//                 $HUB_DATA/index/<id>.json            (path -> {sha, size, mtime, by, at})
//                 $HUB_DATA/locks/<id>.json            (which PC is running the project)
//                 $HUB_DATA/trash/<stamp>/<id>/...     (every overwritten or deleted file, kept 30 days)
'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const zlib = require('zlib');

const PORT = Number(process.env.HUB_PORT || 4380);
const HOST = process.env.HUB_HOST || '127.0.0.1';
const DATA = process.env.HUB_DATA || '/var/lib/anatomy-hub';
const TOKEN = process.env.HUB_TOKEN || '';
const MAX_FILE = Number(process.env.HUB_MAX_FILE_MB || 1024) * 1024 * 1024;
const LOCK_TTL = 10 * 60 * 1000; // a run lock expires if its PC stops renewing it
const TRASH_DAYS = 30;
const PREFIX = process.env.HUB_PREFIX || '/anatomy-hub';          // where nginx mounts the hub
const UI = process.env.HUB_UI || path.join(__dirname, 'console', 'public'); // a copy of app/public for the web console

if (!TOKEN || TOKEN.length < 24) { console.error('HUB_TOKEN must be set (24+ chars).'); process.exit(1); }
const PROJ = path.join(DATA, 'projects'), INDEX = path.join(DATA, 'index'), LOCKS = path.join(DATA, 'locks'), TRASH = path.join(DATA, 'trash'), TMP = path.join(DATA, 'tmp');
for (const d of [PROJ, INDEX, LOCKS, TRASH, TMP]) fs.mkdirSync(d, { recursive: true });

// ---------------------------------------------------------------- helpers
const ID_RE = /^[a-z0-9][a-z0-9-]{0,80}$/;
function checkId(id) { if (!ID_RE.test(id || '')) throw httpErr(400, 'bad project id'); return id; }
function httpErr(code, msg) { const e = new Error(msg); e.code = code; return e; }
// Project-relative paths use forward slashes, never escape the project and never touch the hub's own files.
function cleanRel(rel) {
  rel = String(rel || '').replace(/\\/g, '/').replace(/^\/+/, '');
  const parts = rel.split('/');
  if (!rel || parts.some(p => !p || p === '.' || p === '..' || /[\x00-\x1f]/.test(p))) throw httpErr(400, 'bad path');
  return parts.join('/');
}
function projectFile(id, rel) { return path.join(PROJ, checkId(id), ...cleanRel(rel).split('/')); }
function send(res, code, body, type = 'application/json') {
  res.writeHead(code, { 'Content-Type': type, 'Cache-Control': 'no-store' });
  res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}
function readBody(req, limit = 4 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = []; let n = 0;
    req.on('data', c => { n += c.length; if (n > limit) { reject(httpErr(413, 'too large')); req.destroy(); } else chunks.push(c); });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}
const readJson = (f, dflt) => { try { return JSON.parse(fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '')); } catch { return dflt; } };
function writeJsonAtomic(f, obj) {
  const tmp = path.join(TMP, crypto.randomBytes(8).toString('hex') + '.json');
  fs.writeFileSync(tmp, JSON.stringify(obj));
  fs.renameSync(tmp, f);
}
function cookie(req, name) {
  const m = (req.headers.cookie || '').match(new RegExp('(?:^|;\\s*)' + name + '=([^;]*)'));
  return m ? decodeURIComponent(m[1]) : '';
}
const COOKIE = 'anatomy_hub';
function authed(req) {
  const h = req.headers.authorization || '';
  const got = Buffer.from(h.startsWith('Bearer ') ? h.slice(7) : cookie(req, COOKIE));
  const want = Buffer.from(TOKEN);
  return got.length === want.length && crypto.timingSafeEqual(got, want);
}

// Per-project index, cached in memory and rebuilt from disk if missing.
const indexes = new Map();
function hashFile(f) {
  return new Promise((resolve, reject) => {
    const h = crypto.createHash('sha256');
    fs.createReadStream(f).on('data', d => h.update(d)).on('end', () => resolve(h.digest('hex'))).on('error', reject);
  });
}
async function loadIndex(id) {
  if (indexes.has(id)) return indexes.get(id);
  let idx = readJson(path.join(INDEX, id + '.json'), null);
  if (!idx) {
    idx = {};
    const root = path.join(PROJ, id);
    const walk = async rel => {
      let ents = []; try { ents = fs.readdirSync(path.join(root, rel), { withFileTypes: true }); } catch { return; }
      for (const e of ents) {
        const r = rel ? rel + '/' + e.name : e.name;
        if (e.isDirectory()) await walk(r);
        else if (e.isFile()) { const st = fs.statSync(path.join(root, r)); idx[r] = { sha: await hashFile(path.join(root, r)), size: st.size, mtime: Math.round(st.mtimeMs) }; }
      }
    };
    if (fs.existsSync(root)) await walk('');
    writeJsonAtomic(path.join(INDEX, id + '.json'), idx);
    saveSummary(id, idx);
  }
  indexes.set(id, idx);
  applyIgnore(id, idx);
  return idx;
}
// ---- Per-project sync exclusions: .anatomy/sync-ignore lists path prefixes (one per line, # comments) that are
// not synced any more. Files already on the hub under them stay on disk; their index entries move once to
// index/<id>.frozen.json, which is never rewritten on later syncs. Clients that send X-Anatomy-Sync: 2 get a manifest
// without them; older clients still get them, so they never read the move as a deletion on the hub.
const IGNORE_FILE = '.anatomy/sync-ignore';
const ignoreCache = new Map();
function ignoreOf(id) {
  const f = path.join(PROJ, id, '.anatomy', 'sync-ignore');
  let mt = 0; try { mt = fs.statSync(f).mtimeMs; } catch { ignoreCache.delete(id); return []; }
  const c = ignoreCache.get(id); if (c && c.mt === mt) return c.list;
  const BS = String.fromCharCode(92); // backslash
  const list = fs.readFileSync(f, 'utf8').replace(String.fromCharCode(0xFEFF), '').split(String.fromCharCode(10))
    .map(l => { l = l.replace(/#.*/, '').trim().split(BS).join('/'); while (l.startsWith('/')) l = l.slice(1); return l; })
    .filter(l => l && !l.split('/').some(p => p === '..')).map(l => l.endsWith('/') ? l : l + '/');
  ignoreCache.set(id, { mt, list });
  return list;
}
const isIgnored = (id, rel) => rel !== IGNORE_FILE && ignoreOf(id).some(p => rel.startsWith(p));
const frozenPath = id => path.join(INDEX, id + '.frozen.json');
function frozenStats(id) { return readJson(path.join(INDEX, id + '.frozen.stats.json'), { size: 0, files: 0 }); }
function applyIgnore(id, idx) {
  const list = ignoreOf(id); if (!list.length) return;
  const moving = Object.keys(idx).filter(r => isIgnored(id, r)); if (!moving.length) return;
  const frozen = readJson(frozenPath(id), {});
  for (const r of moving) { frozen[r] = idx[r]; delete idx[r]; }
  writeJsonAtomic(frozenPath(id), frozen);
  const st = indexStats(frozen); writeJsonAtomic(path.join(INDEX, id + '.frozen.stats.json'), { size: st.size, files: st.files });
  saveIndex(id);
  console.log(`sync-ignore: ${id}: moved ${moving.length} index entries to the frozen index`);
}
function saveIndex(id) { const idx = indexes.get(id) || {}; writeJsonAtomic(path.join(INDEX, id + '.json'), idx); saveSummary(id, idx); }
// Small per-project totals (index/<id>.summary.json) so the project list never has to parse every full index:
// one project with ~540k files has a 107 MB index, and holding all indexes at once ran the hub out of heap.
function indexStats(idx) {
  let size = 0, files = 0, changed = 0, by = null;
  for (const v of Object.values(idx)) { size += v.size; files++; if ((v.at || 0) > changed) { changed = v.at; by = v.by; } }
  return { size, files, changed, by };
}
function saveSummary(id, idx) { try { const s = indexStats(idx), fz = frozenStats(id); s.size += fz.size; s.files += fz.files; writeJsonAtomic(path.join(INDEX, id + '.summary.json'), s); } catch (e) { console.error('summary', id, e.message); } }
async function loadStats(id) {
  if (indexes.has(id)) { const s = indexStats(indexes.get(id)), fz = frozenStats(id); s.size += fz.size; s.files += fz.files; return s; }
  const fi = path.join(INDEX, id + '.json'), fsum = path.join(INDEX, id + '.summary.json');
  let ti = 0, ts = -1; try { ti = fs.statSync(fi).mtimeMs; } catch {} try { ts = fs.statSync(fsum).mtimeMs; } catch {}
  if (ts >= ti) { const s = readJson(fsum, null); if (s) return s; }
  // No fresh summary yet: read the index once, write the summary, and do not keep the index in memory for the list.
  const had = indexes.has(id);
  const idx = await loadIndex(id);
  saveSummary(id, idx);
  const st = readJson(path.join(INDEX, id + '.summary.json'), indexStats(idx));
  if (!had && st.files > 20000) indexes.delete(id);
  return st;
}
function toTrash(id, rel) {
  const src = projectFile(id, rel);
  if (!fs.existsSync(src)) return;
  const dst = path.join(TRASH, new Date().toISOString().slice(0, 10), id, ...rel.split('/'));
  fs.mkdirSync(path.dirname(dst), { recursive: true });
  try { fs.renameSync(src, dst + '.' + Date.now()); } catch { fs.rmSync(src, { force: true }); }
}
function pruneEmptyDirs(dir, stop) {
  while (dir.startsWith(stop + path.sep)) {
    try { if (fs.readdirSync(dir).length) return; fs.rmdirSync(dir); } catch { return; }
    dir = path.dirname(dir);
  }
}
function lockOf(id) {
  const l = readJson(path.join(LOCKS, id + '.json'), null);
  return l && Date.now() - l.at < LOCK_TTL ? l : null;
}
function projectSummary(id, st) {
  const meta = readJson(path.join(PROJ, id, '.anatomy', 'project.json'), null);
  if (!meta) return null;
  const { size, files, changed, by } = st;
  return { id, ...meta, size, files, changed: changed ? new Date(changed).toISOString() : null, changedBy: by, lock: lockOf(id) };
}
// Serialize writes per project so the index never loses an update.
const queues = new Map();
function withProject(id, fn) {
  const prev = queues.get(id) || Promise.resolve();
  const next = prev.then(fn, fn);
  queues.set(id, next.catch(() => {}));
  return next;
}

// Old trash goes after TRASH_DAYS.
function pruneTrash() {
  const cutoff = new Date(Date.now() - TRASH_DAYS * 864e5).toISOString().slice(0, 10);
  for (const d of fs.readdirSync(TRASH)) if (d < cutoff) fs.rmSync(path.join(TRASH, d), { recursive: true, force: true });
}
setInterval(() => { try { pruneTrash(); } catch {} }, 6 * 3600e3).unref();

let consoleUi = null;
try { if (fs.existsSync(path.join(UI, 'index.html'))) consoleUi = require('./console').create({ PROJ, UI, PREFIX, loadIndex, ID_RE }); }
catch (e) { console.error('web console disabled:', e.message); }

// Private presentation links (see shares.js): /s/<token>/ is public, the rest of the share API needs the token.
const shares = require('./shares').create({ DATA, PROJ, ID_RE, send, readBody, readJson, writeJsonAtomic });

// ---------------------------------------------------------------- routes
const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://hub');
    const parts = url.pathname.replace(/^\/+/, '').split('/').filter(Boolean);
    // A presentation link: public by design, serves only <project>/present/site/.
    if (parts[0] === 's' && parts[1]) return shares.servePublic(req, res, parts);
    // The full Anatomy console, read-only, for any signed-in browser.
    if (parts[0] === 'console') {
      if (!authed(req)) {
        if (parts[1] === 'api' || parts[1] === 'p') return send(res, 401, { error: 'sign in at pyrails.com first' });
        res.writeHead(302, { Location: '/#projects', 'Cache-Control': 'no-store' }); return res.end();
      }
      if (!consoleUi) return send(res, 503, { error: 'web console files are not installed on the hub' });
      return consoleUi.handle(req, res, parts.slice(1), url);
    }
    // The hub has no other pages: a browser visiting it goes to the landing page's project browser.
    if (parts[0] !== 'api') { res.writeHead(302, { Location: '/#projects', 'Cache-Control': 'no-store' }); return res.end(); }
    // Browser sign-in: the key becomes an HttpOnly cookie for the hub and its console.
    if (parts[1] === 'session') {
      const secure = process.env.HUB_INSECURE_COOKIE === '1' ? '' : '; Secure'; // the hub is only reached over HTTPS
      if (req.method === 'POST') {
        let key = ''; try { key = JSON.parse((await readBody(req, 4096)).toString('utf8')).key || ''; } catch {}
        req.headers.authorization = 'Bearer ' + String(key).trim();
        if (!authed(req)) return send(res, 401, { error: 'That key did not work.' });
        res.setHeader('Set-Cookie', `${COOKIE}=${encodeURIComponent(TOKEN)}; Path=${PREFIX}; HttpOnly; SameSite=Lax; Max-Age=${30 * 86400}${secure}`);
        return send(res, 200, { ok: true });
      }
      if (req.method === 'DELETE') { res.setHeader('Set-Cookie', `${COOKIE}=; Path=${PREFIX}; HttpOnly; SameSite=Lax; Max-Age=0${secure}`); return send(res, 200, { ok: true }); }
      if (req.method === 'GET') return send(res, authed(req) ? 200 : 401, { ok: authed(req) });
    }
    if (parts[1] === 'health') return send(res, 200, { ok: true, app: 'anatomy-hub', version: 4, console: !!consoleUi, shares: true });
    if (!authed(req)) return send(res, 401, { error: 'bad or missing token' });
    const pc = String(req.headers['x-anatomy-pc'] || 'unknown').slice(0, 60);
    if (await shares.api(req, res, parts, pc)) return;

    if (parts[1] === 'whoami') {
      let free = null; try { const s = fs.statfsSync(DATA); free = s.bavail * s.bsize; } catch {}
      return send(res, 200, { ok: true, pc, free });
    }

    if (parts[1] === 'projects' && parts.length === 2 && req.method === 'GET') {
      const out = [];
      for (const e of fs.readdirSync(PROJ, { withFileTypes: true })) {
        if (!e.isDirectory() || !ID_RE.test(e.name)) continue;
        try {
          const s = projectSummary(e.name, await loadStats(e.name));
          if (s) out.push(s);
        } catch (err) { console.error('project list: skipped', e.name, err.message); }
      }
      out.sort((a, b) => (b.updated || '').localeCompare(a.updated || ''));
      return send(res, 200, out);
    }

    if (parts[1] === 'projects' && parts[2]) {
      const id = checkId(parts[2]);
      const action = parts[3];

      if (action === 'manifest' && req.method === 'GET') {
        const idx = await loadIndex(id);
        const ignore = ignoreOf(id), fz = frozenPath(id);
        const head = { id, exists: fs.existsSync(path.join(PROJ, id)), lock: lockOf(id), ignore };
        if (Number(req.headers['x-anatomy-sync'] || 0) >= 2 || !fs.existsSync(fz)) return send(res, 200, { ...head, files: idx });
        // Older client: live entries plus the frozen ones, spliced as text (the frozen index is never parsed here).
        const live = JSON.stringify(idx), fsize = fs.statSync(fz).size;
        res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
        const pre = JSON.stringify(head).slice(0, -1) + ',"files":';
        if (fsize <= 2) return res.end(pre + live + '}');
        res.write(pre + (live === '{}' ? '{' : live.slice(0, -1) + ','));
        return fs.createReadStream(fz, { start: 1 }).on('error', () => res.destroy()).on('end', () => res.end('}')).pipe(res, { end: false });
      }

      if (action === 'file') {
        const rel = cleanRel(url.searchParams.get('path'));
        const f = projectFile(id, rel);
        if ((req.method === 'PUT' || req.method === 'DELETE') && isIgnored(id, rel))
          return send(res, 403, { error: `${rel} is excluded from hub sync by ${IGNORE_FILE}` });
        if (req.method === 'GET') {
          let st; try { st = fs.statSync(f); } catch { return send(res, 404, { error: 'not found' }); }
          if (!st.isFile()) return send(res, 404, { error: 'not found' });
          const idx = await loadIndex(id);
          const hdr = { 'Content-Type': 'application/octet-stream', 'Cache-Control': 'no-store',
            'X-Sha256': (idx[rel] || {}).sha || '', 'X-Mtime': String((idx[rel] || {}).mtime || Math.round(st.mtimeMs)) };
          const gz = /\bgzip\b/.test(req.headers['accept-encoding'] || '') && st.size > 2048 &&
            !/\.(png|jpe?g|gif|webp|zip|7z|gz|tgz|bz2|xz|rar|3mf|glb|mp4|mov|mkv|avi|mp3|m4a|xlsx|docx|pptx|pdf|whl|exe|msi|jar)$/i.test(rel);
          if (gz) { hdr['Content-Encoding'] = 'gzip'; res.writeHead(200, hdr); return fs.createReadStream(f).pipe(zlib.createGzip({ level: 6 })).pipe(res); }
          hdr['Content-Length'] = st.size; res.writeHead(200, hdr);
          return fs.createReadStream(f).pipe(res);
        }
        if (req.method === 'PUT') {
          // Optimistic concurrency: the client says which version it last saw (X-Base-Sha, "" for a new file).
          const base = req.headers['x-base-sha'];
          const mtime = Number(url.searchParams.get('mtime')) || Date.now();
          const len = Number(req.headers['content-length'] || 0);
          if (len > MAX_FILE) return send(res, 413, { error: 'file too large' });
          // Clients send compressible files gzipped (Content-Encoding: gzip); the hub stores the original bytes.
          const body = req.headers['content-encoding'] === 'gzip' ? req.pipe(zlib.createGunzip()) : req;
          const tmp = path.join(TMP, crypto.randomBytes(12).toString('hex'));
          const h = crypto.createHash('sha256'); let n = 0;
          await new Promise((resolve, reject) => {
            const ws = fs.createWriteStream(tmp);
            body.on('data', d => { n += d.length; if (n > MAX_FILE) { req.destroy(); reject(httpErr(413, 'file too large')); } h.update(d); });
            req.on('error', reject); body.on('error', reject); ws.on('error', reject); ws.on('finish', resolve);
            body.pipe(ws);
          }).catch(e => { fs.rmSync(tmp, { force: true }); throw e; });
          const sha = h.digest('hex');
          const want = req.headers['x-sha256'];
          if (want && want !== sha) { fs.rmSync(tmp, { force: true }); return send(res, 400, { error: 'checksum mismatch, upload was damaged' }); }
          return withProject(id, async () => {
            const idx = await loadIndex(id);
            const cur = idx[rel];
            if (base !== undefined && (cur ? cur.sha : '') !== base && (!cur || cur.sha !== sha)) {
              fs.rmSync(tmp, { force: true });
              return send(res, 409, { error: 'changed on the hub since your last sync', current: cur || null });
            }
            if (cur && cur.sha === sha) { fs.rmSync(tmp, { force: true }); return send(res, 200, { ok: true, sha, same: true }); }
            if (cur) toTrash(id, rel);
            fs.mkdirSync(path.dirname(f), { recursive: true });
            fs.renameSync(tmp, f);
            try { fs.utimesSync(f, new Date(mtime), new Date(mtime)); } catch {}
            idx[rel] = { sha, size: n, mtime: Math.round(mtime), by: pc, at: Date.now() };
            saveIndex(id);
            if (rel === IGNORE_FILE) applyIgnore(id, idx);
            send(res, 200, { ok: true, sha });
          });
        }
        if (req.method === 'DELETE') {
          const base = req.headers['x-base-sha'];
          return withProject(id, async () => {
            const idx = await loadIndex(id);
            const cur = idx[rel];
            if (!cur) return send(res, 200, { ok: true, gone: true });
            if (base !== undefined && cur.sha !== base) return send(res, 409, { error: 'changed on the hub since your last sync', current: cur });
            toTrash(id, rel);
            pruneEmptyDirs(path.dirname(f), path.join(PROJ, id));
            delete idx[rel];
            saveIndex(id);
            send(res, 200, { ok: true });
          });
        }
      }

      if (action === 'lock') {
        const f = path.join(LOCKS, id + '.json');
        if (req.method === 'POST') {
          const cur = lockOf(id);
          if (cur && cur.pc !== pc) return send(res, 409, { error: `running on ${cur.pc}`, lock: cur });
          writeJsonAtomic(f, { pc, at: Date.now(), since: cur ? cur.since : Date.now() });
          return send(res, 200, { ok: true });
        }
        if (req.method === 'DELETE') {
          const cur = lockOf(id);
          if (cur && cur.pc !== pc && url.searchParams.get('force') !== '1') return send(res, 409, { error: `running on ${cur.pc}`, lock: cur });
          fs.rmSync(f, { force: true });
          return send(res, 200, { ok: true });
        }
      }
    }
    send(res, 404, { error: 'not found' });
  } catch (e) {
    if (!res.headersSent) send(res, typeof e.code === 'number' ? e.code : 500, { error: e.message });
    else res.destroy();
  }
});
server.requestTimeout = 0; // big uploads on slow links
server.listen(PORT, HOST, () => console.log(`Anatomy Hub on http://${HOST}:${PORT}, data in ${DATA}`));
