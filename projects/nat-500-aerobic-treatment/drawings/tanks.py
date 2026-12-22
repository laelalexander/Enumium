"""Concrete and assembly sheets."""
import base64
from kit import *
NP, PP = "NAT-500 aerobic treatment unit, 500 gpd", "PT-1300 pump tank for the NAT-500"
def bars_nat():
    c = 38.1; s = P.BAR_S; n = lambda L: math.ceil(L/s)+1
    per = 2*(P.LO-P.T) + 2*(P.WO-P.T)
    nv = math.ceil(per/s); nh = n(P.H-100)
    fl, fw = P.LO+2*P.LIP-2*c, P.WO+2*P.LIP-2*c
    return [("V1", nv, P.H+P.TF/2-c+305, "L, 12 in leg into floor", "Outer wall verticals"), ("H1", 2*nh, P.LO-2*c, "straight", "Side wall horizontals"),
            ("H2", 2*nh, P.WO-2*c, "straight", "End wall horizontals"), ("C1", 4*nh, 1219.2, "L, 24 x 24 in", "Corner bars, lap 24 in"),
            ("P1", 2*n(P.W-100), P.H+P.TF/2-c+305, "L, 12 in leg into floor", "Partition verticals"), ("P2", 2*nh, P.WO-2*c+2*254, "U, 10 in legs into side walls", "Partition horizontals"),
            ("F1", n(fw), fl, "straight", "Floor, long way"), ("F2", n(fl), fw, "straight", "Floor, short way, through the toe"), ("T1", 32, 914.4, "straight, 36 in", "Trim bars at wall openings")]
def bars_pt():
    c = 38.1; s = 6*IN; n = lambda L: math.ceil(L/s)+1; T = P.PT_T
    per = 2*(P.LPO-T)+2*(P.WO-T); nh = n(P.H-100); fl, fw = P.LPO+2*P.LIP-2*c, P.WO+2*P.LIP-2*c
    nf = lambda L: math.ceil(L/P.BAR_S)+1
    return [("V2", math.ceil(per/s), P.H+P.TF/2-c+305, "L, 12 in leg into floor", "Wall verticals at 6 in"), ("H3", 2*nh, P.LPO-2*c, "straight", "Side wall horizontals at 6 in"),
            ("H4", 2*nh, P.WO-2*c, "straight", "End wall horizontals at 6 in"), ("C1", 4*nh, 1219.2, "L, 24 x 24 in", "Corner bars, lap 24 in"),
            ("F3", nf(fw), fl, "straight", "Floor, long way at 8 in"), ("F4", nf(fl), fw, "straight", "Floor, short way at 8 in"), ("T1", 16, 914.4, "straight, 36 in", "Trim bars at wall openings")]
def bars_slab(lo, opens):
    c = 25.4; n = lambda L: math.ceil((L-2*c)/P.BAR_S)+1; big = sum(1 for o in opens if o[2] > 300)
    return [("S1", n(lo), P.WO-2*c, "straight", "Bottom, short way (main steel)"), ("S2", n(P.WO), lo-2*c, "straight", "Bottom, long way, on top of S1"),
            ("S3", 8*big, 1066.8, "straight, 42 in", "Two trim bars each side of each 24 in opening"), ("S4", 4*big, 406.4, "straight, 16 in", "Diagonal bars at 24 in openings")]
def barsched(S, x, y, rows, title):
    out, kg = [], 0
    for m, q, L, sh, use in rows:
        k = q*L/1000*.994; kg += k; out.append((m, "#4 [12.7]", q, mmi(round(L)), sh, use, f"{k:.0f} kg"))
    out.append(("", "", "", "", "", "TOTAL, cut bars before waste", f"{kg:.0f} kg [{kg*2.2046:.0f} lb]"))
    S.table(x, y, [("MARK", 70), ("BAR", 110), ("QTY", 60), ("LENGTH", 170), ("SHAPE", 260), ("USE", 400), ("MASS", 170)], out, title, 15, 28)
    return kg
