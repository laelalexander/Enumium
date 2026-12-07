// Nero Machine Logic - machining features from a design (STEP B-rep from js/design/step.js).
// 1. pick how the part is held (setup direction), or recognise a turned part;
// 2. move the part into the work frame: mill/router top centre at X0 Y0 Z0, lathe axis on Z with the free end at Z0;
// 3. find holes (with counterbores), floor levels, and the part's cross-section in each depth band as exact
//    lines and arcs, which the CAM operations cut (js/design/plan.js builds the job from these).
import { V3 } from './step.js';
import { tessellate } from './tess.js';
import { chainArea, reverseChain } from '../core/comp.js';
const { sub, add, mul, dot, cross, len, norm } = V3;
const TOL = 1e-3;

// ---------------------------------------------------------------- frame changes
function rotTo(d) { // rotation matrix taking unit vector d onto +Z (rows)
  const z = norm(d); if (z[2] > 0.999999) return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]; if (z[2] < -0.999999) return [[1, 0, 0], [0, -1, 0], [0, 0, -1]];
  let x = norm(cross([0, 0, 1], z)); if (Math.abs(z[2]) < 1e-6) x = norm(cross(z, [0, 0, 1])); const y = cross(z, x); return [x, y, z];
}
const app = (R, v) => [dot(R[0], v), dot(R[1], v), dot(R[2], v)];
export function transformModel(model, R, t) {
  const P = (p) => add(app(R, p), t), D = (v) => app(R, v);
  const tAx = (ax) => (ax ? { o: P(ax.o), x: D(ax.x), y: D(ax.y), z: D(ax.z) } : ax);
  const faces = model.faces.map((f) => {
    const s = { ...f.surf }; if (s.ax) s.ax = tAx(s.ax); if (s.o) s.o = P(s.o); if (s.n) s.n = D(s.n); if (s.axis) s.axis = D(s.axis);
    return { ...f, surf: s, loops: f.loops.map((l) => ({ ...l, pts: l.pts.map(P), edges: l.edges.map((e) => ({ ...e, pts: e.pts.map(P), ...(e.c ? { c: P(e.c), n: D(e.n) } : {}) })) })) };
  });
  const all = faces.flatMap((f) => f.loops.flatMap((l) => l.pts));
  const bbox = { min: [0, 1, 2].map((k) => Math.min(...all.map((p) => p[k]))), max: [0, 1, 2].map((k) => Math.max(...all.map((p) => p[k]))) };
  return { ...model, faces, bbox };
}
const faceNormal = (f) => mul(f.surf.n ?? [0, 0, 1], f.sameSense ? 1 : -1); // planes: outward normal
const faceArea = (f) => { // planar faces: area of the outer loop minus the others, in the face plane
  const ax = f.surf.ax; const A = (pts) => { let a = 0; const q = pts.map((p) => { const d = sub(p, ax.o); return [dot(d, ax.x), dot(d, ax.y)]; }); for (let i = 0, j = q.length - 1; i < q.length; j = i++) a += (q[j][0] - q[i][0]) * (q[j][1] + q[i][1]); return Math.abs(a / 2); };
  const as = f.loops.map((l) => A(l.pts)).sort((a, b) => b - a); return as.length ? as[0] - as.slice(1).reduce((s, v) => s + v, 0) : 0;
};

