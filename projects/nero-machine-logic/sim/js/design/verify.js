// Nero Machine Logic - check a program made from a design against the design itself: the tool (a cylinder
// from its tip upward) must never enter the finished part. Used by the console after every build and by the tests.
import { makeRegion, indexRegion, depthInto } from '../cam/area.js';
import { ZMap } from '../core/stock.js';

// moves: interpreter moves (machine coordinates); toWork(p, tool) -> [x, y, z] of the tool tip in the job's work frame
// radiusOf(tool) -> cutting radius; bands: [{z_top, z_bottom, loops}] of the part in that frame
export function checkAgainstPart(moves, bands, toWork, radiusOf, { tol = 0.03, step = 0.5 } = {}) {
  const regs = bands.map((b) => ({ ...b, R: indexRegion(makeRegion(b.loops ?? [])) }));
  const hits = []; let samples = 0;
  for (const mv of moves) {
    if (mv.type !== 'rapid' && mv.type !== 'feed') continue;
    const r = radiusOf(mv.tool); if (!(r > 0)) continue;
    const a = toWork(mv.from, mv.tool), b = toWork(mv.to, mv.tool); const L = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]); const n = Math.max(1, Math.ceil(L / step));
    for (let k = 0; k <= n; k++) {
      const p = [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, a[2] + (b[2] - a[2]) * k / n]; samples++;
      for (const g of regs) {
        if (g.z_top <= p[2] + tol || !g.loops?.length) continue; // band lies below the tip
        const d = depthInto(g.R, p, r);
        if (d < r - tol) { hits.push({ line: mv.line, type: mv.type, tool: mv.tool, at: p.map((v) => +v.toFixed(3)), by: +(r - d).toFixed(3), band: [g.z_top, g.z_bottom] }); break; }
      }
      if (hits.length > 20) return { ok: false, hits, samples };
    }
  }
  return { ok: !hits.length, hits, samples };
}

// Cut a fresh stock block with the program and compare what is left with the part: cells where more than
// `over` mm stands above the finished part, away from the walls (inside corners keep the tool radius).
export function leftover(moves, bands, stockBox, toWork, radiusOf, { floor = null, over = 0.5, wall = 0.6 } = {}) {
  const z = new ZMap(stockBox);
  let rMax = 0;
  for (const mv of moves) {
    if (mv.type !== 'rapid' && mv.type !== 'feed') continue; const r = radiusOf(mv.tool); if (!(r > 0)) continue; rMax = Math.max(rMax, r);
    z.sweep(toWork(mv.from, mv.tool), toWork(mv.to, mv.tool), r, false);
  }
  const regs = bands.map((b) => ({ ...b, R: indexRegion(makeRegion(b.loops ?? [])) })).sort((a, b) => b.z_top - a.z_top);
  const zFloor = floor ?? Math.min(...bands.map((b) => b.z_bottom));
  let cells = 0, bad = 0, worst = 0; const at = [];
  for (let j = 0; j < z.ny; j++) for (let i = 0; i < z.nx; i++) {
    const x = z.min[0] + i * z.cell, y = z.min[1] + j * z.cell; cells++;
    let top = zFloor, nearWall = false;
    for (const g of regs) { const d = depthInto(g.R, [x, y], rMax + wall); if (d === 0) { top = Math.max(top, g.z_top); break; } if (d < rMax + wall && g.z_bottom >= zFloor - 1e-6) nearWall = true; }
    const ex = z.h[j * z.nx + i] - top;
    if (ex > over && !nearWall) { bad++; if (ex > worst) { worst = ex; at.splice(0, 1, [+x.toFixed(2), +y.toFixed(2)]); } }
  }
  return { ok: bad === 0, cells, bad, worst: +worst.toFixed(3), at: at[0] ?? null, removed_cm3: +(z.removed / 1000).toFixed(1) };
}
