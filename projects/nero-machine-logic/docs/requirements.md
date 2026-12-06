# Requirements and where they are met

This page traces the owner's scope list (2026-12-06) and the earlier asks to the code and the tests that cover
them. Tests are listed by their name in `sim/js/tests.js`, and every one of them runs headless
(`node sim/run-tests.js`) and in the console's Tests tab.

## Machine setup: homing, work offsets, tool offsets, calibration

**Homing**
- Built: home all axes, with Z first on the real core (`HOME_SEQUENCE`). MDI and programs are refused until the machine is homed.
- Tests: MDI, jog and touch-off; E-stop needs reset and re-homing.

**Work offsets**
- Built: G54 to G59.3 (P1 to P9) and G54.1 P10 to P500. Also G10 L2/L20, touch-off from the Setup tab, and G92 with its family.
- Test: Work offsets.

**Tool offsets**
- Built: tool table with length, diameter and kind (lathe: X/Z, nose radius, orientation). Also G10 L1/L10/L11 and G43/G43.1.
- G37 measures on the electronic tool setter. Import and export the table as JSON.
- Test: G37 tool setter.

**Calibration**
- Built: backlash per axis and XY squareness on the Machine tab, saved per machine and written into the LinuxCNC INI (`BACKLASH`, `COMP_FILE`).
- The probe tip is calibrated with the bore routine on a ring gauge.
- Test: none yet (data entry). It will be verified on the machines.

## Motion: G-code to coordinated axis motion

**Interpreter**
- Built: our own RS-274 interpreter with subroutines, loops, conditionals and M98/M99.
- Also cutter compensation with the entry-move rule, lathe nose-radius compensation, canned cycles, G33/G33.1/G76 and G93.
- Errors are reported with the line number.
- Tests: the interpreter tests; cutter compensation; Lathe G76/CSS; Program ... runs clean.

**Planner**
- Built: trapezoidal look-ahead planner with G64 P blending and G61 exact stop.
- On a real machine the LinuxCNC trajectory planner does the motion, and the twin's planner is used for cycle times and the preview.
- Test: Planner.

## Spindle: start, stop, speed, faults

**Start, stop and speed**
- Built: M3/M4/M5, S, the spindle override, CSS (G96) on the lathe, and manual spindle on the Setup tab.
- Test: the demo jobs.

**At-speed check**
- Built: feed is held until the spindle reaches its commanded speed (90 to 95 %).
- The controller raises an alarm if the spindle does not reach speed within the timeout.
- Test: Spindle at speed.

**Drive fault**
- Built: the VFD fault input stops the spindle and motion. Reset is refused until the fault clears.
- Test: Spindle drive fault.

**Belt ranges (440M, 1100MX, 8L)**
- Built: when a speed is outside the current belt range, the job stops and the operator is told which range to set.
- Test: Belt range.

## Machine functions: probing, coolant, dust collection, ATC

**Probing**
- Built: G38.2 to G38.5 with results in #5061 to #5064 and #5070.
- Setup tab routines: edges, Z, bore, boss and corner (written as G-code).
- Test: Probing G38.2.

**Coolant**
- Built: M7/M8/M9. On the 1100MX, M7/M8 are logged as not fitted because no coolant system was ordered.
- Test: demo jobs.

**Dust collection (24R)**
- Built: the collector and vacuum follow the spindle with a run-on delay. There is also a manual switch on the Status tab.
- Test: Dust collection.

**ATC**
- Built: automatic tool change when an ATC is fitted. A tool outside the carousel prompts the operator.
- No ATC is fitted on today's machines, so M6 prompts the operator.
- Test: Automatic tool changer.

## Operator controls: feed hold, reset, jog, alarms, recovery

**Cycle start, feed hold, stop and reset**
- Built: cycle start, feed hold, stop and reset, single block, M01 break and block delete.
- Feed, spindle and rapid overrides; MDI with history.
- Tests: E-stop; Enclosure door.

**Jogging**
- Built: continuous and step jogging, in mm and inch.
- Test: MDI, jog and touch-off.

**Alarms**
- Built: an alarm list with codes, messages and line numbers.
- A stock check before running finds rapid moves into the stock.
- Test: Run the ... demo job (no rapid into stock).

**Recovery**
- Built: run from line after an alarm or a broken tool. The controller rebuilds the program's state at that line, goes up to safe Z and across, and comes back down to the start.
- Test: Run from line.

## Safety integration: E-stop, guards, protective devices

- Built: a safety chain per machine (E-stop, drives, limits, spindle drive, enclosure door, chuck guard, torch breakaway, plasma air).
- Opening the door holds motion and stops the spindle; closing the door and pressing Cycle start resumes.
- Faults need a reset, and drive or limit faults also need re-homing.
- The hardware design is in [safety-integration.md](safety-integration.md).
- Tests: E-stop input, drive fault and limit trip; Enclosure door.

## Design to its journey across the machines

**Part journey**
- Built: **open the design file, not only G-code.** Open design reads a 3D part (STEP from our design tools) or a flat file (DXF, SVG), finds its features (holes, counterbores, depth levels, walls, turned diameters, chamfers), suggests the machines that can make it, and builds the route: one step per setup with its stock, work zero, tools and operations.
- Built: every program made from a design is checked against the design: no tool position enters the finished part, and no stock is left in that setup. Swept over all 190 part files of the spice line and robot arm designs: every part that fits a shop machine is made without cutting into it.
- Built: the Parts view holds each part with its design and its route.
- The route lists the steps, one CAM job per machine. Each step opens on its machine, generates its program and loads it.
- Each run is recorded with the program's SHA-256, the cycle time, any alarms and the result.
- Travelers export as JSON in the shop data model (`nero-shop/job`).
- Tests: Part journey; Design (each example design); Flat drawing (SVG); Flat drawing (DXF); Clearing geometry.

## LinuxCNC base

**LinuxCNC base**
- Built: a draft INI and I/O plan per machine, exported from the Machine tab.
- The link design is in [hardware-link.md](hardware-link.md).
- Test: none yet. The draft is checked against the copied configs.
