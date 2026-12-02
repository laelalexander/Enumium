"""Strix HX-1 rev D chassis - hand calculations (closed form), margins of safety and the load-case table.

MS = allowable / applied - 1 (applied = ultimate load incl. every factor listed in the row). MS >= 0 passes.
Writes out/calcs.json and out/calcs.md. FE results (chassis_fea.py) are added to the same report by make_report.py.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hx1_params as B           # noqa: E402
import chassis_params as C       # noqa: E402

OUT = os.environ.get("HX_OUT", os.path.join(HERE, "out"))
g = C.G
ROWS = []
NOTES = []


def ms(allow, applied):
    return allow / applied - 1.0


def row(sec, item, case, applied, allow, unit, method, test=""):
    m = ms(allow, applied)
    ROWS.append(dict(section=sec, item=item, case=case, applied=round(applied, 2), allowable=round(allow, 2), unit=unit,
                     MS=round(m, 2), status="OK" if m >= 0 else "FAIL", method=method, test=test))
    return m


def tube_props(od, t):
    di = od - 2 * t
    A = math.pi / 4 * (od ** 2 - di ** 2)
    I = math.pi / 64 * (od ** 4 - di ** 4)
    return A, I, I / (od / 2), math.sqrt(I / A)


# ============================================================================ 1. pilot fit and cockpit
def cockpit():
    p = C.pilot_points()
    res = {k: [round(v, 1) for v in val] for k, val in p.items()}
    ht = p["head_top"]
    clr = C.rollover_line_z(ht[0]) - ht[1]
    row("Cockpit", "Helmet clearance below the rollover line (main hoop top - front roll structure)", "95th pct, seat rearmost",
        C.ROLLOVER_CLEARANCE_MIN, clr, "mm", "geometry (chassis_params.pilot_points)", "fit check with a 95th-pct pilot in the mock-up")
    import revd_body as RB
    canopy_top = min(RB.ztop(x) for x in range(int(ht[0] - 150), int(ht[0] + 151), 10))
    row("Cockpit", "Helmet to canopy / hump inner surface (lowest over the helmet)", "95th pct", 75.0, canopy_top - C.CANOPY_T - ht[1], "mm", "geometry", "mock-up")
    eye = p["eye"]
    vis = math.degrees(math.atan2(eye[1] - C.FRONT_HOOP_Z, C.X_CTB_F - eye[0]))
    over_nose = min(math.degrees(math.atan2(eye[1] - RB.ztop(x), x - eye[0])) for x in range(int(C.COCKPIT_X[1]), 3200, 20))
    res["down_vision_over_front_hoop_deg"] = round(vis, 1)
    res["down_vision_over_nose_deg"] = round(over_nose, 1)
    NOTES.append("Forward-down vision over the front roll structure is only %.1f deg (over the nose deck %.1f deg). This is "
                 "F1-like and is NOT enough for precision hover landings: a nose/belly camera on the head-up display is "
                 "required, and the side view through the bubble is the primary hover reference." % (vis, over_nose))
    # shoulder width vs inner wall at the shoulder station
    sx = p["shoulder"][0]
    hw = RB.tub_hw(sx)
    inner = (hw - C.WALL_CELL) * 2          # the shoulders sit under the hump, inside the side walls
    need = C.PILOT_95["bideltoid"] + 2 * 12 + 2 * 10       # seat shoulder wings 12 mm + suit/harness 10 mm each side
    row("Cockpit", "Shoulder width available (opening / inner wall) vs 95th pct bideltoid + seat wings", "95th pct",
        need, inner, "mm", "geometry", "mock-up")
    # heel clearance
    hx = p["heel"][0]
    zb = C.zb(hx)
    row("Cockpit", "Heel above the footwell floor (inner skin)", "95th pct", 10.0, p["heel"][1] - (zb + C.WALL_CELL), "mm",
        "geometry", "mock-up")
    # egress: opening 1060 x 600 (F1-style minimum template is about 850 x 450 at the rim) [ref, verify]
    res["cockpit_opening_mm"] = [C.COCKPIT_X[1] - C.COCKPIT_X[0], 2 * C.COCKPIT_HW]
    NOTES.append("Egress: the canopy opens 55 deg on gas struts; with the canopy jettisoned the opening is %d x %d mm. Target "
                 "for test: pilot out unaided in <= 7 s with harness release, F1 practice is 5 s [ref]." % tuple(res["cockpit_opening_mm"]))
    return res


# ============================================================================ 2. duct hardpoints and carry-through boxes
def ducts_and_boxes():
    d = C.DUCT_ULT
    arm = C.DUCT_ARM / 1000.0
    res = {"duct_ultimate_N": d, "arm_m": round(arm, 3)}
    # derivation of the per-duct envelope (limit x 1.5)
    W = C.W_DGW
    thrust_max = 19870.0 / 4                       # rev B sizing: 19.87 kN static with buffer, per duct
    inertia = C.DUCT_GROUP_MASS * g * C.N_LIMIT_POS
    aero_normal = 0.10 * C.N_LIMIT_POS * W          # [assumed] 10 % of the manoeuvre lift per duct (duct lip lift)
    Fz_lim = max(thrust_max, aero_normal) + 0.0     # inertia acts against the aero/thrust load: conservative to ignore
    res["derivation"] = dict(thrust_max_per_duct_N=round(thrust_max), aero_normal_per_duct_N=round(aero_normal),
                             duct_inertia_at_n_limit_N=round(inertia), Fz_limit_N=round(Fz_lim),
                             Fz_ultimate_N=round(1.5 * Fz_lim), adopted_Fz_ult_N=d["Fz"])
    Mx = d["Fz"] * arm                     # N m at the pad (|y| 339)
    Mz = d["Fx"] * arm
    # --- knuckle pad bolt group: 8 x M12 on PCD 190, prying factor 1.3, fitting factor 1.15
    R = 0.095
    T_bolt = (max(Mx, Mz) / (4 * R) + d["Fy"] / 8) * 1.3 * C.FS_FITTING
    row("Duct hardpoint", "Knuckle-pad bolt tension, 8 x M12 A286 PCD 190", "duct ultimate Fz with prying 1.3, fitting 1.15",
        T_bolt / 1e3, C.BOLT["M12"]["tension"] / 1e3, "kN", "bolt group: T = M/(4R) + Fy/8", "proof-load one fitting to 1.5 x limit")
    V_bolt = math.hypot(d["Fz"], d["Fx"]) / 8 * C.FS_FITTING
    row("Duct hardpoint", "Knuckle-pad bolt shear", "duct ultimate", V_bolt / 1e3, C.BOLT["M12"]["shear"] / 1e3, "kN", "V/8")
    # pad plate bearing at the bolt (12 mm Ti)
    brg = T_bolt  # conservative
    row("Duct hardpoint", "Ti pad plate bearing at an M12 hole (t 12)", "duct ultimate", V_bolt / (12 * 12), C.MAT["Ti64"]["Fbru"] / 1.5,
        "MPa", "V/(d t), Fbru/1.5 (e/D 2.1)")
    # flange bolts 2 x 3 x M10 into the box webs carry Mx as a couple across the 280 mm web spacing? No: Mx (about X)
    # is carried by the 6 flange bolts per side as a vertical-plane couple, lever 0.16 m (z 680..840)
    T_fl = Mx / (2 * 0.16) / 2 * C.FS_FITTING        # two rows top/bottom, 2 flanges
    row("Duct hardpoint", "Flange bolts to box webs, 2 x 3 x M10 (tension from Mx)", "duct ultimate", T_fl / 2 / 1e3,
        C.BOLT["M10"]["tension"] / 1e3, "kN", "couple over 160 mm, 2 bolts per row per flange")
    # web sandwich: M10 through-bolt with Ti potted insert + 40 mm washer: pull-through of 3.2 mm skin (punch shear)
    tau_punch = 0.9 * 110.0                          # MPa, CFRP punch shear allowable incl. knock-down [assumed, coupon test]
    Fpt = math.pi * 40.0 * 3.2 * tau_punch
    row("Duct hardpoint", "Box-web skin pull-through at M10 insert (D40 washer, 3.2 skin)", "duct ultimate", T_fl / 2 / 1e3,
        Fpt / 1e3, "kN", "pi D t tau_punch", "insert pull-out coupon test (3 per lot)")
    # --- carry-through box bending (symmetric: both ducts at Fz)
    M_c = d["Fz"] * B.DUCT_Y["FL"] / 1000.0             # at the centreline
    E = C.MAT["CFRP_QI"]["E"]
    b = C.X_BH["BH2F"] - C.X_BH["BH2R"] - 30             # flange width between webs
    import revd_body as RB
    h = RB.ztop(C.X_CTB_F) - C.WALL_CELL - C.CTB_LOWER_CAP_Z      # deck inner skin to lower cap
    A_top = b * (2.0 + 1.6) + 2 * 200 * 1.6               # deck skins + 200 mm effective deck beyond the webs (inner skin)
    A_bot = b * 8.0
    tw = 2 * 3.2
    A_w = 2 * tw * h
    zbar = (A_bot * 0 + A_top * h + A_w * h / 2) / (A_top + A_bot + A_w)
    I = A_top * (h - zbar) ** 2 + A_bot * zbar ** 2 + 2 * tw * h ** 3 / 12 + A_w * (h / 2 - zbar) ** 2
    eps_top = M_c * 1e3 * (h - zbar) / (E * I)
    eps_bot = M_c * 1e3 * zbar / (E * I)
    row("Carry-through box (front)", "Deck flange strain, both ducts Fz up (compression)", "duct ultimate x2",
        eps_top * 1e6, C.MAT["CFRP_QI"]["eps_c"] * 1e6, "microstrain", "beam: M = Fz * 1.07 m, I of deck + cap + webs")
    row("Carry-through box (front)", "Lower cap strain (tension)", "duct ultimate x2", eps_bot * 1e6,
        C.MAT["CFRP_QI"]["eps_t"] * 1e6, "microstrain", "beam")
    # box torsion from one duct's Mz (fore-aft thrust) + My (tilt actuator)
    T = Mz + d["My"]
    A_enc = b * h
    q = T * 1e3 / (2 * A_enc)
    tau = q / 3.2
    row("Carry-through box (front)", "Web skin shear from torsion (one duct Fx + actuator torque)", "duct ultimate",
        tau, 0.8 * 80.0, "MPa", "Bredt q = T / 2A, tau = q / t_skin (one skin)")
    res["box"] = dict(M_centre_Nm=round(M_c), I_mm4=round(I), h_mm=round(h), b_mm=b, eps_top=round(eps_top * 1e6), eps_bot=round(eps_bot * 1e6))
    # --- rev D rear carry-through box inside the tail boom (the critical new item): closed CFRP box, the boom skins
    #     are the flanges, BH5F/BH5R the webs; both rear ducts at ultimate Fz, arm from the boom wall
    xr = C.X_CTB_R
    hb = RB.ztop(xr) - RB.zb(xr) - 2 * C.WALL_REAR + 2 * 22.0          # skin centre to skin centre
    bb = C.X_BH["BH5F"] - C.X_BH["BH5R"] - 30
    hw_b = RB.tub_hw(xr)
    Mr = d["Fz"] * B.DUCT_Y["RL"] / 1000.0
    A_fl = bb * (1.6 + 1.2) + 2 * 100 * 1.2                           # boom skins between the webs + 100 mm each side
    I_r = 2 * A_fl * (hb / 2) ** 2 + 2 * 6.4 * hb ** 3 / 12
    eps_r = Mr * 1e3 * (hb / 2) / (E * I_r)
    row("Carry-through box (rear, boom)", "Boom flange strain, both rear ducts Fz up (box depth %.0f)" % hb, "duct ultimate x2",
        eps_r * 1e6, C.MAT["CFRP_QI"]["eps_c"] * 1e6, "microstrain", "beam: M = Fz * 1.07 m, flanges = boom skins")
    Tr = d["Fx"] * C.DUCT_ARM_R / 1000.0 + d["My"]
    tau_r = Tr * 1e3 / (2 * bb * hb) / 3.2
    row("Carry-through box (rear, boom)", "Boom box web shear from torsion (one duct Fx + actuator torque)", "duct ultimate",
        tau_r, 0.8 * 80.0, "MPa", "Bredt q = T / 2A over the %.0f x %.0f box" % (bb, hb))
    # rear knuckle pad: 8 x M12 on PCD 144 (boom pad)
    Rr = 0.072
    armr = C.DUCT_ARM_R / 1000.0
    T_r = (max(d["Fz"] * armr, d["Fx"] * armr) / (4 * Rr) + d["Fy"] / 8) * 1.3 * C.FS_FITTING
    row("Duct hardpoint", "Rear knuckle-pad bolt tension, 8 x M12 A286 PCD 144 (boom pad)", "duct ultimate Fz, prying 1.3, fitting 1.15",
        T_r / 1e3, C.BOLT["M12"]["tension"] / 1e3, "kN", "bolt group: T = M/(4R) + Fy/8", "proof-load one rear fitting to 1.5 x limit")
    # boom root bending at BH4 (body-to-boom joint): both rear ducts up, lever to BH4
    Mroot = 2 * d["Fz"] * (C.X_BH["BH4"] - xr) / 1000.0
    hr = RB.ztop(C.X_BH["BH4"]) - RB.zb(C.X_BH["BH4"])
    wr = 2 * RB.tub_hw(C.X_BH["BH4"])
    Ir = 2 * (wr * 2.8) * (hr / 2) ** 2 + 2 * 2 * 2.8 * hr ** 3 / 12
    eps_root = Mroot * 1e3 * (hr / 2) / (E * Ir)
    row("Carry-through box (rear, boom)", "Boom root at BH4: skin strain, both rear ducts Fz up (%.0f x %.0f section)" % (wr, hr),
        "duct ultimate x2", eps_root * 1e6, C.MAT["CFRP_QI"]["eps_c"] * 1e6, "microstrain", "beam, thin-wall box skins 1.6 + 1.2")
    res["rear_box"] = dict(depth_mm=round(hb), width_mm=bb, M_Nm=round(Mr), eps=round(eps_r * 1e6), boom_root_M_Nm=round(Mroot),
                           boom_root_eps=round(eps_root * 1e6))
    # core shear in the web under the vertical shear Fz (both skins carry, core carries transverse) - fine
    return res


# ============================================================================ 3. roll structures
def rollover():
    res = {}
    lat, lon, ver = [v * C.MASS_RATIO for v in C.FIA_HOOP_PRE2026]          # mass-scaled pre-2026 F1 vector
    k = C.FIA_HOOP_2026_TOTAL / math.sqrt(sum(v * v for v in C.FIA_HOOP_PRE2026))
    lat26, lon26, ver26 = [v * k for v in C.FIA_HOOP_PRE2026]
    res["case_A_FIA2026_N"] = [round(lat26), round(lon26), round(ver26)]
    res["case_B_massScaled_N"] = [round(lat), round(lon), round(ver)]
    NOTES.append("Main hoop design load = F1 pre-2026 roll-hoop vector (60/70/105 kN) scaled by DGW/F1 mass = %.2f -> "
                 "%.0f / %.0f / %.0f kN (lateral / rearward / down), resultant %.0f kN. This exceeds the FIA 2026 172 kN test "
                 "and is applied as an ULTIMATE load with no further factor (FIA practice: no failure, < 25 mm along the "
                 "load axis at 100 %%)." % (C.MASS_RATIO, lat / 1e3, lon / 1e3, ver / 1e3, math.sqrt(lat ** 2 + lon ** 2 + ver ** 2) / 1e3))
    od, t = C.HOOP_TUBE
    A, I, Z, rg = tube_props(od, t)
    a = C.HOOP_FOOT_HW
    hgt = C.HOOP_TOP_Z - od / 2 - C.HOOP_FOOT_Z
    L_leg = math.hypot(a, hgt)
    th = math.atan2(hgt, a)
    # A-frame legs: vertical shared by 2 legs + 2 braces (braces at their angle); lateral by the legs
    bod, bt = C.BRACE_TUBE
    Ab, Ib, Zb, _ = tube_props(bod, bt)
    bx, by, bz = C.BRACE_FOOT
    v = (C.HOOP_X - bx, 0 - by, C.HOOP_TOP_Z - bz)
    Lb = math.sqrt(sum(c * c for c in v))
    cx, cz = v[0] / Lb, v[2] / Lb
    # exact pin-jointed truss at the crown (2 legs + 2 braces, 3 DOF, stiffness method), load case B, both lateral signs
    import numpy as np
    E_ti = C.MAT["Ti64"]["E"]
    crown = np.array([C.HOOP_X, 0.0, C.HOOP_TOP_Z - od / 2])
    mem = []
    for sy in (1, -1):
        mem.append(("leg", np.array([C.HOOP_X, sy * a, C.HOOP_FOOT_Z]), A))
    for sy in (1, -1):
        mem.append(("brace", np.array([bx, sy * by, bz]), Ab))
    K = np.zeros((3, 3))
    geo = []
    for kind, P, Am in mem:
        Lm = np.linalg.norm(crown - P)
        u = (crown - P) / Lm
        K += E_ti * Am / Lm * np.outer(u, u)
        geo.append((kind, u, E_ti * Am / Lm))
    Nleg, Nbr, dmax = [], [], 0.0
    for slat in (1, -1):
        d = np.linalg.solve(K, np.array([-lon, slat * lat, -ver]))
        dmax = max(dmax, float(np.linalg.norm(d)))
        for kind, u, k in geo:
            (Nleg if kind == "leg" else Nbr).append(k * float(np.dot(u, d)))
    F_leg = -min(Nleg)           # worst compression (N)
    Fb = -min(Nbr)
    res["truss"] = dict(leg_N=[round(v) for v in Nleg], brace_N=[round(v) for v in Nbr], crown_disp_axial_only_mm=round(dmax, 2))
    E = C.MAT["Ti64"]["E"]
    Fty = C.MAT["Ti64"]["Fty"]
    row("Roll structure", "Main hoop leg axial stress (A-frame, Ti 50.8 x 3.05)", "case B, compression leg", F_leg / A, Fty,
        "MPa", "exact pin-jointed truss (stiffness method), worst leg", "static hoop test on the cell: 100 % load, <= 25 mm, no failure")
    Pcr = math.pi ** 2 * E * I / (1.0 * L_leg) ** 2
    row("Roll structure", "Main hoop leg Euler buckling (K=1, L=%.0f)" % L_leg, "case B", F_leg / 1e3, Pcr / 1e3, "kN", "Euler")
    row("Roll structure", "Brace axial stress (Ti 50.8 x 2.41)", "case B rearward + vertical", Fb / Ab, Fty, "MPa", "exact truss, worst brace")
    Pcr_b = math.pi ** 2 * E * Ib / Lb ** 2
    row("Roll structure", "Brace Euler buckling (K=1, L=%.0f)" % Lb, "case B", Fb / 1e3, Pcr_b / 1e3, "kN", "Euler")
    # crown bending: pad load 200 mm wide spread over the 60 mm-radius crown: M ~ P * 0.05 / 4 (short beam between legs)
    Mcrown = ver * 50.0 / 4          # N.mm
    row("Roll structure", "Crown bending (pad on 60 mm radius crown)", "case B vertical", Mcrown / Z, Fty, "MPa",
        "simply supported short span 50 mm")
    # hoop foot: 4 x M10 into BH3 in shear + bonded foot; vertical foot reaction (legs + brace share)
    Ffoot = math.hypot(F_leg * math.sin(th), F_leg * math.cos(th))
    row("Roll structure", "Hoop foot bolts 6 x M10 shear + 40 % bond share", "case B", Ffoot * 0.6 / 6 / 1e3 * C.FS_FITTING,
        C.BOLT["M10"]["shear"] / 1e3, "kN", "6 bolts carry 60 % (bond 40 %), fitting 1.15")
    # foot into BH3 sandwich: bearing of the foot on BH3 skins (in-plane): 2 skins x 3.2 x 90 mm
    sig = Ffoot / (2 * 6.4 * 250.0)
    row("Roll structure", "BH3 skins in-plane compression under the hoop foot (250 mm Ti foot doubler, skins built up to 6.4)", "case B", sig,
        C.MAT["CFRP_QI"]["eps_c"] * C.MAT["CFRP_QI"]["E"], "MPa", "F / (2 t b)", "FE check + hoop test")
    # brace foot: 4 x M8 into FR1/deck, 1.15
    row("Roll structure", "Brace foot bolts 6 x M10 shear", "case B", Fb / 6 / 1e3 * C.FS_FITTING, C.BOLT["M10"]["shear"] / 1e3,
        "kN", "axial brace load shared by 6 bolts, fitting 1.15")
    # front roll structure: F1 'second roll structure' practice ~ 75 kN vertical scaled by mass ratio
    Ffr = 75e3 * C.MASS_RATIO
    od2, t2 = 38.1, 2.11
    A2, I2, Z2, _ = tube_props(od2, t2)
    # the arch only rises 45 mm above the deck: load goes through the arch into the two box webs; the deck shares
    row("Roll structure", "Front roll structure: arch + deck, vertical %.0f kN (F1-style 75 kN x mass ratio)" % (Ffr / 1e3),
        "vertical crush", Ffr / 2 / (A2 + 2 * 280 * 3.6), C.MAT["CFRP_QI"]["eps_c"] * C.MAT["CFRP_QI"]["E"], "MPa",
        "two load paths (webs), arch + deck skins in compression", "front roll structure static test")
    res.update(dict(leg_len=round(L_leg), leg_angle_deg=round(math.degrees(th), 1), brace_len=round(Lb), F_leg_N=round(F_leg),
                    F_brace_N=round(Fb), hoop_tube=C.HOOP_TUBE, brace_tube=C.BRACE_TUBE))
    return res


# ============================================================================ 4. occupant restraint and seat
def restraint():
    res = {}
    m = C.PILOT_DESIGN
    Ff = C.EMERG_STATIC["fwd"] * m * g                   # 16 g forward
    # each harness pair sized to carry the whole forward load split equally between its two anchors (conservative)
    anchor_shoulder = Ff * 0.5 * 0.5 * C.FS_SEAT_HARNESS * 2   # shoulder pair 50 % of the load, but sized for 100 % / 2
    anchor_lap = Ff * 0.5 * C.FS_SEAT_HARNESS
    res["Fwd_16g_N"] = round(Ff)
    res["anchor_ult_N"] = dict(shoulder=round(anchor_shoulder), lap=round(anchor_lap), crotch=round(anchor_lap * 0.5))
    # Ti lug: eye 12.5, width 60, thickness 50 (shoulder lug section 60 x 60 with 14 mm cross bore)
    Ftu = C.MAT["Ti64"]["Ftu"]
    for k, Fa in (("shoulder", anchor_shoulder), ("lap", anchor_lap)):
        net = (50.0 - 14.0) * 25.0                    # net section (lug 50 wide, 25 thick around the strap bolt)
        row("Restraint", "%s anchor lug net-section tension (Ti)" % k.capitalize(), "16 g fwd x 1.33", Fa / net, Ftu, "MPa",
            "P / A_net", "pull test of each anchor to 1.33 x ultimate (proof) on the first cell")
        bolt = C.BOLT["M12"]["shear"]
        row("Restraint", "%s anchor bolt (7/16 in / M12) double shear" % k.capitalize(), "16 g fwd x 1.33", Fa / 1e3,
            2 * bolt / 1e3, "kN", "double shear")
        # sandwich: through-bolted with Ti backing plates 70 mm dia both skins: punch shear of the outer+inner skin
        Fp = math.pi * 70 * (2.4 + 1.6) * 0.9 * 110.0
        row("Restraint", "%s anchor punch-through (70 mm backing, skins 2.4 + 1.6)" % k.capitalize(), "16 g fwd x 1.33",
            Fa / 1e3, Fp / 1e3, "kN", "pi D (t1 + t2) tau_punch", "insert pull-out coupons")
    # strap loads vs 27.562 limits (dynamic test outcome, here an estimate): shoulder straps ~ 40 % of 18.4 g on 77 kg upper
    est = 0.40 * 18.4 * m * g
    res["shoulder_strap_estimate_N"] = round(est)
    NOTES.append("Shoulder-strap load in the 27.562 forward test is estimated at %.1f kN for both straps (40 %% of 18.4 g x %d kg) "
                 "against the 8.9 kN dual-strap limit: this must be measured in a sled test with a 95th-pct ATD; a 7.5 kN "
                 "strap load limiter (FIA 8853 compatible) is specified as a mitigation." % (est / 1e3, m))
    # seat: 20 g down after the EA stroke; the EA pads limit the force
    pad_area = 4 * 56 * 56
    F_crush = C.MAT["AlHC_5052_3.1pcf"]["crush"] * pad_area
    seated = C.SEAT_EFF_MASS * m
    res["seat_EA"] = dict(pad_area_mm2=pad_area, crush_force_N=round(F_crush), g_on_seated_mass=round(F_crush / (seated * g), 1))
    row("Restraint", "EA seat-base crush plateau vs ceiling %.1f g on the seated mass (design plateau %.0f g)" % (C.SEAT_EA_G + 1.5, C.SEAT_EA_G), "27.562 down",
        F_crush / (seated * g), C.SEAT_EA_G + 1.5, "g", "crush strength x area (pre-crushed 5052 3.1 pcf)",
        "drop test of the seat + pads with a 95th-pct ATD (lumbar load <= 6.67 kN)")
    lumbar = F_crush * 0.55 + 0.0          # [assumed] 55 % of the seat-pan force reaches the lumbar load cell (reclined)
    row("Restraint", "Estimated lumbar load (reclined 33 deg, 55 % of pad force)", "27.562 down", lumbar / 1e3,
        C.LUMBAR_MAX / 1e3, "kN", "estimate only", "27.562 sled test is the only valid evidence")
    # seat mounts: 6 x M8 into floor inserts, 20 g down limited by the pads; forward 16 g on the seat mass only (pilot is in the harness)
    return res


# ============================================================================ 5. crash structures
def crash():
    res = {}
    m = C.DGW
    # front impact structure (27.562 forward velocity on the whole vehicle)
    v = C.DYN_FWD["dv"]
    E = 0.5 * m * v ** 2
    L = C.FIS["x1"] - C.FIS["x0"] - C.BH_T["BH1"] / 2 - 10
    stroke = 0.80 * L
    F_mean = E / (stroke / 1000)
    sig = C.MAT["CFRP_crush_SEA"]["sigma_crush"]
    perim_base = 2 * (C.FIS["base"][0] + C.FIS["base"][1]) - (8 - 2 * math.pi) * 0.32 * min(C.FIS["base"])
    perim_tip = 2 * (C.FIS["tip"][0] + C.FIS["tip"][1])
    A_mid = 0.5 * (perim_base + perim_tip) * C.FIS["wall"]
    F_cap_mid = sig * A_mid
    res["FIS"] = dict(energy_J=round(E), length_mm=round(L), stroke_mm=round(stroke), F_mean_req_N=round(F_mean),
                      mean_g=round(F_mean / (m * g), 1), crush_area_mid_mm2=round(A_mid), F_crush_mid_N=round(F_cap_mid))
    row("Crash", "Front impact structure: energy absorbed / required (12.8 m/s, %d kg)" % m, "27.562(b)(2) dV on the vehicle",
        E / 1e3, F_cap_mid * stroke / 1000 / 1e3, "kJ", "mean crush stress 70 MPa x wall area (mid-length) x 80 % stroke",
        "drop-tower / sled crash test of the nose at 12.8 m/s + CFRP tube coupons for SEA")
    NOTES.append("Crash nose: %.0f kJ at 12.8 m/s needs a %.0f kN mean force over %.0f mm (%.1f g mean on the vehicle). The "
                 "wall tapers so the force rises from tip to base (progressive crush, trigger chamfer at the tip). F1 uses "
                 "15 m/s on a lighter car; we use the 27.562 forward velocity because this vehicle flies, not drives." %
                 (E / 1e3, F_mean / 1e3, stroke, F_mean / (m * g)))
    F_peak = 1.35 * F_mean
    # BH1 + cell: the crash nose base load into BH1 (8 x M10 in shear + flange bearing) and the cell walls in compression
    row("Crash", "Crash-nose flange bolts 8 x M10 (push-off 92 kN x mass ratio, lateral)", "FIA-style nose push-off x 1.95",
        C.FIA_NOSE_PUSH * C.MASS_RATIO / 8 / 1e3, C.BOLT["M10"]["shear"] / 1e3, "kN", "shear, 8 bolts",
        "nose push-off static test 30 s")
    import revd_body as RB
    per = 2 * (2 * RB.tub_hw(2000.0) + RB.ztop(2000.0) - RB.zb(2000.0)) * 0.9
    A_cell = per * (2.4 + 1.6)              # [CAD] section perimeter at STA 2000 x both skins
    row("Crash", "Cell skins at STA 2000 in compression under peak nose load %.0f kN" % (F_peak / 1e3), "frontal crash peak",
        F_peak / A_cell, C.MAT["CFRP_QI"]["eps_c"] * C.MAT["CFRP_QI"]["E"], "MPa", "F / A_skins")
    # side impact tubes
    S = C.SIS
    A_t = math.pi * (S["od"] - S["wall"]) * S["wall"]
    Lc = (S["y_out"] - RB.tub_hw(S["x"])) * 0.75
    Ft = sig * A_t
    Eside = 2 * Ft * Lc / 1000
    target = 0.5 * m * 5.8 ** 2 * 0.5           # [assumed] 50 % of a 5.8 m/s side impact into the SIS (ducts take the rest)
    res["SIS"] = dict(F_tube_N=round(Ft), crush_len_mm=round(Lc), energy_per_side_J=round(Eside), target_J=round(target))
    row("Crash", "Side impact tubes, energy per side (2 tubes)", "side impact 5.8 m/s, 50 % share [assumed]", target / 1e3,
        Eside / 1e3, "kJ", "2 x sigma_crush x A x 75 % stroke", "side impact sled / pendulum test")
    row("Crash", "Cell side under 2 tubes crushing (mean %.0f kN) vs FIA 2026 side push 100 kN" % (2 * Ft / 1e3), "side impact",
        2 * Ft / 1e3, C.FIA_SIDE_COCKPIT * 1.6 / 1e3, "kN", "cell side capacity from FE side-push case (see FE)", "side push test")
    # vertical: 27.562 down 9.14 m/s
    v = C.DYN_DOWN["dv"]
    gear_stroke, plank_stroke, seat_stroke = 0.090, 0.040, C.SEAT_EA_STROKE / 1000
    a_occ = C.SEAT_EA_G * g
    v_ok = math.sqrt(2 * a_occ * (gear_stroke + plank_stroke + seat_stroke))
    res["vertical"] = dict(dv_req=v, stroke_available_m=round(gear_stroke + plank_stroke + seat_stroke, 3),
                           dv_at_14_5g=round(v_ok, 2), stroke_needed_m=round(v ** 2 / (2 * a_occ), 3))
    row("Crash", "Vertical impact velocity the occupant survives at 12 g (gear 90 + plank 40 + seat 75 mm)", "27.562(b)(1) 9.14 m/s",
        v, v_ok, "m/s", "v = sqrt(2 a s)", "drop test")
    NOTES.append("GAP: the 27.562 vertical 9.14 m/s (30 ft/s) case is NOT met. The low F1-style floor leaves %.0f mm of total "
                 "stroke under the pilot; at %.0f g that absorbs %.1f m/s. Closing the gap needs ~%.0f mm: options are "
                 "longer-stroke energy-absorbing skid struts (crush cartridges, +110 mm), a stroking seat (+50 mm, raises the "
                 "helmet - conflicts with the rollover clearance), or accepting a lower certified sink rate with the "
                 "ballistic parachute as the mitigation. This is a decision for the programme, flagged in the risk list." %
                 ((gear_stroke + plank_stroke + seat_stroke) * 1000, C.SEAT_EA_G, v_ok, v ** 2 / (2 * a_occ) * 1000))
    # mass item retention
    for name, (mkg, _), gfac, n_b, bolt in (("H2 tank (full) front FIXED mount on BH3", C.MASSES["h2_tank_full"], 16.0, 4, "M10"),
                                             ("Buffer battery box feet", C.MASSES["buffer_battery"], 16.0, 10, "M8"),
                                             ("Turbogenerator mounts (BH4/BH5/BH6)", C.MASSES["turbogenerator"], 12.0, 12, "M10")):
        F = mkg * gfac * g * C.FS_FITTING
        row("Mass retention", "%s, %d x %s shear" % (name, n_b, bolt), "%.0f g fwd x 1.15" % gfac, F / n_b / 1e3,
            C.BOLT[bolt]["shear"] / 1e3, "kN", "27.561 (16 g used for the tank and battery directly behind the pilot)",
            "static pull of the tank mount to 16 g x 1.15")
    # tank front mount bracket bending: cantilever 200 mm, 7075 section 150 x 150 with 100 x 100 pocket, 16 g up/down/side
    m_t = C.MASSES["h2_tank_full"][0]
    Fv = m_t * 20.0 * g * 0.5 * C.FS_FITTING       # 20 g down shared by the two boss mounts
    Lb = (C.X_BH["BH3"] - 17) - B.H2_TANK_X[0]
    Iy = (150 ** 4 - 100 ** 4) / 12
    sigb = Fv * Lb * 75 / Iy
    row("Mass retention", "Tank front mount bracket bending (7075, 20 g down share)", "27.561 down x 1.15", sigb,
        C.MAT["7075T7351"]["Fty"], "MPa", "cantilever %.0f mm, box 150/100" % Lb)
    return res


# ============================================================================ 6. landing gear and canopy
def gear_canopy():
    res = {}
    m = C.DGW
    v, v_res = 2.0, 2.0 * math.sqrt(1.5)
    s, eta = 0.120, 0.60
    lift = 2.0 / 3.0
    n = (0.5 * v ** 2 + g * s * (1 - lift)) / (eta * s * g)
    n_res = (0.5 * v_res ** 2 + g * s * (1 - lift)) / (eta * s * g)
    res["landing"] = dict(sink_limit_ms=v, sink_reserve_ms=round(v_res, 2), stroke_m=s, eta=eta, n_gear_limit=round(n, 2),
                          n_gear_reserve=round(n_res, 2))
    F_fit = n * m * g / 4 * 1.5 * 1.2 * C.FS_FITTING       # 4 fittings, 20 % fore-aft share imbalance, ult
    row("Landing", "Skid-strut pick-up: clevis pin M12 double shear", "limit sink 2.0 m/s, n=%.1f, ult" % n, F_fit / 1e3,
        2 * C.BOLT["M12"]["shear"] / 1e3, "kN", "n W / 4 x 1.2 x 1.5 x 1.15", "gear drop test 27.725 / 27.727 style")
    row("Landing", "Pick-up fitting into floor: 4 x M8 tension (prying 1.3)", "as above", F_fit * 1.3 / 4 / 1e3,
        C.BOLT["M8"]["tension"] / 1e3, "kN", "bolt group")
    NOTES.append("Landing: limit sink rate 2.0 m/s with 2/3 rotor lift [assumed, rotorcraft practice]; reserve energy "
                 "drop at 1.5 x the limit drop energy (%.2f m/s) per 27.727-style practice. Skid gear limit load factor %.1f g." % (v_res, n))
    # canopy
    q = 0.5 * 1.225 * (454 / 3.6) ** 2
    A = (C.COCKPIT_X[1] - C.COCKPIT_X[0]) / 1000 * 2 * C.COCKPIT_HW / 1000
    F_lim = 1.5 * q * A                   # Cp -1.5 suction [assumed] on the projected area
    F_ult = 1.5 * F_lim
    pin = F_ult / 6
    row("Canopy", "Hinge pin / latch bolt load (6 points), 5/16 in ball-lock pin double shear 35 kN [datasheet]", "454 km/h suction x 1.5",
        pin / 1e3, 35.0, "kN", "suction Cp -1.5 x q x projected area / 6", "canopy pressure test to ultimate + latch pull test")
    # PC plate bending between frame bows: 10 mm PC, span 600 mm, pressure 1.5 q ult
    p = 1.5 * q * 1.5 / 1e6
    b = 600.0
    sig = 0.287 * p * b ** 2 / C.CANOPY_T ** 2
    row("Canopy", "PC transparency bending under ultimate suction (span 600, t 10)", "454 km/h x 1.5", sig, C.MAT["PC"]["Fty"] / 1.5,
        "MPa", "plate 0.287 p b^2 / t^2 (simply supported, conservative)")
    m_c = 1.27 * 1.1 * 10 * 1.2 * 0.6 + 1.27 * 1.1 * 0.4 * 3 * 1.6 + 4.0   # kg: PC on 60 % of ~1.4 m2 + CFRP hood 3 mm + hardware
    res["canopy_mass_kg"] = round(m_c, 1)
    torque_need = m_c * g * 0.62 * math.cos(math.radians(0))
    struts = 2 * C.GAS_STRUT_N * 0.090
    row("Canopy", "Gas-strut opening moment vs canopy weight moment about the hinge", "ground, closed", torque_need, struts * 1.2,
        "N m", "2 struts x 600 N x 90 mm lever", "opening force check")
    NOTES.append("Canopy: 10 mm hard-coated PC (rev B 6 mm). Bird/debris resistance at 450 km/h cannot be shown by calculation "
                 "- a 1 kg projectile test on a production-representative canopy and frame is required before flight. "
                 "Jettison: one internal handle (left sill) and one external red handle per side pull both forward ball-lock "
                 "hinge pins and all four shoot bolts through one cable tree; the gas struts lift the rear 50 mm so a rescuer "
                 "can lift the canopy off. A 'canopy locked' microswitch on every shoot bolt inhibits take-off.")
    return res


# ============================================================================ 7. rotor burst and other hazards
def hazards():
    res = {}
    blade = 0.35        # kg per blade [rev B assumption]
    tip = 230.0
    r_cg = 0.65 * 0.525
    v_cg = tip * 0.65
    E3 = 0.5 * (blade / 3) * (tip * 0.9) ** 2
    Eb = 0.5 * blade * v_cg ** 2 + 0.5 * blade * (blade * 0.525 ** 2 / 3) * (tip / 0.525) ** 2 * 0
    res["blade_fragment_energy_J"] = dict(third_blade=round(E3), whole_blade_translational=round(Eb))
    NOTES.append("Rotor burst: a released 1/3 blade carries ~%.0f J and a whole blade ~%.0f J. A 6.2 mm Zylon panel is a "
                 "debris/intrusion panel, not a containment shield; these energies need a containment belt in each duct at "
                 "both rotor planes (aramid/Zylon wrap, sized by test) plus an uncontained-rotor analysis to AC 20-128A "
                 "practice. The front rotor planes (STA %.0f) are beside the pilot's feet and the nose box." % (E3, Eb, B.DUCT_X["FL"]))
    return res



# ============================================================================ 8. mass and balance vs rev B
REVB_TOTAL = (1427.3, (-268.0, 0.0, 663.0))
REVB_REMOVED = [  # rev B mass-budget lines that the rev D chassis replaces (kg, x, z in mm)
    ("Pilot 90 kg (replaced by 95th-pct 125 kg)", 90.0, 450, 750),
    ("Monocoque incl. bulkheads, crash structure, inserts", 97.9, 193, 504),
    ("Nose access hatch", 0.6, 2140, 832),
    ("Integral nose crush structure", 6.0, 2600, 550),
    ("Roll hoop + side tubes", 1.5, 450, 1076),
    ("Wraparound screen PC 5 mm", 20.7, 1000, 1017),
    ("Engine bearers (3) + bearer struts (6) - deleted, ECO-C4", 7.2, -1625, 600),
    ("Tank cradles (2)", 4.9, -340, 360),
    ("Battery tray (part of trays line)", 6.0, 770, 371),
    ("Seat shell (Sparco) - replaced by fitted seat ST-C53", 10.3, 810, 600),
    ("Buffer battery at the nose (moved, re-added below)", 38.3, 770, 420),
]
REVB_REMOVED += [  # rev D: rev B items that move (removed here at the rev B position, re-added below at the rev D one)
    ("H2 tank full (moved)", 70.1, -340, 550),
    ("Turbogenerator (moved, ECO-D1 re-package)", 284.5, -1650, 660),
    ("Inverters 8 (moved)", 90.4, -500, 600),
    ("Cooling (moved to the sidepods)", 27.0, -450, 600),
    ("Parachute (moved to the dorsal hump)", 23.0, -412, 914),
    ("Rev B sidepods + engine cover (replaced by the rev D sidepod fairings / tub) [estimate]", 20.0, -300, 750),
]
REVC_ADDED_EXTRA = [
    ("Pilot 95th pct + kit", 125.0, 334, 599),
    ("Buffer battery under the tank (moved)", 38.3, -350, 230),
    ("Seat foam, harness webbing, paint and sealant on new structure [estimate]", 9.0, 300, 600),
    ("H2 tank full (rev D position)", 70.1, -635, 760),
    ("Turbogenerator (rev D power-unit bay envelope)", 284.5, -750, 420),
    ("Inverters 8 (rev D)", 90.4, -450, 380),
    ("Cooling (rev D sidepods)", 27.0, 300, 450),
    ("Parachute (rev D dorsal hump)", 23.0, -300, 1100),
    ("Longer boom fairings, wing-root fillets, sealant [estimate]", 6.0, -1300, 800),
    ("Rev D duct arms: rear arms 62 mm longer, rear pylon fairings [estimate]", 4.0, -1969, 960),
]


BASE_SKIN = {"cell": 4.0, "rear": 2.8}
BH_BASE = {"BH1": 6.4, "BH2F": 6.4, "BH2R": 6.4, "BH3": 6.4, "BH5R": 6.4, "FR1": 6.4}   # skins in the CAD mass (rev D first issue)
ZONE_LAM = {"nose": "cell_nose", "nosekeel": "cell_nose_keel", "sill": "cell_sill", "seatfloor": "cell_seat_floor", "hard": "hardpoint",
            "frontcorner": "cell_front_corner", "boomroot": "rear_boom_root", "rearjoint": "rear_joint", "bracefoot": "rear_brace_foot"}
ZONE_BASE = {"boomroot": "rear", "rearjoint": "rear", "bracefoot": "rear"}


def buildup_mass():
    """Extra skin mass of the FE-sized local build-ups over the laminate carried in the CAD mass (kg)."""
    import numpy as np
    f = os.path.join(OUT, "fea", "mesh.npz")
    if not os.path.exists(f):
        return 0.0, {}
    z = np.load(f, allow_pickle=True)
    Xn, E, sec = z["X"], z["E"], z["sec"]
    p = Xn[E[:, :3]]
    area = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    out = {}
    for zname, lam in ZONE_LAM.items():
        a = area[sec == zname].sum()
        t = C.LAMINATE[lam]
        base = BASE_SKIN[ZONE_BASE.get(zname, "cell")]
        extra = (t[0] + t[2]) - base
        out[zname] = a * max(extra, 0) * 1.55e-6 * 1.1
    parts = json.load(open(os.path.join(OUT, "parts.json")))
    pid = {"BH1": "ST-C11", "BH2F": "ST-C12", "BH2R": "ST-C13", "BH3": "ST-C14", "BH5R": "ST-C19", "FR1": "ST-C15"}
    for bh, base in BH_BASE.items():
        a = parts[pid[bh]]["volume_cm3"] * 1000.0 / C.BH_T[bh]          # panel area from the CAD solid
        t = C.LAMINATE[bh]
        out[bh] = a * max(t[0] + t[2] - base, 0) * 1.55e-6 * 1.1
    return sum(out.values()), {k: round(v, 1) for k, v in out.items()}


def mass_balance():
    parts = json.load(open(os.path.join(OUT, "parts.json")))
    m_ch = sum(v["mass_kg"] * v.get("qty", 1) for v in parts.values())
    mx = sum(v["mass_kg"] * v.get("qty", 1) * v["cg"][0] for v in parts.values())
    mz = sum(v["mass_kg"] * v.get("qty", 1) * v["cg"][2] for v in parts.values())
    M, X0, Z0 = REVB_TOTAL[0], REVB_TOTAL[1][0], REVB_TOTAL[1][2]
    Mx, Mz = M * X0, M * Z0
    for _, m, x, z in REVB_REMOVED:
        M -= m; Mx -= m * x; Mz -= m * z
    bu, bu_by = buildup_mass()
    extra = REVC_ADDED_EXTRA + [("Local laminate build-ups sized by the FE (nose, rim, seat floor, hard points, BH1/BH2/BH5R/FR1)", round(bu, 1), 600, 500)]
    try:   # engineered lifting surfaces (wing_model CAD): side wings + stubs, front wing + pylons, rear wing, fin
        wp = json.load(open(os.path.join(OUT, "wings", "wings.json")))["parts"]
        mw = sum(v["mass_kg"] * v["qty"] for v in wp.values())
        xw = sum(v["mass_kg"] * v["qty"] * v["cg"][0] for v in wp.values()) / mw
        zw = sum(v["mass_kg"] * v["qty"] * v["cg"][2] for v in wp.values()) / mw
        extra.append(("Lifting surfaces (side wings + Ti stubs, front wing + pylons, rear wing, fin) - wing CAD", round(mw, 1), round(xw), round(zw)))
    except Exception:
        extra.append(("Lifting surfaces [estimate]", 80.0, -900, 800))
    for _, m, x, z in extra:
        M += m; Mx += m * x; Mz += m * z
    M += m_ch; Mx += mx; Mz += mz
    xcg, zcg = Mx / M, Mz / M
    xf, xr = max(B.DUCT_X.values()), min(B.DUCT_X.values())
    front_share = (xcg - xr) / (xf - xr)
    res = dict(chassis_parts_kg=round(m_ch, 1), chassis_cg_mm=[round(mx / m_ch), round(mz / m_ch)],
               removed_kg=round(sum(r[1] for r in REVB_REMOVED), 1), added_extra_kg=round(sum(r[1] for r in extra), 1), buildups_kg=round(bu, 1), buildups_by_zone=bu_by,
               revB_kg=REVB_TOTAL[0], revC_kg=round(M, 1), revC_cg_mm=[round(xcg), 0, round(zcg)], revB_cg_mm=list(REVB_TOTAL[1]),
               hover_thrust_front_share=round(front_share, 3), DGW_design=C.DGW,
               removed=REVB_REMOVED, added=extra)
    row("Mass and balance", "Rev D take-off mass (rev B 1427 kg - replaced lines + chassis CAD + 125 kg pilot) vs design gross %.0f kg" % C.DGW + "",
        "budget", M, C.DGW, "kg", "CAD masses + rev B budget", "weigh the cell and the vehicle; update DGW")
    NOTES.append("MASS: rev D estimates %.0f kg take-off mass (rev B 1427 kg). The chassis parts are %.0f kg plus %.0f kg of FE-sized laminate build-ups, against %.0f kg of "
                 "rev B lines they replace or relocate; the 95th-percentile pilot adds 35 kg on top of that. The CG moves from x = %.0f to %.0f mm, "
                 "so the front ducts carry %.0f %% of hover thrust (50 %% is balanced). The duct, motor and turbogenerator sizing in "
                 "rev B was done at 1427 kg; the powertrain team must re-run sizing at the rev D mass, and the chassis loads "
                 "here (computed at DGW %.0f kg) cover it with a %.0f %% margin." %
                 (M, m_ch, bu, res["removed_kg"], X0, xcg, 100 * front_share, C.DGW, (C.DGW / M - 1) * 100))
    return res



def main():
    os.makedirs(OUT, exist_ok=True)
    res = dict(cockpit=cockpit(), ducts=ducts_and_boxes(), rollover=rollover(), restraint=restraint(), crash=crash(),
               gear_canopy=gear_canopy(), hazards=hazards(), mass=mass_balance(), DGW=C.DGW, pilot_design_kg=C.PILOT_DESIGN)
    res["rows"] = ROWS
    res["notes"] = NOTES
    json.dump(res, open(os.path.join(OUT, "calcs.json"), "w"), indent=1)
    fails = [r for r in ROWS if r["status"] != "OK"]
    for r in ROWS:
        print("%-24s %-78s %9.2f / %9.2f %-11s MS %6.2f %s" % (r["section"][:24], r["item"][:78], r["applied"], r["allowable"], r["unit"], r["MS"], r["status"]))
    print(len(ROWS), "checks,", len(fails), "fail")
    return res


if __name__ == "__main__":
    main()
