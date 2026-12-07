// Nero Machine Logic - open a design file: 3D solids (STEP, from our design tools) or flat cut files (DXF, SVG).
// Returns { name, source, kind, analyse(opts) }: analyse() gives the machining features (features.js format)
// that plan.js turns into jobs. Flat files become sheet parts of a given thickness.
import { readStepModel } from './step.js';
import { analyseDesign } from './features.js';
import { triangulate } from './tess.js';
import { parseDxf, chainElements, pointInChain, orient, bounds } from '../cam/dxf.js';
import { chainArea, tessellate } from '../core/comp.js';

export class DesignError extends Error {}
const r3 = (v) => Math.round(v * 1000) / 1000;

export function openDesign(name, text, { thickness = 6 } = {}) {
  const ext = (/\.([a-z0-9]+)$/i.exec(name)?.[1] ?? '').toLowerCase();
  const base = name.replace(/\.[^.]+$/, '').replace(/^.*[\\/]/, '');
  if (ext === 'step' || ext === 'stp' || /^ISO-10303-21/.test(text.trimStart())) {
    const model = readStepModel(text);
    if (!model.faces.length) throw new DesignError('the file has no solid faces');
    const first = analyseDesign(model);
    const cache = new Map(); const analyse = (o = {}) => { const k = JSON.stringify(o); if (!cache.has(k)) cache.set(k, analyseDesign(model, o)); return cache.get(k); };
    cache.set('{}', first);
    return { name: model.name && !/translator|shape model/i.test(model.name) ? model.name : base, file: name, source: '3D design (STEP)', kind: first.cls.kind, solid: true, analyse, thickness: null };
  }
  let chains, src;
  if (ext === 'dxf') { const d = parseDxf(text); chains = d.chains; src = 'flat cut file (DXF)'; }
  else if (ext === 'svg' || /<svg[\s>]/i.test(text)) { chains = parseSvg(text); src = 'flat drawing (SVG)'; }
  else throw new DesignError(`.${ext || '?'} files are not read: open a STEP (.step, .stp), DXF or SVG file`);
  const closed = chains.filter((c) => c.closed && c.els.length);
  if (!closed.length) throw new DesignError('no closed outline in the drawing (close the contours in the design tool)');
  const open = chains.length - closed.length;
  const cache = new Map();
  const analyse = (o = {}) => { const k = `${o.spin ?? 0}|${o.thickness ?? thickness}`; if (!cache.has(k)) cache.set(k, sheetDesign(closed, o.thickness ?? thickness, o.spin ?? 0, open)); return cache.get(k); };
  return { name: base, file: name, source: src, kind: 'sheet', solid: false, analyse, thickness };
}

