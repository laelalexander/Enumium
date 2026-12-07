"""DCG-38 CNC router gantry for the DDT-38 table. Part numbers:
DCG-1xx beams + brackets, 2xx X carriages + uprights + X drive, 3xx bridge, 4xx Y carriage + Z axis + spindle, 5xx electrical / cable management,
6xx work holding, B-xx bought.
World frame as the table (params.py). The gantry moves along X; the bridge spans Y; the spindle carriage rides on the bridge's +X face.
"""
import math
import build123d as bd
import params as P
from partlib import SM, MP, PR, BUY, bolt_row
from table import pl, X, Y, Z, NX, NY, NZ, OVR_F_YC, OVR_R_YC, OVR_ZC, OVR_Z1

AL = "Aluminium 6061-T651 plate"
AL_FIN = "Clear anodise type II, 10 µm (or bead blast + clear coat)"
STL = "Steel ASTM A36 plate"
STL_FIN = "Powder coat RAL 9005 black"
ALD = 2.70e-6

PARTS = []


def add(p):
    PARTS.append(p)
    return p


BF0, BF1 = P.BEAM_F_Y
BR0, BR1 = P.BEAM_R_Y
BZ0, BZ1 = P.BEAM_Z0, P.BEAM_Z1
RF, RR = P.RAIL_F_Y, P.RAIL_R_Y
BLK_TOP = P.BLOCK_TOP_Z
BEAM_X0 = P.GA14 + 2.0
BEAM_L = P.BEAM["L"]

# ============================================================================================== DCG-100 beams and brackets


def _beam(L_, w, h):
    s = bd.Pos(L_ / 2, 0, 0) * bd.Box(L_, w, h)
    for zc in ([-h / 2 + 20 + 40 * k for k in range(int(h / 40))]):
        for sy in (-1, 1):
            s = s - bd.Pos(L_ / 2, sy * (w / 2 - 2.0), zc) * bd.Box(L_ * 1.01, 6.0, 8.2)
    for yc in ([-w / 2 + 20 + 40 * k for k in range(int(w / 40))]):
        for sz in (-1, 1):
            s = s - bd.Pos(L_ / 2, yc, sz * (h / 2 - 2.0)) * bd.Box(L_ * 1.01, 8.2, 6.0)
    return s


add(BUY("DCG-101", "X beam, aluminium T-slot 40 x 80, 8 mm slot, precision cut to 2456.2 [96.70], ends square ±0.1, both ends tapped M8 x 20 (core)",
        "Misumi HFS8-4080-2456-TPW-TPW (or 80/20 40-4080 cut + tap)", lambda: bd.Rot(0, 0, 0) * _beam(BEAM_L, 40.0, 80.0), vendor="Misumi", unit_usd=140, qty=2,
        group="gantry.beams", mass_density=2.70e-6,
        notes=["Rail HGR20 sits in the top slot on M5 drop-in T-nuts at 60 pitch; rack on the side face on M6 T-nuts."],
        place=[pl((BEAM_X0, (BF0 + BF1) / 2, (BZ0 + BZ1) / 2), X, Y), pl((BEAM_X0, (BR0 + BR1) / 2, (BZ0 + BZ1) / 2), X, Y)]))
# front bracket weldment: vertical plate (fascia + overhang rail), seat plate under the beam, gusset
FB_T = 12.0
FB_W = 80.0
FB_Z0 = OVR_ZC - 50.0
FB_H = BZ0 - FB_Z0                    # vertical plate height up to the beam bottom
_fv_holes = ([dict(x=FB_W / 2 + dx, y=(P.TOPBOX_Z0 + (P.WORK_Z - P.TOPBOX_Z0) - 45.0) - FB_Z0, kind="thru", d=9.0, use="M8 x 25 SHCS into fascia rivnut") for dx in (-25.0, 25.0)] +
             [dict(x=FB_W / 2 + dx, y=(P.TOPBOX_Z0 + (P.WORK_Z - P.TOPBOX_Z0) - 95.0) - FB_Z0, kind="thru", d=9.0, use="M8 x 25 SHCS into fascia rivnut") for dx in (-25.0, 25.0)] +
             [dict(x=FB_W / 2 - 25.0, y=(OVR_ZC + sz * 25.0) - FB_Z0, kind="thru", d=11.0, use="M10 x 130 hex bolt through the overhang rail + crush sleeve") for sz in (-1, 1)])
add(MP("DCG-102", "Front beam bracket, upright plate", (FB_W, FB_H), FB_T, holes=_fv_holes, material=STL + " 1/2 in [12.0 ground]", qty=7, finish=STL_FIN,
       process="Plasma cut on the 1300PL, drill on the 1100MX in fixture F-02, weld to DCG-103/104 (weldment DCG-100F)", sheet="DCG-100F", group="gantry.beams",
       place=[pl((xb - FB_W / 2, -FB_T, FB_Z0), X, Z) for xb in P.BRACKET_XS]))
SEAT_D = (BF1 - BF0) + 22.0
add(MP("DCG-103", "Front beam bracket, seat plate", (FB_W, SEAT_D), 10.0,
       holes=[dict(x=FB_W / 2 + dx, y=SEAT_D - 22.0 - 20.0, kind="thru", d=9.0, use="M8 x 20 SHCS into a T-nut in the beam's bottom slot") for dx in (-20.0, 20.0)],
       material=STL + " 3/8 in [10]", qty=7, finish=STL_FIN, sheet="DCG-100F", group="gantry.beams",
       notes=["Top face machined after welding: flat 0.05 [.002], height to the upright's hole row ±0.05 (fixture F-02). Shim stock under the beam for final height (survey F-01)."],
       place=[pl((xb - FB_W / 2, -FB_T - (SEAT_D - FB_T) + 0.0, BZ0 - 10.0), X, Y) for xb in P.BRACKET_XS]))
add(MP("DCG-104", "Front beam bracket, gusset", [(0, 0), (SEAT_D - FB_T, 0), (0, 90.0)], 8.0, material=STL + " 5/16 in [8]", qty=7, finish=STL_FIN,
       sheet="DCG-100F", group="gantry.beams",
       place=[pl((xb + 4.0, -FB_T, BZ0 - 10.0), NY, NZ) for xb in P.BRACKET_XS]))
