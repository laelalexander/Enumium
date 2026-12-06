// Nero Machine Logic - every tool shown the way an operator knows it: a drawn symbol with its sizes, and a short
// 3D demonstration of the tool doing its job in the job's material, so nothing about a tool is a guess.
// Browser only (SVG and three.js).

export function toolKind(t, family) {
  if (!t) return 'none';
  if (family === 'plasma') return 'torch';
  if (family === 'lathe') return t.kind === 'drill' ? 'ldrill' : /thread/i.test(t.description ?? '') ? 'lthread' : /part|groov/i.test(t.description ?? '') ? 'lpart' : t.kind === 'id' ? 'lbore' : 'lturn';
  return t.kind ?? 'flat';
}
export const KIND_NAME = { flat: 'Flat end mill', ball: 'Ball end mill', face: 'Face mill / surfacing bit', drill: 'Twist drill', tap: 'Tap', vbit: 'V-bit / chamfer mill', probe: 'Touch probe', spot: 'Spot drill',
  lturn: 'Turning tool (insert)', lpart: 'Parting / grooving blade', lthread: 'Threading tool (60 deg)', lbore: 'Boring bar', ldrill: 'Drill (lathe)', torch: 'Plasma torch', none: 'Empty' };
export const KIND_DOES = { flat: 'Cuts with its side and its flat end: pockets, slots, outside profiles and flat floors.', ball: 'Round end for 3D surfaces and fillets.',
  face: 'Wide cutter that skims the top of the stock flat and to height.', drill: 'Makes round holes. Pecks out to break and clear the chips.', tap: 'Cuts a thread in a drilled hole; reverses out on the same pitch.',
  vbit: 'Pointed cutter for chamfers, engraving and V-grooves.', probe: 'Does not cut. Touches the part to find edges and the top.', spot: 'Starts a hole exactly where it should be.',
  lturn: 'Turns the outside diameter and faces the end.', lpart: 'Cuts grooves and parts the finished piece off the bar.', lthread: 'Cuts a thread in several light passes.', lbore: 'Opens up a hole from the inside.', ldrill: 'Drills on the spindle centre.', torch: 'Cuts sheet with an arc. None fitted on ours: dry run only.', none: '' };

const svgWrap = (w, h, body) => `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, sans-serif" font-size="11">${body}</svg>`;
const dim = (x1, y1, x2, y2, txt, side = 1) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#7cc4ff" stroke-width="1" marker-start="url(#a)" marker-end="url(#a)"/><text x="${(x1 + x2) / 2 + (y1 === y2 ? 0 : 6 * side)}" y="${(y1 + y2) / 2 + (y1 === y2 ? -4 : 4)}" fill="#7cc4ff" text-anchor="${y1 === y2 ? 'middle' : 'start'}">${txt}</text>`;
const DEFS = '<defs><marker id="a" viewBox="0 0 6 6" refX="3" refY="3" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L6,3 L0,6 z" fill="#7cc4ff"/></marker></defs>';

