"""Bill of materials workbook. Quantities come from design/params.py, the CAD part list and the bar schedules.

  python3 bom/make_bom.py   -> bom/NAT-500-BOM.xlsx
Prices are web list prices seen on 2026-12-22. A blank price means no public price was found: get a quote.
"""
import csv, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT/d) for d in ("design", "tools", "drawings")]
import params as P  # noqa: E402
import tanks, forms  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side  # noqa: E402
from openpyxl.utils import get_column_letter as L  # noqa: E402

cad = json.loads((ROOT/"cad/out/parts.json").read_text())
R = json.loads((ROOT/"calc/results.json").read_text())
FT3 = 35.3147; YD3 = 1.30795
S = "https://www.septicsolutions.com/"
wb = Workbook(); wb.remove(wb.active)
HF, HB = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="263238")
OPEN, INP = PatternFill("solid", fgColor="FFF3CD"), Font(color="0000FF")
LINE = Border(bottom=Side(style="thin", color="D0D0D0"))


def tab(name, title, note, cols, rows):
    w = wb.create_sheet(name); w["A1"] = title; w["A1"].font = Font(bold=True, size=14); w["A2"] = note; w["A2"].font = Font(italic=True, color="555555")
    for i, (h, wd) in enumerate(cols, 1):
        c = w.cell(4, i, h); c.font, c.fill = HF, HB; c.alignment = Alignment(wrap_text=True, vertical="center"); w.column_dimensions[L(i)].width = wd
    for r in rows:
        w.append(r)
    for row in w.iter_rows(min_row=5, max_row=4+len(rows)):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical="top"); c.border = LINE
    w.freeze_panes = "C5"; w.page_setup.orientation = "landscape"; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0; w.sheet_properties.pageSetUpPr.fitToPage = True
    return w


# ---- made parts, grouped from the CAD instances
SPEC = {
 "NAT-101": ("5,000 psi concrete, #4 rebar per NAT-102", "Cast in form T-001", "NAT-101, NAT-102"), "NAT-103": ("5,000 psi concrete, #4 rebar", "Cast flat in an edge form", "NAT-103"),
 "PT-101": ("5,000 psi concrete, #4 rebar", "Cast in form T-001 with core T-101-4", "PT-101"), "PT-103": ("5,000 psi concrete, #4 rebar", "Cast flat in an edge form", "PT-103"),
 "NAT-201": ("PP homopolymer sheet 3/8 in", "CNC cut, extrusion weld", "NAT-201"), "NAT-202": ("Flowable grout 100 psi", "Pour in 3 lifts behind the hoppers", "NAT-201 note 3"),
 "NAT-205": ("304 stainless, 16 ga perforated + 11 ga", "Laser cut, bend, TIG weld, passivate", "NAT-205"), "NAT-206": ("PP homopolymer sheet 3/8 in", "CNC cut, extrusion weld", "NAT-205"),
 "NAT-301": ("Concrete, precast or poured in place", "Cast", "NAT-301")}
for n in ("NAT-203", "NAT-204", "NAT-207"): SPEC[n] = ("PVC Sch 40 DWV 4 in", "Cut and solvent weld", "NAT-203")
for n in ("NAT-208", "NAT-209", "NAT-211"): SPEC[n] = ("PVC Sch 40, 1 in and 1/2 in", "Cut and solvent weld", "NAT-208")
SPEC["NAT-210"] = ("PVC Sch 40 2 in", "Cut and solvent weld", "NAT-210"); SPEC["PT-201"] = ("PVC Sch 40 1-1/4 in", "Cut and solvent weld", "PT-101"); SPEC["PL-01"] = ("PVC Sch 40 DWV 4 in", "Fit at site", "NAT-203")
g = {}
for p in cad:
    if p["no"] in SPEC: g.setdefault(p["no"], [p["name"].replace(" hopper A", " hopper").replace(" rack 1", " rack"), 0, p["kg"]])[1] += 1
