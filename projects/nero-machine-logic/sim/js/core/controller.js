// Nero Machine Logic - machine controller. One instance per machine.
// Modes, homing, jog, MDI, program run/hold/resume/stop, E-stop, overrides (with M48-M51), single block, M01,
// manual tool-change stops, work offsets and tool table that programs (G10, G37) and the operator change,
// probing against the simulated stock, I/O, and a MachineState snapshot (schema/machine-state.schema.json).
//
// Motion goes through a backend. In simulation the SimBackend below samples the planned moves in time.
// For a real machine, hal.js defines the link to the LinuxCNC real-time core (motion, homing, limits and
// E-stop chain stay in the real-time core and the hardware; this class never bypasses them).

import { interpret, newWcsTable, wcsNumber } from './gcode.js';
import { plan, sample, summary } from './planner.js';
import { ZMap, TurnedProfile, probeBox } from './stock.js';

const clone = (o) => JSON.parse(JSON.stringify(o));

export class MachineController {
  constructor(machine, opts = {}) {
    this.m = machine;
    this.axes = machine.axes.map((a) => a.name);
    this.home = {}; for (const a of machine.axes) this.home[a.name] = a.home === 'zero' ? 0 : a.home === 'min' ? a.min_mm : a.max_mm;
    this.pos = { ...this.home };
    this.mode = 'NOT_HOMED'; this.homed = false;
    // main power: the console starts with the machine switched off (opts.power false); tests and tools start powered
    this.power = opts.power ?? true; if (!this.power) this.mode = 'OFF';
    this.wcsTable = newWcsTable(machine, opts.wcs ?? {}); this.activeWcs = 'G54';
    this.tools = opts.tools ?? defaultTools(machine);
    this.params = new Map(); this.serial = 1; this.g30 = { ...this.home }; this.g28 = { ...this.home };
    this.tool = 0; this.spindle = { dir: 'OFF', rpm: 0, rpm_cmd: 0 }; this.coolant = { flood: false, mist: false };
    this.torch = { on: false, arc_ok: false, arc_v: 0, thc_active: false, dry_run: !machine.torch?.fitted };
    this.feedOverride = 1; this.speed = 0; this.spindleOverride = 1; this.maxVel = 1;
    this.singleBlock = false; this.m01Break = true; this.blockDelete = false;
    this.io = { out0: false, out1: false, out2: false, out3: false, in0: false, in1: false, in2: false, in3: false };
    this.alarms = []; this.listeners = new Set(); this.prompt = null;
    this.job = null; this.t = 0; this.planned = null; this.cursor = 0; this.holdRamp = 1;
    this.units = opts.units ?? 'mm';
    this.stockDef = null; this.stock = null; this.fixtures = [];
    this.backend = 'sim';
    // machine functions, safety chain and calibration (data/machine-functions.json)
    this.fn = opts.functions ?? {};
    // way lubrication (functions.lubrication): a manual oiler is pulled at power-on and every interval of running
    const lu = this.fn?.lubrication ?? null; this.lube = lu ? { kind: lu.kind, interval_s: (lu.interval_h ?? 4) * 3600, run_s: 0, due: null, text: (lu.how ?? '').replace(/\.\s*$/, ''), oil: lu.oil ?? '' } : null;
    this.safety = {}; for (const k of this.fn.safety?.chain ?? ['estop', 'drives', 'limits']) this.safety[k] = true;
    if (this.m.family === 'plasma') this.safety.air = true;
    const rg = machine.spindle?.ranges ?? []; this.belt = rg.length ? rg[rg.length - 1].name : null;
    this.dust = { collector: false, vacuum: false, manual: false, offAt: null };
    this.atc = this.fn.atc?.fitted ? { change_s: this.fn.atc.change_s ?? 8, pockets: this.fn.atc.pockets ?? null } : null;
    this.calibration = clone(this.fn.calibration ?? {});
    this.atSpeedWait = 0;
  }
  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit(kind, data) { for (const fn of this.listeners) fn(kind, data); }
  alarm(code, message, line, severity = 'alarm') {
    const e = { machine_id: this.m.id, ts: new Date().toISOString(), severity, code, message, line, job_id: this.job?.id };
    this.alarms.push(e); if (this.alarms.length > 80) this.alarms.shift();
    if ((severity === 'alarm' || severity === 'estop') && this.curLine) this.lastAlarmLine = this.curLine;
    if (severity === 'alarm' || severity === 'estop') { this.mode = severity === 'estop' ? 'ESTOP' : 'ALARM'; this.stopMotion(); }
    this.emit('event', e); return e;
  }
  stopMotion() { this.planned = null; this.speed = 0; this.spindle = { dir: 'OFF', rpm: 0, rpm_cmd: 0 }; this.torch.on = false; this.torch.arc_ok = false; this.prompt = null; }

