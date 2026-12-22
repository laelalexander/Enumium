"""Electrical, data plate and inspection sheets."""
import csv
from kit import *
WIRES = [("L1", "TB1-1", "CB1 line", 12, "BK", "Alarm and air circuit, 15 A feed"), ("L2", "TB1-2", "CB2 line", 12, "BK", "Pump circuit, 20 A feed"), ("N", "TB1-3", "Neutral bar", 12, "WH", "Neutral"), ("PE", "TB1-4", "Ground bar", 12, "GN", "Equipment ground"),
 ("10", "CB1 load", "TB2-1, S3, PS1, FS2, FS3", 14, "RD", "Protected alarm and air supply"), ("11", "TB2-1", "B-01 air pump", 14, "BK", "Air pump, 150 W, via weatherproof outlet"), ("12", "PS1 NC", "K1 coil", 14, "RD", "Low air pressure (closes on fall under 1.2 psi)"), ("13", "FS3", "K2 coil", 14, "RD", "High water, aeration compartment"), ("14", "FS2", "K3 coil", 14, "RD", "Pump tank half full"),
 ("15", "K1, K2, K3 NO", "PL1 beacon", 14, "RD", "Any alarm: red beacon stays on"), ("16", "K4 NC", "AH1 horn", 14, "RD", "Horn, muted by S2"), ("17", "S2", "K4 coil", 14, "RD", "Mute relay, seals in until alarm clears"),
 ("20", "CB2 load", "S1 HOA", 12, "BK", "Protected pump supply"), ("21", "S1 AUTO", "TR1, K3 NO", 14, "RD", "Auto supply"), ("22", "TR1", "FS1", 14, "RD", "1 to 6 am window"), ("23", "K3 NO via J1", "FS1", 14, "RD", "Half-full override, link J1"), ("24", "FS1", "M1 coil", 14, "RD", "Low-level cut-off, opens at 6 in"), ("25", "S1 HAND", "M1 coil", 14, "RD", "Hand, spring return"), ("26", "M1 NO", "B-08 pump", 12, "BK", "Pump, 115 V, 10 A")]
