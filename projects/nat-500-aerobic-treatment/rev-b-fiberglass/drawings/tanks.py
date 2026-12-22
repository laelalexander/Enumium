"""Rev B cover, arrangement, tank, dome, cone and laminate sheets."""
import base64
from kit import *
def cover(sheets):
    S = sheet("FG-000", "COVER, INDEX AND DESIGN BASIS", scale="NONE")
    S.text(80, 110, "NAT-500 AEROBIC TREATMENT SYSTEM, REV B", 54, bold=True)
    S.text(80, 158, "Three round fiberglass tanks with an offset cone clarifier. 500 gallons per day, moving-bed process, built-in nitrogen removal", 26)
    S.text(80, 196, "Designed to be tested to NSF/ANSI 40 and 245. NOT YET CERTIFIED: do not sell or install as a certified system.", 24, color="#b00020", bold=True)
    for f, x, w in (("section", 80, 1230), ("tanks", 1330, 730)):
        S.add(f'<image x="{x}" y="230" width="{w}" height="620" preserveAspectRatio="xMidYMid meet" href="data:image/jpeg;base64,{base64.b64encode((ROOT/f"drawings/img/{f}.jpg").read_bytes()).decode()}"/>')
    S.text(80, 885, "Left: section on the centreline, front half of the piping removed. Right: the three tanks on their anchor slabs before backfill.", 18)
    S.table(2130, 235, [("DRAWING", 170), ("TITLE", 1000)], sheets, "SHEET INDEX", 17, 31)
    g = lambda k: f"{R[k]:,.0f} gal"
    rows = [("Rated flow", "500 gpd [1,893 L/d]", "Covers a 6-bedroom house (464 gpd) by OAC 252:641-1-3(f)"), ("Trash tank", g("V1"), "Rule: at least one day of flow. Also removes nitrate from the recycle"),
     ("Aeration, around the cone", g("V2"), f"{R['media']:.2f} m³ [{R['media']*35.315:.0f} ft³] of moving carriers, {R['area']:.0f} m² of growth area"), ("Cone clarifier", g("Vc"), f"Overflow {R['so']:.0f} gpd/ft² average, {R['pk']:.0f} at the 3-hour peak; 60° cone, closed at the bottom"),
     ("Pump tank", g("V3"), f"{R['use']:.0f} gal between pump-off and half full, more than one day"), ("Air", "200 L/min at 2.9 psi, 200 W", "One linear air pump runs six discs and the recycle airlift"),
     ("Recycle", "3 x flow, 1.04 gpm", f"{R['tn']*100:.0f} % nitrogen removal predicted, 50 % needed"), ("One tank mold", "3 identical bodies", "78 in class body, 70 in deep. Only the holes and domes differ"),
     ("Tank wall / dome", f"{tw:.1f} / {td:.1f} mm [{tw/IN:.2f} / {td/IN:.2f}]", f"Buckling factor {R['fs_wall']:.1f} and {R['fs_dome']:.1f} with 24 in cover, water to grade, tank empty"),
     ("Weight to lift", f"{R['body']*2.2046:.0f} lb body, {R['domeB']*2.2046:.0f} lb dome", "A backhoe or skid steer sets it. Rev A concrete body was 16,014 lb"), ("Anchor slab", "100 x 97.5 x 6 in, one per tank", f"Flotation factor {R['fs']:.2f}. An empty tank WILL float without it")]
    S.table(80, 940, [("DESIGN BASIS", 330), ("VALUE", 430), ("WHY", 1080)], rows, "DESIGN BASIS", 17, 34)
    S.notes(80, 1400, 1840, ["A licensed Professional Engineer must review and seal this design. IAPMO Z1000 also asks for a signed engineering submittal.", "Oklahoma accepts fiberglass tanks only with IAPMO or CSA certification (OAC 252:641-7-2). That is a second certification, on top of NSF/ANSI 40.",
        "Laminate strength comes from ply data. Coupons from the first parts and a full-size vacuum test must confirm it.", "Rev B replaces rev A (concrete) as the final design. Rev A stays on file, marked not in final.", "Dimensions are mm [in]. Every number comes from one design file, so a change updates all sheets."], fs=18)
    S.add(f'<text x="80" y="1720" font-size="18">{ms.escape(ms.B.COVER_NOTE)}</text>'); S.save(OUT/"FG-000.svg")
