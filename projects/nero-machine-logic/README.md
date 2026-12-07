# Nero Machine Logic

Our in-house machine control and CAM software for the shop's machines: the Tormach 440M, 1100MX, 24R, 8L and
1300PL (table only). The ZA6 robot arm comes in a later phase. It is built by Noitavonne Manufacturing and
NERO Design Studios.

Nero Machine Logic takes a part from its design to a finished part. The design comes in as a drawing or DXF.
CAM operations turn it into a program for each machine on the part's route. The operator console runs that
program, and every run is recorded against the part. Today the console drives the digital twins of the shop's
machines. On a real machine it runs on top of the LinuxCNC real-time core, which handles motion, homing, limits
and the HAL I/O on the machine PC ([docs/hardware-link.md](docs/hardware-link.md)).

PathPilot sets the minimum feature list, and it is not a layout we copy. None of PathPilot's code is used here.
Everything in this project is our own code.

## Run it

```
cd sim
python -m http.server 8810 --bind 127.0.0.1     # then open http://127.0.0.1:8810/
node run-tests.js                                # acceptance suite (also in the console's Tests tab)
```

URL options:
- `?m=tm-1100mx` picks the machine.
- `&demo=1` generates and starts that machine's example job.
- `&speed=50` sets the simulation speed.
- `&view=parts` or `&view=shop` opens that view.

## What is in it

| Area | Where |
|---|---|
| G-code interpreter (our dialect: subroutines, loops, cutter comp, probing, G37, G47, I/O, offsets) | `sim/js/core/gcode.js`, `comp.js`, `font.js` |
| Motion planner (look-ahead, G64 P blending) | `sim/js/core/planner.js` |
| Controller: modes, homing, jog, MDI, overrides, safety chain, spindle faults, belt ranges, dust collection, ATC, run from line, calibration | `sim/js/core/controller.js` |
| Stock model for verification and live material removal | `sim/js/core/stock.js` |
| CAM operations: 20 operations across mill, router, lathe and plasma (two are made from designs), plus the post processor, feeds and speeds, and DXF import | `sim/js/cam/` |
| Design to machines: STEP reader, features, plan (machine, setups, tools, operations), checks against the part; DXF and SVG flat files | `sim/js/design/` |
| Part journey: design, route across the machines, run records | `sim/js/shop/journey.js` |
| LinuxCNC config draft and I/O plan per machine | `sim/js/link/linuxcnc.js` |
| Machine data: specs, plus functions, safety chain and calibration | `sim/data/machines.json`, `sim/data/machine-functions.json` |
| Operator console with the 3D twins | `sim/index.html`, `sim/app.js` |
| Acceptance suite | `sim/js/tests.js`, `sim/run-tests.js` |

Docs:
- [requirements and where each one is met](docs/requirements.md)
- [architecture](docs/architecture.md)
- [G-code dialect](docs/dialect.md)
- [operator guide](docs/operator-guide.md)
- [hardware link](docs/hardware-link.md)
- [safety integration](docs/safety-integration.md)

Values marked *assumed* or *TO CONFIRM* still need a source. Each one comes from one of two places:
- the config folders copied off each machine's existing controller, with the owner present;
- the shop survey in the twins project (`docs/measurement-checklist.md`).