missing = {p["no"] for p in cad if p["made"]} - set(SPEC)
assert not missing, missing
made = [[n, v[0], v[1], *SPEC[n], round(v[2], 1), f"=ROUND(G{i}*2.20462,1)", f"=C{i}*G{i}"] for i, (n, v) in enumerate(sorted(g.items()), 5)]
made += [["NAT-801", "Data plate, NAT-500", 2, "316 stainless 16 ga", "Engrave, drill", "NAT-801", None, None, None], ["NAT-801L", "Service label", 2, "Laminated polyester", "Print", "NAT-801", None, None, None], ["NAT-801P", "Data plate, PT-1300", 1, "316 stainless 16 ga", "Engrave, drill", "NAT-801 note 1", None, None, None]]
tab("Made parts", "NAT-500 + PT-1300: parts we make, one system", "Quantities are the instances in the CAD assembly. Masses are from the CAD solids.",
    [("Drawing", 12), ("Part", 36), ("Qty", 7), ("Material", 38), ("How", 36), ("Sheet", 20), ("kg each", 11), ("lb each", 11), ("kg total", 11)], made)

# ---- raw materials
kg = {p["no"]: p["kg"] for p in cad}
bars = {"NAT-101": tanks.bars_nat(), "NAT-103": tanks.bars_slab(P.LO, P.OPEN), "PT-101": tanks.bars_pt(), "PT-103": tanks.bars_slab(P.LPO, P.PT_OPEN)}
raw = []; r = 5
for n in ("NAT-101", "NAT-103", "PT-101", "PT-103"):
    raw.append([f"Concrete, {n}", "5,000 psi, 5 to 7 % air, w/c 0.45 max", round(kg[n]/P.RHO_C*YD3, 2), "yd³", .05, f"=C{r}*(1+E{r})", None, f'=IF(G{r}="","",F{r}*G{r})', "CAD volume"]); r += 1
raw.append(["Flowable grout, NAT-202", "100 psi, no aggregate over 3/8 in", round(sum(p["kg"] for p in cad if p["no"] == "NAT-202")/2000*YD3, 2), "yd³", .1, f"=C{r}*(1+E{r})", None, f'=IF(G{r}="","",F{r}*G{r})', "CAD mass at 2,000 kg/m³"]); r += 1
for n, b in bars.items():
    ft = sum(q*l for _, q, l, *_ in b)/304.8
    raw.append([f"Rebar #4, {n}", "ASTM A615 Grade 60, 0.668 lb/ft", round(ft), "ft", .08, f"=C{r}*(1+E{r})", None, f'=IF(G{r}="","",F{r}*G{r})', "Bar schedule on the sheet"]); r += 1
n_raw = r-1
raw.append(["Rebar, all tanks", "", f"=SUM(C10:C{n_raw})", "ft", None, f"=SUM(F10:F{n_raw})", None, f'=IF(COUNT(H10:H{n_raw})=0,"",SUM(H10:H{n_raw}))', "Weight in lb = ft x 0.668"])
w = tab("Concrete and steel", "Concrete, grout and rebar, one system", "Type your plant's delivered prices in the yellow cells and the cost columns fill in.",
    [("Material", 28), ("Spec", 40), ("Net qty", 11), ("Unit", 8), ("Waste", 8), ("Order qty", 11), ("Your price per unit, USD", 16), ("Cost, USD", 13), ("Where the quantity comes from", 34)], raw)
for i in range(5, n_raw+1): w.cell(i, 7).fill = OPEN; w.cell(i, 7).font = INP; w.cell(i, 5).number_format = "0%"; w.cell(i, 6).number_format = "0.00"; w.cell(i, 8).number_format = "#,##0.00"
raw_total = f"'Concrete and steel'!H5:H{n_raw}"

