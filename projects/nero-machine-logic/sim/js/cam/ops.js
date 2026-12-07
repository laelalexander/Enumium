// NERO CAM - operations. A job is stock + an ordered list of operations; each operation writes its own
// section of one program through the Emitter (post.js). Every operation is defined by its fields (which
// drive the forms in the console) and a generator. Geometry is in mm, work coordinates of the job's WCS.
//
// Mill and router: Face, Profile, Pocket (rectangle, circle), Drill/Tap, Thread mill, Engrave, Slot,
//                  DXF profile, DXF drill.
// Lathe:           Face, Turn OD, Bore ID, Chamfer/Radius, Groove, Part off, Drill, Thread.
// Plasma:          Cut shape, Cut DXF.

import { Emitter, fmt } from './post.js';
import { offsetChain, tanStart, tanEnd, V2, sweep, dist, reverseChain, chainArea } from '../core/comp.js';
import { textStrokes } from '../core/font.js';
import { parseDxf, circleChain, pointInChain, orient } from './dxf.js';
import { millFeeds, latheFeeds, plasmaCut, MATERIALS, fluidFor } from './feeds.js';
import { makeRegion, safeIntervals, pathClear, chainPoints } from './area.js';

export class CamError extends Error {}
const need = (cond, msg) => { if (!cond) throw new CamError(msg); };
const { add, mul, left, norm, sub } = V2;

// ---------------------------------------------------------------- shapes (closed chains, CCW, start mid bottom)
export function rectChain(cx, cy, w, h, r = 0) {
  r = Math.max(0, Math.min(r, w / 2 - 1e-6, h / 2 - 1e-6));
  const x0 = cx - w / 2, x1 = cx + w / 2, y0 = cy - h / 2, y1 = cy + h / 2; const els = [];
  const L = (a, b) => { if (dist(a, b) > 1e-9) els.push({ type: 'line', a, b }); };
  const A = (a, b, c) => { if (r > 1e-9) els.push({ type: 'arc', a, b, c, r, cw: false }); };
  L([cx, y0], [x1 - r, y0]); A([x1 - r, y0], [x1, y0 + r], [x1 - r, y0 + r]);
  L([x1, y0 + r], [x1, y1 - r]); A([x1, y1 - r], [x1 - r, y1], [x1 - r, y1 - r]);
  L([x1 - r, y1], [x0 + r, y1]); A([x0 + r, y1], [x0, y1 - r], [x0 + r, y1 - r]);
  L([x0, y1 - r], [x0, y0 + r]); A([x0, y0 + r], [x0 + r, y0], [x0 + r, y0 + r]);
  L([x0 + r, y0], [cx, y0]);
  return els;
}
export const circleShape = (cx, cy, d) => circleChain([cx, cy], d / 2, -Math.PI / 2);

// Split a chain into pieces at given arc-length positions (for tabs)
function chainLength(els) { return els.reduce((s, e) => s + (e.type === 'line' ? dist(e.a, e.b) : Math.abs(sweep(e)) * e.r), 0); }
function pointAt(e, t) { // t in 0..1 along element
  if (e.type === 'line') return [e.a[0] + (e.b[0] - e.a[0]) * t, e.a[1] + (e.b[1] - e.a[1]) * t];
  const s = sweep(e); const t0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]) + s * t; return [e.c[0] + e.r * Math.cos(t0), e.c[1] + e.r * Math.sin(t0)];
}
function splitChain(els, cuts) { // returns [{els, idx}] pieces between successive cut positions
  const pieces = [[]]; let pos = 0; const cs = cuts.slice().sort((a, b) => a - b); let ci = 0;
  for (const e of els) {
    const L = e.type === 'line' ? dist(e.a, e.b) : Math.abs(sweep(e)) * e.r; let start = 0; let cur = e;
    while (ci < cs.length && cs[ci] < pos + L - 1e-9) {
      const t = (cs[ci] - pos) / L; const tl = (t - start) / (1 - start); const p = pointAt(cur, tl);
      const first = { ...cur, b: p }, rest = { ...cur, a: p };
      if (dist(first.a, first.b) > 1e-7 || cur.type === 'arc') pieces[pieces.length - 1].push(first);
      pieces.push([]); cur = rest; start = t; ci++;
    }
    pieces[pieces.length - 1].push(cur); pos += L;
  }
  return pieces;
}

// ---------------------------------------------------------------- helpers shared by mill operations
function depths(zTop, zBot, doc) {
  need(zBot < zTop, 'the final depth must be below the top'); need(doc > 0, 'the depth of cut must be more than 0');
  const n = Math.ceil((zTop - zBot) / doc - 1e-9); const out = []; for (let k = 1; k <= n; k++) out.push(zTop - (zTop - zBot) * k / n); return out;
}
function toolOf(ctx, n) { const t = ctx.tools[n]; need(t && (t.diameter > 0 || ctx.machine.family === 'lathe'), `tool T${n} is not in the tool table (or has no diameter)`); return t; }
function autoFeeds(p, ctx, tool, woc, doc) {
  const f = millFeeds(ctx.machine, ctx.material, tool, { woc, doc });
  return { rpm: p.rpm || f.rpm, feed: p.feed || f.feed, plunge: p.plunge || f.plunge, info: f };
}
function leadArc(path, side, lr) { // tangent arc lead-in/out on the side away from the material
  const S = path[0].a; const t = tanStart(path[0]); const n = mul(left(t), side); const C = add(S, mul(n, lr)); const A = sub(C, mul(t, lr));
  const last = path[path.length - 1]; const E = last.b; const te = tanEnd(last); const n2 = mul(left(te), side); const C2 = add(E, mul(n2, lr)); const B = add(C2, mul(te, lr));
  return { A, inArc: { type: 'arc', a: A, b: S, c: C, r: lr, cw: side < 0 }, outArc: { type: 'arc', a: E, b: B, c: C2, r: lr, cw: side < 0 }, B };
}

// ---------------------------------------------------------------- mill / router operations
function opFace(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const R = t.diameter / 2; const s = Math.max(0.05, Math.min(0.9, p.stepover / 100)) * t.diameter;
  const ff = autoFeeds(p, ctx, t, s, p.doc);
  E.toolChange(p.tool, t.description, ff.rpm);
  const x0 = Math.min(p.x0, p.x1), x1 = Math.max(p.x0, p.x1), y0 = Math.min(p.y0, p.y1), y1 = Math.max(p.y0, p.y1);
  const n = Math.max(1, Math.ceil((y1 - y0) / s - 1e-9)); const xa = x0 - R - 2, xb = x1 + R + 2;
  E.rapid({ Z: p.z_clear }); E.rapid({ X: xa, Y: y1 + R - s });
  for (const z of depths(p.z_top, p.z_end, p.doc)) {
    E.rapid({ X: xa, Y: y1 + R - s }); E.rapid({ Z: z + 1 }); E.feed({ Z: z }, ff.plunge);
    for (let k = 0; k < n; k++) {
      const y = y1 + R - s * (k + 1); const toB = p.pattern === 'oneway' || k % 2 === 0;
      if (k > 0) { if (p.pattern === 'oneway') { E.rapid({ Z: z + 1 }); E.rapid({ X: xa, Y: y }); E.feed({ Z: z }, ff.plunge); } else E.feed({ Y: y }, ff.feed); }
      E.feed({ X: toB ? xb : xa }, ff.feed);
    }
    E.rapid({ Z: p.z_clear });
  }
  return ff;
}

