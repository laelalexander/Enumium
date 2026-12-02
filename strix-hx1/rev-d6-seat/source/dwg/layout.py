"""Multi-view part layout on a sheet: views placed on a grid at one standard scale, overall dimensions in mm [in],
hole tags keyed to the hole table."""
import numpy as np

import kit
from drawlib import BLUE, _basis, fmt

VIEW_TITLE = {"stbd": "SIDE VIEW (FROM STARBOARD, NOSE RIGHT)", "port": "SIDE VIEW (FROM PORT)", "plan": "PLAN VIEW (FROM ABOVE)",
              "front": "FRONT VIEW (LOOKING AFT)", "rear": "REAR VIEW (LOOKING FORWARD)", "iso": "ISOMETRIC (REFERENCE)",
              "iso_r": "ISOMETRIC FROM AFT (REFERENCE)", "below": "VIEW FROM BELOW", "inb": "INBOARD FACE VIEW"}
VDIR = dict(kit.VIEWS)
VDIR["below"] = ((0, 0, -1), (0, -1, 0))
VDIR["inb"] = ((0, -1, 0), (0, 0, 1))


def extent(lo, hi, name):
    d, up = VDIR[name]
    u, v, _ = _basis(d, up)
    cs = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    pu, pv = cs @ u, cs @ v
    return pu.max() - pu.min(), pv.max() - pv.min()


def place(s, pids, region, grid, scale=None, poly=False, hidden=True, dims=True, tags=True, gap=(14, 16), lw=0.3,
          holes=None, titles=True, extra_title=None, dim_views=None):
    """Draw the parts `pids` (list, drawn together in their vehicle positions) on a grid of views inside
    region (x0, y0, x1, y1) of the sheet. Returns (views dict, scale n, holes list)."""
    if isinstance(pids, str):
        pids = [pids]
    los, his = zip(*[kit.bbox(p) for p in pids])
    lo, hi = np.min(los, axis=0), np.max(his, axis=0)
    ctr = (lo + hi) / 2
    if titles:                              # room for the view titles under the bottom row
        region = (region[0], region[1] + 9.0, region[2], region[3])
    nr, nc = len(grid), max(len(r) for r in grid)
    colw = [0.0] * nc
    rowh = [0.0] * nr
    for i, row in enumerate(grid):
        for j, nm in enumerate(row):
            if nm:
                w, h = extent(lo, hi, nm)
                colw[j] = max(colw[j], w)
                rowh[i] = max(rowh[i], h)
    W = region[2] - region[0] - gap[0] * (nc + 0.5)
    H = region[3] - region[1] - gap[1] * (nr + 0.3)
    if scale is None:
        scale = kit.fit_scale([(sum(colw), sum(rowh))], [(W, H)])
    k = 1.0 / scale
    # distribute the slack evenly
    sx = (region[2] - region[0] - sum(colw) * k) / (nc + 0.0)
    sy = (region[3] - region[1] - sum(rowh) * k) / (nr + 0.0)
    views = {}
    solids = [kit.solid(p) for p in pids]
    if holes is None:
        holes = [h for p in pids for h in kit.holes(p)] if tags else []
    for i, row in enumerate(grid):
        cy = region[3] - sy * (i + 0.5) - sum(rowh[:i]) * k - rowh[i] * k / 2 + 3
        for j, nm in enumerate(row):
            if not nm:
                continue
            cx = region[0] + sx * (j + 0.5) + sum(colw[:j]) * k + colw[j] * k / 2
            d, up = VDIR[nm]
            hid = hidden and not nm.startswith("iso")
            vw = s.view(solids if len(solids) > 1 else solids[0], d, up, (cx, cy), k, hidden=hid, origin3=tuple(ctr),
                        title=(VIEW_TITLE.get(nm, nm.upper()) + ("" if j or i else ("  " + extra_title if extra_title else ""))) if titles else None,
                        lw=lw, poly=poly, title_dy=(17 if (dims and not nm.startswith("iso")) else 5), cache="%s:%s" % ("+".join(pids), nm))
            views[nm] = vw
            if dims and (dim_views is None or nm in dim_views) and not nm.startswith("iso"):
                _overall(vw, lo, hi, nm)
            if tags and not nm.startswith("iso"):
                w = np.array(d, float) / np.linalg.norm(d)
                for h in holes:
                    if abs(np.dot(h["axis"], w)) > 0.95 and "id" in h:
                        vw.tag(h["p"], h["id"], color=BLUE)
    return views, scale, holes


def _overall(vw, lo, hi, nm):
    """Overall extents of the view: horizontal below, vertical left."""
    cs = [np.array([x, y, z]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    P = np.array([vw.p(c) for c in cs])
    i0, i1 = int(np.argmin(P[:, 0])), int(np.argmax(P[:, 0]))
    j0, j1 = int(np.argmin(P[:, 1])), int(np.argmax(P[:, 1]))
    ymin = P[:, 1].min()
    xmin = P[:, 0].min()
    a, b = P[i0].copy(), P[i1].copy()
    a[1] = b[1] = ymin
    vw.s.dim(a, b, -7, fmt(abs(P[i1, 0] - P[i0, 0]) / vw.k, 1))
    a, b = P[j0].copy(), P[j1].copy()
    a[0] = b[0] = xmin
    vw.s.dim(a, b, -7, fmt(abs(P[j1, 1] - P[j0, 1]) / vw.k, 1), horizontal=False)


def station_note(lo):
    return "PART DATUM = MIN CORNER OF THE PART AT STA %s, BL %s, WL %s (VEHICLE AXES, mm [in])" % (
        fmt(lo[0], 1), fmt(lo[1], 1), fmt(lo[2], 1))


def place_each(s, pids, region, views=("stbd", "front"), holes_by_pid=None, lw=0.3, poly=True):
    """One column per part (at most 3 per sheet): the listed views stacked, each part at its own standard scale,
    a two-line heading (part number + name) and the scale line above the column."""
    holes_by_pid = holes_by_pid or {}
    n = len(pids)
    cw = (region[2] - region[0]) / n
    out = {}
    for i, pid in enumerate(pids):
        x0 = region[0] + i * cw
        pv = views.get(pid, next(iter(views.values()))) if isinstance(views, dict) else views
        sub = (x0 + 4, region[1], x0 + cw - 4, region[3] - 34)        # room under the caption for overall dimensions
        v, sc, _ = place(s, pid, sub, [[vv] for vv in pv], holes=holes_by_pid.get(pid, []), poly=poly, lw=lw,
                         titles=False, gap=(16, 18))
        s.fit_text(x0 + 3, region[3] + 1, cw - 6, 10.5, "%s  %s" % (pid, kit.name(pid)), sizes=(3.5,), bold=True, ha="center")
        s.text(x0 + cw / 2, region[3] - 11, "SCALE 1:%g   (%s)" % (sc, " / ".join(VIEW_TITLE[vv].split(" (")[0] for vv in pv)),
               ha="center", va="top", _mm=2.5)
        if i:
            s.ax.plot([x0, x0], [region[1], region[3]], color="#999", lw=0.2, dashes=(4, 3))
        out[pid] = (v, sc)
    return out
