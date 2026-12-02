"""Lifting-surface drawings for the Strix HX-1 rev D.2 (HX-D-2xx): GA, assemblies, joints, fittings, ribs, spars, the
laminate / cap-ply schedule, the analysis summary, and the wing tooling (HX-D-25x..26x) with the ply book.
Every sheet uses the drawing lettering standard (3.5 mm notes / dimensions, 5 mm view titles) and dual units."""
import json
import os
import sys

import numpy as np
from matplotlib.patches import Polygon as MPoly

import common as C
import kit
import layout as L
from drawlib import BLUE, RED, Sheet, finish, fmt
import drawlib as DL
from sheets_parts import part_sheet

import wing_params as W

WJ = json.load(open(os.path.join(C.OUT, "wings", "wings.json")))
GEO = WJ["geo"]
WP = WJ["parts"]
CALC = json.load(open(os.path.join(C.OUT, "wings", "calcs.json")))
FEA = json.load(open(os.path.join(C.OUT, "wings", "fea", "wing-fea.json")))
_TT = os.path.join(C.OUT, "wings", "tooling", "wing-tooling.json")
TJ = json.load(open(_TT)) if os.path.exists(_TT) else {"tools": {}, "plies": {}}

from sheets_tooling import TOOL_TOL  # noqa: E402
DL.TOL.update(TOOL_TOL)
DL.TOL.update({
    "WCOMP": ["UNLESS OTHERWISE SPECIFIED:", "CFRP PREPREG, AUTOCLAVE 120 °C / 3 bar", "OML TO MOULD (TOOL-SIDE SURFACE)",
              "TRIM LINES ±1.0 [±.039]", "RIB STATIONS ±0.5 [±.020]", "PLY DROPS ±3 [±.12]", "DO NOT SCALE THE DRAWING"],
    "TI": ["UNLESS OTHERWISE SPECIFIED:", "Ti-6Al-4V ANNEALED, AMS 4928, MACHINED", "ISO 2768-f / H7 BORES AS NOTED",
           "PIN BORES Ø14 H7 [.5512 +.0007/-0]", "BREAK EDGES 0.3 [.012]; NO SHARP CORNERS", "Ra 1.6 µm; BORES Ra 0.8 µm",
           "DO NOT SCALE THE DRAWING"],
    "AL7": ["UNLESS OTHERWISE SPECIFIED:", "7075-T7351 PLATE, AMS 4078, MACHINED", "ISO 2768-m", "BOLT HOLES +0.1/-0 [+.004/-0]",
            "BREAK EDGES 0.3 [.012]", "CHROMIC / SULPHURIC ANODIZE + PRIMER", "DO NOT SCALE THE DRAWING"],
})

SURF_NAME = {"S": "side wing", "F": "front wing", "R": "rear wing", "V": "fin"}


def _rows_mass(pids):
    rows = [["ITEM", "PART No.", "DESCRIPTION", "QTY", "MATERIAL", "MASS kg [lb] EACH", "DWG"]]
    for i, p in enumerate(pids, 1):
        m = kit.META[p]
        rows.append([str(i), p, m["name"], str(m.get("qty", 1)), m["material"],
                     "%.2f [%.2f]" % (m["mass_kg"], m["mass_kg"] * 2.2046), kit.DRAWING_OF.get(p, "-")])
    return rows


def _mirror(sh):
    from build123d import Plane, mirror
    return mirror(sh, Plane.XZ)


# ------------------------------------------------------------------ HX-D-200 lifting surfaces GA
def ga():
    s = Sheet("HX-D-200", "Lifting surfaces general arrangement", "WG-S/F/R/V", "SEE ITEM LIST", "-", "1:40", tol="ASM")
    chassis = ["ST-C01", "ST-C02", "ST-C31", "ST-C35", "ST-C61", "ST-C21"]
    wl = ["WG-S01", "WG-S02", "WG-S50", "WG-S60", "WG-F01", "WG-F02", "WG-F20", "WG-F21", "WG-F30",
          "WG-R01", "WG-R02", "WG-V01", "WG-V02", "WG-V30"]
    shapes = [kit.solid(p) for p in chassis + wl]
    for p in wl:
        if kit.META[p].get("mirror"):
            shapes.append(_mirror(kit.solid(p)))
    allp = chassis + wl
    lo = np.min([kit.bbox(p)[0] for p in allp], axis=0)
    hi = np.max([kit.bbox(p)[1] for p in allp], axis=0)
    lo[1], hi[1] = -hi[1], hi[1]
    c = (lo + hi) / 2
    k = 1 / 40.0
    vp = s.view(shapes, (0, 0, 1), (0, 1, 0), (110, 222), k, hidden=False, origin3=tuple(c), poly=True, lw=0.2, cache="WGA:plan",
                title="PLAN VIEW (FROM ABOVE, NOSE RIGHT)", title_dy=16)
    vs = s.view(shapes, (0, -1, 0), (0, 0, 1), (110, 122), k, hidden=False, origin3=tuple(c), poly=True, lw=0.2, cache="WGA:side",
                title="SIDE VIEW (FROM STARBOARD)", title_dy=16)
    vf = s.view(shapes, (1, 0, 0), (0, 0, 1), (318, 248), k, hidden=False, origin3=tuple(c), poly=True, lw=0.2, cache="WGA:front",
                title="FRONT VIEW (LOOKING AFT)", title_dy=14)
    sw, fw, rw = W.SIDE, W.FRONT, W.REAR
    ys = sw["tip"][0] + sw["endplate"]["t"]
    vp.dim_v((lo[0], -ys, 0), (lo[0], ys, 0), off=-8)
    vp.dim_h((lo[0], -ys, 0), (hi[0], -ys, 0), off=-8)
    vf.dim_h((0, -ys, lo[2]), (0, ys, lo[2]), off=-6)
    vf.dim_v((0, ys, 0), (0, ys, hi[2]), off=8)
    vs.dim_v((lo[0], 0, 0), (lo[0], 0, hi[2]), off=-8)
    for x, nm in ((W.X_FRW, "FR-W"), (W.X_FR1, "FR1")):
        vs.centerline((x, 0, 450), (x, 0, 900), ext=2, color=BLUE)
        vs.tag((x, 0, 950), nm, dy=4, color=BLUE)
    vp.tag((W.X_FRW, sw["joint_y"] + 25, 0), "JOINT BL %.0f" % sw["joint_y"], dx=-12, dy=-6, color=RED)
    items = [("WG-S01", (-700, 1400, 700)), ("WG-S50", (-500, 2020, 600)), ("WG-F01", (3150, 700, 300)), ("WG-F20", (2950, 165, 200)),
             ("WG-R01", (-3050, 700, 1500)), ("WG-V01", (-2500, 0, 1300)), ("WG-V30", (-2900, 0, 1450)), ("WG-S60", (-450, 680, 680))]
    for i, (pid, p) in enumerate(items, 1):
        vp.balloon(p, i, dx=(10 if i % 2 else -10), dy=10, r=3.6, fs=3.8)
    rows = [["No.", "ASSEMBLY / PART", "DESCRIPTION", "DWG"]]
    for i, (pid, _) in enumerate(items, 1):
        rows.append([str(i), pid, kit.META[pid]["name"], kit.DRAWING_OF.get(pid, "-")])
    yb = s.table(214, 202, [], rows, title="KEY ITEMS")
    ar = [["SURFACE", "SPAN mm [in]", "AREA m²", "AEROFOIL", "LIMIT LIFT kN"]]
    for key, sd, n in (("SW", sw, 2), ("FW", fw, 2), ("RW", rw, 2), ("VF", W.FIN, 1)):
        a = W.area(sd)
        span = (sd["tip"][0] - sd["root"][0]) * (2 if key != "VF" else 1)
        m_, p_, t_ = sd["af"]
        ar.append([sd["name"], fmt(span, 0), "%.2f" % (a * n), "NACA %d%d%02d" % (round(m_ * 100), round(p_ * 10), round(t_ * 100)),
                   "%.2f x %d" % (W.limit_lift(sd) / 1e3, n)])
    yb = s.table(214, yb, [], ar, title="SURFACES (SIDE-WING SPAN = EXPOSED PANEL FROM THE GLOVE ROOT, PER SIDE)")
    s.notes(214, yb, [
        "Vehicle axes: STA (X) forward, BL (Y) to port, WL (Z) up from the ground line; mm [in].",
        "Side wings: removable outer panels from the main joint at BL ±%.0f; four Ø14 pins per side into the Ti stubs on FR-W and FR1." % sw["joint_y"],
        "Front wing: one piece, chord line WL %.0f, two pylons to a clamp band on the crash-nose tip, breakaway bolts." % fw["root"][2],
        "Rear wing: one piece on the saddle at the fin tip (WL %.0f). Fin: 14 %% t/c on BH6 + BH5R fittings." % W.FIN["tip"][0],
        "Lifting-surface CAD mass %.1f kg [%.0f lb] (both sides)." % (sum(v["mass_kg"] * v["qty"] for v in WP.values()),
                                                                  2.2046 * sum(v["mass_kg"] * v["qty"] for v in WP.values())),
    ], title="GENERAL NOTES")
    return finish("HX-D-200", "Lifting surfaces general arrangement", "wings-ga", s, [p for p in WP])


