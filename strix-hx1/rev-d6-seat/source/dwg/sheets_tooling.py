"""Tooling drawings for the Strix HX-1 rev D chassis (HX-D-1xx): moulding route, master plugs, female layup moulds,
bulkhead locator posts, main-hoop weld fixture, hatch drill templates and the ply book (flat patterns)."""
import json
import math
import os
import sys

import numpy as np
from matplotlib.patches import Polygon as MPoly

import common as C
import chassis_params as P
import kit
import layout as L
from drawlib import BLUE, RED, Sheet, finish, fmt, FLOW_BOTTOM
from sheets_parts import part_sheet

TJ = json.load(open(os.path.join(C.OUT, "tooling.json")))
PJ = json.load(open(os.path.join(C.OUT, "plies.json"))) if os.path.exists(os.path.join(C.OUT, "plies.json")) else {}
SPLIT = 760.0

TOOL_TOL = {
    "PLUG": ["UNLESS OTHERWISE SPECIFIED:", "MASTER PLUG, TOOLING BOARD", "PROFILE TO CAD OML ±0.20 [±.008]", "SURFACE Ra 0.4 µm AFTER POLISH",
             "TABLE FLAT 0.3 [.012] OVER 1 m", "DATUM BUSH POSITION ±0.05 [±.002]", "DO NOT SCALE THE DRAWING"],
    "MOULD": ["UNLESS OTHERWISE SPECIFIED:", "CFRP LAYUP MOULD (AUTOCLAVE)", "MOULD FACE ±0.25 [±.010] TO CAD", "FLANGE FLAT 0.5 [.020] / 1 m",
              "STATION MARKS ±0.3 [±.012]", "VACUUM LOSS < 5 mbar / 15 min", "DO NOT SCALE THE DRAWING"],
    "FIX": ["UNLESS OTHERWISE SPECIFIED:", "WELDED + MACHINED STEEL FIXTURE", "LOCATING FACES ±0.05 [±.002]", "HOLE POSITION ±0.05 [±.002]",
            "WELDMENT ±1.0 [±.039]", "STRESS RELIEVE BEFORE MACHINING", "DO NOT SCALE THE DRAWING"],
    "JIG": ["UNLESS OTHERWISE SPECIFIED:", "MACHINED JIG, 6082-T6", "BUSH BORES Ø10 H7 [.3937 +.0006/-0]", "BUSH POSITION ±0.05 [±.002]",
            "CONTACT FACE TO CAD ±0.10 [±.004]", "BREAK EDGES 0.5 [.020]", "DO NOT SCALE THE DRAWING"],
}
import drawlib as DL
DL.TOL.update(TOOL_TOL)

ROUTE = [["STEP", "OPERATION", "TOOL", "OUTPUT / CHECK"],
         ["1", "Build plug core: welded steel strongback + bonded HD PU board blocks, rough-cut 5 [.20] over the OML", "TL-P1..P4",
          "Board bondlines staggered, no voids > 2 mm"],
         ["2", "5-axis CNC finish to the CAD OML; scribe trim lines, stations and split line 0.3 [.012] deep", "TL-P1..P4",
          "CMM / laser-tracker report, profile ±0.20"],
         ["3", "Seal (epoxy sealer x3), sand 400-800-1200, polish; fit Ø20 H7 datum bushes in the table", "TL-P1..P4",
          "Ra <= 0.4 µm, gloss check"],
         ["4", "Release plug (semi-permanent, 5 coats); lay tooling gelcoat ply + CFRP tooling prepreg to 12 [.47]; cure 55 °C on the plug under vacuum",
          "TL-M1..M4", "Debulk every 4 plies, thermocouples on the plug"],
         ["5", "Bond the CFRP egg-crate + side plates + base frame with tooling paste; transfer the datum bushes; demould",
          "TL-M1..M4", "Datum bush positions to the plug ±0.05"],
         ["6", "Freestanding post-cure to 180 °C [356 °F] (step 1 °C/min, hold 4 h); drill flange holes; vacuum + leak test",
          "TL-M1..M4", "Vacuum loss < 5 mbar / 15 min; laser-tracker check of the face"],
         ["7", "Seal + release the mould; lay up the part (HX-D-003 laminate, PT ply book HX-D-150); bag; autoclave 120 °C, 3 bar",
          "TL-M1..M4, PT plies", "Cure record, witness coupons"],
         ["8", "Lower halves stay in the moulds: fit the locator posts, paste-bond the bulkheads at true stations", "TL-B-*",
          "Station check ±0.5 [.020] before the bond cures"],
         ["9", "Close with the upper half (scarf joint at WL 760), second cure; drill hatch rings with the templates", "TL-D1..D3",
          "Hole position ±0.2, NDI of the joint"],
         ["10", "Weld the main hoop + braces in the fixture, stress relieve on the fixture, penetrant test", "TL-H1",
          "Feet / brace-foot hole patterns fit the cell without force"]]


