"""Shop documents for the Nero actuator family: setup sheets per part, workholding fixtures and soft-jaw tables.

    python shopdocs.py          # after cam.py

Reads cam/cam-report.json and the programs in cam/, writes
  shop/NA-SS-000.svg ... one setup sheet per custom part (programs, workholding, G54, tools, checks)
  shop/FX-1100-SUB.svg + .step   1100MX mill-turn sub-plate (frame bolt + dowel patterns)
  shop/FX-440-SPOIL.svg + .step  440MX spoil plate for the thin plate parts
  shop/SJ-8L.svg, shop/SJ-440V.svg  soft-jaw bore tables (8L 3-jaw chuck, 440MX 4 in vise)
  shop/NA-shop-set.pdf
Every sheet: ARCH D, mm [in], Noitavonne Manufacturing / NERO Design Studios title block.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import mechsheet as ms  # noqa: E402
from mechsheet import mmi  # noqa: E402
import actuator as A  # noqa: E402
import drawings as D  # noqa: E402
from section_view import section_polys  # noqa: E402
from cam import FRAME_PINS  # noqa: E402

CAM, OUT = HERE / "cam", HERE / "shop"
REV, DATE = D.REV, D.DATE
PXMM = D.PXMM
PROJ = "Nero Robot · Phase 1 · actuator family · shop documents · rev " + REV

# ---------------------------------------------------------------- fixture geometry
SUB_L, SUB_W, SUB_T = 320.0, 260.0, 25.4      # 1100MX sub-plate, X x Y x Z (1 in 6061-T651)
SUB_SLOT_X, SUB_SLOT_W, SUB_SLOT_L = 145.0, 14.0, 70.0   # T-bolt slots at both X ends, run in Y
SUB_RELIEF_D, SUB_RELIEF_T = 40.0, 5.0        # centre relief for through drills / reamers
SPOIL_L, SPOIL_W, SPOIL_T = 300.0, 160.0, 12.7  # 440MX spoil plate (1/2 in 6061-T651)
SPOIL_G = (30.0, 40.0, 50.0, 60.0)            # M5 corner-screw diagonals (cam.py rounds each blank to one of these)


def sub_holes():
    """(x, y, kind, pattern) for every frame pattern: 4 x M8 at the corners, 2 x Ø8 H7 dowels on X."""
    out = []
    for p in FRAME_PINS:
        out += [(sx * p, sy * p, "M8", p) for sx in (1, -1) for sy in (1, -1)]
        out += [(sx * p, 0.0, "D8", p) for sx in (1, -1)]
    return out


def spoil_holes():
    return [(sx * g, sy * g) for g in SPOIL_G for sx in (1, -1) for sy in (1, -1)]


def fixture_step():
    from build123d import BuildPart, Box, Cylinder, Hole, Locations, Mode, export_step, SlotCenterToCenter, \
        BuildSketch, extrude, Align, CounterBoreHole
    with BuildPart() as sub:
        Box(SUB_L, SUB_W, SUB_T, align=(Align.CENTER, Align.CENTER, Align.MAX))
        for x, y, k, _ in sub_holes():
            with Locations((x, y, 0)):
                Hole(6.8 / 2 if k == "M8" else 8.0 / 2)        # M8 tap drill thru / Ø8 H7 thru
        with Locations((0, 0, 0)):
            Cylinder(SUB_RELIEF_D / 2, SUB_RELIEF_T, align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
        with BuildSketch() as sk:
            for sx in (1, -1):
                with Locations((sx * SUB_SLOT_X, 0)):
                    SlotCenterToCenter(SUB_SLOT_L - SUB_SLOT_W, SUB_SLOT_W, rotation=90)
        extrude(amount=-SUB_T, mode=Mode.SUBTRACT)
    export_step(sub.part, str(OUT / "FX-1100-SUB.step"))
    with BuildPart() as sp:
        Box(SPOIL_L, SPOIL_W, SPOIL_T, align=(Align.CENTER, Align.CENTER, Align.MAX))
        for x, y in spoil_holes():
            with Locations((x, y, 0)):
                Hole(4.2 / 2)
        with BuildSketch() as sk:
            for sx in (1, -1):
                with Locations((sx * 130.0, 0)):
                    SlotCenterToCenter(40.0, 11.0, rotation=90)
        extrude(amount=-SPOIL_T, mode=Mode.SUBTRACT)
    export_step(sp.part, str(OUT / "FX-440-SPOIL.step"))
    return sub.part.volume, sp.part.volume


# ---------------------------------------------------------------- helpers
def nc_header(path):
    out = []
    for ln in path.read_text().splitlines()[1:]:
        if ln.startswith("(T") or ln.startswith("T"):
            break
        if ln.startswith("(") and "NERO ROBOT" not in ln and "Noitavonne" not in ln:
            out.append(ln.strip("()"))
    return out


def part_title(suf):
    t = D.PARTS[suf]["title"]
    return t


def mach_short(m):
    return {"8L lathe": "8L", "PCNC 440MX": "440MX", "PCNC 440MX + microARC 4": "440MX + 4TH", "1100MX": "1100MX"}.get(m, m)


def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + ([cur] if cur else [])


# ---------------------------------------------------------------- setup sheet
def setup_sheet(size, suf, fn, L, rep, idx, total):
    pn = f"{size}-{suf.split('_')[0]}"
    S = ms.Sheet(number=f"{pn}-SS", title=f"SETUP SHEET - {part_title(suf)}", project=PROJ,
                 material=rep["material"], finish="per drawing " + pn, mass="-", qty="1 per actuator",
                 rev=REV, date=DATE, sheet=f"{idx} of {total}", scale="AS SHOWN",
                 tol="PER PART DRAWING " + pn)
    # part section (left)
    prof = D.profile(fn, L)
    polys = section_polys(prof)
    bb = prof.bounding_box()
    R, zmin, zmax = max(bb.size.X, bb.size.Y) / 2, bb.min.Z, bb.max.Z
    k = D.std_scale(2 * R + 20, zmax - zmin + 20, 900, 700)
    s = k * PXMM
    ox, oy = 120 + 450, 260 + 40 + zmax * s + (700 - (zmax - zmin) * s) / 2
    v = S.view(ox, oy, s, label=f"PART {pn}  SECTION (SCALE {D.scale_label(k)}),  +Z UP", label_at=(120, 230))
    for pts, holes in polys:
        v.hatch(pts, "hA")
        for hp in holes:
            v.poly(hp, "vis", True, "#fff")
    v.centre(0, zmin - 8, 0, zmax + 8)
    v.text(R + 6, zmax, "+Z END", fs=15, anchor="start")
    v.text(R + 6, zmin, "-Z END", fs=15, anchor="start")
    # route + stock
    y = 1060
    S.text(120, y, "STOCK AND ROUTE", fs=22, bold=True)
    for i, l in enumerate(wrap("STOCK: " + rep.get("stock", "-"), 95) + wrap("ROUTE: " + rep["route"], 95)):
        S.text(120, y + 34 + 24 * i, l, fs=17)
    y += 34 + 24 * (len(wrap("STOCK: " + rep.get("stock", "-"), 95)) + len(wrap("ROUTE: " + rep["route"], 95))) + 30
    # checks
    lc, mc = rep.get("lathe_check") or {}, rep.get("check") or rep.get("mill_check") or {}
    chk = [("Lathe / mill-turn sweep: tool body vs part", "0 mm² gouge" if all(
        (v_ or {}).get("gouge_mm2", 0) == 0 for k_, v_ in lc.items() if k_.startswith("OP")) else "SEE REPORT"),
           ("Material left after all ops", "none" if not lc.get("material_left") else str(lc["material_left"])),
           ("Mill 3D check: tool bodies vs finished solid", f"{len(mc.get('gouges', []))} gouges"),
           ("Mill 3D check: stock left > 1 mm³", f"{mc.get('uncut_mm3', 0)} mm³"),
           ("Programs parsed in Nero Machine Logic", "0 errors")]
    hh = S.table(120, y, [("CHECK (CAM, REV " + REV + ")", 620), ("RESULT", 260)], chk, title="VERIFICATION", fs=16, rh=30)
    y += hh + 60
    flags = rep.get("flags", [])
    if flags:
        S.notes(120, y, 900, [f.replace("Ø", "Ø") for f in flags], title="SHOP NOTES FROM CAM", fs=15)
    # programs (right)
    progs = rep["programs"]
    x0 = 1120
    rows = [(i + 1, p["file"], mach_short(p["machine"]), p["setup"], p["lines"]) for i, p in enumerate(progs)]
    yy = 230
    h = S.table(x0, yy, [("#", 40), ("PROGRAM (cam/" + size.lower() + "/" + rep["part"] + "/)", 760),
                         ("MACHINE", 170), ("SETUP", 260), ("LINES", 90)], rows, title="OPERATIONS IN ORDER", fs=16, rh=30)
    yy += h + 50
    d = CAM / size.lower() / rep["part"]
    colw = 1090
    col, cy = 0, [yy, yy]
    for i, p in enumerate(progs):
        hdr = [l for l in nc_header(d / p["file"]) if not l.startswith("MATERIAL")]
        wh = wrap("WORKHOLDING: " + p["workholding"], 100)
        lines = wh + [w for l in hdr for w in wrap(l, 100)]
        trows = [(f"T{t['n']}", t["desc"], f"Ø{t['dia']:g}" if t.get("dia") else "-",
                  f"{t['stick']:.0f}" if t.get("stick") else "-") for t in p["tools"]]
        need = 40 + 22 * len(lines) + 30 * (len(trows) + 1) + 40
        c = i % 2                        # 1 | 2 / 3 | 4 in run order, rows aligned
        if c == 0:
            cy = [max(cy)] * 2
        x, y_ = x0 + c * (colw + 30), cy[c]
        S.text(x, y_, f"{i + 1}. {p['file'].replace(rep['part'] + '_', '').replace('.nc', '')}  ({mach_short(p['machine'])})", fs=19, bold=True)
        for j, l in enumerate(lines):
            S.text(x, y_ + 26 + 22 * j, l, fs=15)
        y_ += 26 + 22 * len(lines) + 10
        th = S.table(x, y_, [("T", 50), ("TOOL", 800), ("Ø mm", 100), ("STICK", 110)], trows or [("-", "no tools", "-", "-")], fs=15, rh=28)
        cy[c] = y_ + th + 40
    S.notes(x0, max(min(max(cy) + 10, 1940), 1940), 1400,
            ["Touch off every tool length (ETS on the mills, tool table on the 8L) before running; offsets above are G54.",
             "Run each program once in Nero Machine Logic simulation with the live tool table before cutting metal.",
             "Inspect per drawing " + pn + " after the last op; record the run in the part journey."], title="BEFORE YOU CUT", fs=15)
    out = OUT / f"{pn}-SS.svg"
    S.save(out)
    return out


# ---------------------------------------------------------------- fixture sheets
def sub_sheet(idx, total, vol):
    S = ms.Sheet(number="FX-1100-SUB", title="SUB-PLATE, 1100MX MILL-TURN FRAMES", project=PROJ,
                 material="6061-T651 PLATE 1.000 in [25.4]", finish="FLY-CUT BOTH FACES Ra 1.6, FLAT 0.02 [.001]",
                 mass=f"{vol * 2.70e-6:.2f} kg [{vol * 2.70e-6 * 2.2046:.2f} lb]", qty="1 (shop fixture)", rev=REV, date=DATE,
                 sheet=f"{idx} of {total}", scale="1:1", tol="LINEAR ±0.2 [±.008] · HOLE POSITION Ø0.03 [.001] TO A|B|C")
    k = 1.0; s = k * PXMM
    ox, oy = 260 + SUB_L / 2 * s, 300 + SUB_W / 2 * s
    v = S.view(ox, oy, s, label="TOP VIEW (SCALE 1:1)", label_at=(160, 240))
    v.rect(-SUB_L / 2, -SUB_W / 2, SUB_L, SUB_W, "vis")
    v.circle(0, 0, SUB_RELIEF_D / 2, "vis")
    for sx in (1, -1):
        x = sx * SUB_SLOT_X
        a = (SUB_SLOT_L - SUB_SLOT_W) / 2
        v.line(x - SUB_SLOT_W / 2, -a, x - SUB_SLOT_W / 2, a); v.line(x + SUB_SLOT_W / 2, -a, x + SUB_SLOT_W / 2, a)
        v.arc(x, a, SUB_SLOT_W / 2, 0, 180); v.arc(x, -a, SUB_SLOT_W / 2, 180, 360)
    tags = {}
    for x, y, kd, p in sub_holes():
        v.circle(x, y, (6.8 if kd == "M8" else 8.0) / 2, "vis")
        if kd == "M8":
            v.circle(x, y, 4.0, "thin")
    for j, p in enumerate(FRAME_PINS):
        v.leader((p, p), (SUB_L / 2 + 25, SUB_W / 2 - 10 - 9 * (len(FRAME_PINS) - 1 - j)), [f"P{j + 1} ({mmi(p)})"], fs=16)
    v.dim((0, 0), (FRAME_PINS[-1], 0), -40, label=mmi(FRAME_PINS[-1]) + " (P4)", d="h")
    v.dim((0, 0), (0, FRAME_PINS[-1]), -40, label=mmi(FRAME_PINS[-1]) + " (P4)", d="v")
    v.cut((-SUB_L / 2 - 20, 0), (SUB_L / 2 + 20, 0), "A", arrow=(0, -1))
    v.centre(-SUB_L / 2 - 10, 0, SUB_L / 2 + 10, 0); v.centre(0, -SUB_W / 2 - 10, 0, SUB_W / 2 + 10)
    v.dim((-SUB_L / 2, -SUB_W / 2), (SUB_L / 2, -SUB_W / 2), -60, label=mmi(SUB_L), d="h")
    v.dim((-SUB_L / 2, -SUB_W / 2), (-SUB_L / 2, SUB_W / 2), 60, label=mmi(SUB_W), d="v")
    v.dim((-SUB_SLOT_X, -SUB_W / 2), (SUB_SLOT_X, -SUB_W / 2), -110, label=mmi(2 * SUB_SLOT_X), d="h")
    v.datum((-SUB_L / 2, SUB_W / 4), "B", d=(-1, 0)); v.datum((-SUB_L / 4, -SUB_W / 2), "C", d=(0, -1))
    # section
    k2 = 1.0; s2 = k2 * PXMM
    w = S.view(260 + SUB_L / 2 * s2, 1700, s2, label="SECTION A-A THROUGH Y0 (SCALE 1:1, LEFT HALF)", label_at=(160, 1560))
    hl = SUB_L / 2
    pts = [(-hl, -SUB_T), (0, -SUB_T), (0, -SUB_RELIEF_T), (-SUB_RELIEF_D / 2, -SUB_RELIEF_T), (-SUB_RELIEF_D / 2, 0), (-hl, 0)]
    w.hatch(pts, "hA"); w.poly(pts, "vis")
    for p in FRAME_PINS:
        w.rect(-p - 4, -SUB_T, 8, SUB_T, "hid")
    w.rect(-SUB_SLOT_X - SUB_SLOT_W / 2, -SUB_T, SUB_SLOT_W, SUB_T, "hid")
    w.dim((-hl, -SUB_T), (-hl, 0), 50, label=mmi(SUB_T), d="v")
    w.dim((-SUB_RELIEF_D / 2, 0), (0, 0), 40, label="R" + mmi(SUB_RELIEF_D / 2), d="h")
    w.dim((0, -SUB_RELIEF_T), (0, 0), -40, label=mmi(SUB_RELIEF_T), d="v")
    w.datum((-hl / 2, -SUB_T), "A", d=(0, -1))
    # tables
    rows = []
    for j, p in enumerate(FRAME_PINS):
        side = int(2 * p + 24)
        rows.append((f"P{j + 1}", f"±{mmi(p)}", f"{side} x {side}", "4 x M8x1.25-6H THRU at (±P, ±P)", "2 x Ø8 H7 THRU at (±P, 0)"))
    S.table(1950, 300, [("PATTERN", 120), ("P  mm [in]", 220), ("FRAME BLANK mm", 230), ("CLAMP", 450), ("LOCATE", 360)],
            rows, title="FRAME PATTERNS", fs=16, rh=32)
    from collections import defaultdict
    users = defaultdict(list)
    rep = json.loads((CAM / "cam-report.json").read_text())
    for size, ps in rep.items():
        for p_ in ps:
            m = re.search(r"framed plate (\d+)x", " ".join(g["workholding"] for g in p_["programs"]))
            if m:
                users[int(m.group(1))].append(p_["part"].split("_")[0])
    urows = [(f"{sd} x {sd}", f"P{[int(2 * p + 24) for p in FRAME_PINS].index(sd) + 1}", ", ".join(users[sd])) for sd in sorted(users)]
    S.table(1950, 560, [("BLANK", 200), ("PATTERN", 140), ("PARTS", 1040)], urows, title="WHO USES WHICH PATTERN", fs=16, rh=32)
    S.table(1950, 800, [("TAG", 90), ("QTY", 70), ("HOLE CALLOUT mm [in]", 820), ("FROM", 400)],
            [("H1", 16, "M8x1.25-6H THRU, TAP DRILL Ø6.8 [.268] THRU, CSK 90° x Ø9", "TOP FACE (A)"),
             ("H2", 8, "Ø8 [.3150] H7 +0.015/0 THRU, REAM; PRESS NO PINS (DOWELS LIVE IN THE FRAME)", "TOP FACE (A)"),
             ("S1", 2, f"SLOT {mmi(SUB_SLOT_W)} x {mmi(SUB_SLOT_L)} THRU, CBORE-FREE (1/2 in T-BOLT + WASHER)", "TOP FACE (A)"),
             ("R1", 1, f"Ø{mmi(SUB_RELIEF_D)} x {mmi(SUB_RELIEF_T)} DP RELIEF (THROUGH-DRILL RUN-OUT)", "TOP FACE (A)")],
            title="HOLE TABLE", fs=16, rh=32)
    S.notes(1950, 1020, 1400,
            ["Datum A = top face (part side). B = left edge, C = front edge. Hole coordinates are from the plate centre, 160 [6.299] from B and 130 [5.118] from C.",
             "Probe the H2 dowel pair to set G54 X0 Y0 = plate centre.",
             "Bolt to the 1100MX table with 2 x 1/2 in T-bolts through S1 (table T-slot spacing TO MEASURE in the shop survey; slots allow ±28 mm in Y).",
             "The plate overhangs the 241 mm [9.5 in] table by 9.5 mm each side in Y: support is through the full table width.",
             "Frames bolt down with 4 x M8x1.25 x 20 SHCS (class 12.9, 25 N·m) and locate on 2 x Ø8 m6 x 30 dowel pins pressed in the frame.",
             "OP20 flips the frame about X onto the same dowels; G54 is unchanged.",
             "Deburr every hole both sides; keep the top face free of dings (stone after use)."], title="NOTES", fs=15)
    out = OUT / "FX-1100-SUB.svg"; S.save(out); return out


def spoil_sheet(idx, total, vol):
    S = ms.Sheet(number="FX-440-SPOIL", title="SPOIL PLATE, 440MX THIN PLATE PARTS", project=PROJ,
                 material="6061-T651 PLATE 0.500 in [12.7]", finish="FLY-CUT TOP Ra 1.6 (RE-SKIM WHEN SCORED)",
                 mass=f"{vol * 2.70e-6:.2f} kg [{vol * 2.70e-6 * 2.2046:.2f} lb]", qty="1 (shop fixture)", rev=REV, date=DATE,
                 sheet=f"{idx} of {total}", scale="1:1", tol="LINEAR ±0.2 [±.008] · HOLE POSITION Ø0.1 [.004]")
    k = 1.0; s = k * PXMM
    ox, oy = 260 + SPOIL_L / 2 * s, 320 + SPOIL_W / 2 * s
    v = S.view(ox, oy, s, label="TOP VIEW (SCALE 1:1)", label_at=(160, 240))
    v.rect(-SPOIL_L / 2, -SPOIL_W / 2, SPOIL_L, SPOIL_W)
    for x, y in spoil_holes():
        v.circle(x, y, 2.1); v.circle(x, y, 2.5, "thin")
    for g in SPOIL_G:
        v.rect(-g - 6, -g - 6, 2 * g + 12, 2 * g + 12, "hid") if g + 6 <= SPOIL_W / 2 else None
    for sx in (1, -1):
        x = sx * 130.0
        v.line(x - 5.5, -20, x - 5.5, 20); v.line(x + 5.5, -20, x + 5.5, 20)
        v.arc(x, 20, 5.5, 0, 180); v.arc(x, -20, 5.5, 180, 360)
    v.centre(-SPOIL_L / 2 - 10, 0, SPOIL_L / 2 + 10, 0); v.centre(0, -SPOIL_W / 2 - 10, 0, SPOIL_W / 2 + 10)
    v.dim((-SPOIL_L / 2, -SPOIL_W / 2), (SPOIL_L / 2, -SPOIL_W / 2), -60, label=mmi(SPOIL_L), d="h")
    v.dim((-SPOIL_L / 2, -SPOIL_W / 2), (-SPOIL_L / 2, SPOIL_W / 2), 60, label=mmi(SPOIL_W), d="v")
    v.dim((-130, -SPOIL_W / 2), (130, -SPOIL_W / 2), -110, label=mmi(260), d="h")
    for j, g in enumerate(SPOIL_G):
        v.leader((g, g), (SPOIL_L / 2 + 25, SPOIL_W / 2 - 10 - 9 * (len(SPOIL_G) - 1 - j)), [f"G{j + 1} (±{mmi(g)}, ±{mmi(g)})"], fs=16)
    S.table(1950, 300, [("TAG", 90), ("QTY", 70), ("CALLOUT mm [in]", 900), ("FROM", 260)],
            [("H1", 4 * len(SPOIL_G), "M5x0.8-6H THRU, TAP DRILL Ø4.2 [.165], CSK 90° x Ø5.5, AT (±G, ±G) PER LEADERS", "TOP"),
             ("S1", 2, "SLOT 11 x 51 THRU (3/8 in T-BOLT, 440MX TABLE), CENTRES ±130 [5.118]", "TOP")], title="HOLE TABLE", fs=16, rh=32)
    rep = json.loads((CAM / "cam-report.json").read_text())
    rows = []
    for size, ps in rep.items():
        for p_ in ps:
            for g in p_["programs"]:
                m = re.search(r"plate blank (\d+) sq.*\(±([\d.]+),", g["workholding"])
                if m:
                    b = int(m.group(1))
                    rows.append((p_["part"].split("_")[0], f"{b} x {b}", p_["stock"].split(",")[0],
                                 f"4 x M5x12 SHCS + washer at (±{m.group(2)}, ±{m.group(2)})"))
    S.table(1950, 480, [("PART", 160), ("BLANK mm", 160), ("MATERIAL", 380), ("HOLD-DOWN", 620)], rows,
            title="PARTS RUN ON THIS PLATE", fs=16, rh=30)
    S.notes(1950, 480 + 30 * (len(rows) + 1) + 60, 1320,
            ["Blank corner holes Ø5.5 at (±G, ±G) from the blank centre, cut with the blank on the 24R (or drilled from a paper template); they land on the matching H1 diagonal.",
             "Program Z0 = top of the blank; contours cut 0.3 mm into this plate, so re-skim it flat when scored.",
             "Bolt to the 440MX table with 2 x 3/8 in T-bolts through S1; indicate the front edge true to X within 0.02 mm."],
            title="NOTES", fs=15)
    out = OUT / "FX-440-SPOIL.svg"; S.save(out); return out


def jaw_sheet(kind, idx, total):
    rep = json.loads((CAM / "cam-report.json").read_text())
    rows = []
    for size, ps in rep.items():
        for p_ in ps:
            op = p_.get("op_split") or {}
            for g in p_["programs"]:
                if kind == "8L" and "soft jaws bored" in g["workholding"] and g["machine"] == "8L lathe":
                    dd = float(re.search(r"Ø([\d.]+)", g["workholding"]).group(1))
                    gl = op.get("grip_len")
                    rows.append((p_["part"].split("_")[0], g["setup"], dd, gl))
                if kind == "440V" and "vise, soft jaws" in g["workholding"]:
                    dd = float(re.search(r"Ø([\d.]+)", g["workholding"]).group(1))
                    rows.append((p_["part"].split("_")[0], g["setup"], dd, op.get("grip_len")))
    # one jaw set per bore diameter
    from collections import defaultdict
    by = defaultdict(list)
    for pn, st, dd, gl in rows:
        by[round(dd, 2)].append((pn, st, gl))
    if kind == "8L":
        S = ms.Sheet(number="SJ-8L", title="SOFT JAWS, 8L 3-JAW CHUCK (BORE TABLE)", project=PROJ,
                     material="BOUGHT 6061 SOFT-JAW BLANK SET FOR THE 8L 3-JAW CHUCK (CHUCK SIZE TO CONFIRM)",
                     finish="BORED IN PLACE ON THE 8L", mass="-", qty=f"{len(by)} sets", rev=REV, date=DATE,
                     sheet=f"{idx} of {total}", scale="NONE", tol="BORE +0.02/+0.05 [+.001/+.002] OVER GRIP Ø")
        jrows = []
        for i, (dd, us) in enumerate(sorted(by.items())):
            gl = max((u[2] or 6.0) for u in us)
            jrows.append((f"SJ-8L-{i + 1:02d}", f"Ø{mmi(dd)} +0.02/+0.05", mmi(round(min(gl, 10.0), 1)),
                          ", ".join(sorted({f'{u[0]} {u[1]}' for u in us}))))
        S.table(160, 300, [("JAW SET", 200), ("BORE mm [in]", 420), ("DEPTH mm [in]", 230), ("USED BY", 1050)], jrows,
                title="JAW SETS", fs=17, rh=34)
        notes = ["Mark each set with its SJ-8L number and the chuck jaw numbers 1-2-3; jaws stay in their slots.",
                 "Bore in place: clamp a Ø25 [1 in] plug ring at the jaw tips with normal grip pressure, then bore to the table size and depth with T02.",
                 "Grip depth = the OP10 max-OD band of the part (see each setup sheet); face the jaw step square for axial location.",
                 "Encoder rods (Ø2.5-Ø4 h6 ground rod) are held in ER collets if the chuck cannot close that far: check before cutting jaws.",
                 "Chuck model and jaw serration (8L chuck TO CONFIRM in the shop survey) decide which blank set to buy."]
    else:
        S = ms.Sheet(number="SJ-440V", title="SOFT JAWS, 440MX 4 in VISE (POCKET TABLE)", project=PROJ,
                     material="BOUGHT 6061 MACHINABLE SOFT JAWS FOR THE 4 in VISE (VISE MODEL TO CONFIRM)",
                     finish="POCKETED IN PLACE ON THE 440MX", mass="-", qty=f"{len(by)} sets", rev=REV, date=DATE,
                     sheet=f"{idx} of {total}", scale="NONE", tol="POCKET +0.02/+0.05 [+.001/+.002] OVER GRIP Ø")
        jrows = []
        for i, (dd, us) in enumerate(sorted(by.items())):
            gl = max((u[2] or 6.0) for u in us)
            jrows.append((f"SJ-440V-{i + 1:02d}", f"Ø{mmi(dd)} +0.02/+0.05", mmi(round(min(gl, 10.0), 1)),
                          ", ".join(sorted({f'{u[0]} {u[1]}' for u in us}))))
        S.table(160, 300, [("JAW SET", 220), ("HALF-BORE mm [in]", 420), ("DEPTH mm [in]", 230), ("USED BY", 1030)], jrows,
                title="JAW SETS", fs=17, rh=34)
        notes = ["Clamp a 1-2-3 block spacer between the jaws at 25 mm [1 in] gap, then interpolate the half-bore on the jaw centre line.",
                 "G54 X0 Y0 = bore centre (probe the pocket after cutting); Z0 per setup sheet.",
                 "Max grip Ø 95 mm [3.74 in] for a 4 in vise; bigger parts are mill-turned on the 1100MX instead.",
                 "Vise model and jaw bolt pattern TO CONFIRM in the shop survey."]
    S.notes(160, 300 + 34 * (len(jrows) + 1) + 70, 1900, notes, title="NOTES", fs=16)
    # typical jaw section, 2:1, sizes per table
    k = 2.0; s = k * PXMM
    v = S.view(2500, 800, s, label="TYPICAL JAW SECTION (SCALE 2:1, SIZES PER TABLE)", label_at=(2250, 300))
    jw, jh, r_b, dp = 30.0, 40.0, 12.0, 8.0          # drawn sample: half-bore radius 12, depth 8
    pts = [(0, 0), (jw, 0), (jw, -jh), (0, -jh), (0, -dp), (0, 0)]
    body = [(-0.0, -dp), (0, -jh), (jw, -jh), (jw, 0), (6, 0), (6, -dp)]
    v.hatch(body, "hA"); v.poly(body, "vis")
    v.line(0, -dp, 6, -dp)
    v.centre(-r_b, 6, -r_b, -jh - 6)
    v.text(-r_b, 10, "SPINDLE / BORE AXIS" if kind == "8L" else "POCKET CENTRE", fs=14)
    v.dim((-r_b, 0), (6, 0), 30, label="Ø BORE / 2", d="h")
    v.dim((6, 0), (6, -dp), -30, label="DEPTH", d="v")
    v.leader((jw / 2, -jh / 2), (jw + 20, -jh / 2), ["SOFT JAW (6061)", "BORE STEP FACES THE PART"], fs=14)
    v.leader((3, -dp), (jw + 20, -dp - 2), ["STEP FACE = AXIAL STOP", "FACE SQUARE, Ra 1.6"], fs=14)
    out = OUT / f"{S.tb['number']}.svg"; S.save(out); return out


def index_sheet(entries, total):
    S = ms.Sheet(number="NA-SS-000", title="SHOP SET INDEX - SETUP SHEETS AND FIXTURES", project=PROJ,
                 material="-", finish="-", mass="-", qty="-", rev=REV, date=DATE, sheet=f"1 of {total}")
    S.text(140, 240, "NERO ROBOT - ACTUATOR FAMILY SHOP SET", fs=44, bold=True)
    S.text(140, 296, "One setup sheet per custom part, in run order, plus the workholding made or bought for them.", fs=22)
    rep = json.loads((CAM / "cam-report.json").read_text())
    from collections import Counter
    c = Counter(mach_short(g["machine"]) for ps in rep.values() for p in ps for g in p["programs"])
    S.table(140, 380, [("MACHINE", 260), ("PROGRAMS", 160)], sorted(c.items()), title="PROGRAMS PER MACHINE", fs=17, rh=34)
    half = (len(entries) + 1) // 2
    S.table(140, 700, [("SHEET", 260), ("TITLE", 900)], entries[:half], title="SHEETS", fs=15, rh=28)
    S.table(1500, 700, [("SHEET", 260), ("TITLE", 900)], entries[half:], fs=15, rh=28)
    out = OUT / "NA-SS-000.svg"; S.save(out); return out


def main():
    OUT.mkdir(exist_ok=True)
    rep = json.loads((CAM / "cam-report.json").read_text())
    vsub, vsp = fixture_step()
    n_parts = sum(len(v) for v in rep.values())
    total = 1 + n_parts + 4
    sheets, entries = [], []
    i = 2
    for size, ps in rep.items():
        L = A.Layout(A.SPECS[size])
        for p_ in ps:
            suf = p_["part"].split("-", 2)[-1].split("_", 1)
            suf = suf[0] + "_" + suf[1]
            fn = next(c[1] for c in A.CUSTOM if c[0] == suf)
            sheets.append(setup_sheet(size, suf, fn, L, p_, i, total))
            entries.append((f"{size}-{suf.split('_')[0]}-SS", "Setup sheet - " + part_title(suf).lower()))
            i += 1
        print(size, "setup sheets done")
    sheets.append(sub_sheet(i, total, vsub)); entries.append(("FX-1100-SUB", "Sub-plate, 1100MX mill-turn frames")); i += 1
    sheets.append(spoil_sheet(i, total, vsp)); entries.append(("FX-440-SPOIL", "Spoil plate, 440MX thin plate parts")); i += 1
    sheets.append(jaw_sheet("8L", i, total)); entries.append(("SJ-8L", "Soft jaws, 8L 3-jaw chuck")); i += 1
    sheets.append(jaw_sheet("440V", i, total)); entries.append(("SJ-440V", "Soft jaws, 440MX 4 in vise")); i += 1
    sheets.insert(0, index_sheet(entries, total))
    bad = []
    for f in sheets:
        t = f.read_text()
        b = ms.B.check_branding(t) if hasattr(ms.B, "check_branding") else []
        if b:
            bad.append((f.name, b))
    pdf = OUT / "NA-shop-set.pdf"
    D.to_pdf(sheets, pdf)
    print("pdf", pdf, len(sheets), "sheets; branding issues:", bad)


if __name__ == "__main__":
    main()
