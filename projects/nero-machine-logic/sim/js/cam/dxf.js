// NERO CAM - DXF import (ASCII DXF R12..R2018): LINE, ARC, CIRCLE, LWPOLYLINE and POLYLINE (with bulges),
// chained into contours. Units from $INSUNITS (1 = inch, 4 = mm, none = mm). Output in mm, plane elements in
// the comp.js format so the same offset code cuts them.

import { chainArea, reverseChain, dist } from '../core/comp.js';

export function parseDxf(text) {
  const raw = text.split(/\r?\n/); const pairs = [];
  for (let i = 0; i + 1 < raw.length; i += 2) pairs.push([parseInt(raw[i].trim(), 10), raw[i + 1].trim()]);
  let scale = 1; const ents = []; let i = 0; let section = null;
  const units = pairs.findIndex(([c, v]) => c === 9 && v === '$INSUNITS');
  if (units >= 0 && pairs[units + 1]?.[0] === 70) { const u = +pairs[units + 1][1]; scale = u === 1 ? 25.4 : u === 2 ? 304.8 : u === 5 ? 10 : u === 6 ? 1000 : 1; }
  while (i < pairs.length) {
    const [c, v] = pairs[i];
    if (c === 0 && v === 'SECTION') { section = pairs[i + 1]?.[1]; i += 2; continue; }
    if (c === 0 && v === 'ENDSEC') { section = null; i++; continue; }
    if (section === 'ENTITIES' && c === 0) {
      const type = v; const d = { type, codes: [] }; i++;
      while (i < pairs.length && pairs[i][0] !== 0) { d.codes.push(pairs[i]); i++; }
      if (type === 'POLYLINE') { // collect VERTEX entities until SEQEND
        d.verts = [];
        while (i < pairs.length && pairs[i][1] !== 'SEQEND') {
          if (pairs[i][0] === 0 && pairs[i][1] === 'VERTEX') { const vv = []; i++; while (i < pairs.length && pairs[i][0] !== 0) { vv.push(pairs[i]); i++; } d.verts.push(vv); } else i++;
        }
      }
      ents.push(d); continue;
    }
    i++;
  }
  const g = (codes, k, def = 0) => { const p = codes.find(([c]) => c === k); return p ? parseFloat(p[1]) : def; };
  const els = []; const circles = []; const skipped = {};
  const bulgeEl = (a, b, bulge) => {
    if (Math.abs(bulge) < 1e-9) return { type: 'line', a, b };
    const th = 4 * Math.atan(bulge); const chord = dist(a, b); const r = Math.abs(chord / (2 * Math.sin(th / 2)));
    const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; const h = Math.sqrt(Math.max(0, r * r - chord * chord / 4));
    const dx = (b[0] - a[0]) / chord, dy = (b[1] - a[1]) / chord; const s = (bulge > 0 ? 1 : -1) * (Math.abs(th) > Math.PI ? -1 : 1);
    const c = [mid[0] - dy * h * s, mid[1] + dx * h * s];
    return { type: 'arc', a, b, c, r, cw: bulge < 0 };
  };
  for (const e of ents) {
    const k = e.codes;
    if (e.type === 'LINE') els.push({ type: 'line', a: [g(k, 10) * scale, g(k, 20) * scale], b: [g(k, 11) * scale, g(k, 21) * scale] });
    else if (e.type === 'CIRCLE') circles.push({ c: [g(k, 10) * scale, g(k, 20) * scale], r: g(k, 40) * scale });
    else if (e.type === 'ARC') {
      const c = [g(k, 10) * scale, g(k, 20) * scale], r = g(k, 40) * scale, a0 = g(k, 50) * Math.PI / 180, a1 = g(k, 51) * Math.PI / 180;
      els.push({ type: 'arc', c, r, cw: false, a: [c[0] + r * Math.cos(a0), c[1] + r * Math.sin(a0)], b: [c[0] + r * Math.cos(a1), c[1] + r * Math.sin(a1)] });
    } else if (e.type === 'LWPOLYLINE' || e.type === 'POLYLINE') {
      let pts = [];
      if (e.type === 'LWPOLYLINE') { let cur = null; for (const [c, v] of k) { if (c === 10) { cur = { x: +v * scale, y: 0, b: 0 }; pts.push(cur); } else if (c === 20 && cur) cur.y = +v * scale; else if (c === 42 && cur) cur.b = +v; } }
      else pts = e.verts.map((vv) => ({ x: g(vv, 10) * scale, y: g(vv, 20) * scale, b: g(vv, 42) }));
      const closed = (g(k, 70) & 1) === 1;
      for (let j = 0; j < pts.length - 1 + (closed ? 1 : 0); j++) { const p = pts[j], q = pts[(j + 1) % pts.length]; if (dist([p.x, p.y], [q.x, q.y]) > 1e-9) els.push(bulgeEl([p.x, p.y], [q.x, q.y], p.b)); }
    } else skipped[e.type] = (skipped[e.type] ?? 0) + 1;
  }
  const chains = chainElements(els);
  for (const c of circles) chains.push({ els: circleChain(c.c, c.r), closed: true, circle: c });
  for (const ch of chains) ch.area = ch.closed ? chainArea(ch.els) : 0;
  const bb = bounds(chains);
  return { chains, circles, skipped, scale, bounds: bb };
}