def tool_index():
    s = Sheet("HX-D-100", "Tooling index + moulding route", "TL-*", "SEE TOOL LIST", "-", "NTS", tol="REF")
    rows = [["TOOL No.", "DESCRIPTION", "MATERIAL", "MASS kg [lb]", "DWG"]]
    for pid, m in TJ.items():
        rows.append([pid, m["name"], m["material"], "%.0f [%.0f]" % (m["mass_kg"], m["mass_kg"] * 2.2046), kit.DRAWING_OF.get(pid, "-")])
    yb = s.table(14, 284, [], rows, title="TOOL LIST (CAD MASS; PLUG MASS = SOLID BOARD EQUIVALENT, SEE NOTE 2)")
    yb = s.table(14, yb, [], ROUTE, title="MOULDING ROUTE - SURVIVAL CELL AND REAR STRUCTURE")
    s.notes(14, yb, [
        "1. All tools are modelled in vehicle axes (STA, BL, WL in mm). The split plane of every shell is WL 760 [29.921]; lower halves are"
        " laid up face-up, upper halves are laid up inverted (mould turned over on its base frame).",
        "2. Master plugs are drawn as solid envelopes. Build them as a welded steel or MDF egg-crate strongback skinned with 75 [2.95] of"
        " bonded HD PU tooling board (0.7 g/cc); the CAD mass is the solid-board equivalent, the built plug is about 40 % of it.",
        "3. Moulds are CFRP (tooling prepreg) so their expansion matches the part: a tooling-board or aluminium mould would grow 6-8 [.24-.31]"
        " over the 2.4 m cell at the 120 °C cure and the bulkhead stations would not hold ±0.5 [.020].",
        "4. DRAFT: the tub side walls inside the sidepods are vertical (0° draft to the split plane). Demould with release film on the sides and"
        " the four air-injection ports in each lower mould; if the first-article demould fails, raise ECO for 1° draft on the tub walls.",
        "5. Every mould gets 6 thermocouple wells (K-type) and 2 vacuum ports on the flange; leak test before every cure.",
        "6. Tool marking: engrave tool No., revision, vehicle axes arrows and the split line on each tool (5 [.20] text).",
    ], title="TOOLING NOTES")
    return finish("HX-D-100", "Tooling index + moulding route", "tooling-index", s, list(TJ))


def _info(pid):
    return TJ[pid]["info"]


def plug_sheet(num, pid):
    m = TJ[pid]
    inf = _info(pid)
    lower = "lower" in m["name"]
    notes = [
        "1. Master plug (male) of the %s: the structural OML below / above the split plane WL 760 [29.921], plus a 50 [1.97]"
        " table on the split plane extending 200 [7.87] past the mould flange line." % m["name"].split(", ")[1],
        "2. Mould surface extends %s past the part trim line at the open ends (bag and trim allowance)." % fmt(150, 0),
        "3. Construction: welded S355 RHS strongback (100x100x5), MDF 25 egg-crate at 300 [11.81] pitch, HD PU tooling board 75 [2.95]"
        " bonded with board paste, CNC 5-axis finish from this STEP (OML, no offset). Stock allowance before finish: 5 [.20].",
        "4. Scribe on the plug (0.3 [.012] V): part trim lines, bulkhead / frame stations (HX-D-001), split line, ply zone boundaries (HX-D-150).",
        "5. 4 x Ø20 H7 datum bushes (hardened, bonded) in the table at the corners shown; they are transferred to the mould flange.",
        "6. Seal 3 coats epoxy sealer, wet sand to 1200, polish; Ra <= 0.4 µm. Inspection: laser tracker / CMM against the CAD, report attached.",
        "7. Lay-up orientation: %s. Extent STA %s to %s, max half-width %s." % (
            "plug stands on its table, OML pointing DOWN, i.e. inverted; turn it over to take the mould" if lower else
            "plug stands on its table, OML pointing UP", fmt(inf["xa"], 0), fmt(inf["xb"], 0), fmt(inf["Y"], 0)),
    ]
    return part_sheet(num, m["name"], pid, [["stbd", "front"], ["below" if lower else "plan", "iso"]], "PLUG", m["material"],
                      "SEALED + POLISHED", notes, "plug-" + pid.lower(), region=(14, 118, 406, 268), poly=True, max_rows=8, hidden=False)


