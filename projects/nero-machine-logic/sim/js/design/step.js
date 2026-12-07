// Nero Machine Logic - STEP (ISO 10303-21) reader for machined parts.
// Reads the B-rep exactly as our design tools write it (AP203/AP214: planes, cylinders, cones, lines, circles,
// B-spline and rational B-spline curves) and returns faces with their boundary loops as 3D polylines, plus
// the analytic surface of each face. Feature recognition works on this exact geometry (js/design/features.js).
// Our own code: no third-party CAD kernel.

export class StepError extends Error {}

// ---------------------------------------------------------------- tokenizer / parser
function parseArgs(s, i0) { // s[i0] === '(' ; returns [list, nextIndex]
  const out = []; let i = i0 + 1;
  const skipWs = () => { while (i < s.length && /\s/.test(s[i])) i++; };
  for (;;) {
    skipWs(); const c = s[i];
    if (c === ')') return [out, i + 1];
    if (c === ',') { i++; continue; }
    if (c === '(') { const [l, j] = parseArgs(s, i); out.push(l); i = j; continue; }
    if (c === "'") { let j = i + 1, str = ''; for (;;) { if (s[j] === "'" && s[j + 1] === "'") { str += "'"; j += 2; continue; } if (s[j] === "'") break; str += s[j++]; } out.push({ str }); i = j + 1; continue; }
    if (c === '#') { let j = i + 1; while (/\d/.test(s[j])) j++; out.push({ ref: +s.slice(i + 1, j) }); i = j; continue; }
    if (c === '.') { const j = s.indexOf('.', i + 1); out.push({ enum: s.slice(i + 1, j) }); i = j + 1; continue; }
    if (c === '$' || c === '*') { out.push(null); i++; continue; }
    if (/[-+\d]/.test(c)) { let j = i + 1; while (/[\d.eE+-]/.test(s[j])) j++; out.push(+s.slice(i, j)); i = j; continue; }
    if (/[A-Z_]/i.test(c)) { // typed parameter e.g. LENGTH_MEASURE(1.)
      let j = i; while (/[A-Z_0-9]/i.test(s[j])) j++; const name = s.slice(i, j); i = j; skipWs();
      if (s[i] === '(') { const [l, k] = parseArgs(s, i); out.push({ typed: name.toUpperCase(), args: l }); i = k; } else out.push({ enum: name });
      continue;
    }
    throw new StepError(`STEP parse error near "${s.slice(i, i + 30)}"`);
  }
}
export function parseStep(text) {
  const di = text.indexOf('DATA;'); if (di < 0) throw new StepError('not a STEP file (no DATA section)');
  const body = text.slice(di + 5, text.lastIndexOf('ENDSEC'));
  const ents = new Map();
  const re = /#(\d+)\s*=\s*/g; let m;
  // split on statement ends that are outside strings
  let i = 0; const L = body.length;
  while (i < L) {
    re.lastIndex = i; m = re.exec(body); if (!m) break;
    const id = +m[1]; let j = re.lastIndex;
    // find the end ';' outside strings
    let k = j, inStr = false; for (; k < L; k++) { const c = body[k]; if (c === "'") inStr = !inStr; else if (c === ';' && !inStr) break; }
    const st = body.slice(j, k).replace(/\s+/g, ' ').trim(); i = k + 1;
    if (st.startsWith('(')) { // complex entity: ( A(..) B(..) )
      const parts = {}; let p = 1;
      while (p < st.length) {
        while (p < st.length && /[\s)]/.test(st[p])) p++; if (p >= st.length) break;
        let q = p; while (/[A-Z_0-9]/i.test(st[q])) q++; const nm = st.slice(p, q).toUpperCase(); p = q; while (st[p] === ' ') p++;
        if (st[p] === '(') { const [a, nx] = parseArgs(st, p); parts[nm] = a; p = nx; } else p++;
      }
      ents.set(id, { id, type: 'COMPLEX', parts });
    } else {
      const pa = st.indexOf('('); const type = st.slice(0, pa).trim().toUpperCase();
      const [args] = parseArgs(st, pa); ents.set(id, { id, type, args });
    }
  }
  return ents;
}

// ---------------------------------------------------------------- geometry helpers
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a) => Math.hypot(a[0], a[1], a[2]), norm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
export const V3 = { sub, add, mul, dot, cross, len, norm };

