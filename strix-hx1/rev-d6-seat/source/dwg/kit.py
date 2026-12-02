"""Drawing kit for the Strix HX-1 rev D chassis set: part loading, hole-feature extraction from the B-rep,
hole callouts (dual units), item lists, and a generic multi-view part sheet."""
import json
import math
import os
from functools import lru_cache

import numpy as np
import trimesh
from build123d import GeomType, import_step
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools

import common as C
from drawlib import Sheet, fmt

META = json.load(open(os.path.join(C.OUT, "parts.json")))
_TP = os.path.join(C.OUT, "tooling.json")
if os.path.exists(_TP):
    META.update(json.load(open(_TP)))
_WD = os.path.join(C.OUT, "wings")                     # rev D.2 lifting surfaces + their tooling
if os.path.exists(os.path.join(_WD, "wings.json")):
    for _k, _v in json.load(open(os.path.join(_WD, "wings.json")))["parts"].items():
        META[_k] = dict(_v, dir=_WD)
_WT = os.path.join(_WD, "tooling", "wing-tooling.json")
if os.path.exists(_WT):
    for _k, _v in json.load(open(_WT))["tools"].items():
        META[_k] = dict(_v, dir=os.path.join(_WD, "tooling"))
_SD = os.path.join(C.OUT, "styling")                   # rev D.3 exterior styling: bodywork, duct styling, tooling
if os.path.exists(os.path.join(_SD, "bodywork.json")):
    _bj = json.load(open(os.path.join(_SD, "bodywork.json")))
    for _g in ("parts", "tools"):
        for _k, _v in _bj[_g].items():
            META[_k] = dict(_v, dir=_SD)
_ST = os.path.join(C.OUT, "seat-tooling", "seat-tooling.json")   # rev D.6 seat-installation tooling (ECO-D24)
if os.path.exists(_ST):
    for _k, _v in json.load(open(_ST)).items():
        META[_k] = dict(_v, dir=os.path.join(C.OUT, "seat-tooling"))
for _k in [k for k in list(META) if k.startswith(("ST-C57-1", "ST-C57-2", "ST-C58", "ST-C59", "ST-C60", "ST-C54B"))]:
    META[_k + "-LH"] = dict(META[_k], name=META[_k]["name"] + ", LH shown")
DRAWING_OF = {}          # part id -> drawing number (filled by the sheet modules and from the index of drawn sheets)
_GENERAL = ("HX-D-000", "HX-D-001", "HX-D-002", "HX-D-003", "HX-D-090", "HX-D-091", "HX-D-095")
for _f in sorted(os.listdir(C.INDEX_DIR)) if os.path.isdir(C.INDEX_DIR) else []:
    _d = json.load(open(os.path.join(C.INDEX_DIR, _f)))
    if _d["number"] not in _GENERAL:
        for _p in _d["parts"]:
            DRAWING_OF[_p] = _d["number"]


@lru_cache(maxsize=None)
def solid(pid):
    if pid.endswith("-LH"):                    # left-hand half of a mirrored L/R set (drawn LH, RH opposite)
        from build123d import Solid as _S
        base = solid(pid[:-3])
        bb = base.bounding_box()
        cut = _S.make_box(bb.max.X - bb.min.X + 20, max(bb.max.Y, 1.0) + 10, bb.max.Z - bb.min.Z + 20)
        cut = cut.moved(__import__("build123d").Location((bb.min.X - 10, 0.0, bb.min.Z - 10)))
        return base & cut
    return import_step(os.path.join(META[pid].get("dir", C.OUT), "step", META[pid]["step"]))


@lru_cache(maxsize=None)
def mesh(pid):
    if pid.endswith("-LH"):
        from drawlib import tess
        return tess(solid(pid), 0.3, 0.3)
    stl = os.path.join(META[pid].get("dir", C.OUT), "stl", pid + ".stl")
    if os.path.exists(stl):
        return trimesh.load(stl, force="mesh")
    from drawlib import tess
    return tess(solid(pid), 0.3, 0.3)


def name(pid):
    return META[pid]["name"]


