// NERO ShopCtl - machine controller for the twins. One instance per machine.
// Modes, homing, jog, MDI, program run/hold/resume/stop, E-stop, feed and spindle override, and a
// MachineState snapshot that matches schema/machine-state.schema.json (the master software's data model).

import { interpret, defaultWcs } from './gcode.js';
import { plan, sample, summary } from './planner.js';

export class MachineController {
  constructor(machine, opts = {}) {
    this.m = machine;
    this.axes = machine.axes.map((a) => a.name);
    this.home = {}; for (const a of machine.axes) this.home[a.name] = a.home === 'min' ? a.min_mm : a.max_mm;
    this.pos = { ...this.home };
    this.mode = 'NOT_HOMED';
    this.homed = false;
    this.wcs = { G54: defaultWcs(machine), ...(opts.wcs ?? {}) };
    this.tools = opts.tools ?? defaultTools(machine);
    this.tool = 0; this.spindle = { dir: 'OFF', rpm: 0, rpm_cmd: 0 }; this.coolant = { flood: false, mist: false };
    this.torch = { on: false, arc_ok: false, arc_v: 0, thc_active: false, dry_run: !machine.torch?.fitted };
    this.feedOverride = 1; this.speed = 0; this.spindleOverride = 1; this.maxVel = 1;
    this.singleBlock = false; this.m01Break = true; this.g30 = { ...this.home };
    this.alarms = []; this.listeners = new Set();
    this.job = null; this.t = 0; this.planned = null; this.cursor = 0; this.holdRamp = 1;
    this.units = opts.units ?? 'mm';
  }
  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit(kind, data) { for (const fn of this.listeners) fn(kind, data); }
  alarm(code, message, line, severity = 'alarm') {
    const e = { machine_id: this.m.id, ts: new Date().toISOString(), severity, code, message, line, job_id: this.job?.id };
    this.alarms.push(e); if (this.alarms.length > 50) this.alarms.shift();
    if (severity === 'alarm' || severity === 'estop') { this.mode = severity === 'estop' ? 'ESTOP' : 'ALARM'; this.stopMotion(); }
    this.emit('event', e); return e;
  }
  stopMotion() { this.planned = null; this.speed = 0; this.spindle = { dir: 'OFF', rpm: 0, rpm_cmd: 0 }; this.torch.on = false; this.torch.arc_ok = false; }

  // --- operator actions -------------------------------------------------
  estop() { this.alarm('ESTOP', 'E-stop pressed: motion, spindle and torch stopped', undefined, 'estop'); this.homed = false; }
  reset() { if (this.mode === 'ESTOP' || this.mode === 'ALARM') { this.mode = this.homed ? 'IDLE' : 'NOT_HOMED'; this.emit('state'); } }
  homeAll() {
    if (this.mode === 'ESTOP') return this.alarm('NOT_READY', 'Reset the E-stop before homing', undefined, 'warning');
    const mv = [{ type: 'rapid', from: { ...this.pos }, to: { ...this.home }, feed: Infinity, line: 0 }];
    this.startMoves(mv, 'HOMING');
  }
  jog(axis, dist) {
    if (this.mode !== 'IDLE' && this.mode !== 'NOT_HOMED') return;
    const a = this.m.axes.find((x) => x.name === axis);
    const to = { ...this.pos }; to[axis] = this.homed ? Math.min(a.max_mm, Math.max(a.min_mm, to[axis] + dist)) : to[axis] + dist;
    this.startMoves([{ type: 'feed', from: { ...this.pos }, to, feed: a.vmax_mm_min * 0.5, line: 0 }], 'MANUAL');
  }
  spindleManual(dir, rpm) {
    if (!['IDLE', 'NOT_HOMED', 'MANUAL'].includes(this.mode)) return;
    if (this.m.family === 'plasma') return;
    const max = Math.max(...this.m.spindle.ranges.map((r) => r.max_rpm)), min = Math.min(...this.m.spindle.ranges.map((r) => r.min_rpm));
    if (dir !== 'OFF' && (rpm > max || rpm < min)) return this.alarm('SPINDLE_RANGE', `${rpm} rpm is outside ${min}-${max} rpm`, undefined, 'warning');
    this.manualSpindle = dir === 'OFF' ? null : { dir, rpm };
    this.spindle.dir = dir; this.spindle.rpm_cmd = dir === 'OFF' ? 0 : rpm; this.emit('state');
  }
  goG30() { if (this.homed && this.mode === 'IDLE') this.startMoves([{ type: 'rapid', from: { ...this.pos }, to: { ...this.pos, Z: this.g30.Z } }, { type: 'rapid', from: { ...this.pos, Z: this.g30.Z }, to: { ...this.g30 } }], 'MANUAL'); }
  dtg() {
    const p = this.planned; const out = {}; for (const a of this.axes) out[a] = 0;
    if (!p || !p.segs.length) return out;
    const sg = p.segs[this.cursor]; if (!sg || !sg.m?.to) return out;
    for (const a of this.axes) out[a] = sg.m.to[a] - this.pos[a];
    return out;
  }
  mdi(src) { return this.load(src, { name: 'MDI' }) && this.cycleStart(); }