export function readStepModel(text, { arcTol = 0.02 } = {}) {
  const E = parseStep(text);
  const get = (r) => { const e = E.get(r?.ref ?? r); if (!e) throw new StepError(`missing entity #${r?.ref ?? r}`); return e; };
  // units
  let scale = 1; const notes = [];
  if (/CONVERSION_BASED_UNIT\s*\(\s*'INCH'/i.test(text)) { scale = 25.4; notes.push('file units: inch (converted to mm)'); }
  else if (/SI_UNIT\s*\(\s*\$\s*,\s*\.METRE\./i.test(text) && !/SI_UNIT\s*\(\s*\.MILLI\.\s*,\s*\.METRE\./i.test(text)) { scale = 1000; notes.push('file units: metre (converted to mm)'); }
  const point = (r) => { const e = get(r); return e.args[1].map((v) => v * scale); };
  const dir = (r) => norm(get(r).args[1]);
  const axis2 = (r) => { const a = get(r).args; const o = point(a[1]); const z = a[2] ? dir(a[2]) : [0, 0, 1]; let x = a[3] ? dir(a[3]) : (Math.abs(z[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0]); x = norm(sub(x, mul(z, dot(x, z)))); return { o, z, x, y: cross(z, x) }; };
  // ---- curves -> polyline between two points
  const nurbs = (deg, ctrl, knots, w) => (t) => {
    const n = ctrl.length - 1; let k = deg; while (k < n && knots[k + 1] <= t) k++;
    const d = []; for (let j = 0; j <= deg; j++) { const P = ctrl[k - deg + j], wt = w ? w[k - deg + j] : 1; d.push([P[0] * wt, P[1] * wt, P[2] * wt, wt]); }
    for (let r = 1; r <= deg; r++) for (let j = deg; j >= r; j--) { const i = k - deg + j; const den = knots[i + deg - r + 1] - knots[i]; const a = den ? (t - knots[i]) / den : 0; for (let c = 0; c < 4; c++) d[j][c] = (1 - a) * d[j - 1][c] + a * d[j][c]; }
    const q = d[deg]; return [q[0] / q[3], q[1] / q[3], q[2] / q[3]];
  };
  function bspline(e) {
    let deg, cps, mults, kn, w = null;
    if (e.type === 'COMPLEX') { const b = e.parts.B_SPLINE_CURVE, k = e.parts.B_SPLINE_CURVE_WITH_KNOTS; deg = b[0]; cps = b[1]; mults = k[0]; kn = k[1]; if (e.parts.RATIONAL_B_SPLINE_CURVE) w = e.parts.RATIONAL_B_SPLINE_CURVE[0]; }
    else { deg = e.args[1]; cps = e.args[2]; mults = e.args[6]; kn = e.args[7]; }
    const ctrl = cps.map(point); const knots = []; mults.forEach((m, i) => { for (let j = 0; j < m; j++) knots.push(kn[i]); });
    const f = nurbs(deg, ctrl, knots, w); return { f, t0: knots[deg], t1: knots[knots.length - deg - 1], ctrl };
  }
  function curveOf(r) {
    let e = get(r);
    if (e.type === 'SURFACE_CURVE' || e.type === 'SEAM_CURVE') e = get(e.args[1]);
    if (e.type === 'TRIMMED_CURVE') e = get(e.args[1]);
    if (e.type === 'LINE') return { kind: 'line' };
    if (e.type === 'CIRCLE') { const ax = axis2(e.args[1]); return { kind: 'circle', ax, r: e.args[2] * scale }; }
    if (e.type === 'ELLIPSE') { const ax = axis2(e.args[1]); return { kind: 'ellipse', ax, a: e.args[2] * scale, b: e.args[3] * scale }; }
    if (e.type === 'B_SPLINE_CURVE_WITH_KNOTS' || (e.type === 'COMPLEX' && e.parts.B_SPLINE_CURVE_WITH_KNOTS)) return { kind: 'bspline', ...bspline(e) };
    return { kind: 'unknown', type: e.type };
  }
  const circPts = (ax, r, p0, p1, sense, full) => {
    const ang = (p) => { const d = sub(p, ax.o); return Math.atan2(dot(d, ax.y), dot(d, ax.x)); };
    let a0 = ang(p0), a1 = ang(p1); let sweep = a1 - a0;
    if (sense) { while (sweep <= 1e-9) sweep += 2 * Math.PI; } else { while (sweep >= -1e-9) sweep -= 2 * Math.PI; }
    if (full) sweep = sense ? 2 * Math.PI : -2 * Math.PI;
    const n = Math.max(4, Math.ceil(Math.abs(sweep) / (2 * Math.acos(Math.max(-1, 1 - arcTol / Math.max(r, arcTol))))));
    const out = []; for (let k = 0; k <= n; k++) { const a = a0 + sweep * k / n; out.push(add(ax.o, add(mul(ax.x, r * Math.cos(a)), mul(ax.y, r * Math.sin(a))))); }
    out[0] = p0; out[n] = full ? p0 : p1; return { pts: out, sweep };
  };
  const nearest = (bs, p) => { // parameter of the point on a spline closest to p (coarse + refine)
    let best = bs.t0, bd = Infinity; const N = 200;
    for (let k = 0; k <= N; k++) { const t = bs.t0 + (bs.t1 - bs.t0) * k / N; const d = len(sub(bs.f(Math.min(t, bs.t1 - 1e-12)), p)); if (d < bd) { bd = d; best = t; } }
    return best;
  };
  const edgeCache = new Map();
  function edgePolyline(ecRef) { // in the EDGE_CURVE's own direction
    const key = ecRef.ref; if (edgeCache.has(key)) return edgeCache.get(key);
    const ec = get(ecRef); const v0 = point(get(ec.args[1]).args[1]), v1 = point(get(ec.args[2]).args[1]); const same = ec.args[4]?.enum !== 'F';
    const cv = curveOf(ec.args[3]); let res;
    const closed = len(sub(v0, v1)) < 1e-7;
    if (cv.kind === 'line') res = { pts: [v0, v1], kind: 'line' };
    else if (cv.kind === 'circle') { const c = circPts(cv.ax, cv.r, v0, v1, same, closed); res = { pts: c.pts, kind: 'arc', c: cv.ax.o, r: cv.r, n: cv.ax.z, sweep: c.sweep, full: closed }; }
    else if (cv.kind === 'bspline') {
      let ta = nearest(cv, v0), tb = nearest(cv, v1); if (closed) { ta = cv.t0; tb = cv.t1; }
      if (!same) [ta, tb] = [tb, ta];
      const N = Math.max(8, cv.ctrl.length * 6); const pts = []; for (let k = 0; k <= N; k++) { const t = ta + (tb - ta) * k / N; pts.push(cv.f(Math.min(Math.max(t, cv.t0), cv.t1 - 1e-12))); }
      pts[0] = v0; pts[N] = v1; res = { pts, kind: 'spline' };
      // a spline that is exactly a circle arc (rational, how some writers store circles): recognise it
      const circ = fitCircle3(pts); if (circ) Object.assign(res, { kind: 'arc', c: circ.c, r: circ.r, n: circ.n, full: closed, sweep: circ.sweep });
    } else if (cv.kind === 'ellipse') { res = { pts: [v0, v1], kind: 'unknown' }; notes.push('ellipse edges approximated by straight lines'); }
    else { res = { pts: [v0, v1], kind: 'unknown' }; notes.push(`curve ${cv.type} approximated by a straight line`); }
    edgeCache.set(key, res); return res;
  }
  // ---- surfaces
  function surfaceOf(r) {
    const e = get(r);
    if (e.type === 'PLANE') { const ax = axis2(e.args[1]); return { kind: 'plane', o: ax.o, n: ax.z, ax }; }
    if (e.type === 'CYLINDRICAL_SURFACE') { const ax = axis2(e.args[1]); return { kind: 'cylinder', o: ax.o, axis: ax.z, r: e.args[2] * scale, ax }; }
    if (e.type === 'CONICAL_SURFACE') { const ax = axis2(e.args[1]); return { kind: 'cone', o: ax.o, axis: ax.z, r: e.args[2] * scale, angle: e.args[3], ax }; }
    if (e.type === 'TOROIDAL_SURFACE') { const ax = axis2(e.args[1]); return { kind: 'torus', o: ax.o, axis: ax.z, R: e.args[2] * scale, r: e.args[3] * scale, ax }; }
    if (e.type === 'SPHERICAL_SURFACE') { const ax = axis2(e.args[1]); return { kind: 'sphere', o: ax.o, r: e.args[2] * scale, ax }; }
    return { kind: 'freeform', type: e.type === 'COMPLEX' ? Object.keys(e.parts).join('+') : e.type };
  }
  // ---- faces
  const faces = [];
  for (const e of E.values()) {
    if (e.type !== 'ADVANCED_FACE' && e.type !== 'FACE_SURFACE') continue;
    const surf = surfaceOf(e.args[2]); const sameSense = e.args[3]?.enum !== 'F';
    const loops = [];
    for (const bRef of e.args[1]) {
      const fb = get(bRef); const outerFlag = fb.type === 'FACE_OUTER_BOUND'; const orient = fb.args[2]?.enum !== 'F';
      const loop = get(fb.args[1]); if (loop.type === 'VERTEX_LOOP') continue;
      const pts = []; const edges = [];
      const oes = loop.args[1].map(get); const seq = orient ? oes : oes.slice().reverse();
      for (const oe of seq) {
        const fwd = (oe.args[4]?.enum !== 'F') === orient; const pl = edgePolyline(oe.args[3]);
        const p = fwd ? pl.pts : pl.pts.slice().reverse();
        edges.push({ ...pl, pts: p, fwd, id: oe.args[3].ref });
        for (let k = pts.length ? 1 : 0; k < p.length; k++) pts.push(p[k]);
      }
      if (pts.length > 1 && len(sub(pts[0], pts[pts.length - 1])) < 1e-6) pts.pop();
      loops.push({ pts, edges, outer: outerFlag });
    }
    faces.push({ id: e.id, surf, sameSense, loops });
  }
  if (!faces.length) throw new StepError('no solid faces found in the STEP file (is it a drawing or an empty assembly?)');
  const all = faces.flatMap((f) => f.loops.flatMap((l) => l.pts));
  const bbox = { min: [0, 1, 2].map((k) => Math.min(...all.map((p) => p[k]))), max: [0, 1, 2].map((k) => Math.max(...all.map((p) => p[k]))) };
  const name = [...E.values()].find((e) => e.type === 'PRODUCT')?.args[0]?.str ?? '';
  const solids = [...E.values()].filter((e) => e.type === 'MANIFOLD_SOLID_BREP').length;
  if (solids > 1) notes.push(`${solids} solids in the file: features are read from all of them together`);
  if ([...E.values()].some((e) => e.type === 'ITEM_DEFINED_TRANSFORMATION')) notes.push('assembly placements are not applied: open single parts for machining');
  return { faces, bbox, name, notes: [...new Set(notes)], solids, units_scale: scale };
}

// circle through a polyline (all points on one circle within tolerance), for splines that are arcs
export function fitCircle3(pts, tol = 1e-3) {
  if (pts.length < 3) return null;
  const a = pts[0], b = pts[Math.floor(pts.length / 2)], c = pts[pts.length - 1 - (len(sub(pts[0], pts[pts.length - 1])) < 1e-7 ? Math.floor(pts.length / 4) : 0)];
  const ab = sub(b, a), ac = sub(c, a); const n0 = cross(ab, ac); const nl = len(n0); if (nl < 1e-9) return null;
  const n = mul(n0, 1 / nl);
  const t = add(mul(cross(n0, ab), dot(ac, ac)), mul(cross(ac, n0), dot(ab, ab)));
  const ctr = add(a, mul(t, 1 / (2 * nl * nl))); const r = len(sub(a, ctr));
  for (const p of pts) { if (Math.abs(len(sub(p, ctr)) - r) > tol * Math.max(1, r)) return null; if (Math.abs(dot(sub(p, ctr), n)) > tol * Math.max(1, r)) return null; }
  // signed sweep about n
  const x = norm(sub(a, ctr)), y = cross(n, x); let sw = 0, prev = 0;
  for (const p of pts) { const d = sub(p, ctr); const ang = Math.atan2(dot(d, y), dot(d, x)); let da = ang - prev; while (da > Math.PI) da -= 2 * Math.PI; while (da < -Math.PI) da += 2 * Math.PI; sw += da; prev = ang; }
  return { c: ctr, r, n, sweep: sw };
}