// side view of the tool with its key sizes
export function toolSymbol(t, family) {
  const k = toolKind(t, family); const D = t?.diameter ?? t?.dia ?? 0; const L = t?.length ?? 0; const steel = '#c9d1d9', dark = '#59636e', hold = '#3d4650';
  const W = 150, H = 190; let b = DEFS;
  const holder = () => `<rect x="45" y="6" width="60" height="44" rx="4" fill="${hold}"/><rect x="58" y="50" width="34" height="16" fill="${dark}"/>`;
  if (['flat', 'ball', 'drill', 'tap', 'vbit', 'spot', 'probe'].includes(k)) {
    b += holder(); const w = Math.max(8, Math.min(40, D * 3)); const x0 = 75 - w / 2; const top = 66, bot = 160;
    if (k === 'probe') b += `<rect x="70" y="66" width="10" height="80" fill="${steel}"/><circle cx="75" cy="150" r="7" fill="#d2364a"/>`;
    else {
      b += `<rect x="${x0}" y="${top}" width="${w}" height="${bot - top}" fill="${steel}"/>`;
      if (k === 'tap') for (let y = top + 34; y < bot - 6; y += 6) b += `<line x1="${x0}" y1="${y}" x2="${x0 + w}" y2="${y + 4}" stroke="${dark}" stroke-width="1.6"/>`;
      else for (let y = top + 30; y < bot - 4; y += 12) b += `<path d="M${x0} ${y} L${x0 + w} ${y + 10}" stroke="${dark}" stroke-width="2"/>`;
      if (k === 'drill' || k === 'spot') b += `<path d="M${x0} ${bot} L75 ${bot + w * 0.32} L${x0 + w} ${bot} z" fill="${steel}" stroke="${dark}"/><text x="${x0 + w + 6}" y="${bot + 12}" fill="#9aa7b6">${k === 'drill' ? '118-135°' : '90°'}</text>`;
      if (k === 'vbit') b += `<path d="M${x0} ${bot - 20} L75 ${bot + 6} L${x0 + w} ${bot - 20} z" fill="${steel}" stroke="${dark}"/><text x="${x0 + w + 6}" y="${bot}" fill="#9aa7b6">${t.angle ?? 90}°</text>`;
      if (k === 'ball') b += `<path d="M${x0} ${bot} A${w / 2} ${w / 2} 0 0 0 ${x0 + w} ${bot}" fill="${steel}"/>`;
    }
    if (D) b += dim(x0, 182, x0 + w, 182, `Ø ${D} mm`);
    if (L) { const yb = k === 'drill' ? 160 + w * 0.32 : 160; b += `<line x1="126" y1="50" x2="126" y2="${yb}" stroke="#7cc4ff" marker-start="url(#a)" marker-end="url(#a)"/><text transform="translate(140 ${(50 + yb) / 2}) rotate(-90)" fill="#7cc4ff" text-anchor="middle">${L} mm out</text>`; }
  } else if (k === 'face') {
    b += holder(); b += `<rect x="20" y="66" width="110" height="34" rx="3" fill="${steel}"/>`; for (let x = 26; x < 125; x += 18) b += `<rect x="${x}" y="94" width="10" height="9" fill="#e3b341"/>`;
    if (D) b += dim(20, 125, 130, 125, `Ø ${D} mm`);
  } else if (k.startsWith('l')) {
    b += `<rect x="10" y="70" width="90" height="26" fill="${hold}"/>`;
    if (k === 'lturn') b += `<path d="M100 70 L132 83 L118 104 L96 96 z" fill="#e3b341" stroke="${dark}"/>`;
    if (k === 'lpart') b += `<rect x="96" y="74" width="40" height="8" fill="${steel}"/><rect x="132" y="74" width="5" height="22" fill="#e3b341"/>`;
    if (k === 'lthread') b += `<path d="M100 72 L128 84 L100 96 z" fill="#e3b341" stroke="${dark}"/><text x="104" y="114" fill="#9aa7b6">60°</text>`;
    if (k === 'lbore') b += `<rect x="96" y="78" width="46" height="10" fill="${steel}"/><path d="M138 76 L146 83 L138 90 z" fill="#e3b341"/>`;
    if (k === 'ldrill') b += `<rect x="96" y="78" width="40" height="10" fill="${steel}"/><path d="M136 78 L144 83 L136 88 z" fill="${steel}"/>`;
    b += `<text x="10" y="130" fill="#9aa7b6">tool post holder</text>`;
  } else if (k === 'torch') b += `<rect x="60" y="10" width="30" height="120" rx="6" fill="${hold}"/><path d="M62 130 L75 160 L88 130 z" fill="${steel}"/>`;
  return svgWrap(W, H, b);
}

