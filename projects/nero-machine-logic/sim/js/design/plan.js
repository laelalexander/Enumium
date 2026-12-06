// Nero Machine Logic - from a design to machine jobs.
// analyseDesign() (features.js) says what the part is (prismatic, flat sheet, turned) and where its features are;
// this file picks the machines it fits, the stock, the setups, the tools and the operations, and returns ready
// jobs ({title, material, wcs, stock, ops, tools}) that the console builds into programs like any other job.
import { maxRpm } from '../cam/feeds.js';
import { makeRegion, depthInto } from '../cam/area.js';

const r3 = (v) => Math.round(v * 1000) / 1000;
const BARS = [6, 8, 10, 12, 12.7, 16, 19.05, 20, 22, 25, 25.4, 30, 31.75, 35, 38.1, 40, 45, 50, 50.8, 60, 63.5, 70, 76.2, 80, 90, 101.6];
const travel = (m, a) => (Array.isArray(m.axes) ? m.axes.find((x) => x.name === a) : m.axes?.[a])?.travel_mm ?? 0;

// ---------------------------------------------------------------- which machines can make it
export function suggestMachines(design, machines, material = '') {
  const out = [];
  const steel = /steel|stainless|iron/i.test(material);
  for (const m of machines) {
    let ok = false, why = '', score = 0, turn = false;
    if (design.frame === 'lathe') {
      const cap = (m.work?.swing_over_carriage_mm ?? 0);
      if (m.family === 'lathe') { ok = design.maxD + 2 <= cap && design.L + 15 <= travel(m, 'Z') - 20; why = ok ? `turned part, Ø${r3(design.maxD)} x ${r3(design.L)} mm fits` : design.maxD + 2 > cap ? `Ø${r3(design.maxD)} is over the ${cap} mm swing over the carriage` : `${r3(design.L)} mm long part is over the Z travel`; score = 100; }
      else if (m.family === 'mill') { ok = false; why = 'turned part: made on the lathe'; }
      else why = 'turned part: made on the lathe';
    } else {
      const sx = design.size[0] + 6, sy = design.size[1] + 6, H = design.H;
      if (m.family === 'lathe') { why = 'not a turned part'; }
      else if (m.family === 'plasma') {
        ok = design.cls.kind === 'sheet' && H <= 16 && !/wood|mdf|plastic|acrylic/i.test(material);
        why = ok ? `flat ${r3(H)} mm plate: plasma cut (no cutter fitted yet: dry run)` : design.cls.kind === 'sheet' ? 'plate material or thickness not for plasma' : 'not a flat through-cut part';
        score = ok ? (steel ? 90 : 40) : 0;
      } else if (m.family === 'mill' || m.family === 'router') {
        // the face mill overhangs the stock by its radius on every side
        const tx = travel(m, 'X'), ty = travel(m, 'Y'), tz = travel(m, 'Z'); const Rf = 27; const fit = (a, b) => a + 2 * Rf + 6 <= tx && b + 2 * Rf <= ty;
        ok = fit(sx, sy) && H + 30 < tz; if (!ok && fit(sy, sx) && H + 30 < tz) { ok = true; score -= 1; }
        turn = ok && !fit(sx, sy);
        why = ok ? `${r3(sx)} x ${r3(sy)} mm stock fits the ${tx} x ${ty} mm travel${turn ? ' turned 90 degrees' : ''}` : H + 30 >= tz ? `${r3(H)} mm tall part needs more than the ${tz} mm Z travel` : `${r3(sx)} x ${r3(sy)} mm stock is larger than the ${tx} x ${ty} mm travel`;
        const area = tx * ty; score += ok ? (m.family === 'mill' ? (steel ? 80 : 70) : (design.cls.kind === 'sheet' ? 75 : 50)) - area / 1e5 : 0;
        if (ok && m.family === 'router' && steel) { score = 5; why += ' (steel is not cut on the router)'; }
      }
    }
    out.push({ id: m.id, model: m.model, family: m.family, ok, why, score, turn });
  }
  return out.sort((a, b) => (b.ok - a.ok) || (b.score - a.score));
}

