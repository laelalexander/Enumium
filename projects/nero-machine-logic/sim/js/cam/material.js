// Nero Machine Logic - the operator's stock: what material it is (picked by group, then grade) and the sizes they
// measured, turned into the job's stock and checked against the stock the job was planned for.
import { MATERIALS } from './feeds.js';

export const MATERIAL_GROUPS = [
  { group: 'Wood', icon: 'wood', grades: ['MDF / plywood', 'Hardwood'] },
  { group: 'Plastic', icon: 'plastic', grades: ['Acetal (Delrin)', 'HDPE / UHMW'] },
  { group: 'Aluminium', icon: 'aluminium', grades: ['Aluminium 6061-T6', 'Aluminium cast'] },
  { group: 'Steel', icon: 'steel', grades: ['Mild steel 1018/A36', 'Alloy steel 4140'] },
  { group: 'Stainless steel', icon: 'stainless', grades: ['Stainless 304'] },
  { group: 'Brass', icon: 'brass', grades: ['Brass 360'] },
].map((g) => ({ ...g, grades: g.grades.filter((n) => MATERIALS[n]) }));
export const groupOf = (grade) => MATERIAL_GROUPS.find((g) => g.grades.includes(grade))?.group ?? null;
export const SHAPES = { mill: ['block', 'plate'], router: ['sheet', 'block'], plasma: ['sheet'], lathe: ['round bar'] };

// sizes of a job's stock as the operator would measure them
export function measureOf(job, family) {
  const s = job.stock; if (!s) return null;
  if (family === 'lathe') return { shape: 'round bar', diameter: s.diameter, length: s.length };
  const L = s.max[0] - s.min[0], W = s.max[1] - s.min[1], T = s.max[2] - s.min[2];
  return { shape: family === 'mill' ? (T < 13 ? 'plate' : 'block') : 'sheet', length: +L.toFixed(3), width: +W.toFixed(3), thickness: +T.toFixed(3) };
}
// the operator's measured sizes -> job.stock. Keeps the planned XY centre and the top face (work Z of the top).
export function stockFromMeasure(job, family, meas) {
  const s = job.stock;
  if (family === 'lathe') return { ...s, diameter: meas.diameter, length: meas.length };
  const cx = (s.min[0] + s.max[0]) / 2, cy = (s.min[1] + s.max[1]) / 2, top = s.max[2];
  return { min: [cx - meas.length / 2, cy - meas.width / 2, top - meas.thickness], max: [cx + meas.length / 2, cy + meas.width / 2, top] };
}
// compare what the operator has with what the job was planned for
export function checkMeasure(need, have, family) {
  const out = { ok: true, errors: [], warnings: [] }; if (!need || !have) return out;
  const dims = family === 'lathe' ? [['diameter', 'diameter'], ['length', 'length']] : [['length', 'length (X)'], ['width', 'width (Y)'], ['thickness', 'thickness']];
  for (const [k, label] of dims) {
    const n = +need[k], h = +have[k]; if (!(h > 0)) { out.errors.push(`Enter the measured ${label}`); continue; }
    if (h < n - 0.05) out.errors.push(`Too small: ${label} is ${(n - h).toFixed(1)} mm short (needs ${n.toFixed(1)} mm)`);
    else if (h > n + Math.max(25, n * 0.5)) out.warnings.push(`${label} is ${(h - n).toFixed(1)} mm more than planned: more cutting time; trim it first if you can`);
    else if (k === 'thickness' && h > n + 0.5) out.warnings.push(`${(h - n).toFixed(1)} mm thicker than planned: face the top down to ${n.toFixed(1)} mm or re-plan with this size`);
    else if (family === 'lathe' && k === 'diameter' && h > n + 0.5) out.warnings.push(`Bar is ${(h - n).toFixed(1)} mm larger than planned: the first passes take it down`);
  }
  out.ok = !out.errors.length; return out;
}
