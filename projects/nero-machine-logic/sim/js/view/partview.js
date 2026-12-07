// Nero Machine Logic - "Is this the part?": a 3D view of what the loaded program will leave on the machine,
// worked out by running the whole program against the stock (the same material model as the simulation), with the
// design drawn over it when the job came from a design file. Browser only (three.js).

const toV = (T, x, y, z) => new T.Vector3(x, z, -y); // mm Z-up -> view Y-up

function zmapMesh(T, z, mat) {
  const nV = z.nx * z.ny; const border = [];
  for (let i = 0; i < z.nx; i++) border.push(i); for (let j = 1; j < z.ny; j++) border.push(j * z.nx + z.nx - 1);
  for (let i = z.nx - 2; i >= 0; i--) border.push((z.ny - 1) * z.nx + i); for (let j = z.ny - 2; j >= 0; j--) border.push(j * z.nx);
  const pos = new Float32Array((nV + border.length * 2 + 4) * 3); let k = 0;
  const put = (x, y, h) => { const v = toV(T, x, y, h); pos[k++] = v.x; pos[k++] = v.y; pos[k++] = v.z; };
  const X = (i) => Math.min(z.min[0] + i * z.cell, z.max[0]), Y = (j) => Math.min(z.min[1] + j * z.cell, z.max[1]);
  for (let j = 0; j < z.ny; j++) for (let i = 0; i < z.nx; i++) put(X(i), Y(j), Math.max(z.h[j * z.nx + i], z.min[2]));
  for (const b of border) { const i = b % z.nx, j = Math.floor(b / z.nx); put(X(i), Y(j), Math.max(z.h[b], z.min[2])); put(X(i), Y(j), z.min[2]); }
  const idx = [];
  for (let j = 0; j < z.ny - 1; j++) for (let i = 0; i < z.nx - 1; i++) {
    const a = j * z.nx + i, b = a + 1, c = a + z.nx, d = c + 1;
    // leave out cells cut right through (through holes and profiles show as open)
    const thru = [a, b, c, d].every((q) => z.h[q] <= z.min[2] + 1e-3); if (!thru) idx.push(a, b, d, a, d, c);
  }
  for (let q = 0; q < border.length - 1; q++) { const t0 = nV + 2 * q, b0 = t0 + 1, t1 = t0 + 2, b1 = t0 + 3; idx.push(t0, b0, b1, t0, b1, t1); }
  // bottom
  const bb = nV + border.length * 2; put(z.min[0], z.min[1], z.min[2]); put(z.max[0], z.min[1], z.min[2]); put(z.max[0], z.max[1], z.min[2]); put(z.min[0], z.max[1], z.min[2]);
  idx.push(bb, bb + 2, bb + 1, bb, bb + 3, bb + 2);
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return new T.Mesh(g, mat);
}
function turnedMesh(T, t, mat) {
  const pts = []; const step = Math.max(1, Math.floor(t.n / 400));
  pts.push(new T.Vector2(Math.max(t.bore[0], 0.001), t.z0));
  for (let i = 0; i < t.n; i += step) pts.push(new T.Vector2(Math.max(t.r[i], 0.001), t.z0 + i * t.dz));
  pts.push(new T.Vector2(Math.max(t.r[t.n - 1], 0.001), t.z1));
  for (let i = t.n - 1; i >= 0; i -= step) pts.push(new T.Vector2(Math.max(t.bore[i], 0.001), t.z0 + i * t.dz));
  pts.push(pts[0].clone());
  const g = new T.LatheGeometry(pts, 96); g.rotateZ(-Math.PI / 2); return new T.Mesh(g, mat);
}

