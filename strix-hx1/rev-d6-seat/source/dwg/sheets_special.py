"""Special sheets of the HX-1 rev D chassis set: general arrangement, cockpit / ergonomics, station sections and
laminate schedule, assembly (exploded view, item list, torques, sequence), structural load cases and tests."""
import json
import math
import os
import sys

import numpy as np

import common as C
import chassis_params as P
import hx1_params as B
import kit
from drawlib import BLUE, RED, W, Sheet, finish, fmt

ALL = [p for p in kit.META if p.startswith("ST-")]
STRUCT = ["ST-C01", "ST-C02", "ST-C03", "ST-C04", "ST-C05", "ST-C11", "ST-C12", "ST-C13", "ST-C14", "ST-C15", "ST-C16", "ST-C17",
          "ST-C19", "ST-C20", "ST-C18", "ST-C25", "ST-C26"]
CALCS = json.load(open(os.path.join(C.OUT, "calcs.json")))
FEA_P = os.path.join(C.OUT, "fea", "fea-results.json")


def _stations(vw, z_top, names=None):
    st = dict(P.X_BH)
    st["FR1"] = P.X_FR1
    for nm, x in sorted(st.items(), key=lambda t: -t[1]):
        a = vw.p((x, 0, z_top))
        vw.s.ax.plot([a[0], a[0]], [a[1] - 2, a[1] + 9], color=BLUE, lw=0.25, dashes=(6, 2), zorder=5)
        vw.s.ax.text(a[0], a[1] + 10, nm, color=BLUE, ha="left", va="center", rotation=90, rotation_mode="anchor", zorder=7,
                     fontweight="bold")


