// Nero Machine Logic - area geometry for clearing operations that come from a design.
// A region is the material that must stay at one depth (closed loops of lines/arcs, outer loops and holes).
// The tool centre may go anywhere that is at least D (tool radius + stock to leave) away from that material;
// the clearing raster is built from those safe intervals line by line, so it never touches the part.
import { tessellate } from '../core/comp.js';

export function makeRegion(loops, tol = 0.02) {
  const polys = loops.map((l) => { const pts = []; for (const e of l.els ?? l) { const t = tessellate(e, tol); pts.push(...t.slice(0, -1)); } return pts; }).filter((p) => p.length >= 3);
  const segs = [];
  for (const P of polys) for (let i = 0; i < P.length; i++) { const a = P[i], b = P[(i + 1) % P.length]; segs.push({ a, b, y0: Math.min(a[1], b[1]), y1: Math.max(a[1], b[1]) }); }
  return { polys, segs };
}

// even-odd point in region
export function inside(R, p) {
  let c = false;
  for (const P of R.polys) for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const a = P[i], b = P[j]; if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) c = !c; }
  return c;
}
function segDist(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1]; const L2 = dx * dx + dy * dy; let t = L2 ? ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2 : 0; t = Math.max(0, Math.min(1, t));
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}
export function distToRegion(R, p) { let d = Infinity; for (const s of R.segs) d = Math.min(d, segDist(p, s.a, s.b)); return d; }
// a tool centre at p, radius D, stays clear of the material
export const clearAt = (R, p, D) => !inside(R, p) && distToRegion(R, p) >= D - 1e-4;

function merge(iv) {
  iv.sort((a, b) => a[0] - b[0]); const out = [];
  for (const q of iv) { const l = out[out.length - 1]; if (l && q[0] <= l[1] + 1e-9) l[1] = Math.max(l[1], q[1]); else out.push([q[0], q[1]]); }
  return out;
}
// x-range on the line y where a segment's capsule of radius D lies (convex, so one interval) or null
function capsuleOnLine(s, y, D) {
  const parts = [];
  for (const c of [s.a, s.b]) { const dy = y - c[1]; if (Math.abs(dy) < D) { const w = Math.sqrt(D * D - dy * dy); parts.push([c[0] - w, c[0] + w]); } }
  const dx = s.b[0] - s.a[0], dy = s.b[1] - s.a[1]; const L = Math.hypot(dx, dy);
  if (L > 1e-12) {
    const ux = dx / L, uy = dy / L, nx = -uy, ny = ux; let lo = -Infinity, hi = Infinity;
    const lin = (k, c0, a, b) => { // a <= k*x + c0 <= b
      if (Math.abs(k) < 1e-12) { if (c0 < a || c0 > b) { lo = Infinity; hi = -Infinity; } return; }
      let x1 = (a - c0) / k, x2 = (b - c0) / k; if (x1 > x2) [x1, x2] = [x2, x1]; lo = Math.max(lo, x1); hi = Math.min(hi, x2);
    };
    lin(ux, uy * (y - s.a[1]) - ux * s.a[0], 0, L); // along the segment
    lin(nx, ny * (y - s.a[1]) - nx * s.a[0], -D, D); // across it
    if (hi > lo) parts.push([lo, hi]);
  }
  if (!parts.length) return null;
  return [Math.min(...parts.map((q) => q[0])), Math.max(...parts.map((q) => q[1]))];
}
// safe x-intervals for the tool centre on the line y, inside [xa, xb]
export function safeIntervals(R, y, D, xa, xb) {
  if (Array.isArray(R)) { const bad = []; for (const g of R) bad.push(...forbidden(g, y, D)); return complement(merge(bad), xa, xb); }
  return complement(merge(forbidden(R, y, D)), xa, xb);
}
function forbidden(R, y, D) {
  const bad = [];
  const xs = [];
  for (const P of R.polys) for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const a = P[i], b = P[j]; if ((a[1] > y) !== (b[1] > y)) xs.push(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])); }
  xs.sort((a, b) => a - b); for (let k = 0; k + 1 < xs.length; k += 2) bad.push([xs[k], xs[k + 1]]);
  for (const s of R.segs) { if (s.y1 < y - D || s.y0 > y + D) continue; const q = capsuleOnLine(s, y, D); if (q) bad.push(q); }
  return bad;
}
function complement(m, xa, xb) {
  const out = []; let x = xa;
  for (const q of m) { if (q[1] <= x) continue; if (q[0] >= xb) break; if (q[0] > x + 1e-6) out.push([x, q[0]]); x = Math.max(x, q[1]); }
  if (x < xb - 1e-6) out.push([x, xb]);
  return out.filter((q) => q[1] - q[0] > 0.05);
}

// the whole path keeps clear (sampled every 0.25 mm)
export function pathClear(R, pts, D) {
  if (Array.isArray(R)) return R.every((g) => pathClear(g, pts, D));
  for (let i = 0; i + 1 < pts.length; i++) {
    const a = pts[i], b = pts[i + 1]; const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.25));
    for (let k = 0; k <= n; k++) { const p = [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n]; if (!clearAt(R, p, D)) return false; }
  }
  return true;
}
export const chainPoints = (els, tol = 0.02) => { const pts = []; for (const e of els) { const t = tessellate(e, tol); pts.push(...(pts.length ? t.slice(1) : t)); } return pts; };

// ---------------------------------------------------------------- fast queries (grid of segments) for checking whole programs
export function indexRegion(R, cell = 4) {
  const cells = new Map(), rows = new Map(); const key = (i, j) => i * 100003 + j;
  for (const s of R.segs) {
    const i0 = Math.floor(Math.min(s.a[0], s.b[0]) / cell), i1 = Math.floor(Math.max(s.a[0], s.b[0]) / cell);
    const j0 = Math.floor(s.y0 / cell), j1 = Math.floor(s.y1 / cell);
    for (let j = j0; j <= j1; j++) { if (!rows.has(j)) rows.set(j, []); rows.get(j).push(s); for (let i = i0; i <= i1; i++) { const k = key(i, j); if (!cells.has(k)) cells.set(k, []); cells.get(k).push(s); } }
  }
  R.idx = { cell, cells, rows, key }; return R;
}
// distance from p to the material, capped at `upTo` (returns 0 inside the material)
export function depthInto(R, p, upTo) {
  const X = R.idx ?? indexRegion(R).idx; const { cell } = X;
  let c = false; for (const s of X.rows.get(Math.floor(p[1] / cell)) ?? []) { const a = s.a, b = s.b; if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) c = !c; }
  if (c) return 0;
  let d = upTo; const n = Math.ceil(upTo / cell); const ci = Math.floor(p[0] / cell), cj = Math.floor(p[1] / cell); const seen = new Set();
  for (let i = ci - n; i <= ci + n; i++) for (let j = cj - n; j <= cj + n; j++) for (const s of X.cells.get(X.key(i, j)) ?? []) { if (seen.has(s)) continue; seen.add(s); d = Math.min(d, segDist(p, s.a, s.b)); }
  return d;
}
