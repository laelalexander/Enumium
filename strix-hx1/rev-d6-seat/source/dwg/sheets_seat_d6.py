"""Rev D.6 (ECO-D24) drawing sheets: RECARO seat installation on the stroking EA cradle, fit check + harness geometry,
detail parts ST-C57/C58/C59/C60/C54B, RECARO interface + first-article check, raised hoop / hump / moved floor beam,
seat load sheet, installation + test procedure, and the seat tooling TL-S1..S4. Run with HX_REV=D6 HX_OUT=<work>/out_d6."""
import json
import math
import os
import sys

import numpy as np

import common as C  # noqa (adds the work dir to sys.path)
import chassis_params as P
import kit
from drawlib import BLUE, RED, Sheet, finish, fmt
from sheets_parts import part_sheet

sys.path.insert(0, os.path.join(C.WORK, "seat_d6"))
import recaro as R           # noqa: E402
import revd_shape as SH      # noqa: E402

SC = json.load(open(os.path.join(C.OUT, "seat_calcs.json")))
FC = json.load(open(os.path.join(C.OUT, "fitcheck_d6.json")))
TORQ = ("Torque: M8 seat-to-bracket bolts 25 N·m [221 lbf·in] (RECARO value, verify on the seat label), M8 A286 22 N·m [195 lbf·in], "
        "7/16-20 UNF harness eye bolts 30 N·m [266 lbf·in], M6 10 N·m [89 lbf·in]; all with wet primer, lock wire or Nord-Lock.")
ECO = "ECO-D24 (rev D.6): RECARO FIA seat replaces the moulded seat ST-C53."
C.REVNOTES.update({n: ECO for n in ("HX-D-600", "HX-D-601", "HX-D-607", "HX-D-608")})
SEAT_PIDS = ["ST-C53R", "ST-C57-1", "ST-C57-2", "ST-C57-3", "ST-C58", "ST-C59", "ST-C60", "ST-C54B", "ST-C51"]
CTX = ["ST-C01", "ST-C14", "ST-C21", "ST-C31", "ST-C32", "ST-C18", "ST-C65", "ST-C55", "ST-C56"]


def P2(q):
    return (q[0], 0.0, q[1])


def seat_line(vw, dz=0.0, **kw):
    sil = R.place(R.SIL, (P.H_POINT[0], P.H_POINT[2] - dz), P.SEAT_TILT)
    vw.poly([(x, 0, z) for x, z in sil], closed=True, **kw)


