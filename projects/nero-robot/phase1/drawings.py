"""Shop drawing set for the Nero actuator family (detail sheet per custom part + assembly sheet per size).

    python drawings.py            # all sizes
    python drawings.py NA-XL      # one size

Every sheet: ARCH D, mm [in], third-angle, Noitavonne Manufacturing / NERO Design Studios title block.
Section views are cut from the CAD lathe profile; diameters are tabulated with ISO 286 limits, axial
positions are baseline dimensions from datum A, every hole pattern has a full callout in the hole table.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import mechsheet as ms  # noqa: E402
from mechsheet import mmi, fin  # noqa: E402
import actuator as A  # noqa: E402
from section_view import section_polys  # noqa: E402

DATE = "2026-12-08"
REV = "B.1"
PXMM = 96 / 25.4
PROJECT = "Nero Robot · Phase 1 · {size} joint actuator ({joints}) · rev " + REV

# ------------------------------------------------------------ ISO 286 limits (µm)
_R = [3, 6, 10, 18, 30, 50, 80, 120]
_IT = {5: [4, 5, 6, 8, 9, 11, 13, 15], 6: [6, 8, 9, 11, 13, 16, 19, 22], 7: [10, 12, 15, 18, 21, 25, 30, 35]}
_K_EI = [0, 1, 1, 1, 2, 2, 2, 3]
_G_ES = [-2, -4, -5, -6, -7, -9, -10, -12]

def _idx(d):
    for i in range(len(_R) - 1):
        if d <= _R[i + 1]:
            return i + 1
    return len(_R) - 1

def limits(d, fit):
    i = _idx(d)
    if fit == "H7":
        lo, hi = 0, _IT[7][i]
    elif fit == "h6":
        lo, hi = -_IT[6][i], 0
    elif fit == "k5":
        lo = _K_EI[i]; hi = lo + _IT[5][i]
    elif fit == "g6":
        hi = _G_ES[i]; lo = hi - _IT[6][i]
    else:
        return ""
    a, b = d + lo / 1000, d + hi / 1000
    return f"{fit} ({b:.3f}/{a:.3f}) [{b / 25.4:.4f}/{a / 25.4:.4f}]"

PITCH = {2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25}
INV_TAP = {v: k for k, v in A.TAP.items()}
INV_CLR = {v: k for k, v in A.CLEAR.items()}

# ------------------------------------------------------------ part metadata
FIN_7075 = "Clear anodize MIL-A-8625 Type II Cl.1, 8-12 µm; MASK H7/k5/h6/g6 seats and tapped holes"
FIN_6061 = "Black anodize MIL-A-8625 Type II Cl.2; MASK bearing bore"
PARTS = {
    "101_rear_housing": dict(title="REAR HOUSING (MOTOR + BULKHEAD)", fin=FIN_7075, datum="cs_face",
                             notes=["Stator bore: bond stator with Loctite 638 against the shoulder; bore Ra 0.8.",
                                    "CS pilot and tapped face are datum A / B; machine in one setup with the stator bore (op 2)."]),
    "102_front_housing": dict(title="FRONT HOUSING (CS PILOT + CRB NOSE)", fin=FIN_7075, datum="min",
                              notes=["CS pilot and CRB seat machined in one setup; coaxial within Ø0.02 to datum A.",
                                     "Mounting lugs carry the joint torque: no burrs on lug faces."]),
    "103_output_flange": dict(title="OUTPUT FLANGE", fin=FIN_7075, datum="min",
                              notes=["CRB inner-race spigot k5, Ra 0.8; runout 0.01 to datum A.",
                                     "Flexspline boss face flat within 0.01."]),
    "104_rotor_hub": dict(title="ROTOR HUB", fin=FIN_7075, datum="min",
                          notes=["Turn between centres; all journals concentric within Ø0.01.",
                                 "Rotor bonded on the h6 seat with Loctite 638; balance assembly G2.5 at 3000 rpm."]),
    "105_rear_cover": dict(title="REAR COVER (REAR BEARING + PCB)", fin=FIN_6061, datum="max", notes=[
        "Bearing bore H7 coaxial to the spigot within Ø0.02."]),
    "106_rear_cap": dict(title="REAR CAP (CONNECTOR LID)", fin=FIN_6061, datum="min", notes=[
        "Connector window for XT30 + 2x JST-GH CAN; deburr all edges."]),
    "107_clamp_ring": dict(title="CRB OUTER CLAMP RING", fin=FIN_7075, datum="min", notes=[
        "Flat within 0.02 over the race land."]),
    "108_fs_clamp": dict(title="FLEXSPLINE CLAMP RING (CRB INNER RACE)", fin=FIN_7075, datum="min", notes=[
        "Both faces ground or lapped flat within 0.01; parallel within 0.01."]),
    "109_encoder_rod": dict(title="OUTPUT ENCODER ROD", fin="As supplied (Ti-6Al-4V ASTM B348 Gr5 h6 ground rod)", datum="min",
                            notes=["Press into the flange (H7) with Loctite 603; magnet bonded on the rear end with Loctite 326."]),
}
QTY_ROBOT = {"NA-S": 13, "NA-M": 9, "NA-L": 4, "NA-XL": 4}

def fits_for(suf, L):
    g, m = L.g, L.m
    return {
        "101_rear_housing": {g["cs_od"]: "H7", L.bf[1]: "H7", m["od"]: "H7"},
        "102_front_housing": {g["cs_od"]: "H7", L.crb_D: "H7"},
        "103_output_flange": {float(L.crb_d): "k5", float(round(0.45 * L.crb_d)): "H7"},
        "104_rotor_hub": {m["rotor_id"]: "h6", float(L.bf[0]): "k5", float(L.br[0]): "k5", g["wg_bore"]: "g6"},
        "105_rear_cover": {float(L.br[1]): "H7"},
        "109_encoder_rod": {L.s.rod_d: "h6"},
    }.get(suf, {})

# ------------------------------------------------------------ helpers
def std_scale(w_mm, h_mm, box_w, box_h):
    s = min(box_w / w_mm, box_h / h_mm) / PXMM
    for k in (5, 4, 3, 2.5, 2, 1.5, 1, 0.75, 0.5):
        if k <= s:
            return k
    return 0.5

def scale_label(k):
    return f"{k:g}:1" if k >= 1 else f"1:{1 / k:g}"

def profile(fn, L):
    A.TURNED_ONLY = True
    try:
        part = fn(L)
    finally:
        A.TURNED_ONLY = False
    return part

def hole_rows(rec, zmin, zmax):
    """Merge drilled + counterbore records into callout rows."""
    rows, used = [], set()
    for i, h in enumerate(rec):
        if i in used:
            continue
        cb = None
        for j, k in enumerate(rec):
            if j != i and j not in used and abs(k["pcd"] - h["pcd"]) < 1e-6 and k["n"] == h["n"] and k["d"] > h["d"] and k["depth"] < h["depth"]:
                cb = k; used.add(j)
        d = h["d"]
        thru = h["depth"] >= (zmax - zmin) - 0.05
        if d in INV_TAP and not thru and h["d"] not in (4.0, 5.0) or (d in INV_TAP and d not in INV_CLR):
            mm_ = INV_TAP[d]
            p = PITCH[mm_]
            spec = f"M{mm_:g}x{p:g}-6H, TAP DRILL Ø{mmi(d)} DP {mmi(h['depth'])}, THREAD DP {mmi(round(h['depth'] - 2 * p, 1))}"
        elif thru:
            spec = f"Ø{mmi(d)} THRU" + (f" (M{INV_CLR[d]:g} CLEARANCE)" if d in INV_CLR else "")
        elif d in (4.0, 5.0) and h["n"] <= 4:
            spec = f"Ø{mmi(d)} H7 DP {mmi(h['depth'])} (DOWEL / LOCATING)"
        else:
            spec = f"Ø{mmi(d)} DP {mmi(h['depth'])}"
        if cb:
            spec += f", CBORE Ø{mmi(cb['d'])} DP {mmi(cb['depth'])}"
        face = "FROM +Z FACE" if h["down"] else "FROM -Z FACE"
        rows.append(dict(spec=spec, n=h["n"], pcd=h["pcd"], start=h["start"], z=h["z"], down=h["down"], d=d,
                         depth=h["depth"], face=f"{face} Z={h['z']:+.1f}"))
    return rows

def edges_from_polys(polys):
    xs, zs = set(), set()
    for pts, _ in polys:
        for (x0, z0), (x1, z1) in zip(pts, pts[1:] + pts[:1]):
            if abs(x0 - x1) < 1e-3 and abs(z0 - z1) > 0.2:
                xs.add(round(abs(x0), 2))
            if abs(z0 - z1) < 1e-3 and abs(x0 - x1) > 0.2:
                zs.add(round(z0, 2))
    return sorted(xs), sorted(zs)

# ------------------------------------------------------------ detail sheet
def detail_sheet(size, idx, total, suf, fn, mat, route, L, mass_g, outdir):
    meta = PARTS[suf]
    pn = f"{size}-{suf.split('_')[0]}"
    A.REC.clear()
    full = fn(L)
    rec = list(A.REC)
    prof = profile(fn, L)
    polys = section_polys(prof)
    bb = full.bounding_box()
    zmin, zmax, R = bb.min.Z, bb.max.Z, max(bb.size.X, bb.size.Y) / 2
    k = std_scale(2 * R + 10, zmax - zmin + 10, 1350, 1250)
    S = ms.Sheet(number=pn, title=meta["title"], scale=scale_label(k), project=PROJECT.format(size=size, joints=L.s.joints.split(" (")[0]),
                 material=mat, finish=meta["fin"], mass=f"{mass_g / 1000:.3f} kg [{mass_g / 453.6:.3f} lb]",
                 qty=f"1 per actuator · {QTY_ROBOT[size]} per robot", rev=REV, date=DATE,
                 sheet=f"{idx} of {total}", tol="LINEAR X ±0.2 [±.008] · X.X ±0.1 · X.XX ±0.05 · ANGLES ±0.5° · Ra 1.6 UNLESS NOTED")
    s = k * PXMM
    # ---- section view (left)
    ox, oy = 120 + 330 + R * s, 220 + 120 + zmax * s
    v = S.view(ox, oy, s, label=f"SECTION A-A  (SCALE {scale_label(k)})", label_at=(140, 190))
    for pts, holes in polys:
        v.hatch(pts, "hA")
        for hpts in holes:
            v.poly(hpts, "vis", True, "#fff")
    v.centre(0, zmin - 6, 0, zmax + 6)
    for h in rec:                                    # hole patterns as hidden lines at the section plane
        for sgn in (1, -1):
            x = sgn * h["pcd"] / 2
            z1 = h["z"] - h["depth"] if h["down"] else h["z"] + h["depth"]
            v.rect(x - h["d"] / 2, min(h["z"], z1), h["d"], abs(z1 - h["z"]), "hid")
    xs, zs = edges_from_polys(polys)
    # datum A = the functional mating face
    zd = {"min": zmin, "max": zmax, "cs_face": 0.0}[meta["datum"]]
    v.datum((R * 0.55, zd), "A", d=(0, -1) if zd <= zmin + 0.01 else (0, 1))
    # baseline axial dims from datum A on the left
    off = 40
    for z in zs:
        if abs(z - zd) < 0.05:
            continue
        v.dim((-R, zd), (-R, z), off, label=mmi(round(abs(z - zd), 2)), d="v", fs=14)
        off += 34
    # diameter tags on the right half
    fit = fits_for(suf, L)
    drows, dl = [], []
    for i, x in enumerate(sorted(xs, reverse=True)):
        d = round(2 * x, 2)
        z_at = None
        for pts, _ in polys:
            for (x0, z0), (x1, z1) in zip(pts, pts[1:] + pts[:1]):
                if abs(x0 - x1) < 1e-3 and abs(abs(x0) - x) < 0.02 and x0 > 0:
                    z_at = (z0 + z1) / 2
        if z_at is None:
            continue
        tag = f"D{i + 1}"
        f = next((fv for dv, fv in fit.items() if abs(dv - d) < 0.02), None)
        tol = limits(d, f) if f else "±0.1 [±.004]"
        ra = "Ra 0.8" if f else "Ra 1.6"
        drows.append((tag, f"Ø{mmi(d)}", tol, ra))
        dl.append((tag, x, z_at))
    # labels in a column right of the section, sorted by height, min 24 px apart
    dl.sort(key=lambda q: -q[2])
    ylast = None
    for tag, x, z_at in dl:
        zl = z_at if ylast is None else min(z_at, ylast - 24 / s)
        ylast = zl
        v.leader((x, z_at), (R + 22, zl), [tag], fs=15)
    # ---- end view (right) from +Z with hole patterns
    k2 = k
    ex, ey = 1500 + 180 + R * s, 220 + 120 + R * s
    e = S.view(ex, ey, s, label=f"VIEW B (FROM +Z, OUTPUT SIDE)  (SCALE {scale_label(k2)})", label_at=(1520, 190))
    for x in xs:
        e.circle(0, 0, x, "vis" if x >= max(xs) - 0.01 else "thin")
    e.cmark(0, 0, R)
    hr = hole_rows(rec, zmin, zmax)
    for j, h in enumerate(hr):
        e.circle(0, 0, h["pcd"] / 2, "cen")
        for q in range(h["n"]):
            a = math.radians(h["start"] + 360 * q / h["n"])
            e.circle(h["pcd"] / 2 * math.cos(a), h["pcd"] / 2 * math.sin(a), h["d"] / 2, "vis" if h["down"] else "hid")
        a = math.radians(h["start"])
        px_, py_ = h["pcd"] / 2 * math.cos(a), h["pcd"] / 2 * math.sin(a)
        e.leader((px_, py_), (R + 20, R - 14 - j * 14), [f"H{j + 1}"], fs=15)
    # ---- tables
    ty = 220 + 120 + max(2 * R * s, 1) + 90
    ty = min(max(ty, 1050), 1500)
    h1 = S.table(1520, ty, [("TAG", 70), ("QTY", 60), ("HOLE CALLOUT  mm [in]", 820), ("PCD  mm [in]", 190), ("START", 80), ("FACE", 200)],
                 [(f"H{j + 1}", h["n"], h["spec"], mmi(h["pcd"]), f"{h['start']:g}°", h["face"]) for j, h in enumerate(hr)] or [("-", "-", "no holes", "-", "-", "-")],
                 title="HOLE TABLE", fs=15, rh=30)
    S.table(120, 1640, [("TAG", 70), ("DIAMETER  mm [in]", 260), ("LIMITS  mm [in]", 560), ("FINISH", 110)],
            drows, title="DIAMETER TABLE (SECTION A-A)", fs=15, rh=30)
    notes = [f"MATERIAL: {mat}. ROUTE: {route}.",
             "ALL DIMENSIONS mm [in]; INCH VALUES FOR REFERENCE. THIRD-ANGLE PROJECTION. ASME Y14.5-2018.",
             "THREADS ISO 965 6H; COUNTERSINK TAPPED HOLES 90° x 0.3. BREAK SHARP EDGES 0.2-0.5.",
             "AXIAL DIMENSIONS ARE BASELINE FROM DATUM A. DIAMETERS PER DIAMETER TABLE.",
             *meta["notes"],
             "VERIFY GEAR INTERFACE AGAINST VENDOR CAD BEFORE CUTTING METAL (released for review only)."]
    S.notes(1520, min(ty + h1 + 40, 1760), 1000, notes, fs=15)
    out = outdir / f"{pn}.svg"
    S.save(out)
    txt = S.svg()
    bad = ms.B.check_branding(txt.replace(".py", "")) if hasattr(ms, "B") else []
    return out, bad

# ------------------------------------------------------------ assembly sheet
def assembly_sheet(size, idx, total, L, summary, outdir):
    s_ = L.s
    S = ms.Sheet(number=f"{size}-000", title=f"{size} JOINT ACTUATOR - ASSEMBLY", scale=scale_label(_asm_scale(L)), project=PROJECT.format(size=size, joints=s_.joints.split(" (")[0]),
                 material="See item list", finish="See detail sheets", mass=f"{summary['total_mass_kg']:.3f} kg [{summary['total_mass_kg'] * 2.2046:.2f} lb]",
                 qty=f"{QTY_ROBOT[size]} per robot", rev=REV, date=DATE, sheet=f"{idx} of {total}")
    parts = {f"{size}-{suf}": profile(fn, L) for suf, fn, *_ in A.CUSTOM}
    env = A.envelopes(L)
    allz = [p.bounding_box() for p in list(parts.values()) + list(env.values())]
    zmin, zmax = min(b.min.Z for b in allz), max(b.max.Z for b in allz)
    R = max(max(b.size.X for b in allz) / 2, 1)
    k = _asm_scale(L)
    s = k * PXMM
    ox, oy = 140 + 140 + (R + 40) * s, 260 + zmax * s
    v = S.view(ox, oy, s, label=f"SECTION A-A THROUGH THE ACTUATOR AXIS  (SCALE {scale_label(k)})", label_at=(140, 200))
    pats = ["hA", "hB", "hC", "hA", "hB", "hC", "hA", "hB", "hS"]
    items = []
    for i, (pn, part) in enumerate(parts.items()):
        polys = section_polys(part)
        for pts, holes in polys:
            v.hatch(pts, pats[i % len(pats)])
        if polys:
            cand = [(x, z) for q in polys for (x, z) in q[0] if x < -0.5]
            if cand:
                xm = min(x for x, _ in cand)
                zs_ = sorted(z for x, z in cand if abs(x - xm) < 0.6)
                items.append((i + 1, (xm, zs_[len(zs_) // 2])))
    for name, part in env.items():
        for pts, _ in section_polys(part):
            v.poly(pts, "thin", True, "#f2e3b3")
    v.centre(0, zmin - 8, 0, zmax + 8)
    items.sort(key=lambda q: -q[1][1])
    zl = None
    for n, (x, z) in items:
        zb = z if zl is None else min(z, zl - 34 / s)
        zl = zb
        v.tag(-R - 28, zb, n, at=(x + 0.3, z))
    rows = []
    for i, (suf, fn, mat, route) in enumerate(A.CUSTOM):
        m = next(r for r in summary["custom_parts"] if r["part"].endswith(suf))
        rows.append((i + 1, f"{size}-{suf.split('_')[0]}", PARTS[suf]["title"].capitalize().replace("Crb", "CRB").replace("Pcb", "PCB").replace("Cs ", "CS "), mat, 1, f"{m['mass_g']:.0f} g"))
    for j, b in enumerate(summary["bought"]):
        rows.append((len(A.CUSTOM) + j + 1, b["pn"], b["desc"], "bought", b["qty"], "-"))
    th = S.table(1700, 260, [("ITEM", 60), ("PART NO.", 330), ("DESCRIPTION", 520), ("MATERIAL / SOURCE", 260), ("QTY", 50), ("MASS", 90)],
                 rows, title="ITEM LIST", fs=14, rh=27)
    g = L.g
    seq = [
        f"Press {s_.brg_front}-2RS into the bulkhead (item 1) until seated; press stator into the H7 bore with Loctite 638, leads out the rear.",
        f"Bond rotor on the hub (item 4) with Loctite 638; press {s_.brg_rear}-2RS on the rear journal; insert hub through the front bearing.",
        "Fit rear cover (item 5) over the rear bearing; 6x M2.5 screws, 0.9 Nm. Fit driver PCB and cap (item 6).",
        f"Fit wave generator on the hub journal with the key; DIN 471 ring.",
        f"Place circular spline in the rear-housing pilot; fit front housing (item 2); {g['cs_n']}x M{g['cs_m']} 12.9 from the front, crisscross, half then full {g['cs_tq']} Nm.",
        f"Bench: press {s_.crb} on the output flange spigot (item 3); place FS clamp ring (item 8) and flexspline; {g['fs_n']}x M{g['fs_m']} 12.9 from inside the cup, Loctite 243, {g['fs_tq']} Nm.",
        "Insert the flange sub-assembly from the front: flexspline over the wave generator into the CS. Rotate the input 2 turns and check for dedoidal (180° mis-mesh) by the HD procedure.",
        f"Fit CRB clamp ring (item 7); 8x M{s_.ring_m:g} ISO 7380, {0.9 if s_.ring_m <= 2.5 else 1.3} Nm. Fit encoder rod (item 9) and magnets.",
        "Fill gear per HD lubrication instructions (genuine: SK-1A grease); run-in 30 min at 10% load both directions; dyno test per Phase 1 test plan.",
    ]
    S.notes(1700, 260 + th + 50, 1310, seq, title="ASSEMBLY SEQUENCE AND TORQUES", fs=15)
    out = outdir / f"{size}-000_assembly.svg"
    S.save(out)
    return out

def _asm_scale(L):
    parts = [profile(fn, L) for suf, fn, *_ in A.CUSTOM]
    allz = [p.bounding_box() for p in parts]
    zmin, zmax = min(b.min.Z for b in allz), max(b.max.Z for b in allz)
    R = max(b.size.X for b in allz) / 2
    return std_scale(2 * R + 60, zmax - zmin + 30, 1450, 1500)

def cover_sheet(outdir, fam):
    S = ms.Sheet(number="NA-000", title="NERO ACTUATOR FAMILY - DRAWING INDEX", project="Nero Robot · Phase 1 · actuator family · rev " + REV,
                 material="-", finish="-", mass="-", qty="-", rev=REV, date=DATE, sheet="1 of 1")
    S.text(140, 240, "NERO ROBOT - JOINT ACTUATOR FAMILY", fs=46, bold=True)
    S.text(140, 300, "Four sizes, one architecture: frameless motor, strain-wave gear, slim crossed-roller output, dual absolute encoders.", fs=22)
    rows = []
    for n, f in fam.items():
        sp = A.SPECS[n]
        rows.append((n, f"{sp.motor} + CSG-{sp.gear}-{sp.ratio}" + (" (genuine HD)" if sp.genuine_hd else ""), sp.crb, QTY_ROBOT[n],
                     f"{f['total_kg']:.2f} kg", f"Ø{mmi(f['od'])}", mmi(f["length"]), sp.joints.split(" (")[0]))
    S.table(140, 380, [("SIZE", 110), ("MOTOR + GEAR", 420), ("OUTPUT BEARING", 200), ("QTY", 60), ("MASS", 120), ("BODY OD mm [in]", 220), ("LENGTH mm [in]", 220), ("JOINTS", 900)],
            rows, title="FAMILY", fs=16, rh=34)
    idx = [(f"{n}-000", "Assembly, item list, assembly sequence and torques") for n in fam] + \
          [(f"{n}-{suf.split('_')[0]}", PARTS[suf]["title"].capitalize().replace("Crb", "CRB").replace("Pcb", "PCB").replace("Cs ", "CS ")) for n in fam for suf, *_ in A.CUSTOM]
    half = (len(idx) + 1) // 2
    S.table(140, 700, [("DRAWING", 200), ("TITLE", 640)], idx[:half], title="SHEET INDEX", fs=15, rh=28)
    S.table(1100, 700, [("DRAWING", 200), ("TITLE", 640)], idx[half:], fs=15, rh=28)
    out = outdir / "NA-000_index.svg"
    S.save(out)
    return out

def to_pdf(svgs, pdf_path):
    import cairosvg
    from pypdf import PdfWriter, PdfReader
    import io
    w = PdfWriter()
    for f in svgs:
        b = cairosvg.svg2pdf(url=str(f), output_width=36 * 72, output_height=24 * 72)
        for pg in PdfReader(io.BytesIO(b)).pages:
            w.add_page(pg)
    w.add_metadata({"/Author": ms.B.PDF_METADATA["author"], "/Creator": ms.B.PDF_METADATA["creator"],
                    "/Producer": ms.B.PDF_METADATA["producer"], "/Title": "Nero actuator family drawing set rev " + REV})
    with open(pdf_path, "wb") as fh:
        w.write(fh)

def main(names):
    out = HERE / "drawings"
    out.mkdir(exist_ok=True)
    fam = json.loads((A.OUT / "family.json").read_text())
    svgs = [cover_sheet(out, {n: fam[n] for n in A.SPECS})]
    issues = []
    for n in names:
        L = A.Layout(A.SPECS[n])
        summary = json.loads((A.OUT / n.lower() / f"{n.lower()}.json").read_text())
        total = len(A.CUSTOM) + 1
        svgs.append(assembly_sheet(n, 1, total, L, summary, out))
        for i, (suf, fn, mat, route) in enumerate(A.CUSTOM):
            m = next(r for r in summary["custom_parts"] if r["part"].endswith(suf))
            f, bad = detail_sheet(n, i + 2, total, suf, fn, mat, route, L, m["mass_g"], out)
            svgs.append(f)
            if bad:
                issues.append((f.name, bad))
        print(n, "sheets done")
    pdf = out / "NA-family-drawing-set.pdf"
    to_pdf(svgs, pdf)
    print("pdf", pdf, len(svgs), "sheets; branding issues:", issues)

if __name__ == "__main__":
    main(sys.argv[1:] or list(A.SPECS))
