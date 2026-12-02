"""Rev D.6 (ECO-D24) RECARO seat installation: occupant crash loads, stroking cradle, guide posts, crush cartridges,
seat bolts, harness anchors and harness geometry. Hand calculations (closed form), every row with its basis.
Run with HX_REV=D6. Writes out_d6/seat_calcs.json."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("HX_REV", "D6")
import chassis_params as C          # noqa: E402
import recaro as R                  # noqa: E402
import revd_body as RB              # noqa: E402

g = C.G
rows = []


def row(group, item, basis, applied, allow, unit, method, note=""):
    ms = allow / applied - 1 if applied > 0 else float("inf")
    rows.append(dict(group=group, item=item, basis=basis, applied=round(applied, 2), allowable=round(allow, 2), unit=unit,
                     ms=round(ms, 2), ok=ms >= 0, method=method, note=note))


# ---------------------------------------------------------------- masses
m_occ = C.PILOT_DESIGN                 # 125 kg 95th pct + kit
m_occ50 = 77.0 + C.PILOT_KIT           # 50th pct ATD (FAR 27.562 test dummy) + kit
m_seat = R.MASS
m_cradle = 6.6                         # [CAD] ST-C57-1/2/3 moving with the seat (updated from parts.json when present)
pj = os.path.join(os.path.dirname(HERE), "out_d6", "parts.json")
if os.path.exists(pj):
    P = json.load(open(pj))
    m_cradle = sum(P[k]["mass_kg"] for k in ("ST-C57-1", "ST-C57-2", "ST-C57-3") if k in P)
m_move = m_seat + m_cradle
FF = C.FS_SEAT_HARNESS                 # 1.33 fitting factor on seat / harness attachments

# ---------------------------------------------------------------- EA cartridge sizing (27.562 down, lumbar limit)
LUMBAR_FRAC = 0.61                     # [ref] upper-body mass fraction seen by the lumbar load cell (FAR 27.562 practice)
a_lim = C.LUMBAR_MAX / (LUMBAR_FRAC * m_occ50 * g)                 # g on the 50th pct that gives 1,500 lb lumbar
m_eff50 = C.SEAT_EFF_MASS * m_occ50 + m_move
F_ea = m_eff50 * a_lim * g * 0.97                                   # 3 % below the limit (tolerance band of the crush strength)
hc = C.MAT["AlHC_5052_3.1pcf"]
A_req = F_ea / 4 / hc["crush"]
A_cart = math.pi / 4 * (C.CART_OD ** 2 - C.CART_ID ** 2)
F_cart = 4 * A_cart * hc["crush"]
row("EA stroke", "Cartridge crush force vs lumbar-limited load (50th pct + kit)", "FAR 27.562(c)(7)", F_cart / 1000,
    m_eff50 * a_lim * g / 1000, "kN", "4 x annulus %.0f/%.0f x %.2f MPa" % (C.CART_OD, C.CART_ID, hc["crush"]),
    "plateau %.1f g on the 50th pct, %.1f g on the 95th pct" % (F_cart / (m_eff50 * g), F_cart / ((C.SEAT_EFF_MASS * m_occ + m_move) * g)))
a95 = F_cart / ((C.SEAT_EFF_MASS * m_occ + m_move) * g)
E_seat = F_cart * C.SEAT_EA_STROKE / 1000
dv_seat = math.sqrt(2 * (a95 - 1) * g * C.SEAT_EA_STROKE / 1000)
cart_h = C.BEAM_Z[0] - (RB.zb(C.POST_X[0]) + C.WALL_CELL + 30)
row("EA stroke", "Cartridge usable stroke (70 % of height) vs 75 mm design stroke (rear posts)", "design", C.SEAT_EA_STROKE,
    0.70 * (cart_h + 22), "mm", "rear cartridge %.0f mm tall (+22 mm round the base boss)" % cart_h)

# ---------------------------------------------------------------- static occupant loads 27.561 (ultimate) + FIA anchors
fwd = C.EMERG_STATIC["fwd"]
down = C.EMERG_STATIC["down"]
side = C.EMERG_STATIC["side"]
up = C.EMERG_STATIC["up"]
F_fwd_occ = m_occ * fwd * g
# share: shoulder straps (BH3) 40 %, lap + crotch (cradle) 60 % of the occupant; cradle also carries the seat + itself
F_cradle_fwd = (0.60 * m_occ + m_move) * fwd * g * FF
# FIA Appendix J 253-6 anchorage test: 14.7 kN per lap / shoulder anchor, 7.2 kN per crotch anchor (applied along the strap)
lx, ly, lz = C.HARNESS_ANCHORS["lap"]
cx, cy, cz = C.HARNESS_ANCHORS["crotch"]
Hx, _, Hz = C.H_POINT
lap_ang = math.degrees(math.atan2(Hz - lz, Hx - lx))
slot_c = R.place([(R.DIM["cushion_front_to_h"] * 0.45, -40.0)], (Hx, Hz), C.SEAT_TILT)[0]   # crotch slot in the cushion
cr_ang = math.degrees(math.atan2(slot_c[1] - cz, slot_c[0] - cx))
FIA_LAP, FIA_CROTCH, FIA_SH = 14.7e3, 7.2e3, 14.7e3
Fx_fia = 2 * FIA_LAP * math.cos(math.radians(lap_ang)) + 2 * FIA_CROTCH * math.cos(math.radians(cr_ang))
Fz_fia = 2 * FIA_LAP * math.sin(math.radians(lap_ang)) + 2 * FIA_CROTCH * math.sin(math.radians(cr_ang))
F_cr_x = max(F_cradle_fwd, abs(Fx_fia))
F_cr_up = max(Fz_fia, (0.6 * m_occ + m_move) * up * g * FF)

# ---------------------------------------------------------------- guide posts (Ti-6Al-4V tube 25 x 3), fixed-fixed
Ti = C.MAT["Ti64"]
zf_r = RB.zb(C.POST_X[0]) + C.WALL_CELL
L = C.BEAM_Z[1] - (zf_r + 30)                  # base socket top -> top bracket underside (= beam top)
a_ = (C.BEAM_Z[0] + C.BEAM_Z[1]) / 2 - (zf_r + 30) - C.SEAT_EA_STROKE   # worst: load point at the end of the stroke (low)
b_ = L - a_
P_post = F_cr_x / 4 * 1.25                      # 4 posts, 25 % unequal share (front/rear stiffness)
M_post = max(P_post * a_ * b_ ** 2 / L ** 2, P_post * a_ ** 2 * b_ / L ** 2)
d, di = C.POST_D, C.POST_ID
Z = math.pi * (d ** 4 - di ** 4) / (32 * d)
Zp = (d ** 3 - di ** 3) / 6                    # plastic section modulus (thin-wall tube), used with 1.0 x Ftu (no shape credit)
row("Guide posts", "Post bending, forward case (FIA anchors / 16 g x 1.33)", "27.561 + App J 253-6", M_post / Z, Ti["Ftu"], "MPa",
    "fixed-fixed, P = %.1f kN at %.0f from the base, span %.0f" % (P_post / 1000, a_, L))
P_side = ((0.5 * m_occ + m_move) * side * g * FF) / 4 * 1.25
row("Guide posts", "Post bending, side 8 g", "27.561(b)(3)", P_side * a_ * b_ ** 2 / L ** 2 / Z, Ti["Ftu"], "MPa", "as above")
P_up = F_cr_up / 4 * 1.25
A_post = math.pi / 4 * (d ** 2 - di ** 2)
row("Guide posts", "Post tension, up-stop load (FIA lap/crotch upward component)", "App J 253-6", P_up / A_post, Ti["Ftu"], "MPa",
    "cradle up-stop = top clamp collar, load path post -> base -> floor")
pin_d = 6.0
row("Guide posts", "Top cross pin Ø6 Ti, double shear (up-stop)", "App J 253-6", P_up / 1000, 2 * math.pi / 4 * pin_d ** 2 * Ti["Fsu"] / 1000, "kN", "")
row("Guide posts", "Post bearing on the cross pin (2 walls x 3 mm)", "App J 253-6", P_up / (2 * 3 * pin_d), Ti["Fbru"], "MPa", "")
# floor inserts at the bases: 4 x M8 potted inserts per base
INSERT_PULL = 6.0e3                            # [test] potted M8 insert pull-out in the 28 mm cell floor (allowable, verify by coupon)
row("Floor", "Base insert pull-out (up-stop load, 4 x M8 per base)", "App J 253-6", P_up / 4 / 1000, INSERT_PULL / 1000, "kN",
    "allowable = coupon test value [test]")
F_bottom = (C.SEAT_EFF_MASS * m_occ + m_move) * down * g * FF / 4
row("Floor", "Base bearing on the floor, bottomed 20 g down", "27.561(b)(3)", F_bottom / (84 * 84), 2.5, "MPa",
    "84 x 84 flange on potted core, allowable 2.5 MPa flatwise [assumed]")
# top bracket arm (7075, 30 x 18) cantilever post -> wall, lateral / fore-aft only
Al = C.MAT["7075T7351"]
arm = RB.tub_hw(C.POST_X[0]) - C.WALL_CELL - C.ZYLON_T - C.CRADLE_Y
Mb = P_post * 0.5 * arm                        # half the post load reacts at the top, arm length
row("Top brackets", "Arm bending (30 x 18 7075), fore-aft load", "27.561", Mb / (18 * 30 ** 2 / 6), Al["Fty"], "MPa", "arm %.0f mm" % arm)
row("Top brackets", "Wall inserts 2 x M8 shear", "27.561", P_post * 0.5 / 2 / 1000, 0.6 * INSERT_PULL / 1000, "kN", "shear allowable 60 % of pull-out [assumed]")

# ---------------------------------------------------------------- seat bolts and brackets
B8 = C.BOLT["M8"]
F_sb_x = (m_seat + 0.5 * m_occ) * fwd * g * FF / 4
F_sb_z = (m_seat + C.SEAT_EFF_MASS * m_occ) * down * g * FF / 4
row("Seat mounting", "RECARO side-mount bolt M8 shear, forward 16 g", "27.561 + FIA 253-16", F_sb_x / 1000, B8["shear"] / 1000, "kN", "4 bolts")
row("Seat mounting", "RECARO side-mount bolt M8 shear, down 20 g", "27.561", F_sb_z / 1000, B8["shear"] / 1000, "kN", "4 bolts")
row("Seat mounting", "Bracket bearing 6 mm 7075 at M8", "27.561", max(F_sb_x, F_sb_z) / (6 * 8), Al["Fbru"], "MPa", "")
row("Seat mounting", "Bracket thickness vs FIA minimum (light alloy)", "FIA App J 253-16", 5.0, 6.0, "mm", "")
INSERT_SEAT = 8.0e3                            # [datasheet / verify] RECARO side-mount insert strength per point
row("Seat mounting", "RECARO side-mount insert, down 20 g", "27.561", F_sb_z / 1000, INSERT_SEAT / 1000, "kN", "[verify with RECARO]")

# ---------------------------------------------------------------- side beams (7075) between posts, lap lug load
Lb = C.POST_X[1] - C.POST_X[0]
xl = C.HARNESS_ANCHORS["lap"][0] - C.POST_X[0]
Pl = FIA_LAP * math.sin(math.radians(lap_ang))
Mbeam = Pl * xl * (Lb - xl) / Lb
Ib = (52 * 40 ** 3 - 38 * 34 ** 3) / 12        # pocketed section (6 mm top flange, 7 mm walls)
row("Cradle", "Side beam bending at the lap lug (FIA 14.7 kN)", "App J 253-6", Mbeam * 20 / Ib, Al["Fty"], "MPa", "simply supported on the posts")
row("Cradle", "Lap lug: 7/16-20 eye bolt in 22 mm 7075 lug, bearing", "App J 253-6", FIA_LAP / (22 * 11.1), Al["Fbru"], "MPa", "")
row("Cradle", "Crotch lug bearing (2 x 14 mm cheeks)", "App J 253-6", FIA_CROTCH / (28 * 11.1), Al["Fbru"], "MPa", "")
Mt = FIA_CROTCH * 2 * 0.5 * (2 * (C.SEAT_MOUNT_FACE_Y + 6.5) - 2 * cy) / 2 / 2
It = math.pi * (38.1 ** 4 - 31.7 ** 4) / 64
row("Cradle", "Front cross tube bending (2 crotch anchors)", "App J 253-6", Mt * 19.05 / It, 435.0, "MPa", "7075-T73 tube, Fty 435")

# ---------------------------------------------------------------- harness geometry
slot = R.place([R.SLOT], (Hx, Hz), C.SEAT_TILT)[0]
sx, sz = C.HARNESS_ANCHORS["shoulder"][0] + 25, C.HARNESS_ANCHORS["shoulder"][2]
sh_ang = math.degrees(math.atan2(slot[1] - sz, slot[0] - sx))
row("Harness geometry", "Shoulder strap angle below horizontal (slot -> BH3 anchor)", "FIA App J 253-6: 0..45 deg, 10 recommended",
    sh_ang, 10.0, "deg", "slot STA %.0f WL %.0f" % tuple(slot))
L0 = math.hypot(slot[0] - sx, slot[1] - sz)
L1 = math.hypot(slot[0] - sx, slot[1] - C.SEAT_EA_STROKE - sz)
row("Harness geometry", "Shoulder strap tightening over the full 75 mm stroke", "design (spinal load)", L1 - L0, 25.0, "mm",
    "lap/crotch anchors stroke with the cradle; shoulder anchors fixed on BH3")
row("Harness geometry", "Lap strap angle (side view, anchor -> H-point), 45..80 deg", "FIA 8853 installation", abs(lap_ang - 62.5), 17.5, "deg",
    "angle %.1f deg" % lap_ang)

# ---------------------------------------------------------------- 27.562 vertical energy (programme open item, updated)
gear_s, plank_s = 0.090, 0.040
v_cap = math.sqrt(2 * (a95 - 1) * g * (gear_s + plank_s + C.SEAT_EA_STROKE / 1000))
row("27.562 vertical", "Velocity absorbed by gear + plank + seat stroke at the seat plateau (95th pct)", "27.562(b)(1) 9.14 m/s",
    C.DYN_DOWN["dv"], v_cap, "m/s", "%.0f mm total stroke at %.1f g" % ((gear_s + plank_s) * 1000 + C.SEAT_EA_STROKE, a95),
    "OPEN ITEM (carried from rev C): needs a stroking skid gear or more stroke; unchanged by the seat swap")

res = dict(rev="D.6", eco="ECO-D24", masses=dict(occupant=m_occ, occupant50=m_occ50, seat=m_seat, cradle=round(m_cradle, 2)),
           ea=dict(F_total_kN=round(F_cart / 1000, 2), per_cartridge_kN=round(F_cart / 4000, 2), plateau_g_50=round(F_cart / (m_eff50 * g), 1),
                   plateau_g_95=round(a95, 1), energy_J=round(E_seat), dv_seat_only=round(dv_seat, 2), area_req_mm2=round(A_req)),
           harness=dict(lap_angle=round(lap_ang, 1), crotch_angle=round(cr_ang, 1), shoulder_angle=round(sh_ang, 1),
                        slot=[round(v) for v in slot], fia_cradle_Fx_kN=round(Fx_fia / 1000, 1), fia_cradle_Fz_kN=round(Fz_fia / 1000, 1)),
           rows=rows)
if __name__ == "__main__":
    out = os.path.join(os.path.dirname(HERE), "out_d6")
    os.makedirs(out, exist_ok=True)
    json.dump(res, open(os.path.join(out, "seat_calcs.json"), "w"), indent=1)
    for r in rows:
        print("%-18s %-78s %8.2f %8.2f %-4s MS %6.2f %s" % (r["group"], r["item"][:78], r["applied"], r["allowable"], r["unit"], r["ms"], "" if r["ok"] else "FAIL"))
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))
