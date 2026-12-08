"""Nero Robot - Phase 0 mass, joint-torque and actuator budget.

Run:  python budget.py        (writes the tables next to this file)

Everything is SI. Each requirement says where it comes from: a static
pose calculation on the robot's own segment table, or human gait
moments scaled to robot mass (Winter, Biomechanics and Motor Control of
Human Movement, 4th ed., ch. 5 normal-cadence gait, normalised Nm/kg).
"""
from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path

G = 9.81
HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- targets
HEIGHT = 1.70           # m, standing, top of head
MASS_LIMIT = 72.0       # kg, all-up incl. battery, without payload (rev C, user 2026-12-08: 20 kg payload class)
PAYLOAD = 20.0          # kg carried two-handed close to the body (Apollo / Digit / H2 class)
PAYLOAD_REACH = 5.0     # kg per hand at full horizontal reach
PAYLOAD_CLOSE = PAYLOAD / 2  # kg per hand, elbow at 90 deg
MARGIN = 1.25           # design factor on every computed requirement
LEG_MIN = 1.15         # legs must clear MARGIN by a further 15%
IMPACT = 2.0            # momentary (fall / stumble) factor over peak

# --------------------------------------------------------- segment table
# length = proximal joint to distal joint, com = fraction of length
# from the proximal joint. Masses are the robot's allocations (structure,
# actuators that ride on the segment, shells, wiring), not human values.
@dataclass
class Seg:
    name: str
    mass: float
    length: float
    com: float
    qty: int = 1

SEGMENTS = [
    Seg("head (360 camera ring, neck pitch actuator)", 3.3, 0.23, 0.40),
    Seg("torso (frame, compute, swap battery, waist pitch/roll, shoulders' first axis)", 23.0, 0.36, 0.45),
    Seg("pelvis (waist yaw, hip yaw actuators)", 7.3, 0.12, 0.50),
    Seg("upper arm (shoulder roll/yaw, elbow actuators)", 3.0, 0.30, 0.40, 2),
    Seg("forearm (forearm roll, wrist, hand tendon actuators)", 2.2, 0.26, 0.42, 2),
    Seg("hand (tendon-driven fingers, tactile, palm camera)", 0.7, 0.18, 0.40, 2),
    Seg("thigh (hip roll/pitch, knee actuators)", 7.6, 0.42, 0.38, 2),
    Seg("shank (2 ankle actuators + linkage)", 4.4, 0.42, 0.35, 2),
    Seg("foot (sole, F/T sensing)", 1.3, 0.075, 0.50, 2),
]
SEG = {s.name.split(" (")[0]: s for s in SEGMENTS}

def total_mass() -> float:
    return sum(s.mass * s.qty for s in SEGMENTS)

L_UA, L_FA, L_H = SEG["upper arm"].length, SEG["forearm"].length, SEG["hand"].length
L_TH, L_SH = SEG["thigh"].length, SEG["shank"].length
GRIP = 0.08             # wrist axis to grip centre, m
TOE_LEVER = 0.18        # ankle axis to toe line, m
HIP_HALF = 0.09         # hip joint to body centreline, m
ANKLE_LEVER = 1.2       # ankle crank / actuator crank ratio of the push-rod linkage

# --------------------------------------------------------- requirement cases
@dataclass
class Req:
    joint: str
    qty: int
    peak: float     # Nm, repeated peak incl. margin
    cont: float     # Nm, RMS / continuous incl. margin
    speed: float    # rad/s, max joint speed needed
    basis: str
    min_margin: float = 1.0   # extra over MARGIN for impact-prone joints
    max_od: float = 999.0     # mm, envelope the limb can hold (rev C body layout)

