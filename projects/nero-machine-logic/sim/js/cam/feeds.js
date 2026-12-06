// NERO CAM - feeds and speeds from material + tool. Starting values for a rigid small mill/router/lathe;
// the operator tunes them with the overrides, and the clamps below keep them inside each machine's limits.
// Surface speed (m/min) for carbide (HSS is ~40 %), chip load per tooth as a fraction of tool diameter.

export const MATERIALS = {
  'Aluminium 6061-T6': { vc: 300, fz_k: 0.010, plunge: 0.35, kc: 800, lathe_vc: 250, lathe_f: 0.15, doc_k: 0.5 },
  'Aluminium cast': { vc: 250, fz_k: 0.009, plunge: 0.35, kc: 900, lathe_vc: 200, lathe_f: 0.15, doc_k: 0.5 },
  'Mild steel 1018/A36': { vc: 110, fz_k: 0.005, plunge: 0.25, kc: 2000, lathe_vc: 150, lathe_f: 0.12, doc_k: 0.25 },
  'Alloy steel 4140': { vc: 85, fz_k: 0.004, plunge: 0.2, kc: 2300, lathe_vc: 120, lathe_f: 0.1, doc_k: 0.2 },
  'Stainless 304': { vc: 70, fz_k: 0.004, plunge: 0.2, kc: 2500, lathe_vc: 110, lathe_f: 0.1, doc_k: 0.2 },
  'Brass 360': { vc: 250, fz_k: 0.008, plunge: 0.35, kc: 750, lathe_vc: 220, lathe_f: 0.12, doc_k: 0.5 },
  'Acetal (Delrin)': { vc: 250, fz_k: 0.012, plunge: 0.4, kc: 300, lathe_vc: 200, lathe_f: 0.15, doc_k: 0.8 },
  'HDPE / UHMW': { vc: 300, fz_k: 0.014, plunge: 0.4, kc: 200, lathe_vc: 250, lathe_f: 0.2, doc_k: 1.0 },
  'Hardwood': { vc: 400, fz_k: 0.02, plunge: 0.5, kc: 150, lathe_vc: 300, lathe_f: 0.2, doc_k: 1.0 },
  'MDF / plywood': { vc: 450, fz_k: 0.025, plunge: 0.5, kc: 120, lathe_vc: 300, lathe_f: 0.2, doc_k: 1.0 },
};
export const PLASMA = { // starting cut chart for an air plasma at 45 A class (the 1300PL has no cutter fitted yet)
  'Mild steel 1018/A36': { feed_by_t: [[1.5, 6000], [3, 3400], [6, 1600], [10, 800], [12, 600]], pierce_h: 3.8, cut_h: 1.5, delay: [[1.5, 0.1], [3, 0.3], [6, 0.6], [12, 1.2]], kerf: 1.5 },
  'Stainless 304': { feed_by_t: [[1.5, 5000], [3, 2800], [6, 1200], [10, 600]], pierce_h: 3.8, cut_h: 1.5, delay: [[1.5, 0.2], [3, 0.4], [6, 0.8], [10, 1.4]], kerf: 1.5 },
  'Aluminium 6061-T6': { feed_by_t: [[1.5, 7000], [3, 4200], [6, 2000], [10, 1000]], pierce_h: 3.8, cut_h: 1.5, delay: [[1.5, 0.1], [3, 0.3], [6, 0.5], [10, 1.0]], kerf: 1.7 },
};
const lerpTable = (tab, x) => { if (x <= tab[0][0]) return tab[0][1]; for (let i = 1; i < tab.length; i++) if (x <= tab[i][0]) { const [x0, y0] = tab[i - 1], [x1, y1] = tab[i]; return y0 + (y1 - y0) * (x - x0) / (x1 - x0); } return tab[tab.length - 1][1]; };
export const plasmaCut = (mat, t) => { const p = PLASMA[mat] ?? PLASMA['Mild steel 1018/A36']; return { feed: Math.round(lerpTable(p.feed_by_t, t)), delay: +lerpTable(p.delay, t).toFixed(2), pierce_h: p.pierce_h, cut_h: p.cut_h, kerf: p.kerf }; };