export function circleChain(c, r, startAngle = 0, cw = false) {
  const p = [c[0] + r * Math.cos(startAngle), c[1] + r * Math.sin(startAngle)], q = [c[0] - r * Math.cos(startAngle), c[1] - r * Math.sin(startAngle)];
  return [{ type: 'arc', a: p, b: q, c, r, cw }, { type: 'arc', a: q, b: p, c, r, cw }];
}

// Join loose elements end to end (tolerance tol mm) into chains; closed when the ends meet.
export function chainElements(els, tol = 0.01) {
  const left = els.slice(); const chains = [];
  const flip = (e) => (e.type === 'line' ? { ...e, a: e.b, b: e.a } : { ...e, a: e.b, b: e.a, cw: !e.cw });
  while (left.length) {
    const ch = [left.shift()]; let grew = true;
    while (grew) {
      grew = false;
      const head = ch[0].a, tail = ch[ch.length - 1].b;
      if (dist(head, tail) < tol && ch.length > 1) break;
      for (let i = 0; i < left.length; i++) {
        const e = left[i];
        if (dist(e.a, tail) < tol) { ch.push({ ...e, a: tail }); left.splice(i, 1); grew = true; break; }
        if (dist(e.b, tail) < tol) { ch.push({ ...flip(e), a: tail }); left.splice(i, 1); grew = true; break; }
        if (dist(e.b, head) < tol) { ch.unshift({ ...e, b: head }); left.splice(i, 1); grew = true; break; }
        if (dist(e.a, head) < tol) { ch.unshift({ ...flip(e), b: head }); left.splice(i, 1); grew = true; break; }
      }
    }
    const closed = dist(ch[0].a, ch[ch.length - 1].b) < tol;
    if (closed) ch[ch.length - 1] = { ...ch[ch.length - 1], b: ch[0].a };
    chains.push({ els: ch, closed });
  }
  return chains;
}

export function bounds(chains) {
  const lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
  for (const c of chains) for (const e of c.els) for (const p of e.type === 'arc' ? [e.a, e.b, [e.c[0] - e.r, e.c[1] - e.r], [e.c[0] + e.r, e.c[1] + e.r]] : [e.a, e.b]) { lo[0] = Math.min(lo[0], p[0]); lo[1] = Math.min(lo[1], p[1]); hi[0] = Math.max(hi[0], p[0]); hi[1] = Math.max(hi[1], p[1]); }
  return { min: lo, max: hi };
}

// Point-in-chain test (ray cast on a tessellation) - used to tell holes from outer contours
export function pointInChain(p, els) {
  const pts = []; for (const e of els) { if (e.type === 'line') pts.push(e.a); else { const n = 24; let t0 = Math.atan2(e.a[1] - e.c[1], e.a[0] - e.c[0]), t1 = Math.atan2(e.b[1] - e.c[1], e.b[0] - e.c[0]); let s = t1 - t0; if (e.cw) { if (s >= 0) s -= 2 * Math.PI; } else if (s <= 0) s += 2 * Math.PI; for (let k = 0; k < n; k++) pts.push([e.c[0] + e.r * Math.cos(t0 + s * k / n), e.c[1] + e.r * Math.sin(t0 + s * k / n)]); } }
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) { const [xi, yi] = pts[i], [xj, yj] = pts[j]; if ((yi > p[1]) !== (yj > p[1]) && p[0] < (xj - xi) * (p[1] - yi) / (yj - yi) + xi) inside = !inside; }
  return inside;
}

// Orient a closed chain: dir 'cw' or 'ccw'
export function orient(els, dir) { const ccw = chainArea(els) > 0; return (dir === 'ccw') === ccw ? els : reverseChain(els); }
