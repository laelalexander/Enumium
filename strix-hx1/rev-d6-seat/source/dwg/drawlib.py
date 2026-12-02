"""drawlib: production drawing sheets from build123d solids.

Hidden-line views by build123d / OpenCascade HLR, true-scale hatched sections from trimesh plane cuts of the same
solids, matplotlib for the sheet (PDF + PNG). A3 landscape, third-angle projection, every dimension mm [inch].
Copied from the Nero Wren W1 drawlib and adapted for the Strix HX-1.
"""
import hashlib
import math
import os
import re

import matplotlib

matplotlib.use("Agg")
import fitz  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from build123d import GeomType  # noqa: E402
from matplotlib.patches import Circle, PathPatch, Polygon, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from shapely.geometry import Polygon as SPoly  # noqa: E402
from shapely.geometry import box as sbox  # noqa: E402

import common as C  # noqa: E402
import branding as BR  # noqa: E402

plt.rcParams["hatch.linewidth"] = 0.25
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["pdf.fonttype"] = 42

W, H = 420.0, 297.0
MARGIN = 10.0
RED = "#b00020"
BLUE = "#0a3a9a"
HATCHES = ["////", "\\\\\\\\", "xxxx", "||||", "----", "++++", "....", "//", "\\\\", "oo"]

# ------------------------------------------------------------------ lettering standard (ISO 3098 / ASME Y14.2, A3)
# Heights are CAP heights in mm on the printed A3 sheet. DejaVu Sans cap height = 0.729 em.
CAP = 0.729
H_TXT = 3.5        # notes, dimensions, tables, labels, balloons, hole tags (ASME min 3.0 / ISO 3.5 for A3 notes)
H_MIN = 2.5        # title-block field captions, zone letters, footer (ISO 3098 minimum)
H_TTL = 5.0        # view / section titles, sheet headings
H_NUM = 7.0        # drawing number, cover title
LH = 5.3           # table / note line pitch for H_TXT (mm)
ARROW = "head_width=0.25,head_length=0.8"     # ~3 mm x 1 mm arrowheads (ISO 129)


def pt(h):
    """Font size (pt) giving a cap height of h mm."""
    return h / CAP / 25.4 * 72


def std(fs):
    """Map a legacy point size to the standard lettering height (pt)."""
    if fs is None or fs < 7.5:
        return pt(H_TXT)
    if fs < 12:
        return pt(H_TTL)
    return pt(H_NUM)


_FT = {}
_TW = {}


def text_w(s, h=H_TXT, bold=False):
    """Printed width (mm) of a string (widest line) at cap height h."""
    key = (s, h, bold)
    if key in _TW:
        return _TW[key]
    from matplotlib.font_manager import FontProperties, findfont
    from matplotlib.ft2font import FT2Font
    if bold not in _FT:
        _FT[bold] = FT2Font(findfont(FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal")))
    f = _FT[bold]
    f.set_size(pt(h), 72)
    w = 0.0
    for ln in str(s).split("\n"):
        f.set_text(ln, 0.0)
        w = max(w, f.get_width_height()[0] / 64.0 * 25.4 / 72)
    _TW[key] = w
    return w


def wrap(text, width, h=H_TXT, bold=False, indent=0.0):
    """Greedy word wrap to a printed width (mm); continuation lines of a paragraph are `indent` narrower."""
    out = []
    for para in str(text).split("\n"):
        lines, cur = [], ""
        for w in para.split(" "):
            t = (cur + " " + w) if cur else w
            if not cur or text_w(t, h, bold) + (indent if lines else 0.0) <= width:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        out += lines
    return out


def _split_dual(text):
    """'1234.5 [48.602]' -> ('1234.5', '[48.602]') for the ASME position method (mm above, inch below)."""
    t = str(text)
    if "\n" in t or t.count("[") != 1:
        return t, None
    m = re.match(r"^(.*?)\s*(\[[^\]]*\])(.*)$", t)
    if not m:
        return t, None
    main = (m.group(1) + m.group(3)).strip()
    return (main or t), m.group(2)


def fmt(mm, dec=1):
    """'mm [inch]' string, inches to 3 places."""
    return "%.*f [%.3f]" % (dec, mm, mm / 25.4)


def dia(mm, dec=1):
    return "Ø%.*f [Ø%.3f]" % (dec, mm, mm / 25.4)


def _basis(direction, up):
    w = np.array(direction, float)
    w /= np.linalg.norm(w)
    u = np.cross(np.array(up, float), w)
    u /= np.linalg.norm(u)
    v = np.cross(w, u)
    return u, v, w


def tess(shape, tol=0.05, ang=0.2):
    vs, ts = shape.tessellate(tol, ang)
    return trimesh.Trimesh(np.array([tuple(v) for v in vs]), np.array(ts), process=True)


def _edge_pts(e):
    try:
        if e.geom_type == GeomType.LINE:
            return np.array([tuple(e @ 0), tuple(e @ 1)])[:, :2]
        n = 8 if e.length < 3 else (20 if e.length < 60 else 40)
        return np.array([tuple(e @ t) for t in np.linspace(0, 1, n)])[:, :2]
    except Exception:                       # degenerate (zero-length) edge from the polygonal HLR
        vs = [tuple(v) for v in e.vertices()] or [(0.0, 0.0, 0.0)]
        return np.array(vs + vs[:1])[:2, :2] if len(vs) < 2 else np.array(vs)[:, :2]


def hlr_poly(shape, direction, up):
    """Polygonal hidden-line removal (OCCT HLRBRep_PolyAlgo on the B-rep triangulation). Used for the smooth lofted
    skins (survival cell, canopy, sidepods, cover, hoop): the exact HLR drops most silhouette ('outline') lines of
    those spline surfaces, the polygonal algorithm draws them. Returns 2D edges in the drawlib (u, v) frame."""
    from build123d import Compound
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape
    u, v, w = _basis(direction, up)
    bb = shape.bounding_box()
    defl = max(0.03, max(bb.size.X, bb.size.Y, bb.size.Z) / 6000.0)
    BRepMesh_IncrementalMesh(shape.wrapped, defl, False, 0.2, True)
    algo = HLRBRep_PolyAlgo()
    algo.Load(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*w), gp_Dir(*u))))
    algo.Update()
    h = HLRBRep_PolyHLRToShape()
    h.Update(algo)

    def grab(*names):
        out = []
        for nm in names:
            s = getattr(h, nm)()
            if not s.IsNull():
                out += [_edge_pts(e) for e in Compound(s).edges()]
        return out
    return grab("VCompound", "OutLineVCompound"), grab("HCompound", "OutLineHCompound")