  // ---------------------------------------------------------------- stock (simulation)
  // def (work coordinates of the active WCS at setup time): mill/router {min:[x,y,z], max:[x,y,z], material}
  // lathe {diameter, length, z_face (work Z of the free end face), bore?, material}
  setStock(def) {
    this.stockDef = def ? clone(def) : null; this.stock = null; if (!def) { this.emit('stock'); return; }
    const w = this.wcsTable[this.activeWcs] ?? this.wcsTable.G54;
    if (this.m.family === 'lathe') {
      const zf = (def.z_face ?? 0) + (w.Z ?? 0);
      this.stock = new TurnedProfile({ radius: def.diameter / 2, z0: zf - def.length, z1: zf, bore: (def.bore ?? 0) / 2 });
    } else if (this.m.family === 'mill' || this.m.family === 'router') {
      this.stock = new ZMap({ min: [def.min[0] + w.X, def.min[1] + w.Y, def.min[2] + w.Z], max: [def.max[0] + w.X, def.max[1] + w.Y, def.max[2] + w.Z] });
    } else this.stock = { plate: true, min: [def.min[0] + w.X, def.min[1] + w.Y, def.min[2] + w.Z], max: [def.max[0] + w.X, def.max[1] + w.Y, def.max[2] + w.Z], cuts: [] };
    this.emit('stock');
  }
  resetStock() { if (this.stockDef) this.setStock(this.stockDef); }
  // tool tip in machine coordinates for a gauge-line position p
  tip(p, toolNo = this.tool) {
    const t = this.tools[toolNo] ?? {};
    if (this.m.family === 'lathe') return [p.X - (t.x ?? 0), p.Z - (t.z ?? 0)];
    if (this.m.family === 'plasma') return [p.X, p.Y, p.Z];
    return [p.X, p.Y, p.Z - (t.true_length ?? t.length ?? 0)];
  }
  toolRadius(toolNo = this.tool) { const t = this.tools[toolNo] ?? {}; return (t.diameter ?? 0) / 2; }
  probeAt(from, to, o) {
    if (!this.stockDef || this.m.family === 'lathe' || this.m.family === 'plasma') return { hit: false };
    const t = this.tools[o.tool] ?? {}; const L = t.true_length ?? t.length ?? 0; const r = (t.diameter ?? 0) / 2;
    const box = this.stock instanceof ZMap ? { min: this.stock.min, max: this.stock.max } : null; if (!box) return { hit: false };
    // the stylus ball centre sits r above the tip the tool length is measured to
    const a = [from.X, from.Y, from.Z - L + r], b = [to.X, to.Y, to.Z - L + r];
    const hit = probeBox(a, b, box, r, o.towards);
    if (!hit) return { hit: false };
    return { hit: true, at: { X: hit[0], Y: hit[1], Z: hit[2] - r + L } };
  }
  // Dry run of a job against a fresh copy of the stock: rapid moves into material, removed volume
  checkStock(job) {
    if (!this.stockDef) return null;
    const fam = this.m.family; const out = { rapidHits: [], removed_cm3: 0 };
    const save = this.stock; this.setStock(this.stockDef); const sim = this.stock; this.stock = save;
    if (!sim || sim.plate) return null;
    for (const mv of job.result.moves) {
      if (mv.type === 'dwell') continue;
      const a = this.tip(mv.from, mv.tool), b = this.tip(mv.to, mv.tool);
      if (fam === 'lathe') {
        if (mv.type === 'rapid') { const h = sim.hits(a, b); if (h && out.rapidHits.length < 20) out.rapidHits.push({ line: mv.line, at: h }); }
        else sim.sweep(a, b, latheKind(this.tools[mv.tool]), (this.tools[mv.tool]?.dia ?? 0) / 2);
      } else {
        const r = this.toolRadius(mv.tool);
        if (mv.type === 'rapid') { const h = sim.hits(a, b, r); if (h && out.rapidHits.length < 20) out.rapidHits.push({ line: mv.line, at: h }); }
        else if (!mv.probe) sim.sweep(a, b, r, this.tools[mv.tool]?.kind === 'ball');
      }
    }
    out.removed_cm3 = sim.removed / 1000; Object.defineProperty(out, 'finished', { value: sim, enumerable: false }); this.emit('stock');
    return out;
  }