def mould_sheet(num, pid):
    m = TJ[pid]
    inf = _info(pid)
    lower = "lower" in m["name"]

    def extra(s, views, n, ytab):
        yb = ytab
        rows = [["FRAME", "STA mm [in]", "PLATE"]] + [["F%d" % (i + 1), fmt(x, 0), "12 [.472] CFRP tooling plate"] for i, x in enumerate(inf["frames"])]
        s.table(14, yb, [], rows, title="EGG-CRATE FRAME STATIONS")

    notes = [
        "1. Female layup mould for the %s, taken off master plug %s (HX-D-10x)." % (m["name"].split(", ")[1], pid.replace("M", "P")),
        "2. Mould face: tooling gelcoat ply + CFRP tooling prepreg (2x2 twill 650 g/m2 class), 12 [.472] total, quasi-isotropic, balanced"
        " and symmetric so the face does not warp at post-cure.",
        "3. Flange on the split plane WL 760 [29.921], 150 [5.91] beyond the face, 12 [.472] thick: bag sealant land, locator-post holes,"
        " vacuum ports. End returns 150 [5.91] at the open ends.",
        "4. Egg-crate: transverse 12 [.472] CFRP plates at the frame stations, slotted half-lap into two longitudinal side plates and a"
        " 20 [.787] base frame; lightening windows let the autoclave gas circulate. Bond with tooling paste, fillet 10 [.39].",
        "5. Post-cure freestanding to 180 °C [356 °F]; 6 thermocouple wells; 4 air-injection ports (M10, plugged in service) for demould.",
        "6. Laid up %s. Parts cure at 120 °C [248 °F], 3 bar [44 psi] (HX-D-003)." % ("face-up" if lower else "inverted, face-up on its base frame"),
        "7. Acceptance: laser-tracker check of the face (±0.25), vacuum loss < 5 mbar / 15 min, first-article part measured at every station.",
    ]
    return part_sheet(num, m["name"], pid, [["stbd", "front"], ["plan" if lower else "below", "iso"]], "MOULD", m["material"], "SEALED + RELEASED",
                      notes, "mould-" + pid.lower(), region=(14, 118, 406, 268), poly=True, max_rows=80, extra=extra, hidden=False,
                      table_title="FLANGE HOLES (FLANGE AT WL 760 [29.921]; X, Y, Z FROM THE TOOL DATUM CORNER)")


def locators():
    pids = [p for p in TJ if p.startswith("TL-B-")]
    rows = [["TOOL", "BULKHEAD", "FACE STA mm [in]", "BH THK", "MOULD"]]
    for p in pids:
        inf = _info(p)
        rows.append([p, inf["name"], fmt(inf["face"], 1), fmt(inf["t"], 1), "TL-M1" if inf["xk"] > -50 else "TL-M3"])

    def extra(s, views, n, ytab):
        s.table(14, ytab, [], rows, title="LOCATOR SET: BLADE FACE = BULKHEAD AFT FACE")
    notes = [
        "1. One pair of posts per bulkhead / frame, one each side, dowelled (2 x Ø12 H7) and bolted (1 x M12) to the lower-mould flange.",
        "2. Post: S355 base plate 16 [.63] + upright 40 x 90, welded, stress relieved, then the locating face machined square to the base.",
        "3. Blade: 6082-T6 plate 10 [.394]; the face toward the nose is the bulkhead AFT face plane (table). The blade reaches inside the inner"
        " mould line with 4 [.16] clearance to the skin; M10 to the upright through a slotted hole for ±3 [.12] BL adjustment, then pinned.",
        "4. Use: dry-fit the bulkhead, check the gap to the skin (1 [.04] max), apply paste, push the bulkhead against both blades with"
        " 2 toggle clamps (DE-STA-CO 225-U or equal) per side, check the station with a steel rule from the datum bush (±0.5 [.020]).",
        "5. Remove posts only after the bond has cured (24 h at RT or 1 h at 66 °C [150 °F]).",
    ]
    return part_sheet("HX-D-120", "Bulkhead locator posts", pids, None, "FIX", "S355 / 6082-T6", "ZINC PLATE / ANODIZE",
                      notes, "bulkhead-locators", each=("front", "stbd", "iso"), holes_from=pids[0], max_rows=0, extra=extra)


