// Nero Machine Logic - 2D offset geometry for cutter radius compensation (G41/G42) and for the CAM offsets.
// Works in a plane frame (u, v). Elements are lines {type:'line', a, b} or arcs {type:'arc', a, b, c, cw, r}.
// A signed offset d > 0 puts the tool on the LEFT of the direction of travel (G41), d < 0 on the right (G42).
// Corners: convex corners get an arc of radius |d| around the programmed corner point, concave corners are
// trimmed to the intersection of the two offset elements. A concave corner that cannot be reached without
// cutting into the next element is a gouge and is reported as an error.

export class CompError extends Error {}

const EPS = 1e-9;
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
const mul = (a, k) => [a[0] * k, a[1] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const cross = (a, b) => a[0] * b[1] - a[1] * b[0];
const len = (a) => Math.hypot(a[0], a[1]);
const norm = (a) => { const l = len(a); return l < EPS ? [0, 0] : [a[0] / l, a[1] / l]; };
const left = (t) => [-t[1], t[0]];
export const dist = (a, b) => len(sub(a, b));

export function tanStart(e) {
  if (e.type === 'line') return norm(sub(e.b, e.a));
  const r = sub(e.a, e.c); return e.cw ? norm([r[1], -r[0]]) : norm([-r[1], r[0]]);
}
export function tanEnd(e) {
  if (e.type === 'line') return norm(sub(e.b, e.a));
  const r = sub(e.b, e.c); return e.cw ? norm([r[1], -r[0]]) : norm([-r[1], r[0]]);
}

// Offset one element sideways by d (left positive). Arcs change radius; a radius that goes to zero is an error.
export function offsetElement(e, d) {
  if (e.type === 'line') {
    const n = mul(left(tanStart(e)), d);
    return { ...e, a: add(e.a, n), b: add(e.b, n) };
  }
  const r = e.cw ? e.r + d : e.r - d;
  if (r <= 1e-6) throw new CompError(`tool radius ${Math.abs(d).toFixed(3)} mm is too large for an arc of radius ${e.r.toFixed(3)} mm`);
  const ra = norm(sub(e.a, e.c)), rb = norm(sub(e.b, e.c));
  return { ...e, r, a: add(e.c, mul(ra, r)), b: add(e.c, mul(rb, r)) };
}

// Intersections of the (infinite) carriers of two elements.
function intersect(A, B) {
  if (A.type === 'line' && B.type === 'line') {
    const d1 = sub(A.b, A.a), d2 = sub(B.b, B.a); const den = cross(d1, d2);
    if (Math.abs(den) < EPS) return [];
    const t = cross(sub(B.a, A.a), d2) / den; return [add(A.a, mul(d1, t))];
  }
  if (A.type === 'arc' && B.type === 'arc') {
    const d = dist(A.c, B.c); if (d < EPS || d > A.r + B.r + 1e-9 || d < Math.abs(A.r - B.r) - 1e-9) return [];
    const a = (A.r * A.r - B.r * B.r + d * d) / (2 * d); const h = Math.sqrt(Math.max(0, A.r * A.r - a * a));
    const u = norm(sub(B.c, A.c)); const p = add(A.c, mul(u, a)); const n = left(u);
    return [add(p, mul(n, h)), add(p, mul(n, -h))];
  }
  const L = A.type === 'line' ? A : B, C = A.type === 'line' ? B : A;
  const dv = norm(sub(L.b, L.a)); const f = sub(L.a, C.c);
  const b = dot(f, dv), c = dot(f, f) - C.r * C.r; const disc = b * b - c;
  if (disc < -1e-9) return [];
  const s = Math.sqrt(Math.max(0, disc));
  return [add(L.a, mul(dv, -b - s)), add(L.a, mul(dv, -b + s))];
}

// Parameter of point p along a line element (0 at a, 1 at b).
const lineT = (e, p) => { const d = sub(e.b, e.a); return dot(sub(p, e.a), d) / Math.max(dot(d, d), EPS); };

// Signed sweep of an arc (radians, negative for CW).
export function sweep(e) {
  let t0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]), t1 = Math.atan2(e.b[1] - e.c[1], e.b[0] - e.c[0]);
  let s = t1 - t0;
  if (e.cw) { if (s >= -1e-12) s -= 2 * Math.PI; } else if (s <= 1e-12) s += 2 * Math.PI;
  if (e.full) s = e.cw ? -2 * Math.PI : 2 * Math.PI;
  return s;
}

