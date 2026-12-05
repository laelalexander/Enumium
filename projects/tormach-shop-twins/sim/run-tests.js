// Headless test suite for the shop twins: node sim/run-tests.js  ->  sim/results/latest.json
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { runScenarios } from './js/tests.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const machines = JSON.parse(fs.readFileSync(path.join(here, 'data/machines.json'), 'utf8')).machines;
const schema = JSON.parse(fs.readFileSync(path.join(here, 'data/machine-state.schema.json'), 'utf8'));
const index = JSON.parse(fs.readFileSync(path.join(here, 'programs/index.json'), 'utf8'));
const programs = {};
for (const p of index.programs) if (p.demo) programs[p.machine] = fs.readFileSync(path.join(here, 'programs', p.file), 'utf8');
const res = runScenarios(machines, programs, schema);
fs.mkdirSync(path.join(here, 'results'), { recursive: true });
fs.writeFileSync(path.join(here, 'results/latest.json'), JSON.stringify(res, null, 1));
for (const t of res.tests) console.log(`${t.result.toUpperCase().padEnd(4)} ${t.name}  -  ${t.detail ?? ''}${t.margin ? '  [' + t.margin + ']' : ''}`);
console.log(`\n${res.passed}/${res.tests.length} passed`);
process.exit(res.failed ? 1 : 0);
