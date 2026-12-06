// Nero Machine Logic - motion planner. Times the interpreter's moves with the machine's real axis limits:
// per-axis max velocity and acceleration from the machine definition, trapezoidal velocity profiles,
// junction speeds from a corner-deviation tolerance, and look-ahead (backward + forward passes).

const DEFAULT_JUNCTION_DEV_MM = 0.02;

function axisLimits(machine) {
  const vmax = {}, acc = {}, rapid = {};
  for (const a of machine.axes) {
    vmax[a.name] = a.vmax_mm_min / 60; acc[a.name] = a.accel_mm_s2; rapid[a.name] = (a.rapid_mm_min ?? a.vmax_mm_min) / 60;
  }
  return { vmax, acc, rapid };
}

export function plan(moves, machine, opts = {}) {
  const axes = machine.axes.map((a) => a.name);
  const lim = axisLimits(machine);
  const dev = opts.junctionDeviation ?? DEFAULT_JUNCTION_DEV_MM;
  const override = opts.feedOverride ?? 1;
  const segs = [];
  for (const m of moves) {
    if (m.type === 'dwell') { segs.push({ m, dwell: m.seconds, len: 0 }); continue; }
    const d = {}; let len2 = 0; for (const a of axes) { d[a] = m.to[a] - m.from[a]; len2 += d[a] * d[a]; }
    const len = Math.sqrt(len2); if (len < 1e-9) continue;
    const u = {}; for (const a of axes) u[a] = d[a] / len;
    let v = m.type === 'rapid' ? Infinity : (m.feed / 60) * override;
    let a = Infinity;
    for (const ax of axes) {
      const c = Math.abs(u[ax]); if (c < 1e-12) continue;
      v = Math.min(v, (m.type === 'rapid' ? lim.rapid[ax] : lim.vmax[ax]) / c);
      a = Math.min(a, lim.acc[ax] / c);
    }
    segs.push({ m, len, u, v, a, vin: 0, vout: 0 });
  }
  // junction limits
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i], p = segs[i - 1];
    if (!p || p.dwell !== undefined || s.dwell !== undefined || p.m.type !== s.m.type || s.m.sync || p.m.sync) { s.vjMax = 0; continue; }
    let cos = 0; for (const a of axes) cos += p.u[a] * s.u[a];
    cos = Math.max(-1, Math.min(1, cos));
    if (cos > 0.999999) { s.vjMax = Math.min(p.v, s.v); continue; }
    const sinHalf = Math.sqrt((1 - cos) / 2);
    if (sinHalf > 0.999) { s.vjMax = 0; continue; }
    // G61 exact stop (blend 0) stops at every corner; G64 P sets the allowed corner deviation
    const bl = p.m.blend; if (bl === 0) { s.vjMax = 0; continue; }
    const devHere = bl > 0 ? bl : dev;
    const aj = Math.min(p.a, s.a);
    s.vjMax = Math.min(Math.sqrt(aj * devHere * sinHalf / (1 - sinHalf)), p.v, s.v);
  }
  // backward pass: entry speed limited by what can be shed before the next junction
  let next = 0;
  for (let i = segs.length - 1; i >= 0; i--) {
    const s = segs[i]; if (s.dwell !== undefined) { next = 0; continue; }
    s.vout = Math.min(next, s.v);
    s.vin = Math.min(s.vjMax ?? 0, Math.sqrt(s.vout * s.vout + 2 * s.a * s.len));
    next = s.vin;
  }
  // forward pass: exit speed limited by what can be gained
  let prev = 0;
  for (const s of segs) {
    if (s.dwell !== undefined) { prev = 0; continue; }
    s.vin = Math.min(s.vin, prev);
    s.vout = Math.min(s.vout, Math.sqrt(s.vin * s.vin + 2 * s.a * s.len));
    prev = s.vout;
  }
  // trapezoid timing
  let t = 0;
  for (const s of segs) {
    s.t0 = t;
    if (s.dwell !== undefined) { s.T = s.dwell; t += s.T; continue; }
    const { vin, vout, a, len } = s;
    let vc = s.v;
    let d1 = (vc * vc - vin * vin) / (2 * a), d3 = (vc * vc - vout * vout) / (2 * a);
    if (d1 + d3 > len) { // triangle
      vc = Math.sqrt((2 * a * len + vin * vin + vout * vout) / 2);
      d1 = (vc * vc - vin * vin) / (2 * a); d3 = (vc * vc - vout * vout) / (2 * a);
    }
    const d2 = Math.max(0, len - d1 - d3);
    s.vc = vc; s.d1 = d1; s.d2 = d2; s.t1 = (vc - vin) / a; s.t2 = d2 / vc; s.t3 = (vc - vout) / a;
    s.T = s.t1 + s.t2 + s.t3; t += s.T;
  }
  return { segs, total: t, axes };
}

// Position, velocity and the active move at time t (seconds) along a plan.
export function sample(planned, t, startIndex = 0) {
  const { segs, axes } = planned;
  if (!segs.length) return null;
  let i = Math.max(0, Math.min(startIndex, segs.length - 1));
  while (i > 0 && segs[i].t0 > t) i--;
  while (i < segs.length - 1 && segs[i].t0 + segs[i].T < t) i++;
  const s = segs[i]; const tl = Math.max(0, Math.min(t - s.t0, s.T));
  if (s.dwell !== undefined) return { i, pos: { ...s.m.to }, speed: 0, move: s.m, done: t >= planned.total };
  let d, v;
  if (tl < s.t1) { d = s.vin * tl + 0.5 * s.a * tl * tl; v = s.vin + s.a * tl; }
  else if (tl < s.t1 + s.t2) { const q = tl - s.t1; d = s.d1 + s.vc * q; v = s.vc; }
  else { const q = tl - s.t1 - s.t2; d = s.d1 + s.d2 + s.vc * q - 0.5 * s.a * q * q; v = s.vc - s.a * q; }
  d = Math.min(d, s.len);
  const pos = {}; for (const a of axes) pos[a] = s.m.from[a] + s.u[a] * d;
  return { i, pos, speed: v * 60, move: s.m, done: t >= planned.total };
}

export function summary(planned) {
  let cut = 0, rapid = 0, cutT = 0, rapidT = 0, dwellT = 0;
  for (const s of planned.segs) {
    if (s.dwell !== undefined) { dwellT += s.T; continue; }
    if (s.m.type === 'rapid') { rapid += s.len; rapidT += s.T; } else { cut += s.len; cutT += s.T; }
  }
  return { cycle_time_s: planned.total, cut_mm: cut, rapid_mm: rapid, cut_s: cutT, rapid_s: rapidT, dwell_s: dwellT };
}
