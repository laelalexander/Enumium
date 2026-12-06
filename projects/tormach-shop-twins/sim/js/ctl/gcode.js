// NERO ShopCtl - G-code interpreter for the shop twins.
// Our own implementation of the RS-274/NGC dialect used on the shop machines (mill, router, lathe, plasma).
// It turns a program into a list of machine-coordinate moves and events; the planner (planner.js) times them.
// Runs unchanged in the browser and in Node.
//
// Machine coordinates (twin convention, mm): each axis runs min_mm..max_mm from the machine definition and
// homes to max. Mill/router Z is the spindle gauge line; lathe X is tool-tip radius from the spindle axis;
// plasma Z is torch-tip height above the slats.

const MM_PER_IN = 25.4;

export class GcodeError extends Error {
  constructor(msg, line) { super(line ? `line ${line}: ${msg}` : msg); this.line = line; }
}

// ---------------------------------------------------------------- lexer + expressions
const FUNCS = {
  ABS: Math.abs, ACOS: (x) => Math.acos(x) * 180 / Math.PI, ASIN: (x) => Math.asin(x) * 180 / Math.PI,
  COS: (x) => Math.cos(x * Math.PI / 180), SIN: (x) => Math.sin(x * Math.PI / 180), TAN: (x) => Math.tan(x * Math.PI / 180),
  EXP: Math.exp, LN: Math.log, SQRT: Math.sqrt, ROUND: Math.round, FIX: Math.floor, FUP: Math.ceil,
};