def ga():
    S = sheet("FG-001", "GENERAL ARRANGEMENT, INSTALLED", scale="1:13"); s = .29; v = S.view(480, 1010, s); G = P.GRADE; D = -P.DROP3
    v.line(-1500, G, P.X3+1500, G); [v.line(q, G, q-40, G-45, "thin") for q in range(-1440, int(P.X3+1500), 170)]
    for x, z, k, c in ((P.X1, 0, (0,), (P.XT_IN,)), (P.X2, 0, (P.MH_A, P.MH_C), ()), (P.X3, D, (0,), (P.XT_IN,))):
        shell(v, x, z); dome(v, x, z, k, c)
        o = (0, P.SLAB_X-P.SLAB/2, P.SLAB/2) if x == P.X1 else (0, P.SLAB/2, P.SLAB_X-P.SLAB/2)
        a, b = (x-P.SLAB/2, x+o[1]) if x == P.X1 else (x-o[2], x+P.SLAB/2); v.hatch([(a, z-FB-P.SLAB_T), (b, z-FB-P.SLAB_T), (b, z-FB), (a, z-FB)], "hC")
        for m, d in [(m, P.NECK) for m in k]+[(m, 152) for m in c]:
            for q in (-1, 1): v.rect(x+m+(d/2+td+3 if q > 0 else -d/2-td-25), z+ZN-60, 22, G+P.RISER_UP-z-ZN+60, "vis", "#fff")
            v.rect(x+m-d/2-55, G+P.RISER_UP, d+110, 42, "vis", "#dcefe2")
            if d > 300: v.line(x+m-d/2, G-40, x+m+d/2, G-40, "hid")
    cone(v, P.X2)
    hp(v, -P.RR-250, P.XT_IN, ZI, OD4); vp(v, P.XT_IN, P.WL1-P.IN_DROP, P.HB, OD4); hp(v, P.XT_OUT, P.X2-P.RR+5*IN, ZT-4, OD4); vp(v, P.XT_OUT, P.WL1-P.OUT_DROP, P.HB, OD4); vp(v, P.X2-P.RR+5*IN, P.WL-9*IN, ZT+50, OD4)
    xf = P.X2+P.XFILT; xm = (P.X2+P.X3)/2; hp(v, xf, xm-203, ZO-3, OD4); vp(v, xf, P.WL-18*IN, P.CTOP-IN, OD4); hp(v, xm+203, P.X3-P.RR+8*IN, Z3+D+3, OD4); v.rect(xm-203, ZO-115, 406, 220, "vis", "#eee")
    for q in (-70, 70): v.rect(xm+q-45, ZO+105, 90, G+76-ZO-105, "vis", "#fff")
    c = P.X2+P.CX; vp(v, c, P.CZ0+45, P.REC_Z, OD2); hp(v, P.XT_IN+5*IN, c, P.REC_Z-14, OD2, "hid"); xs = c-P.CR-75; v.rect(xs-P.SCR_L, P.PORT_Z-150, P.SCR_L, 300, "vis", "url(#hB)"); v.rect(xs, P.PORT_Z-102, 75, 204, "vis", "#fff"); hp(v, c-P.CR-20, c-P.CR+215, P.PORT_Z, 202); v.rect(c-P.CR+114, P.PORT_Z-11*IN, 202, 11*IN+101, "vis", "#fff")
    for dx in (-28, -4, 19): v.rect(P.X2+dx*IN-17, P.DISC_Z-20, 34, P.AIR_Z-P.DISC_Z+20, "hid"); v.rect(P.X2+dx*IN-134, P.DISC_Z-32, 268, 12, "vis", "#444")
    v.rect(P.X3-47, D+20, 95, 660, "vis", "#ddd"); v.line(P.X3, D+680, P.X3, D+64*IN); v.line(P.X3, D+64*IN, P.X3+P.RR+300, D+64*IN)
    water(v, -600, 500, P.WL1); water(v, P.X2-900, P.X2-650, P.WL); water(v, P.X3+100, P.X3+700, D+P.PT_HALF, "HALF FULL"); water(v, P.X3+100, P.X3+700, D+P.PT_OFF, "PUMP OFF")
    zb = -FB-P.SLAB_T; v.dim((0, zb), (P.X2, zb), -60, d="h"); v.dim((P.X2, zb), (P.X3, zb), -60, d="h"); v.dim((-P.SLAB/2, zb), (P.X3+P.SLAB/2, zb+D), -100, d="h", label=mmi(P.X3+P.SLAB)+" OVERALL")
    v.dim((-P.SLAB/2, zb), (-P.SLAB/2, G), 60, d="v", label=mmi(G-zb)+" DIG"); v.dim((-P.RR-88, P.HB+P.RISE), (-P.RR-88, G), 90, d="v", label="COVER 305 [12.0]"); v.dim((P.X3+P.SLAB/2, D-FB), (P.X3+P.SLAB/2, D+ZN), -50, d="v")
    T = [(1, -1000, -720, P.XT_IN, P.WL1-200), (2, 350, -720, P.XT_OUT, P.WL1-350), (3, 1450, -720, P.X2-28*IN-60, P.DISC_Z-26), (4, 1950, -720, xs-90, P.PORT_Z-100), (5, 2500, -720, c-300, P.CSK-300), (6, 2850, -720, c, 500), (7, 3350, -720, xf, P.WL-300), (8, 4000, -720, xm, ZO-60), (9, 4900, -720, P.X3-600, D-FB-60), (10, 5500, -720, P.X3, 300), (11, 700, G+420, 0, G+100), (12, 3400, G+420, P.X2+P.MH_C, G+100), (13, 2000, G+420, P.X2+P.MH_A, G+100)]
    for n, a, b, e, f in T: v.tag(a, b, n, (e, f))
    lab(S, 90, 90, "SECTION ON THE CENTRELINE", "Airlift and beams at the side of the section are shown hidden or omitted")
    v = S.view(480, 1620, s*.86)
    for x, k, c_ in ((P.X1, (0,), 1), (P.X2, (P.MH_A, P.MH_C), 0), (P.X3, (0,), 1)):
        a = x-P.SLAB/2 if x == P.X1 else x-(P.SLAB_X-P.SLAB/2); v.rect(a, -P.SLAB/2, P.SLAB_X, P.SLAB); v.circle(x, 0, P.RR+tw+P.FLG); v.circle(x, 0, P.RB+tw, "hid"); v.cmark(x, 0, P.RR+tw+P.FLG)
        for m in k: v.circle(x+m, 0, P.NECK/2); v.circle(x+m, 0, P.NECK/2+38)
        if c_: v.circle(x+P.XT_IN, 0, 76); v.circle(x+P.XT_IN, 0, 90)
    v.circle(P.X2+P.CX, 0, P.CR, "hid"); v.rect(xm-203, -114, 406, 228, "vis", "#eee"); px, py = P.X2-4*IN, -(P.RR+24*IN); v.rect(px-350, py-300, 700, 600); v.rect(px-280, py-215, 560, 430, "vis", HAT); v.line(px, py+215, px, -27*IN); v.tag(px-900, py-100, 14, (px-200, py)); v.text(P.X1, -500, "TRASH", 17, bold=True); v.text(P.X2-20*IN, -500, "AERATION", 17, bold=True); v.text(P.X3, -500, "PUMP", 17, bold=True)
    v.dim((P.X3+P.SLAB/2, -P.SLAB/2), (P.X3+P.SLAB/2, P.SLAB/2), -60, d="v"); lab(S, 90, 1260, "PLAN", "Service pedestal can stand on either side, within 25 ft")
    rows = [(1, "FG-203", "Inlet tee"), (2, "FG-204", "Trash outlet tee, 18 in leg"), (3, "FG-208", "Air drop with 9 in disc, 6 off"), (4, "FG-205", "Carrier screen basket"), (5, "FG-120", "Cone clarifier, hung on two beams"), (6, "FG-210", "Airlift, sludge and nitrate recycle"), (7, "FG-207", "Outlet tee with 1/16 in filter"), (8, "B-07", "Tablet chlorinator (spray only)"), (9, "FG-301", "Anchor slab with 12 clips"), (10, "B-08", "Effluent pump, 1/2 hp"), (11, "B-04", "24 in riser, lid, safety screen"), (12, "B-04", "Manway over the cone and filter"), (13, "B-04", "Manway over the air drops"), (14, "FG-401", "Service pedestal, air pump + panel")]
    S.table(2560, 150, [("ITEM", 60), ("DRAWING", 120), ("DESCRIPTION", 520)], rows, "ITEMS", 16, 31)
    S.notes(2560, 680, 760, ["The three bodies come from one mold.", "Every tank sits on its own anchor slab. Slabs of the trash and aeration tanks stand 25 [1.0] apart.", "Pump tank floor is 76 [3.0] lower so flow falls through the chlorinator.", "Lids stand 76 [3.0] above grade. The rule asks 51 [2.0].", "Greatest cover over the dome is 610 [24.0]. No vehicles.", "Set level within 25 [1.0] (OAC 252:641-10-2(c))."], fs=16); done(S)
