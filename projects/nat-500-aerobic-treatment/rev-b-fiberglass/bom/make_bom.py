"""Bill of materials workbook, rev B. Quantities come from the ply schedule, the calculations and the CAD part list.

  python3 bom/make_bom.py   -> bom/NAT-500-rev-B-BOM.xlsx
Prices are web list prices seen on 2026-12-22. A blank price means no public price was found: get a quote.
"""
import csv, json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT/"design")]
import params as P  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side  # noqa: E402
from openpyxl.utils import get_column_letter as L  # noqa: E402
R = json.loads((ROOT/"calc/results.json").read_text()); cad = json.loads((ROOT/"cad/out/parts.json").read_text())
S = "https://www.septicsolutions.com/"; KIT = S+"septic-parts/septic-tank-risers/build-a-24-riser-kit"; YD3 = 1.30795; pi = math.pi
wb = Workbook(); wb.remove(wb.active)
HF, HB = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="263238")
OPEN, INP, LINE = PatternFill("solid", fgColor="FFF3CD"), Font(color="0000FF"), Border(bottom=Side(style="thin", color="D0D0D0"))
def tab(name, title, note, cols, rows):
    w = wb.create_sheet(name); w["A1"] = title; w["A1"].font = Font(bold=True, size=14); w["A2"] = note; w["A2"].font = Font(italic=True, color="555555")
    for i, (h, wd) in enumerate(cols, 1):
        c = w.cell(4, i, h); c.font, c.fill = HF, HB; c.alignment = Alignment(wrap_text=True, vertical="center"); w.column_dimensions[L(i)].width = wd
    for r in rows: w.append(r)
    for row in w.iter_rows(min_row=5, max_row=4+len(rows)):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical="top"); c.border = LINE
    w.freeze_panes = "C5"; w.page_setup.orientation = "landscape"; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0; w.sheet_properties.pageSetUpPr.fitToPage = True
    return w
# ---- made parts
FR, PV = "FRP, isophthalic polyester, plies per FG-102", "PVC Sch 40"
SP = {"FG-101-1": (FR, "Hand lay-up on FT-101, drill with FT-201", "FG-101, 102, 103"), "FG-111": (FR, "Hand lay-up on FT-111", "FG-111"), "FG-120": (FR, "Hand lay-up on FT-120", "FG-120"), "FG-121": ("Pultruded FRP channel 4 x 1-1/8 x 1/4", "Cut, drill, seal ends", "FG-121"), "FG-122": ("FRP plate 3/8 in", "Cut, bond to the wall", "FG-121"),
      "FG-205": ("304 stainless, 16 ga perforated + 11 ga", "Laser cut, roll, TIG weld, passivate", "FG-205"), "FG-206": (PV+", 8 in", "Cut, glue into the nozzle", "FG-205"), "FG-212": (PV+", 1-1/4 in", "Cut and solvent weld, union below MH-4", "FG-001"), "PL-01": ("PVC DWV 4 in", "Fit at site", "FG-001"),
      "FG-301": ("4,000 psi concrete, #4 bar", "Pour in place or precast", "FG-301"), "FG-302": ("A36 plate, hot-dip galvanized", "Laser cut, weld foot, galvanize", "FG-301"), "FG-401": ("FRP 1/4 in, gel coat", "Lay-up on a plywood box mold", "FG-401"), "FG-402": ("4,000 psi concrete", "Cast", "FG-401"), "FG-403": ("FRP 1/4 in, gel coat", "Lay-up", "FG-401")}
SP["FG-101-2"] = SP["FG-101-3"] = SP["FG-101-1"]; SP["FG-112"] = SP["FG-111"]
for n in ("203", "204", "207"): SP["FG-"+n] = ("PVC DWV 4 in", "Cut and solvent weld", "FG-203")
for n in ("208", "209", "211"): SP["FG-"+n] = (PV+", 1 in and 1/2 in", "Cut and solvent weld", "FG-208")
SP["FG-210"] = (PV+", 2 in", "Cut and solvent weld", "FG-210")
KG = {"FG-111": R["domeA"], "FG-112": R["domeB"], "FG-120": R["cone"]}; g = {}
for p in cad:
    if p["made"]: g.setdefault(p["no"], [p["name"], 0, KG.get(p["no"], p["kg"])])[1] += 1
