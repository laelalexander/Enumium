"""DDT-38 downdraft table (built in house) + DCG-38 CNC router gantry (bolts on).

One source of truth for every dimension. Units: mm, kg, N, s.
World frame (both machines): origin on the floor under the FRONT-LEFT corner of the table top box,
X along the table length to the right (operator's view), Y to the back, Z up.

Every number carries its basis in SRC:
  PUB   published by the original maker or dealer listing (Diversi-Tech DD 3x8: "42 x 96 x 36 in", "43 x 111 x 68.5 in")
  NAME  read off the user's nameplate (photo 2026-12-07)
  PHOTO scaled from the user's photos (only proportions; every PHOTO value of the user's own table is a survey item)
  ENG   engineered here for the in-house build (our design; it does not need the survey)
  BUY   from the bought part's maker data
The user's own table is surveyed with survey/DDT-38-survey.pdf; nothing of it is guessed into the build set.
"""
import math

IN = 25.4
G = 9.81

# ----------------------------------------------------------------------------------------------- nameplate (NAME)
NAMEPLATE = dict(maker="Diversi-Tech Inc.", model="DOWNDRAFT 3x8 EO", serial="11684-0809-1118", motor_hp=10, rpm=3504,
                 volts=460, phase=3, hz=60, max_amps=11.8, control_volts=120, mfg_date="2008-11-18")

# ----------------------------------------------------------------------------------------------- table envelope
TOP_L = 2464.0          # top box length  (PUB 96 in work surface + 2 x 0.5 in rims)        ENG
TOP_D = 1067.0          # top box depth   (PUB 42 in)                                       ENG
WORK_Z = 914.0          # top of perforated plates (PUB 36 in work height)                  ENG
HOOD_Z = 1740.0         # hood top (PUB overall 68.5 in)                                    ENG
BLOWER_W = 560.0
BLOWER_TOP_Z = 1060.0   # blower box top (vertical C-face motor inside)            ENG        # blower / after-filter box length along X, to the left of the cabinet (PHOTO ratio) ENG
OVERALL_L = TOP_L + BLOWER_W   # 3024 overall (PUB dealer 111 in = 2819 for the base model without the EO box: survey)

# sheet gauges (mild steel, ASTM A1011 CS type B HRPO, powder coat)
GA10, GA11, GA12, GA14, GA16 = 3.416, 3.038, 2.657, 1.897, 1.519
KF = 0.44               # K-factor air bend, 1t inside radius, mild steel (press-brake vendor confirms)


def bend_allowance(t, ri=None, ang=90.0, k=KF):
    ri = t if ri is None else ri
    return math.radians(ang) * (ri + k * t)


def bend_deduction(t, ri=None, ang=90.0, k=KF):
    ri = t if ri is None else ri
    osb = math.tan(math.radians(ang) / 2) * (ri + t)
    return 2 * osb - bend_allowance(t, ri, ang, k)


# ---- base frame and casters
CASTER = dict(maker="Albion Industries", pn="16 Series, 5 in x 2 in, swivel w/ total-lock brake (16XS05201SB) / rigid (16XR05201R)",
              h=165.1, plate=(101.6, 114.3), holes=(66.7, 92.1), hole_d=10.3, load_kg=544, qty_sw=4, qty_rig=2)   # BUY: 6.5 in overall height
FRAME_TUBE = (50.8, 50.8, 3.05)        # 2 x 2 x 11 ga HSS A500 B                                   ENG
CAB_Y0, CAB_Y1 = 152.0, 912.0          # cabinet front/back faces (top box overhangs 152 front, 155 back)   ENG
CASTER_PLATE_T = 6.35                   # 1/4 in caster plates welded under the frame
FRAME_Z0 = CASTER["h"] + CASTER_PLATE_T # 171.45 bottom of base frame
FRAME_Z1 = FRAME_Z0 + FRAME_TUBE[1]    # 222.25 top of base frame
FLOOR_T = GA12
PLENUM_Z0 = FRAME_Z1 + FLOOR_T         # clean-air plenum floor top (12 ga floor sheet on the frame) 224.9
TUBESHEET_Z = 370.0                    # tube sheet (bay floor) underside                             ENG
TUBESHEET_T = GA10
BAY_Z0 = TUBESHEET_Z + TUBESHEET_T     # 373.4
TOPBOX_Z0 = 790.0                      # top face of the top-box floor (11 ga)                        ENG
TOPFLOOR_T = GA11
CAB_TOP_Z = TOPBOX_Z0 - TOPFLOOR_T     # 786.96 cabinet panels end here
PLATE_T = 4.763                        # 3/16 in perforated aluminium plate
LEDGE_Z = WORK_Z - PLATE_T             # plates bear on ledges at 909.2