// ---------------------------------------------------------------- classification
export function classify(model) {
  const cyl = model.faces.filter((f) => f.surf.kind === 'cylinder' || f.surf.kind === 'cone');
  const planes = model.faces.filter((f) => f.surf.kind === 'plane');
  // turned part: every cylinder/cone on one axis line, every plane square to it
  if (cyl.length) {
    const big = cyl.reduce((a, b) => (b.surf.r > a.surf.r ? b : a));
    const A = big.surf.axis, O = big.surf.o;
    const onAxis = (f) => Math.abs(Math.abs(dot(f.surf.axis, A)) - 1) < 1e-4 && len(cross(sub(f.surf.o, O), A)) < 1e-3;
    const coax = cyl.filter(onAxis);
    const square = planes.filter((f) => Math.abs(Math.abs(dot(f.surf.n, A)) - 1) < 1e-4);
    const other = model.faces.length - coax.length - square.length;
    if (coax.length === cyl.length && other === 0 && square.length >= 2) return { kind: 'turned', axis: A, origin: O };
    if (coax.length >= cyl.length * 0.6 && coax.length >= 2 && other <= 4 && square.length >= 2) return { kind: 'turned', axis: A, origin: O, extra: cyl.length - coax.length + other };
  }
  // prismatic: score each of the six directions by the up-facing area and the holes reachable from it
  const dirs = [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]];
  let best = null;
  for (const d of dirs) {
    let s = 0;
    for (const f of planes) { const n = faceNormal(f); const c = dot(n, d); if (c > 0.9999) s += faceArea(f); if (c < -0.9999) s += faceArea(f) * 0.8; }
    for (const f of cyl) { // a bore along the spindle is cut from this side; one across it is not
      const zs = f.loops.flatMap((l) => l.pts.map((p) => dot(sub(p, f.surf.o), f.surf.axis))); const lat = 2 * Math.PI * f.surf.r * Math.max(1, Math.max(...zs) - Math.min(...zs));
      s += Math.abs(dot(f.surf.axis, d)) > 0.9999 ? lat + 400 : -2 * lat;
    }
    if (!best || s > best.s + 1e-6) best = { d, s };
  }
  const ext = sub(model.bbox.max, model.bbox.min); const thick = Math.abs(dot(ext, best.d));
  return { kind: 'prismatic', up: best.d, thickness: thick };
}

