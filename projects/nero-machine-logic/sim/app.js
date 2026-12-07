// Nero Machine Logic - operator console: the shop's machines on our own control software, with the CAM job
// builder, setup (jog, offsets, tools, probing), program run and the 3D twin with live material removal.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { MachineController, fmtT, defaultTools } from './js/core/controller.js';
import { defaultWcs, WCS_NAMES, wcsNumber, SUPPORTED } from './js/core/gcode.js';
import { ZMap, TurnedProfile } from './js/core/stock.js';
import { OPS, opsFor, defaults, buildProgram, MATERIAL_NAMES, opKind } from './js/cam/ops.js';
import { millFeeds, latheFeeds, plasmaCut, fluidFor, toolAdvice } from './js/cam/feeds.js';
import { runSuite } from './js/tests.js';
import { demoJob, setupWcs } from './js/cam/demo.js';
import { readiness } from './js/core/readiness.js';
import { setupSheet } from './js/cam/setup.js';
import { MATERIAL_GROUPS, SHAPES, groupOf, measureOf, stockFromMeasure, checkMeasure } from './js/cam/material.js';
import { buildStation } from './js/view/station3d.js';
import { openPartView } from './js/view/partview.js';
import { toolSymbol, toolDemo, toolKind, KIND_NAME, KIND_DOES } from './js/view/toolview.js';
import { newPart, addStep, currentStep, partStatus, stepReady, startRun, endRun, demoParts, jobRecords, sha256 } from './js/shop/journey.js';
import { linuxcncIni, halPlan } from './js/link/linuxcnc.js';
import { SAFETY_LABEL } from './js/core/controller.js';
import { parseDxf } from './js/cam/dxf.js';
import { openDesign } from './js/design/import.js';
import { designToJobs, suggestMachines, analyseFor } from './js/design/plan.js';
import { checkAgainstPart, leftover } from './js/design/verify.js';

const TL = window.TwinLoad;
TL.stage('engine', 1, 'ready');
const $ = (id) => document.getElementById(id);
const cv = (x, y, z) => new THREE.Vector3(x / 1000, z / 1000, -y / 1000); // CAD mm (Z up) -> three m (Y up)
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const clone = (o) => JSON.parse(JSON.stringify(o));

async function getJSON(url) {
  let r; try { r = await fetch(url); } catch { throw Object.assign(new Error('Could not fetch a data file'), { file: url }); }
  if (!r.ok) throw Object.assign(new Error('A data file is missing'), { file: url, status: r.status });
  return r.json();
}
async function getText(url) { const r = await fetch(url); if (!r.ok) throw Object.assign(new Error('A program file is missing'), { file: url, status: r.status }); return r.text(); }
async function fetchBytes(url, onBytes) {
  const r = await fetch(url);
  if (!r.ok) throw Object.assign(new Error('A 3D model file is missing'), { file: url, status: r.status });
  if (!r.body) { const b = await r.arrayBuffer(); onBytes(b.byteLength); return b; }
  const rd = r.body.getReader(); const chunks = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; chunks.push(value); n += value.length; onBytes(value.length); }
  const out = new Uint8Array(n); let o = 0; for (const c of chunks) { out.set(c, o); o += c.length; }
  return out.buffer;
}
const store = { // per-machine persistence of the operator's tables and jobs
  get(id, k, def) { try { const v = localStorage.getItem(`nml.${id}.${k}`); return v ? JSON.parse(v) : def; } catch { return def; } },
  set(id, k, v) { try { localStorage.setItem(`nml.${id}.${k}`, JSON.stringify(v)); } catch { /* storage full or blocked */ } },
};

// ---------------------------------------------------------------- state
const S = { pending: {}, checks: {}, readyOpen: true, units: 'mm', machines: [], byId: {}, ctl: {}, progs: {}, index: null, manifest: null, rigs: {}, scenes: {}, cur: null, simSpeed: 1, view: 'machine', jobs: {}, prog: {}, mdiHist: [], mdiIdx: -1, jogStep: 1 };

// ---------------------------------------------------------------- three.js
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene(); scene.background = new THREE.Color(0x1a1f26); scene.fog = new THREE.Fog(0x1a1f26, 9, 22);
const camera = new THREE.PerspectiveCamera(38, 1, 0.01, 60);
const controls = new OrbitControls(camera, canvas); controls.enableDamping = true;
scene.add(new THREE.HemisphereLight(0xdfe8f5, 0x2a2622, 1.25));
const sun = new THREE.DirectionalLight(0xffffff, 2.2); sun.position.set(3, 6, 4); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -3, right: 3, top: 3, bottom: -3, near: 0.5, far: 20 }); sun.shadow.bias = -0.0004; scene.add(sun);
const fill = new THREE.DirectionalLight(0x9fbfff, 0.6); fill.position.set(-4, 3, -3); scene.add(fill);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ color: 0x3a3f46, roughness: 0.92 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
const grid = new THREE.GridHelper(40, 80, 0x4a525c, 0x343a42); grid.position.y = 0.001; scene.add(grid);
const loader = new GLTFLoader();
function resize() { const r = canvas.parentElement.getBoundingClientRect(); renderer.setSize(r.width, r.height, false); camera.aspect = r.width / Math.max(1, r.height); camera.updateProjectionMatrix(); }
addEventListener('resize', resize);

function tuneMaterials(root) {
  root.traverse((o) => {
    if (!o.isMesh) return; o.castShadow = true; o.receiveShadow = true;
    const m = o.material; if (!m) return; const c = m.color; const lum = c ? (c.r + c.g + c.b) / 3 : 0.5;
    const name = (o.name || o.parent?.name || '').toLowerCase();
    m.metalness = /ground|way|guide|steel|nose|jaw|slat|quill|centre|tool|insert|screw/.test(name) ? 0.85 : /alu|table|gantry|carriage|plate|chuck/.test(name) ? 0.6 : 0.15;
    m.roughness = /ground|way|guide|insert/.test(name) ? 0.28 : /glass|monitor/.test(name) ? 0.08 : lum < 0.05 ? 0.55 : 0.5;
    if (/window/.test(name)) { m.transparent = true; m.opacity = 0.16; m.roughness = 0.05; m.metalness = 0.1; m.depthWrite = false; o.castShadow = false; }
    if (/monitor/.test(name)) m.emissive = new THREE.Color(0x0f2b45);
  });
}
async function loadMachineScene(id) {
  if (S.scenes[id]) return S.scenes[id];
  const m = S.byId[id];
  TL.show(`Loading the ${m.make} ${m.model}`); TL.stage('engine', 1); TL.stage('data', 1);
  const dir = S.vendor?.[id] ? 'models-vendor' : 'models';
  const rig = S.rigs[id] ?? (S.rigs[id] = await getJSON(`./${dir}/${id}/rig.json`));
  alignRig(m, rig);
  const total = (S.vendor?.[id] ?? S.manifest[id])?.total_bytes ?? 1; let got = 0;
  const root = new THREE.Group(); root.name = id; root.visible = false; scene.add(root);
  const groups = {};
  for (const g of rig.groups) {
    const url = `./${dir}/${id}/${g.file}`;
    const buf = await fetchBytes(url, (n) => { got += n; TL.bytes('model', got, total, g.file); });
    const gltf = await new Promise((res, rej) => loader.parse(buf, './', res, (e) => rej(Object.assign(new Error('A 3D model file could not be read: ' + (e?.message ?? e)), { file: url }))));
    const holder = new THREE.Group(); holder.name = g.name; tuneMaterials(gltf.scene);
    if (g.spins && g.centre) { gltf.scene.position.set(0, -g.centre[2] / 1000, 0); holder.position.copy(cv(...g.centre)); }
    holder.add(gltf.scene); root.add(holder); groups[g.name] = { holder, def: g, base: holder.position.clone() };
  }
  TL.stage('scene', 0.5, 'placing parts');
  const sc = { root, groups, rig, path: null, stockMesh: null, stockVer: -1 };
  S.scenes[id] = sc;
  // parts.json is optional: fetched only when the vendor manifest lists it, so a machine without one makes no request
  const partsDir = S.vendor?.[id] ? 'models-vendor' : 'models'; const pm = S.vendor?.[id] ?? S.manifest[id];
  if (pm?.parts || pm?.files?.['parts.json']) fetch(`./${partsDir}/${id}/parts.json`, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).then((j) => { if (j) sc.parts = Object.fromEntries(Object.entries(j.parts ?? j).map(([k, v]) => [THREE.PropertyBinding.sanitizeNodeName(k), v])); }).catch(() => {});
  // the machine's own console carries the working controls: find its shelf, monitor and E-stop in the model
  let consoleBoxes = null; { root.updateMatrixWorld(true); const bx = {};
    const grow = (k, o) => { (bx[k] ??= new THREE.Box3()).expandByObject(o); };
    root.traverse((o) => { if (!o.isMesh) return; const n = `${o.name} ${o.parent?.name ?? ''}`;
      if (/monitor|console_screen/i.test(n)) grow('monitor', o); else if (/e-?stop/i.test(n)) { grow('estop', o); o.visible = false; } });
    root.traverse((o) => { if (o.isMesh || !/operator.?console/i.test(o.name)) return; const b = new THREE.Box3().setFromObject(o); if (b.isEmpty()) return; const sz = b.getSize(new THREE.Vector3()); if (sz.y < Math.max(sz.x, sz.z) * 0.3) grow('shelf', o); });
    if (Object.keys(bx).length) consoleBoxes = bx; }
  const CTL = ['main_power_switch', 'main_power_switch_handle', 'estop', 'estop_collar', 'reset', 'console_screen', 'jog_shuttle', 'jog_shuttle_ring', 'oiler', 'oiler_body', 'oiler_plunger', 'air_regulator', 'cycle_start', 'feed_hold', 'stop', 'vacuum_pump', 'dust_collector', 'spindle_chiller', 'tool_setter', 'coolant_tank', 'coolant_nozzle', 'base_estop', 'base_estop_collar', 'base_reset'];
  const named = {}; root.traverse((o) => { if (CTL.includes(o.name) && !named[o.name]) named[o.name] = o; });
  if (named.estop) for (const k of ['estop', 'estop_collar', 'base_estop', 'base_estop_collar']) named[k]?.traverse((x) => { x.visible = true; });
  try { sc.station = buildStation(THREE, { m, rig, fn: S.functions.machines?.[id] ?? {}, cv, root, consoleBoxes, named }); } catch (e) { console.warn('operator station', e); }
  // parts that roll or slide out (the 1100MX coolant tank): click to pull out / push in
  sc.slides = {}; for (const [name, g] of Object.entries(groups)) { const sl = g.def.slide; if (!sl || !sc.station) continue;
    sc.slides[name] = { g, sl, pos: sl.default === 'open' ? sl.open_mm : sl.closed_mm, to: sl.default === 'open' ? sl.open_mm : sl.closed_mm, auto: name === 'atc' };
    if (name === 'atc') continue; // the tool changer moves itself during a tool change
    const tip = `${g.def.name.replace(/_/g, ' ')}: click to roll it out or push it back in`;
    g.holder.traverse((x) => { x.userData.action = 'slide:' + name; x.userData.tip = tip; }); sc.station.clickables.push(g.holder); }
  // a rotary table (4th axis): its chuck turns about the axis the model gives, by the controller's A position
  for (const g of Object.values(groups)) { const ro = g.def.rotary; if (!ro) continue; let node = null; g.holder.traverse((x) => { if (!node && x.name === ro.node) node = x; });
    if (!node) continue; root.updateMatrixWorld(true); const piv = new THREE.Group(); piv.name = 'rotary_pivot'; g.holder.add(piv); piv.position.copy(g.holder.worldToLocal(root.localToWorld(cv(...ro.origin_mm))));
    piv.updateMatrixWorld(true); piv.attach(node); const d = cv(...ro.direction).sub(cv(0, 0, 0)).normalize(); sc.rotary = { piv, axis: d, sign: ro.sign ?? 1, letter: ro.axis_letter ?? 'A' }; }
  if (m.family === 'plasma') {
    const glow = new THREE.PointLight(0x7fc8ff, 0, 0.6); const spark = new THREE.Mesh(new THREE.SphereGeometry(0.006, 12, 8), new THREE.MeshBasicMaterial({ color: 0xcfe9ff }));
    spark.visible = false; root.add(glow); root.add(spark); sc.arc = { glow, spark };
    sc.trailPts = []; sc.trail = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0xff8a3d })); root.add(sc.trail);
  }
  TL.stage('scene', 1);
  return sc;
}

// ---------------------------------------------------------------- machine coordinates -> scene
// The controller knows where the table is from the machine data (nose-to-table at Z max). A 3D model can be
// posed with the head at any height (a manufacturer STEP is), so the head is moved to match the data: then
// the table, the stock on it and the tool all meet where the controller says they do.
function alignRig(m, rig) {
  if (rig._aligned || rig.pose === 'generic' || !(m.family === 'mill' || m.family === 'router') || rig.table_top_z === undefined) return;
  const zmax = m.axes.find((a) => a.name === 'Z').max_mm; const want = rig.table_top_z - (defaultWcs(m).Z - zmax);
  rig.head_z_fix = want - rig.tool_z_at_home; rig.tool_z_at_home = want; rig._aligned = true;
}
const mid = (a) => (a.min_mm + a.max_mm) / 2;
// where an axis stood when the model was drawn: a group's model_pos_mm (generic rigs), else mid travel
function axRef(rig, A, ax) { if (rig.pose !== 'generic') return mid(A[ax]); const g = rig.groups.find((x) => x.axis === ax && x.name !== 'tool'); return g ? zeroRef(g, A[ax]) : mid(A[ax]); }
const zeroRef = (g, a) => (g.zero === 'pos' ? g.model_pos_mm : g.zero === 'min' ? a.min_mm : g.zero === 'max' ? a.max_mm : (a.min_mm + a.max_mm) / 2);
// a generic rig: every group with an axis moves by sign * (position - where it was drawn), plus whatever it rides on
function poseGeneric(sc, m, p) {
  const A = Object.fromEntries(m.axes.map((a) => [a.name, a])); const off = {}; const defs = Object.fromEntries(sc.rig.groups.map((g) => [g.name, g]));
  const offOf = (name, depth = 0) => { if (off[name]) return off[name]; const g = defs[name]; const v = [0, 0, 0]; if (!g || depth > 6) return v;
    if (g.axis && A[g.axis]) v['XYZ'.indexOf(g.axis)] = (g.sign ?? 1) * ((p[g.axis] ?? 0) - zeroRef(g, A[g.axis]));
    if (g.rides_on) { const r = offOf(g.rides_on, depth + 1); for (let k = 0; k < 3; k++) if (!(g.axis && 'XYZ'.indexOf(g.axis) === k)) v[k] += r[k]; }
    return (off[name] = v); };
  for (const [name, g] of Object.entries(sc.groups)) if (defs[name]?.axis || defs[name]?.rides_on) g.holder.position.copy(g.base).add(cv(...offOf(name)));
}
function tipWorld(m, rig, p, toolLen) {
  const A = Object.fromEntries(m.axes.map((a) => [a.name, a]));
  if (m.family === 'mill') return [p.X - mid(A.X), p.Y - mid(A.Y), rig.tool_z_at_home + p.Z - A.Z.max_mm - toolLen];
  if (m.family === 'router') return [p.X - axRef(rig, A, 'X') + rig.spindle_axis[0], p.Y - axRef(rig, A, 'Y') + rig.spindle_axis[1], rig.tool_z_at_home + p.Z - A.Z.max_mm - toolLen];
  if (m.family === 'plasma') return [p.X - mid(A.X) + rig.torch_axis[0], p.Y - mid(A.Y) + rig.torch_axis[1], rig.slat_top_z + p.Z];
  const c = rig.groups.find((g) => g.name === 'carriage'); const sp = rig.groups.find((g) => g.name === 'spindle'); return [c.origin_x + p.Z, p.X, sp.centre[2]];
}
const partParent = (id) => (S.byId[id].family === 'mill' ? S.scenes[id].groups.table.holder : S.scenes[id].root);
function applyPose(id, dt) {
  const sc = S.scenes[id]; if (!sc) return;
  const m = S.byId[id]; const c = S.ctl[id]; const p = c.pos; const G = sc.groups; const rig = sc.rig;
  const A = Object.fromEntries(m.axes.map((a) => [a.name, a]));
  const set = (name, x, y, z) => { const g = G[name]; if (g) g.holder.position.copy(g.base).add(cv(x, y, z)); };
  const L = c.tools[c.tool]?.length ?? 0; const rpm = c.spindle?.rpm ?? 0;
  if (m.family === 'mill') {
    set('table', -(p.X - mid(A.X)), -(p.Y - mid(A.Y)), 0); set('rotary', -(p.X - mid(A.X)), -(p.Y - mid(A.Y)), 0);
    if (sc.rotary) sc.rotary.piv.quaternion.setFromAxisAngle(sc.rotary.axis, sc.rotary.sign * (p[sc.rotary.letter] ?? 0) * Math.PI / 180); set('saddle', 0, -(p.Y - mid(A.Y)), 0); set('head', 0, 0, p.Z - A.Z.max_mm + (rig.head_z_fix ?? 0));
    const t = G.tool; if (t) { t.holder.position.copy(cv(rig.spindle_axis[0], rig.spindle_axis[1], rig.tool_z_at_home + p.Z - A.Z.max_mm)); t.holder.scale.set(1, Math.max(L, 1) / 60, 1); t.holder.visible = c.tool > 0; t.holder.rotation.y -= rpm / 60 * 2 * Math.PI * dt * 0.15; }
  } else if (m.family === 'router' && rig.pose === 'generic') {
    poseGeneric(sc, m, p); if (G.tool) G.tool.holder.visible = c.tool > 0;
  } else if (m.family === 'router') {
    const dx = p.X - mid(A.X), dy = p.Y - mid(A.Y), dz = p.Z - A.Z.max_mm;
    set('gantry', 0, dy, 0); set('carriage', dx, dy, 0); set('head', dx, dy, dz + (rig.head_z_fix ?? 0));
    const t = G.tool; if (t) { t.holder.position.copy(cv(dx + rig.spindle_axis[0], dy + rig.spindle_axis[1], rig.tool_z_at_home + dz)); t.holder.scale.set(1, Math.max(L, 1) / 30, 1); t.holder.visible = c.tool > 0; t.holder.rotation.y -= rpm / 60 * 2 * Math.PI * dt * 0.05; }
  } else if (m.family === 'plasma') {
    const dx = p.X - mid(A.X), dy = p.Y - mid(A.Y), dz = p.Z - A.Z.max_mm;
    set('gantry', 0, dy, 0); set('carriage', dx, dy, 0); set('torch', dx, dy, dz); set('torch_detail', dx, dy, dz);
    const tip = tipWorld(m, rig, p, 0); const on = c.torch.on;
    sc.arc.glow.intensity = on ? 2.5 + Math.random() : 0; sc.arc.spark.visible = on;
    const v = cv(tip[0], tip[1], tip[2] - 1.5); sc.arc.glow.position.copy(v); sc.arc.spark.position.copy(v);
    if (on && c.mode === 'RUN') { const q = cv(tip[0], tip[1], rig.slat_top_z + (c.stockDef ? c.stockDef.max[2] - c.stockDef.min[2] : 6) + 0.3); const last = sc.trailPts[sc.trailPts.length - 1]; if (!last || last.distanceTo(q) > 0.0015) { sc.trailPts.push(q); sc.trail.geometry.setFromPoints(sc.trailPts); } }
  } else if (m.family === 'lathe') {
    const cg = rig.groups.find((g) => g.name === 'cross_slide'); const ox = rig.groups.find((g) => g.name === 'carriage').origin_x;
    set('carriage', ox + p.Z, 0, 0); set('cross_slide', ox + p.Z, p.X - cg.tip_y, 0);
    const sp = G.spindle; if (sp) sp.holder.rotation.x += (c.spindle.dir === 'CCW' ? 1 : -1) * rpm / 60 * 2 * Math.PI * dt * 0.08;
  }
}

