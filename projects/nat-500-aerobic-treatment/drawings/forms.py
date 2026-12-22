"""Steel casting forms: one jacket, one deck, four cores make both tanks."""
from kit import *
CD = P.H; DECK = 9.5
CZ = next(p["cz"] for p in json.loads((ROOT/"cad/out/parts.json").read_text()) if p["no"] == "NAT-101")
CORES = [("T-101-1", "Trash / anoxic", P.L1, P.W), ("T-101-2", "Aeration", P.L2, P.W), ("T-101-3", "Clarifier", P.L3, P.W), ("T-101-4", "Pump tank PT-1300", P.LP, P.PT_W)]
SKIN = 6.35
def kg_core(l, w): return ((2*(l+w)*CD + l*w)*SKIN*7.85e-6) + 6*2*(l+w)/1000*8.04 + 6*(w/1000)*5.4
FP = "Casting forms for NAT-500 and PT-1300"
def chan(v, x, y0, y1, d=127): v.rect(x, y0, d, y1-y0, "vis", "#e8eaed")
def assembly():
    S = sheet("T-001", "CASTING FORM ASSEMBLY, NAT-500 SET-UP, CAST UPSIDE DOWN", FP, scale="1:9", material="A36 PLATE 6.4 [1/4], CHANNELS A36", finish="GROUND SMOOTH INSIDE, FORM OIL", tol="FORM: LENGTHS ±3 [±.12] · SQUARE WITHIN 3 [.12] ON DIAGONALS")
    s = .42; v = S.view(420, 1060, s); d = P.DRAFT; T = P.T; zf = P.H + P.TF
    v.rect(-T-350, -DECK, P.LO+700, DECK, "vis", "#bbb"); 
    for x in range(int(-T-300), int(P.LI+T+300), 610): v.rect(x, -DECK-152, 60, 152, "vis", "#e8eaed")
    for a, l in NCOMP: v.poly([(a-d, 0), (a+l+d, 0), (a+l, P.H), (a, P.H)], "vis", True, "#dfe7f2"); [v.line(a, P.H*k/6+100, a+l, P.H*k/6+100, "hid") for k in range(6)]
    # concrete
    cut(v, box(-T-P.LIP, P.LI+T+P.LIP, P.H, zf)); cut(v, [(-T, 0), (-d, 0), (0, P.H), (-T, P.H)]); cut(v, [(P.LI+d, 0), (P.LI+T, 0), (P.LI+T, P.H), (P.LI, P.H)])
    for a, b in ((P.L1, P.X2), (P.X2+P.L2, P.X3)): cut(v, [(a+d, 0), (b-d, 0), (b, P.H), (a, P.H)])
    for sgn, x in ((-1, -T), (1, P.LI+T)):
        v.rect(x if sgn > 0 else x-SKIN, 0, SKIN, P.H, "vis", "#667"); chan(v, x+SKIN if sgn > 0 else x-SKIN-127, 0, P.H-SKIN); v.rect(x if sgn > 0 else x-P.LIP, P.H-SKIN, P.LIP, SKIN, "vis", "#667"); v.rect(x+P.LIP if sgn > 0 else x-P.LIP-SKIN, P.H-SKIN, SKIN, P.TF+SKIN, "vis", "#667")
    v.dim((-T, 0), (P.LI+T, 0), -110, d="h", label=mmi(P.LO)+" INSIDE JACKET"); v.dim((-T-P.LIP, zf), (P.LI+T+P.LIP, zf), 50, d="h"); v.dim((-T-P.LIP, 0), (-T-P.LIP, P.H), 90, d="v"); v.dim((P.LI+T+P.LIP, P.H), (P.LI+T+P.LIP, zf), -60, d="v")
    for n, x, tx, tz in ((1, 500, 500, 700), (2, 1900, 1900, 700), (3, 2850, 2850, 700)): v.tag(x, 1100, n, (tx, tz))
    v.tag(-420, 2260, 4, (-T-70, 1500)); v.tag(P.LI+520, 700, 4, (P.LI+T+70, 700)); v.tag(P.LI+520, -330, 5, (P.LI+320, -5)); v.tag(1500, 2260, 6, (1400, zf-30)); lab(S, 420, 60, "SECTION A-A, IN CASTING POSITION", "The tank floor is at the top. Walls and floor are poured in one go, then the tank is turned over")
    v = S.view(420, 1745, s*.87); o = P.WO/2; v.rect(-T-350, -o-350, P.LO+700, P.WO+700, "vis", "#f0f1f3"); v.rect(-T, -o, P.LO, P.WO, "vis", "url(#hC)")
    for i, (a, l) in enumerate(NCOMP): v.rect(a-d, -P.W/2-d, l+2*d, P.W+2*d, "vis", "#dfe7f2"); v.text(a+l/2, 0, f"CORE {i+1}", 20, bold=True)
    xs = -T+P.LPO; [v.rect(-T+k*305, q*(o+6)-(127 if q < 0 else 0), 50, 127, "thin", "#e8eaed") for k in range(12) for q in (-1, 1)]; [v.rect((P.LI+T+6) if q > 0 else (-T-133), -o+80+k*305, 127, 50, "thin", "#e8eaed") for k in range(6) for q in (-1, 1)]
    v.line(xs, o-10, xs, o+240, "cut"); v.dim((-T, o+127), (xs, o+127), 50, d="h", label="PANEL A "+mmi(P.LPO)); v.dim((xs, o+127), (P.LI+T, o+127), 50, d="h", label="PANEL B "+mmi(P.LO-P.LPO)); lab(S, 1960, 1290, "PLAN ON THE DECK", "Leave out panel B and cores 1 to 3, bolt core 4: the same form casts PT-1300")
    rows = [(1, "T-101-1", "Core, trash / anoxic", 1), (2, "T-101-2", "Core, aeration", 1), (3, "T-101-3", "Core, clarifier", 1), (4, "T-102", "Jacket: 2 side A, 2 side B, 2 end panels", "1 set"), (5, "T-102", "Deck 9.5 [3/8] on W6x9 beams at 610 [24]", 1), (6, "-", "Rebar cage per NAT-102, chaired off the cores", 1), ("-", "T-101-4", "Core, pump tank (not shown)", 1)]
    S.table(2220, 160, [("ITEM", 60), ("DRAWING", 120), ("PART", 520), ("QTY", 80)], rows, "FORM PARTS", 15, 29)
    p = 23.5*(P.H+P.TF)/1000*1.03
    S.notes(2220, 440, 1160, [f"Fresh concrete pushes up to {p:.0f} kPa [{p*20.885:.0f} lb/ft²] at the deck. Skin deflects 0.7 [.03] between ribs at 305 [12]. Rib and skin stress are on T-102.",
        "Pour at one steady lift all round, no more than 610 [24] of height difference between walls. Vibrate each lift.", "Block-outs: magnetic steel rings on the cores for the boots, port, sleeves and vents. Check every one against NAT-101 before the pour.",
        "Strip at 3,000 psi: undo jacket, lift it off, then lift the tank straight up off the cores. Open the air valve on each core top to break the suction.",
        f"Turn over on two 8-ton swivel lift points cast in the long sides at the centre of mass, {mmi(CZ)} above the inside floor, on the tank mid-length mark. Total lift 16,000 lb plus slings.",
        "Upright handling: four 4-ton inserts in the wall rim, 610 [24] from each corner. Rigging needs a qualified lift plan.", "Core draft is only 6.35 [.25]. If a trial tank sticks, open the draft to 12.7 [.50] and thicken the rim to suit before making more forms."], fs=16)
    done(S)