# ------------------------------------------------------------------ HX-D-001 general arrangement
def ga():
    s = Sheet("HX-D-001", "Chassis general arrangement", "ST-C01..ST-C81", "SEE ITEM LIST", "-", "1:20", tol="ASM")
    parts = [kit.solid(p) for p in ALL]
    k = 1 / 20.0
    lo = np.min([kit.bbox(p)[0] for p in ALL], axis=0)
    hi = np.max([kit.bbox(p)[1] for p in ALL], axis=0)
    c = (lo + hi) / 2
    vs = s.view(parts, (0, -1, 0), (0, 0, 1), (150, 226), k, hidden=False, origin3=tuple(c), poly=True, lw=0.22, cache="GA:side",
                title="SIDE VIEW (FROM STARBOARD, NOSE RIGHT)", title_dy=14)
    vp = s.view(parts, (0, 0, 1), (0, 1, 0), (150, 126), k, hidden=False, origin3=tuple(c), poly=True, lw=0.22, cache="GA:plan",
                title="PLAN VIEW", title_dy=12)
    vf = s.view(parts, (1, 0, 0), (0, 0, 1), (352, 226), k, hidden=False, origin3=tuple(c), poly=True, lw=0.22, cache="GA:front",
                title="FRONT VIEW (LOOKING AFT)", title_dy=14)
    _stations(vs, hi[2] + 30)
    vs.dim_h((lo[0], 0, lo[2]), (hi[0], 0, lo[2]), off=-6)
    vs.dim_v((lo[0], 0, lo[2]), (lo[0], 0, hi[2]), off=-6)
    vf.dim_h((0, lo[1], lo[2]), (0, hi[1], lo[2]), off=-6)
    # duct axes and tilt axis
    for d in ("FL", "RL"):
        x = B.DUCT_X[d]
        vs.cross((x, 0, B.tilt_z(d)), 6)
        vs.tag((x, 0, B.tilt_z(d)), "TA-F" if x > 0 else "TA-R", dx=0, dy=-9, color=RED)
    pp = P.pilot_points()
    vs.cross((pp["H"][0], 0, pp["H"][1]), 4)
    vs.tag((pp["H"][0], 0, pp["H"][1]), "H", dx=0, dy=-7, color=RED)
    items = ["ST-C01", "ST-C02", "ST-C21", "ST-C31", "ST-C61", "ST-C41-FL", "ST-C65", "ST-C73", "ST-C53"]
    for i, pid in enumerate(items, 1):
        m = kit.META[pid]
        cg = m["cg"]
        vs.balloon((cg[0], 0, cg[2]), i, dx=(-8 if i % 2 else 8), dy=12 + 3 * (i % 3), r=3.4, fs=3.8)
    st = dict(P.X_BH)
    st["FR1"] = P.X_FR1
    srow = [["REF", "WHAT", "STA mm [in]", "WL mm [in]"]]
    for nm, x in sorted(st.items(), key=lambda t: -t[1]):
        srow.append([nm, "bulkhead / frame (blue line, side view)", fmt(x, 0), "-"])
    for d in ("FL", "RL"):
        x = B.DUCT_X[d]
        srow.append(["TA-F" if x > 0 else "TA-R", ("front" if x > 0 else "rear") + " duct tilt axis", fmt(x, 0), fmt(B.tilt_z(d), 0)])
    srow.append(["H", "95th-pct pilot H-point", fmt(pp["H"][0], 0), fmt(pp["H"][1], 0)])
    rows = [["No.", "PART", "DESCRIPTION", "DWG"]] + [[str(i), p, kit.META[p]["name"], kit.DRAWING_OF.get(p, "")] for i, p in enumerate(items, 1)]
    yb = s.table(270, 150, [8, 18, 64, 16], rows, title="KEY ITEMS (FULL LIST: HX-D-090)")
    yb = s.table(270, yb, [], srow, title="STATIONS AND REFERENCE POINTS")
    ms = CALCS["mass"]
    s.notes(270, yb, [
        "Vehicle axes: X (STA) forward from the duct-centroid datum, Y (BL) to port, Z (WL) up from the ground line.",
        "Chassis CAD mass %.0f kg [%.0f lb]; take-off mass estimate %.0f kg [%.0f lb], CG STA %s, WL %s." % (
            ms["chassis_parts_kg"], ms["chassis_parts_kg"] * 2.2046, ms["revC_kg"], ms["revC_kg"] * 2.2046, fmt(ms["revC_cg_mm"][0], 0), fmt(ms["revC_cg_mm"][2], 0)),
        "Design gross weight for the structure: %.0f kg [%.0f lb]." % (P.DGW, P.DGW * 2.2046),
        "Equipment (powertrain, ducts, tank, avionics) not shown; rev D bays, mounts and interfaces per the ECO list in the report.",
    ], fs=3.4, lh=3.5, title="GENERAL NOTES")
    return finish("HX-D-001", "Chassis general arrangement", "general-arrangement", s, ALL)


