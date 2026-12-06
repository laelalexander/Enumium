// Nero Machine Logic - stock model for the simulation: material removal, rapid-into-material checks and the
// probe model (what a probe or touch-off would hit). Mills and routers use a height map (Z-map) over the
// stock top; the lathe uses a turned profile (radius per Z slice); plasma keeps the cut lines.
// All coordinates here are TOOL-TIP machine coordinates in mm (gauge line minus tool length on mills).

export class ZMap {
  // box: {min:[x,y,z], max:[x,y,z]} tool-tip machine coordinates; cell: grid pitch in mm
  constructor(box, cell = null) {
    this.min = box.min.slice(); this.max = box.max.slice();
    const sx = this.max[0] - this.min[0], sy = this.max[1] - this.min[1];
    this.cell = cell ?? Math.max(0.25, Math.max(sx, sy) / 360);
    this.nx = Math.max(2, Math.ceil(sx / this.cell) + 1); this.ny = Math.max(2, Math.ceil(sy / this.cell) + 1);
    this.h = new Float32Array(this.nx * this.ny).fill(this.max[2]);
    this.removed = 0; this.dirty = true; this.version = 0;
  }
  reset() { this.h.fill(this.max[2]); this.removed = 0; this.dirty = true; this.version++; }
  topAt(x, y) {
    const i = Math.round((x - this.min[0]) / this.cell), j = Math.round((y - this.min[1]) / this.cell);
    if (i < 0 || j < 0 || i >= this.nx || j >= this.ny) return -Infinity;
    return this.h[j * this.nx + i];
  }
  inside(x, y) { return x >= this.min[0] && x <= this.max[0] && y >= this.min[1] && y <= this.max[1]; }
  // stamp a flat (ball=false) or ball end tool of radius r with its tip at (x,y,z)
  stamp(x, y, z, r, ball = false) {
    if (z >= this.max[2]) return 0;
    const c = this.cell; const i0 = Math.max(0, Math.floor((x - r - this.min[0]) / c)), i1 = Math.min(this.nx - 1, Math.ceil((x + r - this.min[0]) / c));
    const j0 = Math.max(0, Math.floor((y - r - this.min[1]) / c)), j1 = Math.min(this.ny - 1, Math.ceil((y + r - this.min[1]) / c));
    let rem = 0; const r2 = r * r;
    for (let j = j0; j <= j1; j++) {
      const py = this.min[1] + j * c; const dy = py - y;
      for (let i = i0; i <= i1; i++) {
        const px = this.min[0] + i * c; const dx = px - x; const d2 = dx * dx + dy * dy;
        if (d2 > r2) continue;
        const zz = ball ? z + r - Math.sqrt(r2 - d2) : z; const k = j * this.nx + i;
        if (zz < this.h[k]) { rem += this.h[k] - Math.max(zz, this.min[2]); this.h[k] = Math.max(zz, this.min[2] - 0.01); }
      }
    }
    if (rem > 0) { this.removed += rem * c * c; this.dirty = true; }
    return rem;
  }
  // sweep the tool along a straight move; returns removed volume (mm^3, approximate)
  sweep(a, b, r, ball = false) {
    if (Math.min(a[2], b[2]) >= this.max[2]) return 0;
    if (Math.max(a[0], b[0]) < this.min[0] - r || Math.min(a[0], b[0]) > this.max[0] + r || Math.max(a[1], b[1]) < this.min[1] - r || Math.min(a[1], b[1]) > this.max[1] + r) return 0;
    const L = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
    const n = Math.max(1, Math.ceil(L / (this.cell * 0.7))); let rem = 0;
    for (let k = 0; k <= n; k++) { const t = k / n; rem += this.stamp(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, r, ball); }
    return rem * this.cell * this.cell;
  }
  // would a straight move hit material? (used for rapids) - returns the first contact point or null
  hits(a, b, r) {
    // a straight retract along +Z leaves through material the tool is already in: never a collision
    if (b[2] > a[2] && Math.abs(b[0] - a[0]) < 1e-6 && Math.abs(b[1] - a[1]) < 1e-6) return null;
    r = Math.max(0, r - this.cell); // grid resolution: the cut boundary is only known to one cell
    const L = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]); const n = Math.max(1, Math.ceil(L / (this.cell * 0.7)));
    for (let k = 0; k <= n; k++) {
      const t = k / n; const x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t, z = a[2] + (b[2] - a[2]) * t;
      if (z >= this.max[2] - 1e-6) continue;
      // sample the tool footprint: centre and 8 rim points
      for (let q = -1; q < 8; q++) {
        const px = q < 0 ? x : x + r * Math.cos(q * Math.PI / 4), py = q < 0 ? y : y + r * Math.sin(q * Math.PI / 4);
        if (this.topAt(px, py) > z + 0.05) return [x, y, z];
      }
    }
    return null;
  }
}