# ------------------------------------------------------------------ hole features
CALLOUT = [  # (d_min, d_max, text, sandwich-panel text)
    (6.4, 6.8, "M6 CLEARANCE", "M6 POTTED INSERT, POT Ø16 [.630], FINISH DRILL"),
    (8.0, 8.05, "Ø8 H8 BALL-LOCK PIN 5/16 IN", None),
    (8.4, 8.7, "M8 CLEARANCE", "M8 POTTED INSERT, POT Ø20 [.787], FINISH DRILL"),
    (9.95, 10.05, "Ø10 H7 DRILL-BUSH BORE, DIN 179 BUSH Ø6.6", None),
    (10.15, 10.25, "M12x1.75-6H TAP DRILL, TAP THRU", None),
    (10.4, 10.7, "M10 CLEARANCE", "M10 POTTED INSERT, POT Ø24 [.945], FINISH DRILL"),
    (12.4, 12.7, "M12 CLEARANCE", "M12 POTTED INSERT, POT Ø28 [1.102], FINISH DRILL"),
    (12.9, 13.1, "M12 CLEARANCE (CLOSE), REAM IF PINNED", None),
    (11.95, 12.05, "Ø12 H7 DOWEL BUSH BORE", None),
    (13.9, 14.1, "HARNESS END BOLT 1/2-20 UNF + Ti BUSH", None),
    (19.95, 20.05, "Ø20 H7 DATUM BUSH, HARDENED, BONDED", None),
    (21.9, 22.1, "VACUUM PORT, BULKHEAD FITTING 1/2 BSP", None),
    (24.9, 25.1, "HANDLE HOLE, BREAK EDGES 1", None),
    (44.0, 52.0, "HOOP / BRACE TUBE SOCKET (BONDED + PINNED)", "HARNESS / FLUID PASS-THROUGH, FIRE-SEAL GROMMET"),
    (60.0, 70.0, "TANK BOSS NECK CLAMP BORE, H9", None),
    (110.0, 125.0, "HV / COOLANT PASS-THROUGH, EDGE GROMMET", "PASS-THROUGH, EDGES CLOSED WITH POTTING + GROMMET"),
    (128.0, 132.0, "KNUCKLE SPIGOT BORE Ø130 H7 [5.118 +.0016/-0]", None),
    (290.0, 310.0, "EXHAUST EXIT, HEAT SHIELD RING", "EXHAUST EXIT, Ti HEAT-SHIELD RING BONDED"),
    (430.0, 450.0, "TURBINE EXHAUST RING APERTURE", "TURBINE EXHAUST RING APERTURE, EDGE CLOSED"),
]


WING_CALLOUT = [  # lifting surfaces + their tooling (part ids WG-*, TL-W*)
    (5.4, 5.6, "M5 CLEARANCE"),
    (6.35, 6.45, "Hi-Lok HL19PB-8 (1/4 in) Ø6.40 +.05/-0 [.252 +.002/-0], MATCH DRILL"),
    (6.5, 6.7, "M6 CLEARANCE"),
    (8.3, 8.5, "M8 CLEARANCE"),
    (10.4, 10.6, "M10 CLEARANCE"),
    (12.9, 13.1, "M12 CLEARANCE"),
    (13.95, 14.1, "Ø14 H7 [.5512 +.0007/-0] PIN BORE, LINE-REAM IN TL-WJ1"),
    (19.9, 20.1, "Ø20 H7 DATUM BUSH, HARDENED, BONDED"),
    (21.9, 22.1, "Ø22 H7 BORE FOR DIN 179 LINER BUSH (VACUUM PORT ON MOULDS)"),
    (29.9, 30.1, "M20 EYE-BOLT BOSS BORE, TAP M20x2.5"),
    (49.0, 51.0, "HAND / GAS HOLE, BREAK EDGES 2"),
]
BW_CALLOUT = [  # rev D.3 bodywork, duct styling parts and their tooling (BW-*, DU-*, TL-BW*, TL-DU*, TL-KP*, TL-V40)
    (5.4, 5.6, "M5 CLEARANCE, CSK 90° Ø10.4 [.409]"),
    (6.5, 6.7, "1/4-TURN STUD HOLE Ø6.6 [.260], GROMMET, RECEPTACLE ON TUB DOUBLER"),
    (9.9, 10.1, "Ø10 H7 DOWEL [.3937 +.0006/-0]"),
    (19.9, 20.1, "Ø20 H7 DATUM BUSH, HARDENED, BONDED"),
    (159.0, 161.0, "Ø160 H7 GIMBAL COLLAR BORE [6.2992 +.0016/-0]"),
]
SEAT_CALLOUT = [  # rev D.6 seat installation (ST-C54B, ST-C57-*, ST-C58..C60) and its tooling TL-S*
    (5.95, 6.6, "Ø6 H7 CROSS-PIN BORE [.2362 +.0005/-0], LINE-REAM WITH THE POST"),
    (6.7, 6.9, "M8x1.25-6H, TAP DRILL Ø6.8, 16 DEEP + HELICOIL"),
    (7.95, 8.05, "RECARO SIDE-MOUNT INSERT M8 (SEAT, BOUGHT)"),
    (8.4, 8.6, "M8 CLEARANCE Ø8.5 [.335]"),
    (11.1, 11.3, "7/16-20 UNF HARNESS EYE-BOLT CLEARANCE Ø11.2 [.441]"),
    (11.95, 12.05, "Ø12 H7 BUSH BORE (DIN 179 DRILL BUSH Ø8.5)"),
    (12.4, 12.6, "M12 CLEARANCE"),
    (13.95, 14.05, "M16 SCREW-JACK BORE, TAP M16"),
    (18.9, 19.1, "Ø19 H7 POST BORE [.7480 +.0008/-0]"),
    (19.9, 20.1, "Ø20 H7 BUSH BORE (DIN 179 STEP BUSH Ø8.5 / POT DRILL Ø20)"),
    (24.9, 25.1, "Ø25 H7 POST SOCKET [.9843 +.0008/-0], BOND (EA 9394) + Ø6 PIN"),
    (27.9, 28.6, "CARTRIDGE BORE Ø28 [1.102] CLEARANCE ON THE POST"),
    (31.9, 32.1, "Ø32 H7 BUSH BORE [1.2598 +.0010/-0], PTFE-LINED FLANGED BUSH ID 25 F7"),
    (38.0, 38.3, "Ø38.2 H8 TUBE SOCKET [1.504], BOND + 2 x Ø5 PINS"),
]
CUR_PID = [None]


