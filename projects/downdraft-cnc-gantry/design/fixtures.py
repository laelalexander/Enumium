"""Shop fixtures and gauges used to build the DDT-38 table and the DCG-38 gantry. Each fixture is drawn in its own frame.

F-01  Rail parallel and height gauge (sets the rear X rail to the front reference rail)
F-02  Beam-bracket drilling and squaring fixture (DCG-100F, 7 identical brackets)
F-03  Tube-sheet weld fixture (DDT-206 weldment, keeps the sealing face flat)
F-04  Base-frame weld fixture (DDT-100 on the welding table: corner squares and member stops)
"""
import params as P
from partlib import MP, PR, BUY
from table import pl, X, Y, Z, NX, NY, TS_L, TS_W, FR_L, XMEM_C, XMEM_LEN
import build123d as bd

PARTS = []
AL = "Aluminium 6061-T6"
STL = "Steel ASTM A36"
FIN_AL = "Clear anodise"
FIN_ST = "Black oxide"


def add(p):
    PARTS.append(p)
    return p


def box(lx, ly, lz):
    return lambda: bd.Box(lx, ly, lz, align=(bd.Align.MIN,) * 3)


# ------------------------------------------------------------------------------------------- F-01 rail gauge
SPAN = (P.BEAM_R_Y[0] + P.BEAM_R_Y[1]) / 2 - (P.BEAM_F_Y[0] + P.BEAM_F_Y[1]) / 2       # rail centre to rail centre
G_L = SPAN + 120.0
add(MP("F01-1", "Rail gauge bar", (G_L, 50.0), 25.0,
       holes=[dict(x=60.0 + dx, y=25.0, kind="tap", thread="M6x1.0", depth=14.0, use="pad DCG rail locator F01-2") for dx in (-15.0, 15.0)] +
             [dict(x=60.0 + SPAN + dx, y=25.0, kind="tap", thread="M6x1.0", depth=14.0, use="indicator block F01-3") for dx in (-15.0, 15.0)] +
             [dict(x=G_L / 2, y=25.0, kind="thru", d=12.0, use="hang hole")],
       material=AL + " bar 2 x 1 in [50.8 x 25.4], finished 50 x 25", qty=1, finish=FIN_AL, group="fixture",
       process="Saw, fly-cut both faces on the 1100MX (flat within 0.02 over the length in 2 set-ups), drill and tap",
       notes=["Bottom face is the reference: flat within 0.02 [.0008] over the full length; parallel to the top within 0.03."],
       place=[pl((0, 0, P.RAIL20["h"] + 0.0 + 12.0), X, Y)]))
add(MP("F01-2", "Rail locator pad (reference side)", (40.0, 30.0), 12.0,
       holes=[dict(x=20.0 + dx, y=15.0, kind="cbore", thread="M6", use="to F01-1") for dx in (-15.0, 15.0)],
       pockets=[dict(rect=(10.0, 0.0, 20.0, 30.0), depth=2.0, r=0.0)],
       material="Tool steel O1, hardened 58-60 HRC", qty=1, finish="Ground", group="fixture",
       process="Mill on the 440MX, harden, surface grind the locating faces",
       notes=["The ground side face locates on the reference edge of the front rail; the ground bottom face sits on the rail top."],
       place=[pl((40.0, 10.0, P.RAIL20["h"]), X, Y)]))
add(MP("F01-3", "Indicator holder block", (40.0, 40.0), 20.0,
       holes=[dict(x=20.0 + dx, y=20.0, kind="cbore", thread="M6", use="to F01-1") for dx in (-15.0, 15.0)] +
             [dict(x=20.0, y=32.0, kind="ream", d=8.0, fit="H7", use="indicator stem Ø8 h6")],
       material=AL, qty=1, finish=FIN_AL, group="fixture", process="Mill on the 440MX; ream Ø8 H7; slit to the bore, M4 pinch screw from the side",
       place=[pl((40.0 + SPAN, 5.0, P.RAIL20["h"]), X, Y)]))
add(BUY("F01-B1", "Dial indicator 0.01 mm, 10 mm range, Ø8 stem, flat back", "Mitutoyo 2046AB (or equal)", box(57, 25, 100),
        vendor="Mitutoyo", unit_usd=90, qty=1, group="fixture", place=[pl((40.0 + SPAN + 8.0, 0.0, P.RAIL20["h"] + 45.0), X, Y)]))
