"""NAT-500 aerobic treatment unit + PT-1300 pump tank: the one source of every number. mm, kg, kPa unless named.

Axes: x along the flow from the inside face of the inlet wall, y across (0 = centreline), z up from the inside floor.
Basis tags: RULE = OAC 252:641 (Oklahoma DEQ), STD = NSF/ANSI 40 / 245 / 385, MAKER = published by the part maker,
ENG = engineered here, ASSUMED = design assumption that the pilot run must confirm.
"""
IN = 25.4
GAL = 3.785412
REV, DATE = "A", "2026-12-22"

# ---------------------------------------------------------------- duty
Q_GPD = 500                    # rated capacity (ENG: covers 6 bedrooms, 464 gpd, by OAC 252:641-1-3(f))
Q_L = Q_GPD * GAL              # L/d
BOD_IN, TSS_IN, TKN_IN = 300.0, 350.0, 70.0      # mg/L, top of the STD influent window
T_MIN, T_MAX = 10.0, 30.0      # degC, STD 245 influent window

# ---------------------------------------------------------------- NAT-500 concrete
W = 60 * IN                    # inside width
L1, L2, L3 = 48 * IN, 40 * IN, 30 * IN            # trash/anoxic, aeration, clarifier
T = 4 * IN                     # outer walls and partitions, at the floor (RULE minimum 2.5 in)
TF = 4 * IN                    # floor (RULE minimum 3 in)
TS = 5 * IN                    # top slab (RULE minimum 3.5 in)
H = 70 * IN                    # inside height, floor to underside of slab
LIP = 6 * IN                   # anti-flotation toe all round
DRAFT = 0.25 * IN              # core draft per face over H: walls are thinner by this at the rim
WL1 = 61 * IN                  # trash compartment liquid level (outlet tee invert)
WL = 60 * IN                   # aeration + clarifier liquid level (unit outlet invert)
INV_IN = 63 * IN               # unit inlet invert
X1 = 0.0                       # compartment start stations (inside faces)
X2 = X1 + L1 + T
X3 = X2 + L2 + T
LI = X3 + L3                   # overall inside length
LO, WO = LI + 2 * T, W + 2 * T
COVER_MAX = 24 * IN            # greatest soil cover over the slab (ENG; RULE allows 36 in)

# pump tank PT-1300: same outer width and height, one chamber
PT_T = 5 * IN                   # pump tank walls: longer unsupported side, so thicker (shear governs)
PT_W = WO - 2 * PT_T            # same outer width as the NAT-500, so one outer jacket serves both
LP = 87 * IN
LPO = LP + 2 * PT_T
PT_WL = 60 * IN                # inlet invert
PT_DROP = 3 * IN               # pump tank floor set below the NAT-500 floor
PT_OFF = 6 * IN                # pump off level
PT_HALF = PT_WL / 2            # RULE: never more than half full: override float and alarm

# openings in the slab: (station of centre, y, opening dia, name)
RISER = 24 * IN
CO = 6 * IN
OPEN = [(6 * IN, 0.0, CO, "CO-1 inlet cleanout"), (31 * IN, 0.0, RISER, "MH-1 trash compartment"),
        (X2 + L2 / 2, 0.0, RISER, "MH-2 aeration"), (X3 + 15.5 * IN, 0.0, RISER, "MH-3 clarifier + filter")]
PT_OPEN = [(LP - 20 * IN, 0.0, RISER, "MH-4 pump"), (6 * IN, 0.0, CO, "CO-2 inlet / chlorinator view")]

# ---------------------------------------------------------------- internals
IN_DROP = 12 * IN              # inlet tee leg below liquid (RULE >= 6 in)
OUT_DROP = 18 * IN             # trash outlet tee leg below liquid (RULE 20-40 % of depth)
PORT_Z, PORT_D = 37 * IN, 8 * IN       # aeration to clarifier port
SCREEN = 14 * IN               # media screen basket face, square
SCREEN_D = 4 * IN
SCREEN_HOLE = 6.0
HOP_TOP, HOP_BOT = 30 * IN - 12, 6 * IN  # hopper: square top and bottom
HOP_ANG = 60.0                 # wall slope from horizontal
HOP_Z0 = 2 * IN                # hopper floor above tank floor
HOP_T = 9.5
FILL = 0.35                    # carrier fill of the aeration volume
MEDIA_A = 500.0                # m2/m3 protected area (MAKER class: K1-type)
DISC_N, DISC_D, DISC_Z = 4, 268.0, 5 * IN        # membrane discs, face height
AIR_LPM, AIR_PSI, AIR_W, AIR_DBA = 150.0, 2.90, 150.0, 45.0   # HiBlow HP-150 (MAKER)
AL_LPM = 10.0                  # air to the two airlifts
R = 3.0                        # recycle ratio to the trash/anoxic compartment
AL_PIPE = 60.3                 # 2 in Sch 40 OD
AL_INJ_Z = 9 * IN              # airlift injection
AL_DIS_Z = 67 * IN             # recycle header centre at the clarifier end

# ---------------------------------------------------------------- materials
FC = 5000 * 0.00689476         # specified mix, MPa (RULE minimum 4000 psi)
FY = 60000 * 0.00689476
RHO_C, RHO_W = 2400.0, 1000.0
BAR_D, BAR_A = 12.7, 129.0     # #4
BAR_S = 8 * IN
SOIL_PCF_WET = 100.0           # lateral equivalent fluid, saturated clay + groundwater, lb/ft3 (ASSUMED, conservative)
SOIL_BUOY = 900.0              # kg/m3 submerged backfill
LIVE_PSF = 300.0               # pedestrian / mower surcharge on the slab