function profileChain(p, ctx) {
  if (p.shape === 'circle') return circleShape(p.cx, p.cy, p.d);
  return rectChain(p.cx, p.cy, p.w, p.h, p.r);
}
function cutProfile(els, p, ctx, E, t, ff, { side = p.side, tabsOK = true } = {}) {
  const R = t.diameter / 2; const climb = p.direction !== 'conventional';
  let dir = side === 'outside' ? 'cw' : 'ccw'; if (!climb) dir = dir === 'cw' ? 'ccw' : 'cw';
  const chain = orient(els, dir); const sgn = side === 'on' ? 1 : (climb ? 1 : -1);
  const finish = side === 'on' ? 0 : Math.max(0, p.finish ?? 0);
  const passes = depths(p.z_top, p.z_bottom, p.doc);
  const off = (extra) => (side === 'on' ? chain : offsetChain(chain, sgn * (R + extra), true));
  const roughPath = off(finish); const finPath = off(0);
  const lr = p.lead_r > 0 ? p.lead_r : Math.max(R * 0.75, 1); const leadSide = side === 'on' ? 1 : sgn;
  const machineComp = p.comp === 'machine' && side !== 'on';
  const tabH = p.tab_h ?? 0, nTabs = tabsOK ? Math.round(p.tabs ?? 0) : 0, tabW = (p.tab_w ?? 6) + t.diameter;
  const tabTop = p.z_bottom + tabH;
  const run = (path, z, zFrom) => { // zFrom: deepest level already cut at the entry point (rapid only to 1 mm above it)
    const zSafe = Math.min(p.z_clear, Math.max(z, zFrom) + 1);
    if (machineComp) { // program the part contour and let the controller offset it (G41/G42)
      const S = chain[0].a; const n = mul(left(tanStart(chain[0])), sgn); const P0 = add(S, mul(n, 2 * R + 2));
      E.rapid({ X: P0[0], Y: P0[1] }); E.rapid({ Z: zSafe }); E.feed({ Z: z }, ff.plunge);
      E.raw(`${sgn > 0 ? 'G41' : 'G42'} D${p.tool}`); E.modal = {}; E.feed({ X: S[0], Y: S[1] }, ff.feed);
      E.chain(chain, z, ff.feed); const pe = chain[chain.length - 1].b; const nE = mul(left(tanEnd(chain[chain.length - 1])), sgn); const Pe = add(pe, mul(nE, 2 * R + 2));
      E.raw('G40'); E.modal = {}; E.feed({ X: Pe[0], Y: Pe[1] }, ff.feed); E.rapid({ Z: p.z_clear }); return;
    }
    const L = leadArc(path, leadSide, lr);
    E.rapid({ X: L.A[0], Y: L.A[1] }); E.rapid({ Z: zSafe }); E.feed({ Z: z }, ff.plunge);
    E.chain([L.inArc], z, ff.feed);
    if (nTabs > 0 && z < tabTop - 1e-6) {
      const len = chainLength(path); const cuts = []; for (let k = 0; k < nTabs; k++) { const c = len * (k + 0.5) / nTabs; cuts.push(c - tabW / 2, c + tabW / 2); }
      const pieces = splitChain(path, cuts);
      pieces.forEach((pc, i) => { const onTab = i % 2 === 1; if (onTab) { E.feed({ Z: tabTop }, ff.plunge); E.chain(pc, tabTop, ff.feed); E.feed({ Z: z }, ff.plunge); } else E.chain(pc, z, ff.feed); });
    } else E.chain(path, z, ff.feed);
    E.chain([L.outArc], z, ff.feed); E.rapid({ Z: p.z_clear });
  };
  let zPrev = p.z_top; for (const z of passes) { run(roughPath, z, zPrev); zPrev = z; }
  if (finish > 0) run(finPath, p.z_bottom, p.z_top);
  return { length_mm: chainLength(finPath) };
}
function opProfile(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const ff = autoFeeds(p, ctx, t, t.diameter * 0.5, p.doc);
  E.toolChange(p.tool, t.description, ff.rpm); E.rapid({ Z: p.z_clear });
  let els; try { els = profileChain(p, ctx); } catch (e) { throw new CamError(e.message); }
  try { cutProfile(els, p, ctx, E, t, ff); } catch (e) { throw new CamError(e.message); }
  return ff;
}

function helixDown(E, cx, cy, r, zFrom, zTo, feed, angleDeg = 3) {
  const perTurn = Math.max(0.2, 2 * Math.PI * r * Math.tan(angleDeg * Math.PI / 180)); const turns = Math.max(1, Math.ceil((zFrom - zTo) / perTurn));
  E.rapid({ X: cx + r, Y: cy }); E.feed({ Z: zFrom }, feed);
  for (let k = 1; k <= turns * 2; k++) { const z = zFrom - (zFrom - zTo) * k / (turns * 2); const ang = Math.PI * k; E.arc(false, { X: cx + r * Math.cos(ang), Y: cy + r * Math.sin(ang), Z: z }, { X: cx, Y: cy }, feed); }
  E.arc(false, { X: cx - r, Y: cy, Z: zTo }, { X: cx, Y: cy }, feed); E.arc(false, { X: cx + r, Y: cy, Z: zTo }, { X: cx, Y: cy }, feed);
}
function opPocket(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const R = t.diameter / 2; const step = Math.max(0.05, Math.min(0.8, p.stepover / 100)) * t.diameter;
  const fin = Math.max(0, p.finish ?? 0); const ff = autoFeeds(p, ctx, t, step, p.doc);
  E.toolChange(p.tool, t.description, ff.rpm); E.rapid({ Z: p.z_clear });
  const circ = p.shape === 'circle';
  const ax = circ ? p.d / 2 - R - fin : p.w / 2 - R - fin, ay = circ ? ax : p.h / 2 - R - fin;
  need(ax > 0 && ay > 0, `T${p.tool} (${t.diameter} mm) is too large for this pocket`);
  if (!circ && (p.r ?? 0) > 0 && p.r < R) ctx.warn(`pocket corner radius ${p.r} mm is smaller than the tool radius ${R} mm: corners are left at the tool radius`);
  const crc = circ ? 0 : Math.max((p.r ?? 0) - R - fin, 0);
  const K = Math.floor(Math.min(ax, ay) / step); // ring count beyond the centre
  const rings = (f) => { // from the inside out, all CCW (climb in a pocket)
    const out = [];
    for (let k = K; k >= 0; k--) {
      const hx = (circ ? p.d / 2 - R - f : p.w / 2 - R - f) - k * step, hy = (circ ? hx : p.h / 2 - R - f - k * step);
      if (hx <= 0.05 || hy <= 0.05) continue;
      out.push(circ ? circleShape(p.cx, p.cy, 2 * hx) : rectChain(p.cx, p.cy, 2 * hx, 2 * hy, Math.max(crc + (fin - f) - k * step, 0)));
    }
    return out;
  };
  const he = Math.min(0.3 * t.diameter, Math.min(ax, ay) - 0.05);
  let zPrev = p.z_top;
  for (const z of depths(p.z_top, p.z_bottom, p.doc)) {
    if (he > 0.25) helixDown(E, p.cx, p.cy, he, zPrev + 0.5, z, ff.plunge, p.ramp ?? 3);
    else { E.rapid({ X: p.cx, Y: p.cy }); E.feed({ Z: zPrev + 0.5 }, ff.plunge); E.feed({ Z: z }, ff.plunge * 0.5); ctx.warn('pocket too narrow for a helix: plunging (use a centre-cutting end mill)'); }
    for (const ring of rings(fin)) { E.feed({ X: ring[0].a[0], Y: ring[0].a[1] }, ff.feed); E.chain(ring, z, ff.feed); }
    E.rapid({ Z: p.z_clear }); zPrev = z;
  }
  if (fin > 0) { // finishing wall pass with arc lead-in from the inside
    const ring = circ ? circleShape(p.cx, p.cy, 2 * (p.d / 2 - R)) : rectChain(p.cx, p.cy, 2 * (p.w / 2 - R), 2 * (p.h / 2 - R), Math.max((p.r ?? 0) - R, 0));
    const lr = Math.min(R, Math.min(ax, ay) * 0.9); const L = leadArc(ring, 1, lr);
    E.rapid({ X: L.A[0], Y: L.A[1] }); E.rapid({ Z: p.z_bottom + 1 }); E.feed({ Z: p.z_bottom }, ff.plunge);
    E.chain([L.inArc, ...ring, L.outArc], p.z_bottom, ff.feed); E.rapid({ Z: p.z_clear });
  }
  return ff;
}