assert not set(g)-set(SP), set(g)-set(SP)
made = [[n, v[0], v[1], *SP[n], round(v[2], 1), f"=ROUND(G{i}*2.20462,1)", f"=C{i}*G{i}"] for i, (n, v) in enumerate(sorted(g.items()), 5)]
made += [["FG-801", "Data plate", 4, "316 stainless 16 ga", "Engrave, drill", "FG-801", None, None, None], ["FG-801L", "Service label", 2, "UV-stable polyester", "Print", "FG-801", None, None, None]]
tab("Made parts", "NAT-500 rev B: parts we make, one system", "Quantities are the instances in the CAD assembly. Tank, dome and cone masses are from the calculations.", [("Drawing", 12), ("Part", 38), ("Qty", 7), ("Material", 40), ("How", 38), ("Sheet", 20), ("kg each", 11), ("lb each", 11), ("kg total", 11)], made)
# ---- laminate materials: areas of each ply, then mats and resin
WT = {id(P.VEIL): .03, id(P.CSM): .458, id(P.WR): .814}; cnt = lambda lam, k: sum(p is k for p in lam)
pairs = lambda n: [P.CSM, P.WR]*n
wall = pi*(P.RB+P.RR)*P.HB/1e6; flo = pi*P.RB**2/1e6; cap = 2*pi*P.RS*P.RISE/1e6; flg = 2*pi*(P.RR+40)*P.FLG/1e6; lip = 2*pi*(P.RB+45)*P.LIP/1e6; rib = sum(2*pi*(P.R_AT(z)+40)*(P.RIB_CW+2*math.hypot(P.RIB_H, (P.RIB_W-P.RIB_CW)/2)+100) for z in P.RIBS)/1e6; neck = pi*P.NECK*P.NECK_H/1e6
cone = (2*pi*P.CR*(P.CTOP-P.CSK)+pi*(P.CR+P.CB)*math.hypot(P.CSK-P.CZ0, P.CR-P.CB)+pi*P.CB**2)/1e6; ov = lambda r, w: 2*pi*r*w/1e6
A = [("Body wall", 3, wall, P.WALL), ("Body floor, two skins", 6, flo, P.SKIN), ("Hat rib skins", 3, rib, pairs(3)+[P.CSM]), ("Rim flange, on body", 3, flg, P.WALL+pairs(2)), ("Anchor lip", 3, lip, pairs(8)), ("Lip overlay, 6 in wide", 3, ov(P.RB, 152), pairs(4)), ("Domes", 3, cap, P.DOME_L), ("Dome flange", 3, flg, P.DOME_L+[P.CSM]), ("24 in necks", 4, neck, P.DOME_L), ("Neck root overlay, 12 in wide", 4, ov(P.NECK/2, 305), pairs(4)), ("Cone", 1, cone, P.CONE_L), ("Pedestal and rain cap", 1, 2*(.56+.43)*1.05+.62*.49*1.3, P.CONE_L)]
rows = [[n, q, round(a, 2), cnt(l, P.VEIL), cnt(l, P.CSM), cnt(l, P.WR), f"=B{i}*C{i}*D{i}", f"=B{i}*C{i}*E{i}", f"=B{i}*C{i}*F{i}", round(sum(p[1] for p in l), 1), f"=B{i}*C{i}*J{i}/1000"] for i, (n, q, a, l) in enumerate(A, 5)]
e = 4+len(rows); rows.append(["TOTAL"]+[None]*5+[f"=SUM({c}5:{c}{e})" for c in "GHI"]+[None, f"=SUM(K5:K{e})"]); T = e+1
w = tab("Ply areas", "Laminate areas, one system", "Net areas. Area x plies gives the glass to cut. Laps and waste are added on the Laminate materials tab.", [("Area", 30), ("Qty", 7), ("m² each", 10), ("Veil plies", 8), ("CSM plies", 8), ("WR plies", 8), ("Veil m²", 10), ("CSM m²", 10), ("WR m²", 10), ("Thickness mm", 11), ("Laminate m³", 11)], rows)
for r in w.iter_rows(min_row=5, max_row=T, min_col=7, max_col=9):
    for c in r: c.number_format = "#,##0.0"