  // ---------------------------------------------------------------- operator actions
  // ---------------------------------------------------------------- main power
  // On: the controller boots with the drives disabled (E-stop state) until the operator releases the E-stop and
  // presses Reset; the axes must be homed again and a manual oiler is due. Off: everything stops.
  powerOn() {
    if (this.power) return true;
    this.power = true; this.homed = false; this.mode = 'ESTOP'; this.lubeDue('power-on');
    this.emit('event', { severity: 'info', code: 'POWER_ON', message: 'Machine powered on: release the E-stop and press Reset' }); this.emit('state'); return true;
  }
  powerOff() {
    if (!this.power) return true;
    const running = ['RUN', 'HOLD'].includes(this.mode) && this.job;
    this.stopMotion(); this.manualSpindle = null; this.coolant = { flood: false, mist: false, hand: false }; this.dust.manual = false; this.applyDust();
    if (running) this.finishJob(false);
    this.power = false; this.homed = false; this.mode = 'OFF';
    this.emit('event', { severity: 'info', code: 'POWER_OFF', message: 'Machine powered off' }); this.emit('state'); return true;
  }
  needPower(what) { if (this.power) return false; this.alarm('POWER_OFF', `Switch the machine on before ${what}`, undefined, 'warning'); this.mode = 'OFF'; return true; }
  estop() { if (!this.power) return; this.alarm('ESTOP', 'E-stop pressed: motion, spindle and torch stopped', undefined, 'estop'); this.homed = false; }
  reset() {
    if (this.needPower('reset')) return false;
    const open = this.chainOpen();
    if (open.length) { this.alarm('CHAIN_OPEN', `Cannot reset: ${open.map(SAFETY_LABEL).join(', ')} not OK`, undefined, 'warning'); if (this.mode !== 'ESTOP') this.mode = 'ALARM'; return false; }
    if (this.mode === 'ESTOP' || this.mode === 'ALARM') { this.mode = this.homed ? 'IDLE' : 'NOT_HOMED'; this.emit('state'); }
    return true;
  }
  // ---------------------------------------------------------------- safety chain and fault inputs
  // Inputs are true when healthy. On the real machine they come from the safety relay and drive status through
  // the LinuxCNC HAL (docs/safety-integration.md); in the twin they are switched from the Status tab.
  chainOpen() { return Object.entries(this.safety).filter(([k, v]) => !v && !(k === 'door')).map(([k]) => k); }
  setSafetyInput(name, ok) {
    if (!(name in this.safety)) return false;
    const was = this.safety[name]; this.safety[name] = !!ok; if (was === !!ok) return true;
    if (ok) { this.emit('event', { severity: 'info', code: 'INPUT_OK', message: `${SAFETY_LABEL(name)} OK` }); this.emit('state'); return true; }
    switch (name) {
      case 'estop': this.estop(); break;
      case 'door':
        if (this.mode === 'RUN' || this.mode === 'HOLD') { this.mode = 'HOLD'; this.holdRamp = 0; this.doorStop = { dir: this.spindle.dir, rpm: this.spindle.rpm_cmd }; this.spindle.rpm_cmd = 0; }
        this.alarm('DOOR_OPEN', this.fn.safety?.door_open_action ?? 'Enclosure door open: motion held, spindle stopped', undefined, 'warning'); break;
      case 'drives': this.alarm('DRIVE_FAULT', 'Servo drive fault: motion stopped. Clear the drive fault, reset and re-home', undefined, 'alarm'); this.homed = false; break;
      case 'limits': this.alarm('LIMIT', 'Limit switch tripped: motion stopped. Reset, jog off the switch and re-home', undefined, 'alarm'); this.homed = false; break;
      case 'vfd': this.alarm('SPINDLE_FAULT', 'Spindle drive fault: spindle and motion stopped. Clear the VFD fault, then reset', undefined, 'alarm'); break;
      case 'chuck_guard': if (this.mode === 'RUN') this.alarm('CHUCK_GUARD', 'Chuck guard open: spindle and motion stopped', undefined, 'alarm'); else this.alarm('CHUCK_GUARD', 'Chuck guard open: close it before starting the spindle', undefined, 'warning'); break;
      case 'breakaway': this.alarm('TORCH_BREAKAWAY', 'Torch breakaway tripped: motion stopped. Re-seat the torch, reset', undefined, 'alarm'); break;
      case 'downdraft': // DCG-38: the spindle may only run with the downdraft table running (IN6)
        if (this.mode === 'RUN' || this.mode === 'HOLD') { this.mode = 'HOLD'; this.holdRamp = 0; this.doorStop = { dir: this.spindle.dir, rpm: this.spindle.rpm_cmd }; this.spindle.rpm_cmd = 0; }
        this.alarm('DOWNDRAFT_STOPPED', 'Downdraft table stopped: spindle stopped and motion held. Start the downdraft, then press Cycle start', undefined, 'warning'); break;
      case 'spindle_coolant': this.alarm('SPINDLE_COOLANT', 'Spindle coolant flow lost: spindle and motion stopped. Check the pump and the 10 L tank, then reset', undefined, 'alarm'); break;
      case 'air': this.alarm('AIR_LOW', 'Plasma air pressure low: cutting stopped', undefined, 'alarm'); break;
      default: this.alarm('INPUT', `${name} not OK`, undefined, 'alarm');
    }
    this.emit('state'); return true;
  }
  setDust(on) { if (!this.fn.dust?.fitted) return false; this.dust.manual = !!on; this.applyDust(); this.emit('state'); return true; }
  applyDust(dt = 0) {
    const d = this.fn.dust; if (!d?.fitted) return;
    const spin = this.spindle.dir !== 'OFF' && this.spindle.rpm_cmd > 0;
    let on = this.dust.manual || (d.auto_with_spindle && spin);
    if (!on && (this.dust.collector || this.dust.vacuum) && !this.dust.manual) { // run-on after the spindle stops
      this.dust.offAt = (this.dust.offAt ?? (d.off_delay_s ?? 5)) - dt; if (this.dust.offAt > 0) on = true; else this.dust.offAt = null;
    } else if (on) this.dust.offAt = null;
    this.dust.collector = on; this.dust.vacuum = on; this.io.dust = on;
  }
  // belt range the operator must select for rpm (null when any range will do)
  beltFor(rpm) {
    const rg = this.m.spindle?.ranges ?? []; if (!this.fn.spindle?.belt_change || rg.length < 2 || !rpm) return null;
    const cur = rg.find((r) => r.name === this.belt); if (cur && rpm >= cur.min_rpm && rpm <= cur.max_rpm) return null;
    return rg.find((r) => rpm >= r.min_rpm && rpm <= r.max_rpm) ?? null;
  }
  // the operator has oiled the machine (or the console says it was done)
  oiled() { if (!this.lube) return; this.lube.due = null; this.lube.run_s = 0; this.emit('event', { severity: 'info', code: 'LUBE_DONE', message: 'Ways oiled' }); }
  lubeDue(why) { if (this.lube?.kind === 'manual oiler') { this.lube.due = why; this.emit('state'); } }
  get atcBusy() { return this._atcBusy && this.mode === 'RUN'; } // the ATC carousel is out only while a run is changing a tool
  homeAll() {
    if (this.needPower('homing')) return;
    if (this.mode === 'ESTOP') return this.alarm('NOT_READY', 'Reset the E-stop before homing', undefined, 'warning');
    if (!['IDLE', 'NOT_HOMED'].includes(this.mode)) return;
    this.startMoves([{ type: 'rapid', from: { ...this.pos }, to: { ...this.home }, feed: Infinity, line: 0 }], 'HOMING');
  }
  jog(axis, dist, rate = 0.5) {
    if (this.needPower('jogging')) return;
    if (this.mode !== 'IDLE' && this.mode !== 'NOT_HOMED') return;
    const a = this.m.axes.find((x) => x.name === axis);
    const to = { ...this.pos }; to[axis] = this.homed ? Math.min(a.max_mm, Math.max(a.min_mm, to[axis] + dist)) : to[axis] + dist;
    this.startMoves([{ type: 'feed', from: { ...this.pos }, to, feed: a.vmax_mm_min * rate, line: 0, jog: true }], 'MANUAL');
  }
  spindleManual(dir, rpm) {
    if (dir !== 'OFF' && this.needPower('starting the spindle')) return;
    if (!['IDLE', 'NOT_HOMED', 'MANUAL'].includes(this.mode) || this.m.family === 'plasma') return;
    const max = Math.max(...this.m.spindle.ranges.map((r) => r.max_rpm)), min = Math.min(...this.m.spindle.ranges.map((r) => r.min_rpm));
    if (dir !== 'OFF' && (rpm > max || rpm < min)) return this.alarm('SPINDLE_RANGE', `${rpm} rpm is outside ${min}-${max} rpm`, undefined, 'warning');
    this.manualSpindle = dir === 'OFF' ? null : { dir, rpm };
    this.spindle.dir = dir; this.spindle.rpm_cmd = dir === 'OFF' ? 0 : rpm; this.emit('state');
  }
  goG30() { if (this.homed && this.mode === 'IDLE') this.mdi('G30'); }
  dtg() {
    const p = this.planned; const out = {}; for (const a of this.axes) out[a] = 0;
    if (!p || !p.segs.length) return out;
    const sg = p.segs[this.cursor]; if (!sg || !sg.m?.to) return out;
    for (const a of this.axes) out[a] = sg.m.to[a] - this.pos[a];
    return out;
  }
  // MDI: one or more blocks with the same interpreter, limits and planner as a program
  mdi(src) {
    if (!this.homed) { this.alarm('NOT_HOMED', 'Home the machine before MDI', undefined, 'warning'); return false; }
    return this.load(src + '\nM2', { name: 'MDI', mdi: true }) && this.cycleStart();
  }
  // Operator touch-off: make the current position read `value` on `axis` in the active work offset
  touchOff(axis, value) {
    if (!this.homed || this.mode !== 'IDLE') return false;
    return this.mdi(`G10 L20 P${wcsNumber(this.activeWcs)} ${axis}${value}`);
  }
  setWcsValue(name, axis, mm) { if (!this.wcsTable[name]) this.wcsTable[name] = { X: 0, Y: 0, Z: 0, A: 0 }; this.wcsTable[name][axis] = mm; this.emit('offsets'); }
  setTool(n, entry) { this.tools[n] = { ...(this.tools[n] ?? {}), ...entry }; this.emit('tools'); }