def process():
    S = sheet("FG-002", "PROCESS FLOW AND HYDRAULIC PROFILE", scale="NONE"); lab(S, 90, 100, "PROCESS FLOW")
    bl = [("HOUSE", "500 gpd rated", 90), ("TRASH TANK", f"{R['V1']:,.0f} gal · solids settle, nitrate removed", 520), ("AERATION", f"{R['V2']:,.0f} gal · carriers 25 % full, air on 24 h", 1030), ("CONE CLARIFIER", f"{R['Vc']:.0f} gal · closed cone, 1/16 in filter", 1540), ("CHLORINATOR", "Tablets, before the pump tank", 2050), ("PUMP TANK", f"{R['V3']:,.0f} gal · never over half full", 2560)]
    for i, (a, b, x) in enumerate(bl):
        S.add(f'<rect x="{x}" y="250" width="{330 if i else 250}" height="170" rx="8" fill="#f3f8fb" stroke="#111" stroke-width="2.5"/>'); S.text(x+16, 295, a, 24, bold=True)
        for j, l in enumerate(ms._wrap(b, 34)): S.text(x+16, 330+j*24, l, 17)
        if i: x0 = bl[i-1][2]+(330 if i > 1 else 250); S.add(f'<path d="M{x0},335 H{x-14}" stroke="#0d47a1" stroke-width="4"/><path d="M{x},335 l-18,-8 v16 z" fill="#0d47a1"/>'); S.text((x0+x)/2, 322, ["Q", "4Q", "4Q", "Q", "Q"][i-1], 19, "middle", True, "#0d47a1")
    S.add('<path d="M1700,420 V520 H640 V434" fill="none" stroke="#2e7d32" stroke-width="4"/><path d="M640,422 l-8,18 h16 z" fill="#2e7d32"/>'); S.text(1170, 508, "3Q RECYCLE BY ONE AIRLIFT: SETTLED SOLIDS + NITRATE, 1.04 GPM", 19, "middle", True, "#2e7d32")
    S.add('<path d="M1195,140 V236" stroke="#b00020" stroke-width="3"/><path d="M1195,250 l-7,-16 h14 z" fill="#b00020"/><path d="M1195,190 H1640 V236" fill="none" stroke="#b00020" stroke-width="3"/><path d="M1640,250 l-7,-16 h14 z" fill="#b00020"/>'); S.text(1210, 160, "AIR 190 L/min [6.7 cfm]", 18, color="#b00020"); S.text(1420, 183, "AIR 10 L/min TO AIRLIFT", 18, color="#b00020")
    S.add('<path d="M2890,335 h170" stroke="#0d47a1" stroke-width="4"/><path d="M3074,335 l-18,-8 v16 z" fill="#0d47a1"/>'); S.text(3085, 330, "SPRAY 1 TO 6 AM", 18, bold=True); S.text(3085, 354, "or drip field", 17)
    lab(S, 90, 620, "HYDRAULIC PROFILE", "Heights above the inside floor of the trash and aeration tanks. Vertical scale exaggerated.")
    pts = [("Inlet invert", P.INV_IN, 300), ("Trash level", P.WL1, 760), ("Aeration level", P.WL, 1220), ("Clarifier level", P.WL, 1680), ("Pump tank inlet", P.WL3-P.DROP3, 2140), ("Pump tank half full", P.PT_HALF-P.DROP3, 2600)]
    Y = lambda z: 1240-(z-24*IN)*.44; q = ""
    for n, z, x in pts: S.add(f'<path d="M{x-150},{Y(z)} h300" stroke="#0d47a1" stroke-width="5"/>'); S.text(x, Y(z)-40, n, 18, "middle", True); S.text(x, Y(z)-15, mmi(z), 17, "middle")
    for (a, z, x), (b, w, y) in zip(pts, pts[1:]): S.add(f'<path d="M{x+150},{Y(z)} L{y-150},{Y(w)}" stroke="#0d47a1" stroke-width="2" stroke-dasharray="8 6"/>')
    S.table(90, 1330, [("STREAM", 380), ("AVERAGE", 260), ("PEAK", 300), ("NOTE", 700)], [("Forward flow Q", "500 gpd", "8 x average, 3 h of the wash", "35 % of the day's flow from 6 to 9 am"), ("Recycle 3Q", "1.04 gpm", "Constant", "1 gal in 58 s at the trash tank"), ("Through the screen 4Q", "1.4 gpm", f"{R['vs']:.1f} mm/s", "Limit 15 mm/s so carriers do not stick"), ("Air pressure", f"{R['dp']:.2f} psi", "2.9 psi pump rating", "Low-air alarm at 1.2 psi")], "FLOWS", 17, 36)
    S.notes(90, 1600, 1640, ["The cone bottom is closed, so plastic carriers cannot get in and every bit of settled sludge leaves through the airlift.", "The trash tank size is fixed by the certification test. A smaller one cannot be sold later (OAC 252:641-10-2(b)(1))."], fs=17); done(S)