def index_and_cover(sheets):
    S = sheet("NAT-000", "COVER, INDEX AND DESIGN BASIS", scale="NONE")
    S.text(80, 110, "NAT-500 AEROBIC TREATMENT UNIT", 58, bold=True)
    S.text(80, 160, "Moving-bed aerobic septic system with built-in nitrogen removal, 500 gallons per day, precast concrete", 28)
    S.text(80, 198, "Designed to be tested to NSF/ANSI 40 and 245 for Oklahoma (OAC 252:641). NOT YET CERTIFIED: do not sell or install as a certified unit.", 24, color="#b00020", bold=True)
    b = base64.b64encode((ROOT/"drawings/img/section.png").read_bytes()).decode()
    S.add(f'<image x="80" y="240" width="1980" height="755" href="data:image/png;base64,{b}"/>')
    S.text(80, 1030, "Section on the centreline. Left to right: trash / anoxic, aeration with moving carriers, clarifier with effluent filter, tablet chlorinator, pump tank at its half-full limit.", 19)
    S.table(2130, 250, [("DRAWING", 170), ("TITLE", 1000)], sheets, "SHEET INDEX", 17, 32)
    g = lambda k: f"{R[k]:.0f} gal"
    rows = [("Rated flow", "500 gpd [1,893 L/d]", "Covers a 6-bedroom house (464 gpd) by OAC 252:641-1-3(f)"),
            ("Trash / anoxic compartment", g("V1"), "Rule: at least 300 gal and at least one day of flow"), ("Aeration compartment", g("V2"), f"{R['media_m3']:.2f} m³ [{R['media_m3']*35.31:.0f} ft³] of moving carriers, {R['area']:.0f} m² of growth area"),
            ("Clarifier", g("V3"), f"Overflow {R['sor_avg']:.0f} gpd/ft² average, {R['sor_pk']:.0f} at the 3-hour peak; two 60° hoppers"),
            ("Pump tank", g("Vp"), f"{R['use']:.0f} gal usable below the half-full limit, more than one full day"),
            ("Air", "150 L/min at 2.9 psi, 150 W", "One linear air pump runs the diffusers and both recycle airlifts"), ("Recycle", "3 x flow, 1.04 gpm", f"Nitrate goes back to the trash compartment; {R['tnrem']*100:.0f} % nitrogen removal predicted, 50 % needed"),
            ("Target effluent", "CBOD5 ≤ 10, TSS ≤ 10 mg/L", "Pass limits: 25 and 30 mg/L as 30-day averages"),
            ("Tank weight", f"{R['NAT-500']['body']*2.2046:,.0f} lb body, {R['NAT-500']['slab']*2.2046:,.0f} lb slab", "Set in two lifts"),
            ("Flotation safety, empty", f"{R['NAT-500']['fs']:.2f} and {R['PT-1300']['fs']:.2f}", "Water at grade, 12 in cover. Limit 1.10")]
    S.table(80, 1110, [("DESIGN BASIS", 330), ("VALUE", 400), ("WHY", 1050)], rows, "DESIGN BASIS", 17, 34)
    S.notes(80, 1530, 1780, ["A licensed Professional Engineer must review and seal the concrete before tanks are sold. The structural numbers here are preliminary.",
        "Treatment performance is predicted, not proven. The pilot run and the 26-week NSF/ANSI 40 + 245 test decide it.",
        "Dimensions are mm [in]. Every number comes from one design file, so a change updates all sheets.",
        "Bought parts are named to fix size and performance. Changing one after certification needs the certifier's approval first."], fs=18)
    S.add(f'<text x="80" y="1790" font-size="18">{ms.escape(ms.B.COVER_NOTE)}</text>')
    S.save(OUT/"NAT-000.svg")
