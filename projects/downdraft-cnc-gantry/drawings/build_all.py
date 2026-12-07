"""Build the shop drawing sets.

  python drawings/build_all.py            # table + gantry mechanical sets
  python drawings/build_all.py ddt        # table only
  python drawings/build_all.py dcg        # gantry only
  python drawings/build_all.py merge      # only re-merge the PDFs (after the electrical / fixture sheets are built)

Writes drawings/out/<set>/<number>[-<sheet>].svg + .pdf, and drawings/<SET>-drawing-set.pdf (cover + index + every sheet).
"""
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "design"), str(ROOT / "tools"), str(HERE)]
import cairosvg  # noqa: E402
import mechsheet as ms  # noqa: E402
import branding as B  # noqa: E402
import params as P  # noqa: E402
import partsheets as PS  # noqa: E402
import assembly as A  # noqa: E402

OUT = HERE / "out"
PROJ = {"ddt": "DDT-38 downdraft table · built in house · rev A",
        "dcg": "DCG-38 CNC router gantry for the DDT-38 table · rev A"}
SET_TITLE = {"ddt": "DDT-38 DOWNDRAFT TABLE 3 x 8 - SHOP DRAWING SET",
             "dcg": "DCG-38 BOLT-ON CNC ROUTER GANTRY - SHOP DRAWING SET"}


def save(S, d, name):
    d.mkdir(parents=True, exist_ok=True)
    svg = S.svg()
    bad = B.check_branding(svg)
    if bad:
        raise SystemExit(f"branding check failed on {name}: {bad}")
    (d / f"{name}.svg").write_text(svg)
    cairosvg.svg2pdf(bytestring=svg.encode(), write_to=str(d / f"{name}.pdf"))
    return name


def _mass_txt(made, extra):
    m = sum(p.mass() * (len(p.place) or p.qty) for p in made) + extra
    return f"≈ {m:.0f} kg [{m * 2.2046:.0f} lb] calc."


