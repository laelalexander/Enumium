# Strix HX-1 rev D.6: RECARO FIA seat installation (ECO-D24)

Date: 2026-12-02. Noitavonne Manufacturing - NERO Design Studios - CAD.
Status: engineering release for prototype build and test. Not cleared for flight until tests T-S1..T-S5 (HX-D-690) and first-article check FA-S1 (HX-D-607) are complete.

## Why
The customer chose a bought RECARO FIA full-bucket seat (RS-G type, FIA 8855, about 4.6 kg) in place of the moulded CFRP seat ST-C53. The fit check showed it does not fit the rev D.5 cockpit with both the 75 mm stroking seat and 70 mm of helmet clearance under the roll-over line. The customer picked option 1: raise the hoop and hump, recline the seat to 38°, keep the 75 mm stroke.

## What changed
- **Seat:** ST-C53 moulded seat and ST-C54 EA pads deleted. New bought seat **ST-C53R**, torso 38° from vertical, base tilted 18.5° rear-down, H-point STA 520 / WL 390.
- **Stroking EA cradle (new):**
  - ST-C57-1 FIA side brackets L/R (7075, 6 mm), bolted to the RECARO side mounts (4 x M8), holes match-drilled to the delivered seat in jig TL-S3.
  - ST-C57-2 cradle side beams L/R (7075), sliding on four Ti guide posts ST-C58 in PTFE-lined bushes.
  - ST-C57-3 front cross tube with the crotch-strap lugs.
  - ST-C54B annular honeycomb crush cartridges (4), Ø66 / Ø31, 2.40 kN each: 9.6 kN total, 12.2 g on a 50th-pct pilot, under the 6.67 kN lumbar limit.
  - ST-C58 posts, ST-C59 top brackets (also the up-stop for harness loads), ST-C60 floor bases.
  - Lap and crotch anchors ride on the cradle, so they stroke with the pilot. Shoulder anchors ST-C51 stay on BH3, raised to WL 780.
- **Structure:**
  - Canopy rear and dorsal hump raised 90 mm (plateau STA -300..20, blended to zero at STA -1150 and STA 820).
  - Main roll hoop ST-C21 top WL 1200 to 1280; braces ST-C22 re-cut.
  - Floor beam ST-C18 and front skid pick-ups ST-C81 moved to STA 900, out of the stroke volume.
  - Pedal box ST-C55/C56 moved to STA 1360..1600.
- **Tooling (new):** TL-S1 post alignment and bonding fixture, TL-S2F / TL-S2W floor and wall drill templates, TL-S3 bracket match-drill jig, TL-S4 cartridge pre-crush and test platens.

## Results
- **Fit:** no static clashes; no contact over the full 0..75 mm stroke sweep (5 mm steps). Helmet 73 mm under the roll-over line (min 70), 107 mm to the canopy, 104 mm to BH3. Over-nose vision 1.3° below horizontal (rev D was -1.0°). 95th-pct heel at STA 1384, inside the pedal range.
- **Harness:** shoulder straps 5.9° below horizontal (FIA 0..45°, 10° recommended), lap strap 52.6° (45..80°).
- **Hand calcs (HX-D-609):** all seat checks positive. The thinnest are the cartridge crush force vs the lumbar limit (MS 0.03), the cartridge stroke (MS 0.03), shoulder-strap tightening over the stroke (MS 0.02) and the RECARO side-mount insert (MS 0.17, verify with RECARO).
- **Chassis FE:** all 13 load cases positive, including two new seat cases: LC12 seat bottomed at 20 g x 1.33 (MS 4.66) and LC13 FIA harness pull (MS 2.74). Raised hoop rollover LC7 MS 0.09. Torsional stiffness 4470 kN·m/deg.
- **Open item (carried from rev C):** the 14 CFR 27.562 vertical case (9.14 m/s) is still not met; gear + plank + seat stroke absorb about 5.7 m/s. A stroking skid gear is the recommended fix. The seat swap does not change this.

## Mass
- Chassis parts 263.27 kg (rev D.5) to 269.55 kg (rev D.6): **+6.3 kg**. Main deltas: cradle and posts +7.4, RECARO 4.6 vs moulded seat 6.34, BH3 +1.1, FR1 +1.0, tub and rear structure +0.8 (hump), shoulder lugs -2.6 (lap and crotch lugs moved to the cradle).
- Take-off mass about **1759.8 kg against DGW 1760 kg: 0.2 kg of margin left.** Any further growth needs a lightening pass or a DGW review.

## Before the first build
1. FA-S1: measure the delivered seat against HX-D-607 (mount pattern, H-point, headrest, insert rating) before the brackets are drilled.
2. Get written confirmation from RECARO Motorsport that a 38° recline is inside the seat's homologated installation range.
3. Batch-test the crush cartridges (TL-S4) and run T-S1..T-S5.

## Folders
| Folder | Contents |
|---|---|
| drawings | HX-D-600..609, 690 and tooling HX-D-650..653, PDF + PNG, A3, mm [in]. Merged: HX-D-6xx_rev-D6_seat-drawing-set.pdf (29 pp) |
| step / stl | Full rev D.6 chassis (56 parts) + assembly, mm |
| tooling | TL-S1..TL-S4 STEP + STL |
| analysis | Seat calcs, fit check, chassis hand calcs, FE results, part masses |
| source | Parametric source of the D.6 model, analysis and drawings (run with HX_REV=D6) |