# ------------------------------------------------------------------ HX-D-600 seat installation GA
def ga():
    num, title = "HX-D-600", "RECARO seat installation on the stroking EA cradle"
    s = Sheet(num, title, ", ".join(SEAT_PIDS), "SEE ITEM LIST", "SEE NOTES", "1:5", tol="ASM")
    pids = SEAT_PIDS + CTX
    meshes = [kit.mesh(p) for p in pids]
    k = 0.2
    # centre-line section (BL 0) looking from starboard (nose right)
    vw = s.section(meshes, (0, 0.0, 0), (0, -1, 0), (0, 0, 1), (118, 164), k, origin3=(430, 0, 590),
                   nohatch=(0,) + tuple(range(len(SEAT_PIDS), len(pids))), clip=(14, 68, 228, 258))
    s.text(121, 269, "SECTION ON BL 0, FROM STARBOARD (NOSE RIGHT)  1:5", fs=4.0, ha="center", fontweight="bold")
    pp = P.pilot_points()
    vw.cross(P2(pp["H"]), 2.5)
    vw.leader(P2(pp["H"]), "H-POINT (AT REST)\nSTA %s\nWL %s" % (fmt(pp["H"][0], 0), fmt(pp["H"][1], 0)), dx=-25, dy=70)
    seat_line(vw, dz=P.SEAT_EA_STROKE, color=RED, lw=0.4, dashes=(5, 2.5))
    vw.leader(R.place([(300, -60)], (P.H_POINT[0], P.H_POINT[2] - P.SEAT_EA_STROKE), P.SEAT_TILT)[0].tolist()[:1] + [0.0] +
              [R.place([(300, -60)], (P.H_POINT[0], P.H_POINT[2] - P.SEAT_EA_STROKE), P.SEAT_TILT)[0][1]],
              "SEAT AT END OF\n%s STROKE" % fmt(P.SEAT_EA_STROKE, 0), dx=-25, dy=55, color=RED)
    x0 = P.X_BH["BH3"] + P.BH_T["BH3"] / 2
    vw.dim_h((x0, 0, 160), (P.H_POINT[0], 0, 160), off=-3)
    zf = P.zb(P.H_POINT[0]) + P.WALL_CELL
    vw.dim_v((P.H_POINT[0], 0, zf), (P.H_POINT[0], 0, P.H_POINT[2]), off=30)
    ang = P.SEAT_BACK_ANGLE
    vw.leader(P2(pp["shoulder"]), "TORSO LINE %.1f° FROM VERTICAL\nSEAT BASE TILTED %.1f° (REAR DOWN)" % (ang, P.SEAT_TILT), dx=40, dy=40)
    # section through the cradle at the rear post (front view, looking aft)
    xs = P.POST_X[0]
    vw2 = s.section(meshes, (xs, 0, 0), (1, 0, 0), (0, 0, 1), (318, 214), k, origin3=(xs, 0, 400),
                    nohatch=(0,) + tuple(range(len(SEAT_PIDS), len(pids))), clip=(232, 150, 406, 256))
    s.text(319, 263, "SECTION A-A AT STA %s (REAR POSTS), LOOKING AFT  1:5" % fmt(xs, 0), fs=4.0, ha="center", fontweight="bold")
    yb = P.CRADLE_Y
    z0 = P.zb(xs) + P.WALL_CELL
    vw2.dim_h((xs, -yb, z0 - 20), (xs, yb, z0 - 20), off=-10, text="POSTS " + fmt(2 * yb, 0))
    vw2.dim_h((xs, -P.SEAT_MOUNT_FACE_Y, 420), (xs, P.SEAT_MOUNT_FACE_Y, 420), off=10, text="SEAT MOUNT FACES " + fmt(2 * P.SEAT_MOUNT_FACE_Y, 1))
    vw.cutline((xs, 0, 170), (xs, 0, 1020), "A", arrow=(-1, 0))
    # balloons on the BL 0 section
    marks = {"ST-C53R": (650, 0, 470), "ST-C57-3": (P.HARNESS_ANCHORS["crotch"][0] - 22, 0, P.HARNESS_ANCHORS["crotch"][2]),
             "ST-C51": (P.HARNESS_ANCHORS["shoulder"][0] + 15, 0, P.HARNESS_ANCHORS["shoulder"][2]), "ST-C14": (P.X_BH["BH3"], 0, 500),
             "ST-C21": (P.HOOP_X, 0, 1040), "ST-C18": (P.X_FLOOR_BEAM, 0, zf + 60)}
    items = kit.item_rows(SEAT_PIDS + ["ST-C14", "ST-C21", "ST-C18"])
    for i, pid in enumerate(SEAT_PIDS + ["ST-C14", "ST-C21", "ST-C18"], 1):
        if pid in marks:
            vw.balloon(marks[pid], i, dx=(18 if i % 2 else -18) if pid != "ST-C18" else 14, dy=14 if pid != "ST-C18" else -16)
    side = {"ST-C57-1": (P.H_POINT[0] - 100, P.SEAT_MOUNT_FACE_Y + 3, 290), "ST-C57-2": (xs, P.CRADLE_Y + 20, 270),
            "ST-C58": (xs, P.CRADLE_Y, 230), "ST-C59": (xs, P.CRADLE_Y + 70, 300), "ST-C60": (xs, P.CRADLE_Y + 30, z0 + 4),
            "ST-C54B": (xs, P.CRADLE_Y - 30, 200)}
    for i, pid in enumerate(SEAT_PIDS, 1):
        if pid in side:
            q = side[pid]
            vw2.balloon((xs, q[1], q[2]), i, dx=14 if q[1] > 0 else -14, dy=10 + 3 * (i % 3))
    s.table(236, 146, [12, 76, 10, 62, 12, 30], items, title="ITEM LIST", fs=3.5, rh=3.7)
    s.notes(236, 127, [
        "1. ECO-D24: bought RECARO FIA full bucket (RS-G type, FIA 8855-1999) replaces the moulded CFRP seat ST-C53 and the",
        "   EA pads ST-C54. The seat bolts with 4 x M8 through its own side mounts to the FIA side brackets ST-C57-1 (7075, 6 [.236]).",
        "2. The brackets bolt to the cradle side beams ST-C57-2. Each beam slides on two Ti guide posts ST-C58 in PTFE-lined",
        "   bushes and sits on two annular honeycomb crush cartridges ST-C54B. Vertical crash: the cradle strokes %s." % fmt(P.SEAT_EA_STROKE, 0),
        "   Cartridge crush force %.1f kN total (%.1f g on the 50th pct, %.1f g on the 95th pct): lumbar limit 6.67 kN." % (
            SC["ea"]["F_total_kN"], SC["ea"]["plateau_g_50"], SC["ea"]["plateau_g_95"]),
        "3. Lap and crotch anchors ride on the cradle (they stroke with the pilot); shoulder anchors ST-C51 stay on BH3 at WL %s." % fmt(P.HARNESS_ANCHORS["shoulder"][2], 0),
        "4. The post top brackets ST-C59 carry fore-aft and side loads to the cockpit wall; the top clamp collar + Ø6 pin is the",
        "   cradle up-stop: harness up-loads go post -> base ST-C60 -> floor inserts in tension.",
        "5. Seat at rest: 75 [2.95] clear under the shell and under the cradle over the whole stroke (fit check HX-D-601).",
        "6. " + TORQ,
        "7. Installation sequence, tests and the first-article check of the delivered seat: HX-D-607 / HX-D-690.",
    ], fs=3.5)
    return finish(num, title, "seat-installation", s, SEAT_PIDS)


