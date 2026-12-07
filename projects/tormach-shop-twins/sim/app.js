// Shop Twins - the five Tormach machines as digital twins driven by the NERO ShopCtl controller.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { MachineController, fmtT } from './js/ctl/controller.js';
import { verifyProgram } from './js/ctl/gcode.js';
import { plan, summary } from './js/ctl/planner.js';
import { runScenarios } from './js/tests.js';

const TL = window.TwinLoad;
TL.stage('engine', 1, 'ready');
const $ = (id) => document.getElementById(id);
const cv = (x, y, z) => new THREE.Vector3(x / 1000, z / 1000, -y / 1000); // CAD mm (Z up) -> three m (Y up)

async function getJSON(url) {
  let r; try { r = await fetch(url); } catch (e) { throw Object.assign(new Error('Could not fetch a data file'), { file: url }); }
  if (!r.ok) throw Object.assign(new Error('A data file is missing'), { file: url, status: r.status });
  return r.json();
}
async function getText(url) {
  const r = await fetch(url); if (!r.ok) throw Object.assign(new Error('A program file is missing'), { file: url, status: r.status });
  return r.text();
}
async function fetchBytes(url, onBytes) {
  const r = await fetch(url);
  if (!r.ok) throw Object.assign(new Error('A 3D model file is missing'), { file: url, status: r.status });
  if (!r.body) { const b = await r.arrayBuffer(); onBytes(b.byteLength); return b; }
  const rd = r.body.getReader(); const chunks = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; chunks.push(value); n += value.length; onBytes(value.length); }
  const out = new Uint8Array(n); let o = 0; for (const c of chunks) { out.set(c, o); o += c.length; }
  return out.buffer;
}

// ---------------------------------------------------------------- state
const S = { units: 'mm', machines: [], byId: {}, ctl: {}, progs: {}, index: null, schema: null, manifest: null, rigs: {}, scenes: {}, cur: null, simSpeed: 1, view: 'machine' };

// ---------------------------------------------------------------- three.js
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene(); scene.background = new THREE.Color(0x1b2027);
scene.fog = new THREE.Fog(0x1b2027, 9, 22);
const camera = new THREE.PerspectiveCamera(38, 1, 0.02, 60);
const controls = new OrbitControls(camera, canvas); controls.enableDamping = true;
scene.add(new THREE.HemisphereLight(0xdfe8f5, 0x2a2622, 1.25));
const sun = new THREE.DirectionalLight(0xffffff, 2.2); sun.position.set(3, 6, 4); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -3, right: 3, top: 3, bottom: -3, near: 0.5, far: 20 }); sun.shadow.bias = -0.0004;
scene.add(sun);
const fill = new THREE.DirectionalLight(0x9fbfff, 0.6); fill.position.set(-4, 3, -3); scene.add(fill);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ color: 0x3a3f46, roughness: 0.92 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
const grid = new THREE.GridHelper(40, 80, 0x4a525c, 0x343a42); grid.position.y = 0.001; scene.add(grid);
const loader = new GLTFLoader();

function resize() {
  const r = canvas.parentElement.getBoundingClientRect();
  renderer.setSize(r.width, r.height, false); camera.aspect = r.width / Math.max(1, r.height); camera.updateProjectionMatrix();
}
addEventListener('resize', resize);

function tuneMaterials(root) {
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true; o.receiveShadow = true;
    const m = o.material; if (!m) return;
    const c = m.color; const lum = c ? (c.r + c.g + c.b) / 3 : 0.5;
    const name = (o.name || o.parent?.name || '').toLowerCase();
    m.metalness = /ground|way|guide|steel|nose|jaw|slat|quill|centre|tool|insert|screw/.test(name) ? 0.85 : /alu|table|gantry|carriage|plate|chuck/.test(name) ? 0.6 : 0.15;
    m.roughness = /ground|way|guide|insert/.test(name) ? 0.28 : /glass|monitor/.test(name) ? 0.08 : lum < 0.05 ? 0.55 : 0.5;
    if (/water/.test(name)) { m.transparent = true; m.opacity = 0.55; m.roughness = 0.05; }
    if (/window/.test(name)) { m.transparent = true; m.opacity = 0.18; m.roughness = 0.05; m.metalness = 0.1; m.depthWrite = false; o.castShadow = false; }
    if (/monitor/.test(name)) { m.emissive = new THREE.Color(0x0f2b45); }
  });
}

