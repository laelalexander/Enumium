// Nero Machine Logic - G-code interpreter. Our own implementation of the RS-274/NGC dialect that the shop's
// Tormach machines run (mill, router, lathe, plasma), written from the published dialect description.
// It turns a program into machine-coordinate moves and events; planner.js times them.
// Runs unchanged in the browser and in Node.
//
// Machine coordinates (mm): each axis runs min_mm..max_mm from the machine definition and homes to max.
// Mill/router Z is the spindle gauge line; lathe X is tool-tip radius from the spindle axis; plasma Z is torch tip
// height above the slats.

import { offsetElement, joinCorner, tanStart, tanEnd, CompError, dist as dist2 } from './comp.js';
import { textStrokes } from './font.js';

const MM_PER_IN = 25.4;
export class GcodeError extends Error {
  constructor(msg, line) { super(line ? `line ${line}: ${msg}` : msg); this.line = line; this.bare = msg; }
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
  value() {
    const c = this.peek();
    if (c === '[') { this.i++; const v = this.expr(); if (this.peek() !== ']') this.err('missing ]'); this.i++; return v; }
    if (c === '#') { this.i++; return this.paramRef(); }
    if (c === '-' && /[[#A-Z]/.test(this.s[this.i + 1] ?? '')) { this.i++; return -this.value(); }
    if (c === '+' && /[[#A-Z]/.test(this.s[this.i + 1] ?? '')) { this.i++; return this.value(); }
    const fm = /^[A-Z]+(?=\[)/.exec(this.s.slice(this.i));
    if (fm) {
      const name = fm[0]; this.i += name.length;
      if (name === 'ATAN') { const a = this.value(); if (this.peek() !== '/') this.err('ATAN needs [a]/[b]'); this.i++; const b = this.value(); return Math.atan2(a, b) * 180 / Math.PI; }
      if (name === 'EXISTS') { this.i++; if (this.peek() !== '#') this.err('EXISTS needs a parameter'); this.i++; const n = this.paramName(); if (this.peek() !== ']') this.err('missing ]'); this.i++; return this.p.has(n) ? 1 : 0; }
      const f = FUNCS[name]; if (!f) this.err(`unknown function ${name}`); return f(this.value());
    }
    return this.number();
  }
  paramName() {
    if (this.peek() === '<') { const j = this.s.indexOf('>', this.i); if (j < 0) this.err('missing >'); const n = this.s.slice(this.i + 1, j).toLowerCase(); this.i = j + 1; return n; }
    const v = this.value(); if (v < 0 || v > 5602) this.err(`parameter #${v} out of range`); return String(Math.round(v));
  }
  paramRef() { const n = this.paramName(); const v = this.p.get(n); if (v === undefined) { if (/^\d+$/.test(n)) return 0; this.err(`named parameter #<${n}> is not defined`); } return v; }
  expr() {
    const PREC = { '**': 4, '*': 3, '/': 3, MOD: 3, '+': 2, '-': 2, EQ: 1, NE: 1, GT: 1, GE: 1, LT: 1, LE: 1, AND: 0, OR: 0, XOR: 0 };
    const readOp = () => { const m = /^(\*\*|\*|\/|\+|-|MOD|EQ|NE|GT|GE|LT|LE|AND|OR|XOR)/.exec(this.s.slice(this.i)); return m ? m[0] : null; };
    const apply = (op, a, b) => {
      if (op === '/' && b === 0) this.err('division by zero');
      return ({ '**': a ** b, '*': a * b, '/': a / b, MOD: a - b * Math.floor(a / b), '+': a + b, '-': a - b, EQ: +(Math.abs(a - b) < 1e-9), NE: +(Math.abs(a - b) >= 1e-9), GT: +(a > b), GE: +(a >= b), LT: +(a < b), LE: +(a <= b), AND: +(!!a && !!b), OR: +(!!a || !!b), XOR: +(!!a !== !!b) })[op];
    };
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
// Squeeze spaces but keep the contents of <named> parameters readable.
const squeeze = (code) => code.toUpperCase().replace(/\s+/g, '');

const OKW = ['ENDSUB', 'SUB', 'CALL', 'RETURN', 'ELSEIF', 'ELSE', 'ENDIF', 'IF', 'ENDWHILE', 'WHILE', 'DO', 'BREAK', 'CONTINUE', 'ENDREPEAT', 'REPEAT'];
function owordOf(code) { // structural parse of an O-word line (no evaluation)
  let s = squeeze(code); if (s[0] === '/') s = s.slice(1);
  s = s.replace(/^N\d+/, '');
  if (s[0] !== 'O') return null;
  let i = 1, name;
  if (s[i] === '<') { const j = s.indexOf('>', i); name = s.slice(i + 1, j).toLowerCase(); i = j + 1; }
  else { const m = /^\d+/.exec(s.slice(i)); if (!m) return null; name = String(parseInt(m[0], 10)); i += m[0].length; }
  const rest = s.slice(i);
  const kw = OKW.find((k) => rest.startsWith(k)) ?? null;
  return { name, kw, rest: kw ? rest.slice(kw.length) : rest };
}

export function parseBlock(raw, params, lineNo) {
  const { code, comments } = stripComments(raw);
  const s = squeeze(code);
  const sc = new Scanner(s, params, lineNo);
  const words = []; const assigns = [];
  let blockDelete = false;
  if (sc.peek() === '/') { blockDelete = true; sc.i++; }
  while (!sc.eof()) {
    const c = sc.peek();
    if (c === '%') { sc.i++; continue; }
    if (c === '#') { sc.i++; const name = sc.paramName(); if (sc.peek() !== '=') sc.err('= expected after parameter'); sc.i++; assigns.push([name, sc.expr()]); continue; }
    if (!/[A-Z]/.test(c)) sc.err(`unexpected "${c}"`);
    sc.i++;
    words.push([c, sc.value()]);
  }
  return { words, assigns, comments, blockDelete };
}

// Pre-scan a program for its O-word structure: subroutines, if/elseif/else, while, do-while, repeat, labels.
export function prescan(src, unitName = 'main') {
  const lines = src.split(/\r?\n/);
  const info = new Array(lines.length).fill(null); const subs = {}; const labels = {}; const stack = [];
  const fail = (i, m) => { throw new GcodeError(m, i + 1); };
  for (let i = 0; i < lines.length; i++) {
    const o = owordOf(stripComments(lines[i]).code); if (!o) continue;
    info[i] = { ...o };
    const top = stack[stack.length - 1];
    switch (o.kw) {
      case 'SUB': stack.push({ kw: 'SUB', name: o.name, i }); break;
      case 'ENDSUB': if (top?.kw !== 'SUB' || top.name !== o.name) fail(i, `o${o.name} endsub without a matching sub`); stack.pop(); subs[o.name] = { start: top.i, end: i }; info[top.i].end = i; info[i].sub = o.name; break;
      case 'IF': stack.push({ kw: 'IF', name: o.name, i, br: [i] }); break;
      case 'ELSEIF': case 'ELSE': if (top?.kw !== 'IF' || top.name !== o.name) fail(i, `o${o.name} ${o.kw.toLowerCase()} without a matching if`); top.br.push(i); break;
      case 'ENDIF': if (top?.kw !== 'IF' || top.name !== o.name) fail(i, `o${o.name} endif without a matching if`); stack.pop();
        top.br.forEach((b, k) => { info[b].next = top.br[k + 1] ?? i; info[b].end = i; }); break;
      case 'WHILE':
        if (top?.kw === 'DO' && top.name === o.name) { stack.pop(); info[i].doStart = top.i; info[top.i].end = i; }
        else stack.push({ kw: 'WHILE', name: o.name, i });
        break;
      case 'ENDWHILE': if (top?.kw !== 'WHILE' || top.name !== o.name) fail(i, `o${o.name} endwhile without a matching while`); stack.pop(); info[top.i].end = i; info[i].start = top.i; break;
      case 'DO': stack.push({ kw: 'DO', name: o.name, i }); break;
      case 'REPEAT': stack.push({ kw: 'REPEAT', name: o.name, i }); break;
      case 'ENDREPEAT': if (top?.kw !== 'REPEAT' || top.name !== o.name) fail(i, `o${o.name} endrepeat without a matching repeat`); stack.pop(); info[top.i].end = i; info[i].start = top.i; break;
      case 'BREAK': case 'CONTINUE': { const lp = [...stack].reverse().find((f) => ['WHILE', 'DO', 'REPEAT'].includes(f.kw) && f.name === o.name); if (!lp) fail(i, `o${o.name} ${o.kw.toLowerCase()} outside a loop with that number`); info[i].loop = lp.i; info[i].loopKw = lp.kw; break; }
      case 'RETURN': { const sb = [...stack].reverse().find((f) => f.kw === 'SUB'); if (!sb) fail(i, `o${o.name} return outside a subroutine`); break; }
      case 'CALL': break;
      case null: if (o.rest === '') labels[o.name] = i; break; // Fanuc-style program number (M98 target)
    }
  }
  // DO loops get their end index after the matching WHILE; patch break/continue targets now that ends are known
  if (stack.length) { const t = stack[stack.length - 1]; fail(t.i, `o${t.name} ${t.kw.toLowerCase()} is never closed`); }
  for (let i = 0; i < info.length; i++) if (info[i]?.loop !== undefined) info[i].loopEnd = info[info[i].loop].end;
  return { name: unitName, lines, info, subs, labels };
}

// ---------------------------------------------------------------- machine helpers
const r6 = (x) => Math.round(x * 1e6) / 1e6;
export const WCS_NAMES = ['G54', 'G55', 'G56', 'G57', 'G58', 'G59', 'G59.1', 'G59.2', 'G59.3'];
// Work offset number 1-500: 1-9 are G54..G59.3, 10-500 are the extended G54.1 P10..P500 (same numbering as P in G10 L2)
export const wcsName = (p) => (p <= 9 ? WCS_NAMES[p - 1] : `G54.1 P${p}`);
export const wcsNumber = (name) => { const i = WCS_NAMES.indexOf(name); if (i >= 0) return i + 1; const m = /P(\d+)/.exec(name); return m ? +m[1] : 1; };

export function defaultWcs(machine) {
  const ax = Object.fromEntries(machine.axes.map((a) => [a.name, a]));
  const w = {};
  if (machine.family === 'mill' || machine.family === 'router') {
    const clear = machine.work.spindle_nose_to_table_max_mm ?? machine.work.gantry_clearance_mm + ax.Z.travel_mm;
    w.X = ax.X.travel_mm / 2; w.Y = ax.Y.travel_mm / 2; w.Z = -(clear - ax.Z.travel_mm);
  } else if (machine.family === 'lathe') { w.X = 0; w.Z = machine.twin?.lathe_default_z0_mm ?? 120; }
  else if (machine.family === 'plasma') { w.X = 25; w.Y = 25; w.Z = 6; }
  return w;
}

// Electronic tool setter location (machine coordinates, Z = gauge-line height at which a zero-length tool would touch).
export function etsOf(machine) {
  if (machine.ets) return machine.ets;
  const ax = Object.fromEntries(machine.axes.map((a) => [a.name, a]));
  if (!ax.Z || machine.family === 'lathe' || machine.family === 'plasma') return null;
  return { X: ax.X.max_mm - 30, Y: ax.Y.min_mm + 30, Z: defaultWcs(machine).Z + 75, assumed: true };
}

export function newWcsTable(machine, given = {}) {
  const t = {};
  for (const n of WCS_NAMES) t[n] = { X: 0, Y: 0, Z: 0, A: 0, ...(given[n] ?? (n === 'G54' ? defaultWcs(machine) : {})) };
  for (const [k, v] of Object.entries(given)) if (!t[k]) t[k] = { X: 0, Y: 0, Z: 0, A: 0, ...v };
  return t;
}

// ---------------------------------------------------------------- interpreter
const CYCLES = new Set([73, 81, 82, 83, 84, 85, 86, 88, 89]);
const MOTION = new Set([0, 1, 2, 3, 33, 33.1, 38.2, 38.3, 38.4, 38.5, 76, 80, ...CYCLES]);

export function interpret(src, machine, opts = {}) {
  const fam = machine.family;
  const axes = machine.axes.map((a) => a.name);
  const axisDef = Object.fromEntries(machine.axes.map((a) => [a.name, a]));
  const lathe = fam === 'lathe', plasma = fam === 'plasma';
  const params = opts.params ?? new Map();
  const tools = opts.tools ?? {};
  const wcsTable = newWcsTable(machine, opts.wcs ?? {});
  const home = {}; for (const a of machine.axes) home[a.name] = a.home === 'zero' ? 0 : a.home === 'min' ? a.min_mm : a.max_mm;
  const maxBlocks = opts.maxBlocks ?? 2e6;

  const st = {
    units: opts.units === 'in' ? MM_PER_IN : 1, abs: true, arcAbs: false, plane: lathe ? 18 : 17,
    feedMode: lathe ? 95 : 94, motion: 0, wcs: opts.wcsActive ?? 'G54', retractR: true, F: 0, S: 0, css: null, cssMax: 0,
    spindle: 'OFF', coolant: { flood: false, mist: false }, tool: opts.tool ?? 0, nextTool: null,
    tlo: 0, tloOn: false, diameter: lathe, pos: { ...(opts.start ?? home) }, cycle: null,
    g92: { X: 0, Y: 0, Z: 0, A: 0 }, g92Saved: null, torch: false, ended: false, blend: opts.blend ?? null,
    ovr: { feed: true, spindle: true }, io: { ...(opts.outputs ?? {}) }, comp: null,
    g28: { ...home }, g30: { ...(opts.g30 ?? home) }, serial: opts.serial ?? 1,
  };
  st.prog = { ...st.pos };
  const out = { moves: [], events: [], errors: [], warnings: [], toolsUsed: new Set(), lines: 0, blocks: 0, probes: [] };
  const limits = opts.softLimits !== false;

  // parameter store with live system values
  const sysParam = (n) => {
    const wp = (a) => mach2prog(a, st.prog[a] ?? 0);
    switch (n) {
      case '_x': return wp('X'); case '_y': return wp('Y'); case '_z': return wp('Z'); case '_a': return wp('A');
      case '_metric': return st.units === 1 ? 1 : 0; case '_imperial': return st.units === 1 ? 0 : 1;
      case '_absolute': return st.abs ? 1 : 0; case '_incremental': return st.abs ? 0 : 1;
      case '_current_tool': case '5400': return st.tool; case '_selected_tool': return st.nextTool ?? -1;
      case '_feed': return st.F; case '_rpm': return st.S; case '_serial': return st.serial;
      case '_coord_system': case '5220': return wcsNumber(st.wcs);
      case '_line': return curLine; case '5403': return st.tloOn ? st.tlo / st.units : 0;
    }
    const k = +n;
    if (k >= 5221 && k <= 5390) { const ws = Math.floor((k - 5221) / 20), ax = (k - 5221) % 20; const w = wcsTable[WCS_NAMES[ws]]; const an = ['X', 'Y', 'Z', 'A'][ax]; if (w && an) return (w[an] ?? 0) / st.units; return 0; }
    if (k >= 5161 && k <= 5164) return (st.g28[['X', 'Y', 'Z', 'A'][k - 5161]] ?? 0) / st.units;
    if (k >= 5181 && k <= 5184) return (st.g30[['X', 'Y', 'Z', 'A'][k - 5181]] ?? 0) / st.units;
    if (k >= 5211 && k <= 5214) return (st.g92[['X', 'Y', 'Z', 'A'][k - 5211]] ?? 0) / st.units;
    return undefined;
  };
  const P = { get: (n) => { const s = sysParam(n); return s !== undefined ? s : params.get(n); }, has: (n) => sysParam(n) !== undefined || params.has(n), set: (n, v) => params.set(n, v) };
  let curLine = 0;

  const ev = (line, kind, data = {}) => out.events.push({ line, kind, ...data, at: out.moves.length });
  const warn = (line, msg) => { if (out.warnings.length < 500) out.warnings.push({ line, msg }); };

  const toolOff = (a) => {
    const t = tools[st.tool] ?? {};
    if (lathe) return a === 'X' ? (t.x ?? 0) : a === 'Z' ? (t.z ?? 0) : 0;
    if (a === 'Z' && st.tloOn) return st.tlo;
    return 0;
  };
  const UA = (a) => (axisDef[a]?.kind === 'rotary' ? 1 : st.units); // a rotary axis is in degrees in G20 and G21 alike
  const prog2mach = (a, v) => {
    let mm = v * UA(a); if (lathe && a === 'X' && st.diameter) mm /= 2;
    return mm + (wcsTable[st.wcs][a] ?? 0) + (st.g92[a] ?? 0) + toolOff(a);
  };
  function mach2prog(a, m) {
    let mm = m - (wcsTable[st.wcs][a] ?? 0) - (st.g92[a] ?? 0) - toolOff(a);
    if (lathe && a === 'X' && st.diameter) mm *= 2;
    return mm / UA(a);
  }
  const checkLimits = (p, line) => {
    if (!limits) return;
    for (const a of axes) {
      const d = axisDef[a]; const v = p[a];
      if (v < d.min_mm - 1e-6 || v > d.max_mm + 1e-6) throw new GcodeError(`soft limit: ${a} would go to ${v.toFixed(3)} mm machine (travel ${d.min_mm}..${d.max_mm} mm)`, line);
    }
  };
  const maxRpm = () => Math.max(...(machine.spindle?.ranges ?? [{ max_rpm: 0 }]).map((r) => r.max_rpm));
  const minRpm = () => Math.min(...(machine.spindle?.ranges ?? [{ min_rpm: 0 }]).map((r) => r.min_rpm));
  const spindleRpm = (xMach) => {
    if (st.spindle === 'OFF') return 0;
    if (st.css != null && lathe) {
      const r = Math.max(Math.abs(xMach), 0.1);
      const vs = st.units === 1 ? st.css * 1000 : st.css * 12 * MM_PER_IN;
      let rpm = vs / (2 * Math.PI * r); if (st.cssMax) rpm = Math.min(rpm, st.cssMax);
      return Math.min(rpm, maxRpm());
    }
    return st.S;
  };
  const feedMmMin = (line, xMach, pathLen) => {
    if (st.feedMode === 95) {
      const rpm = spindleRpm(xMach); if (!rpm) throw new GcodeError('G95 feed per revolution with the spindle stopped', line);
      return st.F * st.units * rpm;
    }
    if (st.feedMode === 93) { if (!st.blockF) throw new GcodeError('G93 inverse time: every feed move needs its own F word', line); return pathLen * st.F; }
    if (!st.F) throw new GcodeError('feed move with F = 0', line);
    return st.F * st.units;
  };
  const meta = () => ({ tool: st.tool, rpm: spindleRpm(st.pos.X), spindle: st.spindle, coolant: st.coolant.flood ? 'flood' : st.coolant.mist ? 'mist' : st.handFluid ? 'hand' : false,
    torch: st.torch, blend: st.blend, fovOff: !st.ovr.feed || undefined });

  const pushMove = (type, to, line, extra = {}) => {
    checkLimits(to, line);
    const from = { ...st.pos };
    let moved = false; for (const a of axes) if (Math.abs(to[a] - from[a]) > 1e-9) moved = true;
    if (!moved) { st.pos = { ...to }; return; }
    let feed = Infinity;
    if (type !== 'rapid') { if (extra.feed !== undefined) feed = extra.feed; else { let L = 0; for (const a of axes) L += (to[a] - from[a]) ** 2; feed = feedMmMin(line, to.X, Math.sqrt(L)); } }
    out.moves.push({ type, from, to: { ...to }, feed, line, ...meta(), ...extra, ...(unitName !== 'main' ? { unit: unitName } : {}) });
    st.pos = { ...to };
  };
  const pushDwell = (seconds, line, extra = {}) => {
    flushComp(line);
    out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds, line, ...meta(), ...extra });
  };

  // ---- plane helpers
  const PL = { 17: ['X', 'Y', 'Z', 'I', 'J'], 18: ['Z', 'X', 'Y', 'K', 'I'], 19: ['Y', 'Z', 'X', 'J', 'K'] };
  const uvOf = (p) => { const [a0, a1] = PL[st.plane]; return [p[a0] ?? 0, p[a1] ?? 0]; };
  const withUV = (p, uv) => { const [a0, a1] = PL[st.plane]; return { ...p, [a0]: uv[0], [a1]: uv[1] }; };

  // Emit an arc around centre c (plane coords) from the current position to `to` (full machine point).
  const emitArc = (c, r, cw, to, line, feed, turns = 0, full = false) => {
    const [a0, a1, ax] = PL[st.plane];
    const p0 = st.pos; const u0 = p0[a0], v0 = p0[a1], u1 = to[a0], v1 = to[a1];
    const t0 = Math.atan2(v0 - c[1], u0 - c[0]), t1 = Math.atan2(v1 - c[1], u1 - c[0]);
    let sw = t1 - t0;
    if (cw) { if (sw >= -1e-12) sw -= 2 * Math.PI; } else if (sw <= 1e-12) sw += 2 * Math.PI;
    if (full && Math.abs(Math.abs(sw) - 2 * Math.PI) > 1e-6 && Math.hypot(u1 - u0, v1 - v0) < 1e-7) sw = cw ? -2 * Math.PI : 2 * Math.PI;
    if (turns > 0) sw += (cw ? -1 : 1) * 2 * Math.PI * turns;
    const tol = opts.arcTol ?? 0.005;
    const maxStep = 2 * Math.acos(Math.max(-1, 1 - tol / Math.max(r, tol)));
    const n = Math.max(2, Math.ceil(Math.abs(sw) / Math.min(maxStep, Math.PI / 18)));
    const startOther = {}; const endOther = {}; for (const a of axes) if (a !== a0 && a !== a1) { startOther[a] = p0[a]; endOther[a] = to[a]; }
    const arcLen = Math.abs(sw) * r;
    let otherLen = 0; for (const a in startOther) otherLen += (endOther[a] - startOther[a]) ** 2;
    const f = feed ?? feedMmMin(line, to.X, Math.hypot(arcLen, Math.sqrt(otherLen)));
    for (let k = 1; k <= n; k++) {
      const t = t0 + sw * k / n; const p = { ...to };
      p[a0] = k === n ? u1 : c[0] + r * Math.cos(t); p[a1] = k === n ? v1 : c[1] + r * Math.sin(t);
      for (const a in startOther) p[a] = startOther[a] + (endOther[a] - startOther[a]) * k / n;
      pushMove('feed', p, line, { feed: f, arc: { cw, r } });
    }
  };

  // ---- cutter radius compensation (streamed): the last plane element is held back until the next one is known
  function compRadius(line) {
    const c = st.comp;
    if (c.d != null) return c.d;
    const t = tools[c.D ?? st.tool] ?? {};
    const r = lathe ? (t.nose_r ?? t.nose_radius ?? 0) : (t.diameter ?? 0) / 2;
    if (!(r > 0)) warn(line, `cutter compensation with tool ${c.D ?? st.tool} of zero radius: no offset applied`);
    return r;
  }
  const latheTip = (q) => ({ 1: [1, 1], 2: [-1, 1], 3: [-1, -1], 4: [1, -1], 5: [1, 0], 6: [0, 1], 7: [-1, 0], 8: [0, -1] })[q] ?? [0, 0];
  // lathe: the controlled point is the imaginary tip; offsets are computed for the nose centre
  const tipShift = (uv, sign = 1) => {
    if (!lathe || !st.comp) return uv;
    const t = tools[st.tool] ?? {}; const R = st.comp.R; const q = latheTip(t.orientation ?? t.q ?? 0);
    return [uv[0] + sign * q[0] * R, uv[1] + sign * q[1] * R]; // (Z, X)
  };
  function emitElement(pe, endUV, line) { // emit a held element up to endUV
    const to = withUV({ ...st.pos, ...pe.wEnd }, tipShift(endUV));
    if (pe.type === 'line') pushMove(pe.mtype, to, line, pe.mtype === 'feed' ? { feed: pe.feed } : {});
    else emitArc(tipShift(pe.c), pe.r, pe.cw, to, line, pe.feed, 0, pe.full);
  }
  function flushComp(line) {
    const c = st.comp; if (!c?.pending) return;
    const pe = c.pending; emitElement(pe, pe.b, line);
    c.last = { raw: pe.raw, off: pe }; c.pending = null;
  }
  function compMove(mtype, el, wEnd, line, feed) { // el: programmed element in plane coords
    const c = st.comp; const d = c.side * c.R;
    if (dist2(el.a, el.b) < 1e-9 && el.type === 'line') { // no plane motion: flush and move the other axes
      flushComp(line); pushMove(mtype, { ...st.pos, ...wEnd }, line, mtype === 'feed' ? { feed } : {}); return;
    }
    if (c.entry) {
      if (el.type !== 'line') throw new GcodeError('the first move after G41/G42 must be a straight line (G0/G1)', line);
      const L = dist2(el.a, el.b);
      if (L <= c.R + 1e-9) throw new GcodeError(`the entry move after G41/G42 (${L.toFixed(3)} mm) must be longer than the tool radius (${c.R.toFixed(3)} mm)`, line);
      const t = tanStart(el); const end = [el.b[0] - t[1] * d, el.b[1] + t[0] * d];
      const start = tipShift(uvOf(st.pos), -1);
      c.pending = { type: 'line', a: start, b: end, raw: { ...el, a: start }, mtype, wEnd, feed };
      c.entry = false; return;
    }
    let off; try { off = offsetElement(el, d); } catch (e) { throw new GcodeError(e.message, line); }
    const prev = c.pending ?? (c.last ? { ...c.last.off, flushed: true } : null);
    const prevRaw = c.pending ? c.pending.raw : c.last?.raw;
    let J;
    try { J = joinCorner(prev, off, el.a, d, tanEnd(prevRaw), tanStart(el)); }
    catch (e) { if (e instanceof CompError) throw new GcodeError(e.message, line); throw e; }
    if (c.pending) emitElement(c.pending, J.aEnd, line);
    else if (J.kind === 'concave') warn(line, 'cutter compensation: inside corner after a non-plane move could not be trimmed');
    if (J.arc) emitArc(tipShift(J.arc.c), J.arc.r, J.arc.cw, withUV({ ...st.pos }, tipShift(J.arc.b)), line, feed ?? (st.F ? st.F * st.units : undefined));
    else if (!c.pending && dist2(tipShift(uvOf(st.pos), -1), J.bStart) > 1e-7) pushMove(mtype, withUV({ ...st.pos }, tipShift(J.bStart)), line, mtype === 'feed' ? { feed } : {});
    c.pending = { ...off, a: J.bStart, raw: el, mtype, wEnd, feed };
    c.last = null;
  }

  // Straight move (G0/G1 and friends) to a full machine target, through cutter comp when it is on.
  const linear = (mtype, tgt, line, extra = {}) => {
    const progTo = { ...tgt };
    if (st.comp && !extra.noComp) {
      const [a0, a1] = PL[st.plane]; const wEnd = {}; for (const a of axes) if (a !== a0 && a !== a1) wEnd[a] = tgt[a];
      const el = { type: 'line', a: uvOf(st.prog), b: uvOf(tgt) };
      const feed = mtype === 'feed' ? (extra.feed ?? feedMmMin(line, tgt.X, dist2(el.a, el.b))) : undefined;
      compMove(mtype, el, wEnd, line, feed);
    } else pushMove(mtype, tgt, line, extra);
    st.prog = progTo; if (!st.comp) st.prog = { ...st.pos };
  };

  // ---- arcs (G2/G3)
  const arcMove = (cw, target, w, line) => {
    const [a0, a1, , o0, o1] = PL[st.plane];
    if (!axes.includes(a0) || !axes.includes(a1)) throw new GcodeError(`arc in plane G${st.plane} is not possible on this machine`, line);
    const p0 = st.prog; const u0 = p0[a0], v0 = p0[a1], u1 = target[a0], v1 = target[a1];
    const xScale = (k) => (lathe && st.diameter && k === 'I' ? 1 : 1);
    let cu, cv;
    if (w.R !== undefined) {
      const R = w.R * st.units; const dx = u1 - u0, dy = v1 - v0; const d = Math.hypot(dx, dy);
      if (d < 1e-9) throw new GcodeError('R-format arc with identical start and end', line);
      if (d > 2 * Math.abs(R) + 1e-6) throw new GcodeError(`R-format arc radius ${Math.abs(R).toFixed(4)} too small for chord ${d.toFixed(4)}`, line);
      const h = Math.sqrt(Math.max(R * R - d * d / 4, 0)); const mu = (u0 + u1) / 2, mv = (v0 + v1) / 2;
      const s = (cw ? 1 : -1) * (R > 0 ? 1 : -1);
      cu = mu + s * h * (dy / d); cv = mv - s * h * (dx / d);
    } else {
      if (w[o0] === undefined && w[o1] === undefined) throw new GcodeError('arc needs I/J/K or R', line);
      if (st.arcAbs) { cu = prog2mach(a0, w[o0] ?? mach2prog(a0, u0)); cv = prog2mach(a1, w[o1] ?? mach2prog(a1, v0)); }
      else { cu = u0 + (w[o0] ?? 0) * st.units * xScale(o0); cv = v0 + (w[o1] ?? 0) * st.units * xScale(o1); }
    }
    const r0 = Math.hypot(u0 - cu, v0 - cv), r1 = Math.hypot(u1 - cu, v1 - cv);
    if (r0 < 1e-7) throw new GcodeError('arc with zero radius', line);
    if (Math.abs(r0 - r1) > Math.max(0.002 * st.units, 0.0005 * r0)) throw new GcodeError(`arc end radius ${r1.toFixed(4)} mm differs from start radius ${r0.toFixed(4)} mm`, line);
    const turns = w.P ? Math.max(0, Math.round(w.P) - 1) : 0;
    const full = Math.hypot(u1 - u0, v1 - v0) < 1e-7;
    if (st.comp) {
      if (turns) throw new GcodeError('multi-turn arcs (P) are not allowed with cutter compensation', line);
      const wEnd = {}; for (const a of axes) if (a !== a0 && a !== a1) wEnd[a] = target[a];
      let swLen = 0; { const t0 = Math.atan2(v0 - cv, u0 - cu), t1 = Math.atan2(v1 - cv, u1 - cu); let s = t1 - t0; if (cw) { if (s >= -1e-12) s -= 2 * Math.PI; } else if (s <= 1e-12) s += 2 * Math.PI; swLen = Math.abs(s) * r0; }
      compMove('feed', { type: 'arc', a: [u0, v0], b: [u1, v1], c: [cu, cv], r: r0, cw, full }, wEnd, line, feedMmMin(line, target.X, swLen));
      st.prog = { ...target };
    } else {
      emitArc([cu, cv], r0, cw, target, line, undefined, turns, full);
      st.prog = { ...st.pos };
    }
  };

  // ---- canned cycles (XY plane, along Z)
  const cycleMove = (w, line, cmd) => {
    if (st.plane !== 17) throw new GcodeError('canned cycles run in G17 (XY plane) only', line);
    if (st.comp) throw new GcodeError('canned cycles are not allowed with cutter compensation on', line);
    const c = st.cycle ?? {};
    for (const k of ['R', 'Q', 'P', 'Z']) if (w[k] !== undefined) c[k] = w[k];
    c.cmd = cmd; st.cycle = c;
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
      const feed = feedMmMin(line, st.pos.X, zR - zB);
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
          if (!machine.spindle?.rigid_tap) warn(line, 'G84 on a machine without rigid tapping: use a tension/compression tap holder');
        }
        pushMove('feed', { ...st.pos, Z: zB }, line, { feed, cycle: cmd });
      }
      if ((cmd === 82 || cmd === 89 || cmd === 88) && c.P) out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: c.P, line, ...meta() });
      if (cmd === 84) out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: 0.2, line, ...meta(), reverse: true });
      if (cmd === 86) { out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: 0.5, line, ...meta(), spindle: 'OFF', rpm: 0 }); }
      if (cmd === 88) { out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: 0, line, ...meta(), stop: true, message: 'G88: retract the tool by hand, then press Cycle start' }); }
      if (cmd === 84 || cmd === 85 || cmd === 89) pushMove('feed', { ...st.pos, Z: zR }, line, { feed, cycle: cmd });
      pushMove('rapid', { ...st.pos, Z: clearZ }, line, { cycle: cmd });
    }
    st.prog = { ...st.pos };
  };

  const threadG76 = (w, line) => {
    if (!lathe) throw new GcodeError('G76 is a lathe cycle', line);
    const Pp = w.P * st.units, I = w.I * st.units, J = w.J * st.units, K = w.K * st.units;
    if (!(Pp > 0 && J > 0 && K > 0) || w.Z === undefined || w.I === undefined) throw new GcodeError('G76 needs P, Z, I, J and K', line);
    const R = w.R ?? 1, Q = (w.Q ?? 29.5) * Math.PI / 180, H = Math.round(w.H ?? 0);
    const start = { ...st.pos }; const zEnd = prog2mach('Z', w.Z);
    const driveR = start.X; const peakR = driveR + I; const sign = I < 0 ? -1 : 1;
    const rpm = spindleRpm(start.X); if (!rpm) throw new GcodeError('G76 with the spindle stopped', line);
    const feed = Pp * rpm;
    const depths = []; let n = 1, d = J;
    while (d < K - 1e-9) { depths.push(d); n++; d = J * Math.pow(n, 1 / R); }
    depths.push(K); for (let h = 0; h < H; h++) depths.push(K);
    for (const dep of depths) {
      const zShift = -Math.tan(Q) * dep * Math.sign(zEnd - start.Z || -1);
      pushMove('rapid', { ...st.pos, X: peakR + sign * dep, Z: start.Z + zShift }, line, { cycle: 76 });
      pushMove('feed', { ...st.pos, Z: zEnd }, line, { feed, cycle: 76, sync: true });
      pushMove('rapid', { ...st.pos, X: driveR }, line, { cycle: 76 });
      pushMove('rapid', { ...st.pos, Z: start.Z }, line, { cycle: 76 });
    }
    ev(line, 'thread', { passes: depths.length, pitch_mm: Pp });
    st.prog = { ...st.pos };
  };

  // ---- probing: G38.2..5 against the probe model (sim) or a recorded trip (real machine)
  const probeMove = (code, tgt, line) => {
    if (st.comp) throw new GcodeError('probing is not allowed with cutter compensation on', line);
    if (st.feedMode !== 94 || !st.F) throw new GcodeError(`G${code} needs a feed rate in G94`, line);
    const towards = code === 38.2 || code === 38.3;
    const res = opts.probe ? opts.probe({ ...st.pos }, { ...tgt }, { towards, tool: st.tool }) : { hit: false };
    const ok = !!res?.hit;
    if (!ok && (code === 38.2 || code === 38.4)) throw new GcodeError(`G${code}: the probe move ended without ${towards ? 'touching' : 'leaving'} anything`, line);
    const end = ok ? { ...st.pos, ...res.at } : tgt;
    pushMove('feed', end, line, { probe: code });
    for (const [k, a] of [[5061, 'X'], [5062, 'Y'], [5063, 'Z'], [5064, 'A']]) params.set(String(k), axes.includes(a) ? mach2prog(a, end[a]) : 0);
    params.set('5070', ok ? 1 : 0);
    out.probes.push({ line, code, hit: ok, at: { ...end } });
    ev(line, 'probe', { hit: ok, at: { ...end } });
    st.prog = { ...st.pos };
  };

  // ---- G37 electronic tool setter
  const g37 = (w, measure, line) => {
    if (!(fam === 'mill' || fam === 'router')) throw new GcodeError('G37 is for mills and routers', line);
    if (st.comp) throw new GcodeError('G37 with cutter compensation on', line);
    const ets = etsOf(machine);
    if (!machine.tooling?.tool_setter?.fitted && !st.etsWarned) { st.etsWarned = true; warn(line, 'no tool setter is recorded for this machine: the simulated setter location is assumed'); }
    flushComp(line);
    pushMove('rapid', { ...st.pos, Z: home.Z }, line, { ets: true });
    pushMove('rapid', { ...st.pos, X: ets.X, Y: ets.Y }, line, { ets: true });
    const t = tools[st.tool] ?? {}; const trueLen = t.true_length ?? t.length ?? 0;
    const approach = Math.min(home.Z, ets.Z + (t.length ?? trueLen) + 10);
    pushMove('rapid', { ...st.pos, Z: approach }, line, { ets: true });
    if (!measure) { st.prog = { ...st.pos }; return; }
    if (st.tool === 0) throw new GcodeError('G37 needs a tool in the spindle (T0 is loaded)', line);
    const contact = ets.Z + trueLen;
    if (contact > approach) throw new GcodeError('G37: the tool is longer than the tool table says; the setter would be hit on the approach', line);
    pushMove('feed', { ...st.pos, Z: contact }, line, { feed: 250, probe: 37 });
    pushMove('rapid', { ...st.pos, Z: home.Z }, line, { ets: true });
    const h = w.H !== undefined ? Math.round(w.H) : st.tool; const old = tools[h]?.length;
    if (w.P !== undefined && old !== undefined && Math.abs(trueLen - old) > Math.abs(w.P) * st.units) throw new GcodeError(`G37: measured length ${trueLen.toFixed(3)} mm differs from the table (${old.toFixed(3)} mm) by more than P`, line);
    tools[h] = { ...(tools[h] ?? {}), length: trueLen };
    st.tlo = trueLen; st.tloOn = true;
    ev(line, 'tool_measured', { tool: h, length: trueLen }); ev(line, 'tlo', { h, length: trueLen });
    st.prog = { ...st.pos };
  };

  // ---- G47 engraving (text from the block comment; '#' is replaced by the serial number)
  const g47 = (w, comments, line) => {
    if (!(fam === 'mill' || fam === 'router')) throw new GcodeError('G47 engraving is for mills and routers', line);
    if (w.Z === undefined || w.R === undefined) throw new GcodeError('G47 needs Z (depth) and R (retract)', line);
    const digits = w.D !== undefined ? Math.round(w.D) : 0;
    const serial = String(st.serial).padStart(digits, '0');
    const txt = comments.filter((c) => !/^MSG,/i.test(c)).join(' ');
    const text = txt ? (txt.includes('#') ? txt.replace(/#/g, serial) : txt) : serial;
    const height = (w.Q ?? (st.units === 1 ? 5 : 0.2)) * st.units;
    const { strokes, unknown } = textStrokes(text, { height, width: w.P !== undefined ? w.P * st.units : null });
    if (unknown.length) warn(line, `G47: no glyph for ${unknown.join(' ')}; printed as ?`);
    const x0 = w.X !== undefined ? prog2mach('X', w.X) : st.pos.X; const y0 = w.Y !== undefined ? prog2mach('Y', w.Y) : st.pos.Y;
    const zR = prog2mach('Z', w.R), zC = prog2mach('Z', w.Z);
    pushMove('rapid', { ...st.pos, Z: Math.max(st.pos.Z, zR) }, line);
    for (const s of strokes) {
      pushMove('rapid', { ...st.pos, X: x0 + s[0][0], Y: y0 + s[0][1] }, line, { engrave: true });
      pushMove('rapid', { ...st.pos, Z: zR }, line);
      pushMove('feed', { ...st.pos, Z: zC }, line, { engrave: true });
      for (let k = 1; k < s.length; k++) pushMove('feed', { ...st.pos, X: x0 + s[k][0], Y: y0 + s[k][1] }, line, { engrave: true });
      pushMove('rapid', { ...st.pos, Z: zR }, line);
    }
    ev(line, 'engrave', { text, serial: st.serial });
    st.serial++; params.set('_serial_next', st.serial);
    st.prog = { ...st.pos };
  };

  // ---------------------------------------------------------------- one block
  function execBlock(b, line) {
    const w = {}; const G = []; const M = [];
    for (const [k, v] of b.words) {
      if (k === 'N') continue;
      if (k === 'G') G.push(Math.round(v * 10) / 10);
      else if (k === 'M') M.push(Math.round(v));
      else { if (w[k] !== undefined) throw new GcodeError(`word ${k} repeated in one block`, line); w[k] = v; }
    }
    for (const [n, v] of b.assigns) params.set(n, v);
    for (const c of b.comments) if (/^MSG,/i.test(c)) {
      const text = c.slice(4).trim(); ev(line, 'message', { text });
      const fl = /^FLUID:\s*/i.exec(text); st.lastMsg = fl ? text.slice(fl[0].length) : text; if (fl) { st.handFluid = true; st.lastMsgFluid = true; } else st.lastMsgFluid = false; // operator applies cutting fluid by hand at the next stop
    }
    if (!G.length && !M.length && !Object.keys(w).length) return null;
    const endAfter = M.includes(2) || M.includes(30);
    const pauseAfter = M.includes(0) ? 'M0' : M.includes(1) ? 'M1' : null;
    let directive = null;
    for (const g of G) if (!KNOWN_G.has(g)) throw new GcodeError(`G${g} is not supported on this controller`, line);
    for (const m of M) if (!KNOWN_M.has(m) && !(m >= 100 && m <= 199)) throw new GcodeError(`M${m} is not supported on this controller`, line);
    st.blockF = w.F !== undefined;

    // feed mode, F, S, T
    for (const g of G) if (g === 93 || g === 94 || g === 95) st.feedMode = g;
    if (w.F !== undefined) st.F = w.F;
    if (w.S !== undefined) { if (G.includes(96)) { st.css = w.S; if (w.D !== undefined) st.cssMax = w.D; } else st.S = w.S; }
    if (G.includes(96) && w.S === undefined && st.css == null) throw new GcodeError('G96 needs S (surface speed)', line);
    if (G.includes(97)) { st.css = null; if (w.S !== undefined) st.S = w.S; }
    if (w.T !== undefined && !G.includes(10)) {
      st.nextTool = Math.round(w.T);
      if (lathe) { const t = Math.floor(st.nextTool / 100) || st.nextTool; flushComp(line); st.tool = t; out.toolsUsed.add(t); ev(line, 'tool', { tool: t }); if (machine.tooling?.kind && /quick-change/i.test(machine.tooling.kind) && t !== st.lastLatheTool) { pushDwell(0, line, { stop: true, toolchange: t, message: `Fit tool T${t} in the tool post, then press Cycle start` }); } st.lastLatheTool = t; }
    }
    if (w.S !== undefined && st.css == null && st.S > 0 && machine.spindle?.ranges) {
      if (st.S > maxRpm()) throw new GcodeError(`S${st.S} is above the spindle maximum ${maxRpm()} rpm`, line);
      if (st.S < minRpm()) warn(line, `S${st.S} is below the spindle minimum ${minRpm()} rpm`);
    }
    // M61 set current tool without a change
    if (M.includes(61)) { if (w.Q === undefined) throw new GcodeError('M61 needs Q', line); st.tool = Math.round(w.Q); out.toolsUsed.add(st.tool); ev(line, 'tool', { tool: st.tool, set: true }); }
    // tool change
    if (M.includes(6)) {
      if (st.nextTool == null) throw new GcodeError('M6 without a T word', line);
      if (st.comp) throw new GcodeError('tool change with cutter compensation on (program G40 first)', line);
      const changer = opts.atc !== undefined ? opts.atc : machine.tooling?.changer;
      const inCarousel = !changer?.pockets || Object.values(changer.pockets).includes(st.nextTool);
      const atc = changer && inCarousel ? changer : null;
      if (changer && !inCarousel) warn(line, `T${st.nextTool} is not in the tool changer: the operator loads it by hand`);
      pushDwell(atc ? (atc.change_s ?? machine.twin?.atc_change_s ?? 8) : (machine.twin?.manual_change_s ?? 30), line, { toolchange: st.nextTool, stop: !atc && opts.manualToolStop !== false, message: atc ? undefined : `Change to tool T${st.nextTool}${tools[st.nextTool]?.description ? ' (' + tools[st.nextTool].description + ')' : ''}, then press Cycle start` });
      st.tool = st.nextTool; out.toolsUsed.add(st.tool); ev(line, 'tool', { tool: st.tool, manual: !atc });
    }
    for (const m of M) {
      if (m === 3 || m === 4) {
        if (plasma) { if (!machine.torch?.fitted && !st.dryWarned) { st.dryWarned = true; warn(line, 'no plasma cutter is fitted: dry run, the torch is commanded but no arc is struck'); } st.torch = true; ev(line, 'torch', { on: true, arc: !!machine.torch?.fitted }); pushDwell(machine.twin?.arc_start_s ?? 0.3, line, { pierce: true }); continue; }
        if (m === 4 && machine.spindle?.reversible === false) throw new GcodeError('M4 reverse is not available', line);
        if (!(st.S > 0) && st.css == null) throw new GcodeError(`M${m} with S = 0`, line);
        st.spindle = m === 3 ? 'CW' : 'CCW'; ev(line, 'spindle', { dir: st.spindle, rpm: spindleRpm(st.pos.X) });
        pushDwell(machine.twin?.spindle_ramp_s ?? 1.5, line, { spinup: true });
      }
      if (m === 5) { if (plasma) { flushComp(line); st.torch = false; ev(line, 'torch', { on: false }); } else { flushComp(line); st.spindle = 'OFF'; ev(line, 'spindle', { dir: 'OFF' }); } }
      if (m === 7) st.coolant.mist = true;
      if (m === 8) st.coolant.flood = true;
      if (m === 9) { st.coolant.mist = false; st.coolant.flood = false; st.handFluid = false; }
      if ((m === 7 && machine.coolant?.mist === false) || (m === 8 && machine.coolant?.flood === false) || ((m === 7 || m === 8) && machine.coolant && !machine.coolant.flood && !machine.coolant.mist && machine.coolant.fitted === false)) warn(line, `M${m}: no ${m === 7 ? 'mist' : 'flood'} coolant is fitted on this machine (output only)`);
      if (m === 7 || m === 8 || m === 9) ev(line, 'coolant', { ...st.coolant });
      if (m === 0 || m === 1) ev(line, 'pause', { optional: m === 1 });
      if (m === 10 || m === 11) { if (!lathe) throw new GcodeError(`M${m} (collet closer) is lathe-only`, line); ev(line, 'collet', { closed: m === 10 }); pushDwell(0.5, line, { collet: m === 10 ? 'close' : 'open' }); }
      if (m === 48) { st.ovr.feed = true; st.ovr.spindle = true; ev(line, 'override', { ...st.ovr }); }
      if (m === 49) { st.ovr.feed = false; st.ovr.spindle = false; ev(line, 'override', { ...st.ovr }); }
      if (m === 50) { st.ovr.feed = w.P === undefined ? true : !!w.P; ev(line, 'override', { ...st.ovr }); }
      if (m === 51) { st.ovr.spindle = w.P === undefined ? true : !!w.P; ev(line, 'override', { ...st.ovr }); }
      if (m >= 62 && m <= 65) {
        if (w.P === undefined) throw new GcodeError(`M${m} needs P (output number)`, line);
        const p = Math.round(w.P); const maxOut = machine.io?.outputs ?? 4;
        if (p < 0 || p >= maxOut) throw new GcodeError(`M${m} P${p}: outputs are numbered 0 to ${maxOut - 1}`, line);
        const on = m === 62 || m === 64; st.io['out' + p] = on;
        if (m >= 64) pushDwell(0, line, { output: { p, on } }); else ev(line, 'output_sync', { p, on });
        ev(line, 'output', { m, p, on });
      }
      if (m === 66) {
        const p = Math.round(w.P ?? -1); const L = Math.round(w.L ?? 0);
        if (p < 0 || p > 3) throw new GcodeError('M66 needs P0 to P3', line);
        if (L !== 0 && !(w.Q > 0)) throw new GcodeError('M66 with L > 0 needs a timeout Q > 0', line);
        const val = opts.inputs?.['in' + p] ?? (L === 0 ? 0 : null);
        params.set('5399', L === 0 ? (val ? 1 : 0) : 1);
        if (L > 0) pushDwell(0, line, { wait: { p, l: L, q: w.Q }, message: `Waiting for input ${p}` });
      }
      if (m === 98) {
        if (w.P === undefined) throw new GcodeError('M98 needs P (program number)', line);
        directive = { call98: String(Math.round(w.P)), times: Math.max(1, Math.round(w.L ?? 1)) };
      }
      if (m === 99) directive = { ret99: true };
      if (m >= 100 && m <= 199) { pushDwell(0, line, { user_m: m, p: w.P, q: w.Q }); ev(line, 'user_m', { m, p: w.P, q: w.Q }); }
      if (m >= 301 && m <= 303) ev(line, 'camera', { m });
    }
    // dwell, plane, units, comp, TLO, WCS, distance modes, path control
    if (G.includes(4)) { if (w.P === undefined) throw new GcodeError('G4 needs P (seconds)', line); pushDwell(w.P, line); }
    for (const g of G) {
      if (g === 17 || g === 18 || g === 19) { if (st.comp && g !== st.plane) throw new GcodeError('plane change with cutter compensation on', line); st.plane = g; }
      if (g === 20) st.units = MM_PER_IN; if (g === 21) st.units = 1;
      if (g === 7) { if (!lathe) throw new GcodeError('G7 is lathe-only', line); st.diameter = true; }
      if (g === 8) throw new GcodeError(lathe ? 'G8 radius mode is not used: the lathe is programmed in diameter (G7)' : 'G8 is lathe-only', line);
      if (g === 40) { flushComp(line); if (st.comp) ev(line, 'comp', { on: false }); st.comp = null; st.prog = { ...st.pos }; }
      if (g === 41 || g === 42 || g === 41.1 || g === 42.1) {
        if (st.comp) throw new GcodeError('cutter compensation is already on (program G40 first)', line);
        if (!lathe && st.plane !== 17) throw new GcodeError('cutter compensation on a mill runs in G17 only', line);
        if (lathe && st.plane !== 18) throw new GcodeError('lathe nose radius compensation runs in G18 only', line);
        st.comp = { side: g === 41 || g === 41.1 ? 1 : -1, D: g % 1 === 0 && w.D !== undefined ? Math.round(w.D) : undefined, d: g % 1 !== 0 ? ((w.D ?? 0) * st.units) / 2 : null, entry: true, pending: null, last: null };
        st.comp.R = compRadius(line);
        if (!(st.comp.R > 0)) st.comp = null; else ev(line, 'comp', { on: true, side: g, radius: st.comp.R });
      }
      if (g === 43) {
        const h = Math.round(w.H ?? st.tool); const t = tools[h];
        if (!t || t.length === undefined) warn(line, `G43 H${h}: no tool length in the tool table, using 0`);
        st.tlo = t?.length ?? 0; st.tloOn = true; ev(line, 'tlo', { h, length: st.tlo });
      }
      if (g === 43.1) { st.tlo = (w.Z ?? 0) * st.units; st.tloOn = true; }
      if (g === 49) { st.tloOn = false; st.tlo = 0; }
      if (WCS_NAMES.includes(`G${g}`)) { if (st.comp) throw new GcodeError('coordinate system change with cutter compensation on', line); st.wcs = `G${g}`; ev(line, 'wcs_select', { name: st.wcs }); }
      if (g === 54.1) {
        const p = Math.round(w.P ?? 0); if (p < 1 || p > 500) throw new GcodeError('G54.1 needs P1 to P500', line);
        const name = wcsName(p); if (!wcsTable[name]) wcsTable[name] = { X: 0, Y: 0, Z: 0, A: 0 }; st.wcs = name; ev(line, 'wcs_select', { name });
      }
      if (g === 90) st.abs = true; if (g === 91) st.abs = false;
      if (g === 90.1) st.arcAbs = true; if (g === 91.1) st.arcAbs = false;
      if (g === 98) st.retractR = false; if (g === 99) st.retractR = true;
      if (g === 61 || g === 61.1) st.blend = 0;
      if (g === 64) st.blend = w.P !== undefined ? w.P * st.units : null;
    }
    // G10 tables
    if (G.includes(10)) {
      const L = Math.round(w.L ?? 0); const Pn = Math.round(w.P ?? 0);
      const toolNo = Pn;
      if (L === 1 || L === 10 || L === 11) {
        if (toolNo < 1) throw new GcodeError(`G10 L${L} needs P (tool number)`, line);
        const t = tools[toolNo] = { ...(tools[toolNo] ?? {}) };
        if (L === 1) {
          if (w.R !== undefined) { if (lathe) t.nose_r = w.R * st.units; else t.diameter = 2 * w.R * st.units; }
          if (w.Z !== undefined) { if (lathe) t.z = w.Z * st.units; else t.length = w.Z * st.units; }
          if (w.X !== undefined && lathe) t.x = w.X * st.units / (st.diameter ? 2 : 1);
          if (w.Q !== undefined) t.orientation = Math.round(w.Q);
        } else {
          const ref = L === 11 ? wcsTable['G59.3'] : wcsTable[st.wcs];
          const g92 = L === 11 ? { X: 0, Z: 0 } : st.g92;
          if (w.Z !== undefined) { const off = st.pos.Z - (ref.Z ?? 0) - (g92.Z ?? 0) - w.Z * st.units; if (lathe) t.z = off; else t.length = off; }
          if (w.X !== undefined && lathe) t.x = st.pos.X - (ref.X ?? 0) - (g92.X ?? 0) - w.X * st.units / (st.diameter ? 2 : 1);
          if (w.R !== undefined) { if (lathe) t.nose_r = w.R * st.units; else t.diameter = 2 * w.R * st.units; }
        }
        if (toolNo === st.tool && st.tloOn && !lathe) st.tlo = t.length ?? 0;
        ev(line, 'tool_table', { tool: toolNo, entry: { ...t } });
        return null;
      }
      if (L === 2 || L === 20) {
        if (Pn < 0 || Pn > 500) throw new GcodeError(`G10 L${L} P${Pn}: coordinate systems are P0 (current) or P1 to P500`, line);
        const name = Pn === 0 ? st.wcs : wcsName(Pn);
        if (!wcsTable[name]) wcsTable[name] = { X: 0, Y: 0, Z: 0, A: 0 };
        for (const a of axes) if (w[a] !== undefined) {
          let mm = w[a] * UA(a); if (lathe && a === 'X' && st.diameter) mm /= 2;
          if (L === 2) wcsTable[name][a] = mm;
          else wcsTable[name][a] = st.pos[a] - toolOff(a) - mm - (st.g92[a] ?? 0);
        }
        if (w.R !== undefined) wcsTable[name].R = w.R;
        ev(line, 'wcs', { name, offsets: { ...wcsTable[name] } });
        return null;
      }
      throw new GcodeError(`G10 L${L} is not supported`, line);
    }
    if (G.includes(92)) { for (const a of axes) if (w[a] !== undefined) { st.g92[a] = 0; st.g92[a] = st.pos[a] - prog2mach(a, w[a]); } return null; }
    if (G.includes(92.1)) { st.g92 = { X: 0, Y: 0, Z: 0, A: 0 }; st.g92Saved = null; }
    if (G.includes(92.2)) { st.g92Saved = st.g92; st.g92 = { X: 0, Y: 0, Z: 0, A: 0 }; }
    if (G.includes(92.3)) { if (st.g92Saved) st.g92 = st.g92Saved; }
    if (G.includes(28.1)) { st.g28 = { ...st.pos }; ev(line, 'g28_set', { pos: { ...st.pos } }); }
    if (G.includes(30.1)) { st.g30 = { ...st.pos }; ev(line, 'g30_set', { pos: { ...st.pos } }); }

    // motion
    if (G.includes(28) || G.includes(30)) {
      if (st.comp) throw new GcodeError(`G${G.includes(28) ? 28 : 30} with cutter compensation on`, line);
      const stored = G.includes(28) ? st.g28 : st.g30;
      // intermediate point: absolute in G90, a distance from here in G91 (the common "G91 G28 Z0" idiom)
      const via = { ...st.pos }; for (const a of axes) if (w[a] !== undefined) via[a] = st.abs ? prog2mach(a, w[a]) : st.pos[a] + w[a] * UA(a) * (lathe && a === 'X' && st.diameter ? 0.5 : 1);
      pushMove('rapid', via, line);
      const named = axes.filter((a) => w[a] !== undefined);
      const tgt = { ...st.pos }; for (const a of (named.length ? named : axes)) tgt[a] = stored[a];
      // Z first, then the others, as the machine does it
      if (axes.includes('Z') && tgt.Z !== st.pos.Z) pushMove('rapid', { ...st.pos, Z: tgt.Z }, line);
      pushMove('rapid', tgt, line); st.prog = { ...st.pos };
      return directive;
    }
    if (G.includes(37) || G.includes(37.1)) { g37(w, G.includes(37), line); return directive; }
    if (G.includes(47)) { g47(w, b.comments, line); return directive; }
    const motionG = G.filter((g) => MOTION.has(g));
    if (motionG.length > 1) throw new GcodeError(`two motion codes in one block: G${motionG.join(' G')}`, line);
    if (motionG.length) st.motion = motionG[0];
    if (st.motion === 80) st.cycle = null;
    const hasAxis = axes.some((a) => w[a] !== undefined);
    if (G.includes(53)) {
      if (st.comp) throw new GcodeError('G53 with cutter compensation on', line);
      const tgt = { ...st.pos }; for (const a of axes) if (w[a] !== undefined) tgt[a] = w[a] * st.units;
      pushMove(st.motion === 1 ? 'feed' : 'rapid', tgt, line); st.prog = { ...st.pos }; return directive;
    }
    if (G.includes(76)) { threadG76(w, line); st.motion = 0; return directive; }
    if (!hasAxis) { if (!(motionG.length && CYCLES.has(st.motion) && w.Z !== undefined)) return directive; }
    if (CYCLES.has(st.motion)) { cycleMove(w, line, st.motion); return directive; }
    const base = st.prog;
    const tgt = { ...base };
    for (const a of axes) if (w[a] !== undefined) tgt[a] = st.abs ? prog2mach(a, w[a]) : base[a] + w[a] * UA(a) * (lathe && a === 'X' && st.diameter ? 0.5 : 1);
    if (st.motion === 0) linear('rapid', tgt, line);
    else if (st.motion === 1) linear('feed', tgt, line);
    else if (st.motion === 2 || st.motion === 3) arcMove(st.motion === 2, tgt, w, line);
    else if (st.motion === 33) {
      if (w.K === undefined) throw new GcodeError('G33 needs K (pitch)', line);
      const rpm = spindleRpm(st.pos.X); if (!rpm) throw new GcodeError('G33 with the spindle stopped', line);
      linear('feed', tgt, line, { feed: w.K * st.units * rpm, sync: true, noComp: true });
    } else if (st.motion === 33.1) {
      if (w.K === undefined) throw new GcodeError('G33.1 needs K (pitch)', line);
      const rpm = spindleRpm(st.pos.X); if (!rpm) throw new GcodeError('G33.1 rigid tapping with the spindle stopped', line);
      if (!machine.spindle?.rigid_tap) warn(line, 'G33.1 rigid tapping on a machine that is not set up for it');
      const start = { ...st.pos }; const f = w.K * st.units * rpm;
      pushMove('feed', tgt, line, { feed: f, sync: true, tap: true });
      out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: 0.15, line, ...meta(), reverse: true });
      pushMove('feed', start, line, { feed: f, sync: true, tap: true }); st.prog = { ...st.pos };
    } else if ([38.2, 38.3, 38.4, 38.5].includes(st.motion)) { probeMove(st.motion, tgt, line); st.motion = 0; }
    else if (st.motion === 80) throw new GcodeError('axis words with G80 and no motion mode', line);
    return directive;
  }

  // ---------------------------------------------------------------- program flow (O-words, M98/M99)
  let unitName = 'main';
  let U;
  try { U = prescan(src, 'main'); } catch (e) { if (e instanceof GcodeError) { out.errors.push({ line: e.line, msg: e.message }); return finish(); } throw e; }
  const units = { main: U };
  const frames = []; let pc = 0; const repeatCount = new Map();
  const localKeys = () => [...params.keys()].filter((k) => (/^\d+$/.test(k) && +k >= 1 && +k <= 30) || (!/^\d+$/.test(k) && !k.startsWith('_')));
  const enterSub = (unit, startIdx, retUnit, retPc, args, kind, extra = {}) => {
    if (frames.length >= 10) throw new GcodeError('subroutines nested more than 10 deep', curLine);
    const saved = new Map(); for (const k of localKeys()) saved.set(k, params.get(k));
    for (const k of localKeys()) params.delete(k);
    args.forEach((v, i) => params.set(String(i + 1), v));
    frames.push({ unit: retUnit, pc: retPc, saved, kind, ...extra });
    U = unit; unitName = unit.name; pc = startIdx;
  };
  const leaveSub = (value) => {
    const f = frames.pop(); if (!f) return false;
    for (const k of localKeys()) params.delete(k);
    for (const [k, v] of f.saved) params.set(k, v);
    if (value !== undefined) params.set('_value', value); else params.delete('_value');
    U = f.unit; unitName = U.name; pc = f.pc; return true;
  };
  const evalRest = (rest, line) => { if (!rest) return undefined; const sc = new Scanner(rest, P, line); const v = sc.value(); return v; };
  const findSub = (name, line) => {
    if (U.subs[name]) return { unit: U, s: U.subs[name] };
    if (units.main.subs[name]) return { unit: units.main, s: units.main.subs[name] };
    for (const u of Object.values(units)) if (u.subs[name]) return { unit: u, s: u.subs[name] };
    const file = opts.files?.[`${name}.ngc`] ?? opts.files?.[name];
    if (file != null) { const nu = prescan(file, name); units[name] = nu; if (nu.subs[name]) return { unit: nu, s: nu.subs[name] }; }
    throw new GcodeError(`subroutine o<${name}> is not defined (and no file ${name}.ngc)`, line);
  };

  while (!st.ended) {
    if (pc >= U.lines.length) {
      if (frames.length) { if (frames[frames.length - 1].kind === 'm98') { leaveSub(); continue; } out.errors.push({ line: U.lines.length, msg: 'program ended inside a subroutine' }); }
      break;
    }
    if (++out.blocks > maxBlocks) { out.errors.push({ line: pc + 1, msg: `program ran more than ${maxBlocks} blocks: endless loop?` }); break; }
    const raw = U.lines[pc]; const line = pc + 1; curLine = line; if (unitName === 'main') out.lines = Math.max(out.lines, line);
    const info = U.info[pc];
    let failed = false, endAfter = false, pauseAfter = null;
    try {
      if (info) {
        let delOK = true; const sq = squeeze(stripComments(raw).code); if (sq[0] === '/' && opts.blockDelete) delOK = false;
        if (!delOK) { pc++; continue; }
        const cond = () => evalRest(info.rest, line);
        switch (info.kw) {
          case 'SUB': pc = info.end + 1; continue;
          case 'ENDSUB': case 'RETURN': { const v = info.kw === 'RETURN' ? evalRest(info.rest, line) : undefined; flushComp(line); if (!leaveSub(v)) pc++; continue; }
          case 'CALL': {
            const args = []; const sc = new Scanner(info.rest, P, line);
            while (!sc.eof()) { if (sc.peek() !== '[') sc.err('call arguments must be in [ ]'); args.push(sc.value()); }
            const { unit, s } = findSub(info.name, line);
            enterSub(unit, s.start + 1, U, pc + 1, args, 'call'); continue;
          }
          case 'IF': case 'ELSEIF':
            if (info.kw === 'ELSEIF' && !st.evalElseif) { pc = info.end; continue; }
            st.evalElseif = false;
            if (cond()) { pc++; continue; }
            { const nx = U.info[info.next]; if (nx.kw === 'ELSEIF') { st.evalElseif = true; pc = info.next; } else pc = info.next + 1; }
            continue;
          case 'ELSE': pc = info.end; continue;
          case 'ENDIF': pc++; continue;
          case 'WHILE':
            if (info.doStart !== undefined) { pc = cond() ? info.doStart + 1 : pc + 1; continue; }
            pc = cond() ? pc + 1 : info.end + 1; continue;
          case 'ENDWHILE': pc = info.start; continue;
          case 'DO': pc++; continue;
          case 'REPEAT': { const n = Math.round(cond() ?? 0); repeatCount.set(`${frames.length}:${unitName}:${pc}`, n); pc = n > 0 ? pc + 1 : info.end + 1; continue; }
          case 'ENDREPEAT': { const k = `${frames.length}:${unitName}:${info.start}`; const n = (repeatCount.get(k) ?? 1) - 1; repeatCount.set(k, n); pc = n > 0 ? info.start + 1 : pc + 1; continue; }
          case 'BREAK': pc = info.loopEnd + 1; continue;
          case 'CONTINUE': { const kw = info.loopKw; pc = kw === 'WHILE' ? info.loop : info.loopEnd; continue; }
          case null: // program number label (M98 target) or a bare O-number line: nothing to do
            pc++; continue;
        }
      }
      const b = parseBlock(raw, P, line);
      if (b.blockDelete && opts.blockDelete) { pc++; continue; }
      const words = b.words.map(([k, v]) => [k, Math.round(v * 1e6) / 1e6]);
      const Mw = words.filter(([k]) => k === 'M').map(([, v]) => Math.round(v));
      endAfter = Mw.includes(2) || Mw.includes(30);
      pauseAfter = Mw.includes(0) ? 'M0' : Mw.includes(1) ? 'M1' : null;
      const dir = execBlock({ ...b, words }, line);
      if (dir?.call98) {
        const lbl = U.labels[dir.call98] ?? null; const unit = lbl != null ? U : (units.main.labels[dir.call98] != null ? units.main : null);
        if (!unit) {
          const file = opts.files?.[`${dir.call98}.ngc`] ?? opts.files?.[`O${dir.call98}.ngc`];
          if (file == null) throw new GcodeError(`M98 P${dir.call98}: no program O${dir.call98} in this file`, line);
          const nu = units['O' + dir.call98] ?? (units['O' + dir.call98] = prescan(file, 'O' + dir.call98));
          enterSub(nu, 0, U, pc + 1, [], 'm98', { times: dir.times, start: 0 }); continue;
        }
        const startIdx = unit.labels[dir.call98] + 1;
        enterSub(unit, startIdx, U, pc + 1, [], 'm98', { times: dir.times, start: startIdx }); continue;
      }
      if (dir?.ret99) {
        const f = frames[frames.length - 1];
        if (!f) { warn(line, 'M99 in the main program: treated as the end of the program'); st.ended = true; ev(line, 'end', { m: 99 }); continue; }
        if (f.kind === 'm98' && f.times > 1) { f.times--; pc = f.start; continue; }
        flushComp(line); leaveSub(); continue;
      }
      pc++;
    } catch (e) {
      failed = true;
      if (e instanceof GcodeError) { out.errors.push({ line: e.line ?? line, msg: e.message, unit: unitName !== 'main' ? unitName : undefined }); if (opts.stopOnError !== false) break; pc++; }
      else throw e;
    } finally {
      if (pauseAfter && !failed) { flushComp(line); out.moves.push({ type: 'dwell', from: { ...st.pos }, to: { ...st.pos }, seconds: 0, line, stop: true, optional: pauseAfter === 'M1', ...meta(), ...(st.lastMsg ? { message: st.lastMsg + (st.lastMsgFluid ? '' : ' (press Cycle start)'), fluid: st.lastMsgFluid || undefined } : {}) }); st.lastMsg = null; st.lastMsgFluid = false; }
      if (endAfter && !failed) {
        if (st.comp) { flushComp(line); warn(line, 'program ended with cutter compensation on'); st.comp = null; }
        st.ended = true; st.spindle = 'OFF'; st.torch = false; st.coolant = { flood: false, mist: false }; st.handFluid = false; ev(line, 'end', { m: 30 });
      }
    }
  }
  return finish();

  function finish() {
    if (st.comp?.pending) { try { flushComp(curLine); } catch { /* ignore */ } }
    if (!st.ended && !out.errors.length) warn(out.lines, 'program has no M2/M30 end');
    out.final = st; out.toolsUsed = [...out.toolsUsed]; out.wcs = wcsTable; out.tools = tools; out.params = params;
    out.extents = extentsOf(out.moves, axes);
    return out;
  }
}