def hlr(shape, direction, up, cache=None, poly=False):
    """Visible and hidden polylines (2D, model mm in the view plane) of a shape seen from `direction`.
    cache: a name; results are stored under scripts/.cache keyed by the CAD source hash, so re-runs are quick
    and any change to the CAD sources invalidates them."""
    f = None
    if cache:
        key = hashlib.sha1(repr((C.SRC_HASH, cache, tuple(np.round(direction, 6)), tuple(np.round(up, 6)), "poly" if poly else "")).encode()).hexdigest()[:16]
        f = os.path.join(C.CACHE, "hlr_" + key + ".npz")
        if os.path.exists(f):
            z = np.load(f, allow_pickle=True)
            return list(z["vis"]), list(z["hid"])
    d = np.array(direction, float)
    cam = tuple(d / np.linalg.norm(d) * 1e5)
    if callable(shape):
        shape = shape()
    if poly:
        vis, hid = hlr_poly(shape, direction, up)
    else:
        vis, hid = shape.project_to_viewport(cam, tuple(up), look_at=(0, 0, 0))
        vis, hid = [_edge_pts(e) for e in vis], [_edge_pts(e) for e in hid]
    if f:
        a, b = np.empty(len(vis), object), np.empty(len(hid), object)
        a[:], b[:] = vis, hid
        np.savez_compressed(f, vis=a, hid=b)
    return vis, hid


class View:
    """Model (3D mm) -> sheet (mm) mapping of one orthographic view, with dimensioning helpers."""

    def __init__(self, sheet, direction, up, center, scale, origin3=(0, 0, 0)):
        self.s = sheet
        self.u, self.v, self.w = _basis(direction, up)
        self.c = np.array(center, float)
        self.k = scale
        self.o3 = np.array(origin3, float)      # model point drawn at `center`

    def p(self, p3):
        d = np.array(tuple(p3), float) - self.o3
        return self.c + self.k * np.array([d @ self.u, d @ self.v])

    def p2(self, xy):
        o = np.array([self.o3 @ self.u, self.o3 @ self.v])
        return self.c + self.k * (np.asarray(xy, float) - o)

    def _pt(self, q):
        q = tuple(q)
        return self.p(q) if len(q) == 3 else np.array(q, float)

    # ---- dimensions (value measured from the model points, in the view plane)
    def dim_h(self, a, b, off=8, prefix="", suffix="", dec=1, text=None, color="k", fs=5.0, tx=None):
        a, b = self._pt(a), self._pt(b)
        val = abs(a[0] - b[0]) / self.k
        self.s.dim(a, b, off, text or (prefix + fmt(val, dec) + suffix), True, color, fs, tx)

    def dim_v(self, a, b, off=-8, prefix="", suffix="", dec=1, text=None, color="k", fs=5.0, tx=None):
        a, b = self._pt(a), self._pt(b)
        val = abs(a[1] - b[1]) / self.k
        self.s.dim(a, b, off, text or (prefix + fmt(val, dec) + suffix), False, color, fs, tx)

    def dim_al(self, a, b, off=8, prefix="", suffix="", dec=1, text=None, color="k", fs=5.0):
        """Aligned dimension: true distance in the view plane between two points, offset to the left of a->b."""
        a, b = self._pt(a), self._pt(b)
        val = np.linalg.norm(b - a) / self.k
        self.s.dim_aligned(a, b, off, text or (prefix + fmt(val, dec) + suffix), color, fs)

    def leader(self, p3, text, dx=12, dy=10, color="k", fs=5.0):
        self.s.leader(self._pt(p3), text, dx, dy, color, fs)

    def rleader(self, p3, text, dx=12, dy=10, fs=5.0):
        self.s.leader(self._pt(p3), text, dx, dy, RED, fs)

    def balloon(self, p3, n, dx=14, dy=12, r=4.6, fs=4.6):
        self.s.balloon(self._pt(p3), n, dx, dy, r, fs)

    def tag(self, p3, text, dx=0.0, dy=0.0, color=BLUE, fs=None):
        """Feature tag (hole ID). Tags never overlap: a crowded tag moves out on a short leader to the nearest free spot."""
        a = self._pt(p3)
        w, h = text_w(text, H_TXT, True) + 1.2, H_TXT + 1.4
        placed = self.s.__dict__.setdefault("_tags", [])

        def free(c):
            return all(abs(c[0] - q[0]) > (w + q[2]) / 2 or abs(c[1] - q[1]) > (h + q[3]) / 2 for q in placed)
        c = a + np.array([dx, dy])
        if not free(c):
            for r in (7.0, 11.0, 15.0, 20.0, 26.0):
                for ang in range(90, 450, 30):
                    cc = a + r * np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
                    if free(cc):
                        c = cc
                        break
                else:
                    continue
                break
            self.s.ax.plot([a[0], c[0]], [a[1], c[1]], color=color, lw=0.2, zorder=6)
            self.s.ax.add_patch(Circle(a, 0.45, fc=color, ec="none", zorder=6))
        placed.append((c[0], c[1], w, h))
        self.s.ax.text(c[0], c[1], text, color=color, fontweight="bold", ha="center", va="center", zorder=7,
                       bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.85), _mm=H_TXT)

    def centerline(self, a, b, ext=3, color="#555", lw=0.18):
        a, b = self._pt(a), self._pt(b)
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        a, b = a - d * ext, b + d * ext
        self.s.ax.plot([a[0], b[0]], [a[1], b[1]], color=color, lw=lw, dashes=(18, 3, 3, 3), zorder=5)

    def cross(self, p3, r=2.5):
        a = self._pt(p3)
        for d in ((r, 0), (0, r)):
            self.s.ax.plot([a[0] - d[0], a[0] + d[0]], [a[1] - d[1], a[1] + d[1]], color="#444", lw=0.15, dashes=(8, 2, 2, 2), zorder=5)

    def circle(self, p3, d_mm, **kw):
        a = self._pt(p3)
        kw.setdefault("fill", False)
        kw.setdefault("lw", 0.35)
        self.s.ax.add_patch(Circle(a, d_mm / 2 * self.k, zorder=4, **kw))

    def poly(self, pts3, closed=False, **kw):
        q = np.array([self._pt(p) for p in pts3])
        if closed:
            q = np.vstack([q, q[:1]])
        kw.setdefault("color", "k")
        kw.setdefault("lw", 0.35)
        self.s.ax.plot(q[:, 0], q[:, 1], zorder=kw.pop("zorder", 4), **kw)

    def cutline(self, a, b, name, arrow=(0, 1), ext=6):
        a, b = self._pt(a), self._pt(b)
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        a, b = a - d * ext, b + d * ext
        self.s.ax.plot([a[0], b[0]], [a[1], b[1]], color=RED, lw=0.45, dashes=(14, 3, 3, 3), zorder=6)
        for q in (a, b):
            t = q + np.array(arrow) * 6.0
            self.s.ax.annotate("", xy=t, xytext=q, arrowprops=dict(arrowstyle="-|>," + ARROW + "", lw=0.5, color=RED, shrinkA=0, shrinkB=0), zorder=6)
            self.s.ax.text(*(q + np.array(arrow) * 10.5), name, _mm=H_TTL, fontweight="bold", color=RED, ha="center", va="center", zorder=7)

    def title(self, text, y=None, dy=-6, fs=6.2, x=None):
        self.s.vtitle(self.c[0] if x is None else x, (self.c[1] + dy) if y is None else y, text)