# ------------------------------------------------------------------ HX-D-002 cockpit and ergonomics
def cockpit():
    s = Sheet("HX-D-002", "Cockpit layout + 95th-pct ergonomics", "ST-C01, ST-C21, ST-C24, ST-C53", "-", "-", "1:10", tol="REF")
    pids = ["ST-C01", "ST-C11", "ST-C12", "ST-C13", "ST-C14", "ST-C21", "ST-C24", "ST-C31", "ST-C32", "ST-C53", "ST-C54", "ST-C55",
            "ST-C56", "ST-C18", "ST-C61", "ST-C65", "ST-C51"]
    meshes = [kit.mesh(p) for p in pids]
    k = 0.1
    vw = s.section(meshes, (0, 0.0, 0), (0, -1, 0), (0, 0, 1), (205, 178), k, origin3=(1150, 0, 650),
                   nohatch=tuple(range(5, len(pids))), clip=(16, 100, 404, 272))
    vw.s.text(150, 282, "SECTION ON THE CENTRE LINE (BL 0), FROM STARBOARD, NOSE RIGHT  -  1:10", fs=6, ha="center", fontweight="bold")
    pp = P.pilot_points()
    P2 = lambda q: (q[0], 0, q[1])
    chain = ["head_top", "head_c", "shoulder", "H", "knee", "ankle", "toe"]
    vw.poly([P2(pp["head_c"]), P2(pp["shoulder"]), P2(pp["H"]), P2(pp["knee"]), P2(pp["ankle"]), P2(pp["heel"]), P2(pp["toe"])],
            color="#2a7a2a", lw=1.0)
    vw.circle(P2(pp["head_c"]), 2 * math.dist(pp["head_c"], pp["head_top"]), color="#2a7a2a", lw=0.8)
    for nm in ("H", "eye", "shoulder", "knee", "heel"):
        vw.cross(P2(pp[nm]), 2.0)
    vw.leader(P2(pp["H"]), "H-POINT STA %s WL %s" % (fmt(pp["H"][0], 0), fmt(pp["H"][1], 0)), dx=70, dy=-22)
    vw.leader(P2(pp["eye"]), "DESIGN EYE STA %s WL %s" % (fmt(pp["eye"][0], 0), fmt(pp["eye"][1], 0)), dx=45, dy=58)
    vw.leader(P2(pp["head_top"]), "HELMET TOP WL %s" % fmt(pp["head_top"][1], 0), dx=30, dy=40)
    # rollover line
    x0, x1 = P.HOOP_X - 150, P.X_CTB_F + 300
    vw.poly([(x0, 0, P.rollover_line_z(x0)), (x1, 0, P.rollover_line_z(x1))], color=RED, lw=0.5, dashes=(8, 3))
    xm = pp["head_top"][0]
    vw.dim_v((xm, 0, pp["head_top"][1]), (xm, 0, P.rollover_line_z(xm)), text="%s MIN" % fmt(P.rollover_line_z(xm) - pp["head_top"][1], 0), color=RED, off=-22)
    vw.leader((x1, 0, P.rollover_line_z(x1)), "ROLLOVER LINE: MAIN HOOP TOP\nTO FRONT ROLL STRUCTURE TOP", dx=-6, dy=20, color=RED)
    # vision line over the nose
    e = pp["eye"]
    ang = CALCS["cockpit"]["down_vision_over_nose_deg"]
    L = 1900
    vw.poly([(e[0], 0, e[1]), (e[0] + L * math.cos(math.radians(ang)), 0, e[1] - L * math.sin(math.radians(ang)))], color=BLUE, lw=0.4, dashes=(4, 2))
    vw.leader((e[0] + 1300, 0, e[1] - 1300 * math.tan(math.radians(ang))), "OVER-NOSE VISION %.1f° BELOW HORIZONTAL\n(CAMERA / HUD REQUIRED, SEE REPORT)" % ang,
              dx=4, dy=16, fs=3.6, color=BLUE)
    # seat back angle
    vw.leader(P2(pp["shoulder"]), "SEAT BACK %.0f° FROM VERTICAL" % P.SEAT_BACK_ANGLE, dx=55, dy=-8)
    # harness anchors
    for nm, (x, y, z) in P.HARNESS_ANCHORS.items():
        vw.cross((x, 0, z), 2.5)
        vw.tag((x, 0, z), nm.upper(), dx=0, dy=-4, fs=3.2, color=RED)
    vw.dim_h((pp["H"][0], 0, pp["H"][1]), (pp["heel"][0], 0, pp["H"][1]), off=-28)
    x0c, x1c = P.COCKPIT_X
    vw.dim_h((x0c, 0, 900), (x1c, 0, 900), off=30, text="COCKPIT OPENING " + fmt(x1c - x0c, 0))
    rows = [["ERGONOMIC POINT / CHECK", "VALUE mm [in]", "SOURCE"]]
    for nm in ("H", "eye", "head_top", "shoulder", "knee", "heel", "toe"):
        q = pp[nm]
        rows.append([nm.upper().replace("_", " "), "STA %s / WL %s" % (fmt(q[0], 0), fmt(q[1], 0)), "95th-pct male, ANSUR II [approx.]"])
    for r in CALCS["rows"]:
        if r["section"] == "Cockpit":
            rows.append([r["item"][:46], "%.0f vs %.0f  (MS %.2f)" % (r["applied"], r["allowable"], r["MS"]), r["status"]])
    rows.append(["Pilot design mass incl. kit", "%.0f kg [%.0f lb]" % (P.PILOT_DESIGN, P.PILOT_DESIGN * 2.2046), "113 kg + 12 kg kit"])
    s.table(258, 96, [64, 50, 34], rows, title="COCKPIT DATA", fs=3.3, rh=3.3)
    s.notes(14, 96, [
        "1. Pilot envelope: 95th-percentile male (sitting height 1000 [39.4], bideltoid 540 [21.3]); 5th-percentile female",
        "   reaches the pedals with the adjustable pedal box (ST-C55, 170 [6.7] travel) and seat inserts.",
        "2. Rollover line: no part of the helmet may cross the line from the main hoop top to the front roll structure top.",
        "3. Head restraint: FHR (HANS-type) device mandatory; seat headrest wings + 75 [2.95] of energy-absorbing foam (CONFOR).",
        "4. Egress: pilot out in < 7 s with the canopy jettisoned, harness single-point release (test T-12).",
        "5. Hatched parts are sectioned structure; grey parts are shown in section but not hatched (tubes, fittings, seat).",
    ], fs=3.4, lh=3.5)
    return finish("HX-D-002", "Cockpit layout + 95th-pct ergonomics", "cockpit", s, pids)