# rear posts: flat bar 25 x 50, from the rear overhang rail top (through the floor) to under the rear beam
RP_Z0 = OVR_Z1 + P.TOPFLOOR_T
RP_H = BZ0 - RP_Z0
add(PR("DCG-105", "Rear beam post", ("flat", 50.0, 25.0), RP_H,
       holes=[dict(x=RP_H - 15.0, y=0.0, kind="thru", d=9.0, use="M8 SHCS into a T-nut in the rear beam's bottom slot")],
       material="Bar ASTM A36 1 x 2 in [25.4 x 50.8] cold finished", qty=7, finish=STL_FIN,
       process="Saw on the AF50, face both ends square on the 1100MX (length ±0.05), tap the bottom end M10 x 25, drill the top tab",
       notes=["Bottom end tapped M10 x 1.5 x 25 deep: bolts up through the rear overhang rail station (from below, M10 x 40 SHCS) with the top-box floor clamped between.",
              "A 50 x 60 x 10 top tab is welded on (DCG-105T) to carry the beam; final height by shim to the survey."],
       group="gantry.beams", place=[pl((xb, (BR0 + BR1) / 2 + 3.0, RP_Z0), Z, X) for xb in P.BRACKET_XS]))
add(MP("DCG-106", "Beam end stop with bumper", (40.0, 60.0), 12.0, holes=[dict(x=20.0, y=15.0, kind="cbore", d=9.0, cb=15.0, cbd=8.6),
       dict(x=20.0, y=45.0, kind="tap", thread="M8x1.25", use="polyurethane bumper Ø30 x 25, M8 stud")],
       material=AL, qty=4, finish=AL_FIN, mass_density=ALD, group="gantry.beams",
       notes=["Screws into the beam's end core thread (M8); bumper stops the carriage 30 [1.18] before the rail end."],
       place=[pl((BEAM_X0 - 12.0, y0 - 20.0, BZ0 + 10.0), Y, Z) for y0 in ((BF0 + BF1) / 2, (BR0 + BR1) / 2)] +
             [pl((BEAM_X0 + BEAM_L + 12.0, y0 + 20.0, BZ0 + 10.0), NY, Z) for y0 in ((BF0 + BF1) / 2, (BR0 + BR1) / 2)]))

# ============================================================================================== DCG-200 X carriages, uprights, X drive
CP_L, CP_W, CP_T = 260.0, 150.0, 20.0             # X carriage plate (on 2 blocks)
BLK_PITCH = 150.0                                  # block spacing along X
PIN_F_Y = BF0 - 17.0 - (P.RACK["h"] - P.RACK["pitch_line"]) - P.PINION["pd"] / 2 + 1.5     # pinion axis, front (rack on the outer face)
PIN_R_Y = BR0 + 17.0 - 1.5 + 0.0 - (P.RACK["h"] - P.RACK["pitch_line"]) - P.PINION["pd"] / 2  # placeholder overwritten below
RACK_Z0, RACK_Z1 = BZ0 + 51.0, BZ0 + 68.0
# front: rack teeth face -Y on the outer face of the front beam
RACK_F_BACK = BF0
PIN_F_Y = RACK_F_BACK - P.RACK["pitch_line"] - P.PINION["pd"] / 2
# rear: rack teeth face -Y (towards the work) on the inner face of the rear beam
RACK_R_BACK = BR0
PIN_R_Y = RACK_R_BACK - P.RACK["pitch_line"] - P.PINION["pd"] / 2
CTR = 122.6                                        # HTD 5M belt centre distance for 425 mm belt 18T/54T (computed in docs)
GX0 = 600.0                                        # gantry X position used in the assembled views (carriage centre)


def cp_holes(pin_y_local):
    h = []
    for bx in (-BLK_PITCH / 2, BLK_PITCH / 2):
        for dx in (-P.BLK20["mount"][1] / 2, P.BLK20["mount"][1] / 2):
            for dy in (-P.BLK20["mount"][0] / 2, P.BLK20["mount"][0] / 2):
                h.append(dict(x=CP_L / 2 + bx + dx, y=CP_W / 2 + dy, kind="cbore", d=5.5, cb=10.0, cbd=5.4, side="top", use="M5 x 20 SHCS 12.9 into block, 9 N·m"))
    h.append(dict(x=CP_L / 2, y=pin_y_local, kind="thru", d=30.0, use="pinion shaft housing spigot Ø30 H8"))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        h.append(dict(x=CP_L / 2 + 30.0 * math.cos(a), y=pin_y_local + 30.0 * math.sin(a), kind="tap", thread="M6x1.0", use="housing DCG-204, 4 x M6 x 20"))
    for dx in (-80.0, -40.0, 40.0, 80.0):
        h.append(dict(x=CP_L / 2 + dx, y=CP_W - 15.0 if pin_y_local < CP_W / 2 else 15.0, kind="tap", thread="M8x1.25", use="upright DCG-202, M8 x 30"))
    for dx in (CTR - 15.0, CTR + 15.0):
        h.append(dict(x=CP_L / 2 - dx if False else CP_L / 2 + 0.0, y=0.0, kind="thru", d=1.0)) if False else None
    return h


# carriage plate local frame: x along world X, y along world Y, origin at its low-X / low-Y corner
CPF_Y0 = RF - CP_W / 2 - 25.0                      # front carriage plate overhangs outwards (towards -Y) for the pinion
CPR_Y0 = RR - CP_W / 2 + 25.0 - 50.0
add(MP("DCG-201", "X carriage plate", (CP_L, CP_W), CP_T, holes=cp_holes(25.0), material=AL + " 3/4 in [20 finished]", qty=2, finish=AL_FIN, mass_density=ALD,
       process="Saw on the AF50, face to 20.0 on the 1100MX, drill/tap/counterbore in fixture F-02; front and rear plates are the same part (rear turned 180°)",
       notes=["Block mounting face flat 0.02 [.0008]; the 8 block counterbores true position Ø0.05 to datum A (bottom face) and B/C (edges).",
              "Pinion housing spigot bore Ø30 H8 (+0.033/0) true position Ø0.03 to the block pattern: sets the pinion's mesh with the rack."],
       group="gantry.x", place=[pl((GX0 - CP_L / 2, PIN_F_Y - 25.0, BLK_TOP), X, Y), pl((GX0 + CP_L / 2, PIN_R_Y + 25.0, BLK_TOP), NX, NY)]))