def table_sets():
    import table
    parts = table.PARTS
    made = [p for p in parts if p.kind != "BUY"]
    d = OUT / "ddt"
    index = []
    af = P.airflow()
    # GA
    notes = [f"Downdraft bench, work surface {A.mmi(P.TOP_L)} x {A.mmi(P.TOP_D)} over 4 perforated plates (DDT-309) and baffle trays (DDT-307).",
             f"Design airflow {P.Q_CFM} cfm [{af['q_m3s']:.2f} m³/s]: face velocity {af['face_fpm']:.0f} fpm over the grille, {af['air_to_media']:.1f}:1 air-to-media on 4 cartridges.",
             f"Static pressure {af['sp_clean_in']:.1f} in w.c. clean / {af['sp_dirty_in']:.1f} in w.c. at change-out; 10 HP motor, {af['bhp_dirty']:.1f} bhp at change-out.",
             "Power: 460 V 3-phase 60 Hz, 11.8 A max, 120 V control (starter DDT-B08, sheets DDT-E01/E02).",
             "Frame: weldment DDT-100 on 10 casters (DDT-B03). Front and rear overhang rails DDT-110/111 carry the hood, the fascia and the optional DCG-38 gantry beams.",
             "Every dimension that the original maker does not publish and that this rebuild copies from a used table is marked TO MEASURE in the survey (survey/survey.pdf).",
             "Torques: M6 8.8 = 10 N·m, M8 8.8 = 25 N·m, M10 8.8 = 49 N·m, M12 8.8 = 86 N·m; rivnut screws M6 = 6 N·m, M8 = 12 N·m.",
             "Seal all cabinet seams below the tube sheet (dirty side) with silicone; the clean-side plenum seams with closed-cell gasket under the screws."]
    t = time.time()
    sh = A.ga_sheets(parts, "DDT-001", "GENERAL ARRANGEMENT - DOWNDRAFT TABLE", PROJ["ddt"], notes,
                     dims={"mass": _mass_txt(made, P.MOTOR["mass"]),
                           "extra": [((0, 0, 0), (0, 0, P.WORK_Z), f"{A.mmi(P.WORK_Z)} WORK SURFACE", "right", 60, "v")]})
    for i, S in enumerate(sh, 1):
        index.append((save(S, d, f"DDT-001-{i}"), "DDT-001", f"General arrangement, sheet {i}"))
    print("GA", round(time.time() - t))
    # section through the filter bay
    S = ms.Sheet(title="SECTION A-A - FILTER BAY", number="DDT-002", project=PROJ["ddt"], material="See parts list", finish="-", sheet="1 of 1",
                 date=PS.DATE, scale="AS SHOWN")
    v, pr = A.section_view(S, parts, "x", P.CART_XS[0], 1, (120, 140, 2000, 1650), "SECTION A-A  through cartridge 1, looking toward +X",
                           crop=((P.CART_XS[0], -300, 0), (P.CART_XS[0] + 450, 1500, 2200)))
    if v:
        items = []
        for k, pn in enumerate(["DDT-B01", "DDT-206", "DDT-205", "DDT-201", "DDT-309", "DDT-307", "DDT-211", "DDT-101", "DDT-B03", "DDT-401", "DDT-404", "DDT-110", "DDT-111"], 1):
            p = next((q for q in parts if q.pn == pn), None)
            a = A.anchor(p) if p else None
            if a:
                items.append((pn, (P.CART_XS[0] + 1, a[1], a[2])))
        A.balloons(v, pr, [(pn, a) for pn, a in items])
        S.notes(2200, 140, 1150, [
            "Dirty air enters through the perforated plates, drops through the baffle trays into the hopper, and passes the cartridge from outside to inside.",
            "Clean air leaves through the tube-sheet holes into the plenum below and on to the blower inlet (left end).",
            "Cartridge seal: flange gasket compressed 25-35 % by the knob (DDT-B02) on the tie rod DDT-212. Check the seal with a smoke pencil at first start.",
            "Door seal: closed-cell EPDM 1/2 x 1/4 in on the door return flange; latches pull the door to 3 mm compression.",
            "Balloons carry part numbers (see the parts list on DDT-001 sheet 2).",
            f"Plenum section {A.mmi(P.PLENUM_H if hasattr(P, 'PLENUM_H') else P.TUBESHEET_Z - P.PLENUM_Z0)} deep: plenum velocity {af['v_plenum_fpm']:.0f} fpm at {P.Q_CFM} cfm."],
            title="NOTES", fs=14)
    index.append((save(S, d, "DDT-002"), "DDT-002", "Section A-A filter bay"))
    # weldments
    fr = [p for p in parts if p.sheet == "DDT-100"]
    S = A.weldment_sheet(fr, "DDT-100", "BASE FRAME WELDMENT", PROJ["ddt"],
                         welds=[("DDT-101", 0, "DDT-102", 0, "top", "fillet", "4", dict(other="fillet", allround=True)),
                                ("DDT-101", 1, "DDT-102", 2, "top", "fillet", "4", dict(allround=True)),
                                ("DDT-103", 0, "DDT-101", 0, "front", "fillet", "5", dict(allround=True)),
                                ("DDT-104", 0, "DDT-101", 0, "front", "fillet", "4", dict(other="fillet")),
                                ("DDT-105", 0, "DDT-101", 0, "front", "fillet", "4", dict(allround=True)),
                                ("DDT-108", 0, "DDT-101", 0, "top", "fillet", "4", dict(allround=True)),
                                ("DDT-109", 0, "DDT-108", 0, "iso", "fillet", "4", dict(allround=True))],
                         notes=["Process GMAW, ER70S-6 0.035 in, 75/25 Ar/CO2. Fillet sizes in mm; all-round where flagged.",
                                "Build in fixture F-04 (base-frame weld fixture) on a flat table: tack all joints, check diagonals within 3 [.12], then weld in a balanced sequence (alternate sides).",
                                "After welding: caster plates DDT-103 coplanar within 2 [.08]; top of the posts DDT-104/105 square to the frame within 1 [.04] over the height.",
                                "Grind welds flush where panels lap (outer faces of the posts and rails). Remove spatter, wash, phosphate, powder coat RAL 7016.",
                                "Rivnuts in the posts after coating (see the member sheets)."])
    index.append((save(S, d, "DDT-100"), "DDT-100", "Base frame weldment"))
    ts = A.region_parts([p for p in parts if p.pn in ("DDT-206", "DDT-207", "DDT-208")], "DDT-206")
    if len(ts) == 3:
        S = A.weldment_sheet(ts, "DDT-206W", "TUBE SHEET WELDMENT", PROJ["ddt"],
                             welds=[("DDT-207", 0, "DDT-206", 0, "front", "fillet", "3", dict(length="\u00a025-100")),
                                    ("DDT-208", 0, "DDT-206", 0, "iso", "fillet", "3", dict(length="\u00a025-75"))],
                             notes=["Weld in fixture F-03 (tube-sheet weld fixture): the sheet is clamped flat to the fixture plate for the whole weld and cool-down.",
                                    "Stitch welds only (length-pitch shown) to keep the sheet flat: flatness 2.0 [.08] over the full sheet after welding.",
                                    "Spider nut (M12 DIN 934 cl 8) welded at the spider centre, thread chased after coating.",
                                    "The sealing ring under each cartridge flange (Ø362 band) must stay free of weld spatter and coat runs."])
        index.append((save(S, d, "DDT-206W"), "DDT-206W", "Tube sheet weldment"))
    # part sheets
    for p in made:
        t = time.time()
        try:
            S = PS.make_sheet(p, p.pn, 1, 1)
        except Exception as e:
            print("FAIL", p.pn, e)
            continue
        if S is None:
            continue
        index.append((save(S, d, p.pn), p.pn, p.name))
        print(p.pn, round(time.time() - t, 1))
    json.dump(index, open(d / "index.json", "w"), indent=1)
    return index


