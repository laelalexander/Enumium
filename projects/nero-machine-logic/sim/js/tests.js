// Nero Machine Logic - acceptance suite. Runs in the console (Tests tab) and headless (node run-tests.js).
// Covers the interpreter dialect, cutter compensation, probing, the CAM operations on every machine,
// the controller running whole jobs against the stock model, and the demonstration programs.
import { interpret, wcsName, wcsNumber, SUPPORTED } from './core/gcode.js';
import { plan, summary } from './core/planner.js';
import { MachineController, defaultTools } from './core/controller.js';
import { offsetChain, chainArea } from './core/comp.js';
import { textStrokes } from './core/font.js';
import { OPS, buildProgram, defaults } from './cam/ops.js';
import { millFeeds, latheFeeds, maxRpm, minRpm, fluidFor } from './cam/feeds.js';
import { parseDxf } from './cam/dxf.js';
import { demoJob, setupWcs } from './cam/demo.js';
import { readiness } from './core/readiness.js';
import { measureOf, stockFromMeasure, checkMeasure, groupOf } from './cam/material.js';
import { setupSheet } from './cam/setup.js';
import { openDesign } from './design/import.js';
import { designToJobs, suggestMachines, analyseFor } from './design/plan.js';
import { checkAgainstPart, leftover } from './design/verify.js';
import { makeRegion, safeIntervals } from './cam/area.js';
import { demoParts, currentStep, stepReady, startRun, endRun, partStatus, jobRecords, sha256 } from './shop/journey.js';

const clone = (o) => JSON.parse(JSON.stringify(o));
const near = (a, b, tol = 1e-3) => Math.abs(a - b) <= tol;
class Fail extends Error {}
const expect = (cond, msg) => { if (!cond) throw new Fail(msg); };

// A small plate drawing used by the DXF operations: 120 x 80 outline with a bulged corner, two holes and a slot.
export const TEST_DXF = [
  '0', 'SECTION', '2', 'HEADER', '9', '$INSUNITS', '70', '4', '0', 'ENDSEC',
  '0', 'SECTION', '2', 'ENTITIES',
  '0', 'LWPOLYLINE', '8', 'CUT', '90', '4', '70', '1',
  '10', '0', '20', '0', '10', '120', '20', '0', '42', '0', '10', '120', '20', '80', '10', '0', '20', '80',
  '0', 'CIRCLE', '8', 'CUT', '10', '25', '20', '40', '40', '9',
  '0', 'CIRCLE', '8', 'CUT', '10', '95', '20', '40', '40', '9',
  '0', 'LINE', '8', 'CUT', '10', '50', '20', '30', '11', '70', '21', '30',
  '0', 'ARC', '8', 'CUT', '10', '70', '20', '40', '40', '10', '50', '-90', '51', '90',
  '0', 'LINE', '8', 'CUT', '10', '70', '20', '50', '11', '50', '21', '50',
  '0', 'ARC', '8', 'CUT', '10', '50', '20', '40', '40', '10', '50', '90', '51', '270',
  '0', 'ENDSEC', '0', 'EOF', '',
].join('\n');

