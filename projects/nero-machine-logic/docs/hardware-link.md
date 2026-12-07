# Real-machine link: Nero Machine Logic on the LinuxCNC real-time core

The owner chose this structure on 2026-12-06: our software runs on top of the LinuxCNC real-time core.
LinuxCNC is open source (GPL). We use it as a separate program, through its public interfaces, and we do not
copy its code into ours. None of PathPilot's code is used.

## Split of work

| Layer | Runs | Does |
|---|---|---|
| Nero Machine Logic console | browser or app window on the machine PC or the shop PC | operator screens, CAM, part journey, program verify, alarms, recovery |
| Nero link service (to build) | machine PC, user space | connects the console to LinuxCNC: sends programs, MDI and operator actions; streams state |
| LinuxCNC task + interpreter | machine PC | runs the program the console verified |
| LinuxCNC motion + HAL (real time) | machine PC, RT kernel | trajectory, homing, limits, servo/stepper output, I/O, spindle, probe |
| Safety relay | panel hardware | E-stop chain and guard interlocks, independent of software |

The console already talks to one interface, the `MachineController` contract:
- operator actions: home, jog, MDI, load, cycle start, feed hold, stop, reset, overrides, run from line;
- data: state snapshots in the `machine-state.schema.json` shape, plus events.

`backend = 'sim'` drives the twin. The link service implements the same contract for a real machine, so the
console code does not change between the twin and the machine.

## Link service (next build step)

- **Language:** Python 3. It uses the `linuxcnc` module that ships with LinuxCNC (`linuxcnc.command`, `linuxcnc.stat`, `linuxcnc.error_channel`) and `hal` for the Nero-specific pins.
- **Transport:** a WebSocket on the machine PC (LAN only, no internet exposure) carries JSON messages:
  - `{op:'mdi', text}`, `{op:'load', name, text, sha256}`, `{op:'cycle_start'}`, `{op:'feed_hold'}`, `{op:'stop'}`, `{op:'jog', axis, dist|vel}`, `{op:'home'}`, `{op:'override', feed|spindle|rapid}`;
  - state at 10 Hz plus events.
- **Program check:** the console verifies a program with our interpreter, then sends it with its SHA-256. The service re-hashes it before running, so the program that runs is the one that was verified and recorded in the part's run record.
- **Dialect:** our dialect is LinuxCNC-compatible by design, so programs run on the LinuxCNC interpreter unchanged. The Nero-only behaviours are made the LinuxCNC way:
  - G47 engraving and the manual tool-change prompt are remapped codes (`[RS274NGC] REMAP`) or O-word subroutines in `~/nero/subs`, written by us.
  - Belt-range prompts, the at-speed hold and dust collection are HAL components and service logic.
- **Run from line:** LinuxCNC's own run-from-line is used, with our preamble: safe Z, tool check, spindle start.

## Machine configuration

The Machine tab has two exports:
- **Export LinuxCNC INI (draft)**, built from `machines.json` and `machine-functions.json`;
- **Export I/O plan**, the HAL signals the console expects.

Every value marked `TO CONFIRM` must be compared with the configuration copied off that machine's existing
controller before the machine is run under power. That covers servo tuning, scale, home switch positions and
following errors. Copy the configuration with the owner present. Tormach's encrypted update files stay sealed.

Order of work per machine:
1. Back up the existing controller: disk image and config folder (the owner is present).
2. Install LinuxCNC (the current release, PREEMPT-RT) on a separate disk or PC, so the original controller stays untouched.
3. Merge the copied configuration with the draft INI and I/O plan, then wire the safety relay ([safety-integration.md](safety-integration.md)).
4. Bring up the machine with the motors disconnected from the load. Check homing, soft limits, jog directions, E-stop, and the door interlock.
5. Air-cut the demo jobs with the console's Tests tab green, then cut the first part on its route.

## Status

| Machine | Draft INI | Copied config | Bring-up |
|---|---|---|---|
| 440M | yes | to do | to do |
| 1100MX | yes | to do | to do |
| 24R | yes | to do | to do |
| 8L | yes | to do | to do |
| 1300PL | yes (table only, dry run) | to do | to do |
| ZA6 robot | later phase (ROS 2 / HAL based, see the ZA6 project) | to do | to do |
