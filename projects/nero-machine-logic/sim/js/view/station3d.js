// Nero Machine Logic - the working parts an operator touches around each machine, drawn in the 3D view and
// live with the controller: the Nero operator station (main power switch, E-stop, Reset, Cycle start, Feed hold,
// Stop, stack light and a screen), the way oiler, the air regulator, coolant nozzle, dust shoe, dust collector
// and vacuum, plus what comes off the tool: chips, dust, flood, mist and hand-applied fluid.
// Click a part to use it. Positions are placed from each model's envelope until the shop survey fixes them.
// Browser only (three.js); the controller logic it drives is tested in js/tests.js.

const MAT = (T, color, o = {}) => new T.MeshStandardMaterial({ color, roughness: o.r ?? 0.55, metalness: o.m ?? 0.2, emissive: o.e ?? 0x000000, emissiveIntensity: o.ei ?? 1, transparent: !!o.t, opacity: o.t ?? 1 });

function label(T, text, wMm = 120, color = '#e8edf2', bg = 'rgba(12,15,19,0.85)') {
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 128; const g = cv.getContext('2d');
  g.fillStyle = bg; g.fillRect(0, 0, 512, 128); g.fillStyle = color; g.font = 'bold 64px Segoe UI, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, 256, 66);
  const s = new T.Mesh(new T.PlaneGeometry(wMm / 1000, wMm / 4000), new T.MeshBasicMaterial({ map: new T.CanvasTexture(cv), transparent: true }));
  return s;
}

