# NAT-500 aerobic treatment system

> **Final design: [rev B, fiberglass](rev-b-fiberglass/README.md).** Everything below and in the other folders here is rev A, precast concrete. It is kept on file and is **not in final**.

| Rev | Date | Design | Status |
| --- | --- | --- | --- |
| B | 2026-12-22 | Three round fiberglass tanks, cone clarifier. Owner chose fiberglass | Final, for review |
| A | 2026-12-22 | Two precast concrete tanks | Not in final, replaced by rev B |

A 500 gallon-per-day aerobic septic system in precast concrete, designed to be tested to NSF/ANSI 40 and 245 for Oklahoma (OAC 252:641). Noitavonne Manufacturing, NERO Design Studios. Revision A, 2026-12-22.

**Not certified.** It may not be sold or installed as a certified unit until an ANSI-accredited body lists it. The concrete design is preliminary and needs a Professional Engineer's seal.

## How it works

| Stage | Size | Job |
| --- | --- | --- |
| Trash / anoxic compartment | 761 gal | Settles solids, removes nitrate from the recycle |
| Aeration compartment | 623 gal | Floating carriers grow the bacteria, one 150 W air pump feeds four discs |
| Clarifier | 357 gal | Two 60° hoppers, two airlifts return 3 times the flow to the front |
| Tablet chlorinator | - | For spray systems |
| Pump tank PT-1300 | 1,311 gal | Doses the spray or drip field, 524 gal usable below half full |

## Where things are

| Path | What |
| --- | --- |
| `design/params.py` | Every dimension and assumption, with its basis |
| `docs/calculations.md` | Process, hydraulic, structural and flotation calculations |
| `cad/out/` | STEP files per part, assembly STEP, GLB models |
| `drawings/NAT-500-drawing-set.pdf` | 21 sheets, tanks, internals, electrical, casting forms |
| `dxf/` | Cut files in mm and in |
| `electrical/wire-list.csv` | Wire list |
| `bom/NAT-500-BOM.xlsx` | Parts, concrete and steel, prices, forms |

## Rebuild after a change

Needs Python 3.11 or later with the packages in `requirements.txt`. Edit `design/params.py`, then run:

```
python3 calc/run_calcs.py
python3 cad/build.py
python3 drawings/build_all.py
python3 bom/make_bom.py
```

`run_calcs.py` prints a `FAIL` list, which must be empty. `cad/build.py` reports solids that collide. The slab casting forms are described in the parts list but not drawn yet.