  load(src, meta = {}) {
    if (['RUN', 'HOLD', 'HOMING', 'MANUAL'].includes(this.mode)) { this.alarm('BUSY', 'Stop the machine before loading another program', undefined, 'warning'); return false; }
    if (!this.homed) { this.alarm('NOT_HOMED', 'Home the machine before running a program', undefined, 'warning'); return false; }
    const tools = clone(this.tools); const params = new Map(this.params);
    const r = interpret(src, this.m, {
      wcs: clone(this.wcsTable), wcsActive: this.activeWcs, tools, params, tool: this.tool, units: this.units, start: { ...this.pos },
      g30: this.g30, serial: this.serial, files: meta.files ?? this.files, blockDelete: this.blockDelete, inputs: this.io,
      probe: (a, b, o) => this.probeAt(a, b, o), atc: this.atc,
    });
    const p = plan(r.moves, this.maxVel < 1 ? scaledMachine(this.m, this.maxVel) : this.m, { feedOverride: 1 });
    this.job = { id: meta.id ?? `job-${Date.now().toString(36)}`, name: meta.name ?? 'program', src, result: r, plan: p, summary: summary(p), mdi: !!meta.mdi };
    if (!meta.mdi) {
      for (const e of r.errors) this.alarm('GCODE_ERROR', e.msg, e.line, 'warning');
      for (const w of r.warnings.slice(0, 20)) this.alarm('GCODE_WARNING', w.msg, w.line, 'info');
      this.job.stockCheck = this.checkStock(this.job);
      for (const h of this.job.stockCheck?.rapidHits ?? []) this.alarm('RAPID_INTO_STOCK', `Rapid move cuts into the stock at line ${h.line}`, h.line, 'warning');
    } else for (const e of r.errors) this.alarm('MDI_ERROR', e.msg, e.line, 'warning');
    this.emit('loaded', this.job);
    return !r.errors.length;
  }
  cycleStart() {
    if (this.needPower('Cycle start')) return false;
    if (this.safety.door === false) { this.alarm('DOOR_OPEN', 'Close the enclosure door to start', undefined, 'warning'); return false; }
    if (this.safety.chuck_guard === false) { this.alarm('CHUCK_GUARD', 'Close the chuck guard to start', undefined, 'warning'); return false; }
    if (this.mode === 'HOLD') {
      if (this.pendingBelt) { this.belt = this.pendingBelt; this.pendingBelt = null; this.emit('event', { severity: 'info', code: 'BELT', message: `Belt in the ${this.belt} range` }); }
      if (this.doorStop) { this.spindle.dir = this.doorStop.dir; this.spindle.rpm_cmd = this.doorStop.rpm; this.doorStop = null; }
      if (this.prompt?.lube) this.oiled();
      this.prompt = null; this.mode = 'RUN';
      if (this.singleBlock) { const sg = this.planned?.segs[this.cursor]; this.blockLine = sg?.m?.line ?? null; this.blockStartT = this.t; }
      this.emit('state'); return true;
    }
    if (!this.job || this.job.result.errors.length || this.mode !== 'IDLE') return false;
    if (this.lube?.due && !this.job.mdi) { // oil the ways before the program moves the machine
      this.mode = 'HOLD'; this.planned = this.job.plan; this.t = 0; this.cursor = 0; this.stopsDone = new Set(); this.blockLine = null; this.lastTip = null; this.atSpeedWait = 0;
      this.prompt = { line: 0, message: `Oil the machine first (${this.lube.due}): ${this.lube.text}${this.lube.oil ? ` (${this.lube.oil})` : ''}. Then press Cycle start.`, lube: true };
      this.emit('event', { severity: 'info', code: 'LUBE', message: this.prompt.message }); this.emit('state'); return true;
    }
    this.planned = this.job.plan; this.t = 0; this.cursor = 0; this.mode = 'RUN'; this.stopsDone = new Set(); this.blockLine = null; this.prompt = null;
    this.lastTip = null; this.atSpeedWait = 0; this.emit('state'); return true;
  }
  // Restart a loaded program from a line after an alarm or a broken tool: the interpreter state at that line
  // (tool, offsets, spindle, coolant) is rebuilt from the program, then the machine goes up to the safe Z,
  // across, starts the spindle and comes down to where the line starts.
  runFrom(line) {
    if (!this.job || this.job.mdi || this.mode !== 'IDLE') return false;
    const moves = this.job.result.moves; const k = moves.findIndex((m) => m.line >= line && m.type !== 'dwell');
    if (k < 0) { this.alarm('RUN_FROM', `Line ${line} has no motion to start from`, line, 'warning'); return false; }
    const m0 = moves[k]; const start = m0.from; const safeZ = this.home.Z;
    const pre = [];
    const base = { line: m0.line, tool: m0.tool, rpm: m0.rpm, spindle: m0.spindle, coolant: m0.coolant, torch: false };
    if (this.tool !== m0.tool && m0.tool) pre.push({ type: 'dwell', from: { ...this.pos }, to: { ...this.pos }, seconds: 0, ...base, stop: true, toolchange: m0.tool, message: `Run from line ${line}: load tool T${m0.tool}, then press Cycle start` });
    const p1 = { ...this.pos }; if ('Z' in p1 && this.m.family !== 'lathe') p1.Z = Math.max(p1.Z, safeZ);
    pre.push({ type: 'rapid', from: { ...this.pos }, to: p1, feed: Infinity, ...base, spindle: 'OFF', rpm: 0 });
    const p2 = { ...start }; if ('Z' in p2 && this.m.family !== 'lathe') p2.Z = p1.Z;
    pre.push({ type: 'rapid', from: p1, to: p2, feed: Infinity, ...base });
    pre.push({ type: 'rapid', from: p2, to: { ...start }, feed: Infinity, ...base });
    const p = plan([...pre, ...moves.slice(k)], this.maxVel < 1 ? scaledMachine(this.m, this.maxVel) : this.m, { feedOverride: 1 });
    this.job.plan = p; this.job.summary = summary(p); this.job.restartLine = line;
    this.emit('event', { severity: 'info', code: 'RUN_FROM', message: `Ready to run from line ${line} (${this.job.result.lines ?? ''} lines)` });
    return this.cycleStart();
  }
  feedHold() { if (this.mode === 'RUN') { this.mode = 'HOLD'; this.emit('state'); } }
  stop() { if (['RUN', 'HOLD', 'MANUAL', 'HOMING'].includes(this.mode)) { const wasRun = this.mode === 'RUN' || this.mode === 'HOLD'; this.stopMotion(); this.mode = this.homed ? 'IDLE' : 'NOT_HOMED'; if (wasRun && this.job) this.finishJob(false); this.emit('state'); } }