// ---------------------------------------------------------------- flat parts
function spinEl(e, k) { const R = (p) => { let q = p; for (let i = 0; i < k; i++) q = [-q[1], q[0]]; return q; }; return { ...e, a: R(e.a), b: R(e.b), ...(e.c ? { c: R(e.c) } : {}) }; }
export function sheetDesign(closed, H, spin = 0, openCount = 0) {
  const cs = closed.map((c) => ({ ...c, els: c.els.map((e) => spinEl(e, ((spin % 4) + 4) % 4)) }));
  const bb = bounds(cs); const cx = (bb.min[0] + bb.max[0]) / 2, cy = (bb.min[1] + bb.max[1]) / 2;
  const mv = (p) => [p[0] - cx, p[1] - cy];
  const loops0 = cs.map((c) => c.els.map((e) => ({ ...e, a: mv(e.a), b: mv(e.b), ...(e.c ? { c: mv(e.c) } : {}) })));
  const depth = loops0.map((els, i) => loops0.filter((o, j) => j !== i && Math.abs(chainArea(o)) > Math.abs(chainArea(els)) && pointInChain(els[0].a, o)).length);
  const loops = loops0.map((els, i) => { const hole = depth[i] % 2 === 1; return { els: orient(els, hole ? 'cw' : 'ccw'), hole }; });
  const holes = [];
  for (const l of loops) { if (!l.hole) continue; const arcs = l.els.filter((e) => e.type === 'arc'); if (arcs.length !== l.els.length) continue; const c = arcs[0].c, r = arcs[0].r; if (arcs.every((a) => Math.hypot(a.c[0] - c[0], a.c[1] - c[1]) < 1e-3 && Math.abs(a.r - r) < 1e-3)) holes.push({ x: r3(c[0]), y: r3(c[1]), d: r3(2 * r), z_top: 0, z_bottom: -H, through: true, depth: H, from_top: true, faces: [] }); }
  const notes = []; if (openCount) notes.push(`${openCount} open path(s) in the drawing are not cut (only closed contours are)`);
  const size = [bb.max[0] - bb.min[0], bb.max[1] - bb.min[1], H];
  return { cls: { kind: 'sheet', up: [0, 0, 1], thickness: H }, frame: 'mill', spin, H, size, holes, levels: [0, -H], upLevels: [], downFloors: [], reachTop: -H, bands: [{ z_top: 0, z_bottom: -H, loops }], notes, tris: extrude(loops, H) };
}
// solid of the flat part for the 3D view: top, bottom and side walls
function extrude(loops, H) {
  const ring = (l) => { const pts = []; for (const e of l.els) pts.push(...tessellate(e, 0.05).slice(0, -1)); return pts; };
  const tris = [];
  for (const o of loops.filter((l) => !l.hole)) {
    const outer = ring(o); const hs = loops.filter((l) => l.hole && pointInChain(l.els[0].a, o.els) && !loops.some((m) => m !== o && !m.hole && m !== l && pointInChain(l.els[0].a, m.els) && pointInChain(m.els[0].a, o.els))).map(ring);
    const t = triangulate(outer, hs);
    for (const [a, b, c] of t.tris) { const P = (i, z) => [t.pts[i][0], t.pts[i][1], z]; tris.push([P(a, 0), P(b, 0), P(c, 0)], [P(a, -H), P(c, -H), P(b, -H)]); }
  }
  for (const l of loops) { const r = ring(l); for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length]; tris.push([[a[0], a[1], 0], [a[0], a[1], -H], [b[0], b[1], -H]], [[a[0], a[1], 0], [b[0], b[1], -H], [b[0], b[1], 0]]); } }
  return [{ face: null, tris }];
}

