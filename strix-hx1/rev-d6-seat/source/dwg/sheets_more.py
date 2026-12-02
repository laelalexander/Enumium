"""Remaining part sheets of the HX-1 rev D chassis set (structure shells, hatches, caps, roll structure, canopy,
hard points, crash structures, seat / restraint / controls, mass-item mounts)."""
import math
import sys

import numpy as np

import common as C  # noqa: F401  (work dir on sys.path)
import chassis_params as P
import kit
from drawlib import RED, fmt
from sheets_parts import part_sheet, lam_text

TORQ = "Torque M6 10 N·m [89 lbf·in], M8 22 N·m [195 lbf·in], M10 45 N·m [398 lbf·in], M12 75 N·m [664 lbf·in] (A286 / Ti bolts, lubricated) unless noted."


def hoop_table(s, views, n, ytab):
    """Cut list of the roll-structure tubes and the crown node, from the CAD centre lines."""
    od, wall = P.HOOP_TUBE
    a = P.HOOP_FOOT_HW
    zt = P.HOOP_TOP_Z - od / 2
    rc = 60.0
    ang = math.atan2(zt - P.HOOP_FOOT_Z, a)
    yk, zk = rc * math.sin(ang), zt - rc + rc * math.cos(ang)
    leg = math.hypot(a - yk, zk - P.HOOP_FOOT_Z)
    bx, by, bz = P.BRACE_FOOT
    br = math.dist((P.HOOP_X, 30.0, zt - 6.0), (bx, by, bz))
    rows = [["TUBE / NODE", "SECTION mm [in]", "CL LENGTH mm [in]", "CUT LENGTH mm [in]", "ANGLE", "QTY"],
            ["Hoop leg (ST-C21)", "Ø%s x %s" % (fmt(od, 2), fmt(wall, 2)), fmt(leg, 1), fmt(leg - 25 + 20, 1),
             "%.1f° above horiz." % math.degrees(ang), "2"],
            ["Crown node (ST-C21)", "Ti billet / LPBF, R60 CL", fmt(2 * yk, 1) + " chord", "-", "legs at ±%.1f°" % (90 - math.degrees(ang)), "1"],
            ["Brace (ST-C22)", "Ø%s x %s" % (fmt(P.BRACE_TUBE[0], 2), fmt(P.BRACE_TUBE[1], 2)), fmt(br, 1), fmt(br - 40, 1),
             "%.1f° below horiz." % math.degrees(math.asin((zt - 6 - bz) / br)), "2"]]
    s.table(14, ytab, [36, 38, 32, 32, 34, 8], rows, title="TUBE CUT LIST AND NODE DATA (FROM THE CAD CENTRE LINES)", fs=3.6, rh=3.8)