# ------------------------------------------------------------------ HX-D-003 station sections + laminate schedule
def sections():
    s = Sheet("HX-D-003", "Station sections + laminate schedule", "ST-C01, ST-C02", "CFRP / AL HC", "-", "1:20", tol="COMP")
    pids = ["ST-C01", "ST-C02", "ST-C64", "ST-C25", "ST-C26", "ST-C18", "ST-C41-FL", "ST-C41-FR", "ST-C41-RL", "ST-C41-RR", "ST-C03", "ST-C04"]
    meshes = [kit.mesh(p) for p in pids]
    stations = [(2250, "NOSE BOX"), (1969, "FRONT TILT AXIS"), (1100, "COCKPIT / KNEES"), (564, "COCKPIT / H-POINT"),
                (-400, "TANK BAY"), (-900, "TANK BAY AFT"), (-1500, "TAIL BOOM"), (-1969, "REAR TILT AXIS")]
    k = 1 / 20.0
    for i, (x, what) in enumerate(stations):
        cx = 62 + (i % 4) * 98
        cy = 226 if i < 4 else 130
        sec = meshes[0 if x > P.X_BH["BH3"] else 1].section(plane_origin=(x, 0, 0), plane_normal=(1, 0, 0))
        v = sec.vertices
        y0, y1, z0, z1 = v[:, 1].min(), v[:, 1].max(), v[:, 2].min(), v[:, 2].max()
        vw = s.section(meshes, (x, 0, 0), (1, 0, 0), (0, 0, 1), (cx, cy), k, origin3=(x, 0, (z0 + z1) / 2), nohatch=(6, 7, 8, 9))
        vw.dim_h((x, y0, z0), (x, y1, z0), off=-5)
        vw.dim_v((x, y1, z0), (x, y1, z1), off=6)
        s.vtitle(cx, cy - (z1 - z0) * k / 2 - 17, "SECTION STA %s %s" % (fmt(x, 0), what), 60)
    rows = [["ZONE", "OUTER SKIN", "CORE", "INNER SKIN", "TOTAL", "WHERE"]]
    where = {"cell_side": "cockpit / cell sides", "cell_floor": "cell floor", "cell_deck": "cell deck / top",
             "rear_side": "rear structure sides", "rear_floor": "rear floor", "rear_deck": "rear deck, hatches",
             "hardpoint": "knuckle zones STA ±%.0f-%.0f, solid" % (P.X_BH["BH2R"] - 20, P.X_BH["BH2F"] + 20), "cell_nose": "nose box BH1-BH2F (crash)",
             "cell_sill": "cockpit rim band WL > 620 (47.6 thick, inward)", "cell_seat_floor": "floor under the seat STA 250-1000",
             "cell_side_zylon": "cockpit sides + bonded Zylon panel", "CTB_cap": "box lower caps (x2 = 8 mm)",
             "cell_front_corner": "cell sides STA 1300-1830 > WL 520", "rear_boom_root": "boom root STA -1250..-1600",
             "rear_joint": "rear STA -300..BH3 (joint band)", "rear_brace_foot": "deck round the brace feet r 250"}
    for kx, (a, c_, b) in P.LAMINATE.items():
        if kx.startswith("BH") or kx == "FR1":
            continue
        rows.append([kx, fmt(a, 1), fmt(c_, 1), fmt(b, 1), fmt(a + c_ + b, 1), where.get(kx, "")])
    yb = s.table(14, 88, [26, 22, 22, 22, 22, 62], rows, title="LAMINATE SCHEDULE - SHELLS (mm [in])", fs=3.3, rh=3.3)
    s.notes(14, yb, [
        "Skins: T700S/epoxy UD + 2x2 twill prepreg, quasi-isotropic, ply 0.2 [.008] (UD) / 0.25 [.010] (fabric).",
        "  Outer skin starts and ends with a twill ply (impact surface); 0° = vehicle X axis.",
        "Core: 5052 Al honeycomb 3/16 in cell; 4.5 pcf in the cell, 3.1 pcf in the rear; 8.1 pcf under inserts.",
        "Overall wall: 28 [1.102] cell, 22.8 [.898] rear. Local build-ups keep the overall thickness (core reduced),",
        "  except the cockpit rim band: 47.6 [1.874], thickened inward (OML unchanged).",
        "Ply drop-offs 1:20, max 2 plies per step. Core splice: foaming adhesive. Film adhesive both faces.",
        "Cure: autoclave 120 °C [248 °F], 3 bar [44 psi] (core-limited), vacuum bag; cell cured upper and lower halves,",
        "  then joined at WL 760 [29.92] with a 60 [2.36] scarf + 2 cover plies, second cure.",
        "Zylon panels (ST-C64) bonded after cure with paste adhesive, 0.3 [.012] bondline, full-area.",
        "Coupons per batch: ILSS, open-hole compression, flatwise tension, insert pull-out (test plan T-01..T-03).",
    ], fs=3.3, lh=3.4, title="LAMINATE NOTES")
    return finish("HX-D-003", "Station sections + laminate schedule", "sections-laminate", s, pids)


