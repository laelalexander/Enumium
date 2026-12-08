# Phase 1 - Nero actuator family (rev B, 2026-12-08)

One parametric template, `actuator.py`, builds all four sizes. `drawings.py` makes the shop drawing set.

    python actuator.py          # STEP + STL per part, assembly STEP, out/<size>/<size>.json, out/family.json
    python drawings.py          # drawings/*.svg + drawings/NA-family-drawing-set.pdf (41 sheets)
    python section_view.py actuator out/na-xl/NA-XL-section.png NA-XL   # CAD section check image

| Size | Motor + gear | Output bearing | Mass kg | Body OD x length mm | Qty | Joints |
|---|---|---|---|---|---|---|
| NA-S | RI60 + CSG-14-100 (compatible) | IKO CRBS 508 | 0.81 | 74 x 86 | 13 | shoulder yaw, forearm roll, wrists, neck, waist yaw, hip yaw |
| NA-M | RI60 + CSG-20-100 (compatible) | IKO CRBS 608 | 1.05 | 84 x 96 | 9 | shoulder pitch/roll, elbow, waist pitch, hip roll |
| NA-L | RI80 + CSG-25-50 (genuine HD) | IKO CRBS 708 | 1.71 | 94 x 111 | 4 | ankles (2 per leg, push rods) |
| NA-XL | RI100 + CSG-32-50 (genuine HD) | IKO CRBS 1008 | 2.74 | 124 x 121 | 4 | hip pitch, knee |

**Architecture (all sizes):** frameless motor -> 7075 rotor hub on two sealed deep-groove bearings (the front one keeps
gear grease out of the motor) -> keyed wave generator -> flexspline boss bolted to the output flange through a clamp ring
that also holds the crossed-roller inner race -> outer race in the front-housing nose. The circular spline is clamped
between the housings by 12.9 screws inserted from the front before the output sub-assembly goes in (serviceable).
Output angle from a Ti rod through the hollow hub to a magnet over the driver PCB; motor angle from a ring magnet.

**Custom parts per size (9):** 101 rear housing, 102 front housing, 103 output flange, 104 rotor hub, 105 rear cover,
106 rear cap, 107 CRB clamp ring, 108 FS clamp ring, 109 encoder rod. Route per part is on its drawing.

**Mass:** actuators total 37.8 kg against the Phase 0 allowance of 26.8 kg; robot bottom-up 63.5 kg vs 60 kg limit
(`python ../phase0/budget.py` reads out/family.json).

**Checks (XL, rev A numbers hold):** CS clamp 901 Nm and FS clamp 555 Nm slip torque (HD tables) > 497 Nm momentary;
WG key 11.8 MPa shear; CRBS 1008 S0 = 16 with a two-sided yoke. Every leg joint must be a yoke (thin CRBS is not
rated for cantilever moment).

**VERIFY before cutting metal:** gear cup length / boss face, WG envelope and bore, boss centre hole and dowels (vendor
STEP download awaits the user's OK), motor stator ID (CubeMars drawings).