def ga():
    S = sheet("NAT-001", "GENERAL ARRANGEMENT, INSTALLED", scale="1:12")
    s = .315; v = S.view(235, 960, s); XP = P.LI+P.T+60*IN+P.PT_T-P.PT_T; ZP = -P.PT_DROP; G = P.H+P.TS+12*IN
    xl, xr = -650, XP+P.LP+450
    v.line(xl, G, xr, G, "vis"); [v.line(q, G, q-40, G-45, "thin") for q in range(int(xl)+60, int(xr), 160)]
    tank_sec(v, NCOMP, P.T, P.OPEN); tank_sec(v, PCOMP, P.PT_T, P.PT_OPEN, ZP, XP)
    risers(v, P.OPEN, G); risers(v, P.PT_OPEN, G, XP, ZP); internals(v)
    water(v, 260, P.L1-330, P.WL1); water(v, XA-150, XA+150, P.WL); water(v, XP+300, XP+1300, P.PT_HALF+ZP, "HALF FULL: ALARM + PUMP"); water(v, XP+300, XP+1300, P.PT_OFF+ZP, "PUMP OFF")
    xm = P.LI+P.T+30*IN; hp(v, P.LI+P.T+150, XP-P.PT_T+200, ZO-22, OD4); v.rect(xm-203, ZO-110, 406, 220, "vis", "#eee")
    for q in (-70, 70): v.rect(xm+q-45, ZO+110, 90, G+3*IN-ZO-110, "vis", "#fff")
    xq = XP+P.LP-20*IN; v.rect(xq-47, ZP+20, 95, 660, "vis", "#ddd"); v.line(xq, ZP+680, xq, ZP+62*IN, "vis"); v.centre(xq, ZP, xq, G)
    v.dim((-P.T-P.LIP, -P.TF), (P.LI+P.T+P.LIP, -P.TF), -70, d="h"); v.dim((P.LI+P.T, -P.TF), (XP-P.PT_T, -P.TF), -70, d="h", label=mmi(XP-P.PT_T-P.LI-P.T)); v.dim((XP-P.PT_T-P.LIP, -P.TF+ZP), (XP+P.LP+P.PT_T+P.LIP, -P.TF+ZP), -46, d="h")
    v.dim((-P.T-P.LIP, -P.TF), (-P.T-P.LIP, P.H+P.TS), 60, d="v"); v.dim((-P.T, P.H+P.TS), (-P.T, G), 1, d="v", ext=False, label=""); v.leader((-P.T, G-150), (-540, G+225), ["COVER 305 [12.0], MAX 610 [24.0]"], 15, anchor='start')
    v.dim((XP+P.LP+P.PT_T+P.LIP, ZP-P.TF), (XP+P.LP+P.PT_T+P.LIP, ZP+P.H+P.TS), -40, d="v")
    T = [(1, 200, -560, 6*IN, P.WL1-150), (2, 900, -560, P.X2-P.T-5*IN, 1150), (3, 1450, -560, XA-9*IN, 400), (4, 1950, -560, XA+9*IN, 110), (5, 2300, -560, P.X3-P.T-60, P.PORT_Z-100), (6, 2700, -560, XC, 300), (7, 3150, -560, P.X3+P.L3-4.5*IN, 1200), (8, 3900, -560, xm, ZO-60), (9, 5300, -560, XP+300, ZP+0), (10, 6200, -560, xq, ZP+300)]
    for n, bx_, bz, tx, tz in T: v.tag(bx_, bz, n, (tx, tz))
    v.tag(1150, G+330, 11, (P.OPEN[1][0], G+3*IN+20)); v.tag(500, G+430, 12, (900, P.AL_DIS_Z-10))
    lab(S, 90, 80, "SECTION A-A ON THE CENTRELINE", "Clarifier hoppers sit either side of the centreline and are shown hidden")
    # plan
    v = S.view(235, 1500, s); 
    v.rect(-P.T-P.LIP, -P.WO/2-P.LIP, P.LO+2*P.LIP, P.WO+2*P.LIP); v.rect(-P.T, -P.WO/2, P.LO, P.WO)
    for a, l in NCOMP: v.rect(a, -P.W/2, l, P.W, "hid")
    v.rect(XP-P.PT_T-P.LIP, -P.WO/2-P.LIP, P.LPO+2*P.LIP, P.WO+2*P.LIP); v.rect(XP-P.PT_T, -P.WO/2, P.LPO, P.WO); v.rect(XP, -P.PT_W/2, P.LP, P.PT_W, "hid")
    for x, y, d, n in P.OPEN: v.circle(x, y, d/2); v.circle(x, y, d/2+(38 if d > 300 else 15)); v.cmark(x, y, d/2); v.text(x, -d/2-110, n.split()[0], 16, bold=True)
    for x, y, d, n in P.PT_OPEN: v.circle(XP+x, y, d/2); v.circle(XP+x, y, d/2+(38 if d > 300 else 15)); v.cmark(XP+x, y, d/2); v.text(XP+x, -d/2-110, n.split()[0], 16, bold=True)
    for q in (15*IN, -15*IN):
        v.rect(XC-P.HOP_TOP/2, q-P.HOP_TOP/2, P.HOP_TOP, P.HOP_TOP, "hid"); v.circle(XC, q, OD2/2, "hid")
    v.line(6*IN, 18*IN, P.X3+60, 18*IN, "hid"); v.line(P.X3+60, 18*IN, P.X3+60, -15*IN, "hid")
    v.rect(xm-203, -114, 406, 228, "vis", "#eee"); v.rect(P.LI+P.T, -OD4/2, xm-203-P.LI-P.T, OD4); v.rect(xm+203, -OD4/2, XP-P.PT_T-xm-203, OD4); v.rect(-P.T-300, -OD4/2, 300, OD4)
    yb = -P.WO/2-24*IN; v.rect(XA-300, yb-250, 600, 500); v.rect(XA-200, yb-170, 400, 340, "vis", "#dcefe2"); v.rect(XA+350, yb-100, 300, 200, "vis", "#ddd")
    v.line(XA, yb+250, XA, -P.W/2, "vis"); v.centre(-600, 0, XP+P.LP+400, 0)
    v.tag(XA-650, yb-60, 13, (XA-150, yb)); v.tag(XA+950, yb-60, 14, (XA+500, yb))
    v.dim((-P.T, P.WO/2), (-P.T, -P.WO/2), 70, d="v", txt_shift=-130); v.leader((XP+P.LP-20*IN, P.WO/2), (XP+P.LP+450, P.WO/2+100), ["1¼ in discharge to spray", "or drip field, with sample tap"], 15)
    v.leader((-P.T-250, 40), (-560, -1080), ["4 in FROM HOUSE"], 15, anchor='start')
    lab(S, 90, 1165, "PLAN")
    rows = [(1, "NAT-203", "Inlet tee, 12 in drop leg"), (2, "NAT-204", "Trash outlet tee, 18 in drop leg (30 % of depth)"), (3, "NAT-208", "Air rack, lifts out with water in the tank, 2 off"), (4, "B-02", "Membrane disc diffuser, 9 in, 4 off"), (5, "NAT-205 / 206", "Carrier screen and clarifier downcomer"),
            (6, "NAT-201", "Clarifier hopper with airlift NAT-210, 2 off"), (7, "NAT-207", "Outlet tee with 1/16 in effluent filter"), (8, "B-07", "Tablet chlorinator, certified to NSF/ANSI 385"), (9, "PT-101", "Pump tank"), (10, "B-08", "Bottom-suction effluent pump, 1/2 hp"), (11, "B-04", "24 in riser, locked lid, safety screen below"), (12, "NAT-210", "Recycle header to the inlet end"), (13, "B-01", "Linear air pump, vented housing on pad"), (14, "E-CP1", "Control and alarm panel")]
    S.table(2690, 230, [("ITEM", 55), ("DRAWING", 145), ("DESCRIPTION", 510)], rows, "ITEMS", 15, 29)
    S.notes(2690, 720, 700, ["Set both tanks level within 25 [1.0] end to end and side to side (OAC 252:641-10-2(c)).", "Pump tank floor is 76 [3.0] lower than the unit floor so flow falls through the chlorinator.",
        "Every lid stands at least 51 [2.0] above finished grade; 76 [3.0] shown.", "All service points are within 610 [24.0] of grade when cover is 24 in or less.", "No vehicle traffic over the tanks.", "Keep the tanks at least half full of water until backfill is complete if groundwater is present."], fs=15)
    done(S)