// ---------------------------------------------------------------- SVG (paths, rect, circle, ellipse, polygon, polyline, line)
export function parseSvg(text) {
  const svg = /<svg\b[^>]*>/i.exec(text)?.[0] ?? '';
  const attr = (tag, k) => { const m = new RegExp(`\\s${k}\\s*=\\s*["']([^"']*)["']`, 'i').exec(tag); return m ? m[1] : null; };
  const unit = (v) => { const m = /^\s*([-\d.e+]+)\s*(mm|cm|in|pt|px)?/i.exec(v ?? ''); if (!m) return null; return +m[1] * ({ mm: 1, cm: 10, in: 25.4, pt: 25.4 / 72, px: 25.4 / 96 }[(m[2] ?? 'px').toLowerCase()]); };
  const vb = (attr(svg, 'viewBox') ?? '').split(/[\s,]+/).map(Number);
  let sx = 25.4 / 96, sy = sx;
  const W = unit(attr(svg, 'width')), Hh = unit(attr(svg, 'height'));
  if (vb.length === 4 && vb[2] > 0 && W) { sx = W / vb[2]; sy = Hh ? Hh / vb[3] : sx; }
  const els = []; const chains = [];
  // walk tags keeping a transform stack for <g>
  const stack = [[1, 0, 0, 1, 0, 0]];
  const mul = (A, B) => [A[0] * B[0] + A[2] * B[1], A[1] * B[0] + A[3] * B[1], A[0] * B[2] + A[2] * B[3], A[1] * B[2] + A[3] * B[3], A[0] * B[4] + A[2] * B[5] + A[4], A[1] * B[4] + A[3] * B[5] + A[5]];
  const parseT = (t) => { let M = [1, 0, 0, 1, 0, 0]; if (!t) return M; const re = /(matrix|translate|scale|rotate)\s*\(([^)]*)\)/g; let m; while ((m = re.exec(t))) { const a = m[2].split(/[\s,]+/).filter(Boolean).map(Number); let T; if (m[1] === 'matrix') T = a; else if (m[1] === 'translate') T = [1, 0, 0, 1, a[0], a[1] ?? 0]; else if (m[1] === 'scale') T = [a[0], 0, 0, a[1] ?? a[0], 0, 0]; else { const r = a[0] * Math.PI / 180, c = Math.cos(r), s = Math.sin(r); T = [c, s, -s, c, 0, 0]; if (a.length === 3) T = mul(mul([1, 0, 0, 1, a[1], a[2]], T), [1, 0, 0, 1, -a[1], -a[2]]); } M = mul(M, T); } return M; };
  const tagRe = /<\/?([a-zA-Z]+)\b([^>]*?)(\/?)>/g; let m;
  while ((m = tagRe.exec(text))) {
    const [all, name0, , selfClose] = m; const name = name0.toLowerCase(); const closing = all.startsWith('</');
    if (name === 'g') { if (closing) stack.pop(); else if (!selfClose) stack.push(mul(stack[stack.length - 1], parseT(attr(all, 'transform')))); continue; }
    if (closing || name === 'svg' || name === 'defs') continue;
    const M = mul(stack[stack.length - 1], parseT(attr(all, 'transform')));
    const P = (x, y) => [r3((M[0] * x + M[2] * y + M[4]) * sx), r3(-(M[1] * x + M[3] * y + M[5]) * sy)];
    const uniform = Math.abs(M[1]) < 1e-9 && Math.abs(M[2]) < 1e-9 && Math.abs(Math.abs(M[0] * sx) - Math.abs(M[3] * sy)) < 1e-9;
    const num = (k) => +(attr(all, k) ?? 0);
    const poly = (pts, closed) => { const e = []; for (let i = 0; i + 1 < pts.length; i++) e.push({ type: 'line', a: pts[i], b: pts[i + 1] }); if (closed && pts.length > 2) e.push({ type: 'line', a: pts[pts.length - 1], b: pts[0] }); return e; };
    if (name === 'circle' && uniform) { const c = P(num('cx'), num('cy')), r = r3(num('r') * Math.abs(M[0] * sx)); chains.push({ els: [{ type: 'arc', a: [c[0] + r, c[1]], b: [c[0] - r, c[1]], c, r, cw: false }, { type: 'arc', a: [c[0] - r, c[1]], b: [c[0] + r, c[1]], c, r, cw: false }], closed: true }); }
    else if (name === 'circle' || name === 'ellipse') { const cx = num('cx'), cy = num('cy'), rx = num('rx') || num('r'), ry = num('ry') || num('r'); const pts = []; for (let k = 0; k < 96; k++) { const t = 2 * Math.PI * k / 96; pts.push(P(cx + rx * Math.cos(t), cy + ry * Math.sin(t))); } chains.push({ els: poly(pts, true), closed: true }); }
    else if (name === 'rect') { const x = num('x'), y = num('y'), w = num('width'), h = num('height'); chains.push({ els: poly([P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h)], true), closed: true }); }
    else if (name === 'line') els.push(...poly([P(num('x1'), num('y1')), P(num('x2'), num('y2'))], false));
    else if (name === 'polygon' || name === 'polyline') { const v = (attr(all, 'points') ?? '').trim().split(/[\s,]+/).map(Number); const pts = []; for (let i = 0; i + 1 < v.length; i += 2) pts.push(P(v[i], v[i + 1])); chains.push({ els: poly(pts, name === 'polygon'), closed: name === 'polygon' }); }
    else if (name === 'path') for (const sp of pathPoints(attr(all, 'd') ?? '')) { const pts = sp.pts.map((q) => P(q[0], q[1])); const e = poly(pts, sp.closed); if (sp.closed) chains.push({ els: e, closed: true }); else els.push(...e); }
  }
  const joined = chainElements(els.filter((e) => Math.hypot(e.a[0] - e.b[0], e.a[1] - e.b[1]) > 1e-6), 0.01);
  return [...chains.map((c) => ({ ...c, els: c.els.filter((e) => e.type === 'arc' || Math.hypot(e.a[0] - e.b[0], e.a[1] - e.b[1]) > 1e-6) })), ...joined].map((c) => ({ ...c, area: c.closed ? chainArea(c.els) : 0 }));
}
// SVG path data -> sub-paths of points (curves flattened finely)
function pathPoints(d) {
  const toks = d.match(/[a-zA-Z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?/g) ?? []; let i = 0; const out = []; let cur = null; let x = 0, y = 0, sx0 = 0, sy0 = 0, cmd = null, lc = null;
  const n = () => +toks[i++]; const isNum = () => i < toks.length && !/^[a-zA-Z]$/.test(toks[i]);
  const start = () => { cur = { pts: [[x, y]], closed: false }; out.push(cur); };
  const add = (px, py) => { if (!cur) start(); cur.pts.push([px, py]); x = px; y = py; };
  const cubic = (x1, y1, x2, y2, x3, y3) => { const x0 = x, y0 = y; const N = 24; for (let k = 1; k <= N; k++) { const t = k / N, u = 1 - t; add(u * u * u * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t * t * t * x3, u * u * u * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t * t * t * y3); } lc = [x2, y2]; };
  const quad = (x1, y1, x2, y2) => { const x0 = x, y0 = y; const N = 16; for (let k = 1; k <= N; k++) { const t = k / N, u = 1 - t; add(u * u * x0 + 2 * u * t * x1 + t * t * x2, u * u * y0 + 2 * u * t * y1 + t * t * y2); } lc = [x1, y1]; };
  const arc = (rx, ry, phi, fa, fs, x2, y2) => { // endpoint -> centre parametrisation (SVG spec F.6.5)
    const x1 = x, y1 = y; if (!rx || !ry) { add(x2, y2); return; } rx = Math.abs(rx); ry = Math.abs(ry); const p = phi * Math.PI / 180, c = Math.cos(p), s = Math.sin(p);
    const dx = (x1 - x2) / 2, dy = (y1 - y2) / 2; const x1p = c * dx + s * dy, y1p = -s * dx + c * dy; const L = x1p * x1p / (rx * rx) + y1p * y1p / (ry * ry); if (L > 1) { rx *= Math.sqrt(L); ry *= Math.sqrt(L); }
    const sg = fa === fs ? -1 : 1; const num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p; const k = sg * Math.sqrt(Math.max(0, num / (rx * rx * y1p * y1p + ry * ry * x1p * x1p)));
    const cxp = k * rx * y1p / ry, cyp = -k * ry * x1p / rx; const cx = c * cxp - s * cyp + (x1 + x2) / 2, cy = s * cxp + c * cyp + (y1 + y2) / 2;
    const ang = (ux, uy, vx, vy) => Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy);
    const t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry); let dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry);
    if (!fs && dt > 0) dt -= 2 * Math.PI; else if (fs && dt < 0) dt += 2 * Math.PI;
    const N = Math.max(8, Math.ceil(Math.abs(dt) / (Math.PI / 36)));
    for (let q = 1; q <= N; q++) { const t = t1 + dt * q / N; add(q === N ? x2 : cx + rx * Math.cos(t) * c - ry * Math.sin(t) * s, q === N ? y2 : cy + rx * Math.cos(t) * s + ry * Math.sin(t) * c); }
  };
  while (i < toks.length) {
    if (/^[a-zA-Z]$/.test(toks[i])) cmd = toks[i++];
    const rel = cmd === cmd.toLowerCase(); const C = cmd.toUpperCase(); const ox = rel ? x : 0, oy = rel ? y : 0;
    if (C === 'M') { x = ox + n(); y = oy + n(); sx0 = x; sy0 = y; start(); cmd = rel ? 'l' : 'L'; lc = null; continue; }
    if (C === 'Z') { if (cur) { cur.closed = true; if (Math.hypot(x - sx0, y - sy0) < 1e-9) cur.pts.pop(); } x = sx0; y = sy0; cur = null; lc = null; if (isNum()) cmd = 'L'; continue; }
    if (C === 'L') add(ox + n(), oy + n());
    else if (C === 'H') add(ox + n(), y); else if (C === 'V') add(x, oy + n());
    else if (C === 'C') { const a = [ox + n(), oy + n(), ox + n(), oy + n(), ox + n(), oy + n()]; cubic(...a); }
    else if (C === 'S') { const r = lc ? [2 * x - lc[0], 2 * y - lc[1]] : [x, y]; const a = [ox + n(), oy + n(), ox + n(), oy + n()]; cubic(r[0], r[1], ...a); }
    else if (C === 'Q') { const a = [ox + n(), oy + n(), ox + n(), oy + n()]; quad(...a); }
    else if (C === 'T') { const r = lc ? [2 * x - lc[0], 2 * y - lc[1]] : [x, y]; quad(r[0], r[1], ox + n(), oy + n()); }
    else if (C === 'A') { const a = [n(), n(), n(), n(), n()]; arc(a[0], a[1], a[2], a[3], a[4], ox + n(), oy + n()); }
    else { i++; continue; }
    if (!'CSQT'.includes(C)) lc = null;
  }
  return out.filter((sp) => sp.pts.length >= 2);
}
