"""Strix HX-1 rev D - crew-rated chassis in the reference-photo shell (rev C structure concept re-fitted): design basis and every chassis parameter (mm, kg, N, s).

Rev C replaces the rev B placeholder survival cell (one thin shell lofted through the outer mould line, no bulkheads,
no defined cockpit) with an engineered CFRP racing chassis: a sandwich survival cell with six numbered bulkheads,
a defined 95th-percentile cockpit, main + front roll structures, a framed bubble canopy with jettison, front/side/
vertical crash structures, duct carry-through hardpoints and defined mounts for the H2 tank, buffer battery and
turbogenerator. The outer mould line, duct positions, wings and powertrain of rev B are kept unless listed in
CHANGES_FROM_REV_B.

Coordinates as rev B: X forward, Y left, Z up, origin on the ground plane at the duct-pair mid station.
Tags: [ref] external reference value (see design-basis.md for the source), [assumed] design choice that needs
confirmation, [calc] computed in chassis_calcs, [datasheet] bought part, [test] value that must come from a test.
"""
import math
import hx1_params as B          # rev B parameters (unchanged source of OML, ducts, wings, powertrain)

G = 9.80665

# ====================================================================================== design weights
PILOT_95 = dict(  # [ref] ANSUR II (2012) US Army men, approx. 95th percentile; verify against the dataset before freeze
    stature=1880, sitting_height=1000, eye_height_sitting=870, shoulder_height_sitting=660, bideltoid=540,
    hip_breadth_sitting=420, buttock_knee=665, knee_height_sitting=610, foot_length=290, mass=113.0)
PILOT_05F = dict(stature=1530, sitting_height=800, eye_height_sitting=690, buttock_knee=540, mass=52.0)  # [ref] 5th pct women
PILOT_KIT = 12.0             # [assumed] FIA suit, helmet with HANS posts, HANS device, boots, cooling vest
PILOT_DESIGN = PILOT_95["mass"] + PILOT_KIT      # 125 kg (rev B carried 90 kg)
DGW = 1760.0                 # [ECO-D15] rev D.2 structural design gross weight: engineered wings (82 kg CAD) + FR-W took the
                             # estimate to 1,739 kg; DGW raised 1,720 -> 1,760 (rev C 1,650). Every load case uses DGW.
W_DGW = DGW * G

# ====================================================================================== load factors
N_LIMIT_POS, N_LIMIT_NEG = 4.0, -1.5      # [assumed] manoeuvre envelope; rev B capability ~3.3 g (wings + ducts)
FS_ULT = 1.5                               # ultimate factor of safety (Part 23/27 practice)
FS_FITTING = 1.15                          # fitting factor (bolted/bonded joints)  [ref 14 CFR 27.625]
FS_SEAT_HARNESS = 1.33                     # fitting factor for seat / harness attachments [ref 14 CFR 27.785]
FS_CASTING = 1.25                          # extra factor for LPBF/cast parts without a test programme [assumed]
COMPOSITE_ENV_KD = 0.80                    # hot/wet environmental knock-down on composite strength [assumed]

EMERG_STATIC = dict(up=4.0, fwd=16.0, side=8.0, down=20.0, aft=1.5)   # [ref] 14 CFR 27.561(b)(3) occupant ult. g
EMERG_MASS_ITEMS = dict(up=1.5, fwd=12.0, side=6.0, down=12.0, aft=1.5)  # [ref] 27.561(c) items behind/above occupant
DYN_DOWN = dict(dv=9.14, peak_g=30.0, rise=0.031, pitch=60)            # [ref] 27.562(b)(1): 30 ft/s, 30 g in 0.031 s
DYN_FWD = dict(dv=12.80, peak_g=18.4, rise=0.071, yaw=10)              # [ref] 27.562(b)(2): 42 ft/s, 18.4 g in 0.071 s
LUMBAR_MAX = 6672.0                        # N  [ref] 27.562(c)(7) 1,500 lb
STRAP_MAX_SINGLE, STRAP_MAX_DUAL = 7784.0, 8896.0   # N [ref] 27.562(c)(6) 1,750 / 2,000 lb