UP_W, UP_H, UP_T = 230.0, 300.0, 20.0
BRIDGE_Z0 = BLK_TOP + CP_T + 110.0
BRIDGE_Z1 = BRIDGE_Z0 + P.BRIDGE["h"]
UP_Z0 = BLK_TOP + CP_T
UP_H = BRIDGE_Z1 + 10.0 - UP_Z0
_up_holes = ([dict(x=UP_W / 2 + dx, y=0.0, kind="thru", d=1.0) for dx in ()] +
             [dict(x=UP_W / 2 + sx * 20.0, y=(BRIDGE_Z0 + P.BRIDGE["h"] / 2 + sz * 60.0) - UP_Z0, kind="cbore", d=9.0, cb=15.0, cbd=8.6, use="M8 x 30 SHCS into the bridge end core thread")
              for sx in (-1, 1) for sz in (-1, 1)] +
             [dict(x=UP_W / 2 + dx, y=15.0, kind="thru", d=9.0, use="M8 to the carriage plate (from the side, through foot block)") for dx in ()])
add(MP("DCG-202", "Gantry upright", (UP_W, UP_H), UP_T,
       holes=_up_holes + [dict(x=UP_W / 2 - 40.0 + 0.0, y=UP_H - 30.0, kind="tap", thread="M6x1.0", use="Y cable chain bracket"),
                          dict(x=UP_W / 2 + 40.0, y=UP_H - 30.0, kind="tap", thread="M6x1.0", use="Y cable chain bracket")] +
             [dict(x=UP_W / 2 + dx, y=10.0, kind="thru", d=1.0) for dx in ()],
       pockets=[dict(rect=(30.0, 30.0, UP_W - 60.0, (BRIDGE_Z0 - UP_Z0) - 50.0), depth=10.0)],
       material=AL + " 3/4 in [20]", qty=2, finish=AL_FIN, mass_density=ALD,
       notes=["Bottom edge machined square to the faces 0.02; sits on the carriage plate and is held by 4 x M8 x 35 SHCS up through the plate into tapped holes in the edge (M8 x 25 deep)",
              "Weight-relief pocket 10 deep on the outer face (fillet R6)."],
       group="gantry.x", place=[pl((GX0 - UP_W / 2, BF0 + 5.0, UP_Z0), X, Z), pl((GX0 + UP_W / 2, BR1 - 5.0, UP_Z0), NX, Z)]))
# pinion shaft + housing (shared by X front, X rear and Y)
SH_L = 160.0
add(PR("DCG-203", "Pinion shaft (X and Y drives)", ("round", 17.0), SH_L, material="4140 pre-hard 28-32 HRC, Ø3/4 in bar", qty=3, finish="Black oxide",
       process="Turn on the 8L between centres: Ø15 k6 bearing seats, Ø14 h7 pinion and pulley seats, 2 keyways 5 x 3 (mill on the 440), M6 end tap",
       notes=["Ø15 k6 (+0.012/+0.001) seats for 6202-2RS (bore 15); Ø14 h7 (0/-0.018) for pinion (bore 14 H7, key 5) and pulley (bore 14, key 5).",
              "Lengths from the pinion end: pinion 0-20, shoulder, bearing 1 at 38-49, spacer, bearing 2 at 89-100, pulley 112-140, M6 x 12 end tap for the retaining washer."],
       group="gantry.x", place=[pl((GX0, PIN_F_Y, RACK_Z0 - 2.0), Z, X), pl((GX0, PIN_R_Y, RACK_Z0 - 2.0), Z, X)]))
HS = 70.0
add(MP("DCG-204", "Pinion shaft bearing housing", (HS, HS), 60.0,
       holes=[dict(x=HS / 2, y=HS / 2, kind="ream", d=35.0, fit="H7", use="2 x 6202-2RS (OD 35), circlip DIN 472 35 at the top"),
              *[dict(x=HS / 2 + 30.0 * math.cos(math.radians(45 + 90 * k)), y=HS / 2 + 30.0 * math.sin(math.radians(45 + 90 * k)), kind="cbore", d=6.6, cb=11.0, cbd=6.5)
                for k in range(4)]],
       material="Aluminium 6061-T6511 bar 3 x 3 in", qty=3, finish=AL_FIN, mass_density=ALD,
       process="Saw on the AF50, mill square on the 1100MX, bore Ø35 H7 through in one set-up with the spigot Ø30 f7 x 6 (one op: concentric 0.01)",
       notes=["Bore Ø35.000 H7 (+0.025/0) for 2 x 6202-2RS, spacer tube 15.2 ID x 19 OD x 40 between them; circlip groove DIN 472-35 at 2.0 from the top.",
              "Spigot Ø30 f7 (-0.020/-0.041) x 6 long locates in the carriage plate's Ø30 H8 bore."],
       group="gantry.x", place=[pl((GX0 - HS / 2, PIN_F_Y - HS / 2, BLK_TOP + CP_T), X, Y), pl((GX0 - HS / 2, PIN_R_Y - HS / 2, BLK_TOP + CP_T), X, Y)]))
MM_L, MM_W = 150.0, 110.0
MOT_Z = BLK_TOP + CP_T + 60.0 + 40.0
add(MP("DCG-205", "Drive motor plate (NEMA 34, slotted for belt tension)", (MM_L, MM_W), 12.0,
       holes=[dict(x=MM_L / 2, y=MM_W / 2, kind="thru", d=P.NEMA34["pilot"] + 0.5, use="NEMA 34 pilot Ø73.0 + 0.5")],
       slots=[(MM_L / 2 + sx * P.NEMA34["bolt_sq"] / 2 - 6.0, MM_W / 2 + sy * P.NEMA34["bolt_sq"] / 2, MM_L / 2 + sx * P.NEMA34["bolt_sq"] / 2 + 6.0, MM_W / 2 + sy * P.NEMA34["bolt_sq"] / 2, 6.6)
              for sx in (-1, 1) for sy in (-1, 1)] +
             [(10.0, 15.0, 34.0, 15.0, 9.0), (10.0, MM_W - 15.0, 34.0, MM_W - 15.0, 9.0)],
       material=AL + " 1/2 in [12]", qty=3, finish=AL_FIN, mass_density=ALD,
       notes=["Motor screws M6 x 20 + washers in 4 slots (±6 [.24] belt take-up); 2 slots Ø9 x 24 bolt the plate to its stand-offs DCG-206 (M8).",
              "Belt tension: 5M-425-15 belt, deflect 2.6 [.10] at mid-span under 15 N [3.4 lbf] (Gates method)."],
       group="gantry.x", place=[pl((GX0 + CTR - MM_L / 2, PIN_F_Y - MM_W / 2, MOT_Z), X, Y), pl((GX0 + CTR - MM_L / 2, PIN_R_Y - MM_W / 2, MOT_Z), X, Y)]))
