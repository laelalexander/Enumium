"""Electrical sets, drawn from one netlist per machine so the schematics, the panel layout, the wire list sheet and the CSV always agree.

DDT-E01  table: power + 120 V control schematic (combination starter, control transformer, run interlock to the gantry)
DDT-E02  table: panel layout + wire list
DCG-E01  gantry: power distribution (disconnect, fuses, VFD, driver contactor, supplies)
DCG-E02  gantry: motion (Mesa 7I96S step/dir to the closed-loop drivers, motors)
DCG-E03  gantry: safety, I/O and spindle (PNOZ s4 E-stop, home sensors, VFD control + safe stop, table interlock)
DCG-E04  gantry: panel layout
DCG-E05  gantry: wire list

Wire number = the potential (node) number, NFPA 79 style: every wire on one node carries the same number.
Colours NFPA 79: BK = AC power, RD = AC control, BU = DC control +, WH/BU = DC common, OG = powered from another panel, GN/YE = PE.

  python electrical/build_ele.py
"""
import csv
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "design")]
import cairosvg  # noqa: E402
import mechsheet as ms  # noqa: E402
import branding as B  # noqa: E402
import params as P  # noqa: E402
from html import escape  # noqa: E402

DATE = "2026-12-07"
OUT = HERE / "out"
INK, BLU, GRY, RED = "#111", "#0d47a1", "#607d8b", "#b00020"
COLHEX = {"BK": "#111", "RD": "#c62828", "BU": "#1565c0", "WH/BU": "#5c8fd6", "OG": "#ef6c00", "GN/YE": "#2e7d32", "BN": "#6d4c41", "VT": "#6a1b9a", "GY": "#757575"}
PIN_DY = 30


