// NERO single-stroke engraving font (our own). Glyphs on a 4 x 6 grid (cap height 6), drawn as polylines.
// Used by the G47 engrave block and by the Engrave CAM operation.
// Format: strokes separated by '|', points "x,y" separated by spaces. Arcs are approximated by short chords.

const G = {
  A: '0,0 2,6 4,0|0.7,2 3.3,2',
  B: '0,0 0,6 3,6 4,5 4,4 3,3 0,3|3,3 4,2 4,1 3,0 0,0',
  C: '4,5 3,6 1,6 0,5 0,1 1,0 3,0 4,1',
  D: '0,0 0,6 2.5,6 4,4.5 4,1.5 2.5,0 0,0',
  E: '4,0 0,0 0,6 4,6|0,3 3,3',
  F: '0,0 0,6 4,6|0,3 3,3',
  G: '4,5 3,6 1,6 0,5 0,1 1,0 3,0 4,1 4,3 2,3',
  H: '0,0 0,6|4,0 4,6|0,3 4,3',
  I: '1,0 3,0|2,0 2,6|1,6 3,6',
  J: '0,1 1,0 2,0 3,1 3,6|2,6 4,6',
  K: '0,0 0,6|4,6 0,2|1.3,3.3 4,0',
  L: '0,6 0,0 4,0',
  M: '0,0 0,6 2,3 4,6 4,0',
  N: '0,0 0,6 4,0 4,6',
  O: '1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,1 1,0',
  P: '0,0 0,6 3,6 4,5 4,4 3,3 0,3',
  Q: '1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,1 1,0|2.5,1.5 4.2,-0.3',
  R: '0,0 0,6 3,6 4,5 4,4 3,3 0,3|2,3 4,0',
  S: '4,5 3,6 1,6 0,5 0,4 1,3 3,3 4,2 4,1 3,0 1,0 0,1',
  T: '0,6 4,6|2,6 2,0',
  U: '0,6 0,1 1,0 3,0 4,1 4,6',
  V: '0,6 2,0 4,6',
  W: '0,6 1,0 2,4 3,0 4,6',
  X: '0,0 4,6|0,6 4,0',
  Y: '0,6 2,3 4,6|2,3 2,0',
  Z: '0,6 4,6 0,0 4,0',
  0: '1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,1 1,0|0.3,0.8 3.7,5.2',
  1: '1,5 2,6 2,0|1,0 3,0',
  2: '0,5 1,6 3,6 4,5 4,4 0,0 4,0',
  3: '0,5 1,6 3,6 4,5 4,4 3,3 1.5,3|3,3 4,2 4,1 3,0 1,0 0,1',
  4: '3,0 3,6 0,2 4,2',
  5: '4,6 0,6 0,3.5 3,3.5 4,2.5 4,1 3,0 1,0 0,1',
  6: '4,5 3,6 1,6 0,5 0,1 1,0 3,0 4,1 4,2 3,3 0,3',
  7: '0,6 4,6 1.5,0',
  8: '1,3 0,4 0,5 1,6 3,6 4,5 4,4 3,3 1,3 0,2 0,1 1,0 3,0 4,1 4,2 3,3',
  9: '0,1 1,0 3,0 4,1 4,5 3,6 1,6 0,5 0,4 1,3 4,3',
  '-': '1,3 3,3', '+': '0.5,3 3.5,3|2,1.5 2,4.5', '=': '0.5,2 3.5,2|0.5,4 3.5,4', '_': '0,-0.5 4,-0.5',
  '.': '1.8,0 2.2,0 2.2,0.4 1.8,0.4 1.8,0', ',': '2.2,0.4 2.2,0 1.6,-1', ':': '2,0.5 2,0.9|2,4 2,4.4',
  '/': '0,0 4,6', '#': '1,0 1.6,6|2.6,0 3.2,6|0,2 4,2|0,4 4,4', '(': '2.5,6 1.5,5 1.2,3 1.5,1 2.5,0', ')': '1.5,6 2.5,5 2.8,3 2.5,1 1.5,0',
  "'": '2,6 2,4.5', '"': '1.3,6 1.3,4.5|2.7,6 2.7,4.5', '*': '2,1.5 2,4.5|0.7,2.2 3.3,3.8|0.7,3.8 3.3,2.2', '&': '4,0 1,4.5 1,5.5 1.5,6 2.5,6 3,5.5 3,4.5 0,2 0,1 1,0 2.5,0 4,2',
  '<': '4,5 0,3 4,1', '>': '0,5 4,3 0,1', '?': '0,5 1,6 3,6 4,5 4,4 2,3 2,1.8|2,0.4 2,0', '!': '2,6 2,1.8|2,0.4 2,0', '%': '0,0 4,6|0.5,5.5 1,5.5 1,5 0.5,5 0.5,5.5|3,1 3.5,1 3.5,0.5 3,0.5 3,1',
  ' ': '',
};
const PARSED = {};
for (const [k, v] of Object.entries(G)) PARSED[k] = v ? v.split('|').map((s) => s.trim().split(/\s+/).map((p) => p.split(',').map(Number))) : [];

export const CAP = 6, ADVANCE = 5.5; // grid units

// Strokes for a text string: [[ [x,y], ... ], ...] in mm, origin at the left of the baseline.
// height = cap height in mm; width (optional) stretches the text to that overall width; spacing scales the advance.
export function textStrokes(text, { height = 5, width = null, spacing = 1, angleDeg = 0 } = {}) {
  const s = height / CAP; const strokes = []; let x = 0; const unknown = new Set();
  for (const ch of String(text).toUpperCase()) {
    const g = PARSED[ch] ?? (unknown.add(ch), PARSED['?']);
    for (const st of g) strokes.push(st.map(([gx, gy]) => [(x + gx) * s, gy * s]));
    x += ADVANCE * spacing;
  }
  const natural = Math.max(0, (x - (ADVANCE * spacing - 4)) * s); // width up to the last glyph's right edge
  const kx = width && natural > 0 ? width / natural : 1;
  const c = Math.cos(angleDeg * Math.PI / 180), sn = Math.sin(angleDeg * Math.PI / 180);
  const out = strokes.map((st) => st.map(([px, py]) => { const qx = px * kx; return [qx * c - py * sn, qx * sn + py * c]; }));
  return { strokes: out, width: natural * kx, height, unknown: [...unknown] };
}
export const GLYPHS = Object.keys(G);