class Scanner {
  constructor(s, params, lineNo) { this.s = s; this.i = 0; this.p = params; this.line = lineNo; }
  peek() { return this.s[this.i]; }
  eof() { return this.i >= this.s.length; }
  err(m) { throw new GcodeError(m, this.line); }
  number() {
    const m = /^[+-]?(\d+\.?\d*|\.\d+)/.exec(this.s.slice(this.i));
    if (!m) this.err(`number expected at "${this.s.slice(this.i, this.i + 8)}"`);
    this.i += m[0].length; return parseFloat(m[0]);
  }
  value() { // number | [expr] | #param | unary op | FUNC[expr]
    const c = this.peek();
    if (c === '[') { this.i++; const v = this.expr(); if (this.peek() !== ']') this.err('missing ]'); this.i++; return v; }
    if (c === '#') { this.i++; return this.paramRef(); }
    if (c === '-' && (this.s[this.i + 1] === '[' || this.s[this.i + 1] === '#')) { this.i++; return -this.value(); }
    if (c === '+' && (this.s[this.i + 1] === '[' || this.s[this.i + 1] === '#')) { this.i++; return this.value(); }
    const fm = /^[A-Z]+(?=\[)/.exec(this.s.slice(this.i));
    if (fm) {
      const name = fm[0]; this.i += name.length;
      if (name === 'ATAN') { const a = this.value(); if (this.peek() !== '/') this.err('ATAN needs [a]/[b]'); this.i++; const b = this.value(); return Math.atan2(a, b) * 180 / Math.PI; }
      const f = FUNCS[name]; if (!f) this.err(`unknown function ${name}`); return f(this.value());
    }
    return this.number();
  }
  paramName() {
    if (this.peek() === '<') { const j = this.s.indexOf('>', this.i); if (j < 0) this.err('missing >'); const n = this.s.slice(this.i + 1, j); this.i = j + 1; return n; }
    return String(Math.round(this.value()));
  }
  paramRef() { const n = this.paramName(); const v = this.p.get(n); return v === undefined ? 0 : v; }
  expr() { // precedence climbing: ** > * / MOD > + - > comparisons > AND OR XOR
    const PREC = { '**': 4, '*': 3, '/': 3, MOD: 3, '+': 2, '-': 2, EQ: 1, NE: 1, GT: 1, GE: 1, LT: 1, LE: 1, AND: 0, OR: 0, XOR: 0 };
    const readOp = () => { const m = /^(\*\*|\*|\/|\+|-|MOD|EQ|NE|GT|GE|LT|LE|AND|OR|XOR)/.exec(this.s.slice(this.i)); return m ? m[0] : null; };
    const apply = (op, a, b) => ({ '**': a ** b, '*': a * b, '/': a / b, MOD: a % b, '+': a + b, '-': a - b, EQ: +(a === b), NE: +(a !== b), GT: +(a > b), GE: +(a >= b), LT: +(a < b), LE: +(a <= b), AND: +(a && b), OR: +(a || b), XOR: +(!!a !== !!b) })[op];
    const climb = (minP) => {
      let lhs = this.value();
      for (;;) {
        const op = readOp(); if (!op || PREC[op] < minP) return lhs;
        this.i += op.length; const rhs = climb(PREC[op] + 1); lhs = apply(op, lhs, rhs);
      }
    };
    return climb(0);
  }
}

// Strip comments; returns {code, comments[]}. Handles (...) and ; comments.
function stripComments(raw) {
  let code = '', comments = [], depth = 0, cur = '';
  for (let i = 0; i < raw.length; i++) {
    const c = raw[i];
    if (depth === 0 && c === ';') { comments.push(raw.slice(i + 1).trim()); break; }
    if (c === '(') { depth++; if (depth === 1) { cur = ''; continue; } }
    if (c === ')' && depth > 0) { depth--; if (depth === 0) { comments.push(cur.trim()); continue; } }
    if (depth > 0) cur += c; else code += c;
  }
  return { code, comments };
}

// Parse one block into words. Parameter assignments (#n=expr) are returned separately and applied after the
// block's words are read, as RS-274/NGC requires.
export function parseBlock(raw, params, lineNo) {
  const { code, comments } = stripComments(raw);
  const s = code.toUpperCase().replace(/\s+/g, '');
  const sc = new Scanner(s, params, lineNo);
  const words = []; const assigns = [];
  let blockDelete = false;
  if (sc.peek() === '/') { blockDelete = true; sc.i++; }
  if (sc.peek() === 'O') return { words, assigns, comments, oword: s, blockDelete };
  while (!sc.eof()) {
    const c = sc.peek();
    if (c === '%') { sc.i++; continue; }
    if (c === '#') { sc.i++; const name = sc.paramName(); if (sc.peek() !== '=') sc.err('= expected after parameter'); sc.i++; assigns.push([name, sc.expr()]); continue; }
    if (!/[A-Z]/.test(c)) sc.err(`unexpected "${c}"`);
    sc.i++;
    const v = sc.value();
    words.push([c, v]);
  }
  return { words, assigns, comments, blockDelete };
}

// ---------------------------------------------------------------- interpreter
const MOTION = new Set([0, 1, 2, 3, 33, 38.2, 73, 76, 80, 81, 82, 83, 84, 85, 89]);
const r6 = (x) => Math.round(x * 1e6) / 1e6;

export function defaultWcs(machine) {
  // G54 at the middle of the travel, with Z/X zero on the table/work surface where the geometry is known.
  const ax = Object.fromEntries(machine.axes.map((a) => [a.name, a]));
  const w = {};
  if (machine.family === 'mill' || machine.family === 'router') {
    const clear = machine.work.spindle_nose_to_table_max_mm ?? machine.work.gantry_clearance_mm + ax.Z.travel_mm;
    w.X = ax.X.travel_mm / 2; w.Y = ax.Y.travel_mm / 2; w.Z = -(clear - ax.Z.travel_mm);
  } else if (machine.family === 'lathe') {
    w.X = 0; w.Z = machine.twin?.lathe_default_z0_mm ?? 120;
  } else if (machine.family === 'plasma') {
    w.X = 25; w.Y = 25; w.Z = 6; // material 6 mm thick on the slats
  }
  return w;
}

export function interpret(src, machine, opts = {}) {
  const fam = machine.family;
  const axes = machine.axes.map((a) => a.name);
  const axisDef = Object.fromEntries(machine.axes.map((a) => [a.name, a]));
  const lathe = fam === 'lathe';
  const plasma = fam === 'plasma';
  const params = opts.params ?? new Map();
  const tools = opts.tools ?? {}; // {n: {length, diameter, x, z}}
  const wcsTable = {};
  const wcsNames = ['G54', 'G55', 'G56', 'G57', 'G58', 'G59'];
  for (const n of wcsNames) wcsTable[n] = { X: 0, Y: 0, Z: 0, A: 0, ...(opts.wcs?.[n] ?? (n === 'G54' ? defaultWcs(machine) : {})) };

  const home = {}; for (const a of machine.axes) home[a.name] = a.home === 'min' ? a.min_mm : a.max_mm;
  const st = {
    units: opts.units === 'in' ? MM_PER_IN : 1, abs: true, arcAbs: false, plane: lathe ? 18 : 17,
    feedMode: lathe ? 95 : 94, motion: 0, wcs: 'G54', retractR: true, F: 0, S: 0, css: null, cssMax: 0,
    spindle: 'OFF', coolant: { flood: false, mist: false }, tool: opts.tool ?? 0, nextTool: null,
    tlo: 0, tloOn: false, diameter: lathe ? (machine.program?.diameter_mode !== false) : false,
    pos: { ...home }, cycle: null, g92: { X: 0, Y: 0, Z: 0, A: 0 }, torch: false, ended: false,
  };
  const out = { moves: [], events: [], errors: [], warnings: [], toolsUsed: new Set(), lines: 0 };
  const limits = opts.softLimits !== false;

  const ev = (line, kind, data = {}) => out.events.push({ line, kind, ...data, at: out.moves.length });
  const warn = (line, msg) => out.warnings.push({ line, msg });

  // program value -> machine coordinate for axis a
  const toolOff = (a) => {
    const t = tools[st.tool] ?? {};
    if (lathe) return a === 'X' ? (t.x ?? 0) : a === 'Z' ? (t.z ?? 0) : 0;
    if (a === 'Z' && st.tloOn) return st.tlo;
    return 0;
  };
  const prog2mach = (a, v) => {
    let mm = v * st.units;
    if (lathe && a === 'X' && st.diameter) mm /= 2;
    return mm + (wcsTable[st.wcs][a] ?? 0) + (st.g92[a] ?? 0) + toolOff(a);
  };
  const mach2prog = (a, m) => {
    let mm = m - (wcsTable[st.wcs][a] ?? 0) - (st.g92[a] ?? 0) - toolOff(a);
    if (lathe && a === 'X' && st.diameter) mm *= 2;
    return mm / st.units;
  };

  const checkLimits = (p, line) => {
    if (!limits) return;
    for (const a of axes) {
      const d = axisDef[a]; const v = p[a];
      if (v < d.min_mm - 1e-6 || v > d.max_mm + 1e-6) {
        throw new GcodeError(`soft limit: ${a} would go to ${v.toFixed(3)} mm machine (travel ${d.min_mm}..${d.max_mm} mm)`, line);
      }
    }
  };

  const spindleRpm = (xMach) => {
    if (st.spindle === 'OFF') return 0;
    if (st.css != null && lathe) { // G96: S is surface speed (m/min or ft/min)
      const r = Math.max(Math.abs(xMach), 0.1);
      const vs = st.units === 1 ? st.css * 1000 : st.css * 12 * MM_PER_IN; // mm/min
      let rpm = vs / (2 * Math.PI * r);
      if (st.cssMax) rpm = Math.min(rpm, st.cssMax);
      return Math.min(rpm, maxRpm());
    }
    return st.S;
  };
  const maxRpm = () => Math.max(...(machine.spindle?.ranges ?? [{ max_rpm: 0 }]).map((r) => r.max_rpm));
  const minRpm = () => Math.min(...(machine.spindle?.ranges ?? [{ min_rpm: 0 }]).map((r) => r.min_rpm));

  const feedMmMin = (line, xMach) => {
    if (st.feedMode === 95) { // per rev
      const rpm = spindleRpm(xMach);
      if (!rpm) throw new GcodeError('G95 feed per revolution with the spindle stopped', line);
      return st.F * st.units * rpm;
    }
    if (!st.F) throw new GcodeError('feed move with F = 0', line);
    return st.F * st.units;
  };

  const pushMove = (type, to, line, extra = {}) => {
    checkLimits(to, line);
    const from = { ...st.pos };
    let moved = false; for (const a of axes) if (Math.abs(to[a] - from[a]) > 1e-9) moved = true;
    if (!moved && type !== 'dwell') { st.pos = { ...to }; return; }
    const feed = type === 'rapid' ? Infinity : extra.feed ?? feedMmMin(line, to.X);
    out.moves.push({ type, from, to: { ...to }, feed, line, tool: st.tool, rpm: spindleRpm(to.X), spindle: st.spindle,
      coolant: st.coolant.flood || st.coolant.mist, torch: st.torch, ...extra });
    st.pos = { ...to };
  };

  // Arc in the active plane, tessellated to chords within tol (mm).
  const arcMove = (cw, target, w, line) => {
    const planeAxes = { 17: ['X', 'Y', 'Z', 'I', 'J'], 18: ['Z', 'X', 'Y', 'K', 'I'], 19: ['Y', 'Z', 'X', 'J', 'K'] }[st.plane];
    const [a0, a1, ax, o0, o1] = planeAxes;
    if (!axes.includes(a0) || !axes.includes(a1)) throw new GcodeError(`arc in plane G${st.plane} not possible on this machine`, line);
    const p0 = st.pos;
    // lathe arcs: X centre offsets are radius values; work in machine coords throughout.
    const u0 = p0[a0], v0 = p0[a1], u1 = target[a0], v1 = target[a1];
    let cu, cv;
    if (w.R !== undefined) {
      const R = w.R * st.units; const dx = u1 - u0, dy = v1 - v0; const d = Math.hypot(dx, dy);
      if (d < 1e-9) throw new GcodeError('R-format arc with identical start and end', line);
      if (d > 2 * Math.abs(R) + 1e-6) throw new GcodeError(`R-format arc radius ${Math.abs(R).toFixed(4)} too small for chord ${d.toFixed(4)}`, line);
      const h = Math.sqrt(Math.max(R * R - d * d / 4, 0));
      const mu = (u0 + u1) / 2, mv = (v0 + v1) / 2;
      let s = (cw ? 1 : -1) * (R > 0 ? 1 : -1); // RS-274: positive R = arc < 180
      cu = mu + s * h * (dy / d); cv = mv - s * h * (dx / d);
    } else {
      const off = (k, axisName) => { if (w[k] === undefined) return null; let mm = w[k] * st.units; return mm; };
      const i0 = off(o0, a0), i1 = off(o1, a1);
      if (i0 === null && i1 === null) throw new GcodeError('arc needs I/J/K or R', line);
      if (st.arcAbs) { cu = prog2mach(a0, w[o0] ?? mach2prog(a0, u0)); cv = prog2mach(a1, w[o1] ?? mach2prog(a1, v0)); }
      else { cu = u0 + (i0 ?? 0); cv = v0 + (i1 ?? 0); }
    }
    const r0 = Math.hypot(u0 - cu, v0 - cv), r1 = Math.hypot(u1 - cu, v1 - cv);
    if (Math.abs(r0 - r1) > Math.max(0.002 * st.units, 0.0005 * r0)) {
      throw new GcodeError(`arc end radius ${r1.toFixed(4)} mm differs from start radius ${r0.toFixed(4)} mm`, line);
    }
    // Plane orientation: for G18 (ZX) the RS-274 convention views from +Y, so CW in ZX matches our (Z,X) order.
    let t0 = Math.atan2(v0 - cv, u0 - cu), t1 = Math.atan2(v1 - cv, u1 - cu);
    let sweep = t1 - t0;
    if (cw) { if (sweep >= -1e-12) sweep -= 2 * Math.PI; } else { if (sweep <= 1e-12) sweep += 2 * Math.PI; }
    const P = w.P ? Math.round(w.P) : 1; if (P > 1) sweep += (cw ? -1 : 1) * 2 * Math.PI * (P - 1);
    const tol = 0.005;
    const maxStep = 2 * Math.acos(Math.max(-1, 1 - tol / Math.max(r0, tol)));
    const n = Math.max(2, Math.ceil(Math.abs(sweep) / Math.min(maxStep, Math.PI / 18)));
    const startOther = p0[ax], endOther = target[ax];
    const feed = feedMmMin(line, target.X);
    for (let k = 1; k <= n; k++) {
      const t = t0 + sweep * k / n;
      const p = { ...target };
      p[a0] = k === n ? u1 : cu + r0 * Math.cos(t);
      p[a1] = k === n ? v1 : cv + r0 * Math.sin(t);
      if (axes.includes(ax)) p[ax] = startOther + (endOther - startOther) * k / n;
      pushMove('feed', p, line, { feed, arc: { cw, r: r0 } });
    }
  };

  const cycleMove = (w, line, cmd) => { // G73/G81/G82/G83/G84/G85/G89 drilling cycles (XY plane)
    if (st.plane !== 17) throw new GcodeError('canned cycles are only supported in G17', line);
    const c = st.cycle ?? {};
    if (w.R !== undefined) c.R = w.R; if (w.Q !== undefined) c.Q = w.Q; if (w.P !== undefined) c.P = w.P;
    if (w.Z !== undefined) c.Z = w.Z; c.cmd = cmd; st.cycle = c;
    if (c.R === undefined || c.Z === undefined) throw new GcodeError(`G${cmd} needs R and Z`, line);
    const reps = w.L ? Math.round(w.L) : 1;
    const initZ = st.pos.Z;
    const zR = st.abs ? prog2mach('Z', c.R) : initZ + c.R * st.units;
    const zB = st.abs ? prog2mach('Z', c.Z) : zR + c.Z * st.units;
    if (zB > zR) throw new GcodeError(`G${cmd} bottom Z is above the R plane`, line);
    const clearZ = st.retractR ? zR : Math.max(initZ, zR);
    if (st.pos.Z < zR) pushMove('rapid', { ...st.pos, Z: zR }, line, { cycle: cmd });
    for (let rep = 0; rep < reps; rep++) {
      const xy = { ...st.pos };
      for (const a of ['X', 'Y']) if (w[a] !== undefined) xy[a] = st.abs ? prog2mach(a, w[a]) : st.pos[a] + w[a] * st.units;
      pushMove('rapid', xy, line, { cycle: cmd });
      pushMove('rapid', { ...st.pos, Z: zR }, line, { cycle: cmd });
      const feed = feedMmMin(line, st.pos.X);
      if (cmd === 83 || cmd === 73) {
        const q = (c.Q ?? 0) * st.units; if (q <= 0) throw new GcodeError(`G${cmd} needs Q > 0`, line);
        let z = zR;
        while (z > zB + 1e-9) {
          const nz = Math.max(z - q, zB);
          if (cmd === 83 && z !== zR) pushMove('rapid', { ...st.pos, Z: z + 0.25 }, line, { cycle: cmd });
          pushMove('feed', { ...st.pos, Z: nz }, line, { feed, cycle: cmd });
          z = nz;
          if (z > zB + 1e-9) pushMove('rapid', { ...st.pos, Z: cmd === 83 ? zR : z + 0.25 }, line, { cycle: cmd });
        }
      } else {
        if (cmd === 84) {
          const rpm = spindleRpm(st.pos.X); if (!rpm) throw new GcodeError('G84 tapping with the spindle stopped', line);
          if (!machine.spindle?.rigid_tap) warn(line, 'G84 on a machine without rigid tapping: needs a tension/compression tap holder');
        }
        pushMove('feed', { ...st.pos, Z: zB }, line, { feed, cycle: cmd });
      }
      if ((cmd === 82 || cmd === 89) && c.P) out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: c.P, line });
      if (cmd === 84 || cmd === 85 || cmd === 89) pushMove('feed', { ...st.pos, Z: zR }, line, { feed, cycle: cmd });
      pushMove('rapid', { ...st.pos, Z: clearZ }, line, { cycle: cmd });
    }
  };

  const threadG76 = (w, line) => { // lathe threading cycle (LinuxCNC-style words)
    if (!lathe) throw new GcodeError('G76 is a lathe cycle', line);
    const P = w.P * st.units, I = w.I * st.units, J = w.J * st.units, K = w.K * st.units;
    if (!(P > 0 && J > 0 && K > 0) || w.Z === undefined || w.I === undefined) throw new GcodeError('G76 needs P, Z, I, J and K', line);
    const R = w.R ?? 1, Q = (w.Q ?? 29.5) * Math.PI / 180, H = Math.round(w.H ?? 0);
    const start = { ...st.pos };
    const zEnd = prog2mach('Z', w.Z);
    const driveR = start.X; // radius at the drive line
    const peakR = driveR + I; // I is a radius offset (negative for OD threads)
    const sign = I < 0 ? -1 : 1;
    const rpm = spindleRpm(start.X); if (!rpm) throw new GcodeError('G76 with the spindle stopped', line);
    const feed = P * rpm;
    const depths = []; let n = 1, d = J;
    while (d < K - 1e-9) { depths.push(d); n++; d = J * Math.pow(n, 1 / R); }
    depths.push(K); for (let h = 0; h < H; h++) depths.push(K);
    for (const dep of depths) {
      const zShift = -Math.tan(Q) * dep * Math.sign(zEnd - start.Z || -1);
      const xCut = peakR + sign * dep;
      pushMove('rapid', { ...st.pos, X: xCut, Z: start.Z + zShift }, line, { cycle: 76 });
      pushMove('feed', { ...st.pos, Z: zEnd }, line, { feed, cycle: 76, sync: true });
      pushMove('rapid', { ...st.pos, X: driveR }, line, { cycle: 76 });
      pushMove('rapid', { ...st.pos, Z: start.Z }, line, { cycle: 76 });
    }
    ev(line, 'thread', { passes: depths.length, pitch_mm: P });
  };

  const lines = src.split(/\r?\n/);
  for (let li = 0; li < lines.length && !st.ended; li++) {
    const line = li + 1; const raw = lines[li]; out.lines++;
    let endAfter = false, failed = false, pauseAfter = null;
    try {
      const b = parseBlock(raw, params, line);
      for (const c of b.comments) if (/^MSG,/i.test(c)) ev(line, 'message', { text: c.slice(4).trim() });
      if (b.blockDelete && opts.blockDelete) continue;
      if (b.oword) throw new GcodeError('O-word subroutines and loops are not supported yet', line);
      const w = {}; const G = []; const M = [];
      for (const [k, v] of b.words) {
        if (k === 'N') continue;
        if (k === 'G') G.push(Math.round(v * 10) / 10);
        else if (k === 'M') M.push(Math.round(v));
        else { if (w[k] !== undefined) throw new GcodeError(`word ${k} repeated in one block`, line); w[k] = v; }
      }
      for (const [n, v] of b.assigns) params.set(n, v);
      if (!G.length && !M.length && !Object.keys(w).length) continue;
      endAfter = M.includes(2) || M.includes(30);
      pauseAfter = M.includes(0) ? 'M0' : M.includes(1) ? 'M1' : null;

      // 1-3: feed rate mode, feed, spindle speed, tool select
      for (const g of G) if (g === 93 || g === 94 || g === 95) { if (g === 93) throw new GcodeError('G93 inverse-time feed is not supported yet', line); st.feedMode = g; }
      if (w.F !== undefined) st.F = w.F;
      if (w.S !== undefined) {
        if (G.includes(96)) { st.css = w.S; if (w.D !== undefined) st.cssMax = w.D; }
        else { st.S = w.S; }
      }
      if (G.includes(97)) { st.css = null; if (w.S !== undefined) st.S = w.S; }
      if (w.T !== undefined) {
        st.nextTool = Math.round(w.T);
        if (lathe) { const t = Math.floor(st.nextTool / 100) || st.nextTool; st.tool = t; out.toolsUsed.add(t); ev(line, 'tool', { tool: t }); }
      }
      // spindle checks
      if (w.S !== undefined && st.css == null && st.S > 0 && machine.spindle?.ranges) {
        if (st.S > maxRpm()) throw new GcodeError(`S${st.S} is above the spindle maximum ${maxRpm()} rpm`, line);
        if (st.S < minRpm()) warn(line, `S${st.S} is below the spindle minimum ${minRpm()} rpm`);
      }
      // 4-6: tool change, spindle, coolant
      if (M.includes(6)) {
        if (st.nextTool == null) throw new GcodeError('M6 without a T word', line);
        const atc = machine.tooling?.changer;
        out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: atc ? (machine.twin?.atc_change_s ?? 8) : (machine.twin?.manual_change_s ?? 30), line, toolchange: st.nextTool });
        st.tool = st.nextTool; out.toolsUsed.add(st.tool); ev(line, 'tool', { tool: st.tool, manual: !atc });
        if (!atc) warn(line, `manual tool change to T${st.tool} (operator)`);
      }
      for (const m of M) {
        if (m === 3 || m === 4) {
          if (plasma) { if (!machine.torch?.fitted && !st.dryWarned) { st.dryWarned = true; warn(line, 'no plasma cutter is fitted: dry run, torch is commanded but no arc is struck'); } st.torch = true; ev(line, 'torch', { on: true, arc: !!machine.torch?.fitted }); out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: machine.twin?.arc_start_s ?? 0.3, line, pierce: true }); continue; }
          if (m === 4 && machine.spindle && machine.spindle.reversible === false) throw new GcodeError('M4 reverse not available', line);
          st.spindle = m === 3 ? 'CW' : 'CCW'; ev(line, 'spindle', { dir: st.spindle, rpm: spindleRpm(st.pos.X) });
          out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: machine.twin?.spindle_ramp_s ?? 1.5, line, spinup: true });
        }
        if (m === 5) { if (plasma) { st.torch = false; ev(line, 'torch', { on: false }); } else { st.spindle = 'OFF'; ev(line, 'spindle', { dir: 'OFF' }); } }
        if (m === 7) st.coolant.mist = true;
        if (m === 8) st.coolant.flood = true;
        if (m === 9) { st.coolant.mist = false; st.coolant.flood = false; }
        if ((m === 7 && machine.coolant?.mist === false) || (m === 8 && machine.coolant?.flood === false)) warn(line, `M${m}: no ${m === 7 ? 'mist' : 'flood'} coolant system is fitted on this machine`);
        if (m === 7 || m === 8 || m === 9) ev(line, 'coolant', { ...st.coolant });
        if (m === 0 || m === 1) ev(line, 'pause', { optional: m === 1 });
        if (m >= 62 && m <= 65) ev(line, 'output', { m, p: w.P });
      }
      // 8-9: dwell, plane, units, cutter comp, tool length
      if (G.includes(4)) {
        if (w.P === undefined) throw new GcodeError('G4 needs P (seconds)', line);
        out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: w.P, line });
      }
      for (const g of G) {
        if (g === 17 || g === 18 || g === 19) st.plane = g;
        if (g === 20) st.units = MM_PER_IN; if (g === 21) st.units = 1;
        if (g === 7) { if (!lathe) throw new GcodeError('G7 is lathe-only', line); st.diameter = true; }
        if (g === 8) { if (!lathe) throw new GcodeError('G8 is lathe-only', line); st.diameter = false; }
        if (g === 40) { /* comp off */ }
        if (g === 41 || g === 42 || g === 41.1 || g === 42.1) throw new GcodeError('cutter radius compensation (G41/G42) is not supported yet; post with comp in computer', line);
        if (g === 43) {
          const h = Math.round(w.H ?? st.tool); const t = tools[h];
          if (!t) { warn(line, `G43 H${h}: no tool length in the tool table, using 0`); }
          st.tlo = t?.length ?? 0; st.tloOn = true; ev(line, 'tlo', { h, length: st.tlo });
        }
        if (g === 49) { st.tloOn = false; st.tlo = 0; }
        if (wcsNames.includes(`G${g}`)) st.wcs = `G${g}`;
        if (g === 90) st.abs = true; if (g === 91) st.abs = false;
        if (g === 90.1) st.arcAbs = true; if (g === 91.1) st.arcAbs = false;
        if (g === 98) st.retractR = false; if (g === 99) st.retractR = true;
        if (g === 61 || g === 61.1 || g === 64) { /* path control: planner always blends within its tolerance */ }
      }
      if (G.includes(10)) { // G10 L2/L20 Pn: set WCS
        const L = Math.round(w.L ?? 0); const P = Math.round(w.P ?? 1); const name = wcsNames[P - 1] ?? st.wcs;
        if (L === 2) { for (const a of axes) if (w[a] !== undefined) wcsTable[name][a] = w[a] * st.units * (lathe && a === 'X' && st.diameter ? 0.5 : 1); }
        else if (L === 20) { for (const a of axes) if (w[a] !== undefined) { const cur = st.pos[a] - toolOff(a); let mm = w[a] * st.units; if (lathe && a === 'X' && st.diameter) mm /= 2; wcsTable[name][a] = cur - mm - st.g92[a]; } }
        else throw new GcodeError(`G10 L${L} is not supported`, line);
        ev(line, 'wcs', { name, offsets: { ...wcsTable[name] } });
        continue;
      }
      if (G.includes(92)) { for (const a of axes) if (w[a] !== undefined) st.g92[a] = 0, st.g92[a] = st.pos[a] - prog2mach(a, w[a]); continue; }
      if (G.includes(92.1)) { st.g92 = { X: 0, Y: 0, Z: 0, A: 0 }; }

      // 10: motion
      if (G.includes(28) || G.includes(30)) {
        const via = { ...st.pos }; for (const a of axes) if (w[a] !== undefined) via[a] = st.abs ? prog2mach(a, w[a]) : st.pos[a] + w[a] * st.units;
        pushMove('rapid', via, line);
        const tgt = { ...st.pos }; const named = axes.filter((a) => w[a] !== undefined);
        for (const a of (named.length ? named : axes)) tgt[a] = home[a];
        pushMove('rapid', tgt, line); continue;
      }
      const motionG = G.filter((g) => MOTION.has(g));
      if (motionG.length > 1) throw new GcodeError(`two motion codes in one block: G${motionG.join(' G')}`, line);
      if (motionG.length) st.motion = motionG[0];
      if (st.motion === 80) { st.cycle = null; }
      const hasAxis = axes.some((a) => w[a] !== undefined);
      if (G.includes(53)) { // one-shot machine coordinates
        const tgt = { ...st.pos }; for (const a of axes) if (w[a] !== undefined) tgt[a] = w[a] * st.units;
        pushMove(st.motion === 1 ? 'feed' : 'rapid', tgt, line); continue;
      }
      if (G.includes(76)) { threadG76(w, line); st.motion = 0; continue; }
      if (!hasAxis) {
        if (motionG.length && [81, 82, 83, 73, 84, 85, 89].includes(st.motion) && (w.Z !== undefined)) { /* fallthrough */ } else continue;
      }
      if ([81, 82, 83, 73, 84, 85, 89].includes(st.motion)) { cycleMove(w, line, st.motion); continue; }
      const tgt = { ...st.pos };
      for (const a of axes) if (w[a] !== undefined) tgt[a] = st.abs ? prog2mach(a, w[a]) : st.pos[a] + w[a] * st.units * (lathe && a === 'X' && st.diameter ? 0.5 : 1);
      if (st.motion === 0) pushMove('rapid', tgt, line);
      else if (st.motion === 1) pushMove('feed', tgt, line);
      else if (st.motion === 2 || st.motion === 3) arcMove(st.motion === 2, tgt, w, line);
      else if (st.motion === 33) {
        if (w.K === undefined) throw new GcodeError('G33 needs K (pitch)', line);
        const rpm = spindleRpm(st.pos.X); if (!rpm) throw new GcodeError('G33 with the spindle stopped', line);
        pushMove('feed', tgt, line, { feed: w.K * st.units * rpm, sync: true });
      } else if (st.motion === 38.2) {
        pushMove('feed', tgt, line, { probe: true });
      } else if (st.motion === 80) throw new GcodeError('axis words with G80 and no motion mode', line);
    } catch (e) {
      failed = true;
      if (e instanceof GcodeError) { out.errors.push({ line, msg: e.message }); if (opts.stopOnError !== false) break; }
      else throw e;
    } finally {
      // 11: program stop (runs after the block's motion, also for blocks that ended early with continue)
      if (pauseAfter && !failed) out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: 0, line, stop: true, optional: pauseAfter === 'M1' });
      if (endAfter && !failed) { st.ended = true; st.spindle = 'OFF'; st.torch = false; ev(line, 'end', { m: 30 }); }
    }
  }
  // M2/M30 on a line with no motion
  if (!st.ended && !out.errors.length) warn(out.lines, 'program has no M2/M30 end');
  out.final = st; out.toolsUsed = [...out.toolsUsed];
  out.extents = extentsOf(out.moves, axes);
  return out;
}

function extentsOf(moves, axes) {
  const e = {}; for (const a of axes) e[a] = [Infinity, -Infinity];
  for (const m of moves) for (const p of [m.from, m.to]) for (const a of axes) { e[a][0] = Math.min(e[a][0], p[a]); e[a][1] = Math.max(e[a][1], p[a]); }
  for (const a of axes) if (!isFinite(e[a][0])) e[a] = [0, 0]; else e[a] = e[a].map(r6);
  return e;
}

// Exposed for the shop software: verify a program against a machine before it is queued.
export function verifyProgram(src, machine, opts = {}) {
  const r = interpret(src, machine, { ...opts, stopOnError: true });
  return { ok: !r.errors.length, errors: r.errors, warnings: r.warnings, extents_mm: r.extents, tools: r.toolsUsed, moves: r.moves.length, result: r };
}