# ------------------------------------------------------------------ HX-D-090 assembly
TORQUE_ROWS = [["JOINT", "FASTENER", "TORQUE N·m [lbf·in]", "LOCKING"],
               ["Crash nose flange to BH1", "8 x M10 A286 + nut plates", "45 [398]", "self-locking nut plates"],
               ["Hoop feet to BH3 + doubler", "12 x M10 Ti 12.9-eq. (A286)", "45 [398]", "self-locking nut + witness mark"],
               ["Brace feet to deck inserts", "12 x M10 A286", "45 [398]", "Loctite 243 + witness"],
               ["Knuckle pads to box webs", "6/4 x M10 per flange A286", "45 [398]", "self-locking"],
               ["Knuckle flange to pad", "8 x M12 A286 per duct", "75 [664]", "self-locking, torque-stripe"],
               ["Harness anchors", "6 x M12 + 1/2-20 eye bolts", "75 [664] / 54 [478]", "castellated nut + cotter pin"],
               ["Tank boss mounts", "8 x M10 A286", "45 [398]", "self-locking"],
               ["Structural hatches", "M6 CSK A286 at 60 pitch", "10 [89]", "nut plates, count check"],
               ["Box caps to web angles", "M6 A286", "10 [89]", "nut plates"],
               ["Seat to EA pads / floor", "4 x M8", "22 [195]", "self-locking"],
               ["Pedal box to floor", "4 x M8", "22 [195]", "self-locking"],
               ["Gear pick-ups", "M12 cross bolts", "75 [664]", "castellated nut + cotter pin"]]

