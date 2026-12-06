// Nero Machine Logic - draft LinuxCNC machine configuration from our machine definitions.
// The LinuxCNC real-time core runs motion, homing, limits and the HAL on the machine PC; Nero Machine Logic
// is the operator interface, interpreter front end, CAM and shop tracking on top of it. This writes the
// INI and the HAL signal plan for one machine. Every value flagged TO CONFIRM must be checked against the
// config folder copied off that machine's existing controller before the machine is moved under power.

const n = (v, d = 4) => (Math.round(v * 10 ** d) / 10 ** d).toString();

export function linuxcncIni(m, fn = {}, cal = fn.calibration ?? {}) {
  const L = [];
  const lathe = m.family === 'lathe';
  const coords = m.axes.map((a) => a.name).join('');
  L.push(`# ${m.make} ${m.model} - Nero Machine Logic draft LinuxCNC configuration`);
  L.push('# Noitavonne Manufacturing - NERO Design Studios. DRAFT: values marked TO CONFIRM come from the machine definition,');
  L.push("# not from the machine's own controller. Compare with the copied config before first power-up.");
  L.push('', '[EMC]', `MACHINE = nero-${m.id}`, 'VERSION = 1.1', 'DEBUG = 0');
  L.push('', '[DISPLAY]', 'DISPLAY = nero-machine-logic', 'CYCLE_TIME = 0.100', 'POSITION_OFFSET = RELATIVE', 'POSITION_FEEDBACK = ACTUAL', `MAX_FEED_OVERRIDE = 1.5`, `MAX_SPINDLE_OVERRIDE = 1.5`, lathe ? 'LATHE = 1' : '', `PROGRAM_PREFIX = ~/nero/programs/${m.id}`);
  L.push('', '[RS274NGC]', 'PARAMETER_FILE = nero.var', `SUBROUTINE_PATH = ~/nero/subs`, 'USER_M_PATH = ~/nero/mcodes', 'FEATURES = 12', lathe ? 'RS274NGC_STARTUP_CODE = G7 G18 G21 G40 G80 G90 G95 G64 P0.01' : 'RS274NGC_STARTUP_CODE = G17 G21 G40 G49 G54 G80 G90 G94 G64 P0.02');
  L.push('', '[EMCMOT]', 'EMCMOT = motmod', 'SERVO_PERIOD = 1000000', 'COMM_TIMEOUT = 1.0');
  L.push('', '[TASK]', 'TASK = milltask', 'CYCLE_TIME = 0.010');
  L.push('', '[HAL]', 'HALFILE = nero-io.hal', 'HALFILE = nero-safety.hal', 'POSTGUI_HALFILE = nero-postgui.hal', 'HALUI = halui');
  L.push('', '[TRAJ]', `COORDINATES = ${coords}`, 'LINEAR_UNITS = mm', 'ANGULAR_UNITS = degree',
    `MAX_LINEAR_VELOCITY = ${n(Math.max(...m.axes.map((a) => a.vmax_mm_min)) / 60, 2)}`, `DEFAULT_LINEAR_VELOCITY = ${n(Math.min(...m.axes.map((a) => a.vmax_mm_min)) / 240, 2)}`);
  L.push('', '[KINS]', 'KINEMATICS = trivkins coordinates=' + coords, `JOINTS = ${m.axes.length}`);
  m.axes.forEach((a, j) => {
    const back = cal.backlash_mm?.[a.name] ?? 0;
    const homeAtMax = a.home !== 'min';
    for (const sect of [`[AXIS_${a.name}]`, `[JOINT_${j}]`]) {
      L.push('', sect, `MIN_LIMIT = ${n(a.min_mm, 3)}`, `MAX_LIMIT = ${n(a.max_mm, 3)}`, `MAX_VELOCITY = ${n(a.vmax_mm_min / 60, 3)}`, `MAX_ACCELERATION = ${n(a.accel_mm_s2, 1)}${a.accel_assumed ? '   # TO CONFIRM (assumed)' : ''}`);
      if (sect.startsWith('[JOINT')) {
        L.push('TYPE = LINEAR', `BACKLASH = ${n(back, 4)}${cal.assumed ? '   # TO CONFIRM (measure with an indicator)' : ''}`);
        if (cal.screw_comp?.[a.name]) L.push(`COMP_FILE = comp-${a.name.toLowerCase()}.txt`, 'COMP_FILE_TYPE = 0');
        L.push(`HOME = ${n(homeAtMax ? a.max_mm : a.min_mm, 3)}`, `HOME_OFFSET = ${n(homeAtMax ? a.max_mm : a.min_mm, 3)}`, `HOME_SEARCH_VEL = ${homeAtMax ? '' : '-'}${n(Math.min(a.vmax_mm_min / 60 / 10, 15), 2)}   # TO CONFIRM`, `HOME_LATCH_VEL = ${homeAtMax ? '-' : ''}0.5   # TO CONFIRM`, `HOME_SEQUENCE = ${a.name === 'Z' ? 0 : 1}`, 'FERROR = 1.0   # TO CONFIRM', 'MIN_FERROR = 0.25   # TO CONFIRM');
      }
    }
  });
  if (m.spindle) {
    const rg = m.spindle.ranges;
    L.push('', '[SPINDLE_0]', `MAX_FORWARD_VELOCITY = ${Math.max(...rg.map((r) => r.max_rpm))}`, `MIN_FORWARD_VELOCITY = ${Math.min(...rg.map((r) => r.min_rpm))}`,
      `# belt ranges: ${rg.map((r) => `${r.name} ${r.min_rpm}-${r.max_rpm}`).join(', ')}${m.spindle.ranges_assumed ? ' (assumed)' : ''}`,
      `AT_SPEED_PCT = ${fn.spindle?.at_speed_pct ?? 90}   # used by the Nero at-speed component`, `AT_SPEED_TIMEOUT = ${fn.spindle?.at_speed_timeout_s ?? 8}`);
  }
  L.push('', '[EMCIO]', `TOOL_TABLE = tool.tbl`, `TOOL_CHANGE_POSITION = G30   # the shop's G30 position`, fn.atc?.fitted ? `# ATC: ${fn.atc.change_s ?? 8} s change` : '# manual tool change: Nero prompts the operator (M6 remap)');
  return L.filter((x) => x !== '').join('\n').replace(/\n\[/g, '\n\n[') + '\n';
}

// HAL signal plan: the inputs and outputs Nero Machine Logic expects, and what drives them on the machine
export function halPlan(m, fn = {}) {
  const rows = [];
  const add = (sig, dir, purpose, hw) => rows.push({ sig, dir, purpose, hw });
  add('nero.estop-ok', 'in', 'E-stop chain healthy (safety relay output)', 'safety relay aux contact -> input');
  for (const k of fn.safety?.chain ?? []) {
    if (k === 'drives') add('nero.drives-ok', 'in', 'all servo drives enabled, no fault', 'drive HLFB / fault outputs, series');
    if (k === 'limits') add('nero.limits-ok', 'in', 'no limit switch tripped', 'limit / home switches');
    if (k === 'vfd') add('nero.vfd-ok', 'in', 'spindle drive ready, no fault', 'VFD fault relay');
    if (k === 'door') add('nero.door-closed', 'in', 'enclosure door closed (feed hold + spindle stop when open)', 'coded safety switch -> safety relay + monitor input');
    if (k === 'chuck_guard') add('nero.chuck-guard-closed', 'in', 'chuck guard closed', 'guard switch');
    if (k === 'breakaway') add('nero.breakaway-ok', 'in', 'torch breakaway not tripped', 'breakaway switch');
  }
  if (m.spindle) { add('spindle.0.speed-out', 'out', 'commanded rpm', 'VFD analog / Modbus'); add('spindle.0.at-speed', 'in', 'spindle at commanded speed', 'VFD at-speed or encoder'); }
  if (fn.dust?.fitted) { add('nero.dust-on', 'out', 'dust collector (follows the spindle, run-on delay)', 'contactor coil via relay'); add('nero.vacuum-on', 'out', 'vacuum hold-down', 'contactor coil via relay'); }
  if (fn.coolant?.flood) add('iocontrol.0.coolant-flood', 'out', 'flood coolant (M8)', 'pump relay');
  if (fn.probe?.fitted) add('motion.probe-input', 'in', 'touch probe / floating head', fn.probe.kind ?? 'probe input');
  if (fn.tool_setter?.fitted) add('nero.ets-input', 'in', 'electronic tool setter (G37)', 'setter input');
  for (let i = 0; i < 4; i++) { add(`motion.digital-out-0${i}`, 'out', `M64/M65 P${i}`, 'user output'); add(`motion.digital-in-0${i}`, 'in', `M66 P${i}`, 'user input'); }
  if (m.family === 'plasma') { add('nero.torch-on', 'out', 'torch on', 'plasma source start relay'); add('nero.arc-ok', 'in', 'arc OK', 'plasma source arc-OK'); add('nero.arc-voltage', 'in', 'divided arc voltage for THC', 'voltage divider + encoder'); add('nero.air-ok', 'in', 'air pressure OK', 'pressure switch'); }
  return rows;
}