export const maxRpm = (m) => Math.max(...(m.spindle?.ranges ?? [{ max_rpm: 0 }]).map((r) => r.max_rpm));
export const minRpm = (m) => Math.min(...(m.spindle?.ranges ?? [{ min_rpm: 0 }]).map((r) => r.min_rpm));
const axisMax = (m, a) => m.axes.find((x) => x.name === a)?.vmax_mm_min ?? Infinity;

// Milling: tool {diameter, flutes, kind, hss?}; returns rpm, feed mm/min, plunge, chip load, Vc, MRR estimate (for woc x doc)
export function millFeeds(machine, material, tool, { woc = null, doc = null } = {}) {
  const M = MATERIALS[material] ?? MATERIALS['Aluminium 6061-T6'];
  const D = Math.max(tool.diameter ?? 6, 0.5); const z = tool.flutes ?? (tool.kind === 'drill' ? 2 : 3);
  let vc = M.vc * (tool.hss ? 0.4 : 1) * (tool.kind === 'drill' ? 0.6 : 1);
  let rpm = vc * 1000 / (Math.PI * D);
  const capped = Math.min(Math.max(rpm, minRpm(machine)), maxRpm(machine)); const limitedRpm = capped < rpm;
  rpm = Math.round(capped / 10) * 10; vc = Math.PI * D * rpm / 1000;
  let fz = M.fz_k * D; if (tool.kind === 'drill') fz *= 1.2 / z * 2; if (woc && woc < D / 2) fz *= Math.min(2, Math.sqrt(D / (2 * woc))); // chip thinning
  let feed = fz * z * rpm; const fmax = Math.min(axisMax(machine, 'X'), axisMax(machine, 'Y'));
  const limitedFeed = feed > fmax; feed = Math.round(Math.min(feed, fmax));
  const plunge = Math.round(Math.min(feed * M.plunge, axisMax(machine, 'Z')));
  const mrr = woc && doc ? (woc * doc * feed) / 1000 : null; // cm3/min
  const power_kw = mrr ? (mrr * M.kc) / 60000 : null;
  const notes = [];
  if (limitedRpm) notes.push(`spindle limit: ${Math.round(vc)} m/min instead of ${M.vc * (tool.hss ? 0.4 : 1)}`);
  if (limitedFeed) notes.push('feed limited by the axis maximum');
  if (power_kw && machine.spindle?.power_kw && power_kw > machine.spindle.power_kw * 0.8) notes.push(`needs ${power_kw.toFixed(2)} kW, near the ${machine.spindle.power_kw} kW spindle: lower the depth`);
  return { rpm, feed, plunge, fz: +(feed / (z * rpm)).toFixed(4), vc: Math.round(vc), mrr: mrr && +mrr.toFixed(2), power_kw: power_kw && +power_kw.toFixed(2), doc_suggest: +(D * M.doc_k).toFixed(2), notes };
}

// Turning: CSS (m/min), feed mm/rev, max rpm for the job diameter range
export function latheFeeds(machine, material, { finish = false, minDia = 5 } = {}) {
  const M = MATERIALS[material] ?? MATERIALS['Aluminium 6061-T6'];
  const vc = Math.round(M.lathe_vc * (finish ? 1.15 : 1));
  const f = +(M.lathe_f * (finish ? 0.5 : 1)).toFixed(3);
  const mx = maxRpm(machine); const rpmAtMin = vc * 1000 / (Math.PI * Math.max(minDia, 1));
  return { vc, f, maxRpm: Math.round(Math.min(mx, rpmAtMin)), doc: finish ? 0.25 : Math.max(0.5, Math.min(2, 3 * M.doc_k)) };
}