def process():
    S = sheet("NAT-002", "PROCESS FLOW AND HYDRAULIC PROFILE", scale="NONE")
    lab(S, 90, 100, "PROCESS FLOW")
    bl = [("HOUSE", "500 gpd rated", 90), ("TRASH / ANOXIC", f"{R['V1']:.0f} gal · solids settle, nitrate removed", 520), ("AERATION", f"{R['V2']:.0f} gal · carriers 35 % full, air on 24 h", 1030), ("CLARIFIER", f"{R['V3']:.0f} gal · 2 hoppers, 1/16 in filter", 1540), ("CHLORINATOR", "Tablets, before pump tank", 2050), ("PUMP TANK", f"{R['Vp']:.0f} gal · never over half full", 2560)]
    for i, (a, b, x) in enumerate(bl):
        S.add(f'<rect x="{x}" y="250" width="{330 if i else 250}" height="170" rx="8" fill="#f3f8fb" stroke="#111" stroke-width="2.5"/>'); S.text(x+16, 295, a, 24, bold=True)
        for j, l in enumerate(ms._wrap(b, 34)): S.text(x+16, 330+j*24, l, 17)
        if i:
            x0 = bl[i-1][2]+(330 if i > 1 else 250); S.add(f'<path d="M{x0},335 H{x-14}" stroke="#0d47a1" stroke-width="4"/><path d="M{x},335 l-18,-8 v16 z" fill="#0d47a1"/>'); S.text((x0+x)/2, 322, ["Q", "4Q", "4Q", "Q", "Q"][i-1], 19, "middle", True, "#0d47a1")
    S.add('<path d="M1700,420 V520 H640 V434" fill="none" stroke="#2e7d32" stroke-width="4"/><path d="M640,422 l-8,18 h16 z" fill="#2e7d32"/>'); S.text(1170, 508, "3Q RECYCLE BY AIRLIFT: SETTLED SOLIDS + NITRATE, ABOUT 1.04 GPM", 19, "middle", True, "#2e7d32")
    S.add('<path d="M1195,140 V236" stroke="#b00020" stroke-width="3"/><path d="M1195,250 l-7,-16 h14 z" fill="#b00020"/>'); S.text(1210, 160, "AIR 140 L/min [4.9 cfm]", 18, color="#b00020"); S.add('<path d="M1195,190 H1640 V236" fill="none" stroke="#b00020" stroke-width="3"/><path d="M1640,250 l-7,-16 h14 z" fill="#b00020"/>'); S.text(1420, 183, "AIR 10 L/min TO AIRLIFTS", 18, color="#b00020")
    S.add('<path d="M2890,335 h170" stroke="#0d47a1" stroke-width="4"/><path d="M3074,335 l-18,-8 v16 z" fill="#0d47a1"/>'); S.text(3085, 330, "SPRAY 1 TO 6 AM", 18, bold=True); S.text(3085, 354, "or drip field", 17)
    # hydraulic profile
    lab(S, 90, 620, "HYDRAULIC PROFILE", "Heights above the inside floor of the treatment unit. Vertical scale exaggerated.")
    pts = [("Unit inlet invert", P.INV_IN, 300), ("Trash liquid level", P.WL1, 760), ("Aeration level", P.WL, 1220), ("Clarifier level = unit outlet invert", P.WL, 1680), ("Chlorinator outlet", P.WL-28, 2140), ("Pump tank inlet invert", P.PT_WL-P.PT_DROP, 2600)]
    y = lambda z: 880-(z-P.WL)*1.6
    pr = None
    for n, z, x in pts:
        S.add(f'<line x1="{x-170}" y1="{y(z):.1f}" x2="{x+170}" y2="{y(z):.1f}" stroke="#0d47a1" stroke-width="3.5"/>')
        if pr: S.add(f'<line x1="{pr[0]+170}" y1="{y(pr[1]):.1f}" x2="{x-170}" y2="{y(z):.1f}" stroke="#0d47a1" stroke-width="1.6" stroke-dasharray="8,5"/>')
        S.text(x, y(z)-14, mmi(z), 19, "middle", True); S.text(x, y(z)+26, n, 17, "middle"); pr = (x, z)
    rows = [("BOD5", "300", "≤ 25 (30-day), ≤ 40 (7-day), as CBOD5", "≤ 10"), ("TSS", "350", "≤ 30 (30-day), ≤ 45 (7-day)", "≤ 10"), ("Total nitrogen", "70 (as TKN)", "less than half of influent (NSF/ANSI 245)", f"≤ {70*(1-R['tnrem']):.0f}"), ("pH", "6.5 to 9", "6.0 to 9.0, every sample", "6.8 to 7.8"), ("Free chlorine, pump tank", "-", "≥ 0.2 (Oklahoma, spray only)", "0.5 to 1"), ("Fecal coliform", "-", "< 200 per 100 mL if not chlorine", "< 200"), ("Noise at 20 ft", "-", "≤ 60 dBA", "45 dBA at 1 m (pump)")]
    S.table(90, 1130, [("WATER QUALITY, mg/L", 330), ("DESIGN INFLUENT", 220), ("MUST MEET", 480), ("DESIGN TARGET", 260)], rows, "PERFORMANCE TARGETS", 17, 34)
    rows = [("BOD load on carriers", f"{R['sal_b']:.2f} g/m²·d", "≤ 1.5"), ("Nitrogen load on carriers", f"{R['sal_n']:.2f} g/m²·d", f"rate {R['rn10']:.2f} at 10 °C"), ("Oxygen needed / delivered (standard)", f"{R['sor']:.1f} / {R['o2']:.1f} kg/d", "delivered ≥ needed"), ("Diffuser submergence", mmi(R['sub']), f"{R['dp']:.2f} psi total"), ("Clarifier overflow, avg / peak", f"{R['sor_avg']:.0f} / {R['sor_pk']:.0f} gpd/ft²", "≤ 200 / 400"), ("Alkalinity used", f"{R['alk']:.0f} mg/L", "watch if source water is soft")]
    S.table(1480, 1130, [("CHECK", 420), ("RESULT", 300), ("LIMIT", 330)], rows, "PROCESS CHECKS", 17, 34)
    S.notes(90, 1460, 1290, ["Growth lives on the carriers, so a power cut, an 8-day vacation or a wash-day surge does not wash the treatment out. Those are the NSF stress tests.",
        "The clarifier is emptied from the bottom all the time. Settled solids go to the trash compartment, where they store and digest until pump-out.",
        "Nitrate returned to the trash compartment is turned into nitrogen gas using the raw sewage as food. No chemical is added.",
        "Set the recycle at start-up with a bucket and stopwatch at the MH-1 end: 1 gallon in 58 seconds, both airlifts together. Seal the needle valves.",
        "Do not start the certification test before the pilot unit has shown stable nitrification (ammonia under 5 mg/L for 2 weeks)."], fs=17)
    done(S)
