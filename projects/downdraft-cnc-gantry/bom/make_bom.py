"""Bills of materials, purchase lists and cut lists for DDT-38 and DCG-38, straight from the part definitions and the
electrical netlists (one source: quantities are the placed instances in the model, or the stated qty for loose items).

  python bom/make_bom.py      -> bom/DDT-38-BOM.xlsx, bom/DCG-38-BOM.xlsx (+ .csv per sheet)
"""
import csv
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "design"), str(ROOT / "tools"), str(ROOT / "electrical")]
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill, Alignment  # noqa: E402
import table  # noqa: E402
import gantry  # noqa: E402
import fixtures  # noqa: E402
import build_ele as EL  # noqa: E402

ROUTE = {"SM": "Plasma cut on the 1300PL, form on the press brake", "MP": "Plasma / mill (see sheet)", "PR": "Saw on the AF50, drill (see sheet)"}
HEAD = Font(bold=True, color="FFFFFF")
FILL = PatternFill("solid", fgColor="37474F")


def qty(p):
    if p.kind == "BUY":
        return p.qty          # stated purchase qty (kits, spares and unplaced Y-drive items included)
    return len(p.place) or p.qty


def stock_size(p):
    if p.kind == "SM":
        f = p.flat()
        L, W = f["size"]
        return f"blank {L:.0f} x {W:.0f} x {p.t:.2f} mm", L * W / 1e6
    if p.kind == "MP":
        return f"blank {p.L + 6:.0f} x {p.W + 6:.0f} x {p.t:.1f} mm", (p.L + 6) * (p.W + 6) / 1e6
    if p.kind == "PR":
        return f"cut {p.length + 3:.0f} mm", (p.length + 3) / 1000
    return "", 0


def made_rows(parts):
    rows = []
    for p in parts:
        if p.kind == "BUY" or qty(p) == 0:
            continue
        st, _ = stock_size(p)
        m = p.mass()
        rows.append([p.pn, p.name, p.kind, qty(p), p.material, st, round(m, 2), round(m * qty(p), 2), p.process or ROUTE[p.kind], p.finish, p.sheet or p.pn, p.status])
    return rows


def buy_rows(parts):
    rows = []
    for p in parts:
        if p.kind != "BUY" or qty(p) == 0:
            continue
        u = p.unit_usd
        rows.append([p.pn, p.name, p.maker_pn, p.vendor, qty(p), u if u is not None else "quote", (u * qty(p)) if u is not None else "", "model placement" if p.place else "stated qty",
                     "Alternate allowed if marked 'class' / 'or equal': same fit dimensions and rating", "check at order"])
    return rows


def ele_rows(net):
    cnt = defaultdict(int)
    for t in net.devices:
        cnt[t] += 1
    rows = []
    for t, d in net.devices.items():
        if t.startswith(("DIN", "DUCT")) or t in ("M1", "M2", "M3", "M4", "M5", "M6", "E1", "U2", "U3", "U4", "U5"):
            continue           # motors, drivers, light are in the mechanical buy list
        rows.append([t, d["desc"], d["maker_pn"], d["loc"], 1, "quote", "", "electrical netlist", "Equivalent ratings only (UL listed)", "check at order"])
    wires = defaultdict(float)
    for w in net.wires:
        wires[(w["awg"], w["col"])] += 1
    for (awg, col), n in sorted(wires.items()):
        rows.append([f"WIRE-{awg}-{col}", f"MTW / TEW {awg} AWG {col}, stranded, 600 V", f"{awg} AWG MTW {col}", "panel", f"{max(10, round(n * 1.2))} m",
                     "quote", "", f"{int(n)} wires in the wire list x ~1 m avg + 20 %", "", "check at order"])
    return rows