for i in range(5, T+1): w.cell(i, 11).number_format = "0.000"
for c in w[T]: c.font = Font(bold=True)
PA = "'Ply areas'!"; anc = 3*R["slab_kg"]/2400
raw = [("Chopped strand mat", "1.5 oz/ft² E-glass, polyester compatible", f"={PA}H{T}*0.458*2.20462", "lb", .15, "Ply areas x 0.458 kg/m²"), ("Woven roving", "24 oz/yd² E-glass", f"={PA}I{T}*0.814*2.20462", "lb", .15, "Ply areas x 0.814 kg/m²"), ("C-glass veil", "10 mil", f"={PA}G{T}*10.7639", "ft²", .15, "Ply areas"),
 ("Isophthalic polyester resin", "Corrosion grade, 1.10 kg/L. Vinyl ester for plies 1 to 3 is an option", f"=({PA}K{T}*{P.RHO_F}-{PA}H{T}*0.458-{PA}I{T}*0.814)*2.20462", "lb", .10, f"Laminate at {P.RHO_F} kg/m³ less the glass"), ("MEKP catalyst", "By the resin maker's sheet, about 1.5 %", "=F8*0.015", "lb", 0, "1.5 % of the resin"), ("Waxed topcoat with UV pigment", "0.5 mm outside", round(1.1*(3*(wall+cap)+cone)*.5*1.1*2.2046), "lb", .10, "Outside area x 0.5 mm"),
 ("PVC foam core, 1-1/2 in, 6 lb/ft³", "Closed cell, floor", round(3*flo*10.764), "ft²", .20, "Three floors"), ("PU foam rib form, 2 lb/ft³", "5 x 3 x 2-1/2 in hat section, kerfed to bend", round(sum(2*pi*P.R_AT(z) for z in P.RIBS)*3/304.8), "ft", .05, "Three ribs, three bodies"), ("Concrete, 4,000 psi", "Anchor slabs and pedestal pad", round((anc+.063)*YD3, 2), "yd³", .08, "FG-301, FG-402"), ("Rebar #4 Grade 60", "8 bars each way per slab", round(3*8*(P.SLAB+P.SLAB_X-200)/304.8), "ft", .08, "FG-301"), ("Bedding and backfill stone", "Pea gravel or 3/4 in clean", None, "yd³", None, "By the hole dug on site")]
raw = [[a, b, c, u, ws, f"=C{i}*(1+E{i})" if c is not None else None, None, f'=IF(G{i}="","",F{i}*G{i})', s] for i, (a, b, c, u, ws, s) in enumerate(raw, 5)]; nr = 4+len(raw)
w = tab("Laminate materials", "Glass, resin, core, concrete: one system", "No public bulk prices were found, so none are shown. Type your supplier's prices in the yellow cells.", [("Material", 34), ("Spec", 44), ("Net qty", 11), ("Unit", 8), ("Waste", 8), ("Order qty", 11), ("Your price per unit, USD", 16), ("Cost, USD", 13), ("Where the quantity comes from", 36)], raw)
for i in range(5, nr+1):
    w.cell(i, 7).fill = OPEN; w.cell(i, 7).font = INP; w.cell(i, 5).number_format = "0%"; w.cell(i, 8).number_format = "#,##0.00"
    for c in (3, 6): w.cell(i, c).number_format = "#,##0.0"