// ---------------------------------------------------------------- mill / router features
export function millFeatures(model0, up, spin = 0) {
  // into the work frame: up -> +Z, top at Z0, centred on X0 Y0 (spin: quarter turns about Z, to fit the travel)
  let R = rotTo(up);
  for (let k = 0; k < ((spin % 4) + 4) % 4; k++) R = [mul(R[1], -1), R[0], R[2]]; let m = transformModel(model0, R, [0, 0, 0]);
  const c = [(m.bbox.min[0] + m.bbox.max[0]) / 2, (m.bbox.min[1] + m.bbox.max[1]) / 2, m.bbox.max[2]];
  m = transformModel(m, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], mul(c, -1));
  const H = -m.bbox.min[2]; const notes = [];
  // holes: concave cylinders on vertical axes, merged by axis and radius
  const holes = [];
  for (const f of m.faces) {
    if (f.surf.kind !== 'cylinder' || Math.abs(f.surf.axis[2]) < 0.9999 || f.sameSense) continue;
    const zs = f.loops.flatMap((l) => l.pts.map((p) => p[2])); const z0 = Math.max(...zs), z1 = Math.min(...zs);
    const cx = f.surf.o[0], cy = f.surf.o[1], d = 2 * f.surf.r;
    // full circle? (a partial concave cylinder is a pocket corner, not a hole)
    const angs = f.loops.flatMap((l) => l.pts.map((p) => Math.atan2(p[1] - cy, p[0] - cx))).sort((a, b) => a - b);
    let gap = 0; for (let k = 0; k < angs.length; k++) gap = Math.max(gap, (k + 1 < angs.length ? angs[k + 1] : angs[0] + 2 * Math.PI) - angs[k]);
    const h = holes.find((x) => Math.hypot(x.x - cx, x.y - cy) < TOL && Math.abs(x.d - d) < TOL && x.z_top >= z1 - TOL && x.z_bottom <= z0 + TOL);
    if (h) { h.z_top = Math.max(h.z_top, z0); h.z_bottom = Math.min(h.z_bottom, z1); h.faces.push(f.id); h.gap = Math.min(h.gap, gap); h.parts++; }
    else holes.push({ x: cx, y: cy, d, z_top: z0, z_bottom: z1, faces: [f.id], gap, parts: 1 });
  }
  const round = holes.filter((h) => h.gap < 0.6 || h.parts > 1);
  for (const h of round) { h.through = h.z_bottom <= -H + 0.01; h.depth = h.z_top - h.z_bottom; h.from_top = h.z_top > -H + 0.01; }
  // counterbores: coaxial holes stacked, larger on top
  for (const h of round) { const below = round.find((o) => o !== h && Math.hypot(o.x - h.x, o.y - h.y) < TOL && o.d < h.d && Math.abs(o.z_top - h.z_bottom) < 0.01); if (below) { h.cbore_of = below; below.cbore = h; } }
  // levels: up-facing planar faces
  const planes = m.faces.filter((f) => f.surf.kind === 'plane');
  const ups = planes.filter((f) => faceNormal(f)[2] > 0.9999), down = planes.filter((f) => faceNormal(f)[2] < -0.9999);
  const lv = [...new Set(ups.map((f) => +f.surf.o[2].toFixed(4)))].sort((a, b) => b - a);
  const downFloors = [...new Set(down.map((f) => +f.surf.o[2].toFixed(4)))].filter((z) => z > -H + TOL);
  if (downFloors.length) notes.push(`${downFloors.length} feature level(s) face the bottom: they are cut from the bottom in a second setup`);
  // band boundaries: every up- and down-facing level; inside a band all walls are vertical
  const levels = [...new Set([0, ...lv.filter((z) => z < -TOL && z > -H + TOL), ...downFloors, -H].map((z) => +z.toFixed(4)))].sort((a, b) => b - a);
  const reachTop = downFloors.length ? Math.max(...downFloors) : levels[levels.length - 1]; // deepest level the top setup sees without undercut
  const vertical = (f) => (f.surf.kind === 'plane' && Math.abs(faceNormal(f)[2]) < 1e-4) || (f.surf.kind === 'cylinder' && Math.abs(f.surf.axis[2]) > 0.9999);
  const horizontal = (f) => f.surf.kind === 'plane' && Math.abs(faceNormal(f)[2]) > 0.9999;
  const other = m.faces.filter((f) => !vertical(f) && !horizontal(f));
  if (other.length) {
    const ch = other.filter((f) => f.surf.kind === 'plane' || f.surf.kind === 'cone').length;
    notes.push(`${other.length} sloped or curved face(s) (${ch} chamfer-like) are not cut by the 2.5D operations: chamfer with a chamfer tool or finish by hand`);
  }
  // sections per band
  const tris = tessellate(m);
  const bands = [];
  for (let i = 0; i + 1 < levels.length; i++) {
    const zt = levels[i], zb = levels[i + 1]; const zm = (zt + zb) / 2;
    const loops = section(m, tris, zm);
    bands.push({ z_top: zt, z_bottom: zb, loops });
  }
  return { frame: 'mill', model: m, H, size: sub(m.bbox.max, m.bbox.min), holes: round, levels, upLevels: lv, bands, downFloors, reachTop, notes, tris };
}