const KNOWN_G = new Set([0, 1, 2, 3, 4, 7, 8, 10, 17, 18, 19, 20, 21, 28, 28.1, 30, 30.1, 33, 33.1, 37, 37.1, 38.2, 38.3, 38.4, 38.5, 40, 41, 41.1, 42, 42.1, 43, 43.1, 47, 49,
  53, 54, 55, 56, 57, 58, 59, 59.1, 59.2, 59.3, 54.1, 61, 61.1, 64, 73, 76, 80, 81, 82, 83, 84, 85, 86, 88, 89, 90, 90.1, 91, 91.1, 92, 92.1, 92.2, 92.3, 93, 94, 95, 96, 97, 98, 99]);
const KNOWN_M = new Set([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 30, 48, 49, 50, 51, 61, 62, 63, 64, 65, 66, 98, 99, 301, 302, 303]);
export const SUPPORTED = { G: [...KNOWN_G].sort((a, b) => a - b), M: [...KNOWN_M].sort((a, b) => a - b) };

function extentsOf(moves, axes) {
  const e = {}; for (const a of axes) e[a] = [Infinity, -Infinity];
  for (const m of moves) for (const p of [m.from, m.to]) for (const a of axes) { e[a][0] = Math.min(e[a][0], p[a]); e[a][1] = Math.max(e[a][1], p[a]); }
  for (const a of axes) if (!isFinite(e[a][0])) e[a] = [0, 0]; else e[a] = e[a].map(r6);
  return e;
}

export function verifyProgram(src, machine, opts = {}) {
  const r = interpret(src, machine, { ...opts, stopOnError: true });
  return { ok: !r.errors.length, errors: r.errors, warnings: r.warnings, extents_mm: r.extents, tools: r.toolsUsed, moves: r.moves.length, result: r };
}