SEQUENCE = [
    "1. Cure the lower and upper cell halves and the rear structure; NDI; trim openings (HX-D-010/011).",
    "2. Bond BH1, BH2F, BH2R, BH3 into the lower cell half in the bonding jig (stations ±0.5 [.020]); cure.",
    "3. Bond the front box cap ST-C25, floor beam ST-C18, Zylon panels ST-C64; fit the knuckle pads ST-C41 (bond + bolt).",
    "4. Close the cell with the upper half (scarf joint WL 760), second cure. Drill + pot all cell inserts.",
    "5. Bond FR1, BH4, FR5F, FR5R, BH6 and cap ST-C26 into the rear structure; join it to the cell at BH3.",
    "6. Fit the crash nose ST-C61/61F, side impact tubes ST-C62/63, EA plank ST-C65, sidepod fairings ST-C35.",
    "7. Fit hoop feet + doublers, main hoop, braces, front arch; torque; penetrant-check welds; HOOP PROOF TEST T-05.",
    "8. Fit seat pads, seat, harness anchors (proof test T-10), pedal box; canopy hinges, latches, canopy.",
    "9. Fit the tank mounts, strap, battery box, gear pick-ups; then the rev B equipment per its assembly set.",
    "10. Weigh, find the CG, record against the serials. Torque-stripe every structural fastener.",
]


def assembly():
    s = Sheet("HX-D-090", "Chassis assembly, torques + sequence", "ALL ST-C", "SEE ITEM LIST", "-", "1:25", tol="ASM")
    # exploded isometric: groups pushed out along their own direction from the cell centre
    groups = {"ST-C21": (0, 0, 380), "ST-C22": (0, 0, 380), "ST-C23": (0, 0, 250), "ST-C23B": (0, 0, 250), "ST-C24": (0, 0, 300),
              "ST-C31": (0, 0, 700), "ST-C32": (0, 0, 620), "ST-C33": (0, 0, 620), "ST-C34": (0, 0, 560), "ST-C35": (0, 0, 520),
              "ST-C61": (500, 0, 0), "ST-C61F": (380, 0, 0), "ST-C62": (0, 0, -0), "ST-C63": (0, 0, 0), "ST-C65": (0, 0, -380),
              "ST-C02": (-500, 0, 0), "ST-C03": (-500, 0, 300), "ST-C04": (-500, 0, 380), "ST-C05": (0, 0, 300),
              "ST-C53": (0, 0, 250), "ST-C54": (0, 0, 150), "ST-C55": (0, 0, 200), "ST-C56": (0, 0, 200)}
    from build123d import Pos
    show = [p for p in ALL if not p.endswith("D")]
    sols = [Pos(*groups.get(p, (0, 0, 0))) * kit.solid(p) if p in groups else kit.solid(p) for p in show]
    for p in ("ST-C02", "ST-C03", "ST-C04"):
        pass
    for i, p in enumerate(show):
        if p in ("ST-C15", "ST-C16", "ST-C17", "ST-C19", "ST-C20", "ST-C26", "ST-C71B", "ST-C72", "ST-C73", "ST-C41-RL", "ST-C41-RR"):
            sols[i] = Pos(-500, 0, 0) * kit.solid(p)
    k = 1 / 20.0
    vw = s.view(sols, (1, -1, 0.7), (0, 0, 1), (212, 178), k, hidden=False, origin3=(0, 0, 600), poly=True, lw=0.2, cache="ASM:exploded20",
                title=None)
    s.vtitle(W / 2, 286, "EXPLODED ISOMETRIC (GROUPS MOVED APART ALONG THEIR FITTING DIRECTION)  -  1:20", 300)
    C0 = np.array([212.0, 178.0])
    anchors = []
    for i, p in enumerate(show, 1):
        off = np.array(groups.get(p, (0, 0, 0)), float)
        if p in ("ST-C15", "ST-C16", "ST-C17", "ST-C19", "ST-C20", "ST-C26", "ST-C71B", "ST-C72", "ST-C73", "ST-C41-RL", "ST-C41-RR"):
            off = np.array((-500, 0, 0.0))
        cg = np.array(kit.META[p]["cg"]) + off
        q = vw.p(tuple(cg))
        anchors.append((math.atan2((q - C0)[1] / 92.0, (q - C0)[0] / 180.0), i, q))
    anchors.sort()
    n = len(anchors)
    best = None
    for k in range(72):                       # rotate the evenly spaced ring to the least total leader length
        o = 2 * math.pi * k / 72
        tg = [C0 + np.array([182.0 * math.cos(anchors[j][0] * 0 + o + 2 * math.pi * j / n), 94.0 * math.sin(o + 2 * math.pi * j / n)]) for j in range(n)]
        L = sum(np.linalg.norm(tg[j] - anchors[j][2]) for j in range(n))
        if best is None or L < best[0]:
            best = (L, tg)
    for (ang, i, q), t in zip(anchors, best[1]):
        s.balloon_at(t, q, i)
    s.set_scale("1:20")
    rows = kit.item_rows(show)
    from drawlib import FLOW_BOTTOM
    yb = s.table(14, FLOW_BOTTOM, [], rows, title="ITEM LIST (BALLOON No. = ITEM)")
    yb = s.table(14, yb, [], TORQUE_ROWS, title="STRUCTURAL FASTENER TORQUES (LUBRICATED THREADS, ±10 %)")
    s.notes(14, yb, SEQUENCE + [
        "Bonding: surfaces peel-plied, abraded, solvent-wiped; paste adhesive EA 9394 or equivalent, 0.5 [.020] bondline,",
        "  glass beads 0.3 [.012] for bondline control; cure 66 °C [150 °F] 1 h. Lap shear witness coupons each batch.",
        "Inserts: potted, EC-3524 / EA 9396 class compound; 24 h cure before torque. Pull-out witness per batch.",
    ], title="ASSEMBLY SEQUENCE")
    return finish("HX-D-090", "Chassis assembly, torques + sequence", "assembly", s, show)