# ------------------------------------------------------------------------------------------------ block + wire renderer
class Blk:
    def __init__(self, tag, title, x, y, w, left=(), right=(), sub=(), spec="", top_pad=58):
        self.tag, self.title, self.x, self.y, self.w = tag, title, x, y, w
        self.left, self.right, self.sub, self.spec = list(left), list(right), list(sub), spec
        self.top_pad = max(top_pad, 62) + 15 * len(self.sub)
        n = max(len(self.left), len(self.right), 1)
        self.h = self.top_pad + n * PIN_DY + 6

    def pin(self, name):
        if name in self.left:
            i = self.left.index(name)
            return self.x, self.y + self.top_pad + i * PIN_DY, -1
        if name in self.right:
            i = self.right.index(name)
            return self.x + self.w, self.y + self.top_pad + i * PIN_DY, 1
        raise KeyError(f"{self.tag} has no pin {name}")

    def draw(self, S):
        S.add(f'<rect x="{self.x}" y="{self.y}" width="{self.w}" height="{self.h}" fill="#fff" stroke="{INK}" stroke-width="1.8"/>')
        S.add(f'<text x="{self.x + 8}" y="{self.y + 22}" font-size="17" font-weight="bold">{escape(self.tag)}</text>')
        S.add(f'<text x="{self.x + 8}" y="{self.y + 42}" font-size="14" fill="{GRY}">{escape(self.title[:int(self.w / 7.6)])}</text>')
        for i, s in enumerate(self.sub):
            S.add(f'<text x="{self.x + 8}" y="{self.y + 58 + 15 * i}" font-size="14" fill="{GRY}">{escape(s[:int(self.w / 7.6)])}</text>')
        for side, pins in ((-1, self.left), (1, self.right)):
            for p in pins:
                x, y, _ = self.pin(p)
                S.add(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#fff" stroke="{INK}" stroke-width="1.3"/>')
                S.add(f'<text x="{x + (9 if side < 0 else -9)}" y="{y + 5}" font-size="14" text-anchor="{"start" if side < 0 else "end"}">{escape(p)}</text>')


class Net:
    """one machine: blocks per sheet + wires (no, (tag, pin), (tag, pin), awg, colour, function, sheet)."""

    def __init__(self, machine):
        self.machine = machine
        self.blocks = {}        # tag -> {sheet: Blk}
        self.wires = []
        self.devices = {}       # tag -> dict(desc, maker_pn, w, h, loc)

    def dev(self, tag, desc, maker_pn, w=0, h=0, loc="panel"):
        self.devices[tag] = dict(desc=desc, maker_pn=maker_pn, w=w, h=h, loc=loc)

    def blk(self, sheet, b):
        self.blocks.setdefault(sheet, {})[b.tag] = b
        return b

    def w(self, sheet, no, a, b, awg, col, func, lane=None):
        self.wires.append(dict(sheet=sheet, no=no, a=a, b=b, awg=awg, col=col, func=func, lane=lane))


def draw_wires(S, net, sheet):
    blocks = net.blocks[sheet]
    lanes = {}
    for k, wr in enumerate(x for x in net.wires if x["sheet"] == sheet):
        ba, bb = blocks[wr["a"][0]], blocks[wr["b"][0]]
        x1, y1, s1 = ba.pin(wr["a"][1])
        x2, y2, s2 = bb.pin(wr["b"][1])
        col = COLHEX.get(wr["col"], INK)
        if wr["lane"] is not None:
            mx = wr["lane"]
        elif s1 != s2:          # facing pins: vertical lane in the gap, one lane per wire leaving this block side
            key = (ba.tag, s1)
            n = lanes.get(key, 0); lanes[key] = n + 1
            mx = x1 + s1 * (24 + 13 * (n % 14))
        else:                    # same side: loop out past both
            key = ("same", s1)
            n = lanes.get(key, 0); lanes[key] = n + 1
            mx = (max(x1, x2) if s1 > 0 else min(x1, x2)) + s1 * (24 + 13 * (n % 14))
        d = f"M{x1},{y1} L{mx},{y1} L{mx},{y2} L{x2},{y2}"
        S.add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{2.2 if wr["awg"] <= 14 else 1.5}" stroke-linejoin="round"/>')
        lx = x1 + s1 * 8
        S.add(f'<text x="{lx}" y="{y1 - 5}" font-size="14" text-anchor="{"start" if s1 > 0 else "end"}" fill="{BLU}">{escape(wr["no"])}</text>')
        if abs(y2 - y1) > 1 or True:
            S.add(f'<text x="{x2 + s2 * 8}" y="{y2 - 5}" font-size="14" text-anchor="{"start" if s2 > 0 else "end"}" fill="{BLU}">{escape(wr["no"])}</text>')


def sheet(net, number, title, sub, sheet_no):
    proj = {"ddt": "DDT-38 downdraft table · built in house · rev A", "dcg": "DCG-38 CNC router gantry for the DDT-38 table · rev A"}[net.machine]
    return ms.Sheet(title=title, number=number, project=proj, material="-", finish="-", mass="-", qty="1", sheet=sheet_no, date=DATE,
                    scale="NONE", tol="WIRING TO NFPA 79 / UL 508A · WIRE NUMBERS = NODE NUMBERS · COLOURS PER LEGEND")


def legend(S, x, y):
    rows = [["BK", "AC power"], ["RD", "AC control (120 V)"], ["BU", "DC control +"], ["WH/BU", "DC common (0 V)"],
            ["OG", "Powered from the other panel (stays live with this disconnect off)"], ["GN/YE", "Protective earth"], ["VT", "Signal pair (step/dir, analog)"]]
    S.table(x, y, [("COLOUR", 110), ("USE", 560)], rows, title="WIRE COLOURS (NFPA 79)", fs=14, rh=26)


def render_blocks(S, net, sheet_id):
    for b in net.blocks[sheet_id].values():
        b.draw(S)
    draw_wires(S, net, sheet_id)


def save(S, d, name, index, num, title):
    d.mkdir(parents=True, exist_ok=True)
    svg = S.svg()
    bad = B.check_branding(svg)
    if bad:
        raise SystemExit(f"branding: {name} {bad}")
    (d / f"{name}.svg").write_text(svg)
    cairosvg.svg2pdf(bytestring=svg.encode(), write_to=str(d / f"{name}.pdf"))
    index.append((name, num, title))


def wire_rows(net):
    rows = []
    for i, w in enumerate(net.wires, 1):
        rows.append([i, w["no"], f'{w["a"][0]}:{w["a"][1]}', f'{w["b"][0]}:{w["b"][1]}', f'{w["awg"]} AWG [{AWG_MM2[w["awg"]]} mm²]', w["col"], w["func"], w["sheet"]])
    return rows


AWG_MM2 = {8: "8.4", 10: "5.3", 12: "3.3", 14: "2.1", 16: "1.3", 18: "0.82", 20: "0.52", 22: "0.33"}


def write_csv(net, path):
    with open(path, "w", newline="") as f:
        c = csv.writer(f)
        c.writerow(["line", "wire_no", "from", "to", "size", "colour", "function", "sheet"])
        c.writerows(wire_rows(net))
    with open(path.with_name(path.stem.replace("wire-list", "devices") + ".csv"), "w", newline="") as f:
        c = csv.writer(f)
        c.writerow(["tag", "description", "maker_part", "footprint_w_mm", "footprint_h_mm", "location"])
        for t, d in net.devices.items():
            c.writerow([t, d["desc"], d["maker_pn"], d["w"], d["h"], d["loc"]])


def wire_list_sheets(net, number, title, start_no, total, index, d):
    rows = wire_rows(net)
    per = 60
    cols = [("#", 46), ("WIRE", 90), ("FROM", 240), ("TO", 240), ("SIZE", 200), ("COL", 80), ("FUNCTION", 560), ("SHEET", 110)]
    chunks = [rows[i:i + per] for i in range(0, len(rows), per)] or [[]]
    for k, ch in enumerate(chunks):
        S = sheet(net, number, title, "", f"{start_no + k} of {total}")
        half = (len(ch) + 1) // 2 if len(ch) > 30 else len(ch)
        S.table(60, 120, cols, ch[:half], title=f"WIRE LIST ({len(rows)} wires; CSV alongside)", fs=14, rh=26)
        if ch[half:]:
            S.table(60 + 1640, 120, cols, ch[half:], title="WIRE LIST (cont.)", fs=14, rh=26)
        save(S, d, f"{number}-{start_no + k}" if len(chunks) > 1 else number, index, number, f"{title}{'' if len(chunks) == 1 else f' {k + 1}'}")


def panel_layout(net, S, x0, y0, W, H, scale, title, place):
    """place: {tag: (x_mm, y_mm)} on the back panel (origin top-left)."""
    s = scale
    S.add(f'<text x="{x0}" y="{y0 - 14}" font-size="20" font-weight="bold">{escape(title)}</text>')
    S.add(f'<rect x="{x0}" y="{y0}" width="{W * s}" height="{H * s}" fill="#f6f7f8" stroke="{INK}" stroke-width="2"/>')
    for tag, (x, y) in place.items():
        dv = net.devices[tag]
        if tag.startswith("DIN"):
            S.add(f'<rect x="{x0 + x * s}" y="{y0 + y * s}" width="{dv["w"] * s}" height="{dv["h"] * s}" fill="#cfd8dc" stroke="{GRY}"/>')
            continue
        if tag.startswith("DUCT"):
            S.add(f'<rect x="{x0 + x * s}" y="{y0 + y * s}" width="{dv["w"] * s}" height="{dv["h"] * s}" fill="#eceff1" stroke="{GRY}" stroke-dasharray="6,3"/>')
            continue
        S.add(f'<rect x="{x0 + x * s}" y="{y0 + y * s}" width="{dv["w"] * s}" height="{dv["h"] * s}" fill="#fff" stroke="{INK}" stroke-width="1.6"/>')
        S.add(f'<text x="{x0 + (x + dv["w"] / 2) * s}" y="{y0 + (y + dv["h"] / 2) * s + 6}" font-size="16" font-weight="bold" text-anchor="middle">{escape(tag)}</text>')
    # dims
    S.add(f'<line x1="{x0}" y1="{y0 + H * s + 30}" x2="{x0 + W * s}" y2="{y0 + H * s + 30}" stroke="{RED}"/>'
          f'<text x="{x0 + W * s / 2}" y="{y0 + H * s + 50}" font-size="15" fill="{RED}" text-anchor="middle">{W:.0f} [{W / 25.4:.2f}] BACK PANEL</text>'
          f'<text x="{x0 - 16}" y="{y0 + H * s / 2}" font-size="15" fill="{RED}" text-anchor="middle" transform="rotate(-90,{x0 - 16},{y0 + H * s / 2})">{H:.0f} [{H / 25.4:.2f}]</text>')


def device_table(net, S, x, y, title="DEVICE LIST"):
    rows = [[t, d["desc"], d["maker_pn"], d["loc"]] for t, d in net.devices.items() if not t.startswith(("DIN", "DUCT"))]
    S.table(x, y, [("TAG", 90), ("DESCRIPTION", 560), ("MAKER / PART NO.", 520), ("LOCATION", 150)], rows, title=title, fs=14, rh=26)


# ================================================================================================ TABLE (DDT)
def table_net():
    n = Net("ddt")
    nm = P.NAMEPLATE
    n.dev("Q0", "Supply disconnect (by the installer, lockable, within sight)", "Fused safety switch 30 A 600 V, Class J 20 A fuses", loc="wall")
    n.dev("Q1", "Motor starter protector 11-16 A, set 12.5 A (motor FLA 11.9 A)", "Siemens 3RV2021-4AA10 + aux 3RV2901-1E", 45, 97)
    n.dev("K1", "Contactor 17 A AC-3, 120 V AC coil + aux block 1NO+1NC", "Siemens 3RT2025-1AK60 + 3RH2911-1HA11", 45, 85)
    n.dev("FU1", "Transformer primary fuse 1 A Class CC (2 pole holder)", "Bussmann KTK-R-1 in CHCC2D", 36, 81)
    n.dev("T1", "Control transformer 150 VA 480/120 V", "Hammond PH150MQMJ", 92, 97)
    n.dev("FU3", "Control fuse 2 A Class CC", "Bussmann KTK-R-2 in CHCC1D", 18, 81)
    n.dev("XT", "Interface terminals to the DCG-38 gantry (4 pts) + PE", "Phoenix UT 4 x4 + UT 4-PE", 30, 60)
    n.dev("X1", "Field terminals (light, lamp, buttons)", "Phoenix UT 4 x8", 60, 60)
    n.dev("S1", "STOP push button, red, 1NC (enclosure door)", "Siemens 3SU1000-0AB20-0AA0 + 3SU1400-1AA10-1CA0", loc="door")
    n.dev("S2", "START push button, green, 1NO (enclosure door)", "Siemens 3SU1000-0AB40-0AA0 + 3SU1400-1AA10-1BA0", loc="door")
    n.dev("H1", "RUN pilot lamp, green, 120 V AC LED", "Siemens 3SU1001-6AA40-0AA0 + 3SU1401-1BG60-1AA0", loc="door")
    n.dev("S3", "Light switch, 2-position selector, 1NO", "Siemens 3SU1000-2BF60-0AA0 + 3SU1400-1AA10-1BA0", loc="door")
    n.dev("E1", "Hood light 120 V 40 W (DDT-B09)", "Lithonia FEM L48 (DDT-B09)", loc="hood")
    n.dev("M1", f"Blower motor {nm['motor_hp']} HP 460 V 3-ph, FLA 11.9 A (DDT-B04)", "WEG 01036ET3E215T-W22", loc="blower box")
    n.dev("DIN1", "DIN rail 35 x 7.5, 280 long", "", 280, 35)
    n.dev("DUCT1", "Wire duct 25 x 50", "Panduit G1X2LG6", 280, 25)
    n.dev("DUCT2", "Wire duct 25 x 50", "Panduit G1X2LG6", 280, 25)
    E1 = "DDT-E01"
    # power section (left half)
    n.blk(E1, Blk("SUP", "Supply 460 V 3-ph 60 Hz from Q0", 90, 160, 200, right=["L1", "L2", "L3", "PE"], sub=["Q0 by installer: 20 A Class J"]))
    n.blk(E1, Blk("Q1", "Motor starter protector", 420, 160, 200, left=["1", "3", "5"], right=["2", "4", "6"], sub=["set 12.5 A"]))
    n.blk(E1, Blk("K1", "Contactor (main poles)", 760, 160, 200, left=["1/L1", "3/L2", "5/L3"], right=["2/T1", "4/T2", "6/T3"]))
    n.blk(E1, Blk("M1", "Blower motor 10 HP 460 V", 1100, 160, 210, left=["U1", "V1", "W1", "PE"], sub=["FLA 11.9 A, 3505 rpm"]))
    n.blk(E1, Blk("FU1", "Primary fuses 1 A CC", 420, 470, 200, left=["1", "3"], right=["2", "4"]))
    n.blk(E1, Blk("T1", "Control transformer 150 VA", 760, 470, 200, left=["H1", "H4"], right=["X1", "X2"], sub=["480 V: link H2-H3"]))
    n.blk(E1, Blk("FU3", "Control fuse 2 A CC", 1100, 470, 180, left=["1"], right=["2"]))
    n.blk(E1, Blk("PE", "PE bar in the enclosure", 90, 470, 200, right=["PE1", "PE2", "PE3"]))
    for no, a, b in (("L1", ("SUP", "L1"), ("Q1", "1")), ("L2", ("SUP", "L2"), ("Q1", "3")), ("L3", ("SUP", "L3"), ("Q1", "5"))):
        n.w(E1, no, a, b, 12, "BK", "Incoming supply")
    for no, a, b in (("1L1", ("Q1", "2"), ("K1", "1/L1")), ("1L2", ("Q1", "4"), ("K1", "3/L2")), ("1L3", ("Q1", "6"), ("K1", "5/L3"))):
        n.w(E1, no, a, b, 12, "BK", "Starter protector to contactor")
    for no, a, b in (("T1", ("K1", "2/T1"), ("M1", "U1")), ("T2", ("K1", "4/T2"), ("M1", "V1")), ("T3", ("K1", "6/T3"), ("M1", "W1"))):
        n.w(E1, no, a, b, 12, "BK", "Motor leads (12 AWG 4c + PE SOOW in LFMC)")
    n.w(E1, "PE", ("SUP", "PE"), ("PE", "PE1"), 12, "GN/YE", "Supply earth to PE bar", lane=330)
    n.w(E1, "PE", ("PE", "PE2"), ("M1", "PE"), 12, "GN/YE", "Motor earth", lane=345)
    n.w(E1, "1L1", ("Q1", "2"), ("FU1", "1"), 14, "BK", "Transformer primary tap", lane=650)
    n.w(E1, "1L2", ("Q1", "4"), ("FU1", "3"), 14, "BK", "Transformer primary tap", lane=665)
    n.w(E1, "H1", ("FU1", "2"), ("T1", "H1"), 14, "BK", "Transformer primary")
    n.w(E1, "H4", ("FU1", "4"), ("T1", "H4"), 14, "BK", "Transformer primary")
    n.w(E1, "100", ("T1", "X1"), ("FU3", "1"), 16, "RD", "120 V control, before fuse")
    n.w(E1, "0", ("T1", "X2"), ("PE", "PE3"), 16, "GN/YE", "X2 grounded (NFPA 79 7.2.4)", lane=990)
    # control ladder (right half) drawn as blocks in rungs
    L = 1500
    n.blk(E1, Blk("FU3B", "(FU3 out = 101)", L, 160, 160, right=["101"], top_pad=40))
    n.blk(E1, Blk("S1", "STOP, red, NC", L + 280, 140, 160, left=["11"], right=["12"], top_pad=40))
    n.blk(E1, Blk("S2", "START, green, NO", L + 560, 140, 160, left=["13"], right=["14"], top_pad=40))
    n.blk(E1, Blk("K1A", "K1 seal-in", L + 560, 260, 160, left=["13"], right=["14"], top_pad=40))
    n.blk(E1, Blk("XTR", "Remote start (gantry K3)", L + 560, 380, 200, left=["XT:3"], right=["XT:4"], top_pad=40))
    n.blk(E1, Blk("K1C", "K1 coil 120 V", L + 880, 140, 150, left=["A1"], right=["A2"], top_pad=40))
    n.blk(E1, Blk("H1", "RUN lamp green", L + 880, 260, 150, left=["X1"], right=["X2"], top_pad=40))
    n.blk(E1, Blk("S3", "Light switch", L + 280, 500, 160, left=["13"], right=["14"], top_pad=40))
    n.blk(E1, Blk("E1", "Hood light 40 W", L + 880, 500, 150, left=["L"], right=["N"], top_pad=40))
    n.blk(E1, Blk("K1B", "K1 aux 23-24 (aux block)", L + 280, 640, 200, left=["23"], right=["24"], top_pad=40))
    n.blk(E1, Blk("XTI", "To gantry: downdraft running", L + 880, 640, 240, left=["XT:1"], right=["XT:2"], top_pad=40))
    n.blk(E1, Blk("N", "Control common (0)", L + 1200, 160, 150, left=["N1", "N2", "N3", "N4"], top_pad=40))
    n.w(E1, "101", ("FU3B", "101"), ("S1", "11"), 16, "RD", "Control after FU3")
    n.w(E1, "102", ("S1", "12"), ("S2", "13"), 16, "RD", "Stop circuit")
    n.w(E1, "102", ("S2", "13"), ("K1A", "13"), 16, "RD", "Seal-in (parallel to START)", lane=L + 540)
    n.w(E1, "102", ("K1A", "13"), ("XTR", "XT:3"), 16, "RD", "Remote start from the gantry (parallel to START)", lane=L + 525)
    n.w(E1, "103", ("S2", "14"), ("K1C", "A1"), 16, "RD", "Contactor coil")
    n.w(E1, "103", ("K1A", "14"), ("S2", "14"), 16, "RD", "Seal-in return", lane=L + 745)
    n.w(E1, "103", ("XTR", "XT:4"), ("K1A", "14"), 16, "RD", "Remote start return", lane=L + 795)
    n.w(E1, "103", ("K1C", "A1"), ("H1", "X1"), 16, "RD", "RUN lamp", lane=L + 860)
    n.w(E1, "0", ("K1C", "A2"), ("N", "N1"), 16, "WH", "Coil common")
    n.w(E1, "0", ("H1", "X2"), ("N", "N2"), 16, "WH", "Lamp common")
    n.w(E1, "101", ("FU3B", "101"), ("S3", "13"), 16, "RD", "Light circuit", lane=L + 200)
    n.w(E1, "104", ("S3", "14"), ("E1", "L"), 16, "RD", "Hood light (16 AWG SJOOW to the hood)")
    n.w(E1, "0", ("E1", "N"), ("N", "N3"), 16, "WH", "Light common")
    n.w(E1, "201", ("XTI", "XT:1"), ("K1B", "23"), 18, "OG", "Gantry +24 V DC in, dry contact (powered from the gantry panel)", lane=L + 600)
    n.w(E1, "202", ("K1B", "24"), ("XTI", "XT:2"), 18, "OG", "Downdraft running to gantry IN6", lane=L + 620)
    n.dev("W20", "Interconnect cable table XT to gantry XT, 4 x 18 AWG + PE, shielded, oil-resistant", "Lapp ÖLFLEX CLASSIC 110 CY 5G1.0 (or equal)", loc="field")
    return n


def table_sheets():
    n = table_net()
    d = OUT / "ddt"
    idx = []
    S = sheet(n, "DDT-E01", "SCHEMATIC - POWER AND 120 V CONTROL", "", "1 of 1")
    S.text(90, 120, "POWER  460 V 3-ph 60 Hz, 11.8 A max (nameplate)", fs=20, bold=True)
    S.text(1500, 120, "CONTROL  120 V AC from T1 (X2 grounded)", fs=20, bold=True)
    render_blocks(S, n, "DDT-E01")
    S.notes(90, 900, 1300, [
        "Branch protection: Q1 (3RV2021-4AA10, Type E self-protected starter with the 3RV2928-1K line-side terminal when used without upstream fuses at 480 V) or the installer's 20 A Class J fused disconnect Q0.",
        "Set Q1 to 12.5 A (motor FLA 11.9 A x 1.05). Check the motor nameplate FLA before setting.",
        "Motor rotation: blower wheel must turn as the arrow on the inlet cone (backward-curved). Swap two leads at T1/T2 if wrong; never run the wheel backwards (airflow drops about 50 %).",
        "Control transformer: 480 V primary (link H2-H3 per the Hammond label), X2 bonded to PE.",
        "XT:1/XT:2 is a dry contact for the gantry (downdraft running). XT:3/XT:4 lets the gantry start the blower (K3 in the gantry panel). The STOP button always wins.",
        "Wires XT:1..4 are orange: they stay live from the gantry panel with this starter switched off."], title="NOTES", fs=14)
    legend(S, 1500, 900)
    save(S, d, "DDT-E01", idx, "DDT-E01", "Schematic power and 120 V control")
    S = sheet(n, "DDT-E02", "PANEL LAYOUT AND WIRE LIST - STARTER", "", "1 of 1")
    place = {"DUCT1": (10, 10), "Q1": (25, 45), "K1": (80, 45), "FU1": (135, 45), "FU3": (180, 45), "T1": (205, 45 + 100 - 97 + 10),
             "DIN1": (10, 150), "XT": (30, 140), "X1": (80, 140), "DUCT2": (10, 215)}
    n.devices["T1"]["h"] = 97
    panel_layout(n, S, 120, 160, 300, 250, 2.6, "BACK PANEL  12 x 10 in NEMA 12 enclosure (Hoffman A-12106CHNF, panel A-12P10)", place)
    S.text(120, 1000, "Door: S1 STOP, S2 START, H1 RUN, S3 LIGHT (22 mm), left to right at 60 mm pitch, 70 mm from the top.", fs=15)
    device_table(n, S, 120, 1060)
    rows = wire_rows(n)
    S.table(1100, 160, [("#", 46), ("WIRE", 70), ("FROM", 190), ("TO", 190), ("SIZE", 190), ("COL", 70), ("FUNCTION", 470), ("SHEET", 100)], rows,
            title=f"WIRE LIST ({len(rows)} wires; CSV DDT-E-wire-list.csv)", fs=14, rh=26)
    save(S, d, "DDT-E02", idx, "DDT-E02", "Panel layout and wire list")
    write_csv(n, d / "DDT-E-wire-list.csv")
    json.dump(idx, open(d / "index.json", "w"), indent=1)
    return n


# ================================================================================================ GANTRY (DCG)
def gantry_net():
    n = Net("dcg")
    D = n.dev
    D("Q0", "Main disconnect 40 A, 3 pole (2 used), door-interlocked lockable handle", "ABB OT40F3 + OHB45J6 handle + OXP6X290 shaft", 45, 90)
    D("F1", "VFD branch fuses Class J 25 A time-delay, 2 pole holder (check the WJ200 manual table for -022SF)", "Bussmann LPJ-25SP in JM60030-2CR", 55, 110)
    D("F2", "Driver supplies fuses Class CC 10 A time-delay, 2 pole", "Bussmann LP-CC-10 in CHCC2D", 36, 81)
    D("F3", "Control supplies fuses Class CC 3 A, 2 pole", "Bussmann KTK-R-3 in CHCC2D", 36, 81)
    D("KM1", "Driver power contactor 9 A, 24 V DC coil (opened by the safety relay)", "Siemens 3RT2016-1BB41", 45, 70)
    D("U1", "Spindle inverter 2.2 kW 1-ph 240 V in, 0-400 Hz out, safe stop GS1/GS2", "Hitachi WJ200-022SF", 140, 128)
    D("PS1", "24 V DC 120 W supply (I/O, safety, sensors, pump)", "Mean Well SDR-120-24", 40, 125)
    D("PS2", "5 V DC 15 W supply (7I96S logic, P4)", "Mean Well HDR-15-5", 18, 90)
    D("PS3", "70 V DC 1000 VA linear supply (3 x CL86T), 240 V primary", "Antek PS-10N70R5 (or equal)", 220, 160)
    D("PS4", "48 V DC 240 W supply (CL57T Z)", "Mean Well SDR-240-48", 63, 125)
    D("A1", "Ethernet motion/I-O card: 5 step/dir, 11 inputs, 6 SSR outputs, spindle analog", "Mesa 7I96S", 100, 160)
    D("U2", "Closed-loop driver X1 (front pinion)", "StepperOnline CL86T-V41", 52, 151)
    D("U3", "Closed-loop driver X2 (rear pinion)", "StepperOnline CL86T-V41", 52, 151)
    D("U4", "Closed-loop driver Y", "StepperOnline CL86T-V41", 52, 151)
    D("U5", "Closed-loop driver Z", "StepperOnline CL57T-V41", 40, 118)
    D("K10", "Safety relay, dual channel E-stop, 3 NO + Y32 status, 24 V DC", "Pilz PNOZ s4 24VDC 3n/o 1n/c (750104)", 23, 100)
    D("K2", "Interface relay: spindle coolant pump, 24 V DC coil, with diode", "Finder 38.51.7.024.0050 + 093.01 module", 7, 90)
    D("K3", "Interface relay: downdraft remote start, 24 V DC coil", "Finder 38.51.7.024.0050", 7, 90)
    D("X1", "Terminal strip: +24 V / 0 V distribution, field I/O", "Phoenix UT 2.5 x30 + bridges FBS", 160, 50)
    D("XT", "Interface terminals to the DDT-38 starter", "Phoenix UT 4 x4 + PE", 30, 50)
    D("PE", "PE bar", "Phoenix PE bar 12 way", 120, 20)
    D("S1", "E-stop, panel door, 2 NC, mushroom 40 mm twist release", "Siemens 3SU1150-1HB20-1CH0", loc="door")
    D("S2", "E-stop, gantry pendant, 2 NC", "Siemens 3SU1851-0NB00-2AA2 (1-hole enclosure, 2 NC)", loc="gantry")
    D("S3", "RESET push button, blue, 1 NO", "Siemens 3SU1000-0AB50-0AA0 + 3SU1400-1AA10-1BA0", loc="door")
    D("B1", "X1 home, inductive 8 mm PNP NO, 24 V, M12", "Omron E2E-X2ME1-Z 2M (PNP: E2E-X2MF1)", loc="gantry")
    D("B2", "X2 home (squaring), inductive PNP NO", "Omron E2E-X2MF1", loc="gantry")
    D("B3", "Y home, inductive PNP NO", "Omron E2E-X2MF1", loc="gantry")
    D("B4", "Z home, inductive PNP NO", "Omron E2E-X2MF1", loc="gantry")
    D("B5", "Spindle coolant flow switch, NO, closes above 0.5 L/min", "Gems FS-380 class (verify flow)", loc="gantry")
    D("B6", "Tool length setter, NO contact", "Tool setter with NO contact, 24 V rated", loc="table")
    D("M2", "Spindle 2.2 kW 220 V 400 Hz (DCG-B10)", "GDZ-80-2.2 class", loc="gantry")
    D("M3", "X1 motor NEMA 34 closed loop", "34HS59-6004D-E1000", loc="gantry")
    D("M4", "X2 motor NEMA 34 closed loop", "34HS59-6004D-E1000", loc="gantry")
    D("M5", "Y motor NEMA 34 closed loop", "34HS59-6004D-E1000", loc="gantry")
    D("M6", "Z motor NEMA 23 closed loop", "23HS45-4204D-E1000", loc="gantry")
    D("M7", "Spindle coolant pump 24 V DC", "24 V DC brushless pump, 6-10 L/min (TOPSFLO TL-B10 class)", loc="gantry")
    D("DIN1", "DIN rail", "", 470, 35)
    D("DIN2", "DIN rail", "", 470, 35)
    D("DUCT1", "Wire duct 25 x 60", "Panduit G1X2.5LG6", 470, 25)
    D("DUCT2", "Wire duct 25 x 60", "Panduit G1X2.5LG6", 470, 25)
    D("DUCT3", "Wire duct 25 x 60", "Panduit G1X2.5LG6", 470, 25)

    # ---------------------------------------------------------------- E01 power
    E = "DCG-E01"
    n.blk(E, Blk("SUP", "Supply 240 V 1-ph 60 Hz, 30 A branch", 80, 150, 210, right=["L1", "L2", "PE"], sub=["cord or hard-wired"]))
    n.blk(E, Blk("Q0", "Main disconnect", 400, 150, 180, left=["1", "3"], right=["2", "4"]))
    n.blk(E, Blk("F1", "VFD fuses 25 A J", 760, 150, 180, left=["1", "3"], right=["2", "4"]))
    n.blk(E, Blk("U1", "Spindle VFD WJ200-022SF", 1120, 150, 230, left=["L1", "N", "PE"], right=["U/T1", "V/T2", "W/T3", "PE2"]))
    n.blk(E, Blk("M2", "Spindle 2.2 kW 400 Hz", 1600, 150, 200, left=["U", "V", "W", "PE"], sub=["shielded 4c 14 AWG"]))
    n.blk(E, Blk("F2", "Driver supply fuses 10 A", 760, 420, 180, left=["1", "3"], right=["2", "4"]))
    n.blk(E, Blk("KM1", "Driver power contactor", 1120, 420, 200, left=["1/L1", "3/L2"], right=["2/T1", "4/T2"]))
    n.blk(E, Blk("PS3", "70 V DC linear (CL86T x3)", 1600, 420, 220, left=["P1", "P2", "PE"], right=["+70", "0V"]))
    n.blk(E, Blk("PS4", "48 V DC (CL57T)", 1600, 640, 220, left=["L", "N", "PE"], right=["+48", "-V"]))
    n.blk(E, Blk("F3", "Control supply fuses 3 A", 760, 860, 180, left=["1", "3"], right=["2", "4"]))
    n.blk(E, Blk("PS1", "24 V DC 120 W", 1120, 860, 200, left=["L", "N", "PE"], right=["+V", "-V"]))
    n.blk(E, Blk("PS2", "5 V DC 15 W", 1120, 1080, 200, left=["L", "N"], right=["+V", "-V"]))
    n.blk(E, Blk("X1P", "X1 +24 / 0 V distribution", 1600, 860, 240, left=["+24.1", "0V.1"], sub=["bridged: +24.1-.10, 0V.1-.10"]))
    n.blk(E, Blk("A1P", "7I96S P4 logic power", 1600, 1080, 220, left=["+5V", "GND"]))
    n.blk(E, Blk("PE", "PE bar", 80, 600, 200, right=["PE1", "PE2", "PE3", "PE4", "PE5", "PE6"]))
    n.w(E, "L1", ("SUP", "L1"), ("Q0", "1"), 10, "BK", "Incoming supply")
    n.w(E, "L2", ("SUP", "L2"), ("Q0", "3"), 10, "BK", "Incoming supply")
    for no, pin in (("1L1", "2"), ("1L2", "4")):
        n.w(E, no, ("Q0", pin), ("F1", "1" if pin == "2" else "3"), 10, "BK", "Main bus to VFD fuses")
    n.w(E, "1L1", ("Q0", "2"), ("F2", "1"), 14, "BK", "Main bus to driver supply fuses", lane=680)
    n.w(E, "1L2", ("Q0", "4"), ("F2", "3"), 14, "BK", "Main bus to driver supply fuses", lane=695)
    n.w(E, "1L1", ("Q0", "2"), ("F3", "1"), 14, "BK", "Main bus to control fuses", lane=710)
    n.w(E, "1L2", ("Q0", "4"), ("F3", "3"), 14, "BK", "Main bus to control fuses", lane=725)
    n.w(E, "2L1", ("F1", "2"), ("U1", "L1"), 10, "BK", "VFD input")
    n.w(E, "2L2", ("F1", "4"), ("U1", "N"), 10, "BK", "VFD input (second hot on the N terminal)")
    for no, a, b in (("U", "U/T1", "U"), ("V", "V/T2", "V"), ("W", "W/T3", "W")):
        n.w(E, f"SP-{no}", ("U1", a), ("M2", b), 14, "BK", "Spindle cable, shielded 4c, shield to PE both ends (360° glands)")
    n.w(E, "PE", ("U1", "PE2"), ("M2", "PE"), 14, "GN/YE", "Spindle earth")
    n.w(E, "3L1", ("F2", "2"), ("KM1", "1/L1"), 14, "BK", "To driver contactor")
    n.w(E, "3L2", ("F2", "4"), ("KM1", "3/L2"), 14, "BK", "To driver contactor")
    n.w(E, "4L1", ("KM1", "2/T1"), ("PS3", "P1"), 14, "BK", "70 V supply primary")
    n.w(E, "4L2", ("KM1", "4/T2"), ("PS3", "P2"), 14, "BK", "70 V supply primary")
    n.w(E, "4L1", ("KM1", "2/T1"), ("PS4", "L"), 16, "BK", "48 V supply", lane=1400)
    n.w(E, "4L2", ("KM1", "4/T2"), ("PS4", "N"), 16, "BK", "48 V supply", lane=1415)
    n.w(E, "5L1", ("F3", "2"), ("PS1", "L"), 16, "BK", "24 V supply")
    n.w(E, "5L2", ("F3", "4"), ("PS1", "N"), 16, "BK", "24 V supply")
    n.w(E, "5L1", ("F3", "2"), ("PS2", "L"), 16, "BK", "5 V supply", lane=1040)
    n.w(E, "5L2", ("F3", "4"), ("PS2", "N"), 16, "BK", "5 V supply", lane=1055)
    n.w(E, "+24", ("PS1", "+V"), ("X1P", "+24.1"), 16, "BU", "24 V DC to distribution")
    n.w(E, "0V", ("PS1", "-V"), ("X1P", "0V.1"), 16, "WH/BU", "0 V to distribution")
    n.w(E, "+5", ("PS2", "+V"), ("A1P", "+5V"), 18, "BU", "7I96S logic +5 V (P4 only, never more than 5 V)")
    n.w(E, "GND5", ("PS2", "-V"), ("A1P", "GND"), 18, "WH/BU", "7I96S logic ground")
    n.w(E, "PE", ("SUP", "PE"), ("PE", "PE1"), 10, "GN/YE", "Supply earth", lane=330)
    n.w(E, "PE", ("PE", "PE2"), ("U1", "PE"), 10, "GN/YE", "VFD earth", lane=355)
    n.w(E, "PE", ("PE", "PE3"), ("PS3", "PE"), 14, "GN/YE", "70 V supply earth", lane=370)
    n.w(E, "PE", ("PE", "PE4"), ("PS4", "PE"), 14, "GN/YE", "48 V supply earth", lane=385)
    n.w(E, "PE", ("PE", "PE5"), ("PS1", "PE"), 14, "GN/YE", "24 V supply earth", lane=400)

    # ---------------------------------------------------------------- E02 motion
    E = "DCG-E02"
    tb1 = ["1 GND", "2 STEP0-", "3 STEP0+", "4 DIR0-", "5 DIR0+", "8 STEP1-", "9 STEP1+", "10 DIR1-", "11 DIR1+",
           "14 STEP2-", "15 STEP2+", "16 DIR2-", "17 DIR2+", "20 STEP3-", "21 STEP3+", "22 DIR3-", "23 DIR3+"]
    n.blk(E, Blk("A1", "Mesa 7I96S  TB1 step/dir (5 V differential)", 100, 150, 300, right=tb1))
    ys = [150, 450, 750, 1050]
    drv = [("U2", "X1  CL86T", "M3", "X1 NEMA 34"), ("U3", "X2  CL86T", "M4", "X2 NEMA 34"), ("U4", "Y  CL86T", "M5", "Y NEMA 34"), ("U5", "Z  CL57T", "M6", "Z NEMA 23")]
    for (u, t, m, mt), y in zip(drv, ys):
        n.blk(E, Blk(u, t, 900, y, 240, left=["PUL+", "PUL-", "DIR+", "DIR-", "ENA+", "ENA-"], right=["A+", "A-", "B+", "B-", "+Vdc", "GND"]))
        n.blk(E, Blk(m, mt, 1500, y, 220, left=["A+", "A-", "B+", "B-"], sub=["encoder: maker cable to driver ENC"]))
    for k, (u, *_r) in enumerate(drv):
        ax = ["X1", "X2", "Y", "Z"][k]
        n.w(E, f"S{k}+", ("A1", f"{[3, 9, 15, 21][k]} STEP{k}+"), (u, "PUL+"), 22, "VT", f"{ax} step + (twisted pair, shielded)")
        n.w(E, f"S{k}-", ("A1", f"{[2, 8, 14, 20][k]} STEP{k}-"), (u, "PUL-"), 22, "VT", f"{ax} step -")
        n.w(E, f"D{k}+", ("A1", f"{[5, 11, 17, 23][k]} DIR{k}+"), (u, "DIR+"), 22, "VT", f"{ax} dir +")
        n.w(E, f"D{k}-", ("A1", f"{[4, 10, 16, 22][k]} DIR{k}-"), (u, "DIR-"), 22, "VT", f"{ax} dir -")
        m = drv[k][2]
        for ph in ("A+", "A-", "B+", "B-"):
            n.w(E, f"{ax}-{ph}", (u, ph), (m, ph), 16, "BK", f"{ax} motor phase {ph} (4c 16 AWG shielded, chain-rated)")
    n.blk(E, Blk("PS3", "70 V DC", 1900, 300, 180, left=["+70.1", "+70.2", "+70.3", "0V.1", "0V.2", "0V.3"], sub=["(see DCG-E01)"]))
    n.blk(E, Blk("PS4", "48 V DC", 1900, 1050, 180, left=["+48", "-V"], sub=["(see DCG-E01)"]))
    for k, u in enumerate(["U2", "U3", "U4"]):
        n.w(E, "+70", (u, "+Vdc"), ("PS3", f"+70.{k + 1}"), 14, "BU", f"{u} power")
        n.w(E, "0V70", (u, "GND"), ("PS3", f"0V.{k + 1}"), 14, "WH/BU", f"{u} power return")
    n.w(E, "+48", ("U5", "+Vdc"), ("PS4", "+48"), 16, "BU", "U5 power")
    n.w(E, "0V48", ("U5", "GND"), ("PS4", "-V"), 16, "WH/BU", "U5 power return")
    # enable + alarm chain
    n.blk(E, Blk("A1O", "7I96S TB3 OUT2 (driver enable)", 100, 1000, 300, right=["14 OUT0+", "17 OUT2-", "18 OUT2+"], top_pad=40))
    n.blk(E, Blk("X1E", "X1 +24 / 0 V", 100, 1200, 220, right=["+24.3", "0V.3", "+24.4", "0V.4"], top_pad=40))
    n.w(E, "+24", ("X1E", "+24.3"), ("A1O", "18 OUT2+"), 18, "BU", "Enable supply", lane=470)
    for k, u in enumerate(["U2", "U3", "U4", "U5"]):
        n.w(E, "EN", ("A1O", "17 OUT2-"), (u, "ENA+"), 20, "BU", f"{u} enable (driver set to 24 V signal level)", lane=520 + 14 * k)
        n.w(E, "0V", (u, "ENA-"), ("X1E", "0V.3"), 20, "WH/BU", f"{u} enable return", lane=600 + 14 * k)

    # ---------------------------------------------------------------- E03 safety, I/O, spindle
    E = "DCG-E03"
    tb3 = ["1 IN0", "2 IN1", "3 IN2", "4 IN3", "5 IN4", "6 IN5", "7 IN6", "8 IN7", "9 IN8", "10 IN9", "12 IN COM",
           "13 OUT0-", "14 OUT0+", "15 OUT1-", "16 OUT1+", "19 OUT3-", "20 OUT3+"]
    n.blk(E, Blk("A1", "Mesa 7I96S  TB3 isolated I/O", 1400, 150, 300, left=tb3))
    n.blk(E, Blk("A1S", "Mesa 7I96S  TB2 spindle analog", 1400, 840, 300, left=["22 SPINDLE-", "23 SPINDLE OUT", "24 SPINDLE+"]))
    n.blk(E, Blk("X1", "X1 +24 / 0 V", 100, 150, 220, right=[f"+24.{i}" for i in range(5, 11)] + [f"0V.{i}" for i in range(5, 11)]))
    sens = [("B1", "X1 home", "1 IN0"), ("B2", "X2 home", "2 IN1"), ("B3", "Y home", "3 IN2"), ("B4", "Z home", "4 IN3")]
    for k, (b, t, inp) in enumerate(sens):
        n.blk(E, Blk(b, f"{t} PNP NO", 620, 150 + 120 * k, 200, left=["BN +", "BU -"], right=["BK out"], top_pad=40))
        n.w(E, "+24", ("X1", f"+24.{5 + (k // 2)}"), (b, "BN +"), 22, "BU", f"{b} supply (3-wire M12 cable, chain-rated)")
        n.w(E, "0V", ("X1", f"0V.{5 + (k // 2)}"), (b, "BU -"), 22, "WH/BU", f"{b} 0 V")
        n.w(E, f"I{k}", (b, "BK out"), ("A1", inp), 22, "BU", f"{t} to 7I96S {inp.split()[1]}")
    n.blk(E, Blk("K10", "Safety relay PNOZ s4", 620, 650, 260, left=["A1", "A2", "S11", "S12", "S21", "S22", "S33", "S34"],
                 right=["13", "14", "23", "24", "33", "34", "Y32"]))
    n.blk(E, Blk("S1", "E-stop panel 2NC", 100, 840, 200, right=["11", "12", "21", "22"], top_pad=40))
    n.blk(E, Blk("S2", "E-stop pendant 2NC", 100, 1040, 200, right=["11", "12", "21", "22"], top_pad=40))
    n.blk(E, Blk("S3", "RESET blue NO", 100, 1240, 200, right=["13", "14"], top_pad=40))
    n.w(E, "+24", ("X1", "+24.7"), ("K10", "A1"), 18, "BU", "Safety relay supply")
    n.w(E, "0V", ("X1", "0V.7"), ("K10", "A2"), 18, "WH/BU", "Safety relay 0 V")
    n.w(E, "ES1", ("K10", "S11"), ("S1", "11"), 18, "BU", "E-stop channel 1 out", lane=420)
    n.w(E, "ES2", ("S1", "12"), ("S2", "11"), 18, "BU", "Channel 1 series (pendant cable 4c)", lane=330)
    n.w(E, "ES3", ("S2", "12"), ("K10", "S12"), 18, "BU", "Channel 1 return", lane=435)
    n.w(E, "ES4", ("K10", "S21"), ("S1", "21"), 18, "BU", "E-stop channel 2 out", lane=450)
    n.w(E, "ES5", ("S1", "22"), ("S2", "21"), 18, "BU", "Channel 2 series", lane=345)
    n.w(E, "ES6", ("S2", "22"), ("K10", "S22"), 18, "BU", "Channel 2 return", lane=465)
    n.w(E, "RS1", ("K10", "S33"), ("S3", "13"), 18, "BU", "Monitored reset (falling edge)", lane=480)
    n.w(E, "RS2", ("S3", "14"), ("K10", "S34"), 18, "BU", "Reset return", lane=495)
    n.blk(E, Blk("KM1", "Driver contactor coil", 1050, 1180, 200, left=["A1", "A2"], top_pad=40))
    n.blk(E, Blk("U1", "VFD WJ200 control terminals", 2000, 650, 280, left=["P24", "GS1", "GS2", "1 FW", "L", "H", "O", "L (AN)", "AL0", "AL1"],
                 sub=["GS1/GS2 safe stop: set the SW1 switch ON"]))
    n.w(E, "+24", ("X1", "+24.8"), ("K10", "13"), 18, "BU", "Safety output 1 supply", lane=980)
    n.w(E, "KM", ("K10", "14"), ("KM1", "A1"), 18, "BU", "KM1 coil (drops the driver supplies on E-stop)")
    n.w(E, "0V", ("KM1", "A2"), ("X1", "0V.8"), 18, "WH/BU", "KM1 coil return", lane=1000)
    n.w(E, "P24", ("U1", "P24"), ("K10", "23"), 18, "BU", "VFD internal 24 V to safety output 2", lane=1900)
    n.w(E, "GS1", ("K10", "24"), ("U1", "GS1"), 18, "BU", "VFD safe stop input 1 (STO)")
    n.w(E, "P24", ("U1", "P24"), ("K10", "33"), 18, "BU", "VFD internal 24 V to safety output 3", lane=1915)
    n.w(E, "GS2", ("K10", "34"), ("U1", "GS2"), 18, "BU", "VFD safe stop input 2 (STO)")
    n.w(E, "I4", ("K10", "Y32"), ("A1", "5 IN4"), 18, "BU", "Safety chain OK to IN4")
    n.w(E, "FW", ("A1", "14 OUT0+"), ("U1", "1 FW"), 20, "BU", "Spindle run (OUT0 SSR across FW-L, sink logic)", lane=1880)
    n.w(E, "L", ("A1", "13 OUT0-"), ("U1", "L"), 20, "WH/BU", "VFD input common", lane=1865)
    n.w(E, "AN+", ("U1", "H"), ("A1S", "24 SPINDLE+"), 20, "VT", "VFD +10 V reference to the isolated analog", lane=1850)
    n.w(E, "AN", ("A1S", "23 SPINDLE OUT"), ("U1", "O"), 20, "VT", "Speed command 0-10 V (shielded pair)", lane=1835)
    n.w(E, "AN-", ("U1", "L (AN)"), ("A1S", "22 SPINDLE-"), 20, "VT", "Analog common", lane=1820)
    n.w(E, "+24", ("X1", "+24.9"), ("U1", "AL0"), 20, "BU", "VFD fault contact supply", lane=1960)
    n.w(E, "I5", ("U1", "AL1"), ("A1", "6 IN5"), 20, "BU", "VFD OK (contact closed = OK, set C036) to IN5", lane=1805)
    n.w(E, "0V", ("A1", "12 IN COM"), ("X1", "0V.9"), 20, "WH/BU", "Input common to 0 V (PNP sensors)", lane=1300)
    # pump, interlock, setter, flow
    n.blk(E, Blk("K2", "Pump relay", 2000, 150, 180, left=["A1", "A2"], right=["11", "14"], top_pad=40))
    n.blk(E, Blk("M7", "Coolant pump 24 V", 2500, 150, 180, left=["+", "-"], top_pad=40))
    n.blk(E, Blk("K3", "Downdraft start relay", 2000, 330, 180, left=["A1", "A2"], right=["11", "14"], top_pad=40))
    n.blk(E, Blk("XT", "XT to the DDT-38 starter (cable W20)", 2500, 330, 260, left=["XT:1", "XT:2", "XT:3", "XT:4"], top_pad=40))
    n.blk(E, Blk("B5", "Coolant flow switch", 620, 1380, 200, left=["1"], right=["2"], top_pad=40))
    n.blk(E, Blk("B6", "Tool setter NO", 1050, 1380, 200, left=["1"], right=["2"], top_pad=40))
    n.w(E, "+24", ("X1", "+24.10"), ("B5", "1"), 22, "BU", "Flow switch supply", lane=560)
    n.w(E, "I9", ("B5", "2"), ("A1", "10 IN9"), 22, "BU", "Coolant flowing to IN9 (spindle start inhibited without flow)", lane=1320)
    n.w(E, "+24", ("X1", "+24.10"), ("B6", "1"), 22, "BU", "Tool setter supply", lane=575)
    n.w(E, "I7", ("B6", "2"), ("A1", "8 IN7"), 22, "BU", "Tool setter to IN7", lane=1335)
    n.w(E, "+24", ("X1", "+24.6"), ("A1", "16 OUT1+"), 20, "BU", "OUT1 supply", lane=1350)
    n.w(E, "PMP", ("A1", "15 OUT1-"), ("K2", "A1"), 20, "BU", "Pump relay coil", lane=1760)
    n.w(E, "0V", ("K2", "A2"), ("X1", "0V.10"), 20, "WH/BU", "Pump relay return", lane=1745)
    n.w(E, "+24", ("X1", "+24.6"), ("K2", "11"), 18, "BU", "Pump supply", lane=1365)
    n.w(E, "PM+", ("K2", "14"), ("M7", "+"), 18, "BU", "Pump +24 V")
    n.w(E, "0V", ("M7", "-"), ("X1", "0V.10"), 18, "WH/BU", "Pump return", lane=2420)
    n.w(E, "+24", ("X1", "+24.8"), ("A1", "20 OUT3+"), 20, "BU", "OUT3 supply", lane=1380)
    n.w(E, "DDR", ("A1", "19 OUT3-"), ("K3", "A1"), 20, "BU", "Downdraft start relay coil (pulse 0.5 s from the M-code)", lane=1730)
    n.w(E, "0V", ("K3", "A2"), ("X1", "0V.9"), 20, "WH/BU", "Start relay return", lane=1715)
    n.w(E, "+24", ("X1", "+24.9"), ("XT", "XT:1"), 18, "OG", "+24 V to the table's K1 aux contact (W20)", lane=2440)
    n.w(E, "I6", ("XT", "XT:2"), ("A1", "7 IN6"), 18, "OG", "Downdraft running to IN6 (spindle interlock)", lane=1395)
    n.w(E, "102", ("K3", "14"), ("XT", "XT:3"), 18, "OG", "Remote start, dry contact to the table's START circuit (120 V AC, table side)")
    n.w(E, "103", ("K3", "11"), ("XT", "XT:4"), 18, "OG", "Remote start return", lane=2455)
    n.blk(E, Blk("CHN", "Driver alarm chain to IN8", 620, 1180, 260, left=["+24.4"], right=["U2..U5 ALM in series"], sub=["ALM+/ALM- of U2,U3,U4,U5 in series"], top_pad=40))
    n.w(E, "I8", ("CHN", "U2..U5 ALM in series"), ("A1", "9 IN8"), 22, "BU", "Drivers OK (series alarm outputs, conducting = OK) to IN8", lane=1305)
    n.dev("W20", "Interconnect cable to the DDT-38 starter, 4 x 18 AWG + PE, shielded", "Lapp ÖLFLEX CLASSIC 110 CY 5G1.0 (or equal)", loc="field")
    return n


def gantry_sheets():
    n = gantry_net()
    d = OUT / "dcg"
    idx = []
    S = sheet(n, "DCG-E01", "SCHEMATIC - POWER DISTRIBUTION", "", "1 of 1")
    S.text(80, 120, "POWER  240 V 1-ph 60 Hz, 30 A branch circuit (VFD 2.2 kW + supplies)", fs=20, bold=True)
    render_blocks(S, n, "DCG-E01")
    S.notes(80, 1300, 1600, ["Branch: 30 A 2-pole breaker at the shop panel, 10 AWG to Q0. SCCR of the panel: 5 kA (label on the door).",
                             "F1 sizing must match the inverter maker's table for WJ200-022SF single-phase input; confirm before ordering fuses.",
                             "KM1 is switched only by the safety relay K10 (DCG-E03): E-stop removes the motor-driver supplies; the VFD is stopped by its own safe-stop inputs GS1/GS2.",
                             "PS2 feeds the 7I96S on P4 with 5 V only (the card's manual: no other voltage on P4).",
                             "Spindle and motor cables: shielded, shield bonded 360° at the enclosure gland and at the motor."], title="NOTES", fs=14)
    legend(S, 1750, 1300)
    save(S, d, "DCG-E01", idx, "DCG-E01", "Schematic power distribution")
    S = sheet(n, "DCG-E02", "SCHEMATIC - MOTION (STEP/DIR, DRIVERS, MOTORS)", "", "1 of 1")
    S.text(100, 120, "MOTION  Mesa 7I96S channel 0 X1, 1 X2 (squared pair), 2 Y, 3 Z", fs=20, bold=True)
    render_blocks(S, n, "DCG-E02")
    S.notes(2150, 150, 1200, ["Driver DIP / software settings: 1000 steps per rev (X1, X2, Y), 1600 (Z), control signal level 5 V on PUL/DIR, 24 V on ENA.",
                              "X1 and X2 are separate joints on one axis (LinuxCNC gantry kinematics): each has its own home sensor for squaring.",
                              "Peak current: CL86T to 6.0 A (34HS59), CL57T to 4.2 A (23HS45).",
                              "Motor encoders plug straight into the driver ENC port with the maker's extension cable (chain-rated, 5 m).",
                              "Step/dir: shielded twisted pairs, shield to the 7I96S GND at the card end only."], title="NOTES", fs=14)
    save(S, d, "DCG-E02", idx, "DCG-E02", "Schematic motion")
    S = sheet(n, "DCG-E03", "SCHEMATIC - SAFETY, I/O, SPINDLE AND TABLE INTERLOCK", "", "1 of 1")
    render_blocks(S, n, "DCG-E03")
    S.notes(2000, 1180, 1300, ["E-stop: 2-channel to PNOZ s4 (Cat 3 / PL d with monitored reset). Stop category 0: KM1 drops the driver supplies, GS1/GS2 remove the VFD output.",
                               "Spindle start permissives in Nero Machine Logic: IN4 safety OK, IN5 VFD OK, IN6 downdraft running, IN9 coolant flowing, IN8 drivers OK.",
                               "M-code to start the table blower: OUT3 pulse 0.5 s closes K3 across the table START (XT:3-4); the run feedback comes back on IN6.",
                               "XT wires (orange) carry the table's 120 V control on XT:3/4: K3 contacts are rated 250 V AC; keep W20 apart from signal cables.",
                               "IN10 spare (probe), OUT4/OUT5 spare (100 mA AC/DC SSR)."], title="NOTES", fs=14)
    save(S, d, "DCG-E03", idx, "DCG-E03", "Schematic safety, I/O, spindle, interlock")
    S = sheet(n, "DCG-E04", "PANEL LAYOUT - GANTRY CONTROL ENCLOSURE", "", "1 of 1")
    place = {"DUCT1": (10, 10), "Q0": (20, 45), "F1": (75, 45), "F2": (140, 45), "F3": (185, 45), "KM1": (230, 45), "K10": (285, 45), "K2": (318, 45), "K3": (335, 45),
             "PS1": (360, 45), "PS2": (410, 45), "DIN1": (10, 70), "DUCT2": (10, 185), "U1": (20, 220), "A1": (175, 225), "PS4": (290, 220), "PS3": (20, 365),
             "U2": (255, 360), "U3": (315, 360), "U4": (375, 360), "U5": (430, 375), "DUCT3": (10, 520), "X1": (20, 550), "XT": (200, 550), "PE": (260, 565)}
    n.devices["X1"]["h"] = 50
    panel_layout(n, S, 120, 160, 490, 610, 2.0, "BACK PANEL  20 x 16 in enclosure (Hoffman CSD20168, panel CP2016) - shown 20 in vertical", place)
    S.notes(120, 1450, 1000, ["Footprints are the makers' published outlines (approx.): confirm against the received parts before drilling the panel.",
                              "PS3 (linear 70 V) weighs about 9 kg: 4 x M6 through the panel with backing washers; keep it low.",
                              "VFD needs 100 mm clear above and below for cooling; filter fan 120 mm (Pfannenberg PF 22.000 class) on the left side, outlet filter on the right.",
                              "Keep the step/dir and analog pairs in their own duct run away from the VFD output and the 70 V wiring."], title="NOTES", fs=14)
    device_table(n, S, 1250, 160)
    save(S, d, "DCG-E04", idx, "DCG-E04", "Panel layout")
    rows = wire_rows(n)
    per = 60
    nsheets = (len(rows) + per - 1) // per
    wire_list_sheets(n, "DCG-E05", "WIRE LIST - GANTRY", 1, nsheets, idx, d)
    write_csv(n, d / "DCG-E-wire-list.csv")
    json.dump(idx, open(d / "index.json", "w"), indent=1)
    return n


if __name__ == "__main__":
    a = table_sheets()
    b = gantry_sheets()
    print("table wires", len(a.wires), "gantry wires", len(b.wires))