  load(src, meta = {}) {
    if (['RUN', 'HOLD', 'HOMING', 'MANUAL'].includes(this.mode)) { this.alarm('BUSY', 'Stop the machine before loading another program', undefined, 'warning'); return false; }
    if (!this.homed) { this.alarm('NOT_HOMED', 'Home the machine before running a program', undefined, 'warning'); return false; }
    const r = interpret(src, this.m, { wcs: this.wcs, tools: this.tools, tool: this.tool, units: this.units });
    // start the program from where the machine is now
    if (r.moves.length) r.moves[0] = { ...r.moves[0], from: { ...r.moves[0].from } };
    const fix = []; let cur = { ...this.pos };
    for (const mv of r.moves) { fix.push({ ...mv, from: cur }); cur = mv.to; }
    r.moves = fix;
    const p = plan(r.moves, this.maxVel < 1 ? scaledMachine(this.m, this.maxVel) : this.m, { feedOverride: 1 });
    this.job = { id: meta.id ?? `job-${Date.now().toString(36)}`, name: meta.name ?? 'program', src, result: r, plan: p, summary: summary(p) };
    for (const e of r.errors) this.alarm('GCODE_ERROR', e.msg, e.line);
    for (const w of r.warnings) this.alarm('GCODE_WARNING', w.msg, w.line, 'warning');
    this.emit('loaded', this.job);
    return !r.errors.length;
  }
  cycleStart() {
    if (this.mode === 'HOLD') { this.mode = 'RUN'; this.holdRamp = this.singleBlock ? 1 : this.holdRamp; this.blockLine = this.planned?.segs[this.cursor]?.m?.line ?? null; if (this.singleBlock) { const sg = this.planned?.segs.find((x) => x.t0 >= this.t - 1e-9 && x.m?.line !== undefined); this.blockLine = sg?.m?.line ?? this.blockLine; } this.emit('state'); return true; }
    if (!this.job || this.job.result.errors.length || this.mode !== 'IDLE') return false;
    this.planned = this.job.plan; this.t = 0; this.cursor = 0; this.mode = 'RUN'; this.firedEvents = 0; this.stopsDone = new Set(); this.blockLine = null;
    this.emit('state'); return true;
  }
  feedHold() { if (this.mode === 'RUN') { this.mode = 'HOLD'; this.emit('state'); } }
  stop() { if (['RUN', 'HOLD', 'MANUAL', 'HOMING'].includes(this.mode)) { this.stopMotion(); this.mode = this.homed ? 'IDLE' : 'NOT_HOMED'; this.emit('state'); } }

  startMoves(moves, mode) {
    this.planned = plan(moves, this.m); this.t = 0; this.cursor = 0; this.mode = mode; this.firedEvents = 0; this._adhoc = true;
    this.emit('state');
  }

