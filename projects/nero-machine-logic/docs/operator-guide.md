# Operator guide

**Pick a machine** from the tabs at the top. The dot shows its state: blue is idle, green is running, yellow is on hold, red is an alarm.

**Home.** Use Setup > Home before anything else.

## Make a part
1. **Parts > New part, or Import design (DXF).** Set the name, revision, quantity and material.
2. **Add a step for each machine on its route** (for example: plasma blank, then mill).
3. **Press Open on the step's machine.** The step's CAM job loads, the program is generated, verified and loaded, and the stock is placed.
4. **Check the timeline, the toolpath and the stock check** in the CAM output. Rapid moves into the stock are listed by line.
5. **Press Cycle start.** At a tool change or a belt change, the banner says what to do; do it, then press Cycle start.
6. **When the program ends, the step is marked done,** with its cycle time, and the part moves on to its next step.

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