# ------------------------------------------------------------------ HX-D-091 load cases + tests
def loads():
    s = Sheet("HX-D-091", "Structural load cases + test requirements", "ALL ST-C", "-", "-", "NTS", tol="REF")
    rows = [["CASE", "DESCRIPTION", "UMAX mm [in]", "MIN MS", "RESULT"]]
    if os.path.exists(FEA_P):
        fe = json.load(open(FEA_P))
        for c in fe["cases"]:
            w = min(min(z["MS_t"], z["MS_c"]) for z in c["zones"])
            rows.append([c["id"], c["title"], fmt(c["umax_mm"], 1), "%.2f" % w, "OK" if w >= 0 else "SEE REPORT"])
        d = fe["derived"]
        rows.append(["DERIVED", "Torsional stiffness between the duct boxes %.1f kN·m/deg; side squeeze closure %s; hoop foot disp %s" % (
            d["torsional_stiffness_kNm_per_deg"], fmt(d["side_squeeze_closure_mm"], 1), fmt(max(d["hoop_foot_disp_mm"]), 1)), "", "", ""])
    yb = s.table(14, 284, [16, 186, 26, 16, 22], rows, title="FINITE-ELEMENT LOAD CASES (SHELL MODEL, ULTIMATE, DESIGN GROSS %.0f kg)" % P.DGW, fs=3.3, rh=3.4)
    cr = [["SECTION", "CHECK", "APPLIED", "ALLOW.", "UNIT", "MS", "STATUS"]]
    for r in CALCS["rows"]:
        cr.append([r["section"], r["item"], "%.1f" % r["applied"], "%.1f" % r["allowable"], r["unit"], "%.2f" % r["MS"], r["status"]])
    y2 = s.table(14, yb, [24, 128, 15, 15, 12, 10, 12], cr, title="HAND CALCULATIONS (STRUCTURAL REPORT, SECTION 6)")
    tests = [["TEST", "ARTICLE", "REQUIREMENT"],
             ["T-01..03", "Coupons", "ILSS, OHC, flatwise tension, insert pull-out per batch (B-basis)"],
             ["T-04", "Bulkhead panels", "Insert shear-out of hoop / harness / nose inserts to 1.5 x limit"],
             ["T-05", "Cell + main hoop", "Hoop vector 100 %: <= 25 [.98] along axis, no failure"],
             ["T-06", "Cell", "Side push 100 kN [22.5 klbf] each side: <= 15 [.59], no failure"],
             ["T-07", "Cell", "Floor push 75 kN [16.9 klbf] under the seat, no failure"],
             ["T-08", "Crash nose", "Sled / drop 12.8 m/s [42 ft/s]; nose push-off 92 kN x mass ratio 30 s"],
             ["T-09", "Gear + cell", "Drop test 2.0 m/s [6.6 ft/s] at DGW"],
             ["T-10", "Harness anchors", "Proof 1.33 x 27.561 loads, each anchor, no yield"],
             ["T-11", "Canopy", "Pressure, bird 1 kg at 60 m/s [assumed], debris; jettison function"],
             ["T-12", "Cockpit", "Egress < 7 s, 95th and 5th pct pilots, canopy jettisoned"],
             ["T-13", "Seat system", "27.562 sled tests with 95th-pct ATD (down + forward)"],
             ["T-14", "Ducts", "Rotor-burst containment / fragment test (AC 20-128A approach)"]]
    s.table(14, y2, [16, 26, 98], tests, title="STRUCTURAL TEST PLAN (DETAIL IN THE REPORT)", fs=3.0, rh=3.1)
    return finish("HX-D-091", "Structural load cases + test requirements", "loads-tests", s, ALL)