def body():
    S = sheet("FG-101", "TANK BODY OUTLINE, THREE PER SYSTEM", tol=LTOL, material=FRP, finish="INSIDE: SMOOTH MOLD FACE, RESIN RICH · OUTSIDE: WAXED TOPCOAT, UV PIGMENT", mass=lb(R["body"]), qty="3", scale="1:7"); s = .52; v = S.view(1000, 1230, s); shell(v); v.centre(0, -FB-60, 0, P.HB+80)
    v.dim((-P.RB, -FB), (P.RB, -FB), -110, d="h", label="Ø"+mmi(2*P.RB)+" INSIDE AT FLOOR"); v.dim((-P.RB-tw-P.LIP, -FB), (P.RB+tw+P.LIP, -FB), -60, d="h", label="Ø"+mmi(2*(P.RB+tw+P.LIP))+" ANCHOR LIP"); v.dim((-P.RR, P.HB), (P.RR, P.HB), 50, d="h", label="Ø"+mmi(2*P.RR)+" INSIDE AT RIM"); v.dim((-P.RR-tw-P.FLG, P.HB), (P.RR+tw+P.FLG, P.HB), 95, d="h", label="Ø"+mmi(2*(P.RR+tw+P.FLG))+" RIM FLANGE")
    xr = P.RB+tw+P.LIP+30; z0 = 0
    for k, z in enumerate(P.RIBS+[P.HB]): v.dim((xr, 0), (xr, z), -70-k*45, d="v")
    v.dim((-xr, -FB), (-xr, 0), 60, d="v"); v.leader((-P.R_AT(900)-tw, 1040), (-P.RR-250, 1240), [f"WALL {mmi(tw)} MIN", "LAMINATE W, FG-102"], 16); v.leader((-300, -FB/2), (-500, 330), [f"SANDWICH FLOOR {mmi(FB)}", "SKINS AND FOAM, FG-102"], 16); v.leader((-P.R_AT(P.RIBS[0])-tw-60, P.RIBS[0]), (-P.RR-250, 620), ["3 HAT RIBS OVER FOAM", "DETAIL ON FG-102"], 16); v.leader((-P.RB+18, 14), (-250, 700), ["INSIDE CORNER R25 [1.0] MIN,", "2 EXTRA CSM PLIES 150 [6] EACH WAY"], 16)
    lab(S, 90, 100, "SECTION ON THE CENTRELINE", f"Draft {math.degrees(math.atan((P.RR-P.RB)/P.HB)):.2f}° per side so the body lifts off the mold")
    v = S.view(2620, 560, .24); v.circle(0, 0, P.RR+tw+P.FLG); v.circle(0, 0, P.RR); v.circle(0, 0, BC, "phan"); v.cmark(0, 0, P.RR+200)
    for i in range(P.NBOLT): a = polar(BC, 360*(i+.5)/P.NBOLT); v.circle(*a, 14)
    a = polar(BC, 360*2.5/P.NBOLT); v.leader(a, (1150, 1000), [f"{P.NBOLT}x Ø14.3 [.56] THRU", "EQUALLY SPACED,", "HOLES STRADDLE THE CENTRELINES", "Ø"+mmi(2*BC)+" BOLT CIRCLE"], 16); lab(S, 2330, 170, "RIM FLANGE, FROM ABOVE")
    S.notes(2330, 1000, 1000, ["One body fits all three tanks. Cut the pipe holes with the jig on FT-201, to the table on FG-103.", "Seal every cut or drilled edge with two coats of waxed resin.", "Barcol hardness at least 35 before leaving the mold (ASTM D2583).", "No air bubbles over 6 [.25] in the inner barrier, no dry glass anywhere.", "Lay the lip and ribs within 48 h of the wall, or grind before bonding.", "Lift with a spreader and four slings under the rim flange. Never roll the tank over rock."], fs=17)
    S.table(2330, 1340, [("CHECK", 420), ("FACTOR", 160), ("LIMIT", 130)], [("Wall buckling, lowest bay", f"{R['fs_wall']:.1f}", "2.5"), ("Dome buckling", f"{R['fs_dome']:.1f}", "2.5"), ("Flotation with slab", f"{R['fs']:.2f}", "1.2")], "STRENGTH SUMMARY (PRELIMINARY)", 16, 32); done(S)