def schematic():
    S = sheet("E-001", "POWER, CONTROL AND ALARM SCHEMATIC", "NAT-500 control panel E-CP1", scale="NONE", tol="WIRING TO NEC (NFPA 70) · PANEL LISTED TO UL 508A", material="NEMA 4X PANEL, 120 V 1-PH 60 Hz, TWO FEEDS")
    c = ms.Sch(S); f = 16
    def ladder(x0, x1, y0, y1, a, b): c.w(x0, y0, x0, y1, wd=2.6); c.w(x1, y0, x1, y1, wd=2.6); c.t(x0, y0-12, a, 20, "middle", bold=True); c.t(x1, y0-12, b, 20, "middle", bold=True)
    def rung(y, x0, x1, items, load, nums, note):
        """items: (x, fn) ; nums: list of (x, wire no)."""
        xs = sorted([i[0] for i in items]+[load[0]]); px = x0
        for x, kind, tag, nc in items:
            c.w(px, y, x-20, y); (c.pb_h if kind == "pb" else c.no_h)(x, y, tag, nc); px = x+20
        x, kind, tag = load; r = 18 if kind == "coil" else (12 if kind == "lamp" else 34)
        c.w(px, y, x-r, y); c.w(x+r, y, x1, y)
        if kind == "coil": c.coil_h(x, y, tag)
        elif kind == "lamp": c.lamp_h(x, y, tag)
        else: S.add(f'<circle cx="{x}" cy="{y}" r="34" fill="#fff" stroke="#111" stroke-width="1.8"/>'); c.t(x, y+7, "M", 20, "middle", bold=True); c.t(x, y-44, tag, f, "middle", bold=True)
        for nx, n in nums: c.t(nx, y-6, n, f, "middle", ms.BLU, True)
        c.t(x1+22, y+5, note, f, col="#333"); c.dot(x0, y); c.dot(x1, y)
    lab(S, 100, 90, "ALARM AND AIR CIRCUIT, 15 A", "On its own breaker, so a pump trip can never silence the alarm")
    X0, X1 = 330, 1250
    c.t(60, 256, "L1 FROM HOUSE", f, bold=True); c.w(90, 230, 180, 230, wd=2.4); S.add('<path d="M180,230 a35,28 0 0 1 70,0" fill="none" stroke="#111" stroke-width="2.4"/>'); c.t(215, 190, "CB1 15 A GFCI", f, "middle", bold=True); c.w(250, 230, X0, 230, wd=2.4); c.t(290, 224, "10", f, "middle", ms.BLU, True)
    ladder(X0, X1, 230, 1040, "", "N")
    rung(310, X0, X1, [], (1000, "motor", "B-01 AIR PUMP 150 W"), [(660, "11")], "Runs all the time")
    rung(420, X0, X1, [(560, "no", "PS1 LOW AIR", False)], (1000, "coil", "K1"), [(780, "12")], "Closes under 1.2 psi")
    rung(520, X0, X1, [(560, "no", "FS3 HIGH WATER, UNIT", False)], (1000, "coil", "K2"), [(780, "13")], "Float 3 in above normal level")
    rung(620, X0, X1, [(560, "no", "FS2 HALF FULL, PUMP TANK", False)], (1000, "coil", "K3"), [(780, "14")], "Float at 30 in: rule limit")
    y = 750; rung(y, X0, X1, [(560, "no", "K1", False)], (1000, "lamp", "PL1 RED BEACON"), [(790, "15")], "Stays on until fixed")
    for k, t in ((1, "K2"), (2, "K3"), (3, "S3 TEST")): yy = y+k*50; c.w(X0, yy, 540, yy); c.no_h(560, yy); c.t(600, yy-8, t, f); c.w(580, yy, 700, yy); c.w(700, yy, 700, y); c.dot(X0, yy)
    c.dot(700, y); c.w(850, y, 850, 970); c.dot(850, y)
    c.w(850, 850, 885, 850); c.no_h(905, 850, "K4", True); c.w(925, 850, 1062, 850); S.add('<path d="M1062,832 h26 l16,-10 v56 l-16,-10 h-26 z" fill="#fff" stroke="#111" stroke-width="1.6"/>'); c.t(1082, 810, "AH1 HORN", f, "middle", bold=True); c.w(1104, 850, X1, 850); c.dot(X1, 850); c.t(990, 844, "16", f, "middle", ms.BLU, True); c.t(X1+22, 855, "80 dBA at 3 ft", f)
    c.w(850, 970, 885, 970); c.pb_h(905, 970, ""); c.t(905, 1000, "S2 MUTE", f, "middle"); c.w(925, 970, 1052, 970); c.coil_h(1070, 970, "K4"); c.w(1088, 970, X1, 970); c.dot(X1, 970); c.t(990, 964, "17", f, "middle", ms.BLU, True); c.w(870, 970, 870, 1020); c.w(870, 1020, 885, 1020); c.no_h(905, 1030-10); c.t(930, 1040, "K4 SEAL-IN", f); c.w(925, 1020, 960, 1020); c.w(960, 1020, 960, 970); c.dot(960, 970); c.dot(870, 970); c.t(X1+22, 975, "Mutes the horn, not the beacon", f)
    lab(S, 100, 1160, "PUMP CIRCUIT, 20 A", "Night spraying on a clock, with a half-full override")
    c.t(60, 1326, "L2 FROM HOUSE", f, bold=True); c.w(90, 1300, 180, 1300, wd=2.4); S.add('<path d="M180,1300 a35,28 0 0 1 70,0" fill="none" stroke="#111" stroke-width="2.4"/>'); c.t(215, 1260, "CB2 20 A", f, "middle", bold=True); c.w(250, 1300, X0, 1300, wd=2.4); c.t(290, 1294, "20", f, "middle", ms.BLU, True)
    ladder(X0, 1650, 1300, 1760, "", "N")
    y = 1400; c.dot(X0, y); c.w(X0, y, 400, y); c.no_h(420, y, "S1 AUTO"); c.w(440, y, 640, y); c.no_h(660, y, "TR1 1 TO 6 AM"); c.w(680, y, 1000, y); c.no_h(1020, y, "FS1 LOW LEVEL"); c.w(1040, y, 1382, y); c.coil_h(1400, y, "M1"); c.w(1418, y, 1650, y); c.dot(1650, y)
    for x, n in ((540, "21"), (900, "22"), (1200, "24")): c.t(x, y-6, n, f, "middle", ms.BLU, True)
    c.w(520, y, 520, 1490); c.dot(520, y); c.w(520, 1490, 640, 1490); c.no_h(660, 1490, "K3 HALF FULL"); c.w(680, 1490, 790, 1490); c.box(790, 1472, 70, 36); c.t(825, 1496, "J1", f, "middle", bold=True); c.w(860, 1490, 940, 1490); c.w(940, 1490, 940, y); c.dot(940, y); c.t(735, 1484, "23", f, "middle", ms.BLU, True)
    c.w(X0, 1580, 400, 1580); c.dot(X0, 1580); c.no_h(420, 1580, "S1 HAND"); c.w(440, 1580, 1280, 1580); c.w(1280, 1580, 1280, y); c.dot(1280, y); c.t(860, 1574, "25", f, "middle", ms.BLU, True)
    c.w(X0, 1690, 1000, 1690); c.dot(X0, 1690); c.no_h(1020, 1690, "M1"); c.w(1040, 1690, 1366, 1690); S.add('<circle cx="1400" cy="1690" r="34" fill="#fff" stroke="#111" stroke-width="1.8"/>'); c.t(1400, 1697, "M", 20, "middle", bold=True); c.t(1400, 1646, "B-08 PUMP 1/2 HP, 10 A", f, "middle", bold=True); c.w(1434, 1690, 1650, 1690); c.dot(1650, 1690); c.t(1200, 1684, "26", f, "middle", ms.BLU, True)
    rows = [("CB1, CB2", "Breakers 15 A GFCI, 20 A 1-pole", "Panel"), ("K1 to K4", "Relay, 120 V AC coil, 2-pole, 10 A", "Panel"), ("M1", "Contactor, 120 V coil, 25 A", "Panel"), ("TR1", "24 h clock with battery reserve", "Panel"), ("S1", "Hand-off-auto, hand spring return", "Door"), ("S2, S3", "Mute and test pushbuttons", "Door"), ("PL1", "Red LED beacon, NEMA 4X", "Top"), ("AH1", "Horn, 80 dBA, NEMA 4X", "Side"), ("PS1", "Pressure switch, 1.2 psi falling", "Panel, tube to air line"), ("FS1", "Float, low level, narrow angle", "Pump tank, 6 in"), ("FS2", "Float, half full", "Pump tank, 30 in"), ("FS3", "Float, high water", "Aeration, 63 in")]
    S.table(1900, 180, [("TAG", 120), ("DEVICE", 420), ("WHERE", 260)], rows, "DEVICES", 16, 31)
    S.notes(1900, 640, 1100, ["Water and air alarms are both visible and audible, as NSF/ANSI 40 requires.", "Beacon and horn must be seen and heard from the house. Mount the panel within sight, 1.2 m [48 in] above grade.",
        "Oklahoma limits spraying to 1 to 6 am. Link J1 lets the half-full float start the pump at any hour. Remove J1 if DEQ says the override may not spray in daytime; the alarm still works.",
        "The pump tank holds more than a full day, so the override should only act after a pump or clock fault.", "Every outdoor circuit needs GFCI where the NEC calls for it. Seal conduits into the tanks: sewer gas corrodes panels.", "A licensed electrician makes the house connection."], fs=16)
    done(S)