def body():
    S = sheet("NAT-101", "TANK BODY, CONCRETE OUTLINE", scale="1:9", material=CONC, finish="FORM FINISH INSIDE; NO VOIDS OVER 6 [.25] BELOW THE WATER LINE", mass=f"{R['NAT-500']['body']:,.0f} kg [{R['NAT-500']['body']*2.2046:,.0f} lb]", tol=CTOL)
    s = .42; v = S.view(330, 1010, s); tank_sec(v, NCOMP, P.T, [], walls_only=True)
    bo = 152.4/2
    for x0, x1, z in ((-P.T, 2, ZI), (P.LI-2, P.LI+P.T, ZO), (P.X2-P.T, P.X2, ZT)): white(v, x0, x1, z-bo, z+bo)
    white(v, P.X3-P.T, P.X3, P.PORT_Z-P.PORT_D/2, P.PORT_Z+P.PORT_D/2)
    for xp in (P.X2-P.T, P.X3-P.T): v.rect(xp, P.AL_DIS_Z-44-10, P.T, 89, "hid")
    y = P.H
    for a, l in NCOMP: v.dim((a, 160), (a+l, 160), 1, d="h", ext=False, label=mmi(l)+" AT FLOOR")
    v.dim((P.X2-P.T, y), (P.X2, y), 40, d="h", label="101.6 [4.0] AT FLOOR"); v.dim((P.X3-P.T, y), (P.X3, y), 40, d="h", label="101.6 [4.0] AT FLOOR")
    v.dim((-P.T, y), (P.LI+P.T, y), 100, d="h"); v.dim((-P.T-P.LIP, -P.TF), (P.LI+P.T+P.LIP, -P.TF), -60, d="h")
    v.dim((-P.T-P.LIP, -P.TF), (-P.T-P.LIP, 0), 40, d="v"); v.dim((-P.T-P.LIP, 0), (-P.T, P.H), 100, d="v"); v.dim((-P.T-P.LIP, 0), (-P.T, P.INV_IN), 160, d="v", label=mmi(P.INV_IN)+" INLET INVERT")
    v.dim((P.LI+P.T+P.LIP, 0), (P.LI+P.T, P.WL), -60, d="v", label=mmi(P.WL)+" OUTLET INVERT"); v.dim((P.LI+P.T, -P.TF), (P.LI+P.T+P.LIP, -P.TF), 1-60, d="h", ext=False, label="")
    v.leader((P.X2-P.T/2, ZT), (P.X2-430, 1400), ["TRANSFER, CAST-IN BOOT FOR 4 in PIPE", "PIPE INVERT "+mmi(P.WL1)], 15); v.leader((P.X3-P.T/2, P.PORT_Z), (P.X3+45, 640), ["PORT Ø203.2 [8.0], CENTRE "+mmi(P.PORT_Z), "4x M10 316 SS INSERTS EACH FACE"], 15)
    v.leader((P.X3-P.T/2, P.AL_DIS_Z+20), (P.X3+45, 1300), ["RECYCLE SLEEVE Ø88.9 [3.5]", "SEE PARTITION VIEWS"], 15)
    lab(S, 330, 80, "SECTION A-A", "Core draft 6.35 [.25] per face over the full height: walls are thinner at the rim")
    # plan section
    v = S.view(330, 1800, s); o = P.WO/2
    v.rect(-P.T-P.LIP, -o-P.LIP, P.LO+2*P.LIP, P.WO+2*P.LIP)
    v.rect(-P.T, -o, P.LO, P.WO, "vis", "url(#hC)")
    for a, l in NCOMP:
        v.rect(a, -P.W/2, l, P.W, "vis", "#fff"); f = 25
        for sx, sy in ((a, -1), (a, 1), (a+l, -1), (a+l, 1)):
            q = 1 if sx == a else -1; v.line(sx, sy*(P.W/2-f), sx+q*f, sy*P.W/2, "thin")
    v.centre(-400, 0, P.LI+400, 0); amark(v, -520, 0, 'A'); amark(v, P.LI+520, 0, 'A')
    for q in (18*IN, -18*IN):
        for xp in (P.X2-P.T, P.X3-P.T): v.line(xp-60, q, xp+P.T+60, q, "cen")
    v.dim((-P.T, -o), (-P.T, o), 120, d="v"); v.dim((P.X1, -P.W/2), (P.X1, P.W/2), -60, d="v", label=mmi(P.W)+" AT FLOOR"); v.dim((P.LI+P.T+P.LIP, -o-P.LIP), (P.LI+P.T+P.LIP, o+P.LIP), -60, d="v")
    v.leader((12, -P.W/2+12), (230, -P.W/2+420), ["25 x 25 [1 x 1] CHAMFER,", "ALL INSIDE VERTICAL CORNERS"], 15)
    v.leader((XA, -o+50), (XA-560, -o+330), ["AIR LINE SLEEVE Ø50.8 [2.0]", "AT "+mmi(66.5*IN)+" ABOVE FLOOR"], 15)
    lab(S, 330, 1290, "PLAN SECTION AT FLOOR")
    # partition elevation
    v = S.view(2560, 780, .36)
    for k, (tt, oy) in enumerate((("PARTITION 1, SEEN FROM INLET", 0), ("PARTITION 2, SEEN FROM INLET", -2150))):
        v.rect(-P.W/2, oy, P.W, P.H, "vis", "url(#hC)"); v.centre(0, oy-60, 0, oy+P.H+60)
        rz = P.AL_DIS_Z - 22*((P.X3+60)-((P.X2 if k == 0 else P.X3)-P.T/2))/((P.X3+60)-6*IN)
        v.circle(-18*IN, oy+rz, 44.5, "vis", "#fff"); v.circle(18*IN, oy+P.AL_DIS_Z, 50.8, "vis", "#fff")
        v.leader((-18*IN, oy+rz-44), (-18*IN-60, oy+1350), ["Ø88.9 [3.5] RECYCLE", "CENTRE "+mmi(rz, 1)], 15, anchor="start"); v.leader((18*IN, oy+P.AL_DIS_Z-50), (18*IN-330, oy+1080), ["Ø101.6 [4.0] VENT", "CENTRE "+mmi(P.AL_DIS_Z)], 15, anchor="start")
        z, d = (ZT, 152.4) if k == 0 else (P.PORT_Z, P.PORT_D); v.circle(0, oy+z, d/2, "vis", "#fff"); v.cmark(0, oy+z, d/2)
        v.dim((-P.W/2, oy), (-P.W/2, oy+z), 40, d="v"); v.dim((-18*IN, oy+P.H), (0, oy+P.H), 34, d="h"); v.dim((0, oy+P.H), (18*IN, oy+P.H), 34, d="h")
        a = v.p(-P.W/2, oy); S.text(a[0], a[1]+34, tt, 20, bold=True)
    S.notes(2960, 180, 450, ["Pour in one piece, floor and walls together, vibrated. Cast upside down in form T-001.", "Rebar on NAT-102. Lifting and turning inserts on T-001.", "Cast-in flexible boots to ASTM C1644 at the inlet, outlet and transfer.", "Data plate NAT-801 goes on the MH-2 lid.", "Strip at 3,000 psi, ship at 4,000 psi or more."], fs=15)
    done(S)