# ---- perforated top plates (4) and the grille
GRILLE_X0, GRILLE_X1 = 33.0, 2431.0    # 2398 long: plates bear 20 on the end ledges
GRILLE_Y0, GRILLE_Y1 = 33.0, 1034.0    # plates 1001 deep: bear 20 on the front ledge and 20 on the back ledge
N_PLATES = 4
PLATE_GAP = 3.0
PLATE_W = (GRILLE_X1 - GRILLE_X0 - (N_PLATES - 1) * PLATE_GAP) / N_PLATES    # 594.75
PLATE_D = GRILLE_Y1 - GRILLE_Y0                                               # 1001
PERF = dict(hole=12.7, pitch=17.46, pattern="60° staggered", open_pct=48.0,
            stock="5052-H32 aluminium 3/16 in, 1/2 in round holes on 11/16 in staggered centres, 48 % open (McMaster 9232T stock class)")
HOLDDOWN_LIP = 6.0

# ---- filter bays (2 bays, 2 cartridges each in the build; the user's table has 1 per bay: survey)
BAY_X = [(0.0, TOP_L / 2), (TOP_L / 2, TOP_L)]
CART = dict(od=323.9, id=212.9, L=406.4, flange=(362.0, 406.4), flange_t=2.0, gasket=6.4, media_ft2=180,
            buy="Cartridge 12.75 OD x 8.38 ID x 16 in, open top with 14.25 x 16 in flange, closed bottom, FR nanofibre MERV 15, ~180 ft2 "
                "(replacement for Diversi-Tech S-3X8-16NF13; Filter Professor / DAMN filters)", qty_build=4)
# in the build the cartridges stand FLANGE-DOWN on the tube sheet (open end down into the clean plenum), held by a yoke
CART_XS = [300.0, 920.0, 1544.0, 2164.0]    # cartridge centres along X (2 per bay)               ENG
CART_Y = (CAB_Y0 + CAB_Y1) / 2               # 532: centred, dust drops in front of and behind each cartridge  ENG
DOOR = dict(w=560.0, h=360.0, z0=BAY_Z0 + 22.0, xs=[330.0 + 20, 1574.0 + 20])   # 2 doors, opening centres  ENG

# ---- hood
HOOD_WALL_Y = TOP_D - GA14             # back wall inner face 1065.1
WING_FRONT_H = 150.0                   # wing front vertical edge above the deck (PHOTO ratio, ENG)
WING_TOP_D = 485.0                     # flat top of wing, measured from the back (PHOTO ratio, ENG)
CANOPY_D = WING_TOP_D                  # top canopy depth over the back
LIGHT = dict(buy="LED vapour-tight 4 ft fixture, 120 V, 40 W, IP65, polycarbonate lens (Lithonia FEM L48 4000LM LPAFL MD MVOLT 40K 80CRI or equal)",
             L=1250.0, w=110.0, h=85.0, z=HOOD_Z - 60.0, y=TOP_D - 330.0)

# ---- blower / after-filter box
BLOWER = dict(buy="Twin City Fan BCPL plug fan size 135 (13.5 in wheel), Arrangement 4 direct drive, Class I",
              wheel_d=342.9, rpm=3504, pts=[(0, 7.4), (2000, 6.9), (3000, 6.0), (3990, 4.5), (4800, 2.6), (5400, 0.0)],
              note="catalog point 3990 cfm @ 4.5 in SP, 3461 rpm, 5.42 BHP (BCPL catalog 350 p.13); other points: fan-law sketch, get the certified curve")