function patternPoints(p, ctx) {
  if (p.pattern === 'grid') { const pts = []; for (let j = 0; j < Math.max(1, p.ny); j++) for (let i = 0; i < Math.max(1, p.nx); i++) pts.push([p.x0 + i * p.dx, p.y0 + j * p.dy]); return pts; }
  if (p.pattern === 'circle') { const pts = []; for (let k = 0; k < Math.max(1, p.n); k++) { const a = (p.a0 + 360 * k / p.n) * Math.PI / 180; pts.push([p.cx + p.bc / 2 * Math.cos(a), p.cy + p.bc / 2 * Math.sin(a)]); } return pts; }
  if (p.pattern === 'dxf') { need(p.dxf, 'load a DXF file first'); const d = parseDxf(p.dxf); return d.circles.filter((c) => Math.abs(2 * c.r - p.hole_d) < 0.05 || !p.hole_d).map((c) => [c.c[0] + (p.dx0 ?? 0), c.c[1] + (p.dy0 ?? 0)]); }
  return String(p.points ?? '').split(/[;\n]/).map((s) => s.trim()).filter(Boolean).map((s) => s.split(/[ ,]+/).map(Number)).filter((q) => q.length >= 2 && q.every(Number.isFinite));
}
// order points to shorten the travel (nearest neighbour)
function orderPoints(pts) { if (pts.length < 3) return pts; const out = [pts[0]]; const left = pts.slice(1); while (left.length) { const l = out[out.length - 1]; let bi = 0, bd = Infinity; left.forEach((q, i) => { const d = dist(l, q); if (d < bd) { bd = d; bi = i; } }); out.push(left.splice(bi, 1)[0]); } return out; }
function opDrill(p, ctx, E) {
  const t = toolOf(ctx, p.tool); let pts = orderPoints(patternPoints(p, ctx)); need(pts.length, 'no hole positions');
  const tap = p.cycle === 'tap' || p.cycle === 'rigid';
  let rpm, feed;
  if (tap) { rpm = p.rpm || Math.min(600, millFeeds(ctx.machine, ctx.material, t).rpm * 0.25); rpm = Math.round(rpm / 10) * 10; feed = p.pitch * rpm; need(p.pitch > 0, 'tapping needs the thread pitch'); }
  else { const f = millFeeds(ctx.machine, ctx.material, { ...t, kind: 'drill' }); rpm = p.rpm || f.rpm; feed = p.feed || f.plunge; }
  E.toolChange(p.tool, t.description, rpm); E.rapid({ Z: p.z_clear });
  const tip = p.cycle !== 'tap' && p.cycle !== 'rigid' && p.add_tip ? 0.3 * t.diameter : 0; const zb = p.z_bottom - tip;
  E.rapid({ X: pts[0][0], Y: pts[0][1] });
  if (p.cycle === 'rigid' && ctx.machine.spindle?.rigid_tap) {
    for (const q of pts) { E.rapid({ X: q[0], Y: q[1] }); E.rapid({ Z: p.r_plane }); E.raw(`G33.1 Z${fmt(zb)} K${fmt(p.pitch)}`); E.pos.Z = p.r_plane; }
    E.rapid({ Z: p.z_clear }); return { rpm, feed };
  }
  if (p.cycle === 'rigid') ctx.warn('this machine is not set up for rigid tapping: posted as G84 for a tension/compression holder');
  const code = { drill: 'G81', dwell: 'G82', peck: 'G83', chipbreak: 'G73', tap: 'G84', rigid: 'G84', bore: 'G85' }[p.cycle] ?? 'G81';
  const extra = (code === 'G83' || code === 'G73') ? ` Q${fmt(p.peck || t.diameter)}` : code === 'G82' ? ` P${fmt(p.dwell || 0.3)}` : '';
  E.raw(`G99 ${code} X${fmt(pts[0][0])} Y${fmt(pts[0][1])} Z${fmt(zb)} R${fmt(p.r_plane)}${extra} F${fmt(feed, 1)}`);
  for (const q of pts.slice(1)) E.raw(`X${fmt(q[0])} Y${fmt(q[1])}`);
  E.raw('G80'); E.modal = {}; E.pos = { X: pts[pts.length - 1][0], Y: pts[pts.length - 1][1], Z: p.r_plane };
  E.rapid({ Z: p.z_clear });
  return { rpm, feed, holes: pts.length };
}

function opThreadMill(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const R = t.diameter / 2; const P = p.pitch; need(P > 0, 'pitch must be more than 0');
  const internal = p.kind !== 'external'; const hDepth = internal ? 0.5413 * P : 0.6134 * P;
  const rFinal = internal ? p.major / 2 - R : p.major / 2 - hDepth + R;
  need(!internal || rFinal > 0.2, `T${p.tool} is too large for a ${p.major} mm internal thread`);
  const f = millFeeds(ctx.machine, ctx.material, t, { woc: hDepth / Math.max(1, p.passes), doc: P }); const rpm = p.rpm || f.rpm; const feed = (p.feed || f.feed) * 0.6;
  E.toolChange(p.tool, t.description, rpm); E.rapid({ Z: p.z_clear });
  const nPass = Math.max(1, Math.round(p.passes)); const rh = p.hand !== 'left';
  for (let k = 1; k <= nPass; k++) {
    const frac = Math.sqrt(k / nPass);
    const rc = internal ? (p.major / 2 - hDepth - R) + hDepth * frac : (p.major / 2 + R) - hDepth * frac;
    const up = internal ? rh : !rh; const ccw = internal ? rh : !rh ? true : false; // internal RH climb: G3 upwards; external RH climb: G2 downwards
    const cwArc = internal ? !rh : rh;
    const z0 = up ? p.z_bottom : p.z_top + P / 2, z1 = up ? p.z_top + P / 2 : p.z_bottom;
    const turns = Math.ceil(Math.abs(z1 - z0) / P);
    const startR = internal ? 0 : rc + R + 2;
    E.rapid({ X: p.cx + (internal ? 0 : startR), Y: p.cy }); E.rapid({ Z: z0 + (up ? 1 : 0) }); E.feed({ Z: z0 }, f.plunge);
    // lead-in: straight radial approach (internal from the centre, external from outside)
    E.feed({ X: p.cx + rc, Y: p.cy }, feed / 2);
    for (let q = 1; q <= turns * 2; q++) { const z = z0 + (z1 - z0) * q / (turns * 2); const ang = (cwArc ? -1 : 1) * Math.PI * q; E.arc(cwArc, { X: p.cx + rc * Math.cos(ang), Y: p.cy + rc * Math.sin(ang), Z: z }, { X: p.cx, Y: p.cy }, feed); }
    E.feed({ X: p.cx + (internal ? 0 : startR), Y: p.cy }, feed); E.rapid({ Z: p.z_clear });
    void ccw;
  }
  return { rpm, feed };
}

function opEngrave(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const f = millFeeds(ctx.machine, ctx.material, { ...t, diameter: Math.max(1, t.diameter / 3) }); const rpm = p.rpm || f.rpm; const feed = p.feed || Math.round(f.feed * 0.5);
  E.toolChange(p.tool, t.description, rpm); E.rapid({ Z: p.z_clear });
  if (p.mode === 'serial') { // controller-side engraving with the serial number counter
    E.raw(`G47 (${String(p.text || '#').replace(/[()]/g, '')}) X${fmt(p.x)} Y${fmt(p.y)} Z${fmt(-Math.abs(p.depth))} R${fmt(p.retract)} Q${fmt(p.height)}${p.digits ? ' D' + p.digits : ''} F${fmt(feed, 1)}`);
    E.modal = {}; E.pos = {}; E.rapid({ Z: p.z_clear }); return { rpm, feed };
  }
  const { strokes, unknown } = textStrokes(p.text, { height: p.height, spacing: p.spacing ?? 1, angleDeg: p.angle ?? 0 });
  if (unknown.length) ctx.warn(`no engraving glyph for: ${unknown.join(' ')}`);
  const z = -Math.abs(p.depth);
  for (const s of strokes) {
    E.rapid({ X: p.x + s[0][0], Y: p.y + s[0][1] }); E.rapid({ Z: p.retract }); E.feed({ Z: z }, Math.round(feed / 2));
    for (let k = 1; k < s.length; k++) E.feed({ X: p.x + s[k][0], Y: p.y + s[k][1] }, feed);
    E.rapid({ Z: p.retract });
  }
  E.rapid({ Z: p.z_clear });
  return { rpm, feed };
}

function opSlot(p, ctx, E) { // straight slot from (x0,y0) to (x1,y1), tool width, ramped
  const t = toolOf(ctx, p.tool); const ff = autoFeeds(p, ctx, t, t.diameter, p.doc);
  E.toolChange(p.tool, t.description, ff.rpm); E.rapid({ Z: p.z_clear }); E.rapid({ X: p.x0, Y: p.y0 });
  let zPrev = p.z_top; let atStart = true;
  for (const z of depths(p.z_top, p.z_bottom, p.doc)) {
    E.feed({ Z: zPrev + 0.2 }, ff.plunge);
    const to = atStart ? [p.x1, p.y1] : [p.x0, p.y0];
    E.feed({ X: to[0], Y: to[1], Z: z }, ff.plunge); // ramp along the slot
    const back = atStart ? [p.x0, p.y0] : [p.x1, p.y1]; E.feed({ X: back[0], Y: back[1] }, ff.feed); E.feed({ X: to[0], Y: to[1] }, ff.feed);
    atStart = !atStart; zPrev = z;
  }
  E.rapid({ Z: p.z_clear }); return ff;
}