export function buildStation(T, { m, rig, fn, cv, root, consoleBoxes = null }) {
  const B = rig.bbox_mm ?? [[-800, -800, 0], [800, 800, 1800]]; const floor = Math.min(0, B[0][2]);
  const grp = new T.Group(); grp.name = 'nero-station'; root.add(grp);
  const clickables = []; const parts = {};
  const box = (w, d, h, mat) => new T.Mesh(new T.BoxGeometry(w / 1000, h / 1000, d / 1000), mat);
  const cyl = (r, h, mat, seg = 28) => new T.Mesh(new T.CylinderGeometry(r / 1000, r / 1000, h / 1000, seg), mat);
  const at = (o, x, y, z) => { o.position.copy(cv(x, y, z)); return o; };
  const click = (o, action, tip) => { o.traverse((x) => { x.userData.action = action; x.userData.tip = tip; }); clickables.push(o); return o; };
  const grey = MAT(T, 0x3a4048), dark = MAT(T, 0x1b1f24), steel = MAT(T, 0x9aa3ad, { m: 0.8, r: 0.35 }), yellow = MAT(T, 0xf2c230);

  // ---------------------------------------------------------------- main power disconnect, on the side of the machine
  const disc = new T.Group(); at(disc, B[1][0] + 4, (B[0][1] + B[1][1]) / 2 - 150, 1150); disc.rotation.y = Math.PI / 2; grp.add(disc);
  disc.add(at(box(160, 90, 220, MAT(T, 0x8c939b)), 0, 0, 0)); disc.add(at(box(120, 6, 120, yellow), 0, -47, 20));
  const handle = new T.Group(); handle.add(at(box(22, 30, 110, MAT(T, 0xc8262c)), 0, 0, 0)); handle.add(at(cyl(26, 30, MAT(T, 0xc8262c)), 0, 0, 0)); handle.children[1].rotation.x = Math.PI / 2;
  at(handle, 0, -65, 20); disc.add(handle); parts.handle = handle;
  { const dl = label(T, 'MAIN POWER', 150); at(dl, 0, -51, -80); disc.add(dl); }
  click(disc, 'power', 'Main power switch: turn to switch the machine on or off');

  // ---------------------------------------------------------------- the machine's own console: buttons, E-stop, live screen, stack light
  // console: { shelf, monitor, estop } boxes (scene units) of the model's console parts; the controls are fitted onto it
  const cb = consoleBoxes ?? {}; const pod = new T.Group(); grp.add(pod); let st = pod;
  const shelf = cb.shelf ?? cb.monitor; const sTop = shelf ? new T.Vector3(shelf.getCenter(new T.Vector3()).x, shelf.max.y, shelf.getCenter(new T.Vector3()).z) : cv(B[1][0] + 300, B[0][1] + 200, 1100);
  pod.position.copy(sTop); pod.position.y += 0.02;
  pod.add(box(240, 110, 40, MAT(T, 0x2a3038)));
  const btn = (x, y, color, act, tip, txt) => {
    const g = new T.Group(); g.add(cyl(15, 8, steel)); const cap = cyl(11, 12, MAT(T, color, { e: color, ei: 0.05 })); cap.position.y = 0.007; g.add(cap); g.userData.cap = cap;
    at(g, x, y, 22); pod.add(g); click(g, act, tip); const l = label(T, txt, 60); l.rotation.x = -Math.PI / 2; at(l, x, y - 26, 20.5); pod.add(l); return g;
  };
  parts.start = btn(-85, 15, 0x23b04f, 'start', 'Cycle start', 'CYCLE START');
  parts.hold = btn(-30, 15, 0xf0b429, 'hold', 'Feed hold', 'FEED HOLD');
  parts.stop = btn(25, 15, 0x30353b, 'stop', 'Stop the program', 'STOP');
  parts.reset = btn(80, 15, 0x2f7de1, 'reset', 'Reset (after the E-stop is released)', 'RESET');
  // E-stop: on the model's E-stop position when there is one
  const es = new T.Group(); es.add(cyl(30, 6, yellow)); const mush = cyl(22, 18, MAT(T, 0xd21f26, { e: 0x400000 })); mush.position.y = 0.014; es.add(mush); es.userData.cap = mush;
  if (cb.estop) { es.position.copy(cb.estop.getCenter(new T.Vector3())); grp.add(es); } else { at(es, 0, -30, 22); pod.add(es); }
  click(es, 'estop', 'E-stop: press to stop everything; click again to release it'); parts.estop = es;
  // live status page drawn on the monitor's screen face
  const scv = document.createElement('canvas'); scv.width = 640; scv.height = 384; const stex = new T.CanvasTexture(scv); parts.screen = { canvas: scv, tex: stex, t: 1 };
  if (cb.monitor) {
    const mb = cb.monitor; const sz = mb.getSize(new T.Vector3()); const c = mb.getCenter(new T.Vector3()); const thinX = sz.x < sz.z;
    const w = (thinX ? sz.z : sz.x) * 0.92, h = sz.y * 0.9; const glass = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ map: stex, side: T.DoubleSide }));
    if (thinX) { const out = c.x >= 0 ? 1 : -1; glass.position.set(out > 0 ? mb.max.x + 0.002 : mb.min.x - 0.002, c.y, c.z); glass.rotation.y = out * Math.PI / 2; }
    else { glass.position.set(c.x, c.y, mb.max.z + 0.002); }
    grp.add(glass);
    // stack light on top of the monitor
    const stack = new T.Group(); stack.position.set(c.x + (thinX ? 0 : w / 2 - 0.03), mb.max.y, c.z + (thinX ? w / 2 - 0.03 : 0)); grp.add(stack);
    stack.add(Object.assign(cyl(8, 60, grey), {})); stack.children[0].position.y = 0.03;
    parts.lamps = [0x22c55e, 0xf59e0b, 0xef4444].map((col, k) => { const l = cyl(20, 34, MAT(T, col, { e: col, ei: 0, t: 0.92 })); l.position.y = 0.075 + k * 0.036; stack.add(l); return l; });
  } else {
    const screen = new T.Group(); pod.add(screen); screen.position.set(0, 0.25, -0.03); screen.add(box(420, 30, 260, dark));
    const glass = new T.Mesh(new T.PlaneGeometry(0.39, 0.234), new T.MeshBasicMaterial({ map: stex })); glass.position.z = 0.016; screen.add(glass);
    const stack = new T.Group(); stack.position.set(0.2, 0.38, -0.03); pod.add(stack);
    parts.lamps = [0x22c55e, 0xf59e0b, 0xef4444].map((col, k) => { const l = cyl(20, 34, MAT(T, col, { e: col, ei: 0, t: 0.92 })); l.position.y = k * 0.036; stack.add(l); return l; });
  }

  // ---------------------------------------------------------------- on the machine
  const lu = fn.lubrication; const fam = m.family;
  if (lu?.kind === 'manual oiler') { // reservoir and pull plunger at the front left of the machine
    const ox = B[0][0] + 140, oy = B[0][1] + 120, oz = (rig.table_top_z ?? rig.centre_z ?? 1000) - 140;
    const og = new T.Group(); at(og, ox, oy, oz); grp.add(og);
    og.add(at(box(90, 70, 40, grey), 0, 0, -20)); og.add(at(cyl(32, 130, MAT(T, 0xe0b040, { t: 0.55, r: 0.1 })), 0, 0, 65));
    const pl = new T.Group(); pl.add(at(cyl(5, 70, steel), 0, 0, 35)); pl.add(at(cyl(16, 14, dark), 0, 0, 72)); at(pl, 0, 0, 130); og.add(pl); parts.plunger = pl;
    const glow = new T.PointLight(0xffb020, 0, 0.5); glow.position.y = 0.2; og.add(glow); parts.oilGlow = glow;
    const l = label(T, 'WAY OIL', 100); at(l, 0, -40, -60); og.add(l);
    click(og, 'oil', `Way oiler: pull the plunger, hold 2 s, release (${lu.oil})`);
  } else if (lu?.kind === 'grease') {
    const gg = new T.Group(); at(gg, B[0][0] + 160, B[0][1] + 120, (rig.table_top_z ?? 900) - 160); grp.add(gg);
    gg.add(at(box(120, 40, 70, grey), 0, 0, 0)); [-35, 0, 35].forEach((x) => gg.add(at(cyl(7, 24, MAT(T, 0xd4af37, { m: 0.8 })), x, -25, 20)));
    const l = label(T, 'GREASE PORTS', 130); at(l, 0, -24, -50); gg.add(l);
    click(gg, 'grease', `Ball-screw grease ports: ${lu.how}`);
  }
  const air = fn.services?.air;
  if (air?.required) { // filter-regulator with a gauge on the left side of the frame
    const ag = new T.Group(); at(ag, B[0][0] + 60, B[0][1] + 420, 1150); grp.add(ag);
    ag.add(at(box(70, 70, 70, grey), 0, 0, 0)); ag.add(at(cyl(26, 90, MAT(T, 0xcfd8e0, { t: 0.5 })), 0, 0, -90));
    const gauge = cyl(34, 18, MAT(T, 0xf4f4f0)); gauge.rotation.x = Math.PI / 2; at(gauge, 0, -50, 50); ag.add(gauge);
    const needle = box(4, 3, 28, MAT(T, 0xd21f26)); const nd = new T.Group(); nd.add(needle); needle.position.y = 0.012; at(nd, 0, -60, 50); ag.add(nd); parts.needle = nd;
    const l = label(T, 'AIR', 70); at(l, 0, -40, -40); ag.add(l);
    click(ag, 'air', `Compressed air: ${air.what}. Click when the air is on.`);
  }
  if (fn.dust?.fitted) { // dust collector and vacuum pump on the floor behind-left, hose to the dust shoe
    const dx = B[0][0] - 520, dy = B[1][1] - 380;
    const dc = new T.Group(); at(dc, dx, dy, floor); grp.add(dc);
    dc.add(at(cyl(260, 30, dark), 0, 0, 15)); dc.add(at(cyl(200, 420, MAT(T, 0x4f6b8a)), 0, 0, 360)); dc.add(at(cyl(210, 520, MAT(T, 0xdfe3e6, { t: 0.85, r: 0.9 })), 0, 0, 870));
    dc.add(at(cyl(60, 160, grey), 0, -230, 380)); parts.dustLamp = at(cyl(14, 10, MAT(T, 0x22c55e, { e: 0x22c55e, ei: 0 })), 0, -200, 590); dc.add(parts.dustLamp);
    const l = label(T, 'DUST COLLECTOR', 200); at(l, 0, -205, 700); dc.add(l);
    click(dc, 'dust', 'Dust collector: starts with the spindle; click to run it by hand');
    const vp = new T.Group(); at(vp, dx + 600, dy, floor); grp.add(vp);
    vp.add(at(box(380, 300, 340, MAT(T, 0x6b7280)), 0, 0, 170)); parts.vacLamp = at(cyl(12, 10, MAT(T, 0x22c55e, { e: 0x22c55e, ei: 0 })), 120, -152, 300); parts.vacLamp.rotation.x = Math.PI / 2; vp.add(parts.vacLamp);
    const l2 = label(T, 'VACUUM PUMP', 180); at(l2, 0, -151, 250); vp.add(l2);
    click(vp, 'vacuum', 'Vacuum hold-down pump: on/off');
    // dust shoe ring + brush follows the tool
    const shoe = new T.Group(); const ring = new T.Mesh(new T.TorusGeometry(0.055, 0.008, 10, 40), grey); ring.rotation.x = Math.PI / 2; shoe.add(ring);
    const brush = new T.Mesh(new T.CylinderGeometry(0.058, 0.058, 0.03, 40, 1, true), MAT(T, 0x222222, { t: 0.7 })); brush.position.y = -0.02; shoe.add(brush);
    const hose = new T.Mesh(new T.CylinderGeometry(0.025, 0.025, 0.35, 16), MAT(T, 0x8a96a3, { t: 0.8 })); hose.position.set(0.06, 0.17, 0); hose.rotation.z = -0.25; shoe.add(hose);
    grp.add(shoe); parts.shoe = shoe;
  }
  const hasFlood = !!(fn.coolant?.flood ?? m.coolant?.flood); const hasMist = !!(fn.coolant?.mist);
  if ((hasFlood || hasMist) && fam !== 'plasma') { const nz = new T.Group(); const pipe = cyl(6, 120, MAT(T, 0x2b6cb0)); pipe.rotation.z = 0.7; nz.add(pipe); grp.add(nz); parts.nozzle = nz; }

  // ---------------------------------------------------------------- particles: chips, dust, flood, mist, fluid drops
  const N = 900; const pos = new Float32Array(N * 3); const col = new Float32Array(N * 3); const vel = new Float32Array(N * 3); const life = new Float32Array(N);
  const pg = new T.BufferGeometry(); pg.setAttribute('position', new T.BufferAttribute(pos, 3)); pg.setAttribute('color', new T.BufferAttribute(col, 3));
  const pts = new T.Points(pg, new T.PointsMaterial({ size: 0.004, vertexColors: true, transparent: true, opacity: 0.9, depthWrite: false })); pts.frustumCulled = false; grp.add(pts);
  for (let i = 0; i < N; i++) { life[i] = 0; pos[i * 3 + 1] = -99; }
  let cur = 0; const tmp = new T.Color();
  const emit = (p, v, color, t) => { const i = cur; cur = (cur + 1) % N; pos.set([p.x, p.y, p.z], i * 3); vel.set([v.x, v.y, v.z], i * 3); tmp.set(color); col.set([tmp.r, tmp.g, tmp.b], i * 3); life[i] = t; };
  const rnd = (a) => (Math.random() * 2 - 1) * a;

  let wet = 0; let lastPower = null;
  function update(c, tip, dt, ctx = {}) {
    const s = c.state(); const mode = s.mode; const powered = c.power;
    // switch, buttons, lamps
    parts.handle.rotation.z = powered ? -Math.PI / 2 : 0;
    const lit = (g, on, color) => { const mtl = g.userData.cap.material; mtl.emissiveIntensity = on ? 1.2 : 0.05; if (color) mtl.emissive.set(color); };
    lit(parts.start, mode === 'RUN'); lit(parts.hold, mode === 'HOLD'); lit(parts.reset, powered && (mode === 'ESTOP' || mode === 'ALARM') && Math.floor(performance.now() / 400) % 2 === 0); lit(parts.stop, false);
    parts.estop.userData.cap.position.y = mode === 'ESTOP' ? 0.008 : 0.02;
    const [g, a, r] = parts.lamps; const blink = Math.floor(performance.now() / 350) % 2 === 0;
    g.material.emissiveIntensity = powered && mode === 'RUN' ? 1.6 : 0; a.material.emissiveIntensity = powered && (mode === 'HOLD' || mode === 'NOT_HOMED' || (ctx.next && mode === 'IDLE' && blink)) ? 1.4 : 0;
    r.material.emissiveIntensity = powered && (mode === 'ESTOP' || mode === 'ALARM') ? (blink ? 1.8 : 0.4) : 0;
    if (parts.plunger) { const due = powered && !!c.lube?.due; parts.oilGlow.intensity = due ? (blink ? 1.2 : 0.3) : 0; parts.plunger.position.y = parts.plunger.userData.pull ? 0.2 : 0.13; if (parts.plunger.userData.pull) parts.plunger.userData.pull = Math.max(0, parts.plunger.userData.pull - dt); }
    if (parts.needle) parts.needle.rotation.z = ctx.airOn ? -1.6 : 1.2;
    if (parts.dustLamp) { parts.dustLamp.material.emissiveIntensity = c.dust.collector ? 1.5 : 0; parts.vacLamp.material.emissiveIntensity = c.dust.vacuum || ctx.vacuum ? 1.5 : 0; }
    // the screen: mode, position, next step
    parts.screen.t += dt; if (parts.screen.t > 0.25 || lastPower !== powered) {
      parts.screen.t = 0; lastPower = powered; const g2 = parts.screen.canvas.getContext('2d'); g2.fillStyle = powered ? '#0c1117' : '#050607'; g2.fillRect(0, 0, 640, 384);
      if (powered) {
        g2.fillStyle = '#f07a1a'; g2.font = 'bold 30px Segoe UI, sans-serif'; g2.fillText(`NERO  ${m.model}`, 24, 46);
        const mc = { RUN: '#22c55e', HOLD: '#f59e0b', ESTOP: '#ef4444', ALARM: '#ef4444' }[mode] ?? '#38bdf8'; g2.fillStyle = mc; g2.font = 'bold 34px Segoe UI'; g2.fillText(mode.replace('_', ' '), 430, 46);
        g2.font = '30px Consolas, monospace'; g2.fillStyle = '#e8edf2'; let y = 104;
        for (const ax of m.axes) { g2.fillText(`${ax.name} ${(s.pos_work[ax.name] ?? 0).toFixed(3).padStart(10)}`, 24, y); y += 40; }
        g2.font = '24px Segoe UI'; g2.fillStyle = '#9aa7b6'; g2.fillText(s.program ? `Line ${s.program.line}  ${Math.round(s.program.progress * 100)} %` : 'No program running', 330, 104);
        g2.fillText(fam === 'plasma' ? `Torch ${s.torch.on ? 'ON' : 'off'}` : `Spindle ${s.spindle.rpm} rpm`, 330, 144);
        if (ctx.fluidText) g2.fillText(ctx.fluidText.slice(0, 30), 330, 184);
        g2.fillStyle = ctx.next ? '#f59e0b' : '#22c55e'; g2.font = 'bold 24px Segoe UI'; g2.fillText(ctx.next ? `Next: ${ctx.next}`.slice(0, 46) : 'Ready to run', 24, 350);
      }
      parts.screen.tex.needsUpdate = true;
    }
    // dust shoe and nozzle follow the tool
    if (tip && parts.shoe) { parts.shoe.position.copy(tip); parts.shoe.position.y += 0.02; parts.shoe.visible = c.tool > 0; }
    if (tip && parts.nozzle) { parts.nozzle.position.set(tip.x + 0.07, tip.y + 0.09, tip.z + 0.05); }
    // particles
    if (tip) {
      const seg = c.planned?.segs?.[c.cursor]?.m; const cutting = mode === 'RUN' && s.spindle.rpm > 0 && s.feed.actual_mm_min > 0 && seg && seg.type !== 'rapid' && seg.type !== 'dwell' && fam !== 'plasma';
      const mat = (ctx.material ?? '').toLowerCase(); const wood = /mdf|wood|ply/.test(mat); const plastic = /delrin|acetal|hdpe|plastic|nylon|acrylic/.test(mat);
      const chipCol = wood ? 0xb08d5a : plastic ? 0xf2f0ea : /brass/.test(mat) ? 0xd4b15a : /steel|stainless/.test(mat) ? 0x9aa0a6 : 0xd5dbe1;
      if (cutting) for (let k = 0; k < (wood ? 10 : 6); k++) {
        const v = new T.Vector3(rnd(1), Math.random() * 0.9 + 0.2, rnd(1)).multiplyScalar(wood ? 0.6 : 0.9);
        if (parts.shoe && c.dust.collector) v.set(rnd(0.2), 1.6, rnd(0.2)); // sucked up the hose
        emit(tip, v, chipCol, parts.shoe && c.dust.collector ? 0.12 : 0.6);
      }
      const coolant = s.coolant ?? {}; const on = mode === 'RUN' || (s.spindle.rpm > 0);
      if (coolant.flood && on) { const src = parts.nozzle ? parts.nozzle.position : tip.clone().add(new T.Vector3(0.07, 0.09, 0.05)); for (let k = 0; k < 8; k++) { const d = tip.clone().sub(src).multiplyScalar(4).add(new T.Vector3(rnd(0.05), rnd(0.05), rnd(0.05))); emit(src, d, 0x3b82f6, 0.3); } wet = Math.min(1, wet + dt); }
      if (coolant.mist && on) { const src = parts.nozzle ? parts.nozzle.position : tip.clone().add(new T.Vector3(0.07, 0.09, 0.05)); for (let k = 0; k < 10; k++) { const d = tip.clone().sub(src).multiplyScalar(3.5).add(new T.Vector3(rnd(0.3), rnd(0.3), rnd(0.3))); emit(src, d, 0xdbeafe, 0.25); } wet = Math.min(0.5, wet + dt * 0.5); }
      if (coolant.hand) { if (Math.random() < 0.25) emit(tip.clone().add(new T.Vector3(rnd(0.01), 0.03, rnd(0.01))), new T.Vector3(0, -0.2, 0), 0xd99a1e, 0.6); wet = Math.min(0.8, wet + dt); }
      if (!coolant.flood && !coolant.mist && !coolant.hand) wet = Math.max(0, wet - dt * 0.05);
    }
    for (let i = 0; i < N; i++) {
      if (life[i] <= 0) { if (pos[i * 3 + 1] > -50) pos[i * 3 + 1] = -99; continue; }
      life[i] -= dt; vel[i * 3 + 1] -= 9.8 * dt * 0.35;
      pos[i * 3] += vel[i * 3] * dt; pos[i * 3 + 1] += vel[i * 3 + 1] * dt; pos[i * 3 + 2] += vel[i * 3 + 2] * dt;
    }
    pg.attributes.position.needsUpdate = true; pg.attributes.color.needsUpdate = true;
    return { wet };
  }
  function pulse(what) { if (what === 'oil' && parts.plunger) parts.plunger.userData.pull = 2; }
  return { group: grp, clickables, update, pulse, station: pod };
}
