// Nero Machine Logic - part journey: a part's design, its routing across the shop's machines (one CAM job per
// step), and every run recorded against it. Run records follow the shop data model (nero-shop/job schema).
import { demoJob } from '../cam/demo.js';

export const STEP_STATUS = ['PLANNED', 'READY', 'RUNNING', 'DONE', 'FAILED'];
const clone = (o) => JSON.parse(JSON.stringify(o));
const now = () => new Date().toISOString();

export function newPart({ part_number, name, revision = 'A', material = 'Aluminium 6061-T6', qty = 1, design = {} } = {}) {
  return { part_number: part_number ?? `NML-${Date.now().toString(36).toUpperCase()}`, revision, name: name ?? 'New part', material, qty, design: { source: 'NERO Design Studios', ...design }, steps: [], created: now(), log: [{ ts: now(), text: 'Part created' }] };
}
export function addStep(part, machine, job, title) {
  const step = { n: part.steps.length + 1, machine_id: machine.id, title: title ?? job.title, job: clone(job), status: 'PLANNED', runs: [], done_qty: 0 };
  part.steps.push(step); part.log.push({ ts: now(), text: `Step ${step.n} added: ${step.title} on the ${machine.model}` }); return step;
}
// the step that is next to run (first one not done), or null when the part is complete
export const currentStep = (part) => part.steps.find((s) => s.status !== 'DONE') ?? null;
export function partStatus(part) {
  if (!part.steps.length) return 'DESIGN';
  if (part.steps.every((s) => s.status === 'DONE')) return 'COMPLETE';
  if (part.steps.some((s) => s.status === 'RUNNING')) return 'IN WORK';
  if (part.steps.some((s) => s.status === 'FAILED')) return 'ON HOLD';
  return part.steps.some((s) => s.status === 'DONE') ? 'IN WORK' : 'PLANNED';
}
// program generated for a step: the step is ready to run on its machine
export function stepReady(part, step, program) {
  step.status = 'READY'; step.program = program; part.log.push({ ts: now(), text: `Step ${step.n}: program ${program.name} ready (${program.lines} lines)` });
}
export function startRun(part, step, { job_id, program, operator = null }) {
  const run = { job_id, machine_id: step.machine_id, status: 'RUNNING', started_at: now(), program, part: { part_number: part.part_number, revision: part.revision, qty: 1, material: part.material }, operator };
  step.runs.push(run); step.status = 'RUNNING'; part.log.push({ ts: now(), text: `Step ${step.n} started on ${step.machine_id} (${job_id})` }); return run;
}
export function endRun(part, step, { ok, cycle_s = null, alarms = [], note = '' }) {
  const run = step.runs[step.runs.length - 1]; if (!run || run.status !== 'RUNNING') return null;
  run.status = ok ? 'DONE' : 'FAILED'; run.finished_at = now(); run.cycle_time_s = cycle_s; run.alarms = alarms; if (note) run.note = note;
  if (ok) { step.done_qty = (step.done_qty ?? 0) + 1; step.status = step.done_qty >= part.qty ? 'DONE' : 'READY'; } else step.status = 'FAILED';
  part.log.push({ ts: now(), text: `Step ${step.n} ${ok ? 'finished' : 'stopped'} on ${step.machine_id}${cycle_s ? ' in ' + Math.round(cycle_s) + ' s' : ''}${note ? ': ' + note : ''}` });
  if (partStatus(part) === 'COMPLETE') part.log.push({ ts: now(), text: 'All steps done: part complete' });
  return run;
}
// flat list of run records for the shop database (nero-shop/job)
export const jobRecords = (parts) => parts.flatMap((p) => p.steps.flatMap((s) => s.runs.map((r) => ({ ...r, step: s.n, step_title: s.title }))));

// Example travelers: a part that moves across two machines, plus one part per remaining machine
export function demoParts(byId) {
  const parts = [];
  const pl = byId['tm-1300pl'], mx = byId['tm-1100mx'] ?? byId['tm-440'], l8 = byId['tm-8l'], r24 = byId['tm-24r'];
  if (mx) {
    const p = newPart({ part_number: 'NML-1001', name: 'Mounting bracket', material: 'Aluminium 6061-T6', qty: 1, design: { file: 'NML-1001_bracket.dxf', note: 'Drawing NML-1001 rev A (NERO Design Studios CAD)' } });
    if (pl) addStep(p, pl, { title: 'Cut bracket blanks', material: 'Mild steel 1018/A36', wcs: 'G54', autoSetup: true, stock: { min: [0, 0, -6], max: [400, 300, 0] },
      ops: [{ id: 'pshape', params: { shape: 'rect', cx: 80, cy: 60, w: 110, h: 70, r: 6, hole_d: 0, thickness: 6 } }, { id: 'pshape', params: { shape: 'rect', cx: 210, cy: 60, w: 110, h: 70, r: 6, hole_d: 0, thickness: 6 } }] }, 'Cut blanks (plasma, dry run)');
    addStep(p, mx, demoJob(mx), 'Machine bracket');
    parts.push(p);
  }
  if (l8) { const p = newPart({ part_number: 'NML-1002', name: 'Shaft with M30 thread', design: { file: 'NML-1002_shaft.step' } }); addStep(p, l8, demoJob(l8), 'Turn, thread and part off'); parts.push(p); }
  if (r24) { const p = newPart({ part_number: 'NML-1003', name: 'Shop sign blank', material: 'MDF / plywood', design: { file: 'NML-1003_sign.dxf' } }); addStep(p, r24, demoJob(r24), 'Engrave, pocket, drill and cut out'); parts.push(p); }
  return parts;
}

// SHA-256 of a program text (hex), same in the browser and headless, for run records
export function sha256(text) {
  const K = new Uint32Array([0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]);
  const bytes = new TextEncoder().encode(text); const l = bytes.length; const n = ((l + 9 + 63) >> 6) << 6;
  const m = new Uint8Array(n); m.set(bytes); m[l] = 0x80; const dv = new DataView(m.buffer);
  dv.setUint32(n - 8, Math.floor(l / 0x20000000)); dv.setUint32(n - 4, (l << 3) >>> 0);
  const H = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]); const W = new Uint32Array(64);
  const rotr = (x, k) => (x >>> k) | (x << (32 - k));
  for (let o = 0; o < n; o += 64) {
    for (let i = 0; i < 16; i++) W[i] = dv.getUint32(o + i * 4);
    for (let i = 16; i < 64; i++) { const s0 = rotr(W[i - 15], 7) ^ rotr(W[i - 15], 18) ^ (W[i - 15] >>> 3), s1 = rotr(W[i - 2], 17) ^ rotr(W[i - 2], 19) ^ (W[i - 2] >>> 10); W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0; }
    let [a, b, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) >>> 0;
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    H[0] += a; H[1] += b; H[2] += c; H[3] += d; H[4] += e; H[5] += f; H[6] += g; H[7] += h;
  }
  return [...H].map((x) => x.toString(16).padStart(8, '0')).join('');
}
