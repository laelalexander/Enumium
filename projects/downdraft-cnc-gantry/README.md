# DDT-38 downdraft table + DCG-38 bolt-on CNC router gantry

Two machines, one design source.

- **DDT-38**: an in-house rebuild of the shop's Diversi-Tech DOWNDRAFT 3x8 EO (serial 11684-0809-1118, 10 HP 460 V 3-ph, built 2008). It is a full fabrication set: frame, cabinet, filter bays, baffle top, hood, blower box and starter.
- **DCG-38**: an optional router gantry that bolts onto the table and leaves the downdraft working underneath. It has X travel 2166 mm, Y 860 mm and Z 180 mm, a 2.2 kW ER20 spindle, closed-loop steppers and a Mesa 7I96S running Nero Machine Logic.

Every number lives in `design/params.py` together with its basis: published, nameplate, photo, engineered or bought. Anything about the user's own table that the maker does not publish is a TO MEASURE line in the survey (`survey/DDT-38-survey.pdf`). None of those values is guessed into the build.

## What is here

| Folder | Contents |
|---|---|
| `design/` | Parameters, part library (sheet metal with flat patterns, plates, profiles, bought parts), `table.py`, `gantry.py`, `fixtures.py` |
| `cad/` | `build.py`: GLB groups for the twin, a STEP file per made part and assembly STEP files. `dxf_export.py`: cut files |
| `drawings/` | `DDT-38-drawing-set.pdf` and `DCG-38-drawing-set.pdf`. Each set has a cover/index, GA with balloons and parts list, sections, weldments, every part sheet, fixtures and electrical. Sheet SVG and PDF files are in `out/` |
| `dxf/` | Flat patterns and profile plates in mm and in. Layers: CUT, DRILL (holes under 10 mm: mark and drill), BEND and MARK. `index.csv` lists them |
| `electrical/` | One netlist per machine. It generates the schematics, panel layouts, wire lists and CSVs (`out/ddt`, `out/dcg`) |
| `fixtures/` | F-01 rail gauge, F-02 bracket drilling fixture, F-03 tube-sheet weld fixture, F-04 base-frame weld fixture |
| `bom/` | `DDT-38-BOM.xlsx` and `DCG-38-BOM.xlsx`, each with made parts, bought mechanical, electrical, cut list, sheet stock and fixtures (CSV copies alongside) |
| `survey/` | TO MEASURE sheet for the user's own table, as PDF plus a CSV to fill in |
| `nml/` | Nero Machine Logic profile for the gantry: machines entry and machine-functions entry. `sim/models/dcg-38/rig.json` |
| `sim/` | 3D twin with a loading screen, jog, blower airflow, a demo path and click-a-part cards. Run `node sim/server.js 8812` and open `/sim/index.html` (`?m=ddt` gives the table only) |
| `docs/` | `airflow.md`, `gantry-engineering.md`, `build-sequence.md` |

## Regenerate

```
python cad/build.py            # GLBs + STEP
python cad/dxf_export.py       # DXF cut files
python electrical/build_ele.py # electrical sheets + CSV wire lists
python drawings/build_all.py   # mechanical + fixture sheets, merges the two drawing sets
python bom/make_bom.py         # BOM workbooks
python survey/make_survey.py   # survey sheet
python nml/make_profile.py     # Nero Machine Logic profile + rig
python sim/make_parts_json.py  # twin part cards
```

After you fill in the survey, change only `design/params.py` and re-run the generators above. Nothing else holds a copy of the numbers.