def gantry_sets():
    import table
    import gantry
    gparts = gantry.PARTS
    made = [p for p in gparts if p.kind != "BUY"]
    d = OUT / "dcg"
    index = []
    gc = P.gantry_calcs()
    notes = [f"Bolt-on 3-axis router gantry for the DDT-38: travel X {A.mmi(gc['x_travel'])}, Y {A.mmi(gc['y_travel'])}, Z {A.mmi(gc['z_travel'])}.",
             "The downdraft keeps working under the gantry: the beams sit outside the grille on the overhang rails, the slat bed (DCG-601) lifts off for plain downdraft work.",
             f"X: twin rack and pinion (m1.5 straight, hardened), 3:1 HTD belt, NEMA 34 closed-loop; {gc['x_mm_per_count'] * 1000:.1f} µm per count, motor margin {gc['x_motor_margin']:.1f}x.",
             f"Bridge 80 x 160 T-slot: deflection {gc['bridge_defl_head_um']:.0f} µm under the head at mid-span; beam deflection {gc['beam_defl_um']:.0f} µm.",
             "Controls: Nero Machine Logic on the LinuxCNC real-time core, Mesa 7i96S (sheets DCG-E01..E05); interlocked with the table blower (spindle only runs with the downdraft on).",
             "Rail mounting: reference rail first, set with gauge F-01 (parallel within 0.05 [.002] over the length); second rail to the first.",
             "Torques: M5 12.9 rail screws 9 N·m, M6 = 10, M8 = 25, M10 = 49 N·m (8.8). Thread locker medium strength on all moving-assembly screws."]
    shapes_parts = gparts + [p for p in table.PARTS if p.group in ("table.frame", "table.topbox", "table.plates") and p.kind != "BUY"]
    sh = A.ga_sheets(gparts, "DCG-001", "GENERAL ARRANGEMENT - CNC ROUTER GANTRY", PROJ["dcg"], notes, dims={"mass": _mass_txt(made, 2 * P.BEAM["kg_m"] * P.BEAM["L"] / 1000 + P.SPINDLE["mass"] + 3 * P.NEMA34["mass"] + P.NEMA23["mass"])})
    for i, S in enumerate(sh, 1):
        index.append((save(S, d, f"DCG-001-{i}"), "DCG-001", f"General arrangement, sheet {i}"))
    by = {p.pn: p for p in gparts}
    # section through the X drive (pinion axis)
    px = A.anchor(by["DCG-203"])
    S = ms.Sheet(title="SECTION B-B - X CARRIAGE AND PINION DRIVE", number="DCG-002", project=PROJ["dcg"], material="See parts list", finish="-",
                 sheet="1 of 1", date=PS.DATE, scale="AS SHOWN")
    pin_x = by["DCG-203"].placed()[0].bounding_box().center().X
    v, pr = A.section_view(S, shapes_parts, "x", pin_x, 1, (150, 160, 1900, 1600), "SECTION B-B  through the front pinion axis, looking toward +X",
                           crop=((pin_x - 200, -420, 600), (pin_x + 200, 260, 1450)))
    if v:
        items = []
        for pn in ["DCG-101", "DCG-B01", "DCG-B02", "DCG-B05", "DCG-B06", "DCG-201", "DCG-202", "DCG-203", "DCG-204", "DCG-205", "DCG-102", "DDT-110"]:
            p = by.get(pn) or next((q for q in table.PARTS if q.pn == pn), None)
            if p and p.place:
                c = p.placed()[0].bounding_box().center()
                items.append((pn, (pin_x + 1, c.Y, c.Z)))
        A.balloons(v, pr, items)
        S.notes(2200, 160, 1150, [
            "Pinion engagement: set the backlash with the slotted motor plate DCG-205 so a 0.05 [.002] feeler just drags; lock the 4 slot screws.",
            "Pinion shaft DCG-203 runs in 2 x 6202-2RS in the housing DCG-204 (Ø35 H7 bore, k6 on the shaft).",
            "Belt tension (HTD 5M 15 mm): 1.5 mm deflection under 10 N at mid-span.",
            "Rack joints: use the rack-joining gauge, teeth continuous across joints within 0.02 [.001].",
            "Balloons carry part numbers (see the parts list on DCG-001 sheet 2)."], title="NOTES", fs=14)
    index.append((save(S, d, "DCG-002"), "DCG-002", "Section B-B X carriage and pinion"))
    # Z axis section through the spindle axis
    sp = by["DCG-B10"].placed()[0].bounding_box().center()
    S = ms.Sheet(title="SECTION C-C - Z AXIS AND SPINDLE", number="DCG-003", project=PROJ["dcg"], material="See parts list", finish="-",
                 sheet="1 of 1", date=PS.DATE, scale="AS SHOWN")
    v, pr = A.section_view(S, gparts, "y", sp.Y, 1, (150, 160, 1900, 1600), "SECTION C-C  through the spindle axis, looking toward +Y",
                           crop=((sp.X - 420, sp.Y - 150, sp.Z - 400), (sp.X + 260, sp.Y + 150, sp.Z + 700)))
    if v:
        items = []
        for pn in ["DCG-301", "DCG-401", "DCG-402", "DCG-404", "DCG-405", "DCG-406", "DCG-407", "DCG-B05", "DCG-B06", "DCG-B10", "DCG-B11", "DCG-B12"]:
            p = by.get(pn)
            if p and p.place:
                c = p.placed()[-1].bounding_box().center() if pn == "DCG-B06" else p.placed()[0].bounding_box().center()
                items.append((pn, (c.X, sp.Y + 1, c.Z)))
        A.balloons(v, pr, items)
        S.notes(2200, 160, 1150, [
            f"Z travel {A.mmi(P.Z_TRAVEL)} on 2 x HGR15 rails, ball screw SFU1605 in BK12/BF12 supports.",
            "Spindle clamp DCG-407: Ø80 H7 bore, split, 2 x M8 pinch screws 25 N·m. Spindle square to the table within 0.05/100 [.0005/1] (tram in X and Y with the dial indicator on the spindle).",
            "Motor coupling: jaw coupling, motor and screw coaxial within 0.05 [.002].",
            "Balloons carry part numbers (see the parts list on DCG-001 sheet 2)."], title="NOTES", fs=14)
    index.append((save(S, d, "DCG-003"), "DCG-003", "Section C-C Z axis and spindle"))
    fb = A.region_parts([p for p in gparts if p.sheet == "DCG-100F"], "DCG-102")
    if fb:
        S = A.weldment_sheet(fb, "DCG-100F", "FRONT BEAM BRACKET WELDMENT (7 OFF)", PROJ["dcg"],
                             welds=[("DCG-102", 0, "DCG-103", 0, "front", "fillet", "5", dict(other="fillet")),
                                    ("DCG-104", 0, "DCG-102", 0, "iso", "fillet", "4", dict(other="fillet"))],
                             notes=["GMAW ER70S-6. Weld in drilling/squaring fixture F-02 so the seat stays square to the upright within 0.2 [.008].",
                                    "Drill the upright holes after welding, in fixture F-02 on the 1100MX, so all 7 brackets are identical.",
                                    "7 brackets per machine: the item list quantities are per bracket.",
                                    "Black oxide or powder coat after machining; mask the seat face (beam contact)."])
        index.append((save(S, d, "DCG-100F"), "DCG-100F", "Front beam bracket weldment"))
    for p in made:
        t = time.time()
        try:
            S = PS.make_sheet(p, p.pn, 1, 1)
        except Exception as e:
            print("FAIL", p.pn, e)
            continue
        if S is None:
            continue
        index.append((save(S, d, p.pn), p.pn, p.name))
        print(p.pn, round(time.time() - t, 1))
    json.dump(index, open(d / "index.json", "w"), indent=1)
    return index