async function loadMachineScene(id) {
  if (S.scenes[id]) return S.scenes[id];
  const m = S.byId[id];
  TL.show(`Loading the ${m.make} ${m.model} twin`); TL.stage('engine', 1); TL.stage('data', 1);
  const dir = S.vendor?.[id] ? 'models-vendor' : 'models'; // 1:1 manufacturer geometry when the project has it
  const rig = S.rigs[id] ?? (S.rigs[id] = await getJSON(`./${dir}/${id}/rig.json`));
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
  const sc = { root, groups, rig, path: null, trail: null };
  S.scenes[id] = sc;
  // plasma arc glow + cut trail
  if (m.family === 'plasma') {
    const glow = new THREE.PointLight(0x7fc8ff, 0, 0.6); const spark = new THREE.Mesh(new THREE.SphereGeometry(0.006, 12, 8), new THREE.MeshBasicMaterial({ color: 0xcfe9ff }));
    spark.visible = false; root.add(glow); root.add(spark); sc.arc = { glow, spark };
    sc.trailPts = []; sc.trail = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0xff8a3d }));
    root.add(sc.trail);
  }
  TL.stage('scene', 1);
  return sc;
}

// ---------------------------------------------------------------- rig mapping (machine coords -> group poses)
const mid = (a) => (a.min_mm + a.max_mm) / 2;
function tipWorld(m, rig, p, toolLen) { // CAD mm of the tool tip for machine position p
  const A = Object.fromEntries(m.axes.map((a) => [a.name, a]));
  if (m.family === 'mill') return [p.X - mid(A.X), p.Y - mid(A.Y), rig.tool_z_at_home + p.Z - A.Z.max_mm - toolLen]; // in table frame
  if (m.family === 'router') return [p.X - mid(A.X) + rig.spindle_axis[0], p.Y - mid(A.Y) + rig.spindle_axis[1], rig.tool_z_at_home + p.Z - A.Z.max_mm - toolLen];
  if (m.family === 'plasma') return [p.X - mid(A.X) + rig.torch_axis[0], p.Y - mid(A.Y) + rig.torch_axis[1], rig.slat_top_z + p.Z];
  if (m.family === 'lathe') { const c = rig.groups.find((g) => g.name === 'carriage'); const sp = rig.groups.find((g) => g.name === 'spindle'); return [c.origin_x + p.Z, p.X, sp.centre[2]]; }
}
function applyPose(id, dt) {
  const sc = S.scenes[id]; if (!sc) return;
  const m = S.byId[id]; const c = S.ctl[id]; const p = c.pos; const G = sc.groups; const rig = sc.rig;
  const A = Object.fromEntries(m.axes.map((a) => [a.name, a]));
  const set = (name, x, y, z) => { const g = G[name]; if (g) g.holder.position.copy(g.base).add(cv(x, y, z)); };
  const L = c.tools[c.tool]?.length ?? 0;
  const rpm = c.spindle?.rpm ?? 0;
  if (m.family === 'mill') {
    set('table', -(p.X - mid(A.X)), -(p.Y - mid(A.Y)), 0); set('saddle', 0, -(p.Y - mid(A.Y)), 0);
    set('head', 0, 0, p.Z - A.Z.max_mm);
    const t = G.tool; if (t) { t.holder.position.copy(cv(rig.spindle_axis[0], rig.spindle_axis[1], rig.tool_z_at_home + p.Z - A.Z.max_mm)); t.holder.scale.set(1, Math.max(L, 1) / 60, 1); t.holder.visible = c.tool > 0; t.holder.rotation.y -= rpm / 60 * 2 * Math.PI * dt * 0.15; }
  } else if (m.family === 'router') {
    const dx = p.X - mid(A.X), dy = p.Y - mid(A.Y), dz = p.Z - A.Z.max_mm;
    set('gantry', 0, dy, 0); set('carriage', dx, dy, 0); set('head', dx, dy, dz);
    const t = G.tool; if (t) { t.holder.position.copy(cv(dx + rig.spindle_axis[0], dy + rig.spindle_axis[1], rig.tool_z_at_home + dz)); t.holder.scale.set(1, Math.max(L, 1) / 30, 1); t.holder.visible = c.tool > 0; t.holder.rotation.y -= rpm / 60 * 2 * Math.PI * dt * 0.05; }
  } else if (m.family === 'plasma') {
    const dx = p.X - mid(A.X), dy = p.Y - mid(A.Y), dz = p.Z - A.Z.max_mm;
    set('gantry', 0, dy, 0); set('carriage', dx, dy, 0); set('torch', dx, dy, dz);
    const tip = tipWorld(m, rig, p, 0); const on = c.torch.on;
    sc.arc.glow.intensity = on ? 2.5 + Math.random() : 0; sc.arc.spark.visible = on;
    const v = cv(tip[0], tip[1], tip[2] - 1.5); sc.arc.glow.position.copy(v); sc.arc.spark.position.copy(v);
    if (c.torch.arc_ok && p.Z < 6 + 3) {
      const q = cv(tip[0], tip[1], rig.slat_top_z + 6.2); const last = sc.trailPts[sc.trailPts.length - 1];
      if (!last || last.distanceTo(q) > 0.0015) { sc.trailPts.push(q); sc.trail.geometry.setFromPoints(sc.trailPts); }
    }
  } else if (m.family === 'lathe') {
    const cg = rig.groups.find((g) => g.name === 'cross_slide');
    set('carriage', rig.groups.find((g) => g.name === 'carriage').origin_x + p.Z, 0, 0);
    set('cross_slide', rig.groups.find((g) => g.name === 'carriage').origin_x + p.Z, p.X - cg.tip_y, 0);
    const sp = G.spindle; if (sp) sp.holder.rotation.x += (c.spindle.dir === 'CCW' ? 1 : -1) * rpm / 60 * 2 * Math.PI * dt * 0.08;
  }
}