def rebar():
    rows = bars_nat(); S = sheet("NAT-102", "TANK BODY, REINFORCEMENT", scale="1:10", material="ASTM A615 GRADE 60, #4 [12.7]", tol="BAR PLACING ±6 [±.25] · COVER 38 [1.5] MIN TO EARTH")
    s = .38; v = S.view(260, 900, s); STY = ms.STY; STY["bar"] = 'stroke="#b00020" stroke-width="2.4"'
    tank_sec(v, NCOMP, P.T, [], walls_only=True); c = P.T/2
    for x in (-c, P.LI+c): v.line(x, -P.TF/2, x, P.H-38, "bar")
    for a, sg in ((-c, 1), (P.LI+c, -1)): v.line(a, -P.TF/2, a+sg*305, -P.TF/2, "bar")
    for x in (P.X2-c, P.X3-c): v.line(x, -P.TF/2, x, P.H-38, "bar")
    v.line(-P.T-P.LIP+38, -P.TF/2-7, P.LI+P.T+P.LIP-38, -P.TF/2-7, "bar")
    z = 100
    while z < P.H-40:
        for x in (-c+12, P.LI+c-12, P.X2-c+12, P.X3-c+12): v.circle(x, z, 6.4, "thin", "#b00020")
        z += P.BAR_S
    x = -P.T-P.LIP+38
    while x < P.LI+P.T+P.LIP-30: v.circle(x, -P.TF/2+7, 6.4, "thin", "#b00020"); x += P.BAR_S
    v.dim((-P.T, 100), (-P.T, 100+P.BAR_S), 90, d="v", label=mmi(P.BAR_S)+" TYP"); v.leader((P.X2-c, 1000), (P.X2-700, 1100), ["P1 / P2 AT 203 [8.0]", "CENTRED IN WALL"], 15); v.leader((-c, 700), (260, 760), ["V1 / H2 AT 203 [8.0]"], 15); v.leader((600, -P.TF/2), (560, 250), ["F1 / F2 AT 203 [8.0], MID-DEPTH"], 15)
    lab(S, 260, 170, "SECTION A-A, STEEL")
    v = S.view(260, 1750, s); o = P.WO/2; v.rect(-P.T, -o, P.LO, P.WO, "vis", "#f6f6f4")
    for a, l in NCOMP: v.rect(a, -P.W/2, l, P.W, "vis", "#fff")
    for y in (-o+c, o-c): v.line(-P.T+38, y, P.LI+P.T-38, y, "bar")
    for x in (-c, P.LI+c): v.line(x, -o+38, x, o-38, "bar")
    for x in (P.X2-c, P.X3-c): v.poly([(x+254, o-c+12), (x, o-c+12), (x, -o+c-12), (x+254, -o+c-12)], "bar", False)
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        X, Y = (-c+16 if sx < 0 else P.LI+c-16), sy*(o-c-16); v.poly([(X, Y-sy*609), (X, Y), (X-sx*609, Y)], "bar", False)
    lab(S, 260, 1240, "PLAN SECTION, HORIZONTAL STEEL", "C1 corner bars lap 610 [24.0] each way")
    v.leader((P.X2-c+200, o-c+12), (P.X2+350, o-300), ["P2, 254 [10.0] LEGS"], 15); v.leader((300, -o+c+16), (420, -o+330), ["C1 LAPS H1 AND H2"], 15)
    barsched(S, 1880, 200, rows, "BAR SCHEDULE, ONE TANK BODY")
    r2 = [("End wall, 60 in span", f"{R['mu_end']:.1f}", f"{R['wall_cap']:.1f}"), ("Top slab (NAT-103)", f"{R['slab_mu']:.1f}", f"{R['slab_cap']:.1f}"), ("Pump tank side wall", f"{R['pt_mu']:.1f}", "17.6")]
    S.table(1880, 640, [("BENDING CHECK, kN·m/m", 420), ("FACTORED", 200), ("CAPACITY", 200)], r2, "STRENGTH SUMMARY (PRELIMINARY)", 16, 30)
    # opening detail
    v = S.view(2500, 1280, .55); v.circle(0, 0, 76, "vis"); 
    for q in (-1, 1): v.line(-457, q*120, 457, q*120, "bar"); v.line(q*120, -457, q*120, 457, "bar"); v.line(q*110-150, q*110+150, q*110+150, q*110-150, "bar"); v.line(q*110-150, -q*110-150, q*110+150, -q*110+150, "bar")
    v.dim((0, 0), (0, 120), 180, d="v", label="120 [4.7]"); v.dim((-457, -430), (457, -430), -60, d="h"); lab(S, 2230, 930, "DETAIL: T1 TRIM BARS AT WALL OPENINGS", "One bar each side, plus diagonals at the 8 in port")
    S.notes(1880, 1690, 420, ["Load case: tank empty, 610 [24] soil cover, saturated soil and groundwater to grade, 100 lb/ft³ equivalent fluid.", "Lap all #4 bars 610 [24.0]. Tie at every second crossing and chair off the forms.", "Preliminary design. A licensed Professional Engineer must check and seal it before production.", "Welded wire of equal area per foot may replace straight bars after that review."], fs=15)
    done(S)
