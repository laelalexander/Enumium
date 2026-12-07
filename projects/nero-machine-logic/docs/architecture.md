# Architecture

```
  design (NERO Design Studios drawing / DXF)
        |
  Open design: STEP / DXF / SVG -> features -> plan            js/design/step.js, features.js, import.js, plan.js
  checked against the part (never cuts in, nothing left)       js/design/verify.js, js/cam/area.js
  Parts view: part + route (one step per machine)            js/shop/journey.js
        |
  CAM job per step: operations -> post                       js/cam/ops.js, post.js, feeds.js, dxf.js
        |
  verify: interpreter -> planner -> stock check              js/core/gcode.js, comp.js, planner.js, stock.js
        |
  MachineController (one contract, two backends)             js/core/controller.js
     |-- sim: drives the digital twin (three.js scene)       app.js, models/
     '-- machine: Nero link service -> LinuxCNC core         docs/hardware-link.md
        |
  run records (program SHA-256, cycle time, alarms) back onto the part's step
```

- **Interpreter.** It gives moves in machine coordinates, events, errors with line numbers, and the final state: offsets, tools, parameters, G28/G30 and the serial number. The same interpreter verifies CAM output, MDI and loaded files.
- **Controller.** It holds these modes: NOT_HOMED, IDLE, RUN, HOLD, MANUAL, HOMING, ALARM and ESTOP. It also holds the safety chain, the spindle checks (at speed, faults, belt range), dust collection, the ATC, run from line, calibration and the I/O. `state()` returns the shop data model (`machine-state.schema.json`). Events go to the console and the part journey.
- **Stock model.** It is a Z-map for mills and the router, a turned profile for the lathe, and a plate with a cut path for plasma. It feeds the rapid-into-stock check before a run and the live material removal during a run.
- **Data.**
  - `data/machines.json`: specs, shared with the twins project.
  - `data/machine-functions.json`: functions, safety chain and calibration. Values are *assumed* until confirmed.
  - The browser's local storage holds the tool tables, offsets, jobs, calibration and parts. Parts and runs export as JSON.
- **Next.** The Nero link service on the machine PCs; ZA6 robot control (ROS 2 / HAL based, separate phase); and a shop server, so the Parts list and run records are shared by every machine instead of living in one browser.
