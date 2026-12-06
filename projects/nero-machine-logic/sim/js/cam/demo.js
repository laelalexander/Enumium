// Nero Machine Logic - demonstration jobs (one per machine family) and the simulated setup that places
// their stock in the machine. Shared by the console and the test suite.
import { defaultWcs } from '../core/gcode.js';

export function demoJob(m) {
  const fam = m.family;
  if (fam === 'lathe') return { title: 'Shaft with M30 thread', material: 'Aluminium 6061-T6', wcs: 'G54', coolant: true, fluids: 'auto', autoSetup: true, stock: { diameter: 40, length: 70, z_face: 1 },
    ops: [{ id: 'lface', params: { stock_dia: 40, z_start: 1, z_end: 0 } }, { id: 'turn', params: { stock_dia: 40, final_dia: 30, z_end: -35, doc: 1.25 } }, { id: 'chamfer', params: { dia: 30, z: 0, size: 1.5 } },
      { id: 'groove', params: { stock_dia: 30, final_dia: 27, z: -26, width: 3 } }, { id: 'lthread', params: { major: 30, pitch: 1.5, z_start: 3, z_end: -23 } }, { id: 'part', params: { stock_dia: 40, z: -45 } }] };
  if (fam === 'plasma') return { title: 'Mounting plate', material: 'Mild steel 1018/A36', wcs: 'G54', autoSetup: true, stock: { min: [0, 0, -6], max: [600, 400, 0] },
    ops: [{ id: 'pshape', params: { shape: 'rect', cx: 150, cy: 120, w: 220, h: 160, r: 15, hole_d: 60, thickness: 6 } }, { id: 'pshape', params: { shape: 'circle', cx: 420, cy: 120, d: 160, hole_d: 40, thickness: 6 } }] };
  if (fam === 'router') return { title: 'Sign blank with tabs', material: 'MDF / plywood', wcs: 'G54', fluids: 'auto', autoSetup: true, stock: { min: [-210, -160, -18], max: [210, 160, 0] },
    ops: [{ id: 'engrave', params: { tool: 5, text: 'NOITAVONNE', x: -150, y: 40, height: 30, depth: 2, z_clear: 10 } }, { id: 'pocket', params: { shape: 'circle', cx: 0, cy: -50, d: 90, z_bottom: -6, doc: 3, tool: 2 } },
      { id: 'drill', params: { tool: 2, pattern: 'circle', cx: 0, cy: -50, bc: 130, n: 6, z_bottom: -10, cycle: 'peck', r_plane: 2 } },
      { id: 'profile', params: { tool: 2, shape: 'rect', cx: 0, cy: 0, w: 390, h: 290, r: 20, side: 'outside', z_bottom: -18.3, doc: 6.2, finish: 0, tabs: 4, tab_h: 3 } }] };
  return { title: 'Bracket', material: 'Aluminium 6061-T6', wcs: 'G54', coolant: false, fluids: 'auto', autoSetup: true, stock: { min: [-50, -30, -20], max: [50, 30, 0.5] }, parallels: 10,
    ops: [{ id: 'face', params: { tool: 1, x0: -50, x1: 50, y0: -30, y1: 30, z_top: 0.5, z_end: 0, doc: 0.5 } },
      { id: 'pocket', params: { tool: 2, shape: 'rect', cx: 0, cy: -4, w: 40, h: 22, r: 6, z_bottom: -6, doc: 2 } },
      { id: 'drill', params: { tool: 3, pattern: 'grid', x0: -38, y0: -18, nx: 2, ny: 2, dx: 76, dy: 36, z_bottom: -14, cycle: 'peck', r_plane: 2 } },
      { id: 'drill', label: 'Tap M8', params: { tool: 4, pattern: 'grid', x0: -38, y0: -18, nx: 2, ny: 2, dx: 76, dy: 36, z_bottom: -12, cycle: 'rigid', pitch: 1.25, r_plane: 3 } },
      { id: 'engrave', params: { tool: 5, text: 'NERO ML', x: -21, y: 11, height: 6, depth: 0.2 } },
      { id: 'profile', params: { tool: 2, shape: 'rect', cx: 0, cy: 0, w: 92, h: 52, r: 6, side: 'outside', z_bottom: -12, doc: 3 } }] };
}

// Work offset for a job's stock as the twin places it (mill/router on the table or parallels, plasma near the
// front-left corner of the slats, lathe Z at the chuck face reference). Mutates and returns the table entry.
export function setupWcs(m, wcsTable, j) {
  const base = defaultWcs(m);
  const w = wcsTable[j.wcs] ?? (wcsTable[j.wcs] = { X: 0, Y: 0, Z: 0, A: 0 });
  if (m.family === 'mill' || m.family === 'router') { w.X = base.X; w.Y = base.Y; w.Z = base.Z + (j.parallels ?? 0) - j.stock.min[2]; }
  else if (m.family === 'plasma') { w.X = 25 - j.stock.min[0]; w.Y = 25 - j.stock.min[1]; w.Z = -j.stock.min[2]; }
  else if (m.family === 'lathe') { w.X = 0; w.Z = base.Z; const z = m.axes.find((a) => a.name === 'Z'); if (j.zReach !== undefined && z) w.Z = Math.max(base.Z, z.min_mm - j.zReach + 2); }
  return w;
}