raw_total = f"'Laminate materials'!H5:H{nr}"
# ---- bought parts
butyl = 3*2*2*pi*P.RR/304.8+4*pi*24.5/12
B = [("B-01", "Linear air pump", "HiBlow HP-200", 1, "ea", 725, "At least 200 L/min at 2.9 psi, 120 V, under 60 dBA at 20 ft", "HiBlow HP-150 ($649) falls short on flow: needs a new air calculation", "FG-002", S),
 ("B-02", "Membrane disc diffuser 9 in", "SSI AFD270 EPDM, 3/4 NPT", len(P.DISC), "ea", None, f"{R['per_disc']:.2f} scfm each, fine bubble", "USABlueBook 75691, 0 to 6 cfm, 3/4 NPT", "FG-208", "https://usabluebook.com/usabluebook-9-7-disc-diffuser-3-3-4-7-npt-epdm-mem-75691"),
 ("B-03", "Moving-bed carriers", "K1 class, virgin HDPE, 9 mm or larger", round(R["media"]*35.3147, 1), "ft³", None, "At least 500 m²/m³ protected area, density 0.94 to 0.97, no piece under 9 mm", "Any carrier with the same protected area, approved before the test", "Calculations", ""),
 ("B-04a", "Riser 24 x 12 in", "Polylok 3008-R12", 4, "ea", 109, "One per 24 in neck at 12 in cover. Check the fit on the 24 in fiberglass neck", "Tuf-Tite 24 x 12", "FG-303", KIT), ("B-04b", "Heavy duty lid 24 in", "Polylok 3008-WEST", 4, "ea", 80, "Locked with tamper-resistant screws, 2 in above grade", "Tuf-Tite 24 in lid", "FG-303", KIT), ("B-04c", "Safety screen 24 in", "Polylok 3008-SS", 4, "ea", 34.5, "Oklahoma requires a second barrier under the lid", "Tuf-Tite safety pan", "FG-303", KIT), ("B-04d", "Tank adapter ring 24 in round", "Polylok 3009-RTR24", 4, "ea", 48.5, "Bonded and screwed to the neck", "Riser molded with the dome", "FG-111", KIT),
 ("B-05", "Cleanout riser and locking cap 6 in", "6 in PVC or HDPE", 2, "ea", None, "Over each inlet tee", "Any 6 in SDR 35 pipe with locking plug", "FG-111", ""), ("B-06", "Effluent filter 1/16 in", "Polylok PL-122", 1, "ea", 90, "Rated at or above 500 gpd, pulls out through MH-3", "Zabel A100 class, check fit", "FG-203", S), ("B-07", "Tablet chlorinator", "Norweco Bio-Dynamic LF1000", 1, "ea", 163.17, "Certified disinfection device, 4 in, up to 1,500 gpd. Spray systems only", "Any device certified to NSF/ANSI 385", "FG-001", S), ("B-08", "Effluent pump 1/2 hp bottom suction", "Franklin 20C1-05P4-2W115", 1, "ea", 350, "20 gpm at 150 ft, 115 V, 10 A", "Any 20 gpm 1/2 hp bottom-suction pump, 115 V", "FG-001", S),
 ("B-09", "Butyl rope, 20 ft roll", "ASTM C990", f"=ROUNDUP({butyl*1.05:.1f}/20,0)", "roll", 14.95, "Two rows round each rim, one round each riser joint", "Any ASTM C990 butyl", "FG-102. Rope size not shown on the store page: check", KIT),
 ("B-10", "Rim bolt set 1/2-13 x 2-1/4", "316 stainless bolt, nut, 2 washers", 3*P.NBOLT, "set", None, "20 lbf·ft, anti-seize on the thread", "3/8 in throughbolt is too small", "FG-102", ""), ("B-11", "Slab anchor 1/2-13", "Galvanized or 316, 4 in embedment", 3*P.NCLIP, "ea", None, f"At least {R['clip_lb']:,.0f} lb allowable tension in 4,000 psi concrete", "Cast-in L bolt", "FG-301", ""),
 ("B-12", "Drill-in pipe boot 4 in", "EPDM, stainless clamp", 6, "ea", None, "Six tank wall holes. The cone wall outlet needs one more seal, see B-13", "Polylok or Press-Seal", "FG-103", ""), ("B-13", "Pipe grommets and small boots", "4 in x 1, 2 in x 3, 1-1/4 in x 1, 1 in x 1", 1, "lot", None, "Cone outlet and recycle, tank recycle, discharge, air", "-", "FG-103, 120", ""), ("B-14", "316 stainless hardware", "8 M10 for the screen, 10 off 1/2 in for the beams", 1, "lot", None, "FG-205, FG-121 torques", "-", "FG-121, 205", ""),
 ("E-CP1", "Control panel to FG-E01", "UL 508A shop build", 1, "ea", None, "Timer, low air, high water and half-full alarms, mute, pump override", "SPI BIO-C 50B003 ($419) has no low-air alarm: PS1, K1 and K3 must be added", "FG-E01, E02", S+"septic-parts/aerobic-system-parts/clearstream/50b003_bio-c-single-light-control-panel-for-aerobic-treatment-systems"), ("FS1-3", "Control float, narrow angle, 20 ft", "Alderon Altra 2001108", 3, "ea", 59, "Normally open, control duty", "SJE Pilot 20A609", "FG-E01", S+"septic-parts/float-switches/control-duty-floats/2001108_alderon-altra-control-duty-mechanical-float-switch-with-20-cord"),
 ("B-15", "PVC pipe, fittings, valves, cement", "Sch 40, per the piece lists", 1, "lot", None, "Cut lists on FG-203, 208 and 210", "-", "Piece lists", ""), ("B-16", "Wastewater chlorine tablets", "Calcium hypochlorite, EPA registered", 1, "pail", None, "Start-up fill. Never pool tablets", "-", "FG-303", "")]
