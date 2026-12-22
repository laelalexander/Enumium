"""Shop sheets for the internals + DXF flats."""
from kit import *
def hopper():
    b, a = P.HOP_TOP, P.HOP_BOT; sl = (b-a)/2/math.cos(math.radians(P.HOP_ANG)); rows = []
    S = sheet("NAT-201", "CLARIFIER HOPPER", scale="1:5", material="POLYPROPYLENE HOMOPOLYMER SHEET 9.5 [3/8], NATURAL", finish="WELDS INSIDE FLUSH", mass="9.2 kg [20.4 lb]", qty="2")
    v = S.view(560, 760, .72)
    v.poly([(-a/2, 0), (a/2, 0), (b/2, HH), (-b/2, HH)]); t = P.HOP_T/math.sin(math.radians(P.HOP_ANG)); v.line(-a/2+t, 0, -b/2+t, HH, "hid"); v.line(a/2-t, 0, b/2-t, HH, "hid"); v.line(-a/2, P.HOP_T, a/2, P.HOP_T, "hid"); v.centre(0, -60, 0, HH+60)
    v.dim((-b/2, HH), (b/2, HH), 50, d="h"); v.dim((-a/2, 0), (a/2, 0), -50, d="h"); v.dim((-b/2, 0), (-b/2, HH), 60, d="v"); v.angle((a/2, 0), 130, 0, 60, "60°"); v.line(a/2, 0, a/2+190, 0, "thin")
    v.weld((b/2-130, HH-225), v_to(b/2+70, 330), "bevel", "9.5", other="fillet", tail="EXTRUSION WELD, PP ROD") ; lab(S, 300, 250, "ELEVATION")
    v = S.view(560, 1500, .72); v.rect(-b/2, -b/2, b, b); v.rect(-a/2, -a/2, a, a)
    for x in (-1, 1):
        for y in (-1, 1): v.line(x*a/2, y*a/2, x*b/2, y*b/2)
    v.dim((-b/2, -b/2), (-b/2, b/2), 50, d="v"); lab(S, 300, 1190, "PLAN")
    # flat
    v = S.view(1720, 830, .85); flat = [(-a/2, 0), (a/2, 0), (b/2, sl), (-b/2, sl)]; v.poly(flat)
    v.dim((-a/2, 0), (a/2, 0), -50, d="h"); v.dim((-b/2, sl), (b/2, sl), 50, d="h"); v.dim((-b/2, 0), (-b/2, sl), 60, d="v"); lab(S, 1340, 190, "WALL PANEL, FLAT, 4 PER HOPPER", "Outside face size. Cut files: NAT-201_wall, mm and in"); ang = math.degrees(math.atan2((b-a)/2, sl))
    v.text(0, sl*.82, "BEVEL SIDE EDGES 38° FOR A FULL-PENETRATION CORNER", 15); ms.dxf_profile(str(DXF/"NAT-201_wall"), flat, text="NAT-201 WALL PP 9.5 QTY 8")
    q = a-2*t; ms.dxf_profile(str(DXF/"NAT-201_floor"), [(0, 0), (q, 0), (q, q), (0, q)], text="NAT-201 FLOOR PP 9.5 QTY 2"); v = S.view(1610, 1330, .85); v.rect(0, 0, q, q); v.dim((0, 0), (q, 0), -40, d="h"); v.dim((0, 0), (0, q), 40, d="v"); lab(S, 1340, 1080, "FLOOR PANEL, FLAT, 1 PER HOPPER")
    S.notes(2380, 230, 960, ["Valley angle between two walls is 51°. Keep inside corners smooth so sludge slides.", "Set both hoppers in the clarifier on 51 [2.0] mortar pads, level within 3 [.12].", "Brace the inside, then pour flowable grout (100 psi, no aggregate over 3/8 in) behind them in 3 lifts to the rim: about "+f"{R['fill_m3']:.2f} m³ [{R['fill_m3']*1.308:.2f} yd³] per tank.", "The grout carries the load, so a hopper sees no net pressure when the tank is pumped out.", "Seal the rim to the concrete and between hoppers with polyurethane sealant rated for sewage.", "Water test each hopper for 1 hour before setting. No drips."], fs=16)
    done(S)