# ---- bought parts: tag, name, maker + pn, qty, unit, usd, need, alternate, stock/lead, qty source, url
B = [
 ("B-01", "Linear air pump", "HiBlow HP-150", 1, "ea", 649, "At least 150 L/min at 2.9 psi, 120 V, under 60 dBA at 20 ft", "HiBlow HP-200 ($725, 200 L/min at 2.9 psi)", "NAT-002", S),
 ("B-02", "Membrane disc diffuser 9 in", "SSI AFD270 EPDM, 3/4 NPT", 4, "ea", None, "1.24 scfm each, fine bubble", "USABlueBook 75691, 0 to 6 cfm, 3/4 NPT", "NAT-208", "https://usabluebook.com/usabluebook-9-7-disc-diffuser-3-3-4-7-npt-epdm-mem-75691"),
 ("B-03", "Moving-bed carriers", "K1 class, virgin HDPE, 9 mm or larger", round(P.FILL*R["V2"]*P.GAL/1000*FT3, 1), "ft³", None, "At least 500 m²/m³ protected area, density 0.94 to 0.97, no piece under 9 mm", "Any carrier with the same protected area, approved before the test", "Calculations, aeration", ""),
 ("B-04a", "Riser 24 x 12 in", "Polylok 3008-R12", 4, "ea", 109, "Fits 24 in opening; one per access at 12 in cover", "Tuf-Tite 24 x 12", "NAT-301", S+"septic-parts/septic-tank-risers/build-a-24-riser-kit"),
 ("B-04b", "Heavy duty lid 24 in", "Polylok 3008-WEST", 4, "ea", 80, "Locked with tamper-resistant screws, 2 in above grade", "Tuf-Tite 24 in lid", "NAT-301", S+"septic-parts/septic-tank-risers/build-a-24-riser-kit"),
 ("B-04c", "Safety screen 24 in", "Polylok 3008-SS", 4, "ea", 34.5, "Oklahoma requires a second barrier under the lid", "Tuf-Tite safety pan", "NAT-301", S+"septic-parts/septic-tank-risers/build-a-24-riser-kit"),
 ("B-04d", "Tank adapter ring 24 in round", "Polylok 3009-RTR24", 4, "ea", 48.5, "Cast in or bolted to the slab", "Tuf-Tite adapter ring", "NAT-103, PT-103", S+"septic-parts/septic-tank-risers/build-a-24-riser-kit"),
 ("B-05", "Cleanout riser and locking cap 6 in", "6 in PVC or HDPE", 2, "ea", None, "CO-1 inlet, CO-2 chlorinator", "Any 6 in SDR 35 pipe with locking plug", "NAT-001", ""),
 ("B-06", "Effluent filter 1/16 in", "Polylok PL-122", 1, "ea", 90, "Rated at or above 500 gpd, pulls out through MH-3", "Zabel A100 class, check fit", "NAT-203", S),
 ("B-07", "Tablet chlorinator", "Norweco Bio-Dynamic LF1000", 1, "ea", 163.17, "Certified disinfection device, 4 in, up to 1,500 gpd. Spray systems only", "Any device certified to NSF/ANSI 385", "NAT-001", S),
 ("B-08", "Effluent pump 1/2 hp bottom suction", "Franklin 20C1-05P4-2W115", 1, "ea", 350, "20 gpm at 150 ft, 115 V, 10 A", "Any 20 gpm 1/2 hp bottom-suction pump, 115 V", "PT-101", S),
 ("B-09", "Butyl rope 1 x 1/2 in, 20 ft roll", "ASTM C990", "=ROUNDUP(%.1f/20,0)" % ((2*2*(P.LO+P.WO)+2*2*(P.LPO+P.WO))/304.8+4), "roll", 14.95, "Two rows round each slab joint", "Any ASTM C990 butyl", "NAT-103, PT-103. Size not shown on the store page: check", S+"septic-parts/septic-tank-risers/build-a-24-riser-kit"),
 ("B-10", "Cast-in flexible pipe boot 4 in", "ASTM C1644", 5, "ea", None, "NAT-500 inlet, transfer, outlet; pump tank inlet; one spare", "Polylok or Press-Seal cast-in seal", "NAT-101, PT-101", ""),
 ("B-11", "Swivel lift anchor 8 ton + 4 ton inserts", "Dayton Superior or MeadowBurke", 1, "set", None, "2 at the turning point, 4 in the rim, 4 x 2 ton per slab", "By the lift plan", "T-001, NAT-103", ""),
 ("B-12", "M10 316 stainless screw, washer, insert", "-", 10, "set", None, "4 for the screen, 6 for the downcomer", "3/8-16 316 stainless", "NAT-205", ""),
 ("E-CP1", "Control panel to E-001", "UL 508A shop build", 1, "ea", None, "Timer, low air, high water and half-full alarms, mute, pump override", "SPI BIO-C 50B003 ($419) has no low-air alarm: PS1, K1 and K3 must be added", "E-001, E-002", S+"septic-parts/aerobic-system-parts/clearstream/50b003_bio-c-single-light-control-panel-for-aerobic-treatment-systems"),
 ("FS1-3", "Control float, narrow angle, 20 ft", "Alderon Altra 2001108", 3, "ea", 59, "Normally open, control duty", "SJE Pilot 20A609", "E-001", S+"septic-parts/float-switches/control-duty-floats/2001108_alderon-altra-control-duty-mechanical-float-switch-with-20-cord"),
 ("B-13", "PVC pipe, fittings, valves, cement", "Sch 40, per the piece lists", 1, "lot", None, "Cut lists on NAT-203, 208, 210 and PT-101", "-", "Piece lists", ""),
 ("B-14", "Vented pump housing", "HDPE, to suit B-01", 1, "ea", None, "Keeps rain off, free air flow", "-", "NAT-301", ""),
 ("B-15", "Wastewater chlorine tablets", "Calcium hypochlorite, EPA registered", 1, "pail", None, "Start-up fill. Never pool tablets", "-", "NAT-301", ""),
]
rows = []
for i, b in enumerate(B, 5):
    t, n, mk, q, u, usd, need, alt, src, url = b
    rows.append([t, n, mk, q, u, usd, f'=IF(F{i}="","quote needed",D{i}*F{i})', need, alt, src, url])