def arm_cases() -> list[Req]:
    ua, fa, h = SEG["upper arm"], SEG["forearm"], SEG["hand"]
    # shoulder pitch: arm straight out, 3 kg at the grip
    m_sh = (ua.mass * ua.com * L_UA + fa.mass * (L_UA + fa.com * L_FA)
            + h.mass * (L_UA + L_FA + h.com * L_H)
            + PAYLOAD_REACH * (L_UA + L_FA + GRIP)) * G
    i_sh = (ua.mass * (ua.com * L_UA) ** 2 + fa.mass * (L_UA + fa.com * L_FA) ** 2
            + (h.mass + PAYLOAD_REACH) * (L_UA + L_FA + GRIP) ** 2)
    alpha = 8.0  # rad/s^2, brisk arm motion
    sh_peak = (m_sh + i_sh * alpha) * MARGIN
    # elbow: forearm horizontal, 5 kg close-in
    m_el = (fa.mass * fa.com * L_FA + h.mass * (L_FA + h.com * L_H)
            + PAYLOAD_CLOSE * (L_FA + GRIP)) * G
    el_peak = m_el * 1.15 * MARGIN
    # wrist pitch/yaw: hand horizontal with 3 kg
    m_wr = (h.mass * h.com * L_H + PAYLOAD_REACH * GRIP) * G
    wr_peak = m_wr * 1.2 * MARGIN
    return [
        Req("shoulder pitch", 2, sh_peak, 0.5 * sh_peak, 3.0,
            f"arm horizontal, {PAYLOAD_REACH:.0f} kg at grip, {alpha:.0f} rad/s^2"),
        Req("shoulder roll", 2, sh_peak, 0.5 * sh_peak, 3.0, "same as shoulder pitch (arm abducted 90 deg)"),
        Req("shoulder yaw", 2, 0.5 * el_peak, 0.25 * el_peak, 3.0, "rotates loaded forearm about upper-arm axis"),
        Req("elbow", 2, el_peak, 0.5 * el_peak, 3.0, f"forearm horizontal, {PAYLOAD_CLOSE:.0f} kg close-in"),
        Req("forearm roll", 2, wr_peak, 0.5 * wr_peak, 4.0, "wrist pronation with loaded hand"),
        Req("wrist pitch", 2, wr_peak, 0.5 * wr_peak, 4.0, f"hand horizontal, {PAYLOAD_REACH:.0f} kg at grip"),
        Req("wrist yaw", 2, wr_peak, 0.5 * wr_peak, 4.0, "as wrist pitch"),
    ]

def trunk_cases() -> list[Req]:
    head = SEG["head"]
    m_up = (SEG["torso"].mass + head.mass + 2 * (SEG["upper arm"].mass
            + SEG["forearm"].mass + SEG["hand"].mass) + PAYLOAD)
    com_h = 0.25  # m, waist pitch axis to upper-body COM
    waist_pitch = m_up * G * com_h * math.sin(math.radians(45)) * 1.2 * MARGIN
    neck = head.mass * G * 0.08 * 1.3 * MARGIN
    waist_yaw = 0.30 * (MASS_LIMIT + PAYLOAD) * MARGIN  # gait yaw reaction, ~0.3 Nm/kg
    return [
        Req("neck pitch", 1, neck, 0.6 * neck, 3.0, "head 3 kg, COM 80 mm off pivot, +30% accel"),
        Req("neck yaw", 1, 0.5 * neck, 0.3 * neck, 4.0, "head inertia only"),
        Req("waist pitch", 1, waist_pitch, 0.4 * waist_pitch, 2.0,
            f"{m_up:.1f} kg upper body leaned 45 deg, COM {com_h*1000:.0f} mm, +20% accel"),
        Req("waist yaw", 1, waist_yaw, 0.4 * waist_yaw, 2.0, "gait yaw reaction ~0.3 Nm/kg"),
        Req("waist roll", 1, waist_pitch, 0.4 * waist_pitch, 2.0,
            "parallel roll+pitch pair (layout C.1): 2nd drive of the pair, sized like the pitch drive"),
    ]

