# Nero Robot

An original 1.70 m, 60 kg adult-size humanoid by Noitavonne Manufacturing / NERO Design Studios.
Every custom part is designed in parametric engineering CAD and made on our own shop machines
(PCNC 440MX with ATC and 4th axis, 1100MX, 24R router, 8L lathe, AF50 bandsaw, 2x ZA6 cells,
Bambu Lab printer). Bought parts are real catalogue parts with sourced specs.

| Phase | Scope | Status |
|---|---|---|
| 0 | Requirements, joint torque/speed budget, actuator family, mass budget, architecture | done (this folder: `phase0/`) |
| 1 | Actuator family NA-S/M/L/XL: CAD, drawings, CAM, fixtures, dyno test stand | next |
| 2 | Legs and pelvis | |
| 3 | Torso, arms, neck | |
| 4 | Hands (6 motors, 11 joints each) | |
| 5 | Shells and styling, with molds/bucks | |
| 6 | Electrical: joint driver PCBA (RushPCB package), power/BMS, harness, wire lists | |
| 7 | Firmware and control | |
| 8 | Simulator / digital twin on the hub | |
| 9 | Build wizard, purchase list, production brief | |

Regenerate Phase 0 numbers: `python phase0/budget.py`.