function drawToolpath(id) {
  const sc = S.scenes[id]; const c = S.ctl[id]; const m = S.byId[id];
  if (sc.path) { sc.path.parent.remove(sc.path); sc.path.traverse((o) => o.geometry?.dispose()); sc.path = null; }
  if (!c.job) return;
  const feed = [], rapid = [];
  for (const mv of c.job.result.moves) {
    if (mv.type === 'dwell') continue;
    const L = c.tools[mv.tool]?.length ?? 0;
    const a = tipWorld(m, sc.rig, mv.from, L), b = tipWorld(m, sc.rig, mv.to, L);
    (mv.type === 'rapid' ? rapid : feed).push(cv(...a), cv(...b));
  }
  const grp = new THREE.Group();
  const lf = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(feed), new THREE.LineBasicMaterial({ color: m.family === 'plasma' ? 0xffc04d : 0x38bdf8 }));
  const lr = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(rapid), new THREE.LineDashedMaterial({ color: 0xf07a1a, dashSize: 0.004, gapSize: 0.004, transparent: true, opacity: 0.7 }));
  lr.computeLineDistances(); grp.add(lf, lr); grp.visible = $('showpath').checked;
  const entry = S.index.programs.find((p) => p.machine === id && S.progs[p.file] === c.job.src);
  if (entry?.stock) { // stock block in work coordinates -> same frame as the toolpath
    const w = c.wcs.G54; const toM = (v) => ({ X: v[0] + (w.X ?? 0), Y: v[1] + (w.Y ?? 0), Z: v[2] + (w.Z ?? 0) });
    const a = cv(...tipWorld(m, sc.rig, toM(entry.stock.min), 0)), b = cv(...tipWorld(m, sc.rig, toM(entry.stock.max), 0));
    const size = b.clone().sub(a); const col = /MDF/.test(entry.stock.material) ? 0x9c8467 : /A36/.test(entry.stock.material) ? 0x6b7078 : 0xc9ced6;
    const box = new THREE.Mesh(new THREE.BoxGeometry(Math.abs(size.x), Math.abs(size.y), Math.abs(size.z)), new THREE.MeshStandardMaterial({ color: col, metalness: /A36|6061/.test(entry.stock.material) ? 0.55 : 0, roughness: 0.55, transparent: true, opacity: 0.82 }));
    box.position.copy(a.clone().add(b).multiplyScalar(0.5)); box.castShadow = box.receiveShadow = true; box.name = 'stock'; grp.add(box);
  }
  (m.family === 'mill' ? sc.groups.table.holder : sc.root).add(grp); sc.path = grp;
  if (sc.trail) { sc.trailPts = []; sc.trail.geometry.setFromPoints([]); }
}

