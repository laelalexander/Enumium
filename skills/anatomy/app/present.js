// Present: builds a project's client presentation site (present/site/) and manages its private link on the hub.
// Routes, under /api/projects/<id>/present:
//   GET            -> { config, report, link, links, hub }
//   POST /build    {title?, tagline?, contact?, options?, sections?, redraft?} -> runs tools/present/make_present.py
//   POST /publish  {label?, days?} -> pushes the project to the hub, then creates a private link
//   POST /revoke   {token}         -> turns a link off
// The site itself is previewed through the app's raw-file route: /p/<id>/present/site/index.html
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');

const TOOL_CANDIDATES = [
  path.join(__dirname, 'skill', 'tools', 'present', 'make_present.py'),     // installed app: <app>/skill/tools
  path.join(__dirname, '..', 'tools', 'present', 'make_present.py'),       // repo layout: skills/anatomy/app -> ../tools
];
const NEEDS = ['trimesh', 'numpy', 'PIL', 'fitz'];
const PIP = ['trimesh', 'numpy', 'pillow', 'pymupdf'];

function create({ projectDir, readMeta, send, readBody, realPython, hub, hubRequest }) {
  // Python: the app's own finder when it has one, else the first real python on PATH (never one bundled in another app).
  const FOREIGN = /kicad|blender|freecad|inkscape|gimp|qgis|libreoffice|prusaslicer|orcaslicer|cura|[\\/]windowsapps[\\/]/i;
  const findPython = () => {
    const r = realPython && realPython(); if (r) return r;
    const names = process.platform === 'win32' ? ['python.exe'] : ['python3', 'python'];
    for (const d of (process.env.PATH || '').split(path.delimiter)) for (const n of names) { const p = path.join(d, n); if (d && !FOREIGN.test(p) && fs.existsSync(p)) return p; }
    return null;
  };
  const tool = () => TOOL_CANDIDATES.find(p => fs.existsSync(p)) || null;
  const busy = new Set();
  const readJson = f => { try { return JSON.parse(fs.readFileSync(f, 'utf8').replace(/^﻿/, '')); } catch { return null; } };
  const run = (cmd, args, opts) => new Promise(res => execFile(cmd, args, { windowsHide: true, maxBuffer: 32 * 1024 * 1024, ...opts },
    (err, stdout, stderr) => res({ code: err ? (err.code ?? 1) : 0, stdout: String(stdout || ''), stderr: String(stderr || ''), err })));

  let depsOk = null;
  async function ensureDeps(py) {
    if (depsOk === py) return null;
    const probe = await run(py, ['-c', `import ${NEEDS.join(', ')}`], { timeout: 60000 });
    if (probe.code === 0) { depsOk = py; return null; }
    // One-time: the generator's Python packages (3D model, pictures, drawing previews).
    const pip = await run(py, ['-m', 'pip', 'install', '--user', '--disable-pip-version-check', '-q', ...PIP], { timeout: 600000 });
    if (pip.code !== 0) return 'Could not install the Python packages the presentation needs (' + PIP.join(', ') + '): ' + (pip.stderr.trim().split('\n').pop() || 'pip failed');
    depsOk = py; return null;
  }

  function state(id) {
    const dir = projectDir(id);
    const pd = path.join(dir, 'present');
    const report = readJson(path.join(pd, 'build-report.json'));
    const link = readJson(path.join(pd, 'link.json'));
    return { config: readJson(path.join(pd, 'present.json')), report, link: link && link.url && !link.revoked ? link : null,
      built: fs.existsSync(path.join(pd, 'site', 'index.html')), preview: `/p/${encodeURIComponent(id)}/present/site/index.html`,
      hub: hub ? hub.status() : { configured: false }, tool: !!tool(), toolPath: tool(),
      guidePath: tool() ? path.join(path.dirname(tool()), '..', '..', 'references', 'presentation-site.md') : null };
  }

  function publicBase() {
    // The hub's public host: https://<host>/p/<token>/ (nginx maps /p/ to the hub's /s/).
    const u = hub && hub.status().url;
    try { const x = new URL(u); return `${x.protocol}//${x.host}`; } catch { return null; }
  }

  async function handle(req, res, id, sub) {
    const dir = projectDir(id);
    if (!readMeta(id)) return send(res, 404, { error: 'no such project' });
    const pd = path.join(dir, 'present');
    if (!sub && req.method === 'GET') {
      const s = state(id);
      if (hub && hub.status().configured && hubRequest) {
        try { s.links = await hubRequest('GET', `/api/projects/${id}/shares`); } catch { s.links = null; }
      }
      return send(res, 200, s);
    }
    if (sub === 'build' && req.method === 'POST') {
      if (busy.has(id)) return send(res, 409, { error: 'The presentation is already being built.' });
      const t = tool();
      if (!t) return send(res, 500, { error: 'The presentation builder is not installed with this copy of Anatomy. Update the app.' });
      const py = findPython();
      if (!py) return send(res, 500, { error: 'Anatomy could not find Python on this PC, which the presentation builder needs.' });
      let body = {}; try { body = JSON.parse((await readBody(req)).toString('utf8') || '{}'); } catch {}
      busy.add(id);
      try {
        const derr = await ensureDeps(py);
        // Settings from the Present tab go into present.json; the long text stays as written there.
        fs.mkdirSync(pd, { recursive: true });
        const cfgPath = path.join(pd, 'present.json');
        const cfg = readJson(cfgPath);
        if (cfg) {
          for (const k of ['title', 'tagline', 'confidential']) if (typeof body[k] === 'string') cfg[k] = body[k];
          for (const k of ['contact', 'options', 'sections', 'drawings']) if (body[k] && typeof body[k] === 'object') cfg[k] = { ...(typeof cfg[k] === 'object' && cfg[k] ? cfg[k] : {}), ...body[k] };
          fs.writeFileSync(cfgPath, JSON.stringify(cfg, null, 2));
        }
        const r = await run(py, [t, dir, ...(body.redraft ? ['--redraft'] : [])], { timeout: 900000, cwd: path.dirname(t) });
        const last = r.stdout.trim().split('\n').pop() || '';
        let out; try { out = JSON.parse(last); } catch { out = { ok: false, error: (r.stderr.trim().split('\n').slice(-3).join(' ') || 'the builder stopped without a result') }; }
        // First build of a project with no present.json: apply the tab's settings and build again.
        if (out.ok && !cfg && (body.contact || body.options || body.sections || body.title || body.tagline)) {
          const c2 = readJson(cfgPath);
          if (c2) {
            for (const k of ['title', 'tagline', 'confidential']) if (typeof body[k] === 'string' && body[k]) c2[k] = body[k];
            for (const k of ['contact', 'options', 'sections', 'drawings']) if (body[k] && typeof body[k] === 'object') c2[k] = { ...(typeof c2[k] === 'object' && c2[k] ? c2[k] : {}), ...body[k] };
            fs.writeFileSync(cfgPath, JSON.stringify(c2, null, 2));
            const r2 = await run(py, [t, dir], { timeout: 900000, cwd: path.dirname(t) });
            try { out = JSON.parse(r2.stdout.trim().split('\n').pop()); } catch {}
          }
        }
        if (derr) out.warnings = [derr, ...(out.warnings || [])];
        return send(res, out.ok ? 200 : 500, { ...out, ...state(id) });
      } finally { busy.delete(id); }
    }
    if (sub === 'publish' && req.method === 'POST') {
      if (!hub || !hub.status().configured) return send(res, 409, { error: 'Connect this PC to the Anatomy Hub first (Settings, Hub), so the presentation has somewhere to live.' });
      if (!fs.existsSync(path.join(pd, 'site', 'index.html'))) return send(res, 409, { error: 'Build the presentation first.' });
      let body = {}; try { body = JSON.parse((await readBody(req)).toString('utf8') || '{}'); } catch {}
      const sync = await hub.syncProject(id).catch(e => ({ error: e.message }));
      if (sync && sync.skipped === 'running') return send(res, 409, { error: 'A run is going on this project. Publish when it finishes.' });
      if (sync && sync.error) return send(res, 502, { error: 'Could not upload the presentation to the hub: ' + sync.error });
      let s;
      try { s = await hubRequest('POST', `/api/projects/${id}/shares`, { label: body.label || '', days: body.days || 0 }); }
      catch (e) { return send(res, 502, { error: /404|not found/i.test(e.message) ? 'The hub does not support presentation links yet. It needs the update from this release.' : 'The hub did not create the link: ' + e.message }); }
      const base = publicBase();
      const link = { url: `${base}/p/${s.token}/`, token: s.token, label: s.label, created: s.created, expires: s.expires };
      fs.writeFileSync(path.join(pd, 'link.json'), JSON.stringify(link, null, 2));
      return send(res, 200, { ok: true, link, ...state(id) });
    }
    if (sub === 'revoke' && req.method === 'POST') {
      let body = {}; try { body = JSON.parse((await readBody(req)).toString('utf8') || '{}'); } catch {}
      const token = String(body.token || '');
      if (!/^[A-Za-z0-9_-]{32}$/.test(token)) return send(res, 400, { error: 'bad link' });
      try { await hubRequest('DELETE', `/api/shares/${token}`); } catch (e) { return send(res, 502, { error: 'The hub did not turn the link off: ' + e.message }); }
      const lf = path.join(pd, 'link.json');
      const cur = readJson(lf);
      if (cur && cur.token === token) fs.writeFileSync(lf, JSON.stringify({ ...cur, revoked: true, revokedAt: new Date().toISOString() }, null, 2));
      return send(res, 200, { ok: true, ...state(id) });
    }
    return send(res, 404, { error: 'not found' });
  }

  return { handle, state };
}

module.exports = { create };
