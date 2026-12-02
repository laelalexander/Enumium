"""Strix HX-1 rev D.3 - exterior styling, bodywork fairings, duct styling parts and their tooling: HX-D-300..355."""
import json
import os
import sys

import numpy as np

import common as C
import kit
import layout as L
from drawlib import Sheet, finish, fmt
import drawlib as DL
from sheets_parts import part_sheet
from sheets_tooling import TOOL_TOL  # noqa: F401  (registers the tooling tolerance blocks)

DL.TOL.update(TOOL_TOL)
SD_DIR = os.path.join(C.OUT, "styling")
BJ = json.load(open(os.path.join(SD_DIR, "bodywork.json")))
REN = os.path.join(SD_DIR, "renders")
DL.TOL.update({
    "FAIR": ["UNLESS OTHERWISE SPECIFIED:", "CFRP PREPREG FAIRING, OVEN 120 °C / VAC", "OML = TOOL SURFACE (CLASS-A)",
             "TRIM LINES ±1.0 [±.039]", "FASTENER HOLES ±0.5 [±.020] POSITION", "STEP / GAP TO ADJACENT PANEL 1.0 / 3 ±1", "DO NOT SCALE THE DRAWING"],
    "TI": ["UNLESS OTHERWISE SPECIFIED:", "Ti-6Al-4V ANNEALED, AMS 4928, MACHINED", "ISO 2768-f", "SPIGOT Ø160 g6 IN COLLAR H7",
           "BREAK EDGES 0.3 [.012]", "Ra 1.6 µm", "DO NOT SCALE THE DRAWING"],
    "ALM": ["UNLESS OTHERWISE SPECIFIED:", "MACHINED Al MOULD, 6082-T651", "MOULD FACE ±0.10 [±.004] TO CAD", "DOWELS Ø10 H7, POSITION ±0.02",
            "FACE Ra 0.4 µm, POLISHED", "SPLIT FACES FLAT 0.02 [.001]", "DO NOT SCALE THE DRAWING"],
})


def _rows(pids):
    rows = [["ITEM", "PART No.", "DESCRIPTION", "QTY", "MATERIAL", "MASS kg [lb] EACH", "DWG"]]
    for i, p in enumerate(pids, 1):
        m = kit.META[p]
        rows.append([str(i), p, m["name"], str(m.get("qty", 1)), m["material"], "%.2f [%.2f]" % (m["mass_kg"], m["mass_kg"] * 2.2046),
                     kit.DRAWING_OF.get(p, "-")])
    return rows


D3_PARTS = ["BW-20", "BW-21", "DU-01", "DU-07", "DU-08", "DU-10F", "DU-10R", "WG-V40", "WG-V41", "WG-S60"]