add(BUY("F01-B2", "Rail segment stand-in HGR20 (use the machine rails)", "HIWIN HGR20R (machine rail)", box(G_L - 40, 20, 17.5),
        vendor="HIWIN", unit_usd=0, qty=0, group="fixture", place=[]))

# ------------------------------------------------------------------------------------------- F-02 bracket fixture
add(MP("F02-1", "Bracket fixture base plate", (320.0, 260.0), 20.0,
       holes=[dict(x=x, y=y, kind="tap", thread="M8x1.25", depth=16.0, use="toggle clamp / stops") for x in (40.0, 280.0) for y in (40.0, 220.0)] +
             [dict(x=160.0 + dx, y=130.0 + dy, kind="ream", d=10.0, fit="H7", use="dowel Ø10 m6 for the stops") for dx in (-60.0, 60.0) for dy in (-60.0,)] +
             [dict(x=160.0 + dx, y=200.0, kind="tap", thread="M8x1.25", depth=16.0, use="stop block F02-2") for dx in (-60.0, 60.0)] +
             [dict(x=x, y=y, kind="cbore", thread="M10", use="to the mill table T-slots (2 per side)") for x in (20.0, 300.0) for y in (130.0,)],
       material=STL + " plate 3/4 in, blanchard ground 20", qty=1, finish=FIN_ST, group="fixture",
       process="Plasma blank on the 1300PL, grind both faces, machine on the 1100MX",
       place=[pl((0, 0, 0), X, Y)]))
add(MP("F02-2", "Square stop block (upright locator)", (180.0, 60.0), 40.0,
       holes=[dict(x=30.0 + k * 120.0, y=30.0, kind="cbore", thread="M8", use="to F02-1") for k in range(2)] +
             [dict(x=30.0 + k * 120.0, y=15.0, kind="ream", d=10.0, fit="H7", use="dowel") for k in range(2)],
       material=STL, qty=1, finish=FIN_ST, group="fixture", process="Mill on the 1100MX: the locating face square to the base within 0.02",
       place=[pl((70.0, 170.0, 20.0), X, Y)]))
add(MP("F02-3", "Drill bush plate (upright hole pattern)", (140.0, 80.0), 15.0,
       holes=[dict(x=70.0 + dx, y=40.0 + dy, kind="ream", d=15.0, fit="H7", use="slip drill bush Ø15 m6 / Ø11 bore") for dx in (-40.0, 40.0) for dy in (-20.0, 20.0)],
       material="Tool steel O1, hardened 56-58 HRC", qty=1, finish="Ground", group="fixture", process="Mill on the 440MX, harden, jig-grind bush holes",
       notes=["Bush pattern = the DCG-102 upright hole pattern (check against sheet DCG-102 before use)."],
       place=[pl((90.0, 100.0, 60.0), X, Y)]))
add(BUY("F02-B1", "Vertical toggle clamp 227 kg", "DESTACO 247-U (or equal)", box(80, 40, 90), vendor="DESTACO", unit_usd=38, qty=2, group="fixture",
        place=[pl((20.0, 20.0, 20.0), X, Y), pl((260.0, 200.0, 20.0), X, Y)]))

# ------------------------------------------------------------------------------------------- F-03 tube-sheet weld fixture
F3_L, F3_W = TS_L + 160.0, TS_W + 160.0
add(PR("F03-1", "Strongback channel", ("chan", 101.6, 40.1, 4.67), F3_L,
       holes=[dict(x=x, y=0.0, kind="tap", thread="M10x1.5", use="clamp bar F03-2 stud") for x in (40.0, F3_L - 40.0)],
       material="Channel ASTM A36 C4 x 5.4", qty=3, finish="Paint", group="fixture",
       notes=["Shim the three channels to one plane within 0.5 [.02] on the floor before the first use (check with a straightedge)."],
       place=[pl((0.0, 60.0 + k * (F3_W - 120.0) / 2, 0.0), X, Y) for k in range(3)]))