// ---------------------------------------------------------------- operator station, oiler, dust, fluids in the scene
function updateStation(id, dt) {
  const sc = S.scenes[id]; const c = S.ctl[id]; const m = S.byId[id]; if (!sc?.station) return;
  const L = c.tools[c.tool]?.length ?? 0; const tip = m.family === 'plasma' ? null : cv(...tipWorld(m, sc.rig, c.pos, m.family === 'lathe' ? 0 : L));
  const fl = S.prog[id]?.results?.map((x) => x.fluid).filter(Boolean) ?? []; const cur = fl.find((f) => f.mode !== 'dry');
  const r = sc.station.update(c, tip, dt, { next: S.readyNext, material: jobOf(id).material, airOn: !!S.checks[id]?.air, vacuum: !!S.vacuum?.[id], fluidText: cur ? `Fluid: ${cur.mode} ${cur.fluid}` : fl.length ? 'Fluid: dry' : '' });
  const mesh = sc.stockMesh; const mat = mesh?.material ?? mesh?.children?.[0]?.material;
  if (mat) { mat.userData.r0 ??= mat.roughness; mat.roughness = mat.userData.r0 * (1 - 0.6 * r.wet); mat.envMapIntensity = 1 + r.wet; }
}
// ---------------------------------------------------------------- "Is this the part?" 3D view of the loaded program's result
function openPart() {
  const id = S.cur; const c = S.ctl[id]; const m = S.byId[id]; const j = jobOf(id);
  if (!c.job || c.job.mdi) { c.alarm('NO_PROGRAM', 'Load a program first: Job tab > Generate, or Program tab > Load', undefined, 'info'); renderAlarms(); return; }
  const chk = c.job.stockCheck ?? (c.job.stockCheck = c.checkStock(c.job)); let fin = null;
  if (chk?.finished?.nx) fin = { kind: 'zmap', z: chk.finished }; else if (chk?.finished?.r) fin = { kind: 'turned', t: chk.finished };
  else if (c.stock?.plate) fin = { kind: 'plate', s: c.stock, cuts: c.job.result.moves.filter((mv) => mv.type !== 'rapid' && mv.type !== 'dwell' && mv.torch !== false).map((mv) => [mv.to.X, mv.to.Y]) };
  let design = null; try { const f = j.design ? jobFeatures(j) : null; const w = c.wcsTable[j.wcs] ?? c.wcsTable.G54; if (f?.tris && fin?.kind === 'zmap') design = f.tris.flatMap((t) => t.tris.flatMap((tr) => tr.map((q) => [w.X + q[0], w.Y + q[1], w.Z + q[2]]))); } catch { design = null; }
  const metal = /steel|Alumin|Brass|stainless/i.test(j.material ?? '');
  $('partDlg').hidden = false; S.pv?.close();
  S.pv = openPartView(THREE, OrbitControls, $('pvHost'), { finished: fin, design, material: j.material, color: stockColor(id), metal });
  const sz = S.pv.size; const tools = [...new Set(c.job.result.moves.map((mv) => mv.tool).filter((t) => t > 0))];
  $('pvTitle').textContent = `${c.job.name} on the ${m.model}`;
  $('pvSide').innerHTML = `<p><b>${esc(j.title ?? c.job.name)}</b></p><p>Material: <b>${esc(j.material ?? '')}</b></p>
    <p>Finished envelope: ${sz.x.toFixed(1)} x ${sz.y.toFixed(1)} x ${sz.z.toFixed(1)} mm</p>${chk ? `<p>Material removed: ${chk.removed_cm3.toFixed(1)} cm³</p>` : ''}
    <p>Program: ${c.job.result.lines ?? ''} lines, ${fmtT(c.job.summary.cycle_time_s)}</p>
    ${tools.length ? `<p>Tools (click to see one cut):</p><ul class="tlist">${tools.map((t) => `<li><a href="#" data-tool="${t}">T${t} ${esc(c.tools[t]?.description ?? '')}</a></li>`).join('')}</ul>` : ''}
    ${j.design ? `<p class="hint">Made from the design ${esc(partBy(j.design.pn)?.design?.file ?? j.design.pn ?? '')}. Tick "Show the design" to lay it over the result.</p>` : '<p class="hint">This is what the program leaves on the stock, worked out by running every move.</p>'}
    ${fin ? '' : '<p class="warn">No stock is set for this program, so the result cannot be shown. Set the stock in the Job tab.</p>'}`;
  for (const a of $('pvSide').querySelectorAll('[data-tool]')) a.onclick = (e) => { e.preventDefault(); openTool(+a.dataset.tool); };
  $('pvDesign').checked = false; $('pvDesign').disabled = !design; $('pvOk').textContent = S.checks[id]?.part ? 'Confirmed: this is the part' : 'Yes, this is the part to make';
}
// ---------------------------------------------------------------- tool card: symbol, sizes, what to buy, and a demo of it cutting
function openTool(n) {
  const id = S.cur; const c = S.ctl[id]; const m = S.byId[id]; const j = jobOf(id); const t = c.tools[n] ?? {}; const k = toolKind(t, m.family);
  S.td?.close(); $('toolDlg').hidden = false; $('tdTitle').textContent = `T${n} ${t.description ?? ''}`;
  $('tdSym').innerHTML = toolSymbol(t, m.family);
  const metal = /steel|Alumin|Brass|stainless/i.test(j.material ?? '');
  S.td = toolDemo(THREE, $('tdDemo'), t, m.family, { color: stockColor(id), metal });
  const uses = j.ops.map((o, i) => ({ o, i, p: { ...defaults(o.id), ...o.params } })).filter((x) => +x.p.tool === n);
  let speeds = ''; try { if (m.family !== 'lathe' && t.diameter && k !== 'probe') { const f = millFeeds(m, j.material, t, { woc: t.diameter / 2, doc: 1 }); speeds = `${f.rpm} rpm, ${f.feed} mm/min in ${esc(j.material)}`; } } catch { /* no data */ }
  const fl = (() => { try { return fluidFor(m, j.material, k === 'tap' ? 'tap' : k === 'drill' ? 'drill' : 'mill', S.functions.machines?.[id] ?? {}); } catch { return null; } })();
  $('tdInfo').innerHTML = `<p><b>${esc(KIND_NAME[k] ?? k)}</b></p><p>${esc(KIND_DOES[k] ?? '')}</p>
    ${t.diameter || t.dia ? `<p>Diameter ${t.diameter ?? t.dia} mm${t.length ? `, length out of the holder ${t.length} mm` : ''}</p>` : ''}
    <p>Buy / use: ${esc(toolAdvice(t, j.material, m.family) ?? '')}</p>${speeds ? `<p>Speed and feed: ${speeds}</p>` : ''}
    ${fl ? `<p>Cutting fluid: ${esc(fl.mode === 'dry' ? 'none, cut dry' : `${fl.mode}: ${fl.fluid}`)}. <span class="hint">${esc(fl.why ?? '')}</span></p>` : ''}
    ${uses.length ? `<p>Used in this job by: ${uses.map((x) => `${x.i + 1}. ${esc(x.o.label ?? OPS[x.o.id]?.name ?? x.o.id)}`).join(', ')}</p>` : '<p class="hint">Not used by this job.</p>'}
    <p class="hint">${m.family === 'lathe' ? 'Load it in the tool post holder, centre height checked.' : 'Load it in its holder, then measure its length on the tool setter or by touching off.'}</p>`;
}
// ---------------------------------------------------------------- setup sheet (screen and print)
function sheetHtml(id) {
  const c = S.ctl[id]; const m = S.byId[id]; const j = jobOf(id); const p = S.prog[id]; const fn = S.functions.machines?.[id] ?? {};
  const depth = {}; if (c.job && !c.job.mdi && c.stockDef && m.family !== 'lathe' && m.family !== 'plasma') { const w = c.wcsTable[c.activeWcs] ?? { Z: 0 }; const top = c.stockDef.max[2] + (w.Z ?? 0);
    for (const mv of c.job.result.moves) { if (mv.type === 'rapid' || mv.type === 'dwell' || !(mv.tool > 0)) continue; const z = c.tip(mv.to, mv.tool)[2]; depth[mv.tool] = Math.max(depth[mv.tool] ?? 0, top - z); } }
  const sh = setupSheet(j, m, { tools: c.tools, fn, results: p?.kind === 'job' ? p.results : null, depthByTool: depth, timeByOp: p?.opT, measured: j.measured, need: j.stockNeed,
    program: c.job && !c.job.mdi ? { name: c.job.name, lines: c.job.result.lines, cycle: fmtT(c.job.summary.cycle_time_s) } : null });
  const r = readiness(c, readyCtx(id));
  return `<div class="sheet"><div class="shh"><div><h2>${esc(sh.title)}</h2><div>${esc(sh.machine)} · ${esc(new Date().toLocaleDateString())}${sh.program ? ` · program ${esc(sh.program.name)}, ${sh.program.lines} lines, ${sh.program.cycle}` : ''}</div></div><div class="brandline">Noitavonne Manufacturing · NERO Design Studios · Nero Machine Logic</div></div>
  <section><h3>1. Start the machine</h3><ol>${r.items.filter((i) => ['power', 'air', 'estop', 'door', 'chuck_guard', 'oil', 'home', 'warmup'].includes(i.key)).map((i) => `<li><b>${esc(i.label)}</b>: ${esc(({ power: `Switch on the ${fn.services?.power_switch ?? 'main power switch'}`, estop: 'Twist the E-stop out, then press Reset', door: 'Close the enclosure door', chuck_guard: 'Close the chuck guard', oil: fn.lubrication?.how ?? i.detail, home: 'Press Home all and let every axis reference' })[i.key] ?? i.detail ?? '')}</li>`).join('')}</ol></section>
  <section><h3>2. Material</h3><p><b>${esc(sh.material)}</b> (${esc(sh.material_class)}), ${esc(sh.stock.size)}.${sh.stock.note ? ` ${esc(sh.stock.note)}` : ''}</p>${j.measured ? '<p>Sizes as measured by the operator.</p>' : '<p class="warn">Measure your stock and enter the sizes in the Job tab (Your stock).</p>'}</section>
  <section><h3>3. Hold it and set the work offset</h3><p>${esc(sh.workholding)}</p><p>${esc(sh.wcs)}</p></section>
  <section><h3>4. Tools</h3><table><tr><th></th><th>Tool</th><th>What to use</th><th>Reach needed</th><th>Used in</th></tr>${sh.tools.map((t) => `<tr><td class="sym">${toolSymbol(c.tools[t.n], m.family).replace(/width="150" height="190"/, 'width="44" height="56"')}</td><td><b>T${t.n}</b> ${esc(t.description)}</td><td>${esc(t.buy)}</td><td>${t.min_reach_mm != null ? `at least ${t.min_reach_mm} mm of flute/reach below the holder` : ''}</td><td>${t.ops.map((n) => 'op ' + n).join(', ')}</td></tr>`).join('')}</table></section>
  <section><h3>5. Operations and cutting fluid</h3><table><tr><th>#</th><th>Operation</th><th>Tool</th><th>Fluid</th><th>Time</th></tr>${sh.ops.map((o) => `<tr><td>${o.n}</td><td>${esc(o.name)}</td><td>${o.tool > 0 ? 'T' + o.tool : ''}</td><td>${o.fluid ? esc(o.fluid.mode === 'dry' ? 'dry' : `${o.fluid.mode}: ${o.fluid.fluid}`) : ''}${o.fluid?.mode === 'hand' ? ' <i>(the program stops and asks)</i>' : ''}</td><td>${o.time_s != null ? fmtT(o.time_s) : ''}</td></tr>`).join('')}</table><p>Have ready: ${esc(sh.fluids.join('; '))}</p></section>
  <section><h3>6. Lubrication</h3><p>${esc(sh.oil)}</p></section>
  <section><h3>7. Safety</h3><ul>${sh.ppe.map((x) => `<li>${esc(x)}</li>`).join('')}</ul></section></div>`;
}
function openSheet() { const id = S.cur; $('sheetDlg').hidden = false; $('shTitle').textContent = `${jobOf(id).title} on the ${S.byId[id].model}`; $('sheet').innerHTML = sheetHtml(id); }
$('sheetBtn').onclick = openSheet; $('shClose').onclick = () => { $('sheetDlg').hidden = true; };
$('shPrint').onclick = () => { const w = window.open('', '_blank'); if (!w) return; w.document.write(`<!DOCTYPE html><html><head><title>Setup sheet - ${esc(jobOf(S.cur).title)}</title><style>${SHEET_CSS}</style></head><body>${$('sheet').innerHTML}</body></html>`); w.document.close(); w.focus(); setTimeout(() => w.print(), 300); };
const SHEET_CSS = `body{font:12pt/1.4 "Segoe UI",sans-serif;color:#111;margin:14mm} h2{margin:0;font-size:18pt} h3{font-size:13pt;margin:14px 0 6px;border-bottom:1px solid #999} table{border-collapse:collapse;width:100%} td,th{border:1px solid #bbb;padding:4px 6px;text-align:left;vertical-align:middle;font-size:11pt} .shh{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid #111;padding-bottom:6px} .brandline{font-size:9pt;color:#444} .sym svg{background:#22262c;border-radius:4px} .warn{color:#8a5a00}`;
function closeTool() { $('toolDlg').hidden = true; S.td?.close(); S.td = null; }
$('tdClose').onclick = closeTool;
function closePart() { $('partDlg').hidden = true; S.pv?.close(); S.pv = null; }
{
  $('pvClose').onclick = closePart; $('pvDesign').onchange = (e) => S.pv?.showDesign(e.target.checked);
  for (const b of document.querySelectorAll('[data-pv]')) b.onclick = () => S.pv?.view(b.dataset.pv);
  $('pvOk').onclick = () => { (S.checks[S.cur] ??= {}).part = true; closePart(); renderReady(); };
}

// ---------------------------------------------------------------- click a part: what it is, what it does, care, manual page
function pickMachine(e) {
  const sc = S.scenes[S.cur]; if (!sc) return null; const b = canvas.getBoundingClientRect();
  const ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1), camera);
  const targets = Object.values(sc.groups).map((g) => g.holder).filter((h) => h.visible);
  if (sc.stockMesh) targets.push(sc.stockMesh);
  return ray.intersectObjects(targets, true).find((h) => h.object.isMesh && h.object.visible)?.object ?? null;
}
function partFor(id, obj) {
  const sc = S.scenes[id]; const m = S.byId[id]; const chain = []; let group = null;
  for (let o = obj; o && o !== sc.root; o = o.parent) { if (o.name) chain.push(o.name); const g = Object.values(sc.groups).find((x) => x.holder === o); if (g) { group = g.def.name; break; } }
  if (obj === sc.stockMesh || obj.parent === sc.stockMesh) { const j = jobOf(id); return { name: `Stock: ${j.material}`, what: 'The material for this job, as clamped on the machine. It is cut away as the program runs.', care: j.note ?? null, src: 'job' }; }
  const db = sc.parts ?? {};
  for (const n of chain) if (db[n]) return { pn: /^[A-Z]{2,4}-[A-Z]?\d/.test(n) ? n : undefined, ...db[n], node: n, group, src: 'parts' };
  const pn = chain.map((n) => /(?:^|[^0-9])(\d{5})(?:[^0-9]|$)/.exec(n)?.[1]).find(Boolean);
  if (pn) { const hit = Object.entries(db).find(([, v]) => String(v.pn) === pn); if (hit) return { ...hit[1], node: hit[0], group, src: 'parts' }; }
  const fam = S.partText.families?.[m.family] ?? {}; const g = fam[group] ?? {};
  return { name: g.name ?? group ?? 'Machine part', what: g.what ?? '', care: g.care ?? null, pn: pn ?? null, node: chain[0], group, src: 'section', manual: S.partText.manuals?.[id] };
}
function showPart(obj) {
  const id = S.cur; const sc = S.scenes[id]; const p = partFor(id, obj); const el = $('partInfo');
  if (sc.pickBox) { scene.remove(sc.pickBox); sc.pickBox.geometry.dispose(); }
  sc.pickBox = new THREE.BoxHelper(obj, 0xf07a1a); scene.add(sc.pickBox); sc.pickObj = obj;
  const refs = (p.manual_refs ?? p.manual ?? p.refs ?? []); const list = Array.isArray(refs) ? refs : [refs];
  const man = list.filter(Boolean).map((r) => typeof r === 'string' ? `<div class="hint">Manual: ${esc(r)}</div>` : `<div>${r.file ? `<a href="./${esc(r.file)}#page=${r.page ?? 1}" target="_blank" rel="noopener">${esc(r.doc ?? 'Manual')}${r.page ? `, page ${r.page}` : ''}${r.section ? ` (${esc(r.section)})` : ''}</a>` : `<span class="hint">Manual: ${esc(r.doc ?? '')}${r.page ? `, page ${r.page}` : ''}${r.section ? ` (${esc(r.section)})` : ''}</span>`}</div>`).join('');
  el.innerHTML = `<button class="x" title="Close">×</button><b>${esc(p.name ?? '')}</b>${p.pn ? ` <span class="chip">PN ${esc(p.pn)}</span>` : ''}${(p.class ?? p.cls) ? ` <span class="chip">${esc(p.class ?? p.cls)}</span>` : ''}
    ${p.assembly ? `<div class="hint">${esc(p.assembly)}</div>` : ''}${p.kind ? `<div class="hint">${esc(p.kind)}${p.machine ? ' · ' + esc(p.machine) : ''}${p.drawing ? ' · drawing ' + esc(p.drawing) : ''}${p.qty ? ' · qty ' + esc(p.qty) : ''}</div>` : ''}${p.material ? `<p>Material: ${esc(p.material)}</p>` : ''}${p.process ? `<p>Made by: ${esc(p.process)}</p>` : ''}${p.what ? `<p>${esc(p.what)}</p>` : ''}${p.care ? `<p class="care">Care: ${esc(p.care)}</p>` : ''}${p.tool ? `<p>Tool: ${esc(typeof p.tool === 'string' ? p.tool : Object.values(p.tool).join(', '))}</p>` : ''}
    ${man}${p.src === 'section' ? `<div class="hint">Detailed part numbers and manual pages for this machine are being added.</div>` : ''}`;
  el.hidden = false; el.querySelector('.x').onclick = hidePart;
}
function hidePart() { const sc = S.scenes[S.cur]; $('partInfo').hidden = true; if (sc?.pickBox) { scene.remove(sc.pickBox); sc.pickBox = null; } }
function stationAction(a) {
  const id = S.cur; const c = S.ctl[id]; const sc = S.scenes[id];
  if (a === 'power') { if (c.power && ['RUN', 'HOLD'].includes(c.mode) && !confirm('Switch the machine off while a program is running?')) return; c.power ? c.powerOff() : c.powerOn(); }
  else if (a === 'estop') { if (c.mode === 'ESTOP') c.reset(); else c.estop(); }
  else if (a === 'reset') c.reset(); else if (a === 'start') $('start').click(); else if (a === 'hold') c.feedHold(); else if (a === 'stop') c.stop();
  else if (a === 'oil') { if (!c.power) c.alarm('POWER_OFF', 'Switch the machine on, then pull the oiler', undefined, 'info'); else { c.oiled(); sc.station.pulse('oil'); } }
  else if (a === 'air') { (S.checks[id] ??= {}).air = !S.checks[id].air; }
  else if (a === 'dust') c.setDust(!c.dust.manual);
  else if (a === 'vacuum') { (S.vacuum ??= {})[id] = !S.vacuum[id]; }
  else if (a === 'chiller') c.alarm('CHILLER', 'Spindle chiller: switch it on before the spindle; the spindle stops if it faults', undefined, 'info');
  else if (a === 'info') { /* the part card says what it is */ }
  else if (a.startsWith('slide:')) { const sd = sc.slides?.[a.slice(6)]; if (sd) { sd.to = sd.to === sd.sl.open_mm ? sd.sl.closed_mm : sd.sl.open_mm; renderReady(); } }
  else if (a === 'jog') { document.querySelector('#ptabs [data-p=setup]')?.click(); }
  else if (a === 'grease') c.alarm('GREASE', S.functions.machines?.[id]?.lubrication?.how ?? 'Grease schedule', undefined, 'info');
  renderAlarms(); renderStatus(); renderReady();
}
{ // click a part of the machine to use it; hover shows what it is
  const ray = new THREE.Raycaster(); const ndc = new THREE.Vector2(); let down = null;
  const pick = (e) => { const sc = S.scenes[S.cur]; if (!sc?.station || S.view !== 'machine') return null; const b = canvas.getBoundingClientRect(); ndc.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1); ray.setFromCamera(ndc, camera); const h = ray.intersectObjects(sc.station.clickables, true)[0]; S.lastUv = h?.uv ?? null; return h?.object ?? null; };
  canvas.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
  canvas.addEventListener('pointerup', (e) => { if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return; const o = pick(e); if (o?.userData.action) { const a = o.userData.action === 'screen' ? S.scenes[S.cur].station.screenButton(S.lastUv) : o.userData.action; if (a) stationAction(a); if (S.scenes[S.cur].parts && o.userData.action !== 'screen') showPart(o); return; } const hit = pickMachine(e); if (hit) showPart(hit); else hidePart(); });
  let hv = 0; canvas.addEventListener('pointermove', (e) => { if (e.buttons || performance.now() - hv < 80) return; hv = performance.now(); const o = pick(e); canvas.style.cursor = o ? 'pointer' : ''; canvas.title = o?.userData.tip ?? ''; });
}

