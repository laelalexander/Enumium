# NAT-500 rev B, fiberglass

The final design of the NAT-500: a 500 gallon-per-day aerobic septic system in three round fiberglass tanks, designed to be tested to NSF/ANSI 40 and 245 for Oklahoma (OAC 252:641). Noitavonne Manufacturing, NERO Design Studios. 2026-12-22.

**Not certified.** Do not sell or install it as a certified unit. Oklahoma also needs IAPMO or CSA certification of the fiberglass tanks (OAC 252:641-7-2), and a Professional Engineer must seal the design.

| Stage | Size | Job |
| --- | --- | --- |
| Trash tank | 1,237 gal | Settles solids, removes nitrate from the recycle |
| Aeration tank | 987 gal around the cone | Moving carriers, six air discs, one 200 W air pump |
| Cone clarifier | 202 gal | Closed 60° cone hung in the aeration tank, one airlift returns 3 times the flow |
| Tablet chlorinator | - | For spray systems |
| Pump tank | 1,216 gal | 510 gal usable below half full |

All three bodies come from one mold. An empty tank floats in wet ground, so the anchor slab on FG-301 is part of the system.

| Path | What |
| --- | --- |
| `design/params.py` | Every dimension and assumption, with its basis |
| `docs/calculations.md` | Process, laminate, buckling, flotation |
| `cad/out/` | STEP per part, assembly STEP, GLB models |
| `drawings/NAT-500-rev-B-drawing-set.pdf` | 24 sheets, molds and electrical included |
| `dxf/` | Cut files in mm and in |
| `bom/NAT-500-rev-B-BOM.xlsx` | Parts, ply areas, glass and resin, prices, molds |

To rebuild, use the packages in `../requirements.txt`, then run `calc/run_calcs.py`, `cad/build.py`, `drawings/build_all.py` and `bom/make_bom.py` in that order. The `FAIL` list must be empty. `cad/build.py` reports one overlap, the chlorinator on its pipe, which is the glued joint.