def panel():
    S = sheet("E-002", "PANEL LAYOUT AND WIRE LIST", "NAT-500 control panel E-CP1", scale="1:2", tol="WIRING TO NEC (NFPA 70) · PANEL LISTED TO UL 508A", material="ENCLOSURE NEMA 4X POLYCARBONATE 355 x 305 x 152 [14 x 12 x 6]")
    v = S.view(200, 1000, 1.9); v.rect(0, 0, 305, 355); v.rect(20, 20, 265, 315, "thin")
    for y in (270, 175, 60): v.rect(30, y-17, 245, 35, "thin", "#eee")
    for x, y, w, h, t in ((35, 230, 36, 80, "CB1"), (75, 230, 36, 80, "CB2"), (125, 230, 45, 80, "M1"), (180, 230, 90, 80, "TR1"), (35, 140, 40, 70, "K1"), (80, 140, 40, 70, "K2"), (125, 140, 40, 70, "K3"), (170, 140, 40, 70, "K4"), (218, 140, 52, 70, "PS1"), (35, 38, 235, 44, "TB1 / TB2 / N / PE")): v.rect(x, y, w, h, "vis", "#fff"); v.text(x+w/2, y+h/2-3, t, 17, bold=True)
    v.dim((0, 355), (305, 355), 40, d="h"); v.dim((0, 0), (0, 355), 40, d="v"); lab(S, 160, 180, "INSIDE, DOOR REMOVED"); 
    v = S.view(1000, 1000, 1.9); v.rect(0, 0, 305, 355); v.circle(152, 375, 22, "vis", "#f6b3b3"); v.text(210, 372, "PL1", 17)
    for x, y, t in ((70, 200, "S1 HOA"), (152, 200, "S2 MUTE"), (235, 200, "S3 TEST")): v.circle(x, y, 15); v.text(x, y-32, t, 15)
    v.rect(45, 260, 215, 60); v.text(152, 296, "ALARM? CALL SERVICE", 17, bold=True); v.text(152, 276, "PHONE: ______________", 16); v.rect(305, 230, 30, 40, "vis", "#ddd"); v.text(350, 247, "AH1", 16, "start"); v.text(152, 80, "NAT-500 CONTROL PANEL", 18, bold=True); v.text(152, 55, "120 V  60 Hz  1 PH  AIR 15 A  PUMP 20 A", 15)
    for k in range(4): v.circle(50+k*68, -6, 11, "vis", "#ddd")
    v.text(152, -40, "CONDUIT HUBS: FEED · FLOATS · AIR PUMP · PUMP", 15); lab(S, 1000, 180, "DOOR AND OUTSIDE")
    S.table(1880, 200, [("WIRE", 80), ("FROM", 230), ("TO", 330), ("AWG", 70), ("COLOR", 80), ("USE", 600)], WIRES, "WIRE LIST", 15, 30)
    S.table(200, 1220, [("CIRCUIT", 260), ("LOAD", 260), ("BREAKER", 160), ("CONDUCTOR", 320)], [("Alarm and air", "2.3 A, 170 W", "15 A", "14 AWG Cu"), ("Pump", "10.0 A at 115 V", "20 A", "12 AWG Cu to 80 ft, 10 AWG past that")], "LOAD CHECK", 16, 32)
    S.notes(200, 1400, 1400, ["Voltage drop on the pump run at 80 ft of 12 AWG: 2.7 %. Limit 3 %.", "Buy the panel from a UL 508A shop built to this sheet, or add PS1, K1 and the pump override to a stock aerobic panel: the stock ones checked (SPI BIO-C, Alderon Aira-Guard) have no low-air alarm. The certified test must use the same panel that is sold.", "Test at start-up: pull the air hose, lift each float, press test and mute. Record on NAT-901."], fs=16)
    with open(ROOT/"electrical/wire-list.csv", "w", newline="") as f: w = csv.writer(f); w.writerow(["wire", "from", "to", "awg", "color", "use"]); w.writerows(WIRES)
    done(S)