// ---------------------------------------------------------------- stock model in the scene
function disposeObj(o) { if (!o) return; o.parent?.remove(o); o.traverse((x) => { x.geometry?.dispose(); }); }
function stockColor(id) { const mat = S.jobs[id]?.material ?? ''; return /MDF|wood|ply/i.test(mat) ? 0xa48a68 : /steel|stainless|A36|4140/i.test(mat) ? 0x7b8088 : /Brass/i.test(mat) ? 0xc9a548 : /Delrin|Acetal|HDPE/i.test(mat) ? 0xe8e6df : 0xc7ccd3; }
function buildStock(id) {
  const sc = S.scenes[id]; const c = S.ctl[id]; const m = S.byId[id];
  disposeObj(sc.stockMesh); sc.stockMesh = null; sc.stockVer = -1;
  if (!c.stock) return;
  const metal = /steel|Alumin|Brass|stainless/i.test(S.jobs[id]?.material ?? 'Alumin');
  const mat = new THREE.MeshStandardMaterial({ color: stockColor(id), metalness: metal ? 0.55 : 0, roughness: metal ? 0.42 : 0.8, side: THREE.DoubleSide, flatShading: false });
  if (c.stock instanceof ZMap) {
    const z = c.stock; const nV = z.nx * z.ny; const pos = new Float32Array((nV + 4 * (z.nx + z.ny) * 2) * 3);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const idx = [];
    for (let j = 0; j < z.ny - 1; j++) for (let i = 0; i < z.nx - 1; i++) { const a = j * z.nx + i, b = a + 1, cc = a + z.nx, d = cc + 1; idx.push(a, b, d, a, d, cc); }
    // side skirts: for each border vertex a pair (top, bottom)
    const border = []; for (let i = 0; i < z.nx; i++) border.push(i); for (let j = 1; j < z.ny; j++) border.push(j * z.nx + z.nx - 1); for (let i = z.nx - 2; i >= 0; i--) border.push((z.ny - 1) * z.nx + i); for (let j = z.ny - 2; j >= 0; j--) border.push(j * z.nx);
    let base = nV; const skirt = [];
    for (let k = 0; k < border.length; k++) { skirt.push(base + 2 * k); }
    for (let k = 0; k < border.length - 1; k++) { const t0 = base + 2 * k, b0 = t0 + 1, t1 = t0 + 2, b1 = t0 + 3; idx.push(t0, b0, b1, t0, b1, t1); }
    g.setIndex(idx); sc.stockBorder = border;
    sc.stockMesh = new THREE.Mesh(g, mat); sc.stockMesh.castShadow = sc.stockMesh.receiveShadow = true; sc.stockMesh.name = 'stock';
    partParent(id).add(sc.stockMesh);
  } else if (c.stock instanceof TurnedProfile) {
    sc.stockMesh = new THREE.Group(); sc.stockMesh.name = 'stock'; sc.root.add(sc.stockMesh); sc.stockMat = mat;
  } else if (c.stock?.plate) {
    const s = c.stock; const a = cv(...tipWorld(m, sc.rig, { X: s.min[0], Y: s.min[1], Z: s.min[2] }, 0)), b = cv(...tipWorld(m, sc.rig, { X: s.max[0], Y: s.max[1], Z: s.max[2] }, 0));
    const box = new THREE.Mesh(new THREE.BoxGeometry(Math.abs(b.x - a.x), Math.abs(b.y - a.y), Math.abs(b.z - a.z)), mat); box.position.copy(a.clone().add(b).multiplyScalar(0.5));
    box.castShadow = box.receiveShadow = true; sc.stockMesh = box; sc.root.add(box);
    sc.trailPts = []; sc.trail?.geometry.setFromPoints([]);
  }
  updateStock(id, true);
}
function updateStock(id, force = false) {
  const sc = S.scenes[id]; const c = S.ctl[id]; const m = S.byId[id];
  if (!sc?.stockMesh || !c.stock || (!c.stock.dirty && !force)) return;
  c.stock.dirty = false;
  if (c.stock instanceof ZMap) {
    const z = c.stock; const pos = sc.stockMesh.geometry.attributes.position.array; let k = 0;
    const put = (x, y, h) => { const w = tipWorld(m, sc.rig, { X: x, Y: y, Z: h }, 0); const v = cv(...w); pos[k++] = v.x; pos[k++] = v.y; pos[k++] = v.z; };
    for (let j = 0; j < z.ny; j++) for (let i = 0; i < z.nx; i++) put(z.min[0] + i * z.cell, z.min[1] + j * z.cell, z.h[j * z.nx + i]);
    for (const b of sc.stockBorder) { const i = b % z.nx, j = Math.floor(b / z.nx); const x = Math.min(z.min[0] + i * z.cell, z.max[0]), y = Math.min(z.min[1] + j * z.cell, z.max[1]); put(x, y, Math.max(z.h[b], z.min[2])); put(x, y, z.min[2]); }
    sc.stockMesh.geometry.attributes.position.needsUpdate = true; sc.stockMesh.geometry.computeVertexNormals(); sc.stockMesh.geometry.computeBoundingSphere();
  } else if (c.stock instanceof TurnedProfile) {
    const t = c.stock; const rig = sc.rig; const ox = rig.groups.find((g) => g.name === 'carriage').origin_x; const cz = rig.groups.find((g) => g.name === 'spindle').centre[2];
    const pts = []; const step = Math.max(1, Math.floor(t.n / 300));
    pts.push(new THREE.Vector2(Math.max(t.bore[0], 0.0001) / 1000, (ox + t.z0) / 1000));
    for (let i = 0; i < t.n; i += step) pts.push(new THREE.Vector2(t.r[i] / 1000, (ox + t.z0 + i * t.dz) / 1000));
    pts.push(new THREE.Vector2(t.r[t.n - 1] / 1000, (ox + t.z1) / 1000));
    for (let i = t.n - 1; i >= 0; i -= step) pts.push(new THREE.Vector2(Math.max(t.bore[i], 0.0001) / 1000, (ox + t.z0 + i * t.dz) / 1000));
    pts.push(pts[0].clone());
    const g = new THREE.LatheGeometry(pts, 72); g.rotateZ(-Math.PI / 2); g.translate(0, cz / 1000, 0);
    sc.stockMesh.children.forEach((ch) => ch.geometry.dispose()); sc.stockMesh.clear();
    const mesh = new THREE.Mesh(g, sc.stockMat); mesh.castShadow = mesh.receiveShadow = true; sc.stockMesh.add(mesh);
  }
}

// ---------------------------------------------------------------- toolpath (coloured by operation)
const OPCOL = [0x38bdf8, 0xa78bfa, 0x34d399, 0xfbbf24, 0xf472b6, 0x60a5fa, 0xf87171, 0x2dd4bf, 0xc084fc, 0xfacc15];
function drawToolpath(id) {
  const sc = S.scenes[id]; const c = S.ctl[id]; const m = S.byId[id]; if (!sc) return;
  disposeObj(sc.path); sc.path = null;
  if (!c.job || c.job.mdi) return;
  const ranges = S.prog[id]?.results ?? [];
  const opOf = (line) => ranges.findIndex((r) => line >= r.from && line <= r.to);
  const feeds = {}; const rapid = [];
  for (const mv of c.job.result.moves) {
    if (mv.type === 'dwell' || mv.unit) continue;
    const L = c.tools[mv.tool]?.length ?? 0;
    const a = cv(...tipWorld(m, sc.rig, mv.from, m.family === 'lathe' || m.family === 'plasma' ? 0 : L)), b = cv(...tipWorld(m, sc.rig, mv.to, m.family === 'lathe' || m.family === 'plasma' ? 0 : L));
    if (mv.type === 'rapid') rapid.push(a, b); else { const k = opOf(mv.line); (feeds[k] ??= []).push(a, b); }
  }
  const grp = new THREE.Group();
  for (const [k, pts] of Object.entries(feeds)) grp.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: +k >= 0 ? OPCOL[k % OPCOL.length] : (m.family === 'plasma' ? 0xffc04d : 0x38bdf8) })));
  const lr = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(rapid), new THREE.LineDashedMaterial({ color: 0xf07a1a, dashSize: 0.004, gapSize: 0.004, transparent: true, opacity: 0.6 }));
  lr.computeLineDistances(); grp.add(lr);
  grp.visible = $('showpath').checked; partParent(id).add(grp); sc.path = grp;
  // work-offset triad at the program zero
  const w = c.wcsTable[c.activeWcs] ?? c.wcsTable.G54; const o = cv(...tipWorld(m, sc.rig, { X: w.X ?? 0, Y: w.Y ?? 0, Z: (w.Z ?? 0) }, 0));
  const ax = new THREE.AxesHelper(m.family === 'router' || m.family === 'plasma' ? 0.08 : 0.03); ax.position.copy(o); grp.add(ax);
}