function opDxfProfile(p, ctx, E) {
  need(p.dxf, 'load a DXF file first');
  const d = parseDxf(p.dxf); const t = toolOf(ctx, p.tool); const ff = autoFeeds(p, ctx, t, t.diameter * 0.5, p.doc);
  E.toolChange(p.tool, t.description, ff.rpm); E.rapid({ Z: p.z_clear });
  const shift = (els) => els.map((e) => ({ ...e, a: [e.a[0] + p.dx0, e.a[1] + p.dy0], b: [e.b[0] + p.dx0, e.b[1] + p.dy0], ...(e.c ? { c: [e.c[0] + p.dx0, e.c[1] + p.dy0] } : {}) }));
  const chains = d.chains.map((c) => ({ ...c, els: shift(c.els) }));
  const closed = chains.filter((c) => c.closed); const open = chains.filter((c) => !c.closed);
  // holes (inside another closed contour) first, then the outer contours
  const isHole = (c) => closed.some((o) => o !== c && Math.abs(o.area) > Math.abs(c.area) && pointInChain(c.els[0].a, o.els));
  const holes = closed.filter(isHole), outers = closed.filter((c) => !isHole(c));
  const sideFor = (c) => (p.side === 'auto' ? (holes.includes(c) ? 'inside' : 'outside') : p.side);
  for (const c of [...holes, ...outers]) { try { cutProfile(c.els, { ...p, side: sideFor(c) }, ctx, E, t, ff, { tabsOK: !holes.includes(c) }); } catch (e) { ctx.warn(`DXF contour skipped: ${e.message}`); } }
  for (const c of open) { try { cutProfile(c.els, { ...p, side: 'on' }, ctx, E, t, ff, { tabsOK: false }); } catch (e) { ctx.warn(`open DXF path skipped: ${e.message}`); } }
  if (Object.keys(d.skipped).length) ctx.warn(`DXF entities not used: ${Object.entries(d.skipped).map(([k, v]) => `${v} ${k}`).join(', ')}`);
  return { ...ff, contours: closed.length, open: open.length };
}

// ---------------------------------------------------------------- lathe operations (X is diameter, Z0 at the part face)
function latheStart(p, ctx, E, finish = false) {
  const t = toolOf(ctx, p.tool); const lf = latheFeeds(ctx.machine, ctx.material, { finish, minDia: p.min_dia ?? 5 });
  const vc = p.vc || lf.vc, f = p.feed || lf.f; const maxR = Math.min(p.max_rpm || lf.maxRpm, Math.max(...ctx.machine.spindle.ranges.map((r) => r.max_rpm)));
  E.toolChange(p.tool, t.description, 0, { css: vc, maxRpm: maxR, coolant: p.coolant });
  return { t, vc, f, maxR };
}
function opLFace(p, ctx, E) {
  const { f } = latheStart(p, ctx, E); const xs = p.stock_dia + 2, xe = -Math.abs(p.over_center ?? 0.4);
  E.rapid({ X: xs, Z: p.z_start + 1 });
  for (const z of depths(p.z_start, p.z_end, p.doc)) { E.rapid({ X: xs, Z: z + 0 }); E.feed({ X: xe }, f); E.feed({ X: xe + 1, Z: z + 0.5 }, f); E.rapid({ X: xs }); }
  E.rapid({ Z: p.z_start + 2 });
  return { feed: f };
}
function turnPasses(p, ctx, E, inside) {
  const { t, f } = latheStart(p, ctx, E); const fin = Math.max(0, p.finish ?? 0.2);
  const d0 = p.stock_dia, d1 = p.final_dia; need(inside ? d1 > d0 : d1 < d0, inside ? 'the final bore must be larger than the start bore' : 'the final diameter must be smaller than the stock');
  const doc = p.doc; const target = inside ? d1 - 2 * fin : d1 + 2 * fin;
  const zs = p.z_start, ze = p.z_end; need(ze < zs, 'Z end must be toward the chuck (more negative than Z start)');
  const clear = inside ? -1 : 1;
  let d = d0;
  E.rapid({ X: d0 + clear * 2, Z: zs + 2 });
  while (inside ? d < target - 1e-6 : d > target + 1e-6) {
    d = inside ? Math.min(d + 2 * doc, target) : Math.max(d - 2 * doc, target);
    E.rapid({ X: d, Z: zs + 1 }); E.feed({ Z: ze }, f); E.feed({ X: d + clear * 1, Z: ze + 0.5 }, f); E.rapid({ Z: zs + 1 });
  }
  if (fin > 0) {
    const ff = p.feed_finish || latheFeeds(ctx.machine, ctx.material, { finish: true }).f;
    E.rapid({ X: d1, Z: zs + 1 }); E.feed({ Z: ze }, ff); E.feed({ X: d1 + clear * 1 }, ff); E.rapid({ Z: zs + 2 });
  }
  E.rapid({ X: Math.max(d0, d1) + 4 }); void t;
  return { feed: f };
}
const opTurn = (p, ctx, E) => turnPasses(p, ctx, E, false);
const opBore = (p, ctx, E) => turnPasses(p, ctx, E, true);
function opChamfer(p, ctx, E) { // OD corner at (dia, z): chamfer or radius, finished with nose radius compensation
  const { f } = latheStart(p, ctx, E, true); const c = p.size; const D = p.dia, Z = p.z;
  E.rapid({ X: D - 2 * c - 4, Z: Z + 3 });
  E.raw('G42'); E.modal = {};
  E.feed({ X: D - 2 * c - 2, Z: Z }, f); E.feed({ X: D - 2 * c }, f);
  if (p.kind === 'radius') E.arc(true, { X: D, Z: Z - c }, { X: D - 2 * c, Z: Z - c }, f, 18); // G2 in G18 = convex OD radius
  else E.feed({ X: D, Z: Z - c }, f);
  E.feed({ Z: Z - c - 1 }, f); E.raw('G40'); E.modal = {}; E.feed({ X: D + 3 }, f); E.rapid({ Z: Z + 3 });
  return { feed: f };
}
function opGroove(p, ctx, E, part = false) {
  const { t, f } = latheStart(p, ctx, E); const w = t.width ?? 2;
  const dTo = part ? -Math.abs(p.over_center ?? 0.5) : p.final_dia; const peck = p.peck || 1;
  const n = part ? 1 : Math.max(1, Math.ceil((p.width - 1e-6) / (w * 0.8)));
  for (let k = 0; k < n; k++) {
    const z = part ? p.z : p.z - Math.min(k * w * 0.8, Math.max(0, p.width - w));
    E.rapid({ X: p.stock_dia + 2, Z: z }); let d = p.stock_dia + 0.5;
    while (d > dTo + 1e-6) { const nd = Math.max(d - 2 * peck, dTo); E.feed({ X: nd }, f * 0.5); if (nd > dTo + 1e-6) E.rapid({ X: nd + 0.5 }); d = nd; }
    E.rapid({ X: p.stock_dia + 2 });
  }
  return { feed: f * 0.5 };
}
function opLDrill(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const f = millFeeds(ctx.machine, ctx.material, { diameter: t.dia ?? 10, kind: 'drill' });
  const rpm = Math.min(p.rpm || f.rpm, Math.max(...ctx.machine.spindle.ranges.map((r) => r.max_rpm)));
  E.toolChange(p.tool, t.description, rpm, { coolant: p.coolant });
  E.raw('G94'); E.modal = {}; const feed = p.feed || f.plunge;
  E.rapid({ X: 0, Z: p.z_start + 2 }); let z = p.z_start;
  while (z > p.z_end + 1e-6) { const nz = Math.max(z - (p.peck || 3), p.z_end); E.feed({ Z: nz }, feed); E.rapid({ Z: p.z_start + 1 }); if (nz > p.z_end + 1e-6) E.rapid({ Z: nz + 0.5 }); z = nz; }
  E.rapid({ Z: p.z_start + 5 }); E.raw('G95'); E.modal = {};
  return { rpm, feed };
}
function opLThread(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const P = p.pitch; need(P > 0, 'pitch must be more than 0');
  const rpm = p.rpm || Math.min(400, Math.max(...ctx.machine.spindle.ranges.map((r) => r.min_rpm)) * 2);
  E.toolChange(p.tool, t.description, rpm, { coolant: p.coolant });
  const internal = p.kind === 'internal'; const depth = (internal ? 0.5413 : 0.6134) * P; // radial
  const drive = internal ? p.major - 2 * depth - 1 : p.major + 1; // diameter of the drive line
  E.rapid({ X: drive, Z: p.z_start });
  const I = internal ? 0.5 + 0 : -0.5; // peak offset from the drive line, radius (drive line 0.5 mm clear of the peak)
  E.raw(`G76 P${fmt(P)} Z${fmt(p.z_end)} I${fmt(I)} J${fmt(p.first_cut || 0.1)} K${fmt(depth)} R${fmt(p.degression || 1.5)} Q${fmt(29.5)} H${Math.round(p.spring ?? 1)}`);
  E.modal = {}; E.rapid({ X: drive + (internal ? -2 : 2) }); E.rapid({ Z: p.z_start + 3 });
  return { rpm };
}