# FIA-style survival cell / roll structure reference loads (F1, used as proven racing practice, not a requirement
# for this vehicle; values from public summaries of the FIA F1 Technical Regulations, verify against the current
# Section C before test):
FIA_HOOP_PRE2026 = (60e3, 70e3, 105e3)     # [ref] lateral, longitudinal (rearward), vertical (down) N, on 768-800 kg car
FIA_HOOP_2026_TOTAL = 172e3                # [ref] 2026 full load (129 kN at 75 %)
FIA_SIDE_COCKPIT = 100e3                   # [ref] 2026 transverse push on the cell side, <= 15 mm deflection
FIA_FUEL_TANK_SIDE = 110e3                 # [ref] 2026 transverse push on the fuel tank side
FIA_FLOOR = 75e3                           # [ref] 2026 cockpit floor vertical push, < 1 mm permanent set
FIA_NOSE_PUSH = 92e3                       # [ref] 2026 nose push-off held 30 s
F1_MASS_REF = 768.0                        # [ref] 2026 F1 minimum mass
MASS_RATIO = DGW / F1_MASS_REF             # 1.95: inertia-driven FIA loads are scaled by this

# ====================================================================================== outer mould line (rev D)
# Rev D shell: traced from the user's reference photos at true proportions (photo ducts scaled to our 1186 duct OD).
# Full OML = tub + sidepods + tail boom (revd_body.full_oml); the STRUCTURE is the tub: the OML inside the tub plan
# line (revd_body.struct_oml). Sidepods ahead of BH3 are non-structural fairings carrying the side impact tubes.
import revd_body as RB          # noqa: E402
BODY_STATIONS = [tuple(s) for s in B.BODY_STATIONS]       # rev B stations kept only for legacy helpers (not used)


def zb(x):
    """Outer keel (bottom) z of the structural tub at station x."""
    return RB.zb(x)


def ztop(x):
    return RB.ztop(x)


# ====================================================================================== chassis zones and bulkheads
X_FIS_TIP = 3000.0           # front impact structure (crash nose) tip, inside the body nose (the last 255 mm is a soft fairing)
X_BH = {                     # bulkhead stations (rev D)
    "BH1": 2400.0,           # front bulkhead: carries the front impact structure (nose box BH1-BH2F: avionics)
    "BH2F": 2110.0,          # front duct carry-through box, front web
    "BH2R": 1830.0,          # front duct carry-through box, rear web = footwell front; front roll structure on top
    "BH3": -40.0,            # seat-back bulkhead + main roll hoop (inside the dorsal hump) + firewall
    "BH4": -1200.0,          # tank aft (sliding boss mount), body-to-boom transition frame, rear gear pick-ups
    "BH5F": -1829.0,         # rear carry-through frame in the tail boom, front
    "BH5R": -2109.0,         # rear carry-through frame in the tail boom, rear
    "BH6": -2420.0,          # boom end: fin / rear-wing pylon root frame
}
X_FRW = -314.0               # [ECO-D10] wing-attach U-frame FR-W (side-wing front spar stubs); open above WL 990 (parachute)
X_FR1 = -600.0               # tank-bay ring frame (open at the bottom over the battery / power-unit bay): brace feet, tank strap
X_CTB_F, X_CTB_R = 1969.0, -1969.0   # duct carry-through box centres (= duct stations)
CTB_LOWER_CAP_Z = 420.0      # front box lower cap (no legs through the box in rev D: feet stop aft of BH2R)
CTB_REAR_CAP_Z = 870.0       # rear box lower cap = boom floor (inner) under the rear spine
REAR_FRAME_OPEN = {"BH5F": 0.0, "BH5R": 0.0, "BH6": 0.0}          # rev D: boom frames are closed rings (spine pass-through only)
BH_T = {"BH1": 40.0, "BH2F": 30.0, "BH2R": 30.0, "BH3": 34.0, "BH4": 30.0, "BH5F": 30.0, "BH5R": 30.0, "BH6": 24.0, "FR1": 30.0, "FRW": 30.0}   # overall sandwich thickness
X_FLOOR_BEAM = 470.0         # floor cross-beam under the seat: front skid-gear pick-ups
X_CELL = (X_BH["BH3"], X_BH["BH1"])       # survival cell (crew) extent
X_REAR = (-2445.0, X_BH["BH3"])            # rear structure (tank bay + engine bay)

