"""NAT-500 rev B, fiberglass: the one source of every number. mm, kg, MPa unless named.

Axes: x along the flow, 0 at the trash tank centre; y across; z up from the inside floor of the trash and aeration tanks.
Basis tags: RULE = OAC 252:641, STD = NSF/ANSI 40 / 245, MAKER = part maker, ENG = engineered here,
ASSUMED = to be confirmed by coupon tests, the engineer's review or the pilot run.
"""
import math
IN, GAL = 25.4, 3.785412
REV, DATE = "B", "2026-12-22"
# ---- duty (same as rev A)
Q_GPD = 500; Q_L = Q_GPD * GAL
BOD_IN, TSS_IN, TKN_IN = 300.0, 350.0, 70.0
# ---- common tank body: one mold makes all three (ENG)
RB, RR = 38.5 * IN, 39.5 * IN          # inside radius at the floor and at the rim (draft lets it leave the mold)
HB = 70 * IN                           # inside height floor to rim
RISE = 12 * IN                         # dome rise, spherical cap
FLG = 3 * IN                           # rim flange width, body and dome
FLG_T = 12.7
NBOLT, BOLT = 32, 12.7                 # 1/2 in 316 bolts
LIP, LIP_T = 3 * IN, 16.0              # anchor lip round the bottom edge
RIBS = [17 * IN, 34 * IN, 51 * IN]     # hat rib centres above the floor
RIB_W, RIB_CW, RIB_H, RIB_T = 127.0, 76.2, 63.5, 6.5     # base, crown, height over foam, skin
FL_SKIN, FL_CORE = 5.6, 38.1           # sandwich floor
NECK, NECK_H = 24 * IN, 4 * IN         # manway neck inside dia, height above the crown
R_AT = lambda z: RB + (RR - RB) * z / HB
RS = (RR**2 + RISE**2) / (2 * RISE)    # dome sphere radius
DOME = lambda r: HB + math.sqrt(RS**2 - r**2) - (RS - RISE)    # inside surface height at radius r
# ---- laminate, ply by ply from the inside: (name, thickness, E GPa, tensile MPa)
VEIL = ("C-glass veil, 10 mil, resin rich", 0.3, 3.5, 0)
CSM = ("1.5 oz/ft² chopped strand mat", 1.10, 7.0, 80)
WR = ("24 oz/yd² woven roving", 0.90, 15.0, 220)
WALL = [VEIL, CSM, CSM] + [WR, CSM] * 3 + [CSM]
DOME_L = [VEIL, CSM, CSM] + [WR, CSM] * 4 + [CSM]
CONE_L = [VEIL, CSM, CSM, WR, CSM, WR, CSM]
SKIN = [VEIL, CSM, CSM, WR, CSM, CSM]
RHO_F, RHO_CORE = 1500.0, 100.0
CORE_SHEAR = 1.6                       # MPa, 100 kg/m3 structural PVC foam (MAKER class value)
WET = 0.80                             # stiffness kept after long wet service (ASSUMED)
# ---- layout
X1, X2, X3 = 0.0, 96 * IN, 214 * IN
DROP3 = 3 * IN                         # pump tank floor set lower
COVER, COVER_MAX = 12 * IN, 24 * IN    # soil over the dome crown (RULE allows 36)
GRADE = HB + RISE + COVER
RISER_UP = 3 * IN
# ---- levels
INV_IN, WL1, WL, WL3 = 62 * IN, 60 * IN, 58 * IN, 59 * IN      # WL3 = pump tank inlet invert above ITS floor
PT_HALF, PT_OFF = WL3 / 2, 4.5 * IN
IN_DROP, OUT_DROP = 12 * IN, 18 * IN
XT_IN, XT_OUT = -31 * IN, 23 * IN      # trash tees from tank centre
# ---- aeration tank: offset cone clarifier
CX = 15 * IN                           # cone centre downstream of the tank centre
CR, CB = 22 * IN, 3 * IN               # cone inside radius, bottom radius
CTOP, CSK = 66 * IN, 40 * IN           # rim height, bottom of the straight skirt
CANG = 60.0
CZ0 = CSK - (CR - CB) * math.tan(math.radians(CANG))
MH_A, MH_C = -20 * IN, 15 * IN         # manways: service bay, cone
BEAM_Y, BEAM = 23.6 * IN, (4 * IN, 1.125 * IN, 6.35)     # pultruded channels under the cone rim
PORT_Z, PORT_D = 47 * IN, 8 * IN
SCR_D, SCR_L = 300.0, 150.0            # round screen basket
XFILT = 26 * IN                        # effluent filter tee from tank centre
FILL, MEDIA_A = 0.25, 500.0
DISC = [(-28, -11), (-28, 11), (-4, -27), (-4, 27), (19, -26), (19, 26)]   # in, from tank centre
DISC_D, DISC_Z = 268.0, 5 * IN
AIR_LPM, AIR_PSI, AIR_W, AIR_DBA = 200.0, 2.90, 200.0, 48.0    # HiBlow HP-200 (MAKER)
AL_LPM = 10.0
AIR_Z = 68 * IN
R = 3.0
REC_Y, REC_Z = 14 * IN, 64.5 * IN      # recycle line
# ---- anchor slab, one per tank
SLAB, SLAB_X, SLAB_T = 100 * IN, 97.5 * IN, 6 * IN      # width across the flow, length along it, thickness
NCLIP = 12
PCF_WET, SOIL_BUOY, LIVE_PSF = 100.0, 900.0, 300.0
OD4, OD2, OD1 = 114.3, 60.3, 33.4