// ---------------------------------------------------------------- plasma
function plasmaContours(els, p, ctx, E, side) {
  const cut = plasmaCut(ctx.material, p.thickness); const kerf = p.kerf || (ctx.tools[1]?.kerf ?? cut.kerf); const feed = p.feed || cut.feed;
  const dir = side === 'outside' ? 'cw' : 'ccw'; const chain = orient(els, dir); const path = offsetChain(chain, kerf / 2, true);
  const lr = Math.max(p.lead ?? 4, kerf * 2); const L = leadArc(path, 1, lr);
  E.rapid({ X: L.A[0], Y: L.A[1] }); E.rapid({ Z: p.pierce_h || cut.pierce_h }); E.raw('M3'); E.raw(`G4 P${fmt(p.delay ?? cut.delay)}`); E.modal = {};
  E.feed({ Z: p.cut_h || cut.cut_h }, feed); E.chain([L.inArc, ...path, L.outArc], p.cut_h || cut.cut_h, feed); E.raw('M5'); E.modal = {}; E.rapid({ Z: p.z_clear });
  return { feed, kerf };
}
function opPlasmaShape(p, ctx, E) {
  E.toolChange(1); E.rapid({ Z: p.z_clear }); let r;
  if (p.hole_d > 0) r = plasmaContours(circleShape(p.cx, p.cy, p.hole_d), p, ctx, E, 'inside');
  r = plasmaContours(p.shape === 'circle' ? circleShape(p.cx, p.cy, p.d) : rectChain(p.cx, p.cy, p.w, p.h, p.r), p, ctx, E, 'outside');
  return r;
}
function opPlasmaDxf(p, ctx, E) {
  need(p.dxf || p.chains, 'load a DXF file first'); E.toolChange(1); E.rapid({ Z: p.z_clear });
  const d = p.chains ? { chains: p.chains.map((c) => ({ ...c, closed: true, area: chainArea(c.els) })) } : parseDxf(p.dxf); const shift = (els) => els.map((e) => ({ ...e, a: [e.a[0] + p.dx0, e.a[1] + p.dy0], b: [e.b[0] + p.dx0, e.b[1] + p.dy0], ...(e.c ? { c: [e.c[0] + p.dx0, e.c[1] + p.dy0] } : {}) }));
  const closed = d.chains.filter((c) => c.closed).map((c) => ({ ...c, els: shift(c.els) }));
  const isHole = (c) => closed.some((o) => o !== c && Math.abs(o.area) > Math.abs(c.area) && pointInChain(c.els[0].a, o.els));
  const holes = closed.filter(isHole), outers = closed.filter((c) => !isHole(c)); let r = {};
  for (const c of holes) r = plasmaContours(c.els, p, ctx, E, 'inside');
  for (const c of outers) r = plasmaContours(c.els, p, ctx, E, 'outside');
  if (d.chains.some((c) => !c.closed)) ctx.warn('open DXF paths are not cut on the plasma (close them in the drawing)');
  return { ...r, contours: closed.length };
}


// ---------------------------------------------------------------- from a design (js/design/plan.js fills the data)
// Part 2.5D: for each depth band, raster-clear everything the tool can reach without coming closer than
// tool radius + finish stock to the part's section, then rough and finish the walls of every loop the tool fits.
// p.stock = [x0, y0, x1, y1]; p.bands = [{z_top, z_bottom, loops:[{els, hole}]}]; p.skip = holes left to drilling.
function rampAlong(E, y, xa, xb, zFrom, zTo, feed, angleDeg = 3) {
  const L = Math.min(Math.abs(xb - xa), 40); if (L < 3) { E.feed({ Z: zTo }, feed * 0.5); return; } // too short to ramp: plunge (centre-cutting end mill)
  const dz = L * Math.tan(angleDeg * Math.PI / 180);
  let z = zFrom, at = xa, dir = Math.sign(xb - xa) || 1;
  while (z > zTo + 1e-9) { z = Math.max(zTo, z - dz); const to = at === xa ? xa + dir * L : xa; E.feed({ X: to, Y: y, Z: z }, feed); at = to; }
  if (at !== xa) E.feed({ X: xa, Y: y }, feed);
}
// a wall pass around one loop that keeps clear of the material (rough at D, finish at R), with a lead-in/out arc
// that fits: returns the lead radius, or 0 when the tool cannot go round this loop
function safeWall(Rg, els, side, R, D) {
  try {
    const ch = orient(els, side === 'outside' ? 'cw' : 'ccw'); const rough = offsetChain(ch, D, true), fpath = offsetChain(ch, R, true);
    const sound = (path) => path.every((e) => e.type !== 'arc' || (Math.abs(dist(e.a, e.c) - e.r) < 1e-3 && Math.abs(dist(e.b, e.c) - e.r) < 1e-3)); // offset of tiny elements can give a broken arc
    if (!sound(rough) || !sound(fpath)) return 0;
    if (!pathClear(Rg, chainPoints(rough, 0.005), D - 0.04) || !pathClear(Rg, chainPoints(fpath, 0.005), R - 0.04)) return 0;
    for (const lr of [Math.max(R * 0.75, 1), R * 0.4, R * 0.15]) { const a = leadArc(rough, 1, lr), b = leadArc(fpath, 1, lr); if (pathClear(Rg, chainPoints([a.inArc, a.outArc], 0.005), D - 0.04) && pathClear(Rg, chainPoints([b.inArc, b.outArc], 0.005), R - 0.04)) return lr; }
  } catch { /* offset collapses: tool too large */ }
  return 0;
}
function opPart25d(p, ctx, E) {
  const t = toolOf(ctx, p.tool); const R = t.diameter / 2; const fin = Math.max(0, p.finish ?? 0.2);
  const s = Math.max(0.1, Math.min(0.8, (p.stepover ?? 45) / 100)) * t.diameter; const ff = autoFeeds(p, ctx, t, s, p.doc);
  need(Array.isArray(p.bands) && p.bands.length, 'no depth bands (open a design first)'); need(Array.isArray(p.stock) && p.stock.length === 4, 'no stock outline');
  E.toolChange(p.tool, t.description, ff.rpm); E.rapid({ Z: p.z_clear });
  const [sx0, sy0, sx1, sy1] = p.stock; const zr = p.z_retract ?? 2;
  const nY = Math.max(1, Math.ceil((sy1 - sy0) / s - 1e-9)); const ys = []; for (let k = 0; k <= nY; k++) ys.push(sy0 + (sy1 - sy0) * k / nY);
  const xa = sx0 - 0.25 * R, xb = sx1 + 0.25 * R; const D = R + fin;
  let skipped = 0, segsCut = 0, walls = 0;
  const skipLoop = (l) => { // a drilled hole: one full circle matching a hole in p.skip
    if (!l.hole || !(p.skip ?? []).length) return false; const arcs = l.els.filter((e) => e.type === 'arc'); if (arcs.length !== l.els.length) return false;
    const c = arcs[0].c, r = arcs[0].r; return (p.skip ?? []).some((h) => Math.hypot(h.x - c[0], h.y - c[1]) < 0.01 && Math.abs(h.d / 2 - r) < 0.01);
  };
  const above = []; // the tool comes from above: material in any band above also has to be kept clear
  for (const band of p.bands) {
    const loops = band.loops ?? []; above.push(makeRegion(loops)); const Rg = above.slice();
    // raster segments (the same Y lines at every depth, so each pass only sits on ground the pass above cleared)
    const segs = []; ys.forEach((y, i) => { for (const q of safeIntervals(Rg, y, D, xa, xb)) segs.push({ y, i, a: q[0], b: q[1] }); });
    const passes = depths(band.z_top, band.z_bottom, p.doc); let zPrev = band.z_top;
    for (const z of passes) {
      const left = segs.slice(); let cur = null;
      while (left.length) {
        // nearest end of any segment; feed straight to it when the link stays clear of the part, else lift
        let bi = 0, bRev = false, bd = Infinity;
        left.forEach((g, k) => { for (const rev of [false, true]) { const st = [rev ? g.b : g.a, g.y]; const d = cur ? Math.hypot(st[0] - cur[0], st[1] - cur[1]) : Math.abs(st[0] - xa) + Math.abs(st[1] - sy0); if (d < bd) { bd = d; bi = k; bRev = rev; } } });
        const g = left.splice(bi, 1)[0]; const x0 = bRev ? g.b : g.a, x1 = bRev ? g.a : g.b;
        const linkOK = cur && bd <= 2 * s + 1e-6 && pathClear(Rg, [cur, [x0, g.y]], D);
        if (linkOK) E.feed({ X: x0, Y: g.y }, ff.feed);
        else { E.rapid({ Z: Math.max(zr, zPrev + 1) }); E.rapid({ X: x0, Y: g.y }); E.rapid({ Z: zPrev + 0.5 }); rampAlong(E, g.y, x0, x1, zPrev + 0.5, z, ff.plunge); }
        E.feed({ X: x1 }, ff.feed); cur = [x1, g.y]; segsCut++;
      }
      E.rapid({ Z: Math.max(zr, z + 1) }); zPrev = z;
    }
    // walls: rough at R + finish per depth, then the finish pass, on loops whose tool path keeps clear
    for (const l of loops) {
      if (skipLoop(l)) continue;
      const side = l.hole ? 'inside' : 'outside'; const dir = side === 'outside' ? 'cw' : 'ccw';
      const lead = safeWall(Rg, l.els, side, R, D); const ok = lead > 0;
      if (!ok) { skipped++; continue; }
      cutProfile(l.els, { ...p, side, lead_r: lead, z_top: band.z_top, z_bottom: band.z_bottom, finish: fin, z_clear: Math.max(zr, band.z_top + 1), tabs: 0 }, ctx, E, t, ff, { tabsOK: false });
      walls++;
    }
    E.rapid({ Z: zr });
  }
  E.rapid({ Z: p.z_clear });
  if (skipped) ctx.warn(`${skipped} wall(s) could not be finished with the ${t.diameter} mm tool (too narrow, or under an overhang): finish them with a smaller end mill or from the other side`);
  return { ...ff, segments: segsCut, walls };
}
// Design profile (router/mill sheet parts): holes first, then the outside with holding tabs.
function opDesignProfile(p, ctx, E) {
  need(Array.isArray(p.chains) && p.chains.length, 'no contours (open a design first)');
  const t = toolOf(ctx, p.tool); const ff = autoFeeds(p, ctx, t, t.diameter * 0.5, p.doc);
  E.toolChange(p.tool, t.description, ff.rpm); E.rapid({ Z: p.z_clear }); let n = 0; const Rg = makeRegion(p.chains);
  const order = [...p.chains.filter((c) => c.hole), ...p.chains.filter((c) => !c.hole)];
  for (const c of order) {
    if ((p.skip ?? []).some((h) => c.hole && c.els.every((e) => e.type === 'arc' && Math.hypot(e.c[0] - h.x, e.c[1] - h.y) < 0.01 && Math.abs(e.r - h.d / 2) < 0.01))) continue;
    const side = c.hole ? 'inside' : 'outside'; const lead = safeWall(Rg, c.els, side, t.diameter / 2, t.diameter / 2 + Math.max(0, p.finish ?? 0));
    if (!lead) { ctx.warn(`a ${side === 'inside' ? 'hole' : 'contour'} is too small for the ${t.diameter} mm tool and was left (drill it or use a smaller tool)`); continue; }
    try { cutProfile(c.els, { ...p, side, lead_r: lead }, ctx, E, t, ff, { tabsOK: !c.hole }); n++; } catch (e) { ctx.warn(`contour skipped: ${e.message}`); }
  }
  return { ...ff, contours: n };
}