# sandwich panels: (outer skin, core, inner skin) mm. CFRP skins: T700-class 2x2 twill + UD prepreg, quasi-isotropic
# [assumed]; core: 5052 aluminium honeycomb 3/16 in cell [datasheet - Hexcel CR III / equivalent].
LAMINATE = {
    "cell_side":   (2.4, 24.0, 1.6),   # cockpit sides: +6.2 mm Zylon/CFRP anti-intrusion panel bonded inside (ST-C64)
    "cell_floor":  (2.4, 24.0, 1.6),
    "cell_deck":   (2.0, 24.0, 1.6),
    "rear_side":   (1.6, 20.0, 1.2),
    "rear_floor":  (2.0, 20.0, 1.6),
    "rear_deck":   (1.2, 20.0, 1.2),   # bolted structural deck hatches (tank bay, engine bay)
    "hardpoint":   (12.0, 0.0, 0.0),   # solid laminate around the duct knuckle pads (x STA +-200), Ti insert plate
    "BH1": (5.2, 29.6, 5.2), "BH2F": (4.0, 22.0, 4.0), "BH2R": (4.4, 21.2, 4.4), "BH3": (6.0, 22.0, 6.0),
    "BH4": (2.0, 20.0, 2.0), "BH5F": (3.2, 23.6, 3.2), "BH5R": (4.0, 22.0, 4.0), "BH6": (2.0, 20.0, 2.0),
    "FR1": (8.4, 13.2, 8.4), "CTB_cap": (4.0, 0.0, 0.0),
    "FRW": (8.4, 13.2, 8.4),           # [ECO-D10] wing-attach U-frame, deep lower band (WL 114-520) under the tank
    "rear_wing_pad": (6.0, 10.8, 6.0),  # [ECO-D10] tub side wall round the wing stub flanges: G-10 potted core, solid faces
    # rev C local build-ups found by the FE (overall wall stays 28 mm: core reduced locally)
    "cell_nose":   (12.0, 4.0, 12.0),   # rev D.2 (ECO-D15): +0.8 skins for the 1,760 kg crash-nose peak (wall stays 28)
    "cell_nose_keel": (6.4, 15.2, 6.4),   # nose-box floor (keel) BH1-BH2F: crash-nose load enters at the keel   # nose box BH1-BH2F: crash-nose peak load path
    "cell_sill":   (8.8, 30.0, 8.8),   # rev D: cockpit rim band thickened 19.6 inward (47.6 total), side squeeze   # cockpit rim band (WL > 640) STA 420-1520: side squeeze, opening corners
    "cell_seat_floor": (3.2, 22.4, 2.4),   # floor under the seat STA 850-1520: floor push, seat loads
    "cell_side_zylon": (2.4, 24.0, 6.75),  # cockpit side incl. the bonded 6.2 Zylon/CFRP panel (E ratio 0.83) as inner skin
    # rev D build-ups found by the FE
    "cell_front_corner": (6.4, 15.2, 6.4),   # cell sides STA 1300-BH2R above WL 520: crash load round the cockpit opening
    "rear_boom_root": (3.6, 15.6, 3.6),      # tail-boom root STA -1250..-1600: boom bending at the sidepod end
    "rear_joint": (2.4, 18.4, 2.0),          # rear structure STA -300..BH3: cell / rear joint band
    "rear_brace_foot": (5.2, 12.4, 5.2),     # deck round the main-hoop brace feet (r 250)
}
WALL_CELL = 28.0             # outer-to-inner mould line offset in the survival cell (2.4 + 24 + 1.6)
WALL_REAR = 22.8             # rear structure (1.6 + 20 + 1.2)
ZYLON_T = 6.2                # [ref] F1-practice anti-intrusion panel thickness (Zylon/CFRP), verify current FIA spec
ZYLON_X = (0.0, 1400.0)      # anti-intrusion panels cover the cockpit sides (rev D cockpit STA 0-1410)
ZYLON_Z = (250.0, 760.0)