def slab(no, opens, lo, proj, key):
    S = sheet(no, "TOP SLAB, OUTLINE AND REINFORCEMENT", proj, scale="1:8", material=CONC, tol=CTOL, mass=f"{R[key]['slab']:,.0f} kg [{R[key]['slab']*2.2046:,.0f} lb]")
    tw = P.T if key == "NAT-500" else P.PT_T
    s = .47; o = P.WO/2; ms.STY["bar"] = 'stroke="#b00020" stroke-width="1.6"'
    for k, oy in ((0, 620), (1, 1760)):
        v = S.view(330, oy, s); v.rect(-tw, -o, lo, P.WO)
        if k:
            n = math.ceil((lo-51)/P.BAR_S); 
            for i in range(n+1):
                x = -tw+25.4+(lo-50.8)*i/n; seg = [(-o+25, o-25)]
                for ox, _, d, _ in opens:
                    if abs(x-ox) < d/2+25: h = math.sqrt(max(0, (d/2+25)**2-(x-ox)**2)); seg = [(-o+25, -h), (h, o-25)]
                for a, b in seg: v.line(x, a, x, b, "bar")
            m = math.ceil((P.WO-51)/P.BAR_S)
            for i in range(m+1):
                y = -o+25.4+(P.WO-50.8)*i/m; xs = [-tw+25]
                for ox, _, d, _ in sorted(opens):
                    if abs(y) < d/2+25: h = math.sqrt((d/2+25)**2-y*y); xs += [ox-h, ox+h]
                xs.append(lo-tw-25)
                for a, b in zip(xs[::2], xs[1::2]): v.line(a, y, b, y, "bar")
            for ox, _, d, _ in opens:
                if d > 300:
                    for q in (-1, 1):
                        for e in (45, 85): v.line(ox+q*(d/2+e), -533, ox+q*(d/2+e), 533, "bar"); v.line(ox-533, q*(d/2+e), min(ox+533, lo-tw-25), q*(d/2+e), "bar")
                    for ax_ in (-1, 1):
                        for ay in (-1, 1): r_ = (d/2+110)*.7071; v.line(ox+ax_*r_-143*ay, ay*r_+143*ax_, ox+ax_*r_+143*ay, ay*r_-143*ax_, 'bar')
        for ox, oy_, d, n_ in opens:
            v.circle(ox, 0, d/2, "vis", "#fff" if k else "none"); v.cmark(ox, 0, d/2); 
            if not k: v.text(ox, -d/2-70 if d > 300 else d/2+45, n_.split()[0], 17, bold=True); v.dia(ox, 0, d/2, 130, (ox-d/2-20, d/2+110), tol="THRU") if d > 300 else v.dia(ox, 0, d/2, 230, (ox-30, -330), tol="THRU")
        if not k:
            x0 = -tw
            for i, (ox, _, d, _) in enumerate(sorted(opens)): v.dim((-tw, -o), (ox, 0), -(50+42*i), d="h")
            v.dim((-tw, o), (lo-tw, o), 50, d="h"); v.dim((-tw, -o), (-tw, o), 60, d="v")
            for x in (-tw+.2*lo, -tw+.8*lo):
                for y in (-o+230, o-230): v.circle(x, y, 22, "thin", "#111")
            v.leader((-tw+.2*lo, o-230), (-tw+.2*lo+160, o-330), ["4x 2-TON LIFTING INSERTS"], 15)
    lab(S, 330, 80, "PLAN, OUTLINE"); lab(S, 330, 1290, "PLAN, BOTTOM STEEL", "S1 and S2 at 203 [8.0] each way, 25 [1.0] cover from the underside; two S3 bars each side of every 24 in opening")
    barsched(S, 2130, 200, bars_slab(lo, opens), "BAR SCHEDULE, ONE SLAB")
    v = S.view(2300, 850, 1.0); cut(v, [(0, 0), (500, 0), (500, P.TS), (0, P.TS)]); cut(v, [(0, -260), (95, -260), (95, 0), (0, 0)]); v.rect(20, -13, 25, 13, "vis", "#222"); v.rect(55, -13, 25, 13, "vis", "#222")
    v.line(30, 32, 480, 32, "bar"); [v.circle(60+q*203, 45, 6.4, "thin", "#b00020") for q in range(3)]
    v.dim((500, 0), (500, P.TS), -50, d="v"); v.leader((60, -6), (170, -120), ["TWO ROWS 1 x 1/2 in BUTYL SEALANT, ASTM C990", "LAP CORNERS 50 [2.0]"], 15); v.leader((250, 32), (250, -60), ["25.4 [1.0] CLEAR COVER"], 15); lab(S, 2300, 640, "DETAIL: SLAB SEAT ON WALL", "Scale 1:3.8")
    S.notes(2130, 1230, 1000, ["Design load: 24 in of soil plus 300 lb/ft² surface load. No vehicles.", "Openings are at least 508 [20.0] clear, as OAC 252:641-7-3(a) requires. 610 [24.0] used.", "Cast riser adapter rings into the 24 in and 6 in openings; seal risers with butyl and screws.", "Joint must pass the vacuum test on NAT-901 with the slab in place.", "Preliminary structural design. Needs a Professional Engineer's seal."], fs=16)
    done(S)
