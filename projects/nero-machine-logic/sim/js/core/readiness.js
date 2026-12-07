// Nero Machine Logic - is this machine ready to run this job? One list per machine, in the order an operator
// works through it at the machine: power, air, E-stop and reset, guards, oil, home, then the job's own needs
// (material, tools, cutting fluid, dust collection) and the loaded program.
// Each item: { key, label, state: 'ok'|'todo'|'warn'|'na', detail, action?, check? }
//   action: a button the console offers ('power', 'reset', 'oiled', 'home', 'load')
//   check:  something only the operator can see; ticked by hand in the console (ctx.checks[key])
import { materialClass } from '../cam/feeds.js';

export function readiness(c, ctx = {}) {
  const m = c.m; const fn = c.fn ?? {}; const sv = fn.services ?? {}; const job = ctx.job ?? null; const ticks = ctx.checks ?? {};
  const out = []; const add = (it) => { out.push(it); return it; };
  const ticked = (key, label, detail, need = true) => add({ key, label, detail, check: true, state: !need ? 'na' : ticks[key] ? 'ok' : 'todo' });

  add({ key: 'power', label: 'Main power on', detail: c.power ? 'Controller running' : `Switch on the ${sv.power_switch ?? 'main power switch'}`, state: c.power ? 'ok' : 'todo', action: c.power ? null : 'power' });
  if (sv.air) {
    if (sv.air.required) ticked('air', 'Compressed air on', `${sv.air.what}${sv.air.note ? ` (${sv.air.note})` : ''}`);
    else add({ key: 'air', label: 'Air and plasma cutter', detail: sv.air.note ?? sv.air.what, state: 'na' });
  }
  const open = c.chainOpen ? c.chainOpen() : [];
  const live = c.power && !['ESTOP', 'OFF'].includes(c.mode) && !open.length;
  add({ key: 'estop', label: 'E-stop released, drives on', detail: !c.power ? 'After power on' : open.length ? `Not OK: ${open.join(', ')}` : live ? 'Safety chain closed' : 'Twist the E-stop out, then press Reset',
    state: live ? 'ok' : 'todo', action: c.power && !live ? 'reset' : null });
  if ('door' in c.safety) add({ key: 'door', label: 'Enclosure door closed', detail: c.safety.door ? 'Interlock closed' : 'Close the door', state: c.safety.door ? 'ok' : 'todo' });
  if ('chuck_guard' in c.safety) add({ key: 'chuck_guard', label: 'Chuck guard closed', detail: c.safety.chuck_guard ? 'Guard closed' : 'Close the chuck guard', state: c.safety.chuck_guard ? 'ok' : 'todo' });
  if ('breakaway' in c.safety) add({ key: 'breakaway', label: 'Torch breakaway seated', detail: c.safety.breakaway ? 'Seated' : 'Reseat the torch', state: c.safety.breakaway ? 'ok' : 'todo' });

  const lu = fn.lubrication;
  if (lu?.kind === 'manual oiler') add({ key: 'oil', label: 'Way oil', detail: !c.power ? `After power on: ${lu.how}` : c.lube?.due ? `Due (${c.lube.due}): ${lu.how} Oil: ${lu.oil}.` : `Done. Next in ${Math.max(0, (c.lube.interval_s - c.lube.run_s) / 3600).toFixed(1)} h of running. Oil: ${lu.oil}.`,
    state: !c.power || c.lube?.due ? 'todo' : 'ok', action: c.power && c.lube?.due ? 'oiled' : null, assumed: !!lu.assumed });
  else if (lu?.kind === 'grease') add({ key: 'oil', label: 'Grease (ball screws and rails)', detail: `${lu.how} Grease: ${lu.oil}.`, state: 'ok', schedule: lu.schedule });

  add({ key: 'home', label: 'Machine homed', detail: c.homed ? 'All axes referenced' : 'Press Home all (after Reset)', state: c.homed ? 'ok' : 'todo', action: c.homed || !live ? null : 'home' });
  if (sv.warm_up) add({ key: 'warmup', label: 'Spindle warm-up', detail: sv.warm_up, state: 'na' });

  if (job) {
    const st = job.stock; const size = st ? (st.diameter ? `bar ${st.diameter} mm dia x ${st.length} mm` : `${(st.max[0] - st.min[0]).toFixed(0)} x ${(st.max[1] - st.min[1]).toFixed(0)} x ${(st.max[2] - st.min[2]).toFixed(0)} mm`) : '';
    ticked('stock', `Material: ${job.material}`, `${size}${job.stockNote ? `. ${job.stockNote}` : ''}. Clamp it and set ${job.wcs ?? 'G54'}.`);
    const used = [...new Set((ctx.tools ?? []).filter((n) => n > 0))].sort((a, b) => a - b);
    if (used.length) ticked('tools', `Tools: ${used.map((n) => 'T' + n).join(', ')}`, used.map((n) => `T${n} ${c.tools[n]?.description ?? '?'}`).join('; '));
    const fl = (ctx.fluids ?? []).filter(Boolean);
    const flood = fl.some((f) => f.mode === 'flood'), mist = fl.some((f) => f.mode === 'mist'), hand = fl.filter((f) => f.mode === 'hand');
    if ((flood && !fn.coolant?.tank) || mist) ticked('coolant', `Coolant ${flood ? 'tank' : 'mist unit'} filled`, `${flood ? 'Check the tank level and the nozzle aims at the tool' : 'Fill the mist reservoir and check the air'}`);
    if (hand.length) ticked('fluid', 'Cutting fluid at the machine', `${[...new Set(hand.map((f) => f.fluid))].join(', ')} and a brush: the program stops and asks for it`);
    if (!fl.length || fl.every((f) => f.mode === 'dry')) add({ key: 'fluid', label: 'Cutting fluid', detail: materialClass(job.material) === 'wood' ? 'None: wood is cut dry' : 'None: this job runs dry', state: 'na' });
    if (fn.coolant?.tank) { if ((ctx.slidOut ?? []).includes('coolant_tank')) add({ key: 'drain', label: `${fn.coolant.tank.name}`, detail: 'The tank is rolled out: push it back in under the drain before running, or coolant and chips land on the floor', state: 'todo' });
      else ticked('drain', `${fn.coolant.tank.name}`, `${fn.coolant.tank.check} (${fn.coolant.tank.refs})`); }
    if (fn.dust?.fitted) add({ key: 'dust', label: 'Dust collection', detail: fn.dust.auto_with_spindle ? `${fn.dust.units.join(' and ')}: ${fn.dust.units.length > 1 ? 'the collector starts' : 'it starts'} with the spindle.${fn.dust.units.some((u) => /vacuum/i.test(u)) ? ' Turn the vacuum on if the part is held by vacuum.' : ''}${fn.dust.note ? ' ' + fn.dust.note : ''}` : fn.dust.units.join(', '), state: 'ok' });
    if (sv.water_table) add({ key: 'water', label: 'Water table', detail: sv.water_table, state: 'na' });
  }
  const loaded = c.job && !c.job.mdi;
  add({ key: 'program', label: 'Program loaded and verified', detail: loaded ? `${c.job.name}${c.job.result.errors.length ? ': has errors' : ''}` : 'Generate or load a program', state: loaded && !c.job.result.errors.length ? 'ok' : 'todo', action: !loaded && c.homed ? 'load' : null });
  if (loaded) add({ key: 'part', label: 'Part checked in 3D', detail: ticks.part ? 'You confirmed this is the part to make' : 'See what this program leaves on the machine and confirm it is the right part', state: ticks.part ? 'ok' : 'todo', action: 'part' });
  const next = out.find((i) => i.state === 'todo') ?? null;
  return { items: out, ready: !next, next };
}
