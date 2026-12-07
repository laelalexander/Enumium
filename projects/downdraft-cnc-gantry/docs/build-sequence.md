# Build sequence

## DDT-38 table

1. **Survey** the existing table (DDT-S01). Change `design/params.py` where a measured value differs, then regenerate.
2. **Cut** the profiles: use the cut list in the BOM on the AF50, at 20 ft bars, with part numbers marked on the inside faces.
3. **Weld the base frame** DDT-100 in fixture F-04. Check that the diagonals agree within 3 mm, then weld the caster plates last.
4. **Plasma** all sheet-metal blanks on the 1300PL from `dxf/` (CUT layer). Drill the DRILL layer holes. Form on the press brake, checking the first article against the formed views.
5. **Weld the tube sheets** DDT-206W in fixture F-03, keeping them flat within 2 mm.
6. **Powder coat.** Mask the sealing faces. Install rivnuts after coating.
7. **Assemble the cabinet** on the frame: plenum floor, end panels, tube-sheet ledges, tube sheets, front and rear panels, doors (with gasket).
8. **Fit the top box**: floor, fascia, ledges, baffle trays, perforated plates. Then the hood: back wall, end walls and wings, canopy, light.
9. **Build the blower box**: motor channels, motor plate (pilot bore true), motor, wheel, inlet cone, after-filter, panels.
10. **Wire the starter** per DDT-E01/E02. Check rotation, then measure face velocity at 9 points.

## DCG-38 gantry

1. **Make the parts**: plates on the 1100MX and 440MX, shafts on the 8L. Weld the front brackets DCG-100F in F-02, then drill them through the bush plate.
2. **Mount the beams.** Bolt the brackets and rear posts to the overhang rails, then set the beams and shim them to one plane.
3. **Fit the rails.** Fit the front reference rail first. Fit the rear rail with gauge F-01: parallel within 0.05 and height within 0.05.
4. **Fit the racks.** Mount them joint-gauged and continuous. Set pinion backlash with the slotted motor plates.
5. **Build the moving parts.** Assemble the bridge, the Y carriage and rack, and the Z axis. Tram the spindle within 0.05/100 in X and Y.
6. **Build the control panel** per DCG-E01..E05. Run W20 to the table XT terminals.
7. **Commission in Nero Machine Logic.**
   - Check inputs and outputs one by one against the IN/OUT list.
   - Home each joint, then square the gantry with the X1/X2 home offsets.
   - Set the soft limits, including the Z soft minimum.
   - Run the spindle warm-up.
   - Test the interlocks: E-stop, VFD fault, downdraft off, no coolant flow.