def cores():
    S = sheet("T-101", "FORM CORES 1 TO 4", FP, scale="1:9", material="SKIN A36 6.4 [1/4] · RINGS C4x5.4 · STRUTS 2 in SCH 40 PIPE", finish="GRIND OUTSIDE WELDS FLUSH, OIL", tol="FORM: LENGTHS ±3 [±.12] · DIAGONALS WITHIN 3 [.12]", mass="SEE TABLE", qty="1 EACH")
    l, w = P.L1, P.W; d = P.DRAFT; s = .5; v = S.view(260, 1130, s)
    v.poly([(-d, 0), (l+d, 0), (l, CD), (0, CD)])
    zs = [60+k*305 for k in range(6)]
    for z in zs: v.rect(8, z, l-16, 40, "hid")
    v.rect(-60, 0, 60, 12, "vis", "#ccc"); v.rect(l, 0, 60, 12, "vis", "#ccc"); v.circle(l/2, CD-60, 20, "hid")
    v.dim((0, CD), (l, CD), 50, d="h", label="L AT TOP"); v.dim((-d, 0), (l+d, 0), -50, d="h", label="L + 12.7 [.50] AT DECK"); v.dim((0, 0), (0, CD), 90, d="v"); v.dim((l, zs[1]), (l, zs[2]), -50, d="v", label="305 [12.0] TYP"); v.weld((l*.7, 40), (l+330, 330), "fillet", "5", length="50-150", tail="RINGS, INSIDE"); v.weld((l, CD-4), (l+240, CD-180), "sq", "6", contour="flush", tail="SEAMS, GRIND"); lab(S, 200, 120, "SIDE, CORE 1 SHOWN")
    v = S.view(1330, 1130, s); v.poly([(-d, 0), (w+d, 0), (w, CD), (0, CD)])
    for z in zs: v.rect(8, z, w-16, 40, "hid"); v.rect(w/2-30, z, 60, 40, "vis", "#ddd")
    v.dim((0, CD), (w, CD), 50, d="h", label="W AT TOP"); v.dim((-d, 0), (w+d, 0), -50, d="h", label="W + 12.7 [.50] AT DECK"); v.leader((w/2, zs[3]+20), (w/2+150, zs[3]+170), ["STRUT ALONG L AT MID-WIDTH,", "ONE AT EVERY RING"], 15); lab(S, 1290, 120, "END")
    rows = []
    for no, use, L, W in CORES:
        rows.append((no, use, mmi(L), mmi(W), mmi(L+2*d), mmi(W+2*d), f"{kg_core(L, W):.0f} kg [{kg_core(L, W)*2.2046:.0f} lb]"))
        for nm, b in (("side", L), ("end", W)): ms.dxf_profile(str(DXF/f"{no}_{nm}"), [(-d, 0), (b+d, 0), (b, CD), (0, CD)], text=f"{no} {nm.upper()} A36 6.4 QTY 2")
        ms.dxf_profile(str(DXF/f"{no}_top"), [(0, 0), (L, 0), (L, W), (0, W)], [(L/2, W/2, 14)], text=f"{no} TOP A36 6.4 QTY 1")
    S.table(260, 1400, [("CORE", 110), ("MAKES", 230), ("L", 170), ("W", 170), ("L AT DECK", 180), ("W AT DECK", 180), ("MASS, ESTIMATED", 230)], rows, "CORE SIZES (OUTSIDE OF SKIN)", 16, 32)
    S.notes(260, 1650, 1270, ["Cut files in dxf/: side (2), end (2) and top (1) for each core. Add 25 x 25 [1 x 1] chamfer strip in the four vertical corners.", f"Struts at every ring: one along L at mid-width, and one across W at mid-length (two at third points on core 4). No ring spans more than 762 [30], so ring bending stays near {45*.305*.762**2/8*1e6/31600:.0f} MPa.", "Fit a 1 in ball valve and hose tail in the Ø28 top hole: shop air breaks the suction when stripping.", "Bolt to the deck with 5/8 in studs through 60 [2.36] flange tabs, 4 per side."], fs=16)
    v = S.view(2450, 1130, s); v.rect(0, 0, l, w); 
    v.rect(8, 8, l-16, w-16, "hid"); v.rect(100, 100, l-200, w-200, "hid"); v.rect(100, w/2-30, l-200, 60, "vis", "#ddd"); v.rect(l/2-30, 100, 60, w-200, "vis", "#ddd"); v.circle(l/2, w/2, 14, "vis", "#fff"); v.leader((l/2, w/2+14), (l/2+110, w/2+230), ["Ø28 [1.10] AIR VALVE"], 15); v.dim((0, 0), (l, 0), -50, d="h", label="L"); v.dim((0, 0), (0, w), 50, d="v", label="W"); lab(S, 2400, 220, "PLAN, INSIDE THE CORE", "Corners mitred and welded")
    done(S)