  // --- time step ---------------------------------------------------------
  step(dt) {
    if (!this.planned) {
      if (this.manualSpindle) this.spindle.rpm += (this.manualSpindle.rpm * this.spindleOverride - this.spindle.rpm) * Math.min(1, dt * 3);
      else if (this.spindle.rpm > 0 && this.spindle.dir === 'OFF') this.spindle.rpm = Math.max(0, this.spindle.rpm - dt * 4000);
      return;
    }
    if (!this.planned.segs.length) { this.planned = { segs: [], total: 0, axes: this.axes, empty: true }; }
    const target = this.mode === 'HOLD' ? 0 : 1;
    this.holdRamp += Math.sign(target - this.holdRamp) * Math.min(Math.abs(target - this.holdRamp), dt * 4);
    let tNext = this.t + dt * this.feedOverride * this.holdRamp;
    if (this.mode === 'RUN' && !this._adhoc && this.planned.segs.length) {
      // M0 / M1 program stops and single-block: stop exactly at the boundary
      const segs = this.planned.segs; let i = this.cursor;
      while (i < segs.length && segs[i].t0 <= tNext) {
        const sg = segs[i];
        if (sg.m?.stop && !this.stopsDone.has(i) && (!sg.m.optional || this.m01Break)) {
          this.stopsDone.add(i); tNext = sg.t0; this.mode = 'HOLD'; this.holdRamp = 0;
          this.emit('event', { severity: 'info', code: sg.m.optional ? 'M01' : 'M00', message: `Program stop (${sg.m.optional ? 'M1 break' : 'M0'}) at line ${sg.m.line}: press Cycle start` }); break;
        }
        if (this.singleBlock && this.blockLine != null && sg.m?.line !== this.blockLine && sg.t0 > this.t) {
          tNext = sg.t0; this.mode = 'HOLD'; this.holdRamp = 0; this.blockLine = sg.m?.line; break;
        }
        i++;
      }
      if (this.blockLine == null) this.blockLine = segs[this.cursor]?.m?.line;
    }
    this.t = tNext;
    const s = this.planned.empty ? { i: 0, pos: { ...this.pos }, speed: 0, move: null, done: true } : sample(this.planned, this.t, this.cursor);
    if (!s) return;
    this.cursor = s.i; this.pos = s.pos; this.speed = s.speed * this.feedOverride * this.holdRamp;
    const mv = s.move;
    if (mv) {
      this.curLine = mv.line;
      if (mv.tool !== undefined && mv.tool !== this.tool && (this.mode === 'RUN')) this.tool = mv.tool;
      if (mv.toolchange !== undefined) this.tool = mv.toolchange;
      if (this.m.family === 'plasma') {
        const src = !!this.m.torch?.fitted; this.torch.dry_run = !src;
        this.torch.on = !!mv.torch; this.torch.arc_ok = src && !!mv.torch && !mv.pierce;
        this.torch.arc_v = src && this.torch.on ? (this.m.twin?.arc_v_nominal ?? 118) + (Math.random() - 0.5) * 1.5 : 0;
        this.torch.thc_active = this.torch.arc_ok && this.speed > 0.8 * (mv.feed ?? 0);
      } else if (mv.spindle !== undefined) {
        this.spindle.dir = mv.spindle; this.spindle.rpm_cmd = (mv.rpm ?? 0) * this.spindleOverride; this.manualSpindle = null;
        this.spindle.rpm += (this.spindle.rpm_cmd - this.spindle.rpm) * Math.min(1, dt * 3);
      }
      if (mv.coolant !== undefined) this.coolant.flood = mv.coolant;
    }
    if (s.done) {
      const wasHoming = this.mode === 'HOMING';
      this.planned = null; this.speed = 0;
      if (wasHoming) { this.homed = true; this.emit('event', { severity: 'info', code: 'HOMED', message: 'All axes homed' }); }
      if (this.mode === 'RUN' && !this._adhoc) { this.emit('event', { severity: 'info', code: 'PROGRAM_END', message: `${this.job.name} finished in ${fmtT(this.job.summary.cycle_time_s)}` }); this.spindle = { dir: 'OFF', rpm: 0, rpm_cmd: 0 }; this.torch.on = false; }
      this.mode = this.homed ? 'IDLE' : 'NOT_HOMED'; this._adhoc = false;
      this.emit('state');
    }
  }

