"""DDT-38 downdraft table, built in house: every made part, every bought part, placed in the world frame.
Part numbers DDT-1xx base frame, 2xx cabinet + filter bays, 3xx top (baffle) box, 4xx hood, 5xx blower box, 6xx electrical.
"""
import math
import build123d as bd
import params as P
from partlib import SM, MP, PR, BUY, bolt_row, CLR

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY, NZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def pl(o, xd, yd):
    """placement with local x -> xd, local y -> yd (local z = x cross y)."""
    return (tuple(float(v) for v in o), xd, cross(xd, yd))


STEEL = "Mild steel ASTM A1011 CS type B, HRPO"
FIN_PC = "Powder coat RAL 7012 basalt grey (match the original), 60-80 µm, after all holes and rivnuts"
FIN_PC_IN = "Powder coat RAL 7012 both sides; plenum and bay faces included"
HSS = "HSS ASTM A500 grade B"
ANG = "Angle ASTM A36"
FLAT = "Flat bar ASTM A36"
AL5052 = "Aluminium 5052-H32"
AL6061 = "Aluminium 6061-T6511 / T651"

T14, T12, T11, T10 = P.GA14, P.GA12, P.GA11, P.GA10
Z0F, Z1F = P.FRAME_Z0, P.FRAME_Z1
CY0, CY1 = P.CAB_Y0, P.CAB_Y1
L = P.TOP_L
HALF = L / 2
M6 = dict(kind="thru", d=6.6, use="M6 button head + flange nut / rivnut")
RN6 = dict(kind="rivnut", thread="M6", use="M6 steel rivnut")
RN8 = dict(kind="rivnut", thread="M8", use="M8 steel rivnut")

PARTS = []


def add(p):
    PARTS.append(p)
    return p


# ============================================================================================== DDT-100 base frame weldment
TUBE = ("tube", 50.8, 50.8, 3.05)
XF0 = -P.BLOWER_W                       # frame runs under the blower box too
FR_L = L - XF0                          # 3024
XMEM_C = [XF0 + 25.4, 25.4, 616.0, HALF, 1848.0, L - 25.4]     # cross member centres
XMEM_LEN = (CY1 - CY0) - 2 * 50.8                              # 658.4 between the long rails
CASTER_XC = [XF0 + 90.0, 90.0, 830.0, 1634.0, L - 90.0]        # caster centres (front + rear rail) = 10 casters
FRAME_ZC = (Z0F + Z1F) / 2

# long rails: rivnut holes on top for the plenum floor and the cabinet/blower panels (pitch <= 200)
_rail_holes = [dict(x=x - XF0, face="top", kind="rivnut", thread="M6", use="floor + panel flange") for x in
               sorted(set([round(v, 1) for v in bolt_row(XF0, 0.0, 200, 40) + bolt_row(0.0, HALF, 200, 40) + bolt_row(HALF, L, 200, 40)]))]
add(PR("DDT-101", "Base frame long rail", TUBE, FR_L, holes=_rail_holes, material=HSS + " 2 x 2 x 11 ga [50.8 x 50.8 x 3.05]", qty=2,
       finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((XF0, CY0 + 25.4, FRAME_ZC), X, Y), pl((XF0, CY1 - 25.4, FRAME_ZC), X, Y)]))
add(PR("DDT-102", "Base frame cross member", TUBE, XMEM_LEN,
       holes=[dict(x=x, face="top", kind="rivnut", thread="M6") for x in bolt_row(0, XMEM_LEN, 200, 60)],
       material=HSS + " 2 x 2 x 11 ga", qty=len(XMEM_C), finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((xc, CY0 + 50.8, FRAME_ZC), Y, NX) for xc in XMEM_C]))
_cp = P.CASTER
add(MP("DDT-103", "Caster mounting plate", (114.3, 101.6), P.CASTER_PLATE_T,
       holes=[dict(x=57.15 + sx * 46.05, y=50.8 + sy * 33.35, kind="thru", d=10.3, use="3/8-16 x 1-1/4 hex bolt, gr 5, nyloc") for sx in (-1, 1) for sy in (-1, 1)],
       material="Plate ASTM A36 1/4 in [6.35]", qty=10, finish="(weldment DDT-100)", process="Plasma cut on the 1300PL, drill to size, deburr",
       group="table.frame", sheet="DDT-100",
       place=[pl((xc - 57.15, yc - 50.8, Z0F - P.CASTER_PLATE_T), X, Y) for xc in CASTER_XC for yc in (CY0 + 25.4, CY1 - 25.4)]))
# corner posts (angle) and mid posts (tube), welded to the frame
POST_H = P.CAB_TOP_Z - Z1F
ANGLE2 = ("angle", 50.8, 50.8, 4.76)
add(PR("DDT-104", "Cabinet corner post", ANGLE2, POST_H,
       holes=[dict(x=z, face="leg1", y=12.7 + 4.76, kind="rivnut", thread="M6") for z in bolt_row(0, POST_H, 150, 25)] +
             [dict(x=z, face="leg2", y=12.7 + 4.76, kind="rivnut", thread="M6") for z in bolt_row(0, POST_H, 150, 25)],
       material=ANG + " 2 x 2 x 3/16 [50.8 x 50.8 x 4.76]", qty=4, finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((T14, CY0 + T14, Z1F), Z, X), pl((L - T14, CY0 + T14, Z1F), Z, Y),
              pl((T14, CY1 - T14, Z1F), Z, NY), pl((L - T14, CY1 - T14, Z1F), Z, NX)]))
add(PR("DDT-105", "Cabinet mid post", TUBE, POST_H,
       holes=[dict(x=z, face="front", y=0, kind="rivnut", thread="M6") for z in bolt_row(0, POST_H, 150, 25)],
       material=HSS + " 2 x 2 x 11 ga", qty=2, finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((HALF, CY0 + T14 + 25.4, Z1F), Z, Y), pl((HALF, CY1 - T14 - 25.4, Z1F), Z, NY)]))
MIDBEAM_L = (CY1 - T14 - 50.8) - (CY0 + T14 + 50.8)
add(PR("DDT-106", "Tube-sheet mid beam", TUBE, MIDBEAM_L,
       holes=[dict(x=x, face="top", kind="rivnut", thread="M6", y=sy * 12.7) for x in bolt_row(0, MIDBEAM_L, 160, 40) for sy in (-1, 1)],
       material=HSS + " 2 x 2 x 11 ga", qty=1, finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((HALF, CY0 + T14 + 50.8, P.TUBESHEET_Z - 25.4), Y, NX)]))
# blower-box corner posts
BB_H = P.BLOWER_TOP_Z - Z1F - T14
add(PR("DDT-107", "Blower box corner post", ANGLE2, BB_H,
       holes=[dict(x=z, face="leg1", y=12.7 + 4.76, kind="rivnut", thread="M6") for z in bolt_row(0, BB_H, 150, 25)] +
             [dict(x=z, face="leg2", y=12.7 + 4.76, kind="rivnut", thread="M6") for z in bolt_row(0, BB_H, 150, 25)],
       material=ANG + " 2 x 2 x 3/16", qty=2, finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((XF0 + T14, CY0 + T14, Z1F), Z, X), pl((XF0 + T14, CY1 - T14, Z1F), Z, NY)]))

