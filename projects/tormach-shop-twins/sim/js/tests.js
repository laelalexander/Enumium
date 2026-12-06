// Twin test scenarios, shared by the headless runner (run-tests.js) and the Tests tab in the twin.
import { interpret } from './ctl/gcode.js';
import { plan, summary } from './ctl/planner.js';
import { MachineController, defaultTools } from './ctl/controller.js';

// machines: machine definitions; programs: {machine_id: demo program text}; schema: machine-state schema
export function runScenarios(machines, programs, schema) {
  // A project may hold only some of the machines: a test that needs an absent machine is left out, not failed.
  class Absent extends Error {}
  const have = Object.fromEntries(machines.map((m) => [m.id, m]));
  const byId = new Proxy(have, { get: (o, k) => { if (k in o || typeof k !== 'string' || !k.startsWith('tm-')) return o[k]; throw new Absent(k); } });
  const tests = [];
  const T = (name, requirement, fn) => {
    if (typeof name === 'function') { try { name = name(); } catch (e) { if (e instanceof Absent) return; throw e; } }
    try { const r = fn(); tests.push({ name, requirement, result: r.ok ? (r.warn ? 'warn' : 'pass') : 'fail', detail: r.detail, margin: r.margin }); }
    catch (e) { if (e instanceof Absent) return; tests.push({ name, requirement, result: 'fail', detail: 'exception: ' + e.message }); }
  };
  const run = (id, src, o = {}) => interpret(src, byId[id], { tools: defaultTools(byId[id]), ...o });
  const prog = (id) => programs[id];

  // 1. every demo program runs clean inside the machine's travel
  for (const m of machines) {
    T(`${m.model}: demo program verifies and fits the travel`, 'TW-01 programs verified against the real envelope', () => {
      const r = run(m.id, prog(m.id)); const s = summary(plan(r.moves, m));
      let minMargin = Infinity;
      for (const a of m.axes) { const [lo, hi] = r.extents[a.name]; minMargin = Math.min(minMargin, lo - a.min_mm, a.max_mm - hi); }
      return { ok: !r.errors.length, detail: r.errors.length ? r.errors[0].msg : `${r.moves.length} moves, cycle ${s.cycle_time_s.toFixed(1)} s, ${r.warnings.length} warnings`, margin: `${minMargin.toFixed(2)} mm to the nearest travel limit` };
    });
  }
  // 2. soft limits
  T('1100MX: move past X travel is refused', 'TW-02 soft limits match published travel', () => {
    const r = run('tm-1100mx', 'G21 G90 G53 G0 X470\nM30');
    return { ok: r.errors.length === 1 && /soft limit: X/.test(r.errors[0].msg), detail: r.errors[0]?.msg };
  });
  T('440M: a 20 mm tool cannot reach the table (Z envelope)', 'TW-02 soft limits + spindle-to-table clearance', () => {
    const r = interpret('G21 G90 T9 M6\nG43 H9\nG0 Z0\nM30', byId['tm-440'], { tools: { 9: { length: 20 } } });
    return { ok: r.errors.some((e) => /soft limit: Z/.test(e.msg)), detail: r.errors[0]?.msg };
  });
  // 3. spindle range
  T('440M: S12000 refused (10,000 rpm max)', 'TW-03 spindle limits from spec', () => {
    const r = run('tm-440', 'G21 S12000 M3\nM30'); return { ok: /above the spindle maximum 10000/.test(r.errors[0]?.msg ?? ''), detail: r.errors[0]?.msg };
  });
  T('24R: S8000 warns below the 10,000 rpm electrospindle minimum', 'TW-03 spindle limits from spec', () => {
    const r = run('tm-24r', 'G21 S8000 M3\nM30'); return { ok: r.warnings.some((w) => /below the spindle minimum 10000/.test(w.msg)), detail: r.warnings[0]?.msg };
  });
  // 4. arcs
  T('Arc end-radius mismatch is an error', 'TW-04 G-code correctness checks', () => {
    const r = run('tm-1100mx', 'G21 G90 G0 X0 Y0 Z100\nF500\nG2 X10 Y0 I4 J0\nM30');
    return { ok: /differs from start radius/.test(r.errors[0]?.msg ?? ''), detail: r.errors[0]?.msg };
  });
  T('Full-circle G3 returns to its start within 1 um', 'TW-04 arc interpolation', () => {
    const r = run('tm-1100mx', 'G21 G90 G0 X10 Y0 Z100\nG3 X10 Y0 I-10 J0 F600\nM30');
    const last = r.moves[r.moves.length - 1].to, first = r.moves.find((m) => m.arc).from;
    const err = Math.hypot(last.X - first.X, last.Y - first.Y);
    let maxDev = 0; const c = { X: first.X - 10, Y: first.Y };
    for (const m of r.moves.filter((m) => m.arc)) { const mx = (m.from.X + m.to.X) / 2, my = (m.from.Y + m.to.Y) / 2; maxDev = Math.max(maxDev, 10 - Math.hypot(mx - c.X, my - c.Y)); }
    return { ok: err < 0.001 && maxDev <= 0.0051, detail: `closure ${(err * 1000).toFixed(3)} um, chord deviation ${(maxDev * 1000).toFixed(2)} um`, margin: `chord tol 5 um` };
  });
  T('G20 inch program moves 25.4 mm per inch', 'TW-04 units', () => {
    const r = run('tm-1100mx', 'G20 G90 G0 X0 Y0\nG0 X1\nM30'); const d = r.moves[1].to.X - r.moves[1].from.X;
    return { ok: Math.abs(d - 25.4) < 1e-9, detail: `${d} mm` };
  });
  // 5. planner kinematics
  T('1100MX: 400 mm X move reaches 300 IPM and times correctly', 'TW-05 published feed and acceleration', () => {
    const m = byId['tm-1100mx']; const from = { X: 20, Y: 100, Z: 400 }, to = { X: 420, Y: 100, Z: 400 };
    const p = plan([{ type: 'feed', from, to, feed: 9000 }], m);
    const v = 7620 / 60, a = 762; const expect = 400 / v + v / a;
    return { ok: Math.abs(p.total - expect) < 1e-6 && Math.abs(p.segs[0].vc * 60 - 7620) < 1e-6, detail: `planned ${p.total.toFixed(3)} s, analytic ${expect.toFixed(3)} s, peak ${(p.segs[0].vc * 60).toFixed(0)} mm/min` };
  });
  for (const id of ['tm-440', 'tm-1100mx', 'tm-24r', 'tm-8l', 'tm-1300pl'].filter((i) => have[i])) {
    T(`${byId[id].model}: no axis exceeds its acceleration or speed in the demo program`, 'TW-05 published feed and acceleration', () => {
      const m = byId[id]; const r = run(id, prog(id)); const p = plan(r.moves, m);
      let worstA = 0, worstV = 0, worstJump = 0, prev = null;
      for (const sg of p.segs) {
        if (sg.dwell !== undefined) { prev = null; continue; }
        for (const a of m.axes) {
          const c = Math.abs(sg.u[a.name]);
          worstA = Math.max(worstA, sg.a * c / a.accel_mm_s2);
          worstV = Math.max(worstV, sg.vc * 60 * c / (sg.m.type === 'rapid' ? (a.rapid_mm_min ?? a.vmax_mm_min) : a.vmax_mm_min));
          if (prev) worstJump = Math.max(worstJump, Math.abs(sg.vin * sg.u[a.name] - prev.vout * prev.u[a.name]) * 60);
        }
        prev = sg;
      }
      return { ok: worstA <= 1 + 1e-9 && worstV <= 1 + 1e-9, detail: `peak ${(worstA * 100).toFixed(0)} % of axis accel, ${(worstV * 100).toFixed(0)} % of axis speed; largest per-axis corner speed step ${worstJump.toFixed(0)} mm/min (0.02 mm corner tolerance)`, margin: `${((1 - worstA) * 100).toFixed(0)} % accel headroom` };
    });
  }
  // 6. lathe
  T('8L: G96 CSS clamps at D3000 near the centreline', 'TW-06 lathe spindle control', () => {
    const r = run('tm-8l', 'G7 G18 G21 G95 T0101\nG96 S180 D3000 M3\nG0 X25 Z2\nG1 X0.4 F0.1\nM30');
    const last = r.moves[r.moves.length - 1]; const atStart = r.moves.find((m) => m.type === 'rapid' && m.to.X > 12);
    const exp = 180000 / (2 * Math.PI * 12.5);
    return { ok: Math.round(last.rpm) === 3000 && Math.abs(atStart.rpm - exp) < 1, detail: `rpm at dia 25 = ${atStart.rpm.toFixed(0)} (expected ${exp.toFixed(0)}), at centre ${last.rpm.toFixed(0)}` };
  });
  T('8L: G76 M20x1.5 reaches full thread depth with spring passes', 'TW-06 lathe threading', () => {
    const r = run('tm-8l', prog('tm-8l')); const ev = r.events.find((e) => e.kind === 'thread');
    const passes = r.moves.filter((m) => m.cycle === 76 && m.sync); const minX = Math.min(...passes.map((m) => m.to.X));
    return { ok: ev && Math.abs(minX - (10 - 0.92)) < 1e-6 && passes.length === ev.passes, detail: `${ev?.passes} passes, root radius ${minX.toFixed(3)} mm (dia ${(minX * 2).toFixed(3)})` };
  });
  // 7. plasma
  T('1300PL: torch only on during cutting moves; rapids at 1,200 IPM', 'TW-07 plasma torch logic', () => {
    const m = byId['tm-1300pl']; const r = run('tm-1300pl', prog('tm-1300pl')); const p = plan(r.moves, m);
    const torchRapid = r.moves.filter((x) => x.type === 'rapid' && x.torch && Math.abs(x.to.X - x.from.X) + Math.abs(x.to.Y - x.from.Y) > 0).length;
    const peakRapid = Math.max(...p.segs.filter((s) => s.m.type === 'rapid' && s.len > 300).map((s) => s.vc * 60));
    return { ok: torchRapid === 0 && peakRapid > 25400, detail: `${torchRapid} XY rapids with the torch on, peak rapid ${(peakRapid / 25.4).toFixed(0)} IPM` };
  });
  // 8. controller + data model (run on the preferred machine, else on one the project has)
  const pick = (pref, ok = () => true) => (have[pref] ? pref : machines.find(ok)?.id ?? pref);
  // a point at fractions of each linear axis's travel, for console tests on a machine other than the reference
  const at = (m, f) => m.axes.filter((a) => a.kind === 'linear').map((a) => `${a.name}${+(a.min_mm + (f[a.name] ?? 0.5) * (a.max_mm - a.min_mm)).toFixed(3)}`).join(' ');
  const dist = (m, p, q) => Math.hypot(...m.axes.map((a) => (p[a.name] ?? 0) - (q[a.name] ?? 0)));
  const C1 = pick('tm-440'), C2 = pick('tm-1100mx'), C3 = pick('tm-24r'), CM = pick('tm-1100mx', (m) => m.family !== 'lathe');
  T('Controller: home, run, finish; state matches the shop data model', 'TW-08 MachineState for the master software', () => {
    const c = new MachineController(byId[C1]); c.homeAll(); for (let i = 0; i < 2000 && c.mode === 'HOMING'; i++) c.step(0.05);
    const ok1 = c.homed && c.mode === 'IDLE'; c.load(prog(C1), { name: 'demo' }); c.cycleStart();
    let n = 0; while (c.mode === 'RUN' && n++ < 100000) c.step(0.05);
    const st = c.state(); const missing = schema.required.filter((k) => st[k] === undefined);
    const badMode = !schema.properties.mode.enum.includes(st.mode);
    return { ok: ok1 && c.mode === 'IDLE' && !missing.length && !badMode, detail: `ran ${(n * 0.05).toFixed(1)} s sim time, final mode ${st.mode}, missing keys: ${missing.join(',') || 'none'}` };
  });
  T('Controller: E-stop stops motion and spindle at once and needs re-homing', 'TW-09 E-stop behaviour', () => {
    const c = new MachineController(byId[C2]); c.homeAll(); while (c.mode === 'HOMING') c.step(0.05);
    c.load(prog(C2)); c.cycleStart(); for (let i = 0; i < 300; i++) c.step(0.05);
    const before = { ...c.pos }; c.estop(); c.step(0.05);
    const moved = dist(byId[C2], c.pos, before);
    return { ok: c.mode === 'ESTOP' && moved === 0 && (c.state().spindle?.rpm_cmd ?? 0) === 0 && !c.homed, detail: `mode ${c.mode}, moved ${moved} mm after E-stop` };
  });
  T('Controller: feed hold ramps to a stop and resumes', 'TW-10 feed hold', () => {
    const c = new MachineController(byId[C3]); c.homeAll(); while (c.mode === 'HOMING') c.step(0.05);
    c.load(prog(C3)); c.cycleStart(); for (let i = 0; i < 400; i++) c.step(0.05);
    c.feedHold(); for (let i = 0; i < 20; i++) c.step(0.05); const held = { ...c.pos }; c.step(0.05);
    const still = dist(byId[C3], c.pos, held) < 1e-9; c.cycleStart(); for (let i = 0; i < 20; i++) c.step(0.05);
    return { ok: still && c.mode === 'RUN', detail: `stopped ${still}, resumed ${c.mode}` };
  });

  T('Controller: M1 optional stop holds only when M01 break is on', 'TW-11 operator console functions', () => {
    const mc = byId[CM];
    const src = CM === 'tm-1100mx' ? 'G21 G90 G0 X10 Y10 Z100\nM1\nG0 X40\nM30' : `G21 G90 G0 ${at(mc, { X: 0.1, Y: 0.1, Z: 0.9 })}\nM1\nG0 ${at(mc, { X: 0.3, Y: 0.1, Z: 0.9 })}\nM30`;
    const runIt = (brk) => { const c = new MachineController(byId[CM]); c.homeAll(); c.step(0.01); c.m01Break = brk; c.load(src); c.cycleStart(); let held = false; for (let i = 0; i < 400 && c.mode !== 'IDLE'; i++) { c.step(0.05); if (c.mode === 'HOLD') { held = true; c.cycleStart(); } } return held; };
    const a = runIt(true), b = runIt(false);
    return { ok: a && !b, detail: `M01 break on: held ${a}; off: held ${b}` };
  });
  T('Controller: single block stops after every block', 'TW-11 operator console functions', () => {
    const c = new MachineController(byId[CM]); c.homeAll(); c.step(0.01); c.singleBlock = true;
    const mc = byId[CM]; const P = (x, y) => at(mc, { X: x, Y: y, Z: 0.9 });
    c.load(CM === 'tm-1100mx' ? 'G21 G90 G0 X10 Y10 Z100\nG1 X20 F3000\nG1 Y20\nG1 X10\nM30' : `G21 G90 G0 ${P(0.1, 0.1)}\nG1 ${P(0.2, 0.1)} F3000\nG1 ${P(0.2, 0.2)}\nG1 ${P(0.1, 0.2)}\nM30`); c.cycleStart();
    let holds = 0; for (let i = 0; i < 2000 && c.mode !== 'IDLE'; i++) { c.step(0.02); if (c.mode === 'HOLD') { holds++; c.cycleStart(); } }
    return { ok: holds >= 3 && c.mode === 'IDLE', detail: `${holds} block stops for 4 motion blocks` };
  });
  T('Controller: MAXVEL 50 % lengthens a rapid-limited program', 'TW-11 operator console functions', () => {
    const mc = byId[CM];
    const src = CM === 'tm-1100mx' ? 'G21 G90 G0 X10 Y10 Z300\nG0 X400 Y250\nM30' : `G21 G90 G0 ${at(mc, { X: 0.05, Y: 0.05, Z: 0.9 })}\nG0 ${at(mc, { X: 0.95, Y: 0.95, Z: 0.9 })}\nM30`;
    const t = (k) => { const c = new MachineController(byId[CM]); c.homeAll(); c.step(0.01); c.maxVel = k; c.load(src); return c.job.plan.total; };
    const a = t(1), b = t(0.5);
    return { ok: b > a * 1.6, detail: `100 %: ${a.toFixed(2)} s, 50 %: ${b.toFixed(2)} s` };
  });
  const passed = tests.filter((t) => t.result !== 'fail').length;
  return { when: new Date().toISOString(), passed, failed: tests.length - passed, tests };
}
