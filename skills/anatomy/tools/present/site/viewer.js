// Interactive 3D model for the presentation: real loading progress, plain errors with Try again,
// orbit / zoom, click a part to name it, parts list, explode slider, auto-turn. Relative paths only.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const MB = n => (n / 1048576).toFixed(n > 10485760 ? 0 : 1);
const STALL_MS = 40000;

export async function mountViewer(host, model) {
  host.innerHTML = `<div class="v3d"><div class="vload"><div class="st">Loading the 3D engine…</div><div class="bar"><i></i></div><div class="sub"></div></div></div>`;
  const box = host.firstElementChild, load = box.querySelector('.vload');
  const say = (t, frac, sub = '') => { load.querySelector('.st').textContent = t; load.querySelector('.bar i').style.width = Math.round(100 * Math.max(0, Math.min(1, frac))) + '%'; load.querySelector('.sub').textContent = sub; };
  const fail = (msg) => {
    load.classList.add('err'); load.style.display = '';
    load.innerHTML = `<div class="st">${esc(msg)}</div><button>Try again</button>`;
    load.querySelector('button').onclick = () => mountViewer(host, model);
  };
  const probe = document.createElement('canvas');
  if (!(probe.getContext('webgl2') || probe.getContext('webgl'))) return fail('This browser has 3D graphics (WebGL) turned off, so the model cannot be shown. The pictures and drawings below still work.');

  let THREE, OrbitControls, GLTFLoader, RoomEnvironment, toCreasedNormals;
  try {
    say('Loading the 3D engine…', 0.05);
    THREE = await import('three');
    ({ OrbitControls } = await import('three/addons/controls/OrbitControls.js'));
    ({ GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js'));
    ({ RoomEnvironment } = await import('three/addons/environments/RoomEnvironment.js'));
    ({ toCreasedNormals } = await import('three/addons/utils/BufferGeometryUtils.js'));
  } catch (e) { return fail('The 3D engine files did not load (' + (e.message || e) + '). Check the connection and try again.'); }

  // ---- download with real byte progress and a stall timeout
  let buf;
  try {
    const total = model.bytes || 0;
    const ctl = new AbortController();
    let stall = setTimeout(() => ctl.abort(), STALL_MS);
    const r = await fetch(model.file, { signal: ctl.signal, cache: 'force-cache' });
    if (!r.ok) throw new Error(`the model file answered HTTP ${r.status}`);
    const len = +r.headers.get('content-length') || total;
    if (r.body && r.body.getReader) {
      const rd = r.body.getReader(); const chunks = []; let got = 0;
      for (;;) {
        const { done, value } = await rd.read();
        if (done) break;
        chunks.push(value); got += value.length;
        clearTimeout(stall); stall = setTimeout(() => ctl.abort(), STALL_MS);
        say('Downloading the 3D model…', 0.1 + 0.75 * (len ? got / len : 0.5), len ? `${MB(got)} of ${MB(len)} MB` : `${MB(got)} MB`);
      }
      const u8 = new Uint8Array(got); let o = 0; for (const c of chunks) { u8.set(c, o); o += c.length; }
      buf = u8.buffer;
    } else buf = await r.arrayBuffer();
    clearTimeout(stall);
  } catch (e) {
    return fail(e.name === 'AbortError' ? 'The 3D model stopped downloading (no data for 40 seconds). Check the connection and try again.' : 'The 3D model could not be downloaded: ' + (e.message || e) + '.');
  }

  // ---- scene
  say('Preparing the scene…', 0.9);
  await new Promise(r => setTimeout(r, 20));
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  box.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;
  const cam = new THREE.PerspectiveCamera(35, 1, 0.001, 1000);
  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = true; controls.dampingFactor = 0.08; controls.autoRotate = true; controls.autoRotateSpeed = 0.6;
  const key = new THREE.DirectionalLight(0xffffff, 1.6); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004;
  scene.add(key, new THREE.HemisphereLight(0xffffff, 0x404040, 0.35));

  let gltf;
  try { gltf = await new GLTFLoader().parseAsync(buf, ''); }
  catch (e) { renderer.dispose(); renderer.domElement.remove(); return fail('The 3D model file is damaged or not a model: ' + (e.message || e) + '.'); }
  const root = gltf.scene;
  const meshes = [];
  root.traverse(o => {
    if (!o.isMesh) return;
    if (!o.geometry.attributes.normal) { try { o.geometry = toCreasedNormals(o.geometry, THREE.MathUtils.degToRad(32)); } catch { o.geometry.computeVertexNormals(); } }
    o.castShadow = true; o.receiveShadow = true;
    const m = o.material;
    if (m) { m.side = THREE.DoubleSide; if (m.transparent) { m.depthWrite = false; } m.envMapIntensity = 1.0; }
    meshes.push(o);
  });
  const holder = new THREE.Group(); holder.add(root);
  if (String(model.up || 'y').toLowerCase() === 'z') root.rotation.x = -Math.PI / 2; // CAD frame, Z up
  scene.add(holder);
  holder.updateMatrixWorld(true);

  // centre on the floor
  const bb = new THREE.Box3().setFromObject(holder);
  const size = bb.getSize(new THREE.Vector3()), ctr = bb.getCenter(new THREE.Vector3());
  holder.position.sub(new THREE.Vector3(ctr.x, bb.min.y, ctr.z));
  holder.updateMatrixWorld(true);
  const R = Math.max(size.length() / 2, 1e-3);
  const ground = new THREE.Mesh(new THREE.CircleGeometry(R * 4, 64), new THREE.ShadowMaterial({ opacity: 0.28 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  key.position.set(R * 1.6, R * 3, R * 1.2); key.target.position.set(0, 0, 0); scene.add(key.target);
  const sc = key.shadow.camera; sc.left = sc.bottom = -R * 1.6; sc.right = sc.top = R * 1.6; sc.near = R * 0.1; sc.far = R * 8; sc.updateProjectionMatrix();
  const look = new THREE.Vector3(0, size.y / 2, 0);
  const home = () => { const d = R / Math.sin(THREE.MathUtils.degToRad(cam.fov / 2)) * (cam.aspect < 1 ? 1 / cam.aspect : 1) * 1.2; cam.position.copy(look).add(new THREE.Vector3(0.62, 0.38, 0.69).normalize().multiplyScalar(d)); controls.target.copy(look); cam.near = R / 200; cam.far = R * 50; cam.updateProjectionMatrix(); controls.update(); };
  cam.aspect = (box.clientWidth || 1) / (box.clientHeight || 1);
  home();
  controls.minDistance = R * 0.15; controls.maxDistance = R * 8;

  // part records: the generator's list (names, buy/build) matched to mesh nodes by name
  const meta = new Map((model.parts || []).map(p => [p.node, p]));
  const nodeOf = o => { let x = o; while (x && x !== root) { if (meta.has(x.name)) return x; x = x.parent; } return o; };
  const parts = [];
  const seen = new Set();
  for (const m of meshes) {
    const n = nodeOf(m); if (seen.has(n)) continue; seen.add(n);
    const p = meta.get(n.name) || { name: (n.name || 'Part').replace(/_/g, ' ') };
    const wb = new THREE.Box3().setFromObject(n), wc = wb.getCenter(new THREE.Vector3());
    const parentInv = new THREE.Matrix4().copy(n.parent.matrixWorld).invert();
    const dirW = wc.clone().sub(new THREE.Vector3(0, size.y / 2, 0));
    const a = wc.clone().applyMatrix4(parentInv), b = wc.clone().add(dirW).applyMatrix4(parentInv);
    parts.push({ obj: n, info: p, base: n.position.clone(), dir: b.sub(a) });
  }

  // ---- UI
  load.style.display = 'none';
  box.insertAdjacentHTML('beforeend', `<div class="vhint">Drag to turn · scroll to zoom · click a part</div><div class="vlabel" id="vl"></div>
    <div class="vparts"><div class="hd"><span>Parts (${parts.length})</span><button class="vbtn" data-a="close">×</button></div><input placeholder="Find a part…"><div class="lst"></div></div>
    <div class="vbar"><button class="vbtn" data-a="parts">☰ Parts</button><button class="vbtn on" data-a="spin">⟳ Turn</button>
      ${parts.length > 1 ? `<label class="vbtn">Explode <input type="range" min="0" max="100" value="0"></label>` : ''}
      <button class="vbtn" data-a="home">Reset view</button><button class="vbtn" data-a="full" style="margin-left:auto">⤢ Full screen</button></div>`);
  const label = box.querySelector('#vl'), drawer = box.querySelector('.vparts'), lst = drawer.querySelector('.lst');
  const kindTxt = k => k === 'buy' ? 'Purchased' : k === 'build' ? 'Made in-house' : '';
  lst.innerHTML = parts.map((p, i) => `<div class="p" data-i="${i}">${esc(p.info.name)}<small>${esc(p.info.kind === 'buy' ? 'buy' : p.info.kind === 'build' ? 'make' : '')}</small></div>`).join('');
  drawer.querySelector('input').oninput = e => { const q = e.target.value.toLowerCase(); lst.querySelectorAll('.p').forEach(el => el.style.display = el.textContent.toLowerCase().includes(q) ? '' : 'none'); };

  let sel = null;
  const glow = new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#d0a24c');
  function select(p) {
    if (sel) sel.obj.traverse(o => { if (o.isMesh && o.userData.em) { o.material.emissive.copy(o.userData.em); o.material.emissiveIntensity = o.userData.ei; } });
    sel = p;
    lst.querySelectorAll('.p').forEach(el => el.classList.toggle('on', parts[+el.dataset.i] === p));
    if (!p) { label.classList.remove('on'); return; }
    p.obj.traverse(o => { if (o.isMesh && o.material.emissive) { if (!o.userData.em) { o.material = o.material.clone(); o.userData.em = o.material.emissive.clone(); o.userData.ei = o.material.emissiveIntensity; } o.material.emissive.copy(glow); o.material.emissiveIntensity = 0.45; } });
    const i = p.info;
    label.innerHTML = `<b>${esc(i.name)}</b>${[kindTxt(i.kind), i.category, i.material].filter(Boolean).map(x => `<div class="k">${esc(x)}</div>`).join('')}`;
    label.classList.add('on');
  }
  lst.onclick = e => { const el = e.target.closest('.p'); if (!el) return; const p = parts[+el.dataset.i]; select(p); const c = new THREE.Box3().setFromObject(p.obj).getCenter(new THREE.Vector3()); controls.target.lerp(c, 0.7); controls.autoRotate = false; spinBtn.classList.remove('on'); };

  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
  let down = null;
  renderer.domElement.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; controls.autoRotate = false; spinBtn.classList.remove('on'); });
  renderer.domElement.addEventListener('pointerup', e => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect();
    ptr.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ptr, cam);
    const hit = ray.intersectObjects(meshes, false)[0];
    select(hit ? parts.find(p => { let x = hit.object; while (x) { if (x === p.obj) return true; x = x.parent; } return false; }) || null : null);
  });
  const spinBtn = box.querySelector('[data-a=spin]');
  box.querySelector('.vbar').onclick = e => {
    const a = e.target.closest('[data-a]')?.dataset.a;
    if (a === 'spin') { controls.autoRotate = !controls.autoRotate; spinBtn.classList.toggle('on', controls.autoRotate); }
    if (a === 'home') { home(); select(null); }
    if (a === 'parts') drawer.classList.toggle('on');
    if (a === 'full') { const el = host; (document.fullscreenElement ? document.exitFullscreen() : (el.requestFullscreen || el.webkitRequestFullscreen).call(el)); }
  };
  drawer.querySelector('[data-a=close]').onclick = () => drawer.classList.remove('on');
  const ex = box.querySelector('.vbar input[type=range]');
  if (ex) ex.oninput = () => { const t = ex.value / 100 * 0.9; for (const p of parts) p.obj.position.copy(p.base).addScaledVector(p.dir, t); };

  // ---- render loop (paused when off screen)
  let vis = true;
  new IntersectionObserver(es => { vis = es[0].isIntersecting; }).observe(host);
  const fit = () => { const w = box.clientWidth, h = box.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); };
  new ResizeObserver(fit).observe(box); fit();
  renderer.setAnimationLoop(() => { if (!vis) return; controls.update(); renderer.render(scene, cam); });
}