def plate():
    S = sheet("NAT-801", "DATA PLATE AND SERVICE LABEL", scale="1:1 AND 1:1.5", material="PLATE: 316 SS 1.5 [16 GA], ENGRAVED · LABEL: UV-STABLE POLYESTER, LAMINATED", qty="2 PLATES, 2 LABELS")
    W, H = 200, 130; v = S.view(300, 900, 4.2); v.rect(0, 0, W, H); [v.circle(x, y, 2.4) for x in (8, W-8) for y in (8, H-8)]
    for i, l in enumerate(["NOITAVONNE MANUFACTURING", "MODEL NAT-500 AEROBIC TREATMENT UNIT", "RATED CAPACITY 500 GPD  BOD5 1.25 LB/DAY", "LIQUID CAPACITY: TRASH 761  AERATION 623  CLARIFIER 357 GAL", "SERIAL NO. ____________   DATE OF MANUFACTURE ________", "120 V  60 Hz  1 PH   AIR PUMP HP-150  150 L/MIN", "CLASS I, NSF/ANSI 40 AND 245: LEAVE BLANK UNTIL CERTIFIED", "MAX SOIL COVER 24 IN.  NO VEHICLE TRAFFIC"]): v.text(W/2, H-22-i*13, l, 24 if i < 2 else 19, bold=i < 2)
    v.dim((0, H), (W, H), 40, d="h"); v.dim((0, 0), (0, H), 40, d="v"); v.leader((W-8, 8), (W+15, 20), ["4x Ø4.8 [.19]"], 15); lab(S, 240, 230, "DATA PLATE, ONE ON THE MH-2 LID, ONE INSIDE THE PANEL DOOR")
    v = S.view(1700, 900, 3.4); W, H = 200, 150; v.rect(0, 0, W, H, "vis", "#fffbe6")
    for i, l in enumerate(["DANGER: DO NOT ENTER TANK. GAS CAN KILL.", "Alarm on? Press MUTE, then call the number below.", "Service company: ______________________", "24-hour phone: _______________________", "Service visits every 6 months for 2 years: included", "1 ____  2 ____  3 ____  4 ____", "Chlorine: calcium hypochlorite wastewater tablets ONLY", "Never flush wipes, grease, paint or bleach by the gallon"]): v.text(W/2, H-20-i*17, l, 21 if i else 25, bold=i == 0, color="#b00020" if i == 0 else "#111")
    v.dim((0, H), (W, H), 40, d="h"); v.dim((0, 0), (0, H), 40, d="v"); lab(S, 1640, 230, "SERVICE LABEL, PANEL DOOR AND MH-3 LID")
    S.notes(300, 1060, 1500, ["Oklahoma requires maker, liquid capacity and date of manufacture on a manhole lid of every concrete tank (OAC 252:641-7-1(e)). The pump tank carries its own plate: PT-1300, 1,311 gal.", "The certifier supplies its mark and wording. Do not print any NSF, IAPMO or GCT mark before the listing is issued.", "Check the final wording against the marking section of the current NSF/ANSI 40 edition with the certifier."], fs=17)
    ms.dxf_profile(str(DXF/"NAT-801_plate"), [(0, 0), (200, 0), (200, 130), (0, 130)], [(x, y, 2.4) for x in (8, 192) for y in (8, 122)], text="NAT-801 316 SS 1.5 QTY 2")
    done(S)