# ====================================================================================== cockpit and pilot (95th pct)
SEAT_BACK_ANGLE = 33.0       # deg from vertical (torso line), F1-style semi-reclined [assumed]
H_POINT = (564.0, 0.0, 279.0)             # rev D hip (H-point), seat rearmost: head under the canopy, 190 ahead of the hoop
TORSO_TO_HEAD_TOP = 910.0    # [calc] sitting height 1000 - H-point height above the compressed seat (~90)
HELMET_ADD = 35.0            # helmet shell above the scalp [assumed]
HELMET_R = 150.0             # helmet outer radius (helmet size XL) [assumed]
THIGH_ANGLE = 18.0           # deg above horizontal
SHIN_ANGLE = -20.0           # deg (below horizontal)
PEDAL_ADJUST = 160.0         # mm fore-aft pedal box adjustment (5th pct women to 95th pct men)
COCKPIT_X = (142.0, 1410.0)  # canopy opening, rear and front stations: the reference-photo glass outline
COCKPIT_HW = 330.0           # opening half-width
COCKPIT_Z = 700.0

# roll structures (ROPS)
HOOP_X = BH3_X = X_BH["BH3"]
HOOP_TOP_Z = 1200.0          # main hoop top (tube top surface) inside the dorsal hump (OML 1240 at BH3)
HOOP_TUBE = (50.8, 3.05)     # Ti-6Al-4V seamless 2.00 x 0.120 in, A-frame legs [calc: chassis_calcs hoop]
HOOP_FOOT_HW = 330.0         # hoop legs land on BH3 at the cockpit side walls
HOOP_FOOT_Z = 720.0
BRACE_TUBE = (50.8, 2.41)    # two rearward braces Ti-6Al-4V 2.00 x 0.095 in [calc: buckling]
BRACE_FOOT = (-600.0, 300.0, 980.0)  # brace feet on the FR1 tank-bay frame (x, |y|, z)
FRONT_HOOP_Z = 800.0         # front roll structure arch top over the front box (OML 845 at STA 1969)
ROLLOVER_CLEARANCE_MIN = 70.0  # [ref] F1-style helmet-to-rollover-line clearance target
# harness: FIA 8853-2016 six-point, 75 mm shoulder / lap straps [ref FIA standard 8853-2016]
HARNESS_ANCHORS = {          # (x, |y|, z) anchor bolt centres
    "shoulder": (BH3_X + 20.0, 95.0, 760.0),    # on BH3 front face, straps 0..-20 deg from the shoulders
    "lap":      (474.0, 235.0, 150.0),          # floor/side, 45-80 deg lap angle
    "crotch":   (704.0, 70.0, 145.0),           # floor ahead of the H-point
}
SEAT_EA_STROKE = 75.0        # energy-absorbing seat base (Al honeycomb crush pads)
SEAT_EA_G = 12.0             # crush plateau, g on the effective seated mass [assumed]
SEAT_EFF_MASS = 0.80         # fraction of pilot mass carried by the seat pan in a vertical crash [assumed]

# canopy
CANOPY_T = 10.0              # PC transparency, rev B 6 mm -> 10 mm (debris / bird, [test])
CANOPY_HINGE = (1440.0, 0.0, 900.0)   # forward hinge line (two Ti brackets at |y| 120)
CANOPY_HINGE_Y = 120.0
CANOPY_LATCH_X = (300.0, 1000.0)      # two shoot-bolt latches per side
CANOPY_SILL_Z = 760.0       # rev D: canopy frame lands on the tub cockpit-opening sill (WL 760)
CANOPY_FRAME = (36.0, 22.0)  # CFRP frame section width x depth (sills, bows)
CANOPY_OPEN_DEG = 55.0
GAS_STRUT_N = 600.0          # two gas struts, N each (extended)

# crash structures
FIS = dict(x0=X_BH["BH1"], x1=X_FIS_TIP, base=(340.0, 300.0), tip=(140.0, 110.0), wall=6.5, z_base=534.0, z_tip=480.0)
SIS = dict(x=600.0, z=(330.0, 560.0), od=90.0, wall=3.2, y_in=450.0, y_out=650.0)   # 2 tubes per side in the sidepods
EA_PLANK = dict(x=(1300.0, -600.0), hw=300.0, t=50.0)     # crushable Al honeycomb plank under the floor (rev D: in a floor recess)

# hardpoints
KNUCKLE_PAD = dict(w=240.0, h=220.0, t=12.0, bolts=8, bolt="M12", pcd=None, y=290.0, z=760.0)   # Ti insert plate (front; rear in the boom at |y| 230)
DUCT_ULT = dict(Fz=15.0e3, Fx=7.5e3, Fy=4.0e3, My=1.5e3)   # per duct at the duct centre [calc envelope, see calcs]
DUCT_ARM = B.DUCT_Y["FL"] - KNUCKLE_PAD["y"]               # 783 mm from the front wall to the duct centre
DUCT_ARM_R = B.DUCT_Y["RL"] - 230.0                       # 843 mm from the boom wall (rear)