# ------------------------------------------------------------------ HX-D-601 fit check + harness geometry
def fitcheck():
    num, title = "HX-D-601", "Seat fit check, pilot envelope + harness geometry"
    s = Sheet(num, title, "ST-C53R, ST-C51, ST-C57", "-", "-", "1:10", tol="REF")
    pids = ["ST-C01", "ST-C02", "ST-C14", "ST-C21", "ST-C22", "ST-C24", "ST-C31", "ST-C32", "ST-C18", "ST-C65", "ST-C55", "ST-C56"] + SEAT_PIDS
    meshes = [kit.mesh(p) for p in pids]
    k = 0.1
    vw = s.section(meshes, (0, 0.0, 0), (0, -1, 0), (0, 0, 1), (196, 205), k, origin3=(800, 0, 675),
                   nohatch=tuple(range(8, len(pids))), clip=(14, 146, 404, 266))
    s.text(110, 271, "SECTION ON BL 0, FROM STARBOARD (NOSE RIGHT)  1:10", fs=4.2, ha="center", fontweight="bold")
    pp = P.pilot_points()
    vw.poly([P2(pp["head_c"]), P2(pp["shoulder"]), P2(pp["H"]), P2(pp["knee"]), P2(pp["ankle"]), P2(pp["heel"]), P2(pp["toe"])],
            color="#2a7a2a", lw=1.0)
    vw.circle(P2(pp["head_c"]), 2 * P.HELMET_R, color="#2a7a2a", lw=0.8)
    for nm in ("H", "eye", "shoulder", "knee", "heel"):
        vw.cross(P2(pp[nm]), 2.0)
    x0, x1 = P.HOOP_X - 150, P.X_CTB_F + 300
    vw.poly([(x0, 0, P.rollover_line_z(x0)), (x1, 0, P.rollover_line_z(x1))], color=RED, lw=0.5, dashes=(8, 3))
    xm = pp["head_top"][0]
    vw.poly([(xm, 0, pp["head_top"][1]), (xm, 0, P.rollover_line_z(xm))], color=RED, lw=0.6)
    vw.leader((xm, 0, pp["head_top"][1]), "HELMET %s BELOW THE\nROLL-OVER LINE (MIN 70 [2.76])" % fmt(P.rollover_line_z(xm) - pp["head_top"][1], 0),
              dx=-30, dy=6, color=RED)
    vw.leader((x1 - 200, 0, P.rollover_line_z(x1 - 200)), "ROLL-OVER LINE: MAIN HOOP TOP WL %s\nTO FRONT ROLL STRUCTURE TOP" % fmt(P.HOOP_TOP_Z, 0),
              dx=-8, dy=18, color=RED)
    e = pp["eye"]
    ang = FC["vision"]["over_nose_deg"]
    L = 2600
    vw.poly([(e[0], 0, e[1]), (e[0] + L, 0, e[1] - L * math.tan(math.radians(ang)))], color=BLUE, lw=0.4, dashes=(4, 2))
    vw.leader((e[0] + 1800, 0, e[1] - 1800 * math.tan(math.radians(ang))), "OVER-NOSE VISION %.1f° BELOW HORIZONTAL (REV D: -1.0°)" % ang,
              dx=-30, dy=14, color=BLUE)
    seat_line(vw, dz=P.SEAT_EA_STROKE, color=RED, lw=0.35, dashes=(5, 2.5))
    # harness straps
    slot = SC["harness"]["slot"]
    sh = P.HARNESS_ANCHORS["shoulder"]
    vw.poly([(slot[0], 0, slot[1]), (sh[0] + 25, 0, sh[2])], color="#7a3a00", lw=1.2)
    vw.leader((slot[0], 0, slot[1]), "SHOULDER STRAPS %.1f°\nBELOW HORIZONTAL\n(FIA 0..45°, 10° REC.)" % SC["harness"]["shoulder_angle"],
              dx=-12, dy=-28, color="#7a3a00")
    lp = P.HARNESS_ANCHORS["lap"]
    vw.poly([(lp[0], 0, lp[2]), P2(pp["H"])], color="#7a3a00", lw=1.2)
    vw.leader((lp[0], 0, lp[2]), "LAP STRAP %.0f° (45..80°)\nANCHOR ON THE CRADLE" % SC["harness"]["lap_angle"], dx=-22, dy=-17, color="#7a3a00")
    cr = P.HARNESS_ANCHORS["crotch"]
    vw.leader((cr[0], 0, cr[2]), "CROTCH ANCHORS ON THE\nCRADLE CROSS TUBE", dx=30, dy=-12, color="#7a3a00")
    hz = FC["helmet"]["clearance_to_parts_mm"]
    rows = [["CHECK (95TH-PCT PILOT, 125 kg WITH KIT)", "RESULT mm [in]", "REQUIRED"],
            ["Helmet under the roll-over line", fmt(FC["helmet"]["rollover_clearance_mm"], 0), ">= 70 [2.76]"],
            ["Helmet to canopy transparency ST-C31", fmt(hz["ST-C31"], 0), ">= 50 [1.97]"],
            ["Helmet to tub / hump inner skin ST-C01", fmt(hz["ST-C01"], 0), ">= 50 [1.97]"],
            ["Helmet to BH3 / main hoop", "%s / %s" % (fmt(hz["ST-C14"], 0), fmt(hz["ST-C21"], 0)), ">= 50 [1.97]"],
            ["Helmet to RECARO headrest pad", fmt(hz["ST-C53R"], 0), "10 [.39] SET, HANS"],
            ["Clear under seat + cradle at rest", fmt(FC["min_gap_under_moving_mm"], 0), ">= 75 [2.95] STROKE"],
            ["Stroke sweep 0..75 in 5 mm steps", "NO CONTACT" if not any(st["hits"] for st in FC["stroke"]) else "SEE NOTE 4", "NO CONTACT"],
            ["Static clashes, seat installation", "NONE" if not FC["static"] else str(len(FC["static"])), "NONE"],
            ["Over-nose vision (eye STA %s, WL %s)" % (fmt(e[0], 0), fmt(e[1], 0)), "%.1f°" % ang, "CAMERA / HUD"],
            ["Shoulder strap angle", "%.1f°" % SC["harness"]["shoulder_angle"], "0..45° (10° REC.)"],
            ["Lap strap angle", "%.1f°" % SC["harness"]["lap_angle"], "45..80°"],
            ["95th-pct heel / pedal faces", "STA %s / %s..%s" % (fmt(pp["heel"][0], 0), fmt(P.PEDAL_X_D6[0] + 74, 0), fmt(P.PEDAL_X_D6[0] + 234, 0)), "IN RANGE"]]
    s.table(14, 142, [100, 64, 46], rows, title="FIT CHECK RESULTS (CAD MESHES)", fs=3.5, rh=3.7)
    s.notes(232, 142, [
        "1. Pilot model: 95th-pct male (ANSUR II) in FIA kit, torso %.0f° from vertical. Head height from the torso line;" % P.SEAT_BACK_ANGLE,
        "   head fore-aft from the RECARO headrest (helmet %s in front of the pad)." % fmt(P.HELMET_GAP, 0),
        "2. Seat envelope from the customer's RECARO drawing (918 / 297 dimensions). Every value marked [verify]",
        "   on HX-D-607 is checked on the delivered seat before brackets are cut (first article FA-S1).",
        "3. Red dashed outline: seat at the end of the 75 [2.95] stroke.",
        "4. Confirm in the seated buck with a 95th-pct and a 5th-pct pilot in full kit + HANS (test T-S5).",
    ], fs=3.5)
    return finish(num, title, "seat-fit-check", s, ["ST-C53R"])