def v_to(x, y): return (x, y)
def screen():
    f, d = P.SCREEN, P.SCREEN_D; S = sheet("NAT-205", "CARRIER SCREEN AND CLARIFIER DOWNCOMER (NAT-206)", scale="1:3", material="205: 304 SS PERFORATED 1.5 [16 GA], Ø6 HOLES ON 9.5 STAGGER, 36 % OPEN · 206: PP SHEET 9.5 [3/8]", mass="205: 4.1 kg · 206: 2.5 kg", finish="205: PASSIVATE", qty="1 EACH")
    v = S.view(420, 960, 1.15); e = 25
    v.rect(-f/2-e, -f/2-e, f+2*e, f+2*e); v.rect(-f/2, -f/2, f, f)
    for i in range(-5, 6):
        for j in range(-5, 6): v.circle(i*30+(15 if j % 2 else 0)-7, j*30, 3, "thin")
    for x in (-1, 1):
        for y in (-1, 1): v.circle(x*(f/2+e/2), y*(f/2+e/2), 5.5); v.cmark(x*(f/2+e/2), y*(f/2+e/2), 5.5)
    v.dim((-f/2-e, f/2+e), (f/2+e, f/2+e), 80, d="h"); v.dim((-f/2, f/2), (f/2, f/2), 76, d="h"); v.dim((-f/2-e/2, -f/2-e), (f/2+e/2, -f/2-e), -50, d="h"); v.leader((f/2+e/2, f/2+e/2), (f/2+80, f/2-60), ["4x Ø11 [.43] THRU", "FOR M10 316 SS"], 15); lab(S, 180, 330, "NAT-205 FRONT", "Perforation shown in part")
    v = S.view(900, 960, 1.15); v.rect(0, -f/2, d, f); v.rect(d-3, -f/2-e, 3, f+2*e, "vis", "#ccc"); v.dim((0, -f/2-e), (d, -f/2-e), -50, d="h"); v.weld((d-3, f/2), (d+60, f/2+70), "fillet", "1.5", length="25-75", allround=True, tail="GTAW 308L"); lab(S, 890, 330, "SIDE")
    # flat pattern of basket
    w = d-3; pts = [(0, w), (w, w), (w, 0), (w+f, 0), (w+f, w), (2*w+f, w), (2*w+f, w+f), (w+f, w+f), (w+f, 2*w+f), (w, 2*w+f), (w, w+f), (0, w+f)]
    v = S.view(260, 1950, 1.05); v.poly(pts)
    B = [((w, w), (w+f, w)), ((w, w+f), (w+f, w+f)), ((w, w), (w, w+f)), ((w+f, w), (w+f, w+f))]
    for p, q in B: v.line(*p, *q, "bend")
    v.dim((0, w), (2*w+f, w), -160, d="h"); v.dim((0, 0), (0, 2*w+f), 50, d="v"); v.text(w+f/2, w+f/2, "4 BENDS UP 90°, R1.5", 16); lab(S, 180, 1300, "BASKET FLAT PATTERN", "Bend deduction 2.7 per bend taken off the flange height"); ms.dxf_profile(str(DXF/"NAT-205_basket"), pts, bends=B, text="NAT-205 BASKET 304 SS PERF 1.5 QTY 1")
    fr = f+2*e; hl = [(x, y, 5.5) for x in (e/2, fr-e/2) for y in (e/2, fr-e/2)]; ms.dxf_profile(str(DXF/"NAT-205_flange"), [[(0, 0), (fr, 0), (fr, fr), (0, fr)], [(e, e), (fr-e, e), (fr-e, fr-e), (e, fr-e)]], hl, text="NAT-205 FLANGE 304 SS 3.0 QTY 1")
    W, H, D = 18*IN, 15*IN, 4*IN; v = S.view(1650, 960, 1.0); v.rect(-W/2, 0, W, H); v.line(-W/2+9.5, 0, -W/2+9.5, H, "hid"); v.line(W/2-9.5, 0, W/2-9.5, H, "hid"); v.circle(0, 9*IN, P.PORT_D/2, "phan"); v.dim((-W/2, H), (W/2, H), 50, d="h"); v.dim((-W/2, 0), (-W/2, H), 50, d="v"); v.leader((0, 9*IN+P.PORT_D/2), (120, H-22), ["PORT BEHIND"], 15)
    v2 = S.view(2130, 960, 1.0); v2.poly([(0, H), (D, H), (D, 0)], "vis", False); v2.poly([(0, H-9.5), (D-9.5, H-9.5), (D-9.5, 0)], "vis", False); v2.line(D-9.5, 0, D, 0); v2.line(0, H, 0, H-9.5); v2.rect(-6, 0, 6, H, "vis", "#ccc"); v2.dim((0, H), (D, H), 50, d="h"); v2.text(D/2-5, 100, "OPEN", 15); v2.text(D/2-5, 80, "BELOW", 15)
    lab(S, 1410, 330, "NAT-206 DOWNCOMER, FRONT AND SECTION", "Turns the flow down so it does not stir the clarifier. 6x M8 flange screws to the wall, EPDM strip behind")
    for n, p in (("front", [(0, 0), (W, 0), (W, H), (0, H)]), ("side", [(0, 0), (D-9.5, 0), (D-9.5, H-9.5), (0, H-9.5)]), ("top", [(0, 0), (W, 0), (W, D-9.5), (0, D-9.5)])): ms.dxf_profile(str(DXF/f"NAT-206_{n}"), p, text=f"NAT-206 {n.upper()} PP 9.5")
    S.table(1410, 1180, [("CUT FILE", 260), ("SIZE", 330), ("QTY", 70), ("SHEET", 260)], [("NAT-205_basket", mmi(2*w+f)+" SQ", 1, "304 SS PERF 1.5"), ("NAT-205_flange", mmi(fr)+" SQ", 1, "304 SS 3.0 [11 GA]"), ("NAT-206_front", mmi(W)+" x "+mmi(H), 1, "PP 9.5"), ("NAT-206_side", mmi(D-9.5)+" x "+mmi(H-9.5), 2, "PP 9.5"), ("NAT-206_top", mmi(W)+" x "+mmi(D-9.5), 1, "PP 9.5")], "CUT LIST", 15, 28)
    S.notes(2380, 330, 960, ["The screen keeps the carriers in the aeration compartment. 6 mm holes hold carriers 9 mm and larger: buy carriers no smaller than 9 mm.", "It sits beside the diffusers so rising bubbles keep it clean. Inspect through MH-2 at every service visit.", "Velocity through the screen is about 3 mm/s, low enough that carriers do not stick.", "Bed the flange on 6 [.25] EPDM foam and fix with 4x M10 316 SS screws, 20 N·m [15 lbf·ft]."], fs=16)
    done(S)
