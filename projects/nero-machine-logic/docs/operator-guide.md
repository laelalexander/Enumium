# Operator guide

**Pick a machine** from the tabs at the top. The dot shows its state: blue is idle, green is running, yellow is on hold, red is an alarm.

**Home.** Use Setup > Home before anything else.

## Make a part from its design
1. **Press Open design** (top bar, or in Parts). Choose the design file from our design tools: a 3D part as STEP (`.step`, `.stp`), or a flat cut file as DXF or SVG. Example designs are in the list next to the button. A link can open one directly: `index.html?design=<file>`.
2. **Read the design card.** It shows the part from the top (or a half section for a turned part), its size, holes and depth levels, and anything that needs attention (sloped faces, features cut from the bottom).
3. **Pick the material and the machine.** Machines that cannot make the part are greyed out with the reason (travel, Z height, swing, part type). For a flat file, set the plate thickness.
4. **Check the plan.** Each step is one setup: what to clamp, where the work zero is, and the operations in order. Parts with features on both faces get a second, flipped setup.
5. **Press Make the part.** The part is added to Parts with its route, and step 1 opens on its machine: the program is built, verified and loaded, the stock is placed, and the finished part is drawn inside the stock (the Part box under the 3D view shows or hides it).
6. **Read the check** under the program. Every program made from a design is checked against the design itself: no tool position may enter the finished part, and no stock may be left on it in that setup (inside corners keep the tool radius).
7. **Press Cycle start.** At a tool change or a belt change, the banner says what to do; do it, then press Cycle start. New drills the plan needs are added to the tool table.
8. **When the program ends, the step is marked done,** and the part moves on to its next step (Parts > Open on the next machine).

What the design reader makes, by part type:
- **Machined part (2.5D):** face the top, clear each depth level with a safe raster, rough and finish every wall, drill the holes grouped by size; a second setup from the bottom when needed.
- **Flat part:** plasma cut (holes first, then the outside), or router cut-out with holding tabs, or the mill.
- **Turned part:** face, turn each diameter to its shoulder, 45 degree chamfers, drill and bore, part off.

## Make a part by hand
1. **Parts > New part.** Set the name, revision, quantity and material.
2. **Add a step for each machine on its route** (for example: plasma blank, then mill).
3. **Press Open on the step's machine,** build the operations in the Job tab, and run as above.

## Job tab (CAM)
- Set the stock, the work offset and the operations. Each operation shows its time, speed and feed.
- Use Generate, verify and load to build the program.
- Save and Open keep jobs as files.

## Setup tab
- **Moving the machine:** jog (step or continuous), G30 (go and set), and the manual spindle.
- **Offsets and tools:** touch-off, the work offset table (G54 to G59.3, G54.1 P10 to P500), the tool table (import and export), and G37 on the tool setter.
- **Probing routines:** edges, Z, bore, boss and corner.

## Running
- **Overrides:** feed, spindle and rapid.
- **Stepping:** single block, M01 break and block delete.
- **Feed hold** pauses the move; **Cycle start** continues.
- **Stop** ends the program.
- **E-STOP** (or the Esc key) stops everything. After that, Reset and Home.

## Status tab
- **Safety chain.** Every input of the machine's chain. In the twin, click an input to simulate a fault or an open door.
- **Machine functions.** Belt range, dust collection (24R), coolant, tool change and probe.
- **Recovery.** After an alarm, press Use last line, then Run from line. The machine goes to safe Z, moves across, starts the spindle and continues from that line.
- **Active codes, I/O and parameters.**

## Machine tab
- The specs.
- Calibration: backlash and squareness.
- The draft LinuxCNC configuration and the I/O plan for the real-machine link.