def laminate():
    S = sheet("FG-102", "LAMINATE SCHEDULE, RIB, RIM AND LIP DETAILS", tol=LTOL, material=FRP, finish="SEAL ALL CUT EDGES", scale="1:2 DETAILS")
    cyl = math.pi*(P.RB+P.RR)*P.HB/1e6; cap = 2*math.pi*P.RS*P.RISE/1e6; fl = math.pi*P.RB**2/1e6; cn = (2*math.pi*P.CR*(P.CTOP-P.CSK)+math.pi*(P.CR+P.CB)*(P.CR-P.CB)/math.cos(math.radians(60)))/1e6
    sch = [("W", "WALL, BODY", P.WALL, cyl), ("D", "DOME AND NECKS", P.DOME_L, cap), ("C", "CONE", P.CONE_L, cn), ("F", "FLOOR SKIN, EACH OF 2", P.SKIN, fl)]; x = 90
    nm = {P.VEIL: "C-GLASS VEIL", P.CSM: "1.5 oz CSM", P.WR: "24 oz WOVEN ROVING"}
    for c, t, L, a in sch:
        S.table(x, 150, [("PLY", 60), (f"{c}: {t}", 330), ("mm", 70)], [(i+1, nm[p], f"{p[1]:.1f}") for i, p in enumerate(L)]+[("", "TOTAL, MINIMUM", f"{sum(p[1] for p in L):.1f}"), ("", f"AREA {a:.1f} m² [{a*10.764:.0f} ft²]", "")], f"LAMINATE {c}", 16, 29); x += 500
    v = S.view(480, 1330, 3.0); w, k, h, t = P.RIB_W/2, P.RIB_CW/2, P.RIB_H, P.RIB_T
    v.rect(-150, -tw, 300, tw, "vis", HAT); v.poly([(-w+9, 0), (w-9, 0), (k-3, h), (-k+3, h)], "vis", True, "#fbf3d9"); v.poly([(-w-50, 0), (-w, 0), (-k+3, h), (k-3, h), (w, 0), (w+50, 0), (w+50, t), (w+4, t), (k, h+t), (-k, h+t), (-w-4, t), (-w-50, t)], "vis", True, HAT)
    v.dim((-w, -tw), (w, -tw), -40, d="h"); v.dim((-k, h+t), (k, h+t), 40, d="h"); v.dim((w+50, 0), (w+50, h), -50, d="v"); v.dim((-w-50, 0), (-w-50, t), 50, d="v"); v.leader((0, 30), (-60, 125), ["FOAM FORM, 2 lb/ft³,", "SHAPE ONLY"], 15); v.leader((w+20, t), (90, 125), ["RIB SKIN: 3 PAIRS CSM / WR + 1 CSM, 7.1 [.28]", "50 [2.0] OVERLAP ON THE WALL"], 15); lab(S, 90, 820, "DETAIL: HAT RIB, 3 PER BODY", "Scale 1:1.2. Wall below, soil side above")
    v = S.view(1560, 1300, 2.4); f = P.FLG
    v.poly([(0, -95), (-2, 0), (tw+f, 0), (tw+f, -P.FLG_T), (tw, -P.FLG_T), (tw, -95)], "vis", True, HAT); v.poly([(-2, 0), (tw+f, 0), (tw+f, P.FLG_T), (0, P.FLG_T), (-70, 74), (-76, 64)], "vis", True, "#dfeef0"); v.rect(tw+ov-7, -42, 14, 84, "vis", "#bbb"); v.rect(tw+ov-18, P.FLG_T, 36, 4, "vis", "#ccc"); v.rect(tw+ov-14, P.FLG_T+4, 28, 11, "vis", "#ccc"); v.rect(tw+ov-18, -P.FLG_T-4, 36, 4, "vis", "#ccc"); v.rect(tw+ov-14, -P.FLG_T-15, 28, 11, "vis", "#ccc")
    v.dim((tw, -P.FLG_T-20), (tw+f, -P.FLG_T-20), -60, d="h"); v.dim((tw+f, -P.FLG_T), (tw+f, 0), -40, d="v"); v.leader((20, 0), (-190, 50), ["2 ROWS BUTYL ROPE", "ASTM C990, 3/4 in"], 15); v.leader((tw+ov+14, P.FLG_T+10), (110, 80), ["1/2-13 316 SS BOLT, 2 WASHERS,", "NUT, 27 N·m [20 lbf·ft]"], 15); v.leader((2, 40), (-190, 110), ["DOME FG-111"], 15); v.leader((2, -70), (-170, -60), ["BODY"], 15); lab(S, 1190, 820, "DETAIL: RIM JOINT", "Scale 1:1.6")
    v = S.view(2560, 1260, 1.9); v.poly([(-200, -FB), (P.LIP+tw, -FB), (P.LIP+tw, -FB+P.LIP_T), (tw, -FB+P.LIP_T), (tw+2, 200), (2, 200), (0, 25), (-25, 0), (-200, 0)], "vis", True, HAT); v.rect(-200, -FB+ts, 175, P.FL_CORE, "vis", "#fbf3d9")
    v.dim((tw, -FB), (tw+P.LIP, -FB), -40, d="h"); v.dim((tw+P.LIP, -FB), (tw+P.LIP, -FB+P.LIP_T), -40, d="v"); v.dim((-200, -FB), (-200, 0), 40, d="v"); v.leader((-120, -FB/2), (-140, 140), ["PVC FOAM 6 lb/ft³ [100 kg/m³],", mmi(P.FL_CORE)+", STOPS 25 [1.0]", "FROM THE WALL"], 15); v.leader((tw+6, 40), (90, 130), ["LIP: 8 CSM / WR PAIRS. OVERLAY 75 [3.0],", "4 PAIRS,", "WALL TO LIP"], 15); lab(S, 2230, 820, "DETAIL: FLOOR EDGE AND ANCHOR LIP", "Scale 1:2. Solid laminate under the wall")
    g = lambda n, a: sum(1 for p in n if p is P.CSM)*a; bodyC, bodyW = g(P.WALL, cyl)+2*g(P.SKIN, fl), sum(1 for p in P.WALL if p is P.WR)*cyl+2*sum(1 for p in P.SKIN if p is P.WR)*fl
    S.notes(90, 1560, 1900, ["Ply 1 lies on the mold: it becomes the smooth inside face. Let the veil and first two CSM plies gel before the structural plies.", "Lap every ply 50 [2.0]. Stagger laps 150 [6] from ply to ply. Woven roving never touches woven roving.", "Thickness is a minimum. Check with an ultrasonic gauge on a 300 [12] grid and record it on FG-901.",
        f"Tank wall property targets, dry, short term: tensile {R['Uw']:.0f} MPa [{R['Uw']*.145:.0f} ksi], modulus {R['Ew']:.1f} GPa [{R['Ew']*.145:.2f} Msi]. Prove with ASTM D3039 and D790 coupons, five each, from the hole cut-outs.", "Resin choice is open: isophthalic is the base. Vinyl ester for the first three plies gives more margin against sewer acid. Ask the resin maker for a letter."], fs=17); done(S)