# ------------------------------------------------------------------ detail sheets (generic)
DETAILS = [
    dict(number="HX-D-602", title="Seat side brackets L/R (FIA)", pids=["ST-C57-1-LH"], grid=[["stbd", "front"], ["plan", "iso"]],  tol="MACH",
         material="7075-T7351 PLATE 6 [.236]", finish_txt="SULPHURIC ANODIZE CLEAR, PRIMER", slug="seat-side-brackets", poly=True, region=(14, 128, 406, 274),
         notes=["1. Two plates, LH shown + RH mirror. Seat holes are MATCH-DRILLED in jig TL-S3 to the delivered seat's side-mount",
                "   pattern (first article FA-S1, HX-D-607); the table gives the nominal pattern from the RECARO drawing.",
                "2. FIA Appendix J 253-16: light-alloy seat brackets >= 5 [.197] thick; 4 x M8 grade 8.8 minimum per seat.",
                "3. Lower band bolts to the cradle side beam with 4 x M8 A286 into Helicoil inserts. " + TORQ]),
    dict(number="HX-D-603", title="Stroking cradle side beams L/R", pids=["ST-C57-2-LH"], grid=[["stbd", "front"], ["plan", "iso"]],  tol="MACH",
         material="7075-T7351 BAR 52 x 40 [2.05 x 1.57]", finish_txt="HARD ANODIZE 25 µm IN BORES, PRIMER", slug="cradle-side-beams", poly=True, region=(14, 128, 406, 274),
         notes=["1. Two beams, LH shown + RH mirror. Beam bottom rises %s from the rear to the front post (follows the floor)." % fmt(P.BEAM_RISE, 0),
                "2. Post bores Ø32 H7 coaxial within 0.05 [.002] over the beam; press PTFE-lined flanged bushes (ID 25 F7, e.g.",
                "   GLACIER DU / iglidur equivalent), ream after pressing if the post binds. Both bores in one set-up.",
                "3. Lap-anchor lug: 7/16-20 UNF harness eye bolt, FIA Appendix J 253-6 anchor load 14.7 kN [3,305 lbf].",
                "4. Front cross-tube socket Ø38.2 H8: tube ST-C57-3 bonded (EA 9394) + 2 x Ø5 pins, after the beams are on the posts."]),
    dict(number="HX-D-604", title="Cradle front cross tube + crotch lugs", pids=["ST-C57-3"], grid=[["front", "stbd"], ["plan", "iso"]],  tol="TUBE",
         material="7075-T73 TUBE 38.1 x 3.2 [1.500 x .125] + 7075 LUGS", finish_txt="ANODIZE, PRIMER", slug="cradle-cross-tube", poly=True, region=(14, 128, 406, 274),
         notes=["1. Crotch-strap lugs (2) bonded + pinned on the front face at BL ±%s; 7/16-20 UNF eye bolts, FIA anchor load 7.2 kN." % fmt(P.HARNESS_ANCHORS["crotch"][1], 0),
                "2. Tube length set on assembly between the beams (sockets 25 [.98] deep each end)."]),
    dict(number="HX-D-605", title="Seat guide posts, floor bases + crush cartridges", pids=["ST-C58-LH", "ST-C60-LH", "ST-C54B-LH"], grid=[["stbd", "front"], ["plan", "iso"]],
          tol="MACH", material="Ti-6Al-4V / AL HONEYCOMB", finish_txt="SEE NOTES", slug="guide-posts", poly=True, region=(14, 128, 406, 274),
         notes=["1. ST-C58 posts (4): Ti-6Al-4V tube Ø25 h7 x 3 [.984 x .118], centreless ground Ra 0.4 µm, MoS2 dry film on the",
                "   sliding length. Bonded (EA 9394) into the base socket + Ø6 cross pin; top end Ø6 H7 cross-pin bore through the",
                "   top-bracket collar (up-stop). Rear posts top WL %s, front WL %s." % (fmt(P.BEAM_Z[1] + 24, 0), fmt(P.BEAM_Z[1] + P.BEAM_RISE + 24, 0)),
                "2. ST-C60 bases (4): Ti-6Al-4V, 4 x M8 into potted floor inserts (drill template TL-S2F), bond-line 0.2 [.008] with",
                "   liquid shim to the floor. Bases set with fixture TL-S1 (post position ±0.2 [.008], vertical within 0.1 [.004]).",
                "3. ST-C54B cartridges (4): 5052 honeycomb 3.1 pcf, 1/8-in cell, annulus Ø%s / Ø%s, cell axis vertical, in a 0.3 CFRP" % (fmt(P.CART_OD, 0), fmt(P.CART_ID, 0)),
                "   sleeve. Pre-crushed 3 [.12] in TL-S4. Crush force %.2f kN each ±10 %% (batch test, HX-D-690)." % SC["ea"]["per_cartridge_kN"]]),
    dict(number="HX-D-606", title="Guide-post top brackets", pids=["ST-C59-LH"], grid=[["front", "stbd"], ["plan", "iso"]],  tol="MACH",
         material="7075-T7351", finish_txt="ANODIZE, PRIMER", slug="post-top-brackets", poly=True, region=(14, 128, 406, 274),
         notes=["1. Four brackets; arm from the post collar to the cockpit side wall (on the Zylon panel face), 2 x M8 per bracket into",
                "   potted inserts drilled with TL-S2W. Liquid-shim the wall pad. Carries fore-aft and side loads only.",
                "2. Collar Ø25 H7 bore + Ø6 H7 cross pin (line-reamed with the post in TL-S1): this pin is the cradle up-stop."]),
]

