"""HX-D-095 illustrated assembly guide: one page per step, isometric view of the chassis as built so far (earlier
steps grey, this step's parts bold with balloons), with the parts, instructions, torques and inspection for the step."""
import numpy as np

import common as C  # noqa: F401
import kit
from drawlib import RED, Sheet, finish, hlr

DIR, UP = (1.0, -1.15, 0.75), (0, 0, 1)

STEPS = [
    ("Lower cell half + forward bulkheads", ["ST-C01", "ST-C11", "ST-C12", "ST-C13", "ST-C14"],
     ["Set the cured lower cell half in the bonding jig on its datum pads (WL 0, BL 0).",
      "Dry-fit BH1, BH2F, BH2R, BH3 at their stations (±0.5 [.020]); check the gap to the inner skin <= 1 [.039].",
      "Abrade + solvent-wipe; paste-bond the bulkheads; lay 2 angle plies 50 [1.97] wide each face; vacuum + cure.",
      "Close with the upper half (60 [2.36] scarf at WL 760) and second-cure. Shown as one part ST-C01."],
     ["Tap test every bond line", "Station check with the laser tracker"], ""),
    ("Box caps, floor beam, Zylon side panels", ["ST-C25", "ST-C18", "ST-C64"],
     ["Bond the front carry-through box lower cap ST-C25 between BH2F and BH2R; fit the Ti web angles, drill + M6.",
      "Bond the floor cross-beam ST-C18 under the seat position.",
      "Bond the Zylon/CFRP anti-intrusion panels ST-C64 full-area to the cockpit side walls (0.3 [.012] bondline)."],
     ["Lap-shear witness coupons", "Cap bolt count"], "M6: 10 N·m [89 lbf·in]"),
    ("Front knuckle-pad fittings", ["ST-C41-FL", "ST-C41-FR"],
     ["Liquid-shim and bond the Ti pad plates to the solid-laminate knuckle zones (FL, FR).",
      "Bolt the flanges to BH2F / BH2R through the potted M10 inserts.",
      "Line-bore check Ø130 H7 coaxial left/right within 0.1 [.004] with the tilt-axis mandrel."],
     ["Coaxiality of the two front bores", "Torque stripe"], "M10: 45 N·m [398 lbf·in]"),
    ("Rear structure + rear frames", ["ST-C02", "ST-C15", "ST-C16", "ST-C17", "ST-C19", "ST-C20", "ST-C26", "ST-C41-RL", "ST-C41-RR"],
     ["Bond FR1, BH4, FR5F, FR5R, BH6 and the rear box cap ST-C26 into the rear structure (tank bay + tail boom).",
      "Fit the rear knuckle pads in the tail boom (Ø100 bore, tilt axis WL 960), line-bore check of the rear pair.",
      "Join the rear structure to the cell at BH3: 120 [4.72] scarfed lap, paste bond + 2 rows M8."],
     ["Front-to-rear tilt-axis parallelism 0.2 [.008]", "Joint tap test"], "M8: 22 N·m [195 lbf·in]"),
    ("Crash structures", ["ST-C61", "ST-C61F", "ST-C62", "ST-C63", "ST-C65"],
     ["Bolt the crash nose (tube bonded to its 7075 flange) to BH1: 8 x M10 from the footwell into the nut plates.",
      "Bond the Ti cups ST-C63 to the cell sides; insert the side impact tubes ST-C62 (bonded).",
      "Bond the external EA belly plank ST-C65 under the keel (contoured face up), edge-seal."],
     ["Nose flange bolt count 8", "Plank bond tap test"], "M10: 45 N·m [398 lbf·in]"),
    ("Roll structures", ["ST-C23", "ST-C21", "ST-C22", "ST-C23B", "ST-C24"],
     ["Fit the Ti foot doublers and hoop foot fittings ST-C23 to BH3 (6 x M10 each).",
      "Drop the main hoop ST-C21 into the foot sockets (bond + cross pins); fit braces ST-C22 and brace feet ST-C23B.",
      "Fit the front roll structure arch ST-C24 over the front box.",
      "HOOP PROOF TEST T-05 on this assembly before any further fit-out."],
     ["Penetrant check of every weld", "Hoop proof test T-05"], "M10: 45 N·m [398 lbf·in]"),
    ("Seat, harness anchors, pedals", ["ST-C54", "ST-C53", "ST-C51", "ST-C55", "ST-C56"],
     ["Place the 4 EA crush pads ST-C54, then the fitted seat ST-C53 (4 x M8).",
      "Fit the 6 harness anchor lugs ST-C51; proof-load each anchor (T-10).",
      "Fit the pedal box base ST-C55 (4 x M8) and the yaw pedals ST-C56; set for the pilot."],
     ["Anchor proof T-10", "Seat fit with the pilot in kit"], "M8: 22 / M12: 75 N·m [195 / 664 lbf·in]"),
    ("Mass-item mounts + structural hatches", ["ST-C71A", "ST-C71B", "ST-C72", "ST-C73", "ST-C81", "ST-C03", "ST-C04", "ST-C05"],
     ["Fit the tank FIXED (BH3) and SLIDING (BH4) boss mounts, the strap anchors and the battery enclosure.",
      "Fit the skid-strut pick-ups ST-C81. Then install the equipment per the powertrain package (ECO-D1).",
      "Close the structural hatches ST-C03 / ST-C04 / ST-C05 with every M6 fitted (they carry load)."],
     ["Hatch bolt count", "Tank float 8 [.315] at the sliding mount"], "M6: 10 / M10: 45 N·m [89 / 398 lbf·in]"),
    ("Canopy + sidepod fairings", ["ST-C33", "ST-C34", "ST-C32", "ST-C31", "ST-C35"],
     ["Fit the hinge brackets ST-C33 and latch receivers ST-C34; bond the transparency ST-C31 into the frame ST-C32.",
      "Hang the canopy on the ball-lock hinge pins; fit the gas struts; rig the jettison cable to the 4 shoot bolts.",
      "Fit the sidepod fairings ST-C35 (M5 well-nuts). Jettison function test + egress test T-12."],
     ["Jettison pull force 150-250 N", "Egress < 7 s"], "M12 latches: 75 N·m [664 lbf·in]"),
]