def itp():
    S = sheet("NAT-901", "INSPECTION AND TEST PLAN", scale="NONE")
    A = [("1", "Form set-up", "Block-outs, chamfers, 38 [1.5] bar cover, diagonals", "NAT-101, 102, T-001", "Every tank", "HOLD"), ("2", "Concrete", "Slump, air 5-7 %, temperature; 4 cylinders", "4,000 psi rule, 5,000 psi design at 28 d", "Every pour day", "Record"), ("3", "Body dimensions", "Inside sizes, wall and floor thickness, inverts", "NAT-101 tolerances", "Every tank", "Record"), ("4", "Vacuum test, slab on", "Pull 4 in Hg, hold 5 min, no loss", "ASTM C1227 (check current edition)", "Every tank", "HOLD"), ("5", "Or water test", "Fill, soak 24 h, top up, hold 1 h, no drop", "ASTM C1227", "If vacuum fails or on site", "HOLD"),
         ("6", "Hoppers", "Water test 1 h, no drips; 60° ±1°", "NAT-201", "Every hopper", "Record"), ("7", "Air system", "5 psi soap test; even roll; PS1 trips at 1.2 psi", "NAT-208", "Every unit", "HOLD"), ("8", "Recycle", "1 gal in 58 s ±10 %, both airlifts", "NAT-210", "Every start-up", "Record"), ("9", "Alarms", "Low air, high water, half full, mute, test", "E-001", "Every start-up", "HOLD"), ("10", "Noise", "Under 60 dBA at 20 ft", "NSF/ANSI 40", "First unit, then yearly", "Record"), ("11", "Level", "Within 25 [1.0] both ways after backfill", "OAC 252:641-10-2(c)", "Every install", "DEQ"), ("12", "Chlorine", "≥ 0.2 mg/L free, pump tank bottom visible", "OAC 252:641-10-2(b)", "Start-up and every visit", "Record")]
    S.table(100, 130, [("NO.", 60), ("STEP", 260), ("WHAT TO CHECK", 720), ("ACCEPT AGAINST", 560), ("HOW OFTEN", 340), ("TYPE", 130)], A, "FACTORY AND START-UP", 17, 36)
    B = [("Free chlorine in the pump tank (spray only)", "≥ 0.2 mg/L", "", "", "", ""), ("Pump tank clarity: bottom visible", "Pass / fail", "", "", "", ""), ("Sludge depth, trash compartment", "Pump out over 20 in", "", "", "", ""), ("Sludge volume, aeration (30-min settle)", "Record", "", "", "", ""), ("Air pressure and filter", "2.4 to 2.9 psi", "", "", "", ""), ("Recycle flow", "1 gal in 58 s ±10 %", "", "", "", ""), ("Effluent filter washed", "Done", "", "", "", ""), ("Alarms tested", "Pass / fail", "", "", "", ""), ("Date and signature", "-", "", "", "", "")]
    S.table(100, 720, [("SERVICE VISIT, EVERY 6 MONTHS FOR 2 YEARS", 560), ("LIMIT", 330), ("6 MO", 150), ("12 MO", 150), ("18 MO", 150), ("24 MO", 150)], B, "SERVICE RECORD (KEEP 3 YEARS)", 17, 40)
    S.notes(100, 1220, 1560, ["OAC 252:641-10-3 makes the INSTALLER responsible for the first two years of maintenance at no extra cost. NSF/ANSI 40 separately makes the MANUFACTURER offer a two-year service policy with four visits. Put both in the dealer agreement.", "HOLD means work stops until it passes and is signed. Any failed tank is repaired, retested, and both results kept.", "Third-party auditors will ask for these records at the yearly plant audit."], fs=17)
    done(S)