def pipes():
    S = sheet("NAT-203", "INLET, TRANSFER AND OUTLET PIPEWORK (NAT-203, 204, 207)", scale="1:6", material="PVC SCH 40 DWV, ASTM D2665; SOLVENT ASTM D2564", mass="203: 2.5 · 204: 3.7 · 207: 2.7 kg", qty="1 EACH")
    zz = P.WL1-P.OUT_DROP
    def grid(v, x0, x1, z, t): v.line(x0, z, x1, z, "thin"); v.text(x1+10, z-6, t, 15, "start")
    v = S.view(420, 1640, .8*1.0); v.oy = 1640 + 800*.8
    v.rect(-P.T, 1450, P.T, P.H-1450, "vis", "url(#hC)"); vp(v, 6*IN, P.WL1-P.IN_DROP, P.H-2*IN, OD4); hp(v, -P.T-150, 6*IN, ZI, OD4); v.line(-P.T-150, P.H, 420, P.H, "phan"); water(v, 240, 440, P.WL1)
    v.dim((6*IN, P.WL1-P.IN_DROP), (6*IN+OD4/2, P.WL1), -150, d="v"); v.dim((6*IN, P.H-2*IN), (6*IN+OD4/2, P.H), -150, d="v"); v.dim((0, P.WL1-P.IN_DROP), (6*IN, P.WL1-P.IN_DROP), -40, d="h"); v.dim((-P.T, P.WL1), (-P.T, P.INV_IN), 60, d="v", label="50.8 [2.0] FALL"); lab(S, 230, 690, "NAT-203 INLET TEE", "Open top is the cleanout, straight under CO-1")
    v = S.view(1290, 1640, .8); v.oy = 1640+800*.8; x0 = P.X2; xt = -P.T-5*IN
    v.rect(-P.T, 1000, P.T, P.H-1000, "vis", "url(#hC)"); vp(v, xt, zz, P.H-2*IN, OD4); hp(v, xt, 5*IN, ZT, OD4); vp(v, 5*IN, P.WL-9*IN, ZT, OD4); water(v, -560, -330, P.WL1); water(v, 230, 480, P.WL)
    v.dim((xt-OD4/2, zz), (xt-OD4/2, P.WL1), 60, d="v"); v.dim((5*IN+OD4/2, P.WL-9*IN), (5*IN+OD4/2, P.WL), -50, d="v"); v.dim((xt, zz), (-P.T, zz), -60, d="h"); v.dim((0, zz), (5*IN, P.WL-9*IN), -60, d="h"); v.leader((5*IN, ZT+OD4/2-3), (5*IN+90, ZT+110), ["DRILL Ø13 [.5] VENT,", "TOP OF ELBOW"], 15); v.line(-560, P.H, 420, P.H, "phan"); lab(S, 850, 690, "NAT-204 TRASH OUTLET AND TRANSFER", "18 in leg = 30 % of liquid depth (rule: 20 to 40 %). Carriers cannot swim back up the leg")
    v = S.view(2280, 1640, .8); v.oy = 1640+800*.8; xf = -4.5*IN
    v.rect(0, 1000, P.T, P.H-1000, "vis", "url(#hC)"); vp(v, xf, P.WL-18*IN, P.WL+5*IN, OD4); hp(v, xf, P.T+150, ZO, OD4); v.rect(xf-45, P.WL-17*IN, 90, 17*IN, "vis", "url(#hB)"); v.line(xf, P.WL+5*IN, xf, P.WL+12*IN); v.rect(xf-40, P.WL+12*IN, 80, 16); water(v, -520, -260, P.WL)
    v.dim((xf-OD4/2, P.WL-18*IN), (xf-OD4/2, P.WL), 60, d="v"); v.dim((xf, P.WL-18*IN), (0, P.WL-18*IN), -40, d="h"); v.leader((xf-20, P.WL-200), (xf-220, P.WL-330), ["B-06 FILTER", "1/16 in SLOTS", "PULLS UP THROUGH MH-3"], 15); lab(S, 1800, 690, "NAT-207 OUTLET TEE WITH FILTER", "Slip the filter in the tee; handle stays above water")
    S.table(230, 130, [("PART", 110), ("PIECE", 420), ("QTY", 60), ("CUT LENGTH", 190)], [("203", "4 in sanitary tee, 4 in Sch 40 pipe down leg", 1, mmi(12*IN)), ("203", "4 in pipe through boot", 1, mmi(12*IN)), ("204", "4 in tee, down leg", 1, mmi(18*IN)), ("204", "4 in pipe through boot", 1, mmi(14*IN)), ("204", "4 in 90° elbow, down leg", 1, mmi(9*IN)), ("207", "4 in tee housing for filter, down leg", 1, mmi(18*IN)), ("207", "4 in pipe through boot", 1, mmi(14*IN)), ("PL-01", "4 in pipe to and from chlorinator, 1/8 in per ft fall", 2, "FIT AT SITE")], "CUT LIST, TRIM TO FIT", 15, 28)
    S.notes(1250, 130, 1000, ["Every tee top stops 51 [2.0] below the slab, as OAC 252:641-10-2(b)(1)(D) sets for baffles.", "Prime and solvent weld all joints except the filter and boot connections.", "Tighten boot clamps to 7 N·m [60 lbf·in]."], fs=16)
    done(S)