// ---------------------------------------------------------------- camera
function frame(view) {
  const sc = S.scenes[S.cur]; if (!sc) return;
  if (!sc.rig.bbox_mm) { const b = new THREE.Box3(); for (const g of Object.values(sc.groups)) b.expandByObject(g.holder); const mm = (v) => [v.x * 1000, -v.z * 1000, v.y * 1000]; const p0 = mm(b.min), p1 = mm(b.max); sc.rig.bbox_mm = [[0, 1, 2].map((k) => Math.min(p0[k], p1[k])), [0, 1, 2].map((k) => Math.max(p0[k], p1[k]))]; } // a rig without a box: measure the model
  const [lo, hi] = sc.rig.bbox_mm; const c = cv((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2);
  const size = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 1000; const m = S.byId[S.cur];
  let target = c.clone(), pos;
  if (view === 'front') pos = c.clone().add(new THREE.Vector3(0, 0.05, size * 1.55));
  else if (view === 'top') pos = c.clone().add(new THREE.Vector3(0.001, size * 1.6, 0.001));
  else if (view === 'work') {
    const r = sc.rig;
    if (m.family === 'mill') { const t = new THREE.Vector3(); sc.groups.table.holder.getWorldPosition(t); target = cv(0, 0, r.table_top_z + 30).add(t.sub(sc.groups.table.base)); pos = target.clone().add(new THREE.Vector3(-0.32, 0.26, 0.48)); }
    else if (m.family === 'lathe') { const sp = r.groups.find((g) => g.name === 'spindle'); target = cv(-120, 0, sp.centre[2]); pos = target.clone().add(new THREE.Vector3(0.1, 0.25, 0.42)); }
    else { target = cv(0, -150, (r.table_top_z ?? r.slat_top_z) + 10); pos = target.clone().add(new THREE.Vector3(-0.9, 1.25, 1.35)); }
  } else if (view === 'station' && sc.station) { const st = sc.station.station; target = new THREE.Box3().setFromObject(st).getCenter(new THREE.Vector3());
    // the screen faces along its thinnest side; the operator stands on the side away from the machine's middle
    // the screen's face: the biggest flat face named *screen*; a quad's own winding says which way it faces,
    // a screen built as a thin box (several faces) faces away from the middle of the machine
    let nrm = null, quad = false; const cands = []; st.traverse((x) => { if (!x.isMesh || !/screen/i.test(x.name + (x.parent?.name ?? ''))) return; x.geometry.computeBoundingBox();
      const e = x.geometry.boundingBox.getSize(new THREE.Vector3()).multiply(x.getWorldScale(new THREE.Vector3())).toArray().map(Math.abs); const sd = [...e].sort((a, b) => b - a); cands.push({ x, e, area: sd[0] * sd[1] }); });
    const best = cands.reduce((b, c) => (!b || c.area > b.area * 1.05 ? c : b), null);
    if (best) { const x = best.x, e = best.e; const k = e.indexOf(Math.min(...e)); const g = x.geometry, P = g.attributes.position; quad = P.count <= 6 && cands.length === 1; const I = (j) => (g.index ? g.index.getX(j) : j);
      const tri = quad ? [0, 1, 2].map((j) => new THREE.Vector3().fromBufferAttribute(P, I(j))) : null; nrm = (quad ? tri[1].sub(tri[0]).cross(tri[2].sub(tri[0])).normalize() : new THREE.Vector3(k === 0 ? 1 : 0, k === 1 ? 1 : 0, k === 2 ? 1 : 0)).transformDirection(x.matrixWorld);
      target = new THREE.Box3().setFromObject(x).getCenter(new THREE.Vector3()); }
    if (nrm) { const mb = new THREE.Box3(); for (const g of Object.values(sc.groups)) mb.expandByObject(g.holder); const mc = mb.getCenter(new THREE.Vector3()); const out = target.clone().sub(mc); out.y = 0; nrm.y = 0; nrm.normalize(); if (!quad && nrm.dot(out) < 0) nrm.negate(); /* a screen quad's own normal is its lit face */ target.y -= 0.2; /* stand back further from a big screen so it and the buttons below it fit */ const sw = best ? Math.max(...best.e) : 0; pos = target.clone().addScaledVector(nrm, Math.max(1.1, sw * 3.6)).add(new THREE.Vector3(0, 0.2, 0)); }
    else { target.y += 0.15; pos = target.clone().add(new THREE.Vector3(-0.5, 0.45, 1.3)); } }
  else pos = c.clone().add(new THREE.Vector3(-size * 0.85, size * 0.62, size * 1.1));
  camera.position.copy(pos); controls.target.copy(target); controls.update();
}

// ---------------------------------------------------------------- jobs (CAM)
function jobOf(id) { return S.jobs[id] ??= store.get(id, 'job', null) ?? demoJob(S.byId[id]); }
function saveJob(id) { store.set(id, 'job', S.jobs[id]); syncStepJob(id); }

function stockFields(m) {
  if (m.family === 'lathe') return [['diameter', 'Bar diameter'], ['length', 'Length out of the chuck'], ['z_face', 'Face Z (work)']];
  return [['min.0', 'X min'], ['min.1', 'Y min'], ['min.2', 'Z min'], ['max.0', 'X max'], ['max.1', 'Y max'], ['max.2', 'Z max (top)']];
}
const getPath = (o, p) => p.split('.').reduce((a, k) => a?.[k], o);
const setPath = (o, p, v) => { const ks = p.split('.'); let a = o; for (const k of ks.slice(0, -1)) a = a[k]; a[ks[ks.length - 1]] = v; };

function renderJob() {
  const id = S.cur; const m = S.byId[id]; const j = jobOf(id);
  $('jobTitle').value = j.title; $('material').value = j.material; $('jobFluid').value = j.fluids === 'auto' ? 'auto' : j.coolant ? 'on' : 'off';
  $('jobWcs').innerHTML = [...WCS_NAMES, ...Object.keys(S.ctl[id].wcsTable).filter((n) => n.startsWith('G54.1'))].map((n) => `<option ${n === j.wcs ? 'selected' : ''}>${n}</option>`).join('');
  $('stockForm').innerHTML = stockFields(m).map(([k, l]) => `<label>${l}<input type="number" step="0.1" data-sk="${k}" value="${getPath(j.stock, k)}"></label>`).join('') +
    (m.family === 'mill' ? `<label>Parallels height<input type="number" step="0.5" data-sk="parallels" value="${j.parallels ?? 0}"></label>` : '') +
    `<label class="full"><span><input type="checkbox" id="autoSetup" ${j.autoSetup !== false ? 'checked' : ''}> Place the stock on the ${m.family === 'lathe' ? 'chuck' : m.family === 'plasma' ? 'slats' : 'table'} and set ${j.wcs} for it (simulation)</span></label>`;
  for (const inp of $('stockForm').querySelectorAll('input[data-sk]')) inp.onchange = () => { const k = inp.dataset.sk; if (k === 'parallels') j.parallels = +inp.value; else setPath(j.stock, k, +inp.value); saveJob(id); };
  $('autoSetup').onchange = (e) => { j.autoSetup = e.target.checked; saveJob(id); };
  $('addOp').innerHTML = opsFor(m).map((o) => `<option value="${o.id}">${o.name}</option>`).join('');
  renderStockCard(); renderOps();
}
// "Your stock": material by group and grade, shape, and the sizes the operator measured
const MATCOL = { Wood: '#a48a68', Plastic: '#e8e6df', Aluminium: '#c7ccd3', Steel: '#7b8088', 'Stainless steel': '#a9b0b8', Brass: '#c9a548' };
function renderStockCard() {
  const id = S.cur; const m = S.byId[id]; const j = jobOf(id); const fam = m.family; const u = U(); const un = S.units === 'in' ? 'in' : 'mm';
  j.stockNeed ??= measureOf(j, fam); const have = j.measured ?? measureOf(j, fam); const grp = groupOf(j.material);
  const allowed = fam === 'plasma' ? ['Steel', 'Stainless steel', 'Aluminium'] : fam === 'router' ? ['Wood', 'Plastic', 'Aluminium', 'Brass'] : MATERIAL_GROUPS.map((g) => g.group);
  $('matGroups').innerHTML = MATERIAL_GROUPS.filter((g) => allowed.includes(g.group)).map((g) => `<button data-g="${esc(g.group)}" class="${g.group === grp ? 'on' : ''}"><i style="background:${MATCOL[g.group]}"></i>${esc(g.group)}</button>`).join('');
  const grades = MATERIAL_GROUPS.find((g) => g.group === grp)?.grades ?? MATERIAL_NAMES; $('material').innerHTML = grades.map((n) => `<option ${n === j.material ? 'selected' : ''}>${esc(n)}</option>`).join('');
  $('stockShape').innerHTML = (SHAPES[fam] ?? ['block']).map((s) => `<option ${s === (have?.shape) ? 'selected' : ''}>${s}</option>`).join('');
  const dims = fam === 'lathe' ? [['diameter', 'Diameter'], ['length', 'Length out of the chuck']] : [['length', 'Length (X)'], ['width', 'Width (Y)'], ['thickness', 'Thickness']];
  $('measure').innerHTML = dims.map(([k, l]) => `<label>${l} <span class="hint">planned ${(j.stockNeed?.[k] / u).toFixed(S.units === 'in' ? 3 : 1)} ${un}</span><input type="number" step="${S.units === 'in' ? 0.001 : 0.1}" data-mk="${k}" value="${have?.[k] != null ? +(have[k] / u).toFixed(S.units === 'in' ? 4 : 2) : ''}"><b>${un}</b></label>`).join('');
  const chk = checkMeasure(j.stockNeed, have, fam);
  $('measureMsg').innerHTML = chk.errors.map((e) => `<p class="bad">${esc(e)}</p>`).join('') + chk.warnings.map((e) => `<p class="warn">${esc(e)}</p>`).join('') +
    (chk.ok && !chk.warnings.length ? `<p class="ok">${j.measured ? 'Your stock is big enough for this job.' : 'Showing the planned size. Measure your stock and type the sizes.'}</p>` : '');
  for (const b of $('matGroups').querySelectorAll('[data-g]')) b.onclick = () => { const g = MATERIAL_GROUPS.find((x) => x.group === b.dataset.g); if (!g.grades.includes(j.material)) j.material = g.grades[0]; saveJob(id); renderStockCard(); renderOps(); if (S.scenes[id]) buildStock(id); };
  $('stockShape').onchange = (e) => { j.measured = { ...(j.measured ?? have), shape: e.target.value }; saveJob(id); };
  for (const inp of $('measure').querySelectorAll('[data-mk]')) inp.onchange = () => {
    j.measured = { ...(j.measured ?? have), [inp.dataset.mk]: +inp.value * u };
    const ck = checkMeasure(j.stockNeed, j.measured, fam);
    if (ck.ok) { j.stock = stockFromMeasure(j, fam, j.measured); if (S.ctl[id].stockDef && !S.ctl[id].job) { if (j.autoSetup !== false) autoSetup(id); S.ctl[id].setStock(fam === 'lathe' ? { ...j.stock } : { min: j.stock.min.slice(), max: j.stock.max.slice() }); buildStock(id); } }
    (S.checks[id] ??= {}).stock = false; saveJob(id); renderJob();
  };
}
function toolLabel(c, n) { const t = c.tools[n]; return t ? `T${n} ${t.description ?? ''}${t.diameter ? ' (' + t.diameter + ' mm)' : ''}` : `T${n} (not in table)`; }
function feedHint(id, op, p) {
  const m = S.byId[id]; const c = S.ctl[id]; const j = jobOf(id);
  try {
    if (m.family === 'lathe') { const f = latheFeeds(m, j.material, {}); return `From material: ${f.vc} m/min CSS, ${f.f} mm/rev, max ${f.maxRpm} rpm, ${f.doc} mm depth`; }
    if (m.family === 'plasma') { const f = plasmaCut(j.material, p.thickness ?? 6); return `Cut chart: ${f.feed} mm/min, pierce ${f.pierce_h} mm for ${f.delay} s, cut height ${f.cut_h} mm, kerf ${f.kerf} mm`; }
    const t = c.tools[p.tool]; if (!t?.diameter) return 'Pick a tool with a diameter';
    const f = millFeeds(m, j.material, t, { woc: p.stepover ? t.diameter * p.stepover / 100 : t.diameter / 2, doc: p.doc ?? 1 });
    return `From material: ${f.rpm} rpm, ${f.feed} mm/min (${f.fz} mm/tooth, ${f.vc} m/min), plunge ${f.plunge}${f.mrr ? `, ${f.mrr} cm³/min` : ''}${f.power_kw ? `, ~${f.power_kw} kW` : ''}${f.notes.length ? '. ' + f.notes.join('; ') : ''}`;
  } catch (e) { return e.message; }
}
function renderOps() {
  const id = S.cur; const j = jobOf(id); const c = S.ctl[id];
  const wrap = $('opList'); wrap.innerHTML = '';
  j.ops.forEach((op, i) => {
    const def = OPS[op.id]; if (!def) return; const p = { ...defaults(op.id), ...op.params };
    const el = document.createElement('div'); el.className = 'op' + (op.err ? ' err' : '');
    const sum = op.summary ?? (p.tool !== undefined ? toolLabel(c, p.tool) : '');
    el.innerHTML = `<div class="oh"><span class="num" style="color:#${OPCOL[i % OPCOL.length].toString(16).padStart(6, '0')}">${i + 1}</span><span class="nm">${esc(op.label ?? def.name)}</span><span class="sum">${esc(sum)}</span>
      ${p.tool !== undefined && S.byId[id].family !== 'plasma' ? `<button data-a="tool" title="See the tool and watch it cut" class="tico">${toolSymbol(c.tools[p.tool], S.byId[id].family).replace(/width="150" height="190"/, 'width="22" height="28"')}</button>` : ''}<button data-a="up" title="Move up">&uarr;</button><button data-a="dn" title="Move down">&darr;</button><button data-a="dup" title="Duplicate">&#x2398;</button><button data-a="del" title="Remove">&times;</button></div><div class="ob" ${op.open ? '' : 'hidden'}></div>`;
    const body = el.querySelector('.ob');
    const draw = () => {
      body.innerHTML = '';
      const nm = document.createElement('label'); nm.innerHTML = `Name<input value="${esc(op.label ?? def.name)}">`; nm.querySelector('input').onchange = (e) => { op.label = e.target.value; saveJob(id); renderOps(); }; body.appendChild(nm);
      for (const f of def.fields) {
        if (f.show && !f.show(p)) continue;
        const lab = document.createElement('label'); let inp;
        if (f.type === 'sel') { inp = document.createElement('select'); inp.innerHTML = f.opts.map((o) => `<option ${o === p[f.k] ? 'selected' : ''}>${o}</option>`).join(''); }
        else if (f.type === 'tool') { inp = document.createElement('select'); inp.innerHTML = Object.keys(c.tools).filter((n) => +n > 0).map((n) => `<option value="${n}" ${+n === +p[f.k] ? 'selected' : ''}>${esc(toolLabel(c, n))}</option>`).join(''); }
        else if (f.type === 'bool') { inp = document.createElement('input'); inp.type = 'checkbox'; inp.checked = !!p[f.k]; }
        else if (f.type === 'file') { inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.dxf'; }
        else if (f.type === 'text') { inp = document.createElement('input'); inp.value = p[f.k] ?? ''; }
        else { inp = document.createElement('input'); inp.type = 'number'; inp.step = 'any'; inp.value = p[f.k]; }
        lab.textContent = f.label + (f.type === 'file' && op.params.dxfName ? ` (${op.params.dxfName})` : ''); lab.appendChild(inp);
        inp.onchange = async () => {
          let v;
          if (f.type === 'file') { const file = inp.files[0]; if (!file) return; op.params.dxf = await file.text(); op.params.dxfName = file.name; }
          else { v = f.type === 'bool' ? inp.checked : f.type === 'sel' || f.type === 'text' ? inp.value : +inp.value; op.params[f.k] = v; p[f.k] = v; }
          op.summary = null; saveJob(id); draw(); el.querySelector('.sum').textContent = p.tool !== undefined ? toolLabel(c, p.tool) : '';
        };
        body.appendChild(lab);
      }
      const fs = document.createElement('div'); fs.className = 'fs'; fs.textContent = feedHint(id, op, p); body.appendChild(fs);
    };
    draw();
    el.querySelector('.oh').onclick = (e) => {
      const a = e.target.closest('[data-a]')?.dataset?.a;
      if (a === 'tool') return openTool(+p.tool);
      if (a === 'up' && i > 0) [j.ops[i - 1], j.ops[i]] = [j.ops[i], j.ops[i - 1]];
      else if (a === 'dn' && i < j.ops.length - 1) [j.ops[i + 1], j.ops[i]] = [j.ops[i], j.ops[i + 1]];
      else if (a === 'del') j.ops.splice(i, 1);
      else if (a === 'dup') j.ops.splice(i + 1, 0, { ...clone(op), open: true });
      else op.open = !op.open;
      saveJob(id); renderOps();
    };
    wrap.appendChild(el);
  });
  if (!j.ops.length) wrap.innerHTML = '<p class="hint">No operations yet. Pick one above and press Add operation.</p>';
}

// Place the stock in the machine (simulation setup) and set the job's work offset for it
function autoSetup(id) {
  const c = S.ctl[id]; const j = jobOf(id);
  setupWcs(S.byId[id], c.wcsTable, j);
  c.activeWcs = j.wcs; persistTables(id); renderSetup();
}
function generateJob() {
  const id = S.cur; const m = S.byId[id]; const c = S.ctl[id]; const j = jobOf(id); const out = $('camOut');
  j.ops.forEach((o) => { o.err = false; });
  if (j.autoSetup !== false) autoSetup(id); else c.activeWcs = j.wcs;
  for (const [n, t] of Object.entries(j.tools ?? {})) if (!c.tools[n] || c.tools[n].diameter !== t.diameter) { c.setTool(+n, t); persistTables(id); }
  let r;
  try { r = buildProgram(j, m, c.tools, S.functions.machines?.[id] ?? {}); }
  catch (e) { const k = /^(\d+)\./.exec(e.message); if (k) j.ops[+k[1] - 1].err = true; renderOps(); out.innerHTML = `<p class="bad">${esc(e.message)}</p>`; return; }
  const stock = m.family === 'lathe' ? { ...j.stock } : { min: j.stock.min.slice(), max: j.stock.max.slice() };
  c.setStock(stock);
  S.prog[id] = { name: `${j.title} (job)`, text: r.text, kind: 'job', results: r.results, stock };
  if (!c.homed) { // the program is made; it loads by itself once the machine is started and homed
    S.pending[id] = true; buildStock(id); drawGhost(id); fillProgSel(); $('progName').textContent = S.prog[id].name; S.readyOpen = true;
    out.innerHTML = `<p class="warn"><b>Program ready (${r.text.split('\n').length} lines).</b> Start the machine first: ${esc(readiness(c).next?.label ?? 'home it')}. Follow the Start-up list on the machine view; the program loads and verifies by itself once the machine is homed.</p>` + designCheck(id);
    return;
  }
  S.pending[id] = false;
  if (S.checks[id]) S.checks[id].part = false;
  const ok = c.load(r.text, { name: j.title });
  buildStock(id); drawToolpath(id); drawGhost(id); fillProgSel(); renderListing(); renderVerify(); renderTimeline();
  const job = c.job; const sum = job.summary;
  // per-operation cycle time
  const opT = r.results.map(() => 0);
  for (const sg of job.plan.segs) { const k = r.results.findIndex((x) => sg.m?.line >= x.from && sg.m?.line <= x.to); if (k >= 0) opT[k] += sg.T; }
  S.prog[id].opT = opT;
  r.results.forEach((x, i) => { j.ops[i].summary = `${fmtT(opT[i])}${x.rpm ? ' · ' + Math.round(x.rpm) + ' rpm' : ''}${x.feed ? ' · F' + Math.round(x.feed * 100) / 100 : ''}`; });
  renderOps(); saveJob(id);
  out.innerHTML = (ok ? `<p class="ok"><b>Ready to run.</b> ${r.text.split('\n').length} lines, cycle ${fmtT(sum.cycle_time_s)} (cutting ${fmtT(sum.cut_s)}).</p>` : `<p class="bad"><b>Will not run:</b> ${esc(job.result.errors.map((e) => e.msg).join('; '))}</p>`) +
    (job.stockCheck ? `<p class="${job.stockCheck.rapidHits.length ? 'warn' : 'hint'}">Stock check: ${job.stockCheck.rapidHits.length ? job.stockCheck.rapidHits.length + ' rapid move(s) cut into the stock (lines ' + job.stockCheck.rapidHits.map((h) => h.line).slice(0, 6).join(', ') + ')' : 'no rapid moves into the stock'}; ${job.stockCheck.removed_cm3.toFixed(1)} cm³ removed.</p>` : '') +
    (r.warnings.length ? `<p class="warn">${r.warnings.map(esc).join('<br>')}</p>` : '') + (j.note ? `<p class="hint"><b>Setup:</b> ${esc(j.note)}</p>` : '') + designCheck(id);
  $('progName').textContent = S.prog[id].name;
  { const a = activeOn(id); if (a) { const txt = S.prog[id].text; stepReady(a.part, a.step, { name: `${a.part.part_number}-${a.step.n}_${m.model}.ngc`, sha256: sha256(txt), lines: txt.split('\n').length, units: 'mm' }); saveParts(); } }
}

// ---------------------------------------------------------------- program pane
function fillProgSel() {
  const id = S.cur; const sel = $('progsel'); const opts = [];
  if (S.prog[id]?.kind === 'job') opts.push(['job', S.prog[id].name]);
  if (S.prog[id]?.kind === 'file') opts.push(['file', S.prog[id].name]);
  for (const p of S.index.programs.filter((p) => p.machine === id)) opts.push([p.file, 'Example: ' + p.name]);
  sel.innerHTML = opts.map(([v, n]) => `<option value="${esc(v)}" ${S.prog[id]?.key === v ? 'selected' : ''}>${esc(n)}</option>`).join('');
  if (S.prog[id]) sel.value = S.prog[id].kind === 'job' ? 'job' : S.prog[id].kind === 'file' ? 'file' : S.prog[id].key;
}
function currentSrc() { return $('editMode').checked ? $('src').value : (S.prog[S.cur]?.text ?? ''); }
function renderListing() {
  const id = S.cur; const c = S.ctl[id]; const text = S.prog[id]?.text ?? ''; $('src').value = text;
  const lines = text.split(/\r?\n/);
  const errs = new Set((c.job && !c.job.mdi ? c.job.result.errors : []).map((e) => e.line));
  $('listing').innerHTML = lines.map((l, i) => `<div id="ln-${i + 1}" class="${errs.has(i + 1) ? 'err' : ''}"><span class="n">${i + 1}</span>${/^\(---/.test(l) ? `<span class="op">${esc(l)}</span>` : /^\(/.test(l) ? `<span class="cm">${esc(l)}</span>` : esc(l)}</div>`).join('');
  S.lastLine = 0;
}
function renderVerify() {
  const c = S.ctl[S.cur]; const j = c.job && !c.job.mdi ? c.job : null; const v = $('verify');
  if (!j) { v.innerHTML = '<span class="hint">Build a program on the Job tab, or pick an example and press Load + verify. Every program is checked against travel, spindle, tool and stock before Cycle start.</span>'; return; }
  const r = j.result; const s = j.summary;
  const ext = Object.entries(r.extents).map(([a, [lo, hi]]) => `${a} ${lo.toFixed(1)}..${hi.toFixed(1)}`).join(', ');
  v.innerHTML = r.errors.length ? `<b class="bad">Will not run:</b> ${esc(r.errors.map((e) => e.msg).join('; '))}`
    : `<b class="ok">Verified.</b> Cycle ${fmtT(s.cycle_time_s)} (cut ${fmtT(s.cut_s)}, rapid ${fmtT(s.rapid_s)}, tool changes and dwells ${fmtT(s.dwell_s)}). ${r.moves.length} moves, ${r.blocks} blocks, tools ${r.toolsUsed.join(', ') || '-'}.<br><span class="hint">Machine extents mm: ${ext}</span>` +
      (j.stockCheck ? `<br><span class="${j.stockCheck.rapidHits.length ? 'warn' : 'hint'}">Stock: ${j.stockCheck.rapidHits.length ? `${j.stockCheck.rapidHits.length} rapid(s) into material at line ${j.stockCheck.rapidHits.map((h) => h.line).slice(0, 5).join(', ')}` : 'no rapids into material'}, ${j.stockCheck.removed_cm3.toFixed(1)} cm³ removed</span>` : '') +
      (r.warnings.length ? `<br><span class="warn">${r.warnings.length} note(s): ${esc(r.warnings.slice(0, 4).map((w) => `line ${w.line}: ${w.msg}`).join('; '))}</span>` : '');
}
function renderTimeline() {
  const id = S.cur; const c = S.ctl[id]; const res = S.prog[id]?.results ?? []; const el = $('tlops'); el.innerHTML = '';
  if (!c.job || c.job.mdi) return;
  const tot = c.job.plan.total || 1; const t = res.map(() => 0);
  for (const sg of c.job.plan.segs) { const k = res.findIndex((x) => sg.m?.line >= x.from && sg.m?.line <= x.to); if (k >= 0) t[k] += sg.T; }
  let used = 0; res.forEach((r, i) => { used += t[i]; const d = document.createElement('div'); d.style.width = (t[i] / tot * 100) + '%'; d.style.borderBottom = `3px solid #${OPCOL[i % OPCOL.length].toString(16).padStart(6, '0')}`; d.textContent = `${i + 1} ${r.op}`; d.title = `${r.op}: ${fmtT(t[i])}`; el.appendChild(d); });
  if (!res.length) { const d = document.createElement('div'); d.style.width = '100%'; d.textContent = `${c.job.name} · ${fmtT(tot)}`; el.appendChild(d); }
}

// ---------------------------------------------------------------- setup pane
function persistTables(id) { const c = S.ctl[id]; store.set(id, 'wcs', c.wcsTable); store.set(id, 'tools', c.tools); store.set(id, 'activeWcs', c.activeWcs); store.set(id, 'g30', c.g30); store.set(id, 'serial', c.serial); }
const U = () => (S.units === 'in' ? 25.4 : 1); const DP = () => (S.units === 'in' ? 4 : 3);
function buildJog() {
  const m = S.byId[S.cur]; const steps = S.units === 'in' ? [0.0001, 0.001, 0.01, 0.1] : [0.01, 0.1, 1, 10];
  $('jogsteps').innerHTML = '<label>Step</label>' + steps.map((s) => `<button data-s="${s}" class="${Math.abs(s * U() - S.jogStep) < 1e-9 ? 'go' : ''}">${s}</button>`).join('') + `<span class="hint">${S.units}</span>`;
  for (const b of $('jogsteps').querySelectorAll('button')) b.onclick = () => { S.jogStep = +b.dataset.s * U(); buildJog(); };
  const j = $('jog'); j.innerHTML = '';
  for (const a of m.axes) for (const d of [-1, 1]) { const b = document.createElement('button'); b.textContent = `${a.name}${d > 0 ? '+' : '−'}`; b.onclick = () => S.ctl[S.cur].jog(a.name, d * S.jogStep); j.appendChild(b); }
  $('spinrow').style.display = m.family === 'plasma' ? 'none' : '';
}
function renderSetup() {
  const id = S.cur; const c = S.ctl[id]; const m = S.byId[id]; const axes = m.axes.map((a) => a.name);
  // touch-off
  $('touch').innerHTML = axes.map((a) => `<b>${a}</b><input type="number" step="any" id="to-${a}" value="0" placeholder="${m.family === 'lathe' && a === 'X' ? 'diameter' : 'value'}"><button data-a="${a}" data-z="0">Set</button><button data-a="${a}" data-z="1">Zero ${a}</button>`).join('');
  for (const b of $('touch').querySelectorAll('button')) b.onclick = () => { const a = b.dataset.a; const v = b.dataset.z === '1' ? 0 : +$('to-' + a).value * U(); c.touchOff(a, +v.toFixed(5)); };
  // work offsets
  const ext = $('wcsShow').value === 'ext'; const names = ext ? Object.keys(c.wcsTable).filter((n) => n.startsWith('G54.1')) : WCS_NAMES;
  $('wcsTable').innerHTML = `<table><tr><th></th>${axes.map((a) => `<th>${a}</th>`).join('')}<th></th></tr>${names.map((n) => `<tr class="${n === c.activeWcs ? 'active' : ''}"><td>${n}</td>${axes.map((a) => `<td class="num"><input data-w="${n}" data-a="${a}" value="${((c.wcsTable[n]?.[a] ?? 0) / U()).toFixed(DP())}"></td>`).join('')}<td><button data-use="${n}">${n === c.activeWcs ? 'active' : 'Use'}</button></td></tr>`).join('') || '<tr><td colspan="5" class="hint">No extended offsets in use yet.</td></tr>'}</table>`;
  for (const inp of $('wcsTable').querySelectorAll('input')) inp.onchange = () => { c.setWcsValue(inp.dataset.w, inp.dataset.a, +inp.value * U()); persistTables(id); drawToolpath(id); };
  for (const b of $('wcsTable').querySelectorAll('button')) b.onclick = () => { const n = b.dataset.use; c.mdi(n.startsWith('G54.1') ? `G54.1 P${wcsNumber(n)}` : n); };
  // tool table
  const lathe = m.family === 'lathe';
  const cols = lathe ? [['description', 'Description', 'text'], ['kind', 'Kind', 'text'], ['x', 'X off', 'num'], ['z', 'Z off', 'num'], ['nose_r', 'Nose R', 'num'], ['orientation', 'Tip', 'num']]
    : [['description', 'Description', 'text'], ['kind', 'Kind', 'text'], ['diameter', 'Dia', 'num'], ['length', 'Length', 'num'], ['flutes', 'Fl', 'num']];
  const nums = Object.keys(c.tools).map(Number).filter((n) => n > 0).sort((a, b) => a - b);
  $('toolTable').innerHTML = `<table><tr><th>T</th>${cols.map(([, l]) => `<th>${l}</th>`).join('')}<th></th></tr>${nums.map((n) => `<tr class="${n === c.tool ? 'active' : ''}"><td>${n}</td>${cols.map(([k, , t]) => `<td class="${t === 'num' ? 'num' : ''}"><input data-t="${n}" data-k="${k}" data-ty="${t}" value="${esc(t === 'num' ? (c.tools[n][k] ?? '') : c.tools[n][k] ?? '')}"></td>`).join('')}<td><button data-see="${n}" title="See this tool and watch it cut">See</button><button data-load="${n}" title="${m.family === 'lathe' ? 'Select this tool' : 'Change to this tool (M6) and apply its length (G43)'}">Load</button></td></tr>`).join('')}</table>`;
  for (const inp of $('toolTable').querySelectorAll('input')) inp.onchange = () => { c.setTool(+inp.dataset.t, { [inp.dataset.k]: inp.dataset.ty === 'num' ? (inp.value === '' ? undefined : +inp.value) : inp.value }); persistTables(id); };
  for (const b of $('toolTable').querySelectorAll('[data-see]')) b.onclick = () => openTool(+b.dataset.see);
  for (const b of $('toolTable').querySelectorAll('[data-load]')) b.onclick = () => { const n = b.dataset.load; c.mdi(lathe ? `T${n}${String(n).padStart(2, '0')}` : `T${n} M6\nG43 H${n}`); };
  $('ets').style.display = lathe || m.family === 'plasma' ? 'none' : ''; $('probeCard').style.display = lathe || m.family === 'plasma' ? 'none' : '';
  renderProbe();
}
function renderProbe() {
  const P = [['xp', 'Edge X+', 'probe moves +X onto the left face'], ['xm', 'Edge X−', 'probe moves −X onto the right face'], ['yp', 'Edge Y+', 'probe moves +Y onto the front face'], ['ym', 'Edge Y−', 'probe moves −Y onto the back face'],
    ['z', 'Surface Z', 'probe moves down onto the top'], ['bore', 'Bore centre', 'start inside a hole, below its top'], ['boss', 'Boss centre', 'start above the middle of a round or square boss'], ['corner', 'Corner X+Y+', 'start outside the front-left corner, below the top']];
  $('probeBtns').innerHTML = P.map(([k, l, t]) => `<button data-p="${k}" title="${t}">${l}</button>`).join('');
  for (const b of $('probeBtns').querySelectorAll('button')) b.onclick = () => runProbe(b.dataset.p);
}
function probeProgram(kind) {
  const c = S.ctl[S.cur]; const r = +$('probeDia').value / 2; const D = +$('probeDist').value; const F = +$('probeFeat').value; const p = wcsNumber(c.activeWcs);
  const head = c.tool === 99 ? ['G90 G21 G94'] : ['G90 G21 G94', 'T99 M6', 'G43 H99'];
  const edge = (ax, sgn, pn) => [`G91 G38.2 ${ax}${sgn * D} F300`, `G0 ${ax}${-sgn}`, `G38.2 ${ax}${sgn * 2} F60`, `#<_probe_hit>=#${pn}`, `G0 ${ax}${-sgn * 2}`, 'G90',
    `G10 L20 P${p} ${ax}[#<_${ax.toLowerCase()}> - [#<_probe_hit> ${sgn > 0 ? '+' : '-'} ${r}]]`, `(MSG, ${ax} edge set to zero in ${c.activeWcs})`];
  const L = [...head];
  if (kind === 'xp') L.push(...edge('X', 1, 5061)); if (kind === 'xm') L.push(...edge('X', -1, 5061));
  if (kind === 'yp') L.push(...edge('Y', 1, 5062)); if (kind === 'ym') L.push(...edge('Y', -1, 5062));
  if (kind === 'z') L.push(`G91 G38.2 Z${-D} F200`, 'G0 Z1', 'G38.2 Z-2 F50', '#<_probe_hit>=#5063', 'G0 Z3', 'G90', `G10 L20 P${p} Z[#<_z> - #<_probe_hit>]`, `(MSG, top surface set to Z0 in ${c.activeWcs})`);
  if (kind === 'corner') L.push(...edge('X', 1, 5061).slice(0, 6), `G10 L20 P${p} X[#<_x> - [#<_probe_hit> + ${r}]]`, 'G91 G0 Y-8', `G0 X${12 + r}`, 'G90', ...edge('Y', 1, 5062));
  if (kind === 'bore') L.push('#<x0>=#<_x>', '#<y0>=#<_y>', `G91 G38.2 X${F / 2 + 3} F300`, 'G90', '#<xp>=#5061', 'G0 X#<x0>', `G91 G38.2 X${-(F / 2 + 3)} F300`, 'G90', '#<xm>=#5061', 'G0 X[[#<xp>+#<xm>]/2]',
    `G91 G38.2 Y${F / 2 + 3} F300`, 'G90', '#<yp>=#5062', 'G0 Y#<y0>', `G91 G38.2 Y${-(F / 2 + 3)} F300`, 'G90', '#<ym>=#5062', 'G0 Y[[#<yp>+#<ym>]/2]',
    '#<_probe_cx>=[[#<xp>+#<xm>]/2]', '#<_probe_cy>=[[#<yp>+#<ym>]/2]', `#<_probe_dia>=[#<xp>-#<xm>+${2 * r}]`, `G10 L20 P${p} X[#<_x> - #<_probe_cx>] Y[#<_y> - #<_probe_cy>]`, `(MSG, bore centre set to X0 Y0 in ${c.activeWcs})`);
  if (kind === 'boss') {
    const off = F / 2 + r + 6;
    const side = (ax, sgn, pn, nm) => [`G91 G0 ${ax}${-sgn * off}`, 'G0 Z-8', `G38.2 ${ax}${sgn * 10} F300`, 'G90', `#<${nm}>=#${pn}`, `G91 G0 ${ax}${-sgn * 2}`, 'G0 Z8', 'G90', 'G0 X#<x0> Y#<y0>'];
    L.push('#<x0>=#<_x>', '#<y0>=#<_y>', ...side('X', 1, 5061, 'xm'), ...side('X', -1, 5061, 'xp'), ...side('Y', 1, 5062, 'ym'), ...side('Y', -1, 5062, 'yp'),
      '#<_probe_cx>=[[#<xp>+#<xm>]/2]', '#<_probe_cy>=[[#<yp>+#<ym>]/2]', `#<_probe_dia>=[#<xp>-#<xm>-${2 * r}]`, `G10 L20 P${p} X[#<_x> - #<_probe_cx>] Y[#<_y> - #<_probe_cy>]`, `(MSG, boss centre set to X0 Y0 in ${c.activeWcs})`);
  }
  return L.join('\n');
}
function runProbe(kind) {
  const c = S.ctl[S.cur]; if (c.mode !== 'IDLE') { c.alarm('BUSY', 'Probe routines start from IDLE with the machine homed', undefined, 'warning'); return; }
  if (!c.tools[99]) c.setTool(99, { length: 120, diameter: +$('probeDia').value, kind: 'probe', description: 'touch probe' });
  const src = probeProgram(kind);
  const ok = c.load(src + '\nM2', { name: `Probe ${kind}` });
  S.prog[S.cur] = { name: `Probe routine: ${kind}`, text: src + '\nM2', kind: 'file' }; fillProgSel(); renderListing(); renderVerify(); drawToolpath(S.cur);
  if (ok) c.cycleStart();
}

// ---------------------------------------------------------------- status, spec, alarms
function renderStatus() {
  const id = S.cur; const c = S.ctl[id]; const f = c.job?.result?.final;
  if (f) {
    const codes = [f.motion !== undefined ? 'G' + f.motion : '', 'G' + f.plane, f.units === 1 ? 'G21' : 'G20', f.abs ? 'G90' : 'G91', f.arcAbs ? 'G90.1' : 'G91.1', 'G' + f.feedMode, f.css != null ? 'G96' : 'G97', f.comp ? (f.comp.side > 0 ? 'G41' : 'G42') : 'G40', f.tloOn ? 'G43' : 'G49', f.wcs, f.retractR ? 'G99' : 'G98', f.blend === 0 ? 'G61' : 'G64' + (f.blend ? ' P' + f.blend : '')];
    $('modal').textContent = codes.filter(Boolean).join(' ');
    $('modalFull').innerHTML = `${codes.filter(Boolean).join(' ')}<br>F${f.F} S${f.S} T${f.tool} &middot; spindle ${f.spindle} &middot; G30 at ${Object.entries(c.g30).map(([a, v]) => a + v.toFixed(1)).join(' ')}<br><span class="hint">Supported G codes: ${SUPPORTED.G.join(' ')}<br>Supported M codes: ${SUPPORTED.M.join(' ')} and M100-M199 (user)</span>`;
  }
  $('safety').innerHTML = Object.entries(c.safety).map(([k, v]) => `<span class="led sw ${v ? 'on' : 'bad'}" data-k="${k}" title="Click to ${v ? 'simulate a fault / open' : 'restore'}"><i></i>${esc(SAFETY_LABEL(k))}</span>`).join('');
  for (const el of $('safety').querySelectorAll('.sw')) el.onclick = () => { c.setSafetyInput(el.dataset.k, !c.safety[el.dataset.k]); renderStatus(); renderAlarms(); };
  const fx = [];
  const m = S.byId[id];
  if (c.belt) fx.push(`<span class="led on"><i></i>Belt: <select id="beltSel">${m.spindle.ranges.map((r) => `<option ${r.name === c.belt ? 'selected' : ''}>${r.name}</option>`).join('')}</select></span>`);
  if (c.fn.dust?.fitted) fx.push(`<span class="led sw ${c.dust.collector ? 'on' : ''}" id="dustSw"><i></i>Dust collector + vacuum${c.dust.manual ? ' (manual)' : ' (auto with spindle)'}</span>`);
  fx.push(`<span class="led ${c.coolant.flood ? 'on' : ''}"><i></i>Coolant${c.fn.coolant?.flood ? '' : ' (not fitted)'}</span>`);
  fx.push(`<span class="led ${c.atc ? 'on' : ''}"><i></i>${c.atc ? 'ATC fitted' : 'Manual tool change'}</span>`);
  if (c.fn.tool_setter?.fitted) fx.push('<span class="led on"><i></i>Tool setter</span>');
  if (c.fn.probe?.fitted) fx.push(`<span class="led on"><i></i>${esc(c.fn.probe.kind ?? 'Touch probe')}</span>`);
  $('funcs').innerHTML = fx.join('');
  if ($('beltSel')) $('beltSel').onchange = (e) => { c.belt = e.target.value; };
  if ($('dustSw')) $('dustSw').onclick = () => { c.setDust(!c.dust.manual); renderStatus(); };
  $('io').innerHTML = [0, 1, 2, 3].map((i) => `<span class="led ${c.io['out' + i] ? 'on' : ''}"><i></i>OUT ${i}</span>`).join('') + [0, 1, 2, 3].map((i) => `<span class="led in ${c.io['in' + i] ? 'on' : ''}" data-in="${i}"><i></i>IN ${i}</span>`).join('');
  for (const el of $('io').querySelectorAll('.in')) el.onclick = () => { c.io['in' + el.dataset.in] = !c.io['in' + el.dataset.in]; renderStatus(); };
  const ps = [...c.params.entries()].filter(([k]) => !/^\d+$/.test(k) || +k >= 31).slice(0, 60);
  $('params').innerHTML = ps.length ? ps.map(([k, v]) => `#${/^\d+$/.test(k) ? k : '<' + esc(k) + '>'} = ${(+v).toFixed(4)}`).join('<br>') : '<span class="hint">Probe results (#5061-#5070), M66 input (#5399) and global parameters (#<_name>) appear here.</span>';
}
function renderSpec() {
  const m = S.byId[S.cur]; const rows = [];
  const add = (k, v, assumed) => rows.push(`<tr><td>${k}</td><td class="${assumed ? 'assumed' : ''}">${v}${assumed ? ' (assumed)' : ''}</td></tr>`);
  for (const a of m.axes) if (a.kind === 'rotary') add(`${a.name} rotary (${a.drive?.type ?? ''})`, `${a.published?.table_in ?? '?'} in table, ${a.published?.resolution_arcsec ?? '?'}" resolution, ${a.published?.backlash_arcsec ?? '?'}" backlash; max ${a.vmax_mm_min} deg/min`, a.accel_assumed); else add(`${a.name} travel / max speed / accel`, `${a.travel_mm} mm [${(a.published?.travel_in ?? a.travel_mm / 25.4).toFixed?.(2) ?? a.published?.travel_in} in] / ${a.vmax_mm_min} mm/min [${(a.published?.max_ipm ?? a.vmax_mm_min / 25.4).toFixed?.(0)} IPM] / ${a.accel_mm_s2} mm/s²`, a.accel_assumed);
  if (m.spindle) add('Spindle', `${m.spindle.taper ?? ''} ${m.spindle.power_kw ? m.spindle.power_kw + ' kW' : ''}, ${m.spindle.ranges.map((r) => `${r.name} ${r.min_rpm}-${r.max_rpm} rpm`).join(', ')}${m.spindle.rigid_tap ? ', rigid tapping' : ''}`, m.spindle.ranges_assumed);
  if (m.torch) add('Torch / plasma source', `${m.torch.fitted ?? 'none fitted (table only): programs run as dry runs'}, THC ${m.torch.thc}`, m.torch.assumed);
  if (m.order) add('Ordered package', m.order.package ?? m.order.note);
  if (m.tooling?.tool_setter?.fitted) add('Tool setter', m.tooling.tool_setter.type);
  if (m.coolant) add('Coolant', m.coolant.flood ? (m.coolant.kit ?? 'flood') : (m.coolant.note ?? 'none'));
  if (m.work.table_mm) add('Table', `${m.work.table_mm.join(' x ')} mm`);
  add('Tool changer', m.tooling?.changer ? `${m.tooling.changer.type}, ${m.tooling.changer.pockets} pockets` : (m.tooling?.kind ?? `manual${m.tooling?.holders ? ', ' + m.tooling.holders : ''}`));
  if (m.power) add('Power', m.power.supply ?? `${m.power.phase}-phase ${m.power.volts} V, ${m.power.breaker_a} A, ${(m.power.hz ?? []).join('/')} Hz`);
  if (m.physical) add('Weight / footprint', `${m.physical.mass_kg ?? '?'} kg / ${(m.physical.footprint_mm ?? []).join(' x ')} mm`);
  add('Control', S.ctl[S.cur].backend === 'sim' ? 'Nero Machine Logic in simulation (digital twin). Real machine: our software on the LinuxCNC real-time core, see docs/hardware-link.md' : 'live');
  add('3D model grade', S.rigs[S.cur]?.grade ?? '');
  $('spec').innerHTML = `<table class="spec">${rows.join('')}</table>`;
  renderCalib();
}
function renderCalib() {
  const id = S.cur; const c = S.ctl[id]; const cal = c.calibration; const m = S.byId[id];
  const bl = cal.backlash_mm ?? (cal.backlash_mm = {});
  $('calib').innerHTML = `<table class="spec">${m.axes.map((a) => `<tr><td>${a.name} backlash (mm)</td><td><input type="number" step="0.001" data-ax="${a.name}" value="${bl[a.name] ?? 0}"></td></tr>`).join('')}
    ${cal.squareness_um_per_100mm ? `<tr><td>XY squareness (µm per 100 mm)</td><td><input type="number" step="1" id="calSq" value="${cal.squareness_um_per_100mm.XY ?? 0}"></td></tr>` : ''}
    <tr><td>Status</td><td class="${cal.assumed ? 'assumed' : ''}">${cal.assumed ? 'not measured yet (values are placeholders)' : 'measured ' + (cal.measured_at ?? '')}</td></tr></table>
    <p class="hint">Measure backlash with a dial indicator (approach from both directions) and squareness with a precision square; probe tip diameter is calibrated with the Bore routine on a ring gauge (Setup tab).</p>`;
  const save = () => { cal.assumed = false; cal.measured_at = new Date().toISOString().slice(0, 10); store.set(id, 'calib', cal); renderCalib(); };
  for (const el of $('calib').querySelectorAll('input[data-ax]')) el.onchange = () => { bl[el.dataset.ax] = +el.value; save(); };
  if ($('calSq')) $('calSq').onchange = () => { cal.squareness_um_per_100mm.XY = +$('calSq').value; save(); };
  const rows = halPlan(m, S.functions.machines?.[id] ?? {});
  $('halPlan').innerHTML = `<table class="spec">${rows.map((r) => `<tr><td class="mono">${esc(r.sig)}</td><td>${r.dir}</td><td>${esc(r.purpose)}<br><span class="hint">${esc(r.hw)}</span></td></tr>`).join('')}</table>`;
}
function renderAlarms() {
  const c = S.ctl[S.cur];
  $('alarms').innerHTML = c.alarms.slice().reverse().map((a) => `<div class="${a.severity === 'warning' ? 'warn' : a.severity === 'info' ? 'hint' : 'bad'}">${a.ts.slice(11, 19)} ${a.code}${a.line ? ' line ' + a.line : ''}: ${esc(a.message)}</div>`).join('') || '<span class="hint">No alarms.</span>';
}

// ---------------------------------------------------------------- live panel
// Start-up list on the machine view: what this machine needs before it can run this job, in order
function slideStep(id, dt) { // ease each sliding part toward where the operator put it (about 0.6 m/s, like a hand pull)
  const busy = !!S.ctl[id]?.atcBusy; for (const sd of Object.values(S.scenes[id]?.slides ?? {})) { if (sd.auto) sd.to = busy ? sd.sl.open_mm : sd.sl.closed_mm; if (sd.pos === sd.to && sd.g._done) continue;
    const d = sd.to - sd.pos; sd.pos += Math.sign(d) * Math.min(Math.abs(d), 600 * dt); const ax = sd.sl.axis === 'x' ? 0 : sd.sl.axis === 'z' ? 2 : 1; const v = [0, 0, 0]; v[ax] = (sd.sl.sign ?? 1) * sd.pos;
    sd.g.holder.position.copy(sd.g.base).add(cv(...v)); sd.g._done = sd.pos === sd.to; }
}
function readyCtx(id) {
  const c = S.ctl[id]; const j = jobOf(id); const p = S.prog[id];
  const tools = p?.text ? [...p.text.matchAll(/\bT(\d+)\s*M6\b|\bT(\d{2})(\d{2})\b/g)].map((x) => +(x[1] ?? x[2])) : Object.keys(j.tools ?? {}).map(Number);
  const fn = S.functions.machines?.[id] ?? {}; const m = S.byId[id];
  const fluids = p?.kind === 'job' && p.results?.some((x) => x.fluid) ? p.results.map((x) => x.fluid).filter(Boolean) : j.fluids === 'auto' && m.family !== 'plasma' ? j.ops.filter((o) => OPS[o.id]).map((o) => fluidFor(m, j.material, opKind(o, { ...defaults(o.id), ...o.params }), fn)) : [];
  const out = Object.entries(S.scenes[id]?.slides ?? {}).filter(([, sd]) => sd.to !== sd.sl.closed_mm).map(([n]) => n);
  return { job: j, checks: (S.checks[id] ??= {}), tools, fluids, c, slidOut: out };
}
function renderReady() {
  const id = S.cur; const c = S.ctl[id]; if (!c) return; const el = $('ready');
  const r = readiness(c, readyCtx(id)); const todo = r.items.filter((i) => i.state === 'todo').length; const done = r.items.filter((i) => i.state === 'ok').length;
  $('power').className = 'power ' + (c.power ? 'on' : 'off'); $('power').textContent = c.power ? 'POWER ON' : 'POWER OFF';
  const ic = { ok: '✓', todo: '○', warn: '!', na: '–' }; const act = { power: 'Power on', reset: 'Reset', oiled: 'Oiled now', home: 'Home all', load: 'Load', part: 'See it in 3D' };
  const html = `<div class="rh" data-t="1"><b>${r.ready ? 'Ready to run' : 'Start-up'}</b><span>${done} done${todo ? ` · next: ${esc(r.next.label)}` : ''}</span><i>${S.readyOpen ? '▾' : '▸'}</i></div>` +
    (S.readyOpen ? `<div class="rl">${r.items.map((i) => `<div class="ri ${i.state}${r.next === i ? ' next' : ''}"><span class="ic">${ic[i.state]}</span><div><b>${esc(i.label)}</b>${i.assumed ? ' <em>assumed</em>' : ''}<small>${esc(i.detail ?? '')}</small></div>` +
      (i.action ? `<button data-a="${i.action}" class="${r.next === i ? 'go' : ''}">${act[i.action]}</button>` : i.check && i.state !== 'na' ? `<label class="tk"><input type="checkbox" data-k="${i.key}" ${i.state === 'ok' ? 'checked' : ''}> done</label>` : '') + '</div>').join('')}
      <div class="rf"><button data-a="quick" title="Simulation only: do every step at once">Start-up all (sim)</button>${c.power ? '<button data-a="off">Power off</button>' : ''}</div></div>` : '');
  if (r.ready && !S.wasReady && S.readyOpen) { S.readyOpen = false; S.wasReady = true; return renderReady(); } if (!r.ready) S.wasReady = false;
  S.readyNext = r.next ? `${r.next.label}` : null;
  if (html !== S.readyHtml) { el.innerHTML = html; S.readyHtml = html; el.className = r.ready ? 'ok' : ''; }
}
function readyAction(a) {
  const id = S.cur; const c = S.ctl[id];
  if (a === 'power') c.powerOn(); else if (a === 'off') c.powerOff(); else if (a === 'reset') c.reset(); else if (a === 'oiled') c.oiled(); else if (a === 'home') c.homeAll();
  else if (a === 'part') openPart();
  else if (a === 'load') { if (S.prog[id]?.kind === 'job') generateJob(); else loadProgram(); }
  else if (a === 'quick') { // simulation shortcut: power, reset, oil, operator checks, home
    c.powerOn(); c.reset(); if (c.lube?.due) c.oiled(); const r = readiness(c, readyCtx(id)); for (const i of r.items) if (i.check && i.state === 'todo') S.checks[id][i.key] = true;
    if (!c.homed) c.homeAll();
  }
  renderAlarms(); renderStatus(); renderReady();
}
function renderPanel() {
  const id = S.cur; if (!id) return; const c = S.ctl[id]; const st = c.state(); const m = S.byId[id];
  $('mode').textContent = st.mode.replace('_', ' '); $('mode').className = 'mode ' + st.mode;
  $('wcsChip').textContent = st.wcs; $('toolChip').textContent = `T${st.tool.number}${st.tool.diameter_mm ? ' Ø' + st.tool.diameter_mm : ''}${st.tool.length_mm ? ' L' + st.tool.length_mm : ''}`;
  const u = U(), dp = DP();
  $('dro').innerHTML = `<span></span><span class="h">WORK ${st.wcs}${m.family === 'lathe' ? ' (X dia)' : ''}</span><span class="h">TO GO</span><span class="h">MACHINE</span>` +
    m.axes.map((a) => `<span class="a">${a.name}</span><span>${((st.pos_work[a.name] ?? 0) / u).toFixed(dp)}</span><span class="d">${((st.dtg[a.name] ?? 0) / u).toFixed(dp)}</span><span class="m">${(st.pos_machine[a.name] / u).toFixed(dp)}</span>`).join('');
  const sp = m.family === 'plasma'
    ? `<span>Torch <b>${st.torch.dry_run ? (st.torch.on ? 'DRY RUN' : 'off · no cutter fitted') : st.torch.on ? (st.torch.arc_ok ? 'ARC ON' : 'PIERCE') : 'off'}</b></span><span>Arc <b>${st.torch.arc_v} V</b></span>`
    : `<span>Spindle <b>${st.spindle.dir} ${st.spindle.rpm} rpm</b></span>`;
  $('spin').innerHTML = sp + `<span>Feed <b>${Math.round(st.feed.actual_mm_min / u * (S.units === 'in' ? 1 : 1))} ${S.units === 'in' ? 'in' : 'mm'}/min</b></span>` + (c.stock && !c.stock.plate ? `<span>Removed <b>${(c.stock.removed / 1000).toFixed(1)} cm³</b></span>` : '') +
    (st.program ? `<span>Line <b>${st.program.line}</b></span><span><b>${Math.round(st.program.progress * 100)} %</b> · ETA ${fmtT(st.program.eta_s / Math.max(c.feedOverride, 0.05))}</span>` : '');
  const pr = $('prompt'); if (st.prompt && st.mode === 'HOLD') { pr.hidden = false; pr.className = st.prompt.fluid ? 'fluid' : st.prompt.lube ? 'lube' : ''; $('promptTool').hidden = !(st.prompt.toolchange > 0); $('promptMsg').textContent = (st.prompt.fluid ? 'Cutting fluid: ' : st.prompt.lube ? 'Way oil: ' : '') + st.prompt.message; } else pr.hidden = true;
  renderReady();
  const line = st.program?.line ?? 0;
  if (line !== S.lastLine && !c.curUnit) {
    $(`ln-${S.lastLine}`)?.classList.remove('cur'); const el = $(`ln-${line}`);
    if (el) { el.classList.add('cur'); const L = $('listing'); if (el.offsetTop < L.scrollTop || el.offsetTop > L.scrollTop + L.clientHeight - 30) L.scrollTop = el.offsetTop - 60; }
    S.lastLine = line;
  }
  $('tlbar').style.width = ((st.program?.progress ?? 0) * 100) + '%';
  $('start').disabled = !(st.mode === 'HOLD' || (st.mode === 'IDLE' && c.job && !c.job.mdi && !c.job.result.errors.length));
}
function renderShop() {
  $('cards').innerHTML = S.machines.map((m) => {
    const st = S.ctl[m.id].state(); const p = st.program?.progress ?? 0;
    const act = st.torch ? `torch ${st.torch.on ? (st.torch.dry_run ? 'ON (dry run)' : 'ON ' + st.torch.arc_v + ' V') : 'off'}` : `spindle ${st.spindle.dir} ${st.spindle.rpm} rpm`;
    return `<div class="card"><h3><span><span class="st ${st.mode}" style="display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px"></span>${m.make} ${m.model}</span><span class="mode ${st.mode}">${st.mode}</span></h3>
      <div class="hint">${st.program ? esc(st.program.name) : 'no program loaded'} · ${act} · feed ${st.feed.actual_mm_min} mm/min · T${st.tool.number} · ${st.wcs}${st.program ? ' · ETA ' + fmtT(st.program.eta_s) : ''}</div>
      <div class="bar"><i style="width:${(p * 100).toFixed(1)}%"></i></div><pre>${esc(JSON.stringify({ ...st, alarms: st.alarms.map((a) => a.code) }, null, 1))}</pre></div>`;
  }).join('');
}

// ---------------------------------------------------------------- machine selection and tabs
function buildTabs() {
  const nav = $('tabs'); nav.innerHTML = '';
  for (const m of S.machines) { const b = document.createElement('button'); b.dataset.id = m.id; b.innerHTML = `<span class="st" id="st-${m.id}"></span>${m.model}`; b.onclick = () => selectMachine(m.id); nav.appendChild(b); }
  const p = document.createElement('button'); p.dataset.id = 'parts'; p.textContent = 'Parts'; p.onclick = () => showParts(); nav.appendChild(p);
  const b = document.createElement('button'); b.dataset.id = 'shop'; b.textContent = 'Shop floor'; b.onclick = () => showShop(); nav.appendChild(b);
}
function markTabs() { for (const b of $('tabs').children) b.classList.toggle('on', S.view === 'machine' ? b.dataset.id === S.cur : b.dataset.id === S.view); }
async function selectMachine(id) {
  if (S.cur) hidePart();
  S.view = 'machine'; $('shop').hidden = true; $('parts').hidden = true;
  try { await loadMachineScene(id); } catch (e) { TL.onRetry = () => { delete S.scenes[id]; selectMachine(id); }; TL.fail(e.message, e.file, e.status); return; }
  for (const k in S.scenes) S.scenes[k].root.visible = k === id;
  const first = S.cur !== id; S.cur = id; markTabs();
  const m = S.byId[id]; const c = S.ctl[id];
  $('mname').textContent = `${m.make} ${m.model}`;
  $('sovl').style.visibility = $('so').style.visibility = m.family === 'plasma' ? 'hidden' : '';
  $('sblock').checked = c.singleBlock; $('m01').checked = c.m01Break; $('bdel').checked = c.blockDelete;
  $('fo').value = c.feedOverride * 100; $('fov').textContent = Math.round(c.feedOverride * 100) + ' %';
  $('so').value = c.spindleOverride * 100; $('sov').textContent = Math.round(c.spindleOverride * 100) + ' %';
  $('mv').value = c.maxVel * 100; $('mvv').textContent = Math.round(c.maxVel * 100) + ' %';
  if (m.spindle) $('rpm').value = Math.max(m.spindle.ranges[0].min_rpm, Math.min(3000, m.spindle.ranges.at(-1).max_rpm));
  S.jogStep = S.units === 'in' ? 0.254 : 1;
  fillProgSel(); renderListing(); renderVerify(); renderJob(); renderSetup(); buildJog(); renderSpec(); renderAlarms(); renderStatus(); renderTimeline();
  $('progName').textContent = S.prog[id]?.name ?? '';
  if (first) frame('iso');
  { const files = (S.vendor?.[id] ?? S.manifest[id])?.files ?? {}; const gs = Object.values(S.scenes[id].groups); const big = gs.sort((a, b) => (files[b.def.file] ?? 0) - (files[a.def.file] ?? 0))[0]; TL.model(big ? big.holder : S.scenes[id].root, THREE); }
  // show the job's material on the machine straight away, before any program is loaded
  if (!c.stock && !c.job) { const j = jobOf(id); if (j.stock) { if (j.autoSetup !== false) autoSetup(id); c.setStock(m.family === 'lathe' ? { ...j.stock } : { min: j.stock.min.slice(), max: j.stock.max.slice() }); } }
  if (S.scenes[id] && !S.scenes[id].stockMesh && c.stock) buildStock(id);
  TL.done();
}
function showShop() { S.view = 'shop'; $('shop').hidden = false; $('parts').hidden = true; markTabs(); renderShop(); }
function showParts() { S.view = 'parts'; $('parts').hidden = false; $('shop').hidden = true; markTabs(); renderParts(); }

// ---------------------------------------------------------------- parts: design -> CAM -> machines -> runs
const saveParts = () => { try { localStorage.setItem('nml.shop.parts', JSON.stringify(S.parts)); } catch { /* storage full */ } };
const partBy = (pn) => S.parts.find((p) => p.part_number === pn);
const activeOn = (mid) => { const a = S.active[mid]; if (!a) return null; const part = partBy(a.pn); const step = part?.steps.find((x) => x.n === a.n); return part && step ? { part, step } : null; };
function renderParts() {
  if (!S.selPart || !partBy(S.selPart)) S.selPart = S.parts[0]?.part_number ?? null;
  $('partList').innerHTML = S.parts.length ? S.parts.map((p) => { const st = partStatus(p); const cur = currentStep(p);
    return `<div class="pitem ${p.part_number === S.selPart ? 'on' : ''}" data-pn="${esc(p.part_number)}"><b>${esc(p.part_number)} ${esc(p.name)} <span class="pstat ${st}">${st}</span></b>
      <span class="hint">rev ${esc(p.revision)} · ${esc(p.material)} · qty ${p.qty} · ${p.steps.length} step(s)${cur ? ' · next: ' + esc(cur.title) + ' on ' + esc(S.byId[cur.machine_id]?.model ?? cur.machine_id) : ''}</span></div>`; }).join('')
    : '<p class="hint">No parts yet. Press New part or import a design.</p>';
  for (const el of $('partList').querySelectorAll('.pitem')) el.onclick = () => { S.selPart = el.dataset.pn; renderParts(); };
  const p = partBy(S.selPart); if (!p) { $('partDetail').innerHTML = ''; return; }
  const steps = p.steps.map((s, i) => { const m = S.byId[s.machine_id]; const last = s.runs[s.runs.length - 1]; const act = S.active[s.machine_id]?.pn === p.part_number && S.active[s.machine_id]?.n === s.n;
    return `${i ? '<div class="arrow">&rarr;</div>' : ''}<div class="stp"><h5>${s.n}. ${esc(s.title)} <span class="pstat ${s.status}">${s.status}</span></h5>
      <span class="hint">${esc(m ? m.make + ' ' + m.model : s.machine_id)} · ${s.job.ops.length} operation(s) · ${esc(s.job.material)}</span>
      ${s.program ? `<span class="hint mono">${esc(s.program.name)} · ${s.program.lines} lines · sha256 ${s.program.sha256.slice(0, 12)}…</span>` : ''}
      ${last ? `<span class="hint">Last run: ${last.status}${last.cycle_time_s ? ' in ' + fmtT(last.cycle_time_s) : ''}${last.alarms?.length ? ' · ' + esc(last.alarms.join(', ')) : ''}</span>` : ''}
      <span class="hint">${s.runs.length} run(s) · ${s.done_qty ?? 0} of ${p.qty} done${act ? ' · loaded on the machine' : ''}</span>
      <div class="row"><button data-open="${s.n}" class="${s === currentStep(p) ? 'go' : ''}">Open on the ${esc(m?.model ?? '')}</button><button data-del="${s.n}" title="Remove this step">Remove</button></div></div>`; }).join('');
  const famOK = (m) => m.family !== 'plasma' || true;
  $('partDetail').innerHTML = `<div class="card"><h4>${esc(p.part_number)} ${esc(p.name)} <span class="pstat ${partStatus(p)}">${partStatus(p)}</span></h4>
    <div class="row"><label>Name <input id="pdName" value="${esc(p.name)}"></label><label>Rev <input id="pdRev" value="${esc(p.revision)}" style="width:50px"></label><label>Qty <input id="pdQty" type="number" min="1" value="${p.qty}" style="width:60px"></label>
    <label>Material <select id="pdMat">${MATERIAL_NAMES.map((x) => `<option ${x === p.material ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></div>
    <span class="hint">Design: ${esc(p.design.source)}${p.design.file ? ' · ' + esc(p.design.file) : ''}${p.design.note ? ' · ' + esc(p.design.note) : ''}${p.design.dxf ? ' · DXF ' + (p.design.dxf_chains ?? '') + ' contours, ' + (p.design.dxf_size ?? '') : ''}</span></div>
    <h4 style="margin:12px 0 4px">Route</h4><div class="route">${steps || '<p class="hint">No steps yet: add the first machine below.</p>'}</div>
    <div class="row"><label>Add step on <select id="pdMach">${S.machines.filter(famOK).map((m) => `<option value="${m.id}">${esc(m.make + ' ' + m.model)}</option>`).join('')}</select></label>
      <label>Title <input id="pdStepTitle" placeholder="e.g. Rough and finish"></label><button id="pdAdd">Add step</button></div>
    <h4 style="margin:12px 0 4px">History</h4><div class="plog">${p.log.slice().reverse().map((l) => `${esc(l.ts.replace('T', ' ').slice(0, 19))}  ${esc(l.text)}`).join('<br>')}</div>`;
  const upd = () => { p.name = $('pdName').value; p.revision = $('pdRev').value; p.qty = Math.max(1, Math.round(+$('pdQty').value)); p.material = $('pdMat').value; saveParts(); renderParts(); };
  for (const k of ['pdName', 'pdRev', 'pdQty', 'pdMat']) $(k).onchange = upd;
  $('pdAdd').onclick = () => { const m = S.byId[$('pdMach').value]; addStep(p, m, stepJobFor(p, m), $('pdStepTitle').value || undefined); saveParts(); renderParts(); };
  for (const b of $('partDetail').querySelectorAll('[data-open]')) b.onclick = () => openStep(p.part_number, +b.dataset.open);
  for (const b of $('partDetail').querySelectorAll('[data-del]')) b.onclick = () => { const n = +b.dataset.del; p.steps = p.steps.filter((x) => x.n !== n); p.steps.forEach((x, i) => { x.n = i + 1; }); p.log.push({ ts: new Date().toISOString(), text: `Step ${n} removed` }); saveParts(); renderParts(); };
}
// a starting CAM job for a new step: the part's DXF contour if it has one, else the machine's example job
function stepJobFor(p, m) {
  const j = demoJob(m); j.title = `${p.part_number} ${p.name}`; j.material = m.family === 'plasma' ? 'Mild steel 1018/A36' : p.material;
  if (p.design.dxf) {
    const fz = m.family === 'plasma' ? { id: 'pdxf', params: { dxf: p.design.dxf, thickness: 6 } } : m.family === 'lathe' ? null : { id: 'dxfprofile', params: { dxf: p.design.dxf, dx0: -(p.design.dxf_w ?? 0) / 2, dy0: -(p.design.dxf_h ?? 0) / 2, z_bottom: -6, tool: 2 } };
    if (fz) j.ops = [fz];
  }
  return j;
}
async function openStep(pn, n) {
  const p = partBy(pn); const s = p.steps.find((x) => x.n === n); const id = s.machine_id;
  const c = S.ctl[id]; if (['RUN', 'HOLD'].includes(c.mode)) { alertIn(id, 'BUSY', 'That machine is running: wait for it to finish, then open the step'); return; }
  S.jobs[id] = JSON.parse(JSON.stringify(s.job)); saveJob(id); S.active[id] = { pn, n };
  await selectMachine(id); generateJob();
}
function alertIn(id, code, msg) { S.ctl[id].alarm(code, msg, undefined, 'warning'); renderAlarms(); }
// the operator edits a step's job on the machine: keep the step's copy in step
function syncStepJob(id) { const a = activeOn(id); if (a) { a.step.job = JSON.parse(JSON.stringify(S.jobs[id])); saveParts(); } }
function trackRuns(id) {
  const c = S.ctl[id]; let wasRun = false;
  c.on((kind, data) => {
    const a = activeOn(id); if (!a) return;
    const loadedIsStep = c.job && !c.job.mdi && a.step.program && sha256(c.job.src) === a.step.program.sha256;
    if (kind === 'state') {
      if (c.mode === 'RUN' && !wasRun && loadedIsStep && a.step.status !== 'RUNNING') { startRun(a.part, a.step, { job_id: c.job.id, program: a.step.program }); saveParts(); }
      wasRun = c.mode === 'RUN' || c.mode === 'HOLD';
      if (c.mode === 'IDLE' && a.step.status === 'RUNNING' && !c.planned && c._endedOk !== true) { /* stop without program end */ endRun(a.part, a.step, { ok: false, note: 'stopped by the operator' }); saveParts(); }
      c._endedOk = false;
    }
    if (kind === 'event' && data?.code === 'PROGRAM_END' && a.step.status === 'RUNNING') { c._endedOk = true; endRun(a.part, a.step, { ok: true, cycle_s: c.job.summary.cycle_time_s }); saveParts(); }
    if (kind === 'event' && (data?.severity === 'alarm' || data?.severity === 'estop') && a.step.status === 'RUNNING') { endRun(a.part, a.step, { ok: false, alarms: [data.code], note: data.message }); saveParts(); }
    if (S.view === 'parts') renderParts();
  });
}
function wireParts() {
  $('partNew').onclick = () => { const p = newPart({ name: 'New part' }); S.parts.unshift(p); S.selPart = p.part_number; saveParts(); renderParts(); };
  $('partsReset').onclick = () => { S.parts = demoParts(S.byId); S.active = {}; saveParts(); renderParts(); };
  $('partsExport').onclick = () => download('nero-parts.json', JSON.stringify({ parts: S.parts, runs: jobRecords(S.parts) }, null, 1), 'application/json');
}


// ---------------------------------------------------------------- designs: open a design file -> machine, setups, programs
// A design is kept with its part (text in local storage) so every step's job can be rebuilt and checked against it.
S.designs = {}; // pn -> opened design
const designKey = (pn) => `nml.design.${pn}`;
function storeDesign(pn, name, text) { try { localStorage.setItem(designKey(pn), JSON.stringify({ name, text })); return true; } catch { return false; } }
function designOf(pn, thickness) {
  const p = partBy(pn); const t = thickness ?? p?.design?.thickness ?? 6;
  const k = `${pn}|${t}`; if (S.designs[k]) return S.designs[k];
  let raw = S.designText?.[pn]; if (!raw) { try { raw = JSON.parse(localStorage.getItem(designKey(pn)) ?? 'null'); } catch { raw = null; } }
  if (!raw) return null;
  return (S.designs[k] = openDesign(raw.name, raw.text, { thickness: t }));
}
// features of the part in a job's own frame (setup A, B, sheet or lathe)
function jobFeatures(j) {
  const ref = j.design; if (!ref) return null; const D = designOf(ref.pn, ref.thickness); if (!D) return null;
  const d = D.analyse(ref.frame === 'lathe' ? {} : { prefer: 'mill', spin: ref.spin ?? 0, thickness: ref.thickness });
  return ref.frame === 'B' ? d.analyseB() : d;
}
const DD = { D: null, mat: null, mid: null, qty: 1, thick: 6, name: '' };
function showDesignDlg(show = true) { $('designDlg').hidden = !show; if (show && !DD.D) $('dBody').innerHTML = '<p class="hint">Choose a design file, or an example. The part is read as a solid: its size, holes, pockets, floors and turned diameters become machining features; the machine that fits is suggested and the setups and programs are made for you.</p>'; }
async function loadDesignText(name, text) {
  $('dMsg').textContent = `Reading ${name}...`; await new Promise((r) => setTimeout(r, 20));
  try { DD.D = openDesign(name, text, { thickness: DD.thick }); DD.text = text; DD.file = name; DD.name = DD.D.name; DD.mid = null; $('dMsg').textContent = ''; renderDesignDlg(); }
  catch (e) { DD.D = null; $('dMsg').textContent = ''; $('dBody').innerHTML = `<p class="bad">This design could not be read: ${esc(e.message)}</p>`; }
}
function thumbSvg(d) {
  if (d.frame === 'lathe') {
    const L = d.L, R = d.maxD / 2; const pts = []; for (const sg of d.od) pts.push([sg.z0, sg.r0], [sg.z1, sg.r1]);
    pts.sort((a, b) => b[0] - a[0]); const path = (sgn) => pts.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(2)},${(-sgn * q[1]).toFixed(2)}`).join(' ');
    const pad = Math.max(L, 2 * R) * 0.06;
    return `<svg viewBox="${-L - pad} ${-R - pad} ${L + 2 * pad} ${2 * R + 2 * pad}"><path d="${path(1)} ${pts.slice().reverse().map((q) => `L${q[0].toFixed(2)},${q[1].toFixed(2)}`).join(' ')} Z" fill="#2b3a4a" stroke="#8ab4d8" stroke-width="${(L / 300).toFixed(3)}"/><line x1="${-L - pad}" y1="0" x2="${pad}" y2="0" stroke="#f07a1a" stroke-dasharray="${L / 60} ${L / 90}" stroke-width="${(L / 500).toFixed(3)}"/></svg>`;
  }
  const w = d.size[0], h = d.size[1]; const pad = Math.max(w, h) * 0.05; const sw = Math.max(w, h) / 320;
  const seg = (els) => els.map((e, i) => (i ? '' : `M${e.a[0].toFixed(2)},${(-e.a[1]).toFixed(2)} `) + (e.type === 'line' ? `L${e.b[0].toFixed(2)},${(-e.b[1]).toFixed(2)}` : `A${e.r.toFixed(2)},${e.r.toFixed(2)} 0 ${Math.abs(sweepOf(e)) > Math.PI ? 1 : 0} ${e.cw ? 1 : 0} ${e.b[0].toFixed(2)},${(-e.b[1]).toFixed(2)}`)).join(' ') + ' Z';
  const shade = ['#2b3a4a', '#33485c', '#3b566e', '#446480', '#4c7292'];
  const bands = d.bands.slice().reverse();
  const layers = bands.map((b, i) => `<path d="${b.loops.map((l) => seg(l.els)).join(' ')}" fill="${shade[Math.min(i, shade.length - 1)]}" fill-rule="evenodd" stroke="#8ab4d8" stroke-width="${sw.toFixed(3)}"/>`).join('');
  const holes = d.holes.map((q) => `<circle cx="${q.x}" cy="${-q.y}" r="${q.d / 2}" fill="none" stroke="#f07a1a" stroke-width="${sw.toFixed(3)}"/>`).join('');
  return `<svg viewBox="${-w / 2 - pad} ${-h / 2 - pad} ${w + 2 * pad} ${h + 2 * pad}">${layers}${holes}</svg>`;
}
function sweepOf(e) { let a0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]), a1 = Math.atan2(e.b[1] - e.c[1], e.b[0] - e.c[0]); let sw = a1 - a0; if (e.cw) { while (sw >= 0) sw -= 2 * Math.PI; } else { while (sw <= 0) sw += 2 * Math.PI; } return sw; }
function dlgDesign() { return DD.D.analyse(DD.D.solid ? {} : { thickness: DD.thick }); }
function renderDesignDlg() {
  const D = DD.D; if (!D) return; const d = dlgDesign();
  const mats = MATERIAL_NAMES; if (!DD.mat) DD.mat = d.cls.kind === 'sheet' && !D.solid ? 'Mild steel 1018/A36' : 'Aluminium 6061-T6';
  const sug = suggestMachines(d, S.machines, DD.mat); if (!DD.mid || !sug.find((x) => x.id === DD.mid && x.ok)) DD.mid = sug.find((x) => x.ok)?.id ?? null;
  const kindTxt = { prismatic: 'machined part (2.5D)', sheet: 'flat part (through cut)', turned: 'turned part' }[d.cls.kind] ?? d.cls.kind;
  const facts = d.frame === 'lathe'
    ? [['Kind', kindTxt], ['Size', `Ø${d.maxD.toFixed(2)} x ${d.L.toFixed(2)} mm`], ['Diameters', [...new Set(d.od.filter((x) => x.kind === 'cylinder').map((x) => 'Ø' + (2 * x.r0).toFixed(2)))].join(', ') || '-'], ['Bores', d.id.length ? d.id.map((x) => 'Ø' + (2 * Math.min(x.r0, x.r1)).toFixed(2)).join(', ') : 'none']]
    : [['Kind', kindTxt], ['Size', `${d.size.map((v) => v.toFixed(2)).join(' x ')} mm`], ['Holes', d.holes.length ? `${d.holes.length} (${[...new Set(d.holes.map((h) => 'Ø' + h.d.toFixed(2)))].join(', ')})` : 'none'], ['Depth levels', d.levels.map((z) => z.toFixed(2)).join(', ')]];
  let plan = ''; let planErr = '';
  if (DD.mid) {
    const m = S.byId[DD.mid];
    try { const dd = analyseFor((o) => D.analyse({ ...o, thickness: DD.thick }), m, DD.mat); const r = designToJobs(dd.cls.kind === 'turned' ? d : dd, m, S.ctl[m.id].tools, { material: DD.mat, name: DD.name });
      DD.plan = { r, d: dd.cls.kind === 'turned' ? d : dd, m };
      plan = r.jobs.map((j, i) => `<div class="stp"><b>Step ${i + 1}: ${esc(j.title)}</b><br><span class="hint">${esc(j.note ?? '')}</span><ol>${j.ops.map((o) => `<li>${esc(o.label)}</li>`).join('')}</ol></div>`).join('') + (r.notes.length ? `<ul class="dnotes">${r.notes.map((n) => `<li>${esc(n)}</li>`).join('')}</ul>` : '');
    } catch (e) { DD.plan = null; planErr = e.message; }
  } else DD.plan = null;
  $('dBody').innerHTML = `<div class="dgrid"><div><div class="dthumb">${thumbSvg(d)}</div><p class="hint">${esc(D.source)} · ${esc(D.file)}${d.frame === 'lathe' ? ' · half section, free end at the right' : ' · seen from the top, darker = lower'}</p>
      <div class="dfacts">${facts.map(([k, v]) => `<b>${k}</b><span>${esc(v)}</span>`).join('')}</div>${d.notes.length ? `<ul class="dnotes">${d.notes.map((n) => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}</div>
    <div class="dplan">
      <div class="row"><label>Part name <input id="dName" value="${esc(DD.name)}"></label><label>Qty <input id="dQty" type="number" min="1" value="${DD.qty}" style="width:60px"></label>
        <label>Material <select id="dMat">${mats.map((x) => `<option ${x === DD.mat ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label>${D.solid ? '' : `<label>Thickness <input id="dThick" type="number" min="0.5" step="0.5" value="${DD.thick}" style="width:70px"> mm</label>`}</div>
      <b>Make it on</b><div class="mlist">${sug.map((x) => `<label class="${x.ok ? '' : 'no'} ${x.id === DD.mid ? 'on' : ''}"><input type="radio" name="dm" value="${x.id}" ${x.ok ? '' : 'disabled'} ${x.id === DD.mid ? 'checked' : ''}><span>${esc(S.byId[x.id].make + ' ' + x.model)}<small>${esc(x.why)}</small></span></label>`).join('')}</div>
      ${DD.mid ? `<b>Plan</b>${plan}` : '<p class="bad">None of the shop machines can make this part as it is.</p>'}${planErr ? `<p class="bad">${esc(planErr)}</p>` : ''}
      <div class="row"><button id="dMake" class="go" ${DD.plan ? '' : 'disabled'}>Make the part: add it with its route and load step 1</button></div>
    </div></div>`;
  $('dName').onchange = (e) => { DD.name = e.target.value; renderDesignDlg(); };
  $('dQty').onchange = (e) => { DD.qty = Math.max(1, Math.round(+e.target.value)); };
  $('dMat').onchange = (e) => { DD.mat = e.target.value; renderDesignDlg(); };
  if ($('dThick')) $('dThick').onchange = (e) => { DD.thick = Math.max(0.5, +e.target.value); DD.D = openDesign(DD.file, DD.text, { thickness: DD.thick }); renderDesignDlg(); };
  for (const r of $('dBody').querySelectorAll('input[name=dm]')) r.onchange = () => { DD.mid = r.value; renderDesignDlg(); };
  $('dMake').onclick = makePartFromDesign;
}
async function makePartFromDesign() {
  const { r, d, m } = DD.plan; const D = DD.D;
  const p = newPart({ name: DD.name, material: DD.mat, qty: DD.qty, design: { source: `${D.source}, NERO Design Studios`, file: D.file, kind: d.cls.kind, thickness: D.solid ? null : DD.thick, size: d.frame === 'lathe' ? `Ø${d.maxD.toFixed(2)} x ${d.L.toFixed(2)} mm` : `${d.size.map((v) => v.toFixed(2)).join(' x ')} mm`, note: r.notes.join('; ') } });
  (S.designText ??= {})[p.part_number] = { name: D.file, text: DD.text };
  if (!storeDesign(p.part_number, D.file, DD.text)) p.log.push({ ts: new Date().toISOString(), text: 'Design kept for this session only (browser storage is full)' });
  for (const j of r.jobs) { j.design = { pn: p.part_number, frame: j.frame, spin: d.spin ?? 0, thickness: D.solid ? null : DD.thick }; j.title = `${p.part_number} ${j.title}`; addStep(p, m, j, j.title.replace(`${p.part_number} `, '')); }
  p.log.push({ ts: new Date().toISOString(), text: `Design ${D.file} opened: ${d.cls.kind}, ${r.jobs.length} step(s) on the ${m.model}` });
  S.parts.unshift(p); S.selPart = p.part_number; saveParts(); showDesignDlg(false); DD.D = null;
  await openStep(p.part_number, 1);
}
// the finished part drawn inside the stock (translucent), at the job's work zero
function drawGhost(id) {
  const sc = S.scenes[id]; const c = S.ctl[id]; const m = S.byId[id]; if (!sc) return;
  disposeObj(sc.ghost); sc.ghost = null;
  const j = jobOf(id); let f; try { f = jobFeatures(j); } catch { f = null; } if (!f) return;
  const w = c.wcsTable[j.wcs] ?? c.wcsTable.G54; const mat = new THREE.MeshStandardMaterial({ color: 0x4fb3ff, transparent: true, opacity: 0.35, depthWrite: false, side: THREE.DoubleSide, metalness: 0.1, roughness: 0.6 });
  let mesh;
  if (f.frame === 'lathe') {
    const rig = sc.rig; const ox = rig.groups.find((g) => g.name === 'carriage').origin_x; const cz = rig.groups.find((g) => g.name === 'spindle').centre[2];
    const prof = []; const od = f.od.slice().sort((a, b) => b.z0 - a.z0);
    prof.push(new THREE.Vector2(0.00001, (ox + w.Z) / 1000)); for (const sg of od) { prof.push(new THREE.Vector2(sg.r0 / 1000, (ox + w.Z + sg.z0) / 1000), new THREE.Vector2(sg.r1 / 1000, (ox + w.Z + sg.z1) / 1000)); }
    prof.push(new THREE.Vector2(0.00001, (ox + w.Z - f.L) / 1000)); prof.sort((a, b) => b.y - a.y);
    const g = new THREE.LatheGeometry(prof, 64); g.rotateZ(-Math.PI / 2); g.translate(0, cz / 1000, 0); mesh = new THREE.Mesh(g, mat); sc.root.add(mesh);
  } else {
    const pos = []; for (const t of f.tris) for (const tr of t.tris) for (const q of tr) { const v = cv(...tipWorld(m, sc.rig, { X: w.X + q[0], Y: w.Y + q[1], Z: w.Z + q[2] }, 0)); pos.push(v.x, v.y, v.z); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals(); mesh = new THREE.Mesh(g, mat); partParent(id).add(mesh);
  }
  mesh.renderOrder = 2; mesh.visible = $('showghost').checked; mesh.name = 'design'; sc.ghost = mesh;
}
// check the loaded program against the design: never cuts into the part, and leaves no stock behind
function designCheck(id) {
  const j = jobOf(id); const c = S.ctl[id]; const m = S.byId[id]; if (!j.design || !c.job?.result) return '';
  let f; try { f = jobFeatures(j); } catch (e) { return `<p class="warn">Design check skipped: ${esc(e.message)}</p>`; }
  if (!f) return '<p class="warn">Design check skipped: the design file is not stored in this browser.</p>';
  if (m.family !== 'mill' && m.family !== 'router') return `<p class="hint">Made from the design ${esc(partBy(j.design.pn)?.design?.file ?? '')} (${esc(f.frame === 'lathe' ? 'turned profile' : 'flat contours')}).</p>`;
  const w = c.wcsTable[j.wcs] ?? c.wcsTable.G54; const tw = (q, t) => [q.X - w.X, q.Y - w.Y, q.Z - w.Z - (c.tools[t]?.length ?? 0)]; const rad = (t) => (c.tools[t]?.diameter ?? 0) / 2;
  const chk = checkAgainstPart(c.job.result.moves, f.bands, tw, rad);
  const lo = j.floor !== undefined ? leftover(c.job.result.moves, f.bands, j.stock, tw, rad, { floor: j.floor }) : null;
  return `<p class="chk ${chk.ok ? 'ok' : 'bad'}"><b>Checked against the design:</b> ${chk.ok ? `no move enters the finished part (${chk.samples.toLocaleString()} tool positions)` : `${chk.hits.length}${chk.hits.length > 20 ? '+' : ''} tool position(s) cut into the part, first at line ${chk.hits[0].line} (T${chk.hits[0].tool}, ${chk.hits[0].by} mm deep)`}.</p>` +
    (lo ? `<p class="chk ${lo.ok ? 'ok' : 'warn'}">${lo.ok ? 'No stock left on the part in this setup (walls finished to size, inside corners keep the tool radius).' : `Stock left on ${(100 * lo.bad / lo.cells).toFixed(1)} % of the area (up to ${lo.worst} mm, near X${lo.at?.[0]} Y${lo.at?.[1]}): a feature the tool cannot reach from this side.`}</p>` : '');
}
async function openDesignFromUrl(url) {
  try { const r = await fetch(url); if (!r.ok) throw new Error(`HTTP ${r.status}`); const text = await r.text(); showDesignDlg(true); await loadDesignText(decodeURIComponent(url.split('/').pop().split('?')[0]), text); }
  catch (e) { showDesignDlg(true); $('dBody').innerHTML = `<p class="bad">The design ${esc(url)} could not be loaded (${esc(e.message)}).</p>`; }
}
function wireDesigns() {
  const open = () => { showDesignDlg(true); if (DD.D) renderDesignDlg(); };
  $('openDesign').onclick = open; $('partDesign').onclick = open;
  $('dClose').onclick = () => showDesignDlg(false);
  $('designDlg').onclick = (e) => { if (e.target === $('designDlg')) showDesignDlg(false); };
  $('dFile').onchange = async (e) => { const f = e.target.files[0]; if (!f) return; e.target.value = ''; await loadDesignText(f.name, await f.text()); };
  $('dExample').innerHTML = '<option value="">Example designs</option>' + (S.designIndex?.designs ?? []).map((x) => `<option value="${esc(x.file)}">${esc(x.name)} - ${esc(x.note)}</option>`).join('');
  $('dExample').onchange = async (e) => { const f = e.target.value; e.target.value = ''; if (!f) return; const x = S.designIndex.designs.find((q) => q.file === f); try { const t = await getText(`./designs/${f}`); await loadDesignText(f, t); if (x) { DD.name = x.name; renderDesignDlg(); } } catch (err) { $('dBody').innerHTML = `<p class="bad">${esc(err.message)}</p>`; } };
  $('showghost').onchange = () => { const g = S.scenes[S.cur]?.ghost; if (g) g.visible = $('showghost').checked; };
}

// ---------------------------------------------------------------- wiring
function download(name, text, type = 'text/plain') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
function loadProgram() {
  const id = S.cur; const c = S.ctl[id]; const src = currentSrc();
  if (!c.homed) { c.alarm('NOT_HOMED', 'Home the machine before loading a program', undefined, 'warning'); renderAlarms(); return; }
  if ($('editMode').checked) { S.prog[id] = { ...(S.prog[id] ?? {}), text: src, kind: S.prog[id]?.kind ?? 'file', name: S.prog[id]?.name ?? 'edited program' }; }
  const entry = S.index.programs.find((p) => p.file === S.prog[id]?.key);
  if (S.prog[id]?.stock) c.setStock(S.prog[id].stock); else if (entry?.stock) c.setStock({ min: entry.stock.min, max: entry.stock.max }); else c.setStock(null);
  if (S.checks[id]) S.checks[id].part = false;
  c.load(src, { name: S.prog[id]?.name ?? 'program' }); buildStock(id); renderListing(); renderVerify(); drawToolpath(id); renderAlarms(); renderTimeline(); renderStatus();
}
function wire() {
  $('estop').onclick = () => S.ctl[S.cur].estop();
  $('reset').onclick = () => { S.ctl[S.cur].reset(); };
  $('home').onclick = () => S.ctl[S.cur].homeAll();
  $('start').onclick = () => { S.readyOpen = false; const c = S.ctl[S.cur]; if (c.mode === 'IDLE' && c.job && !c.job.mdi && c.stockDef && c.t === 0) { c.resetStock(); buildStock(S.cur); } c.cycleStart(); };
  $('promptGo').onclick = () => S.ctl[S.cur].cycleStart();
  $('promptTool').onclick = () => { const p = S.ctl[S.cur].prompt; if (p?.toolchange) openTool(+p.toolchange); };
  $('power').onclick = () => { const c = S.ctl[S.cur]; if (c.power) { if (['RUN', 'HOLD'].includes(c.mode) && !confirm('Switch the machine off while a program is running?')) return; c.powerOff(); } else c.powerOn(); renderReady(); };
  $('ready').onclick = (e) => { const b = e.target.closest('[data-a]'); if (b) return readyAction(b.dataset.a); if (e.target.closest('[data-t]')) { S.readyOpen = !S.readyOpen; renderReady(); } };
  $('ready').onchange = (e) => { const k = e.target.dataset?.k; if (k) { S.checks[S.cur][k] = e.target.checked; renderReady(); } };
  $('hold').onclick = () => S.ctl[S.cur].feedHold();
  $('stop').onclick = () => S.ctl[S.cur].stop();
  $('fwd').onclick = () => S.ctl[S.cur].spindleManual('CW', +$('rpm').value);
  $('rev').onclick = () => S.ctl[S.cur].spindleManual('CCW', +$('rpm').value);
  $('sstop').onclick = () => S.ctl[S.cur].spindleManual('OFF', 0);
  $('sblock').onchange = (e) => { S.ctl[S.cur].singleBlock = e.target.checked; };
  $('m01').onchange = (e) => { S.ctl[S.cur].m01Break = e.target.checked; };
  $('bdel').onchange = (e) => { S.ctl[S.cur].blockDelete = e.target.checked; };
  $('units').onchange = (e) => { S.units = e.target.value; for (const id in S.ctl) S.ctl[id].units = S.units; buildJog(); renderSetup(); };
  $('g30').onclick = () => S.ctl[S.cur].goG30();
  $('g30set').onclick = () => { const c = S.ctl[S.cur]; if (c.mdi('G30.1')) setTimeout(() => persistTables(S.cur), 300); };
  $('so').oninput = (e) => { S.ctl[S.cur].spindleOverride = e.target.value / 100; $('sov').textContent = e.target.value + ' %'; };
  $('mv').oninput = (e) => { S.ctl[S.cur].maxVel = e.target.value / 100; $('mvv').textContent = e.target.value + ' %'; };
  $('fo').oninput = (e) => { S.ctl[S.cur].feedOverride = e.target.value / 100; $('fov').textContent = e.target.value + ' %'; };
  $('ss').oninput = (e) => { S.simSpeed = [1, 2, 5, 10, 25, 50, 100][e.target.value]; $('simspd').textContent = S.simSpeed + 'x'; };
  // job
  $('material').innerHTML = MATERIAL_NAMES.map((n) => `<option>${n}</option>`).join('');
  $('jobTitle').onchange = (e) => { jobOf(S.cur).title = e.target.value; saveJob(S.cur); };
  $('material').onchange = (e) => { jobOf(S.cur).material = e.target.value; saveJob(S.cur); renderStockCard(); renderOps(); if (S.scenes[S.cur]) buildStock(S.cur); };
  $('jobWcs').onchange = (e) => { jobOf(S.cur).wcs = e.target.value; saveJob(S.cur); renderJob(); };
  $('jobFluid').onchange = (e) => { const j = jobOf(S.cur); const v = e.target.value; j.fluids = v === 'auto' ? 'auto' : undefined; j.coolant = v === 'on'; saveJob(S.cur); };
  $('addOpBtn').onclick = () => { const j = jobOf(S.cur); const id = $('addOp').value; j.ops.push({ id, params: {}, open: true }); saveJob(S.cur); renderOps(); };
  $('genBtn').onclick = generateJob;
  $('jobSave').onclick = () => { const j = jobOf(S.cur); download(`${j.title.replace(/\W+/g, '_')}.nmljob.json`, JSON.stringify({ format: 'nero-machine-logic-job/1', machine: S.cur, ...j }, null, 1), 'application/json'); };
  $('jobOpen').onclick = () => $('jobFile').click();
  $('jobFile').onchange = async (e) => { const f = e.target.files[0]; if (!f) return; try { const j = JSON.parse(await f.text()); delete j.format; delete j.machine; S.jobs[S.cur] = j; saveJob(S.cur); renderJob(); } catch (err) { $('camOut').innerHTML = `<p class="bad">Not a job file: ${esc(err.message)}</p>`; } e.target.value = ''; };
  // program
  $('progsel').onchange = async () => {
    const v = $('progsel').value; const id = S.cur;
    if (v !== 'job' && v !== 'file') { const p = S.index.programs.find((x) => x.file === v); S.prog[id] = { key: v, name: p.name, text: S.progs[v], kind: 'demo' }; }
    S.ctl[id].job = null; renderListing(); renderVerify(); drawToolpath(id); renderTimeline(); $('progName').textContent = S.prog[id]?.name ?? '';
  };
  $('load').onclick = loadProgram;
  $('editMode').onchange = (e) => { $('src').hidden = !e.target.checked; $('listing').hidden = e.target.checked; if (!e.target.checked) { S.prog[S.cur] = { ...(S.prog[S.cur] ?? { kind: 'file', name: 'edited program' }), text: $('src').value }; renderListing(); } };
  $('openNgc').onclick = () => $('ngcFile').click();
  $('ngcFile').onchange = async (e) => { const f = e.target.files[0]; if (!f) return; S.prog[S.cur] = { name: f.name, text: await f.text(), kind: 'file' }; S.ctl[S.cur].job = null; fillProgSel(); renderListing(); renderVerify(); drawToolpath(S.cur); e.target.value = ''; $('progName').textContent = f.name; };
  $('saveNgc').onclick = () => { const p = S.prog[S.cur]; if (p) download((p.name ?? 'program').replace(/\W+/g, '_').replace(/_ngc$/, '') + '.ngc', currentSrc()); };
  // setup
  $('wcsShow').onchange = renderSetup;
  $('extAdd').onclick = () => { const p = Math.max(10, Math.min(500, Math.round(+$('extP').value))); S.ctl[S.cur].mdi(`G54.1 P${p}`); $('wcsShow').value = 'ext'; };
  $('addTool').onclick = () => { const c = S.ctl[S.cur]; const n = Math.max(0, ...Object.keys(c.tools).map(Number).filter((x) => x < 99)) + 1; c.setTool(n, S.byId[S.cur].family === 'lathe' ? { x: 0, z: 0, kind: 'od', description: 'new tool' } : { length: 100, diameter: 6, kind: 'flat', description: 'new tool' }); persistTables(S.cur); renderSetup(); };
  $('ets').onclick = () => { const c = S.ctl[S.cur]; if (c.tool === 0) { c.alarm('NO_TOOL', 'Load a tool first (Load in the tool table)', undefined, 'warning'); return; } c.mdi('G37'); };
  $('toolsExport').onclick = () => download(`${S.cur}-tools.json`, JSON.stringify(S.ctl[S.cur].tools, null, 1), 'application/json');
  $('toolsImport').onclick = () => $('toolsFile').click();
  $('toolsFile').onchange = async (e) => { const f = e.target.files[0]; if (!f) return; try { const t = JSON.parse(await f.text()); S.ctl[S.cur].tools = t; persistTables(S.cur); renderSetup(); } catch (err) { S.ctl[S.cur].alarm('IMPORT', 'Tool file not readable: ' + err.message, undefined, 'warning'); } e.target.value = ''; };
  // MDI
  const runMdi = () => { const v = $('mdi').value.trim(); if (!v) return; S.mdiHist.unshift(v); S.mdiIdx = -1; S.ctl[S.cur].mdi(v.replace(/;\s*/g, '\n')); $('mdi').value = ''; $('mdiHist').innerHTML = S.mdiHist.slice(0, 30).map(esc).join('<br>'); renderAlarms(); };
  $('mdigo').onclick = runMdi;
  $('mdi').onkeydown = (e) => { if (e.key === 'Enter') runMdi(); if (e.key === 'ArrowUp') { S.mdiIdx = Math.min(S.mdiHist.length - 1, S.mdiIdx + 1); $('mdi').value = S.mdiHist[S.mdiIdx] ?? ''; } if (e.key === 'ArrowDown') { S.mdiIdx = Math.max(-1, S.mdiIdx - 1); $('mdi').value = S.mdiHist[S.mdiIdx] ?? ''; } };
  // recovery
  $('rfCur').onclick = () => { const c = S.ctl[S.cur]; $('rfLine').value = c.lastAlarmLine ?? c.curLine ?? 1; };
  $('rfGo').onclick = () => { const c = S.ctl[S.cur]; if (!c.runFrom(Math.max(1, Math.round(+$('rfLine').value)))) c.alarm('RUN_FROM', 'Run from line needs a loaded program, a homed machine and the machine idle', undefined, 'warning'); renderAlarms(); };
  // link exports
  $('iniExport').onclick = () => download(`nero-${S.cur}.ini`, linuxcncIni(S.byId[S.cur], S.functions.machines?.[S.cur] ?? {}, S.ctl[S.cur].calibration));
  $('halExport').onclick = () => download(`nero-${S.cur}-io-plan.csv`, 'signal,direction,purpose,hardware\n' + halPlan(S.byId[S.cur], S.functions.machines?.[S.cur] ?? {}).map((r) => [r.sig, r.dir, r.purpose, r.hw].map((v) => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n'), 'text/csv');
  wireParts();
  // tests
  $('runtests').onclick = async () => {
    $('testres').innerHTML = '<p class="hint">Running (the design checks take a little while)...</p>'; await new Promise((res) => setTimeout(res, 30));
    const designs = {}; for (const d of S.designIndex?.designs ?? []) { try { designs[d.file] = await getText(`./designs/${d.file}`); } catch { /* missing example: skipped */ } }
    const r = runSuite(S.machines, S.progs, { ...S.index, designs: S.designIndex?.designs ?? [] }, S.functions, designs);
    $('testres').innerHTML = `<p><b class="${r.failed ? 'bad' : 'ok'}">${r.passed} of ${r.tests.length} passed</b></p><table>${r.tests.map((t) => `<tr><td class="${t.result === 'pass' ? 'ok' : 'bad'}">${t.result.toUpperCase()}</td><td><b>${esc(t.name)}</b><br><span class="hint">${esc(t.detail ?? '')}</span></td></tr>`).join('')}</table>`;
  };
  for (const b of document.querySelectorAll('#ptabs button')) b.onclick = () => {
    for (const x of document.querySelectorAll('#ptabs button')) x.classList.toggle('on', x === b);
    for (const p of document.querySelectorAll('.pane')) p.hidden = p.id !== 'p-' + b.dataset.p;
    if (b.dataset.p === 'status') { renderStatus(); renderAlarms(); }
    if (b.dataset.p === 'setup') renderSetup();
  };
  for (const b of document.querySelectorAll('#viewbtns button')) b.onclick = () => frame(b.dataset.v);
  $('showpath').onchange = (e) => { const sc = S.scenes[S.cur]; if (sc?.path) sc.path.visible = e.target.checked; };
  $('showstock').onchange = (e) => { const sc = S.scenes[S.cur]; if (sc?.stockMesh) sc.stockMesh.visible = e.target.checked; };
  $('showshell').onchange = (e) => { const sc = S.scenes[S.cur]; if (!sc) return; for (const [n, g] of Object.entries(sc.groups)) if (/enclosure|frame/.test(n)) g.holder.visible = e.target.checked || n === 'frame' && S.byId[S.cur].family !== 'mill'; };
  $('hwbtn').onclick = () => { const c = S.ctl[S.cur]; c.alarm('LINK', 'The real-machine link connects this console to the LinuxCNC real-time core on the machine PC. It is enabled per machine once the machine PC is set up (docs/hardware-link.md); until then the console drives the twin.', undefined, 'info'); renderAlarms(); for (const x of document.querySelectorAll('#ptabs button')) if (x.dataset.p === 'status') x.click(); };
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { S.ctl[S.cur]?.estop(); e.preventDefault(); }
    if (e.key === 'Enter' && e.ctrlKey) { $('start').click(); e.preventDefault(); }
  });
  for (const id in S.ctl) S.ctl[id].on((kind, data) => {
    if (id !== S.cur) { if (kind === 'offsets' || kind === 'tools') persistTables(id); return; }
    if (kind === 'event') renderAlarms();
    if (kind === 'offsets' || kind === 'tools') { persistTables(id); renderSetup(); renderStatus(); }
    if (kind === 'state') { renderStatus(); }
    if (kind === 'event' && data?.code === 'HOMED' && S.pending[id]) setTimeout(() => { if (S.cur === id && S.pending[id] && S.ctl[id].mode === 'IDLE') generateJob(); }, 50);
    if (kind === 'event' && data?.code === 'PROGRAM_END') { const p = $('probeRes'); const c = S.ctl[id]; if (c.params.has('_probe_cx')) p.textContent = `Last probe: centre X ${(+c.params.get('_probe_cx')).toFixed(3)} Y ${(+c.params.get('_probe_cy')).toFixed(3)}, diameter ${(+c.params.get('_probe_dia')).toFixed(3)} mm (before re-zeroing)`; }
  });
}

// ---------------------------------------------------------------- main loop
let lastT = performance.now(), uiT = 0, shopT = 0, stockT = 0;
function loop(now) {
  const dt = Math.min(0.1, (now - lastT) / 1000); lastT = now;
  const sub = Math.min(400, Math.ceil(S.simSpeed * dt / 0.01));
  for (const id in S.ctl) for (let k = 0; k < sub; k++) S.ctl[id].step(S.simSpeed * dt / sub);
  if (S.cur) { applyPose(S.cur, dt * S.simSpeed); slideStep(S.cur, dt); updateStation(S.cur, dt); const sc = S.scenes[S.cur]; if (sc?.pickBox) sc.pickBox.update(); }
  for (const id in S.ctl) { const el = $(`st-${id}`); if (el) el.className = 'st ' + S.ctl[id].mode; }
  uiT += dt; if (uiT > 0.1) { uiT = 0; renderPanel(); }
  stockT += dt; if (stockT > 0.2 && S.cur) { stockT = 0; updateStock(S.cur); }
  shopT += dt; if (S.view === 'shop' && shopT > 0.3) { shopT = 0; renderShop(); }
  controls.update(); renderer.render(scene, camera);
  requestAnimationFrame(loop);
}

// ---------------------------------------------------------------- boot
async function boot() {
  try {
    TL.stage('data', 0.1, 'machine definitions');
    const md = await getJSON('./data/machines.json'); S.machines = md.machines; for (const m of S.machines) S.byId[m.id] = m;
    S.manifest = await getJSON('./models/manifest.json');
    S.functions = await getJSON('./data/machine-functions.json');
    try { S.partText = await getJSON('./data/machine-parts.json'); } catch { S.partText = { families: {}, manuals: {} }; }
    try { const r = await fetch('./models-vendor/manifest.json', { cache: 'no-store' }); S.vendor = r.ok ? await r.json() : null; } catch { S.vendor = null; }
    if (S.vendor && $('gradeNote')) $('gradeNote').textContent = `1:1 grade: manufacturer exterior geometry for ${Object.keys(S.vendor).filter((k) => S.byId[k]).length} machine(s); internals CONCEPT until surveyed.`;
    TL.stage('data', 0.4, 'example programs');
    S.index = await getJSON('./programs/index.json');
    try { S.designIndex = await getJSON('./designs/index.json'); } catch { S.designIndex = { designs: [] }; }
    let n = 0; for (const p of S.index.programs) { S.progs[p.file] = await getText(`./programs/${p.file}`); TL.stage('data', 0.4 + 0.6 * (++n / S.index.programs.length), p.file); }
    for (const m of S.machines) {
      const fn = JSON.parse(JSON.stringify(S.functions.machines?.[m.id] ?? {})); fn.calibration = store.get(m.id, 'calib', fn.calibration ?? {});
      const c = S.ctl[m.id] = new MachineController(m, { tools: store.get(m.id, 'tools', null) ?? defaultTools(m), wcs: store.get(m.id, 'wcs', {}), functions: fn, power: false });
      c.activeWcs = store.get(m.id, 'activeWcs', 'G54'); c.g30 = store.get(m.id, 'g30', c.g30); c.serial = store.get(m.id, 'serial', 1);
    }
    try { S.parts = JSON.parse(localStorage.getItem('nml.shop.parts') ?? 'null'); } catch { S.parts = null; }
    if (!Array.isArray(S.parts)) { S.parts = demoParts(S.byId); saveParts(); }
    S.active = {}; for (const m of S.machines) trackRuns(m.id);
    buildTabs(); wire(); wireDesigns(); resize();
    const q = new URLSearchParams(location.search);
    const first = S.byId[q.get('m')] ? q.get('m') : (S.byId['tm-1100mx'] ? 'tm-1100mx' : S.machines[0].id);
    await selectMachine(first);
    if (q.get('demo')) { setTimeout(() => { const c = S.ctl[first]; readyAction('quick'); for (let k = 0; k < 4000 && c.mode === 'HOMING'; k++) c.step(0.05); generateJob(); c.cycleStart(); }, 300); }
    if (q.get('speed')) { const k = [1, 2, 5, 10, 25, 50, 100].indexOf(+q.get('speed')); if (k >= 0) { $('ss').value = k; $('ss').oninput({ target: $('ss') }); } }
    if (q.get('view') === 'shop') showShop();
    if (q.get('view') === 'parts') showParts();
    if (q.get('design')) openDesignFromUrl(q.get('design'));
    requestAnimationFrame(loop);
  } catch (e) { TL.onRetry = () => location.reload(); TL.fail(e.message, e.file, e.status); console.error(e); }
}
window.__nml = S; window.__nmlDbg = { showPart, partFor, stationAction, camera, controls, THREE, scene };
boot();
