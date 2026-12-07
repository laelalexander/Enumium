"""DXF cut files for every sheet-metal flat pattern and every profile-cut plate, in mm and in inches.

Layers: CUT (plasma / router profile and holes >= 10 mm), DRILL (holes under 10 mm: plasma marks the centre, drill to size),
BEND (bend lines, sheet metal only), MARK (part number text). Read back after writing to check every file opens and is closed.

  python cad/dxf_export.py
"""
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "design"), str(ROOT / "tools")]
import ezdxf  # noqa: E402
from partlib import hole_d  # noqa: E402
import table  # noqa: E402
import gantry  # noqa: E402

OUT = ROOT / "dxf"
IN = 25.4
DRILL_UNDER = 10.0


def obround(x1, y1, x2, y2, w, n=12):
    a = math.atan2(y2 - y1, x2 - x1)
    r = w / 2
    pts = []
    for cx, cy, a0 in ((x2, y2, a - math.pi / 2), (x1, y1, a + math.pi / 2)):
        for i in range(n + 1):
            t = a0 + math.pi * i / n
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts


def write(stem, outer, cutouts, holes, bends, text):
    files = []
    for unit, k in (("mm", 1.0), ("in", 1 / IN)):
        doc = ezdxf.new("R2010")
        doc.units = 4 if unit == "mm" else 1
        doc.header["$INSUNITS"] = doc.units
        for name, col in (("CUT", 7), ("DRILL", 5), ("BEND", 1), ("MARK", 3)):
            doc.layers.add(name, color=col)
        msp = doc.modelspace()
        for pl in [outer] + list(cutouts):
            msp.add_lwpolyline([(x * k, y * k) for x, y in pl], close=True, dxfattribs={"layer": "CUT"})
        for x, y, r in holes:
            msp.add_circle((x * k, y * k), r * k, dxfattribs={"layer": "CUT" if 2 * r >= DRILL_UNDER else "DRILL"})
        for (x1, y1), (x2, y2) in bends:
            msp.add_line((x1 * k, y1 * k), (x2 * k, y2 * k), dxfattribs={"layer": "BEND"})
        msp.add_text(text, dxfattribs={"layer": "MARK", "height": 6 * k}).set_placement((0, -18 * k))
        f = OUT / f"{stem}_{unit}.dxf"
        doc.saveas(f)
        files.append(f)
    return files


def export(p):
    if p.kind == "SM":
        f = p.flat()
        outer = f["outline"][0] if isinstance(f["outline"][0][0], (list, tuple)) else f["outline"]
        cut = list(f["cut_polys"])
        holes = [(x, y, r) for x, y, r, _ in f["holes"]]
        bends = [(b[0], b[1]) for b in f["bends"]]
        txt = f"{p.pn} {p.material} t={p.t:.2f} QTY {p.qty} - flat pattern, bends on layer BEND"
    elif p.kind == "MP":
        x0 = min(x for x, _ in p.outline); y0 = min(y for _, y in p.outline)
        outer = [(x - x0, y - y0) for x, y in p.outline]
        cut = [obround(s[0] - x0, s[1] - y0, s[2] - x0, s[3] - y0, s[4]) for s in p.slots]
        holes = [(h["x"] - x0, h["y"] - y0, hole_d(h) / 2) for h in p.holes]
        bends = []
        txt = f"{p.pn} {p.material} t={p.t:.2f} QTY {p.qty} - profile; pockets and tapped holes machined after"
    else:
        return []
    return write(p.pn, outer, cut, holes, bends, txt)


def check(f):
    doc = ezdxf.readfile(f)
    msp = doc.modelspace()
    pl = [e for e in msp if e.dxftype() == "LWPOLYLINE"]
    assert pl and all(e.closed for e in pl), f"open or missing profile in {f}"
    return len(pl), sum(1 for e in msp if e.dxftype() == "CIRCLE")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    rows = []
    for p in table.PARTS + gantry.PARTS:
        if p.kind not in ("SM", "MP") or (not p.place and not p.qty):
            continue
        try:
            fs = export(p)
        except Exception as e:
            print("FAIL", p.pn, e)
            continue
        for f in fs:
            n_pl, n_c = check(f)
        rows.append(f"{p.pn},{p.kind},{p.t:.2f},{p.qty},{n_pl},{n_c},\"{p.material}\"")
    (OUT / "index.csv").write_text("part,kind,thickness_mm,qty,profiles,holes,material\n" + "\n".join(rows) + "\n")
    print(len(rows), "parts,", 2 * len(rows), "DXF files, all read back closed")