# ============================================================================================== DDT-200 cabinet
CAB_H = P.CAB_TOP_Z - P.PLENUM_Z0                    # front/rear/end panel height (sit on the plenum floor)
FL20 = 20.0


def flange_holes(Lr, v=12.0, pitch=200.0, end=60.0, spec=None):
    return [(u, v, spec or M6) for u in bolt_row(0, Lr, pitch, end)]


DOOR_Y0 = P.DOOR["z0"] - P.PLENUM_Z0
_front_holes = ([dict(x=12.7, y=y, **M6) for y in bolt_row(0, CAB_H, 150, 25)] +
                [dict(x=HALF - 12.7, y=y, **M6) for y in bolt_row(0, CAB_H, 150, 25)])
_door_cx = HALF / 2
_hinge = [dict(x=_door_cx - P.DOOR["w"] / 2 - 22.0, y=DOOR_Y0 + yy, **RN6) for yy in (55, 95, P.DOOR["h"] - 95, P.DOOR["h"] - 55)]
add(SM("DDT-201", "Cabinet front panel (door opening)", HALF, CAB_H, T14,
       flanges=dict(S=dict(h=FL20, dir="down", holes=flange_holes(HALF)), N=dict(h=FL20, dir="down", holes=flange_holes(HALF))),
       holes=_front_holes + _hinge,
       cutouts=[dict(rect=(_door_cx - P.DOOR["w"] / 2, DOOR_Y0, P.DOOR["w"], P.DOOR["h"]))],
       material=STEEL + " 14 ga [1.90]", qty=2, finish=FIN_PC, group="table.cabinet",
       place=[pl((0, CY0 + T14, P.PLENUM_Z0), X, Z), pl((HALF, CY0 + T14, P.PLENUM_Z0), X, Z)]))
add(SM("DDT-202", "Cabinet rear panel", HALF, CAB_H, T14,
       flanges=dict(S=dict(h=FL20, dir="down", holes=flange_holes(HALF)), N=dict(h=FL20, dir="down", holes=flange_holes(HALF))),
       holes=_front_holes, material=STEEL + " 14 ga [1.90]", qty=2, finish=FIN_PC, group="table.cabinet",
       place=[pl((HALF, CY1 - T14, P.PLENUM_Z0), NX, Z), pl((L, CY1 - T14, P.PLENUM_Z0), NX, Z)]))
END_L = (CY1 - CY0) - 2 * T14
_end_holes = ([dict(x=12.7 + 4.76 - T14 + 2, y=y, **M6) for y in bolt_row(0, CAB_H, 150, 25)] +
              [dict(x=END_L - (12.7 + 4.76 - T14 + 2), y=y, **M6) for y in bolt_row(0, CAB_H, 150, 25)])
OPEN_W, OPEN_H = 656.0, 140.0
add(SM("DDT-203", "Cabinet left end panel (plenum outlet)", END_L, CAB_H, T14,
       flanges=dict(S=dict(h=FL20, dir="up", holes=flange_holes(END_L, pitch=180)), N=dict(h=FL20, dir="up", holes=flange_holes(END_L, pitch=180))),
       holes=_end_holes + [dict(x=END_L / 2 + sx * (OPEN_W / 2 + 22), y=5 + OPEN_H / 2 + dy, **M6) for sx in (-1, 1) for dy in (-45, 45)] +
             [dict(x=END_L / 2 + dx, y=5 + OPEN_H + 22, **M6) for dx in bolt_row(-OPEN_W / 2, OPEN_W / 2, 160, 20)],
       cutouts=[dict(rect=(END_L / 2 - OPEN_W / 2, 5.0 + FL20, OPEN_W, OPEN_H - FL20))],
       material=STEEL + " 14 ga [1.90]", qty=1, finish=FIN_PC, group="table.cabinet",
       place=[pl((0, CY0 + T14, P.PLENUM_Z0), Y, Z)]))
_encl = [dict(x=END_L / 2 + dx, y=dy, **RN6) for dx in (-190.0, 190.0) for dy in (200.0, 500.0)]
add(SM("DDT-204", "Cabinet right end panel", END_L, CAB_H, T14,
       flanges=dict(S=dict(h=FL20, dir="down", holes=flange_holes(END_L, pitch=180)), N=dict(h=FL20, dir="down", holes=flange_holes(END_L, pitch=180))),
       holes=_end_holes + _encl, material=STEEL + " 14 ga [1.90]", qty=1, finish=FIN_PC, group="table.cabinet",
       notes=["4 x M6 rivnuts carry the gantry control enclosure bracket DCG-503 (gantry option); leave them plugged when no gantry is fitted."],
       place=[pl((L, CY0 + T14, P.PLENUM_Z0), Y, Z)]))
# door
DW, DH = P.DOOR["w"] + 40.0, P.DOOR["h"] + 40.0
add(SM("DDT-205", "Filter bay door", DW, DH, T14,
       flanges={e: dict(h=18.0, dir="up") for e in "SNWE"},
       holes=[dict(x=-0.0 + 22.0 - 20.0 + 0.0, y=yy, **dict(kind="thru", d=5.5, use="M5 hinge screw")) for yy in (75, 115, DH - 115, DH - 75)] +
             [dict(x=DW - 45.0, y=DH / 2, kind="thru", d=22.3, use="Southco E3 compression latch, D-cut per maker drawing")],
       material=STEEL + " 14 ga [1.90]", qty=2, finish=FIN_PC, group="table.cabinet",
       notes=["Door gasket: EPDM sponge 12 x 6 mm closed cell, PSA, continuous around the inside face 10 from the edge, joint at the bottom centre.",
              "Hinges: 2 x lift-off steel hinge 50 x 40 leaf, M5 (Southco 97 series class); door must clear the cartridge when swung 100°."],
       place=[pl((_door_cx - DW / 2 + xx, CY0 - 1.0, P.DOOR["z0"] - 20.0), X, Z) for xx in (0.0, HALF)]))
# tube sheets
TS_L = HALF - T14 - 1.5 - 1.5
TS_W = (CY1 - CY0) - 2 * T14 - 3.0
CART_LOCAL = [(P.CART_XS[0] - (T14 + 1.5), P.CART_Y - (CY0 + T14 + 1.5)), (P.CART_XS[1] - (T14 + 1.5), P.CART_Y - (CY0 + T14 + 1.5))]
_ts_holes = ([dict(x=x, y=y, kind="thru", d=216.0, use="cartridge outlet (cartridge ID 212.9)") for x, y in CART_LOCAL] +
             [dict(x=x, y=20.0, **M6) for x in bolt_row(0, TS_L, 200, 40)] + [dict(x=x, y=TS_W - 20.0, **M6) for x in bolt_row(0, TS_L, 200, 40)] +
             [dict(x=20.0, y=y, **M6) for y in bolt_row(0, TS_W, 200, 60)[1:-1]] +
             [dict(x=TS_L - 12.7, y=y, **M6) for y in bolt_row(0, TS_W, 160, 90)[1:-1]])