# masses carried by the chassis (kg) at their CGs (x, y, z mm) - for load cases and FE inertia
MASSES = {
    "pilot":       (PILOT_DESIGN, (334.0, 0.0, 599.0)),
    "seat_harness_inceptors": (16.0, (414.0, 0.0, 429.0)),
    "avionics_nose": (12.0, (2250.0, 0.0, 600.0)),
    "h2_tank_full": (59.0 + 3.1 + 8.0, (-635.0, 0.0, 760.0)),   # tank + H2 + valves/regulator, rev D: centreline, WL 760
    "buffer_battery": (38.3 + 6.0, (-350.0, 0.0, 230.0)),         # under the tank front
    "turbogenerator": (190.0 + 92.0 + 2.5, (-750.0, 0.0, 420.0)), # rev D power-unit bay envelope (ECO-D1 re-package)
    "inverters_8": (90.4, (-450.0, 0.0, 380.0)),
    "cooling": (27.0, (300.0, 0.0, 450.0)),                       # radiators in the sidepods
    "parachute": (23.0, (-300.0, 0.0, 1100.0)),                   # in the dorsal hump behind the hoop
    "harness_misc": (40.0, (0.0, 0.0, 600.0)),
    "chassis_structure": (0.0, (0.0, 0.0, 500.0)),   # filled from CAD in chassis_calcs
}
DUCT_GROUP_MASS = 70.0       # kg per duct cantilevered from the knuckle (shell, 2 motors, rotors, hub, spine, bearings)

# ====================================================================================== materials (design values)
MAT = {
    "CFRP_QI": dict(E=48e3, nu=0.30, rho=1.55e-6, eps_t=4000e-6, eps_c=3000e-6, ilss=55.0,
                    note="T700/epoxy QI, design strains after BVID, RTD [assumed; replace with coupon-derived B-basis]"),
    "CFRP_HM_UD": dict(E=200e3, rho=1.6e-6, Xt=1800.0, Xc=1000.0),
    "Ti64": dict(E=114e3, nu=0.34, rho=4.43e-6, Ftu=895.0, Fty=825.0, Fsu=550.0, Fbru=1700.0,
                 note="Ti-6Al-4V annealed bar/tube, MMPDS-type A-basis order of magnitude [verify per mill cert]"),
    "4130N": dict(E=200e3, Ftu=655.0, Fty=517.0, Fsu=393.0),
    "7075T7351": dict(E=71e3, Ftu=476.0, Fty=393.0, Fsu=283.0, Fbru=883.0),
    "AlHC_5052_3.1pcf": dict(rho=50e-9, tau_L=1.55, tau_W=0.90, G_L=310.0, G_W=150.0, Fc=1.6, crush=0.90),
    "AlHC_5052_8.1pcf": dict(rho=130e-9, tau_L=4.6, tau_W=2.8, G_L=930.0, G_W=370.0, Fc=7.2, crush=4.2),
    "CFRP_crush_SEA": dict(SEA=60.0e3, sigma_crush=70.0, note="J/kg and MPa, tube crush, [test] coupon + tube tests"),
    "PC": dict(E=2.35e3, Fty=62.0, rho=1.2e-6),
    "Zylon_CFRP": dict(rho=1.45e-6),
}
BOLT = {   # A286 / alloy steel aerospace bolts, ultimate shear and tension (N) [datasheet order of magnitude, NAS/EN]
    "M8": dict(d=8.0, shear=29.0e3, tension=36.0e3), "M10": dict(d=10.0, shear=45.0e3, tension=57.0e3),
    "M12": dict(d=12.0, shear=65.0e3, tension=84.0e3), "M6": dict(d=6.0, shear=16.0e3, tension=20.0e3),
}