add(PR("DCG-206", "Motor plate stand-off", ("round", 25.0), MOT_Z - (BLK_TOP + CP_T), material="Aluminium 6061-T6511 Ø1 in bar", qty=6, finish=AL_FIN,
       process="Saw, face to length ±0.05 on the 8L, tap M8 x 20 both ends", mass_density=ALD, group="gantry.x",
       place=[pl((GX0 + CTR - MM_L / 2 + 22.0, PIN_F_Y + sy * 40.0, BLK_TOP + CP_T), Z, X) for sy in (-1, 1)] +
             [pl((GX0 + CTR - MM_L / 2 + 22.0, PIN_R_Y + sy * 40.0, BLK_TOP + CP_T), Z, X) for sy in (-1, 1)]))
add(MP("DCG-207", "Home switch flag", (60.0, 25.0), 3.0, holes=[dict(x=10.0, y=12.5, kind="thru", d=5.5), dict(x=30.0, y=12.5, kind="thru", d=5.5)],
       material="Steel 1/8 in [3] (inductive target)", qty=3, finish="Zinc", process="Plasma cut on the 1300PL, drill", group="gantry.x",
       place=[]))
add(MP("DCG-208", "Home switch bracket (M12 sensor)", (50.0, 40.0), 5.0, holes=[dict(x=25.0, y=25.0, kind="thru", d=12.5, use="M12 inductive sensor, 2 jam nuts"),
       dict(x=10.0, y=8.0, kind="thru", d=6.6), dict(x=40.0, y=8.0, kind="thru", d=6.6)],
       material="Aluminium 6061 3/16 in [5]", qty=4, finish=AL_FIN, mass_density=ALD, group="gantry.x", place=[]))

# ============================================================================================== DCG-300 bridge
BR_L = (BR1 - 5.0 - UP_T) - (BF0 + 5.0 + UP_T)
add(BUY("DCG-301", f"Bridge, aluminium T-slot 80 x 160, 8 mm slot, precision cut to {BR_L:.1f}, ends square ±0.05, 4 core holes each end tapped M8 x 25",
        "Misumi HFS8-80160 (cut + 4 x end tap M8) / 80-20 40-80160", lambda: _beam(BR_L, 80.0, 160.0), vendor="Misumi", unit_usd=210, qty=1, group="gantry.bridge",
        mass_density=2.70e-6, place=[pl((GX0, BF0 + 5.0 + UP_T, BRIDGE_Z0 + 80.0), Y, NX)]))
# ============================================================================================== DCG-400 Y carriage, Z axis, spindle
YRAIL_X = GX0 + 40.0                       # bridge +X face
YRAIL_Z = (BRIDGE_Z0 + 30.0, BRIDGE_Z1 - 30.0)
YC_X0 = YRAIL_X + P.BLK20["H"]             # Y carriage plate back face
YC_W, YC_H, YC_T = 240.0, 260.0, 20.0
YC_Y0 = (BF1 + BR0) / 2 - YC_W / 2
YC_Z0 = YRAIL_Z[0] - 60.0
_yc_holes = []
for by in (-60.0, 60.0):
    for zr in YRAIL_Z:
        for dy in (-P.BLK20["mount"][1] / 2, P.BLK20["mount"][1] / 2):
            for dz in (-P.BLK20["mount"][0] / 2, P.BLK20["mount"][0] / 2):
                _yc_holes.append(dict(x=YC_W / 2 + by + dy, y=zr - YC_Z0 + dz, kind="cbore", d=5.5, cb=10.0, cbd=5.4, use="M5 x 20 SHCS into Y block"))
ZB = [(YC_W / 2 + sy * 50.0, zz) for sy in (-1, 1) for zz in (40.0, 170.0)]
for (yy, zz) in ZB:
    for dy in (-13.0, 13.0):
        for dz in (-13.0, 13.0):
            _yc_holes.append(dict(x=yy + dy, y=zz + dz, kind="tap", thread="M4x0.7", depth=10.0, use="Z block HGH15, M4 x 12 from the block side"))
_yc_holes += [dict(x=YC_W / 2 + dy, y=105.0 + dz, kind="tap", thread="M5x0.8", depth=12.0, use="Z nut bracket DCG-405") for dy in (-24.0, 24.0) for dz in (-15.0, 15.0)]
add(MP("DCG-401", "Y carriage plate", (YC_W, YC_H), YC_T, holes=_yc_holes, material=AL + " 3/4 in [20]", qty=1, finish=AL_FIN, mass_density=ALD,
       notes=["Y block face (back) and Z block face (front) parallel 0.02; Z block pattern square to the Y block pattern within 0.02/100 (sets Z tram in Y)."],
       group="gantry.y", place=[pl((YC_X0, YC_Y0, YC_Z0), Y, Z)]))