TOOL_DETAILS = [
    dict(number="HX-D-650", title="TL-S1 guide-post alignment + bonding fixture", pids=["TL-S1"], grid=[["stbd", "front"], ["plan", "iso"]], 
         tol="MACH", material="MIC-6 AL PLATE 20 + STEEL BUSHES", finish_txt="CLEAR ANODIZE", slug="tl-s1", poly=True, region=(14, 128, 406, 274),
         notes=["1. Locates all 4 guide posts in x, y and z from BH3: the two Ø12 h6 datum pins enter the BH3 shoulder-anchor holes",
                "   (STA %s face, BL ±%s, WL %s). 4 x M16 screw jacks to the floor; level the plate to 0.1 [.004] / m." % (
                    fmt(P.X_BH["BH3"] + P.BH_T["BH3"] / 2, 0), fmt(P.HARNESS_ANCHORS["shoulder"][1], 0), fmt(P.HARNESS_ANCHORS["shoulder"][2], 0)),
                "2. Use: posts in the bushes, bases on the posts, bond bases to the floor (liquid shim), cure 24 h, ream the Ø6",
                "   cross pins through the top-bracket collars, remove the fixture. Inspect with the Ø20 datum bushes (CMM / arm).",
                "3. Bush bores Ø25 H7 hardened steel bushes, position ±0.05 [.002] on the post pattern %s x %s." % (fmt(P.POST_X[1] - P.POST_X[0], 0), fmt(2 * P.CRADLE_Y, 0))]),
    dict(number="HX-D-651", title="TL-S2F / TL-S2W floor + wall drill templates", pids=["TL-S2F", "TL-S2W"], grid=[["plan", "stbd"], ["front", "iso"]], 
         tol="PLATE", material="6061-T6 PLATE 8 / 6", finish_txt="CLEAR ANODIZE", slug="tl-s2", poly=True, region=(14, 128, 406, 274),
         notes=["1. TL-S2F: pads machined to the floor IML, step bushes: pot drill Ø20 [.787] through the inner skin + core,",
                "   then Ø8.5 [.335] after potting. Located on the posts' datum bores (TL-S1 posts).",
                "2. TL-S2W L/R: on the Zylon panel face, Ø19 h7 spigot into each bonded post; 2 inserts per bracket."]),
    dict(number="HX-D-652", title="TL-S3 RECARO bracket match-drill jig", pids=["TL-S3"], grid=[["front", "stbd"], ["plan", "iso"]], 
         tol="MACH", material="6061-T6 PLATE 15", finish_txt="CLEAR ANODIZE", slug="tl-s3", poly=True, region=(14, 128, 406, 274),
         notes=["1. Drawn in the seat frame (base plane horizontal, H-point at the origin). Step 1: put the DELIVERED seat in the jig,",
                "   transfer its 4 side-mount holes to the side plates (first article FA-S1); step 2: drill both brackets ST-C57-1 through",
                "   the bushes as a matched pair. Record the measured pattern on the FA-S1 sheet (HX-D-607)."]),
    dict(number="HX-D-653", title="TL-S4 crush-cartridge pre-crush + test platens", pids=["TL-S4"], grid=[["front", "stbd"], ["plan", "iso"]], 
         tol="MACH", material="4140 QT, GROUND", finish_txt="BLACK OXIDE", slug="tl-s4", poly=True, region=(14, 128, 406, 274),
         notes=["1. Universal test machine, 5 mm/min: pre-crush every cartridge 3 [.12] (removes the peak). One cartridge per batch",
                "   crushed 75 [2.95]: mean force %.2f kN ±10 %%, record the curve. Reject the batch if outside." % SC["ea"]["per_cartridge_kN"]]),
]