def leg_cases() -> list[Req]:
    m = MASS_LIMIT + PAYLOAD          # legs carry the robot and the 20 kg box
    sh, ft, th = SEG["shank"], SEG["foot"], SEG["thigh"]
    # stairs, 180 mm step up, single support: knee flex 60 deg, shank lean 25 deg
    a, b = math.radians(25), math.radians(35)
    m_above_knee = m - sh.mass - ft.mass
    knee_stairs = m_above_knee * G * L_SH * math.sin(a) * 1.2
    # deep squat, both legs, knee 100 deg, shank lean 35 deg
    knee_squat = (m - 2 * (sh.mass + ft.mass)) / 2 * G * L_SH * math.sin(math.radians(35))
    knee_walk = 1.0 * m            # crouched robot gait ~1.0 Nm/kg (human 0.6)
    knee = max(knee_stairs, knee_squat, knee_walk) * MARGIN
    knee_cont = 0.45 * knee_walk * MARGIN   # RMS over level walking
    # hip pitch: stumble recovery 1.5 Nm/kg; stairs static
    x_hip = L_SH * math.sin(a) - L_TH * math.sin(b)
    hip_stairs = (m - sh.mass - ft.mass - th.mass) * G * abs(x_hip)
    hip_pitch = max(1.5 * m, hip_stairs) * MARGIN
    hip_pitch_cont = 0.45 * 0.8 * m * MARGIN  # gait hip 0.8 Nm/kg, RMS
    # hip roll: single support, mass above hip carried off the stance hip
    m_above_hip = m - (th.mass + sh.mass + ft.mass)
    hip_roll = max(m_above_hip * G * HIP_HALF * 1.2, 0.9 * m) * MARGIN
    hip_yaw = 0.25 * m * MARGIN
    # ankle pitch: whole robot on the toe line of one foot
    ankle_pitch = max(m * G * TOE_LEVER, 1.5 * m) * MARGIN
    ankle_roll = m * G * 0.05 * MARGIN   # COP at sole edge, 50 mm
    # two shank actuators drive the ankle through a parallel linkage:
    # pitch = both together, roll = differential. Each carries half the
    # pitch moment plus half the roll moment through a 1:1 crank.
    per_ankle_act = (0.5 * ankle_pitch + 0.5 * ankle_roll) / ANKLE_LEVER
    per_ankle_cont = 0.45 * 0.5 * 1.5 * m * MARGIN / ANKLE_LEVER
    return [
        Req("hip yaw", 2, hip_yaw, 0.4 * hip_yaw, 3.0, "turning in stance ~0.25 Nm/kg", LEG_MIN),
        Req("hip roll", 2, hip_roll, 0.45 * hip_roll, 3.0,
            f"single support, {m_above_hip:.1f} kg at {HIP_HALF*1000:.0f} mm; gait 0.9 Nm/kg", LEG_MIN),
        Req("hip pitch", 2, hip_pitch, hip_pitch_cont, 6.0, "stumble recovery 1.5 Nm/kg; stairs", LEG_MIN),
        Req("knee", 2, knee, knee_cont, 7.0,
            f"stairs {knee_stairs:.0f} Nm, squat {knee_squat:.0f} Nm, crouched gait {knee_walk:.0f} Nm", LEG_MIN),
        Req("ankle actuator (x2 per leg)", 4, per_ankle_act, per_ankle_cont, 5.0 * ANKLE_LEVER,
            f"ankle pitch {ankle_pitch:.0f} Nm (body on toe line {TOE_LEVER*1000:.0f} mm), "
            f"roll {ankle_roll:.0f} Nm, split over 2 linked actuators, crank ratio {ANKLE_LEVER}:1", LEG_MIN),
    ]

# bottom-up mass check (everything that is not a body actuator), kg
BOTTOM_UP = {
    "hands: 2 x ~20 DOF tendon hands incl. forearm actuators, tactile, palm cameras": 2.6,
    "battery 20S4P P45B (72 V, 1.30 kWh) + BMS + hot-swap case": 7.2,
    "compute (T5000 module, carrier, cooling)": 1.3,
    "sensors (360 camera ring, IMU, foot F/T, mic array, safety lidar)": 1.4,
    "wiring, power distribution, connectors": 1.8,
    "thermal (heat spreaders, torso fans and ducts)": 0.8,
    "structure (7075 links, pelvis, chest frame, feet)": 12.0,
    "shells, foam and textile covers": 5.0,
}
STRUCTURE_FLOOR = 9.0   # kg: below this the links cannot carry the leg cases (Phase 2 check)

