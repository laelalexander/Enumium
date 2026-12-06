// NERO CAM - G-code emitter ("post") for the shop's controllers. Writes the dialect the Tormach machines and
// Nero Machine Logic both accept: no % or $ characters, G64 on its own line, G30 before each tool change, tool length
// offset after the change, lathe in diameter mode (G7) with feed per revolution.
// All CAM geometry is in millimetres in work coordinates; the post writes G21.

const fmt = (v, dp = 4) => { if (Math.abs(v) < 1e-9) v = 0; let s = v.toFixed(dp); if (s.includes('.')) s = s.replace(/0+$/, '').replace(/\.$/, ''); return s === '-0' ? '0' : s; };
export { fmt };

export class Emitter {
  constructor(machine, opts = {}) {
    this.m = machine; this.fam = machine.family; this.lines = []; this.tool = null; this.pos = {}; this.modal = {};
    this.title = opts.title ?? 'NERO CAM program'; this.blend = opts.blend ?? (this.fam === 'lathe' ? 0.01 : this.fam === 'plasma' ? 0.1 : 0.02);
    this.coolant = opts.coolant ?? false; this.fluid = null; this.coolOn = null; this.safeZ = opts.safeZ ?? 10; this.stats = { tools: [], ops: [] };
  }
  c(text) { this.lines.push(`(${String(text).replace(/[()]/g, '')})`); }
  raw(s) { this.lines.push(s); this.modal = {}; } // hand-written blocks may change the motion mode: re-state it on the next move
  header(extra = []) {
    this.c(this.title);
    this.c(`Machine: ${this.m.make} ${this.m.model}  -  posted by NERO CAM (Noitavonne Manufacturing - NERO Design Studios)`);
    for (const e of extra) this.c(e);
    if (this.fam === 'lathe') { this.raw('G7 G18 G90 G21 G40 G80 G95'); this.raw(`G64 P${fmt(this.blend)}`); }
    else { this.raw('G17 G90 G21 G40 G49 G80 G94 G54'); this.raw(`G64 P${fmt(this.blend)}`); }
  }
  // mill/router tool change: G30 first (the shop's safe tool-change position), then T M6, then G43.
  // Cutting fluid (this.fluid, set per operation from feeds.fluidFor): flood M8, mist M7, or a stop with the
  // spindle off asking the operator to apply it by hand (MSG FLUID:), or dry (M9 if coolant was on).
  toolChange(n, desc, rpm, opts = {}) {
    if (this.fam === 'plasma') { this.tool = n; return; }
    const spin = () => {
      if (this.fam === 'lathe') { if (opts.css) this.raw(`G96 S${fmt(opts.css, 0)} D${fmt(opts.maxRpm ?? 2000, 0)} ${opts.dir === 'CCW' ? 'M4' : 'M3'}`); else this.raw(`G97 S${fmt(rpm, 0)} ${opts.dir === 'CCW' ? 'M4' : 'M3'}`); }
      else if (rpm) this.raw(`S${fmt(rpm, 0)} M3`);
    };
    if (this.fam === 'lathe') {
      if (this.tool !== n) { this.raw('G30'); this.c(desc ?? `tool ${n}`); this.raw(`T${String(n).padStart(2, '0')}${String(n).padStart(2, '0')}`); }
    } else if (this.tool !== n) {
      this.raw('M5'); if (this.coolOn || (this.coolant && !this.fluid)) { this.raw('M9'); this.coolOn = null; }
      this.raw('G30'); this.c(desc ?? `tool ${n}`); this.raw(`T${n} M6`); this.raw(`G43 H${n}`);
    }
    this.tool = n; this.stats.tools.push(n);
    if (this.fluid) {
      const f = this.fluid;
      if (f.mode === 'hand' && this.handFor !== this.opIndex) {
        this.raw('M5'); this.handFor = this.opIndex;
        this.raw(`(MSG, FLUID: ${`${f.how ?? 'apply ' + f.fluid}`.replace(/[()]/g, '')}, then press Cycle start)`); this.raw('M0'); this.handOn = true;
      }
      spin();
      if ((f.mode === 'flood' || f.mode === 'mist') && this.coolOn !== f.mode) { if (this.coolOn) this.raw('M9'); this.raw(f.mode === 'flood' ? 'M8' : 'M7'); this.coolOn = f.mode; }
      if ((f.mode === 'dry' || f.mode === 'hand') && this.coolOn) { this.raw('M9'); this.coolOn = null; }
      if (f.mode !== 'hand' && this.handOn) { if (!this.coolOn) this.raw('M9'); this.handOn = false; } // the hand-applied fluid is used up
    } else {
      spin();
      if (opts.coolant ?? this.coolant) { this.raw('M8'); this.coolOn = 'flood'; }
    }
    this.modal = {};
  }
  axesWords(p) {
    const w = []; for (const a of ['X', 'Y', 'Z']) if (p[a] !== undefined && (this.pos[a] === undefined || Math.abs(this.pos[a] - p[a]) > 1e-7)) w.push(a + fmt(p[a]));
    return w;
  }
  move(g, p, f) {
    const w = this.axesWords(p); if (!w.length && g !== 'G1') return;
    if (!w.length) return;
    const words = []; if (this.modal.g !== g) { words.push(g); this.modal.g = g; }
    words.push(...w);
    if (g !== 'G0' && f !== undefined && this.modal.f !== f) { words.push('F' + fmt(f, this.fam === 'lathe' ? 4 : 1)); this.modal.f = f; }
    this.raw(words.join(' ')); Object.assign(this.pos, p);
  }
  rapid(p) { this.move('G0', p); }
  feed(p, f) { this.move('G1', p, f); }
  arc(cw, to, c, f, plane = 17) { // c = centre (work coords), relative I/J/K from the current point
    const g = cw ? 'G2' : 'G3';
    const words = [g]; this.modal.g = g;
    for (const a of ['X', 'Y', 'Z']) if (to[a] !== undefined && !(Math.abs((this.pos[a] ?? NaN) - to[a]) <= 1e-7)) words.push(a + fmt(to[a]));
    if (plane === 17) { words.push('I' + fmt(c.X - this.pos.X), 'J' + fmt(c.Y - this.pos.Y)); }
    else if (plane === 18) { words.push('I' + fmt((c.X - this.pos.X) / 2), 'K' + fmt(c.Z - this.pos.Z)); } // lathe: X is diameter, I is radial
    if (f !== undefined && this.modal.f !== f) { words.push('F' + fmt(f, 1)); this.modal.f = f; }
    this.raw(words.join(' ')); Object.assign(this.pos, to);
  }
  // cut a chain of plane elements (comp.js format, u=X v=Y) at height z
  chain(els, z, f) {
    for (const e of els) {
      if (e.type === 'line') this.feed({ X: e.b[0], Y: e.b[1], Z: z }, f);
      else this.arc(e.cw, { X: e.b[0], Y: e.b[1], Z: z }, { X: e.c[0], Y: e.c[1] }, f);
    }
  }
  footer() {
    if (this.fam === 'plasma') { this.raw('M5'); this.raw('G0 Z' + fmt(this.safeZ)); this.raw('G0 X0 Y0'); }
    else { this.raw('M5'); if (this.coolOn || this.coolant || this.fam === 'lathe') this.raw('M9'); this.raw('G30'); }
    this.raw('M30');
  }
  text() { return this.lines.join('\n') + '\n'; }
}