ZP_W, ZP_H, ZP_T = 160.0, 420.0, 20.0
ZP_X0 = YC_X0 + YC_T + P.BLK15["H"] + 22.0
add(MP("DCG-402", "Z plate", (ZP_W, ZP_H), ZP_T,
       holes=[dict(x=ZP_W / 2 + sy * 50.0, y=y, kind="tap", thread="M4x0.7", depth=10.0, use="HGR15 rail on riser bar DCG-406") for sy in (-1, 1) for y in bolt_row(0, ZP_H, 60, 30)] +
             [dict(x=ZP_W / 2 + dy, y=dz, kind="tap", thread="M8x1.25", depth=16.0, use="spindle clamp DCG-407") for dy in (-35.0, 35.0) for dz in (40.0, 100.0)] +
             [dict(x=ZP_W / 2 + dy, y=ZP_H - 20.0, kind="tap", thread="M6x1.0", depth=12.0, use="Z motor mount DCG-404") for dy in (-30.0, 30.0)] +
             [dict(x=ZP_W / 2 + dy, y=ZP_H - 70.0, kind="tap", thread="M5x0.8", depth=10.0, use="BK12 fixed support") for dy in (-23.0, 23.0)] +
             [dict(x=ZP_W / 2 + dy, y=60.0, kind="tap", thread="M5x0.8", depth=10.0, use="BF12 floating support") for dy in (-23.0, 23.0)],
       material=AL + " 3/4 in [20]", qty=1, finish=AL_FIN, mass_density=ALD,
       notes=["Rail faces (back) flat 0.02 over 420; spindle clamp holes square to the rails 0.02/100 (sets spindle tram in X)."],
       group="gantry.z", place=[pl((ZP_X0, YC_Y0 + YC_W / 2 - ZP_W / 2, YC_Z0 - 120.0), Y, Z)]))
add(MP("DCG-403", "Y drive bracket (over the bridge)", (CP_L - 40.0, 120.0), 15.0,
       holes=[dict(x=(CP_L - 40.0) / 2, y=60.0, kind="thru", d=30.0, use="pinion housing spigot Ø30 H8")] +
             [dict(x=(CP_L - 40.0) / 2 + 30.0 * math.cos(math.radians(45 + 90 * k)), y=60.0 + 30.0 * math.sin(math.radians(45 + 90 * k)), kind="tap", thread="M6x1.0") for k in range(4)] +
             [dict(x=20.0 + 50.0 * k, y=10.0, kind="cbore", d=6.6, cb=11.0, cbd=6.5, use="M6 to the Y carriage top edge") for k in range(5)],
       material=AL + " 5/8 in [15]", qty=1, finish=AL_FIN, mass_density=ALD, group="gantry.y",
       place=[pl((YC_X0 - 40.0 - 120.0 + 0.0, YC_Y0 + 10.0, BRIDGE_Z1 + 25.0), Y, X)]))
add(MP("DCG-404", "Z motor mount (NEMA 23)", (80.0, 80.0), 12.0,
       holes=[dict(x=40.0, y=40.0, kind="thru", d=P.NEMA23["pilot"] + 0.3, use="NEMA 23 pilot Ø38.1 + 0.3; coupling window below")] +
             [dict(x=40.0 + sx * P.NEMA23["bolt_sq"] / 2, y=40.0 + sy * P.NEMA23["bolt_sq"] / 2, kind="thru", d=5.5, use="M5 x 16 to the motor") for sx in (-1, 1) for sy in (-1, 1)],
       material=AL + " 1/2 in [12]", qty=1, finish=AL_FIN, mass_density=ALD, group="gantry.z",
       place=[pl((ZP_X0 - 60.0, YC_Y0 + YC_W / 2 - 40.0, YC_Z0 - 120.0 + ZP_H + 40.0), Y, X)]))
add(MP("DCG-405", "Z nut bracket", (80.0, 60.0), 20.0,
       holes=[dict(x=40.0, y=30.0, kind="thru", d=28.5, use="SFU1605 nut spigot Ø28 + 0.5"),
              *[dict(x=40.0 + 19.0 * math.cos(math.radians(45 + 90 * k)), y=30.0 + 19.0 * math.sin(math.radians(45 + 90 * k)), kind="tap", thread="M5x0.8") for k in range(4)],
              *[dict(x=40.0 + dx, y=55.0, kind="cbore", d=5.5, cb=10.0, cbd=5.4) for dx in (-24.0, 24.0)]],
       material=AL + " 3/4 in [20]", qty=1, finish=AL_FIN, mass_density=ALD, group="gantry.y",
       notes=["Spacer thickness to suit the measured nut: screw axis 25.0 [.984] from the Z plate's rail face ±0.05."],
       place=[pl((YC_X0 + YC_T, YC_Y0 + YC_W / 2 - 40.0, YC_Z0 + 75.0), Y, X)]))
add(PR("DCG-406", "Z rail riser bar", ("flat", 20.0, 22.0), ZP_H, holes=[dict(x=y, y=0, kind="thru", d=4.5) for y in bolt_row(0, ZP_H, 60, 30)],
       material="Aluminium 6061-T6511 bar 7/8 x 3/4 in", qty=2, finish=AL_FIN, mass_density=ALD, group="gantry.z",
       place=[pl((ZP_X0, YC_Y0 + YC_W / 2 + sy * 50.0, YC_Z0 - 120.0), Z, Y) for sy in (-1, 1)]))
SC_W, SC_D, SC_H = 120.0, 110.0, 60.0
add(MP("DCG-407", "Spindle clamp Ø80", [(0, 0), (SC_W, 0), (SC_W, SC_D), (SC_W / 2 + 2.0, SC_D), (SC_W / 2 + 2.0, SC_D - 30.0), (SC_W / 2 - 2.0, SC_D - 30.0),
                                        (SC_W / 2 - 2.0, SC_D), (0, SC_D)], SC_H,
       holes=[dict(x=SC_W / 2, y=SC_D - 50.0, kind="ream", d=80.0, fit="H7", use="spindle body Ø80 g6")],
       material="Aluminium 6061-T6511 plate 2-1/2 in", qty=1, finish=AL_FIN, mass_density=ALD, group="gantry.z",
       notes=["Bore Ø80.000 H7 (+0.030/0) square to the back face 0.02/60; 4 mm slit to the bore, 2 x M8 x 70 clamp screws across the slit (cross-drilled, cbore), 20 N·m.",
              "Back face: 4 x Ø9 cbore matching the Z plate's M8 pattern (70 x 60)."],
       place=[pl((ZP_X0 + ZP_T, YC_Y0 + YC_W / 2 - SC_W / 2, YC_Z0 - 120.0 + 20.0), Y, X)]))

