# Phase 1 - actuator family

## NA-XL (hip pitch x2, knee x2) - layout rev A, 2026-12-07

`python na_xl.py` builds every custom part as STEP plus the assembly (bought parts as envelopes) into `out/na-xl/`.
`python section_view.py na_xl out/na-xl/NA-XL-section-check.png` draws the true CAD axial section.

**Stack (output up):** CubeMars RI100 KV105 frameless motor -> 7075 rotor hub on 6805 (rear) and 6803 (front, sealed: keeps
gear grease out of the motor) -> key 5x5 into the CSG-32-50 wave generator -> flexspline boss bolted (8x M8, 44.4 Nm) to the
output flange through a clamp ring that also holds the inner race of an IKO CRBS 1008 crossed roller -> outer race in the front
housing nose. The circular spline is clamped between the two housings by 16x M5x35 12.9 at 9.0 Nm, inserted from the front through
the open nose before the output sub-assembly goes in, so they stay serviceable. The actuator mounts by the front-housing flange
(8x M5 on PCD 132), which is also the torque path from the circular spline.

**Encoders:** a 4 mm Ti rod from the output flange runs through the hollow rotor hub to an on-axis magnet over the driver PCB
(output angle, absolute); a ring magnet on the hub end gives motor angle to a second side-shaft sensor on the same PCB.

| Part | Material | Machine | Mass g |
|---|---|---|---|
| NA-XL-101 rear housing | 7075-T651 | 8L blank, 440MX | 533 |
| NA-XL-102 front housing | 7075-T651 | 8L blank, 440MX | 402 |
| NA-XL-103 output flange | 7075-T651 | 8L, 440MX | 202 |
| NA-XL-104 rotor hub | 7075-T6 bar | 8L, 440MX key seat | 84 |
| NA-XL-105 rear cover | 6061-T6 | 440MX | 186 |
| NA-XL-106 rear cap | 6061-T6 2 mm | 440MX | 40 |
| NA-XL-107 outer clamp ring | 7075-T651 | 440MX | 25 |
| NA-XL-108 FS clamp ring | 7075-T651 | 440MX | 56 |
| NA-XL-109 encoder rod | Ti-6Al-4V 4 h6 | 8L | 6 |

Custom 1.46 kg + bought 1.69 kg = **3.16 kg**, 124 mm long, 124 mm body OD (140 mount flange).
Phase 0 assumed 2.14 kg (housing = 45 % of motor+gear); this first layout is at 105 %. Rev B target <= 2.6 kg by FEA-driven
pocketing of the housings and flange (they carry < 500 Nm on 7075).

## Checks (rev A)
| Check | Value | Limit | Result |
|---|---|---|---|
| CS clamp, 16x M5 12.9 @ 9.0 Nm | 901 Nm slip torque (HD CSG table) | > 497 Nm gear momentary | OK |
| FS clamp, 8x M8 12.9 @ 44.4 Nm | 555 Nm (HD CSG table) | > 497 Nm | OK |
| WG key 5x5x12 at 4.95 Nm motor peak | 11.8 MPa shear, 19.6 MPa bearing | 7075-T6 yield 503 MPa | OK |
| CRBS 1008 static, knee in a two-sided yoke | P 0.75 kN (2.5 g landing, split) | C0 11.9 kN, S0 = 16 | OK |
| CRBS 1008 tilting moment | not rated for cantilever loads | | Phase 2 rule: every NA-XL joint is a yoke with an idler bearing opposite |

## Fits
| Feature | Fit |
|---|---|
| CS pilot in both housings, dia 110 | H7 / h6 (CS is h6 per HD) |
| Stator bore dia 104 | H7, stator bonded (Loctite 638) against the shoulder |
| Rotor on hub dia 45 | h6, rotor bonded + shoulder |
| CRB outer race dia 116 / inner race dia 100 | H7 / k5 per IKO slim series |
| 6803 / 6805 seats | housing H7, shaft k5 |
| WG bore dia 14 | H7 / g6 + key |

## VERIFY before drawings are released
CSG-32 cup length and boss face position (FS_BOSS_Z = 43), WG envelope, FS boss centre hole and dowel positions,
RI100 stator inner diameter. These come from the vendor STEP (download pending the user's OK) and CubeMars drawings.