# ------------------------------------------------------------------ HX-D-300 exterior styling GA (+ renders)
def ga():
    s = Sheet("HX-D-300", "Exterior styling general arrangement", "BW / DU / WG-V40", "SEE ITEM LIST", "LIVERY HX-D-306", "1:50", tol="ASM")
    s1 = s
    s.image(os.path.join(REN, "HX-D3_side.png"), 14, 196, 250, 82)
    s.vtitle(139, 192, "SIDE ELEVATION (STUDIO RENDER OF THE CAD, ORTHOGRAPHIC)")
    s.image(os.path.join(REN, "HX-D3_top.png"), 14, 112, 250, 78)
    s.vtitle(139, 108, "PLAN (STUDIO RENDER OF THE CAD, ORTHOGRAPHIC)")
    yb = s.table(270, 284, [], [["ITEM", "PART No.", "DESCRIPTION", "QTY"]] +
                 [[str(i), p, kit.META[p]["name"][:34], str(kit.META[p].get("qty", 1))] for i, p in enumerate(D3_PARTS, 1)],
                 title="REV D.3 EXTERIOR PARTS")
    s.notes(270, yb, [
        "1. Rev D.3 restyles the exterior only. The structural tub (ST-C01 / C02) is unchanged: the styled surface lies on or outside it"
        " everywhere (max protrusion of the tub through the styled OML 0.04 [.002], CAD check).",
        "2. Character lines: sidepod crease (sharp, 56 % of the pod depth above the keel), undercut lower flank, crowned panels;"
        " the parting lines of the moulds and the livery breaks follow these lines.",
        "3. Duct shells, position lights, knuckle pods and the fin-tip bullet: HX-D-303..305. Livery: HX-D-306. Tooling: HX-D-350..355.",
        "4. Mass change vs rev D.2: +0.4 kg (sidepods -10.0, pods +7.3, lights / caps / bullet +3.2). Take-off mass 1740.2 kg vs DGW 1760.",
    ], title="NOTES")
    s2 = Sheet("HX-D-300", "Exterior styling general arrangement", "BW / DU / WG-V40", "SEE ITEM LIST", "LIVERY HX-D-306", "NTS", tol="REF")
    s2.image(os.path.join(REN, "HX-D3_front34.png"), 14, 160, 196, 120)
    s2.vtitle(112, 154, "FRONT THREE-QUARTER")
    s2.image(os.path.join(REN, "HX-D3_rear34.png"), 214, 160, 196, 120)
    s2.vtitle(312, 154, "REAR THREE-QUARTER")
    s2.image(os.path.join(REN, "HX-D3_front34_low.png"), 14, 84, 150, 56)
    s2.vtitle(89, 79, "LOW FRONT VIEW")
    s2.notes(176, 138, [
        "Renders are made directly from the CAD solids of this revision (no retouching). Lighting: studio, neutral grey.",
        "Position lights: left duct red, right duct green, rear ducts and tail white (14 CFR 23.1385-1397 colours; intensity per HX-D-303 note 4).",
        "Exit vanes below each duct are the yaw / side-force control surfaces (2 per duct) and are part of the duct group.",
    ], title="RENDER NOTES")
    for p in D3_PARTS:
        kit.DRAWING_OF.setdefault(p, "HX-D-300")
    return finish("HX-D-300", "Exterior styling general arrangement", "exterior-ga", [s1, s2], D3_PARTS)