def main():
    pages = []
    done = []
    allp = [p for st in STEPS for p in st[1]]
    lo = np.min([kit.bbox(p)[0] for p in allp], axis=0)
    hi = np.max([kit.bbox(p)[1] for p in allp], axis=0)
    o3 = tuple((lo + hi) / 2)
    for i, (title, pids, text, checks, torque) in enumerate(STEPS, 1):
        s = Sheet("HX-D-095", "Illustrated assembly guide", ", ".join(pids)[:60], "SEE ITEM LIST", "-", "1:20",
                  sheet="%d OF %d" % (i, len(STEPS)), tol="ASM")
        vw = None
        if done:
            vw = s.view([kit.solid(p) for p in done], DIR, UP, (130, 175), 1 / 20.0, hidden=False, origin3=o3, poly=True,
                        lw=0.12, color="#aaaaaa", cache="GUIDE:done%d" % i)
        vw = s.view([kit.solid(p) for p in pids], DIR, UP, (130, 175), 1 / 20.0, hidden=False, origin3=o3, poly=True, lw=0.45,
                    cache="GUIDE:new%d" % i)
        for j, p in enumerate(pids):
            cg = kit.META[p]["cg"]
            vw.balloon(tuple(cg), p.replace("ST-", ""), dx=-22 + 11 * (j % 5), dy=34 + 7 * (j % 3), r=5.2, fs=3.4)
        s.text(258, 283, "STEP %d OF %d" % (i, len(STEPS)), fs=11, fontweight="bold", color=RED, va="top")
        s.fit_text(258, 275, 148, 14, title.upper(), sizes=(5.0, 3.5), bold=True)
        rows = [["PART", "DESCRIPTION", "QTY", "DWG"]] + [[p, kit.META[p]["name"], str(kit.META[p].get("qty", 1)), kit.DRAWING_OF.get(p, "-")] for p in pids]
        yb = s.table(258, 259, [20, 86, 8, 22], rows, fs=3.4, rh=3.6)
        yb = s.notes(258, yb, text, title="DO THIS")
        yb = s.notes(258, yb, ["- " + c for c in checks], title="CHECK BEFORE THE NEXT STEP")
        if torque:
            yb = s.notes(258, yb, [torque + " (lubricated, ±10 %)"], title="TORQUE")
        s.notes(258, yb, ["Grey: parts fitted in earlier steps. Bold + balloons: this step. Full item list, torques and bond spec: HX-D-090."],
                title="KEY")
        pages.append(s)
        done += pids
    return finish("HX-D-095", "Illustrated assembly guide", "assembly-guide", pages, allp)


if __name__ == "__main__":
    main()