add(SM("DDT-206", "Tube sheet (bay floor), with spider + flange locator welded", TS_L, TS_W, T10, holes=_ts_holes,
       material=STEEL + " 10 ga [3.42]", qty=2, finish=FIN_PC_IN, group="table.cabinet",
       process="Plasma cut on the 1300PL, weld spider DDT-207 and locator bars DDT-208 (weld fixture F-03), powder coat",
       notes=["Flatness 2.0 [.08] over the full sheet after welding: the cartridge flange gasket seals on it.",
              "Seal the sheet to its ledges with 3 x 12 closed-cell neoprene PSA tape; no daylight between bay and plenum."],
       place=[pl((T14 + 1.5, CY0 + T14 + 1.5, P.TUBESHEET_Z), X, Y),
              pl((L - T14 - 1.5, CY1 - T14 - 1.5, P.TUBESHEET_Z), NX, NY)]))
add(PR("DDT-207", "Cartridge spider bar (welded under the tube-sheet hole)", ("flat", 25.4, 6.35), 216.0 + 30.0, material=FLAT + " 1 x 1/4 [25.4 x 6.35]",
       qty=8, finish="(weldment DDT-206)", group="table.cabinet", sheet="DDT-206",
       notes=["2 per hole, half-lapped at the centre; M12 heavy hex nut DIN 934 cl 8 welded on top at the centre (tie-rod anchor)."],
       place=[pl((P.CART_XS[i] - 123.0 + (0 if k == 0 else 0), P.CART_Y, P.TUBESHEET_Z - 6.35), X if k == 0 else Y, Y if k == 0 else NX)
              for i in range(4) for k in (0,)] +
             [pl((P.CART_XS[i], P.CART_Y - 123.0, P.TUBESHEET_Z - 6.35 - 6.35), Y, NX) for i in range(4)]))
LOC_A, LOC_B = P.CART["flange"][1] + 12.0, P.CART["flange"][0] + 12.0      # 418.4 along Y, 374 along X
add(PR("DDT-208", "Cartridge flange locator bar", ("flat", 25.4, 3.18), LOC_A, material=FLAT + " 1 x 1/8 [25.4 x 3.18]", qty=16,
       finish="(weldment DDT-206)", group="table.cabinet", sheet="DDT-206",
       notes=["4 per cartridge (2 at 418.4 long, 2 at 374.0 long), standing on edge, tack 25 @ 100 both sides; forms the 6 mm clearance box round the 362 x 406.4 flange."],
       place=[pl((P.CART_XS[i] + sx * (LOC_B / 2 + 1.6), P.CART_Y - LOC_A / 2, P.TUBESHEET_Z + T10), Y, Z) for i in range(4) for sx in (-1, 1)]))
# ledge angles under the tube sheet (bolted through the panels)
ANG15 = ("angle", 38.1, 38.1, 3.18)
LEDGE_LONG = HALF - 2 * T14 - 40.0
add(PR("DDT-209", "Tube-sheet ledge angle, long", ANG15, LEDGE_LONG,
       holes=[dict(x=x, face="leg2", y=19.0, kind="thru", d=6.6) for x in bolt_row(0, LEDGE_LONG, 150, 30)] +
             [dict(x=x, face="leg1", y=20.0, kind="rivnut", thread="M6") for x in bolt_row(0, LEDGE_LONG, 200, 40)],
       material=ANG + " 1-1/2 x 1-1/2 x 1/8 [38.1 x 38.1 x 3.18]", qty=4, finish=FIN_PC, group="table.cabinet",
       place=[pl((x0 + 20.0, CY0 + T14, P.TUBESHEET_Z - 3.18), X, Y) for x0 in (0.0, HALF)] +
             [pl((x0 - 20.0, CY1 - T14, P.TUBESHEET_Z - 3.18), NX, NY) for x0 in (HALF, L)]))
LEDGE_END = (CY1 - CY0) - 2 * T14 - 80.0
add(PR("DDT-210", "Tube-sheet ledge angle, end", ANG15, LEDGE_END,
       holes=[dict(x=x, face="leg2", y=19.0, kind="thru", d=6.6) for x in bolt_row(0, LEDGE_END, 150, 30)] +
             [dict(x=x, face="leg1", y=20.0, kind="rivnut", thread="M6") for x in bolt_row(0, LEDGE_END, 200, 60)],
       material=ANG + " 1-1/2 x 1-1/2 x 1/8", qty=2, finish=FIN_PC, group="table.cabinet",
       place=[pl((T14, CY1 - T14 - 40.0, P.TUBESHEET_Z - 3.18), NY, X), pl((L - T14, CY0 + T14 + 40.0, P.TUBESHEET_Z - 3.18), Y, NX)]))
# plenum floor (sits on the frame, under every panel flange)
add(SM("DDT-211", "Plenum floor", HALF, CY1 - CY0, T12,
       holes=[dict(x=x, y=25.4, **M6) for x in bolt_row(0, HALF, 200, 40)] + [dict(x=x, y=CY1 - CY0 - 25.4, **M6) for x in bolt_row(0, HALF, 200, 40)] +
             [dict(x=25.4, y=y, **M6) for y in bolt_row(0, CY1 - CY0, 200, 60)[1:-1]] + [dict(x=616.0, y=y, **M6) for y in bolt_row(0, CY1 - CY0, 200, 60)[1:-1]] +
             [dict(x=HALF - 12.7, y=y, **M6) for y in bolt_row(0, CY1 - CY0, 200, 60)[1:-1]],
       material=STEEL + " 12 ga [2.66]", qty=2, finish=FIN_PC_IN, group="table.cabinet",
       notes=["Bed on 3 x 12 neoprene PSA tape along the frame; the plenum runs under negative pressure (up to -7 in w.c.)."],
       place=[pl((0, CY0, Z1F), X, Y), pl((L, CY1, Z1F), NX, NY)]))
# cartridge tie rod (cut list)
add(PR("DDT-212", "Cartridge tie rod M12", ("round", 12.0), 470.0, material="Threaded rod M12 class 8.8 zinc (DIN 976-1)", qty=4,
       finish="Zinc", process="Saw cut, chamfer both ends 1 x 45°", group="table.cabinet",
       notes=["Screws into the spider nut 15 deep, Loctite 243; carries the clamp knob, a Ø60 x 3 washer and a Ø60 EPDM sealing washer on the cartridge end cap."],
       place=[pl((P.CART_XS[i], P.CART_Y, P.TUBESHEET_Z - 15.0), Z, X) for i in range(4)]))

# ============================================================================================== DDT-300 top (baffle) box
TB_H = P.WORK_Z - P.TOPBOX_Z0            # 124
OPEN_X0, OPEN_X1 = 40.0, HALF - 40.0
OPEN_Y0, OPEN_Y1 = CY0 + 40.0, CY1 - 40.0
_tf_holes = ([dict(x=x, y=12.0, **RN6) for x in bolt_row(0, HALF, 200, 40)] +                         # fascia bottom flange
             [dict(x=x, y=P.TOP_D - 12.0, **RN6) for x in bolt_row(0, HALF, 200, 40)] +                # back wall bottom flange
             [dict(x=x, y=CY0 + T14 + 10.0, **M6) for x in bolt_row(0, HALF, 200, 60)] +               # into the front panel top flange
             [dict(x=x, y=CY1 - T14 - 10.0, **M6) for x in bolt_row(0, HALF, 200, 60)] +
             [dict(x=12.0, y=y, **RN6) for y in bolt_row(0, P.TOP_D, 200, 60)])
