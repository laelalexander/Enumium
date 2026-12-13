// 3MF reader for the Anatomy viewers. three.js's ThreeMFLoader only reads a 3MF whose meshes all sit in the
// root model file, so it crashes ("reading 'mesh'") on slicer project files: Bambu Studio, Orca and PrusaSlicer
// keep each part in 3D/Objects/*.model and point at it from the root with a production-extension component
// (p:path). This reader follows those components across model files, applies every component and build-item
// transform, skips objects that are not printable geometry, and throws a plain message when there is no mesh.
import * as THREE from 'three';
import { unzipSync, strFromU8 } from 'three/addons/libs/fflate.module.js';

const PROD = 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06';
const UNIT = { micron: 0.001, millimeter: 1, centimeter: 10, inch: 25.4, foot: 304.8, meter: 1000 };
const kids = (el, name) => el ? [...el.children].filter(c => c.localName === name) : [];
const kid = (el, name) => kids(el, name)[0] || null;
const abs = p => '/' + String(p || '').replace(/\\/g, '/').replace(/^\/+/, '');

// 3MF matrices are "m00 m01 m02 m10 m11 m12 m20 m21 m22 m30 m31 m32" for row vectors (translation last).
function xf(s) {
  const m = new THREE.Matrix4();
  const v = String(s || '').trim().split(/\s+/).map(Number);
  if (v.length !== 12 || v.some(n => !Number.isFinite(n))) return m;
  return m.set(v[0], v[3], v[6], v[9], v[1], v[4], v[7], v[10], v[2], v[5], v[8], v[11], 0, 0, 0, 1);
}

function meshGeometry(meshEl) {
  const vs = meshEl.getElementsByTagNameNS('*', 'vertex'), ts = meshEl.getElementsByTagNameNS('*', 'triangle');
  if (!vs.length || !ts.length) return null;
  const pos = new Float32Array(vs.length * 3);
  for (let i = 0; i < vs.length; i++) { const v = vs[i]; pos[i * 3] = +v.getAttribute('x'); pos[i * 3 + 1] = +v.getAttribute('y'); pos[i * 3 + 2] = +v.getAttribute('z'); }
  const idx = new Uint32Array(ts.length * 3);
  let n = 0;
  for (let i = 0; i < ts.length; i++) {
    const t = ts[i], a = +t.getAttribute('v1'), b = +t.getAttribute('v2'), c = +t.getAttribute('v3');
    if (a < vs.length && b < vs.length && c < vs.length) { idx[n++] = a; idx[n++] = b; idx[n++] = c; }
  }
  if (!n) return null;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(new THREE.BufferAttribute(n === idx.length ? idx : idx.slice(0, n), 1));
  g.computeVertexNormals();
  return g;
}

// buf: the .3mf bytes. material: () => THREE.Material (one is made per file and shared by its meshes).
export function parse3MF(buf, material = () => new THREE.MeshStandardMaterial({ color: 0x9fb4d9 })) {
  let zip;
  try { zip = unzipSync(new Uint8Array(buf)); } catch { throw new Error('this 3MF is not a readable zip archive'); }
  const dp = new DOMParser(), docs = {};
  for (const name of Object.keys(zip)) {
    if (!/\.model$/i.test(name)) continue;
    const d = dp.parseFromString(strFromU8(zip[name]), 'application/xml');
    if (!d.getElementsByTagName('parsererror').length && d.documentElement?.localName === 'model') docs[abs(name)] = d;
  }
  const names = Object.keys(docs);
  if (!names.length) throw new Error(/\.gcode$/im.test(Object.keys(zip).join('\n')) ? 'this 3MF holds sliced G-code, not a 3D model' : 'this 3MF has no 3D model inside');

  // Root model: the start part named in _rels/.rels, else the usual 3D/3dmodel.model.
  let root = null;
  const rels = zip['_rels/.rels'];
  if (rels) {
    const r = dp.parseFromString(strFromU8(rels), 'application/xml');
    for (const el of r.getElementsByTagNameNS('*', 'Relationship')) if (/3dmodel$/i.test(el.getAttribute('Type') || '') && docs[abs(el.getAttribute('Target'))]) { root = abs(el.getAttribute('Target')); break; }
  }
  root = root || names.find(n => /^\/3d\/3dmodel\.model$/i.test(n)) || names.find(n => !/\/objects\//i.test(n)) || names[0];

  const unit = UNIT[docs[root].documentElement.getAttribute('unit') || 'millimeter'] ?? 1;
  const objects = {};   // "path#id" -> <object>
  for (const [p, d] of Object.entries(docs)) {
    const res = kid(d.documentElement, 'resources');
    for (const o of kids(res, 'object')) objects[p + '#' + o.getAttribute('id')] = o;
  }

  const group = new THREE.Group(), mat = material(), geos = new Map();
  let missing = 0;
  function place(path, id, m, depth, stack) {
    const key = path + '#' + id, o = objects[key];
    if (!o || depth > 32 || stack.has(key)) { missing++; return; }
    const type = (o.getAttribute('type') || 'model').toLowerCase();
    if (type === 'other' || type === 'support') return;   // modifiers, support blockers and painted helpers, not the part
    const meshEl = kid(o, 'mesh');
    if (meshEl) {
      if (!geos.has(key)) geos.set(key, meshGeometry(meshEl));
      const g = geos.get(key);
      if (g) { const mesh = new THREE.Mesh(g, mat); mesh.name = o.getAttribute('name') || ''; mesh.matrixAutoUpdate = false; mesh.matrix.copy(m); group.add(mesh); }
    }
    const next = new Set(stack).add(key);
    for (const c of kids(kid(o, 'components'), 'component')) {
      const cp = c.getAttributeNS(PROD, 'path') || c.getAttribute('p:path');
      place(cp ? abs(cp) : path, c.getAttribute('objectid'), m.clone().multiply(xf(c.getAttribute('transform'))), depth + 1, next);
    }
  }

  const top = new THREE.Matrix4().makeScale(unit, unit, unit);
  const items = kids(kid(docs[root].documentElement, 'build'), 'item');
  if (items.length) {
    for (const it of items) {
      const ip = it.getAttributeNS(PROD, 'path') || it.getAttribute('p:path');
      place(ip ? abs(ip) : root, it.getAttribute('objectid'), top.clone().multiply(xf(it.getAttribute('transform'))), 0, new Set());
    }
  } else {
    // No build list: show the root's objects that no other object uses as a component.
    const used = new Set();
    for (const o of Object.values(objects)) for (const c of o.getElementsByTagNameNS('*', 'component')) used.add(c.getAttribute('objectid'));
    for (const o of kids(kid(docs[root].documentElement, 'resources'), 'object')) if (!used.has(o.getAttribute('id'))) place(root, o.getAttribute('id'), top.clone(), 0, new Set());
  }
  if (!group.children.length) throw new Error(missing ? 'this 3MF points to parts that are not inside the file' : 'this 3MF has no mesh geometry to show');
  group.updateMatrixWorld(true);
  return group;
}