// a short loop of the tool doing its job in a block (or bar) of the material
export function toolDemo(T, host, t, family, { color = 0xc7ccd3, metal = true } = {}) {
  host.innerHTML = ''; const cv = document.createElement('canvas'); cv.style.cssText = 'width:100%;height:100%;display:block'; host.appendChild(cv);
  const r = new T.WebGLRenderer({ canvas: cv, antialias: true }); r.setPixelRatio(Math.min(2, devicePixelRatio));
  const sc = new T.Scene(); sc.background = new T.Color(0x151a21); sc.add(new T.HemisphereLight(0xffffff, 0x223344, 1.2)); const dl = new T.DirectionalLight(0xffffff, 1.5); dl.position.set(2, 4, 3); sc.add(dl);
  const cam = new T.PerspectiveCamera(35, 1, 1, 2000);
  const k = toolKind(t, family); const D = Math.max(2, t?.diameter ?? t?.dia ?? 8); const mat = new T.MeshStandardMaterial({ color, metalness: metal ? 0.55 : 0, roughness: metal ? 0.4 : 0.85 });
  const steel = new T.MeshStandardMaterial({ color: 0xd0d6dc, metalness: 0.9, roughness: 0.25 }); const cutM = new T.MeshStandardMaterial({ color: 0x20252b, roughness: 0.9 });
  const chips = []; const chipM = new T.MeshStandardMaterial({ color: metal ? 0xdfe4ea : color, metalness: metal ? 0.8 : 0, roughness: 0.4 });
  const chip = (p) => { const c = new T.Mesh(new T.BoxGeometry(0.8, 0.3, 0.5), chipM); c.position.copy(p); c.userData.v = new T.Vector3((Math.random() - 0.5) * 40, Math.random() * 30 + 10, (Math.random() - 0.5) * 40); sc.add(c); chips.push(c); if (chips.length > 60) sc.remove(chips.shift()); };
  let tool, update; const lathe = k.startsWith('l');
  if (!lathe) {
    const BW = Math.max(60, D * 2.4), BD = Math.max(40, D * 1.6); const block = new T.Mesh(new T.BoxGeometry(BW, 20, BD), mat); block.position.y = -10; sc.add(block);
    tool = new T.Group(); const len = k === 'face' ? 12 : 30; const body = new T.Mesh(new T.CylinderGeometry(D / 2, D / 2, len, 24), steel); body.position.y = len / 2; tool.add(body);
    if (k === 'drill') { const tip = new T.Mesh(new T.ConeGeometry(D / 2, D * 0.3, 24), steel); tip.rotation.x = Math.PI; tip.position.y = -D * 0.15; tool.add(tip); }
    if (k === 'vbit') { body.scale.set(1, 1, 1); const tip = new T.Mesh(new T.ConeGeometry(D / 2, D / 2 / Math.tan(((t.angle ?? 90) / 2) * Math.PI / 180), 24), steel); tip.rotation.x = Math.PI; tip.position.y = -tip.geometry.parameters.height / 2; tool.add(tip); }
    for (let i = 0; i < 3; i++) { const fl = new T.Mesh(new T.BoxGeometry(0.6, len * 0.8, D * 1.02), new T.MeshStandardMaterial({ color: 0x59636e })); fl.rotation.y = i * Math.PI / 1.5; fl.position.y = len * 0.45; tool.add(fl); }
    const holder = new T.Mesh(new T.CylinderGeometry(Math.max(D, 10), Math.max(D, 10) * 0.8, 20, 24), new T.MeshStandardMaterial({ color: 0x3d4650, metalness: 0.6 })); holder.position.y = len + 10; tool.add(holder);
    sc.add(tool); const cut = new T.Mesh(k === 'drill' || k === 'tap' ? new T.CylinderGeometry(D / 2, D / 2, 1, 24) : new T.BoxGeometry(1, 1, 1), cutM); cut.visible = false; sc.add(cut);
    update = (s) => { // s: 0..1 loop phase
      tool.rotation.y += k === 'tap' ? (s < 0.55 ? 0.1 : -0.1) : 0.6; let x = 0, y = 2, depth = 0;
      if (k === 'drill' || k === 'tap' || k === 'spot') { const peck = k === 'drill' ? Math.min(1, Math.max(0, (s - 0.1) / 0.7)) : Math.min(1, s / 0.55) * (s < 0.55 ? 1 : (1 - (s - 0.55) / 0.45)); depth = 12 * peck; y = -depth + (k === 'drill' && Math.sin(s * 40) > 0.6 ? 3 : 0); cut.visible = true; cut.scale.set(1, Math.max(0.01, k === 'tap' ? 12 * Math.min(1, s / 0.55) : depth), 1); cut.position.set(0, -cut.scale.y / 2 + 0.02, 0); }
      else if (k === 'face') { x = -BW / 2 - D / 2 + (BW + D) * s; y = -0.5; cut.visible = true; cut.scale.set(Math.max(0.01, Math.min(BW, x + BW / 2 + D / 2)), 0.6, BD + 0.2); cut.position.set(-BW / 2 + cut.scale.x / 2, -0.3, 0); }
      else if (k === 'probe') { x = 0; y = s < 0.5 ? 10 - 20 * s : 10 * (s - 0.5); }
      else { x = -BW / 2 - 5 + (BW + 10) * s; y = k === 'vbit' ? -1.5 : -4; cut.visible = true; const w = k === 'vbit' ? 3 : D; cut.scale.set(Math.max(0.01, Math.min(BW, x + BW / 2)), k === 'vbit' ? 1.5 : 4, w); cut.position.set(-BW / 2 + cut.scale.x / 2, -cut.scale.y / 2 + 0.02, 0); }
      tool.position.set(x, y, 0); if (k !== 'probe' && y < 1 && Math.random() < 0.6) chip(new T.Vector3(x, 0.5, 0));
    };
    const z = Math.max(1, BW / 60); cam.position.set(55 * z, 45 * z, 75 * z); cam.lookAt(0, 0, 0);
  } else {
    const bar = new T.Mesh(new T.CylinderGeometry(12, 12, 60, 48), mat); bar.rotation.z = Math.PI / 2; sc.add(bar);
    const chuck = new T.Mesh(new T.CylinderGeometry(22, 22, 14, 6), new T.MeshStandardMaterial({ color: 0x59636e, metalness: 0.7 })); chuck.rotation.z = Math.PI / 2; chuck.position.x = -37; sc.add(chuck);
    tool = new T.Group(); const sh = new T.Mesh(new T.BoxGeometry(10, 10, 30), new T.MeshStandardMaterial({ color: 0x3d4650 })); sh.position.z = 15; tool.add(sh);
    const ins = new T.Mesh(k === 'lthread' ? new T.ConeGeometry(3, 5, 3) : k === 'lpart' ? new T.BoxGeometry(2, 6, 8) : new T.BoxGeometry(6, 2, 6), new T.MeshStandardMaterial({ color: 0xe3b341, metalness: 0.5 })); if (k === 'lthread') ins.rotation.x = Math.PI / 2; tool.add(ins); sc.add(tool);
    update = (s) => { bar.rotation.x += 0.4; const r = 12; if (k === 'lpart') tool.position.set(10, 0, r - 10 * Math.min(1, s * 1.2)); else if (k === 'lbore' || k === 'ldrill') tool.position.set(30 - 40 * s, 0, k === 'lbore' ? 6 : 0); else tool.position.set(28 - 50 * s, 0, r - 1.5);
      if (Math.random() < 0.5) chip(new T.Vector3(tool.position.x, 2, tool.position.z)); };
    cam.position.set(10, 50, 80); cam.lookAt(0, 0, 0);
  }
  let alive = true; const t0 = performance.now(); const fit = () => { const b = host.getBoundingClientRect(); r.setSize(b.width, b.height, false); cam.aspect = b.width / Math.max(1, b.height); cam.updateProjectionMatrix(); };
  fit(); const loop = () => { if (!alive) return; const s = ((performance.now() - t0) / 5000) % 1; update(s);
    for (const c of chips) { c.userData.v.y -= 1.5; c.position.addScaledVector(c.userData.v, 0.016); c.rotation.x += 0.2; }
    r.render(sc, cam); requestAnimationFrame(loop); }; loop();
  return { close() { alive = false; r.dispose(); host.innerHTML = ''; } };
}