add(SM("DDT-301", "Top-box floor (drop opening over the bay)", HALF, P.TOP_D, T11, holes=_tf_holes,
       cutouts=[dict(rect=(OPEN_X0, OPEN_Y0, OPEN_X1 - OPEN_X0, OPEN_Y1 - OPEN_Y0))],
       material=STEEL + " 11 ga [3.04]", qty=2, finish=FIN_PC_IN, group="table.topbox",
       notes=["Overhangs the cabinet 152 [6.0] front and 155 [6.1] back; carries the fascia and the hood.",
              "Drop opening 1152 x 680: dirty air falls through into the filter bay; keep the edges deburred (sparks and grit)."],
       place=[pl((0, 0, P.CAB_TOP_Z), X, Y), pl((L, P.TOP_D, P.CAB_TOP_Z), NX, NY)]))
_fascia_brk = []
for xb in P.BRACKET_XS:
    for k, xx in enumerate((xb - 25.0, xb + 25.0)):
        if 0 < xx < HALF:
            _fascia_brk.append(dict(x=xx, y=TB_H - 45.0, **RN8))
            _fascia_brk.append(dict(x=xx, y=TB_H - 95.0, **RN8))
add(SM("DDT-302", "Front fascia (rim)", HALF, TB_H, T11,
       flanges=dict(N=dict(h=30.0, dir="down"), S=dict(h=25.0, dir="down", holes=flange_holes(HALF, v=13.0, spec=M6))),
       holes=_fascia_brk + [dict(x=x, y=TB_H / 2 - 20, **M6) for x in (12.0, HALF - 12.0)],
       material=STEEL + " 11 ga [3.04]", qty=2, finish=FIN_PC, group="table.topbox",
       notes=["Rim top flange is the front plate stop; the plate front ledge DDT-303 bolts behind it.",
              "Holes for the gantry beam brackets are drilled in every table (plugged with black nylon plugs when no gantry is fitted)."],
       place=[pl((0, T11, P.TOPBOX_Z0), X, Z), pl((HALF, T11, P.TOPBOX_Z0), X, Z)]))
ANG2 = ("angle", 50.8, 50.8, 4.76)
LEDGE_F = L - 2 * T14 - 4.0
add(PR("DDT-303", "Plate ledge angle, front and back", ANG2, LEDGE_F,
       holes=[dict(x=x, face="leg2", y=25.0, kind="thru", d=6.6) for x in bolt_row(0, LEDGE_F, 200, 40)],
       material=ANG + " 2 x 2 x 3/16 [50.8 x 50.8 x 4.76]", qty=2, finish=FIN_PC, group="table.topbox",
       notes=["Top of the horizontal leg is the plate seat: 909.24 [35.797] from the floor. Bolt through the fascia / back wall, M6 x 16 + flange nut, 9 N·m."],
       place=[pl((T14 + 2.0, T11, P.LEDGE_Z - 4.76), X, Y), pl((L - T14 - 2.0, P.TOP_D - T14, P.LEDGE_Z - 4.76), NX, NY)]))
LEDGE_E = P.TOP_D - T11 - T14 - 4.0
add(PR("DDT-304", "Plate ledge angle, end", ANG2, LEDGE_E,
       holes=[dict(x=x, face="leg2", y=25.0, kind="thru", d=6.6) for x in bolt_row(0, LEDGE_E, 200, 40)],
       material=ANG + " 2 x 2 x 3/16", qty=2, finish=FIN_PC, group="table.topbox",
       place=[pl((T14, P.TOP_D - T14 - 2.0, P.LEDGE_Z - 4.76), NY, X), pl((L - T14, T11 + 2.0, P.LEDGE_Z - 4.76), Y, NX)]))
add(PR("DDT-305", "Fascia backing bar (gantry bracket)", ("flat", 38.1, 6.35), 90.0,
       holes=[dict(x=20.0, y=0, kind="tap", thread="M8x1.25"), dict(x=70.0, y=0, kind="tap", thread="M8x1.25")],
       material=FLAT + " 1-1/2 x 1/4", qty=2 * len(P.BRACKET_XS), finish="Zinc", group="table.topbox",
       notes=["2 per bracket, behind the fascia; tapped M8 so the bracket bolts from the front without a second spanner."],
       place=[]))
# plate T-bars
TBAR_L = P.TOP_D - T11 - T14 - 4.0
TBAR_X = [P.GRILLE_X0 + (P.PLATE_W + P.PLATE_GAP) * k - P.PLATE_GAP / 2 for k in (1, 2, 3)]
add(PR("DDT-306", "Plate joint support bar", ("tube", 50.8, 25.4, 3.05), TBAR_L,
       material=HSS + " 1 x 2 x 11 ga [25.4 x 50.8 x 3.05], on edge", qty=3, finish=FIN_PC, group="table.topbox",
       holes=[dict(x=12.0, face="front", y=0, kind="thru", d=6.6, through_both=True), dict(x=TBAR_L - 12.0, face="front", y=0, kind="thru", d=6.6, through_both=True)],
       notes=["Sits on the front and back ledge angles with M6 clip angles; top flush with the ledges (plate seat)."],
       place=[pl((xb, T11 + 2.0, P.LEDGE_Z - 25.4), Y, Z) for xb in TBAR_X]))
# baffle trays
TRAY_L, TRAY_W, TRAY_H = 520.0, 900.0, 50.0
add(SM("DDT-307", "Spark baffle tray", TRAY_L, TRAY_W, T14,
       flanges={e: dict(h=TRAY_H, dir="up") for e in "SNWE"},
       cutouts=[dict(rect=(TRAY_L / 2 - 60.0, -1.0, 120.0, 0.5))],
       material=STEEL + " 14 ga [1.90]", qty=4, finish=FIN_PC_IN, group="table.topbox",
       notes=["Weld the 4 corners (fillet 3 inside, ground) so it holds grit; 38 [1.5] air gap all round between tray and plate opening.",
              "Lift out by the flanges after removing the plate above; empty weekly or when 1/3 full."],
       place=[pl((P.GRILLE_X0 + (P.PLATE_W + P.PLATE_GAP) * k + P.PLATE_W / 2 - TRAY_L / 2, (P.GRILLE_Y0 + P.GRILLE_Y1) / 2 - TRAY_W / 2, P.LEDGE_Z - 25.0 - TRAY_H), X, Y)
              for k in range(4)]))
add(PR("DDT-308", "Baffle tray rail", ("angle", 25.4, 25.4, 3.18), TBAR_L,
       holes=[dict(x=12.0, face="leg2", y=15.0, kind="thru", d=6.6), dict(x=TBAR_L - 12.0, face="leg2", y=15.0, kind="thru", d=6.6)],
       material=ANG + " 1 x 1 x 1/8", qty=8, finish=FIN_PC, group="table.topbox",
       place=[pl((P.GRILLE_X0 + (P.PLATE_W + P.PLATE_GAP) * k + P.PLATE_W / 2 + sx * 180.0, T11 + 2.0, P.LEDGE_Z - 25.0 - TRAY_H - 3.18), Y, NX)
              for k in range(4) for sx in (-1, 1)]))