MOTOR = dict(buy="WEG 01036ET3E215T-W22, 10 HP 2-pole 3505 rpm, 460 V 3-ph 60 Hz, 215T TEFC, premium efficiency",
             hp=10, kw=7.46, fla=11.9, frame="215T", shaft_d=34.9, mass=79.0)
AFTER = dict(buy="Rigid box filter 24 x 24 x 12 in MERV 14 (AAF VariCel VXL or Camfil Durafil ES3) + aluminium mesh spark/pre-filter 24 x 24 x 2 in",
             face=(594.0, 594.0), depth=292.0, dp_clean_in=0.45)
SILENCER = "acoustic lining 50 mm mineral wool, 48 kg/m3, faced perforated 22 ga, on box walls"

# ---- airflow design point (docs/airflow.md works this through)
Q_CFM = 3500.0
GRILLE_FT2 = (GRILLE_X1 - GRILLE_X0) * (GRILLE_Y1 - GRILLE_Y0) / IN ** 2 / 144
FACE_FPM = Q_CFM / GRILLE_FT2


def airflow():
    q = Q_CFM * 0.000471947                       # m3/s
    plen_a = (TUBESHEET_Z - PLENUM_Z0) * (CAB_Y1 - CAB_Y0 - 2 * GA14) * 1e-6
    v_plen = q / plen_a
    a2c = Q_CFM / (CART["media_ft2"] * CART["qty_build"])
    vp = (v_plen * 196.85 / 4005) ** 2             # in w.c.
    sp = dict(grille_baffles=0.35, cartridges_clean=1.2, cartridges_change=4.0, plenum=1.5 * vp + 0.15, inlet_cone=0.25,
              after_filter_clean=AFTER["dp_clean_in"], after_filter_change=1.0, discharge=0.2)
    sp_clean = sp["grille_baffles"] + sp["cartridges_clean"] + sp["plenum"] + sp["inlet_cone"] + sp["after_filter_clean"] + sp["discharge"]
    sp_dirty = sp_clean - sp["cartridges_clean"] - sp["after_filter_clean"] + sp["cartridges_change"] + sp["after_filter_change"]
    bhp = Q_CFM * sp_dirty / 6356 / 0.62
    return dict(q_m3s=q, grille_ft2=GRILLE_FT2, face_fpm=FACE_FPM, plenum_area_m2=plen_a, v_plenum_ms=v_plen,
                v_plenum_fpm=v_plen * 196.85, air_to_media=a2c, sp=sp, sp_clean_in=sp_clean, sp_dirty_in=sp_dirty, bhp_dirty=bhp)


# ============================================================================================ DCG-38 CNC gantry
# Rails sit on two beams that bolt to the table: front beam on the front rim, rear beam on the back gutter.
WING_IN = GA14                                 # wing panels are inside the top-box length
BEAM = dict(buy="Aluminium T-slot extrusion 40 x 80, 8 mm slot (Misumi HFS8-4080, precision cut, ends tapped M8)", w=40.0, h=80.0,
            L=TOP_L - 2 * WING_IN - 4.0, Iy_cm4=24.8, Iz_cm4=95.0, kg_m=3.3)   # Ix about the 80 high axis (bending under vertical load) from maker table
BEAM_F_Y = (-45.0, -5.0)                       # front beam Y span: in front of the rim fascia (plates lift straight out)
BEAM_R_Y = (1023.0, 1063.0)                    # rear beam Y span: against the back wall (2 mm gap), over the back ledge
RISER_H = 25.0                                 # beam bottom above the deck top
BEAM_Z0 = WORK_Z + RISER_H                     # 936
BEAM_Z1 = BEAM_Z0 + BEAM["h"]                  # 1016
BRACKET_XS = [50.0, 440.0, 836.0, 1232.0, 1628.0, 2024.0, 2410.0]   # 7 support brackets per beam, ~396 pitch

