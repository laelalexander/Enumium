# Phase 0 - requirements and budgets

`budget.py` holds every assumption and writes `budget.json` and `joint_budget.csv`.

## Targets
- Height 1.70 m, mass limit 60 kg without payload, 30 body DOF + two 6-motor hands.
- Payload 3 kg per hand at full horizontal reach, 5 kg per hand close-in.
- Walk 1.2 m/s, climb 180 mm stairs, squat, recover from a stumble.
- Design factor 1.25 on every requirement, legs a further 1.15, fall/impact 2x peak checked against the gear momentary limit.

## Actuator family (chosen by `optimise_family`, max 4 part numbers, lowest total mass)
| Size | Motor (frameless) | Strain-wave set | Peak Nm | Cont Nm | Momentary Nm | Max rad/s | Est. kg | OD mm | Qty |
|---|---|---|---|---|---|---|---|---|---|
| NA-S | CubeMars RI60 KV120 | CSG-14-100 | 36 | 10 | 70 | 5.3 | 0.48 | 78 | 13 |
| NA-M | CubeMars RI60 KV120 | CSG-20-100 | 107 | 40 | 191 | 5.3 | 0.75 | 88 | 9 |
| NA-L | CubeMars RI80 KV75 | CSG-25-50 | 127 | 51 | 242 | 6.2 | 1.32 | 103 | 4 |
| NA-XL | CubeMars RI100 KV105 | CSG-32-50 | 173 | 62 | 497 | 10.0 | 2.14 | 128 | 4 |

Joint assignment: see `joint_budget.csv`. Ankles use two NA-L in the shank driving the foot through push rods (1.2:1 crank), pitch together, roll differential.

## Mass (bottom-up allocation)
Body actuators 26.8 kg, structure 12.0, shells 4.0, battery 4.4, hands 1.8, wiring 1.5, compute 1.2, sensors 0.8: **52.5 kg**, 7.5 kg under the 60 kg limit.

## Sources (read 2026-12-07)
- CubeMars RI60 / RI80 / RI100 product pages (cubemars.com).
- Harmonic Drive CSG-2A component set rating table and CSF/CSG catalog (harmonicdrive.net).
- IKO CRBS slim crossed roller bearing catalog; RLS AksIM-2; Molicel INR21700-P45B; NVIDIA Jetson Thor.
- Human gait moments: Winter, Biomechanics and Motor Control of Human Movement, 4th ed.