// slice the solid at height z: closed loops of exact lines/arcs, outer loops CCW, hole loops CW
export function section(m, tris, z) {
  const segs = [];
  for (const t of tris) {
    const f = t.face; if (f.surf.kind === 'plane' && Math.abs(faceNormal(f)[2]) > 0.9999) continue;
    for (const tr of t.tris) {
      const pts = []; for (let k = 0; k < 3; k++) { const a = tr[k], b = tr[(k + 1) % 3]; if ((a[2] - z) * (b[2] - z) < 0) { const u = (z - a[2]) / (b[2] - a[2]); pts.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]); } }
      if (pts.length === 2) segs.push({ a: pts[0], b: pts[1], f });
    }
  }
  // chain the segments
  const key = (p) => `${Math.round(p[0] * 1e4)},${Math.round(p[1] * 1e4)}`;
  const byStart = new Map(); for (const s of segs) { const k = key(s.a); if (!byStart.has(k)) byStart.set(k, []); byStart.get(k).push(s); const k2 = key(s.b); if (!byStart.has(k2)) byStart.set(k2, []); byStart.get(k2).push(s); }
  const used = new Set(); const loops = [];
  for (const s0 of segs) {
    if (used.has(s0)) continue; used.add(s0); const run = [{ a: s0.a, b: s0.b, f: s0.f }]; let end = s0.b; let guard = 0;
    while (guard++ < 100000) {
      if (len([end[0] - run[0].a[0], end[1] - run[0].a[1], 0]) < 1e-6 && run.length > 2) break;
      const cand = (byStart.get(key(end)) ?? []).find((s) => !used.has(s)); if (!cand) break;
      used.add(cand); const fwd = key(cand.a) === key(end); const seg = fwd ? { a: cand.a, b: cand.b, f: cand.f } : { a: cand.b, b: cand.a, f: cand.f }; run.push(seg); end = seg.b;
    }
    if (run.length < 3) continue;
    loops.push(toElements(run));
  }
  // orient: outer CCW, holes CW (even-odd nesting)
  const pip = (p, els) => { let c = false; const poly = els.flatMap((e) => (e.type === 'line' ? [e.a] : arcPts(e).slice(0, -1))); for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const a = poly[i], b = poly[j]; if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) c = !c; } return c; };
  return loops.filter((l) => l.length).map((els) => {
    const depth = loops.filter((o) => o !== els && o.length && pip(els[0].a, o)).length; const hole = depth % 2 === 1;
    const ccw = chainArea(els) > 0; const want = !hole; return { els: ccw === want ? els : reverseChain(els), hole };
  });
}
function arcPts(e, n = 16) { const s = sweepOf(e); const t0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]); const out = []; for (let k = 0; k <= n; k++) out.push([e.c[0] + e.r * Math.cos(t0 + s * k / n), e.c[1] + e.r * Math.sin(t0 + s * k / n)]); return out; }
function sweepOf(e) { let a0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]), a1 = Math.atan2(e.b[1] - e.c[1], e.b[0] - e.c[0]); let s = a1 - a0; if (e.full) return e.cw ? -2 * Math.PI : 2 * Math.PI; if (e.cw) { while (s >= 0) s -= 2 * Math.PI; } else { while (s <= 0) s += 2 * Math.PI; } return s; }

// merge a run of slice segments into exact elements: one line per plane face, one arc per cylinder face
function toElements(run) {
  // rotate so the run starts at a face change
  let k0 = run.findIndex((s, i) => s.f !== run[(i + run.length - 1) % run.length].f); if (k0 < 0) k0 = 0;
  const r = [...run.slice(k0), ...run.slice(0, k0)]; const groups = [];
  for (const s of r) { const g = groups[groups.length - 1]; if (g && g.f === s.f) g.segs.push(s); else groups.push({ f: s.f, segs: [s] }); }
  const els = [];
  for (const g of groups) {
    const a = g.segs[0].a, b = g.segs[g.segs.length - 1].b; const s = g.f.surf;
    if (s.kind === 'cylinder' && Math.abs(s.axis[2]) > 0.9999) {
      const c = [s.o[0], s.o[1]]; const full = Math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-6;
      // direction from the turning of the segments
      let turn = 0; for (const q of g.segs) turn += (q.a[0] - c[0]) * (q.b[1] - c[1]) - (q.a[1] - c[1]) * (q.b[0] - c[0]);
      const rr = s.r; const snap = (p) => { const d = Math.hypot(p[0] - c[0], p[1] - c[1]) || 1; return [c[0] + (p[0] - c[0]) * rr / d, c[1] + (p[1] - c[1]) * rr / d]; };
      if (full) { const pa = snap(a); const opp = [2 * c[0] - pa[0], 2 * c[1] - pa[1]]; els.push({ type: 'arc', a: pa, b: opp, c, r: rr, cw: turn < 0 }, { type: 'arc', a: opp, b: pa, c, r: rr, cw: turn < 0 }); }
      else els.push({ type: 'arc', a: snap(a), b: snap(b), c, r: rr, cw: turn < 0 });
    } else if (s.kind === 'plane') els.push({ type: 'line', a, b });
    else for (const q of g.segs) els.push({ type: 'line', a: q.a, b: q.b });
  }
  // close tiny gaps between consecutive elements
  for (let i = 0; i < els.length; i++) { const e = els[i], n = els[(i + 1) % els.length]; const m2 = [(e.b[0] + n.a[0]) / 2, (e.b[1] + n.a[1]) / 2]; if (Math.hypot(e.b[0] - n.a[0], e.b[1] - n.a[1]) < 1e-3) { e.b = m2; n.a = m2; } }
  return els.filter((e) => Math.hypot(e.a[0] - e.b[0], e.a[1] - e.b[1]) > 1e-6 || e.type === 'arc');
}