export class TurnedProfile {
  // Lathe stock: bar of radius R from z0 (chuck face side) to z1 (free end), tool-tip machine coordinates.
  constructor({ radius, z0, z1, bore = 0 }, dz = null) {
    this.R = radius; this.z0 = Math.min(z0, z1); this.z1 = Math.max(z0, z1); this.bore0 = bore;
    this.dz = dz ?? Math.max(0.1, (this.z1 - this.z0) / 600);
    this.n = Math.ceil((this.z1 - this.z0) / this.dz) + 1;
    this.r = new Float32Array(this.n).fill(radius); this.bore = new Float32Array(this.n).fill(bore);
    this.removed = 0; this.dirty = true; this.version = 0;
  }
  reset() { this.r.fill(this.R); this.bore.fill(this.bore0); this.removed = 0; this.dirty = true; this.version++; }
  // move the tool tip from a to b ([x radius, z]). kind: 'od' (turning, facing, parting, threading),
  // 'id' (boring bar: opens the bore outwards) or 'drill' (tool on the axis, opens a bore of radius dr).
  sweep(a, b, kind = 'od', dr = 0) {
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]); const n = Math.max(1, Math.ceil(L / (this.dz * 0.7))); let rem = 0;
    for (let k = 0; k <= n; k++) {
      const t = k / n; const x = Math.abs(a[0] + (b[0] - a[0]) * t), z = a[1] + (b[1] - a[1]) * t;
      const i = Math.round((z - this.z0) / this.dz); if (i < 0 || i >= this.n) continue;
      if (kind === 'drill') { const w = Math.min(dr, this.r[i]); if (w > this.bore[i]) { rem += w * w - this.bore[i] ** 2; this.bore[i] = w; } }
      else if (kind === 'id') { const w = Math.min(x, this.r[i]); if (w > this.bore[i] && this.bore[i] > 0) { rem += w * w - this.bore[i] ** 2; this.bore[i] = w; } }
      else if (x < this.r[i]) { const w = Math.max(x, this.bore[i]); rem += this.r[i] ** 2 - w * w; this.r[i] = w; }
    }
    if (rem > 0) { this.removed += Math.PI * rem * this.dz; this.dirty = true; }
    return rem;
  }
  hits(a, b) { // rapid into material (tip only)
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]); const n = Math.max(1, Math.ceil(L / (this.dz * 0.7)));
    for (let k = 1; k < n; k++) {
      const t = k / n; const x = Math.abs(a[0] + (b[0] - a[0]) * t), z = a[1] + (b[1] - a[1]) * t;
      const i = Math.round((z - this.z0) / this.dz); if (i < 0 || i >= this.n) continue;
      if (x < this.r[i] - 0.05 && x > this.bore[i] + 0.05) return [x, z];
    }
    return null;
  }
}

// Ray-box probe model: a probe tip sphere of radius r moving from a to b (tip coordinates) against an
// axis-aligned box (the stock or a fixture). Returns the tip position at contact, or null.
export function probeBox(a, b, box, r, towards = true) {
  const lo = box.min.map((v) => v - r), hi = box.max.map((v) => v + r);
  const inside = (p) => p.every((v, k) => v >= lo[k] - 1e-9 && v <= hi[k] + 1e-9);
  const d = b.map((v, k) => v - a[k]);
  let t0 = 0, t1 = 1;
  for (let k = 0; k < 3; k++) {
    if (Math.abs(d[k]) < 1e-12) { if (a[k] < lo[k] || a[k] > hi[k]) return null; continue; }
    let ta = (lo[k] - a[k]) / d[k], tb = (hi[k] - a[k]) / d[k]; if (ta > tb) [ta, tb] = [tb, ta];
    t0 = Math.max(t0, ta); t1 = Math.min(t1, tb); if (t0 > t1) return null;
  }
  if (towards) { if (inside(a)) return a.slice(); return a.map((v, k) => v + d[k] * t0); }
  if (!inside(a)) return null; // probing away needs contact at the start
  if (t1 >= 1) return null; return a.map((v, k) => v + d[k] * t1);
}