  workPos() {
    const w = this.wcs.G54; const t = this.tools[this.tool] ?? {}; const p = {};
    for (const a of this.axes) {
      let v = this.pos[a] - (w[a] ?? 0);
      if (a === 'Z' && (this.m.family === 'mill' || this.m.family === 'router')) v -= (t.length ?? 0);
      if (this.m.family === 'lathe') { v -= a === 'X' ? (t.x ?? 0) : (t.z ?? 0); if (a === 'X') v *= 2; }
      p[a] = v;
    }
    return p;
  }

  state() {
    const j = this.job;
    const progress = this.planned && j && this.planned === j.plan ? Math.min(1, this.t / j.plan.total) : (this.mode === 'IDLE' && j ? 0 : 0);
    const st = {
      machine_id: this.m.id, ts: new Date().toISOString(), source: 'twin', mode: this.mode, units: this.units,
      pos_machine: round3(this.pos), pos_work: round3(this.workPos()), wcs: 'G54',
      feed: { actual_mm_min: Math.round(this.speed), override_pct: Math.round(this.feedOverride * 100) },
      dtg: round3(this.dtg()), overrides: { feed_pct: Math.round(this.feedOverride * 100), spindle_pct: Math.round(this.spindleOverride * 100), maxvel_pct: Math.round(this.maxVel * 100) },
      single_block: this.singleBlock, m01_break: this.m01Break,
      tool: { number: this.tool, length_mm: this.tools[this.tool]?.length ?? 0, diameter_mm: this.tools[this.tool]?.diameter ?? 0 },
      coolant: { ...this.coolant },
      program: j ? { job_id: j.id, name: j.name, line: this.curLine ?? 0, progress, eta_s: j.plan.total * (1 - progress) } : undefined,
      alarms: this.alarms.filter((a) => a.severity !== 'info').slice(-5),
    };
    if (this.m.family === 'plasma') st.torch = { ...this.torch, arc_v: Math.round(this.torch.arc_v * 10) / 10 };
    else st.spindle = { rpm_cmd: Math.round(this.spindle.rpm_cmd), rpm: Math.round(this.spindle.rpm), dir: this.spindle.dir };
    return st;
  }
}

// Machine copy with every axis speed scaled (the MAXVEL override).
export function scaledMachine(m, k) {
  return { ...m, axes: m.axes.map((a) => ({ ...a, vmax_mm_min: a.vmax_mm_min * k, rapid_mm_min: (a.rapid_mm_min ?? a.vmax_mm_min) * k })) };
}

export function defaultTools(machine) {
  // Demo tool tables for the sample programs. Replace with the shop's real tool table.
  if (machine.family === 'lathe') return { 1: { x: 0, z: 0, description: 'CNMG turning' }, 2: { x: 0, z: 0, description: 'parting 2 mm' }, 3: { x: 0, z: 0, description: '60 deg threading' }, 0: {} };
  if (machine.family === 'plasma') return { 0: {}, 1: { description: machine.torch?.fitted ? `${machine.torch.fitted} consumables` : 'No plasma cutter fitted (dry run, 1.5 mm kerf for preview)', kerf: 1.5 } };
  const long = machine.family === 'router' ? [40, 45, 50] : machine.id === 'tm-440' ? [100, 105, 110, 115] : [95, 100, 110, 120];
  return {
    0: {}, 1: { length: long[0], diameter: 12, description: 'face mill / flat end' },
    2: { length: long[1], diameter: 6, description: 'flat end mill' },
    3: { length: long[2], diameter: 5, description: 'drill' },
    4: { length: long[3] ?? long[2], diameter: 6, description: 'tap / chamfer' },
  };
}

const round3 = (p) => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, Math.round(v * 1000) / 1000]));
export const fmtT = (s) => { const m = Math.floor(s / 60), r = Math.round(s % 60); return m ? `${m} min ${r} s` : `${r} s`; };