e = 4+len(rows)
w = tab("Bought parts", "Bought parts, one system", "Prices are web list prices seen 2026-12-22, before volume discount, freight and tax. Yellow = no public price found, quote needed. Confirm stock when ordering.",
    [("Tag", 9), ("Part", 30), ("Maker and number", 30), ("Qty", 8), ("Unit", 7), ("USD each", 11), ("USD total", 13), ("Must meet", 42), ("Alternate", 40), ("Qty comes from", 24), ("Source", 34)], rows)
for i in range(5, e+1):
    w.cell(i, 6).number_format = w.cell(i, 7).number_format = "#,##0.00"; w.cell(i, 6).font = INP
    if w.cell(i, 6).value is None: w.cell(i, 6).fill = OPEN; w.cell(i, 7).fill = OPEN
buy = f"'Bought parts'!G5:G{e}"; bp = f"'Bought parts'!F5:F{e}"

# ---- forms
f = []; CD = P.H
for no, use, l, wd in forms.CORES: f.append([no, f"Core: {use}", 1, "A36 1/4 in skin, C4x5.4 rings, 2 in Sch 40 struts", round(forms.kg_core(l, wd)*2.20462), "T-101"])
C5 = 6.7*1.48816; B_ = P.LO-P.LPO
def panel(b): return (b*(CD+P.TF)*forms.SKIN*7.85e-6) + (round(b/305)+1)*CD/1000*C5
for nm, b in (("Jacket panel A, side", P.LPO), ("Jacket panel B, side", B_), ("Jacket end panel", P.WO)): f.append(["T-102", nm, 2, "A36 1/4 in skin, C5x6.7 ribs", round(panel(b)*2.20462), "T-102"])
dk = (4104, 2427)
f.append(["T-102", "Deck plate 3/8 in", 1, "A36", round(dk[0]*dk[1]*9.525*7.85e-6*2.20462), "T-102"]); f.append(["T-102", "Deck beam W6x9, 95.6 in", 7, "A992", round(dk[1]/304.8*9), "T-102"])
f.append(["-", "Slab edge forms, two sizes", 2, "5 in deep edge form on a flat bed, 134 x 68 and 97 x 68 in inside, 24 in and 6 in block-outs", None, "NAT-103, PT-103"])
f = [[*x[:5], f'=IF(E{i}="","",C{i}*E{i})', x[5]] for i, x in enumerate(f, 5)]
f.append(["", "TOTAL steel, estimated", None, "", None, f"=SUM(F5:F{4+len(f)})", ""])
w = tab("Forms", "Casting forms, one set (makes both tanks)", "Weights are estimates from plate and section sizes, before welds, gussets, flanges and waste. Ask a form builder to quote from T-001, T-101 and T-102.",
    [("Drawing", 11), ("Part", 32), ("Qty", 7), ("Material", 52), ("lb each", 11), ("lb total", 11), ("Sheet", 18)], f)