  startMoves(moves, mode) {
    this.planned = plan(moves, this.m); this.t = 0; this.cursor = 0; this.mode = mode; this._adhoc = true;
    this.emit('state');
  }

  // Program effects that outlive the run: offsets, tools, parameters, G30 position, serial number
  finishJob(complete) {
    const r = this.job.result; const fin = r.final;
    if (complete || this.job.mdi) {
      this.wcsTable = r.wcs; this.tools = r.tools; this.serial = fin.serial; this.g30 = fin.g30; this.g28 = fin.g28;
      for (const [k, v] of r.params) if (/^\d+$/.test(k) ? +k >= 31 && +k <= 5000 : k.startsWith('_') && !k.startsWith('_value')) this.params.set(k, v);
      for (const k of ['5061', '5062', '5063', '5064', '5070', '5399']) if (r.params.has(k)) this.params.set(k, r.params.get(k));
      this.activeWcs = fin.wcs; this.emit('offsets'); this.emit('tools');
    }
  }

  // ---------------------------------------------------------------- time step (SimBackend)
  step(dt) {
    if (!this.planned) {
      if (this.manualSpindle) this.spindle.rpm += (this.manualSpindle.rpm * this.spindleOverride - this.spindle.rpm) * Math.min(1, dt * 3);
      else if (this.spindle.rpm > 0 && this.spindle.dir === 'OFF') this.spindle.rpm = Math.max(0, this.spindle.rpm - dt * 4000);
      this.applyDust(dt); return;
    }
    if (!this.planned.segs.length) this.planned = { segs: [], total: 0, axes: this.axes, empty: true };
    const target = this.mode === 'HOLD' ? 0 : 1;
    this.holdRamp += Math.sign(target - this.holdRamp) * Math.min(Math.abs(target - this.holdRamp), dt * 4);
    const curSeg = this.planned.segs[this.cursor];
    const fo = curSeg?.m?.fovOff ? 1 : this.feedOverride;
    let tNext = this.t + dt * fo * this.holdRamp;
    if (this.mode === 'RUN' && !this._adhoc && curSeg?.m && this.m.family !== 'plasma') {
      const m0 = curSeg.m; const prev = this.planned.segs[this.cursor - 1]?.m;
      // belt range: the operator moves the belt before the spindle starts in a range it cannot reach
      const need = m0.spindle && m0.spindle !== 'OFF' ? this.beltFor(m0.rpm) : null;
      if (need && !this.stopsDone.has('belt' + this.cursor)) {
        this.stopsDone.add('belt' + this.cursor); this.mode = 'HOLD'; this.holdRamp = 0; this.pendingBelt = need.name; this.spindle.rpm_cmd = 0;
        const msg = `Stop the spindle and move the belt to the ${need.name} range (${need.min_rpm}-${need.max_rpm} rpm) for S${Math.round(m0.rpm)}, then press Cycle start`;
        this.prompt = { line: m0.line, message: msg, belt: need.name }; this.emit('event', { severity: 'info', code: 'BELT_CHANGE', message: msg }); return;
      }
      // spindle at speed before cutting: hold the feed until the spindle reaches its commanded speed
      const pct = (this.fn.spindle?.at_speed_pct ?? 90) / 100;
      if (m0.type === 'feed' && !m0.probe && prev?.type !== 'feed' && m0.spindle && m0.spindle !== 'OFF' && m0.rpm > 0) { this.spindle.dir = m0.spindle; this.spindle.rpm_cmd = m0.rpm * (m0.fovOff ? 1 : this.spindleOverride); }
      if (m0.type === 'feed' && !m0.probe && prev?.type !== 'feed' && this.spindle.rpm_cmd > 0 && this.spindle.rpm < pct * this.spindle.rpm_cmd) {
        this.atSpeedWait += dt; this.spindle.rpm += (this.spindle.rpm_cmd - this.spindle.rpm) * Math.min(1, dt * 3);
        if (this.atSpeedWait > (this.fn.spindle?.at_speed_timeout_s ?? 8)) this.alarm('SPINDLE_AT_SPEED', `Spindle did not reach ${Math.round(this.spindle.rpm_cmd)} rpm in ${this.fn.spindle?.at_speed_timeout_s ?? 8} s: check the belt, drive and load`, m0.line, 'alarm');
        this.applyDust(dt); return;
      }
      this.atSpeedWait = 0;
    }
    if (this.lube && (this.mode === 'RUN')) { this.lube.run_s += dt; if (!this.lube.due && this.lube.kind === 'manual oiler' && this.lube.run_s >= this.lube.interval_s) { this.lube.due = `${Math.round(this.lube.interval_s / 3600)} h of running`; this.alarm('LUBE_DUE', `Oil the ways at the next stop: ${this.lube.text}`, undefined, 'warning'); } }
    if (this.mode === 'RUN' && !this._adhoc && this.planned.segs.length) {
      const segs = this.planned.segs; let i = this.cursor;
      while (i < segs.length && segs[i].t0 <= tNext) {
        const sg = segs[i];
        if (sg.m?.stop && !this.stopsDone.has(i) && (!sg.m.optional || this.m01Break)) {
          this.stopsDone.add(i); tNext = sg.t0; this.mode = 'HOLD'; this.holdRamp = 0;
          const msg = sg.m.message ?? `Program stop (${sg.m.optional ? 'M1' : 'M0'}) at line ${sg.m.line}: press Cycle start`;
          this.prompt = { line: sg.m.line, message: msg, toolchange: sg.m.toolchange, fluid: sg.m.fluid };
          this.emit('event', { severity: 'info', code: sg.m.fluid ? 'FLUID' : sg.m.toolchange !== undefined ? 'TOOL_CHANGE' : sg.m.optional ? 'M01' : 'M00', message: msg }); break;
        }
        if (this.singleBlock && this.blockLine != null && sg.m?.line !== this.blockLine && sg.t0 > this.t + 1e-9) {
          tNext = sg.t0; this.mode = 'HOLD'; this.holdRamp = 0; break;
        }
        i++;
      }
      if (this.blockLine == null) this.blockLine = segs[this.cursor]?.m?.line;
    }
    this.t = tNext;
    const s = this.planned.empty ? { i: 0, pos: { ...this.pos }, speed: 0, move: null, done: true } : sample(this.planned, this.t, this.cursor);
    if (!s) return;
    // material removal along the path actually travelled in this step
    const mv = s.move;
    if (this.stock && !this.stock.plate && mv && mv.type === 'feed' && !mv.probe && this.mode !== 'HOMING') {
      const a = this.tip(this.pos, mv.tool ?? this.tool), b = this.tip(s.pos, mv.tool ?? this.tool);
      if (this.m.family === 'lathe') this.stock.sweep(a, b, latheKind(this.tools[mv.tool]), (this.tools[mv.tool]?.dia ?? 0) / 2);
      else this.stock.sweep(a, b, this.toolRadius(mv.tool), this.tools[mv.tool]?.kind === 'ball');
    }
    if (this.stock?.plate && mv && this.torch.on && mv.type === 'feed') this.stock.cuts.push([s.pos.X, s.pos.Y]);
    this._atcBusy = !!(this.atc && mv && mv.toolchange !== undefined && this.mode === 'RUN'); // the carousel is out while it swaps a tool
    this.cursor = s.i; this.pos = s.pos; this.speed = s.speed * (mv?.fovOff ? 1 : this.feedOverride) * this.holdRamp;
    if (mv) {
      this.curLine = mv.line; this.curUnit = mv.unit;
      if (mv.tool !== undefined && mv.tool !== this.tool && this.mode === 'RUN') this.tool = mv.tool;
      if (mv.toolchange !== undefined && this.mode === 'RUN') this.tool = mv.toolchange;
      if (mv.output && this.mode === 'RUN') this.io['out' + mv.output.p] = mv.output.on;
      if (this.m.family === 'plasma') {
        const src = !!this.m.torch?.fitted; this.torch.dry_run = !src;
        this.torch.on = !!mv.torch; this.torch.arc_ok = src && !!mv.torch && !mv.pierce;
        this.torch.arc_v = src && this.torch.on ? (this.m.twin?.arc_v_nominal ?? 118) + (Math.random() - 0.5) * 1.5 : 0;
        this.torch.thc_active = this.torch.arc_ok && this.speed > 0.8 * (mv.feed ?? 0);
      } else if (mv.spindle !== undefined && !mv.jog) {
        const so = mv.fovOff ? 1 : this.spindleOverride;
        this.spindle.dir = mv.spindle; this.spindle.rpm_cmd = (mv.rpm ?? 0) * so; this.manualSpindle = null;
        this.spindle.rpm += (this.spindle.rpm_cmd - this.spindle.rpm) * Math.min(1, dt * 3);
      }
      if (mv.coolant !== undefined) this.coolant = { flood: mv.coolant === 'flood' || mv.coolant === true, mist: mv.coolant === 'mist', hand: mv.coolant === 'hand' };
    }
    this.applyDust(dt);
    if (s.done) {
      const wasHoming = this.mode === 'HOMING';
      this.planned = null; this.speed = 0;
      if (wasHoming) { this.homed = true; this.emit('event', { severity: 'info', code: 'HOMED', message: 'All axes homed' }); }
      if (this.mode === 'RUN' && !this._adhoc) {
        this.finishJob(true);
        if (!this.job.mdi) this.emit('event', { severity: 'info', code: 'PROGRAM_END', message: `${this.job.name} finished in ${fmtT(this.job.summary.cycle_time_s)}` });
        this.spindle = { dir: 'OFF', rpm: 0, rpm_cmd: 0 }; this.torch.on = false;
      }
      this.mode = this.homed ? 'IDLE' : 'NOT_HOMED'; this._adhoc = false;
      this.emit('state');
    }
  }

