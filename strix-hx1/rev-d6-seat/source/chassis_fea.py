"""Strix HX-1 rev D chassis - shell finite-element model and load cases (CalculiX, linear static).

Model: mid-plane shells (6-node triangles, S6) on the outer mould line from BH1 to the tail with the cockpit opening cut,
all bulkheads/webs/frame (with their apertures) and both carry-through box caps. Sandwich panels are equivalent
isotropic shells that match the membrane (E*t) and bending (D) stiffness of the real sandwich; skin strains are
recovered from the top/bottom equivalent-shell strains: eps_skin = eps_m +- kappa * d/2.
Transverse shear flexibility of the core is not modelled (stiffer than real; core shear checked by hand).
Loads: inertia relief for flight / landing / crash (balanced by rigid-body accelerations of the real mass
distribution), fixed supports for the FIA-style static tests. Units: mm, N, MPa.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hx1_params as B            # noqa: E402
import chassis_params as C        # noqa: E402

B.BODY_STATIONS = C.BODY_STATIONS
import hx1_model as M             # noqa: E402
import chassis_calcs as CC        # noqa: E402
import revd_body as RB            # noqa: E402
ZB = C.zb

OUT = os.path.join(os.environ.get("HX_OUT", os.path.join(HERE, "out")), "fea")
G = C.G
E_F = C.MAT["CFRP_QI"]["E"]
X = C.X_BH


# ------------------------------------------------------------------ equivalent sections
def eq_section(t1, core, t2, E=E_F):
    if core <= 0:
        t = t1 + t2
        return dict(t=t, E=E, d=t, solid=True, mass=(t * 1.55e-9 * 1.1))
    d = core + (t1 + t2) / 2
    A = E * (t1 + t2)
    D = E * t1 * t2 * d ** 2 / (t1 + t2)
    t_eq = math.sqrt(12 * D / A)
    return dict(t=t_eq, E=A / t_eq, d=d, solid=False, mass=((t1 + t2) * 1.55e-9 + core * 0.05e-9) * 1.2)   # t/mm2


CELLZ = ("cell", "nose", "nosekeel", "sill", "seatfloor", "zylon", "frontcorner")
REARZ = ("rear", "boomroot", "rearjoint", "bracefoot", "wingpad")
SECT = {
    "cell": eq_section(*C.LAMINATE["cell_side"]),
    "rear": eq_section(*C.LAMINATE["rear_side"]),
    "hard": eq_section(*C.LAMINATE["hardpoint"]),
    "nose": eq_section(*C.LAMINATE["cell_nose"]),
    "nosekeel": eq_section(*C.LAMINATE["cell_nose_keel"]),
    "sill": eq_section(*C.LAMINATE["cell_sill"]),
    "seatfloor": eq_section(*C.LAMINATE["cell_seat_floor"]),
    "zylon": eq_section(*C.LAMINATE["cell_side_zylon"]),
    "cap": eq_section(8.0, 0.0, 0.0),
    "frontcorner": eq_section(*C.LAMINATE["cell_front_corner"]),
    "boomroot": eq_section(*C.LAMINATE["rear_boom_root"]),
    "rearjoint": eq_section(*C.LAMINATE["rear_joint"]),
    "bracefoot": eq_section(*C.LAMINATE["rear_brace_foot"]),
}
for k in ("BH1", "BH2F", "BH2R", "BH3", "FR1", "FRW", "BH4", "BH5F", "BH5R", "BH6"):
    SECT[k] = eq_section(*C.LAMINATE[k])
SECT["wingpad"] = eq_section(*C.LAMINATE["rear_wing_pad"])


# ------------------------------------------------------------------ geometry + mesh (gmsh / OpenCASCADE)
def build_mesh(h=42.0):
    import gmsh
    from build123d import export_step
    os.makedirs(OUT, exist_ok=True)
    RB.FE_MODE = True
    RB._c.clear()
    oml = RB.struct_oml(0.0)
    stp = os.path.join(OUT, "oml.step")
    export_step(oml, stp)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    occ = gmsh.model.occ
    vol = occ.importShapes(stp)
    occ.synchronize()
    oml_surfs = [t for d, t in gmsh.model.getBoundary(vol, oriented=False)]
    occ.remove(vol, recursive=False)
    occ.synchronize()

    def yz_rect(x, y0, y1, z0, z1):
        p = [occ.addPoint(x, y0, z0), occ.addPoint(x, y1, z0), occ.addPoint(x, y1, z1), occ.addPoint(x, y0, z1)]
        ls = [occ.addLine(p[i], p[(i + 1) % 4]) for i in range(4)]
        return occ.addPlaneSurface([occ.addCurveLoop(ls)])

    def xy_rect(z, x0, x1, y0, y1):
        p = [occ.addPoint(x0, y0, z), occ.addPoint(x1, y0, z), occ.addPoint(x1, y1, z), occ.addPoint(x0, y1, z)]
        ls = [occ.addLine(p[i], p[(i + 1) % 4]) for i in range(4)]
        return occ.addPlaneSurface([occ.addCurveLoop(ls)])

    def yz_disk(x, yc, zc, r):
        d = occ.addDisk(0, 0, 0, r, r)
        occ.rotate([(2, d)], 0, 0, 0, 0, 1, 0, math.pi / 2)
        occ.translate([(2, d)], x, yc, zc)
        return d

    def yz_rrect(x, yc, zc, w, hh, r):
        r = min(r, 0.45 * min(w, hh))
        d = occ.addRectangle(-w / 2, -hh / 2, 0, w, hh, roundedRadius=r)
        # rectangle is in XY: map (x->z?, y->y): rotate about Y by 90 deg so local X -> -Z
        occ.rotate([(2, d)], 0, 0, 0, 0, 1, 0, math.pi / 2)
        occ.translate([(2, d)], x, yc, zc)
        return d

    bh_surf = {}
    for nm in ("BH1", "BH2F", "BH2R", "BH3", "FRW", "FR1", "BH4", "BH5F", "BH5R", "BH6"):
        x = X.get(nm, C.X_FRW if nm == "FRW" else C.X_FR1)
        if nm == "FRW":
            x = -312.8          # FE only: snapped 1.2 mm onto the OML face seam at STA -312.8 (avoids sliver shells)
        s = yz_rect(x, -700, 700, 0, 1500)
        cut = None
        if nm in ("BH2F", "BH2R"):
            zf = ZB(x) + C.WALL_CELL
            cut = yz_rrect(x, 0, (zf + 40 + C.CTB_LOWER_CAP_Z - 20) / 2, C.CTB_LOWER_CAP_Z - 20 - zf - 40, 300, 60)
        elif nm == "BH6":
            cut = yz_disk(x, 0, 975.0, 45)
        elif nm == "FR1":
            cut = yz_rrect(x, 0, 600, 760, 560, 80)
        elif nm == "FRW":
            cut = yz_rrect(x, 0, 1060, 1080, 460, 80)
        if cut is not None:
            r, _ = occ.cut([(2, s)], [(2, cut)])
            s = r[0][1]
        bh_surf[nm] = s
    caps = {"capF": xy_rect(C.CTB_LOWER_CAP_Z, X["BH2R"], X["BH2F"], -700, 700),
            "capR": xy_rect(C.CTB_REAR_CAP_Z, X["BH5R"], X["BH5F"], -700, 700)}
    # cockpit opening side walls (stadium extruded up from z 700)
    x0, x1 = C.COCKPIT_X
    hw = C.COCKPIT_HW
    rr = occ.addRectangle(x0, -hw, 760.0, x1 - x0, 2 * hw, roundedRadius=150)
    occ.synchronize()
    cl = [t for d, t in gmsh.model.getBoundary([(2, rr)], oriented=False)]
    ex = occ.extrude([(1, c) for c in cl], 0, 0, 800)
    walls = [t for d, t in ex if d == 2]
    occ.remove([(2, rr)], recursive=False)
    occ.synchronize()
    objs = [(2, t) for t in oml_surfs]
    tools = [(2, t) for t in list(bh_surf.values()) + list(caps.values()) + walls]
    out, omap = occ.fragment(objs, tools)
    occ.synchronize()
    fam = {}
    n_obj = len(objs)
    names = list(bh_surf.keys()) + list(caps.keys()) + ["wall"] * len(walls)
    for i, pieces in enumerate(omap):
        for d, t in pieces:
            if d != 2:
                continue
            fam.setdefault(t, set()).add("oml" if i < n_obj else names[i - n_obj])
    keep = {}
    from build123d import Vector
    for t, fs in fam.items():
        cx, cy, cz = occ.getCenterOfMass(2, t)
        f = "oml" if "oml" in fs else sorted(fs)[0]
        if f == "wall":
            continue
        if f == "oml":
            if cx > X["BH1"] + 1 or cx < X["BH6"] - 5:
                continue
            if x0 - 1 < cx < x1 + 1 and abs(cy) < hw - 1 and cz > 760.0:
                # inside the stadium? (rounded corners: treat as rectangle minus corners)
                inside = True
                for xc in (x0 + 150, x1 - 150):
                    if (cx < x0 + 150 or cx > x1 - 150) and math.hypot(cx - min(max(cx, x0 + 150), x1 - 150), max(abs(cy) - (hw - 150), 0)) > 150:
                        inside = False
                if inside:
                    continue
            keep[t] = "oml"
        else:
            if not oml.is_inside(Vector(cx, cy, cz)):
                continue
            bb = occ.getBoundingBox(2, t)       # the outer ring of a cutting plane can have its centroid inside the OML
            if bb[1] < -695 or bb[4] > 695 or bb[2] < 1 or bb[5] > 1495:
                continue
            keep[t] = f
    rem = [(2, t) for t in fam if t not in keep]
    occ.remove(rem, recursive=True)
    occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h * 0.35)
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 1)
    gmsh.option.setNumber("Mesh.Algorithm", 6)
    gmsh.model.mesh.generate(2)
    nt, nc, _ = gmsh.model.mesh.getNodes()
    coords = nc.reshape(-1, 3)
    idx = {int(t): i for i, t in enumerate(nt)}
    elems = []
    efam = []
    for t, f in keep.items():
        types, etags, enodes = gmsh.model.mesh.getElements(2, t)
        for ty, et, en in zip(types, etags, enodes):
            if ty != 9:
                continue
            en = en.reshape(-1, 6)
            for row in en:
                elems.append([idx[int(n)] for n in row])
                efam.append(f)
    gmsh.finalize()
    elems = np.array(elems)
    used = np.unique(elems)
    remap = -np.ones(len(coords), int)
    remap[used] = np.arange(len(used))
    coords = coords[used]
    elems = remap[elems]
    return coords, elems, efam


def assign(coords, elems, efam):
    """Section per element from its family and position."""
    sec = []
    cen = coords[elems[:, :3]].mean(axis=1)
    for (x, y, z), f in zip(cen, efam):
        if f == "oml":
            hard = ((X["BH2R"] - 20 <= x <= X["BH2F"] + 20 and abs(y) > RB.tub_hw(x) - 90 and 600 < z < 900) or
                    (X["BH5R"] - 20 <= x <= X["BH5F"] + 20 and abs(y) > RB.tub_hw(x) - 70 and z > 850))
            if hard:
                sec.append("hard")
            elif x >= X["BH3"]:
                if x > X["BH2F"] - 20:
                    sec.append("nosekeel" if z < ZB(x) + 110 else "nose")
                elif z > 620 and x < C.COCKPIT_X[1] + 20:
                    sec.append("sill")
                elif z > 520 and 1300 <= x:
                    sec.append("frontcorner")
                elif z < ZB(x) + 90 and 250 <= x <= 1000:
                    sec.append("seatfloor")
                elif C.ZYLON_X[0] <= x <= C.ZYLON_X[1] and abs(y) > 200 and 220 <= z <= 620:
                    sec.append("zylon")
                else:
                    sec.append("cell")
            else:
                bf = min(math.dist((x, abs(y), z), (C.BRACE_FOOT[0], C.BRACE_FOOT[1], C.BRACE_FOOT[2])), 1e9)
                wp = any(abs(x - xs) < 110 and 470 < z < 870 and abs(y) > RB.tub_hw(x) - 60 for xs in (C.X_FRW, C.X_FR1))
                if wp:
                    sec.append("wingpad")
                elif bf < 250:
                    sec.append("bracefoot")
                elif -1600 <= x <= -1250:
                    sec.append("boomroot")
                elif x >= -300:
                    sec.append("rearjoint")
                else:
                    sec.append("rear")
        elif f in ("capF", "capR"):
            sec.append("cap")
        else:
            sec.append(f)
    return sec, cen


# ------------------------------------------------------------------ loads helpers
class Model:
    def __init__(self, coords, elems, sec, cen):
        self.X, self.E, self.sec, self.cen = coords, elems, sec, cen
        n = len(coords)
        self.nmass = np.zeros(n)
        # structural mass lumped to nodes (area x areal density, corner nodes)
        for e, s in zip(elems, sec):
            p = coords[e[:3]]
            a = 0.5 * np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0]))
            m = a * SECT[s]["mass"]
            self.nmass[e[:3]] += m / 3
        self.m_struct = self.nmass.sum()

    def region(self, lo, hi, fam=None):
        lo, hi = np.array(lo, float), np.array(hi, float)
        ok = np.all((self.X >= lo) & (self.X <= hi), axis=1)
        if fam is not None:
            nodes_f = set(np.unique(self.E[[i for i, s in enumerate(self.sec) if s in fam]]).tolist())
            ok &= np.array([i in nodes_f for i in range(len(self.X))])
        r = np.where(ok)[0]
        if len(r) == 0:
            raise ValueError("empty region %s %s" % (lo, hi))
        return r

    @staticmethod
    def distribute(Xn, nodes, P, F, Mo=(0, 0, 0)):
        """RBE3-like: force F at point P (+ moment Mo) spread to nodes so that sum f = F, sum r x f = (P-c) x F + Mo."""
        pts = Xn[nodes]
        c = pts.mean(axis=0)
        r = pts - c
        Mt = np.cross(np.array(P, float) - c, np.array(F, float)) + np.array(Mo, float)
        J = np.zeros((3, 3))
        for ri in r:
            J += np.dot(ri, ri) * np.eye(3) - np.outer(ri, ri)
        w = np.linalg.solve(J + 1e-9 * np.eye(3), Mt)
        f = np.tile(np.array(F, float) / len(nodes), (len(nodes), 1)) + np.cross(w, r)
        return f


def mass_items(md):
    """Lumped masses (t) at points with their attachment regions."""
    zf = lambda x: CC_floor(x)
    items = []
    reg = md.region
    m = C.MASSES
    def add(name, kg, p, nodes):
        items.append(dict(name=name, m=kg / 1000.0, p=np.array(p, float), nodes=nodes))
    if getattr(C, "REV_D6", False):   # ECO-D24: RECARO on the stroking cradle: 4 post bases on the floor, 4 wall brackets, BH3 shoulder anchors
        mp, ms_ = m["pilot"], m["seat_harness_inceptors"]
        cg = (np.array(mp[1]) * mp[0] + np.array(ms_[1]) * ms_[0]) / (mp[0] + ms_[0])
        add("pilot+seat", mp[0] + ms_[0], tuple(cg), np.concatenate([seat_base_nodes(md), seat_wall_nodes(md),
                                                                     reg((X["BH3"] - 20, -150, 700), (X["BH3"] + 20, 150, 880))]))
    else:
        add("pilot+seat", m["pilot"][0] + m["seat_harness_inceptors"][0], (360, 0, 560),
            np.concatenate([reg((300, -260, 0), (800, 260, 220), fam=CELLZ), reg((X["BH3"] - 20, -150, 650), (X["BH3"] + 20, 150, 860))]))
    add("avionics", m["avionics_nose"][0], m["avionics_nose"][1], reg((2150, -300, 0), (2380, 300, 420), fam=CELLZ))
    tank_n = np.concatenate([reg((X["BH3"] - 20, -90, 680), (X["BH3"] + 20, 90, 840)), reg((X["BH4"] - 20, -90, 680), (X["BH4"] + 20, 90, 840))])
    add("h2 tank", m["h2_tank_full"][0], m["h2_tank_full"][1], tank_n)
    add("battery", m["buffer_battery"][0], m["buffer_battery"][1], reg((-640, -260, 0), (-110, 260, 220), fam=REARZ))
    tg_n = np.concatenate([reg((C.X_FR1 - 20, -300, 100), (C.X_FR1 + 20, 300, 450)), reg((-1150, -460, 0), (-620, 460, 600), fam=REARZ)])
    add("turbogenerator", m["turbogenerator"][0], m["turbogenerator"][1], tg_n)
    for k in ("inverters_8", "harness_misc"):
        add(k, m[k][0], m[k][1], reg((-1150, -460, 0), (-60, 460, 700), fam=REARZ))
    add("cooling", m["cooling"][0], m["cooling"][1], reg((-30, -500, 300), (1400, 500, 620), fam=CELLZ))
    add("parachute", m["parachute"][0], m["parachute"][1], reg((-1150, -300, 1000), (-60, 300, 1300), fam=REARZ))
    for d in B.DUCTS:
        nodes = pad_nodes(md, d)
        add("duct " + d, C.DUCT_GROUP_MASS + 13.0 + 6.0, (B.DUCT_X[d], B.DUCT_Y[d], B.tilt_z(d)), nodes)   # + actuator + knuckle
    wm = wing_masses()
    add("front wing + nose radome", wm["front"] + 4.0, (3050, 0, 300), reg((X["BH1"] - 2, -200, 350), (X["BH1"] + 2, 200, 700)))
    add("fin + rear wing", wm["rear"], (-2850, 0, 1350), np.concatenate([reg((X["BH6"] - 20, -260, 840), (X["BH6"] + 20, 260, 1150)),
                                                                        reg((X["BH5R"] - 20, -260, 840), (X["BH5R"] + 20, 260, 1150))]))
    for sd in (1, -1):
        add("side wing %s" % ("L" if sd > 0 else "R"), wm["side_each"], (-560, sd * 1250, 650), wing_nodes(md, sd))
    add("sidepod fairings + hatches", 22.0, (100, 0, 700), np.concatenate([reg((-1100, -480, 400), (1300, 480, 900), fam=CELLZ + REARZ)]))
    add("skids + struts", 9.2, (0, 0, 40), gear_nodes(md))
    add("canopy", 24.0, (700, 0, 1000), reg((142, -480, 680), (1410, 480, 800), fam=CELLZ))
    return items


def wing_masses():
    """Lifting-surface masses from the wing CAD (out/wings/wings.json), kg."""
    try:
        d = json.load(open(os.path.join(os.environ.get("HX_OUT", os.path.join(HERE, "out")), "wings", "wings.json")))["parts"]
    except Exception:
        return dict(front=14.0, rear=17.0, side_each=27.0)
    m = lambda pre: sum(v["mass_kg"] * v["qty"] for k, v in d.items() if k.startswith(pre))
    side_on_chassis = m("WG-S")
    return dict(front=m("WG-F"), rear=m("WG-R") + m("WG-V"), side_each=side_on_chassis / 2)


def wing_nodes(md, sd):
    """Side-wing stub attachment nodes on one side: the potted wall pads and the frame webs next to them."""
    sec = np.array(md.sec)
    m1 = sec == "wingpad"
    m2 = np.isin(sec, ["FRW", "FR1"])
    e = md.E[m1]
    n1 = np.unique(e)
    n1 = n1[np.sign(md.X[n1, 1]) == sd]
    n2 = np.unique(md.E[m2])
    xw = md.X[n2]
    keep = (np.sign(xw[:, 1]) == sd) & (np.abs(xw[:, 1]) > np.array([RB.tub_hw(x) for x in xw[:, 0]]) - 130) & (xw[:, 2] > 480) & (xw[:, 2] < 870)
    return np.concatenate([n1, n2[keep]])


def wing_lifts():
    """Limit lift and its point for each surface (side wings: one each side)."""
    import wing_params as WP
    import wing_calcs as WC
    out = {}
    s = WP.SIDE
    ys, w = WC.schrenk(s, 1.0)
    yb = float(np.trapezoid(w * ys, ys) / np.trapezoid(w, ys))
    _, le, z0, c, tw = WP.at_span(s, yb)
    out["side"] = (WP.limit_lift(s), WP.limit_lift(s, neg=True), (le - 0.25 * c, yb, z0))
    out["front"] = (2 * WP.limit_lift(WP.FRONT), 2 * WP.limit_lift(WP.FRONT, neg=True), (3299.0 - 0.25 * 547.0, 0.0, 260.0))
    out["rear"] = (2 * WP.limit_lift(WP.REAR), 2 * WP.limit_lift(WP.REAR, neg=True), (-2913.0 - 0.25 * 536.0, 0.0, 1481.0))
    ysr, wr = WC.schrenk(WP.REAR, 1.0)
    out["rear_ybar"] = float(np.trapezoid(wr * ysr, ysr) / np.trapezoid(wr, ysr))
    ysf, wf = WC.schrenk(WP.FRONT, 1.0)
    out["front_ybar"] = float(np.trapezoid(wf * ysf, ysf) / np.trapezoid(wf, ysf))
    return out


def seat_base_nodes(md):
    """[ECO-D24] floor nodes under the 4 guide-post bases (84 x 70 flanges, 4 x M8 potted inserts each)."""
    out = []
    for xp in C.POST_X:
        for sy in (1, -1):
            r = md.region((xp - 60, sy * C.CRADLE_Y - 60, 0), (xp + 60, sy * C.CRADLE_Y + 60, ZB(xp) + 60), fam=CELLZ)
            out.append(r)
    return np.concatenate(out)


def seat_wall_nodes(md):
    """[ECO-D24] side-wall nodes at the 4 guide-post top brackets (2 x M8 potted inserts each)."""
    out = []
    for xp in C.POST_X:
        r = md.region((xp - 60, -900, 280), (xp + 60, 900, 400), fam=CELLZ)
        out.append(r[np.abs(md.X[r, 1]) > RB.tub_hw(xp) - 80])
    return np.concatenate(out)


def CC_floor(x):
    return ZB(x)


def pad_nodes(md, d):
    xs = 1 if B.DUCT_X[d] > 0 else -1
    ys = 1 if B.DUCT_Y[d] > 0 else -1
    xa, xb = (X["BH2R"], X["BH2F"]) if xs > 0 else (X["BH5R"], X["BH5F"])
    zc = B.tilt_z(d)
    side = md.region((xa - 2, -700, zc - 140), (xb + 2, 700, zc + 140), fam=("hard",))
    side = side[np.sign(md.X[side, 1]) == ys]
    webs = md.region((xa - 2, -700, zc - 120), (xb + 2, 700, zc + 120), fam=("BH2F", "BH2R") if xs > 0 else ("BH5F", "BH5R"))
    webs = webs[(md.X[webs, 1] * ys > RB.tub_hw(B.DUCT_X[d]) - 150)]
    return np.concatenate([side, webs])


def gear_nodes(md, which=None):
    out = []
    for x in (C.X_FLOOR_BEAM, C.X_FR1):
        if which == "front" and x < 0:
            continue
        if which == "rear" and x > 0:
            continue
        zb = CC_floor(x)
        r = md.region((x - 90, -380, zb - 30), (x + 90, 380, zb + 80))
        r = r[np.abs(md.X[r, 1]) > 200]
        out.append(r)
    return np.concatenate(out)


def inertia_relief(md, items, ext):
    """ext: list of (nodes, P, F, Mo). Returns nodal force array including inertia + gravity of all masses."""
    n = len(md.X)
    f = np.zeros((n, 3))
    # rigid body: total mass and CG (items + structure nodes)
    ms = [it["m"] for it in items] + list(md.nmass)
    ps = [it["p"] for it in items] + list(md.X)
    ms = np.array(ms)
    ps = np.array(ps)
    mt = ms.sum()
    cg = (ms[:, None] * ps).sum(axis=0) / mt
    r = ps - cg
    I = np.zeros((3, 3))
    for mi, ri in zip(ms, r):
        I += mi * (np.dot(ri, ri) * np.eye(3) - np.outer(ri, ri))
    Fext = np.zeros(3)
    Mext = np.zeros(3)
    for nodes, P, F, Mo in ext:
        Fext += F
        Mext += np.cross(np.array(P) - cg, F) + np.array(Mo)
        f[nodes] += Model.distribute(md.X, nodes, P, F, Mo)
    g = np.array([0, 0, -G * 1000.0])        # mm/s2
    a = Fext / mt + g                        # linear acceleration (gravity included in body force below)
    alpha = np.linalg.solve(I, Mext)
    # body force on each mass: m (g - a - alpha x r)
    for it in items:
        ri = it["p"] - cg
        F = it["m"] * (g - a - np.cross(alpha, ri))
        f[it["nodes"]] += Model.distribute(md.X, it["nodes"], it["p"], F)
    for i in range(n):
        if md.nmass[i] > 0:
            f[i] += md.nmass[i] * (g - a - np.cross(alpha, md.X[i] - cg))
    return f, dict(mass_kg=mt * 1000, cg=cg.tolist(), n_z=float((a - g)[2] / (G * 1000)), n_x=float((a - g)[0] / (G * 1000)),
                   n_y=float((a - g)[1] / (G * 1000)), alpha=alpha.tolist())


# ------------------------------------------------------------------ load cases
def load_cases(md, items):
    LC = []
    W = sum(it["m"] for it in items) * 1000 * G + md.m_struct * 1000 * G
    md.W = W
    fl = lambda pts: md.region(*pts)
    fw = md.region((X["BH1"] - 2, -200, 350), (X["BH1"] + 2, 200, 700))
    rw = md.region((X["BH6"] - 20, -260, 840), (X["BH6"] + 20, 260, 1150))
    pads = {d: pad_nodes(md, d) for d in B.DUCTS}
    dp = {d: (B.DUCT_X[d], B.DUCT_Y[d], B.tilt_z(d)) for d in B.DUCTS}
    FWP, RWP = (3000, 0, 150), (-2950, 0, 1500)
    u = C.FS_ULT
    # LC1 +4.0 g manoeuvre, ultimate: every wing at CL_max (V_D), the ducts make up the rest
    wl = wing_lifts()
    rw = np.concatenate([rw, md.region((X["BH5R"] - 20, -260, 840), (X["BH5R"] + 20, 260, 1150))])
    wn = {sd: wing_nodes(md, sd) for sd in (1, -1)}
    Lsw, Lsw_n, Psw = wl["side"]
    Lf, Lf_n, Pf = wl["front"]
    Lr, Lr_n, Pr = wl["rear"]
    L = C.N_LIMIT_POS * W * u
    wings_u = (2 * Lsw + Lf + Lr) * u
    ext = [(fw, Pf, np.array([0, 0, Lf * u]), (0, 0, 0)), (rw, Pr, np.array([0, 0, Lr * u]), (0, 0, 0))]
    ext += [(wn[sd], (Psw[0], sd * Psw[1], Psw[2]), np.array([0, 0, Lsw * u]), (0, 0, 0)) for sd in (1, -1)]
    ext += [(pads[d], dp[d], np.array([0, 0, (L - wings_u) / 4]), (0, 0, 0)) for d in B.DUCTS]
    LC.append(("LC1", "+4.0 g manoeuvre x 1.5: wings at CL_max (%.0f %%), ducts the rest" % (100 * wings_u / L), "ir", ext))
    # LC2 -1.5 g x 1.5: wings at CL_min, ducts the rest
    L = C.N_LIMIT_NEG * W * u
    wings_u = (2 * Lsw_n + Lf_n + Lr_n) * u
    sc = min(1.0, abs(L) / abs(wings_u))
    ext = [(fw, Pf, np.array([0, 0, Lf_n * u * sc]), (0, 0, 0)), (rw, Pr, np.array([0, 0, Lr_n * u * sc]), (0, 0, 0))]
    ext += [(wn[sd], (Psw[0], sd * Psw[1], Psw[2]), np.array([0, 0, Lsw_n * u * sc]), (0, 0, 0)) for sd in (1, -1)]
    ext += [(pads[d], dp[d], np.array([0, 0, (L - wings_u * sc) / 4]), (0, 0, 0)) for d in B.DUCTS]
    LC.append(("LC2", "-1.5 g manoeuvre x 1.5 (wings at CL_min)", "ir", ext))
    # LC3 roll control / one side out: left ducts at Fz_ult + tilt torque, right ducts zero
    ext = [(pads[d], dp[d], np.array([0, 0, C.DUCT_ULT["Fz"]]), (0, C.DUCT_ULT["My"], 0)) for d in ("FL", "RL")]
    LC.append(("LC3", "Asymmetric thrust: left ducts at ultimate Fz 15 kN, right ducts 0", "ir", ext))
    # LC4 yaw: ducts tilted forward, left +Fx, right -Fx (ultimate)
    ext = [(pads[d], dp[d], np.array([C.DUCT_ULT["Fx"] * (1 if B.DUCT_Y[d] > 0 else -1), 0, 0]), (0, 0, 0)) for d in B.DUCTS]
    ext += [(pads[d], dp[d], np.array([0, 0, W / 4]), (0, 0, 0)) for d in B.DUCTS]
    LC.append(("LC4", "Differential thrust yaw (ducts forward): +-7.5 kN, with 1 g hover", "ir", ext))
    # LC5 landing: limit sink 2.0 m/s -> n_gear (calcs) x 1.5, 2/3 rotor lift at the ducts
    res = CC.gear_canopy()["landing"]
    ng = res["n_gear_limit"]
    gn_f, gn_r = gear_nodes(md, "front"), gear_nodes(md, "rear")
    ext = []
    cgx = CC.mass_balance()["revC_cg_mm"][0]
    fr = (cgx - C.X_FR1) / (C.X_FLOOR_BEAM - C.X_FR1)
    R = ng * W * u
    ext.append((gn_f, (C.X_FLOOR_BEAM, 0, 120), np.array([0, 0, fr * R]), (0, 0, 0)))
    ext.append((gn_r, (C.X_FR1, 0, 120), np.array([0, 0, (1 - fr) * R]), (0, 0, 0)))
    ext += [(pads[d], dp[d], np.array([0, 0, W * 2 / 3 / 4 * u]), (0, 0, 0)) for d in B.DUCTS]
    LC.append(("LC5", "Hard landing: sink 2.0 m/s, n_gear %.1f x 1.5, 2/3 rotor lift" % ng, "ir", ext))
    # LC6 frontal crash: crash-nose peak force on BH1 (inertia relief = vehicle deceleration)
    cr = CC.crash()["FIS"]
    Fp = 1.35 * cr["F_mean_req_N"]
    bh1 = md.region((X["BH1"] - 2, -260, 384), (X["BH1"] + 2, 260, 690))
    LC.append(("LC6", "Frontal crash: crash-nose peak %.0f kN on BH1 (vehicle decelerates)" % (Fp / 1e3), "ir",
               [(bh1, (X["BH1"], 0, C.FIS["z_base"]), np.array([-Fp, 0, 0]), (0, 0, 0))]))
    # LC7 main hoop rollover test (fixed: rear floor), forces at the hoop feet and brace feet from the truss solution
    feet = hoop_reactions()
    ext = []
    for (P, F) in feet:
        nodes = md.region((P[0] - 60, P[1] - 70, P[2] - 220), (P[0] + 60, P[1] + 70, P[2] + 40))
        ext.append((nodes, P, F, (0, 0, 0)))
    LC.append(("LC7", "Main hoop rollover: mass-scaled F1 vector (%.0f/%.0f/%.0f kN) at the crown, cell held on its floor" %
               tuple(v / 1e3 for v in CC.rollover.__defaults__ or (0, 0, 0)) if False else
               "Main hoop rollover: mass-scaled F1 roll-hoop vector at the crown, cell held on its floor", "fix_floor", ext))
    # LC8 side squeeze (FIA 2026 style 100 kN each side through 200 mm pads at the pilot's hip), held at 3 points
    ext = []
    for sy in (1, -1):
        nodes = md.region((470, -800, 350), (670, 800, 550), fam=CELLZ)
        nodes = nodes[np.sign(md.X[nodes, 1]) == sy]
        ext.append((nodes, (570, sy * RB.tub_hw(570), 450), np.array([0, -sy * C.FIA_SIDE_COCKPIT, 0]), (0, 0, 0)))
    LC.append(("LC8", "Cockpit side squeeze 100 kN per side (FIA 2026-style, deflection <= 15 mm)", "321", ext))
    # LC9 floor push 75 kN up under the seat, held at the deck rims of BH2R and BH3
    nodes = md.region((470, -100, 0), (670, 100, ZB(570) + 40), fam=CELLZ)
    LC.append(("LC9", "Cockpit floor push 75 kN up (FIA 2026-style)", "fix_rims",
               [(nodes, (570, 0, ZB(570)), np.array([0, 0, C.FIA_FLOOR]), (0, 0, 0))]))
    if getattr(C, "REV_D6", False):
        # LC12 [ECO-D24] seat bottomed after the 75 mm stroke: 20 g x 1.33 on (0.8 x 125 kg + 11 kg moving), 4 post bases
        Fb = (0.8 * C.PILOT_DESIGN + 11.2) * C.EMERG_STATIC["down"] * C.G * C.FS_SEAT_HARNESS
        bn = seat_base_nodes(md)
        LC.append(("LC12", "Seat bottomed on the 4 guide-post bases: 20 g x 1.33 down (%.1f kN)" % (Fb / 1e3), "ir",
                   [(bn, (585, 0, ZB(585)), np.array([0, 0, -Fb]), (0, 0, 0))]))
        # LC13 [ECO-D24] FIA harness anchorage: cradle 14.0 kN fwd + 37.5 kN up into the post bases (floor inserts in tension),
        # 2 x 14.7 kN shoulder straps forward on BH3
        sh = reg = md.region((X["BH3"] - 20, -150, 700), (X["BH3"] + 20, 150, 880))
        LC.append(("LC13", "FIA harness anchorage: lap + crotch 14.0 kN fwd / 37.5 kN up on the cradle posts, shoulder 2 x 14.7 kN on BH3", "ir",
                   [(bn, (585, 0, ZB(585) + 100), np.array([14.0e3, 0, 37.5e3]), (0, 0, 0)),
                    (sh, (X["BH3"], 0, 780), np.array([29.4e3, 0, 0]), (0, 0, 0))]))
    # LC11 [ECO-D10] rolling pull-out: left side wing at CL_max, right at CL_min, front and rear wings 100 / 70 (CS-23.427),
    # ducts at 1 g hover; inertia relief balances the roll
    ext = [(wn[1], (Psw[0], Psw[1], Psw[2]), np.array([0, 0, Lsw * u]), (0, 0, 0)),
           (wn[-1], (Psw[0], -Psw[1], Psw[2]), np.array([0, 0, Lsw_n * u]), (0, 0, 0)),
           (fw, Pf, np.array([0, 0, 0.85 * Lf * u]), (0.15 * Lf * u * wl["front_ybar"], 0, 0)),
           (rw, Pr, np.array([0, 0, 0.85 * Lr * u]), (0.15 * Lr * u * wl["rear_ybar"], 0, 0))]
    ext += [(pads[d], dp[d], np.array([0, 0, W / 4]), (0, 0, 0)) for d in B.DUCTS]
    LC.append(("LC11", "Rolling pull-out: side wings at CL_max / CL_min, front and rear wings 100/70, x 1.5", "ir", ext))
    # LC10 torsional stiffness: +-5 kN m on the front / rear duct pads (unit case)
    T = 5.0e6
    ext = []
    for d in B.DUCTS:
        xs = 1 if B.DUCT_X[d] > 0 else -1
        ext.append((pads[d], dp[d], np.zeros(3), (xs * T / 2, 0, 0)))
    LC.append(("LC10", "Torsion stiffness: +5 kN m front box, -5 kN m rear box", "321", ext))
    return LC


def hoop_reactions():
    """Single free crown node, four pin-ended members (2 legs, 2 braces): exact truss solution, member forces -> feet."""
    lat, lon, ver = [v * C.MASS_RATIO for v in C.FIA_HOOP_PRE2026]
    F = np.array([-lon, lat, -ver])                    # rearward (-x), lateral (+y), down
    crown = np.array([C.HOOP_X, 0.0, C.HOOP_TOP_Z - C.HOOP_TUBE[0] / 2])
    feet = [np.array([C.HOOP_X, sy * C.HOOP_FOOT_HW, C.HOOP_FOOT_Z]) for sy in (1, -1)]
    bx, by, bz = C.BRACE_FOOT
    bfeet = [np.array([bx, sy * by, bz]) for sy in (1, -1)]
    E = C.MAT["Ti64"]["E"]
    A_l = CC.tube_props(*C.HOOP_TUBE)[0]
    A_b = CC.tube_props(*C.BRACE_TUBE)[0]
    K = np.zeros((3, 3))
    mem = []
    for P, A in [(feet[0], A_l), (feet[1], A_l), (bfeet[0], A_b), (bfeet[1], A_b)]:
        L = np.linalg.norm(crown - P)
        uvec = (crown - P) / L
        k = E * A / L
        K += k * np.outer(uvec, uvec)
        mem.append((P, uvec, k))
    d = np.linalg.solve(K, F)
    out = []
    forces = []
    for P, uvec, k in mem:
        N = k * np.dot(uvec, d)            # + tension (member stretched toward the crown)
        forces.append(N)
        out.append((P, -(-N * uvec)))      # force the member applies to its foot = -(force on the crown) ... see below
    # force on the crown from member = -N * u (tension pulls the crown toward the foot); on the foot = +N * u
    out = [(P, N * uvec) for (P, uvec, k), N in zip(mem, forces)]
    hoop_reactions.forces = forces
    hoop_reactions.disp = d
    return out


# ------------------------------------------------------------------ CalculiX deck
def write_inp(md, path, cases):
    X_, E_ = md.X, md.E
    L = []
    L.append("*HEADING\nStrix HX-1 rev D chassis shell model")
    L.append("*NODE, NSET=NALL")
    for i, p in enumerate(X_, 1):
        L.append("%d, %.4f, %.4f, %.4f" % (i, p[0], p[1], p[2]))
    secs = sorted(set(md.sec))
    eid = 1
    md.eids = {}
    for s in secs:
        L.append("*ELEMENT, TYPE=S6, ELSET=E_%s" % s)
        for k, (e, ss) in enumerate(zip(E_, md.sec)):
            if ss != s:
                continue
            L.append("%d, %s" % (eid, ", ".join(str(n + 1) for n in e)))
            md.eids[eid] = k
            eid += 1
    for s in secs:
        sp = SECT[s]
        L.append("*MATERIAL, NAME=M_%s\n*ELASTIC\n%.1f, 0.3" % (s, sp["E"]))
        L.append("*SHELL SECTION, ELSET=E_%s, MATERIAL=M_%s, OFFSET=0\n%.4f" % (s, s, sp["t"]))
    # boundary node sets
    # FIA-style hoop test: the cell rests on (is held at) its floor under the cockpit and tank bay
    floor_rear = md.region((-700, -250, 0), (1500, 250, 260), fam=CELLZ + REARZ)
    junction = set(np.unique(md.E[[i for i, s_ in enumerate(md.sec) if s_ not in CELLZ + ("rear", "hard") + REARZ]]).tolist())
    floor_rear = np.array([n for n in floor_rear if n not in junction])     # no SPC on shell-junction (MPC) nodes
    rims = np.concatenate([md.region((X["BH2R"] - 2, -400, 650), (X["BH2R"] + 2, 400, 950)),
                           md.region((X["BH3"] - 2, -480, 700), (X["BH3"] + 2, 480, 860))])
    a = int(np.argmin(np.linalg.norm(X_ - np.array([500, 0, 100]), axis=1)))
    b = int(np.argmin(np.linalg.norm(X_ - np.array([-2000, 0, 832]), axis=1)))
    c = int(np.argmin(np.linalg.norm(X_ - np.array([-500, 450, 600]), axis=1)))
    md.sup = (a, b, c)
    md.bc_nodes = {"fix_floor": floor_rear, "fix_rims": rims}
    for nm, ns in (("NFLOOR", floor_rear), ("NRIMS", rims)):
        L.append("*NSET, NSET=%s" % nm)
        L += ["%d," % (n + 1) for n in ns]
    for k, (cid, title, bc, F) in enumerate(cases):
        L.append("*STEP\n*STATIC")
        L.append("*BOUNDARY, OP=NEW")
        if bc == "fix_floor":
            L.append("NFLOOR, 1, 3")
        elif bc == "fix_rims":
            L.append("NRIMS, 1, 3")
        else:
            L += ["%d, 1, 3" % (a + 1), "%d, 2, 3" % (b + 1), "%d, 3, 3" % (c + 1)]
        L.append("*CLOAD, OP=NEW")
        for i in np.where(np.abs(F).sum(axis=1) > 1e-9)[0]:
            for j in range(3):
                if abs(F[i, j]) > 1e-9:
                    L.append("%d, %d, %.5e" % (i + 1, j + 1, F[i, j]))
        L.append("*NODE FILE\nU, RF\n*EL FILE\nE\n*END STEP")
    open(path, "w").write("\n".join(L) + "\n")


def parse_frd(path):
    """Returns nodes {id: xyz}, elements [(type, [nodes])], results list of dict(name, step, data{id: vals})."""
    nodes, elems, res = {}, [], []
    with open(path) as f:
        lines = f.readlines()
    i = 0
    cur = None
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("    2C"):
            i += 1
            while not lines[i].startswith(" -3"):
                s = lines[i]
                nodes[int(s[3:13])] = (float(s[13:25]), float(s[25:37]), float(s[37:49]))
                i += 1
        elif ln.startswith("    3C"):
            i += 1
            while not lines[i].startswith(" -3"):
                s = lines[i]
                if s.startswith(" -1"):
                    ety = int(s[13:18])
                    ns = []
                    i += 1
                    while lines[i].startswith(" -2"):
                        t = lines[i][3:]
                        ns += [int(t[k:k + 10]) for k in range(0, len(t.rstrip("\n")), 10) if t[k:k + 10].strip()]
                        i += 1
                    elems.append((ety, ns))
                    continue
                i += 1
        elif ln.startswith("  100C"):
            step = int(ln[58:63]) if ln[58:63].strip() else len(res)
            name = lines[i + 1][5:13].strip()
            ncomp = int(lines[i + 1][13:18])
            i += 2
            while lines[i].startswith(" -5"):
                i += 1
            data = {}
            while not lines[i].startswith(" -3"):
                s = lines[i]
                if s.startswith(" -1"):
                    nid = int(s[3:13])
                    vals = [float(s[13 + 12 * k:25 + 12 * k]) for k in range(min(6, (len(s.rstrip()) - 13) // 12))]
                    data[nid] = vals
                elif s.startswith(" -2"):
                    vals = [float(s[13 + 12 * k:25 + 12 * k]) for k in range((len(s.rstrip()) - 13) // 12)]
                    data[nid] += vals
                i += 1
            res.append(dict(name=name, data=data))
        i += 1
    return nodes, elems, res


def principal_2d(e):
    """In-plane principal strains from a 3D tensor (xx, yy, zz, xy, yz, zx) - engineering shear in frd is tensor? ccx
    writes tensor components (eps_xy = gamma/2). We take the 3x3 principal values and drop the one closest to zero
    normal-direction (shell normal strain ~ poisson): use the max and min eigenvalues."""
    t = np.array([[e[0], e[3], e[5]], [e[3], e[1], e[4]], [e[5], e[4], e[2]]])
    w = np.linalg.eigvalsh(t)
    return w


def postprocess(md, frd, cases):
    nodes, elems, res = parse_frd(frd)
    strains = [r for r in res if r["name"].startswith("TOSTRAIN") or r["name"].startswith("STRAIN")]
    disps = [r for r in res if r["name"].startswith("DISP")]
    # expanded wedge elements (type 5 = 15-node wedge) in the order of the S6 elements written
    wedges = [ns for ety, ns in elems if ety == 5]
    out = []
    for k, (cid, title, bc, F) in enumerate(cases):
        st = strains[k]["data"]
        dd = disps[k]["data"]
        per = {}
        worst = {}
        skip = set()
        bcn = getattr(md, "bc_nodes", {}).get(bc)
        if bcn is not None and len(bcn):
            from scipy.spatial import cKDTree
            dist, _ = cKDTree(md.X[bcn]).query(md.cen)
            skip = set(np.where(dist < 60.0)[0].tolist())       # test-fixture support singularity, not assessed
        for wi, ns in enumerate(wedges):
            ek = md.eids.get(wi + 1)
            if ek is None or ek in skip:
                continue
            s = md.sec[ek]
            sp = SECT[s]
            pairs = [(ns[0], ns[3]), (ns[1], ns[4]), (ns[2], ns[5])]
            for b_, t_ in pairs:
                eb, et = np.array(st[b_][:6]), np.array(st[t_][:6])
                em = (eb + et) / 2
                if sp["solid"]:
                    fac = 1.0
                else:
                    fac = sp["d"] / sp["t"]           # skin distance / equivalent thickness
                for skin in (em + (et - em) * fac, em - (et - em) * fac):
                    w = principal_2d(skin)
                    emax, emin = w[-1], w[0]
                    cur = worst.setdefault(s, dict(t=-1, c=1, t_at=None, c_at=None))
                    if emax > cur["t"]:
                        cur["t"], cur["t_at"] = emax, ek
                    if emin < cur["c"]:
                        cur["c"], cur["c_at"] = emin, ek
        U = np.array([dd[n][:3] for n in sorted(dd)])
        umax = float(np.abs(np.linalg.norm(U, axis=1)).max())
        rows = []
        for s, w in sorted(worst.items()):
            mst = C.MAT["CFRP_QI"]["eps_t"] / max(w["t"], 1e-9) - 1
            msc = C.MAT["CFRP_QI"]["eps_c"] / max(-w["c"], 1e-9) - 1
            rows.append(dict(zone=s, eps_t=round(w["t"] * 1e6), eps_c=round(w["c"] * 1e6), MS_t=round(mst, 2), MS_c=round(msc, 2),
                             at_t=[round(v) for v in md.cen[w["t_at"]]], at_c=[round(v) for v in md.cen[w["c_at"]]]))
        out.append(dict(id=cid, title=title, bc=bc, umax_mm=round(umax, 2), zones=rows, disp=dd))
    return out


def run(h=42.0):
    import time
    t0 = time.time()
    coords, elems, efam = build_mesh(h)
    sec, cen = assign(coords, elems, efam)
    md = Model(coords, elems, sec, cen)
    print("mesh: %d nodes, %d S6 elements, structure mass %.1f kg (%.0f s)" % (len(coords), len(elems), md.m_struct * 1000, time.time() - t0), flush=True)
    items = mass_items(md)
    cases = load_cases(md, items)
    built = []
    summary = {}
    for cid, title, bc, ext in cases:
        if bc == "ir":
            F, info = inertia_relief(md, items, ext)
        else:
            F = np.zeros((len(coords), 3))
            for nodes, P, Fv, Mo in ext:
                F[nodes] += Model.distribute(coords, nodes, P, Fv, Mo)
            info = {}
        summary[cid] = dict(title=title, **{k: v for k, v in info.items()})
        built.append((cid, title, bc, F))
    inp = os.path.join(OUT, "hx1d_chassis.inp")
    if not os.environ.get("POST_ONLY"):
        write_inp(md, inp, built)
    else:
        write_inp(md, "/tmp/claude-0/dummy.inp", built)    # sets md.eids
    print("deck written (%.0f s); solving..." % (time.time() - t0), flush=True)
    if not os.environ.get("POST_ONLY"):
      subprocess.run(["ccx", "-i", inp[:-4]], cwd=OUT, check=True, stdout=open(os.path.join(OUT, "ccx.log"), "w"),
                   env=dict(os.environ, OMP_NUM_THREADS="4", CCX_NPROC_EQUATION_SOLVER="1"))
    print("solved (%.0f s)" % (time.time() - t0), flush=True)
    post = postprocess(md, inp[:-4] + ".frd", built)
    # derived: torsion stiffness from LC10 (twist between the two boxes), hoop deflection, side squeeze deflection
    nf, _, _ = parse_frd(inp[:-4] + ".frd")
    fid = np.array(sorted(nf), dtype=int)
    fxyz = np.array([nf[i] for i in fid])

    def node_u(dd, p):
        """Displacement at the (expanded) result node nearest to p, mid-surface pair averaged."""
        d = np.linalg.norm(fxyz - np.array(p), axis=1)
        near = fid[np.argsort(d)[:3]]
        vals = [dd[i][:3] for i in near if i in dd]
        return np.mean(np.array(vals), axis=0)

    lc10 = post[9]["disp"]
    tw = []
    for xs in (C.X_CTB_F, C.X_CTB_R):
        zt_, zb_ = RB.ztop(xs), RB.zb(xs)
        top, bot = node_u(lc10, (xs, 0, zt_)), node_u(lc10, (xs, 0, zb_))
        tw.append((top[1] - bot[1]) / (zt_ - zb_))
    dtheta = abs(tw[0] - tw[1])
    k_t = 5.0 / math.degrees(dtheta) if dtheta > 0 else float("inf")
    lc7 = post[6]["disp"]
    hoop_def = [float(np.linalg.norm(node_u(lc7, (C.HOOP_X, sy * C.HOOP_FOOT_HW, C.HOOP_FOOT_Z)))) for sy in (1, -1)]
    lc8 = post[7]["disp"]
    hw_ = RB.tub_hw(570)
    sq = float(abs(node_u(lc8, (570, hw_, 450))[1] - node_u(lc8, (570, -hw_, 450))[1]))
    derived = dict(torsional_stiffness_kNm_per_deg=round(k_t, 1), hoop_foot_disp_mm=[round(v, 2) for v in hoop_def],
                   side_squeeze_closure_mm=round(sq, 2), hoop_member_forces_N=[round(f) for f in hoop_reactions.forces],
                   mesh=dict(nodes=len(coords), elements=len(elems), h_mm=h), struct_mass_kg=round(md.m_struct * 1000, 1))
    for p in post:
        p.pop("disp")
    json.dump(dict(cases=post, summary=summary, derived=derived, sections={k: dict(t_eq=round(v["t"], 2), E_eq=round(v["E"]), d=v["d"])
                                                                          for k, v in SECT.items()}),
              open(os.path.join(OUT, "fea-results.json"), "w"), indent=1)
    np.savez_compressed(os.path.join(OUT, "mesh.npz"), X=coords, E=elems, sec=np.array(sec))
    for p in post:
        worst = min(min(z["MS_t"], z["MS_c"]) for z in p["zones"])
        print("%-5s %-80s umax %7.2f mm  min MS %6.2f" % (p["id"], p["title"][:80], p["umax_mm"], worst))
    print(derived)
    return post, derived


if __name__ == "__main__":
    run(float(sys.argv[1]) if len(sys.argv) > 1 else 42.0)
