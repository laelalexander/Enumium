// Headless test run: node run-tests.js  (writes results/latest.json)
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { runSuite } from './js/tests.js';
const here = path.dirname(fileURLToPath(import.meta.url));
const machines = JSON.parse(fs.readFileSync(path.join(here, 'data/machines.json'), 'utf8')).machines;
const index = JSON.parse(fs.readFileSync(path.join(here, 'programs/index.json'), 'utf8'));
const progs = {}; for (const p of index.programs) progs[p.file] = fs.readFileSync(path.join(here, 'programs', p.file), 'utf8');
const functions = JSON.parse(fs.readFileSync(path.join(here, 'data/machine-functions.json'), 'utf8'));
const dIndex = JSON.parse(fs.readFileSync(path.join(here, 'designs/index.json'), 'utf8'));
const designs = {}; for (const d of dIndex.designs) designs[d.file] = fs.readFileSync(path.join(here, 'designs', d.file), 'utf8');
const t0 = Date.now();
const r = runSuite(machines, progs, { ...index, designs: dIndex.designs }, functions, designs);
for (const t of r.tests) console.log(`${t.result === 'pass' ? 'PASS' : 'FAIL'}  ${t.name}${t.detail ? '  - ' + t.detail : ''}`);
console.log(`\n${r.passed} of ${r.tests.length} passed in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
fs.mkdirSync(path.join(here, 'results'), { recursive: true });
fs.writeFileSync(path.join(here, 'results/latest.json'), JSON.stringify(r, null, 1));
process.exit(r.failed ? 1 : 0);