def hoop_fixture():
    inf = _info("TL-H1")
    notes = [
        "1. Fixture in vehicle axes: the BH3-simulator plate face is the BH3 aft face (STA %s). The 12 x M10 holes are the true foot-fitting"
        " pattern of ST-C23 (table). Brace-foot posts carry the ST-C23B pattern at the FR1 deck." % fmt(inf["xb3"], 1),
        "2. Base: S355 plate 25 [.98], machined flat 0.1 [.004]; simulator plate 20 [.79] with 4 gussets; crown column with a 90° V-cradle"
        " at the crown node height WL %s (tube centre line)." % fmt(inf["zt"], 0),
        "3. Weld sequence: bolt both foot fittings ST-C23 and brace feet ST-C23B to the fixture; place the crown node in the cradle; tack the"
        " legs, then the braces; full GTAW in the purge chamber; stress relieve 650 °C [1200 °F] 2 h WITH the fixture bolted.",
        "4. After stress relief: unbolt; the hoop must drop onto the cell hard points without force (fit check on the cell, HX-D-030).",
        "5. Fixture is checked with a laser tracker before first use and every 10 hoops: hole patterns ±0.05, crown height ±0.2.",
    ]
    return part_sheet("HX-D-130", "Main-hoop weld fixture", "TL-H1", [["front", "stbd"], ["plan", "iso"]], "FIX",
                      TJ["TL-H1"]["material"], "BLACK OXIDE", notes, "hoop-weld-fixture", region=(14, 118, 406, 268), poly=True,
                      max_rows=20, hidden=False)


def drill_templates():
    pids = ["TL-D1", "TL-D2", "TL-D3"]
    notes = [
        "1. Conformal drill templates for the structural hatch rings: 8 [.315] shell machined to sit on the OML, with a 6 [.236] spigot that"
        " drops into the hatch opening (0.2 [.008] clearance per side) to locate it.",
        "2. Bush bores Ø10 H7: press DIN 179 drill bushes Ø6.6 x 10 OD (M6 clearance). Drill through the deck and the doubler land together;"
        " then fit the nut plates, then drill the hatch panel through the same template turned over (match drilled set).",
        "3. 2 x Ø25 handle holes. Machine from 6082-T6 billet (STEP), or for one-off use print in PA12-CF with pressed steel bushes.",
        "4. Hole pattern: M6 at 60 [2.36] pitch (TL-D1, TL-D2) and 70 [2.76] (TL-D3), 15 [.59] outside the cut line; positions in the table.",
    ]
    return part_sheet("HX-D-140", "Hatch drill templates", pids, None, "JIG", "6082-T6", "CLEAR ANODIZE", notes, "drill-templates",
                      each=("plan", "stbd", "iso"), holes_from="TL-D1", max_rows=40)