CHANGES_FROM_REV_B = [
    "Survival cell is a defined 28 mm CFRP/Al-honeycomb sandwich structure with six bulkheads BH1..BH6, a floor beam and "
    "solid-laminate hardpoint zones (rev B: one 6 mm shell, no bulkheads).",
    "Keel lowered under the footwell (STA 2450: z 380 -> 320, STA 2250: z 330 -> 225) and cockpit widened (STA 1000: "
    "hw 340 -> 365, STA 600: 345 -> 370) to fit a 95th-percentile pilot.",
    "Pilot moved forward and down: H-point (830, 0, 470) -> (1100, 0, 300), torso 33 deg; design pilot 90 -> 125 kg.",
    "Buffer battery moved from under the seat (inside the cell) to under the H2 tank behind the firewall BH3.",
    "Roll structure: main hoop on BH3 with two rearward braces + front roll structure at BH2 (rev B: one hoop).",
    "Canopy: 6 -> 10 mm PC on a CFRP frame, forward hinge, 4 shoot-bolt latches, internal + external jettison.",
    "Crash structures added: front impact structure (removable crash nose) on BH1, side impact tubes in the sidepods, "
    "Zylon anti-intrusion panels, energy-absorbing seat base and crushable plank.",
    "Rear skid struts move from STA -1000 to BH4 (STA -940); front struts to the floor beam at STA 1000.",
    "Rear structure top closed by two bolted structural deck hatches (tank bay, engine bay) under the cosmetic cover.",
]


def pilot_points():
    """Key 95th-percentile pilot points in vehicle coordinates (x, z) for layout, drawings and checks."""
    hx, _, hz = H_POINT
    a = math.radians(SEAT_BACK_ANGLE)
    tl = TORSO_TO_HEAD_TOP
    head_top = (hx - tl * math.sin(a), hz + tl * math.cos(a) + HELMET_ADD)
    head_c = (hx - (tl - 115) * math.sin(a), hz + (tl - 115) * math.cos(a))
    eye = (head_c[0] + 85.0, head_c[1] + 5.0)
    shoulder = (hx - 560 * math.sin(a), hz + 560 * math.cos(a))
    t = math.radians(THIGH_ANGLE)
    knee = (hx + PILOT_95["buttock_knee"] * 0.92 * math.cos(t), hz + PILOT_95["buttock_knee"] * 0.92 * math.sin(t))
    s = math.radians(SHIN_ANGLE)
    ankle = (knee[0] + 470 * math.cos(s), knee[1] + 470 * math.sin(s))
    heel = (ankle[0] - 40, ankle[1] - 70)
    toe = (ankle[0] + 170, ankle[1] + 150)
    return dict(H=(hx, hz), head_top=head_top, head_c=head_c, eye=eye, shoulder=shoulder, knee=knee, ankle=ankle,
                heel=heel, toe=toe)


def rollover_line_z(x):  # noqa
    """Z of the straight line from the main hoop top to the front roll structure top at station x."""
    x0, z0, x1, z1 = HOOP_X, HOOP_TOP_Z, X_CTB_F, FRONT_HOOP_Z
    return z0 + (x - x0) / (x1 - x0) * (z1 - z0)