# ============================================================================================== DCG-500 electrical mounting + cable management
add(SM("DCG-501", "Control enclosure mounting bracket", 460.0, 380.0, 3.04, flanges=dict(W=dict(h=40.0, dir="up"), E=dict(h=40.0, dir="up")),
       holes=[dict(x=230.0 + dx, y=dy, kind="thru", d=6.6) for dx in (-190.0, 190.0) for dy in (60.0, 360.0 - 0.0)] +
             [dict(x=230.0 + dx, y=190.0 + dy, kind="thru", d=8.5) for dx in (-150.0, 150.0) for dy in (-150.0, 150.0)],
       material="Mild steel 11 ga [3.04]", qty=1, finish=STL_FIN, group="gantry.elec",
       notes=["Bolts to the table's right end panel on its 4 x M6 rivnuts; carries the 20 x 16 x 8 in enclosure on its 4 mounting feet (M8)."],
       place=[]))
add(PR("DCG-502", "X cable-chain tray", ("angle", 50.8, 50.8, 3.18), 1300.0, holes=[dict(x=x, face="leg2", y=30.0, kind="thru", d=6.6) for x in bolt_row(0, 1300.0, 300, 40)],
       material="Aluminium 6061-T6 angle 2 x 2 x 1/8", qty=1, finish=AL_FIN, mass_density=ALD, group="gantry.elec",
       notes=["Bolts to the front beam's outer lower slot on M6 T-nuts; the X chain (igus E2 15 x 38 class) lies in it, fixed end at the right."],
       place=[pl((BEAM_X0 + BEAM_L - 1300.0, BF0 - 50.8, BZ0 - 30.0), X, NY)]))

# ============================================================================================== work holding + fixtures (DCG-6xx)
SL_N = 40
add(BUY("DCG-601", "Slat bed: 40 x aluminium T-slot 30 x 30, 6 mm slot, 1000 long, at 60 pitch on 2 cross bars; 30 mm gaps = 50 % open, keeps the downdraft working",
        "Misumi HFS6-3030-1000 x 40 + 2 x HFS6-3030-2350 cross bars", lambda: bd.Pos(0, 0, 0) * bd.Box(30, 1000, 30), vendor="Misumi", unit_usd=420, qty=1,
        group="gantry.bed", mass_density=2.70e-6 * 0.45,
        place=[pl((P.GRILLE_X0 + 30.0 + k * 60.0, (P.GRILLE_Y0 + P.GRILLE_Y1) / 2, P.WORK_Z + 15.0), X, Y) for k in range(SL_N)]))


# ============================================================================================== bought parts
def _rail(L_, w, h):
    return bd.Pos(L_ / 2, 0, h / 2) * bd.Box(L_, w, h)


def _block(w, l, H, rail_h):
    return bd.Pos(0, 0, (H - 4.0) / 2 + 4.0) * (bd.Box(l, w, H - 4.0) - bd.Pos(0, 0, -(H - 4.0) / 2 + rail_h / 2 - 2.0) * bd.Box(l * 1.1, 20.5, rail_h))


def _rack(L_):
    s = bd.Pos(L_ / 2, 0, 0) * bd.Box(L_, P.RACK["face"], P.RACK["h"] - 2.5)
    return s


def _pinion():
    return bd.Cylinder(P.PINION["pd"] / 2 + P.PINION["m"], P.RACK["face"])


def _nema34():
    return bd.Pos(0, 0, P.NEMA34["L"] / 2) * bd.Box(86, 86, P.NEMA34["L"]) + bd.Pos(0, 0, -P.NEMA34["shaft_L"] / 2) * bd.Cylinder(7, P.NEMA34["shaft_L"])


def _nema23():
    return bd.Pos(0, 0, P.NEMA23["L"] / 2) * bd.Box(57, 57, P.NEMA23["L"]) + bd.Pos(0, 0, -P.NEMA23["shaft_L"] / 2) * bd.Cylinder(4, P.NEMA23["shaft_L"])


def _pulley(z):
    return bd.Cylinder(z * 5 / math.pi / 2 + 2, 17.0)


def _spindle():
    s = bd.Pos(0, 0, -P.SPINDLE["L"] / 2) * bd.Cylinder(40, P.SPINDLE["L"])
    s = s + bd.Pos(0, 0, -P.SPINDLE["L"] - 15) * bd.Cylinder(17, 30) + bd.Pos(0, 0, -P.SPINDLE["L"] - 45) * bd.Cylinder(3.2, 30)
    return s


def _screw():
    return bd.Pos(0, 0, P.SCREW_Z["L"] / 2) * bd.Cylinder(8, P.SCREW_Z["L"])


def _encl():
    return bd.Box(508, 406, 203)


rail_x_L = BEAM_L - 4.0
add(BUY("DCG-B01", "Linear rail HGR20, cut to 2452 [96.54], E = 20", "HIWIN HGR20R2452C", lambda: _rail(rail_x_L, 20, 17.5), vendor="HIWIN / Misumi", unit_usd=190, qty=2,
        group="gantry.x", place=[pl((BEAM_X0 + 2.0, RF, BZ1), X, Y), pl((BEAM_X0 + 2.0, RR, BZ1), X, Y)]))
add(BUY("DCG-B02", "Block HGH20CA, Z0 preload, C", "HIWIN HGH20CAZ0C", lambda: _block(44, 77.5, 30, 17.5), vendor="HIWIN", unit_usd=48, qty=8, group="gantry.x",
        place=[pl((GX0 + bx, ry, BZ1), X, Y) for bx in (-BLK_PITCH / 2, BLK_PITCH / 2) for ry in (RF, RR)] +
              [pl((YRAIL_X, YC_Y0 + YC_W / 2 + by, zr), Y, X) for by in (-60.0, 60.0) for zr in YRAIL_Z]))
add(BUY("DCG-B03", "Linear rail HGR20, cut to 1000, E = 20 (Y, 2 per bridge)", "HIWIN HGR20R1000C", lambda: _rail(BR_L - 10.0, 20, 17.5), vendor="HIWIN", unit_usd=85, qty=2,
        group="gantry.bridge", place=[pl((YRAIL_X, BF0 + 5.0 + UP_T + 5.0, zr), Y, X) for zr in YRAIL_Z]))
add(BUY("DCG-B04", "Linear rail HGR15, cut to 400 + 4 blocks HGH15CAZ0C", "HIWIN HGR15R400C + HGH15CAZ0C x 4", lambda: _rail(400, 15, 15), vendor="HIWIN", unit_usd=180, qty=2,
        group="gantry.z", place=[pl((ZP_X0 - 15.0 - 22.0 + 15.0, YC_Y0 + YC_W / 2 + sy * 50.0, YC_Z0 - 110.0), Z, NX) for sy in (-1, 1)]))