# ---------------------------------------------------------------- parts
# Market specs, read 2026-12-07.
# Motors: CubeMars RI frameless (cubemars.com product pages), 48 V.
MOTORS = {
    # RI50 KV100 (robotshop listing, read 2026-12-08): 54 OD, 22 bore, 24 high, 180.8 g, 0.58 / 1.67 Nm, KV 96
    "RI50":  dict(peak=1.67, rated=0.58, rated_rpm=3020, noload_rpm=96 * 48, mass=0.181, od=54, bore=22, price=77.90),
    "RI60":  dict(peak=1.63, rated=0.57, rated_rpm=3190, noload_rpm=5064, mass=0.156, od=60, bore=30, price=98.90),
    "RI80":  dict(peak=4.10, rated=1.45, rated_rpm=2430, noload_rpm=2960, mass=0.411, od=85, bore=40.5, price=132.90),
    "RI100": dict(peak=4.95, rated=1.76, rated_rpm=2825, noload_rpm=5040, mass=0.500, od=104, bore=45, price=148.90),
    # RI115-PH KV40 (store.tmotor.com goods-1360, read 2026-12-08): 16 Nm peak, 5.5 Nm cont, 1108 g, 74 mm bore
    "RI115": dict(peak=16.0, rated=5.5, rated_rpm=1430, noload_rpm=40 * 48, mass=1.108, od=115, bore=74, price=253.95),
}
# Rev C bus: 20S (72 V nominal), the Unitree H2 class (75.6 V max). Catalogue speeds are at 48 V and scale with voltage.
BUS_V = 72.0
for _m in MOTORS.values():
    _m["noload_rpm"] *= BUS_V / 48.0
    _m["rated_rpm"] *= BUS_V / 48.0
# Strain wave gears: Harmonic Drive CSG-2A component sets (harmonicdrive.net
# CSG-2A rating table). max_in = grease max input speed from CSF/CSG catalog.
GEARS = {
    (14, 100): dict(rated=10, rep=36, mom=70, max_in=8500, mass=0.09, od=50),
    (17, 100): dict(rated=31, rep=70, mom=143, max_in=7300, mass=0.15, od=60),
    (20, 50):  dict(rated=33, rep=73, mom=127, max_in=6500, mass=0.28, od=70),
    (20, 100): dict(rated=52, rep=107, mom=191, max_in=6500, mass=0.28, od=70),
    (25, 50):  dict(rated=51, rep=127, mom=242, max_in=5600, mass=0.42, od=85),
    (25, 100): dict(rated=87, rep=204, mom=369, max_in=5600, mass=0.42, od=85),
    (32, 50):  dict(rated=99, rep=281, mom=497, max_in=4800, mass=0.89, od=110),
    (32, 100): dict(rated=178, rep=433, mom=841, max_in=4800, mass=0.89, od=110),
    # In-house cycloidal drive for the high-speed leg joints (rev C): discs cut from pre-hardened 4140 on the 1100MX,
    # bought ground pins and bearings. DESIGN TARGETS, not catalogue values: proven on the Phase 1 dyno before use.
    ("CY", 21): dict(rated=120, rep=320, mom=640, max_in=4000, mass=1.15, od=130, target=True),
}
MAX_TYPES = 6       # actuator part numbers allowed in the family
EFF = 0.70          # strain-wave efficiency, conservative at low temp/speed
OTHER_MASS = 0.12   # output crossed-roller bearing, encoders, driver board, kg
HOUSING_FACTOR = 0.45  # machined 7075 housing + flanges as share of motor+gear

@dataclass
class Act:
    name: str
    motor: str
    gear: tuple
    peak: float
    cont: float
    mom: float
    max_speed: float
    rated_speed: float
    mass: float
    od: float