# ====================================================================================== rev D.6 (ECO-D24): RECARO seat
# The moulded seat ST-C53 is replaced by a bought FIA RECARO full bucket (RS-G type, the customer's seat and drawing).
# Fit check (seat_d6/fit_figure.py): at the rev D H-point the seat hits the floor beam and the helmet is 50 mm under the
# roll-over line. Customer decision 2026-12-02 (option 1): recline 38 deg, keep the 75 mm vertical-crash stroke on a
# stroking cradle, raise the main hoop and the dorsal hump / canopy rear, move the floor beam forward.
import os as _os                                  # noqa: E402
REV_D6 = _os.environ.get("HX_REV", "D5") >= "D6"
if REV_D6:
    SEAT_BACK_ANGLE = 38.0                        # torso line from vertical (RECARO torso line 19.5 deg + 18.5 deg cradle tilt)
    SEAT_TILT = 18.5                              # RECARO base plane rearward tilt from level (seat frame -> vehicle)
    H_POINT = (520.0, 0.0, 390.0)                 # [calc fit check] seat at rest; 75 mm stroke clear under the shell
    HOOP_TOP_Z = 1280.0                           # +80 (ECO-D24); hump OML at BH3 +90 (revd_shape.D6_HUMP)
    X_FLOOR_BEAM = 900.0                          # floor beam + front skid pick-ups move forward out of the seat stroke volume
    SEAT_EA_STROKE = 75.0
    SEAT_EA_G = 12.0
    THIGH_ANGLE = 25.0                            # RECARO cushion line 6.5 deg + 18.5 deg cradle tilt
    SHIN_ANGLE = -42.0                            # heel on the pedal floor (95th pct)
    PEDAL_X_D6 = (1360.0, 1600.0)                 # pedal box moves 200 aft (H-point is 44 aft and 111 higher)
    # stroking cradle ST-C57 (side brackets + side beams + front cross tube) on 4 Ti guide posts ST-C58 with annular
    # pre-crushed honeycomb cartridges ST-C54B; lap and crotch anchors ride on the cradle (they stroke with the occupant)
    CRADLE_Y = 288.0                              # side-beam centre |y| (= post centre)
    POST_X = (400.0, 770.0)                       # guide-post stations (rear, front)
    POST_D = 25.0                                 # Ti-6Al-4V guide post OD (tube 25 x 3, ground)
    POST_ID = 19.0
    BEAM_Z = (250.0, 290.0)                       # side-beam bottom / top at rest at the REAR post (cartridge 110 tall)
    BEAM_RISE = 20.0                              # beam rises 20 mm rear post -> front post (follows the floor: front cartridge 112 tall)
    BEAM_X = (360.0, 810.0)
    BEAM_W = 52.0                                 # side beam width (y), 7075-T7351 bar
    POST_TOP_Z = 314.0                            # post top; top clamp collar 290..314 is also the cradle up-stop
    CART_OD, CART_ID = 66.0, 31.0                 # annular honeycomb cartridge [calc seat_calcs: 2.40 kN crush each]
    SEAT_MOUNTS_AB = [(169.0, -85.0), (-128.0, -85.0)]   # RECARO side-mount holes, seat frame (a, b), on y = +-255.5 [verify FA-S1]
    SEAT_MOUNT_FACE_Y = 255.5
    HARNESS_ANCHORS = {
        "shoulder": (BH3_X + 20.0, 95.0, 780.0),  # on BH3, 20 mm higher (strap ~6 deg down from the RECARO slots)
        "lap":      (445.0, 330.0, 292.0),        # on the cradle side beams (outer face), lap strap ~50 deg
        "crotch":   (737.0, 70.0, 287.0),         # on the cradle front cross tube (front face) under the cushion slot
    }
    MASSES = dict(MASSES)
    MASSES["pilot"] = (PILOT_DESIGN, (300.0, 0.0, 700.0))           # [calc] 95th pct reclined 38 deg, H (520, 390)
    MASSES["seat_harness_inceptors"] = (22.0, (480.0, 0.0, 420.0))  # RECARO 4.6 + cradle/posts/cartridges + harness + inceptors

    RECARO_TORSO_SEAT = 19.5                      # torso line from the seat-frame normal [calc from the RECARO drawing]
    RECARO_HEADREST_A = -235.0                    # headrest pad face, seat frame (mm behind the H-point, base level)
    HELMET_GAP = 10.0                             # helmet to headrest pad at rest (HANS tethers fitted)
    _pilot_points_d5 = pilot_points

    def _seat_to_vehicle(a, b):
        f = math.radians(SEAT_TILT)
        return (H_POINT[0] + a * math.cos(f) - b * math.sin(f), H_POINT[2] + a * math.sin(f) + b * math.cos(f))

    def pilot_points():  # noqa: F811
        """Rev D.6: 95th-pct pilot in the RECARO. Height of the head from the torso line (as rev D); fore-aft position
        of the head from the RECARO headrest: the helmet sits HELMET_GAP in front of the pad face (the head cannot sit
        on the torso-line extension, the headrest is there)."""
        p = _pilot_points_d5()
        hx, _, hz = H_POINT
        a = math.radians(SEAT_BACK_ANGLE)
        zt = hz + TORSO_TO_HEAD_TOP * math.cos(a) + HELMET_ADD
        hcz = zt - HELMET_R
        f = math.radians(SEAT_TILT)
        b = (hcz - hz - RECARO_HEADREST_A * math.sin(f)) / math.cos(f)
        xf = hx + RECARO_HEADREST_A * math.cos(f) - b * math.sin(f)
        hcx = xf + HELMET_R + HELMET_GAP
        p["head_c"] = (hcx, hcz)
        p["head_top"] = (hcx, hcz + HELMET_R)
        p["eye"] = (hcx + 85.0, hcz + 5.0)
        return p