TOL = {
    "MACH": ["UNLESS OTHERWISE SPECIFIED:", "MACHINED PART, ISO 2768-m", "LINEAR ±0.1 [±.004] UP TO 30 [1.181]", "±0.2 [±.008] 30-120; ±0.3 [±.012] 120-400",
             "ANGLES ±0.5°;  DEBURR, BREAK EDGES 0.3 [.012]", "SURFACE Ra 3.2 µm [125 µin]", "TOLERANCED FEATURES AS SHOWN"],
    "PLATE": ["UNLESS OTHERWISE SPECIFIED:", "FLAT CUT PART (WATERJET / LASER), ISO 2768-m", "PROFILE ±0.3 [±.012]", "HOLE POSITION ±0.2 [±.008] FROM DATUM",
              "HOLE DIAMETER +0.15/-0.05 [+.006/-.002]", "DEBURR BOTH FACES, BREAK EDGES 0.3 [.012]", "KERF NOT COMPENSATED IN THE DXF"],
    "WELD": ["UNLESS OTHERWISE SPECIFIED:", "TIG WELDMENT, 4130N", "CUT TUBE LENGTH ±0.5 [±.020]", "NODE POSITION ±1.5 [±.059] IN THE JIG",
             "ANGLES ±0.5°", "FLAT PARTS ±0.3 [±.012]", "WELD ALL ROUND EVERY JOINT"],
    "FDM": ["UNLESS OTHERWISE SPECIFIED:", "FDM PRINTED PART, PETG, AS PRINTED", "LINEAR ±0.2 [±.008]", "HOLES +0.2/-0.0 [+.008/-.000]",
            "ANGLES ±1°", "BREAK BED EDGE 0.4 [.016]", "NO SUPPORT ON MATING FACES"],
    "ASM": ["ASSEMBLY DRAWING", "DRAWN FROM THE CAD SOLIDS IN THEIR", "ASSEMBLED POSITIONS", "BALLOONS = ITEM NUMBERS (ITEM LIST)",
            "TORQUES IN N·m [lbf·in]", "MACHINED ISO 2768-m; TUBE CUT ±0.5 [±.020]", "DO NOT SCALE THE DRAWING"],
    "SAND": ["UNLESS OTHERWISE SPECIFIED:", "CFRP / HONEYCOMB SANDWICH PANEL", "PROFILE ±0.5 [±.020] (CNC ROUTED)", "HOLES: POT INSERTS, THEN DRILL",
             "HOLE POSITION ±0.3 [±.012] FROM DATUM", "THICKNESS +0.3/-0 [+.012/-0]", "PANEL EDGES CLOSED WITH POTTING"],
    "COMP": ["UNLESS OTHERWISE SPECIFIED:", "COMPOSITE / FORMED PART", "MOULD STATIONS ±1.0 [±.039]", "TRIM LINES ±1.5 [±.059]",
             "LAMINATE THICKNESS +0.3/-0 [+.012/-0]", "ANGLES ±1°", "DO NOT SCALE THE DRAWING"],
    "LPBF": ["UNLESS OTHERWISE SPECIFIED:", "Ti-6Al-4V LPBF + HIP, THEN MACHINED", "MACHINED FACES/BORES ISO 2768-m", "AS-PRINTED SURFACES ±0.3 [±.012]",
             "ANGLES ±0.5°; BREAK EDGES 0.3 [.012]", "MACHINED Ra 1.6 µm, AS-BUILT Ra 12.5", "TOLERANCED FEATURES AS SHOWN"],
    "TUBE": ["UNLESS OTHERWISE SPECIFIED:", "CUT TUBE / MACHINED ENDS", "LENGTH ±0.5 [±.020]", "ENDS SQUARE WITHIN 0.2 [.008]",
             "HOLES ±0.1 [±.004] POSITION", "ANGLES ±0.5°; DEBURR", "ISO 2768-m FOR FITTINGS"],
    "REF": ["INTERFACE / ENVELOPE SHEET", "ENVELOPE ±1.0 [±.039]", "HOLE POSITION ±0.2 [±.008]", "VALUES FROM THE DESIGN BASIS",
            "AND THE STRUCTURAL REPORT", "", "DO NOT SCALE THE DRAWING"],
}


TB_W, TOL_W, BAND_H = 200.0, 112.0, 56.0       # title block, tolerance block, bottom band height
BAND_TOP = MARGIN + BAND_H                     # nothing but the band below this line
FLOW_BOTTOM = BAND_TOP + 4.0                   # tables / notes stop here