rows = [[t, n, mk, q, u, usd, f'=IF(F{i}="","quote needed",D{i}*F{i})', need, alt, src, url] for i, (t, n, mk, q, u, usd, need, alt, src, url) in enumerate(B, 5)]; e = 4+len(rows)
w = tab("Bought parts", "Bought parts, one system", "Prices are web list prices seen 2026-12-22, before volume discount, freight and tax. Yellow = no public price found, quote needed. Confirm stock when ordering.", [("Tag", 9), ("Part", 30), ("Maker and number", 30), ("Qty", 8), ("Unit", 7), ("USD each", 11), ("USD total", 13), ("Must meet", 42), ("Alternate", 40), ("Qty comes from", 24), ("Source", 34)], rows)
for i in range(5, e+1):
    w.cell(i, 6).number_format = w.cell(i, 7).number_format = "#,##0.00"; w.cell(i, 6).font = INP
    if w.cell(i, 6).value is None: w.cell(i, 6).fill = w.cell(i, 7).fill = OPEN
buy, bp = f"'Bought parts'!G5:G{e}", f"'Bought parts'!F5:F{e}"
tab("Molds and jigs", "Tooling, one set makes every tank", "One-time cost. Ask a composites tooling shop to quote from these sheets.", [("Drawing", 11), ("Tool", 36), ("Qty", 7), ("Makes", 34), ("Quote, USD", 14)], [["FT-101", "Body mold with split lip ring and turntable", 1, "FG-101, three per system", None], ["FT-111", "Dome mold with movable neck plugs", 1, "FG-111 and FG-112", None], ["FT-120", "Cone mold", 1, "FG-120", None], ["FT-201", "Drill ring, 4 segments, and hole saddles", 1, "Rim bolt holes, pipe holes", None], ["-", "Plywood box mold for the pedestal and cap", 1, "FG-401, FG-403. Shape per FG-401", None]])
wr = list(csv.reader(open(ROOT/"electrical/wire-list.csv")))[1:]
tab("Wire list", "Wire list, control panel E-CP1", "Same list as sheet FG-E02.", [("Wire", 8), ("From", 20), ("To", 28), ("AWG", 8), ("Colour", 9), ("Use", 48)], [[int(c) if k == 3 else c for k, c in enumerate(x)] for x in wr])
w = wb.create_sheet("Summary", 0); w.column_dimensions["A"].width = 58; w.column_dimensions["B"].width = 16; w.column_dimensions["C"].width = 74
for rr in [["NAT-500 rev B, fiberglass: parts and cost summary"], ["Noitavonne Manufacturing | NERO Design Studios | 2026-12-22 | PROTOTYPE, NOT YET CERTIFIED"], [], ["Item", "Value", "Note"], ["Bought parts with a known price, USD", f"=SUM({buy})", "Web list prices, one system. Not a full system cost."], ["Bought lines that still need a quote", f"=COUNTBLANK({bp})", "Yellow cells on Bought parts"], ["Glass, resin, core and concrete entered so far, USD", f"=SUM({raw_total})", "Zero until your suppliers' prices are typed in"], ["Material total so far, USD", "=B5+B7", "Leaves out labor, molds, overhead, freight, excavation and the spray or drip field."], ["Glass to order, lb", "='Laminate materials'!F5+'Laminate materials'!F6", "Mat and roving, 15 % waste"], ["Resin to order, lb", "='Laminate materials'!F8", "10 % waste"], ["Anchor slab concrete to order, yd³", "='Laminate materials'!F13", "Three slabs and the pedestal pad"]]: w.append(rr)
w["A1"].font = Font(bold=True, size=14); w["A2"].font = Font(italic=True, color="555555")
for c in w[4]: c.font, c.fill = HF, HB
for i in range(5, 12): w.cell(i, 2).number_format = "#,##0.00" if i in (5, 7, 8, 11) else "#,##0"; w.cell(i, 3).alignment = Alignment(wrap_text=True, vertical="top")
w["A8"].font = w["B8"].font = Font(bold=True)
wb.properties.creator = "NERO Design Studios"; wb.properties.title = "NAT-500 parts and costs, rev B"; wb.save(ROOT/"bom/NAT-500-rev-B-BOM.xlsx")
