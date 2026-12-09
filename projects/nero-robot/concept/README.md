# Nero Robot rev C - full-body concept (for approval)

1.70 m, 72 kg, 20 kg payload class, 31 body DOF. Every shell is drawn around the true-scale actuator
envelopes from `../phase0/budget.json`; nothing here is a stand-in.

| File | What it does |
|---|---|
| `layout.py` | Joint centres, axes and actuator per joint -> `layout.json`. Runs a clearance check: every actuator, the battery and the compute box clear each other by at least 4 mm. |
| `body_concept.py` | Styled body (Blender) around `layout.json`; shells grow where an actuator needs room. Renders to `renders/`. |
| `fitcheck.py` | Ray-cast check: share of each actuator envelope that pokes out of the shells (rev C.1: 0 % for all 30 drives, battery and compute). |

```
python layout.py
python body_concept.py --samples 64 --views front,three_quarter,side,back,layout,head --res 1000x1500
python fitcheck.py
```

## Rev C.1 packaging decisions

- **Hip:** yaw drive on top (in the pelvis), pitch drive (NA-XXL) at the hip centre, roll drive (NA-L) behind the
  pitch drive on the roll axis line, exposed as an anthracite housing with a machined end cap.
- **Knee:** NA-XXL high in the thigh, 4-bar to the knee, so the thigh tapers to a slim knee.
- **Ankle:** two NA-L drives in the calf, push rods to the 2-DOF ankle.
- **Waist:** yaw drive, then a parallel roll + pitch pair (2 x NA-XL side by side, push rods to a U-joint,
  as on the ankle). Budget updated: waist roll drive sized like the pitch drive (+0.2 kg, actuators 36.71 kg).
- **Shoulder:** pitch drive inside the chest at y 93.5 mm; roll drive at the shoulder (shoulder half-width 190 mm).
- **Forearm:** roll drive plus both wrist drives stacked in the forearm, push rods to the 2-DOF wrist.
- **Battery:** 20S4P P45B, 1.30 kWh, 125 x 150 x 200 mm, cells lying across (2 x 5 x 9 bays), slides out of
  the back through a flush graphite door; top stays under the shoulder pitch drives.
- **Compute:** Jetson T5000 module + carrier, 55 x 95 x 110 mm, in front of the battery.
- **Neck:** yaw drive in the neck, pitch drive inside the head.

Open for the user: exposed hip roll housings vs a faired glute cover; hands are placeholder geometry until the
~20-DOF tendon hand is designed (Phase 4).

## Real actuator CAD in the body (2026-12-08)

`../phase1/actuator_revc.py` builds the rev C family on the rev B.1 template (all solids valid; CSG-17, RI50 and
RI115 data marked VERIFY; NA-XXL uses a CSG-32 stage as its body until the CY-21 cycloid is drawn).
`xray.py` renders the body see-through with those actuators at the joint centres, plus a labelled cut-away of
NA-L; `label.py` adds the callouts. `layout.py` now takes body OD and length from that CAD.

Finding: the real actuators are longer than the concept envelope (0.85 x OD). NA-XS 83 mm (was 58), NA-S 91 (63),
NA-M 102 (84), NA-L / NA-XL 110.5 (84), NA-XXL 125 (122). The clearance check reports 26 pairs closer than 4 mm or
overlapping (worst: waist pair 18.5 mm, forearm roll / wrist A 11.5 mm, neck 11.5 mm). Next: shorten the actuators
(compact axial stack) so they fit the approved body, then re-run the clearance and fit checks.

### Shortening plan (2026-12-09)
Flat strain-wave sets (Harmonic Drive CSD-2A; ratings from the CSD-2A manual ED 1019659: TR / TN / TM) cover these
joints with the rev C torque budget: wrist, forearm roll, neck -> CSD-14; shoulder yaw, hip yaw, waist yaw -> CSD-17-100;
elbow -> CSD-20-100; shoulder pitch / roll, hip roll, ankle -> CSD-25-100 (one size up from the CSG); waist pair,
hip pitch, knee -> CSD-32-100 or stay CSG / cycloid. Axial dimensions of CSD parts come from the vendor STEP
(download blocked by network policy; asked the user to place the files in _vendor-cad/harmonic-drive).