class Sheet:
    def __init__(self, number, title, part_no="", material="", finish="", scale="1:1", sheet="1 OF 1", tol="ASM", tool=None):
        if part_no and len(part_no) > 26 and ", " in part_no:          # compact BOM list: ST-C61, C61F, C62 ...
            items = part_no.split(", ")
            pre = os.path.commonprefix(items)
            pre = pre[:pre.rfind("-") + 1] if "-" in pre else ""
            part_no = items[0] + ", " + ", ".join(i[len(pre):] for i in items[1:]) if pre else part_no
        self.meta = dict(number=number, title=title, part_no=part_no, material=material, finish=finish, scale=scale, sheet=sheet,
                         tol=tol, tool=tool or C.TOOL)
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, W)
        self.ax.set_ylim(0, H)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        _raw = self.ax.text

        def _text(x, y, s, *a, **kw):           # every label on the sheet goes through the lettering standard
            if "_mm" in kw:
                kw["fontsize"] = pt(kw.pop("_mm"))
            else:
                kw["fontsize"] = std(kw.get("fontsize"))
            return _raw(x, y, s, *a, **kw)
        self.ax.text = _text
        self.blocks = []                         # deferred tables / notes: (x, y, kind, payload)
        self._border()
        self._title()

    # ---------------------------------------------------------------- frame
    def _border(self):
        ax = self.ax
        ax.add_patch(Rectangle((MARGIN, MARGIN), W - 2 * MARGIN, H - 2 * MARGIN, fill=False, lw=0.7))
        ax.add_patch(Rectangle((MARGIN - 5, MARGIN - 5), W - 2 * MARGIN + 10, H - 2 * MARGIN + 10, fill=False, lw=0.2))
        n = 8
        for i in range(n):
            x = MARGIN + (W - 2 * MARGIN) * (i + 0.5) / n
            for y in (MARGIN - 2.5, H - MARGIN + 2.5):
                ax.text(x, y, str(n - i), ha="center", va="center", _mm=H_MIN)
            if i:
                xx = MARGIN + (W - 2 * MARGIN) * i / n
                ax.plot([xx, xx], [MARGIN - 5, MARGIN], color="k", lw=0.2)
                ax.plot([xx, xx], [H - MARGIN, H - MARGIN + 5], color="k", lw=0.2)
        m = 6
        for j in range(m):
            y = MARGIN + (H - 2 * MARGIN) * (j + 0.5) / m
            for x in (MARGIN - 2.5, W - MARGIN + 2.5):
                ax.text(x, y, "ABCDEF"[j], ha="center", va="center", _mm=H_MIN)
            if j:
                yy = MARGIN + (H - 2 * MARGIN) * j / m
                ax.plot([MARGIN - 5, MARGIN], [yy, yy], color="k", lw=0.2)
                ax.plot([W - MARGIN, W - MARGIN + 5], [yy, yy], color="k", lw=0.2)

    def fit_text(self, x, y, w, h, text, sizes=(H_TXT, 3.0, H_MIN), bold=False, color="k", ha="left", lines_max=None):
        """Write `text` into the box (x, y) top-left, w x h mm: the largest standard height whose wrapped lines fit."""
        for hh in sizes:
            ls = wrap(text, w, hh, bold)
            need = (len(ls) - 1) * 1.2 * hh / CAP + 1.3 * hh
            if need <= h + 0.01 and (lines_max is None or len(ls) <= lines_max):
                break
        x0 = x + (w / 2 if ha == "center" else 0)
        return self.ax.text(x0, y, "\n".join(ls), ha=ha, va="top", color=color, fontweight="bold" if bold else "normal",
                            linespacing=1.2, _mm=hh, zorder=10)

    def _title(self):
        """Bottom band, full width, BAND_H high: status box (left), tolerance block, title block (right)."""
        ax, m = self.ax, self.meta
        x0, y0, w = W - MARGIN - TB_W, MARGIN, TB_W
        rows = (11.0, 11.0, 17.0, 17.0)             # SCALE row, BOM row, TITLE row, PROJECT row (bottom up)
        ys = [y0 + sum(rows[:i]) for i in range(5)]
        ax.add_patch(Rectangle((x0, y0), w, BAND_H, fc="white", ec="k", lw=0.6, zorder=8))
        for yy in ys[1:4]:
            ax.plot([x0, x0 + w], [yy, yy], color="k", lw=0.3, zorder=9)
        cols = (x0 + 70, x0 + 150)
        for xx in cols:
            ax.plot([xx, xx], [ys[0], ys[2]], color="k", lw=0.3, zorder=9)
        ax.plot([x0 + 130, x0 + 130], [ys[2], ys[3]], color="k", lw=0.3, zorder=9)

        def cell(cx, cy, cw, ch, lab, val, sizes=(H_TXT, 3.0, H_MIN), bold=False):
            ax.text(cx + 1.2, cy + ch - 1.0, lab, va="top", color="#444", _mm=H_MIN, zorder=10)
            return self.fit_text(cx + 1.5, cy + ch - 4.6, cw - 3.0, ch - 5.4, val, sizes=sizes, bold=bold)

        # project row
        ax.text(x0 + 1.2, ys[4] - 1.0, "PROJECT", va="top", color="#444", _mm=H_MIN, zorder=10)
        ax.text(x0 + 1.5, ys[3] + 6.8, C.PROJECT + "  ·  " + C.COMPANY, va="baseline", fontweight="bold",
                _mm=H_TTL if text_w(C.PROJECT + "  ·  " + C.COMPANY, H_TTL, True) < w - 4 else H_TXT, zorder=10)
        ax.text(x0 + 1.5, ys[3] + 1.6, C.SUBTITLE, va="bottom", color="#333", _mm=H_MIN, zorder=10)
        ax.text(x0 + w - 1.5, ys[3] + 1.6, "DRAWN BY: " + BR.DRAWN_BY, va="bottom", ha="right", fontweight="bold", _mm=H_MIN, zorder=10)
        # title + drawing number
        t = m["title"].upper()
        cell(x0, ys[2], 130, rows[2], "TITLE", t, sizes=(H_TTL, 4.0, H_TXT, 3.0), bold=True)
        ax.text(x0 + 131.2, ys[3] - 1.0, "DRAWING No.", va="top", color="#444", _mm=H_MIN, zorder=10)
        ax.text(x0 + 165, ys[2] + 3.2, m["number"], ha="center", va="bottom", fontweight="bold",
                _mm=H_NUM if text_w(m["number"], H_NUM, True) < 66 else H_TTL, zorder=10)
        cell(x0, ys[1], 70, rows[1], "BOM LINE(S)", m["part_no"] or "-", bold=True)
        cell(cols[0], ys[1], 80, rows[1], "MATERIAL", (m["material"] or "SEE ITEM LIST").upper())
        cell(cols[1], ys[1], 50, rows[1], "FINISH", (m["finish"] or "-").upper())
        self._scale_txt = cell(x0, ys[0], 70, rows[0], "SCALE (A3) / SHEET", "%s   SHEET %s" % (m["scale"], m["sheet"]))
        cell(cols[0], ys[0], 80, rows[0], "UNITS / PROJECTION", "MM [INCH]  3RD ANGLE")
        cell(cols[1], ys[0], 50, rows[0], "REV / DATE", "%s   %s" % (C.REV, C.DATE))
        cx, cy = cols[0] + 72, ys[0] + 4.2           # third-angle symbol
        ax.add_patch(Circle((cx, cy), 2.4, fill=False, lw=0.3, zorder=10))
        ax.add_patch(Circle((cx, cy), 1.2, fill=False, lw=0.3, zorder=10))
        ax.add_patch(Polygon([(cx - 11, cy - 1.2), (cx - 5, cy - 2.4), (cx - 5, cy + 2.4), (cx - 11, cy + 1.2)], fill=False, lw=0.3, zorder=10))
        # tolerance block
        tx = x0 - TOL_W
        ax.add_patch(Rectangle((tx, y0), TOL_W, BAND_H, fc="white", ec="k", lw=0.6, zorder=8))
        tl = TOL[m["tol"]]
        ax.text(tx + 1.5, y0 + BAND_H - 1.5, tl[0], va="top", fontweight="bold", _mm=H_TXT if text_w(tl[0], H_TXT, True) < TOL_W - 3 else 3.0,
                zorder=10)
        self.fit_text(tx + 1.5, y0 + BAND_H - 7.6, TOL_W - 3, BAND_H - 9, "\n".join(s_ for s_ in tl[1:] if s_), sizes=(H_TXT, 3.0, H_MIN))
        # status box (bottom left)
        sx, sw = MARGIN, tx - MARGIN
        ax.add_patch(Rectangle((sx, y0), sw, BAND_H, fc="white", ec="k", lw=0.6, zorder=8))
        ax.text(sx + 1.2, y0 + BAND_H - 1.0, "STATUS", va="top", color="#444", _mm=H_MIN, zorder=10)
        self.fit_text(sx + 1.5, y0 + BAND_H - 4.6, sw - 3, 34, C.STATUS, sizes=(3.0, H_MIN), bold=True, color="#8a0000")
        self.fit_text(sx + 1.5, y0 + 12.5, sw - 3, 11, "CAD source revision %s. Do not scale the drawing." % C.SRC_HASH,
                      sizes=(H_MIN,), color="#444")
        note = C.REVNOTES.get(m["number"])
        if note:                                     # revision block: top right corner (ASME Y14.35)
            ls = wrap("%s  %s" % (C.DATE, note), 150, H_TXT)
            rh = 3 + len(ls) * H_TXT * 1.25 * 1.2
            rx, ry = W - MARGIN - 170, H - MARGIN - rh
            ax.add_patch(Rectangle((rx, ry), 170, rh, fc="white", ec="k", lw=0.5, zorder=8))
            ax.add_patch(Rectangle((rx, ry), 16, rh, fc="#222", ec="k", lw=0.5, zorder=8))
            ax.text(rx + 8, ry + rh / 2, "REV\n" + C.REV, color="white", fontweight="bold", ha="center", va="center", _mm=H_TXT, zorder=10)
            ax.text(rx + 18, ry + rh - 1.5, "\n".join(ls), va="top", _mm=H_TXT, zorder=10, linespacing=1.2)
        ax.text(W / 2, 1.0, BR.FOOTER, color="#333", ha="center", va="bottom", _mm=H_MIN if text_w(BR.FOOTER, H_MIN) < W - 8 else 2.0)

    def set_scale(self, text):
        self.meta["scale"] = text
        self._scale_txt.set_text("%s   SHEET %s" % (text, self.meta["sheet"]))

    def set_sheet(self, text):
        self.meta["sheet"] = text
        self._scale_txt.set_text("%s   SHEET %s" % (self.meta["scale"], text))

    # ---------------------------------------------------------------- views
    def view(self, shapes, direction, up, center, scale, hidden=True, origin3=None, title=None, lw=0.35, cache=None, color="k",
             hid_color="#777", clip=None, title_dy=None, poly=False):
        """Hidden-line view of a shape (or list: each projected on its own, no mutual hiding). Returns the View."""
        if not isinstance(shapes, (list, tuple)):
            shapes = [shapes]
        if origin3 is None:
            bb = shapes[0].bounding_box()
            origin3 = tuple((bb.min + bb.max) / 2)
        vw = View(self, direction, up, center, scale, origin3)
        ymin, xmin, xmax = 1e9, 1e9, -1e9
        clip_patch = None
        if clip is not None:
            clip_patch = Rectangle((clip[0], clip[1]), clip[2] - clip[0], clip[3] - clip[1], transform=self.ax.transData, fill=False, ec="none")
            self.ax.add_patch(clip_patch)
        for i, sh in enumerate(shapes):
            vis, hid = hlr(sh, direction, up, cache=(cache + "#%d" % i) if cache else None, poly=poly)
            if hidden:
                for e in hid:
                    q = vw.p2(e)
                    ln, = self.ax.plot(q[:, 0], q[:, 1], color=hid_color, lw=0.13, dashes=(4, 2.5), zorder=1)
                    if clip_patch is not None:
                        ln.set_clip_path(clip_patch)
            for e in vis:
                q = vw.p2(e)
                ln, = self.ax.plot(q[:, 0], q[:, 1], color=color, lw=lw, solid_capstyle="round", zorder=2)
                if clip_patch is not None:
                    ln.set_clip_path(clip_patch)
                ymin = min(ymin, q[:, 1].min())
                xmin, xmax = min(xmin, q[:, 0].min()), max(xmax, q[:, 0].max())
        vw.xmin, vw.xmax = xmin, xmax
        vw.ymin = max(ymin, clip[1]) if clip is not None else ymin
        if title:
            self.vtitle(center[0], vw.ymin - (title_dy if title_dy is not None else 6), title, vw.xmax - vw.xmin if vw.xmax > vw.xmin else None)
        return vw

    def section(self, meshes, origin, normal, up, center, scale, origin3=None, nohatch=(), outline_lw=0.45, clip=None, hatch_idx=None,
                fills=None):
        """True-scale section: every mesh cut by the plane (origin, normal); cut faces hatched, one direction per
        part. The viewer is on the +normal side looking back at the plane. meshes: list of trimesh (None skipped).
        nohatch: indices drawn as plain grey (bolts, bought parts left unsectioned by convention)."""
        if not isinstance(meshes, (list, tuple)):
            meshes = [meshes]
        if origin3 is None:
            origin3 = origin
        vw = View(self, normal, up, center, scale, origin3)
        n = np.array(normal, float) / np.linalg.norm(normal)
        for i, m in enumerate(meshes):
            if m is None:
                continue
            try:
                sec = m.section(plane_origin=origin, plane_normal=n)
            except Exception:
                sec = None
            if sec is None:
                continue
            polys = []
            for d in sec.discrete:
                q = np.array([vw.p(pt) for pt in d])
                if len(q) >= 4:
                    try:
                        pg = SPoly(q)
                        if not pg.is_valid:
                            pg = pg.buffer(0)
                        if pg.area > 1e-5:
                            polys.append(pg)
                    except Exception:
                        pass
            polys.sort(key=lambda g: -g.area)
            region = None
            for pg in polys:            # even-odd fill
                region = pg if region is None else region.symmetric_difference(pg)
            if region is None or region.is_empty:
                continue
            if clip is not None:
                region = region.intersection(sbox(*clip))
                if region.is_empty:
                    continue
            geoms = list(region.geoms) if hasattr(region, "geoms") else [region]
            for g in geoms:
                if g.geom_type != "Polygon" or g.area < 1e-4:
                    continue
                verts, codes = [], []
                for ring in [g.exterior] + list(g.interiors):
                    c = np.array(ring.coords)
                    verts += list(c)
                    codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
                solid = i in nohatch
                fc = (fills[i] if fills and fills[i] else ("#d2d2d2" if solid else "white"))
                patch = PathPatch(Path(verts, codes), fc=fc, ec="k", lw=outline_lw,
                                  hatch=None if solid else HATCHES[(hatch_idx[i] if hatch_idx else i) % len(HATCHES)], zorder=3)
                patch._hatch_color = matplotlib.colors.to_rgba("#555555")
                self.ax.add_patch(patch)
        if clip is not None:
            self.ax.add_patch(Rectangle((clip[0], clip[1]), clip[2] - clip[0], clip[3] - clip[1], fill=False, ec="#444", lw=0.25, ls=(0, (6, 3))))
        return vw

    def vtitle(self, x, y, text, width=None):
        """View / section title centred at x, top at y: 5 mm bold when it fits the view width, else 3.5 mm bold wrapped."""
        width = max(width or 0.0, 70.0) + 20.0
        if text_w(text, H_TTL, True) <= width:
            return self.ax.text(x, y, text, ha="center", va="top", fontweight="bold", _mm=H_TTL, zorder=7)
        ls = wrap(text, width, H_TXT, True)
        return self.ax.text(x, y, "\n".join(ls), ha="center", va="top", fontweight="bold", _mm=H_TXT, linespacing=1.2, zorder=7)

    # ---------------------------------------------------------------- annotation primitives (sheet mm)
    def _dimtext(self, x, y, main, sub, color, rot=0, outside=False):
        """Dual dimension, position method: millimetres above (left of) the dimension line, [inches] below (right)."""
        bb = dict(fc="white", ec="none", pad=0.2, alpha=0.9)
        g = 0.9
        if rot == 0:
            self.ax.text(x, y + g, main, ha="center", va="bottom", color=color, zorder=7, bbox=bb, _mm=H_TXT)
            if sub:
                self.ax.text(x, y - g, sub, ha="center", va="top", color=color, zorder=7, bbox=bb, _mm=H_TXT)
        else:
            self.ax.text(x - g, y, main, ha="center", va="bottom", color=color, rotation=90, rotation_mode="anchor", zorder=7, bbox=bb, _mm=H_TXT)
            if sub:
                self.ax.text(x + g, y, sub, ha="center", va="top", color=color, rotation=90, rotation_mode="anchor", zorder=7, bbox=bb, _mm=H_TXT)

    def dim(self, a, b, off, text, horizontal=True, color="k", fs=None, tx=None):
        ax = self.ax
        a, b = np.array(a, float), np.array(b, float)
        sg = math.copysign(1, off)
        if horizontal:
            y = (max(a[1], b[1]) + off) if off > 0 else (min(a[1], b[1]) + off)
            p, q = np.array([a[0], y]), np.array([b[0], y])
            for s_ in (a, b):
                ax.plot([s_[0], s_[0]], [s_[1] + sg * 1.0, y + sg * 2.0], color=color, lw=0.18, zorder=5)
        else:
            x = (max(a[0], b[0]) + off) if off > 0 else (min(a[0], b[0]) + off)
            p, q = np.array([x, a[1]]), np.array([x, b[1]])
            for s_ in (a, b):
                ax.plot([s_[0] + sg * 1.0, x + sg * 2.0], [s_[1], s_[1]], color=color, lw=0.18, zorder=5)
        L = np.linalg.norm(q - p)
        main, sub = _split_dual(text)
        need = max(text_w(main), text_w(sub) if sub else 0.0)
        inside = L > 9
        arrow = dict(lw=0.22, color=color, shrinkA=0, shrinkB=0)
        if inside:
            ax.annotate("", xy=p, xytext=q, arrowprops=dict(arrowstyle="<|-|>," + ARROW, **arrow), zorder=5)
        else:
            d = (q - p) / max(L, 1e-9)
            ax.plot([p[0], q[0]], [p[1], q[1]], color=color, lw=0.22, zorder=5)
            for pt_, s2 in ((p, -1), (q, 1)):
                ax.annotate("", xy=pt_, xytext=pt_ + s2 * d * 6, arrowprops=dict(arrowstyle="-|>," + ARROW, **arrow), zorder=5)
        mid = (p + q) / 2
        fits = L > need + 7
        if horizontal:
            if tx is not None:
                self._dimtext(tx, mid[1], main, sub, color)
            elif fits:
                self._dimtext(mid[0], mid[1], main, sub, color)
            else:                                  # text beyond the right end on an extended dimension line
                xe = max(p[0], q[0]) + (6.5 if not inside else 1.5)
                ax.plot([max(p[0], q[0]), xe + need + 1], [mid[1], mid[1]], color=color, lw=0.18, zorder=5)
                self._dimtext(xe + need / 2 + 0.5, mid[1], main, sub, color)
        else:
            if tx is not None:
                self._dimtext(mid[0], tx, main, sub, color, rot=90)
            elif fits:
                self._dimtext(mid[0], mid[1], main, sub, color, rot=90)
            else:
                ye = max(p[1], q[1]) + (6.5 if not inside else 1.5)
                ax.plot([mid[0], mid[0]], [max(p[1], q[1]), ye + need + 1], color=color, lw=0.18, zorder=5)
                self._dimtext(mid[0], ye + need / 2 + 0.5, main, sub, color, rot=90)

    def dim_aligned(self, a, b, off, text, color="k", fs=None):
        ax = self.ax
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        n = np.array([-d[1], d[0]])
        p, q = a + n * off, b + n * off
        sg = math.copysign(1, off)
        for s_, e_ in ((a, p), (b, q)):
            ax.plot([s_[0] + n[0] * sg, e_[0] + n[0] * sg * 2.0], [s_[1] + n[1] * sg, e_[1] + n[1] * sg * 2.0], color=color, lw=0.18, zorder=5)
        ax.annotate("", xy=p, xytext=q, arrowprops=dict(arrowstyle="<|-|>," + ARROW, lw=0.22, color=color, shrinkA=0, shrinkB=0), zorder=5)
        ang = math.degrees(math.atan2(d[1], d[0]))
        flip = ang > 90 or ang < -90
        if flip:
            ang += 180
        main, sub = _split_dual(text)
        mid = (p + q) / 2
        up = np.array([-math.sin(math.radians(ang)), math.cos(math.radians(ang))])   # text 'up' direction
        bb = dict(fc="white", ec="none", pad=0.2, alpha=0.9)
        ax.text(*(mid + up * 0.9), main, ha="center", va="bottom", color=color, rotation=ang, rotation_mode="anchor", zorder=7, bbox=bb, _mm=H_TXT)
        if sub:
            ax.text(*(mid - up * 0.9), sub, ha="center", va="top", color=color, rotation=ang, rotation_mode="anchor", zorder=7, bbox=bb, _mm=H_TXT)

    def leader(self, a, text, dx=12, dy=10, color="k", fs=None):
        ax = self.ax
        a = np.array(a, float)
        b = a + np.array([dx, dy])
        ax.annotate("", xy=a, xytext=b, arrowprops=dict(arrowstyle="-|>," + ARROW, lw=0.25, color=color, shrinkA=0, shrinkB=0), zorder=6)
        ax.plot([b[0], b[0] + math.copysign(3.5, dx)], [b[1], b[1]], color=color, lw=0.25, zorder=6)
        ax.text(b[0] + math.copysign(4.5, dx), b[1], text, ha="left" if dx > 0 else "right", va="center", color=color, linespacing=1.2, zorder=7,
                bbox=dict(fc="white", ec="none", pad=0.25, alpha=0.9), _mm=H_TXT)

    def balloon(self, a, n, dx=14, dy=12, r=None, fs=None):
        """Item balloon on a leader. Balloons never overlap each other: a crowded one is pushed further out along its leader."""
        ax = self.ax
        a = np.array(a, float)
        r = max(5.0, text_w(str(n), H_TXT, True) / 2 + 2.0)
        placed = self.__dict__.setdefault("_balloons", [])
        d0 = np.array([dx, dy], float)
        if np.linalg.norm(d0) < 1e-6:
            d0 = np.array([10.0, 10.0])
        b = a + d0
        for k in range(40):
            ang = (k % 2 * 2 - 1) * (k // 2) * math.radians(8)
            rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
            cand = a + rot @ d0 * (1.0 + 0.12 * (k // 4))
            if all(np.linalg.norm(cand - q[:2]) > r + q[2] + 0.8 for q in placed) and MARGIN + r < cand[0] < W - MARGIN - r and BAND_TOP + r < cand[1] < H - MARGIN - r:
                b = cand
                break
        placed.append((b[0], b[1], r))
        d = (a - b) / max(np.linalg.norm(a - b), 1e-9)
        ax.plot([a[0], b[0] + d[0] * r], [a[1], b[1] + d[1] * r], color="k", lw=0.25, zorder=6)
        ax.add_patch(Circle(a, 0.6, fc="k", ec="k", lw=0, zorder=6))
        ax.add_patch(Circle(b, r, fc="white", ec="k", lw=0.4, zorder=7))
        ax.text(b[0], b[1], str(n), ha="center", va="center", zorder=8, fontweight="bold", _mm=H_TXT)

    def balloon_at(self, at, tip, n, r=None, fs=None):
        self.balloon(tip, n, at[0] - tip[0], at[1] - tip[1])

    # ---------------------------------------------------------------- tables & notes (flowed at finish())
    def table(self, x, y, widths, rows, title=None, fs=None, rh=None, header=True):
        """Queue a table with its top-left at (x, y). Laid out at finish(): rows that do not fit below (x, y) continue on
        a continuation sheet. Returns y (blocks queued at the same x follow on in call order)."""
        if rows:
            self.blocks.append(dict(x=x, y=y, kind="table", rows=[[str(c) for c in r] for r in rows], title=title, header=header,
                                    hint=sum(widths)))
        return y - 0.001 * (len(self.blocks))

    def notes(self, x, y, lines, title="NOTES", fs=None, lh=None):
        self.blocks.append(dict(x=x, y=y, kind="notes", lines=list(lines), title=title))
        return y - 0.001 * (len(self.blocks))

    def text(self, x, y, t, fs=None, **kw):
        if "_mm" not in kw:
            kw["fontsize"] = fs
        return self.ax.text(x, y, t, **kw)


    def image(self, path, x, y, w, h):
        img = plt.imread(path)
        ih, iw = img.shape[:2]
        s = min(w / iw, h / ih)
        ex = (x + (w - iw * s) / 2, x + (w + iw * s) / 2, y + (h - ih * s) / 2, y + (h + ih * s) / 2)
        self.ax.imshow(img, extent=ex, zorder=1, interpolation="lanczos")
        self.ax.set_xlim(0, W)
        self.ax.set_ylim(0, H)
        return ex, s


# ------------------------------------------------------------------ table / notes flow engine
PADX, PADY = 1.6, 1.0
PITCH = 1.2 * H_TXT / CAP          # baseline-to-baseline line pitch (mm) at 3.5 mm lettering
COLW = 191.0                       # continuation-sheet column width (two columns)
CONT_X = (MARGIN + 4, MARGIN + 4 + COLW + 10)
CONT_TOP = H - MARGIN - 13.0


def _rowh(n):
    return (n - 1) * PITCH + 1.3 * H_TXT + 2 * PADY


def _tbl_measure(b, width):
    rows, hdr = b["rows"], b["header"]
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    bold = [hdr and i == 0 for i in range(len(rows))]
    nat = [max(text_w(r[j], H_TXT, bold[i]) for i, r in enumerate(rows)) + 2 * PADX for j in range(ncol)]
    mn = [max(max(text_w(w, H_TXT, bold[i]) for w in (r[j].split(" ") or [""])) for i, r in enumerate(rows)) + 2 * PADX for j in range(ncol)]
    if sum(nat) <= width:
        widths = list(nat)
    elif sum(mn) > width:
        return None
    else:
        lo, hi = 0.0, max(nat)
        for _ in range(40):
            c = (lo + hi) / 2
            if sum(min(n, max(c, m)) for n, m in zip(nat, mn)) > width:
                hi = c
            else:
                lo = c
        widths = [min(n, max(lo, m)) for n, m in zip(nat, mn)]
    if b["title"]:
        tw = text_w(b["title"], H_TXT, True) + 2 * PADX
        if tw > sum(widths):
            widths[-1] += min(tw, width) - sum(widths)
    cells = [[wrap(r[j], widths[j] - 2 * PADX + 0.01, H_TXT, bold[i]) for j in range(ncol)] for i, r in enumerate(rows)]
    hts = [_rowh(max(len(c) for c in row)) for row in cells]
    tl = wrap(b["title"], sum(widths) - 2 * PADX, H_TXT, True) if b["title"] else []
    return dict(widths=widths, cells=cells, hts=hts, bold=bold, tl=tl, th=_rowh(len(tl)) if tl else 0.0, nat=sum(nat))


def _lines(ax, x, ytop, lines, bold=False, color="k", indent=0.0):
    for k, ln in enumerate(lines):
        ax.text(x + (indent if k else 0.0), ytop - PADY - H_TXT - k * PITCH, ln, va="baseline", ha="left", color=color,
                fontweight="bold" if bold else "normal", _mm=H_TXT, zorder=5)


def _draw_table(s, x, ytop, m, idx, cont=False):
    ax = s.ax
    tw = sum(m["widths"])
    y = ytop
    if m["tl"]:
        tl = list(m["tl"])
        if cont:
            tl[-1] += "  (CONT.)"
        ax.add_patch(Rectangle((x, y - m["th"]), tw, m["th"], fc="#222", ec="k", lw=0.3, zorder=3))
        _lines(ax, x + PADX, y, tl, bold=True, color="white")
        y -= m["th"]
    y0 = y
    for i in idx:
        h = m["hts"][i]
        ax.add_patch(Rectangle((x, y - h), tw, h, fc="#e6e6e6" if m["bold"][i] else "white", ec="k", lw=0.2, zorder=3))
        xx = x
        for cw, cl in zip(m["widths"], m["cells"][i]):
            ax.plot([xx, xx], [y - h, y], color="k", lw=0.2, zorder=4)
            _lines(ax, xx + PADX, y, cl, bold=m["bold"][i])
            xx += cw
        y -= h
    ax.add_patch(Rectangle((x, y), tw, y0 - y, fill=False, ec="k", lw=0.45, zorder=4))
    return y


def _paras(lines):
    out = []
    for t in lines:
        for sub in str(t).split("\n"):
            if out and sub.startswith("   ") and sub.strip() and not re.match(r"^\s*(\d+[\.\)]|[-•])\s", sub):
                out[-1] = out[-1].rstrip() + " " + sub.strip()
            else:
                out.append(sub.rstrip())
    return out


def _notes_measure(b, width):
    rows = []
    for pi, p in enumerate(_paras(b["lines"])):
        mt = re.match(r"^(\s*(?:\d+[\.\)]|[-•])\s+)", p)
        ind = text_w(mt.group(1)) if mt else 0.0
        ls = wrap(p.strip(), width, H_TXT, False, ind) if p.strip() else [""]
        rows += [(ln, ind if k else 0.0, pi, k) for k, ln in enumerate(ls)]
    tl = wrap(b["title"], width, H_TXT, True) if b["title"] else []
    return dict(rows=rows, tl=tl, paras=_paras(b["lines"]))


def _place(s, b, x, ytop, width, ybot, cont=False, min_rows=2):
    """Place as much of block b as fits in the column (x, ytop, width, ybot). Returns (y_after, remainder | None)."""
    if b["kind"] == "table":
        m = _tbl_measure(b, width)
        if m is None or (not cont and m["nat"] > width * 1.3):
            return ytop, b
        n = len(b["rows"])
        hdr = 1 if b["header"] else 0
        avail = ytop - ybot - m["th"] - (m["hts"][0] if hdr else 0.0)
        k, used = 0, 0.0
        for i in range(hdr, n):
            if used + m["hts"][i] > avail:
                break
            used += m["hts"][i]
            k += 1
        if k < min(min_rows, n - hdr):
            return ytop, b
        idx = ([0] if hdr else []) + list(range(hdr, hdr + k))
        y = _draw_table(s, x, ytop, m, idx, cont=b.get("cont", False))
        if hdr + k >= n:
            return y - 4.0, None
        rest = dict(b, rows=(b["rows"][:1] if hdr else []) + b["rows"][hdr + k:], cont=True)
        return y - 4.0, rest
    m = _notes_measure(b, width)
    ax = s.ax
    th = len(m["tl"]) * PITCH if m["tl"] else 0.0
    avail = ytop - ybot - th - (1.3 * H_TXT - PITCH)
    k = int(max(0.0, avail) // PITCH)
    k = min(k, len(m["rows"]))
    if k < min(3, len(m["rows"])):
        return ytop, b
    y = ytop
    if m["tl"]:
        tl = list(m["tl"])
        if b.get("cont"):
            tl[-1] += "  (CONT.)"
        for j, ln in enumerate(tl):
            ax.text(x, y - H_TXT - j * PITCH, ln, va="baseline", fontweight="bold", _mm=H_TXT, zorder=5)
        y -= th
    for j, (ln, ind, _pi, _k) in enumerate(m["rows"][:k]):
        ax.text(x + ind, y - H_TXT - j * PITCH, ln, va="baseline", _mm=H_TXT, zorder=5)
    y -= k * PITCH + 1.3 * H_TXT - PITCH
    if k >= len(m["rows"]):
        return y - 4.0, None
    ln0, _i, pi, kk = m["rows"][k]
    if kk == 0:
        rest_lines = m["paras"][pi:]
    else:                                         # split paragraph: the rest of it continues as a hanging line
        tail = [r[0] for r in m["rows"][k:] if r[2] == pi]
        rest_lines = ["   " + " ".join(tail)] + m["paras"][pi + 1:]
    return y - 4.0, dict(b, lines=rest_lines, cont=True)


def _place_any(s, b, x, ytop, width, ybot, cont=False):
    return _place(s, b, x, ytop, width, ybot, cont)


def _layout(s):
    """Flow the queued blocks of sheet s: each x-chain fills the space below its anchor (to the next chain on the right);
    returns the blocks that did not fit (for continuation sheets)."""
    chains = []
    for b in s.blocks:
        for c in chains:
            if abs(c["x"] - b["x"]) < 1.0:
                c["blocks"].append(b)
                break
        else:
            chains.append(dict(x=b["x"], y=b["y"], blocks=[b]))
    xs = sorted(c["x"] for c in chains)
    over = []
    for c in chains:
        right = min([v for v in xs if v > c["x"] + 1.0], default=W - MARGIN - 2.0 + 6.0) - 6.0
        y = c["y"]
        for b in c["blocks"]:
            y2, rest = _place_any(s, b, c["x"], y, right - c["x"], FLOW_BOTTOM)
            if rest is not None:
                over.append(rest)
            y = y2
    s.blocks = []
    return over


def _cont_sheets(s, over):
    out = []
    m = s.meta
    while over:
        cs = Sheet(m["number"], m["title"], m["part_no"], m["material"], m["finish"], "-", tol=m["tol"], tool=m["tool"])
        cs.vtitle(110, H - MARGIN - 3, "TABLES AND NOTES (CONTINUED)", 300)
        cur = [CONT_TOP, CONT_TOP]
        col = 0
        left = []
        progressed = False
        for b in over:
            if left:
                left.append(b)
                continue
            mt = _tbl_measure(b, COLW) if b["kind"] == "table" else None
            wide = b["kind"] == "table" and (mt is None or mt["nat"] > COLW)
            if wide:
                y0 = min(cur) if col == 1 or cur[1] < CONT_TOP else cur[0]
                y2, rest = _place_any(cs, b, CONT_X[0], y0, 2 * COLW + 10, FLOW_BOTTOM, cont=True)
                if y2 != y0:
                    progressed = True
                    cur = [y2, y2]
                    col = 0
                if rest is not None:
                    left.append(rest)
                continue
            while True:
                y2, rest = _place_any(cs, b, CONT_X[col], cur[col], COLW, FLOW_BOTTOM, cont=True)
                if y2 != cur[col]:
                    progressed = True
                cur[col] = y2
                if rest is None:
                    break
                b = rest
                if col == 0:
                    col = 1
                    cur[1] = min(cur[1], CONT_TOP) if cur[1] < CONT_TOP else CONT_TOP
                    continue
                left.append(rest)
                break
        out.append(cs)
        if not progressed:
            raise RuntimeError("block too large for a continuation sheet in " + m["number"])
        over = left
    return out


def finish(number, title, slug, sheets, lines, dpi=150):
    """Lay out queued tables / notes (continuation sheets as needed), number the sheets, write
    drawings/<number>_<slug>.pdf (all pages) and one PNG per page; register the sheet for the index."""
    if not isinstance(sheets, (list, tuple)):
        sheets = [sheets]
    pages = []
    for s in sheets:
        over = _layout(s)
        pages.append(s)
        pages += _cont_sheets(s, over)
    for i, s in enumerate(pages, 1):
        s.set_sheet("%d OF %d" % (i, len(pages)))
    sheets = pages
    base = os.path.join(C.DRAW, "%s_%s" % (number, slug))
    doc = fitz.open()
    pngs = []
    for i, s in enumerate(sheets, 1):
        tmp = base + "._p%d.pdf" % i
        s.fig.savefig(tmp)
        png = base + "_p%d.png" % i
        s.fig.savefig(png, dpi=dpi)
        pngs.append(png)
        plt.close(s.fig)
        with fitz.open(tmp) as d:
            doc.insert_pdf(d)
        os.remove(tmp)
    BR.pdf_metadata(doc, number + ' ' + title)
    doc.save(base + ".pdf", deflate=True, garbage=3)
    doc.close()
    C.register(number, title, base + ".pdf", len(sheets), lines, pngs)
    print("drew", number, "-", title, "(%d page%s)" % (len(sheets), "" if len(sheets) == 1 else "s"))
    return base + ".pdf"


def corners(bb):
    mn, mx = bb.min, bb.max
    return [(x, y, z) for x in (mn.X, mx.X) for y in (mn.Y, mx.Y) for z in (mn.Z, mx.Z)]


def hole_table_rows(holes, datum, thk, qty_each=1, thru="THRU"):
    """Rows for a plate hole table from the CAD's hole list ({id, x, y, d, what}); X, Y measured from `datum`."""
    rows = [["ID", "X mm [in]", "Y mm [in]", "Ø mm [in]", "DEPTH", "QTY", "WHAT GOES IN IT"]]
    for h in holes:
        rows.append([h["id"], fmt(h["x"] - datum[0], 1), fmt(h["y"] - datum[1], 1), "Ø" + fmt(h["d"], 1), thru, str(qty_each), h["what"]])
    return rows


def item_rows(lines, extra=None, qty=None):
    """Item list rows keyed to parts_meta BOM lines: [line, description, qty, material / part, BUY-BUILD, drawing]."""
    rows = [["ITEM", "DESCRIPTION", "QTY", "MATERIAL / PART", "B/B", "DRAWING"]]
    for ln in lines:
        m = C.meta_cad(ln)
        q = (qty or {}).get(ln, m["qty"])
        rows.append([ln, m["name"], str(q), m["material"], m["kind"].upper(), m["drawing"] or "bought"])
    for r in (extra or []):
        rows.append(r)
    return rows