# ------------------------------------------------------------------ HX-D-000 cover + index
def cover():
    import glob
    s = Sheet("HX-D-000", "Drawing set cover + index", "-", "-", "-", "NTS", tol="REF")
    idx = sorted(glob.glob(os.path.join(C.INDEX_DIR, "HX-D-*.json")))
    rows = [["DRAWING", "TITLE", "PAGES", "PARTS"]]
    for f in idx:
        d = json.load(open(f))
        if d["number"] == "HX-D-000":
            continue
        pts = ", ".join(d["parts"][:6]) + (" ..." if len(d["parts"]) > 6 else "")
        rows.append([d["number"], d["title"], str(d["pages"]), pts])
    s.text(14, 281, "STRIX HX-1 REV D  -  CREW-RATED RACING CHASSIS", fs=14, fontweight="bold", va="top")
    s.text(14, 270, "Survival cell, roll structures, canopy, crash structures, hard points and mounts. Engineering release for prototype build and test.", fs=6)
    qv = os.path.join(C.OUT, "quickview.png")
    if os.path.exists(qv):
        s.image(qv, 230, 150, 176, 115)
    s.table(14, 262, [22, 82, 12, 90], rows, title="DRAWING INDEX", fs=3.4, rh=3.6)
    import branding as BR
    s.notes(230, 140, [
        "All dimensions mm [inch]. Third-angle projection. Vehicle axes: STA (X) forward, BL (Y) port, WL (Z) up.",
        "3D models (STEP, mm) are the master for every part; the drawings carry the tolerances, materials,",
        "processes, hole callouts, torques and inspection. DXF cut files (mm and inch) for every flat part.",
        "Structural basis: 14 CFR 27.561/27.562 (emergency landing, used as SC-VTOL reference), FAA SC-VTOL",
        "flight loads, FIA F1 survival-cell / roll-structure test practice scaled to the vehicle mass.",
        "This chassis carries a person: no part is released for flight until the structural test plan",
        "(HX-D-091 and the report) is complete and signed off.",
        BR.COVER_NOTE[:110],
        BR.COVER_NOTE[110:220],
    ], fs=3.4, lh=3.6, title="NOTES")
    return finish("HX-D-000", "Drawing set cover + index", "cover-index", s, [])


if __name__ == "__main__":
    want = sys.argv[1:] or ["ga", "cockpit", "sections", "assembly", "loads"]
    for w in want:
        globals()[w]()