def callout(d, sandwich=False):
    pid = CUR_PID[0] or ""
    if pid.startswith(("BW-", "DU-", "TL-BW", "TL-DU", "TL-KP", "TL-V40", "WG-V40", "WG-V41")):
        for a, b, t in BW_CALLOUT:
            if a <= d <= b:
                return t
    if pid.startswith(("ST-C54B", "ST-C57", "ST-C58", "ST-C59", "ST-C60", "TL-S", "ST-C53R")):
        for a, b, t in SEAT_CALLOUT:
            if a <= d <= b:
                return t
    if pid.startswith("WG-") or pid.startswith("TL-W"):
        for a, b, t in WING_CALLOUT:
            if a <= d <= b:
                return t
    for a, b, t, ts in CALLOUT:
        if a <= d <= b:
            return (ts if (sandwich and ts) else t)
    return "THRU"


def holes(pid, max_d=460.0):
    """Full-circle cylindrical holes of a part: list of dict(d, axis, p (point on axis at mid depth), depth)."""
    s = solid(pid)
    groups = {}
    for f in s.faces():
        if f.geom_type != GeomType.CYLINDER:
            continue
        ad = BRepAdaptor_Surface(f.wrapped)
        cyl = ad.Cylinder()
        r = cyl.Radius()
        if 2 * r > max_d:
            continue
        ax = cyl.Axis()
        dvec = np.array([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        k = int(np.argmax(np.abs(dvec)))
        if dvec[k] < 0:
            dvec = -dvec
        loc = np.array([ax.Location().X(), ax.Location().Y(), ax.Location().Z()])
        c = f.center()
        pc = np.array([c.X, c.Y, c.Z])
        n = f.normal_at(f.center())
        foot = loc + dvec * np.dot(pc - loc, dvec)
        if np.dot(foot - pc, np.array([n.X, n.Y, n.Z])) <= 0:       # convex (boss / tube outside), not a hole
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f.wrapped)
        p0 = loc - dvec * np.dot(loc, dvec)
        key = (k, round(2 * r, 2), tuple(np.round(p0, 1)))
        ts = [float(np.dot(np.array([vx.X, vx.Y, vx.Z]), dvec)) for vx in f.vertices()] + [float(np.dot(pc, dvec))]
        groups.setdefault(key, []).append((min(ts), max(ts), abs(u1 - u0), 2 * r, dvec, p0))
    out = []
    for key, segs in groups.items():
        segs.sort()
        clusters = []
        for seg in segs:                      # merge faces whose axial extents overlap (same hole); split collinear holes
            if clusters and seg[0] <= clusters[-1][1] + 0.5:
                c = clusters[-1]
                clusters[-1] = [c[0], max(c[1], seg[1]), c[2] + seg[2]]
            else:
                clusters.append([seg[0], seg[1], seg[2]])
        d, dvec, p0 = segs[0][3], segs[0][4], segs[0][5]
        for t0, t1, span in clusters:
            if span < 2 * math.pi * 0.98:
                continue                      # fillet / partial cylinder
            out.append(dict(d=d, axis=dvec, p=p0 + dvec * (t0 + t1) / 2, depth=t1 - t0))
    out.sort(key=lambda h: (-h["d"], tuple(np.round(h["p"], 0))))
    return out


def hole_table(pid, holes_, datum, axes=(0, 1, 2), sandwich=False, thk=None, max_rows=30):
    """Rows: ID, SIZE mm [in], CALLOUT, DEPTH, X, Y, Z from the datum. Holes with the same size share a letter."""
    CUR_PID[0] = pid
    letters = {}
    rows = [["ID", "SIZE  mm [in]", "CALLOUT", "DEPTH", "X  mm [in]", "Y  mm [in]", "Z  mm [in]"]]
    for h in holes_:
        key = round(h["d"], 2)
        if key not in letters:
            letters[key] = "ABCDEFGHJKLMNPQRSTUVWXYZ"[len(letters)]
        lid = letters[key]
        n = sum(1 for r in rows[1:] if r[0].startswith(lid))
        h["id"] = "%s%d" % (lid, n + 1)
        dep = "THRU" if (thk is None or h["depth"] >= thk - 0.5) else fmt(h["depth"], 1)
        p = h["p"] - np.array(datum)
        rows.append([h["id"], "Ø" + fmt(h["d"], 2 if h["d"] < 20 else 1), callout(h["d"], sandwich), dep] +
                    [fmt(p[a], 1) for a in axes])
    if len(rows) - 1 > max_rows:
        extra = len(rows) - 1 - max_rows
        rows = rows[:max_rows + 1] + [["...", "+%d MORE" % extra, "SEE DXF / STEP", "", "", "", ""]]
    return rows


def hole_summary(holes_, sandwich=False):
    from collections import Counter
    c = Counter(round(h["d"], 2) for h in holes_)
    return ["%d x Ø%s %s" % (n, fmt(d, 2 if d < 20 else 1), callout(d, sandwich)) for d, n in sorted(c.items())]


def item_rows(pids, extra=None):
    rows = [["ITEM", "PART No.", "DESCRIPTION", "QTY", "MATERIAL", "MASS kg [lb]", "DWG"]]
    for i, pid in enumerate(pids, 1):
        m = META[pid]
        rows.append([str(i), pid, m["name"], str(m.get("qty", 1)), m["material"],
                     "%.2f [%.2f]" % (m["mass_kg"], m["mass_kg"] * 2.2046), DRAWING_OF.get(pid, "-")])
    for r in extra or []:
        rows.append(r)
    return rows


def bbox(pid):
    bb = solid(pid).bounding_box()
    return np.array([bb.min.X, bb.min.Y, bb.min.Z]), np.array([bb.max.X, bb.max.Y, bb.max.Z])


def fit_scale(sizes_mm, box_mm, choices=(1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12.5, 15, 20, 25, 30, 40, 50)):
    """Largest standard reduction 1:n so that every (w, h) fits its (W, H) box."""
    for n in choices:
        if all(w / n <= W and h / n <= H for (w, h), (W, H) in zip(sizes_mm, box_mm)):
            return n
    return choices[-1]


VIEWS = {  # name: (direction (towards viewer), up)
    "side": ((0, -1, 0), (0, 0, 1)),        # from the left (port) side, nose to the right? -> x to the left; see below
    "port": ((0, 1, 0), (0, 0, 1)),         # viewer on +y looking at -y: x runs to the left
    "stbd": ((0, -1, 0), (0, 0, 1)),        # viewer on -y: x runs to the right (nose right)
    "top": ((0, 0, 1), (1, 0, 0)),
    "plan": ((0, 0, 1), (0, 1, 0)),         # plan, x to the right, y up
    "front": ((1, 0, 0), (0, 0, 1)),        # from the nose looking aft
    "rear": ((-1, 0, 0), (0, 0, 1)),
    "iso": ((1, -1, 0.8), (0, 0, 1)),
    "iso_r": ((-1, -1, 0.8), (0, 0, 1)),
}


def sandwich(pid):
    m = META[pid]["material"].lower()
    return ("sandwich" in m or "al hc" in m or "honeycomb 2" in m) and "plank" not in META[pid]["name"].lower()