def cut_list(parts):
    by = defaultdict(list)
    for p in parts:
        if p.kind == "PR" and qty(p):
            by[p.material].append((p.pn, p.length + 3, qty(p)))
    rows = []
    for mat, items in by.items():
        total = sum(L * q for _, L, q in items)
        bars = []
        for pn, L, q in sorted(items, key=lambda t: -t[1]):           # first-fit decreasing into 6.1 m (20 ft) bars
            for _ in range(q):
                for b in bars:
                    if b[0] + L + 3 <= 6096:
                        b[0] += L + 3; b[1].append(pn); break
                else:
                    bars.append([L + 3, [pn]])
        for pn, L, q in items:
            rows.append([mat, pn, round(L), q, ""])
        rows.append([mat, "TOTAL", round(total), "", f"{len(bars)} bars of 20 ft [6.1 m] (first-fit, 3 mm kerf)"])
    return rows


def sheet_list(parts):
    by = defaultdict(float)
    for p in parts:
        if p.kind in ("SM", "MP") and qty(p):
            _, a = stock_size(p)
            by[p.material] += a * qty(p)
    out = []
    for mat, a in by.items():
        sheets = a * 1.25 / (1.2192 * 2.4384)
        out.append([mat, round(a, 2), round(a * 10.764, 1), f"{max(1, round(sheets + 0.49))} sheets 4 x 8 ft (area + 25 % nest loss)"])
    return out


def write(name, tabs):
    wb = Workbook()
    wb.remove(wb.active)
    for title, head, rows in tabs:
        ws = wb.create_sheet(title[:31])
        ws.append(head)
        for c in ws[1]:
            c.font = HEAD; c.fill = FILL; c.alignment = Alignment(wrap_text=True)
        for r in rows:
            ws.append(r)
        for i, h in enumerate(head, 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = min(60, max(10, max([len(str(r[i - 1])) for r in rows] + [len(h)]) * 0.9))
        ws.freeze_panes = "A2"
        with open(HERE / f"{name}-{title.replace(' ', '_')}.csv", "w", newline="") as f:
            c = csv.writer(f); c.writerow(head); c.writerows(rows)
    wb.properties.creator = "NERO Design Studios"
    wb.properties.company = "Noitavonne Manufacturing"
    wb.save(HERE / f"{name}-BOM.xlsx")


H_MADE = ["Part", "Name", "Kind", "Qty", "Material", "Stock", "Mass ea kg", "Mass tot kg", "Route / process", "Finish", "Drawing", "Status"]
H_BUY = ["Part", "Name", "Maker part", "Vendor", "Qty", "Unit USD", "Ext USD", "Qty basis", "Alternates", "Stock"]
H_CUT = ["Material", "Part", "Cut length mm", "Qty", "Bars"]
H_SH = ["Material", "Area m²", "Area ft²", "Order"]

if __name__ == "__main__":
    tn = EL.table_net()
    gn = EL.gantry_net()
    T, G, F = table.PARTS, gantry.PARTS, fixtures.PARTS
    write("DDT-38", [("Made parts", H_MADE, made_rows(T)), ("Bought mechanical", H_BUY, buy_rows(T)), ("Electrical", H_BUY, ele_rows(tn)),
                     ("Cut list", H_CUT, cut_list(T)), ("Sheet stock", H_SH, sheet_list(T)),
                     ("Fixtures", H_MADE, made_rows([p for p in F if p.pn.startswith(("F03", "F04"))]) + [r[:4] + [""] * 8 for r in buy_rows([p for p in F if p.pn.startswith(("F03", "F04"))])])])
    write("DCG-38", [("Made parts", H_MADE, made_rows(G)), ("Bought mechanical", H_BUY, buy_rows(G)), ("Electrical", H_BUY, ele_rows(gn)),
                     ("Cut list", H_CUT, cut_list(G)), ("Sheet stock", H_SH, sheet_list(G)),
                     ("Fixtures", H_MADE, made_rows([p for p in F if p.pn.startswith(("F01", "F02"))]) + [r[:4] + [""] * 8 for r in buy_rows([p for p in F if p.pn.startswith(("F01", "F02"))])])])
    for nm, parts in (("DDT-38", T), ("DCG-38", G)):
        made = sum(r[7] for r in made_rows(parts))
        usd = sum(r[6] for r in buy_rows(parts) if isinstance(r[6], (int, float)))
        print(nm, "made parts", len(made_rows(parts)), f"{made:.0f} kg", "bought", len(buy_rows(parts)), f"${usd:,.0f} priced")