# ------------------------------------------------------------------ HX-D-607 RECARO interface + first article
def recaro_sheet():
    num, title = "HX-D-607", "RECARO seat interface + first-article check FA-S1"
    s = Sheet(num, title, "ST-C53R", "BOUGHT: RECARO RS-G, FIA 8855-1999", "AS SUPPLIED", "1:10", tol="REF")
    sol = kit.solid("ST-C53R")
    v1 = s.view(sol, (0, -1, 0), (0, 0, 1), (90, 196), 0.1, hidden=False, title="SIDE (INSTALLED, NOSE RIGHT)  1:10", poly=True)
    v2 = s.view(sol, (1, 0, 0), (0, 0, 1), (230, 196), 0.1, hidden=False, title="FRONT  1:10", poly=True)
    mp = [(x, z) for (x, z), _ in [((R.place([ab], (P.H_POINT[0], P.H_POINT[2]), P.SEAT_TILT)[0]), None) for ab in P.SEAT_MOUNTS_AB]]
    for x, z in mp:
        v1.cross((x, 0, z), 2.5)
    v1.dim_al((mp[1][0], 0, mp[1][1]), (mp[0][0], 0, mp[0][1]), off=-10, text="MOUNT PITCH 297 ±0.5 [11.69]")
    v1.cross(P2(P.pilot_points()["H"]), 3)
    v1.leader(P2(P.pilot_points()["H"]), "H-POINT", dx=-20, dy=24)
    v2.dim_h((0, -P.SEAT_MOUNT_FACE_Y, mp[0][1]), (0, P.SEAT_MOUNT_FACE_Y, mp[0][1]), off=-14, text="511 ±10 [20.12] MOUNT FACES")
    rows = [["FA-S1 CHECK ON THE DELIVERED SEAT", "DRAWING VALUE mm [in]", "MEASURED", "OK?"],
            ["FIA label, standard and expiry year", "FIA 8855-1999 (or 8862-2009)", "", ""],
            ["Seat mass incl. covers", "%.1f kg [%.1f lb]" % (R.MASS, R.MASS * 2.2046), "", ""],
            ["Side-mount hole pitch (fore-aft)", "297 ±0.5 [11.69]", "", ""],
            ["Rear mount hole to H-point (fore-aft)", "128 ±10 [5.04]", "", ""],
            ["Mount hole height below the H-point [verify]", "85 [3.35]", "", ""],
            ["Width at the mount faces / at the bolt heads", "511 ±10 / 539 ±3", "", ""],
            ["Backrest width outer / inner", "517 ±10 / 502 ±10", "", ""],
            ["H-point to top (base plane normal)", "918 ±10 [36.14]", "", ""],
            ["H-point to shoulder-belt slots", "530 ±10 [20.87]", "", ""],
            ["Cushion length / front to H-point", "483 ±10 / 362 ±10", "", ""],
            ["Torso line in the seat frame [verify]", "19.5°", "", ""],
            ["Headrest pad face behind the H-point [verify]", "235 [9.25]", "", ""],
            ["Side-mount insert thread + rated load", "M8; >= 8 kN [verify RECARO]", "", ""],
            ["Belt slots: 2 shoulder, 2 lap, 1-2 crotch", "6-POINT, FIA 8853", "", ""]]
    s.table(14, 108, [96, 62, 30, 16], rows, title="FIRST-ARTICLE CHECK FA-S1 (BEFORE BRACKETS ARE DRILLED)", fs=3.5, rh=3.7)
    s.notes(236, 108, [
        "1. Bought part. The envelope is built from the customer-supplied RECARO dimension drawing; it is used for the fit",
        "   check, the brackets and the mass properties only. RECARO data governs.",
        "2. Installed with the base plane tilted %.1f° rear-down from level (torso %.0f°). Confirm with RECARO Motorsport that this" % (P.SEAT_TILT, P.SEAT_BACK_ANGLE),
        "   recline is inside the seat's homologated installation range, in writing, before the first flight.",
        "3. Keep the FIA label visible; replace the seat at the label expiry or after any crash that strokes the cradle.",
        "4. Fit a HANS-compatible head-restraint pad 10 [.39] from the helmet; keep the CONFOR foam supplied with the seat.",
    ], fs=3.5)
    return finish(num, title, "recaro-interface", s, ["ST-C53R"])