export function openPartView(T, OrbitControls, host, { finished, design, material, color, metal, title, info, onConfirm }) {
  host.innerHTML = ''; const cvs = document.createElement('canvas'); cvs.style.cssText = 'width:100%;height:100%;display:block'; host.appendChild(cvs);
  const r = new T.WebGLRenderer({ canvas: cvs, antialias: true }); r.setPixelRatio(Math.min(2, devicePixelRatio));
  const sc = new T.Scene(); sc.background = new T.Color(0x151a21);
  sc.add(new T.HemisphereLight(0xffffff, 0x334455, 1.1)); const dl = new T.DirectionalLight(0xffffff, 1.6); dl.position.set(1, 2, 1.5); sc.add(dl); const dl2 = new T.DirectionalLight(0x99bbff, 0.5); dl2.position.set(-1.5, 0.5, -1); sc.add(dl2);
  const cam = new T.PerspectiveCamera(35, 1, 0.1, 50000); const ctl = new OrbitControls(cam, cvs); ctl.enableDamping = true;
  const mat = new T.MeshStandardMaterial({ color, metalness: metal ? 0.6 : 0, roughness: metal ? 0.38 : 0.8, side: T.DoubleSide });
  const grp = new T.Group(); sc.add(grp); let obj = null;
  if (finished?.kind === 'zmap') obj = zmapMesh(T, finished.z, mat);
  else if (finished?.kind === 'turned') obj = turnedMesh(T, finished.t, mat);
  else if (finished?.kind === 'plate') {
    const s = finished.s; const w = s.max[0] - s.min[0], d = s.max[1] - s.min[1], h = s.max[2] - s.min[2];
    obj = new T.Mesh(new T.BoxGeometry(w, h, d), mat); obj.position.copy(toV(T, (s.min[0] + s.max[0]) / 2, (s.min[1] + s.max[1]) / 2, (s.min[2] + s.max[2]) / 2));
    if (finished.cuts?.length) { const g = new T.BufferGeometry().setFromPoints(finished.cuts.map((p) => toV(T, p[0], p[1], s.max[2] + 0.2))); grp.add(new T.Line(g, new T.LineBasicMaterial({ color: 0xff8a3d }))); }
  }
  if (obj) { grp.add(obj); const e = new T.LineSegments(new T.EdgesGeometry(obj.geometry, 35), new T.LineBasicMaterial({ color: 0x0b0d10, transparent: true, opacity: 0.45 })); e.position.copy(obj.position); grp.add(e); }
  if (design) { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(design.flatMap((q) => { const v = toV(T, ...q); return [v.x, v.y, v.z]; }), 3)); g.computeVertexNormals();
    const dm = new T.Mesh(g, new T.MeshStandardMaterial({ color: 0x4fb3ff, transparent: true, opacity: 0.28, depthWrite: false, side: T.DoubleSide })); dm.visible = false; grp.add(dm); grp.userData.design = dm; }
  // frame and size
  const box = new T.Box3().setFromObject(grp); const size = box.getSize(new T.Vector3()); const ctr = box.getCenter(new T.Vector3()); const R = Math.max(size.x, size.y, size.z) || 100;
  cam.position.copy(ctr).add(new T.Vector3(-0.9, 0.75, 1.15).multiplyScalar(R * 1.25)); ctl.target.copy(ctr); cam.near = R / 200; cam.far = R * 50; cam.updateProjectionMatrix();
  { const gh = new T.GridHelper(R * 3, 30, 0x334455, 0x222a33); gh.position.set(ctr.x, box.min.y - 0.5, ctr.z); sc.add(gh); }
  let alive = true; const fit = () => { const b = host.getBoundingClientRect(); r.setSize(b.width, b.height, false); cam.aspect = b.width / Math.max(1, b.height); cam.updateProjectionMatrix(); };
  fit(); const ro = new ResizeObserver(fit); ro.observe(host);
  const loop = () => { if (!alive) return; ctl.update(); r.render(sc, cam); requestAnimationFrame(loop); }; loop();
  return {
    size: { x: size.x, y: size.z, z: size.y },
    showDesign(on) { if (grp.userData.design) grp.userData.design.visible = on; },
    view(v) { const d = R * 1.8; const p = v === 'top' ? new T.Vector3(0.001, d, 0.001) : v === 'front' ? new T.Vector3(0, 0, d) : v === 'side' ? new T.Vector3(d, 0, 0) : new T.Vector3(-0.9, 0.75, 1.15).multiplyScalar(R * 1.25); cam.position.copy(ctr).add(p); ctl.target.copy(ctr); },
    close() { alive = false; ro.disconnect(); r.dispose(); host.innerHTML = ''; },
  };
}