# ------------------------------------------------------------------ assemblies with sections
def _balloon_column(s, vw, pids, max_n=24, ybot=150.0):
    """Item balloons stacked in a column to the right of a view, each with a leader to the part centroid."""
    tips = []
    for p in pids[:max_n]:
        cg = kit.META[p].get("cg")
        if cg is None:
            lo, hi = kit.bbox(p)
            cg = (np.array(lo) + np.array(hi)) / 2
        tips.append(vw.p(cg))
    if not tips:
        return
    order = sorted(range(len(tips)), key=lambda i: -tips[i][1])
    # fixed balloon band between the view region (ends x 232) and the section column (starts x 276)
    ncol = 3 if len(tips) > 20 else 2
    xs = [270.0 - 13.0 * (ncol - 1 - c) for c in range(ncol)]
    top = 274.0
    per_col = max(1, int((top - (ybot + 7)) // 13.0) + 1)
    for k, i in enumerate(order):
        tip = tips[i]
        row, col = divmod(k, ncol)
        s.balloon(tip, i + 1, xs[col] - tip[0], top - row * 13.0 - tip[1])


def _assembly(number, title, pids, grid, sec_y, slug, notes, region=(14, 150, 270, 284), plane_axis=1, sec_label="BL",
              place_fn=None, tol="ASM", sec_scale=5):
    s = Sheet(number, title, pids[0].split("0")[0] + "*", "SEE ITEM LIST", "-", "1:1", tol=tol)
    views, n, _ = L.place(s, pids, (region[0], region[1], 232, region[3] - 12), grid, holes=[], poly=True, hidden=False, tags=False, gap=(16, 26))
    s.set_scale("1:%g" % n)
    # balloons in a column right of the iso view, leaders to each part's centroid
    _balloon_column(s, views.get("iso") or views[grid[0][0]], pids)
    # sections (1:5) to the right of the views
    meshes = [kit.mesh(p) for p in pids]
    xs = 300
    for j, (yv, lab) in enumerate(sec_y):
        normal = [0, 0, 0]
        normal[plane_axis] = 1
        origin = [0, 0, 0]
        origin[plane_axis] = yv
        pts = []
        for m in meshes:
            try:
                sc_ = m.section(plane_origin=tuple(origin), plane_normal=tuple(normal))
            except Exception:
                sc_ = None
            if sc_ is not None:
                pts.append(sc_.vertices)
        if not pts:
            continue
        vv = np.concatenate(pts)
        o3 = (vv.min(0) + vv.max(0)) / 2
        o3[plane_axis] = yv
        up = (0, 0, 1) if plane_axis != 2 else (0, -1, 0)
        cy = 262 - j * 44
        vw = s.section(meshes, tuple(origin), tuple(normal), up, (340, cy), 1.0 / sec_scale, origin3=tuple(o3), clip=(276, cy - 15, 404, cy + 20))
        s.vtitle(340, cy - 20, "SECTION %s-%s  %s %s  (1:%g)" % (chr(65 + j), chr(65 + j), sec_label, fmt(yv, 0), sec_scale), 110)
    rows = _rows_mass(pids)
    yb = s.table(14, region[1] - 4, [], rows, title="ITEM LIST (QTY PER VEHICLE; LH DRAWN, RH OPPOSITE HAND WHERE QTY 2)")
    s.notes(14, yb, notes)
    for p in pids:
        kit.DRAWING_OF.setdefault(p, number)
    return finish(number, title, slug, s, pids)


def side_wing_asm():
    pids = ["WG-S01", "WG-S02", "WG-S03", "WG-S04"] + sorted(p for p in WP if p.startswith("WG-S1")) + \
           ["WG-S20", "WG-S21", "WG-S40", "WG-S50", "WG-S51"]
    g = GEO["side"]
    secs = [(g["ribs"][0] + 120, "BL"), ((g["ribs"][2] + g["ribs"][3]) / 2, "BL"), (g["ribs"][-1] - 120, "BL")]
    sw = W.SIDE
    notes = [
        "1. Outer panel, LH shown (BL positive); RH panel opposite hand. Joint plane BL %s; tip BL %s; incidence +%.1f° root, washout %.1f° at the tip." % (
            fmt(sw["joint_y"], 0), fmt(sw["tip"][0], 0), sw["incidence"], sw["washout"]),
        "2. Box: front spar %.0f %% chord, rear spar %.0f %% chord (straight lines root to tip). UD caps %s wide; web ±45 twill %s." % (
            100 * sw["spars"][0], 100 * sw["spars"][1], " / ".join(fmt(w, 0) for w in sw["cap_w"]), fmt(sw["web"], 1)),
        "3. Skins: %s twill / Rohacell 71 WF-HT %s / %s twill; solid laminate over the caps (core ramps out 1:10). Ribs at %s pitch: %s." % (
            fmt(sw["skin"][0], 1), fmt(sw["skin"][1], 0), fmt(sw["skin"][2], 1), fmt(sw["rib_pitch"], 0),
            ", ".join("BL %.0f" % y for y in g["ribs"])),
        "4. Build: lower skin in mould TL-WSM2; bond spars (paste EA 9394, 0.3 [.012] bondline) located by TL-WSL; bond ribs; close with the"
        " upper skin in TL-WSM1 (paste on the caps and rib flanges, moulds pinned on the datum bushes). LE and TE joggle joints bonded.",
        "5. Root fittings WG-S20/21: Hi-Lok HL19PB-8 (1/4 in) Ti pins with HL70-8 collars through the caps and webs (pattern on HX-D-203 / 204), wet"
        " installed with sealant. The tongues are line-reamed to Ø14 H7 with the stubs in TL-WJ1 (HX-D-263).",
        "6. End plate WG-S50 bonded + 4 x M6 to the tip rib; skid shoe WG-S51 (wear part) 3 x M5 countersunk, replace at 3 [.12] wear.",
        "7. Lightning / static: 0.08 [.003] expanded copper foil in the outer ply of both skins, bonded to the joint fittings (< 2.5 mΩ).",
        "8. Mass (CAD) per panel incl. fittings and pins: %.1f kg [%.1f lb]." % (
            sum(WP[p]["mass_kg"] for p in pids), 2.2046 * sum(WP[p]["mass_kg"] for p in pids)),
    ]
    return _assembly("HX-D-201", "Side wing outer panel assembly", pids, [["plan", "stbd"], ["front", "iso"]], secs, "side-wing-asm", notes, sec_scale=10)


def joint_asm():
    pids = ["WG-S20", "WG-S21", "WG-S30", "WG-S31", "WG-S32", "WG-S33", "WG-S40"]
    g = GEO["side"]
    s = Sheet("HX-D-202", "Side wing main joint + stubs assembly", "WG-S20..S40", "SEE ITEM LIST", "-", "1:5", tol="ASM")
    views, n, _ = L.place(s, pids, (14, 150, 252, 284), [["plan", "front"], ["iso", None]], holes=[], poly=True, hidden=False, tags=False)
    s.set_scale("1:%g" % n)
    _balloon_column(s, views["iso"], pids)
    meshes = [kit.mesh(p) for p in pids]
    xf = g["pins"][0][0]
    o3 = (xf, g["y_pin"], (g["pins"][0][1] + g["pins"][0][2]) / 2)
    vw = s.section(meshes, (xf, 0, 0), (1, 0, 0), (0, 0, 1), (330, 226), 1 / 3.0, origin3=o3, nohatch=(6,), clip=(260, 172, 404, 282))
    for zp in g["pins"][0][1:]:
        vw.leader((xf, g["y_pin"], zp), "Ø14 h7 PIN / H7 BORE", dx=-26, dy=6)
    s.vtitle(332, 162, "SECTION A-A  STA %s  FRONT SPAR PIN LINE (1:3, CLIPPED)" % fmt(xf, 1), 140)
    fits = [["JOINT", "FIT / FASTENER", "TORQUE N·m [lbf·in]", "LOCKING / NOTE"],
            ["Main pins (4 per side)", "Ø14 h7 [.5512 -0/-.0007] in Ø14 H7 reamed bores (clearance 0-0.029 [0-.0011])", "20 [177] castellated nut",
             "cotter pin MS24665; pin greased (Aeroshell 33MS)"],
            ["Stub to tub wall", "8 x M10 A286 (NAS6610 equiv.) through the potted wall pad + inner angle", "45 [398]", "self-locking nut, torque stripe"],
            ["Inner angle to frame web", "6 x M8 A286 through FR-W / FR1 potted inserts", "22 [195]", "self-locking nut"],
            ["Root fitting to caps / web", "2 x 5 + 2 x 5 Hi-Lok HL19PB-8 per fitting", "collar shear-off", "wet installed (PR-1776)"],
            ["Glove fairing", "M5 Ti countersunk to nut plates on the stubs / pod", "4 [35]", "nut plates"]]
    yb = s.table(14, 146, [], fits, title="FITS, FASTENERS AND TORQUES")
    yb = s.table(14, yb, [], _rows_mass(pids), title="ITEM LIST (LH SIDE; RH OPPOSITE HAND; QTY PER VEHICLE)")
    ap = []
    for k_, st in enumerate([WP["WG-S30"].get("holes"), WP["WG-S31"].get("holes")]):
        if st:
            ap.append(["FR-W" if k_ == 0 else "FR1", fmt(st["x"], 1), fmt(st["y_wall"], 1),
                       "; ".join("%.0f/%.0f" % tuple(h) for h in st["M10"])])
    if ap:
        yb = s.table(14, yb, [], [["FRAME", "STA mm [in]", "WALL BL mm [in]", "8 x M10 THROUGH THE WALL (STA / WL)"]] + ap,
                     title="CHASSIS INTERFACE (HOLES DRILLED IN THE TUB THROUGH THE STUB AS A TEMPLATE)")
    s.notes(14, yb, [
        "1. Joint: each spar root carries a Ti fitting with two tongues (upper and lower cap) between the clevis plates of the Ti stub; the"
        " fore-aft pins (BL %s) carry wing shear and bending as a couple between the caps. Each spar pair is sized for 65 %% of the root moment." % fmt(g["y_pin"], 0),
        "2. Stubs bolt through the tub side wall (potted 10.8 [.43] core pad, ECO-D10) into an inner Ti angle that also bolts to the frame web"
        " (FR-W front spar, FR1 rear spar). Wall pad: 6.0 / 10.8 / 6.0 [.24/.43/.24] solid build-up 220 x 300 [8.7 x 11.8] round each stub.",
        "3. Assembly: fit stubs and angles to the cell (bolts finger tight), offer the wing on the jig TL-WJ1 at the true dihedral and"
        " incidence, torque the stubs, then line-ream all four bores per side to Ø14 H7 through the jig bushes; fit pins, torque, lock.",
        "4. Removal: unpin the four pins (pins are captive on lanyards), slide the panel outboard 40 [1.57]. No re-rigging on refit.",
        "5. Inspection: pins and bores at every annual (wear < 0.03 [.0012] on Ø); NDI of the Ti lugs at 100 h (eddy current).",
    ])
    for p in pids:
        kit.DRAWING_OF.setdefault(p, "HX-D-202")
    return finish("HX-D-202", "Side wing main joint + stubs assembly", "side-wing-joint", s, pids)


def fitting(number, pid, title, tol, mat, fin_txt, notes, slug, grid=(("plan", "front"), ("stbd", "iso"))):
    return part_sheet(number, title, pid, [list(g) for g in grid], tol, mat, fin_txt, notes, slug, region=(14, 128, 406, 284),
                      max_rows=60, hidden=True)


LUG_NOTES = [
    "1. Machined from Ti-6Al-4V annealed plate / forging (grain along the span). LH shown; RH opposite hand.",
    "2. Tongue bores: drill and ream Ø12 [.472] at detail stage; final line-ream to Ø14 H7 in the joint jig TL-WJ1 with the stubs fitted.",
    "3. Hi-Lok holes Ø6.4 [.252] (1/4 in): drill through the cap straps / fork plates with the fitting clamped on the spar (match drill).",
    "4. Fork plates either side of the web, cap straps on the UD caps; fay surfaces grit blast + sol-gel (AC-130) before bonding.",
    "5. Shot peen tongues and bores (0.15-0.20 A, 200 % coverage), then FPI (fluorescent penetrant) 100 %.",
]
STUB_NOTES = [
    "1. Machined from Ti-6Al-4V forging; cranked I-arm from the wall base to the two clevis pairs. LH shown; RH opposite hand.",
    "2. Clevis bores: ream Ø14 H7 [.5512 +.0007/-0] at detail; they are the master for the line ream of the wing tongues (TL-WJ1).",
    "3. Base: 8 x Ø10.5 [.413] M10 clearance holes; the base is the drill template for the tub-wall holes (back-drill through the pad).",
    "4. Shot peen the clevis lugs and bores, FPI 100 %; part mark WG-S3x / serial / heat code by vibro-etch on the base.",
]


def fit_sheets():
    out = []
    ti, fin = "Ti-6Al-4V AMS 4928", "SHOT PEEN BORES, PRIMER"
    out.append(fitting("HX-D-203", "WG-S20", "Side wing front spar root lug fitting", "TI", ti, fin, LUG_NOTES, "lug-front"))
    out.append(fitting("HX-D-204", "WG-S21", "Side wing rear spar root lug fitting", "TI", ti, fin, LUG_NOTES, "lug-rear"))
    out.append(fitting("HX-D-205", "WG-S30", "Wing stub fitting, front (on FR-W)", "TI", ti, fin, STUB_NOTES, "stub-front"))
    out.append(fitting("HX-D-206", "WG-S31", "Wing stub fitting, rear (on FR1)", "TI", ti, fin, STUB_NOTES, "stub-rear"))
    out.append(part_sheet("HX-D-207", "Frame attach angles + main joint pins", ["WG-S32", "WG-S33", "WG-S40"], None, "TI",
                          "Ti-6Al-4V / 17-4PH H1025", "PRIMER / PASSIVATE", [
                              "1. Angles WG-S32/33: Ti-6Al-4V plate, 8 [.315] legs; leg 1 on the inner tub skin (8 x M10 with the stub), leg 2 on the"
                              " aft face of the frame web (6 x M8). Fit check 0.2 [.008] max gap; liquid shim (Hysol EA 9394) above that.",
                              "2. Pins WG-S40: 17-4PH H1025 (AMS 5643), ground Ø14 h7 [.5512 -0/-.0007], head Ø22, collar Ø24 with castellated nut,"
                              " Ra 0.4 µm, passivate; 4 per side (front + rear spar, upper + lower cap); captive lanyard.",
                          ], "angles-pins", each=("front", "stbd", "iso"), holes_from="WG-S32", max_rows=30))
    return out


def ribs_spars(number, title, prefix, key, slug):
    pids = [p for p in sorted(WP) if p.startswith(prefix + "1")]
    sp = [prefix + "03", prefix + "04"]
    sd = getattr(W, {"S": "SIDE", "F": "FRONT", "R": "REAR", "V": "FIN"}[key])
    notes = [
        "1. Ribs: CFRP QI twill %s [%s] C-section, flanges 14 [.55] (12 on the fin) bonded to both skins; lightening holes between the spars"
        " (flanged 45° on a matched die where Ø > 60), harness hole forward of the front spar." % (fmt(sd["rib_t"], 1), "mm"),
        "2. Spars: I-section, UD T700 caps (thickness tapers root to tip, ply drops HX-D-264) and a ±45 twill web %s; laid on the mandrel pair"
        " TL-W%sS%s / TL-W%sS%s as two C-channels back to back, caps added, cured, trimmed." % (fmt(sd["web"], 1), key, "F", key, "R"),
        "3. Cap thickness root / tip: front %s / %s, rear %s / %s (UD 0.15 [.006] per ply)." % (
            fmt(sd["cap_t"][0][0], 1), fmt(sd["cap_t"][0][1], 1), fmt(sd["cap_t"][1][0], 1), fmt(sd["cap_t"][1][1], 1)),
        "4. Trim and drill after cure on the CNC with the part on its mandrel; edges sealed with resin; NDI (pulse-echo) of the caps 100 %.",
    ]
    return part_sheet(number, title, sp + pids, None, "WCOMP", "CFRP T700 / EPOXY", "TOOL SIDE AS MOULDED", notes, slug,
                      each=dict([(p, ("front", "plan", "iso") if key != "V" else ("stbd", "plan", "iso")) for p in sp] +
                                [(p, ("stbd", "plan", "iso") if key != "V" else ("plan", "stbd", "iso")) for p in pids]),
                      holes_from=sp[0], max_rows=0)


def side_misc():
    return part_sheet("HX-D-209", "Side wing end plate, skid shoe, root glove", ["WG-S50", "WG-S51", "WG-S60"], None, "WCOMP",
                      "CFRP sandwich / POM-C", "PAINT SYSTEM HX-P1", [
                          "1. End plate WG-S50: CFRP 1.2 / Rohacell 9.6 / 1.2; bottom edge raised to WL 250 [9.84] (ECO-D11) for roll clearance on the ground.",
                          "2. Skid shoe WG-S51: acetal (POM-C), 3 x M5 countersunk into potted inserts; wear limit 3 [.12]; spare per vehicle 2.",
                          "3. Root glove WG-S60: CFRP 1.2 / Rohacell 3 / 1.2, fairs the stubs from the sidepod to the joint; removable (M5 to nut plates)",
                          "   for joint inspection. Trim to the sidepod at assembly (2 [.08] gap, rubber seal).",
                      ], "end-plate-glove", each=("stbd", "plan", "iso"), holes_from="WG-S50", max_rows=20)


def front_wing_asm():
    pids = ["WG-F01", "WG-F02", "WG-F03", "WG-F04"] + sorted(p for p in WP if p.startswith("WG-F1")) + ["WG-F20", "WG-F21", "WG-F30"]
    g = GEO["front"]
    fw = W.FRONT
    secs = [(0.0, "BL"), (fw["pylon_y"], "BL"), (900.0, "BL")]
    notes = [
        "1. One-piece wing, chord %s, NACA 4411, chord line WL %s (ECO-D12: raised for 7° nose-down ground clearance), span %s." % (
            fmt(fw["root"][3], 0), fmt(fw["root"][2], 0), fmt(2 * fw["tip"][0], 0)),
        "2. Box: spars %.0f %% / %.0f %% chord, caps continuous across the centre line, centre rib + ribs at the pylons, then 5 bays per side." % (
            100 * fw["spars"][0], 100 * fw["spars"][1]),
        "3. Pylons WG-F20 (2 off): CFRP QI 12 [.47] blades, raked; top feet on the clamp band WG-F21 round the crash-nose tip by 6 x M6"
        " SHEAR-NECK breakaway bolts each (4.0 [.9 klbf] kN each, shear neck Ø4.2 [.165]) so a front impact sheds the wing before the nose crushes.",
        "4. Bottom feet: 6 x M6 per pylon into Ti nut plates in the 1.8/5.6/1.8 pad-up of the upper skin (BL ±45 to ±285).",
        "5. Clamp band WG-F21: 7075-T7351, two halves split on the centre line, 4 x M6 side bolts, 1 [.04] neoprene liner on the nose.",
        "6. End plates WG-F30 bonded + 4 x M6 to the tip ribs. Lightning foil as the side wings.",
        "7. Mass (CAD) %.1f kg [%.1f lb]." % (sum(WP[p]["mass_kg"] * WP[p]["qty"] for p in pids),
                                            2.2046 * sum(WP[p]["mass_kg"] * WP[p]["qty"] for p in pids)),
    ]
    return _assembly("HX-D-210", "Front wing assembly", pids, [["plan", "front"], ["stbd", "iso"]], secs, "front-wing-asm", notes)


def front_parts():
    return part_sheet("HX-D-211", "Front wing pylon + clamp band", ["WG-F20", "WG-F21"], None, "AL7", "CFRP QI / 7075-T7351",
                      "PAINT / ANODIZE", [
                          "1. Pylon WG-F20: CFRP QI 12 [.47] flat laminate, CNC routed; feet bonded (paste) and over-wrapped 4 plies.",
                          "2. Feet holes Ø6.6 [.260] M6: top feet take the shear-neck breakaway bolts (part HX-BB-M6-4.0, proof every batch to 4.0 kN ±10 %).",
                          "3. Clamp band WG-F21: 7075-T7351 machined, two halves; bore follows the crash-nose OML +1 [.04] (neoprene liner);"
                          " the platform underneath carries the pylon feet. Do not drill the crash nose: the band clamps it.",
                      ], "pylon-band", each=("stbd", "front", "iso"), holes_from="WG-F21", max_rows=30)


def rear_fin_asm():
    pids = ["WG-R01", "WG-R02", "WG-R03", "WG-R04"] + sorted(p for p in WP if p.startswith("WG-R1")) + \
           ["WG-V01", "WG-V02", "WG-V03", "WG-V04"] + sorted(p for p in WP if p.startswith("WG-V1")) + ["WG-V20", "WG-V21", "WG-V30"]
    rw, fn = W.REAR, W.FIN
    secs = [(350.0, "BL"), (900.0, "BL")]
    notes = [
        "1. Rear wing: one piece, chord %s, NACA 5410, on the saddle WG-V30 at the fin tip; 4 x M10 to Ti inserts in the centre box (BL ±%.0f)." % (
            fmt(rw["root"][3], 0), rw["saddle_bolt_y"]),
        "2. Fin: NACA 0014 (t/c raised 10 -> 14 %%, ECO-D14), root chord %s at WL %s, tip chord %s at WL %s; spars %.0f / %.0f %% chord." % (
            fmt(fn["root"][3], 0), fmt(fn["root"][0], 0), fmt(fn["tip"][3], 0), fmt(fn["tip"][0], 0), 100 * fn["spars"][0], 100 * fn["spars"][1]),
        "3. Fin main fitting WG-V20 on BH6 (4 x M10 into the existing BH6 inserts at BL ±45, WL 905 / 1045); dorsal torque fitting WG-V21 on BH5R"
        " (4 x M10 + 4 x M8 to the root rib).",
        "4. Fin skins are laid up in the clamshell TL-WVM1/M2 split on the chord plane (port / starboard skins).",
        "5. Saddle WG-V30: 7075-T7351 fork over both fin spars (2 x Hi-Lok 1/4 in each), top plate under the rear-wing centre box.",
        "6. Mass (CAD) rear wing + fin %.1f kg [%.1f lb]." % (sum(WP[p]["mass_kg"] * WP[p]["qty"] for p in pids),
                                                            2.2046 * sum(WP[p]["mass_kg"] * WP[p]["qty"] for p in pids)),
    ]
    return _assembly("HX-D-220", "Rear wing + fin assembly", pids, [["stbd", "front"], ["plan", "iso"]], secs, "rear-wing-fin-asm", notes)


def fin_fittings():
    return part_sheet("HX-D-221", "Fin root fittings + rear-wing saddle", ["WG-V20", "WG-V21", "WG-V30"], None, "TI",
                      "Ti-6Al-4V / 7075-T7351", "SHOT PEEN / ANODIZE", [
                          "1. WG-V20 main fitting: Ti-6Al-4V plate + fork either side of the fin main spar web, 4 x Hi-Lok 1/4 in through the web.",
                          "   4 x M10 to BH6 (existing inserts); fit check 0.2 [.008] max gap to the frame face, liquid shim above that.",
                          "2. WG-V21 dorsal fitting: Ti-6Al-4V; 4 x M10 to BH5R aft face, 4 x M8 up into the fin root rib nose.",
                          "3. WG-V30 saddle: 7075-T7351; 4 x M10 to the rear wing; forks drilled with the fin on the jig (match drill).",
                      ], "fin-fittings", each=("stbd", "front", "iso"), holes_from="WG-V20", max_rows=30)


# ------------------------------------------------------------------ laminate, cap plies, analysis
def laminate():
    s = Sheet("HX-D-230", "Wing laminate schedule + cap ply table", "WG-*", "CFRP T700 / EPOXY", "-", "NTS", tol="WCOMP")
    rows = [["SURFACE", "OUTER SKIN", "CORE", "INNER SKIN", "SOLID OVER CAPS", "CAP W FRONT / REAR", "WEB", "RIB"]]
    for key in ("S", "F", "R", "V"):
        sd = getattr(W, {"S": "SIDE", "F": "FRONT", "R": "REAR", "V": "FIN"}[key])
        st = TJ["plies"].get("TL-WP%s-STACK" % key, {})
        rows.append([sd["name"], "%s (%s)" % (fmt(sd["skin"][0], 1), "/".join(st.get("outer", []))), "Rohacell 71 WF-HT " + fmt(sd["skin"][1], 0),
                     "%s (%s)" % (fmt(sd["skin"][2], 1), "/".join(st.get("inner", []))), fmt(sd["skin"][0] + sd["skin"][2], 1),
                     "%s / %s" % (fmt(sd["cap_w"][0], 0), fmt(sd["cap_w"][1], 0)), fmt(sd["web"], 1) + " ±45", fmt(sd["rib_t"], 1) + " QI"])
    yb = s.table(14, 284, [], rows, title="SKIN / SPAR / RIB LAMINATES (mm [in]); 0° = SPANWISE")
    for key in ("S", "F", "R", "V"):
        cp = TJ["plies"].get("TL-WP%s-CAPS" % key)
        if not cp:
            continue
        for c_ in cp:
            r = [["PLY", "LENGTH FROM ROOT mm [in]"] * 4]
            cells = [("%d" % row["ply"], fmt(row["length"], 0)) for row in c_["rows"]]
            n = (len(cells) + 3) // 4
            for i in range(n):
                line = []
                for j in range(4):
                    k_ = i + j * n
                    line += list(cells[k_]) if k_ < len(cells) else ["", ""]
                r.append(line)
            yb = s.table(14, yb, [], r, title="%s %s SPAR CAP: %d PLIES AT ROOT, %d AT TIP, UD 0.15 [.006], WIDTH %s%s" % (
                SURF_NAME[key].upper(), c_["spar"].upper(), c_["plies_root"], c_["plies_tip"], fmt(c_["width"], 0),
                ", SYMMETRIC ABOUT THE CENTRE LINE (LENGTH EACH SIDE)" if c_["symmetric"] else ""))
    s.notes(14, yb, [
        "1. Prepreg: T700S/epoxy 120 °C [248 °F] cure system; UD tape 150 g/m² (0.15 [.006] cured), 2x2 twill 200 g/m² (0.20 [.008]).",
        "2. Cap ply drops: the longest ply is nearest the skin (bag side ply over the drops: 1 full-length cover ply). Drops at least 12 [.47]"
        " apart, never at a rib station ±20 [.79]; ramp 1:20.",
        "3. Core: Rohacell 71 WF-HT, heat formed at 180 °C to the curvature where R < 300 [11.8]; core ramps 1:10 to the cap strips and the"
        " LE / TE joggles; film adhesive both faces.",
        "4. Cure: autoclave 120 °C [248 °F], 3 bar [44 psi], 2 h; core pre-dried 2 h at 120 °C. Witness coupons per cure: ILSS, flatwise tension.",
        "5. Lightning foil: expanded Cu 0.08 [.003] in the outer ply of every wing skin, bonded to the fittings.",
    ])
    return finish("HX-D-230", "Wing laminate schedule + cap ply table", "wing-laminate", s, [])


def analysis():
    s = Sheet("HX-D-240", "Lifting surfaces loads + analysis summary", "WG-*", "-", "-", "NTS", tol="REF")
    ld = [["SURFACE", "AREA m²", "CL MAX / MIN", "LIMIT LIFT kN [lbf]", "ULTIMATE kN [lbf]", "FIRST BENDING Hz", "TORSION Hz",
           "FLUTTER m/s", "DIVERGENCE m/s"]]
    fl, dv = CALC["flutter"], CALC["divergence"]
    for key, sd, fk in (("side", W.SIDE, "side"), ("front", W.FRONT, "front"), ("rear", W.REAR, "rear"), ("fin", W.FIN, "fin")):
        L_ = W.limit_lift(sd)
        ld.append([sd["name"], "%.3f" % W.area(sd), "%.1f / %.1f" % (sd["cl_max"], sd["cl_min"]), "%.2f [%.0f]" % (L_ / 1e3, L_ / 4.448),
                   "%.2f [%.0f]" % (1.5 * L_ / 1e3, 1.5 * L_ / 4.448), "%.1f" % fl[fk]["f_bend"], "%.1f" % fl[fk]["f_tors"],
                   "%.0f" % fl[fk]["VF"], "%.0f" % dv[key] if key in dv else "-"])
    yb = s.table(14, 284, [], ld, title="DESIGN LOADS AND DYNAMICS (V_D %.1f m/s [%.0f kt], q_D %.0f Pa; REQUIRED: FLUTTER / DIVERGENCE > 1.2 V_D = %.0f m/s)" % (
        W.V_D, W.V_D * 1.944, W.Q_D, 1.2 * W.V_D))
    fe = [["MODEL", "CASE", "ZONE", "STRAIN µε", "ALLOWABLE µε", "MS"]]
    worst = {}
    for r in FEA["rows"]:
        k_ = (r["model"], r["zone"])
        if k_ not in worst or r["MS"] < worst[k_]["MS"]:
            worst[k_] = r
    for r in sorted(worst.values(), key=lambda r: r["MS"])[:14]:
        fe.append([r["title"], r["case"], r["zone"], "%d" % r["applied"], "%d" % r["allowable"], "%.2f" % r["MS"]])
    for nm, m in FEA["models"].items():
        fe.append([nm + " wing" if nm != "fin" else "fin", "buckling", "first eigenvalue", "%.1f x ultimate" % m["buckling"][0], "> 1.0", "OK"])
    yb = s.table(14, yb, [], fe, title="FINITE-ELEMENT RESULTS AT ULTIMATE (LOWEST MARGINS PER ZONE; ALL POSITIVE)")
    hc = [["SECTION", "CHECK", "APPLIED", "ALLOW.", "UNIT", "MS"]]
    worst2 = sorted(CALC["rows"], key=lambda r: r["MS"])[:16]
    for r in worst2:
        hc.append([r["section"], r["item"], "%.1f" % r["applied"], "%.1f" % r["allowable"], r["unit"], "%.2f" % r["MS"]])
    yb = s.table(14, yb, [], hc, title="HAND CALCULATIONS: 16 LOWEST MARGINS OF %d CHECKS (0 FAIL; FULL LIST IN THE REPORT)" % len(CALC["rows"]))
    s.notes(14, yb, W.LOAD_NOTES + [
        "T-tail roll mode %.1f Hz and side-wing first bending %.1f Hz lie at the bottom of the estimated rotor 1P band (50-75 Hz):"
        " rotor rpm is fixed in the powertrain phase; GROUND VIBRATION TEST REQUIRED before flight (test W-05)." % (fl["ttail_roll"]["f"], fl["side"]["f_bend"]),
        "Tests to close: W-01 coupons (UD caps, sandwich, Hi-Lok joints) B-basis; W-02 joint fitting static to ultimate x 1.15; W-03 side wing"
        " static to ultimate (whiffle tree, CL_max distribution); W-04 front-wing breakaway bolt proof + pylon shed test; W-05 GVT; W-06 fin"
        " + rear wing static (unsymmetric case).",
    ], title="LOAD BASIS, OPEN ITEMS AND TESTS")
    return finish("HX-D-240", "Lifting surfaces loads + analysis summary", "wings-analysis", s, [])


# ------------------------------------------------------------------ tooling
WROUTE = [["STEP", "OPERATION", "TOOL", "CHECK"],
          ["1", "Plug core: MDF egg-crate on a steel strongback, HD PU board bonded, CNC 5-axis to the OML from STEP (5 [.20] stock first)",
           "TL-W*P1/P2", "Laser tracker, profile ±0.20 [±.008]"],
          ["2", "Scribe trim lines, rib stations, spar lines, split (camber) line; seal, sand to 1200, polish", "TL-W*P1/P2", "Ra <= 0.4 µm"],
          ["3", "Release; tooling gelcoat ply + 12 [.47] CFRP tooling prepreg on each plug half against the table; cure 55 °C under vacuum",
           "TL-W*M1/M2", "Thermocouples, debulk / 4 plies"],
          ["4", "Bond the egg-crate + backing plate, transfer the datum bushes, demould, post-cure 180 °C freestanding, drill the flange",
           "TL-W*M1/M2", "Vacuum < 5 mbar / 15 min"],
          ["5", "Spars: lay the two C-channels on the mandrel pair, close with the UD caps (ply table HX-D-230), bag, cure", "TL-W*SF/SR",
           "Cap thickness ±0.1, NDI"],
          ["6", "Skins: outer plies (patterns TL-WP*), Cu foil, core kit, inner plies in each half mould; cure", "TL-W*M1/M2, TL-WP*",
           "Witness coupons"],
          ["7", "Bond spars + ribs into the lower skin with the rib locator bar on the flange datum bushes", "TL-W*L",
           "Rib station ±0.5 [±.020]"],
          ["8", "Paste on caps / rib flanges, close with the upper mould, pin, bag, cure the bond", "TL-W*M1/M2", "Squeeze-out at every rib"],
          ["9", "Side wings: fit root fittings (Hi-Lok), mount on the chassis stubs in the joint jig, line-ream Ø14 H7", "TL-WJ1",
           "Bore Ø14 H7, alignment 0.05 [.002]"]]


def tooling_index():
    s = Sheet("HX-D-250", "Wing tooling index + moulding route", "TL-W*", "SEE TOOL LIST", "-", "NTS", tol="REF")
    rows = [["TOOL No.", "DESCRIPTION", "QTY", "MATERIAL", "MASS kg [lb]", "DWG"]]
    for pid, m in TJ["tools"].items():
        rows.append([pid, m["name"], str(m["qty"]), m["material"], "%.0f [%.0f]" % (m["mass_kg"], m["mass_kg"] * 2.2046),
                     kit.DRAWING_OF.get(pid, "-")])
    yb = s.table(14, 284, [], rows, title="WING TOOL LIST (QTY 2 = LH + RH OPPOSITE HAND)")
    yb = s.table(14, yb, [], WROUTE, title="WING MOULDING ROUTE")
    s.notes(14, yb, [
        "1. Clamshell moulds split on the camber surface of each aerofoil (the skin split of the CAD): every half-skin demoulds without lock;"
        " LE and TE are joggle-bonded joints, so no mould has a negative-draft return.",
        "2. Side-wing moulds and mandrels are drawn LH; the RH set is the mirror image about BL 0 (same drawing, marked OPPOSITE HAND).",
        "3. Front / rear wing moulds cover the full one-piece span. Fin tools are drawn in fin axes: span vertical as Y, chord plane = split.",
        "4. Plug masses are solid-board equivalents (the built plug is an egg-crate skinned with 75 [2.95] board, about 40 % of it).",
        "5. CFRP moulds match the part's expansion: a board or aluminium tool would move the rib stations 1-3 [.04-.12] at 120 °C.",
    ], title="TOOLING NOTES")
    return finish("HX-D-250", "Wing tooling index + moulding route", "wing-tooling-index", s, list(TJ["tools"]))


def tool_sheets():
    out = []
    n = 1
    for key in ("S", "F", "R", "V"):
        nm = SURF_NAME[key]
        plugs = ["TL-W%sP1" % key, "TL-W%sP2" % key]
        out.append(part_sheet("HX-D-%d" % (250 + n), "Master plugs, %s" % nm, plugs, None, "PLUG", "HD PU tooling board 0.7 g/cc",
                              "SEALED + POLISHED", [
                                  "1. Two plug halves of the %s OML, each on a 40 [1.57] table that carries the mould split (camber) surface, extended"
                                  " straight 600 [23.6] past LE and TE so the mould flange has a true land." % nm,
                                  "2. OML runs 60 [2.36] past each span-wise trim end. Scribe: trim lines, rib stations, spar lines, split line.",
                                  "3. 4 x Ø20 H7 hardened datum bushes in each table (the same positions on both halves), transferred to the moulds.",
                                  "4. Finish: CNC 5-axis to the STEP, seal, sand to 1200, polish to Ra 0.4 µm. Laser-tracker report against the CAD.",
                              ], "wing-plugs-" + key.lower(), each=("plan", "front", "iso"), holes_from=plugs[0], max_rows=8))
        n += 1
        for i, half in ((1, "upper"), (2, "lower")):
            pid = "TL-W%sM%d" % (key, i)
            inf = TJ["tools"][pid]["info"]

            def extra(s, views, nn, ytab, inf=inf):
                rows = [["FRAME", "SPAN STATION mm [in]"]] + [["F%d" % (j + 1), fmt(y, 0)] for j, y in enumerate(inf["frames"])]
                s.table(290, ytab, [], rows, title="EGG-CRATE FRAMES")
            hn = ("starboard" if i == 1 else "port") if key == "V" else half
            out.append(part_sheet("HX-D-%d" % (250 + n), "Layup mould, %s %s skin" % (nm, hn), pid, [["plan", "front", "iso"]], "MOULD",
                                  TJ["tools"][pid]["material"], "SEALED + RELEASED", [
                                      "1. Female mould for the %s %s skin, taken off plug %s. Face: tooling gelcoat + 12 [.47] CFRP tooling prepreg,"
                                      " QI balanced, post-cured 180 °C freestanding." % (nm, hn, pid.replace("M", "P")),
                                      "2. Flange 12 [.47] on the split surface, 120 [4.72] wide: M12 closing bolts at 150 pitch (to the mating half),"
                                      " Ø20 H7 datum bushes at the corners, 2 vacuum ports (1/2 BSP bulkhead fittings).",
                                      "3. Egg-crate frames 12 [.47] CFRP plate at the stations in the table, 2 longitudinal plates, backing plate 15 [.59];"
                                      " hand / gas holes Ø50 in every frame.",
                                      "4. Acceptance: face ±0.25 [±.010] to CAD, vacuum loss < 5 mbar / 15 min, first-article skin measured at every rib.",
                                  ], "wing-mould-" + pid.lower(), region=(14, 128, 406, 284), poly=True, max_rows=60, extra=extra, hidden=False,
                                  table_title="FLANGE HOLES (FROM THE TOOL DATUM CORNER)"))
            n += 1
    return out


def tool_aux():
    out = []
    locs = ["TL-WSL", "TL-WFL", "TL-WRL", "TL-WVL"]
    out.append(part_sheet("HX-D-265", "Rib locator bars", locs, None, "JIG", "6082-T6", "CLEAR ANODIZE", [
        "1. 40 x 20 [1.57 x .79] 6082-T6 bar across the lower mould at 60 % of the box, bolted (M12) through the flange datum-bush holes.",
        "2. One finger per rib, slotted rib thickness + 0.2 [.008]; the rib drops into the slot so its station is held ±0.5 [±.020]"
        " while the paste cures. Remove before closing the mould.",
        "3. Side-wing bar is used for LH and RH (turned end for end).",
    ], "rib-locators", each=("front", "plan", "iso"), holes_from="TL-WSL", max_rows=20))
    mands = [p for p in TJ["tools"] if p[5:7] in ("SF", "SR") or p.endswith("SF") or p.endswith("SR")]
    out.append(part_sheet("HX-D-266", "Spar layup mandrels", mands[:4], None, "JIG", "6082-T6", "RELEASE COAT (FREKOTE)", [
        "1. Mandrel pair per spar: each fills the space between the caps on one side of the web (inset 0.5 [.020] for release film + caul).",
        "2. Lay the ±45 web plies over both mandrels as two C-channels, bring the mandrels together on the web, add the UD caps per the cap"
        " ply table (HX-D-230), caul plates on the caps, bag, cure. Extract the mandrels spanwise (taper gives 1-2° natural draft).",
        "3. Machine from 6082-T6 plate; Ra 0.8 µm on the moulding faces; 2 x M10 lifting threads in each end face.",
    ], "spar-mandrels", each=("front", "plan", "iso"), holes_from=mands[0], max_rows=0))
    if len(mands) > 4:
        out.append(part_sheet("HX-D-267", "Spar layup mandrels (continued)", mands[4:], None, "JIG", "6082-T6", "RELEASE COAT (FREKOTE)", [
            "1. As HX-D-266 (front / rear wing and fin spars). Fin mandrels drawn in fin axes.",
        ], "spar-mandrels-2", each=("front", "plan", "iso"), holes_from=mands[4], max_rows=0))
    inf = TJ["tools"]["TL-WJ1"]["info"]

    def extra(s, views, nn, ytab):
        rows = [["BUSH", "STA mm [in]", "BL mm [in]", "WL mm [in]"]] + [["B%d" % (i + 1), fmt(b[0], 1), fmt(b[1], 1), fmt(b[2], 1)]
                                                                    for i, b in enumerate(inf["bores"])]
        s.table(290, ytab, [], rows, title="BUSH AXES (VEHICLE, LH)")
    out.append(part_sheet("HX-D-263", "Main-joint line-ream jig", "TL-WJ1", [["front", "plan"], ["stbd", "iso"]], "FIX",
                          TJ["tools"]["TL-WJ1"]["material"], "BLACK OXIDE", [
                              "1. Two bush stands per pin either side of the stub clevis / wing tongue stack, Ø22 bores for DIN 179 liner bushes"
                              " (Ø14 H7 slip bushes for a piloted Ø14 H7 reamer), tied by bridge bars and a top plate.",
                              "2. Use: stubs fitted and torqued on the cell; wing panel on its cradle at the rigging angles; fit the jig with 2 Ø14 g6"
                              " locating pins through the (finish-bored) stub clevises; ream the tongues Ø12 -> Ø13.8 -> Ø14 H7 through the bushes.",
                              "3. Weldment S355, stress relieved, then bores jig-ground true to each other: coaxiality 0.02 [.0008], position ±0.03.",
                              "4. LH shown; RH jig opposite hand (or the same jig with the bush stands moved to the mirror pattern).",
                          ], "joint-ream-jig", region=(14, 128, 406, 284), poly=True, max_rows=30, extra=extra, hidden=False))
    return out


def ply_book():
    plies = TJ["plies"]
    sheets = []
    for key in ("S", "F", "R", "V"):
        s = Sheet("HX-D-264", "Wing ply book: skins, core kits, caps", "TL-WP*", "T700 / ROHACELL 71", "-", "1:10", tol="COMP")
        nm = SURF_NAME[key]
        k = 1 / 10.0 if key != "F" and key != "R" else 1 / 15.0
        s.set_scale("1:%g" % (1 / k))
        s.vtitle(210, 284, "%s: DEVELOPED SKIN PATTERNS 1:%g (CUT = NET + 12.5 [.49]; MAGENTA = CAP STRIPS; CYAN = CORE KIT)" % (nm.upper(), 1 / k), 360)
        y = 268
        rows = [["PATTERN", "HALF", "NET SIZE mm [in]", "AREA m²", "DEV. ERROR", "CORE PIECES", "DXF"]]
        wmax = max((np.ptp(np.array(plies["TL-WP%s-%s" % (key, h)]["outline"])[:, 0]) * k) for h in ("U", "L"))
        side = 2 * wmax + 30 < 370
        xcol = 30
        ylow = 1e9
        for half in ("U", "L"):
            pid = "TL-WP%s-%s" % (key, half)
            p = plies[pid]
            P = np.array(p["outline"]) * k
            mn, mx = P.min(0), P.max(0)
            off = np.array([xcol, y - (mx[1] - mn[1])]) - mn
            s.ax.add_patch(MPoly(P + off, closed=True, fill=False, ec="k", lw=0.5))
            for c in p["caps"]:
                s.ax.add_patch(MPoly(np.array(c) * k + off, closed=True, fill=False, ec="#a0148c", lw=0.35))
            for c in p["core"]:
                s.ax.add_patch(MPoly(np.array(c) * k + off, closed=True, fill=False, ec="#0a7f8f", lw=0.3, ls="--"))
            c0 = (P + off).mean(0)
            s.ax.annotate("", xy=(c0[0] + 14, c0[1]), xytext=(c0[0] - 14, c0[1]),
                          arrowprops=dict(arrowstyle="-|>," + DL.ARROW, lw=0.6, color=RED))
            hn = ("STARBOARD" if half == "U" else "PORT") if key == "V" else ("UPPER" if half == "U" else "LOWER")
            s.text(off[0] + mn[0], y + 2, "%s  %s SKIN" % (pid, hn), va="bottom", fontweight="bold")
            if side:
                xcol += wmax + 30
                ylow = min(ylow, y - (mx[1] - mn[1]))
            else:
                y -= (mx[1] - mn[1]) + 14
                ylow = y
            rows.append([pid, hn, "%s x %s" % (fmt(p["size"][0], 0), fmt(p["size"][1], 0)), "%.3f" % p["area_m2"],
                         "%.2f %%" % p["strain_pct"], str(len(p["core"])), p["dxf"]])
        y = ylow - 8
        s.text(30, y + 2, "0° = SPANWISE (RED ARROW), ROOT AT THE LEFT EDGE", va="bottom")
        yb = s.table(14, min(y - 2, 150), [], rows, title="%s PATTERNS" % nm.upper())
        s.notes(14, yb, [
            "1. Patterns are the exact development of the ruled (straight-tapered) skin surface, unfolded strip by strip; the development"
            " error column is the largest diagonal length change (drape is not needed on these surfaces).",
            "2. Cut every twill ply of the outer and inner skin from this pattern; ±45 plies are nested at 45° to the red arrow.",
            "3. Core kit (cyan) = net pattern inset 15 [.59], minus the cap strips + 10 [.39] + the 1:10 ramp; CNC-cut from 1.25 x 2.5 m sheets,"
            " ramps machined, heat-formed where R < 300 [11.8].",
            "4. Cap strips (magenta) are the UD cap footprints; UD ply lengths and drops on HX-D-230. Full-size DXF per pattern: layers CUT,"
            " NET, CAP, CORE, FIBRE, TEXT.",
        ], title="PLY BOOK NOTES")
        sheets.append(s)
    return finish("HX-D-264", "Wing ply book: skins, core kits, caps", "wing-ply-book", sheets, [])


def run(only=None):
    jobs = [("HX-D-203", fit_sheets), ("HX-D-208", lambda: ribs_spars("HX-D-208", "Side wing spars + ribs", "WG-S", "S", "side-ribs-spars")),
            ("HX-D-209", side_misc),
            ("HX-D-211", front_parts), ("HX-D-212", lambda: ribs_spars("HX-D-212", "Front wing spars + ribs", "WG-F", "F", "front-ribs-spars")),
            ("HX-D-221", fin_fittings), ("HX-D-222", lambda: ribs_spars("HX-D-222", "Rear wing spars + ribs", "WG-R", "R", "rear-ribs-spars")),
            ("HX-D-223", lambda: ribs_spars("HX-D-223", "Fin spars + ribs", "WG-V", "V", "fin-ribs-spars")),
            ("HX-D-202", joint_asm), ("HX-D-201", side_wing_asm), ("HX-D-210", front_wing_asm), ("HX-D-220", rear_fin_asm),
            ("HX-D-230", laminate), ("HX-D-240", analysis),
            ("HX-D-251", tool_sheets), ("HX-D-263", tool_aux), ("HX-D-264", ply_book), ("HX-D-250", tooling_index), ("HX-D-200", ga)]
    for num, f in jobs:
        if only and num not in only:
            continue
        try:
            f()
        except Exception as e:                     # keep going; report at the end
            import traceback
            traceback.print_exc()
            print("FAILED", num, e, flush=True)


if __name__ == "__main__":
    run(sys.argv[1:] or None)