RAIL20 = dict(buy="HIWIN HGR20R rail, cut to length, E = 20 both ends", w=20.0, h=17.5, pitch=60.0, bolt="M5x16 ISO 4762 12.9", e=20.0)
BLK20 = dict(buy="HIWIN HGH20CAZ0C block (preload Z0, normal accuracy C)", w=44.0, L=77.5, H=30.0, h_rail_bottom_to_top=30.0, mount=(32.0, 36.0), thread="M5", C0_kN=23.84, C_kN=17.75)
RAIL15 = dict(buy="HIWIN HGR15R rail", w=15.0, h=15.0, pitch=60.0, bolt="M4x16 ISO 4762 12.9", e=20.0)
BLK15 = dict(buy="HIWIN HGH15CAZ0C block", w=34.0, L=61.4, H=28.0, mount=(26.0, 26.0), thread="M4", C0_kN=15.7, C_kN=11.38)
RACK = dict(buy="Rack module 1.5, 20° PA, straight teeth, 17 x 17 x 1000 mm, C45 induction hardened, ground (Misumi RGEAC1.5-17-1000 class or Atlanta 24 15 100)",
            m=1.5, face=17.0, h=17.0, pitch_line=15.5, L_seg=1000.0)
PINION = dict(buy="Spur pinion m1.5 z20, 20° PA, bore 14 H7 keyed, face 17, hardened (Misumi GEAKB1.5-20-17-B-14 class)", m=1.5, z=20)
PINION["pd"] = PINION["m"] * PINION["z"]       # 30 mm
BELT = dict(buy="HTD 5M 15 mm belt drive 3:1 (pulleys 5M-15 18T bore 14 + 54T bore 14 keyed, belt 5M-425-15)", ratio=3.0, z1=18, z2=54, L=425.0)
NEMA34 = dict(buy="StepperOnline 34HS59-6004D-E1000 closed-loop stepper, 12.0 N·m, 6.0 A, 14 mm keyed shaft, encoder 1000 PPR",
              flange=86.0, bolt_sq=69.6, hole=6.5, pilot=73.0, shaft=14.0, shaft_L=37.0, L=175.0, Nm=12.0, mass=5.5)
NEMA23 = dict(buy="StepperOnline 23HS45-4204D-E1000 closed-loop stepper, 3.0 N·m, 4.2 A, 8 mm shaft, encoder 1000 PPR",
              flange=57.0, bolt_sq=47.14, hole=5.1, pilot=38.1, shaft=8.0, shaft_L=21.0, L=112.0, Nm=3.0, mass=1.4)
DRV86 = dict(buy="StepperOnline CL86T (V4.1) closed-loop driver, 0-8.0 A, 24-110 VDC / 18-80 VAC")
DRV57 = dict(buy="StepperOnline CL57T (V4.1) closed-loop driver, 0-8.0 A, 24-48 VDC")
SCREW_Z = dict(buy="Ball screw SFU1605 C7, rolled, lead 5, L 330 machined BK12/BF12 ends, nut SFU1605 + DSG16H housing", d=16.0, lead=5.0, L=330.0)
BK12 = dict(buy="BK12 fixed-side support (angular contact pair), BF12 floating support", L=60.0, H=43.0, W=25.0)
COUPLER = dict(buy="Oldham/bellows coupling 8 x 10 mm, Ø25 x 30 (Lovejoy or Ruland MBC25-8-10-A)")
SPINDLE = dict(buy="2.2 kW water-cooled ER20 spindle, Ø80 body, 24,000 rpm, 220 V 400 Hz, 4 bearings (GDZ-80-2.2 class; verify drawing)",
               d=80.0, L=220.0, nose=55.0, kw=2.2, rpm_max=24000, rpm_min=6000, mass=4.6)
VFD = dict(buy="Hitachi WJ200-022SF inverter, 2.2 kW, 1/3-ph 200-240 V in, 0-400 Hz out (set A004 = 400 Hz)")
DUSTSHOE = dict(hose_od=63.5, brush=25.0)

