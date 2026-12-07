"""Detail sheets for every MADE part, drawn from the part definitions (design/partlib.py): the same numbers that build the 3D model.

Sheet per part (ARCH D, third angle, mm [in]):
  SM  flat pattern with every hole, cut-out and bend line + formed views (front / end) with flange heights + hole table + bend data + iso
  MP  plan with every hole, slot and pocket + edge view + hole table (callouts with thread / depth / counterbore / fit) + iso
  PR  elevation of the cut length with every hole + end section of the profile + hole table + cut data + iso
"""
import math
import pathlib
import sys
from collections import OrderedDict

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "design"), str(HERE.parent / "tools")]
import mechsheet as ms  # noqa: E402
from mechsheet import mmi, fin  # noqa: E402
import partlib as PL  # noqa: E402
import params as P  # noqa: E402

DATE = "2026-12-07"
K = 96 / 25.4            # px per mm at 1:1 on the sheet
STD_SCALES = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25]
FILL_SM = "#eef1f3"


def pick_scale(w_mm, h_mm, box_w, box_h):
    for n in STD_SCALES:
        if w_mm * K / n <= box_w and h_mm * K / n <= box_h:
            return n
    return STD_SCALES[-1]


def scale_txt(n):
    return "1:1" if n == 1 else f"1:{n:g}"


def mass_txt(p):
    m = p.mass()
    return f"{m:.2f} kg [{m * 2.2046:.2f} lb]"


GEN_NOTES_SM = ["Break all edges 0.3-0.5 [.01-.02]; remove plasma dross both faces. Hole sizes are finished sizes: drill or ream plasma holes under Ø10 [.39].",
                "Bend allowance per the bend table on this sheet (air bend, punch radius = t, K = 0.44). Check the first article against the formed views before running the batch.",
                "Rivnuts (where called up) are installed after powder coat with a calibrated tool; spin-out test 1 per 20.",
                "Mating and sealing faces: no weld spatter, no dents over 0.5 [.02]."]
GEN_NOTES_MP = ["General tolerances ISO 2768-mK unless a tolerance or fit is stated. Hole positions ±0.1 [.004] to the datums A (bottom face), B (low-X edge), C (low-Y edge).",
                "Tapped holes: thread class 6H, countersink 90° x thread major diameter. Counterbores flat-bottomed. Deburr all edges 0.2-0.4.",
                "Surface finish Ra 3.2 µm [125 µin] machined faces, Ra 1.6 [63] on faces called out as rail / block / bearing seats."]
GEN_NOTES_PR = ["Saw square ±0.5° unless a mitre is shown; length tolerance ±0.5 [.02] for frame members, ±0.1 [.004] where stated.",
                "Holes in tube walls: drill from the stated face; rivnut holes Ø9.1 [.358] for M6, Ø11.1 [.437] for M8 (steel flat-head rivnuts, 0.5-3.0 grip).",
                "Weldment members: mark the part number on the inside face with paint pen before welding."]