// ---------------------------------------------------------------- camera
function frame(view) {
  const sc = S.scenes[S.cur]; if (!sc) return;
  const [lo, hi] = sc.rig.bbox_mm; const c = cv((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2);
  const size = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 1000;
  const m = S.byId[S.cur];
  let target = c.clone(), pos;
  if (view === 'front') pos = c.clone().add(new THREE.Vector3(0, 0.05, size * 1.55));
  else if (view === 'top') pos = c.clone().add(new THREE.Vector3(0.001, size * 1.6, 0.001));
  else if (view === 'work') {
    const r = sc.rig;
    if (m.family === 'mill') { target = cv(0, 0, r.table_top_z + 30); pos = target.clone().add(new THREE.Vector3(-0.42, 0.3, 0.62)); }
    else if (m.family === 'lathe') { const sp = r.groups.find((g) => g.name === 'spindle'); target = cv(-120, 0, sp.centre[2]); pos = target.clone().add(new THREE.Vector3(0.12, 0.3, 0.5)); }
    else { target = cv(0, -150, (r.table_top_z ?? r.slat_top_z) + 10); pos = target.clone().add(new THREE.Vector3(-0.9, 1.25, 1.35)); }
  } else pos = c.clone().add(new THREE.Vector3(-size * 0.85, size * 0.62, size * 1.1));
  camera.position.copy(pos); controls.target.copy(target); controls.update();
}

// ---------------------------------------------------------------- UI
function buildTabs() {
  const nav = $('tabs'); nav.innerHTML = '';
  for (const m of S.machines) {
    const b = document.createElement('button'); b.dataset.id = m.id; b.innerHTML = `<span class="st" id="st-${m.id}"></span>${m.model}`;
    b.onclick = () => selectMachine(m.id); nav.appendChild(b);
  }
  const b = document.createElement('button'); b.dataset.id = 'shop'; b.textContent = 'Shop floor'; b.onclick = () => showShop(); nav.appendChild(b);
}
function markTabs() { for (const b of $('tabs').children) b.classList.toggle('on', S.view === 'shop' ? b.dataset.id === 'shop' : b.dataset.id === S.cur); }

async function selectMachine(id) {
  S.view = 'machine'; $('shop').hidden = true;
  try { await loadMachineScene(id); } catch (e) { TL.onRetry = () => { delete S.scenes[id]; selectMachine(id); }; TL.fail(e.message, e.file, e.status); return; }
  for (const k in S.scenes) S.scenes[k].root.visible = k === id;
  const first = S.cur !== id; S.cur = id; markTabs();
  const m = S.byId[id];
  $('mname').textContent = `${m.make} ${m.model}`;
  // programs
  const sel = $('progsel'); sel.innerHTML = '';
  for (const p of S.index.programs.filter((p) => p.machine === id)) { const o = document.createElement('option'); o.value = p.file; o.textContent = p.name; sel.appendChild(o); }
  if (!S.ctl[id].job) $('src').value = S.progs[sel.value] ?? ''; else $('src').value = S.ctl[id].job.src;
  renderListing(); renderVerify(); renderSpec(); buildJog(); renderAlarms();
  const c = S.ctl[id]; $('sblock').checked = c.singleBlock; $('m01').checked = c.m01Break;
  $('fo').value = c.feedOverride * 100; $('fov').textContent = Math.round(c.feedOverride * 100) + ' %';
  $('so').value = c.spindleOverride * 100; $('sov').textContent = Math.round(c.spindleOverride * 100) + ' %';
  $('mv').value = c.maxVel * 100; $('mvv').textContent = Math.round(c.maxVel * 100) + ' %';
  $('spinrow').style.display = $('rpmovrow').style.display = m.family === 'plasma' ? 'none' : '';
  if (m.spindle) $('rpm').value = Math.max(m.spindle.ranges[0].min_rpm, Math.min(3000, m.spindle.ranges.at(-1).max_rpm));
  if (first) frame('iso');
  // register the largest part (by file size) for orientation checks: one GLB is compared with how it stands on screen
  { const files = (S.vendor?.[id] ?? S.manifest[id])?.files ?? {}; const gs = Object.values(S.scenes[id].groups);
    const big = gs.sort((a, b) => (files[b.def.file] ?? 0) - (files[a.def.file] ?? 0))[0]; TL.model(big ? big.holder : S.scenes[id].root, THREE); }
  TL.done();
}
function showShop() { S.view = 'shop'; $('shop').hidden = false; markTabs(); renderShop(); }
function runAllDemos() {
  for (const p of S.index.programs.filter((p) => p.demo)) {
    const c = S.ctl[p.machine]; if (c.mode === 'ESTOP' || c.mode === 'ALARM') c.reset();
    if (!c.homed) { c.homeAll(); c.step(0.01); }
    if (c.mode === 'IDLE' && c.load(S.progs[p.file], { name: p.name })) { c.cycleStart(); if (S.scenes[p.machine]) drawToolpath(p.machine); }
  }
  if (S.cur) { $('src').value = S.ctl[S.cur].job?.src ?? $('src').value; renderListing(); renderVerify(); }
}

function buildJog() {
  const m = S.byId[S.cur]; const j = $('jog'); j.innerHTML = '<label>Jog</label>';
  const step = document.createElement('select'); step.id = 'jogstep'; for (const s of [0.1, 1, 10, 50]) { const o = document.createElement('option'); o.value = s; o.textContent = `${s} mm`; if (s === 10) o.selected = true; step.appendChild(o); }
  j.appendChild(step);
  for (const a of m.axes) for (const d of [-1, 1]) {
    const b = document.createElement('button'); b.textContent = `${a.name}${d > 0 ? '+' : '-'}`;
    b.onclick = () => S.ctl[S.cur].jog(a.name, d * parseFloat(step.value)); j.appendChild(b);
  }
}

function renderListing() {
  const c = S.ctl[S.cur]; const lines = (c.job?.src ?? $('src').value).split(/\r?\n/);
  const errs = new Set((c.job?.result.errors ?? []).map((e) => e.line));
  $('listing').innerHTML = lines.map((l, i) => `<div id="ln-${i + 1}" class="${errs.has(i + 1) ? 'err' : ''}"><span class="n">${i + 1}</span>${l.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</div>`).join('');
  S.lastLine = 0;
}
function renderVerify() {
  const c = S.ctl[S.cur]; const j = c.job; const v = $('verify');
  if (!j) { v.innerHTML = '<span class="hint">Home the machine, then Load + verify. The program is checked against travel, spindle and tool limits before it can run.</span>'; return; }
  const r = j.result; const s = j.summary;
  const ext = Object.entries(r.extents).map(([a, [lo, hi]]) => `${a} ${lo.toFixed(1)}..${hi.toFixed(1)}`).join(', ');
  v.innerHTML = r.errors.length ? `<b class="bad">Will not run:</b> ${r.errors.map((e) => e.msg).join('; ')}`
    : `<b class="ok">Verified.</b> Cycle ${fmtT(s.cycle_time_s)} (cut ${fmtT(s.cut_s)}, rapid ${fmtT(s.rapid_s)}, tool changes and dwells ${fmtT(s.dwell_s)}). ${r.moves.length} moves, tools ${r.toolsUsed.join(', ') || '-'}.<br><span class="hint">Machine extents: ${ext}</span>${r.warnings.length ? `<br><span class="warn">${r.warnings.length} note(s): ${r.warnings.slice(0, 3).map((w) => w.msg).join('; ')}</span>` : ''}`;
}
function renderSpec() {
  const m = S.byId[S.cur]; const rows = [];
  const add = (k, v, assumed) => rows.push(`<tr><td>${k}</td><td class="${assumed ? 'assumed' : ''}">${v}${assumed ? ' (assumed)' : ''}</td></tr>`);
  for (const a of m.axes) add(`${a.name} travel / max speed / accel`, `${a.travel_mm} mm [${a.published.travel_in} in] / ${a.vmax_mm_min} mm/min [${a.published.max_ipm} IPM] / ${a.accel_mm_s2} mm/s²`);
  if (m.spindle) add('Spindle', `${m.spindle.taper ?? ''} ${m.spindle.power_kw ? m.spindle.power_kw + ' kW' : 'power: read nameplate'}, ${m.spindle.ranges.map((r) => `${r.name} ${r.min_rpm}-${r.max_rpm} rpm`).join(', ')}`, !m.spindle.power_kw);
  if (m.torch) add('Torch / plasma source', `${m.torch.fitted ?? 'none fitted (table only): programs run as dry runs'}, THC ${m.torch.thc}`, m.torch.assumed);
  if (m.order) add('Ordered package', m.order.package ?? m.order.note);
  if (m.enclosure?.fitted) add('Enclosure', 'fitted');
  if (m.tooling?.tool_setter?.fitted) add('Tool setter', m.tooling.tool_setter.type);
  if (m.vacuum?.fitted) add('Vacuum', m.vacuum.pump ?? 'fitted');
  if (m.dust_collection?.fitted) add('Dust collection', m.dust_collection.type);
  if (m.coolant) add('Coolant', m.coolant.flood ? (m.coolant.kit ?? 'flood') : (m.coolant.note ?? 'none'));
  if (m.work.table_mm) add('Table', `${m.work.table_mm.join(' x ')} mm${m.work.t_slots ? `, ${m.work.t_slots.count} T-slots ${m.work.t_slots.width_mm} mm` : ''}`);
  if (m.work.spindle_nose_to_table_max_mm) add('Spindle nose to table (max)', `${m.work.spindle_nose_to_table_max_mm} mm`, (m.work.assumed_fields ?? []).includes('spindle_nose_to_table_max_mm'));
  if (m.work.swing_over_bed_mm) add('Swing over bed / carriage', `${m.work.swing_over_bed_mm} / ${m.work.swing_over_carriage_mm} mm`);
  add('Tool changer', m.tooling?.changer ? `${m.tooling.changer.type}, ${m.tooling.changer.pockets} pockets` : (m.tooling?.kind ?? `manual${m.tooling?.holders ? ', ' + m.tooling.holders : ''}`), m.tooling?.assumed || m.tooling?.changer?.assumed);
  add('Power', `${m.power.phase}-phase ${m.power.volts} V${m.power.volts_tol_pct ? ' +' + m.power.volts_tol_pct + ' %' : ''}, ${m.power.breaker_a} A, ${m.power.hz.join('/')} Hz`);
  add('Weight / footprint', `${m.physical.mass_kg} kg / ${m.physical.footprint_mm.join(' x ')} mm`);
  add('3D model grade', S.rigs[S.cur]?.grade ?? '');
  $('spec').innerHTML = `<table>${rows.join('')}</table><p class="hint">Sources: ${m.sources.map((s) => `<a href="${s.url}" target="_blank" rel="noopener" style="color:#9fd2ff">${s.title}</a>`).join('; ')}</p>`;
}
function renderAlarms() {
  const c = S.ctl[S.cur];
  $('alarms').innerHTML = c.alarms.slice().reverse().map((a) => `<div class="${a.severity === 'warning' ? 'warn' : a.severity === 'info' ? '' : 'bad'}">${a.ts.slice(11, 19)} ${a.code}${a.line ? ' line ' + a.line : ''}: ${a.message}</div>`).join('') || '<span class="hint">No alarms.</span>';
}
function renderPanel() {
  const id = S.cur; if (!id) return; const c = S.ctl[id]; const st = c.state(); const m = S.byId[id];
  $('mode').textContent = st.mode.replace('_', ' '); $('mode').className = 'mode ' + st.mode;
  const u = S.units === 'in' ? 25.4 : 1, dp = S.units === 'in' ? 4 : 3;
  const rows = m.axes.map((a) => `<span class="a">${a.name}</span><span>${((st.pos_work[a.name] ?? 0) / u).toFixed(dp)}</span><span class="d">${((st.dtg[a.name] ?? 0) / u).toFixed(dp)}</span><span class="m">${(st.pos_machine[a.name] / u).toFixed(dp)}</span>`).join('');
  $('dro').innerHTML = `<span></span><span class="h">WORK G54${m.family === 'lathe' ? ' (X dia)' : ''} ${S.units}</span><span class="h">DIST TO GO</span><span class="h">MACHINE</span>` + rows;
  const sp = m.family === 'plasma'
    ? `<span>Torch <b>${st.torch.dry_run ? (st.torch.on ? 'DRY RUN (no cutter)' : 'off, no cutter fitted') : st.torch.on ? (st.torch.arc_ok ? 'ARC ON' : 'PIERCE') : 'off'}</b></span><span>Arc <b>${st.torch.arc_v} V</b> ${st.torch.thc_active ? '(THC)' : ''}</span>`
    : `<span>Spindle <b>${st.spindle.dir} ${st.spindle.rpm} rpm</b></span><span>Cmd <b>${st.spindle.rpm_cmd} rpm</b></span>`;
  $('spin').innerHTML = sp + `<span>Feed <b>${st.feed.actual_mm_min} mm/min</b></span><span>Tool <b>T${st.tool.number}</b>${st.tool.length_mm ? ` L ${st.tool.length_mm} mm` : ''}</span>` +
    (st.program ? `<span>Line <b>${st.program.line}</b></span><span>Progress <b>${Math.round(st.program.progress * 100)} %</b>, ETA ${fmtT(st.program.eta_s / c.feedOverride)}</span>` : '');
  const line = st.program?.line ?? 0;
  if (line !== S.lastLine) {
    $(`ln-${S.lastLine}`)?.classList.remove('cur'); const el = $(`ln-${line}`);
    if (el) { el.classList.add('cur'); const L = $('listing'); if (el.offsetTop < L.scrollTop || el.offsetTop > L.scrollTop + L.clientHeight - 30) L.scrollTop = el.offsetTop - 60; }
    S.lastLine = line;
  }
  $('start').disabled = !(st.mode === 'HOLD' || (st.mode === 'IDLE' && c.job && !c.job.result.errors.length));
  $('hud').textContent = `${m.make} ${m.model}  -  twin (SIM)\n${st.mode}${c.job ? `  -  ${c.job.name}  -  ${fmtT(c.job.summary.cycle_time_s)} cycle` : ''}`;
}
function renderShop() {
  $('cards').innerHTML = S.machines.map((m) => {
    const st = S.ctl[m.id].state(); const p = st.program?.progress ?? 0;
    const act = st.torch ? `torch ${st.torch.on ? (st.torch.dry_run ? 'ON (dry run, no arc)' : 'ON ' + st.torch.arc_v + ' V') : 'off'}` : `spindle ${st.spindle.dir} ${st.spindle.rpm} rpm`;
    return `<div class="card"><h3><span><span class="st ${st.mode}" style="display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px"></span>${m.make} ${m.model}</span><span class="mode ${st.mode}">${st.mode}</span></h3>
      <div class="hint">${st.program ? st.program.name : 'no program loaded'} &middot; ${act} &middot; feed ${st.feed.actual_mm_min} mm/min &middot; T${st.tool.number}${st.program ? ' &middot; ETA ' + fmtT(st.program.eta_s) : ''}</div>
      <div class="bar" style="margin-top:6px"><i style="width:${(p * 100).toFixed(1)}%"></i></div>
      <pre>${JSON.stringify({ ...st, alarms: st.alarms.map((a) => a.code) }, null, 1)}</pre></div>`;
  }).join('');
}

// ---------------------------------------------------------------- wiring
function wire() {
  $('estop').onclick = () => S.ctl[S.cur].estop();
  $('reset').onclick = () => S.ctl[S.cur].reset();
  $('home').onclick = () => S.ctl[S.cur].homeAll();
  $('start').onclick = () => S.ctl[S.cur].cycleStart();
  $('hold').onclick = () => S.ctl[S.cur].feedHold();
  $('stop').onclick = () => S.ctl[S.cur].stop();
  $('fwd').onclick = () => S.ctl[S.cur].spindleManual('CW', +$('rpm').value);
  $('rev').onclick = () => S.ctl[S.cur].spindleManual('CCW', +$('rpm').value);
  $('sstop').onclick = () => S.ctl[S.cur].spindleManual('OFF', 0);
  $('sblock').onchange = (e) => { S.ctl[S.cur].singleBlock = e.target.checked; };
  $('m01').onchange = (e) => { S.ctl[S.cur].m01Break = e.target.checked; };
  $('units').onchange = (e) => { S.units = e.target.value; };
  $('g30').onclick = () => S.ctl[S.cur].goG30();
  $('so').oninput = (e) => { S.ctl[S.cur].spindleOverride = e.target.value / 100; $('sov').textContent = e.target.value + ' %'; };
  $('mv').oninput = (e) => { S.ctl[S.cur].maxVel = e.target.value / 100; $('mvv').textContent = e.target.value + ' %'; };
  $('fo').oninput = (e) => { S.ctl[S.cur].feedOverride = e.target.value / 100; $('fov').textContent = e.target.value + ' %'; };
  $('ss').oninput = (e) => { S.simSpeed = [1, 2, 5, 10, 25, 50][e.target.value]; $('simspd').textContent = S.simSpeed + 'x'; };
  $('progsel').onchange = () => { $('src').value = S.progs[$('progsel').value] ?? ''; S.ctl[S.cur].job = null; renderListing(); renderVerify(); drawToolpath(S.cur); };
  $('src').oninput = () => { renderListing(); };
  $('load').onclick = () => {
    const c = S.ctl[S.cur]; if (!c.homed) { c.alarm('NOT_HOMED', 'Home the machine before loading a program', undefined, 'warning'); renderAlarms(); return; }
    c.load($('src').value, { name: $('progsel').selectedOptions[0]?.textContent ?? 'program' }); renderListing(); renderVerify(); drawToolpath(S.cur); renderAlarms();
  };
  $('mdigo').onclick = () => { S.ctl[S.cur].mdi($('mdi').value + '\nM2'); renderAlarms(); };
  $('mdi').onkeydown = (e) => { if (e.key === 'Enter') $('mdigo').click(); };
  $('runtests').onclick = () => {
    const progs = {}; for (const p of S.index.programs) if (p.demo) progs[p.machine] = S.progs[p.file];
    const r = runScenarios(S.machines, progs, S.schema);
    $('testres').innerHTML = `<p><b class="${r.failed ? 'bad' : 'ok'}">${r.passed} of ${r.tests.length} passed</b></p><table>${r.tests.map((t) => `<tr><td class="${t.result === 'pass' ? 'ok' : t.result === 'warn' ? 'warn' : 'bad'}">${t.result.toUpperCase()}</td><td><b>${t.name}</b><br><span class="hint">${t.requirement}. ${t.detail ?? ''}${t.margin ? ' [' + t.margin + ']' : ''}</span></td></tr>`).join('')}</table>`;
  };
  for (const b of document.querySelectorAll('.tabs2 button')) b.onclick = () => {
    for (const x of document.querySelectorAll('.tabs2 button')) x.classList.toggle('on', x === b);
    for (const p of document.querySelectorAll('.pane')) p.hidden = p.id !== 'p-' + b.dataset.p;
    if (b.dataset.p === 'alarms') renderAlarms();
  };
  $('runall').onclick = runAllDemos;
  for (const b of document.querySelectorAll('#viewbtns button')) b.onclick = () => frame(b.dataset.v);
  $('showpath').onchange = (e) => { const sc = S.scenes[S.cur]; if (sc?.path) sc.path.visible = e.target.checked; };
  for (const id in S.ctl) S.ctl[id].on((kind, data) => {
    if (kind === 'event' && id === S.cur) renderAlarms();
    if (kind === 'loaded' && id === S.cur) { renderVerify(); }
  });
}

// ---------------------------------------------------------------- main loop
let lastT = performance.now(), uiT = 0, shopT = 0;
function loop(now) {
  const dt = Math.min(0.1, (now - lastT) / 1000); lastT = now;
  const sub = Math.ceil(S.simSpeed * dt / 0.02);
  for (const id in S.ctl) for (let k = 0; k < sub; k++) S.ctl[id].step(S.simSpeed * dt / sub);
  if (S.cur) applyPose(S.cur, dt * S.simSpeed);
  for (const id in S.ctl) { const el = $(`st-${id}`); if (el) el.className = 'st ' + S.ctl[id].mode; }
  uiT += dt; if (uiT > 0.1) { uiT = 0; renderPanel(); }
  shopT += dt; if (S.view === 'shop' && shopT > 0.25) { shopT = 0; renderShop(); }
  controls.update(); renderer.render(scene, camera);
  requestAnimationFrame(loop);
}

// ---------------------------------------------------------------- boot
async function boot() {
  try {
    TL.stage('data', 0.1, 'machine definitions');
    const md = await getJSON('./data/machines.json'); S.machines = md.machines; for (const m of S.machines) S.byId[m.id] = m;
    S.schema = await getJSON('./data/machine-state.schema.json');
    S.manifest = await getJSON('./models/manifest.json');
    try { const r = await fetch('./models-vendor/manifest.json', { cache: 'no-store' }); S.vendor = r.ok ? await r.json() : null; } catch { S.vendor = null; } // optional: 1:1 manufacturer geometry
    if (S.vendor && $('gradeNote')) $('gradeNote').textContent = `1:1 grade: manufacturer exterior geometry for ${Object.keys(S.vendor).filter((k) => S.byId[k]).length} machine(s); internals and shop options CONCEPT until surveyed.`;
    TL.stage('data', 0.4, 'programs');
    S.index = await getJSON('./programs/index.json');
    let n = 0; for (const p of S.index.programs) { S.progs[p.file] = await getText(`./programs/${p.file}`); TL.stage('data', 0.4 + 0.6 * (++n / S.index.programs.length), p.file); }
    for (const m of S.machines) S.ctl[m.id] = new MachineController(m);
    buildTabs(); wire(); resize();
    const q = new URLSearchParams(location.search);
    const first = S.byId[q.get('m')] ? q.get('m') : (S.byId['tm-1100mx'] ? 'tm-1100mx' : S.machines[0].id); // a single-machine project opens its own machine
    await selectMachine(first);
    if (q.get('demo') && q.get('view') !== 'shop') { const c = S.ctl[first]; c.homeAll(); setTimeout(() => { $('load').click(); c.cycleStart(); }, 1500); }
    if (q.get('view') === 'shop') { showShop(); if (q.get('demo')) runAllDemos(); }
    requestAnimationFrame(loop);
  } catch (e) {
    TL.onRetry = () => location.reload(); TL.fail(e.message, e.file, e.status);
  }
}
window.__twins = S; // for automated checks
boot();