def build_act(motor: str, gear: tuple, name: str = "") -> Act:
    mo, ge = MOTORS[motor], GEARS[gear]
    n = gear[1]
    peak = min(mo["peak"] * n * EFF, ge["rep"])
    cont = min(mo["rated"] * n * EFF, ge["rated"])
    max_rpm = min(mo["noload_rpm"], ge["max_in"]) / n
    rated_rpm = mo["rated_rpm"] / n
    mass = (mo["mass"] + ge["mass"]) * (1 + HOUSING_FACTOR) + OTHER_MASS
    od = max(mo["od"], ge["od"]) + 14     # rev B CAD: housing wall + bolt flange adds 14 mm (NA-S 74, NA-XL 124)
    eff = 0.85 if gear[0] == "CY" else EFF
    peak = min(mo["peak"] * n * eff, ge["rep"])
    cont = min(mo["rated"] * n * eff, ge["rated"])
    return Act(name or f"{motor}+{_gname(gear)}", motor, gear, peak, cont, ge["mom"],
               max_rpm * 2 * math.pi / 60, rated_rpm * 2 * math.pi / 60, mass, od)

def _gname(g):
    return f"CY-{g[1]}" if g[0] == "CY" else f"CSG-{g[0]}-{g[1]}"
CANDIDATES = {f"{m}+{_gname(g)}": build_act(m, g) for m in MOTORS for g in GEARS}
FAMILY: dict[str, Act] = {}
SIZE_NAMES = ["NA-XS", "NA-S", "NA-M", "NA-L", "NA-XL", "NA-XXL"]

def fits(a: Act, r: Req) -> list[str]:
    bad = []
    if a.peak < r.peak * r.min_margin: bad.append(f"peak {a.peak:.0f}<{r.peak:.0f}")
    if a.cont < r.cont: bad.append(f"cont {a.cont:.0f}<{r.cont:.0f}")
    if a.max_speed < r.speed: bad.append(f"speed {a.max_speed:.1f}<{r.speed:.1f}")
    if a.mom < r.peak * IMPACT: bad.append(f"impact {a.mom:.0f}<{r.peak*IMPACT:.0f}")
    if a.od > r.max_od: bad.append(f"OD {a.od:.0f}>{r.max_od:.0f}")
    return bad

def pick(r: Req, fam=None) -> str:
    fam = FAMILY if fam is None else fam
    ok = [a for a in fam.values() if not fits(a, r)]
    return min(ok, key=lambda a: a.mass).name if ok else "NONE"

def optimise_family(reqs: list[Req], max_types: int = 3) -> dict[str, Act]:
    """Choose the set of at most max_types actuators that covers every
    joint at the lowest total actuator mass (fewer part numbers = fewer
    housings, fixtures and CAM programs to keep)."""
    from itertools import combinations
    best = None
    names = list(CANDIDATES)
    for k in range(1, max_types + 1):
        for combo in combinations(names, k):
            fam = {n: CANDIDATES[n] for n in combo}
            total, ok = 0.0, True
            for r in reqs:
                c = pick(r, fam)
                if c == "NONE":
                    ok = False; break
                total += fam[c].mass * r.qty
            if ok and (best is None or total < best[0] - 1e-9):
                best = (total, combo)
    assert best, "no family covers all joints"
    acts = sorted((CANDIDATES[n] for n in best[1]), key=lambda a: a.peak)
    fam = {}
    for nm, a in zip(SIZE_NAMES, acts):
        a = Act(**{**asdict(a), "name": nm}); a.model = f"{a.motor} + {_gname(a.gear)}"
        fam[nm] = a
    return fam

# envelope each limb can hold at that joint, mm (rev C body layout, concept/fitcheck.py)
MAX_OD = {"shoulder pitch": 100, "shoulder roll": 100, "shoulder yaw": 80, "elbow": 86, "forearm roll": 72,
          "wrist pitch": 68, "wrist yaw": 68, "neck pitch": 68, "neck yaw": 72, "hip yaw": 92,
          "ankle actuator (x2 per leg)": 100}

