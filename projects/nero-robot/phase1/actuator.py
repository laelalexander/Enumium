"""Nero actuator family NA-S / NA-M / NA-L / NA-XL - one parametric template (rev B).

Same architecture in every size (see README):
  frameless motor -> rotor hub on two sealed deep-groove bearings -> keyed
  wave generator -> flexspline boss bolted to the output flange through a
  clamp ring that also holds the inner race of a slim crossed roller ->
  outer race in the front housing nose. Circular spline clamped between the
  two housings by screws inserted from the front before the output
  sub-assembly goes in. Output angle from a rod through the hollow hub to an
  on-axis magnet over the driver PCB; motor angle from a ring magnet on the
  hub end.

Axis Z, output toward +Z, origin = rear face of the circular spline (CS).
mm throughout. Values flagged VERIFY in GEARS / MOTORS come from catalog
tables or scaling and are checked against vendor STEP before drawings are
released.

    python actuator.py            # all four sizes
    python actuator.py NA-XL      # one size
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path

from build123d import (Align, Box, BuildPart, Compound, Cylinder, Location,
                       Locations, Mode, PolarLocations, Part, export_step,
                       export_stl)

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
MIN = (Align.CENTER, Align.CENTER, Align.MIN)
MAX = (Align.CENTER, Align.CENTER, Align.MAX)

# ------------------------------------------------------------ catalog data
# Harmonic Drive CSG-2A component sets. Bolt data from the CSG/CSF catalog
# (CS / FS bolt tables), OD from the dimension table. Cup length, cup OD,
# WG envelope and standard bore: VERIFY against vendor STEP.
GEARS = {
    14: dict(cs_od=50.0, cs_w=8.0, cs_pcd=44.0, cs_n=8, cs_m=3, cs_hole=3.5, cs_tq=2.0,
             fs_pcd=17.0, fs_n=6, fs_m=4, fs_tq=5.4, fs_boss_z=19.0, cup_od=38.0,
             boss_hole=8.0, wg_bore=6.0, wg_od=35.0, wg_z0=-3.0, wg_z1=7.0, mass=0.09),
    20: dict(cs_od=70.0, cs_w=16.0, cs_pcd=62.0, cs_n=16, cs_m=3, cs_hole=3.5, cs_tq=2.0,
             fs_pcd=24.0, fs_n=8, fs_m=5, fs_tq=10.8, fs_boss_z=27.0, cup_od=53.0,
             boss_hole=12.0, wg_bore=9.0, wg_od=50.0, wg_z0=-4.0, wg_z1=9.0, mass=0.28),
    25: dict(cs_od=85.0, cs_w=16.0, cs_pcd=75.0, cs_n=16, cs_m=4, cs_hole=4.5, cs_tq=4.5,
             fs_pcd=30.0, fs_n=8, fs_m=6, fs_tq=18.4, fs_boss_z=34.0, cup_od=65.0,
             boss_hole=16.0, wg_bore=11.0, wg_od=60.0, wg_z0=-5.0, wg_z1=11.0, mass=0.42),
    32: dict(cs_od=110.0, cs_w=16.0, cs_pcd=100.0, cs_n=16, cs_m=5, cs_hole=5.5, cs_tq=9.0,
             fs_pcd=40.0, fs_n=8, fs_m=8, fs_tq=44.4, fs_boss_z=43.0, cup_od=84.0,
             boss_hole=23.6, wg_bore=14.0, wg_od=78.0, wg_z0=-6.0, wg_z1=14.0, mass=0.89),
}
# CubeMars RI frameless (cubemars.com). Stator ID VERIFY.
MOTORS = {
    "RI60":  dict(od=60.0, length=23.0, rotor_id=30.0, stator_id=40.0, mass=0.156),
    "RI80":  dict(od=85.0, length=27.0, rotor_id=40.5, stator_id=58.0, mass=0.411),
    "RI100": dict(od=104.0, length=26.0, rotor_id=45.0, stator_id=74.0, mass=0.500),
}
# IKO CRBS slim crossed roller (d, D, B, C kN, C0 kN, kg) - IKO catalog
CRBS = {
    "CRBS 508": (50, 66, 8, 4.90, 6.17, 0.084),
    "CRBS 608": (60, 76, 8, 5.35, 7.31, 0.094),
    "CRBS 708": (70, 86, 8, 5.74, 8.44, 0.108),
    "CRBS 1008": (100, 116, 8, 6.85, 11.9, 0.152),
}
# 68xx sealed deep-groove (d, D, B, kg)
DG = {"6800": (10, 19, 5, 0.005), "6802": (15, 24, 5, 0.007), "6803": (17, 26, 5, 0.008),
      "6804": (20, 32, 7, 0.018), "6805": (25, 37, 7, 0.022)}
TAP = {2.5: 2.05, 3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0, 8: 6.8}
CLEAR = {2.5: 2.9, 3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0}           # ISO 273 medium
HEAD_D = {2.5: 4.5, 3: 5.5, 4: 7.0, 5: 8.5, 6: 10.0, 8: 13.0}        # ISO 4762
HEAD_H = {2.5: 2.5, 3: 3.0, 4: 4.0, 5: 5.0, 6: 6.0, 8: 8.0}
KEY = {6: (2, 1.2), 9: (3, 1.8), 11: (4, 2.5), 14: (5, 3.0)}         # DIN 6885 b, t1
RHO = {"7075": 2810, "6061": 2700, "Ti": 4430}

@dataclass
class Spec:
    name: str
    joints: str
    motor: str
    gear: int
    ratio: int
    crb: str
    brg_front: str
    brg_rear: str
    rod_d: float
    wall: float = 2.5            # motor-zone wall, 7075 (stator bonded, carries ~5 Nm)
    mount_m: int = 5
    out_m: int = 5
    ring_m: float = 3.0
    lip_t: float = 6.0
    clamp_t: float = 3.0
    mount_t: float = 6.0
    genuine_hd: bool = False

SPECS = {
    "NA-S": Spec("NA-S", "shoulder yaw, forearm roll, wrist x2, neck x2, waist yaw, hip yaw (x13)",
                 "RI60", 14, 100, "CRBS 508", "6800", "6802", 2.5, mount_m=4, out_m=4,
                 ring_m=2.5, lip_t=4.0, clamp_t=2.0, mount_t=5.0),
    "NA-M": Spec("NA-M", "shoulder pitch/roll, elbow, waist pitch, hip roll (x9)",
                 "RI60", 20, 100, "CRBS 608", "6800", "6802", 2.5, mount_m=4, out_m=4,
                 ring_m=2.5, lip_t=5.0, clamp_t=2.0, mount_t=5.0),
    "NA-L": Spec("NA-L", "ankle (2 per leg, push-rod linkage) (x4)",
                 "RI80", 25, 50, "CRBS 708", "6802", "6804", 3.0, lip_t=5.0, clamp_t=2.5,
                 genuine_hd=True),
    "NA-XL": Spec("NA-XL", "hip pitch, knee (x4)",
                  "RI100", 32, 50, "CRBS 1008", "6803", "6805", 4.0, genuine_hd=True),
}

# ------------------------------------------------------------ helpers
TURNED_ONLY = False   # True: build the lathe profile only (no holes, keys, windows) for section drawings

def PL(radius, count, start_angle=0.0):
    if TURNED_ONLY:
        return Locations((1.0e4, 0, 0))
    return PolarLocations(radius, count, start_angle=start_angle)

def XLoc(xyz):
    return Locations((1.0e4, 0, 0) if TURNED_ONLY else xyz)

def cyl(d, z0, h, mode=Mode.ADD, x=0.0, y=0.0):
    with Locations((x, y, z0)):
        Cylinder(d / 2, h, align=MIN, mode=mode)

REC: list = []        # hole patterns of the part being built (read by the drawing generator)
FEAT: list = []       # milled non-axisymmetric features (read by the CAM generator)

def ring_holes(z, pcd, n, d, depth, start=0.0, down=True):
    REC.append(dict(z=z, pcd=pcd, n=n, d=d, depth=depth, start=start, down=down))
    with Locations((0, 0, z)):
        with PL(pcd / 2, n, start_angle=start):
            Cylinder(d / 2, depth, align=MAX if down else MIN, mode=Mode.SUBTRACT)

class Layout:
    """All derived dimensions of one size; every part reads from here."""
    def __init__(self, s: Spec):
        g, m = GEARS[s.gear], MOTORS[s.motor]
        d, D, B, *_ = CRBS[s.crb]
        f, r = DG[s.brg_front], DG[s.brg_rear]
        self.s, self.g, self.m = s, g, m
        self.crb_d, self.crb_D, self.crb_B = d, D, B
        self.bf, self.br = f, r
        cm = g["cs_m"]
        # CS clamp: pilots in both housings, 1 mm gap so the CS is clamped
        self.p_rear = min(6.0, g["cs_w"] / 2 - 1.0)
        self.z_fh0 = self.p_rear + 1.0
        self.web_t = max(4.0, round(1.6 * cm))
        self.z_web1 = g["cs_w"] + self.web_t
        self.head_bore = 2 * (g["cs_pcd"] / 2 + HEAD_D[cm] / 2 + 1.0)
        assert self.head_bore < D - 1.0, f"{s.name}: CS screw heads would not pass the CRB seat"
        assert g["fs_boss_z"] >= self.z_web1 + HEAD_H[cm] + 1.0, f"{s.name}: no room for CS screw heads"
        assert d > g["cup_od"] + 2.0, f"{s.name}: CRB bore too small for the flexspline cup"
        self.z_boss = g["fs_boss_z"]
        self.z_fl0 = self.z_boss + s.clamp_t           # flange rear / CRB rear
        self.z_crb1 = self.z_fl0 + B
        self.z_fl1 = self.z_crb1 + s.lip_t             # output face
        self.z_fh1 = self.z_crb1
        self.od_fh = D + 2 * max(s.wall, 4.0)
        self.od_mount = self.od_fh + 16.0
        self.pcd_mount = self.od_fh + 8.0
        self.pcd_ring = (D + self.od_fh) / 2
        # rear side
        self.wg_cav = g["wg_od"] + 6.0
        self.z_bulk1 = g["wg_z0"] - 2.0
        self.z_bulk0 = self.z_bulk1 - (f[2] + 3.0)
        self.z_st1 = self.z_bulk0
        self.z_st0 = self.z_st1 - m["length"]
        self.z_rh0 = self.z_st0 - 4.0
        self.od_rh_motor = m["od"] + 2 * s.wall
        self.od_rh = max(self.od_rh_motor, g["cs_od"] + 2 * max(s.wall, 4.0))
        self.od_cs_zone = max(self.od_rh_motor, g["cs_pcd"] + 2 * TAP[cm] + 4.0)
        self.rc_t = r[2] + 6.0
        self.z_rc0 = self.z_rh0 - self.rc_t
        self.z_cap0 = self.z_rc0 - 2.0
        self.pcd_cover = m["od"] + 5.0
        self.od_rear_ring = self.pcd_cover + 6.0
        self.rear_ring_h = 7.5                       # rev B.1: 6 mm M2.5 tap + drill point + 0.9 floor
        # rev B.1: blind tapped depths limited by the material under them (drill point + 1 mm floor)
        self.cs_tap_depth = min(2.5 * cm + 2, -self.z_bulk0 - 0.3 * TAP[cm] - 1.0)
        self.ring_tap_depth = min(2.5 * s.ring_m + 1, (B + 1.5) - 0.3 * TAP[s.ring_m] - 1.0)
        assert self.cs_tap_depth - 2 * {2.5: .45, 3: .5, 4: .7, 5: .8}[cm] >= 1.5 * cm, f"{s.name}: CS thread too short"
        self.out_pcd = round(0.85 * d)
        self.spigot_id = min(d - 12.0, self.out_pcd - TAP[s.out_m] - 3.0)   # rev B.1: output taps in solid
        # rev B.1: output pilot recess clears the FS boss taps, which run through into it
        self.pilot_d = float(max(round(0.45 * d), math.ceil(g["fs_pcd"] + TAP[g["fs_m"]] + 3.0)))
        self.fs_tap_depth = round(min(2 * g["fs_m"] + 2, B + s.lip_t - 2.0), 2)
        self.pcb_d = min(m["od"] - 4.0, self.pcd_cover - 8.0)

# ------------------------------------------------------------ parts
def rear_housing(L: Layout) -> Part:
    s, g, m = L.s, L.g, L.m
    with BuildPart() as p:
        cyl(L.od_rh_motor, L.z_rh0, L.p_rear - L.z_rh0)
        cyl(L.od_cs_zone, L.z_bulk0, L.p_rear - L.z_bulk0)
        cyl(L.od_rh, -2.0, L.p_rear + 2.0)
        cyl(L.od_rear_ring, L.z_rh0, L.rear_ring_h)
        cyl(g["cs_od"], 0.0, L.p_rear, Mode.SUBTRACT)                       # CS pilot H7
        cyl(L.wg_cav, L.z_bulk1, -L.z_bulk1, Mode.SUBTRACT)                 # WG cavity
        cyl(L.bf[1], L.z_bulk0, L.bf[2], Mode.SUBTRACT)                     # front bearing H7
        cyl(L.bf[1] - 4.0, L.z_bulk0, L.z_bulk1 - L.z_bulk0, Mode.SUBTRACT) # shoulder lip
        cyl(m["od"], L.z_rh0, L.z_st1 - L.z_rh0, Mode.SUBTRACT)             # stator H7
        # bulkhead = 3 mm diaphragm (seals gear grease from the motor) + bearing boss + outer
        # ring that carries the tapped CS holes and the stator shoulder; pocket from the motor side
        r_in = L.bf[1] / 2 + 3.0
        r_out = g["cs_pcd"] / 2 - TAP[g["cs_m"]] / 2 - 1.5
        if r_out - r_in > 3.0:
            with Locations((0, 0, L.z_bulk0)):
                Cylinder(r_out, L.z_bulk1 - 3.0 - L.z_bulk0, align=MIN, mode=Mode.SUBTRACT)
                Cylinder(r_in, L.z_bulk1 - 3.0 - L.z_bulk0, align=MIN)
                Cylinder(L.bf[1] / 2, L.bf[2], align=MIN, mode=Mode.SUBTRACT)
        # annular relief outside the tapped ring, from the motor side, 3 mm skin to the CS face
        r_a = g["cs_pcd"] / 2 + TAP[g["cs_m"]] / 2 + 1.5
        r_b = m["od"] / 2 - 2.0
        if r_b - r_a > 2.0:
            with Locations((0, 0, L.z_bulk0)):
                Cylinder(r_b, -L.z_bulk0 - 3.0, align=MIN, mode=Mode.SUBTRACT)
                Cylinder(r_a, -L.z_bulk0 - 3.0, align=MIN)
            cyl(g["wg_od"] + 6.0, L.z_bulk1, -L.z_bulk1, Mode.SUBTRACT)
        ring_holes(0.0, g["cs_pcd"], g["cs_n"], TAP[g["cs_m"]], round(L.cs_tap_depth, 2))
        ring_holes(L.z_rh0, L.pcd_cover, 6, TAP[2.5], 6.0, 30.0, down=False)
    return p.part

def front_housing(L: Layout) -> Part:
    s, g = L.s, L.g
    with BuildPart() as p:
        cyl(max(g["cs_od"] + 2 * s.wall, L.od_fh - 6.0), L.z_fh0, L.z_web1 - L.z_fh0)   # CS + web zone
        cyl(L.head_bore + 2 * s.wall, L.z_web1, L.z_fl0 - L.z_web1)                      # head zone
        cyl(L.od_fh, L.z_fl0 - 1.5, L.z_fh1 - L.z_fl0 + 1.5)                             # CRB zone
        cyl(L.od_mount, L.z_fh0, s.mount_t)
        cyl(g["cs_od"], L.z_fh0, g["cs_w"] - L.z_fh0, Mode.SUBTRACT)        # CS pilot H7
        cyl(g["cup_od"] + 8.0, g["cs_w"], L.web_t, Mode.SUBTRACT)            # web bore
        cyl(L.head_bore, L.z_web1, L.z_fl0 - L.z_web1, Mode.SUBTRACT)       # head clearance
        cyl(L.crb_D, L.z_fl0, L.z_fh1 - L.z_fl0, Mode.SUBTRACT)             # CRB seat H7
        ring_holes(L.z_web1, g["cs_pcd"], g["cs_n"], g["cs_hole"], L.web_t + 0.1)
        ring_holes(L.z_fh1, L.pcd_ring, 8, TAP[s.ring_m], round(L.ring_tap_depth, 2), 11.25)
        ring_holes(L.z_fh0 + s.mount_t, L.pcd_mount, 8, CLEAR[s.mount_m], s.mount_t + 0.1, 22.5)
        # scallops between the mounting lugs (lug width 2.4 x screw dia)
        sc_r = (3.1416 * L.pcd_mount / 8 - 2.4 * s.mount_m) / 2
        r_body = max(g["cs_od"] + 2 * s.wall, L.od_fh - 6.0) / 2
        sc_R = sc_r + (L.od_mount - L.od_fh) / 2
        sc_c = r_body + 0.5 + sc_R                    # rev B.1: scallop stops 0.5 mm off the body
        hx = L.pcd_mount / 2 * math.cos(math.radians(22.5))
        hy = L.pcd_mount / 2 * math.sin(math.radians(22.5))
        while math.hypot(hx - sc_c, hy) < sc_R + CLEAR[s.mount_m] / 2 + 1.5:   # >= 1.5 mm to the lug hole
            sc_c += 0.1
        FEAT.append(dict(kind="circ", what="scallop", z=L.z_fh0, depth=s.mount_t, n=8, start=0.0,
                         pcd=2 * sc_c, d=2 * sc_R, down=False))     # from the flange (-Z) face: CRB zone overhangs
        with Locations((0, 0, L.z_fh0)):
            with PL(sc_c, 8, start_angle=0.0):
                Cylinder(sc_R, s.mount_t, align=MIN, mode=Mode.SUBTRACT)
    return p.part

def output_flange(L: Layout) -> Part:
    s, g = L.s, L.g
    boss_r = g["fs_pcd"] / 2 + g["fs_m"] * 0.9 + 1.5
    with BuildPart() as p:
        cyl(L.crb_d, L.z_fl0, L.crb_B)                                      # spigot k5
        cyl(L.crb_d + 5.0, L.z_crb1, s.lip_t)                               # lip
        cyl(L.spigot_id, L.z_fl0, L.crb_B, Mode.SUBTRACT)                   # hollow spigot
        cyl(2 * boss_r, L.z_fl0, L.crb_B)                                   # FS boss hub
        ring_holes(L.z_fl0, g["fs_pcd"], g["fs_n"], TAP[g["fs_m"]], L.fs_tap_depth, down=False)
        cyl(s.rod_d, L.z_fl0, 2.5 * s.rod_d + 2, Mode.SUBTRACT)             # rod seat H7
        # 6 windows through the disc between the FS hub and the output bolt circle
        out_pcd0 = round(0.85 * L.crb_d)
        w_in, w_out = boss_r + 1.5, out_pcd0 / 2 - s.out_m - 1.0
        if w_out - w_in >= 4.0:
            FEAT.append(dict(kind="circ", what="window", z=L.z_fl1, depth=L.z_fl1 - L.z_fl0, n=6, start=30.0,
                             pcd=w_in + w_out, d=w_out - w_in, down=True))
            with Locations((0, 0, L.z_fl0)):
                with PL((w_in + w_out) / 2, 6, start_angle=30.0):
                    Cylinder((w_out - w_in) / 2, L.z_fl1 - L.z_fl0, align=MIN, mode=Mode.SUBTRACT)
        out_pcd = round(0.85 * L.crb_d)
        cyl(L.pilot_d, L.z_fl1 - 2.0, 2.0, Mode.SUBTRACT)                   # output pilot H7
        ring_holes(L.z_fl1, out_pcd, 12 if L.crb_d >= 70 else 8, TAP[s.out_m], 2 * s.out_m + 1, 15.0)
        ring_holes(L.z_fl1, out_pcd, 2, 4.0 if s.out_m == 4 else 5.0, 8.0)  # dowels H7
    return p.part

def rotor_hub(L: Layout) -> Part:
    s, g, m = L.s, L.g, L.m
    f, r = L.bf, L.br
    wg_end = g["wg_z1"] - 4.0
    with BuildPart() as p:
        cyl(r[0], L.z_rh0 - r[2], r[2])                                     # rear journal k5
        cyl(r[0] + 4.0, L.z_rh0, L.z_st0 - L.z_rh0)                         # shoulder
        cyl(m["rotor_id"], L.z_st0, m["length"])                            # rotor seat h6
        cyl(f[0] + 3.0, L.z_st1, 1.0)                                       # bearing shoulder
        cyl(f[0], L.z_st1 + 1.0, f[2])                                      # front journal k5
        cyl(g["wg_bore"], L.z_st1 + 1.0 + f[2], wg_end - (L.z_st1 + 1.0 + f[2]))  # WG journal g6
        cyl(r[0] - 3.0, L.z_rh0 - r[2] - 3.0, 3.0)                          # magnet carrier
        cyl(s.rod_d + 1.0, L.z_rh0 - r[2] - 4.0, 200.0, Mode.SUBTRACT)      # rod bore
        # lighten the rotor seat: bore from the rear, 2 mm skin under the rotor
        # core bore from the rear: 3 mm wall under the rear bearing, stops 2 mm behind the front web
        z_b0 = L.z_rh0 - r[2] - 3.0
        cyl(r[0] - 6.0, z_b0, L.z_st1 - 3.0 - z_b0, Mode.SUBTRACT)
        # face groove from the rear step: leaves a 2 mm sleeve under the rotor and a 3 mm front web
        with Locations((0, 0, L.z_st0)):
            gd = min(m["length"] - 3.0, 11.0)     # rev B.1: face-groove reach <= 25 mm from the hub end
            Cylinder(m["rotor_id"] / 2 - 2.0, gd, align=MIN, mode=Mode.SUBTRACT)
            Cylinder((r[0] + 4.0) / 2, gd, align=MIN)
            Cylinder((r[0] - 6.0) / 2, gd, align=MIN, mode=Mode.SUBTRACT)   # rev B.1: keep the core bore open
        b, t1 = KEY[int(g["wg_bore"])]
        klen = 0.8 * (wg_end - g["wg_z0"])
        FEAT.append(dict(kind="keyseat", b=b, t1=t1, z0=wg_end - 1.5 - klen, z1=wg_end - 1.5, shaft_d=g["wg_bore"]))
        with XLoc((g["wg_bore"] / 2 - t1 / 2 + 0.25, 0, wg_end - 1.5 - klen / 2)):
            Box(t1 + 0.5, b, klen, mode=Mode.SUBTRACT)
    return p.part

def rear_cover(L: Layout) -> Part:
    s, r = L.s, L.br
    with BuildPart() as p:
        cyl(L.od_rear_ring, L.z_rc0, L.rc_t)
        cyl(r[1], L.z_rh0 - r[2], r[2], Mode.SUBTRACT)                       # bearing H7
        cyl(r[1] - 4.0, L.z_rc0, L.rc_t, Mode.SUBTRACT)
        cyl(L.pcb_d, L.z_rc0, 6.0, Mode.SUBTRACT)                           # PCB pocket
        cyl(r[1] + 5.0, L.z_rc0, L.rc_t)
        cyl(r[1] - 4.0, L.z_rc0, L.rc_t, Mode.SUBTRACT)
        cyl(r[1], L.z_rh0 - r[2], r[2], Mode.SUBTRACT)
        # motor-side relief down to a 2.5 mm floor, rim stays for the cover screws
        with Locations((0, 0, L.z_rc0 + 6.0 + 2.0)):
            Cylinder(L.pcd_cover / 2 - 3.5, L.rc_t - 8.0, align=MIN, mode=Mode.SUBTRACT)
            Cylinder(r[1] / 2 + 2.5, L.rc_t - 8.0, align=MIN)
            Cylinder(r[1] / 2, L.rc_t - 8.0, align=MIN, mode=Mode.SUBTRACT)
        ring_holes(L.z_rc0, L.pcd_cover, 6, CLEAR[2.5], L.rc_t + 0.2, 30.0, down=False)
        ring_holes(L.z_rc0, L.pcd_cover, 6, 5.0, 2.7, 30.0, down=False)
    return p.part

def rear_cap(L: Layout) -> Part:
    with BuildPart() as p:
        cyl(L.pcb_d - 0.2, L.z_cap0, 2.0)
        FEAT.append(dict(kind="rect", what="connector window", x=L.pcb_d * 0.28, y=0.0, w=10.0, h=22.0,
                         z=L.z_cap0 + 2.0, depth=2.0, down=True))
        with XLoc((L.pcb_d * 0.28, 0, L.z_cap0)):
            Box(10.0, 22.0, 6.0, mode=Mode.SUBTRACT)                        # connector window
        ring_holes(L.z_cap0, L.pcb_d - 8.0, 4, 2.7, 2.2, 45, down=False)
    return p.part

def clamp_ring(L: Layout) -> Part:
    s = L.s
    with BuildPart() as p:
        cyl(L.od_fh, L.z_fh1, 3.0)
        cyl(L.crb_d + 7.0, L.z_fh1, 3.0, Mode.SUBTRACT)
        ring_holes(L.z_fh1 + 3.0, L.pcd_ring, 8, CLEAR[s.ring_m], 3.2, 11.25)
    return p.part

def fs_clamp(L: Layout) -> Part:
    s, g = L.s, L.g
    with BuildPart() as p:
        cyl(L.crb_d + 5.0, L.z_boss, s.clamp_t)
        cyl(g["boss_hole"] + 2.0, L.z_boss, s.clamp_t, Mode.SUBTRACT)
        ring_holes(L.z_boss + s.clamp_t, g["fs_pcd"], g["fs_n"], CLEAR[g["fs_m"]], s.clamp_t + 0.2)
        with Locations((0, 0, L.z_boss)):
            FEAT.append(dict(kind="circ", what="lightening", z=L.z_boss + s.clamp_t, depth=s.clamp_t, n=6, start=0.0,
                             pcd=2 * ((g["fs_pcd"] / 2 + L.crb_d / 2) / 2 + 1.0), d=2 * 0.22 * (L.crb_d / 2 - g["fs_pcd"] / 2), down=True))
            with PL((g["fs_pcd"] / 2 + L.crb_d / 2) / 2 + 1.0, 6):
                Cylinder(0.22 * (L.crb_d / 2 - g["fs_pcd"] / 2), s.clamp_t, align=MIN, mode=Mode.SUBTRACT)
    return p.part

def encoder_rod(L: Layout) -> Part:
    z0 = L.z_rh0 - L.br[2] - 5.0
    with BuildPart() as p:
        cyl(L.s.rod_d, z0, L.z_fl0 + 2.5 * L.s.rod_d - z0)
    return p.part

CUSTOM = [  # suffix, fn, material, route
    ("101_rear_housing", rear_housing, "7075-T651", "AF50 saw > 8L turn blank > 440MX op1/op2 (4th axis for radial)"),
    ("102_front_housing", front_housing, "7075-T651", "AF50 saw > 8L turn blank > 440MX op1/op2"),
    ("103_output_flange", output_flange, "7075-T651", "AF50 saw > 8L turn > 440MX holes"),
    ("104_rotor_hub", rotor_hub, "7075-T6 bar", "8L turn (between centres) > 440MX key seat on 4th axis"),
    ("105_rear_cover", rear_cover, "6061-T6", "8L turn > 440MX holes"),
    ("106_rear_cap", rear_cap, "6061-T6 2 mm plate", "440MX in soft-jaw plate fixture"),
    ("107_clamp_ring", clamp_ring, "7075-T651 3 mm plate", "440MX in plate fixture"),
    ("108_fs_clamp", fs_clamp, "7075-T651 plate", "440MX in plate fixture"),
    ("109_encoder_rod", encoder_rod, "Ti-6Al-4V rod h6", "8L cut-off + face"),
]

def tube(od, idd, z0, z1):
    with BuildPart() as p:
        cyl(od, z0, z1 - z0)
        if idd:
            cyl(idd, z0, z1 - z0, Mode.SUBTRACT)
    return p.part

def envelopes(L: Layout) -> dict:
    g, m = L.g, L.m
    fs = tube(g["cup_od"], g["cup_od"] - 3.0, g["wg_z0"] + 1.0, L.z_boss - 3.0) + \
        tube(g["cup_od"], g["boss_hole"], L.z_boss - 3.0, L.z_boss)
    return {
        "stator": tube(m["od"], m["stator_id"], L.z_st0, L.z_st1),
        "rotor": tube(m["stator_id"] - 1.0, m["rotor_id"], L.z_st0, L.z_st1),
        "circular_spline": tube(g["cs_od"], g["cup_od"], 0.0, g["cs_w"]),
        "flexspline": fs,
        "wave_generator": tube(g["wg_od"], g["wg_bore"], g["wg_z0"], g["wg_z1"]),
        "crossed_roller": tube(L.crb_D, L.crb_d, L.z_fl0, L.z_crb1),
        "front_bearing": tube(L.bf[1], L.bf[0], L.z_st1 + 1.0, L.z_st1 + 1.0 + L.bf[2]),
        "rear_bearing": tube(L.br[1], L.br[0], L.z_rh0 - L.br[2], L.z_rh0),
    }

def bought_list(L: Layout) -> list[dict]:
    s, g = L.s, L.g
    gear = f"CSG-{s.gear}-{s.ratio}-2A-GR" + (" (genuine Harmonic Drive)" if s.genuine_hd else " (compatible CSG-size set)")
    return [
        dict(pn=f"{s.motor} (no Hall)", desc="CubeMars frameless motor", qty=1),
        dict(pn=gear, desc="strain-wave component set", qty=1),
        dict(pn=s.crb + " V UU T1", desc="IKO slim crossed roller", qty=1),
        dict(pn=s.brg_front + "-2RS", desc="deep-groove, sealed (gear/motor barrier)", qty=1),
        dict(pn=s.brg_rear + "-2RS", desc="deep-groove, sealed", qty=1),
        dict(pn=f"ISO 4762 M{g['cs_m']}x{int(g['cs_w'] + L.web_t + 2.5 * g['cs_m'])} 12.9",
             desc=f"CS clamp, {g['cs_tq']} Nm", qty=g["cs_n"]),
        dict(pn=f"ISO 4762 M{g['fs_m']} 12.9", desc=f"FS boss, {g['fs_tq']} Nm, Loctite 243", qty=g["fs_n"]),
        dict(pn=f"ISO 7380 M2.5x{int(L.rc_t + 4)} 10.9", desc="rear cover, 0.9 Nm", qty=6),
        dict(pn=f"ISO 7380 M{s.ring_m}x6 10.9", desc="CRB clamp ring", qty=8),
        dict(pn=f"DIN 6885 A {KEY[int(g['wg_bore'])][0]}x{KEY[int(g['wg_bore'])][0]}", desc="WG key", qty=1),
        dict(pn=f"DIN 471 {int(g['wg_bore'])}", desc="WG retaining ring", qty=1),
        dict(pn="N42SH diametric magnets (rod + ring)", desc="encoders", qty=2),
        dict(pn="NERO joint driver PCBA", desc="Phase 6, RushPCB", qty=1),
    ]

def build(name: str, write=True):
    s = SPECS[name]
    L = Layout(s)
    d = OUT / name.lower()
    d.mkdir(parents=True, exist_ok=True)
    parts, rows = {}, []
    for suf, fn, mat, route in CUSTOM:
        pn = f"{name}-{suf}"
        part = fn(L)
        parts[pn] = part
        rho = next(v for k, v in RHO.items() if mat.startswith(k))
        bb = part.bounding_box()
        rows.append(dict(part=pn, material=mat, route=route,
                         mass_g=round(part.volume * 1e-9 * rho * 1000, 1),
                         envelope_mm=[round(bb.size.X, 1), round(bb.size.Y, 1), round(bb.size.Z, 1)],
                         valid=part.is_valid))
        if write:
            export_step(part, str(d / f"{pn}.step"))
            export_stl(part, str(d / f"{pn}.stl"), tolerance=0.05, angular_tolerance=0.2)
    env = envelopes(L)
    bought_mass = (MOTORS[s.motor]["mass"] + GEARS[s.gear]["mass"] + CRBS[s.crb][5]
                   + DG[s.brg_front][3] + DG[s.brg_rear][3] + 0.06)
    custom = sum(r["mass_g"] for r in rows) / 1000
    summary = dict(spec=asdict(s), custom_parts=rows, bought=bought_list(L),
                   custom_mass_kg=round(custom, 3), bought_mass_kg=round(bought_mass, 3),
                   total_mass_kg=round(custom + bought_mass, 3),
                   length_mm=round(L.z_fl1 - L.z_cap0, 1), body_od_mm=round(max(L.od_fh, L.od_rh), 1),
                   mount_od_mm=L.od_mount,
                   layout={k: (round(v, 2) if isinstance(v, float) else v) for k, v in vars(L).items()
                           if isinstance(v, (int, float))})
    if write:
        export_step(Compound(children=list(parts.values()) + list(env.values())), str(d / f"{name}-000_assembly.step"))
        (d / f"{name.lower()}.json").write_text(json.dumps(summary, indent=2))
    return parts, env, summary

if __name__ == "__main__":
    names = sys.argv[1:] or list(SPECS)
    fam = {}
    for n in names:
        _, _, s = build(n)
        fam[n] = dict(total_kg=s["total_mass_kg"], custom_kg=s["custom_mass_kg"], length=s["length_mm"],
                      od=s["body_od_mm"], mount_od=s["mount_od_mm"])
        print(n, fam[n], "valid", all(r["valid"] for r in s["custom_parts"]))
    if not sys.argv[1:]:
        (OUT / "family.json").write_text(json.dumps(fam, indent=2))