# ------------------------------------------------------------------ part sheets
def sidepod():
    def extra(s, views, n, ytab):
        meshes = [kit.mesh("BW-20"), kit.mesh("ST-C01")]
        for j, x in enumerate((1000.0, 600.0, 0.0, -600.0)):
            cx, cy = 308 + (j % 2) * 64, 128 + (1 - j // 2) * 78 + 40
            try:
                s.section(meshes, (x, 0, 0), (1, 0, 0), (0, 0, 1), (cx, cy), 1 / 25.0, origin3=(x, 560, 560), clip=(cx - 30, cy - 34, cx + 30, cy + 34))
                s.ax.text(cx, cy - 36, "SECTION %s  STA %d" % (chr(65 + j), round(x)), ha="center", va="top", fontweight="bold", _mm=3.5, zorder=7)
            except Exception as e:
                print("section", x, e)
    notes = [
        "1. Non-structural sidepod fairing, LH shown (RH opposite hand). Supersedes ST-C35 (ECO-D16). OML = styled exterior HX-D-300.",
        "2. Laminate: 0.6 [.024] T700 2x2 twill 0/90 / Rohacell 51 IG-F 1.8 [.071] / 0.6 twill ±45; solid 1.2 [.047] (4 plies) over the"
        " fastener lands, 25 [.98] each side of the joint lines, core ramp 1:3. Lightning: 80 g/m2 expanded copper foil outer ply.",
        "3. Joint lines: deck line (22 [.87] outboard of the tub wall) and keel line. Quarter-turn fasteners at 150 [5.91] pitch:"
        " stud hole Ø6.6 [.260] with grommet; receptacles riveted to bonded tub doublers (1/4-turn stud, 3/16 in class) - %d per side." % len(kit.META["BW-20"].get("holes", [])),
        "4. Radiator inlet mouth (lip R12 [.47]) receives inlet duct BW-21; exit louvres: 6 slots 26 x 170 [1.02 x 6.69] at 62 [2.44] pitch, 25° rake.",
        "5. Wing-stub pass-throughs (WG-S30 / S31) with 10 [.39] clearance all round, closed by the root glove WG-S60 (HX-D-302).",
        "6. Moulded in TL-BWM1U / TL-BWM1L split on the crease (HX-D-352); the mould parting line lies in the character line.",
        "7. Sections A-D at 1:25, looking forward: fairing skin with the tub side wall (ST-C01) for clearance reference.",
    ]
    return part_sheet("HX-D-301", "Sidepod fairing BW-20", "BW-20", [["stbd", "plan"], ["front", "iso"]], "FAIR",
                      kit.META["BW-20"]["material"], "PAINT HX-D-306", notes, "sidepod-fairing", region=(14, 120, 270, 272), poly=True,
                      hidden=False, max_rows=40, extra=extra, tags=False, table_title="FASTENER HOLES (STA, BL, WL FROM VEHICLE DATUM)")


def inlet_glove():
    notes = [
        "1. BW-21 radiator inlet duct, LH (RH opposite hand): 2.0 [.079] CFRP QI prepreg, bonded into the BW-20 inlet mouth (EA 9394,"
        " 0.3 [.012] bondline, 20 [.79] overlap). Aft flange mates the radiator inlet face (cooling system, phase 3).",
        "2. WG-S60 rev D.3 wing-root glove, re-trimmed to the styled sidepod (ECO-D20): wing sleeve from BL 420 [16.54] trimmed by the D.3"
        " exterior; 1.2 / Rohacell 3 / 1.2 sandwich; pin-access cut-out unchanged. Supersedes the D.2 glove on HX-D-209.",
    ]
    return part_sheet("HX-D-302", "Inlet duct BW-21 + root glove WG-S60 (D.3)", ["BW-21", "WG-S60"], None, "FAIR", "SEE NOTES",
                      "PAINT HX-D-306", notes, "inlet-glove", each=("stbd", "plan", "iso"), max_rows=0)


def duct():
    notes = [
        "1. DU-01 duct shell (4 per vehicle, all identical; shown at the FL position). Annular-wing profile: elliptic inlet lip, exact"
        " cylindrical rotor band, 8° diffuser, blunt TE carrying the exit-vane hinges.",
        "2. Construction: 1.5 [.059] CFRP skins (T700 twill, QI) wrapped round the lip, Rohacell 71 IG-F core machined to the profile,"
        " co-cured in ring mould TL-DUM1 on collapsible mandrel TL-DUK1 (HX-D-353). Two Ti collars bonded on the tilt axis.",
        "3. DU-07 position-light ring: LED strip in a clear PC channel bonded into the light channel. FL red, FR green, rear ducts white.",
        "4. Position-light colour / intensity to 14 CFR 23.1385-1397 (aviation red / green / white); supplier and part No. to be selected"
        " in phase 3 against that requirement [open item].",
        "5. DU-08 outer collar cap: Ti-6Al-4V, 2.5 [.098] cap + 6 [.24] spigot piloting in the collar, 4 x M5 CSK, 3 N·m [27 lbf·in].",
    ]
    return part_sheet("HX-D-303", "Duct shell DU-01 + light ring DU-07 + cap DU-08", ["DU-01", "DU-07", "DU-08"], None, "FAIR",
                      "SEE NOTES", "GRAPHITE METALLIC HX-D-306", notes + ["6. Wall profile with every dimension: HX-D-307."], "duct-shell", each=("front", "plan", "iso"), max_rows=0)


def duct_profile():
    """HX-D-307: true-shape wall profile of DU-01 at 1:2.5 (meridian section), with the defining points dimensioned."""
    sys.path.insert(0, os.path.dirname(C.OUT))
    import ducts_d3 as DU
    s = Sheet("HX-D-307", "Duct wall profile detail", "DU-01", "SEE HX-D-303", "-", "1:2.5", tol="FAIR")
    k = 1 / 2.5
    ox, oy = 108.0 - DU.RI * k, 182.0          # sheet position of (r, z) = (0, 0)
    P = lambda r, z: (ox + r * k, oy + z * k)
    w = DU.duct_profile()
    pts = []
    for e in w.edges():
        for t in np.linspace(0, 1, 40):
            v = e.position_at(t)
            pts.append(P(v.X, v.Z))
    xs, ys = zip(*pts)
    s.ax.fill(xs, ys, facecolor="#dfe6ee", edgecolor="k", lw=0.5)
    s.ax.plot([ox + (DU.RI - 40) * k, ox + (DU.RO + 40) * k], [oy, oy], color="#555", lw=0.2, ls="-.")
    s.text(ox + DU.RO * k + 24, oy - 1, "ROTOR MID-PLANE / TILT AXIS", fs=3.5)
    H = DU.H
    s.dim(P(DU.RI, -H), P(DU.RO, -H), -5, "62.0 [2.441] WALL")
    s.dim(P(DU.RO, -H), P(DU.RO, H), 16, "500.0 [19.685] CHORD", horizontal=False)
    s.dim(P(DU.RI, -H + 70), P(DU.RI, H - 80), -14, "350.0 [13.780] ROTOR BAND", horizontal=False)
    s.leader(P(DU.RI + 30, H - 6), "ELLIPTIC LIP, HIGHLIGHT R 575 [22.64]", dx=16, dy=3)
    s.leader(P(DU.RO - 22, -H + 6), "DIFFUSER 8°, BLUNT TE 26 [1.02] (EXIT-VANE HINGE LAND)", dx=40, dy=-3)
    s.leader(P(DU.RO, DU.LIGHT_Z), "LIGHT CHANNEL 4 x 16 [.16 x .63]", dx=10, dy=-6)
    s.leader(P(DU.RI, 172.0), "UPPER ROTOR PLANE +172", dx=-20, dy=8)
    s.leader(P(DU.RI, -172.0), "LOWER ROTOR PLANE -172", dx=-20, dy=-8)
    rows = [["POINT", "R mm [in]", "Z mm [in] (LOCAL, INLET UP)"]]
    ref = [("Throat start", DU.RI, -H + 70), ("Throat end", DU.RI, H - 80), ("Lip highlight", DU.RI + 44, H - 1.5),
           ("Outer max", DU.RO, H - 70), ("Outer aft", DU.RO, -H + 90), ("TE outer", DU.RO - 36, -H), ("TE inner", DU.RI + 6, -H)]
    for nm, r, z in ref:
        rows.append([nm, fmt(r, 1), fmt(z, 1)])
    yb = s.table(250, 284, [], rows, title="PROFILE DEFINING POINTS (SPLINE THROUGH LIP / AFT POINTS IN THE STEP)")
    s.notes(250, yb, ["1. Revolve the profile 360° about the duct axis. Tip gap 6.0 [.236] to the 1050 rotor over the full band.",
                      "2. The CAD STEP (DU-01) is the master; this sheet is for inspection templates (profile gauge from the DXF of this outline).",
                      "3. Skins 1.5 [.059] inside this outline; core = remainder.", "4. Duct OD 1186.0 [46.693], ID 1062.0 [41.811]; profile shown at R = DU-01 local radius."], title="NOTES")
    return finish("HX-D-307", "Duct wall profile detail", "duct-profile", s, ["DU-01"])


def pods():
    notes = [
        "1. Knuckle pods: stationary fairings round the tilt-gimbal knuckles, from the body side to 15 [.59] short of the duct (the duct"
        " surface stays outside that gap through the full -15° .. +95° tilt range).",
        "2. DU-10F front (on the nose, tilt axis WL 760), DU-10R rear (on the tail boom, tilt axis WL 960); LH shown, RH opposite hand.",
        "3. 1.5 [.059] CFRP QI shell, two halves split on the tilt-axis plane, joggled lap, 8 x M5 to the knuckle cartridge flange;"
        " 12 [.47] bonded flange to the body skin at the root (fillet R 30 flare).",
        "4. Envelope set for the phase 2 gimbal design: knuckle |BL| 305..465 [12.0..18.3], cartridge section <= 260 x 230 [10.2 x 9.1].",
        "5. Moulded in machined Al split moulds TL-KPF / TL-KPR (HX-D-354).",
    ]
    return part_sheet("HX-D-304", "Knuckle pods DU-10F / DU-10R", ["DU-10F", "DU-10R"], None, "FAIR", kit.META["DU-10F"]["material"],
                      "GRAPHITE HX-D-306", notes, "knuckle-pods", each=("front", "plan", "iso"), max_rows=0)


def bullet():
    notes = [
        "1. WG-V40 fin-tip bullet: body of revolution on the fin-tip axis (WL 1410 [55.51]); 1.2 [.047] CFRP QI, two identical halves"
        " split on BL 0 (one mould TL-V40 makes both), 6 x M5 into nutplates on the rear-wing saddle WG-V30.",
        "2. WG-V41 aft position light (white, 140° aft cone, 14 CFR 23.1391) in the tail of the bullet; harness through the fin rear spar.",
        "3. Top of the bullet: anti-collision strobe mounting pad (phase 3 lighting).",
    ]
    return part_sheet("HX-D-305", "Fin-tip bullet WG-V40 + aft light WG-V41", ["WG-V40", "WG-V41"], None, "FAIR", "SEE NOTES",
                      "WHITE HX-D-306", notes, "fin-bullet", each=("stbd", "plan", "iso"), max_rows=0)


def livery():
    s = Sheet("HX-D-306", "Livery + paint specification", "BW-00", "PAINT SYSTEM BELOW", "SEE TABLE", "NTS", tol="REF")
    s.image(os.path.join(REN, "HX-D3_side.png"), 14, 190, 250, 84)
    s.vtitle(139, 186, "LIVERY - SIDE")
    s.image(os.path.join(REN, "HX-D3_top.png"), 14, 112, 250, 70)
    s.vtitle(139, 108, "LIVERY - PLAN")
    rows = [["ZONE", "WHERE (CHARACTER LINE = MASKING LINE)", "FINISH"],
            ["A white", "above the sidepod crease, nose top, deck, boom top, bullet", "Gloss white 2K PU, clear-coat"],
            ["B graphite", "keel, chine bevel, undercut below the crease", "Gloss graphite 2K PU, clear-coat"],
            ["C accent", "22 [.87] band on the upper flank, 4 [.16] above the crease", "Orange 2K PU, masked"],
            ["D gunmetal", "duct shells DU-01, outer faces", "Metallic gunmetal, clear-coat"],
            ["E carbon", "wings, fin, end plates, pylons", "Clear-coat over visible carbon"],
            ["F black", "inlet throats, louvre slots, exit vanes, rotors", "Matt black"]]
    yb = s.table(270, 284, [], rows, title="PAINT ZONES")
    s.notes(270, yb, [
        "1. Masking lines are the CAD character lines (crease, chine) - no free-hand breaks. Accent band fades over the pod-end blends.",
        "2. System: epoxy primer 50 µm, 2K PU base 40 µm, 2K clear 50 µm; total < 0.25 kg/m2. Conductive primer over the copper foil.",
        "3. Registration / race numbers and sponsor areas: on zone A panels only, vinyl, by the operator.",
    ], title="NOTES")
    return finish("HX-D-306", "Livery + paint specification", "livery", s, [])


# ------------------------------------------------------------------ tooling
def tool_index():
    s = Sheet("HX-D-350", "Bodywork tooling index", "TL-BW / DU / KP / V40", "SEE TABLE", "-", "NTS", tol="REF")
    rows = [["TOOL No.", "DESCRIPTION", "MATERIAL", "QTY", "MASS kg [lb]", "DWG"]]
    for pid, m in BJ["tools"].items():
        rows.append([pid, m["name"], m["material"], str(m.get("qty", 1)), "%.0f [%.0f]" % (m["mass_kg"], m["mass_kg"] * 2.2046), kit.DRAWING_OF.get(pid, "-")])
    yb = s.table(14, 284, [], rows, title="TOOL LIST (REV D.3 BODYWORK)")
    route = [["STEP", "OPERATION"],
             ["1", "CNC the sidepod plugs TL-BWP1/2 (board on strongback), seal, polish, scribe the crease and fastener lines"],
             ["2", "Take the upper and lower moulds off each plug, split on the crease; post-cure 180 °C freestanding"],
             ["3", "Lay up BW-20 in the bolted mould pair (skins + core + doublers), vac-bag, oven cure 120 °C"],
             ["4", "Trim, drill the fastener holes from the bonded drill strips, fit grommets; trial fit on the tub"],
             ["5", "Duct shells: inner skin on the mandrel TL-DUK1, core, outer skin, close the 4-segment ring TL-DUM1, cure"],
             ["6", "Pods and bullet: lay both halves in the machined moulds, cure, trim, join on the vehicle"]]
    yb = s.table(14, yb, [], route, title="MOULDING ROUTE")
    return finish("HX-D-350", "Bodywork tooling index", "bodywork-tooling", s, list(BJ["tools"]))


def tool_sheets():
    part_sheet("HX-D-351", "Master plug, sidepod fairing", "TL-BWP1", None, "PLUG", BJ["tools"]["TL-BWP1"]["material"], "SEALED + POLISHED", [
        "1. Master plug of the styled body half over the sidepod length (STA %s .. %s) on a 50 [1.97] table on BL 0; RH plug TL-BWP2"
        " opposite hand." % (fmt(-1359, 0), fmt(1369, 0)),
        "2. Built as 60 [2.36] HD PU tooling-board facing bonded on a welded steel strongback; CNC 5-axis to this STEP; seal, sand to 1200,"
        " polish Ra 0.4 µm. Scribe the crease (= mould split and livery line), the deck / keel joint lines and the stub cut-outs.",
        "3. 4 x Ø20 H7 hardened datum bushes in the table, transferred to both mould halves.",
    ], "sidepod-plug", each=("stbd", "plan", "iso"), max_rows=0)
    part_sheet("HX-D-352", "Layup moulds, sidepod fairing (split on the crease)", ["TL-BWM1U", "TL-BWM1L"], None, "MOULD",
               BJ["tools"]["TL-BWM1U"]["material"], "SEALED + RELEASED", [
                   "1. Female moulds taken off TL-BWP1, split on the horizontal ruled surface through the crease: the parting line lies in the"
                   " character line, so no mould line shows on the painted surface.",
                   "2. Face 12 [.47] CFRP tooling prepreg; split flange 12 [.47] x 120 [4.72] with M12 closing bolts at 150 pitch and"
                   " 2 x Ø10 H7 dowels; egg-crate frames 12 [.47] at 300 [11.81] pitch; post-cure 180 °C freestanding.",
                   "3. Pull directions: upper half up-and-outboard, lower half down-and-outboard (all faces >= 3° draft to the pull).",
               ], "sidepod-moulds", each=("stbd", "front", "iso"), max_rows=0)
    part_sheet("HX-D-353", "Duct-shell ring mould + collapsible mandrel", ["TL-DUM1", "TL-DUK1"], None, "ALM", "6082-T651 Al", "POLISHED", [
        "1. TL-DUM1: 4-segment female ring mould (outer skin, lip and TE), segments split on the 0° / 90° planes, bolted flanges, 2 dowels per joint.",
        "2. TL-DUK1: 6-segment collapsible mandrel for the throat skin; the key segment comes out first, then the others fold inward.",
        "3. Thermal: Al tooling grows 2.1 [.08] on the 1062 throat at 120 °C; the CAD faces are scaled 1/(1+23e-6 x 100) so the cured part"
        " is on size at 20 °C.",
    ], "duct-tools", each=("front", "plan", "iso"), max_rows=0)
    part_sheet("HX-D-354", "Knuckle-pod moulds (machined)", ["TL-KPFU", "TL-KPFL", "TL-KPRU", "TL-KPRL"], None, "ALM", "6082-T651 Al", "POLISHED", [
        "1. Two-half machined moulds split on the tilt-axis plane; 30 [1.18] conformal wall, 20 [.79] split flange, 2 x Ø10 H7 dowels,"
        " M8 clamp bolts at 80 [3.15] pitch. One set per hand (LH shown; RH opposite hand).",
    ], "pod-moulds", each=("front", "plan", "iso"), max_rows=0)
    part_sheet("HX-D-355", "Fin-tip bullet mould", "TL-V40", None, "ALM", "6082-T651 Al", "POLISHED", [
        "1. One machined mould half split on BL 0; the bullet halves are identical (body of revolution), so one mould makes both.",
    ], "bullet-mould", each=("front", "plan", "iso"), max_rows=0)


def run(only=None):
    jobs = [("HX-D-301", sidepod), ("HX-D-302", inlet_glove), ("HX-D-303", duct), ("HX-D-304", pods), ("HX-D-305", bullet), ("HX-D-307", duct_profile),
            ("HX-D-306", livery), ("HX-D-351", tool_sheets), ("HX-D-350", tool_index), ("HX-D-300", ga)]
    for num, f in jobs:
        if only and num not in only:
            continue
        try:
            f()
            print("drew", num, flush=True)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("FAILED", num, e, flush=True)


if __name__ == "__main__":
    run(sys.argv[1:] or None)