def air():
    S = sheet("NAT-208", "AIR SYSTEM: RACKS, MANIFOLD AND AIRLIFT LINES (NAT-208, 209, 211)", scale="1:6", material="PVC SCH 40, ASTM D1785; 1 in AND 1/2 in", mass="RACK 1.3 kg", qty="208: 2 · 209, 211: 1")
    v = S.view(720, 1450, .62); zr = P.DISC_Z-60
    v.rect(-P.W/2-P.T, -P.TF, P.WO, P.TF, "vis", "url(#hC)"); 
    for q in (-1, 1): v.rect(q*P.W/2 if q > 0 else -P.W/2-P.T, 0, P.T, P.H, "vis", "url(#hC)")
    v.rect(-16*IN, zr-OD1/2, 32*IN, OD1, "vis", "#fff"); v.rect(-OD1/2, zr, OD1, 66.5*IN-zr, "vis", "#fff"); v.rect(-18*IN, 66.5*IN-OD1/2, 18*IN, OD1, "vis", "#fff"); v.rect(-P.WO/2-120, 66.5*IN-OD1/2, P.WO/2+120-20*IN, OD1, "vis", "#fff"); v.rect(-10*IN-30, 66.5*IN-30, 60, 60, "vis", "#ddd")
    for q in (-1, 1): v.rect(q*12*IN-P.DISC_D/2, P.DISC_Z-20, P.DISC_D, 20, "vis", "#444"); v.rect(q*12*IN-25, zr+12, 50, 40, "vis", "#fff"); v.rect(q*15.5*IN-12, 0, 24, zr-OD1/2, "vis", "#aaa")
    water(v, 250, 650, P.WL)
    v.dim((-12*IN, 0), (12*IN, 0), -110, d="h"); v.dim((-16*IN, 0), (16*IN, 0), -150, d="h"); v.dim((P.W/2+P.T, 0), (P.W/2+P.T, P.DISC_Z), -50, d="v"); v.dim((P.W/2+P.T, P.DISC_Z), (P.W/2+P.T, P.WL), -50, d="v", label=mmi(R['sub'])+" SUBMERGENCE"); v.dim((P.W/2+P.T, 0), (P.W/2+P.T, 66.5*IN), -110, d="v")
    v.leader((-10*IN, 66.5*IN+30), (-680, 66.5*IN+240), ["1 in UNION: UNDO IT, LIFT", "THE RACK OUT THROUGH MH-2"], 15, anchor='start'); v.leader((12*IN, P.DISC_Z), (420, 360), ["B-02 DISC, 3/4 NPT", "HAND TIGHT + 1/4 TURN"], 15); v.leader((-15.5*IN, 30), (-700, 420), ["RUBBER FOOT"], 15, anchor='start'); lab(S, 200, 160, "SECTION THROUGH AERATION, LOOKING DOWNSTREAM")
    v = S.view(1560, 1240, .72); ox = P.X2
    q = lambda x: x-P.X2
    v.rect(0, -P.W/2, P.L2, P.W); v.rect(P.L2+P.T, -P.W/2, P.L3, P.W)
    for s in (-9*IN, 9*IN):
        x = q(XA)+s; v.rect(x-OD1/2, -16*IN, OD1, 32*IN, "vis", "#fff")
        for y in (-12*IN, 12*IN): v.circle(x, y, P.DISC_D/2, "vis", "#ddd"); v.cmark(x, y, P.DISC_D/2)
        v.line(x, 0, x, -20*IN, "hid")
    v.rect(q(XA)-9*IN, -20*IN-OD1/2, 18*IN, OD1, "vis", "#fff"); v.line(q(XA), -20*IN, q(XA), -P.W/2-P.T-150); xs = q(P.X3)
    v.poly([(q(XA)+12*IN, -18*IN), (q(XC), -18*IN), (q(XC), -16.3*IN)], "vis", False); v.poly([(xs+140, -18*IN), (xs+140, 12*IN), (q(XC), 12*IN)], "vis", False)
    for y in (-15*IN, 15*IN): v.circle(q(XC), y, OD2/2)
    v.dim((q(XA)-9*IN, P.W/2), (q(XA)+9*IN, P.W/2), 40, d="h"); v.dim((0, -12*IN), (0, 12*IN), 40, d="v"); 
    for x, y, n in ((q(XA)+12*IN, -18*IN, "V3"), (xs+140, -5*IN, "V4"), (q(XC), -17.5*IN, "")): 
        if n: v.poly([(x-22, y-14), (x+22, y+14), (x+22, y-14), (x-22, y+14)], "vis", True, "#fff"); v.text(x+50, y+20, n, 16, bold=True)
    v.leader((q(XC), 12*IN), (q(XC)-130, 590), ["1/2 in LINE DOWN TO "+mmi(P.AL_INJ_Z), "ABOVE FLOOR"], 15, anchor='start'); v.leader((q(XA), -P.W/2-P.T-100), (q(XA)+160, -P.W/2-P.T-90), ["1 in FROM AIR PUMP B-01,", "25 ft MAX, SLOPE TO TANK"], 15); lab(S, 1540, 560, "PLAN: AERATION AND CLARIFIER")
    S.table(2560, 180, [("PIECE", 520), ("QTY", 60), ("LENGTH", 170)], [("Rack bottom pipe, 1 in, capped, 2 saddles 3/4 NPT", 2, mmi(32*IN)), ("Rack riser, 1 in", 2, mmi(66.5*IN-zr, 0)), ("Rack top arm to union, 1 in", 2, mmi(18*IN)), ("Manifold header, 1 in", 1, mmi(18*IN)), ("Supply, 1 in, through sleeve", 1, "FIT AT SITE"), ("Ball valve 1 in, one per rack (V1, V2)", 2, "-"), ("Needle valve 1/2 in, airlifts (V3, V4)", 2, "-"), ("Airlift air line, 1/2 in", 2, "FIT")], "PIECE LIST", 15, 28)
    S.notes(2560, 510, 760, [f"Four discs share about 140 L/min: {R['per_disc']:.2f} scfm each. The low rate gives small bubbles.", f"Pump works at {R['dp']:.2f} psi. Set the low-air alarm switch PS1 at 1.2 psi.", "Keep the air pump above the water level or fit a check valve, so water cannot run back into it.", "Balance V1 and V2 for an even roll on both sides before adding carriers.", "Add carriers slowly over 2 days: they float at first and sink into the roll as growth builds.", "Leak check: 5 psi, soap every joint, no bubbles."], fs=15)
    done(S)