SHEETS = [
    dict(number="HX-D-010", region=(14, 70, 292, 284), notes_at=(298, 284), title="Survival cell (crew tub)", pids="ST-C01", grid=[["stbd", "front"], ["plan", "iso"]], tol="COMP",
         material="CFRP / AL HC SANDWICH 28", finish_txt="PRIMER + 2K PU", slug="survival-cell", poly=True, max_rows=0,
         notes=["1. Two-piece female mould (upper/lower, split at WL 760 [29.92]), co-cured OML skin, core, IML skin. Laminates:",
                "   sides %s; floor %s; deck %s." % (lam_text("cell_side"), lam_text("cell_floor"), lam_text("cell_deck")),
                "   Knuckle-pad zones (STA %s-%s) solid laminate 10 [.394] with ply drop-off 1:20 into the sandwich." % (fmt(P.X_BH["BH2R"] - 30, 0), fmt(P.X_BH["BH2F"] + 30, 0)),
                "2. Openings: cockpit (STA %s-%s, half-width %s, above WL 760 [29.92]); knuckle windows; nose hatch (ST-C05)." % (fmt(P.COCKPIT_X[0], 0), fmt(P.COCKPIT_X[1], 0), fmt(P.COCKPIT_HW, 0)),
                "   The tub is the structural core of the body: the sidepods (ST-C35) are non-structural fairings bonded outside it.",
                "   Cockpit rim band (WL > 620 [24.41]): sandwich thickened inward to 47.6 [1.874] (HX-D-003). All cut edges: core",
                "   removed 15 [.591], closed with potting compound and 2 wrap plies.",
                "3. Bulkheads ST-C11..C14 bonded in at the stations shown on HX-D-001 (paste bond + angle plies, HX-D-090).",
                "4. Anti-intrusion panels ST-C64 bonded to the inner skin of the cockpit sides after cure.",
                "5. Inserts: per the bulkhead / fitting sheets; insert pull-out coupons from the same layup batch (test plan T-03).",
                "6. NDI: 100 % tap test + ultrasonic C-scan of the knuckle-pad zones and the hoop-foot zone before release.",
                "7. Mass target %.1f kg [%.1f lb] (CAD, cured, without inserts)." % (kit.META["ST-C01"]["mass_kg"], kit.META["ST-C01"]["mass_kg"] * 2.2046)]),
    dict(number="HX-D-011", region=(14, 70, 292, 284), notes_at=(298, 284), title="Rear structure (tank bay + tail boom)", pids="ST-C02", grid=[["stbd", "rear"], ["plan", "iso_r"]], tol="COMP",
         material="CFRP / AL HC SANDWICH 22.8", finish_txt="PRIMER + 2K PU", slug="rear-structure", poly=True, max_rows=0,
         notes=["1. Female-moulded shell, joined to the survival cell at BH3 (STA %s) with a 120 [4.72] scarfed lap + 2 rows M8 (HX-D-090)." % fmt(P.X_BH["BH3"], 0),
                "   Laminates: sides %s; floor %s; deck %s." % (lam_text("rear_side"), lam_text("rear_floor"), lam_text("rear_deck")),
                "2. Structural deck openings: tank-bay hatch (ST-C03) and boom access hatch (ST-C04), both flush, bolt on M6 at 60 [2.36] pitch",
                "   into Ti nut plates on the doubler lands ST-C03D / ST-C04D. The hatches are STRUCTURAL: fly only with every bolt fitted.",
                "3. Tail boom carries the rear carry-through box (FR5F / FR5R) and the fin root at BH6. Knuckle windows for the rear ducts",
                "   on the boom tilt axis WL %s (ECO-D2). Power-unit exhaust: routed by the powertrain package (ECO-D1), not cut here." % fmt(P.B.TILT_AXIS_Z_R, 0),
                "4. Firewall faces (tank bay / power-unit bay) lined with 0.5 [.020] Ti foil + intumescent mat.",
                "5. Frames ST-C15..C20 bonded in (HX-D-025..029); wing-attach frame FR-W ST-C15W (HX-D-020, ECO-D10). Box cap ST-C26 (HX-D-013).",
                "6. Side-wing stub pads (ECO-D10): solid build-up %s round each stub at FR-W and FR1, 8 x M10 per stub drilled" % lam_text("rear_wing_pad"),
                "   through the stub base as a template (positions HX-D-202). Fin fittings on BH6 / BH5R (HX-D-221).",
                "7. Mass target %.1f kg [%.1f lb] (CAD)." % (kit.META["ST-C02"]["mass_kg"], kit.META["ST-C02"]["mass_kg"] * 2.2046)]),
    dict(number="HX-D-012", title="Structural hatches + doubler lands", pids=["ST-C03", "ST-C03D", "ST-C04", "ST-C04D", "ST-C05"],
         grid=None, each=("stbd", "plan", "iso"), tol="COMP", material="CFRP / AL HC, CFRP 3", finish_txt="PRIMER + 2K PU", slug="hatches",
         holes_from="ST-C03", max_rows=12,
         notes=["1. ST-C03 tank-bay deck hatch (flush), ST-C04 tail-boom access hatch (flush),",
                "   ST-C05 nose hatch (avionics access). Sandwich as the surrounding deck; edges closed with potting.",
                "2. Doubler lands ST-C03D / ST-C04D: 3 [.118] solid CFRP bonded under the deck edge, 30 [1.18] land, Ti floating",
                "   nut plates M6 riveted at every hole (Ti rivets, wet installed). Hole pattern drilled through hatch + land together.",
                "3. Fasteners: M6 A286 countersunk 100° at 60 [2.36] pitch; table shows ST-C03 (other hatches on the same rule).",
                "4. Hatch seal: 3 [.118] EPDM bulb on the land. Tamper / count check of the hatch bolts is a pre-flight item.",
                "5. " + TORQ]),
    dict(number="HX-D-013", title="Floor beam + carry-through box caps", pids=["ST-C18", "ST-C25", "ST-C26"],
         grid=None, each=("stbd", "front", "plan"), tol="COMP", material="CFRP SOLID LAMINATE", finish_txt="PRIMER", slug="floor-beam-caps",
         holes_from="ST-C25", max_rows=16,
         notes=["1. ST-C25 front box lower cap (WL %s) and ST-C26 rear keel-box cap (WL %s): 8 [.315] QI laminate," % (fmt(P.CTB_LOWER_CAP_Z, 0), fmt(P.CTB_REAR_CAP_Z, 0)),
                "   waterjet-cut from flat plate (DXF), bonded to both webs and the side walls, M6 to the Ti web angles (table: ST-C25).",
                "2. ST-C18 floor cross-beam: CFRP top-hat 70 [2.76] high, 5 [.197] laminate, under the seat at the lap anchors;",
                "   carries the front skid-strut pick-ups (ST-C81) and the lap-belt anchor lugs.",
                "3. Bond: paste bond 0.5 [.020] + 2 angle plies each side. Peel-ply all bond faces; abrade + solvent wipe.",
                "4. " + TORQ]),
    dict(number="HX-D-030", title="Main roll hoop, braces + foot fittings", pids=["ST-C21", "ST-C22", "ST-C23", "ST-C23B"],
         grid=[["front", "stbd"], ["plan", "iso"]], tol="TUBE", material="TI-6AL-4V", finish_txt="BEAD BLAST, ANODIZE TYPE II",
         slug="roll-hoop", holes_from="ST-C23", max_rows=8, extra=hoop_table,
         notes=["1. A-frame main hoop: two straight Ti-6Al-4V tube legs Ø%s x %s welded to a machined / LPBF+HIP Ti crown node" % (fmt(P.HOOP_TUBE[0], 2), fmt(P.HOOP_TUBE[1], 2)),
                "   (R60 [2.36] centre line). Braces Ø%s x %s from the crown node to the brace feet on the deck at FR1." % (fmt(P.BRACE_TUBE[0], 2), fmt(P.BRACE_TUBE[1], 2)),
                "   Welding: GTAW in an argon chamber (O2 < 20 ppm), straw colour max; stress relieve 650 °C [1200 °F] 2 h.",
                "2. Top of hoop WL %s; feet at BL ±%s, WL %s; legs socket 20 [.787] into the foot fittings ST-C23," % (fmt(P.HOOP_TOP_Z, 0), fmt(P.HOOP_FOOT_HW, 0), fmt(P.HOOP_FOOT_Z, 0)),
                "   bonded + 1 cross pin Ø6 [.236]. Each foot: 6 x M10 through BH3 and the 8 [.315] Ti doubler (both faces).",
                "3. Brace feet ST-C23B: 6 x M10 into potted inserts in the deck / FR1 region.",
                "4. PROOF: static hoop test on the bonded cell (test plan T-05): 100 % of the design vector, < 25 [.984] along",
                "   the load axis, no failure, 200 [7.87] dia. pad on the crown. 100 % penetrant inspection of every weld.",
                "5. " + TORQ]),
    dict(number="HX-D-031", title="Front roll structure + sidepod fairings", pids=["ST-C24", "ST-C35"], grid=[["front", "stbd"], ["plan", "iso"]],
         tol="TUBE", material="TI-6AL-4V / CFRP", finish_txt="BEAD BLAST / PRIMER", slug="front-arch-sidepods", max_rows=0,
         notes=["1. ST-C24 front roll structure: Ti-6Al-4V tube Ø38.10 x 2.11 [1.500 x .083] arch over the front carry-through box,",
                "   top WL %s; ends bonded + bolted into the box webs. Forms the forward point of the rollover line." % fmt(P.FRONT_HOOP_Z, 0),
                "2. ST-C35 sidepod fairings (pair): 3 [.118] CFRP cosmetic shells from STA %s to %s outside the tub, carrying the" % (fmt(P.RB.X_POD0, 0), fmt(P.RB.X_POD1, 0)),
                "   photo body line; M5 well-nuts to the tub sides. Non-structural: must not be counted on in any load case.",
                "3. Helmet clearance below the rollover line (hoop top to arch): >= 70 [2.76] with the 95th-percentile pilot seated."]),
    dict(number="HX-D-040", title="Canopy, frame, hinges + latches", pids=["ST-C31", "ST-C32", "ST-C33", "ST-C34"],
         grid=None, each=("stbd", "front", "iso"), tol="COMP", material="PC 10 / CFRP / TI", finish_txt="HARD COAT (PC)", slug="canopy",
         holes_from="ST-C34", max_rows=6, poly=True,
         notes=["1. ST-C31 transparency: polycarbonate %s thick, free-blown / drape-formed, hard-coated both faces; bonded into the" % fmt(P.CANOPY_T, 1),
                "   ST-C32 frame with 3 [.118] structural silicone + M5 edge bolts through Ti strip. Optical zone: no forming marks.",
                "2. ST-C32 frame: hollow-moulded CFRP box (sills + bows) %s x %s, 2 [.079] walls." % (fmt(P.CANOPY_FRAME[0], 0), fmt(P.CANOPY_FRAME[1], 0)),
                "3. ST-C33 hinges at STA %s, BL ±%s: forward-hinged, opens %.0f° on 2 gas struts %d N [%d lbf] each." % (
                    fmt(P.CANOPY_HINGE[0], 0), fmt(P.CANOPY_HINGE_Y, 0), P.CANOPY_OPEN_DEG, P.GAS_STRUT_N, P.GAS_STRUT_N / 4.448),
                "   Hinge pins: 5/16 in ball-lock jettison pins (Ø8 H8 bores) pulled together by the jettison cable.",
                "4. ST-C34 latch receivers at STA %s and %s, both sides: shoot-bolt latches M12 (tapped receivers, table)." % tuple(fmt(x, 0) for x in P.CANOPY_LATCH_X),
                "5. JETTISON / EGRESS: one internal handle (yellow/black, pilot right) pulls the 4 shoot bolts and both hinge pins;",
                "   external handle (marked RESCUE, both sides) does the same. Canopy lifts off on the struts. Egress test T-12: < 7 s.",
                "6. Bird / debris strike and pressure tests on the transparency: test plan T-11."]),
    dict(number="HX-D-050", title="Duct knuckle-pad fittings", pids=["ST-C41-FL"], grid=[["inb", "front"], ["plan", "iso"]], tol="MACH",
         material="TI-6AL-4V ANNEALED PLATE", finish_txt="BEAD BLAST, ANODIZE TYPE II", slug="knuckle-pads", max_rows=22,
         notes=["1. Shown: FL. FR is the mirror image. RL / RR are the same fitting with the rear flange pattern",
                "   in the tail boom (bore Ø100, 8 x M12 on PCD 144 [5.669]) - machine all four from the STEP files.",
                "2. Conformal 12 [.472] pad plate machined to the inner mould line (5-axis), bonded + bolted to the solid-laminate",
                "   knuckle zone of the cell wall; flanges bolt to the carry-through box webs (6 x M10 each, HX-D-022 / -023).",
                "3. Front knuckle spigot bore Ø130 H7 [5.1181 +.0016/-0]; 8 x M12 on PCD 190 [7.480] for the rev B knuckle flange",
                "   (ECO-C1: knuckle spigot reduced to Ø128 g6, flange seat contoured to the OML or liquid-shimmed).",
                "4. Spot-face Ø24 [.945] normal to every bolt axis on curved faces. Break edges 0.5 [.020].",
                "5. Design ultimate at the knuckle: Fz 15 kN, Fx 7.5 kN, Fy 4 kN, My 1.5 kN·m (with fitting factor 1.15).",
                "6. " + TORQ]),
    dict(number="HX-D-060", title="Crash structures + EA plank", pids=["ST-C61", "ST-C61F", "ST-C62", "ST-C63", "ST-C64", "ST-C65"],
         grid=None, each=("stbd", "plan", "iso"), tol="COMP", material="CFRP / 7075 / ZYLON / AL HC", finish_txt="SEE NOTES", slug="crash-structures",
         holes_from="ST-C61F", max_rows=8, poly=True,
         notes=["1. ST-C61 front impact structure: tapered CFRP crush tube, base %s x %s, tip %s x %s, wall %s, tip at STA %s;" % (
                    fmt(P.FIS["base"][0], 0), fmt(P.FIS["base"][1], 0), fmt(P.FIS["tip"][0], 0), fmt(P.FIS["tip"][1], 0), fmt(P.FIS["wall"], 1), fmt(P.X_FIS_TIP, 0)),
                "   45° trigger chamfer at the tip. Bonded to the 7075 flange ST-C61F; flange bolts to BH1 with 8 x M10 (table) into floating",
                "   nut plates on the flange front face. Removable: replace after any crush. Validation: sled / drop test T-08 at 12.8 m/s.",
                "2. ST-C62 side impact tubes (4): CFRP Ø%s x %s, in Ti cups ST-C63 bonded to the cell sides at STA %s." % (fmt(P.SIS["od"], 0), fmt(P.SIS["wall"], 1), fmt(P.SIS["x"], 0)),
                "3. ST-C64 anti-intrusion panels: Zylon/CFRP %s bonded to the cockpit side walls STA %s-%s." % (fmt(P.ZYLON_T, 1), fmt(P.ZYLON_X[0], 0), fmt(P.ZYLON_X[1], 0)),
                "4. ST-C65 EA plank: 5052 honeycomb 8.1 pcf, %s thick, external belly plank STA %s-%s (adds %s under the keel)," % (fmt(P.EA_PLANK["t"], 0), fmt(P.EA_PLANK["x"][1], 0), fmt(P.EA_PLANK["x"][0], 0), fmt(P.EA_PLANK["t"], 0)),
                "   outline cut from the DXF, top contoured to the keel (STEP), 1 [.039] CFRP skins, replaceable after any hard landing.",
                "5. Side push test T-06 (100 kN, <= 15 [.591]) and floor push T-07 (75 kN) on the bonded cell."]),
    dict(number="HX-D-070", title="Seat, harness anchors + pedal box", pids=["ST-C53", "ST-C54", "ST-C51", "ST-C55", "ST-C56"],
         grid=None, each=("stbd", "front", "iso"), tol="MACH", material="CFRP / TI / 7075 / AL HC", finish_txt="SEE NOTES", slug="seat-restraint",
         holes_from="ST-C51", max_rows=18, poly=True,
         notes=["1. ST-C53 seat: moulded CFRP 4-6 [.157-.236] shell fitted to the pilot (foam-bead impression), back %.0f° from vertical," % P.SEAT_BACK_ANGLE,
                "   H-point STA %s, WL %s. Sits on 4 EA crush pads ST-C54 (pre-crushed 5052 honeycomb, %s stroke)." % (fmt(P.H_POINT[0], 0), fmt(P.H_POINT[2], 0), fmt(P.SEAT_EA_STROKE, 0)),
                "2. ST-C51 harness anchors (6, Ti): shoulder pair on BH3 at WL %s, lap pair on the floor beam, crotch pair forward." % fmt(P.HARNESS_ANCHORS["shoulder"][2], 0),
                "   6-point FIA 8853-2016 harness with load limiters on the shoulder straps (see report). Anchor proof test T-10.",
                "   Shoulder strap angle 0-20° below horizontal from the shoulder to the anchor; lap belt 45-65° to the seat pan.",
                "3. ST-C55 pedal-box base plate: 7075 10 [.394], 4 x M8 to floor inserts, 2 adjustment slots 170 [6.69] long;",
                "   ST-C56 yaw pedals (pair). Adjust for 5th-95th percentile with the seat fixed.",
                "4. " + TORQ]),
    dict(number="HX-D-080", title="Tank, battery + gear mounts", pids=["ST-C71A", "ST-C71B", "ST-C72", "ST-C73", "ST-C81"],
         grid=None, each=("stbd", "front", "iso"), tol="MACH", material="7075-T7351 / TI / CFRP", finish_txt="ANODIZE / PRIMER", slug="mounts",
         holes_from="ST-C81", max_rows=10, poly=True,
         notes=["1. H2 tank (rev B Hexagon 440 x 1050) hangs on its boss necks: FRONT FIXED mount ST-C71A on BH3 (4 x M10),",
                "   REAR SLIDING mount ST-C71B on BH4 (PTFE-lined bore, 8 [.315] axial float for pressure growth).",
                "   ST-C72 safety strap (Ti 50 x 3 + EPDM) to FR1, M8 both sides. Never clamp the tank on its cylinder.",
                "2. ST-C73 buffer battery enclosures: two modules either side of FR-W (ECO-D13), CFRP 4 [.157] walls, Ti 2 [.079] floors,",
                "   under the tank, vented overboard, 10 x M8 feet into floor inserts. 16 g forward retention check in the report.",
                "3. ST-C81 skid-strut pick-ups (Ti, 4): under the floor beam and under FR1; M12 cross bolts (table).",
                "   Landing check: 2.0 m/s [6.6 ft/s] sink, gear drop test T-09.",
                "4. " + TORQ]),
]


def run(only=None):
    for d in SHEETS:
        if only and d["number"] not in only:
            continue
        d = dict(d)
        part_sheet(**d)


if __name__ == "__main__":
    run(sys.argv[1:] or None)