// ---------------------------------------------------------------- tools
function toolPicker(machine, tools) {
  const all = { ...tools }; const extra = {};
  const endmills = Object.entries(all).filter(([, t]) => t.kind === 'flat' && t.diameter > 0).map(([n, t]) => ({ n: +n, d: t.diameter })).sort((a, b) => b.d - a.d);
  const nextNo = () => { let n = 10; while (all[n]) n++; return n; };
  return {
    endmill(maxD) { return endmills.find((e) => e.d <= maxD) ?? endmills[endmills.length - 1]; },
    drill(d) {
      const hit = Object.entries(all).find(([, t]) => t.kind === 'drill' && Math.abs(t.diameter - d) < 0.01); if (hit) return +hit[0];
      const n = nextNo(); all[n] = extra[n] = { length: 100 + n, diameter: r3(d), kind: 'drill', description: `${r3(d)} mm drill` }; return n;
    },
    extra,
  };
}

// ---------------------------------------------------------------- mill / router
function millSetup(f, machine, tools, o, side) {
  // f = features in this setup's frame (top at Z0); side 'A' = from the top, 'B' = flipped
  const pick = toolPicker(machine, tools); const notes = [];
  const holes = f.holes.filter((h) => !h.cbore_of || true);
  // smallest pocket/hole that must be milled sets the end mill
  const firstD = pick.endmill(12).d;
  const milledHole = (h) => h.d >= 1.25 * firstD;
  let minFeat = Infinity;
  for (const b of f.bands) for (const l of b.loops) if (l.hole) {
    const xs = l.els.flatMap((e) => [e.a[0], e.b[0]]), ys = l.els.flatMap((e) => [e.a[1], e.b[1]]);
    const w = Math.min(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
    const isDrill = holes.some((h) => w <= h.d + 0.01 && w >= h.d - 0.01 && !milledHole(h));
    if (!isDrill && w > 6.5) minFeat = Math.min(minFeat, w);
  }
  const em = pick.endmill(Math.min(12, minFeat / 1.25)); const D = em.d;
  const isMilled = (h) => h.d >= 1.25 * D;
  const stock = o.stock; const sx0 = stock.min[0], sy0 = stock.min[1], sx1 = stock.max[0], sy1 = stock.max[1];
  const ops = [];
  if (stock.max[2] > 1e-6) ops.push({ id: 'face', label: `Face top to Z0`, params: { tool: 1, x0: sx0, x1: sx1, y0: sy0, y1: sy1, z_top: r3(stock.max[2]), z_end: 0, doc: Math.min(1, stock.max[2]), stepover: 70, z_clear: 10 } });
  const bands = f.bands.filter((b) => b.z_bottom >= o.zLimit - 1e-3);
  const drillHoles = holes.filter((h) => !isMilled(h) && o.holeHere(h));
  if (bands.length) ops.push({ id: 'part25d', label: `Clear and finish the part (${bands.length} depth band${bands.length > 1 ? 's' : ''})`, params: { tool: em.n, doc: Math.min(D, 3), stepover: 45, finish: 0.2, z_retract: 2, z_clear: 10, stock: [sx0, sy0, sx1, sy1], bands, skip: holes.filter((h) => !isMilled(h)).map((h) => ({ x: r3(h.x), y: r3(h.y), d: h.d })) } });
  // drilling, grouped by diameter, deepest first in each group
  const groups = new Map();
  for (const h of drillHoles) {
    if (h.cbore_of) { notes.push(`Ø${r3(h.d)} counterbore at X${r3(h.x)} Y${r3(h.y)} is smaller than the ${D} mm end mill: use a counterbore tool`); continue; }
    if (h.d > 13.5) notes.push(`Ø${r3(h.d)} hole is drilled in one step: consider a pilot drill`);
    const k = r3(h.d).toFixed(3); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(h);
  }
  for (const [k, hs] of groups) {
    const d = +k; const n = pick.drill(d); const deep = new Map();
    for (const h of hs) { const zb = h.through ? r3(-f.H - 0.5) : r3(h.z_bottom); const key = `${zb}|${h.through}`; if (!deep.has(key)) deep.set(key, []); deep.get(key).push(h); }
    for (const [key, list] of deep) {
      const [zb, thr] = key.split('|');
      ops.push({ id: 'drill', label: `Drill ${list.length} x Ø${d}${thr === 'true' ? ' through' : ` to Z${zb}`}`, params: { tool: n, cycle: (list[0].z_top - +zb) > 3 * d ? 'peck' : 'drill', pattern: 'list', points: list.map((h) => `${r3(h.x)},${r3(h.y)}`).join('; '), z_bottom: +zb, add_tip: thr === 'true', r_plane: 2, z_clear: 10, peck: d } });
    }
  }
  return { ops, tools: pick.extra, endmill: em, notes };
}

// material above the hole's top (a hole under an overhang cannot be drilled from this side)
function covered(f, h) {
  for (const b of f.bands) { if (b.z_bottom < h.z_top - 1e-3) continue; const R = makeRegion(b.loops); if (depthInto(R, [h.x, h.y], h.d / 2) < h.d / 2 - 0.02) return true; }
  return false;
}
export function millJobs(design, machine, tools, { material = 'Aluminium 6061-T6', name = 'Part', model0 = null, analyseB = null } = {}) {
  const f = design; const H = f.H; const notes = [...f.notes]; const margin = 3;
  const reach = f.reachTop; const through = reach <= -H + 1e-3;
  const hold = through ? 6 : 1; const top = 1;
  const bx = f.size[0] / 2 + margin, by = f.size[1] / 2 + margin;
  const stockA = { min: [r3(-bx), r3(-by), r3(-H - hold)], max: [r3(bx), r3(by), top] };
  const opensUp = (h) => f.upLevels.concat([0]).some((z) => Math.abs(z - h.z_top) < 1e-3) && !covered(f, h);
  const opensDown = (h) => [-H, ...f.downFloors].some((z) => Math.abs(z - h.z_bottom) < 1e-3);
  const A = millSetup(f, machine, tools, { stock: stockA, zLimit: reach, holeHere: (h) => opensUp(h) && (h.through || h.z_bottom >= reach - 1e-3) }, 'A');
  const jobs = [{ setup: 'A', title: `${name} - setup A (top)`, material, wcs: 'G54', coolant: false, fluids: 'auto', autoSetup: true, parallels: 10, stock: stockA, ops: A.ops, tools: A.tools, frame: 'A', floor: r3(reach),
    note: `Hold the ${r3(2 * bx)} x ${r3(2 * by)} x ${r3(H + hold + top)} mm block in the vise on parallels, ${hold} mm below the part. Work zero: top centre of the finished part (stock top is Z+${top}).` }];
  notes.push(...A.notes);
  const bottomHoles = f.holes.filter((h) => !opensUp(h) && opensDown(h));
  if (!through || bottomHoles.length || hold > 1) {
    const fb = (analyseB ?? design.analyseB)?.() ?? null;
    if (fb) {
      const zLimitB = through ? 0 : r3(-(H + reach));
      const stockB = { min: [r3(-bx), r3(-by), r3(-H)], max: [r3(bx), r3(by), hold] };
      const opensUpB = (h) => fb.upLevels.concat([0]).some((z) => Math.abs(z - h.z_top) < 1e-3) && !covered(fb, h);
      const B = millSetup(fb, machine, { ...tools, ...A.tools }, { stock: stockB, zLimit: zLimitB, holeHere: (h) => opensUpB(h) && bottomHoles.some((a) => Math.hypot(a.x - h.x, a.y + h.y) < 1e-3 && Math.abs(a.d - h.d) < 1e-3) }, 'B');
      if (through) B.ops = B.ops.filter((op) => op.id !== 'part25d');
      if (B.ops.length) {
        jobs.push({ setup: 'B', title: `${name} - setup B (flipped)`, material, wcs: 'G55', coolant: false, fluids: 'auto', autoSetup: true, parallels: 10, stock: stockB, ops: B.ops, tools: { ...A.tools, ...B.tools }, frame: 'B', floor: through ? 0 : zLimitB,
          note: through ? `Turn the part over (rotate about X), clamp it on its finished sides and face the ${hold} mm hold off. Work zero: centre of the part's bottom face.` : `Turn the part over (rotate about X). Work zero: centre of the part's bottom face. The first setup cut down to ${r3(-reach)} mm; this setup cuts the rest from the bottom.` });
        notes.push(...B.notes);
      }
    }
  }
  return { jobs, notes, endmill: A.endmill };
}

// ---------------------------------------------------------------- sheet (plasma or router through-cut)
export function sheetJobs(design, machine, tools, { material = 'Mild steel 1018/A36', name = 'Part' } = {}) {
  const f = design; const H = r3(f.H); const loops = f.bands[0]?.loops ?? []; const notes = [...f.notes.filter((n) => !/sloped/.test(n))];
  const sx = f.size[0], sy = f.size[1];
  if (machine.family === 'plasma') {
    const m = 20; const stock = { min: [0, 0, -H], max: [r3(sx + 2 * m), r3(sy + 2 * m), 0] };
    const small = f.holes.filter((h) => h.d < 1.5 * H); if (small.length) notes.push(`${small.length} hole(s) smaller than 1.5 x the plate thickness cut poorly with plasma: drill them after cutting`);
    return { jobs: [{ setup: 'A', title: `${name} - plasma cut`, material, wcs: 'G54', autoSetup: true, stock, frame: 'sheet', shift: [r3(sx / 2 + m), r3(sy / 2 + m)],
      ops: [{ id: 'pdxf', label: `Cut ${loops.length} contour(s) from the design`, params: { chains: loops.map((l) => ({ els: l.els, hole: l.hole })), dx0: r3(sx / 2 + m), dy0: r3(sy / 2 + m), thickness: H, z_clear: 15 } }], tools: {},
      note: `Plate ${r3(sx + 2 * m)} x ${r3(sy + 2 * m)} x ${H} mm, square to the front-left corner. Work zero: front-left corner of the plate.` }], notes };
  }
  const pick = toolPicker(machine, tools); const em = pick.endmill(machine.family === 'router' ? 6.5 : 10); const D = em.d;
  const m = Math.max(10, 2 * D); const stock = { min: [r3(-sx / 2 - m), r3(-sy / 2 - m), -H], max: [r3(sx / 2 + m), r3(sy / 2 + m), 0] };
  const drill = f.holes.filter((h) => h.d < 1.6 * D);
  const ops = [];
  const groups = new Map(); for (const h of drill) { const k = r3(h.d); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(h); }
  for (const [d, hs] of groups) ops.push({ id: 'drill', label: `Drill ${hs.length} x Ø${d} through`, params: { tool: pick.drill(d), cycle: 'peck', pattern: 'list', points: hs.map((h) => `${r3(h.x)},${r3(h.y)}`).join('; '), z_bottom: r3(-H - 0.5), add_tip: true, r_plane: 2, z_clear: 10, peck: d } });
  ops.push({ id: 'designprofile', label: `Cut out ${loops.length} contour(s), tabs on the outside`, params: { tool: em.n, chains: loops.map((l) => ({ els: l.els, hole: l.hole })), skip: drill.map((h) => ({ x: r3(h.x), y: r3(h.y), d: h.d })), z_top: 0, z_bottom: r3(-H - 0.3), doc: r3(Math.min(D, H / Math.ceil(H / D))), finish: 0.2, tabs: 4, tab_h: Math.min(2, r3(H / 3)), tab_w: 6, z_clear: 10 } });
  return { jobs: [{ setup: 'A', title: `${name} - cut out`, material, wcs: 'G54', autoSetup: true, stock, frame: 'sheet', ops, tools: pick.extra,
    note: `Sheet ${r3(sx + 2 * m)} x ${r3(sy + 2 * m)} x ${H} mm on the spoilboard. Work zero: centre of the part, top of the sheet. Cut the tabs after.` }], notes };
}

// ---------------------------------------------------------------- lathe
export function latheJobs(design, machine, tools, { material = 'Aluminium 6061-T6', name = 'Part' } = {}) {
  const f = design; const notes = [...f.notes]; const L = f.L; const partW = tools[2]?.width ?? 2;
  const bar = BARS.find((b) => b >= f.maxD + 1.5) ?? Math.ceil(f.maxD + 3); const grip = Math.max(20, Math.min(40, bar));
  const stock = { diameter: bar, length: r3(L + 1 + partW + 3), z_face: 1 };
  const ops = [{ id: 'lface', label: 'Face the bar end', params: { stock_dia: bar, z_start: 1, z_end: 0, doc: 0.5 } }];
  const od = f.od.filter((s) => s.kind === 'cylinder').map((s) => ({ ...s, d: r3(2 * s.r0) })).sort((a, b) => b.z0 - a.z0);
  const zPart = r3(-L);
  // shoulders: for each diameter (largest first) turn from the face to the first larger section
  const diams = [...new Set(od.map((s) => s.d))].sort((a, b) => b - a); let cur = bar;
  for (const d of diams) {
    if (d >= cur - 1e-6) continue;
    const firstLarger = od.find((s) => s.d > d + 1e-3); const zEnd = firstLarger ? r3(firstLarger.z0) : r3(zPart - partW - 0.5);
    const facing = od.filter((s) => s.d < d - 1e-3 && s.z0 > (firstLarger?.z0 ?? -1e9)); void facing;
    if (zEnd >= -0.05) continue;
    ops.push({ id: 'turn', label: `Turn Ø${d} to Z${zEnd}`, params: { stock_dia: r3(cur), final_dia: d, z_start: 0, z_end: zEnd, doc: 1, finish: 0.2 } }); cur = d;
  }
  // grooves: a section smaller than one nearer the face
  for (const s of od) if (od.some((o) => o.z0 > s.z0 + 1e-3 && o.d > s.d + 1e-3)) ops.push({ id: 'groove', label: `Groove Ø${s.d}`, params: { stock_dia: r3(Math.max(...od.filter((o) => o.z0 > s.z0).map((o) => o.d))), final_dia: s.d, z: r3(s.z1 + partW), width: r3(s.z0 - s.z1) } });
  // 45 degree chamfers at the face end of a diameter
  for (const c of f.od.filter((s) => s.kind === 'cone')) {
    const dz = c.z0 - c.z1, dr = Math.abs(c.r1 - c.r0); const big = 2 * Math.max(c.r0, c.r1);
    if (Math.abs(dz - dr) < 0.02 && c.r1 > c.r0) { if (c.z1 > zPart + 0.01) ops.push({ id: 'chamfer', label: `Chamfer ${r3(dz)} x 45 on Ø${r3(big)}`, params: { dia: r3(big), z: r3(c.z0), size: r3(dz), kind: 'chamfer' } }); }
    else if (Math.abs(dz - dr) < 0.02) notes.push(`chamfer ${r3(dz)} mm at the back (Z${r3(c.z1)}) is cut after parting off, in a second chucking`);
    else notes.push(`taper from Ø${r3(2 * c.r0)} to Ø${r3(2 * c.r1)} is not turned automatically yet (straight turned to the larger diameter)`);
  }
  // bores
  if (f.id.length) {
    const minId = 2 * Math.min(...f.id.map((s) => Math.min(s.r0, s.r1))); const deep = Math.min(...f.id.map((s) => s.z1));
    const dr = tools[5]?.dia ?? 10;
    if (minId >= dr - 0.05) {
      ops.push({ id: 'ldrill', label: `Drill Ø${dr} to Z${r3(deep)}`, params: { tool: 5, z_start: 0, z_end: r3(Math.max(deep - (minId > dr + 0.05 ? 0 : 0), zPart - 1)), peck: 3 } });
      if (minId > dr + 0.3) ops.push({ id: 'bore', label: `Bore Ø${r3(minId)}`, params: { tool: 4, stock_dia: dr, final_dia: r3(minId), z_start: 0, z_end: r3(deep + 0.1) } });
    } else notes.push(`bore Ø${r3(minId)} is smaller than the ${dr} mm drill: drill it with a smaller drill`);
  }
  ops.push({ id: 'part', label: `Part off at Z${zPart}`, params: { stock_dia: bar, z: zPart, max_rpm: Math.min(1500, maxRpm(machine)) } });
  return { jobs: [{ setup: 'A', title: `${name} - turn`, material, wcs: 'G54', coolant: true, fluids: 'auto', autoSetup: true, stock, frame: 'lathe', ops, tools: {}, zReach: r3(zPart - partW - 1),
    note: `Bar Ø${bar} mm, ${stock.length} mm out of the chuck plus at least ${grip} mm gripped (saw ${r3(stock.length + grip)} mm). Work zero: the faced end, on the spindle axis.` }], notes };
}

// ---------------------------------------------------------------- entry
// analyse a design for one machine (analyse(opts) -> design): turned 90 degrees on the table when it only fits that way
export function analyseFor(analyse, machine, material) {
  let d = analyse(machine.family === 'lathe' ? {} : { prefer: 'mill' });
  if (machine.family !== 'lathe' && d.frame === 'mill') { const s = suggestMachines(d, [machine], material)[0]; if (s?.turn) d = analyse({ prefer: 'mill', spin: 1 }); }
  return d;
}
export function designToJobs(design, machine, tools, opts = {}) {
  if (design.frame === 'lathe') { if (machine.family !== 'lathe') throw new Error('this is a turned part: pick the lathe (or open it as a milled part)'); return latheJobs(design, machine, tools, opts); }
  if (machine.family === 'lathe') throw new Error('this part is not turned: pick a mill, the router or the plasma table');
  if (machine.family === 'plasma') { if (design.cls.kind !== 'sheet') throw new Error('only flat through-cut parts go on the plasma table'); return sheetJobs(design, machine, tools, opts); }
  if (design.cls.kind === 'sheet' && machine.family === 'router') return sheetJobs(design, machine, tools, opts);
  return millJobs(design, machine, tools, opts);
}