def ply_book():
    """Ply book: every flat pattern drawn true to scale (1:20) per mould, with the cut table."""
    sheets = []
    moulds = sorted(set(v["mould"] for v in PJ.values()))
    for mid in moulds:
        plies = [(k, v) for k, v in PJ.items() if v["mould"] == mid]
        s = Sheet("HX-D-150", "Ply book: flat patterns (outer + inner skins)", "PT*-PLY*", "T700S / EPOXY PREPREG", "-", "1:20", tol="COMP")
        k = 1 / 20.0
        x0, y0, x1, y1 = 16, 130, 404, 272
        # shelf packing in sheet mm
        cx, cy, rowh = x0, y1, 0.0
        s.vtitle(210, 284, "%s - %s: FLAT PATTERNS 1:20 (CUT LINE = NET + 12.5 [.49] OVERLAP)" % (mid, TJ[mid]["name"].split(", ")[1].upper()), 330)
        for pid, v in plies:
            P_ = np.array(v["outline"]) * k
            N_ = np.array(v["net"]) * k
            mn = P_.min(0)
            w, h = P_.max(0) - mn
            if cx + w > x1:
                cx, cy, rowh = x0, cy - rowh - 9, 0.0
            if cy - h < 76:
                s = None
                break
            off = np.array([cx, cy - h]) - mn
            s.ax.add_patch(MPoly(P_ + off, closed=True, fill=False, ec="k", lw=0.5))
            s.ax.add_patch(MPoly(N_ + off, closed=True, fill=False, ec=BLUE, lw=0.25, ls="--"))
            c = (P_ + off).mean(0)
            s.ax.annotate("", xy=(c[0] + 8, c[1] - 3), xytext=(c[0] - 8, c[1] - 3),
                          arrowprops=dict(arrowstyle="-|>,head_width=0.25,head_length=0.8", lw=0.5, color=RED))
            s.text(c[0], c[1] + 1, pid.split("-")[1], ha="center", va="bottom", fontweight="bold", _mm=2.5)
            cx += w + 8
            rowh = max(rowh, h)
        if s is None:
            raise RuntimeError("ply book page overflow " + mid)
        rows = [["PLY", "PANEL", "STA FROM..TO mm", "CUT W x H mm [in]", "NET m²", "DRAPE STRAIN", "DXF"]]
        for pid, v in plies:
            rows.append([pid, v["panel"], "%d..%d" % tuple(v["sta"]), "%s x %s" % (fmt(v["cut_w"], 0), fmt(v["cut_h"], 0)),
                         "%.3f" % v["net_area_m2"], "%.2f %%%s" % (v["strain_pct"], " DART" if v["dart"] else ""), v["dxf"]])
        yb = s.table(14, 74, [], rows, title="CUT TABLE %s (EVERY PATTERN IS CUT ONCE PER PLY OF THE SKIN STACK)" % mid)
        s.notes(14, yb, [
            "1. Patterns come from the CAD OML flattened by least-squares conformal mapping; the drape strain column is the 99.5th-percentile"
            " fibre-length change between pattern and surface (limit 3 %; DART = slit and overlap 25 [.98] at the worst curvature).",
            "2. Red arrow = 0° = vehicle +X. Cut 0/90 plies along the arrow, ±45 plies at 45° to it (nest on the roll accordingly, 1250 roll).",
            "3. Outer skin and inner skin use the same patterns (inner skin trimmed on the net line - blue dashed); cores are cut from the net line"
            " inset by the skin thickness, chamfered 30° at every edge.",
            "4. Skin stacks per zone: HX-D-003 laminate schedule. Stagger the panel butt lines 50 [1.97] between consecutive plies.",
            "5. Full-size DXF for the cutter: one file per pattern, layers CUT (with overlap), NET, FIBRE, TEXT.",
        ], title="PLY BOOK NOTES")
        sheets.append(s)
    return finish("HX-D-150", "Ply book: flat patterns (outer + inner skins)", "ply-book", sheets, [])


def run(only=None):
    jobs = [("HX-D-100", tool_index)]
    for i in range(1, 5):
        jobs.append(("HX-D-10%d" % i, lambda i=i: plug_sheet("HX-D-10%d" % i, "TL-P%d" % i)))
        jobs.append(("HX-D-11%d" % i, lambda i=i: mould_sheet("HX-D-11%d" % i, "TL-M%d" % i)))
    jobs += [("HX-D-120", locators), ("HX-D-130", hoop_fixture), ("HX-D-140", drill_templates), ("HX-D-150", ply_book)]
    # index sheet last so its DWG column is filled
    jobs = jobs[1:] + jobs[:1]
    for num, f in jobs:
        if only and num not in only:
            continue
        f()


if __name__ == "__main__":
    run(sys.argv[1:] or None)