# ---- gantry geometry
GANTRY_SPAN = BEAM_R_Y[0] + 20.0 - (BEAM_F_Y[0] + 20.0)    # rail centre to rail centre: 1068
RAIL_F_Y = (BEAM_F_Y[0] + BEAM_F_Y[1]) / 2
RAIL_R_Y = (BEAM_R_Y[0] + BEAM_R_Y[1]) / 2
RAIL_Z0 = BEAM_Z1                                          # rail bottom
BLOCK_TOP_Z = RAIL_Z0 + BLK20["H"]                         # 1046
ENDPLATE = dict(t=20.0, w=230.0, h=330.0, mat="6061-T651")  # end plates (X carriage), stand on the X blocks
BRIDGE = dict(buy="Aluminium T-slot extrusion 80 x 160, 8 mm slot (Misumi HFS8-80160, precision cut, ends tapped M12)", w=80.0, h=160.0,
              Ix_cm4=1146.0, kg_m=11.9)                     # Ix about the strong axis (maker table, check)
BRIDGE["L"] = GANTRY_SPAN + 2 * 30.0                       # overlaps the end plates
BRIDGE_Z0 = BLOCK_TOP_Z + 150.0                            # bridge bottom (gantry clearance over the beam blocks)
YCAR = dict(t=20.0, w=230.0, h=270.0, mat="6061-T651")
ZPLATE = dict(t=20.0, w=160.0, h=420.0, mat="6061-T651")
Z_TRAVEL = 180.0
SLATBED = dict(buy="Aluminium T-slot 30 x 30 slats (6 mm slot), 900 long, 30 mm gaps (open 50 %)", h=30.0, pitch=60.0, L=900.0)
CNC_BED_Z = WORK_Z + SLATBED["h"]                          # router bed top 944
GANTRY_W = ENDPLATE["w"]
X_TRAVEL = BEAM["L"] - GANTRY_W - 2 * 30.0                 # stops 30 in from the beam ends
Y_TRAVEL = 860.0
SPINDLE_AXIS_Y_OFF = -120.0


def gantry_calcs():
    """Static and drive checks (docs/gantry-engineering.md)."""
    E_al = 69e9
    span = GANTRY_SPAN * 1e-3
    m_head = 22.0                                          # Z plate + spindle + motor + carriage + shoe (CAD masses replace this)
    F_cut = 300.0                                          # N, roughing aluminium 6 mm cutter, generous
    I = BRIDGE["Ix_cm4"] * 1e-8
    d_head = (m_head * G + F_cut) * span ** 3 / (48 * E_al * I)
    d_self = 5 * BRIDGE["kg_m"] * G * span ** 4 / (384 * E_al * I)
    # beam between brackets
    Lb = (BRACKET_XS[1] - BRACKET_XS[0]) * 1e-3
    Ib = BEAM["Iz_cm4"] * 1e-8
    m_gantry = 78.0
    d_beam = (m_gantry / 2 * G + F_cut) * Lb ** 3 / (48 * E_al * Ib)
    # X drive (per side)
    a = 1.0                                                # m/s2
    F_x = (m_gantry / 2) * a + 0.01 * m_gantry / 2 * G + F_cut / 2
    T_pin = F_x * PINION["pd"] / 2e3
    T_mot = T_pin / BELT["ratio"] / 0.9
    v_max = 15.0                                           # m/min rapid
    rpm = v_max / (math.pi * PINION["pd"] * 1e-3) * BELT["ratio"]
    T_avail = 6.0                                          # N·m that the 12 N·m closed-loop motor holds at ~470 rpm on 80 VAC (pull-out curve, check)
    res = math.pi * PINION["pd"] / BELT["ratio"] / 4000    # mm per encoder count
    # Z drive
    F_z = 15 * G + 400
    T_z = F_z * SCREW_Z["lead"] * 1e-3 / (2 * math.pi * 0.9)
    return dict(bridge_defl_head_um=d_head * 1e6, bridge_defl_self_um=d_self * 1e6, beam_defl_um=d_beam * 1e6,
                x_force_N=F_x, x_pinion_Nm=T_pin, x_motor_Nm=T_mot, x_rpm_at_15mpm=rpm, x_motor_margin=T_avail / T_mot,
                x_mm_per_count=res, z_motor_Nm=T_z, z_margin=1.5 / T_z, x_travel=X_TRAVEL, y_travel=Y_TRAVEL, z_travel=Z_TRAVEL)


if __name__ == "__main__":
    import json
    print(json.dumps(airflow(), indent=1))
    print(json.dumps(gantry_calcs(), indent=1))