# ------------------------------------------------------------------ HX-D-608 structure changes for the seat
def structure_changes():
    num, title = "HX-D-608", "Structure changes for the seat: hoop, hump, floor beam"
    s = Sheet(num, title, "ST-C01, ST-C02, ST-C14, ST-C18, ST-C21, ST-C22, ST-C31, ST-C32, ST-C81", "SEE NOTES", "-", "1:20", tol="REF")
    pids = ["ST-C01", "ST-C02", "ST-C14", "ST-C21", "ST-C22", "ST-C31", "ST-C32", "ST-C18", "ST-C81", "ST-C55", "ST-C15", "ST-C15W"]
    meshes = [kit.mesh(p) for p in pids]
    k = 0.05
    vw = s.section(meshes, (0, 0, 0), (0, -1, 0), (0, 0, 1), (150, 205), k, origin3=(0, 0, 700), nohatch=(3, 4, 8, 9),
                   clip=(14, 150, 290, 286))
    s.text(126, 280, "SECTION ON BL 0 (REV D.6), FROM STARBOARD  1:20. RED: REV D OUTER LINE", fs=4.0, ha="center", fontweight="bold")
    xs = np.arange(-1250, 1000, 25.0)
    vw.poly([(x, 0, SH._ztop0(x)) for x in xs], color=RED, lw=0.5, dashes=(5, 2))
    vw.dim_v((P.HOOP_X - 150, 0, 1200), (P.HOOP_X - 150, 0, P.HOOP_TOP_Z), off=-20, text="HOOP +%s" % fmt(P.HOOP_TOP_Z - 1200, 0))
    vw.leader((P.X_FLOOR_BEAM, 0, P.zb(P.X_FLOOR_BEAM) + 80), "FLOOR BEAM ST-C18 + FRONT SKID\nPICK-UPS ST-C81: STA 470 -> %s" % fmt(P.X_FLOOR_BEAM, 0),
              dx=-40, dy=-20)
    vw.leader((P.PEDAL_X_D6[0], 0, P.zb(P.PEDAL_X_D6[0]) + 40), "PEDAL BOX 200 [7.87] AFT", dx=24, dy=-14)
    rows = [["STA mm [in]", "REV D TOP WL", "REV D.6 TOP WL", "RAISE"]]
    for x in (-1150, -900, -600, -300, -40, 142, 300, 500, 700, 820):
        a, b = SH._ztop0(x), SH._ztop0(x) + SH.hump_d6(x)
        rows.append([fmt(x, 0), fmt(a, 0), fmt(b, 0), fmt(b - a, 1)])
    s.table(296, 266, [34, 26, 28, 22], rows, title="DORSAL HUMP / CANOPY TOP (BL 0)", fs=3.5, rh=3.7)
    s.notes(14, 146, [
        "1. ECO-D24 outer mould line: the canopy rear + dorsal hump rise %s at STA %s..%s, blending (cosine) to the rev D line at" % (
            fmt(SH.D6_HUMP, 0), fmt(SH.D6_X[1], 0), fmt(SH.D6_X[2], 0)),
        "   STA %s (aft) and STA %s (canopy, forward). The tub section shape is unchanged; only its top line moves." % (fmt(SH.D6_X[0], 0), fmt(SH.D6_X[3], 0)),
        "   Affected: tub ST-C01, rear structure ST-C02 (hump), tank-bay hatch ST-C03, BH3 ST-C14, FR-W ST-C15W, FR1 ST-C15,",
        "   canopy transparency ST-C31 + hood ST-C32 (glass line raised at the rear), styled exterior BW-00 (hump surface).",
        "2. Main roll hoop ST-C21: top WL 1200 -> %s; braces ST-C22 re-cut to the new crown. Same tube, feet and bolting." % fmt(P.HOOP_TOP_Z, 0),
        "3. Floor beam ST-C18 + front skid-strut pick-ups ST-C81 move to STA %s (out of the seat stroke volume)." % fmt(P.X_FLOOR_BEAM, 0),
        "   Gear base grows 430 [16.9] (better tip-over margin); skid struts re-cut to the new pick-up station.",
        "4. Pedal box ST-C55/C56 moves to STA %s..%s (95th-pct heel at STA %s)." % (fmt(P.PEDAL_X_D6[0], 0), fmt(P.PEDAL_X_D6[1], 0), fmt(P.pilot_points()["heel"][0], 0)),
        "5. BH3 shoulder-anchor holes WL 760 -> %s; anchor lugs ST-C51 shortened 16 [.63]. Lap/crotch floor anchors deleted." % fmt(P.HARNESS_ANCHORS["shoulder"][2], 0),
        "6. Tooling: upper tub plug/mould halves (TL-P / TL-M above WL 760) re-machined over the hump zone; bodywork plug TL-BW00",
        "   re-cut over STA -1150..820. Lower halves unchanged.",
    ], fs=3.5)
    return finish(num, title, "seat-structure-changes", s, ["ST-C21", "ST-C18"])