def fixture_sets():
    import fixtures as FX
    by = {p.pn: p for p in FX.PARTS}
    use = {"ddt": ("F-03", "F-04"), "dcg": ("F-01", "F-02")}
    for set_id, fids in use.items():
        d = ROOT / "fixtures" / "out" / set_id
        index = []
        for fid in fids:
            title, pns, notes = FX.FIXTURES[fid]
            parts = [by[pn] for pn in pns if by[pn].place]
            S = A.weldment_sheet(parts, fid, title, "Fixtures and tooling for DDT-38 / DCG-38 · rev A", welds=[], notes=notes, notes_title="USE AND SET-UP", finish="See item list")
            index.append((save(S, d, fid), fid, title.capitalize()))
            for pn in pns:
                p = by[pn]
                if p.kind == "BUY":
                    continue
                S = PS.make_sheet(p, p.pn, 1, 1)
                if S is not None:
                    index.append((save(S, d, p.pn), p.pn, p.name))
        json.dump(index, open(d / "index.json", "w"), indent=1)
        print("fixtures", set_id, len(index))


# ---------------------------------------------------------------------------------------------- cover + merge
def cover(set_id, entries):
    S = ms.Sheet(title=SET_TITLE[set_id], number=f"{set_id.upper()}-000", project=PROJ[set_id], material="-", finish="-", sheet="1 of 1",
                 date=PS.DATE, scale="NONE", status="FOR REVIEW")
    S.text(120, 170, SET_TITLE[set_id], fs=44, bold=True)
    S.text(120, 225, PROJ[set_id], fs=24)
    S.text(120, 265, B.COVER_NOTE, fs=16)
    S.text(120, 300, "All dimensions mm [in]. Third-angle projection. Drawings are numbered by part number; sheet numbers count within each drawing.", fs=16)
    rows = [[i + 1, num, title, page] for i, (num, title, page) in enumerate(entries)]
    half = (len(rows) + 1) // 2
    cols = [("#", 50), ("DRAWING", 170), ("TITLE", 900), ("PAGE", 70)]
    if rows:
        S.table(120, 380, cols, rows[:half], title="SHEET INDEX", fs=14, rh=26)
        if rows[half:]:
            S.table(1360, 380, cols, rows[half:], title="SHEET INDEX (cont.)", fs=14, rh=26)
    S.table(2400, 380, [("REV", 60), ("DATE", 130), ("DESCRIPTION", 400)], [["A", PS.DATE, "First issue for review"]], title="REVISIONS", fs=14, rh=26)
    return S