// Join two consecutive offset elements at the programmed corner point P.
// Returns {aEnd, bStart, arc} where arc (if any) is the convex corner arc to insert between them.
export function joinCorner(Aoff, Boff, P, d, tA, tB) {
  const turn = cross(tA, tB), straight = dot(tA, tB);
  if (Math.abs(turn) < 1e-7 && straight > 0) return { aEnd: Aoff.b, bStart: Boff.a, arc: null, kind: 'tangent' };
  const convex = d * turn < 0 || (Math.abs(turn) < 1e-7 && straight < 0);
  if (convex) {
    if (dist(Aoff.b, Boff.a) < 1e-9) return { aEnd: Aoff.b, bStart: Boff.a, arc: null, kind: 'convex' };
    return { aEnd: Aoff.b, bStart: Boff.a, arc: { type: 'arc', a: Aoff.b, b: Boff.a, c: P, r: Math.abs(d), cw: d > 0 }, kind: 'convex' };
  }
  const cands = intersect(Aoff, Boff);
  if (!cands.length) throw new CompError('cutter compensation: the tool cannot fit into this inside corner (gouge)');
  let best = cands[0]; for (const c of cands) if (dist(c, P) < dist(best, P)) best = c;
  // the trimmed point must lie on what is left of both elements, or the tool would gouge
  if (Aoff.type === 'line') { const t = lineT(Aoff, best); if (t < -1e-6) throw new CompError('cutter compensation gouge: the tool is too large for the move before this inside corner'); }
  if (Boff.type === 'line') { const t = lineT(Boff, best); if (t > 1 + 1e-6) throw new CompError('cutter compensation gouge: the tool is too large for the move after this inside corner'); }
  if (dist(best, P) > Math.abs(d) * 50) throw new CompError('cutter compensation: inside corner is too sharp for this tool');
  return { aEnd: best, bStart: best, arc: null, kind: 'concave' };
}

// Offset a whole chain of elements. closed = the chain is a loop (last joins first).
// Returns a new list of elements (offset elements and corner arcs) ready to be cut.
export function offsetChain(els, d, closed = false) {
  if (!els.length) return [];
  const off = els.map((e) => offsetElement(e, d));
  const n = els.length; const out = [];
  const starts = off.map((e) => e.a), ends = off.map((e) => e.b); const arcs = new Array(n).fill(null);
  const last = closed ? n : n - 1;
  for (let i = 0; i < last; i++) {
    const j = (i + 1) % n;
    const J = joinCorner({ ...off[i], a: starts[i] }, { ...off[j] }, els[i].b, d, tanEnd(els[i]), tanStart(els[j]));
    ends[i] = J.aEnd; starts[j] = J.bStart; arcs[i] = J.arc;
  }
  for (let i = 0; i < n; i++) {
    const e = { ...off[i], a: starts[i], b: ends[i] };
    if (e.type === 'line' && dist(e.a, e.b) < 1e-9) { /* fully trimmed away */ } else out.push(e);
    if (e.type === 'line' && lineT(off[i], e.b) < lineT(off[i], e.a) - 1e-6) throw new CompError('offset collapses an element (the tool is too large for this feature)');
    if (arcs[i]) out.push(arcs[i]);
  }
  return out;
}

// Signed area of a closed chain (positive = counter-clockwise). Arcs are counted by their segment area.
export function chainArea(els) {
  let A = 0;
  for (const e of els) {
    A += cross(e.a, e.b) / 2;
    if (e.type === 'arc') { const s = sweep(e); A += 0.5 * e.r * e.r * (s - Math.sin(s)); }
  }
  return A;
}

export function reverseChain(els) {
  return els.slice().reverse().map((e) => (e.type === 'line' ? { ...e, a: e.b, b: e.a } : { ...e, a: e.b, b: e.a, cw: !e.cw }));
}

// Points along an element (for drawing and for the stock model). tol = chord tolerance.
export function tessellate(e, tol = 0.01) {
  if (e.type === 'line') return [e.a, e.b];
  const s = sweep(e); const t0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]);
  const step = 2 * Math.acos(Math.max(-1, 1 - tol / Math.max(e.r, tol)));
  const n = Math.max(2, Math.ceil(Math.abs(s) / Math.min(step, Math.PI / 18)));
  const pts = []; for (let k = 0; k <= n; k++) { const t = t0 + s * k / n; pts.push(k === n && !e.full ? e.b : [e.c[0] + e.r * Math.cos(t), e.c[1] + e.r * Math.sin(t)]); }
  return pts;
}

export const V2 = { sub, add, mul, dot, cross, len, norm, left };
