"""NA-XL joint actuator (hip pitch, knee) - parametric engineering CAD.

Motor CubeMars RI100 KV105 frameless, gear Harmonic Drive CSG-32-50-2A-GR
(genuine, user decision 2026-12-07), output bearing IKO CRBS 1008 slim
crossed roller.

Axis = Z, output toward +Z. Origin = rear face of the circular spline (CS).
All lengths mm. Values marked VERIFY come from the CSG-32 installation
drawing text and must be checked against the vendor STEP before release.

Assembly order (drives the layout, see README):
 1. Rear housing: 6803 into bulkhead, stator into bore against shoulder,
    rotor on hub, hub in, rear cover with 6805.
 2. Wave generator on hub journal (key + DIN 471 ring).
 3. CS into rear-housing pilot, front housing over CS, 16x M5x35 from the
    front through web and CS into the rear housing (heads reachable through
    the open nose, bore 112).
 4. Bench: output flange + CRBS 1008 + FS clamp washer + flexspline,
    8x M8 from inside the cup into the flange.
 5. Flange sub-assembly in from the front, FS over WG into CS (check for
    dedoidal / 180 deg mis-mesh), outer race into nose bore.
 6. Outer clamp ring, 8x M3.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict
from pathlib import Path

from build123d import (
    Align, Axis, Box, BuildPart, Compound, Cylinder, Location, Locations,
    Mode, Plane, PolarLocations, Pos, Rot, Part, chamfer, export_step, fillet,
)

OUT = Path(__file__).resolve().parent / "out" / "na-xl"

# ------------------------------------------------------------ bought parts
@dataclass
class Bought:
    pn: str
    desc: str
    qty: int
    source: str

# CSG-32 envelope (VERIFY against CSG-32-XXX-2A-GR.STEP)
CS_OD, CS_ID, CS_W = 110.0, 84.0, 16.0          # OD 110 h6 (drawing), width per catalog L
CS_BOLT_PCD, CS_BOLT_N, CS_HOLE = 100.0, 16, 5.5  # 16x dia 5.5 thru, M5, 9.0 Nm
FS_CUP_OD = 84.0                                  # VERIFY
FS_BOSS_Z = 43.0                                  # FS boss mounting face, from CS rear face, VERIFY
FS_BOLT_PCD, FS_BOLT_N = 40.0, 8                  # 8x M8, 44.4 Nm (CSG table)
FS_BOSS_HOLE = 23.6                               # centre hole, VERIFY
WG_BORE, WG_KEY = 14.0, 5.0                       # 14 H7, key 5, t to 16.3 (drawing)
WG_Z0, WG_Z1, WG_OD = -6.0, 14.0, 78.0            # WG envelope, VERIFY

# RI100 KV105 frameless (cubemars.com): 104 x 26, rotor bore 45
ST_OD, ST_L, RO_ID = 104.0, 26.0, 45.0
ST_ID = 74.0                                       # stator inner, VERIFY with vendor drawing

# IKO CRBS 1008: d100 D116 B8
CRB_D, CRB_DO, CRB_B = 100.0, 116.0, 8.0
# 6803-2RS 17x26x5 (front), 6805-2RS 25x37x7 (rear)
B1 = (17.0, 26.0, 5.0)
B2 = (25.0, 37.0, 7.0)

# ------------------------------------------------------------ layout (Z)
Z_STATOR = (-42.0, -16.0)
Z_BULK = (-16.0, -8.0)
Z_RH = (-46.0, 6.0)              # rear housing
Z_FH = (7.0, 54.0)               # front housing (1 mm gap to rear housing = CS clamp)
Z_WEB = (16.0, 24.0)
Z_CRB = (FS_BOSS_Z + 3.0, FS_BOSS_Z + 3.0 + CRB_B)   # 46..54
Z_RC = (-60.0, -46.0)            # rear cover
Z_CAP = (-62.0, -60.0)
OD_RH, OD_RH_MOTOR, OD_FH, OD_FLANGE_MOUNT = 120.0, 112.0, 124.0, 140.0

def tube(od, idd, z0, z1):
    with BuildPart() as p:
        with Locations((0, 0, z0)):
            Cylinder(od / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            if idd > 0:
                Cylinder(idd / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return p.part

def holes_z(part_builder_z, pcd, n, dia, depth, start_angle=0.0, from_top=True):
    """Drill n holes on a PCD at a face height, downward (-Z) if from_top."""
    with Locations((0, 0, part_builder_z)):
        with PolarLocations(pcd / 2, n, start_angle=start_angle):
            Cylinder(dia / 2, depth, align=(Align.CENTER, Align.CENTER,
                     Align.MAX if from_top else Align.MIN), mode=Mode.SUBTRACT)

TAP = {"M3": 2.5, "M4": 3.3, "M5": 4.2, "M8": 6.8}   # tap drills (ISO coarse)

# ------------------------------------------------------------ custom parts
def rear_housing() -> Part:
    """NA-XL-101, 7075-T651. Stator bore, bulkhead with 6803, CS pilot, 16x M5."""
    z0, z1 = Z_RH
    with BuildPart() as p:
        with Locations((0, 0, z0)):
            Cylinder(OD_RH_MOTOR / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, 0, Z_BULK[0])):
            Cylinder(110 / 2, z1 - Z_BULK[0], align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, 0, -2.0)):
            Cylinder(OD_RH / 2, z1 + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # rear ring for the cover screws, Z -46..-40
        with Locations((0, 0, z0)):
            Cylinder(OD_RH / 2, 6.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # CS pilot recess dia 110 H7, depth 6 (Z 0..6)
        with Locations((0, 0, 0)):
            Cylinder(CS_OD / 2, 6.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # WG cavity Z -8..0
        with Locations((0, 0, Z_BULK[1])):
            Cylinder(84 / 2, -Z_BULK[1], align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # bulkhead bearing bore 26 H7, through bulkhead, shoulder lip 22
        with Locations((0, 0, Z_BULK[0])):
            Cylinder(B1[1] / 2, B1[2], align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
            Cylinder(22 / 2, Z_BULK[1] - Z_BULK[0], align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # stator bore 104 H7 from rear face to the shoulder at Z -16
        with Locations((0, 0, z0)):
            Cylinder(ST_OD / 2, Z_BULK[0] - z0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # 16x M5 tapped, PCD 100, 12 deep thread from CS face (Z 0)
        holes_z(0.0, CS_BOLT_PCD, CS_BOLT_N, TAP["M5"], 14.0)
        # rear cover screws 8x M4 x 10 deep at PCD 114, from rear face
        holes_z(z0, 112.0, 8, TAP["M3"], 6.0, start_angle=22.5, from_top=False)
        # cable pass from bulkhead cavity? none: wiring exits at rear cover.
    return p.part

def front_housing() -> Part:
    """NA-XL-102, 7075-T651. CS pilot, web with 16x 5.5 thru, nose bore for CRBS 1008, mount flange."""
    z0, z1 = Z_FH
    with BuildPart() as p:
        with Locations((0, 0, z0)):
            Cylinder(OD_FH / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            Cylinder(OD_FLANGE_MOUNT / 2, 6.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # CS pilot dia 110 H7 Z 7..16
        with Locations((0, 0, z0)):
            Cylinder(CS_OD / 2, Z_WEB[0] - z0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # web bore 92
        with Locations((0, 0, Z_WEB[0])):
            Cylinder(92 / 2, Z_WEB[1] - Z_WEB[0], align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # head-clearance bore 112 Z 24..46
        with Locations((0, 0, Z_WEB[1])):
            Cylinder(112 / 2, Z_CRB[0] - Z_WEB[1], align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # CRB seat 116 H7 Z 46..54
        with Locations((0, 0, Z_CRB[0])):
            Cylinder(CRB_DO / 2, z1 - Z_CRB[0], align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # 16x 5.5 thru the web
        holes_z(Z_WEB[1], CS_BOLT_PCD, CS_BOLT_N, CS_HOLE, Z_WEB[1] - Z_WEB[0] + 0.1)
        # outer clamp ring 8x M3 x 8 at PCD 121, front face
        holes_z(z1, 118.0, 8, TAP["M3"], 7.0, start_angle=11.25)
        # mounting flange 8x 5.5 thru at PCD 138 (limb structure, M5)
        holes_z(z0 + 6.0, 132.0, 8, 5.5, 6.2, start_angle=22.5)
    return p.part

def output_flange() -> Part:
    """NA-XL-103, 7075-T651. CRB inner-race spigot dia 100 k5, front lip 105, output face."""
    zr = FS_BOSS_Z + 3.0          # rear face after 3 mm clamp washer (Z 46)
    zf = Z_CRB[1] + 6.0           # output face Z 60
    with BuildPart() as p:
        with Locations((0, 0, zr)):
            Cylinder(CRB_D / 2, Z_CRB[1] - zr, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, 0, Z_CRB[1])):
            Cylinder(105 / 2, zf - Z_CRB[1], align=(Align.CENTER, Align.CENTER, Align.MIN))
        # hollow the spigot: ring r 44..50, hub boss r 26 carries the FS bolts
        with Locations((0, 0, zr)):
            Cylinder(44.0, Z_CRB[1] - zr, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
            Cylinder(26.0, Z_CRB[1] - zr, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # FS boss bolts 8x M8, tapped 14 deep from rear face
        holes_z(zr, FS_BOLT_PCD, FS_BOLT_N, TAP["M8"], 14.0, from_top=False)
        # 4x dia 5 H7 dowel, 8 deep, PCD 40 at 22.5 deg (VERIFY vs FS boss)
        holes_z(zr, FS_BOLT_PCD, 4, 5.0, 8.0, start_angle=22.5, from_top=False)
        # encoder rod seat dia 4 H7 x 10 deep, from rear
        with Locations((0, 0, zr)):
            Cylinder(2.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # output pilot recess 50 H7 x 3
        with Locations((0, 0, zf)):
            Cylinder(25.0, 3.0, align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
        # output pattern 12x M5 x 10 deep, PCD 80
        holes_z(zf, 80.0, 12, TAP["M5"], 11.0, start_angle=15.0)
        # 2x dia 5 H7 dowels at PCD 80, 0/180 deg
        holes_z(zf, 80.0, 2, 5.0, 8.0)
    return p.part

def rotor_hub() -> Part:
    """NA-XL-104, 7075-T6. Rotor seat 45 h6, 6803 journal 17 k5, WG journal 14 g6 with key, 6805 journal 25 k5."""
    with BuildPart() as p:
        segs = [  # (dia, z0, z1)
            (25.0, -53.0, -46.0),   # 6805 journal
            (30.0, -46.0, -42.0),   # shoulder for rotor + spacer
            (RO_ID, -42.0, -16.0),  # rotor seat (rotor bonded, Loctite 638)
            (20.0, -16.0, -15.0),   # bearing shoulder
            (17.0, -15.0, -10.0),   # 6803 journal
            (WG_BORE, -10.0, 8.0),  # WG journal
            (22.0, -56.0, -53.0),   # magnet carrier (ring magnet 24/10 x 2 bonded on face)
        ]
        for d, a, b in segs:
            with Locations((0, 0, a)):
                Cylinder(d / 2, b - a, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # through bore 5 for the output encoder rod
        with Locations((0, 0, -57.0)):
            Cylinder(2.5, 70.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        with Locations((0, 0, -52.0)):
            Cylinder(9.0, 36.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # key seat 5 wide, 3 deep, 12 long on the WG journal
        with Locations((WG_BORE / 2 - 1.5, 0, -3.0 + 6.0)):
            Box(3.0 + 1.0, WG_KEY, 12.0, mode=Mode.SUBTRACT)
        # DIN 471 groove for 14 shaft: d2 13.4, m 1.1, at Z 6.0
        with Locations((0, 0, 6.0)):
            Cylinder(WG_BORE / 2, 1.1, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
            Cylinder(13.4 / 2, 1.1, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # rotor seat as a web: annular pocket r 13..19.5, 20 deep from the rear
        with Locations((0, 0, -42.0)):
            Cylinder(19.5, 20.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
            Cylinder(13.0, 20.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            Cylinder(9.0, 20.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return p.part

def rear_cover() -> Part:
    """NA-XL-105, 6061-T6. 6805 bore 37 H7, PCB pocket, 8x M4 clearance."""
    z0, z1 = Z_RC
    with BuildPart() as p:
        with Locations((0, 0, z0)):
            Cylinder(OD_RH / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # bearing bore 37 H7 x 7 from front face, shoulder bore 31
        with Locations((0, 0, z1)):
            Cylinder(B2[1] / 2, B2[2], align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
            Cylinder(31 / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
        # front relief for rotor/stator end turns Z -50..-46, dia 100 outside the bearing boss 45
        with Locations((0, 0, z1)):
            Cylinder(100 / 2, 4.0, align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
            Cylinder(45 / 2, 4.0, align=(Align.CENTER, Align.CENTER, Align.MAX))
            Cylinder(B2[1] / 2, B2[2], align=(Align.CENTER, Align.CENTER, Align.MAX), mode=Mode.SUBTRACT)
        # PCB pocket dia 100, Z -60..-53, around the bearing boss
        with Locations((0, 0, z0)):
            Cylinder(100 / 2, 7.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # 8x M4 clearance 4.5 thru + counterbore 8 x 4.4 from rear
        holes_z(z0, 112.0, 8, 3.4, z1 - z0 + 0.2, start_angle=22.5, from_top=False)
        holes_z(z0, 112.0, 8, 6.5, 3.4, start_angle=22.5, from_top=False)
        # PCB standoffs: 4x M2.5 tapped bosses are cut later in CAM detail; phase wire pass 3x dia 4
        with Locations((0, 0, -55.0)):
            with PolarLocations(40.0, 3, start_angle=90):
                Cylinder(2.0, 10.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return p.part

def rear_cap() -> Part:
    """NA-XL-106, 6061-T6, 3 mm lid with connector window."""
    z0, z1 = Z_CAP
    with BuildPart() as p:
        with Locations((0, 0, z0)):
            Cylinder(100 / 2 - 0.1, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((30.0, 0, z0)):
            Box(14.0, 30.0, 10.0, mode=Mode.SUBTRACT)
        holes_z(z0, 92.0, 4, 2.7, 4.0, start_angle=45, from_top=False)
    return p.part

def clamp_ring_outer() -> Part:
    """NA-XL-107, 7075-T651, clamps CRB outer race. 8x M3 clearance 3.4 on PCD 121."""
    with BuildPart() as p:
        with Locations((0, 0, Z_CRB[1])):
            Cylinder(OD_FH / 2, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            Cylinder(107 / 2, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        holes_z(Z_CRB[1] + 3.0, 118.0, 8, 3.4, 3.2, start_angle=11.25)
    return p.part

def fs_clamp_washer() -> Part:
    """NA-XL-108, 7075-T651, 3 mm ring. Clamps CRB inner race to flange, sits on FS boss."""
    with BuildPart() as p:
        with Locations((0, 0, FS_BOSS_Z)):
            Cylinder(105 / 2, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
            Cylinder(FS_BOSS_HOLE / 2 + 1.0, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        with Locations((0, 0, FS_BOSS_Z)):
            with PolarLocations(35.0, 6):
                Cylinder(7.0, 3.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        holes_z(FS_BOSS_Z + 3.0, FS_BOLT_PCD, FS_BOLT_N, 9.0, 3.2)
        holes_z(FS_BOSS_Z + 3.0, FS_BOLT_PCD, 4, 5.0, 3.2, start_angle=22.5)
    return p.part

def encoder_rod() -> Part:
    """NA-XL-109, Ti-6Al-4V dia 4 h6 rod, from flange to the rear magnet."""
    z0, z1 = -58.0, Z_CRB[0] + 10.0
    return tube(4.0, 0, z0, z1)

# ------------------------------------------------------------ bought envelopes
def env_stator():   return tube(ST_OD, ST_ID, *Z_STATOR)
def env_rotor():    return tube(ST_ID - 1.0, RO_ID, *Z_STATOR)
def env_cs():       return tube(CS_OD, CS_ID, 0.0, CS_W)
def env_fs():
    a = tube(FS_CUP_OD, FS_CUP_OD - 4.0, WG_Z0 + 2.0, FS_BOSS_Z - 4.0)
    b = tube(FS_CUP_OD, FS_BOSS_HOLE, FS_BOSS_Z - 4.0, FS_BOSS_Z)
    return a + b
def env_wg():       return tube(WG_OD, WG_BORE, WG_Z0, WG_Z1)
def env_crb():      return tube(CRB_DO, CRB_D, *Z_CRB)
def env_b1():       return tube(B1[1], B1[0], -15.0, -10.0)
def env_b2():       return tube(B2[1], B2[0], -53.0, -46.0)

CUSTOM = {
    "NA-XL-101_rear_housing": (rear_housing, "7075-T651", "PCNC 440MX (turned blank 8L)"),
    "NA-XL-102_front_housing": (front_housing, "7075-T651", "PCNC 440MX (turned blank 8L)"),
    "NA-XL-103_output_flange": (output_flange, "7075-T651", "8L lathe + PCNC 440MX"),
    "NA-XL-104_rotor_hub": (rotor_hub, "7075-T6 bar", "8L lathe + PCNC 440MX (key seat)"),
    "NA-XL-105_rear_cover": (rear_cover, "6061-T6", "PCNC 440MX"),
    "NA-XL-106_rear_cap": (rear_cap, "6061-T6 plate 3 mm", "PCNC 440MX"),
    "NA-XL-107_outer_clamp_ring": (clamp_ring_outer, "7075-T651 plate", "PCNC 440MX"),
    "NA-XL-108_fs_clamp_washer": (fs_clamp_washer, "7075-T651 plate", "PCNC 440MX"),
    "NA-XL-109_encoder_rod": (encoder_rod, "Ti-6Al-4V rod 4 h6", "8L lathe"),
}
BOUGHT_ENV = {
    "B-stator_RI100": env_stator, "B-rotor_RI100": env_rotor, "B-CS_CSG32": env_cs,
    "B-FS_CSG32": env_fs, "B-WG_CSG32": env_wg, "B-CRBS1008": env_crb,
    "B-6803_2RS": env_b1, "B-6805_2RS": env_b2,
}
BOUGHT = [
    Bought("RI100 KV105 (no Hall)", "CubeMars frameless motor, stator + rotor", 1, "cubemars.com"),
    Bought("CSG-32-50-2A-GR", "Harmonic Drive component set (genuine)", 1, "harmonicdrive.net, RFQ"),
    Bought("CRBS 1008 V UU T1", "IKO slim crossed roller bearing 100x116x8", 1, "IKO / Misumi"),
    Bought("6803-2RS", "Deep-groove bearing 17x26x5", 1, "SKF/NSK"),
    Bought("6805-2RS", "Deep-groove bearing 25x37x7", 1, "SKF/NSK"),
    Bought("ISO 4762 M5x35 12.9", "CS clamp screws, 9.0 Nm", 16, "McMaster"),
    Bought("ISO 4762 M8x20 12.9", "FS boss screws, 44.4 Nm, Loctite 243", 8, "McMaster"),
    Bought("ISO 4762 M4x16 10.9", "Rear cover screws", 8, "McMaster"),
    Bought("ISO 7380 M3x8 10.9", "Outer clamp ring screws", 8, "McMaster"),
    Bought("ISO 8734 5x12 m6", "Dowel pins FS boss", 4, "McMaster"),
    Bought("DIN 6885 A 5x5x12", "WG key", 1, "McMaster"),
    Bought("DIN 471 14x1", "WG retaining ring", 1, "McMaster"),
    Bought("Diametric magnet 6x2.5 N42SH", "Output encoder magnet", 1, "K&J"),
    Bought("Diametric ring magnet 24x10x2 N42SH", "Motor encoder magnet", 1, "K&J"),
]

def mass_kg(part: Part, rho: float) -> float:
    return part.volume * 1e-9 * rho

RHO = {"7075": 2810, "6061": 2700, "17-4": 7800, "Ti": 4430}

def build():
    OUT.mkdir(parents=True, exist_ok=True)
    parts, report = {}, []
    for name, (fn, mat, machine) in CUSTOM.items():
        part = fn()
        parts[name] = part
        export_step(part, str(OUT / f"{name}.step"))
        rho = next(v for k, v in RHO.items() if mat.startswith(k))
        bb = part.bounding_box()
        report.append(dict(part=name, material=mat, machine=machine,
                           mass_g=round(mass_kg(part, rho) * 1000, 1),
                           envelope_mm=[round(bb.size.X, 1), round(bb.size.Y, 1), round(bb.size.Z, 1)],
                           valid=part.is_valid))
    env = {k: f() for k, f in BOUGHT_ENV.items()}
    asm = Compound(children=[p for p in parts.values()] + list(env.values()))
    export_step(asm, str(OUT / "NA-XL-000_assembly.step"))
    bought_mass = 0.500 + 0.89 + 0.152 + 0.010 + 0.022 + 0.12   # motor, gear, CRB, bearings, screws/PCB
    custom_mass = sum(r["mass_g"] for r in report) / 1000
    summary = dict(custom_parts=report, bought=[asdict(b) for b in BOUGHT],
                   custom_mass_kg=round(custom_mass, 3), bought_mass_kg=round(bought_mass, 3),
                   total_mass_kg=round(custom_mass + bought_mass, 3),
                   length_mm=round(Z_FH[1] + 8 - Z_CAP[0], 1), od_mm=OD_FLANGE_MOUNT)
    (OUT / "na-xl.json").write_text(json.dumps(summary, indent=2))
    return parts, env, summary

if __name__ == "__main__":
    _, _, s = build()
    for r in s["custom_parts"]:
        print(f"{r['part']:30s} {r['mass_g']:7.1f} g  {r['envelope_mm']}  valid={r['valid']}")
    print("custom", s["custom_mass_kg"], "bought", s["bought_mass_kg"], "total", s["total_mass_kg"],
          "length", s["length_mm"])