def merge(set_id, extra_dirs=()):
    import fitz
    d = OUT / set_id
    index = json.load(open(d / "index.json"))
    pages = [(name, num, title) for name, num, title in index]
    for ed in extra_dirs:          # electrical / fixture sheets: <dir>/index.json same format
        ej = pathlib.Path(ed) / "index.json"
        if ej.exists():
            for name, num, title in json.load(open(ej)):
                pages.append((str(pathlib.Path(ed) / name), num, title))
    entries = [(num, title, i + 2) for i, (_, num, title) in enumerate(pages)]
    S = cover(set_id, entries)
    save(S, d, f"{set_id.upper()}-000")
    doc = fitz.open()
    for name in [f"{set_id.upper()}-000"] + [n for n, _, _ in pages]:
        f = pathlib.Path(name) if pathlib.Path(name).is_absolute() else d / name
        f = f.with_suffix(".pdf") if f.suffix != ".pdf" else f
        doc.insert_pdf(fitz.open(str(f)))
    B.pdf_metadata(doc, SET_TITLE[set_id])
    out = HERE / f"{set_id.upper()}-38-drawing-set.pdf"
    doc.save(str(out), garbage=3, deflate=True)
    print("set", out, doc.page_count, "pages")
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    EXTRA = {"ddt": [ROOT / "fixtures" / "out" / "ddt", ROOT / "electrical" / "out" / "ddt"],
             "dcg": [ROOT / "fixtures" / "out" / "dcg", ROOT / "electrical" / "out" / "dcg"]}
    if what in ("all", "ddt"):
        table_sets()
    if what in ("all", "dcg"):
        gantry_sets()
    if what in ("all", "fix"):
        fixture_sets()
    for s in ("ddt", "dcg"):
        if (OUT / s / "index.json").exists():
            merge(s, EXTRA[s])