add(MP("DDT-309", "Perforated top plate", (P.PLATE_W, P.PLATE_D), P.PLATE_T, material=AL5052 + " perforated, 3/16 in [4.76], 1/2 in holes on 11/16 in 60° staggered centres, 48 % open",
       qty=4, finish="Mill finish, deburr both faces", process="Buy perforated sheet 48 x 96 in, shear / saw to size on the 24R (keep a solid margin ≥ 6 [.25] where the pattern allows)",
       mass_density=2.68e-6 * 0.52, group="table.plates",
       notes=["Perforation pattern: holes Ø12.7 [.500] on 17.46 [.6875] staggered centres (60°), open area 48 %, margins as delivered.",
              "Plates are interchangeable; any plate fits any of the 4 bays."],
       place=[pl((P.GRILLE_X0 + (P.PLATE_W + P.PLATE_GAP) * k, P.GRILLE_Y0, P.LEDGE_Z), X, Y) for k in range(4)]))
# rear-beam ledge for the gantry option (bolted to the back wall)
add(PR("DDT-310", "Rear beam seat angle (gantry option)", ("angle", 76.2, 50.8, 6.35), L - 2 * T14 - 4.0,
       holes=[dict(x=xb - T14 - 2.0 + dx, face="leg2", y=30.0, kind="thru", d=9.0) for xb in P.BRACKET_XS for dx in (-25.0, 25.0)] +
             [dict(x=xb - T14 - 2.0, face="leg1", y=40.0, kind="tap", thread="M8x1.25") for xb in P.BRACKET_XS],
       material=ANG + " 3 x 2 x 1/4 [76.2 x 50.8 x 6.35], long leg vertical", qty=1, finish=FIN_PC, group="table.topbox",
       notes=["Fitted only with the gantry: bolts through the back wall above the plate ledge and carries the rear beam brackets.",
              "Top of the horizontal leg at 925.0 [36.417]; shim to the rail-height survey (fixture F-01)."],
       place=[]))

# ============================================================================================== DDT-400 hood
HW_X = L / 4
HW_H = P.HOOD_Z - P.TOPBOX_Z0
add(SM("DDT-401", "Hood back wall panel", HW_X, HW_H, T14,
       flanges=dict(W=dict(h=25.0, dir="up", holes=[(v, 13.0, M6) for v in bolt_row(0, HW_H, 150, 40)]),
                    E=dict(h=25.0, dir="up", holes=[(v, 13.0, M6) for v in bolt_row(0, HW_H, 150, 40)]),
                    S=dict(h=25.0, dir="down", holes=flange_holes(HW_X, v=13.0, pitch=200, spec=M6))),
       holes=[dict(x=x, y=P.LEDGE_Z - 4.76 - P.TOPBOX_Z0 + 25.0, **M6) for x in bolt_row(0, HW_X, 200, 40)] +
             [dict(x=x, y=HW_H - 12.0, **M6) for x in bolt_row(0, HW_X, 200, 40)],
       material=STEEL + " 14 ga [1.90]", qty=4, finish=FIN_PC, group="table.hood",
       notes=["Side flanges point out (to the back) and bolt panel to panel: the seams with bolt rows seen on the original."],
       place=[pl((HW_X * (k + 1), P.TOP_D - T14, P.TOPBOX_Z0), NX, Z) for k in range(4)]))
END_H = HW_H
WING_PROF = [(0, 0), (P.TOP_D, 0), (P.TOP_D, END_H), (P.TOP_D - P.WING_TOP_D, END_H), (0, TB_H + P.WING_FRONT_H)]
add(SM("DDT-402", "End wall + wing (left hand; right hand is the mirror DDT-403)", P.TOP_D, END_H, T14, profile=WING_PROF,
       flanges=dict(S=dict(h=25.0, dir="up", holes=flange_holes(P.TOP_D, v=13.0, pitch=200, spec=M6))),
       holes=[dict(x=P.TOP_D - 25.0, y=y, **M6) for y in bolt_row(0, END_H, 150, 40)] +
             [dict(x=x, y=P.LEDGE_Z - 4.76 - P.TOPBOX_Z0 + 25.0, **M6) for x in bolt_row(T11, P.TOP_D - T14, 200, 40)],
       material=STEEL + " 14 ga [1.90]", qty=1, finish=FIN_PC, group="table.hood",
       notes=["Sloped edge: push-on PVC edge trim (U 10 x 1-2 mm grip, black) full length.",
              "DDT-403 right hand: same blank, mirrored; flange bends the other way."],
       place=[pl((0, 0, P.TOPBOX_Z0), Y, Z)]))
add(SM("DDT-403", "End wall + wing (right hand)", P.TOP_D, END_H, T14, profile=WING_PROF,
       flanges=dict(S=dict(h=25.0, dir="down", holes=flange_holes(P.TOP_D, v=13.0, pitch=200, spec=M6))),
       holes=[dict(x=P.TOP_D - 25.0, y=y, **M6) for y in bolt_row(0, END_H, 150, 40)] +
             [dict(x=x, y=P.LEDGE_Z - 4.76 - P.TOPBOX_Z0 + 25.0, **M6) for x in bolt_row(T11, P.TOP_D - T14, 200, 40)],
       material=STEEL + " 14 ga [1.90]", qty=1, finish=FIN_PC, group="table.hood",
       place=[pl((L, 0, P.TOPBOX_Z0), Y, Z)]))
add(SM("DDT-404", "Hood canopy", HALF, P.CANOPY_D, T14,
       flanges=dict(S=dict(h=30.0, dir="down")),
       holes=[dict(x=x, y=P.CANOPY_D - 12.0, **M6) for x in bolt_row(0, HALF, 200, 40)] +
             [dict(x=x, y=P.CANOPY_D - 330.0, **RN6) for x in (HALF - 600.0, HALF - 100.0)],
       material=STEEL + " 14 ga [1.90]", qty=2, finish=FIN_PC, group="table.hood",
       notes=["2 x M6 rivnuts carry the light hanger DDT-405; the fixture is centred over the table on the joint of the two canopy halves."],
       place=[pl((0, P.TOP_D - P.CANOPY_D, P.HOOD_Z), X, Y), pl((L, P.TOP_D, P.HOOD_Z), NX, NY)]))
add(SM("DDT-405", "Light hanger bracket", 120.0, 60.0, T12, flanges=dict(N=dict(h=40.0, dir="down", holes=[(30.0, 22.0, M6), (90.0, 22.0, M6)])),
       holes=[dict(x=60.0, y=25.0, kind="thru", d=6.6)], material=STEEL + " 12 ga [2.66]", qty=2, finish=FIN_PC, group="table.hood",
       place=[pl((HALF + dx - 60.0, P.LIGHT["y"] - 30.0, P.HOOD_Z - T12), X, Y) for dx in (-500.0, 500.0)]))