// ---------------------------------------------------------------- registry (fields drive the console forms)
const common = [{ k: 'tool', label: 'Tool', type: 'tool', def: 2 }, { k: 'rpm', label: 'Spindle rpm (0 = from material)', def: 0 }, { k: 'feed', label: 'Feed mm/min (0 = auto)', def: 0 }, { k: 'plunge', label: 'Plunge mm/min (0 = auto)', def: 0 }, { k: 'z_clear', label: 'Clearance Z', def: 10 }];
const shapeF = [{ k: 'shape', label: 'Shape', type: 'sel', opts: ['rect', 'circle'], def: 'rect' }, { k: 'cx', label: 'Centre X', def: 0 }, { k: 'cy', label: 'Centre Y', def: 0 }, { k: 'w', label: 'Width (rect)', def: 60, show: (p) => p.shape !== 'circle' }, { k: 'h', label: 'Height (rect)', def: 40, show: (p) => p.shape !== 'circle' }, { k: 'r', label: 'Corner radius', def: 6, show: (p) => p.shape !== 'circle' }, { k: 'd', label: 'Diameter (circle)', def: 40, show: (p) => p.shape === 'circle' }];
const latheCommon = [{ k: 'tool', label: 'Tool', type: 'tool', def: 1 }, { k: 'vc', label: 'Surface speed m/min (0 = from material)', def: 0 }, { k: 'max_rpm', label: 'Max rpm (0 = auto)', def: 0 }, { k: 'feed', label: 'Feed mm/rev (0 = auto)', def: 0 }, { k: 'coolant', label: 'Coolant', type: 'bool', def: true }];