// ---------------------------------------------------------------- turned parts
export function turnFeatures(model0, cls) {
  // axis -> Z; the free end (smaller diameter end) at Z0, the part toward -Z
  let R = rotTo(cls.axis); let m = transformModel(model0, R, mul(app(R, cls.origin), -1));
  const radAt = (zz) => { let r = 0; for (const f of m.faces) { if (f.surf.kind !== 'cylinder') continue; const zs = f.loops.flatMap((l) => l.pts.map((p) => p[2])); if (zz >= Math.min(...zs) - 1e-6 && zz <= Math.max(...zs) + 1e-6 && f.sameSense) r = Math.max(r, f.surf.r); } return r; };
  if (radAt(m.bbox.max[2] - 1e-3) > radAt(m.bbox.min[2] + 1e-3) + 1e-6) { R = rotTo(mul(cls.axis, -1)); m = transformModel(model0, R, mul(app(R, cls.origin), -1)); }
  m = transformModel(m, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, -m.bbox.max[2]]);
  const L = -m.bbox.min[2]; const notes = [];
  // outside profile: convex cylinders and cones, from the face toward the chuck
  const segs = [];
  for (const f of m.faces) {
    const s = f.surf; if ((s.kind !== 'cylinder' && s.kind !== 'cone') || Math.abs(Math.abs(s.axis[2]) - 1) > 1e-4) continue;
    const zs = f.loops.flatMap((l) => l.pts.map((p) => p[2])); const rs = f.loops.flatMap((l) => l.pts.map((p) => Math.hypot(p[0], p[1])));
    const z0 = Math.max(...zs), z1 = Math.min(...zs);
    const rAt = (zz) => { const ps = f.loops.flatMap((l) => l.pts).filter((p) => Math.abs(p[2] - zz) < 1e-4); return ps.length ? Math.hypot(ps[0][0], ps[0][1]) : null; };
    const outside = f.sameSense; // outward normal away from the axis
    segs.push({ kind: s.kind, outside, z0, z1, r0: rAt(z0) ?? Math.max(...rs), r1: rAt(z1) ?? Math.max(...rs) });
  }
  const od = segs.filter((s) => s.outside).sort((a, b) => b.z0 - a.z0);
  const id = segs.filter((s) => !s.outside).sort((a, b) => b.z0 - a.z0);
  if (cls.extra) notes.push(`${cls.extra} face(s) off the turning axis (cross holes, flats or keyways): machine them on the mill after turning`);
  const maxD = 2 * Math.max(...od.map((s) => Math.max(s.r0, s.r1)), 0);
  return { frame: 'lathe', model: m, L, od, id, maxD, notes, tris: tessellate(m) };
}

// ---------------------------------------------------------------- entry point
export function analyseDesign(model, { prefer = null, spin = 0 } = {}) {
  const cls = classify(model);
  if (cls.kind === 'turned' && prefer !== 'mill') return { cls, ...turnFeatures(model, cls) };
  const up = cls.up ?? [0, 0, 1];
  const f = millFeatures(model, up, spin);
  const flat = f.levels.length === 2 && f.holes.every((h) => h.through) && !f.notes.some((n) => /sloped|bottom/.test(n));
  return { cls: { ...cls, kind: flat ? 'sheet' : 'prismatic' }, spin, analyseB: () => millFeatures(f.model, [0, 0, -1]), ...f }; // B: the part turned over about X
}