# ------------------------------------------------------------------ HX-D-609 seat load sheet
def loads():
    num, title = "HX-D-609", "Seat installation loads + margins"
    s = Sheet(num, title, "ST-C51, ST-C54B, ST-C57, ST-C58..C60", "-", "-", "NONE", tol="REF")
    rows = [["GROUP", "CHECK", "BASIS", "APPLIED", "ALLOW", "UNIT", "MS"]]
    for r in SC["rows"]:
        rows.append([r["group"], r["item"], r["basis"], "%.2f" % r["applied"], "%.2f" % r["allowable"], r["unit"],
                     ("%.2f" % r["ms"]) + ("" if r["ok"] else " FAIL")])
    s.table(14, 284, [30, 150, 64, 22, 22, 14, 18], rows, title="SEAT INSTALLATION HAND CALCULATIONS (ULTIMATE, FITTING FACTOR 1.33 INCLUDED)", fs=3.5, rh=3.7)
    s.notes(14, 120, [
        "1. Loads: 14 CFR 27.561 static occupant factors (16 g fwd, 20 g down, 8 g side, 4 g up) on 125 kg pilot + seat + cradle,",
        "   fitting factor 1.33 (27.785); FIA Appendix J 253-6 anchorage loads 14.7 kN lap / shoulder, 7.2 kN crotch.",
        "2. EA plateau sized so the 50th-pct occupant (77 kg + kit) stays under the 1,500 lb lumbar limit (27.562(c)(7)).",
        "3. 27.562 vertical 9.14 m/s: still an OPEN programme item (carried from rev C). Gear + plank + seat absorb %.1f m/s." % [r for r in SC["rows"] if r["group"] == "27.562 vertical"][0]["allowable"],
        "   The fix is a stroking skid gear (about 250 [9.8] more stroke); the seat swap does not change this item.",
        "4. Values marked [verify] / [test]: RECARO insert rating, potted insert strength, cartridge crush force (batch test).",
    ], fs=3.5)
    return finish(num, title, "seat-loads", s, ["ST-C57-2"])


# ------------------------------------------------------------------ HX-D-690 installation + test procedure
def procedure():
    num, title = "HX-D-690", "Seat installation sequence + test plan"
    s = Sheet(num, title, ", ".join(SEAT_PIDS), "-", "-", "NONE", tol="ASM")
    rows = [["STEP", "OPERATION", "TOOL / CHECK"],
            ["1", "Receive the RECARO seat: first-article check FA-S1 (HX-D-607), weigh, photograph the FIA label", "FA-S1 sheet"],
            ["2", "Match-drill the side brackets ST-C57-1 as a pair to the delivered seat", "TL-S3"],
            ["3", "Drill + pot the 16 floor inserts for the post bases; cure; drill Ø8.5", "TL-S2F"],
            ["4", "Set posts ST-C58 + bases ST-C60 in TL-S1 (pins in the BH3 shoulder holes); bond bases, liquid shim", "TL-S1, level 0.1/m"],
            ["5", "Slide the cartridges ST-C54B (pre-crushed in TL-S4) over the posts", "TL-S4 record"],
            ["6", "Assemble the beams ST-C57-2 (bushes pressed) on the posts; bond + pin the cross tube ST-C57-3", "beams parallel 0.3"],
            ["7", "Drill + pot the 8 wall inserts; fit the top brackets ST-C59; line-ream + fit the Ø6 up-stop pins", "TL-S2W"],
            ["8", "Bolt the brackets to the beams, the seat to the brackets (4 x M8); torque + lock-wire", "torque log"],
            ["9", "Fit the harness: shoulder to BH3 (ST-C51), lap + crotch to the cradle; HANS tethers", "FIA 8853 label"],
            ["10", "Stroke check: push the unloaded cradle down by hand on the posts with the cartridges out (free 75)", "no binding"],
            ["11", "Seated buck T-S5: 95th + 5th pct in full kit + HANS: helmet clearances, reach, egress < 7 s", "HX-D-601 table"]]
    s.table(14, 284, [12, 214, 60], rows, title="INSTALLATION SEQUENCE", fs=3.5, rh=3.8)
    tests = [["TEST", "WHAT", "PASS"],
             ["T-S1", "Cartridge batch crush (1 per batch, 75 mm)", "%.2f kN ±10 %%" % SC["ea"]["per_cartridge_kN"]],
             ["T-S2", "Anchor proof: lap + crotch on the cradle, shoulder on BH3", "FIA loads, no set"],
             ["T-S3", "Drop-tower seat stroke, 50th-pct ATD, 9.1 m/s / 30 g pulse", "lumbar <= 6.67 kN"],
             ["T-S4", "Sled 16 g fwd with the 95th-pct mass", "no failure"],
             ["T-S5", "Seated buck fit (95th / 5th pct, kit, HANS)", "HX-D-601 table"]]
    s.table(296, 284, [16, 66, 30], tests, title="SEAT TESTS (ADD TO THE REPORT TEST PLAN)", fs=3.5, rh=3.8)
    s.notes(14, 150, ["1. " + TORQ, "2. After any event that strokes the cradle: replace the cartridges, the seat and the harness; inspect posts + bases."], fs=3.5)
    return finish(num, title, "seat-procedure", s, SEAT_PIDS)


def run(only=None):
    todo = [("HX-D-600", ga), ("HX-D-601", fitcheck), ("HX-D-607", recaro_sheet), ("HX-D-608", structure_changes),
            ("HX-D-609", loads), ("HX-D-690", procedure)]
    for n, f in todo:
        if not only or n in only:
            f()
    for d in DETAILS + TOOL_DETAILS:
        if not only or d["number"] in only:
            part_sheet(**dict(d))


if __name__ == "__main__":
    run(sys.argv[1:] or None)