add(BUY("DCG-B05", "Rack m1.5 17 x 17 x 1000, straight, hardened + ground; 3 per X side (cut last), 1 for Y", "Misumi RGEAC1.5-17-1000 class", lambda: _rack(1000.0),
        vendor="Misumi / Atlanta", unit_usd=95, qty=7, group="gantry.x",
        place=[pl((BEAM_X0 + 5.0 + 1000.0 * k, BF0 - 8.5, (RACK_Z0 + RACK_Z1) / 2), X, Y) for k in range(2)] +
              [pl((BEAM_X0 + 5.0 + 1000.0 * k, BR0 - 8.5, (RACK_Z0 + RACK_Z1) / 2), X, Y) for k in range(2)]))
add(BUY("DCG-B06", "Pinion m1.5 z20, bore 14 H7, key 5, face 17, hardened", "Misumi GEAKB1.5-20-17-B-14 class", _pinion, vendor="Misumi", unit_usd=38, qty=3,
        group="gantry.x", place=[pl((GX0, PIN_F_Y, RACK_Z0), X, Y), pl((GX0, PIN_R_Y, RACK_Z0), X, Y)]))
add(BUY("DCG-B07", "Closed-loop stepper NEMA 34, 12 N·m, 14 mm keyed shaft, encoder 1000 PPR", "StepperOnline 34HS59-6004D-E1000", _nema34, vendor="StepperOnline",
        unit_usd=120, qty=3, group="gantry.x",
        place=[pl((GX0 + CTR, PIN_F_Y, MOT_Z + 12.0), X, Y), pl((GX0 + CTR, PIN_R_Y, MOT_Z + 12.0), X, Y)]))
add(BUY("DCG-B08", "Closed-loop driver CL86T V4.1 (X1, X2, Y)", "StepperOnline CL86T-V41", lambda: bd.Box(151, 97, 52), vendor="StepperOnline", unit_usd=75, qty=3,
        group="gantry.elec", place=[]))
add(BUY("DCG-B09", "HTD 5M pulleys 18T + 54T (bore 14 keyed) + belt 5M-425-15", "Misumi HTPA18S5M150 / HTPA54S5M150 + HBN425S5M150 class", lambda: _pulley(54),
        vendor="Misumi", unit_usd=60, qty=3, group="gantry.x",
        place=[pl((GX0, PIN_F_Y, BLK_TOP + CP_T + 64.0), X, Y), pl((GX0, PIN_R_Y, BLK_TOP + CP_T + 64.0), X, Y)]))
add(BUY("DCG-B10", "Spindle 2.2 kW water-cooled, Ø80, ER20, 24,000 rpm, 220 V 400 Hz", "GDZ-80-2.2 class (verify drawing before boring the clamp)", _spindle,
        vendor="spindle supplier", unit_usd=320, qty=1, group="gantry.z",
        place=[pl((ZP_X0 + ZP_T + SC_D - 50.0, YC_Y0 + YC_W / 2, YC_Z0 - 120.0 + 20.0 + SC_H + 100.0), Y, NX)]))
add(BUY("DCG-B11", "Closed-loop stepper NEMA 23, 3.0 N·m, 8 mm shaft (Z)", "StepperOnline 23HS45-4204D-E1000 + CL57T", _nema23, vendor="StepperOnline", unit_usd=95, qty=1,
        group="gantry.z", place=[pl((ZP_X0 - 20.0, YC_Y0 + YC_W / 2, YC_Z0 - 120.0 + ZP_H + 52.0), Y, X)]))
add(BUY("DCG-B12", "Ball screw SFU1605 C7, 330 long, BK12/BF12 ends + DSG16H nut housing", "SFU1605-330 kit (BK12/BF12)", _screw, vendor="ball-screw kit supplier",
        unit_usd=85, qty=1, group="gantry.z", place=[pl((ZP_X0 - 25.0, YC_Y0 + YC_W / 2, YC_Z0 - 120.0 + 50.0), Y, X)]))
# control enclosure hangs on the table's right end panel, door facing +X (operator walks round the right end)
ENC_W, ENC_H, ENC_D = 406.0, 508.0, 203.0
ENC_X0 = P.TOP_L + 10.0                              # 10 mm stand-offs off the end panel
ENC_Y0 = (P.CAB_Y0 + P.CAB_Y1) / 2 - ENC_W / 2
ENC_Z0 = 266.0
DOOR_X = ENC_X0 + ENC_D
add(BUY("DCG-B13", "Control enclosure 20 x 16 x 8 in NEMA 12 with back panel (see ELE sheets)", "nVent Hoffman CSD20168 + CP2016", _encl, vendor="nVent Hoffman", unit_usd=420,
        qty=1, group="gantry.elec", place=[pl((ENC_X0 + ENC_D / 2, ENC_Y0 + ENC_W / 2, ENC_Z0 + ENC_H / 2), Z, Y)]))


def _c(shape, label, rgb):
    shape.label = label
    shape.color = bd.Color(*rgb)
    return shape


def _cyl(r, h, x, y, z=0.0):
    return bd.Cylinder(r, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).moved(bd.Location((x, y, z)))


def _mushroom(x, y, z0, name, collar=True):
    out = [_c(_cyl(20.0, 22.0, x, y, z0), name + "_body", (0.55, 0.57, 0.6))]
    if collar:
        out.append(_c(_cyl(30.0, 3.0, x, y, z0), name + "_collar", (0.98, 0.8, 0.1)))
    head = bd.Sphere(22.0).moved(bd.Location((x, y, z0 + 22.0))) & bd.Box(60, 60, 14, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).moved(bd.Location((x, y, z0 + 22.0)))
    out.append(_c(head, name, (0.8, 0.08, 0.08)))
    return out