  workPos() {
    const w = this.wcsTable[this.activeWcs] ?? this.wcsTable.G54; const t = this.tools[this.tool] ?? {}; const p = {};
    const tloOn = this.job?.result?.final?.tloOn ?? true;
    for (const a of this.axes) {
      let v = this.pos[a] - (w[a] ?? 0);
      if (a === 'Z' && (this.m.family === 'mill' || this.m.family === 'router') && tloOn) v -= (t.length ?? 0);
      if (this.m.family === 'lathe') { v -= a === 'X' ? (t.x ?? 0) : (t.z ?? 0); if (a === 'X') v *= 2; }
      p[a] = v;
    }
    return p;
  }

  state() {
    const j = this.job;
    const progress = this.planned && j && this.planned === j.plan ? Math.min(1, this.t / Math.max(j.plan.total, 1e-9)) : 0;
    const st = {
      machine_id: this.m.id, ts: new Date().toISOString(), source: this.backend === 'sim' ? 'twin' : 'machine', mode: this.mode, units: this.units,
      pos_machine: round3(this.pos), pos_work: round3(this.workPos()), wcs: this.activeWcs,
      feed: { actual_mm_min: Math.round(this.speed), override_pct: Math.round(this.feedOverride * 100) },
      dtg: round3(this.dtg()), overrides: { feed_pct: Math.round(this.feedOverride * 100), spindle_pct: Math.round(this.spindleOverride * 100), maxvel_pct: Math.round(this.maxVel * 100) },
      single_block: this.singleBlock, m01_break: this.m01Break,
      tool: { number: this.tool, length_mm: this.tools[this.tool]?.length ?? 0, diameter_mm: this.tools[this.tool]?.diameter ?? 0 },
      power: this.power, coolant: { ...this.coolant }, lube: this.lube ? { kind: this.lube.kind, due: this.lube.due, run_h: +(this.lube.run_s / 3600).toFixed(2) } : undefined, io: { ...this.io }, safety: { ...this.safety }, belt: this.belt ?? undefined,
      dust: this.fn.dust?.fitted ? { collector: this.dust.collector, vacuum: this.dust.vacuum } : undefined, atc: this.atc ? { fitted: true } : undefined,
      program: j && !j.mdi ? { job_id: j.id, name: j.name, line: this.curLine ?? 0, progress, eta_s: j.plan.total * (1 - progress) } : undefined,
      prompt: this.prompt ?? undefined,
      alarms: this.alarms.filter((a) => a.severity !== 'info').slice(-5),
    };
    if (this.m.family === 'plasma') st.torch = { ...this.torch, arc_v: Math.round(this.torch.arc_v * 10) / 10 };
    else st.spindle = { rpm_cmd: Math.round(this.spindle.rpm_cmd), rpm: Math.round(this.spindle.rpm), dir: this.spindle.dir };
    return st;
  }
}