add(PR("F03-2", "Clamp bar", ("flat", 50.8, 12.7), F3_W,
       holes=[dict(x=x, face="top", kind="thru", d=11.0, use="M10 stud") for x in (60.0, F3_W - 60.0)],
       material="Flat bar ASTM A36 2 x 1/2 in", qty=4, finish="Paint", group="fixture",
       notes=["Clamp the tube sheet flat across both ends and both thirds while welding and until cool (below 60 °C)."],
       place=[pl((40.0 + k * (F3_L - 80.0) / 3, 0.0, 101.6 + 3.5), Y, NX) for k in range(4)]))
add(BUY("F03-B1", "Copper backing / chill bar 25 x 6 x 300 (under the spider welds)", "C110 copper bar (McMaster 8964K or equal)", box(300, 25, 6),
        vendor="McMaster-Carr", unit_usd=60, qty=4, group="fixture", place=[]))

# ------------------------------------------------------------------------------------------- F-04 base-frame weld fixture
add(MP("F04-1", "Corner square", [(0, 0), (220, 0), (220, 60), (60, 60), (60, 220), (0, 220)], 12.7,
       holes=[dict(x=30.0, y=y, kind="thru", d=17.5, use="table clamp / 5/8 in bolt") for y in (30.0, 160.0)] +
             [dict(x=160.0, y=30.0, kind="thru", d=17.5, use="table clamp")],
       material=STL + " plate 1/2 in", qty=4, finish=FIN_ST, group="fixture",
       process="Plasma on the 1300PL, mill the two inside locating faces square within 0.05 on the 1100MX",
       place=[pl((-60.0, -60.0, 0), X, Y), pl((FR_L + 60.0, -60.0, 0), Y, NX)]))
add(MP("F04-2", "Cross-member stop block", (80.0, 50.8), 25.0,
       holes=[dict(x=40.0, y=25.4, kind="thru", d=17.5, use="table clamp")],
       material=STL + " flat 1 x 2 in", qty=12, finish=FIN_ST, group="fixture",
       notes=["Place against each cross member face per the base frame weldment (DDT-100) stations; clamp to the table."],
       place=[pl((x - 80.0 / 2 + 25.4 + 40.0, 60.0, 0), X, Y) for x in XMEM_C[:4]]))
add(BUY("F04-B1", "Welding table clamp, 5/8 in system", "Strong Hand / Siegmund 16 mm system clamp (or equal)", box(60, 60, 150),
        vendor="Strong Hand Tools", unit_usd=55, qty=8, group="fixture", place=[]))

FIXTURES = {
    "F-01": ("RAIL PARALLEL AND HEIGHT GAUGE", ["F01-1", "F01-2", "F01-3", "F01-B1"],
             ["Zero the indicator on the rear rail reference edge at one end with the pad on the front (reference) rail; slide the gauge along: hold the rear rail to ±0.02 [.001] while tightening its screws from the zero end.",
              "Swing the indicator tip onto the rear rail top to check rail height difference (target within 0.05 [.002] over the length; shim the beam risers DCG-406 type 0.05 shim stock).",
              "Used on DCG-38 build steps X-3 and X-4."]),
    "F-02": ("BEAM-BRACKET DRILLING AND SQUARING FIXTURE", ["F02-1", "F02-2", "F02-3", "F02-B1"],
             ["Weld the bracket (DCG-100F) with the upright clamped to the stop block F02-2: seat square to the upright within 0.2 [.008].",
              "After welding, drill through the hardened bush plate F02-3 so all 7 brackets carry an identical hole pattern.",
              "Bolt to the 1100MX table through the 2 M10 counterbores."]),
    "F-03": ("TUBE-SHEET WELD FIXTURE", ["F03-1", "F03-2", "F03-B1"],
             ["The three strongback channels are shimmed to one plane; the tube sheet lies sealing face down on them.",
              "Clamp bars at both ends and both thirds; weld the spider bars and locator bars with stitch welds alternating across the sheet.",
              "Leave clamped until below 60 °C; check flatness 2.0 [.08] with a straightedge across each cartridge hole."]),
    "F-04": ("BASE-FRAME WELD FIXTURE", ["F04-1", "F04-2", "F04-B1"],
             ["On a flat welding table (16 mm hole system or clamps): the 4 corner squares hold the long rails; stop blocks fix the cross-member stations.",
              "Tack all joints, check both diagonals equal within 3 [.12], then weld in a balanced sequence.",
              "Caster plates last, with the frame flipped and the plates clamped to a common plane."]),
}


def all_parts():
    return PARTS
