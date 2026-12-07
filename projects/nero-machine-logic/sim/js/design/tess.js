// Nero Machine Logic - turn B-rep faces from the STEP reader into triangles (for the 3D view and for slicing).
// Planar faces: polygon with holes, ear clipping. Cylinders and cones: a (angle, height) grid over the face's range.
import { V3 } from './step.js';
import { ShapeUtils, Vector2 } from '../../vendor/three/three.module.js';
const { sub, add, mul, dot, cross, len, norm } = V3;

// ---- polygon triangulation (outer ring + holes) -> {pts, tris (index triples)}
const area2 = (p) => { let a = 0; for (let i = 0, j = p.length - 1; i < p.length; j = i++) a += (p[j][0] - p[i][0]) * (p[j][1] + p[i][1]); return a / 2; }; // >0 = CCW
export function triangulate(outer, holes = []) {
  const v = (r) => r.map((p) => new Vector2(p[0], p[1]));
  const hs = holes.filter((h) => h.length >= 3);
  const tris = ShapeUtils.triangulateShape(v(outer), hs.map(v));
  return { pts: [outer, ...hs].flat(), tris };
}

// ---- faces -> triangles: [{face, tris:[[p,p,p],...]}]
export function tessellate(model, { angTol = 0.15 } = {}) {
  const out = [];
  for (const f of model.faces) {
    const s = f.surf; const tris = [];
    if (s.kind === 'plane' || s.kind === 'freeform' || s.kind === 'torus' || s.kind === 'sphere') {
      // project to the face plane (best fit for curved faces we do not model exactly)
      const ax = s.ax ?? fitPlane(f.loops[0].pts);
      const to2 = (p) => { const d = sub(p, ax.o); return [dot(d, ax.x), dot(d, ax.y)]; };
      const rings = f.loops.map((l) => l.pts.map(to2)).filter((r) => r.length >= 3);
      if (!rings.length) continue;
      let oi = 0; for (let k = 1; k < rings.length; k++) if (Math.abs(area2(rings[k])) > Math.abs(area2(rings[oi]))) oi = k;
      const T = triangulate(rings[oi], rings.filter((_, k) => k !== oi));
      const back = (q) => add(ax.o, add(mul(ax.x, q[0]), mul(ax.y, q[1])));
      // face normal direction: plane normal flipped when sameSense is false
      const n = mul(ax.z ?? cross(ax.x, ax.y), f.sameSense ? 1 : -1);
      for (const t of T.tris) {
        const a = back(T.pts[t[0]]), b = back(T.pts[t[1]]), c = back(T.pts[t[2]]);
        tris.push(dot(cross(sub(b, a), sub(c, a)), n) >= 0 ? [a, b, c] : [a, c, b]);
      }
    } else if (s.kind === 'cylinder' || s.kind === 'cone') {
      const ax = s.ax; const all = f.loops.flatMap((l) => l.pts);
      const uv = all.map((p) => { const d = sub(p, ax.o); return [Math.atan2(dot(d, ax.y), dot(d, ax.x)), dot(d, ax.z)]; });
      const v0 = Math.min(...uv.map((q) => q[1])), v1 = Math.max(...uv.map((q) => q[1]));
      // angular range: unwrap around the largest gap
      const angs = uv.map((q) => q[0]).sort((a, b) => a - b); let gap = 0, gi = -1;
      for (let k = 0; k < angs.length; k++) { const g = (k + 1 < angs.length ? angs[k + 1] : angs[0] + 2 * Math.PI) - angs[k]; if (g > gap) { gap = g; gi = k; } }
      let u0, u1; if (gap < angTol * 2 || f.loops.some((l) => l.edges.some((e) => e.full))) { u0 = -Math.PI; u1 = Math.PI; } else { u0 = angs[(gi + 1) % angs.length]; u1 = u0 + (2 * Math.PI - gap); }
      const rad = (v) => (s.kind === 'cone' ? s.r + v * Math.tan(s.angle) : s.r);
      const nu = Math.max(2, Math.ceil((u1 - u0) / angTol)); const P = (u, v) => add(ax.o, add(mul(ax.z, v), add(mul(ax.x, rad(v) * Math.cos(u)), mul(ax.y, rad(v) * Math.sin(u)))));
      const outward = f.sameSense ? 1 : -1;
      for (let i = 0; i < nu; i++) {
        const ua = u0 + (u1 - u0) * i / nu, ub = u0 + (u1 - u0) * (i + 1) / nu;
        const a = P(ua, v0), b = P(ub, v0), c = P(ub, v1), d = P(ua, v1);
        const mid = mul(add(a, c), 0.5); const nr = sub(mid, add(ax.o, mul(ax.z, dot(sub(mid, ax.o), ax.z))));
        const t1 = [a, b, c], t2 = [a, c, d]; const fl = dot(cross(sub(b, a), sub(c, a)), nr) * outward < 0;
        tris.push(fl ? [a, c, b] : t1, fl ? [a, d, c] : t2);
      }
    }
    out.push({ face: f, tris });
  }
  return out;
}
function fitPlane(pts) {
  const o = pts.reduce((s, p) => add(s, p), [0, 0, 0]).map((v) => v / pts.length);
  let n = [0, 0, 0]; for (let i = 0; i < pts.length; i++) n = add(n, cross(sub(pts[i], o), sub(pts[(i + 1) % pts.length], o)));
  n = norm(len(n) > 1e-12 ? n : [0, 0, 1]); let x = Math.abs(n[2]) < 0.9 ? cross([0, 0, 1], n) : cross([0, 1, 0], n); x = norm(x);
  return { o, z: n, x, y: cross(n, x) };
}