def hole_rows(holes, map_xy=None):
    """group identical callouts; return rows [id, x, y, callout, use] and a dict id->(x, y) for tagging."""
    groups = OrderedDict()
    for h in holes:
        call = PL.hole_callout(h)
        groups.setdefault(call, []).append(h)
    rows, tags = [], []
    for gi, (call, hs) in enumerate(groups.items()):
        letter = chr(ord("A") + gi % 26) + ("" if gi < 26 else str(gi // 26))
        for i, h in enumerate(sorted(hs, key=lambda q: (round(q["_y"], 1), round(q["_x"], 1)))):
            hid = f"{letter}{i + 1}"
            rows.append((hid, h["_x"], h["_y"], call, h.get("use", ""), h.get("flange", "")))
            tags.append((hid, h["_x"], h["_y"], h["_r"]))
    return rows, tags, groups


def draw_hole_table(S, x, y, rows, max_rows=48, fs=14):
    """hole table, wrapped into columns; one row per hole: ID, X, Y, size/callout (first of a group carries the full callout)."""
    cols = [("HOLE", 64), ("X mm [in]", 170), ("Y mm [in]", 170), ("SIZE / SPEC", 620)]
    out_rows = []
    last = None
    for hid, hx, hy, call, use, fl in rows:
        spec = call if call != last else '"'
        if call != last and use:
            spec = f"{call}  ({use})"
        if fl:
            spec = (spec + f"  [{'flange ' if len(fl) == 1 else 'face '}{fl}]") if spec != '"' else f'"  [{'flange ' if len(fl) == 1 else 'face '}{fl}]'
        out_rows.append((hid, mmi(round(hx, 2), 1), mmi(round(hy, 2), 1), spec))
        last = call
    W = sum(w for _, w in cols)
    n = 0
    col_x = x
    while n < len(out_rows):
        chunk = out_rows[n:n + max_rows]
        S.table(col_x, y, cols, chunk, title="HOLE TABLE (datum: lower-left corner of the view)" if n == 0 else "HOLE TABLE (cont.)", fs=fs, rh=23)
        n += max_rows
        col_x -= W + 30
    return W


def tag_holes(v, tags, limit=400):
    for hid, hx, hy, r in tags[:limit]:
        v.circle(hx, hy, r, "vis")
        v.text(hx + r + 1.5 / v.s * 4, hy + r + 1.5 / v.s * 4, hid, 14, "start", ms.BAL)


def iso_view(S, p, x0, y0, w, h, label="ISOMETRIC (reference)"):
    """hidden-line-removed isometric of the part, fitted into the box."""
    import build123d as bd
    sol = p.solid()
    bb = sol.bounding_box()
    c = bb.center()
    d = max(bb.size.X, bb.size.Y, bb.size.Z) * 4
    try:
        vis, _ = sol.project_to_viewport((c.X + d, c.Y - d, c.Z + d * 0.8), (0, 0, 1), (c.X, c.Y, c.Z))
    except Exception:
        return
    pts = []
    segs = []
    for e in vis:
        try:
            n = 2 if e.geom_type.name == "LINE" else 16
            q = [e.position_at(i / n) for i in range(n + 1)]
        except Exception:
            continue
        segs.append([(a.X, a.Y) for a in q])
        pts += [(a.X, a.Y) for a in q]
    if not pts:
        return
    xs = [a for a, _ in pts]; ys = [b for _, b in pts]
    sw, sh = max(xs) - min(xs), max(ys) - min(ys)
    s = min(w / max(sw, 1e-6), (h - 40) / max(sh, 1e-6)) * 0.9
    ox = x0 + (w - sw * s) / 2 - min(xs) * s
    oy = y0 + 40 + (h - 40 - sh * s) / 2 + max(ys) * s
    S.add(f'<text x="{x0}" y="{y0 + 20}" font-size="18" font-weight="bold">{label}</text>')
    o = []
    for sg in segs:
        o.append("M" + " L".join(f"{ox + a * s:.1f},{oy - b * s:.1f}" for a, b in sg))
    S.add(f'<path d="{" ".join(o)}" fill="none" stroke="#263238" stroke-width="1.1" stroke-linejoin="round"/>')


def _project_title(p):
    if p.pn.startswith("DDT"):
        return "DDT-38 downdraft table · built in house · rev A"
    if p.pn.startswith("DCG"):
        return "DCG-38 CNC router gantry for the DDT-38 table · rev A"
    return "Fixtures and tooling for DDT-38 / DCG-38 · rev A"


# ---------------------------------------------------------------------------------------------- SM
def sheet_sm(p, number, sheet_no, total):
    f = p.flat()
    FL, FW = f["size"]
    S = ms.Sheet(title=p.name.upper(), number=number, project=_project_title(p), material=p.material, finish=p.finish, mass=mass_txt(p),
                 qty=str(p.qty), sheet=f"{sheet_no} of {total}", date=DATE, scale="AS SHOWN",
                 tol="SHEET METAL: LINEAR ±0.5 [±.02] · HOLE POSITION ±0.25 [±.010] · BENDS ±1° · FLANGE HEIGHT ±0.5 [±.02]")
    # flat pattern view box
    bx, by, bw, bh = 80, 120, 1900, 1250
    n = pick_scale(FL + 120, FW + 120, bw, bh)
    s = K / n
    ox = bx + (bw - FL * s) / 2
    oy = by + bh - (bh - FW * s) / 2
    v = S.view(ox, oy, s, f"FLAT PATTERN  (scale {scale_txt(n)})  · {fin(p.t)} in [{p.t:.2f} mm] {p.gauge}", label_at=(bx, by - 30))
    v.poly(f["outline"], "vis", True, FILL_SM)
    for cp in f["cut_polys"]:
        v.poly(cp, "vis", True, "#fff")
    holes = []
    for (hx, hy, r, spec) in f["holes"]:
        h = dict(spec); h["_x"], h["_y"], h["_r"] = hx, hy, r
        holes.append(h)
    rows, tags, groups = hole_rows(holes)
    tag_holes(v, tags)
    for (a, b, lab) in f["bends"]:
        v.line(a[0], a[1], b[0], b[1], "bend")
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        v.text(mx, my + 6 / s, lab, 14, "middle", ms.DIM)
    # overall dims
    v.dim((0, 0), (FL, 0), -70, d="h", label=mmi(round(FL, 2), 1) + " FLAT")
    v.dim((0, 0), (0, FW), 60, d="v", label=mmi(round(FW, 2), 1) + " FLAT")
    for cp in f["cut_polys"]:
        xs = [q[0] for q in cp]; ys = [q[1] for q in cp]
        x0_, x1_, y0_, y1_ = min(xs), max(xs), min(ys), max(ys)
        v.dim((x0_, y1_), (x1_, y1_), -36, d="h", label=mmi(round(x1_ - x0_, 2), 1))
        v.dim((x1_, y0_), (x1_, y1_), -40, d="v", label=mmi(round(y1_ - y0_, 2), 1))
        v.dim((0, y0_), (x0_, y0_), 30, d="h", label=mmi(round(x0_, 2), 1), ext=True)
        v.dim((x0_, 0), (x0_, y0_), 30, d="v", label=mmi(round(y0_, 2), 1))
    for (a, b, lab) in f["bends"]:
        if abs(a[0] - b[0]) < 1e-6:
            v.dim((0, FW), (a[0], FW), -30 - 22 * (a[0] > FL / 2), d="h", label=mmi(round(a[0], 2), 1) + " BL")
        else:
            v.dim((FL, 0), (FL, a[1]), -30, d="v", label=mmi(round(a[1], 2), 1) + " BL")
    # formed views: FRONT (look +Y: x, z) and RIGHT END (look -X: y, z)
    hmax = max([fl["h"] for fl in p.fl.values()] + [p.t])
    gx, gy, gw, gh = 80, 1420, 1250, 380
    n2 = pick_scale(p.L + 40, hmax * 2 + 60, gw, gh)
    s2 = K / n2
    v2 = S.view(gx + (gw - p.L * s2) / 2, gy + gh / 2 + 40, s2, f"FRONT, FORMED  (scale {scale_txt(n2)})", label_at=(gx, gy))
    zb = 0.0
    v2.rect(0, zb, p.L, p.t, "vis", "#cfd8dc")
    for e, fl in p.fl.items():
        up = fl.get("dir", "up") == "up"
        z0, z1 = (0, fl["h"]) if up else (p.t - fl["h"], p.t)
        if e == "W":
            v2.rect(0, z0, p.t, z1 - z0, "vis", "#cfd8dc")
        if e == "E":
            v2.rect(p.L - p.t, z0, p.t, z1 - z0, "vis", "#cfd8dc")
        if e in ("S", "N"):
            v2.rect(0, z0, p.L, z1 - z0, "vis" if e == "S" else "hid", "none")
    v2.dim((0, p.t), (p.L, p.t), (-1 if any(fl.get("dir", "up") == "down" for fl in p.fl.values()) else 1) * (hmax * s2 + 30), d="h", label=mmi(round(p.L, 2), 1) + " OUTSIDE")
    for e, fl in p.fl.items():
        up = fl.get("dir", "up") == "up"
        if e in ("W", "E"):
            xx = 0 if e == "W" else p.L
            z0, z1 = (0, fl["h"]) if up else (p.t - fl["h"], p.t)
            v2.dim((xx, z0), (xx, z1), (40 if e == "W" else -40), d="v", label=mmi(fl["h"], 1))
    gx3 = 1400
    n3 = pick_scale(p.W + 40, hmax * 2 + 60, 560, gh)
    s3 = K / n3
    v3 = S.view(gx3 + (560 - p.W * s3) / 2, gy + gh / 2 + 40, s3, f"RIGHT END  (scale {scale_txt(n3)})", label_at=(gx3, gy))
    v3.rect(0, 0, p.W, p.t, "vis", "#cfd8dc")
    for e, fl in p.fl.items():
        up = fl.get("dir", "up") == "up"
        z0, z1 = (0, fl["h"]) if up else (p.t - fl["h"], p.t)
        if e == "S":
            v3.rect(0, z0, p.t, z1 - z0, "vis", "#cfd8dc"); v3.dim((0, z0), (0, z1), 40, d="v", label=mmi(fl["h"], 1))
        if e == "N":
            v3.rect(p.W - p.t, z0, p.t, z1 - z0, "vis", "#cfd8dc"); v3.dim((p.W, z0), (p.W, z1), -40, d="v", label=mmi(fl["h"], 1))
    v3.dim((0, 0), (p.W, 0), -(hmax * s3 + 34), d="h", label=mmi(round(p.W, 2), 1) + " OUTSIDE")
    # hole table, bend table, notes, iso
    tx = ms.SW - 24 - 1024 - 20
    draw_hole_table(S, tx, 130, rows, max_rows=40)
    bt_rows = [(e, mmi(fl["h"], 1), fl.get("dir", "up").upper(), f"90° R{p.ri:.2f} [{p.ri / 25.4:.3f}]", mmi(round(f['BA'], 2), 2), mmi(round(f['BD'], 2), 2)) for e, fl in p.fl.items()]
    yb = 1180
    if bt_rows:
        S.table(tx, yb, [("EDGE", 70), ("FLANGE OUT", 190), ("DIR", 80), ("ANGLE / RADIUS", 220), ("BEND ALLOW.", 190), ("BEND DEDUCT.", 190)], bt_rows, title="BEND TABLE (K = 0.44)", rh=24)
    iso_view(S, p, 1980, 1430, 520, 420)
    notes = [f"Material: {p.material}. Thickness {p.t:.3f} [{p.t / 25.4:.4f}].", f"Process: {p.process}.", f"Finish: {p.finish}."] + p.notes + GEN_NOTES_SM
    S.notes(80, 1860 if len(notes) < 9 else 1840, 2200, notes, fs=14)
    return S


# ---------------------------------------------------------------------------------------------- MP
def sheet_mp(p, number, sheet_no, total):
    xs = [q[0] for q in p.outline]; ys = [q[1] for q in p.outline]
    S = ms.Sheet(title=p.name.upper(), number=number, project=_project_title(p), material=p.material, finish=p.finish, mass=mass_txt(p),
                 qty=str(p.qty), sheet=f"{sheet_no} of {total}", date=DATE, scale="AS SHOWN",
                 tol="ISO 2768-mK · LINEAR X.X ±0.1 [±.004] · X.XX ±0.05 [±.002] · HOLE POS. ±0.1 · ANGLES ±0.5°")
    bx, by, bw, bh = 80, 120, 1700, 1150
    n = pick_scale(p.L + 160, p.W + 160, bw, bh)
    s = K / n
    ox = bx + (bw - p.L * s) / 2 - min(xs) * s
    oy = by + bh - (bh - p.W * s) / 2 + min(ys) * s
    v = S.view(ox, oy, s, f"TOP  (scale {scale_txt(n)})", label_at=(bx, by - 30))
    v.poly(p.outline, "vis", True, "#f4f6f8")
    holes = []
    for h in p.holes:
        hh = dict(h); hh["_x"], hh["_y"], hh["_r"] = h["x"], h["y"], PL.hole_d(h) / 2
        holes.append(hh)
        if h.get("kind") == "cbore":
            v.circle(h["x"], h["y"], h["cb"] / 2, "thin")
        if h.get("kind") == "tap":
            v.arc(h["x"], h["y"], float(h["thread"].split("x")[0][1:]) / 2 if h["thread"].startswith("M") else PL.hole_d(h) / 2 * 1.2, 0, 270, "thin")
    rows, tags, groups = hole_rows(holes)
    tag_holes(v, tags)
    for x1, y1, x2, y2, w, *dep in p.slots:
        ang = math.atan2(y2 - y1, x2 - x1)
        nx, ny = -math.sin(ang) * w / 2, math.cos(ang) * w / 2
        v.line(x1 + nx, y1 + ny, x2 + nx, y2 + ny); v.line(x1 - nx, y1 - ny, x2 - nx, y2 - ny)
        a0 = math.degrees(ang)
        v.arc(x2, y2, w / 2, a0 - 90, a0 + 90); v.arc(x1, y1, w / 2, a0 + 90, a0 + 270)
        v.centre(x1, y1, x2, y2)
    for k, (x1, y1, x2, y2, w, *dep) in enumerate(p.slots[:6]):
        v.leader(((x1 + x2) / 2, (y1 + y2) / 2 + w / 2), ((x1 + x2) / 2 + 30 / s, max(ys) + 25 / s + 22 * k / s),
                 [f"SLOT {w:.1f} [{fin(w)}] WIDE x {math.hypot(x2 - x1, y2 - y1) + w:.1f} [{fin(math.hypot(x2 - x1, y2 - y1) + w)}] OVERALL, THRU"], 14)
    for pk in p.pockets:
        x, y, w, hh = pk["rect"]
        v.rect(x, y, w, hh, "hid")
        v.leader((x + w * 0.5, y + hh * 0.5), (x + w + 20 / s, y + hh + 20 / s), [f"POCKET {mmi(w)} x {mmi(hh)} ↧ {mmi(pk['depth'])}, R6 CORNERS"], 14)
    v.dim((min(xs), min(ys)), (max(xs), min(ys)), -80, d="h", label=mmi(round(p.L, 2), 1))
    v.dim((min(xs), min(ys)), (min(xs), max(ys)), 70, d="v", label=mmi(round(p.W, 2), 1))
    v.datum((min(xs) + p.L * 0.15, min(ys)), "C", (0, -1))
    v.datum((min(xs), min(ys) + p.W * 0.3), "B", (-1, 0))
    if len(p.outline) > 4:
        for (a, b) in zip(p.outline, p.outline[1:] + p.outline[:1]):
            if abs(a[0] - b[0]) > 1e-3 and abs(a[1] - b[1]) > 1e-3:
                v.dim(a, b, 30, d="a")
    # edge view
    ex, ey = 80, 1340
    v2 = S.view(ox, ey + 120, s, f"FRONT EDGE  (scale {scale_txt(n)})", label_at=(ex, ey))
    v2.rect(min(xs), 0, p.L, p.t, "vis", "#f4f6f8")
    for h in p.holes:
        d = PL.hole_d(h); dep = h.get("depth") or p.t
        top = h.get("side", "top") == "top"
        z1 = p.t if top else 0
        z0 = z1 - dep if top else dep
        v2.line(h["x"] - d / 2, min(z0, z1), h["x"] - d / 2, max(z0, z1), "hid"); v2.line(h["x"] + d / 2, min(z0, z1), h["x"] + d / 2, max(z0, z1), "hid")
        if h.get("kind") == "cbore":
            v2.rect(h["x"] - h["cb"] / 2, p.t - h["cbd"], h["cb"], h["cbd"], "hid")
    v2.datum((min(xs) + p.L * 0.6, 0), "A", (0, -1))
    v2.dim((max(xs), 0), (max(xs), p.t), -50, d="v", label=mmi(p.t, 2))
    tx = ms.SW - 24 - 1024 - 20
    draw_hole_table(S, tx, 130, rows, max_rows=44)
    iso_view(S, p, 1880, 1300, 600, 520)
    notes = [f"Material: {p.material}.", f"Process: {p.process}.", f"Finish: {p.finish}."] + p.notes + GEN_NOTES_MP
    S.notes(80, 1700, 1780, notes, fs=14)
    return S


# ---------------------------------------------------------------------------------------------- PR
def sec_outline(sec):
    k = sec[0]
    if k == "tube":
        _, B, H, t = sec
        return [(-B / 2, -H / 2), (B / 2, -H / 2), (B / 2, H / 2), (-B / 2, H / 2)], [(-B / 2 + t, -H / 2 + t), (B / 2 - t, -H / 2 + t), (B / 2 - t, H / 2 - t), (-B / 2 + t, H / 2 - t)]
    if k == "angle":
        _, a, b, t = sec
        return [(0, 0), (a, 0), (a, t), (t, t), (t, b), (0, b)], None
    if k == "flat":
        _, w, t = sec
        return [(-w / 2, 0), (w / 2, 0), (w / 2, t), (-w / 2, t)], None
    if k == "chan":
        _, h, b, t = sec
        return [(-h / 2, 0), (h / 2, 0), (h / 2, b), (h / 2 - t, b), (h / 2 - t, t), (-h / 2 + t, t), (-h / 2 + t, b), (-h / 2, b)], None
    return None, None


def sec_label(sec):
    k = sec[0]
    if k == "tube":
        return f"TUBE {mmi(sec[1])} x {mmi(sec[2])} x {mmi(sec[3], 2)}"
    if k == "angle":
        return f"ANGLE {mmi(sec[1])} x {mmi(sec[2])} x {mmi(sec[3], 2)}"
    if k == "flat":
        return f"FLAT {mmi(sec[1])} x {mmi(sec[2], 2)}"
    if k == "round":
        return f"ROUND Ø{mmi(sec[1])}"
    return f"CHANNEL {mmi(sec[1])} x {mmi(sec[2])} x {mmi(sec[3], 2)}"


def sheet_pr(p, number, sheet_no, total):
    S = ms.Sheet(title=p.name.upper(), number=number, project=_project_title(p), material=p.material, finish=p.finish, mass=mass_txt(p),
                 qty=str(p.qty), sheet=f"{sheet_no} of {total}", date=DATE, scale="AS SHOWN",
                 tol="LINEAR ±0.5 [±.02] · HOLE POSITION ±0.25 [±.010] · SAW CUTS SQUARE ±0.5°")
    sec = p.sec
    depth = {"tube": sec[2] if sec[0] == "tube" else 0, "angle": sec[2] if sec[0] == "angle" else 0, "flat": sec[1] if sec[0] == "flat" else 0,
             "round": sec[1] if sec[0] == "round" else 0, "chan": sec[1] if sec[0] == "chan" else 0}[sec[0]]
    bx, by, bw, bh = 80, 120, 2200, 700
    n = pick_scale(p.length + 100, depth + 200, bw, bh)
    s = K / n
    ox = bx + (bw - p.length * s) / 2
    oy = by + bh / 2 + depth * s / 2
    faces = sorted(set(h.get("face", "top") for h in p.holes)) or ["top"]
    v = S.view(ox, oy, s, f"VIEW ON THE DRILLED FACE, LENGTH {mmi(round(p.length, 1), 1)}  (scale {scale_txt(n)})  · {sec_label(sec)}", label_at=(bx, by - 30))
    v.rect(0, 0, p.length, depth, "vis", "#f4f6f8")
    if sec[0] == "tube":
        v.line(0, sec[3], p.length, sec[3], "hid"); v.line(0, depth - sec[3], p.length, depth - sec[3], "hid")
    if sec[0] == "angle":
        v.line(0, sec[3], p.length, sec[3], "thin")
    for xc, w, dep in getattr(p, "notches", []):
        v.rect(xc - w / 2, 0, w, depth, "thin", "#fff")
        v.text(xc, depth + 12 / s, f"NOTCH {mmi(w)} x {mmi(dep)}", 14, "middle", ms.DIM)
    holes = []
    for h in p.holes:
        hh = dict(h)
        hh["_x"] = h["x"]
        hh["_y"] = depth / 2 + h.get("y", 0) if sec[0] in ("tube", "flat", "chan") else h.get("y", depth / 2)
        hh["_r"] = PL.hole_d(h) / 2
        hh["flange"] = h.get("face", "")
        holes.append(hh)
    rows, tags, groups = hole_rows(holes)
    tag_holes(v, tags)
    v.dim((0, 0), (p.length, 0), -60, d="h", label=mmi(round(p.length, 2), 1) + " CUT LENGTH")
    v.dim((0, 0), (0, depth), 50, d="v", label=mmi(round(depth, 2), 1))
    if len(tags) and len(tags) <= 14:
        xs_ = sorted(set(round(t[1], 1) for t in tags))
        for i, xx in enumerate(xs_[:14]):
            v.dim((0, depth), (xx, depth), -(40 + 24 * (i % 6)), d="h", label=mmi(xx, 1))
    # section
    outer, inner = sec_outline(sec)
    sx0, sy0 = 120, 1000
    if outer:
        w_ = max(q[0] for q in outer) - min(q[0] for q in outer); h_ = max(q[1] for q in outer) - min(q[1] for q in outer)
        n2 = pick_scale(w_ + 40, h_ + 40, 420, 420)
        s2 = K / n2
        v2 = S.view(sx0 + 210 - (min(q[0] for q in outer) + w_ / 2) * s2, sy0 + 260 + (min(q[1] for q in outer) + h_ / 2) * s2, s2,
                    f"SECTION A-A  (scale {scale_txt(n2)})", label_at=(sx0, sy0))
        v2.hatch(outer, "hA")
        if inner:
            v2.poly(inner, "vis", True, "#fff")
        v2.dim((min(q[0] for q in outer), min(q[1] for q in outer)), (max(q[0] for q in outer), min(q[1] for q in outer)), 40, d="h")
        v2.dim((max(q[0] for q in outer), min(q[1] for q in outer)), (max(q[0] for q in outer), max(q[1] for q in outer)), -40, d="v")
    elif sec[0] == "round":
        n2 = pick_scale(sec[1] + 40, sec[1] + 40, 420, 420)
        s2 = K / n2
        v2 = S.view(sx0 + 210, sy0 + 260, s2, f"SECTION A-A  (scale {scale_txt(n2)})", label_at=(sx0, sy0))
        v2.circle(0, 0, sec[1] / 2, "vis", "url(#hA)")
        v2.dia(0, 0, sec[1] / 2, 45, (sec[1] * 0.8, sec[1] * 0.8))
    tx = ms.SW - 24 - 1024 - 20
    draw_hole_table(S, tx, 960, rows, max_rows=24)
    iso_view(S, p, 700, 980, 900, 520)
    cut = [f"Cut list: {sec_label(sec)}, length {mmi(round(p.length, 1), 1)}, qty {p.qty}" + (f", mitres {p.miters[0]}° / {p.miters[1]}°" if any(p.miters) else ", square both ends") + "."]
    notes = cut + [f"Material: {p.material}.", f"Process: {p.process}.", f"Finish: {p.finish}."] + p.notes + GEN_NOTES_PR
    S.notes(80, 1580, 2200, notes, fs=14)
    return S


def make_sheet(p, number, sheet_no, total):
    if p.kind == "SM":
        return sheet_sm(p, number, sheet_no, total)
    if p.kind == "MP":
        return sheet_mp(p, number, sheet_no, total)
    if p.kind == "PR":
        return sheet_pr(p, number, sheet_no, total)
    return None