def jacket():
    S = sheet("T-102", "FORM JACKET PANELS AND DECK", FP, scale="1:10", material="SKIN A36 6.4 [1/4] · RIBS C5x6.7 · DECK A36 9.5 [3/8] ON W6x9", finish="INSIDE FACE FREE OF SPATTER, OIL", tol="FORM: LENGTHS ±3 [±.12] · DIAGONALS WITHIN 3 [.12]", qty="1 SET")
    s = .36; y0 = 900; B = P.LO-P.LPO
    def panel(ox, L, nm, qty, sub):
        v = S.view(ox, y0, s); v.rect(0, 0, L, P.H); v.rect(-0, P.H, L, P.TF, "vis", "#eef"); n = max(2, round(L/305)); 
        for k in range(n+1): x = min(L-50, max(0, k*L/n-25)); v.rect(x, 0, 50, P.H-6, "vis", "#e8eaed")
        for z in (150, 600, 1100, 1600): v.circle(25, z, 9, "vis", "#fff"); v.circle(L-25, z, 9, "vis", "#fff")
        v.dim((0, 0), (L, 0), -46, d="h"); v.dim((0, P.H), (L/n, P.H), 60, d="h", label=mmi(L/n, 0)+" RIB PITCH") if L > 800 else None
        lab(S, ox, 110, nm, f"{qty} OFF · {sub}"); ms.dxf_profile(str(DXF/f"T-102_{nm.split()[1].lower() if 'SIDE' in nm else 'end'}"), [(0, 0), (L, 0), (L, P.H), (0, P.H)], text=f"T-102 {nm} A36 6.4 QTY {qty}")
        return v
    v = panel(200, P.LPO, "PANEL A SIDE", 2, "used on both tanks"); v.dim((0, 0), (0, P.H), 60, d="v"); v.dim((0, P.H), (0, P.H+P.TF), 60, d="v", label="101.6 [4.0]"); v.weld((P.LPO*.5, 700), (P.LPO*.5+140, 1000), "fillet", "5", other="fillet", length="75-150", tail="RIB TO SKIN")
    panel(1330, B, "PANEL B SIDE", 2, "NAT-500 only"); v = panel(1920, P.WO, "END PANEL", 2, "both tanks"); v.leader((P.WO-25, 1100), (P.WO-560, -260), ["8x Ø18 [.71] FOR 5/8-11 BOLTS", "4 EACH VERTICAL EDGE,", "EPDM STRIP IN THE JOINT"], 15)
    # toe section
    v = S.view(420, 1720, 1.05); v.rect(0, -300, SKIN, 300, "vis", "#667"); v.rect(SKIN, -300, 127, 285, "vis", "#e8eaed"); v.rect(0, -SKIN, P.LIP+SKIN, SKIN, "vis", "#667"); v.rect(P.LIP, 0, SKIN, P.TF, "vis", "#667"); v.poly([(SKIN+127, -20), (P.LIP, -SKIN), (SKIN+127, -SKIN)], "vis", True, "#ccc"); cut(v, [(-150, -300), (0, -300), (0, 0), (P.LIP, 0), (P.LIP, P.TF), (-150, P.TF)])
    v.dim((0, P.TF), (P.LIP, P.TF), 40, d="h"); v.dim((P.LIP+SKIN, 0), (P.LIP+SKIN, P.TF), -40, d="v"); v.leader((60, -SKIN), (260, -110), ["TOE SHELF 6.4 [1/4], GUSSET AT EVERY RIB", "BOLTED ON, COMES OFF WITH THE PANEL"], 15); lab(S, 240, 1450, "SECTION: TOE SHELF AT THE TOP OF THE JACKET", "The shelf forms the 6 in anti-flotation toe")
    v = S.view(1120, 1930, .27); L, W = P.LO+700, P.WO+700; v.rect(0, 0, L, W)
    for k in range(7): v.rect(60+k*(L-160)/6, 0, 40, W, "hid")
    v.dim((0, 0), (L, 0), -40, d="h", label=mmi(L, 0)); v.dim((0, 0), (0, W), 44, d="v", label=mmi(W, 0)); lab(S, 1120, 1190, "DECK, PLAN", "W6x9 beams under at 610 [24]. Drill studs through the core tabs at first assembly")
    p = 23.5*(P.H+P.TF)/1000*1.03; w_ = p*.305; M = .0641*w_*(P.H/1000)**2; sig = M*1e6/49160
    S.table(2640, 160, [("FORM CHECK", 350), ("RESULT", 160), ("LIMIT", 160)], [("Pour pressure at deck", f"{p:.0f} kPa", "-"), ("Rib bending, C5x6.7", f"{sig:.0f} MPa", "150 MPa"), ("Skin bending", f"{p*1e-3*305**2/10/6.72:.0f} MPa", "150 MPa"), ("Skin deflection", f"{p*1e-3*305**4/(145*2e5*21.34):.1f} mm", "1 mm")], "FORM STRENGTH", 15, 29)
    S.notes(2640, 400, 700, ["Two 3x3x1/4 angle yokes with 5/8 in tie rods cross over the top at quarter points to stop the jacket spreading.", "Match-drill panels A and B with the ends bolted up square.", "Cut files for the three skins are in dxf/."], fs=16)
    done(S)
