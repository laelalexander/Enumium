"""Assembly-level sheets: general arrangements (hidden-line views from the real 3D model, balloons, parts list),
true sections through the assembled model (cut faces hatched), and weldment sheets with AWS weld symbols."""
import math
import sys
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "design"), str(HERE.parent / "tools"), str(HERE)]
import build123d as bd  # noqa: E402
import mechsheet as ms  # noqa: E402
from mechsheet import mmi  # noqa: E402
from html import escape  # noqa: E402
import partsheets as PS  # noqa: E402

K = PS.K
GA_SCALES = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50]
VIEWS = {   # direction from look-at to camera, up vector
    "front": ((0, -1, 0), (0, 0, 1)),
    "top": ((0, 0, 1), (0, 1, 0)),
    "right": ((1, 0, 0), (0, 0, 1)),
    "left": ((-1, 0, 0), (0, 0, 1)),
    "rear": ((0, 1, 0), (0, 0, 1)),
    "iso": ((1, -1, 0.8), (0, 0, 1)),
    "iso_fl": ((-1, -1, 0.8), (0, 0, 1)),
}


def _norm(v):
    n = math.sqrt(sum(a * a for a in v)) or 1.0
    return tuple(a / n for a in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class Proj:
    """orthographic HLR projection; .map(p3) gives the 2D view coordinates (mm) used by the edges."""

    def __init__(self, shapes, view, center=None, hidden=False):
        d, up = VIEWS[view]
        comp = bd.Compound(list(shapes))
        bb = comp.bounding_box()
        c = center or (bb.center().X, bb.center().Y, bb.center().Z)
        D = max(bb.size.X, bb.size.Y, bb.size.Z) * 5 + 1000
        dn = _norm(d)
        self.c = c
        f = tuple(-a for a in dn)                       # forward (camera -> target)
        up_ = _norm(up)
        if abs(_dot(f, up_)) > 0.99:
            up_ = (0, 1, 0)
        self.r = _norm(_cross(f, up_))
        self.u = _norm(_cross(self.r, f))
        origin = tuple(c[i] + dn[i] * D for i in range(3))
        vis, hid = comp.project_to_viewport(origin, up, c)
        self.vis = self._segs(vis)
        self.hid = self._segs(hid) if hidden else []
        pts = [q for sg in self.vis for q in sg] or [(0, 0)]
        self.x0, self.x1 = min(a for a, _ in pts), max(a for a, _ in pts)
        self.y0, self.y1 = min(b for _, b in pts), max(b for _, b in pts)

    @staticmethod
    def _segs(edges):
        out = []
        for e in edges:
            try:
                n = 1 if e.geom_type.name == "LINE" else 16
                q = [e.position_at(i / n) for i in range(n + 1)]
            except Exception:
                continue
            out.append([(a.X, a.Y) for a in q])
        return out

    def map(self, p):
        q = (p[0] - self.c[0], p[1] - self.c[1], p[2] - self.c[2])
        return _dot(q, self.r), _dot(q, self.u)

    @property
    def size(self):
        return self.x1 - self.x0, self.y1 - self.y0


def draw_proj(v, pr, width=1.3, color="#1b1f22"):
    o = []
    for sg in pr.vis:
        o.append("M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in (v.p(x, y) for x, y in sg)))
    v.add(f'<path d="{" ".join(o)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>')
    if pr.hid:
        o = []
        for sg in pr.hid:
            o.append("M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in (v.p(x, y) for x, y in sg)))
        v.add(f'<path d="{" ".join(o)}" fill="none" stroke="#9aa3a8" stroke-width="0.8" stroke-dasharray="6,3"/>')


def place_view(S, pr, box, label, scale=None):
    bx, by, bw, bh = box
    w, h = pr.size
    n = scale or next((m for m in GA_SCALES if w * K / m <= bw and h * K / m <= bh), GA_SCALES[-1])
    s = K / n
    ox = bx + (bw - w * s) / 2 - pr.x0 * s
    oy = by + bh - (bh - h * s) / 2 + pr.y0 * s
    v = S.view(ox, oy, s, f"{label}  (scale 1:{n:g})" if n != 1 else f"{label}  (scale 1:1)", label_at=(bx, by - 12))
    draw_proj(v, pr)
    return v, n


def _pill(v, x, y, label, at, color=ms.BAL):
    c = v.p(x, y); q = v.p(*at)
    w = 12 + 9.2 * len(str(label))
    v.add(f'<line x1="{q[0]:.1f}" y1="{q[1]:.1f}" x2="{c[0]:.1f}" y2="{c[1]:.1f}" stroke="{color}" stroke-width="1.1"/><circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="3.5" fill="{color}"/>'
          f'<rect x="{c[0] - w / 2:.1f}" y="{c[1] - 15:.1f}" width="{w:.1f}" height="30" rx="15" fill="#fff" stroke="{color}" stroke-width="2"/>'
          f'<text x="{c[0]:.1f}" y="{c[1] + 6:.1f}" font-size="16" font-weight="bold" text-anchor="middle" fill="{color}">{escape(str(label))}</text>')


def balloons(v, pr, items, margin=70, min_gap=46):
    """items: [(n, p3)] - balloons pushed out to the side of the view the anchor is in (left/right halves, top/bottom bands),
    sorted along that side so leaders do not cross, spread so they do not overlap. Text labels get a pill tag."""
    sides = {"T": [], "B": [], "L": [], "R": []}
    W, H = pr.x1 - pr.x0, pr.y1 - pr.y0
    for n, p3 in items:
        x, y = pr.map(p3)
        fy = (y - pr.y0) / (H or 1)
        fx = (x - pr.x0) / (W or 1)
        if fy > 0.88 and 0.15 < fx < 0.85:
            side = "T"
        elif fy < 0.10 and 0.15 < fx < 0.85:
            side = "B"
        else:
            side = "L" if fx < 0.5 else "R"
        sides[side].append((n, x, y))
    m = margin / v.s
    wide = any(isinstance(n, str) and len(n) > 3 for n, _ in items)
    for side, lst in sides.items():
        if not lst:
            continue
        horiz = side in "TB"
        gap = ((max(len(str(t[0])) for t in lst) * 9.2 + 26) if (horiz and wide) else min_gap) / v.s
        lst.sort(key=lambda t: t[1] if horiz else t[2])
        pos = [t[1] if horiz else t[2] for t in lst]
        for i in range(1, len(pos)):
            pos[i] = max(pos[i], pos[i - 1] + gap)
        lo, hi = (pr.x0, pr.x1) if horiz else (pr.y0, pr.y1)
        over = pos[-1] - (hi + 2 * gap)
        if over > 0:
            pos = [p - over for p in pos]
        for (n, x, y), p in zip(lst, pos):
            if side == "T":
                bxy = (p, pr.y1 + m)
            elif side == "B":
                bxy = (p, pr.y0 - m)
            elif side == "L":
                bxy = (pr.x0 - m * (1.6 if wide else 1), p)
            else:
                bxy = (pr.x1 + m * (1.6 if wide else 1), p)
            if isinstance(n, str) and len(n) > 3:
                _pill(v, bxy[0], bxy[1], n, (x, y))
            else:
                v.tag(bxy[0], bxy[1], n, at=(x, y))


def parts_list(S, x, y, rows, title="PARTS LIST", max_rows=60, fs=14):
    cols = [("ITEM", 60), ("PART NO.", 130), ("DESCRIPTION", 560), ("MATERIAL / SPEC", 520), ("QTY", 55), ("MASS EA kg [lb]", 160), ("SHEET", 120)]
    return S.table(x, y, cols, rows[:max_rows], title=title, fs=fs, rh=26)


def item_rows(parts):
    rows = []
    for i, p in enumerate(parts, 1):
        q = p.qty if p.kind == "BUY" else (len(p.place) or p.qty)
        if p.kind == "BUY":
            spec = f"{p.maker_pn} ({p.vendor})" if p.vendor else p.maker_pn
            m = "-"
            sh = "BOUGHT"
        else:
            spec = p.material
            mm = p.mass()
            m = f"{mm:.2f} [{mm * 2.2046:.2f}]"
            sh = p.sheet or p.pn
        rows.append([i, p.pn, p.name, spec, q, m, sh])
    return rows


def anchor(p):
    sols = p.placed()
    if not sols:
        return None
    c = sols[0].bounding_box().center()
    return (c.X, c.Y, c.Z)


def shapes_of(parts):
    out = []
    for p in parts:
        try:
            out += p.placed()
        except Exception as e:
            print("skip", p.pn, e)
    return out


# ---------------------------------------------------------------------------------------------- GA
def ga_sheets(parts, number, title, project, notes, dims=None, sheet0=1, total=2):
    """two sheets: 1 = front/top/right + iso with overall dimensions, 2 = iso with balloons + parts list."""
    shapes = shapes_of(parts)
    comp = bd.Compound(shapes)
    bb = comp.bounding_box()
    c = (bb.center().X, bb.center().Y, bb.center().Z)
    S1 = ms.Sheet(title=title, number=f"{number}", project=project, material="See parts list", finish="See parts list",
                  mass=dims.get("mass", "-") if dims else "-", qty="1", sheet=f"{sheet0} of {total}", date=PS.DATE, scale="AS SHOWN")
    pf = Proj(shapes, "front", c)
    pt = Proj(shapes, "top", c)
    prr = Proj(shapes, "right", c)
    # third-angle: top above front, right to the right of front, all at one scale
    W = 1500; Hf = 760; Ht = 560
    n = next((m for m in GA_SCALES if pf.size[0] * K / m <= W and pf.size[1] * K / m <= Hf and pt.size[1] * K / m <= Ht
              and prr.size[0] * K / m <= 700), GA_SCALES[-1])
    vt, _ = place_view(S1, pt, (120, 130, W, Ht), "TOP VIEW", n)
    vf, _ = place_view(S1, pf, (120, 130 + Ht + 140, W, Hf), "FRONT VIEW", n)
    vr, _ = place_view(S1, prr, (120 + W + 120, 130 + Ht + 140, 700, Hf), "RIGHT VIEW", n)
    # overall dims
    vf.dim((pf.x0, pf.y0), (pf.x1, pf.y0), -60, d="h", label=f"{mmi(bb.size.X)}  OVERALL")
    vf.dim((pf.x0, pf.y0), (pf.x0, pf.y1), 60, d="v", label=f"{mmi(bb.size.Z)}  OVERALL")
    vr.dim((prr.x0, prr.y0), (prr.x1, prr.y0), -60, d="h", label=f"{mmi(bb.size.Y)}  OVERALL")
    for (a, b, lab, which, off, d) in (dims or {}).get("extra", []):
        vv, pp = {"front": (vf, pf), "top": (vt, pt), "right": (vr, prr)}[which]
        vv.dim(pp.map(a), pp.map(b), off, d=d, label=lab)
    pi = Proj(shapes, "iso", c)
    place_view(S1, pi, (1780, 130, 1580, 700), "ISOMETRIC (reference)")
    S1.notes(120, 1660, 2150, notes, title="NOTES", fs=14)
    # sheet 2: ballooned iso + parts list
    S2 = ms.Sheet(title=title + " - PARTS", number=f"{number}", project=project, material="See parts list", finish="See parts list",
                  mass=dims.get("mass", "-") if dims else "-", qty="1", sheet=f"{sheet0 + 1} of {total}", date=PS.DATE, scale="AS SHOWN")
    vi, _ = place_view(S2, pi, (200, 160, 1450, 1500), "ISOMETRIC - ITEM BALLOONS")
    items = []
    for i, p in enumerate(parts, 1):
        a = anchor(p)
        if a:
            items.append((i, a))
    balloons(vi, pi, items)
    rows = item_rows(parts)
    parts_list(S2, 1760, 160, rows[:62])
    return [S1, S2]


# ---------------------------------------------------------------------------------------------- sections
def _cut_faces(sol, axis, at):
    out = []
    for f in sol.faces():
        try:
            nrm = f.normal_at()
            cc = f.center()
        except Exception:
            continue
        comp = {"x": (nrm.X, cc.X), "y": (nrm.Y, cc.Y), "z": (nrm.Z, cc.Z)}[axis]
        if abs(abs(comp[0]) - 1) < 1e-3 and abs(comp[1] - at) < 0.05:
            out.append(f)
    return out


def section_view(S, parts, axis, at, keep, box, label, crop=None, view=None, scale=None, hatch_cycle=("hA", "hB")):
    """cut the assembled model at axis=at, keep the side 'keep' (+1/-1), look at the cut face. crop=((x0,y0,z0),(x1,y1,z1))."""
    big = 20000.0
    lo = [-big] * 3
    hi = [big] * 3
    ia = "xyz".index(axis)
    if keep > 0:
        lo[ia] = at
    else:
        hi[ia] = at
    if crop:
        for i in range(3):
            if i != ia:
                lo[i], hi[i] = max(lo[i], crop[0][i]), min(hi[i], crop[1][i])
            else:
                if keep > 0:
                    hi[i] = min(hi[i], at + (crop[1][i] - crop[0][i]))
                else:
                    lo[i] = max(lo[i], at - (crop[1][i] - crop[0][i]))
    cb = bd.Box(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], align=(bd.Align.MIN,) * 3).moved(bd.Location(tuple(lo)))
    kept, cuts = [], []
    for p in parts:
        for s in (p.placed() if p.place else []):
            sb = s.bounding_box()
            if sb.max.X < lo[0] or sb.min.X > hi[0] or sb.max.Y < lo[1] or sb.min.Y > hi[1] or sb.max.Z < lo[2] or sb.min.Z > hi[2]:
                continue
            try:
                r = s & cb
            except Exception:
                continue
            sols = r.solids() if hasattr(r, "solids") else []
            for so in sols:
                kept.append(so)
                cuts += [(p, f) for f in _cut_faces(so, axis, at)]
    if not kept:
        return None, None
    view = view or {("x", 1): "left", ("x", -1): "right", ("y", 1): "front", ("y", -1): "rear", ("z", -1): "top"}[(axis, keep)]
    pr = Proj(kept, view)
    v, n = place_view(S, pr, box, label, scale)
    hp = {}
    for p, f in cuts:
        pat = hp.setdefault(p.pn, hatch_cycle[len(hp) % 2])
        d = []
        for w in [f.outer_wire()] + list(f.inner_wires()):
            pts = []
            for e in w.edges():
                k = 1 if e.geom_type.name == "LINE" else 12
                pts += [pr.map((q.X, q.Y, q.Z)) for q in (e.position_at(i / k) for i in range(k))]
            d.append("M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in (v.p(x, y) for x, y in pts)) + " Z")
        v.add(f'<path d="{" ".join(d)}" fill="url(#{pat})" fill-rule="evenodd" stroke="#111" stroke-width="1.6"/>')
    return v, pr


# ---------------------------------------------------------------------------------------------- weldments
def weld_points(pa, pb, ia=0, ib=0):
    """closest-point pair between instance ia of part a and ib of part b (contact for a weld)."""
    try:
        sa, sb = pa.placed()[ia], pb.placed()[ib]
        d, p1, p2 = sa.distance_to_with_closest_points(sb)
        return (p1.X, p1.Y, p1.Z)
    except Exception:
        return None


def region_parts(parts, ref_pn, grow=100.0):
    """copies of the parts holding only the instances inside the first instance of ref_pn (one weldment out of several)."""
    import copy
    ref = next(p for p in parts if p.pn == ref_pn)
    b = ref.placed()[0].bounding_box()
    out = []
    for p in parts:
        q = copy.copy(p)
        keep = []
        for pl_, s in zip(p.place, p.placed()):
            c = s.bounding_box().center()
            if b.min.X - grow <= c.X <= b.max.X + grow:        # weldments repeat along X
                keep.append(pl_)
        q.place = keep
        if keep:
            out.append(q)
    return out


def weldment_sheet(parts, number, title, project, welds, notes, views=("top", "front", "iso"), sheet_no="1 of 1", mass=None, extra_dims=None,
                   notes_title="WELDING NOTES", finish="Powder coat after welding, see notes"):
    """welds: [(pnA, ia, pnB, ib, view, kind, size, dict(other, allround, length, tail))]"""
    shapes = shapes_of(parts)
    comp = bd.Compound(shapes)
    bb = comp.bounding_box()
    c = (bb.center().X, bb.center().Y, bb.center().Z)
    mass = mass or sum(p.mass() * (len(p.place) or p.qty) for p in parts if p.kind != "BUY")
    S = ms.Sheet(title=title, number=number, project=project, material="See item list", finish=finish,
                 mass=f"{mass:.1f} kg [{mass * 2.2046:.1f} lb]", qty="1", sheet=sheet_no, date=PS.DATE, scale="AS SHOWN")
    P = {k: Proj(shapes, k, c) for k in views}
    W = 1550
    n = next((m for m in GA_SCALES if P["top"].size[0] * K / m <= W and P["top"].size[1] * K / m <= 470 and P["front"].size[1] * K / m <= 470), GA_SCALES[-1])
    vt, _ = place_view(S, P["top"], (130, 150, W, 470), "TOP VIEW", n)
    vf, _ = place_view(S, P["front"], (130, 790, W, 470), "FRONT VIEW", n)
    vi, _ = place_view(S, P["iso"], (1820, 140, 1500, 900), "ISOMETRIC")
    vv = {"top": (vt, P["top"]), "front": (vf, P["front"]), "iso": (vi, P["iso"])}
    vt.dim((P["top"].x0, P["top"].y0), (P["top"].x1, P["top"].y0), -70, d="h", label=f"{mmi(bb.size.X)}")
    vt.dim((P["top"].x0, P["top"].y0), (P["top"].x0, P["top"].y1), 70, d="v", label=f"{mmi(bb.size.Y)}")
    vf.dim((P["front"].x1, P["front"].y0), (P["front"].x1, P["front"].y1), -70, d="v", label=f"{mmi(bb.size.Z)}")
    for (a, b, lab, which, off, d) in extra_dims or []:
        v_, p_ = vv[which]
        v_.dim(p_.map(a), p_.map(b), off, d=d, label=lab)
    # balloons on iso
    items = []
    for i, p in enumerate(parts, 1):
        a = anchor(p)
        if a:
            items.append((i, a))
    balloons(vi, P["iso"], items)
    # weld symbols
    byp = {p.pn: p for p in parts}
    for k, (a, ia, b, ib, which, kind, size, opt) in enumerate(welds):
        if a not in byp or b not in byp:
            continue
        pt = weld_points(byp[a], byp[b], ia, ib)
        if not pt:
            continue
        v_, p_ = vv[which]
        x, y = p_.map(pt)
        cx = (p_.x0 + p_.x1) / 2
        dx = (90 if x >= cx else -90) / v_.s
        dy = (60 + 30 * (k % 3)) / v_.s
        v_.weld((x, y), (x + dx, y + dy), kind=kind, size=size, other=opt.get("other"), allround=opt.get("allround", False),
                length=opt.get("length", ""), tail=opt.get("tail"))
    rows = item_rows(parts)
    h = parts_list(S, 130, 1400, rows, title="ITEM LIST", fs=14)
    S.notes(1820, 1100, 1500, notes, title=notes_title, fs=14)
    return S
