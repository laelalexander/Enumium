# Phase 1 - Nero actuator family (rev B.1, 2026-12-08)

One parametric template, `actuator.py`, builds all four sizes. `drawings.py` makes the shop drawing set.

    python actuator.py          # STEP + STL per part, assembly STEP, out/<size>/<size>.json, out/family.json
    python drawings.py          # drawings/*.svg + drawings/NA-family-drawing-set.pdf (41 sheets)
    python section_view.py actuator out/na-xl/NA-XL-section.png NA-XL   # CAD section check image
    python cam.py               # cam/<size>/<part>/*.nc + setup.json, cam/cam-report.json (88 programs)
    python shopdocs.py          # shop/: setup sheet per part, FX-1100-SUB, FX-440-SPOIL (+ STEP), SJ-8L, SJ-440V, NA-shop-set.pdf

| Size | Motor + gear | Output bearing | Mass kg | Body OD x length mm | Qty | Joints |
|---|---|---|---|---|---|---|
| NA-S | RI60 + CSG-14-100 (compatible) | IKO CRBS 508 | 0.84 | 74 x 86 | 13 | shoulder yaw, forearm roll, wrists, neck, waist yaw, hip yaw |
| NA-M | RI60 + CSG-20-100 (compatible) | IKO CRBS 608 | 1.09 | 84 x 96 | 9 | shoulder pitch/roll, elbow, waist pitch, hip roll |
| NA-L | RI80 + CSG-25-50 (genuine HD) | IKO CRBS 708 | 1.77 | 94 x 111 | 4 | ankles (2 per leg, push rods) |
| NA-XL | RI100 + CSG-32-50 (genuine HD) | IKO CRBS 1008 | 2.83 | 124 x 121 | 4 | hip pitch, knee |

**Architecture (all sizes):** frameless motor -> 7075 rotor hub on two sealed deep-groove bearings (the front one keeps
gear grease out of the motor) -> keyed wave generator -> flexspline boss bolted to the output flange through a clamp ring
that also holds the crossed-roller inner race -> outer race in the front-housing nose. The circular spline is clamped
between the housings by 12.9 screws inserted from the front before the output sub-assembly goes in (serviceable).
Output angle from a Ti rod through the hollow hub to a magnet over the driver PCB; motor angle from a ring magnet.

**Custom parts per size (9):** 101 rear housing, 102 front housing, 103 output flange, 104 rotor hub, 105 rear cover,
106 rear cap, 107 CRB clamp ring, 108 FS clamp ring, 109 encoder rod. Route per part is on its drawing.

**Mass:** actuators total 39.13 kg (rev B.1). The robot is held at 60 kg (user decision 2026-12-08), so the structure
allowance is the remainder: **7.17 kg, below the 7.5 kg estimate floor** (warning in phase0/budget.json). Phase 2
legs/pelvis must come in under it or the actuators must lose mass (`python ../phase0/budget.py` reads out/family.json).

**Rev B.1 (2026-12-08), found by the CAM checks and fixed in the CAD:** front-housing scallops broke into the CS pilot;
output-flange taps broke into the hollow spigot; rear-cover taps broke out of a 4 mm ring; CS and front-ring taps left
~0.3 mm to a bore or under the drill point; FS taps broke into the output pilot recess (bigger pilot, tap depths
limited); the rotor-hub groove re-filled the core (sealed cavity) and reached 37 mm (now 11 mm max).

**CAM (cam.py):** every custom part has programs for the user's own machines, checked three ways:
- 8L lathe OP10/OP20: tool occupancy swept against the true section (0 mm² gouge), material left after all ops = none.
  Boring-bar body, groove reach and centre-drill rules are enforced; cells the lathe cannot reach go to the mills.
- 440MX (vise soft jaws, spoil plate, microARC 4 keyseats) and 1100MX: 3D boolean of every tool body (to Z+5) against
  the finished solid (0 gouges), thread volumes, drill-point wall probe, uncut stock > 1 mm³ (none).
- Parts needing a blank over Ø100 (8L swing over the cross slide is 4 in [100 mm]) are mill-turned on the 1100MX from
  a framed plate: helical end-mill rings with rest machining, T-slot cutter for OD undercuts, 4-tab parting ring.
  8 parts: NA-M-102, NA-L-101/102/105, NA-XL-101/102/103/105. Frames use one of 4 bolt/dowel patterns on FX-1100-SUB.
- All 88 programs parse with 0 errors in Nero Machine Logic's interpreter (PathPilot dialect).
- Hand tapping (spring tap guide) for M2.5/M3, thread milling M4 and up; encoder rods in an ER16 collet.

**Shop set (shopdocs.py, 41 sheets):** NA-SS-000 index; one setup sheet per part (operations in order, workholding,
G54, tools, stick-out, checks, CAM notes); FX-1100-SUB sub-plate and FX-440-SPOIL spoil plate (drawings + STEP);
SJ-8L and SJ-440V soft-jaw bore tables (bought blanks, bored in place).

**Checks (XL, rev A numbers hold):** CS clamp 901 Nm and FS clamp 555 Nm slip torque (HD tables) > 497 Nm momentary;
WG key 11.8 MPa shear; CRBS 1008 S0 = 16 with a two-sided yoke. Every leg joint must be a yoke (thin CRBS is not
rated for cantilever moment).

**VERIFY before cutting metal:** gear cup length / boss face, WG envelope and bore, boss centre hole and dowels (vendor
STEP download awaits the user's OK), motor stator ID (CubeMars drawings). NA-XL FS M8 screws have 1.5d thread engagement
in 7075 (consider helicoil inserts). Shop survey items: 8L chuck model + jaw serration, 440MX vise model, 1100MX table
T-slot spacing, tool stick-outs vs the real holders.