HO = {1: [("A", "House inlet", 180, ZI, 127, "4 in boot"), ("B", "To aeration", 0, ZT, 127, "4 in boot"), ("C", "Recycle in", None, P.REC_Z-15, 73, "2 in boot")], 2: [("A", "From trash tank", 180, ZT-6, 127, "4 in boot"), ("B", "To chlorinator", 0, ZO, 127, "4 in boot"), ("C", "Recycle out", None, P.REC_Z-9, 73, "2 in boot"), ("D", "Air line", None, P.AIR_Z, 41, "1 in boot")], 3: [("A", "From chlorinator", 180, Z3, 127, "4 in boot"), ("B", "Pump discharge", 0, 64*IN, 48, "1-1/4 in boot")]}
def drilling():
    S = sheet("FG-103", "HOLE PLAN FOR THE THREE BODIES", tol=LTOL, material="AS FG-101", finish="SEAL CUT EDGES, TWO COATS WAXED RESIN", scale="1:11", qty="1 OF EACH"); rows = []
    for n, x0 in ((1, 500), (2, 1500), (3, 2600)):
        v = S.view(x0, 620, .30); v.circle(0, 0, P.RR+tw+P.FLG, "thin"); v.circle(0, 0, P.RR); v.circle(0, 0, P.RR+tw); v.cmark(0, 0, P.RR+180)
        for t, u, a, z, d, b in HO[n]:
            r = P.R_AT(z)
            if a is None: a = math.degrees(math.asin(P.REC_Y/r)) if t == "C" and n == 1 else 180-math.degrees(math.asin(P.REC_Y/r)) if t == "C" else -90-math.degrees(math.asin(4*IN/r))
            q = polar(r, a); w = polar(r+330, a); v.line(*polar(r-60, a), *polar(r+70, a), "vis"); v.tag(w[0], w[1], t, q); arc = math.pi*2*(r+tw)*((a % 360)/360)
            rows.append((f"FG-101-{n}", t, u, f"{a % 360:.1f}°", mmi(round(arc)), mmi(round(z)), f"Ø{mmi(d)}", b))
        lab(S, x0-330, 130, f"FG-101-{n}: "+("TRASH", "AERATION", "PUMP")[n-1]+" TANK", "From above. Flow left to right")
    S.table(330, 1080, [("BODY", 130), ("HOLE", 80), ("USE", 260), ("ANGLE", 110), ("ARC FROM 0°, OUTSIDE", 260), ("HEIGHT OF CENTRE", 230), ("HOLE", 180), ("SEAL", 200)], rows, "HOLE TABLE", 17, 36)
    S.notes(1880, 1080, 1100, ["0° is downstream. Angles run counterclockwise, seen from above. Mark 0° between two rim bolt holes.", "Height is from the inside floor to the hole centre. Measure on the slope of the wall is under 0.2 % longer: ignore it.", "Holes C and D enter at an angle. The jig on FT-201 keeps them round to the pipe, not to the wall.", "Boots: EPDM pipe seal with stainless clamp. Take the hole size from the boot maker's sheet before cutting; sizes here suit common 4, 2, 1-1/4 and 1 in seals.", "Keep every hole at least 100 [4.0] from a rib or flange edge, except A and B near the rim, which get two extra CSM plies 100 [4] all round.", "Keep the cut-outs: they are the test coupons."], fs=16); done(S)