const SAFETY_LABEL = (k) => ({ estop: 'E-stop', drives: 'servo drives', limits: 'limit switches', vfd: 'spindle drive', door: 'enclosure door', chuck_guard: 'chuck guard', breakaway: 'torch breakaway', air: 'plasma air', downdraft: 'downdraft table', spindle_coolant: 'spindle coolant flow' })[k] ?? k;
export { SAFETY_LABEL };
export function latheKind(t) { const k = t?.kind ?? 'od'; return k === 'drill' ? 'drill' : k === 'id' || k === 'bore' ? 'id' : 'od'; }

export function scaledMachine(m, k) {
  return { ...m, axes: m.axes.map((a) => ({ ...a, vmax_mm_min: a.vmax_mm_min * k, rapid_mm_min: (a.rapid_mm_min ?? a.vmax_mm_min) * k })) };
}

// Starting tool tables for the simulation. Replace with the shop's measured tool table (Tools tab).
export function defaultTools(machine) {
  if (machine.family === 'lathe') return {
    0: {}, 1: { x: 0, z: 0, nose_r: 0.4, orientation: 3, kind: 'od', description: 'CNMG 432 turning, right hand' },
    2: { x: 0, z: 0, nose_r: 0.2, orientation: 3, kind: 'od', width: 2, description: 'parting / grooving 2 mm' },
    3: { x: 0, z: 0, nose_r: 0, orientation: 3, kind: 'od', description: '60 deg threading' },
    4: { x: 0, z: 0, nose_r: 0.2, orientation: 2, kind: 'id', description: 'boring bar 10 mm min bore' },
    5: { x: 0, z: 0, kind: 'drill', dia: 10, description: '10 mm drill (tailstock / tool post)' },
  };
  if (machine.family === 'plasma') return { 0: {}, 1: { description: machine.torch?.fitted ? `${machine.torch.fitted} consumables` : 'No plasma cutter fitted (dry run, 1.5 mm kerf for preview)', kerf: 1.5, diameter: 1.5 } };
  const router = machine.family === 'router'; const small = machine.id === 'tm-440';
  const L = (n) => (router ? [0, 40, 45, 50, 48, 42, 60] : small ? [0, 100, 105, 110, 115, 95, 120] : [0, 95, 100, 110, 120, 90, 130])[n];
  return {
    0: {},
    1: { length: L(1), diameter: router ? 50.8 : 50, kind: 'face', description: router ? '2 in surfacing bit' : '50 mm face mill' },
    2: { length: L(2), diameter: router ? 6.35 : 10, kind: 'flat', description: router ? '1/4 in up-cut end mill' : '10 mm 3-flute end mill' },
    3: { length: L(3), diameter: 6.8, kind: 'drill', description: '6.8 mm drill (M8 tap drill)' },
    4: { length: L(4), diameter: 8, kind: 'tap', description: 'M8 x 1.25 tap' },
    5: { length: L(5), diameter: 6, kind: 'vbit', angle: 90, description: router ? '90 deg V-bit' : '6 mm 90 deg chamfer / engraver' },
    6: { length: L(6), diameter: 6, kind: 'flat', description: '6 mm end mill' },
    99: { length: L(1) + 20, diameter: 2, kind: 'probe', description: 'touch probe, 2 mm ruby' },
  };
}

const round3 = (p) => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, Math.round(v * 1000) / 1000]));
export const fmtT = (s) => { const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = Math.round(s % 60); return h ? `${h} h ${m} min` : m ? `${m} min ${r} s` : `${r} s`; };