def main() -> dict:
    reqs = arm_cases() + trunk_cases() + leg_cases()
    for r in reqs:
        r.max_od = MAX_OD.get(r.joint, r.max_od)
    FAMILY.clear(); FAMILY.update(optimise_family(reqs, MAX_TYPES))
    rows = []
    for r in reqs:
        choice = pick(r)
        a = FAMILY.get(choice)
        rows.append(dict(joint=r.joint, qty=r.qty, req_peak_Nm=round(r.peak, 1),
                         req_cont_Nm=round(r.cont, 1), req_speed_rad_s=r.speed,
                         actuator=choice,
                         act_peak_Nm=round(a.peak, 1) if a else None,
                         act_cont_Nm=round(a.cont, 1) if a else None,
                         act_max_speed_rad_s=round(a.max_speed, 2) if a else None,
                         peak_margin=round(a.peak / r.peak, 2) if a else None,
                         basis=r.basis))
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["actuator"]] = counts.get(row["actuator"], 0) + row["qty"]
    act_mass = sum(FAMILY[k].mass * q for k, q in counts.items() if k in FAMILY)
    bottom_up = dict(BOTTOM_UP)
    bottom_up["body actuators (31)"] = round(act_mass, 2)
    measured = HERE.parent / "phase1" / "out" / "family.json"
    REV_B_MODELS = {"NA-S": "RI60 + CSG-14-100", "NA-M": "RI60 + CSG-20-100", "NA-L": "RI80 + CSG-25-50", "NA-XL": "RI100 + CSG-32-50"}
    same = all(REV_B_MODELS.get(k) == getattr(v, "model", None) for k, v in FAMILY.items() if k in REV_B_MODELS)
    if measured.exists() and same:   # Phase 1 CAD weights replace the Phase 0 allowance (only for the same family)
        fam = json.loads(measured.read_text())
        act_mass = sum(fam[k]["total_kg"] * q for k, q in counts.items() if k in fam)
        bottom_up["body actuators (31)"] = round(act_mass, 2)
    # Structure gets what is left under the mass limit (user decisions 2026-12-08).
    k = "structure (7075 links, pelvis, chest frame, feet)"
    rest = sum(v for n, v in bottom_up.items() if n != k)
    bottom_up[k] = round(MASS_LIMIT - rest, 2)
    structure_warning = None
    if bottom_up[k] < STRUCTURE_FLOOR:   # Phase 2 must prove the links at this mass or recover it elsewhere
        structure_warning = f"structure allowance {bottom_up[k]} kg is below the {STRUCTURE_FLOOR} kg estimate floor"
        print("WARNING:", structure_warning)
    out = dict(
        bottom_up_mass=bottom_up,
        bottom_up_total_kg=round(sum(bottom_up.values()), 2),
        structure_warning=structure_warning,
        targets=dict(height_m=HEIGHT, mass_limit_kg=MASS_LIMIT, payload_reach_kg=PAYLOAD_REACH,
                     payload_close_kg=PAYLOAD_CLOSE, margin=MARGIN, impact_factor=IMPACT),
        segments=[asdict(s) for s in SEGMENTS],
        segment_mass_total_kg=round(total_mass(), 2),
        family={k: {**asdict(v), "model": v.model, "peak": round(v.peak, 1), "cont": round(v.cont, 1),
                    "max_speed": round(v.max_speed, 2), "rated_speed": round(v.rated_speed, 2),
                    "mass": round(v.mass, 3)} for k, v in FAMILY.items()},
        joints=rows,
        actuator_counts=counts,
        body_actuator_mass_kg=round(act_mass, 2),
    )
    (HERE / "budget.json").write_text(json.dumps(out, indent=2))
    with open(HERE / "joint_budget.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    return out

if __name__ == "__main__":
    o = main()
    print(f"segment mass {o['segment_mass_total_kg']} kg (limit {MASS_LIMIT})")
    for k, v in o["family"].items():
        print(f"{k:6s} {v['model']:20s} peak {v['peak']:6.1f} cont {v['cont']:6.1f} mom {v['mom']:4d} "
              f"vmax {v['max_speed']:5.2f} rad/s  mass {v['mass']:.2f} kg  OD {v['od']:.0f}")
    for r in o["joints"]:
        print(f"{r['joint']:28s} x{r['qty']} need {r['req_peak_Nm']:6.1f}/{r['req_cont_Nm']:5.1f} Nm "
              f"{r['req_speed_rad_s']:.1f} rad/s -> {r['actuator']:8s} margin {r['peak_margin']}")
    print("bottom-up", o["bottom_up_total_kg"], "kg")
    print("counts", o["actuator_counts"], "actuator mass", o["body_actuator_mass_kg"], "kg")