# ============================================================================================== DDT-500 blower box
BBX0 = XF0
BB_D = CY1 - CY0
BB_PH = P.BLOWER_TOP_Z - P.PLENUM_Z0 - T14
INLET_Z = 400.0
add(SM("DDT-501", "Blower box side panel (front / rear)", P.BLOWER_W, BB_PH, T14,
       flanges=dict(S=dict(h=FL20, dir="down", holes=flange_holes(P.BLOWER_W, pitch=180)), N=dict(h=FL20, dir="down", holes=flange_holes(P.BLOWER_W, pitch=180))),
       holes=[dict(x=12.7, y=y, **M6) for y in bolt_row(0, BB_PH, 150, 25)] + [dict(x=P.BLOWER_W - 12.0, y=y, **M6) for y in bolt_row(0, BB_PH, 150, 25)] +
             [dict(x=x, y=INLET_Z - P.PLENUM_Z0 - 20.0, **M6) for x in bolt_row(0, P.BLOWER_W, 160, 60)],
       material=STEEL + " 14 ga [1.90], lined inside DDT-511", qty=2, finish=FIN_PC, group="table.blower",
       place=[pl((BBX0, CY0 + T14, P.PLENUM_Z0), X, Z), pl((0.0, CY1 - T14, P.PLENUM_Z0), NX, Z)]))
AF = P.AFTER["face"]
AF_Z0 = 430.0
add(SM("DDT-502", "Blower box outer end panel (after-filter opening)", BB_D - 2 * T14, BB_PH, T14,
       flanges=dict(S=dict(h=FL20, dir="up", holes=flange_holes(BB_D - 2 * T14, pitch=180)), N=dict(h=FL20, dir="up", holes=flange_holes(BB_D - 2 * T14, pitch=180))),
       holes=_end_holes[:0] + [dict(x=x0 + 0.0, y=AF_Z0 - P.PLENUM_Z0 + dy, **RN6) for x0 in ((BB_D - 2 * T14) / 2 - AF[0] / 2 - 15.0, (BB_D - 2 * T14) / 2 + AF[0] / 2 + 15.0)
                                for dy in bolt_row(0, AF[1], 160, 40)],
       cutouts=[dict(rect=((BB_D - 2 * T14) / 2 - AF[0] / 2 + 6.0, AF_Z0 - P.PLENUM_Z0 + 6.0, AF[0] - 12.0, AF[1] - 12.0))],
       material=STEEL + " 14 ga [1.90]", qty=1, finish=FIN_PC, group="table.blower",
       notes=["After-filter holding frame (24 x 24 in, bought) bolts inside on the 8 rivnuts; filter loads from outside, held by 4 spring clips."],
       place=[pl((BBX0, CY0 + T14, P.PLENUM_Z0), Y, Z)]))
add(SM("DDT-503", "Blower box top (removable for motor service)", P.BLOWER_W - 2 * T14, BB_D - 2 * T14, T14,
       flanges={e: dict(h=25.0, dir="down") for e in "SN"},
       holes=[dict(x=x, y=12.0, **M6) for x in bolt_row(0, P.BLOWER_W - 2 * T14, 180, 40)] + [dict(x=x, y=BB_D - 2 * T14 - 12.0, **M6) for x in bolt_row(0, P.BLOWER_W - 2 * T14, 180, 40)],
       material=STEEL + " 14 ga [1.90]", qty=1, finish=FIN_PC, group="table.blower",
       place=[pl((BBX0 + T14, CY0 + T14, P.BLOWER_TOP_Z - T14), X, Y)]))
INL_D = 362.0
add(SM("DDT-504", "Fan inlet deck", P.BLOWER_W - 2 * T14 - 2.0, BB_D - 2 * T14 - 2.0, T10,
       holes=[dict(x=(P.BLOWER_W - 2 * T14 - 2.0) / 2, y=(BB_D - 2 * T14 - 2.0) / 2, kind="thru", d=INL_D, use="inlet cone throat (fan maker's cone, 8 x M8)")] +
             [dict(x=(P.BLOWER_W - 2 * T14 - 2.0) / 2 + 210.0 * math.cos(math.radians(22.5 + 45 * k)),
                   y=(BB_D - 2 * T14 - 2.0) / 2 + 210.0 * math.sin(math.radians(22.5 + 45 * k)), kind="thru", d=9.0, use="M8 inlet cone bolt") for k in range(8)] +
             [dict(x=x, y=12.0, **M6) for x in bolt_row(0, P.BLOWER_W - 2 * T14 - 2.0, 160, 40)] +
             [dict(x=x, y=BB_D - 2 * T14 - 14.0, **M6) for x in bolt_row(0, P.BLOWER_W - 2 * T14 - 2.0, 160, 40)],
       material=STEEL + " 10 ga [3.42]", qty=1, finish=FIN_PC_IN, group="table.blower",
       notes=["Separates the inlet chamber (below, fed from the plenum) from the fan chamber (above). Seal all round with 3 x 12 neoprene.",
              "Inlet cone / wheel overlap and gap per the fan maker's certified drawing: check before drilling the 8 x Ø9 on Ø420 BC."],
       place=[pl((BBX0 + T14 + 1.0, CY0 + T14 + 1.0, INLET_Z - T10), X, Y)]))
CH_L = BB_D - 2 * T14 - 2.0
CH_Z = 463.8                     # channel underside: plate bottom at 565 clears the wheel top (546) by 19
add(PR("DDT-505", "Motor support channel", ("chan", 76.2, 35.8, 4.32), CH_L,
       holes=[dict(x=CH_L / 2 + dy, y=0.0, kind="thru", d=10.5) for dy in (-150.0, 150.0)] +
             [dict(x=x, y=0.0, kind="thru", d=9.0) for x in (15.0, CH_L - 15.0)],
       material="Channel ASTM A36 C3 x 4.1 [76.2 x 35.8 x 4.32]", qty=2, finish=FIN_PC, group="table.blower",
       notes=["Bolts to the front and rear corner-post clips (M8); carries the motor plate on 4 rubber isolators (DDT-B13)."],
       place=[pl((BBX0 + P.BLOWER_W / 2 + sx * 190.0, CY0 + T14 + 1.0, CH_Z), Y, Z) for sx in (-1, 1)]))
MPL = 440.0                      # spans the two channels at x ±190 (isolators on the channel webs)
_ak, _aj = 215.9, 184.15
add(MP("DDT-506", "Motor plate (215TC C-face, shaft down)", (MPL, MPL), 12.7,
       holes=[dict(x=MPL / 2, y=MPL / 2, kind="thru", d=_ak + 0.6, use="C-face pilot AK 8.500 in, clearance +0.6")] +
             [dict(x=MPL / 2 + _aj / 2 * math.cos(math.radians(45 + 90 * k)), y=MPL / 2 + _aj / 2 * math.sin(math.radians(45 + 90 * k)), kind="thru", d=13.5,
                   use="1/2-13 x 1-1/4 hex cap screw gr 5 into the C-face") for k in range(4)] +
             [dict(x=MPL / 2 + sx * 190.0, y=MPL / 2 + sy * 150.0, kind="thru", d=10.5, use="M10 isolator stud") for sx in (-1, 1) for sy in (-1, 1)],
       material="Plate ASTM A36 1/2 in [12.7]", qty=1, finish=FIN_PC, process="Plasma cut on the 1300PL, bore the pilot on the 1100MX (circular interpolate), drill the 8 holes",
       group="table.blower", place=[pl((BBX0 + P.BLOWER_W / 2 - MPL / 2, (CY0 + CY1) / 2 - MPL / 2, CH_Z + 76.2 + 25.0), X, Y)],
       notes=["Pilot bore true to the bolt circle within Ø0.1 [.004]: keeps the overhung wheel concentric with the inlet cone."]))