def pump_tank():
    S = sheet("PT-101", "PUMP TANK BODY AND REINFORCEMENT", PP, scale="1:9", material=CONC, tol=CTOL, mass=f"{R['PT-1300']['body']:,.0f} kg [{R['PT-1300']['body']*2.2046:,.0f} lb]")
    s = .42; ms.STY["bar"] = 'stroke="#b00020" stroke-width="2"'; T = P.PT_T
    v = S.view(420, 1000, s); tank_sec(v, PCOMP, T, [], walls_only=True); white(v, -T, 2, ZO-76, ZO+76)
    v.line(-T/2, -P.TF/2, -T/2, P.H-38, "bar"); v.line(P.LP+T/2, -P.TF/2, P.LP+T/2, P.H-38, "bar"); v.line(-T-P.LIP+38, -P.TF/2, P.LP+T+P.LIP-38, -P.TF/2, "bar")
    for z, t in ((P.PT_WL, f"INLET INVERT, {R['Vp']:.0f} GAL"), (P.PT_HALF, f"HALF FULL, {R['Vph']:.0f} GAL: ALARM + PUMP ON"), (P.PT_OFF, "PUMP OFF")): water(v, 150, P.LP-150, z); v.text(300, z+20, t, 16, "start")
    v.dim((-T, 0), (-T, P.PT_WL), 130, d="v", label=mmi(P.PT_WL)+" INLET INVERT"); v.dim((-T, 0), (-T, P.H), 200, d="v"); v.dim((P.LP+T, 0), (P.LP+T, P.PT_HALF), -60-64, d="v"); v.dim((P.LP+T, 0), (P.LP+T, P.PT_OFF), -40-64, d="v", label=mmi(P.PT_OFF)) if False else None
    v.dim((0, 60), (P.LP, 60), 1, d="h", ext=False, label=mmi(P.LP)+" AT FLOOR"); v.dim((-T-P.LIP, -P.TF), (P.LP+T+P.LIP, -P.TF), -60, d="h"); v.dim((-T, P.H), (P.LP+T, P.H), 50, d="h"); v.dim((P.LP+T, P.H), (P.LP+T+.001, P.H), 1, d="h", label="", ext=False) if False else None
    v.dim((P.LP-300, P.PT_HALF), (P.LP-300, P.PT_OFF), 0.1, d="v", ext=False, label=f"{R['use']:.0f} GAL USABLE")
    lab(S, 420, 190, "LONG SECTION")
    v = S.view(420, 1800, s); o = P.WO/2; v.rect(-T-P.LIP, -o-P.LIP, P.LPO+2*P.LIP, P.WO+2*P.LIP); v.rect(-T, -o, P.LPO, P.WO, "vis", "url(#hC)"); v.rect(0, -P.PT_W/2, P.LP, P.PT_W, "vis", "#fff")
    v.dim((-T, -o), (-T, o), 120, d="v"); v.dim((0, -P.PT_W/2), (0, P.PT_W/2), -60, d="v", label=mmi(P.PT_W)+" AT FLOOR"); v.leader((P.LP-20*IN, o-T/2), (P.LP-20*IN-500, o-420), ["DISCHARGE SLEEVE Ø76.2 [3.0]", "CENTRE "+mmi(62*IN)+" ABOVE FLOOR"], 15); v.dim((P.LP-20*IN, o), (P.LP, o), 40, d="h"); v.dim((P.LP, -o+T+300), (P.LP+T, -o+T+300), 30, d="h", label=mmi(T)); v.centre(-300, 0, P.LP+400, 0)
    lab(S, 420, 1310, "PLAN SECTION AT FLOOR")
    barsched(S, 1880, 230, bars_pt(), "BAR SCHEDULE, ONE TANK BODY")
    S.notes(1880, 620, 1100, [f"Oklahoma asks for 1,000 gal at 500 gpd (twice the flow) and a float that never lets the tank pass half full. This tank holds {R['use']:.0f} gal between pump-off and half full, so a full day of water waits for the 1 to 6 am spray window without an alarm.",
        "Walls are 5 in, one inch thicker than the treatment unit, because the 87 in side has no partition behind it. The outside width is the same, so one outer form jacket makes both tanks.", "Flotation safety when empty with water at grade: "+f"{R['PT-1300']['fs']:.2f}.", "Same mix, joint, boots, inserts and tests as NAT-101. Data plate on the MH-4 lid.", "Preliminary structural design. Needs a Professional Engineer's seal."], fs=16)
    done(S)
