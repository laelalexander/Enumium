// Nero Machine Logic - the setup sheet: everything the operator needs at the machine for one job, in the order
// they need it: start-up, material, workholding, work offset, tools (what to buy, how far out), fluid, oiling, safety.
import { toolAdvice, fluidFor, materialClass } from './feeds.js';
import { opKind } from './ops.js';
import { OPS, defaults } from './ops.js';

const WORKHOLD = {
  mill: 'Vise on the table, jaws trammed; stock on parallels so the deepest cut clears the parallels. Tighten, then tap the stock down.',
  router: 'Screw or clamp the stock to the spoilboard outside the cut path, or use the vacuum hold-down for sheet. Keep clamps clear of the tool path.',
  lathe: 'Grip the bar in the chuck with the stated length sticking out; tighten all jaws; close the chuck guard.',
  plasma: 'Lay the sheet flat on the slats, square to the table; clamp the ground to clean metal.',
};
const PPE = {
  mill: ['Safety glasses', 'No gloves, loose sleeves or jewellery near the spindle', 'Brush chips away with the spindle stopped, never by hand'],
  router: ['Safety glasses', 'Hearing protection', 'Dust collector running (starts with the spindle)'],
  lathe: ['Safety glasses or face shield', 'No gloves near the turning chuck', 'Take the chuck key out before starting'],
  plasma: ['Welding shade 5 or darker to watch the arc', 'Gloves and long sleeves', 'Ventilation on'],
};

// ctx: { tools, fn, results (buildProgram results), depthByTool {T: mm}, timeByOp [s], measured, need, program {name, lines, cycle_s} }
export function setupSheet(job, machine, ctx = {}) {
  const fam = machine.family; const tools = ctx.tools ?? {}; const fn = ctx.fn ?? {};
  const ops = job.ops.map((o, i) => { const p = { ...defaults(o.id), ...o.params }; const kind = OPS[o.id] ? opKind(o, p) : 'mill';
    const fl = ctx.results?.[i]?.fluid ?? (job.fluids === 'auto' && fam !== 'plasma' ? fluidFor(machine, job.material, kind, fn) : null);
    return { n: i + 1, name: o.label ?? OPS[o.id]?.name ?? o.id, tool: p.tool, kind, fluid: fl, time_s: ctx.timeByOp?.[i] ?? null }; });
  const used = [...new Set(ops.map((o) => o.tool).filter((t) => t > 0))].sort((a, b) => a - b);
  const toolRows = used.map((n) => { const t = tools[n] ?? {}; const depth = ctx.depthByTool?.[n] ?? null;
    return { n, description: t.description ?? '(not in the tool table)', kind: t.kind ?? null, diameter: t.diameter ?? t.dia ?? null, buy: toolAdvice(t, job.material, fam) ?? '',
      min_reach_mm: depth != null && fam !== 'lathe' ? +(depth + 3).toFixed(1) : null, ops: ops.filter((o) => o.tool === n).map((o) => o.n) }; });
  const lu = fn.lubrication;
  const oil = lu ? (lu.kind === 'manual oiler' ? `${lu.how} Oil: ${lu.oil}.` : `${lu.how} Grease: ${lu.oil}.`) : 'No way lubrication listed for this machine.';
  const fluids = [...new Set(ops.map((o) => o.fluid).filter(Boolean).map((f) => (f.mode === 'dry' ? 'none (dry)' : `${f.mode}: ${f.fluid}`)))];
  const s = job.stock; const size = s ? (fam === 'lathe' ? `round bar ${s.diameter} mm diameter, ${s.length} mm out of the chuck` : `${(s.max[0] - s.min[0]).toFixed(1)} x ${(s.max[1] - s.min[1]).toFixed(1)} x ${(s.max[2] - s.min[2]).toFixed(1)} mm`) : '';
  const wcs = fam === 'lathe' ? `${job.wcs}: Z0 on the finished front face, X on the spindle centre (diameter).`
    : fam === 'plasma' ? `${job.wcs}: X0 Y0 at the front-left corner of the sheet, Z0 on the sheet top.`
      : `${job.wcs}: X0 Y0 as drawn in the job (${s ? `stock from X ${s.min[0]} to ${s.max[0]}, Y ${s.min[1]} to ${s.max[1]}` : ''}), Z0 on the ${s && s.max[2] > 0 ? 'finished top face' : 'stock top face'}.`;
  return {
    title: job.title, machine: `${machine.make ?? ''} ${machine.model}`.trim(), material: job.material, material_class: materialClass(job.material),
    stock: { size, note: job.stockNote ?? null, measured: ctx.measured ?? null, need: ctx.need ?? null },
    workholding: job.note ?? WORKHOLD[fam], wcs, tools: toolRows, ops, fluids: fluids.length ? fluids : ['none (dry)'], oil,
    ppe: PPE[fam] ?? [], program: ctx.program ?? null,
  };
}