for i in range(5, 5+len(f)): w.cell(i, 6).number_format = "#,##0"; w.cell(i, 5).number_format = "#,##0"
w.cell(4+len(f), 2).font = w.cell(4+len(f), 6).font = Font(bold=True)

# ---- wires
wr = list(csv.reader(open(ROOT/"electrical/wire-list.csv")))[1:]
tab("Wire list", "Wire list, control panel E-CP1", "Same list as sheet E-002.", [("Wire", 8), ("From", 20), ("To", 28), ("AWG", 8), ("Colour", 9), ("Use", 48)], [[int(c) if k == 3 else c for k, c in enumerate(x)] for x in wr])

# ---- summary, first
w = wb.create_sheet("Summary", 0); w.column_dimensions["A"].width = 58; w.column_dimensions["B"].width = 16; w.column_dimensions["C"].width = 70
for rr in [["NAT-500 aerobic treatment system: parts and cost summary, rev A"], ["Noitavonne Manufacturing | NERO Design Studios | 2026-12-22 | PROTOTYPE, NOT YET CERTIFIED"], [], ["Item", "Value", "Note"],
    ["Bought parts with a known price, USD", f"=SUM({buy})", "Web list prices, one system. Not a full system cost."], ["Bought lines that still need a quote", f"=COUNTBLANK({bp})", "Yellow cells on Bought parts"],
    ["Concrete, grout and rebar entered so far, USD", f"=SUM({raw_total})", "Zero until your plant prices are typed in"], ["Material total so far, USD", "=B5+B7", "Grows as quotes are filled in. Leaves out labor, overhead, freight, excavation and the spray or drip field."],
    ["Concrete to order, yd³", "=SUM('Concrete and steel'!F5:F8)", "Both tanks, both slabs, 5 % waste"], ["Rebar to order, lb", f"='Concrete and steel'!F{n_raw+1}*0.668", "#4, 8 % waste"], ["Form steel, one set, lb", f"=Forms!F{4+len(f)}", "One-time cost, estimate"]]: w.append(rr)
w["A1"].font = Font(bold=True, size=14); w["A2"].font = Font(italic=True, color="555555")
for c in w[4]: c.font, c.fill = HF, HB
for i in range(5, 12): w.cell(i, 2).number_format = "#,##0.00" if i in (5, 7, 8, 9) else "#,##0"; w.cell(i, 3).alignment = Alignment(wrap_text=True, vertical="top")
w["A8"].font = w["B8"].font = Font(bold=True)
wb.properties.creator = "NERO Design Studios"; wb.properties.title = "NAT-500 parts and costs, rev A"
wb.save(ROOT/"bom/NAT-500-BOM.xlsx")