def domes():
    S = sheet("FG-111", "DOMES: FG-111 ONE MANWAY, FG-112 TWO MANWAYS", tol=LTOL, material=FRP, finish="INSIDE: SMOOTH · OUTSIDE: WAXED TOPCOAT", mass=f"{R['domeA']:.0f} / {R['domeB']:.0f} kg [{R['domeA']*2.2046:.0f} / {R['domeB']*2.2046:.0f} lb]", qty="111: 2 · 112: 1", scale="1:8", )
    for x0, k, c, t in ((830, (0,), (P.XT_IN,), "FG-111, TRASH AND PUMP TANKS"), (2420, (P.MH_A, P.MH_C), (), "FG-112, AERATION TANK")):
        v = S.view(x0, 1768, .46); dome(v, 0, 0, k, c); v.centre(0, P.HB-60, 0, ZN+80); z = P.HB
        v.dim((-P.RR-tw-P.FLG, z), (P.RR+tw+P.FLG, z), -90, d="h", label="Ø"+mmi(2*(P.RR+tw+P.FLG)))
        for m in k: v.dim((m-P.NECK/2, ZN), (m+P.NECK/2, ZN), 45, d="h", label="Ø"+mmi(P.NECK))
        for m in c: v.dim((m-76, ZN), (m+76, ZN), 45, d="h", label="Ø"+mmi(152.4)); v.dim((m, z), (0, z), -45, d="h")
        for m in k:
            if m: v.dim((min(m, 0), z), (max(m, 0), z), -45, d="h")
        v.dim((P.RR+tw+P.FLG, z), (P.RR+tw+P.FLG, ZC), -50, d="v", label=mmi(P.RISE)+" RISE INSIDE"); v.dim((P.RR+tw+P.FLG, z), (P.RR+tw+P.FLG, ZN), -100, d="v")
        q = 27*IN if len(k) == 1 else 32*IN; v.leader((q, P.DOME(q)+td), (q+80, ZN+230), [f"LAMINATE D, {mmi(td)} MIN", f"INSIDE SPHERE R{mmi(P.RS)}"], 16); lab(S, x0-600, 560, t+", SECTION")
        v = S.view(x0-(180 if len(k) == 1 else 0), 1590, .2); v.circle(0, 0, P.RR+tw+P.FLG); v.circle(0, 0, P.RR, "thin"); v.cmark(0, 0, P.RR+150); [v.circle(m, 0, P.NECK/2) for m in k]; [v.circle(m, 0, 76) for m in c]
        for i in range(P.NBOLT): v.circle(*polar(BC, 360*(i+.5)/P.NBOLT), 9)
    S.notes(90, 130, 1500, ["Both domes come from one mold. The neck plugs bolt to the mold face where needed (FT-111).", f"Drill {P.NBOLT}x Ø14.3 [.56] in the flange through the body flange as a pair, or with the FT-201 ring. Holes straddle the centrelines.", "Neck to dome: 4 extra CSM / WR pairs, 150 [6.0] up the neck and out on the dome. Inside corner R12 [.5].", "Risers slip over the necks and seal with butyl rope and six 316 stainless screws.", "On FG-112 the service-bay neck sits over the air drops, and the second neck sits over the cone and filter."], fs=16)
    S.notes(1700, 130, 1000, ["Dome holds 24 in of wet soil plus 300 lb/ft² with a buckling factor of "+f"{R['fs_dome']:.1f}.", "IAPMO Z1000 asks for 500 lb/ft² on top. This dome is designed for that load in total.", "Mold the maker, capacity, date, maximum cover and maximum load into the flange or fix plate FG-801 on the lid."], fs=16); done(S)
def cone_s():
    S = sheet("FG-120", "CONE CLARIFIER", tol=LTOL, material=FRP, finish="INSIDE: SMOOTH, POLISHED MOLD FACE SO SLUDGE SLIDES", mass=lb(R["cone"]), scale="1:6"); v = S.view(900, 1320, .62); c = 0
    v.S.add(""); cone(v, -P.CX); v.centre(0, 60, 0, P.CTOP+80); xs = -P.CR-75; v.rect(xs, P.PORT_Z-110, 75, 8, "vis", HAT); v.rect(xs, P.PORT_Z+102, 75, 8, "vis", HAT); v.rect(xs, P.PORT_Z-170, 10, 68, "vis", HAT); v.rect(xs, P.PORT_Z+102, 10, 68, "vis", HAT)
    v.rect(-P.CR-tc-2, P.PORT_Z-101.6, tc+4, 203.2, "vis", "#fff"); v.rect(P.CR-2, ZO-63.5, tc+4, 127, "vis", "#fff")
    v.dim((-P.CB, P.CZ0), (P.CB, P.CZ0), -60, d="h", label="Ø"+mmi(2*P.CB)); v.dim((-P.CR, P.CTOP), (P.CR, P.CTOP), 50, d="h", label="Ø"+mmi(2*P.CR)+" INSIDE"); X = P.CR+3.2*IN
    for k, (a, l) in enumerate(((P.CSK, None), (ZO, "FILTER OUTLET "), (P.CTOP, None))): v.dim((P.CR+60, P.CZ0), (P.CR+60, a), -60-50*k, d="v", label=(l or "")+mmi(a-P.CZ0))
    v.dim((xs, P.CZ0), (xs, P.PORT_Z), 70, d="v"); v.dim((xs, P.PORT_Z), (-P.CR, P.PORT_Z), -120, d="h"); v.angle((P.CB, P.CZ0), 200, 0, 60, "60°"); v.leader((-P.CR-tc/2, 1200+260), (-P.CR-300, P.CTOP+160), [f"LAMINATE C, {mmi(tc)} MIN"], 16); v.leader((xs+5, P.PORT_Z-150), (-P.CR-300, 700), ["FLANGE Ø340 [13.4], 8x Ø11 [.43]", "ON Ø318 [12.5] FOR SCREEN FG-205"], 16); v.leader((-200, 420), (-P.CR-300, 330), ["BOTTOM CLOSED AND WATERTIGHT"], 16); lab(S, 90, 100, "SECTION ON THE FLOW LINE", "Heights are from the inside bottom of the cone")
    v = S.view(2330, 700, .5); r = P.CR+3.2*IN; lim = P.R_AT(P.CTOP)-6
    pts = [polar(r, a) for a in range(0, 361, 3)]; pts = [(x, y) if math.hypot(x+P.CX, y) <= lim else (lambda t: (x*t, y*t))(next(t/200 for t in range(200, 0, -1) if math.hypot(x*t/200+P.CX, y*t/200) <= lim)) for x, y in pts]
    v.poly(pts); v.circle(0, 0, P.CR); v.circle(0, 0, P.CB, "hid"); v.cmark(0, 0, r); v.rect(xs, -110, 75, 220, "vis", "#fff"); v.rect(xs, -170, 10, 340, "vis", "#fff")
    for s in (-1, 1):
        for x in (-250, 0, 250): v.circle(x, s*(P.BEAM_Y+14), 7)
    v.leader((250, P.BEAM_Y+14), (520, 860), ["6x Ø14 [.55] FOR 1/2 in 316 BOLTS", "INTO THE BEAMS, FG-121"], 16); v.dim((-250, P.BEAM_Y+14), (0, P.BEAM_Y+14), 90, d="h"); v.dim((-r-10, -P.BEAM_Y-14), (-r-10, P.BEAM_Y+14), 80, d="v"); v.leader((lim-P.CX, 60), (720, -420), ["RIM TRIMMED TO CLEAR", "THE TANK WALL BY 6 [.25]"], 16); lab(S, 1900, 150, "FROM ABOVE")
    S.table(2100, 1220, [("HOLE", 300), ("SIZE", 230), ("CENTRE ABOVE BOTTOM", 290), ("SIDE", 280)], [("Inlet nozzle", "Ø"+mmi(P.PORT_D), mmi(round(P.PORT_Z-P.CZ0)), "Upstream"), ("Filter outlet", "Ø"+mmi(127), mmi(round(ZO-P.CZ0)), "Downstream"), ("Recycle line", "Ø"+mmi(76.2), mmi(round(P.REC_Z-P.CZ0)), "Upstream, 356 [14.0] left")], "HOLES", 16, 32)
    S.notes(2100, 1440, 1100, ["Water test the cone full for one hour before it goes into the tank. No drips.", "Pump out the trash tank only. If the aeration tank must be drained, pump the cone and tank down together."], fs=16); done(S)
