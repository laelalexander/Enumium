// Nero Machine Logic - design sweep: read each STEP file, pick the machine, plan, build, run the interpreter and check
// every setup against the part. Usage: git ls-files '*.step' | node sim/tools/design-sweep.mjs
// One line per file: kind, machine, time, and per setup ok/ERR, safe/GOUGE, clean/LEFT. NOFIT = no shop machine fits.
import fs from 'fs';
const B = new URL('../js/', import.meta.url).href;
const { readStepModel } = await import(B+'design/step.js');
const { analyseDesign, millFeatures } = await import(B+'design/features.js');
const { designToJobs, suggestMachines, analyseFor } = await import(B+'design/plan.js');
const { checkAgainstPart, leftover } = await import(B+'design/verify.js');
const { buildProgram } = await import(B+'cam/ops.js');
const { interpret } = await import(B+'core/gcode.js');
const { setupWcs } = await import(B+'cam/demo.js');
const { defaultTools } = await import(B+'core/controller.js');
const machines = JSON.parse(fs.readFileSync(new URL('../data/machines.json', import.meta.url))).machines;
const FNS = JSON.parse(fs.readFileSync(new URL('../data/machine-functions.json', import.meta.url)));
const files = fs.readFileSync(0,'utf8').trim().split('\n');
for (const f of files) {
  const name = f;
  try {
    const t0 = Date.now();
    const model = readStepModel(fs.readFileSync(f,'utf8')); const d = analyseDesign(model);
    const mat = d.cls.kind==='sheet' ? 'Mild steel 1018/A36' : 'Aluminium 6061-T6';
    const sug = suggestMachines(d, machines, mat); const pick = sug.find(s=>s.ok);
    if (!pick) { console.log('NOFIT', name, d.cls.kind, sug[0].why); continue; }
    const m = machines.find(x=>x.id===pick.id);
    const d2 = m.family==='lathe' ? d : analyseFor((o) => analyseDesign(model, o), m, mat); let fB; const r = designToJobs(d2.cls.kind==='turned'?d:d2, m, defaultTools(m), { name:'X', material: mat, analyseB: d2.analyseB ? () => (fB = d2.analyseB()) : null });
    const res = [];
    for (const j of r.jobs) {
      const tools = { ...defaultTools(m), ...j.tools }; const p = buildProgram(j, m, tools, FNS.machines?.[m.id] ?? {});
      const wcs = {}; const w = setupWcs(m, wcs, j); const it = interpret(p.text, m, { tools, wcs });
      let s = `${j.setup}:${it.errors.length?'ERR '+it.errors[0].msg.slice(0,60):'ok'}`;
      if (p.warnings.length) s += ` W(${p.warnings.map(x=>x.slice(0,50)).join('/')})`;
      if (m.family==='mill'||m.family==='router') {
        const dd = m.family==='lathe'?d:d2; const bands = (j.frame==='B'?fB:dd).bands; const tw = (q,t)=>[q.X-w.X, q.Y-w.Y, q.Z-w.Z-(tools[t]?.length??0)]; const rad = (t)=> (tools[t]?.diameter??0)/2;
        const chk = checkAgainstPart(it.moves, bands, tw, rad);
        s += chk.ok ? ' safe' : ` GOUGE x${chk.hits.length} L${chk.hits[0].line} T${chk.hits[0].tool} ${chk.hits[0].type} by ${chk.hits[0].by} at ${chk.hits[0].at}`;
        if (j.floor !== undefined) { const lo = leftover(it.moves, bands, j.stock, tw, rad, { floor: j.floor }); s += lo.ok ? ' clean' : ` LEFT ${(100*lo.bad/lo.cells).toFixed(1)}% max ${lo.worst} at ${lo.at}`; }
      }
      res.push(s);
    }
    console.log(d.cls.kind.padEnd(9), m.id.padEnd(9), ((Date.now()-t0)+'ms').padEnd(8), name, '|', res.join(' || '));
  } catch (e) { console.log('FAIL     ', name, e.message.slice(0,120)); }
}