def airlift():
    S = sheet("NAT-210", "AIRLIFTS AND RECYCLE HEADER", scale="1:7", material="PVC SCH 40, 2 in, ASTM D1785", mass="7.0 kg [15.5 lb]", qty="1 SET")
    s = .62; v = S.view(330, 1400, s); 
    for x, z0, z1, k in ((-P.T, 0, P.H, 0), (P.X2-P.T, 0, P.H, 1), (P.X3-P.T, 0, P.H, 1), (P.LI, 0, P.H, 0)): v.rect(x, 0, P.T, P.H, "vis", "url(#hC)")
    v.rect(-P.T, -P.TF, P.LO, P.TF, "vis", "url(#hC)"); z0 = P.HOP_Z0
    v.poly([(XC-76, z0), (XC+76, z0), (XC+P.HOP_TOP/2, z0+HH), (XC-P.HOP_TOP/2, z0+HH)]); vp(v, XC, z0+45, P.AL_DIS_Z, OD2)
    xh = P.X3+60; r = OD2/2; f = lambda x: P.AL_DIS_Z-22*(xh-x)/(xh-6*IN)
    v.poly([(6*IN, f(6*IN)-r), (xh, P.AL_DIS_Z-r), (XC, P.AL_DIS_Z-r), (XC, P.AL_DIS_Z+r), (xh, P.AL_DIS_Z+r), (6*IN, f(6*IN)+r)], "vis", True, "#fff"); vp(v, 6*IN, P.WL1-4*IN, f(6*IN)+r, OD2)
    v.line(XC-60, P.AL_INJ_Z, XC-60, 1500); v.line(XC-60, P.AL_INJ_Z, XC-r, P.AL_INJ_Z); water(v, 420, 900, P.WL1); water(v, XC+60, XC+360, P.WL)
    v.dim((P.LI+P.T, 0), (P.LI+P.T, P.AL_INJ_Z), -60, d="v", label=mmi(P.AL_INJ_Z)+" AIR IN"); v.dim((P.LI+P.T, 0), (P.LI+P.T, P.AL_DIS_Z), -120, d="v"); v.dim((XC+r, z0), (XC+r, z0+45), -40, d="v", label="45 [1.77] SUCTION GAP"); v.dim((6*IN, P.H), (xh, P.H), 60, d="h", label=mmi(xh-6*IN)+", FALLS 22 [.87] TO THE INLET END"); v.dim((0, P.WL1-4*IN), (6*IN, P.WL1-4*IN), -50, d="h"); v.leader((6*IN, P.WL1-3*IN), (400, 1150), ["ENDS 102 [4.0] UNDER WATER", "SO IT DOES NOT SPLASH AIR IN"], 15)
    lab(S, 330, 150, "ELEVATION, ONE AIRLIFT SHOWN")
    v = S.view(2780, 1010, .62); v.rect(0, -P.W/2, P.L3, P.W)
    for q in (15*IN, -15*IN): v.rect(P.L3/2-P.HOP_TOP/2, q-P.HOP_TOP/2, P.HOP_TOP, P.HOP_TOP, "thin"); v.circle(P.L3/2, q, r); v.rect(60, q-r, P.L3/2-60, OD2, "vis", "#fff")
    v.rect(60-r, -15*IN-r, OD2, 33*IN+OD2, "vis", "#fff"); v.rect(-P.T-200, 18*IN-r, P.T+260, OD2, "vis", "#fff"); v.circle(15.5*IN, 0, 12*IN, "phan")
    v.dim((0, -15*IN), (0, 15*IN), 60, d="v"); v.dim((0, -P.W/2), (P.L3/2, -15*IN), -50, d="h"); v.leader((15.5*IN+250, 175), (150, 690), ["MH-3 OPENING ABOVE", "FILTER, AIRLIFTS IN REACH"], 15, anchor='start'); lab(S, 2560, 460, "PLAN, CLARIFIER")
    S.notes(330, 1580, 1500, ["Air enters each pipe through a 1/2 in saddle 9 in above the floor. The lift is only 6 in, so 5 L/min of air each is plenty.", f"Set 1.97 L/min [0.52 gpm] from each airlift, {R['recyc']:.2f} L/min together, which is 3 times the rated flow.", "If one airlift plugs, close the other for a minute: full air clears it. Rod through the cap on top of the riser.", "Threaded cleanout cap on each riser and on the inlet-end tee."], fs=16)
    S.table(2560, 1600, [("PIECE, 2 in", 420), ("QTY", 60), ("LENGTH", 190)], [("Airlift riser", 2, mmi(P.AL_DIS_Z-z0-45, 0)), ("Cross arm to header", 2, mmi(P.L3/2-60, 0)), ("Header along wall", 1, mmi(33*IN)), ("Header to inlet end", 1, mmi(xh-6*IN, 0)), ("Down leg", 1, mmi(f(6*IN)-P.WL1+4*IN, 0)), ("Tees with cleanout cap", 3, "-"), ("90° elbows", 3, "-")], "PIECE LIST", 15, 28)
    done(S)