def beams():
    S = sheet("FG-121", "CONE SUPPORT: BEAMS AND WALL BRACKETS", tol=FTOL, material="BEAM: PULTRUDED FRP CHANNEL 4 x 1-1/8 x 1/4, VINYL ESTER · BRACKET: 10 [3/8] FRP", finish="SEAL CUT ENDS", qty="2 BEAMS, 4 BRACKETS", scale="1:7"); v = S.view(800, 900, .5); z = 0; h, bf, tb = P.BEAM; H = math.sqrt(P.R_AT(62*IN)**2-(P.BEAM_Y+bf)**2)-6; r = P.R_AT(64*IN)
    v.circle(0, 0, r); v.circle(0, 0, r+tw); v.circle(P.CX, 0, P.CR, "hid"); v.cmark(0, 0, r+140)
    for s in (-1, 1):
        y = P.BEAM_Y if s > 0 else -P.BEAM_Y-bf; v.rect(-H, y, 2*H, bf, "vis", "#eee")
        for q in (-1, 1): v.rect(q*(H-5)-85+q*0, y-20, 170, bf+50, "hid")
        for x in (-250, 0, 250): v.circle(P.CX+x, s*(P.BEAM_Y+14), 7)
    for x, y in P.DISC: v.circle(x*IN, y*IN, P.DISC_D/2, "phan")
    v.dim((-H, P.BEAM_Y+bf), (H, P.BEAM_Y+bf), 170, d="h"); v.dim((-r, -P.BEAM_Y), (-r, P.BEAM_Y), 90, d="v", label=mmi(2*P.BEAM_Y)+" CLEAR"); v.dim((0, 0), (P.CX, 0), -390, d="h"); v.leader((-28*IN, 11*IN), (-500, 1230), ["AIR DROPS PASS OUTSIDE", "OR BETWEEN THE BEAMS"], 16); lab(S, 200, 130, "PLAN IN THE AERATION TANK")
    v = S.view(1900, 900, 1.6); v.poly([(0, -330), (6, 200), (6+tw, 200), (tw, -330)], "vis", True, HAT); v.rect(-170, 0, 172, 10, "vis", HAT); v.poly([(-150, 0), (3, 0), (2, -190)], "vis", False); v.rect(-300, 10, 285, h, "vis", "#eee"); v.line(-300, 10+tb, -15, 10+tb, "thin"); v.line(-300, 10+h-tb, -15, 10+h-tb, "thin"); v.rect(-330, 10+h, 315, 10, "vis", HAT); v.rect(-107, -14, 13, 58, "vis", "#bbb")
    v.dim((-170, 0), (2, 0), -330, d="h"); v.dim((-300, 10), (-300, 10+h), 50, d="v"); v.dim((3, -190), (3, 0), -60, d="v"); v.leader((-60, 5), (90, 60), ["SHELF 10 [3/8] FRP, GUSSET EACH SIDE", "4 CSM / WR PAIRS, 100 [4] OVERLAY ALL ROUND"], 16); v.leader((-100, 40), (90, 150), ["1/2 in 316 BOLT, ONE PER BRACKET"], 16); v.leader((-200, 10+h+6), (-150, 230), ["CONE RIM"], 16); v.leader((-150, 60), (90, -120), [f"SHELF TOP AT {mmi(P.CTOP-P.FLG_T*.8-h)}", "ABOVE THE TANK FLOOR"], 16); lab(S, 1500, 330, "BRACKET, SIDE VIEW", "Scale 1:2.3")
    S.notes(1500, 1480, 760, ["Fit brackets with a laser level: all four within 3 [.12].", "Bond after the wall reaches Barcol 35. Grind first.", "Beams stay above the water line."], fs=16); S.table(2500, 1480, [("CHECK", 420), ("RESULT", 260)], [("Load, cone full, tank drained", f"{R['Vc']*8.34:,.0f} lb of water"), ("Beam strength factor", f"{R['beam_fs']:.1f}, limit 3")], "STRENGTH", 16, 32); done(S)