export const OPS = {
  face: { name: 'Face', fam: ['mill', 'router'], gen: opFace, fields: [...common.map((f) => (f.k === 'tool' ? { ...f, def: 1 } : f)), { k: 'x0', label: 'X start', def: -50 }, { k: 'x1', label: 'X end', def: 50 }, { k: 'y0', label: 'Y start', def: -30 }, { k: 'y1', label: 'Y end', def: 30 }, { k: 'z_top', label: 'Z start (stock top)', def: 0.5 }, { k: 'z_end', label: 'Z end', def: 0 }, { k: 'doc', label: 'Depth of cut', def: 0.5 }, { k: 'stepover', label: 'Stepover % of tool', def: 70 }, { k: 'pattern', label: 'Pattern', type: 'sel', opts: ['zigzag', 'oneway'], def: 'zigzag' }],
    preview: (p) => ({ rect: [p.x0, p.y0, p.x1, p.y1] }) },
  profile: { name: 'Profile', fam: ['mill', 'router'], gen: opProfile, fields: [...common, ...shapeF, { k: 'side', label: 'Cut', type: 'sel', opts: ['outside', 'inside', 'on'], def: 'outside' }, { k: 'z_top', label: 'Z top', def: 0 }, { k: 'z_bottom', label: 'Z bottom', def: -6 }, { k: 'doc', label: 'Depth per pass', def: 2 }, { k: 'finish', label: 'Finish stock (wall)', def: 0.2 }, { k: 'direction', label: 'Direction', type: 'sel', opts: ['climb', 'conventional'], def: 'climb' }, { k: 'comp', label: 'Tool offset', type: 'sel', opts: ['cam', 'machine'], def: 'cam' }, { k: 'tabs', label: 'Holding tabs (router)', def: 0 }, { k: 'tab_w', label: 'Tab width', def: 6 }, { k: 'tab_h', label: 'Tab height', def: 1.5 }] },
  pocket: { name: 'Pocket', fam: ['mill', 'router'], gen: opPocket, fields: [...common, ...shapeF.map((f) => (f.k === 'w' ? { ...f, def: 40 } : f.k === 'h' ? { ...f, def: 25 } : f.k === 'r' ? { ...f, def: 6 } : f.k === 'd' ? { ...f, def: 30 } : f)), { k: 'z_top', label: 'Z top', def: 0 }, { k: 'z_bottom', label: 'Z bottom', def: -5 }, { k: 'doc', label: 'Depth per pass', def: 1.5 }, { k: 'stepover', label: 'Stepover % of tool', def: 45 }, { k: 'finish', label: 'Finish stock (wall)', def: 0.2 }, { k: 'ramp', label: 'Helix ramp angle deg', def: 3 }] },
  drill: { name: 'Drill / Tap', fam: ['mill', 'router'], gen: opDrill, fields: [{ k: 'tool', label: 'Tool', type: 'tool', def: 3 }, { k: 'rpm', label: 'Spindle rpm (0 = auto)', def: 0 }, { k: 'feed', label: 'Feed mm/min (0 = auto)', def: 0 }, { k: 'z_clear', label: 'Clearance Z', def: 10 }, { k: 'cycle', label: 'Cycle', type: 'sel', opts: ['drill', 'peck', 'chipbreak', 'dwell', 'tap', 'rigid', 'bore'], def: 'peck' }, { k: 'pattern', label: 'Pattern', type: 'sel', opts: ['list', 'grid', 'circle', 'dxf'], def: 'grid' }, { k: 'points', label: 'Points x,y; x,y', type: 'text', def: '0,0', show: (p) => p.pattern === 'list' }, { k: 'x0', label: 'Grid X0', def: -30, show: (p) => p.pattern === 'grid' }, { k: 'y0', label: 'Grid Y0', def: -15, show: (p) => p.pattern === 'grid' }, { k: 'nx', label: 'Columns', def: 3, show: (p) => p.pattern === 'grid' }, { k: 'ny', label: 'Rows', def: 2, show: (p) => p.pattern === 'grid' }, { k: 'dx', label: 'Column pitch', def: 30, show: (p) => p.pattern === 'grid' }, { k: 'dy', label: 'Row pitch', def: 30, show: (p) => p.pattern === 'grid' }, { k: 'cx', label: 'Circle centre X', def: 0, show: (p) => p.pattern === 'circle' }, { k: 'cy', label: 'Circle centre Y', def: 0, show: (p) => p.pattern === 'circle' }, { k: 'bc', label: 'Bolt circle dia', def: 50, show: (p) => p.pattern === 'circle' }, { k: 'n', label: 'Holes', def: 6, show: (p) => p.pattern === 'circle' }, { k: 'a0', label: 'First hole angle', def: 0, show: (p) => p.pattern === 'circle' }, { k: 'dxf', label: 'DXF file', type: 'file', show: (p) => p.pattern === 'dxf' }, { k: 'hole_d', label: 'Only circles of dia (0 = all)', def: 0, show: (p) => p.pattern === 'dxf' }, { k: 'dx0', label: 'DXF shift X', def: 0, show: (p) => p.pattern === 'dxf' }, { k: 'dy0', label: 'DXF shift Y', def: 0, show: (p) => p.pattern === 'dxf' }, { k: 'r_plane', label: 'R plane', def: 2 }, { k: 'z_bottom', label: 'Hole depth Z', def: -12 }, { k: 'add_tip', label: 'Add drill point length', type: 'bool', def: true }, { k: 'peck', label: 'Peck depth (0 = tool dia)', def: 0 }, { k: 'dwell', label: 'Dwell s', def: 0.3 }, { k: 'pitch', label: 'Tap pitch', def: 1.25 }] },
  threadmill: { name: 'Thread mill', fam: ['mill', 'router'], gen: opThreadMill, fields: [{ k: 'tool', label: 'Tool', type: 'tool', def: 6 }, { k: 'rpm', label: 'Spindle rpm (0 = auto)', def: 0 }, { k: 'feed', label: 'Feed mm/min (0 = auto)', def: 0 }, { k: 'z_clear', label: 'Clearance Z', def: 10 }, { k: 'kind', label: 'Thread', type: 'sel', opts: ['internal', 'external'], def: 'internal' }, { k: 'hand', label: 'Hand', type: 'sel', opts: ['right', 'left'], def: 'right' }, { k: 'cx', label: 'Centre X', def: 0 }, { k: 'cy', label: 'Centre Y', def: 0 }, { k: 'major', label: 'Major diameter', def: 20 }, { k: 'pitch', label: 'Pitch', def: 1.5 }, { k: 'z_top', label: 'Thread top Z', def: 0 }, { k: 'z_bottom', label: 'Thread bottom Z', def: -12 }, { k: 'passes', label: 'Radial passes', def: 2 }] },
  engrave: { name: 'Engrave', fam: ['mill', 'router'], gen: opEngrave, fields: [{ k: 'tool', label: 'Tool', type: 'tool', def: 5 }, { k: 'rpm', label: 'Spindle rpm (0 = auto)', def: 0 }, { k: 'feed', label: 'Feed mm/min (0 = auto)', def: 0 }, { k: 'z_clear', label: 'Clearance Z', def: 10 }, { k: 'mode', label: 'Text', type: 'sel', opts: ['text', 'serial'], def: 'text' }, { k: 'text', label: 'Text (# = serial number)', type: 'text', def: 'NOITAVONNE' }, { k: 'x', label: 'Start X (left)', def: -40 }, { k: 'y', label: 'Start Y (baseline)', def: -3 }, { k: 'height', label: 'Letter height', def: 6 }, { k: 'spacing', label: 'Spacing factor', def: 1 }, { k: 'angle', label: 'Angle deg', def: 0 }, { k: 'depth', label: 'Depth', def: 0.2 }, { k: 'retract', label: 'Retract Z', def: 1 }, { k: 'digits', label: 'Serial digits', def: 4 }] },
  slot: { name: 'Slot', fam: ['mill', 'router'], gen: opSlot, fields: [...common, { k: 'x0', label: 'Start X', def: -20 }, { k: 'y0', label: 'Start Y', def: 0 }, { k: 'x1', label: 'End X', def: 20 }, { k: 'y1', label: 'End Y', def: 0 }, { k: 'z_top', label: 'Z top', def: 0 }, { k: 'z_bottom', label: 'Z bottom', def: -4 }, { k: 'doc', label: 'Depth per pass', def: 1 }] },
  dxfprofile: { name: 'DXF profile', fam: ['mill', 'router'], gen: opDxfProfile, fields: [...common, { k: 'dxf', label: 'DXF file', type: 'file' }, { k: 'dx0', label: 'Shift X', def: 0 }, { k: 'dy0', label: 'Shift Y', def: 0 }, { k: 'side', label: 'Cut', type: 'sel', opts: ['auto', 'outside', 'inside', 'on'], def: 'auto' }, { k: 'z_top', label: 'Z top', def: 0 }, { k: 'z_bottom', label: 'Z bottom', def: -6 }, { k: 'doc', label: 'Depth per pass', def: 2 }, { k: 'finish', label: 'Finish stock', def: 0.2 }, { k: 'direction', label: 'Direction', type: 'sel', opts: ['climb', 'conventional'], def: 'climb' }, { k: 'comp', label: 'Tool offset', type: 'sel', opts: ['cam', 'machine'], def: 'cam' }, { k: 'tabs', label: 'Tabs on outer contours', def: 0 }, { k: 'tab_w', label: 'Tab width', def: 6 }, { k: 'tab_h', label: 'Tab height', def: 1.5 }] },
  part25d: { name: 'Part from design (clear + walls)', fam: ['mill', 'router'], gen: opPart25d, design: true, fields: [...common, { k: 'doc', label: 'Depth per pass', def: 2 }, { k: 'stepover', label: 'Stepover % of tool', def: 45 }, { k: 'finish', label: 'Finish stock (wall)', def: 0.2 }, { k: 'z_retract', label: 'Retract Z between cuts', def: 2 }] },
  designprofile: { name: 'Cut out from design', fam: ['mill', 'router'], gen: opDesignProfile, design: true, fields: [...common, { k: 'z_top', label: 'Z top', def: 0 }, { k: 'z_bottom', label: 'Z bottom', def: -6 }, { k: 'doc', label: 'Depth per pass', def: 2 }, { k: 'finish', label: 'Finish stock', def: 0.2 }, { k: 'direction', label: 'Direction', type: 'sel', opts: ['climb', 'conventional'], def: 'climb' }, { k: 'comp', label: 'Tool offset', type: 'sel', opts: ['cam', 'machine'], def: 'cam' }, { k: 'tabs', label: 'Tabs on the outside', def: 4 }, { k: 'tab_w', label: 'Tab width', def: 6 }, { k: 'tab_h', label: 'Tab height', def: 1.5 }] },
  lface: { name: 'Face', fam: ['lathe'], gen: opLFace, fields: [...latheCommon, { k: 'stock_dia', label: 'Stock diameter', def: 40 }, { k: 'z_start', label: 'Z start (stock face)', def: 1 }, { k: 'z_end', label: 'Z end', def: 0 }, { k: 'doc', label: 'Depth per pass', def: 0.5 }, { k: 'over_center', label: 'Past centre (dia)', def: 0.4 }] },
  turn: { name: 'Turn OD', fam: ['lathe'], gen: opTurn, fields: [...latheCommon, { k: 'stock_dia', label: 'Stock diameter', def: 40 }, { k: 'final_dia', label: 'Final diameter', def: 30 }, { k: 'z_start', label: 'Z start', def: 0 }, { k: 'z_end', label: 'Z end (toward chuck)', def: -40 }, { k: 'doc', label: 'Depth per pass (radial)', def: 1 }, { k: 'finish', label: 'Finish stock (radial)', def: 0.2 }, { k: 'feed_finish', label: 'Finish feed mm/rev (0 = auto)', def: 0 }] },
  bore: { name: 'Bore ID', fam: ['lathe'], gen: opBore, fields: [...latheCommon.map((f) => (f.k === 'tool' ? { ...f, def: 4 } : f)), { k: 'stock_dia', label: 'Start bore diameter', def: 12 }, { k: 'final_dia', label: 'Final bore diameter', def: 20 }, { k: 'z_start', label: 'Z start', def: 0 }, { k: 'z_end', label: 'Z end', def: -20 }, { k: 'doc', label: 'Depth per pass (radial)', def: 0.75 }, { k: 'finish', label: 'Finish stock (radial)', def: 0.15 }, { k: 'feed_finish', label: 'Finish feed mm/rev (0 = auto)', def: 0 }] },
  chamfer: { name: 'Chamfer / Radius', fam: ['lathe'], gen: opChamfer, fields: [...latheCommon, { k: 'kind', label: 'Corner', type: 'sel', opts: ['chamfer', 'radius'], def: 'chamfer' }, { k: 'dia', label: 'Diameter at the corner', def: 30 }, { k: 'z', label: 'Z of the face', def: 0 }, { k: 'size', label: 'Size', def: 1 }] },
  groove: { name: 'Groove', fam: ['lathe'], gen: (p, c, E) => opGroove(p, c, E, false), fields: [...latheCommon.map((f) => (f.k === 'tool' ? { ...f, def: 2 } : f)), { k: 'stock_dia', label: 'Diameter', def: 30 }, { k: 'final_dia', label: 'Groove bottom diameter', def: 26 }, { k: 'z', label: 'Groove Z (chuck side edge)', def: -20 }, { k: 'width', label: 'Groove width', def: 4 }, { k: 'peck', label: 'Peck (radial)', def: 1 }] },
  part: { name: 'Part off', fam: ['lathe'], gen: (p, c, E) => opGroove(p, c, E, true), fields: [...latheCommon.map((f) => (f.k === 'tool' ? { ...f, def: 2 } : f.k === 'max_rpm' ? { ...f, def: 1200 } : f)), { k: 'stock_dia', label: 'Diameter', def: 40 }, { k: 'z', label: 'Part-off Z', def: -42 }, { k: 'peck', label: 'Peck (radial)', def: 2 }, { k: 'over_center', label: 'Past centre (dia)', def: 0.5 }] },
  ldrill: { name: 'Drill (centre)', fam: ['lathe'], gen: opLDrill, fields: [{ k: 'tool', label: 'Tool', type: 'tool', def: 5 }, { k: 'rpm', label: 'Spindle rpm (0 = auto)', def: 0 }, { k: 'feed', label: 'Feed mm/min (0 = auto)', def: 0 }, { k: 'coolant', label: 'Coolant', type: 'bool', def: true }, { k: 'z_start', label: 'Z start', def: 0 }, { k: 'z_end', label: 'Z end', def: -25 }, { k: 'peck', label: 'Peck', def: 4 }] },
  lthread: { name: 'Thread', fam: ['lathe'], gen: opLThread, fields: [{ k: 'tool', label: 'Tool', type: 'tool', def: 3 }, { k: 'rpm', label: 'Spindle rpm (0 = auto)', def: 0 }, { k: 'coolant', label: 'Coolant', type: 'bool', def: true }, { k: 'kind', label: 'Thread', type: 'sel', opts: ['external', 'internal'], def: 'external' }, { k: 'major', label: 'Major diameter', def: 30 }, { k: 'pitch', label: 'Pitch', def: 1.5 }, { k: 'z_start', label: 'Z start', def: 3 }, { k: 'z_end', label: 'Z end', def: -20 }, { k: 'first_cut', label: 'First cut depth', def: 0.1 }, { k: 'degression', label: 'Degression R', def: 1.5 }, { k: 'spring', label: 'Spring passes', def: 1 }] },
  pshape: { name: 'Cut shape', fam: ['plasma'], gen: opPlasmaShape, fields: [{ k: 'z_clear', label: 'Travel height Z', def: 15 }, ...shapeF.map((f) => (f.k === 'w' ? { ...f, def: 200 } : f.k === 'h' ? { ...f, def: 120 } : f.k === 'r' ? { ...f, def: 10 } : f.k === 'cx' ? { ...f, def: 150 } : f.k === 'cy' ? { ...f, def: 100 } : f)), { k: 'hole_d', label: 'Centre hole dia (0 = none)', def: 40 }, { k: 'thickness', label: 'Plate thickness', def: 6 }, { k: 'feed', label: 'Cut feed mm/min (0 = chart)', def: 0 }, { k: 'kerf', label: 'Kerf (0 = chart)', def: 0 }, { k: 'pierce_h', label: 'Pierce height (0 = chart)', def: 0 }, { k: 'cut_h', label: 'Cut height (0 = chart)', def: 0 }, { k: 'lead', label: 'Lead-in radius', def: 4 }] },
  pdxf: { name: 'Cut DXF', fam: ['plasma'], gen: opPlasmaDxf, fields: [{ k: 'z_clear', label: 'Travel height Z', def: 15 }, { k: 'dxf', label: 'DXF file', type: 'file' }, { k: 'dx0', label: 'Shift X', def: 20 }, { k: 'dy0', label: 'Shift Y', def: 20 }, { k: 'thickness', label: 'Plate thickness', def: 6 }, { k: 'feed', label: 'Cut feed mm/min (0 = chart)', def: 0 }, { k: 'kerf', label: 'Kerf (0 = chart)', def: 0 }, { k: 'pierce_h', label: 'Pierce height (0 = chart)', def: 0 }, { k: 'cut_h', label: 'Cut height (0 = chart)', def: 0 }, { k: 'lead', label: 'Lead-in radius', def: 4 }] },
};
export const MATERIAL_NAMES = Object.keys(MATERIALS);
export function opsFor(machine) { return Object.entries(OPS).filter(([, o]) => o.fam.includes(machine.family) && !o.design).map(([id, o]) => ({ id, ...o })); }
export function defaults(id) { const o = {}; for (const f of OPS[id].fields) if (f.def !== undefined) o[f.k] = f.def; return o; }