add(MP("DDT-507", "Plenum-to-blower transition flange", (OPEN_W + 90.0, OPEN_H + 70.0), 3.42,
       holes=[dict(x=45.0 + OPEN_W / 2 + sx * (OPEN_W / 2 + 22), y=OPEN_H / 2 + 35.0 + dy, kind="thru", d=6.6) for sx in (-1, 1) for dy in (-45, 45)],
       material=STEEL + " 10 ga", qty=0, finish=FIN_PC, group="table.blower", place=[]))
PARTS.remove(PARTS[-1])     # the end panel opening bolts straight to the inlet chamber: no separate flange in rev A

# ============================================================================================== DDT-110 overhang rails (carry fascia, hood and the gantry)
HSS43 = ("tube", 76.2, 101.6, 6.35)
OVR_L = L - 2 * T14 - 4.0
OVR_Z1 = P.CAB_TOP_Z
OVR_ZC = OVR_Z1 - 101.6 / 2
OVR_F_YC = T11 + 1.0 + 38.1
OVR_R_YC = P.TOP_D - 38.1 - 1.0
POST_XS = [25.4, HALF, L - 25.4]
_ovr_holes = ([dict(x=xb - T14 - 2.0 + dx, face="front", y=sy * 25.0, kind="thru", d=11.0, through_both=True, use="M10 beam-bracket bolt + crush sleeve (gantry)")
               for xb in P.BRACKET_XS for dx in (-25.0,) for sy in (-1, 1)] +
              [dict(x=x - T14 - 2.0, face="top", kind="thru", d=9.0, use="M8 floor bolt") for x in bolt_row(0, L, 300, 80)])
add(PR("DDT-110", "Front overhang rail", HSS43, OVR_L, holes=_ovr_holes, material=HSS + " 4 x 3 x 1/4 [101.6 x 76.2 x 6.35], 4 in vertical", qty=1,
       finish=FIN_PC, group="table.frame",
       notes=["Carries the fascia, the front of the top-box floor and the gantry front beam brackets. Bolts to the 3 front posts DDT-109 with 2 x M10 each.",
              "Crush sleeves (Ø16 x 1.5 wall tube, cut to the inside height 88.9 [3.500]) at every through-bolt so the tube walls do not dish."],
       place=[pl((T14 + 2.0, OVR_F_YC, OVR_ZC), X, Y)]))
add(PR("DDT-111", "Rear overhang rail", HSS43, OVR_L, holes=[dict(x=xb - T14 - 2.0, face="top", y=12.0, kind="tap", thread="M10x1.5", use="rear beam post (gantry), tapped into a welded nut plate") for xb in P.BRACKET_XS] +
       [dict(x=x - T14 - 2.0, face="top", y=-20.0, kind="thru", d=9.0, use="M8 floor bolt") for x in bolt_row(0, L, 300, 80)],
       material=HSS + " 4 x 3 x 1/4, 4 in vertical", qty=1, finish=FIN_PC, group="table.frame",
       notes=["Carries the back of the top-box floor, the hood back wall and the gantry rear beam posts. Bolts to the 3 rear posts DDT-109.",
              "Under each M10 tapped station weld a 50 x 50 x 10 nut plate inside the top wall (tap through both): 7 stations."],
       place=[pl((T14 + 2.0, OVR_R_YC, OVR_ZC), X, Y)]))
ARM_F = CY0 - (OVR_F_YC - 25.4)
add(PR("DDT-108", "Overhang outrigger arm", TUBE, ARM_F, material=HSS + " 2 x 2 x 11 ga", qty=6, finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       notes=["Welded square to the long rail outer face, all round fillet 4; post DDT-109 welded on its outer end."],
       place=[pl((xc, CY0, FRAME_ZC), NY, X) for xc in POST_XS] + [pl((xc, CY1, FRAME_ZC), Y, NX) for xc in POST_XS]))
POST2_H = (OVR_Z1 - 101.6) - Z1F
add(PR("DDT-109", "Overhang post", TUBE, POST2_H, holes=[dict(x=POST2_H - 6.35, face="front", y=0, kind="tap", thread="M10x1.5", use="cap plate")],
       material=HSS + " 2 x 2 x 11 ga, with 76 x 76 x 6.35 cap plate (2 x M10 to the rail)", qty=6, finish="(weldment DDT-100)", group="table.frame", sheet="DDT-100",
       place=[pl((xc, OVR_F_YC, Z1F), Z, X) for xc in POST_XS] + [pl((xc, OVR_R_YC, Z1F), Z, X) for xc in POST_XS]))
# rear plate ledge with notches for the gantry rear beam posts
for p_ in PARTS:
    if p_.pn == "DDT-303":
        p_.qty = 1
        p_.place = p_.place[:1]
        p_.name = "Plate ledge angle, front"
add(PR("DDT-312", "Plate ledge angle, back (notched for the rear beam posts)", ("angle", 50.8, 50.8, 4.76), LEDGE_F,
       holes=[dict(x=x, face="leg2", y=25.0, kind="thru", d=6.6) for x in bolt_row(0, LEDGE_F, 200, 40)],
       notches=[(L - T14 - 2.0 - xb, 30.0, 28.0) for xb in P.BRACKET_XS],
       material=ANG + " 2 x 2 x 3/16", qty=1, finish=FIN_PC, group="table.topbox",
       notes=["7 notches 30 x 28 [1.18 x 1.10] in the horizontal leg let the gantry rear beam posts through; plates still bear 22 [.87] on the ledge between them."],
       place=[pl((L - T14 - 2.0, P.TOP_D - T14, P.LEDGE_Z - 4.76), NX, NY)]))
for p_ in PARTS:
    if p_.pn == "DDT-204":
        p_.holes.append(dict(x=END_L / 2 + 230.0, y=(P.DOOR["z0"] + 150.0) - P.PLENUM_Z0, kind="thru", d=66.0, use="2-1/2 in dust-shoe hose port into the bay (gantry option), flange 4 x M5"))
        p_.holes += [dict(x=END_L / 2 + 230.0 + 30.0 * sx, y=(P.DOOR["z0"] + 150.0) - P.PLENUM_Z0 + 30.0 * sy, kind="thru", d=5.5) for sx in (-1, 1) for sy in (-1, 1)]
PARTS[:] = [p_ for p_ in PARTS if p_.pn not in ("DDT-305", "DDT-310")]

# ============================================================================================== bought parts (twin geometry to maker data)