def _door_devices():
    """door operator devices, local frame: x across the door, y up, z out of the door face (origin lower-left of the door face)."""
    kids = [_c(_cyl(30.0, 8.0, 320.0, 400.0), "main_power_switch", (0.2, 0.2, 0.2)),
            _c(bd.Box(110.0, 26.0, 28.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).moved(bd.Location((320.0, 400.0, 8.0))),
               "main_power_switch_handle", (0.75, 0.08, 0.08)),
            _c(bd.Box(110.0, 70.0, 1.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).moved(bd.Location((320.0, 400.0, 0.0))),
               "main_power_switch_label", (0.98, 0.8, 0.1))]
    kids += _mushroom(110.0, 400.0, 0.0, "estop")
    kids += [_c(_cyl(18.0, 18.0, 110.0, 290.0), "reset", (0.1, 0.35, 0.8)),
             _c(_cyl(11.0, 16.0, 200.0, 290.0), "run_lamp", (0.2, 0.75, 0.3))]
    return bd.Compound(children=kids)


def _pendant():
    """hand pendant (cycle start, feed hold, second E-stop), local frame: x across, y up, z out of the face; hangs on a hook plate."""
    body = bd.Box(100.0, 220.0, 50.0, align=(bd.Align.CENTER, bd.Align.MIN, bd.Align.MAX))
    body = body.fillet(8.0, body.edges().filter_by(bd.Axis.Y))
    kids = [_c(body, "pendant", (0.92, 0.75, 0.1)),
            _c(bd.Box(60.0, 40.0, 4.0, align=(bd.Align.CENTER, bd.Align.MIN, bd.Align.MAX)).moved(bd.Location((0.0, 230.0, -60.0))), "pendant_hook", (0.3, 0.3, 0.32))]
    kids += _mushroom(0.0, 165.0, 0.0, "base_estop")
    kids += [_c(_cyl(14.0, 12.0, -22.0, 80.0), "cycle_start", (0.15, 0.7, 0.25)),
             _c(_cyl(14.0, 12.0, 22.0, 80.0), "feed_hold", (0.95, 0.55, 0.1))]
    return bd.Compound(children=kids)


MON_W, MON_H, MON_D = 512.0, 312.0, 48.0
POLE_X, POLE_Y = ENC_X0 + ENC_D / 2, ENC_Y0 + 60.0
MON_CX, MON_CY, MON_CZ = POLE_X + 230.0, -60.0, 1330.0


def _console():
    """operator console: 21.5 in touch monitor on a pole + arm from the enclosure top, controller PC on the VESA plate behind.
    World-frame geometry (placed with the identity), monitor facing the operator at the front (-Y)."""
    top = ENC_Z0 + ENC_H
    pole = _c(_cyl(20.0, MON_CZ - top + 60.0, POLE_X, POLE_Y, top), "console_pole", (0.25, 0.26, 0.28))
    arm_len = POLE_Y - (MON_CY + MON_D + 40.0)
    arm = _c(bd.Box(40.0, arm_len, 40.0, align=(bd.Align.CENTER, bd.Align.MAX, bd.Align.CENTER)).moved(bd.Location((POLE_X, POLE_Y, MON_CZ + 40.0))), "console_arm", (0.25, 0.26, 0.28))
    arm2 = _c(bd.Box(MON_CX - POLE_X + 20.0, 40.0, 40.0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER)).moved(bd.Location((POLE_X - 20.0, MON_CY + MON_D + 40.0, MON_CZ + 40.0))), "console_arm_2", (0.25, 0.26, 0.28))
    pc = _c(bd.Box(190.0, 40.0, 150.0, align=(bd.Align.CENTER, bd.Align.MIN, bd.Align.CENTER)).moved(bd.Location((MON_CX, MON_CY + MON_D, MON_CZ))), "controller_pc", (0.12, 0.12, 0.13))
    mon = bd.Box(MON_W, MON_D, MON_H, align=(bd.Align.CENTER, bd.Align.MIN, bd.Align.CENTER)).moved(bd.Location((MON_CX, MON_CY, MON_CZ)))
    mon = mon.fillet(6.0, mon.edges().filter_by(bd.Axis.Y))
    screen = bd.Box(476.0, 1.0, 268.0, align=(bd.Align.CENTER, bd.Align.MAX, bd.Align.CENTER)).moved(bd.Location((MON_CX, MON_CY, MON_CZ + 6.0)))
    return bd.Compound(children=[pole, arm, arm2, pc, _c(mon, "operator_console", (0.1, 0.1, 0.11)), _c(screen, "console_screen", (0.05, 0.12, 0.2))])


add(BUY("DCG-B14", "Operator console: 21.5 in capacitive touch monitor (VESA 100) on pole + arm, fanless controller PC (Nero Machine Logic, 2 x Ethernet)",
        "Touch monitor 21.5 in IP65 front (Hope Industrial / Elo 2202L class) + fanless PC i5, 16 GB, 2 x Intel NIC (OnLogic / Advantech class)", _console,
        vendor="industrial PC supplier", unit_usd=1450, qty=1, group="gantry.elec", place=[pl((0.0, 0.0, 0.0), X, Y)]))
add(BUY("DCG-B15", "Enclosure door operator devices: main switch handle (Q0), E-stop S1, RESET S3, RUN lamp", "ABB OHB45J6 + Siemens 3SU1150-1HB20 / 3SU1000-0AB50 / 3SU1001-6AA40",
        _door_devices, vendor="ABB / Siemens", unit_usd=0, qty=1, group="gantry.elec", place=[pl((DOOR_X, ENC_Y0, ENC_Z0), Y, Z)],
        notes=["Priced inside the electrical BOM (Q0, S1, S3); this line places them on the door."]))
add(BUY("DCG-B16", "Hand pendant: cycle start, feed hold, E-stop S2 (2 NC) on 3 m coiled cable, hook plate", "Siemens 3SU1803-0AA00 class 3-hole pendant + devices; hangs on the enclosure front side",
        _pendant, vendor="Siemens", unit_usd=180, qty=1, group="gantry.elec", place=[pl((ENC_X0 + ENC_D / 2, ENC_Y0 - 52.0, ENC_Z0 + 220.0), X, Z)]))


def all_parts():
    return PARTS


if __name__ == "__main__":
    for p in PARTS:
        try:
            m = p.mass() * max(1, len(p.place) or p.qty)
        except Exception as e:
            m = -1
            print("ERR", p.pn, e)
        print(f"{p.pn:9s} {p.kind:3s} placed {len(p.place):2d}  {m:7.2f} kg  {p.name}")
    print("X travel", P.X_TRAVEL, "pinion Y front/rear", PIN_F_Y, PIN_R_Y, "bridge z", BRIDGE_Z0, BRIDGE_Z1)