// Build one program from a job: {title, material, wcs, ops:[{id, params, label}]}
// what an operation does to the material, for the cutting-fluid choice
export function opKind(op, p) {
  if (op.id === 'drill') return p.cycle === 'tap' || p.cycle === 'rigid' ? 'tap' : 'drill';
  if (op.id === 'ldrill') return 'drill'; if (op.id === 'lthread') return 'tap';
  return 'mill';
}
// job.fluids: 'auto' = cutting fluid chosen per operation from the material and the machine (fluidFor);
// otherwise the older job.coolant switch (M8 on every tool) is used.
export function buildProgram(job, machine, tools, fn = {}) {
  const warnings = []; const ctx = { machine, tools, material: job.material, warn: (m) => warnings.push(m) };
  const auto = job.fluids === 'auto' && machine.family !== 'plasma';
  const E = new Emitter(machine, { title: job.title, coolant: !auto && !!job.coolant && machine.coolant?.flood !== false });
  const fluids = job.ops.map((op) => (auto && OPS[op.id] ? fluidFor(machine, job.material, opKind(op, { ...defaults(op.id), ...op.params }), fn) : null));
  const fl = [...new Set(fluids.filter(Boolean).map((f) => (f.mode === 'dry' ? 'dry' : `${f.mode}: ${f.fluid}`)))];
  E.header([`Material: ${job.material}`, ...(job.stockNote ? [job.stockNote] : []), ...(auto ? [`Cutting fluid: ${fl.join('; ') || 'dry'}`] : [])]);
  if (job.wcs && job.wcs !== 'G54') E.raw(job.wcs);
  const results = [];
  for (const [i, op] of job.ops.entries()) {
    const def = OPS[op.id]; need(def, `unknown operation ${op.id}`); need(def.fam.includes(machine.family), `${def.name} is not an operation for the ${machine.model}`);
    const p = { ...defaults(op.id), ...op.params };
    E.c(`--- ${i + 1}. ${op.label ?? def.name} ---`); E.modal = {};
    const startLine = E.lines.length + 1; E.fluid = fluids[i]; E.opIndex = i;
    if (E.fluid && machine.family === 'lathe') p.coolant = E.fluid.mode === 'flood';
    try { const r = def.gen(p, ctx, E); results.push({ op: op.label ?? def.name, from: startLine, to: E.lines.length, ...r, ...(fluids[i] ? { fluid: fluids[i] } : {}) }); }
    catch (e) { if (e instanceof CamError) throw new CamError(`${i + 1}. ${def.name}: ${e.message}`); throw e; }
  }
  E.footer();
  return { text: E.text(), warnings, results };
}