def _cart():
    c = P.CART
    s = bd.Pos(0, 0, c["L"] / 2 + c["gasket"]) * (bd.Cylinder(c["od"] / 2, c["L"]) - bd.Cylinder(c["id"] / 2 - 4, c["L"] - 10))
    s = s + bd.Pos(0, 0, c["gasket"] + 1.0) * bd.Box(c["flange"][0], c["flange"][1], 2.0)
    return s


def _caster():
    c = P.CASTER
    s = bd.Pos(0, 0, -6.35 / 2) * bd.Box(c["plate"][0], c["plate"][1], 6.35)
    s = s + bd.Pos(0, 0, -40) * bd.Box(60, 70, 60)
    s = s + bd.Pos(0, -10, -c["h"] + 63.5) * bd.Rot(0, 90, 0) * bd.Cylinder(63.5, 50.8)
    return s


def _motor():
    m = bd.Pos(0, 0, 200) * bd.Cylinder(150, 330) + bd.Pos(0, 0, 25) * bd.Cylinder(_ak / 2 + 20, 50) + bd.Pos(0, 0, -50) * bd.Cylinder(P.MOTOR["shaft_d"] / 2, 100)
    m = m + bd.Pos(0, 0, 395) * bd.Cylinder(140, 60)
    return m


def _wheel():
    d = P.BLOWER["wheel_d"]
    return bd.Pos(0, 0, 70) * (bd.Cylinder(d / 2, 140) - bd.Pos(0, 0, -50) * bd.Cylinder(INL_D / 2 - 15, 60))


def _cone():
    return bd.Pos(0, 0, 40) * (bd.Cone(INL_D / 2 + 50, INL_D / 2 - 10, 80) - bd.Cone(INL_D / 2 + 40, INL_D / 2 - 18, 80.1))


def _afilter():
    return bd.Box(P.AFTER["depth"], AF[0], AF[1])


def _starter():
    return bd.Box(305.0, 254.0, 152.0)


def _light():
    return bd.Box(P.LIGHT["L"], P.LIGHT["w"], P.LIGHT["h"])


def _knob():
    return bd.Cylinder(30, 30)


add(BUY("DDT-B01", "Filter cartridge 12.75 OD x 8.38 ID x 16 in, open end with 14.25 x 16 in flange, closed end with centre hole, FR nanofibre MERV 15, ~180 ft²",
        "S-3X8-16NF13 (OEM no.); replacement: Filter Professor / DAMN filters", _cart, vendor="Filter Professor", unit_usd=122, qty=4, group="table.filters",
        notes=["Stands flange-down on the tube sheet, open end into the plenum; held by tie rod DDT-212 + knob DDT-B02."],
        place=[pl((P.CART_XS[i], P.CART_Y, P.TUBESHEET_Z + T10), X, Y) for i in range(4)]))
add(BUY("DDT-B02", "Star knob M12 female, Ø63, steel insert (cartridge hold-down)", "KIPP K0153.1612 / McMaster 6178K73 class", _knob, vendor="McMaster-Carr", unit_usd=9,
        qty=4, group="table.filters", place=[pl((P.CART_XS[i], P.CART_Y, P.TUBESHEET_Z + T10 + P.CART["L"] + P.CART["gasket"] + 3), X, Y) for i in range(4)]))
add(BUY("DDT-B03", "Swivel caster 5 x 2 in, total-lock brake, polyurethane on cast iron, 1200 lb, 6-1/2 in overall height, 4 x 4-1/2 in plate",
        "Albion 16XS05201SB (confirm)", _caster, vendor="Albion / Zoro", unit_usd=95, qty=10, group="table.frame",
        place=[pl((xc, yc, Z0F - P.CASTER_PLATE_T), X, Y) for xc in CASTER_XC for yc in (CY0 + 25.4, CY1 - 25.4)]))
add(BUY("DDT-B04", "Motor 10 HP 2-pole, 460 V 3-ph 60 Hz, 215TC C-face footless, TEFC, premium efficiency, FLA 11.9 A",
        "WEG 01036ET3E215TC-W22 (C-face footless variant; confirm suffix with the distributor)", _motor, vendor="WEG distributor", unit_usd=1450, qty=1,
        group="table.blower", place=[pl((BBX0 + P.BLOWER_W / 2, (CY0 + CY1) / 2, CH_Z + 76.2 + 25.0 + 12.7), X, Y)]))
add(BUY("DDT-B05", "Plug fan wheel 13.5 in backward-curved, Arrangement 4, bushing to 1-3/8 in shaft, balanced G2.5 at 3505 rpm",
        "Twin City Fan BCPL-135 Arr. 4 (wheel + inlet cone)", _wheel, vendor="Twin City Fan rep", unit_usd=1800, qty=1, group="table.blower",
        place=[pl((BBX0 + P.BLOWER_W / 2, (CY0 + CY1) / 2, INLET_Z + 6.0), X, Y)]))
add(BUY("DDT-B06", "Inlet cone for BCPL-135 (spun steel, 8 x M8 flange)", "Twin City Fan (with DDT-B05)", _cone, vendor="Twin City Fan rep", unit_usd=0, qty=1,
        group="table.blower", place=[pl((BBX0 + P.BLOWER_W / 2, (CY0 + CY1) / 2, INLET_Z - 40.0), X, Y)]))
add(BUY("DDT-B07", "After-filter: rigid box 24 x 24 x 12 in MERV 14 + aluminium mesh 24 x 24 x 2 in spark pre-filter, in a 24 x 24 holding frame",
        "AAF VariCel VXL 24x24x12 MERV 14 / Camfil Durafil ES3 + holding frame type 8", _afilter, vendor="AAF / Camfil / Grainger", unit_usd=210, qty=1,
        group="table.blower", place=[pl((BBX0 + T14 + P.AFTER["depth"] / 2, (CY0 + CY1) / 2, AF_Z0 + AF[1] / 2), X, Y)]))
add(BUY("DDT-B08", "Starter enclosure NEMA 12, 12 x 10 x 6 in, with combination starter (see ELE sheets)", "nVent Hoffman A-12106CHNF + parts list DDT-E", _starter,
        vendor="nVent Hoffman", unit_usd=180, qty=1, group="table.electrical",
        place=[pl((230.0, CY0 - 76.0, 620.0), X, Y)]))
add(BUY("DDT-B09", "LED vapour-tight 4 ft fixture 120 V 40 W IP65", "Lithonia FEM L48 4000LM LPAFL MD MVOLT 40K 80CRI (or equal)", _light,
        vendor="Lithonia / Grainger", unit_usd=110, qty=1, group="table.hood",
        place=[pl((HALF, P.LIGHT["y"], P.HOOD_Z - 40.0 - P.LIGHT["h"] / 2), X, Y)]))


def all_parts():
    return PARTS


if __name__ == "__main__":
    tot = 0
    for p in PARTS:
        try:
            m = p.mass() * max(1, len(p.place) or p.qty)
        except Exception as e:
            m = -1
            print("ERR", p.pn, e)
        tot += max(m, 0)
        print(f"{p.pn:9s} {p.kind:3s} qty {p.qty:2d} placed {len(p.place):2d}  {m:7.1f} kg  {p.name}")
    print("total kg", round(tot, 1))