def install():
    S = sheet("NAT-301", "INSTALLATION: EXCAVATION, BEDDING, RISERS AND AIR PUMP PAD", scale="1:9", tol="LEVEL WITHIN 25 [1.0] END TO END AND SIDE TO SIDE")
    s = .43; v = S.view(900, 1330, s); o = P.WO/2; G = P.H+P.TS+12*IN; b = 6*IN
    v.poly([(-o-P.LIP-457-500, G), (-o-P.LIP-457, 400), (-o-P.LIP-457, -P.TF-b), (o+P.LIP+457, -P.TF-b), (o+P.LIP+457, 400), (o+P.LIP+457+500, G)], "vis", False)
    v.rect(-o-P.LIP-457, -P.TF-b, 2*(o+P.LIP+457), b, "vis", "url(#hS)"); v.hatch([(-o-P.LIP, -P.TF), (o+P.LIP, -P.TF), (o+P.LIP, 0), (-o-P.LIP, 0)], "hC")
    for q in (-1, 1): v.hatch([(q*o, 0), (q*P.W/2, 0), (q*(P.W/2+P.DRAFT), P.H), (q*o, P.H)], "hC")
    for q in (-1, 1): v.hatch([(q*305, P.H), (q*o, P.H), (q*o, P.H+P.TS), (q*305, P.H+P.TS)], "hC"); v.rect(q*317-12, P.H+P.TS, 25, G+76-P.H-P.TS, "vis", "#fff"); v.line(q*900, G, q*1700, G); v.line(q*345, G, q*900, G)
    v.rect(-355, G+76, 710, 45, "vis", "#dcefe2"); v.line(-305, G-20, 305, G-20, "hid"); water(v, -600, -100, P.WL)
    v.dim((-o-P.LIP-457, -P.TF-b), (-o-P.LIP, -P.TF-b), -50, d="h", label="457 [18.0] MIN"); v.dim((o+P.LIP+457, -P.TF-b), (o+P.LIP+457, -P.TF), -60, d="v", label=mmi(b)+" BEDDING"); v.dim((o, P.H+P.TS), (o, G), -120, d="v", label="COVER 305 [12.0] TYP, 610 [24.0] MAX"); v.dim((-355, G), (-355, G+76), 60, d="v", label="51 [2.0] MIN, 76 SHOWN")
    v.leader((305-20, G-20), (900, G+230), ["SAFETY SCREEN UNDER EVERY 24 in LID, HOLDS 200 lb", "LID LOCKED WITH TAMPER-RESISTANT SCREWS"], 15); v.leader((o+P.LIP+250, 900), (o+P.LIP+700, 1000), ["BACKFILL IN 305 [12] LIFTS, EVEN", "ON ALL SIDES. NO ROCK OVER 3 in,", "NO DRY CLAY LUMPS"], 15); v.leader((o+P.LIP+100, -P.TF-70), (o+P.LIP+700, 300), ["3/4 in CRUSHED STONE OR SAND,", "SCREEDED LEVEL"], 15); lab(S, 330, 160, "CROSS SECTION AT THE AERATION COMPARTMENT")
    v = S.view(2650, 720, .9); v.rect(0, 0, 600, 100, "vis", "url(#hC)"); v.rect(100, 100, 400, 300, "vis", "#dcefe2"); v.dim((0, 0), (600, 0), -40, d="h", txt_shift=-140); v.dim((0, 0), (0, 100), 40, d="v"); v.line(-250, 60, 0, 60); v.line(600, 60, 850, 60); v.rect(284, -160, 33, 260, "vis", "#fff"); v.leader((300, -120), (420, -140), ["1 in AIR LINE, SLOPE TO TANK"], 15); v.text(300, 240, "B-01 AIR PUMP IN HOUSING", 16); lab(S, 2400, 200, "NAT-301 AIR PUMP PAD, 600 x 500 x 100 [23.6 x 19.7 x 3.9]", "Shade, vents clear by 12 in, above any flood level")
    rows = [("1", "Dig, bed and level. Check level both ways."), ("2", "Set the body (16,000 lb) with a 4-leg sling on the T-001 lift points."), ("3", "Fit internals NAT-201 to 211. Photograph each compartment."), ("4", "Lay two butyl rows. Set the slab (3,400 lb)."), ("5", "Set the pump tank 3 in lower. Fit the chlorinator between, level and plumb."), ("6", "Vacuum or water test each tank (NAT-901)."), ("7", "Fill with clean water, then backfill evenly in lifts."), ("8", "Fit risers, screens, lids, air line and panel. Wire to E-001."), ("9", "Start air, balance, set recycle, test every alarm."), ("10", "Add carriers over 2 days, tablets last. File DEQ Form 641-576A/S as required.")]
    S.table(2400, 960, [("STEP", 60), ("WHAT TO DO", 860)], rows, "INSTALLATION SEQUENCE", 16, 32)
    S.notes(330, 1620, 1500, ["Installer must hold the DEQ Aerobic-Spray or Aerobic-Drip category to certify the work.", "If groundwater is above the tank floor, dewater until the tank is full and backfilled.", "Never enter a tank. Sewer gas kills. Pull equipment out from above.", "Use only NSF-listed wastewater chlorine tablets (calcium hypochlorite). Pool tablets are dangerous here."], fs=16)
    done(S)