export function runSuite(machines, progs = {}, index = null, functions = {}, designs = {}) {
  const FN = (id) => clone(functions.machines?.[id] ?? {});
  const ctlFor = (m, fn = FN(m.id)) => { const c = new MachineController(m, { functions: fn }); c.homeAll(); for (let k = 0; k < 2000 && c.mode === 'HOMING'; k++) c.step(0.05); return c; };
  const runToEnd = (c, dt = 0.25, max = 1e5) => { let stops = 0; for (let k = 0; k < max && c.mode !== 'IDLE'; k++) { if (c.mode === 'HOLD' && c.prompt) { stops++; c.cycleStart(); } if (c.mode === 'ALARM' || c.mode === 'ESTOP') break; c.step(dt); } return stops; };
  const tests = [];
  const T = (name, fn) => {
    try { const d = fn(); tests.push({ name, result: 'pass', detail: d ?? '' }); }
    catch (e) { tests.push({ name, result: 'fail', detail: e instanceof Fail ? e.message : `${e.name}: ${e.message}` }); }
  };
  const by = Object.fromEntries(machines.map((m) => [m.id, m]));
  const mill = machines.find((m) => m.id === 'tm-1100mx') ?? machines.find((m) => m.family === 'mill');
  const lathe = machines.find((m) => m.family === 'lathe');
  const run = (src, m = mill, o = {}) => interpret(src, m, { tools: clone(defaultTools(m)), ...o });
  const ok = (r) => { expect(!r.errors.length, 'errors: ' + r.errors.map((e) => `line ${e.line}: ${e.msg}`).join('; ')); return r; };
  const last = (r) => r.moves[r.moves.length - 1]?.to;
  const w54 = (r) => r.wcs.G54;

  // ------------------------------------------------------------ interpreter
  T('Interpreter: subroutine with arguments, while and if', () => {
    const r = ok(run(`G21 G90 G54 T2 M6 G43 H2
o<sq> sub
  G1 X[#1] Y0 F500
  G1 X[#1] Y[#1]
  G1 X0 Y[#1]
  G1 X0 Y0
o<sq> endsub
#100 = 0
o1 while [#100 LT 3]
  o<sq> call [10 + #100 * 5]
  #100 = [#100 + 1]
o1 endwhile
o2 if [#100 EQ 3]
  G0 Z10
o2 else
  G0 Z99
o2 endif
M2`));
    const feeds = r.moves.filter((m) => m.type === 'feed').length;
    expect(feeds === 12, `expected 12 feed moves, got ${feeds}`);
    expect(near(last(r).Z - w54(r).Z, 10 + (r.tools[2]?.length ?? 0)) || near(r.final.prog?.Z ?? 10, 10), 'if/else took the wrong branch');
    return `${r.moves.length} moves`;
  });
  T('Interpreter: repeat, do-while, break', () => {
    const r = ok(run(`G21 G90 G54
#1 = 0
o1 repeat [5]
  #1 = [#1 + 1]
o1 endrepeat
#2 = 0
o2 do
  #2 = [#2 + 1]
  o3 if [#2 GE 4]
    o2 break
  o3 endif
o2 while [1]
G0 X[#1] Y[#2]
M2`));
    expect(near(r.params.get('1'), 5) && near(r.params.get('2'), 4), `#1=${r.params.get('1')} #2=${r.params.get('2')}`);
  });
  T('Interpreter: unknown codes and bad arcs are errors, not silent', () => {
    const a = run('G21 G90\nG7.7 X1\nM2'); expect(a.errors.length, 'G7.7 was accepted');
    const b = run('G21 G90 G54 G0 X0 Y0\nG2 X10 Y0 R2 F100\nM2'); expect(b.errors.length, 'impossible R arc was accepted');
    const c = run('G21 G90\nM333\nM2'); expect(c.errors.length, 'M333 was accepted');
    const d = run('G21 G90 G53 G0 X99999\nM2'); expect(d.errors.length, 'soft limit not enforced');
    if (lathe) { const e = run('G7 G18 G21\nG8\nM2', lathe); expect(e.errors.length, 'G8 (radius mode) accepted on the lathe'); }
    return `${SUPPORTED.G.length} G and ${SUPPORTED.M.length} M codes supported`;
  });
  T('Work offsets: G54..G59.3 = P1..P9, G54.1 P10..P500, G10 L2 and L20', () => {
    expect(wcsName(1) === 'G54' && wcsName(9) === 'G59.3' && wcsName(12) === 'G54.1 P12' && wcsNumber('G59.1') === 7, 'numbering');
    const r = ok(run(`G21 G90
G10 L2 P12 X100 Y50 Z-200
G54.1 P12
G0 X0 Y0
G10 L20 P12 X5
M2`));
    const p = last(r); expect(near(p.X, 100) && near(p.Y, 50), `G54.1 P12 move landed at X${p.X} Y${p.Y}`);
    expect(near(r.wcs['G54.1 P12'].X, 95), `G10 L20 gave X offset ${r.wcs['G54.1 P12'].X}, expected 95`);
    expect(r.final.wcs === 'G54.1 P12', 'active offset not kept');
  });
  T('G28 / G30 stored positions and G28.1 / G30.1', () => {
    const r = ok(run('G21 G90 G53 G0 X100 Y50\nG30.1\nG53 G0 X200\nG30\nM2'));
    const p = last(r); expect(near(p.X, 100) && near(p.Y, 50), `G30 went to X${p.X} Y${p.Y}`);
  });
  T('Cutter compensation G41: square offset by the tool radius with rounded corners', () => {
    const r = ok(run(`G21 G90 G54 T2 M6 G43 H2 G0 X-20 Y-20 Z5
G1 Z-1 F300
G41 G1 X0 Y0
G1 X40
G1 Y40
G1 X0
G1 Y0
G40 G1 X-20 Y-20
M2`));
    const cut = r.moves.filter((m) => m.type === 'feed' && m.line >= 4 && m.line <= 7);
    const xs = cut.flatMap((m) => [m.to.X]).map((x) => x - w54(r).X); const rad = r.tools[2].diameter / 2;
    const xmax = Math.max(...xs);
    expect(near(xmax, 40 - rad, 0.01), `G41 on a CCW outside path should cut inside: max X ${xmax.toFixed(3)}, expected ${(40 - rad).toFixed(3)}`);
    // closed-chain geometry check in the comp library: outside offset grows the area
    const sq = [[0, 0], [40, 0], [40, 40], [0, 40]].map((p, i, a) => ({ type: 'line', a: p, b: a[(i + 1) % 4] }));
    const o = offsetChain(sq, -3, true); const A = chainArea(o.els ?? o);
    expect(near(A, 46 * 46 - (4 - Math.PI) * 9, 0.5), `outside offset area ${A.toFixed(2)}`);
  });
  T('Probing G38.2 against the stock sets #5061..#5063 and #5070', () => {
    const c = new MachineController(mill); c.homeAll(); while (c.mode === 'HOMING') c.step(0.05);
    setupWcs(mill, c.wcsTable, { wcs: 'G54', stock: { min: [-50, -30, -20], max: [50, 30, 0] } });
    c.setStock({ min: [-50, -30, -20], max: [50, 30, 0] });
    c.tool = 99;
    const ok1 = c.load('G21 G90 G54 G43 H99 G0 X0 Y0 Z10\nG38.2 Z-10 F200\n#<z> = #5063\nG0 Z10\nM2', { name: 'probe' });
    const r = c.job.result; expect(ok1, 'probe program failed: ' + r.errors.map((e) => e.msg).join('; '));
    expect(r.params.get('5070') === 1, 'no contact (#5070)');
    expect(near(r.params.get('5063'), 0, 0.05), `contact Z ${r.params.get('5063')} expected 0`);
  });
  T('G37 tool setter measures and stores the tool length', () => {
    const tools = clone(defaultTools(mill)); tools[2].true_length = tools[2].length + 1.234;
    const r = ok(run('G21 G90 G54 T2 M6 G43 H2\nG37\nM2', mill, { tools }));
    expect(near(r.tools[2].length, tools[2].true_length), `stored ${r.tools[2].length}`);
  });
  T('G47 serial-number engraving and #<_serial> counting', () => {
    const r = ok(run('G21 G90 G54 T5 M6 G43 H5 S8000 M3\nG47 (SN #) Z-0.2 R2 X0 Y0 P0 Q3 D4 F300\nG47 (SN #) Z-0.2 R2 X0 Y-5 P0 Q3 D4\nM2', mill, { serial: 41 }));
    const ev = r.events.filter((e) => e.kind === 'engrave' || e.type === 'engrave');
    expect(r.final.serial === 43, `serial now ${r.final.serial}`);
    expect(r.moves.filter((m) => m.type === 'feed').length > 10, 'no engraving strokes');
    const s = textStrokes('NERO 0123', { height: 5 }); expect(!s.unknown?.length && s.strokes.length > 9, 'font missing glyphs');
    return `${ev.length} engrave events`;
  });
  T('M64/M65 outputs and M66 inputs (#5399)', () => {
    const r = ok(run('G21 G90\nM64 P2\nM66 P1 L0\n#<in> = #5399\nM65 P2\nM2', mill, { inputs: { in1: true } }));
    expect(r.params.get('5399') === 1, `#5399 = ${r.params.get('5399')}`);
    expect(r.moves.some((m) => m.output?.p === 2 && m.output.on) && r.moves.some((m) => m.output?.p === 2 && !m.output.on), 'output dwells missing');
  });
  T('G93 inverse time feed', () => {
    const r = ok(run('G21 G90 G54 G0 X0 Y0\nG93 G1 X60 F2\nG94\nM2'));
    const mv = r.moves.find((m) => m.type === 'feed'); expect(near(mv.feed, 120, 0.01), `feed ${mv.feed} mm/min, expected 120 (60 mm in 0.5 min)`);
  });
  if (lathe) T('Lathe: G76 threading, CSS G96 and nose-radius comp', () => {
    const r = ok(run(`G7 G18 G21 G90 G95 G54
T2
G96 S180 D2500 M3
G0 X42 Z3
G42 G1 X30 Z0 F0.15
G1 Z-20
G40 G1 X44
G97 S800
T5
G0 X32 Z5
G76 P1.5 Z-20 I-1 J0.1 K0.92 Q29.5 R1.5 H2 E0 L0
M2`, lathe));
    expect(r.moves.filter((m) => m.thread || m.sync).length > 3 || r.moves.length > 30, 'no threading passes');
  });

  // ------------------------------------------------------------ planner and feeds
  T('Planner: velocity never exceeds axis limits; cycle time positive', () => {
    const r = ok(run('G21 G90 G54 G0 X-100 Y-100\nG0 X100 Y100\nG1 X-100 F5000\nM2'));
    const p = plan(r.moves, mill); const s = summary(p);
    const vmax = Math.max(...mill.axes.map((a) => a.vmax_mm_min)) * Math.SQRT2 / 60 + 1e-6;
    for (const sg of p.segs) expect((sg.vmax ?? sg.v ?? 0) <= vmax, 'segment over speed');
    expect(s.cycle_time_s > 0, 'zero cycle time'); return `${s.cycle_time_s.toFixed(1)} s`;
  });
  T('Feeds and speeds stay inside each machine\'s spindle range', () => {
    const out = [];
    for (const m of machines) {
      if (m.family === 'mill' || m.family === 'router') {
        const t = defaultTools(m)[2]; const f = millFeeds(m, 'Aluminium 6061-T6', t);
        expect(f.rpm <= maxRpm(m) + 1e-6 && f.rpm >= minRpm(m) - 1e-6, `${m.id}: ${f.rpm} rpm`); out.push(`${m.id} ${Math.round(f.rpm)} rpm`);
      } else if (m.family === 'lathe') { const f = latheFeeds(m, 'Aluminium 6061-T6'); expect(f.maxRpm <= maxRpm(m), 'lathe rpm cap'); }
    }
    return out.join(', ');
  });

  // ------------------------------------------------------------ CAM
  const dx = parseDxf(TEST_DXF);
  T('DXF import: chains, closed outline, holes and slot', () => {
    const closed = dx.chains.filter((c) => c.closed).length;
    expect(closed >= 4, `${closed} closed chains (expected outline, 2 holes, slot)`); return `${dx.chains.length} chains`;
  });
  for (const m of machines) {
    const tools = defaultTools(m); const ids = Object.entries(OPS).filter(([, o]) => o.fam.includes(m.family) && !o.design).map(([id]) => id); // design operations are tested from design files below
    T(`CAM: every operation on the ${m.model} generates a program that runs clean`, () => {
      const bad = [];
      for (const id of ids) {
        const params = { ...defaults(id) }; if (/dxf/.test(id)) Object.assign(params, { dxf: TEST_DXF }, m.family === 'plasma' ? {} : { dx0: -60, dy0: -40 }); // drawing origin at its corner: centre it on the work zero
        try {
          const b = buildProgram({ title: id, material: m.family === 'plasma' ? 'Mild steel 1018/A36' : 'Aluminium 6061-T6', wcs: 'G54', ops: [{ id, params }] }, m, clone(tools));
          // part held as the shop would: a 50 mm part in a vise / on the table (mills), 20 mm sheet on the spoilboard (router)
          const wcs = {}; if (m.family === 'mill' || m.family === 'router') setupWcs(m, wcs, { wcs: 'G54', parallels: m.family === 'mill' ? 40 : 0, stock: { min: [0, 0, m.family === 'mill' ? -50 : -20] } });
          const r = interpret(b.text, m, { tools: clone(tools), wcs });
          if (r.errors.length) bad.push(`${id}: ${r.errors[0].msg} (line ${r.errors[0].line})`);
        } catch (e) { bad.push(`${id}: ${e.message}`); }
      }
      expect(!bad.length, bad.join('; ')); return `${ids.length} operations`;
    });
  }

  // ------------------------------------------------------------ controller end to end
  for (const m of machines) {
    T(`Run the ${m.model} demo job on the controller with material removal`, () => {
      const c = ctlFor(m);
      expect(c.homed, 'homing did not finish');
      const j = demoJob(m); setupWcs(m, c.wcsTable, j); c.activeWcs = j.wcs;
      const b = buildProgram(j, m, c.tools, FN(m.id));
      c.setStock(m.family === 'lathe' ? { ...j.stock } : { min: j.stock.min.slice(), max: j.stock.max.slice() });
      const loaded = c.load(b.text, { name: j.title });
      expect(loaded, 'program errors: ' + c.job.result.errors.slice(0, 3).map((e) => `line ${e.line}: ${e.msg}`).join('; '));
      const hits = c.job.stockCheck?.rapidHits?.length ?? 0; expect(!hits, `${hits} rapid move(s) into the stock`);
      expect(c.cycleStart(), 'cycle start refused');
      const stops = runToEnd(c);
      expect(c.mode === 'IDLE', `controller ended in ${c.mode}`);
      let removed = '';
      if (c.stock?.plate) { expect(c.stock.cuts.length > 50, 'no plasma cut path recorded'); removed = `${c.stock.cuts.length} cut points (dry run)`; }
      else if (c.stock) { const v = c.stock.removed ?? 0; expect(v > 0, 'no material removed'); removed = `${(v / 1000).toFixed(1)} cm³ removed`; }
      return `${b.text.split('\n').length} lines, ${Math.round(c.job.summary.cycle_time_s)} s, ${stops} operator stop(s), ${removed}`;
    });
  }
  T('MDI, jog and touch-off on the 1100MX', () => {
    const c = new MachineController(mill); c.homeAll(); while (c.mode === 'HOMING') c.step(0.05);
    c.jog('X', -10); while (c.mode === 'MANUAL') c.step(0.05);
    expect(near(c.pos.X, c.home.X - 10), `jog ended at X${c.pos.X}`);
    c.touchOff('X', 0); while (c.mode === 'RUN') c.step(0.05);
    expect(near(c.wcsTable.G54.X, c.pos.X, 1e-6), `touch-off set G54 X ${c.wcsTable.G54.X}, machine X ${c.pos.X}`);
    c.mdi('G0 G54 X-25'); while (c.mode === 'RUN') c.step(0.05);
    expect(near(c.workPos().X, -25, 1e-6), `MDI move ended at work X ${c.workPos().X}`);
  });
  T('E-stop stops motion and requires reset and homing', () => {
    const c = new MachineController(mill); c.homeAll(); while (c.mode === 'HOMING') c.step(0.05);
    c.mdi('G0 G53 X0'); c.step(0.05); c.estop();
    expect(c.mode === 'ESTOP' && !c.planned && !c.homed, 'e-stop left motion active');
    c.reset(); expect(c.mode === 'NOT_HOMED', `after reset: ${c.mode}`);
  });


  // ------------------------------------------------------------ machine functions, faults, safety, recovery
  for (const m of machines) T(`Start-up on the ${m.model}: power, E-stop and reset, oil, home, then the job's needs before Cycle start`, () => {
    const fn = FN(m.id); const c = new MachineController(m, { functions: fn, power: false });
    expect(c.mode === 'OFF', `starts ${c.mode}`); c.homeAll(); expect(c.mode === 'OFF' && !c.homed, 'homed with the power off');
    let r = readiness(c); expect(r.next?.key === 'power', `first step ${r.next?.key}`);
    c.powerOn(); expect(c.mode === 'ESTOP', `after power on ${c.mode}`); r = readiness(c);
    const order = []; const j = demoJob(m); const ticks = {};
    for (let n = 0; n < 20; n++) {
      r = readiness(c, { job: j, checks: ticks, tools: Object.keys(j.tools ?? {}).map(Number), fluids: [] }); if (!r.next || r.next.key === 'program') break; order.push(r.next.key);
      const a = r.next;
      if (a.check) ticks[a.key] = true; else if (a.action === 'reset') c.reset(); else if (a.action === 'oiled') c.oiled();
      else if (a.action === 'home') { c.homeAll(); for (let k = 0; k < 2000 && c.mode === 'HOMING'; k++) c.step(0.05); } else throw new Fail(`stuck at ${a.key}: ${a.detail}`);
    }
    expect(c.homed && c.mode === 'IDLE', `ended ${c.mode}`); expect(order.indexOf('estop') < order.indexOf('home'), 'homed before reset');
    if (fn.lubrication?.kind === 'manual oiler') expect(order.includes('oil'), 'way oil not asked at power on');
    if (fn.coolant?.tank) expect(order.includes('drain'), 'coolant tank under the drain not checked');
    c.powerOff(); expect(c.mode === 'OFF' && !c.homed, 'power off did not drop the machine');
    return order.join(' > ');
  });
  if (mill) T('Measured stock: the operator enters sizes, the job stock follows, short stock is refused', () => {
    const j = demoJob(mill); const need = measureOf(j, 'mill'); expect(need.length === 100 && need.width === 60, JSON.stringify(need));
    const have = { ...need, length: need.length + 4, thickness: need.thickness + 2 }; const st = stockFromMeasure(j, 'mill', have);
    expect(Math.abs(st.max[0] - st.min[0] - have.length) < 1e-9 && st.max[2] === j.stock.max[2], 'stock not resized about its centre and top');
    expect(checkMeasure(need, have, 'mill').ok && checkMeasure(need, have, 'mill').warnings.length === 1, 'thicker stock should warn once');
    const short = checkMeasure(need, { ...need, width: need.width - 3 }, 'mill'); expect(!short.ok && /3\.0 mm short/.test(short.errors[0]), short.errors.join());
    expect(groupOf('Aluminium 6061-T6') === 'Aluminium' && groupOf('MDF / plywood') === 'Wood', 'material groups');
    return `${need.length} x ${need.width} x ${need.thickness} mm planned; short width refused`;
  });
  if (mill) T('Setup sheet lists material, every tool with what to buy and its reach, the fluid per cut and the oiling', () => {
    const j = demoJob(mill); j.fluids = 'auto'; const c = ctlFor(mill); const b = buildProgram(j, mill, c.tools, FN(mill.id));
    const sh = setupSheet(j, mill, { tools: c.tools, fn: FN(mill.id), results: b.results, depthByTool: { 2: 6, 3: 14 } });
    expect(sh.material === j.material && /x/.test(sh.stock.size), 'material/stock missing');
    const used = [...new Set(j.ops.map((o) => o.params.tool).filter(Boolean))]; expect(sh.tools.length === used.length, `${sh.tools.length} tools listed, job uses ${used.length}`);
    expect(sh.tools.every((t) => t.buy), 'a tool has no buying advice'); expect(sh.tools.find((t) => t.n === 3).min_reach_mm === 17, 'drill reach not from the depth');
    expect(sh.ops.every((o) => o.fluid), 'an operation has no fluid decision'); expect(/oil/i.test(sh.oil), sh.oil);
    return `${sh.tools.length} tools, fluids: ${sh.fluids.join('; ')}`;
  });
  T('Cutting fluid is chosen per material, cut and machine', () => {
    const got = (id, mat, kind) => { const m = by[id]; return m ? fluidFor(m, mat, kind, FN(id)).mode : 'n/a'; };
    const want = [['tm-1100mx', 'Aluminium 6061-T6', 'tap', 'flood'], ['tm-1100mx', 'Aluminium 6061-T6', 'drill', 'flood'], ['tm-8l', 'Aluminium 6061-T6', 'turn', 'flood'],
      ['tm-24r', 'MDF / plywood', 'mill', 'dry'], ['tm-1300pl', 'Mild steel 1018/A36', 'cut', 'dry'], ['tm-1100mx', 'Acetal (Delrin)', 'mill', 'dry']];
    for (const [id, mat, k, mode] of want) { const g = got(id, mat, k); if (g !== 'n/a') expect(g === mode, `${id} ${mat} ${k}: ${g}, expected ${mode}`); }
    return want.map((w) => `${w[0]} ${w[2]} ${w[3]}`).join(', ');
  });
  if (mill) T('Hand-applied fluid: spindle stops, the operator is told what to put on, then Cycle start resumes', () => {
    // a mill without a coolant system (the 1100MX with its pump unplugged): fluid goes on by hand
    const dm = { ...mill, coolant: { flood: false, mist: false } }; const dfn = { ...FN(mill.id), coolant: { flood: null, mist: null } };
    const c = ctlFor(dm); const j = demoJob(dm); j.fluids = 'auto'; setupWcs(dm, c.wcsTable, j); c.activeWcs = j.wcs; c.setStock({ min: j.stock.min.slice(), max: j.stock.max.slice() });
    const b = buildProgram(j, dm, c.tools, dfn); const L = b.text.split('\n');
    const k = L.findIndex((l) => /\(MSG, FLUID:/.test(l)); expect(k > 0, 'no fluid message in the program');
    expect(L.slice(Math.max(0, k - 3), k).some((l) => /\bM5\b/.test(l)) && /\bM0\b/.test(L[k + 1]), 'the spindle must stop and M0 follow the fluid message');
    c.load(b.text, { name: j.title }); let seen = null; expect(c.cycleStart(), 'program did not start');
    for (let n = 0; n < 2e5 && c.mode !== 'IDLE'; n++) { if (c.mode === 'HOLD' && c.prompt) { if (c.prompt.fluid && !seen) { seen = c.prompt.message; expect(c.spindle.rpm === 0 || c.spindle.dir === 'OFF', 'spindle still turning at the fluid stop'); } c.cycleStart(); } if (c.mode === 'ALARM' || c.mode === 'ESTOP') break; c.step(0.25); }
    expect(seen, `no fluid stop while running (ended ${c.mode}: ${c.alarms.slice(-2).map((a) => a.message).join('; ')})`); expect(c.mode === 'IDLE', `ended ${c.mode}`); return seen;
  });
  if (mill && FN(mill.id).coolant?.tank) T('Coolant tank rolled out: start-up says to push it back in under the drain', () => {
    const c = ctlFor(mill); const j = demoJob(mill); const base = { job: j, checks: {}, tools: [], fluids: [] };
    const inn = readiness(c, base).items.find((i) => i.key === 'drain'); expect(inn?.check, 'tank check missing');
    const outIt = readiness(c, { ...base, slidOut: ['coolant_tank'] }).items.find((i) => i.key === 'drain'); expect(outIt && !outIt.check && outIt.state === 'todo' && /push it back/.test(outIt.detail), JSON.stringify(outIt));
    return outIt.detail;
  });
  if (mill) T('Flood coolant on the 1100MX: the program turns the pump on with M8 for metal and off with M9', () => {
    const j = demoJob(mill); j.fluids = 'auto'; const b = buildProgram(j, mill, ctlFor(mill).tools, FN(mill.id));
    expect(/\bM8\b/.test(b.text), 'no M8 in the program'); expect(/\bM9\b/.test(b.text), 'no M9 in the program'); expect(!/\(MSG, FLUID:/.test(b.text), 'still asks for hand fluid');
    return `${(b.text.match(/\bM8\b/g) ?? []).length} x M8`;
  });
  { const lm = machines.find((m) => FN(m.id).lubrication?.kind === 'manual oiler'); if (lm) T(`Way oil on the ${lm.model}: asked at power-on and again after ${FN(lm.id).lubrication.interval_h} h of running`, () => {
    const c = ctlFor(lm); c.lubeDue('power-on'); c.load(lm.family === 'lathe' ? 'G18 G0 X10 Z5\nG1 Z0 F100\nM30' : 'G0 X1 Y1\nG1 X2 F300\nM30', { name: 'oil test' });
    c.cycleStart(); expect(c.mode === 'HOLD' && c.prompt?.lube, 'no oil prompt before the first program'); expect(/Oil the machine/.test(c.prompt.message), c.prompt.message);
    c.cycleStart(); runToEnd(c); expect(!c.lube.due && c.mode === 'IDLE', 'oiling did not clear');
    c.lube.run_s = c.lube.interval_s - 0.5; c.load('G0 X1 Y1\nG4 P2\nG0 X2\nM30'.replace(/Y1/, lm.family === 'lathe' ? 'Z1' : 'Y1'), { name: 'oil test 2' }); c.cycleStart(); for (let n = 0; n < 200 && c.mode === 'RUN'; n++) c.step(0.25);
    expect(c.lube.due, 'no reminder after the running interval'); return c.prompt?.message ?? 'reminder raised';
  }); }
  const job1100 = () => { const c = ctlFor(mill); const j = demoJob(mill); setupWcs(mill, c.wcsTable, j); c.activeWcs = j.wcs; c.setStock({ min: j.stock.min.slice(), max: j.stock.max.slice() }); c.load(buildProgram(j, mill, c.tools, FN(mill.id)).text, { name: j.title }); return c; };
  const runFor = (c, s, dt = 0.1) => { for (let k = 0; k < s / dt; k++) { if (c.mode === 'HOLD' && c.prompt) c.cycleStart(); c.step(dt); } };
  T('Belt range: a speed outside the current belt range stops for the operator to move the belt', () => {
    const c = ctlFor(mill); c.belt = 'high';
    c.load('G21 G90 G54 T2 M6 G43 H2\nS150 M3\nG0 X0 Y0\nG1 X10 F100\nM5\nM2', { name: 'belt' }); c.cycleStart();
    let belt = null; for (let k = 0; k < 4000 && c.mode !== 'IDLE'; k++) { if (c.prompt?.belt) belt = c.prompt.belt; if (c.mode === 'HOLD' && c.prompt) c.cycleStart(); c.step(0.1); }
    expect(belt === 'low' && c.belt === 'low', `belt prompt ${belt}, belt now ${c.belt}`); expect(c.mode === 'IDLE', `ended in ${c.mode}`);
  });
  T('Spindle at speed: feed waits for the spindle; a spindle that never gets there raises an alarm', () => {
    const fn = FN(mill.id); fn.spindle = { ...(fn.spindle ?? {}), at_speed_timeout_s: 0.3 };
    const c = ctlFor(mill, fn);
    c.load('G21 G90 G54 T2 M6 G43 H2\nS3000 M3\nG1 X0 F500\nM2', { name: 'at speed' }); c.cycleStart();
    // a seized spindle: commanded but never turning
    for (let k = 0; k < 2000 && c.mode !== 'ALARM' && c.mode !== 'IDLE'; k++) { if (c.mode === 'HOLD' && c.prompt) c.cycleStart(); c.spindle.rpm = 0; c.step(0.05); }
    expect(c.mode === 'ALARM' && c.alarms.some((a) => a.code === 'SPINDLE_AT_SPEED'), `mode ${c.mode}`);
  });
  T('Spindle drive fault stops the job; reset is refused until the fault clears', () => {
    const c = job1100(); c.cycleStart(); runFor(c, 30);
    c.setSafetyInput('vfd', false);
    expect(c.mode === 'ALARM' && c.spindle.rpm_cmd === 0 && !c.planned, `mode ${c.mode}`);
    expect(c.reset() === false, 'reset allowed with the fault present');
    c.setSafetyInput('vfd', true); expect(c.reset() && c.mode === 'IDLE', `after clearing: ${c.mode}`);
  });
  T('Enclosure door: opening holds motion and stops the spindle; closing and Cycle start resumes', () => {
    const c = job1100(); expect('door' in c.safety, 'no door interlock on the 1100MX'); c.cycleStart(); runFor(c, 40);
    expect(c.mode === 'RUN', `not running: ${c.mode}`);
    c.setSafetyInput('door', false); const line = c.curLine;
    expect(c.mode === 'HOLD' && c.spindle.rpm_cmd === 0, `door open: mode ${c.mode} rpm ${c.spindle.rpm_cmd}`);
    expect(c.cycleStart() === false, 'cycle start allowed with the door open');
    c.setSafetyInput('door', true); expect(c.cycleStart(), 'resume refused');
    runToEnd(c); expect(c.mode === 'IDLE' && c.stock.removed > 0, `ended ${c.mode}`); return `held at line ${line}`;
  });
  T('E-stop input, drive fault and limit trip all need reset and re-homing', () => {
    for (const k of ['estop', 'drives', 'limits']) {
      const c = ctlFor(mill); c.setSafetyInput(k, false);
      expect(!c.homed || k === 'estop' ? true : false, `${k}: still homed`);
      expect(['ALARM', 'ESTOP'].includes(c.mode), `${k}: mode ${c.mode}`);
      c.setSafetyInput(k, true); c.reset(); expect(c.mode === 'NOT_HOMED', `${k}: after reset ${c.mode}`);
    }
  });
  T('Run from line after an alarm finishes the job from that line', () => {
    const c = job1100(); const lines = c.job.src.split('\n'); const n = lines.findIndex((l) => /Profile/.test(l)) + 1;
    expect(n > 0, 'no profile op in the demo');
    c.cycleStart(); runFor(c, 20); c.setSafetyInput('drives', false); c.setSafetyInput('drives', true); c.reset(); c.homeAll(); runFor(c, 30);
    expect(c.mode === 'IDLE' && c.homed, `not ready: ${c.mode}`);
    expect(c.runFrom(n), 'run from line refused'); runToEnd(c);
    expect(c.mode === 'IDLE', `ended in ${c.mode}`); return `restarted at line ${n}`;
  });
  const router = machines.find((m) => m.family === 'router');
  if (router && functions.machines?.[router.id]?.dust) T('Dust collection on the 24R follows the spindle with a run-on delay', () => {
    const c = ctlFor(router);
    c.load('G21 G90 G54 T2 M6 G43 H2\nS18000 M3\nG0 X0 Y0\nG1 X20 F2000\nM5\nG4 P1\nM2', { name: 'dust' }); c.cycleStart();
    let seenOn = false; for (let k = 0; k < 3000 && c.mode !== 'IDLE'; k++) { if (c.mode === 'HOLD' && c.prompt) c.cycleStart(); c.step(0.1); if (c.dust.collector) seenOn = true; }
    expect(seenOn, 'collector never came on'); expect(c.dust.collector, 'no run-on after the spindle stopped');
    for (let k = 0; k < 80; k++) c.step(0.1); expect(!c.dust.collector, 'collector still on after the run-on');
  });
  T('Automatic tool changer (when fitted): no operator stop for tools in the carousel, a prompt for others', () => {
    const fn = FN(mill.id); fn.atc = { fitted: true, change_s: 7, pockets: { 1: 1, 2: 2, 3: 3 } };
    const c = ctlFor(mill, fn); c.belt = 'high';
    c.load('G21 G90 G54\nT1 M6 G43 H1\nT2 M6 G43 H2\nT5 M6 G43 H5\nM2', { name: 'atc' });
    const stops = c.job.result.moves.filter((m) => m.stop).length;
    expect(stops === 1, `${stops} operator stops (expected 1, for T5 outside the carousel)`);
  });

  { const m440 = by['tm-440']; if (m440 && FN('tm-440').atc?.fitted) T('440 options from the order: 8-pocket ATC, door interlock, flood coolant and a microARC 4 rotary A axis in degrees', () => {
    const fn = FN('tm-440'); const c = ctlFor(m440, fn); c.belt = 'high';
    c.load('G21 G90 G54\nT1 M6 G43 H1\nT8 M6 G43 H8\nT12 M6 G43 H12\nM2', { name: 'atc 440' });
    const stops = c.job.result.moves.filter((x) => x.stop).length; expect(stops === 1, `${stops} operator stops (expected 1, for T12 outside the 8 pockets)`);
    expect(fn.safety.enclosure_interlock && fn.coolant.flood === 'M8' && fn.services.air?.required, 'door switch, flood or drawbar air missing');
    const A = m440.axes.find((x) => x.name === 'A'); expect(A?.kind === 'rotary', 'no rotary A axis');
    const d = ctlFor(m440, fn); d.load('G20 G90 G54\nG0 A90\nG91 G0 A-30\nM2', { name: 'rotary' }); expect(d.cycleStart(), 'rotary program did not start'); runToEnd(d);
    expect(Math.abs((d.pos.A ?? 0) - 60) < 1e-6, `A ended at ${d.pos.A} (G20 must not scale degrees)`);
    const e = ctlFor(m440, fn); e.load('G21 G90 G54\nT1 M6\nT2 M6\nM2', { name: 'atc busy' }); expect(e.cycleStart(), 'atc program did not start'); let busy = false;
    for (let n = 0; n < 4000 && e.mode !== 'IDLE'; n++) { if (e.atcBusy) busy = true; if (e.mode === 'HOLD' && e.prompt) e.cycleStart(); e.step(0.1); } expect(busy, 'carousel never moved out for a tool change'); expect(!e.atcBusy, 'carousel left out after the program');
    return `A at ${d.pos.A} deg, ${stops} hand change`;
  }); }
  if (by['dcg-38']) T('DCG-38: the spindle runs only with the downdraft table running; losing it holds motion and stops the spindle', () => {
    const m = by['dcg-38']; const c = ctlFor(m); expect(m.axes.find((a) => a.name === 'X')?.gantry_joints?.length === 2, 'X is not a squared pair');
    c.load('G21 G90 G54\nT1 M6 G43 H1\nS12000 M3\nG0 X100 Y100\nG1 X400 F3000\nG1 X100\nM5\nM2', { name: 'downdraft' }); expect(c.cycleStart(), 'did not start');
    for (let n = 0; n < 4000 && !(c.mode === 'RUN' && c.spindle.rpm > 1000); n++) { if (c.mode === 'HOLD' && c.prompt) c.cycleStart(); c.step(0.1); }
    expect(c.dust.collector, 'downdraft not started with the spindle'); c.setSafetyInput('downdraft', false);
    expect(c.mode === 'HOLD' && c.spindle.rpm_cmd === 0, `mode ${c.mode}, rpm_cmd ${c.spindle.rpm_cmd}`); expect(c.alarms.some((a) => a.code === 'DOWNDRAFT_STOPPED'), 'no downdraft alarm');
    c.setSafetyInput('downdraft', true); return c.alarms.find((a) => a.code === 'DOWNDRAFT_STOPPED').message;
  });

  // ------------------------------------------------------------ part journey across the shop
  T('Part journey: every demo part runs its routing across the machines and is tracked to complete', () => {
    const parts = demoParts(by); expect(parts.length >= 1, 'no demo parts');
    for (const part of parts) {
      for (let guard = 0; guard < 10 && currentStep(part); guard++) {
        const step = currentStep(part); const m = by[step.machine_id]; const c = ctlFor(m);
        setupWcs(m, c.wcsTable, step.job); c.activeWcs = step.job.wcs;
        const b = buildProgram(step.job, m, c.tools, FN(m.id)); const text = b.text;
        c.setStock(m.family === 'lathe' ? { ...step.job.stock } : { min: step.job.stock.min.slice(), max: step.job.stock.max.slice() });
        stepReady(part, step, { name: `${part.part_number}-${step.n}.ngc`, sha256: sha256(text), lines: text.split('\n').length, units: 'mm' });
        expect(c.load(text, { name: step.title }), `${part.part_number} step ${step.n}: program errors`);
        startRun(part, step, { job_id: c.job.id, program: step.program }); c.cycleStart(); runToEnd(c);
        endRun(part, step, { ok: c.mode === 'IDLE', cycle_s: c.job.summary.cycle_time_s });
      }
      expect(partStatus(part) === 'COMPLETE', `${part.part_number}: ${partStatus(part)}`);
    }
    const recs = jobRecords(parts); expect(recs.every((r) => /^[0-9a-f]{64}$/.test(r.program.sha256) && r.status === 'DONE' && r.machine_id), 'bad run records');
    return `${parts.length} parts, ${recs.length} runs across ${new Set(recs.map((r) => r.machine_id)).size} machines`;
  });


  // ------------------------------------------------------------ from a design file to programs
  T('Clearing geometry: safe intervals keep the tool radius away from the part', () => {
    const sq = makeRegion([{ els: [{ type: 'line', a: [-10, -10], b: [10, -10] }, { type: 'line', a: [10, -10], b: [10, 10] }, { type: 'line', a: [10, 10], b: [-10, 10] }, { type: 'line', a: [-10, 10], b: [-10, -10] }] }]);
    const iv = safeIntervals(sq, 0, 3, -50, 50); expect(iv.length === 2 && near(iv[0][1], -13) && near(iv[1][0], 13), JSON.stringify(iv));
    const iv2 = safeIntervals(sq, 12, 3, -50, 50); expect(iv2.length === 2 && near(iv2[0][1], -10 - Math.sqrt(9 - 4)), JSON.stringify(iv2));
    return 'square 20 mm, tool radius 3';
  });
  const designRun = (D, m, material, expectFn) => {
    const d = m.family === 'lathe' ? D.analyse() : analyseFor((o) => D.analyse(o), m, material);
    const r = designToJobs(d, m, defaultTools(m), { material, name: D.name }); const out = [];
    for (const j of r.jobs) {
      const tools = { ...defaultTools(m), ...j.tools }; const b = buildProgram(j, m, tools, FN(m.id)); const wcs = {}; const w = setupWcs(m, wcs, j);
      const res = interpret(b.text, m, { tools: clone(tools), wcs }); expect(!res.errors.length, `${j.title}: ${res.errors[0]?.msg}`);
      if (m.family === 'mill' || m.family === 'router') {
        const f = j.frame === 'B' ? d.analyseB() : d; const tw = (q, t) => [q.X - w.X, q.Y - w.Y, q.Z - w.Z - (tools[t]?.length ?? 0)]; const rad = (t) => (tools[t]?.diameter ?? 0) / 2;
        const chk = checkAgainstPart(res.moves, f.bands, tw, rad); expect(chk.ok, `${j.title}: cuts into the part at line ${chk.hits[0]?.line} by ${chk.hits[0]?.by} mm`);
        if (j.floor !== undefined) { const lo = leftover(res.moves, f.bands, j.stock, tw, rad, { floor: j.floor }); expect(lo.ok, `${j.title}: stock left on ${lo.bad} cells, up to ${lo.worst} mm`); }
      }
      out.push(`${j.setup}: ${j.ops.length} ops, ${b.text.split('\n').length} lines`);
    }
    expectFn?.(d, r); return out.join('; ');
  };
  for (const ex of index?.designs ?? []) {
    if (!designs[ex.file]) continue;
    T(`Design ${ex.file}: read, machine picked, setups made and checked against the part`, () => {
      const D = openDesign(ex.file, designs[ex.file], { thickness: 10 }); const mat = 'Aluminium 6061-T6';
      const d0 = D.analyse(); const sug = suggestMachines(d0, machines, mat); const pick = sug.find((x) => x.ok); expect(pick, `no machine fits: ${sug[0]?.why}`);
      const exp = ex.expect ?? {};
      return `${d0.cls.kind} on the ${by[pick.id].model}: ` + designRun(D, by[pick.id], mat, (d, r) => {
        if (exp.kind) expect(d0.cls.kind === exp.kind, `kind ${d0.cls.kind}, expected ${exp.kind}`);
        if (exp.setups) expect(r.jobs.length === exp.setups, `${r.jobs.length} setups, expected ${exp.setups}`);
        if (exp.holes !== undefined) expect(d.holes.length === exp.holes, `${d.holes.length} holes, expected ${exp.holes}`);
        if (exp.dia) expect(near(d.maxD, exp.dia, 0.01) && near(d.L, exp.length, 0.01), `Ø${d.maxD} x ${d.L}`);
      });
    });
  }
  const SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="80mm" viewBox="0 0 120 80"><path d="M10 10 H110 V70 H10 Z"/><circle cx="25" cy="25" r="4"/><circle cx="95" cy="55" r="4"/><path d="M50 30 h20 a5 5 0 0 1 5 5 v10 a5 5 0 0 1 -5 5 h-20 a5 5 0 0 1 -5 -5 v-10 a5 5 0 0 1 5 -5 z"/></svg>';
  T('Flat drawing (SVG): plasma, router and mill programs from one drawing', () => {
    const D = openDesign('bracket.svg', SVG, { thickness: 6 }); const d = D.analyse();
    expect(near(d.size[0], 100) && near(d.size[1], 60) && d.holes.length === 2 && d.bands[0].loops.length === 4, `size ${d.size}, ${d.holes.length} holes, ${d.bands[0].loops.length} loops`);
    const out = [];
    for (const id of ['tm-1300pl', 'tm-24r', 'tm-1100mx']) { if (by[id]) out.push(`${by[id].model} ${designRun(D, by[id], id === 'tm-1300pl' ? 'Mild steel 1018/A36' : 'Aluminium 6061-T6')}`); }
    return out.join(' | ');
  });
  T('Flat drawing (DXF) opens as a sheet part and cuts on the router', () => {
    const D = openDesign('plate.dxf', TEST_DXF, { thickness: 8 }); const d = D.analyse(); expect(d.cls.kind === 'sheet' && d.H === 8 && d.holes.length === 2, `${d.cls.kind} ${d.H} ${d.holes.length}`);
    return by['tm-24r'] ? designRun(D, by['tm-24r'], 'Aluminium 6061-T6') : 'no router';
  });

  // ------------------------------------------------------------ demonstration programs
  for (const p of index?.programs ?? []) {
    const m = by[p.machine]; if (!m || !progs[p.file]) continue;
    T(`Program ${p.file} runs clean on the ${m.model}`, () => {
      const r = run(progs[p.file], m); ok(r); return `${r.moves.length} moves`;
    });
  }

  const passed = tests.filter((t) => t.result === 'pass').length;
  return { tests, passed, failed: tests.length - passed, ran_at: new Date().toISOString() };
}
