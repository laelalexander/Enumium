"""Strix HX-1 rev D - crew-rated chassis in the reference-photo shell, feature-based parametric CAD (OpenCASCADE B-rep).

build() returns {part_id: dict(solid, name, qty, material, kind, mirror, note)} in vehicle coordinates.
Run as a script to export STEP (one file per part + chassis assembly) and STL meshes for drawings and FE.
All dimensions come from chassis_params.py (rev C) and hx1_params.py (rev B, unchanged items).
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hx1_params as B                       # noqa: E402
import chassis_params as C                   # noqa: E402

B.BODY_STATIONS = C.BODY_STATIONS            # rev C outer mould line (footwell keel + wider cockpit)
B.COCKPIT_X, B.COCKPIT_HW = C.COCKPIT_X, C.COCKPIT_HW
import hx1_model as M                        # noqa: E402
from build123d import (Axis, Box, Cylinder, Face, Locations, Plane, Polyline, Pos, Rot, Solid, Spline,  # noqa: E402
                       Wire, export_step, export_stl, extrude, fillet, loft, make_face, Compound, Vector,
                       RectangleRounded, Circle, Rectangle, Sketch, Location, revolve)

OUT = os.environ.get("HX_OUT", os.path.join(HERE, "out"))
STEP_DIR = os.path.join(OUT, "step")
STL_DIR = os.path.join(OUT, "stl")
box, rbox, cyl_x, cyl_y, cyl_z = M.box, M.rbox, M.cyl_x, M.cyl_y, M.cyl_z
X = C.X_BH


# ------------------------------------------------------------------ helpers
def slab_x(x0, x1, y0=-2000, y1=2000, z0=-100, z1=2500):
    return box(x0, x1, y0, y1, z0, z1)


def rr_prism_x(x0, x1, yc, zc, w, h, r):
    """Rounded-rectangle prism along X (opening / aperture cutter)."""
    sk = Plane.YZ * RectangleRounded(w, h, min(r, 0.49 * min(w, h)))
    f = sk.faces()[0] if hasattr(sk, "faces") else sk
    s = extrude(f, x1 - x0)
    return Pos(x0, yc, zc) * s


def rr_prism_z(xc, yc, w_x, w_y, r, z0, z1):
    sk = Plane.XY * RectangleRounded(w_x, w_y, min(r, 0.49 * min(w_x, w_y)))
    s = extrude(sk.faces()[0], z1 - z0)
    return Pos(xc, yc, z0) * s


def holes_x(pts, d, x0, x1):
    """Through holes along X at (y, z) points."""
    out = None
    for y, z in pts:
        c = cyl_x(y, z, d, x0, x1)
        out = c if out is None else out + c
    return out


def holes_y(pts, d, y0, y1):
    out = None
    for x, z in pts:
        c = cyl_y(x, z, d, y0, y1)
        out = c if out is None else out + c
    return out


def holes_z(pts, d, z0, z1):
    out = None
    for x, y in pts:
        c = cyl_z(x, y, d, z0, z1)
        out = c if out is None else out + c
    return out


def tube_path(pts, od, wall):
    """Bent tube through a polyline with bend radius ~2.5 D: built as straight segments + spheres at the joints
    (geometry for fit/drawing; bend data is listed on the drawing)."""
    from build123d import Sphere
    s = None
    for a, b in zip(pts[:-1], pts[1:]):
        r = M.rod(a, b, od)
        s = r if s is None else s + r
    for p in pts[1:-1]:
        s += Pos(*p) * Sphere(od / 2)
    inner = None
    for a, b in zip(pts[:-1], pts[1:]):
        r = M.rod(a, b, od - 2 * wall)
        inner = r if inner is None else inner + r
    for p in pts[1:-1]:
        inner += Pos(*p) * Sphere(od / 2 - wall)
    # keep the tube ends open
    return s - inner


def interp(stations, x, idx):
    st = sorted(stations, key=lambda s: s[0])
    for a, b in zip(st[:-1], st[1:]):
        if a[0] <= x <= b[0]:
            f = (x - a[0]) / (b[0] - a[0])
            return a[idx] + f * (b[idx] - a[idx])
    return st[0][idx] if x < st[0][0] else st[-1][idx]


# ------------------------------------------------------------------ mould lines
_cache = {}


import revd_body as RB      # noqa: E402


def oml():
    """Structural OML: the rev D shell inside the tub plan line (sidepods are separate fairings)."""
    return RB.struct_oml(0.0)


def iml(w):
    return RB.struct_oml(w)


def oml_full():
    return RB.full_oml()


def zb(x):
    return C.zb(x)


def iml_at(x):
    return C.WALL_CELL if x >= X["BH3"] else C.WALL_REAR


# ------------------------------------------------------------------ primary structure
def survival_cell():
    """ST-C01: CFRP/Al-honeycomb sandwich tub, BH1 front face to BH3 rear face, cockpit opening cut."""
    xr, xf = X["BH3"] - C.BH_T["BH3"] / 2, X["BH1"] + C.BH_T["BH1"] / 2
    s = (oml() - iml(C.WALL_CELL)) & slab_x(xr, xf)
    x0, x1 = C.COCKPIT_X
    s -= cockpit_cutter()
    s -= knuckle_windows(C.X_CTB_F)
    s -= rr_prism_z(sum(NOSE_HATCH) / 2, 0, NOSE_HATCH[1] - NOSE_HATCH[0], 2 * NOSE_HATCH_HW, 50, 640, 1500)
    return s


NOSE_HATCH = (2150.0, 2370.0)
NOSE_HATCH_HW = 140.0
COCKPIT_CUT_Z = 760.0


def cockpit_cutter(grow=0.0):
    """Canopy opening: everything above the cockpit rim (WL 760) inside a stadium of COCKPIT_HW between COCKPIT_X."""
    x0, x1 = C.COCKPIT_X
    return rr_prism_z((x0 + x1) / 2, 0, x1 - x0 + 2 * grow, 2 * (C.COCKPIT_HW + grow), 150 + grow, COCKPIT_CUT_Z, 1500)


def tilt_z(sx):
    return B.tilt_z(sx)


def wall_hw(x, w=0.0):
    """Outer plan half-width of the structural tub at x (inner: minus w)."""
    return RB.tub_hw(x) - (2.0 if not (RB.X_POD1 < x < RB.X_POD0) else 0.0) - w


def knuckle_windows(xc):
    """Windows in the side walls for the gimbal knuckles (the Ti hardpoint fitting frames the window)."""
    w = None
    sx = 1 if xc > 0 else -1
    hz = 112.0 if sx > 0 else 80.0
    y0 = wall_hw(xc) - 90.0
    for sy in (1, -1):
        b_ = rbox(xc - 122, xc + 122, sy * y0, sy * (y0 + 300), tilt_z(sx) - hz, tilt_z(sx) + hz, 20)
        w = b_ if w is None else w + b_
    return w


def nose_hatch():
    """ST-C05 structural nose hatch (avionics access, same sandwich as the cell deck), 14 x M6 on a Ti doubler land."""
    x0, x1 = NOSE_HATCH
    cut = rr_prism_z((x0 + x1) / 2, 0, x1 - x0 - 4, 2 * NOSE_HATCH_HW - 4, 48, 760, 1500)
    cut = rr_prism_z((x0 + x1) / 2, 0, x1 - x0 - 4, 2 * NOSE_HATCH_HW - 4, 48, 640, 1500)
    panel = (oml() - iml(C.WALL_CELL)) & cut
    pts = fastener_ring((x0 + x1) / 2, x1 - x0, 2 * NOSE_HATCH_HW, 70.0)
    return panel - holes_z(pts, 6.6, 600, 1200), pts


def rear_structure():
    """ST-C02: rear tub (tank bay + engine bay), BH3 rear face to the Kamm tail, two deck hatch openings."""
    xr, xf = -2600.0, X["BH3"] - C.BH_T["BH3"] / 2
    s = (oml() - iml(C.WALL_REAR)) & slab_x(xr, xf)
    for (x0, x1), hw in zip(HATCHES, HATCH_HWS):
        s -= rr_prism_z((x0 + x1) / 2, 0, x1 - x0, 2 * hw, 60, HATCH_Z, 1500)
    s -= knuckle_windows(C.X_CTB_R)
    import wing_model as WGM
    for a in WGM.attach_points():          # [ECO-D10] 8 x M10 per wing stub through the potted wall pad
        for sd in (1, -1):
            for hx, hz in a["wall_M10"]:
                s -= cyl_y(hx, hz, 10.5, sd * (a["y_wall"] - 40), sd * (a["y_wall"] + 10))
    return s


HATCHES = [(-1120.0, -160.0), (-1720.0, -1330.0)]   # tank-bay deck hatch, boom access hatch (x ranges)
HATCH_HWS = [200.0, 140.0]
HATCH_Z = 1000.0
HATCH_HW = 235.0
HATCH_LAND = 30.0


def deck_hatch(i):
    """ST-C03 tank-bay structural deck hatch (flush, same sandwich as the rear deck) on an internal 3 mm doubler land,
    M6 at 60 mm pitch. ST-C04 engine-bay structural lid: raised tray (sandwich 22 mm) that clears the turbine flanges
    (z 920), bolted to the deck land; closes the rear torsion box under the cosmetic engine cover."""
    x0, x1 = HATCHES[i]
    hw = HATCH_HWS[i]
    ring_o = rr_prism_z((x0 + x1) / 2, 0, x1 - x0 + 2 * HATCH_LAND, 2 * hw + 2 * HATCH_LAND, 60 + HATCH_LAND, HATCH_Z - 20, 1500)
    ring_i = rr_prism_z((x0 + x1) / 2, 0, x1 - x0 - 2 * HATCH_LAND, 2 * hw - 2 * HATCH_LAND, max(60 - HATCH_LAND, 10), HATCH_Z - 60, 1500)
    doubler = (iml(C.WALL_REAR) - iml(C.WALL_REAR + 3.0)) & (ring_o - ring_i)
    pts = fastener_ring((x0 + x1) / 2, x1 - x0, 2 * hw, 60.0)
    h = holes_z(pts, 6.6, HATCH_Z - 100, 1400)
    cut = rr_prism_z((x0 + x1) / 2, 0, x1 - x0 - 4, 2 * hw - 4, 58, HATCH_Z, 1500)
    panel = (oml() - iml(C.WALL_REAR)) & cut
    return panel - h, doubler - h, pts


def fastener_ring(xc, L, W, pitch):
    """Points on the hatch edge, 0 mm offset from the cut line (fasteners sit in the 30 mm land)."""
    pts = []
    nx = max(2, int(L // pitch))
    ny = max(2, int(W // pitch))
    for i in range(nx + 1):
        x = xc - L / 2 + 40 + (L - 80) * i / nx
        pts += [(x, W / 2 + 15), (x, -W / 2 - 15)]
    for j in range(1, ny):
        y = -W / 2 + 40 + (W - 80) * j / ny
        pts += [(xc - L / 2 - 15, y), (xc + L / 2 + 15, y)]
    return pts


def bulkhead(name, x, aperture=None, extra_cut=None, mould=None):
    t = C.BH_T[name]
    w = mould if mould is not None else iml_at(x)
    s = iml(w) & slab_x(x - t / 2, x + t / 2)
    if aperture is not None:
        s -= aperture
    if extra_cut is not None:
        s -= extra_cut
    return s


def bulkheads():
    out = {}
    t1 = C.BH_T["BH1"]
    x1 = X["BH1"]
    # BH1: front impact structure bolts (8 x M10 on a 340 x 260 rectangle), pedal-box bolts (4 x M8), harness
    fis_bolts = [(y, C.FIS["z_base"] + z) for y in (-170, 0, 170) for z in (-130, 130) ] + [(-170, C.FIS["z_base"]), (170, C.FIS["z_base"])]
    cut = holes_x(fis_bolts, 10.5, x1 - 40, x1 + 40)
    cut += holes_x([(0, 380)], 40.0, x1 - 40, x1 + 40)      # avionics harness grommet (below the crash-nose flange)
    out["BH1"] = (bulkhead("BH1", x1, extra_cut=cut), dict(holes=dict(M10_FIS=fis_bolts, grommet40=[(0, 380)])))
    # carry-through box webs: leg aperture below the lower cap, 6 x M10 per side for the knuckle pad fitting flanges
    for nm in ("BH2F", "BH2R"):
        x = X[nm]
        zf = zb(x) + C.WALL_CELL
        ap = rr_prism_x(x - 40, x + 40, 0, (zf + 40 + C.CTB_LOWER_CAP_Z - 20) / 2, 300, C.CTB_LOWER_CAP_Z - 20 - zf - 40, 60)
        hwi = wall_hw(x, C.WALL_CELL)
        fl = [(sd * y, z) for sd in (1, -1) for y in (hwi - 110, hwi - 50) for z in (680, 760, 830)]
        cut = holes_x(fl, 10.5, x - 40, x + 40)
        for sd in (1, -1):        # notch at the knuckle (the Ti fitting frames the window)
            cut += box(x - 40, x + 40, sd * (hwi - 20), sd * 600, B.TILT_AXIS_Z - 115, B.TILT_AXIS_Z + 115)
        if nm == "BH2R":   # footwell front: harness pass-through
            cut += holes_x([(0, 700)], 50.0, x - 40, x + 40)
        out[nm] = (bulkhead(nm, x, aperture=ap, extra_cut=cut), dict(holes=dict(M10_pad=fl)))
    # BH3 seat back / firewall / main hoop: shoulder-harness anchors, hoop foot bolts, tank front mount, grommets
    x3 = X["BH3"]
    sh = [(sd * C.HARNESS_ANCHORS["shoulder"][1], C.HARNESS_ANCHORS["shoulder"][2]) for sd in (1, -1)]
    hoop = [(sd * y, z) for sd in (1, -1) for y in (C.HOOP_FOOT_HW - 50, C.HOOP_FOOT_HW, C.HOOP_FOOT_HW + 50)
            for z in (C.HOOP_FOOT_Z - 170, C.HOOP_FOOT_Z - 70)]
    tank = [(y, B.H2_TANK_Z + z) for y in (-55, 55) for z in (-55, 55)]
    grom = [(sd * 150, 260) for sd in (1, -1)]
    cut = holes_x(sh, 12.5, x3 - 40, x3 + 40) + holes_x(hoop, 10.5, x3 - 40, x3 + 40) + holes_x(tank, 10.5, x3 - 40, x3 + 40)
    cut += holes_x(grom, 50.0, x3 - 40, x3 + 40)
    out["BH3"] = (bulkhead("BH3", x3, extra_cut=cut, mould=C.WALL_CELL),
                  dict(holes=dict(M12_shoulder=sh, M10_hoop=hoop, M10_tank=tank, grommet50=grom)))
    # FR1 tank-bay U-frame (open at the bottom over the battery)
    xf = C.X_FR1
    ap = rr_prism_x(xf - 40, xf + 40, 0, 600, 560, 760, 80)
    strap = [(sd * 290, 980) for sd in (1, -1)]
    import wing_model as WGM
    att = {a["frame"]: a for a in WGM.attach_points()}
    web1 = [(sd * y, z) for sd in (1, -1) for y, z in att["FR1"]["web_M8"]]
    out["FR1"] = (bulkhead("FR1", xf, aperture=ap, extra_cut=holes_x(strap, 8.5, xf - 40, xf + 40) + holes_x(web1, 8.4, xf - 40, xf + 40)),
                  dict(holes=dict(M8_strap=strap, M8_wing_angle=web1)))
    # FR-W [ECO-D10] wing-attach U-frame: tank aperture open to the deck (parachute bay above), deep lower band
    xw = C.X_FRW
    ap = rr_prism_x(xw - 40, xw + 40, 0, 1060.0, 460, 1080, 80)
    webw = [(sd * y, z) for sd in (1, -1) for y, z in att["FR-W"]["web_M8"]]
    out["FRW"] = (bulkhead("FRW", xw, aperture=ap, extra_cut=holes_x(webw, 8.4, xw - 40, xw + 40)), dict(holes=dict(M8_wing_angle=webw)))
    # BH4: tank rear (sliding) mount, rear gear pick-ups below, 2 x 120 HV/coolant pass-throughs
    x4 = X["BH4"]
    tank = [(y, B.H2_TANK_Z + z) for y in (-55, 55) for z in (-55, 55)]
    pas = [(sd * 190, 1000) for sd in (1, -1)]
    cut = holes_x(tank, 10.5, x4 - 40, x4 + 40) + holes_x(pas, 80.0, x4 - 40, x4 + 40)
    out["BH4"] = (bulkhead("BH4", x4, extra_cut=cut), dict(holes=dict(M10_tank=tank, pass80=pas)))
    # rear carry-through U-frames: full web below the keel-box cap, side strips above, open over the turbogenerator
    for nm in ("BH5F", "BH5R"):
        x = X[nm]
        zr = B.TILT_AXIS_Z_R
        ap = cyl_x(0, 1075.0, 60.0, x - 40, x + 40)          # systems pass-through above the spine
        hwi = wall_hw(x, C.WALL_REAR)
        fl = [(sd * (hwi - 45.0), z) for sd in (1, -1) for z in (zr - 50, zr + 50)]
        cut = holes_x(fl, 10.5, x - 40, x + 40)
        for sd in (1, -1):
            cut += box(x - 40, x + 40, sd * (hwi - 20), sd * 600, zr - 85, zr + 85)
        out[nm] = (bulkhead(nm, x, aperture=ap, extra_cut=cut), dict(holes=dict(M10_pad=fl)))
    # BH6: exhaust ring, turbine rear mount (6 x M10 on PCD 500)
    x6 = X["BH6"]
    ap = cyl_x(0, 975.0, 90.0, x6 - 40, x6 + 40)            # lightening / systems hole
    tm = [(sd * 45.0, z) for sd in (1, -1) for z in (905.0, 1045.0)]     # fin spar root fitting, 4 x M10
    out["BH6"] = (bulkhead("BH6", x6, aperture=ap, extra_cut=holes_x(tm, 10.5, x6 - 40, x6 + 40)), dict(holes=dict(M10_fin=tm)))
    return out


def ctb_caps():
    """Lower caps of the two carry-through boxes: 8 mm solid CFRP plates between the webs (front: over the legs)."""
    out = {}
    for nm, (xa, xb), z in (("CTB-F cap", (X["BH2R"], X["BH2F"]), C.CTB_LOWER_CAP_Z), ("CTB-R cap", (X["BH5R"], X["BH5F"]), C.CTB_REAR_CAP_Z)):
        x0, x1 = xa + C.BH_T["BH2R"] / 2, xb - C.BH_T["BH2F"] / 2
        p = iml(iml_at((x0 + x1) / 2)) & box(x0, x1, -500, 500, z, z + 8)
        bb = p.bounding_box()
        ym = min(bb.max.Y, -bb.min.Y) - 45.0
        n = max(2, int(2 * ym // 80) + 1)
        ys = [-ym + i * 2 * ym / (n - 1) for i in range(n)]
        pts = [(xx, yy) for xx in (x0 + 15.0, x1 - 15.0) for yy in ys]      # M6 to the Ti web angles, both webs
        p -= holes_z(pts, 6.6, z - 5, z + 13)
        out[nm] = p
    return out


def floor_beam():
    """ST-C18: floor cross-beam under the seat (front skid struts + lap anchors), CFRP top-hat 70 high."""
    x = C.X_FLOOR_BEAM
    w = C.WALL_CELL
    zf = zb(x) + w
    beam = (iml(w) & box(x - 40, x + 40, -460, 460, zf - 5, zf + 70))
    beam -= box(x - 30, x + 30, -360, 360, zf + 5, zf + 62)          # open top-hat interior (lightening)
    return beam


def hardpoint_fittings():
    """ST-C41: Ti-6Al-4V machined knuckle-pad fittings, one per duct: pad plate in the XZ plane (8 x M12 on PCD 190 for
    the knuckle pad, bore 130 for the spine/actuator output) with two flanges bolted to the box webs (3 x M10 each)."""
    out = {}
    pad = C.KNUCKLE_PAD
    for d in B.DUCTS:
        sx = 1 if B.DUCT_X[d] > 0 else -1
        sy = 1 if B.DUCT_Y[d] > 0 else -1
        xc = C.X_CTB_F if sx > 0 else C.X_CTB_R
        xa, xb = (X["BH2R"], X["BH2F"]) if sx > 0 else (X["BH5R"], X["BH5F"])
        xi0, xi1 = xa + 15 + 1, xb - 15 - 1         # web faces
        wl = iml_at(xc)
        hwi = wall_hw(xc, wl)
        y_out = hwi + 5.0
        zc = tilt_z(sx)
        za, zb_ = (zc - 120, zc + 105) if sx > 0 else (zc - 82, zc + 82)
        # conformal 12 mm pad plate bonded + bolted to the inner skin
        plate = (iml(wl) - iml(wl + 12.0)) & box(xi0, xi1, sy * (hwi - 150.0), sy * (hwi + 120.0), za, zb_)
        yi = hwi - 140.0
        fl = box(xi0, xi0 + 12, sy * yi, sy * y_out, za, zb_) + box(xi1 - 12, xi1, sy * yi, sy * y_out, za, zb_)
        rib = box(xi0, xi1, sy * yi, sy * (y_out - 12), zb_ - 12, zb_)            # top rib ties the flanges
        f = plate + fl + rib
        try:
            f = fillet(f.edges().filter_by(Axis.Y), 3.0)
        except Exception:
            pass
        f -= cyl_y(xc, zc, 130.0 if sx > 0 else 100.0, -1000, 1000)
        pcd = 95.0 if sx > 0 else 72.0            # rear: 8 x M12 on PCD 144 (boom pad 164 tall)
        bolts = [(xc + pcd * math.cos(math.radians(a)), zc + pcd * math.sin(math.radians(a))) for a in range(0, 360, 45)]
        f -= holes_y(bolts, 13.0, -1000, 1000)
        fl_holes = ([(sy * y, z) for y in (hwi - 110, hwi - 50) for z in (680, 760, 830)] if sx > 0 else
                    [(sy * (hwi - 45.0), z) for z in (zc - 50, zc + 50)])
        f -= holes_x(fl_holes, 10.5, xi0 - 5, xi1 + 5)
        f = f & iml(iml_at(xc))          # never proud of the inner skin
        out[d] = (f, dict(bolts_M12=bolts, flange_M10=fl_holes))
    return out


def main_hoop():
    """ST-C21 main roll hoop (Ti-6Al-4V tube, follows the canopy/dorsal section at BH3 45 mm inside) and ST-C22 braces."""
    od, wall = C.HOOP_TUBE
    x = C.HOOP_X
    a = C.HOOP_FOOT_HW
    zt = C.HOOP_TOP_Z - od / 2
    # A-frame hoop (rev C calc: an arch would see crown bending; straight legs carry the rollover load axially):
    # straight legs from the feet to a 60 mm radius crown
    rc = 60.0
    ang = math.atan2(zt - C.HOOP_FOOT_Z, a)                 # leg angle above horizontal
    yk = rc * math.sin(ang)                                 # tangent point of the crown arc
    zk = zt - rc + rc * math.cos(ang)
    pts = [(x, a, C.HOOP_FOOT_Z), (x, yk + (a - yk) * 0.5, C.HOOP_FOOT_Z + (zk - C.HOOP_FOOT_Z) * 0.5), (x, yk, zk)]
    for i in range(1, 6):
        t = ang + (math.pi - 2 * ang) * i / 6
        pts.append((x, rc * math.cos(t), zt - rc + rc * math.sin(t)))
    pts += [(x, -yk, zk), (x, -(yk + (a - yk) * 0.5), C.HOOP_FOOT_Z + (zk - C.HOOP_FOOT_Z) * 0.5), (x, -a, C.HOOP_FOOT_Z)]
    n = len(pts) - 1
    hoop = tube_path(pts, od, wall)
    # foot fittings (Ti, machined): block bolted to BH3 (4 x M10 horizontal) and bonded to the deck
    feet = None
    for sy in (1, -1):
        f = rbox(x - 30, x + 40, sy * (a - 45), sy * (a + 45), C.HOOP_FOOT_Z - 55, C.HOOP_FOOT_Z + 10, 6)
        xd = x + C.BH_T["BH3"] / 2                               # 8 mm Ti doubler plate on the BH3 front face, 250 tall
        f += box(xd, xd + 8, sy * (a - 80), sy * (a + 80), C.HOOP_FOOT_Z - 250, C.HOOP_FOOT_Z - 40)
        f -= cyl_z(x, sy * a, od - 2, C.HOOP_FOOT_Z - 25, C.HOOP_FOOT_Z + 20)      # socket for the hoop leg
        f -= holes_x([(sy * yy, zz) for yy in (a - 50, a, a + 50) for zz in (C.HOOP_FOOT_Z - 170, C.HOOP_FOOT_Z - 70)], 10.5, x - 50, x + 60)
        feet = f if feet is None else feet + f
    # braces: from the hoop at 75 % height to the FR1 deck corners
    bod, bw = C.BRACE_TUBE
    braces = None
    for sy in (1, -1):
        p0 = (x, sy * 30.0, zt - 6.0)          # braces leave the crown
        p1 = C.BRACE_FOOT
        b_ = tube_path([p0, (p1[0], sy * p1[1], p1[2])], bod, bw)
        braces = b_ if braces is None else braces + b_
    bfeet = None
    for sy in (1, -1):
        bx, by, bz = C.BRACE_FOOT
        f = rbox(bx - 70, bx + 70, sy * (by - 38), sy * (by + 38), bz - 40, bz + 8, 6)
        f -= holes_z([(bx + dx, sy * (by + dy)) for dx in (-50, 0, 50) for dy in (-20, 20)], 10.5, bz - 60, bz + 20)
        bfeet = f if bfeet is None else bfeet + f
    return hoop, feet, braces, bfeet, pts


def front_roll_structure():
    """ST-C24: front roll structure - Ti-6Al-4V arch bonded and bolted into the deck over the front box (STA 1550),
    top at FRONT_HOOP_Z, ends in the box webs."""
    od, wall = 38.1, 2.11
    x = C.X_CTB_F
    pts = []
    a = 200.0
    zdeck = 700.0
    for i in range(11):
        t = math.pi * i / 10
        c, s_ = math.cos(t), math.sin(t)
        pts.append((x, a * c, zdeck - 25 + (C.FRONT_HOOP_Z - od / 2 - zdeck + 25) * s_))
    return tube_path(pts, od, wall), pts


SILL_PHOTO = [(142.0, 1157.0), (599.0, 1005.0), (1005.0, 934.0), (1410.0, 913.0)]   # glass lower edge (reference photo)
if getattr(C, "REV_D6", False):        # ECO-D24: glass line follows the raised canopy rear
    import revd_shape as _S
    SILL_PHOTO = [(x, z + (_S.hump_d6(x) if _S.D6 else 0.0)) for x, z in SILL_PHOTO]


def canopy_parts():
    """Rev D canopy = the shell above the cockpit rim inside the opening (one forward-hinged unit):
    ST-C31 PC transparency (the reference-photo glass, above the glass line), ST-C32 CFRP canopy hood/frame (rest of the
    opening part, sandwich-free 3 mm skin + 36 x 22 frame bows), ST-C35 sidepod fairings (non-structural, OML outside
    the tub)."""
    cut = cockpit_cutter(-3.0)
    o = oml()
    shell = (o - iml(C.CANOPY_T)) & cut
    xs = [p[0] for p in SILL_PHOTO]
    pts = [(xs[0] - 200, 2000.0)] + [(x, z) for x, z in SILL_PHOTO] + [(xs[-1] + 200, SILL_PHOTO[-1][1]), (xs[-1] + 200, 2000.0)]
    w = Polyline(*[(x, 0, z) for x, z in pts], close=True)
    glass_zone = extrude(make_face(w), amount=700.0, both=True, dir=(0, 1, 0))
    transp = shell & glass_zone
    hood = ((o - iml(3.0)) & cut) - glass_zone
    pods = oml_full() - o
    pods = pods - RB.body_ruled(3.0)
    return transp, hood, pods, SILL_PHOTO


def surface_z(x, y, z_lo=300.0, z_hi=1400.0):
    """Height of the outer mould line above (x, y), by bisection on the full OML."""
    from build123d import Vector
    o = oml_full()
    for _ in range(24):
        zm = 0.5 * (z_lo + z_hi)
        if o.is_inside(Vector(x, y, zm)):
            z_lo = zm
        else:
            z_hi = zm
    return z_lo


def canopy_hardware(frame_st):
    """ST-C33 hinge brackets (Ti, 2) at the forward hinge line, ST-C34 shoot-bolt latch receivers (4)."""
    hx, _, hz = C.CANOPY_HINGE
    hinges = None
    for sy in (1, -1):
        y = sy * C.CANOPY_HINGE_Y
        b_ = rbox(hx - 45, hx + 35, y - 14, y + 14, hz - 45, hz + 18, 4)
        b_ -= cyl_y(hx, hz, 8.0, y - 30, y + 30)                     # 5/16 in ball-lock jettison pin
        b_ -= holes_z([(hx - 30, y), (hx + 20, y)], 6.6, hz - 60, hz)
        hinges = b_ if hinges is None else hinges + b_
    latches = None
    for x in C.CANOPY_LATCH_X:
        hw = C.COCKPIT_HW + 22
        # receiver top sits 4 mm under the local sill skin (lowest of the block's outboard corners)
        zs = min(surface_z(xx, hw + 12) for xx in (x - 30, x + 30)) - 4
        zs = min(zs, C.CANOPY_SILL_Z)
        for sy in (1, -1):
            r_ = rbox(x - 30, x + 30, sy * (hw - 12), sy * (hw + 12), zs - 42, zs, 4)
            r_ -= cyl_x(sy * hw, zs - 20, 10.2, x - 40, x + 40)
            latches = r_ if latches is None else latches + r_
    return hinges, latches


def front_impact_structure():
    """ST-C61 removable crash nose: tapered CFRP tube (wall 4) lofted from a rounded-rectangle base on BH1 to the tip,
    with a 10 mm 7075-T7351 base flange (8 x M10 to BH1)."""
    F = C.FIS
    x0 = F["x0"] + C.BH_T["BH1"] / 2 + 10
    secs_o, secs_i = [], []
    n = 5
    for i in range(n + 1):
        f = i / n
        x = x0 + f * (F["x1"] - x0)
        w = F["base"][0] + f * (F["tip"][0] - F["base"][0])
        h = F["base"][1] + f * (F["tip"][1] - F["base"][1])
        zc = F["z_base"] + f * (F["z_tip"] - F["z_base"])
        r = 0.32 * min(w, h)
        for lst, inset in ((secs_o, 0.0), (secs_i, F["wall"])):
            sk = Plane.YZ.offset(x) * RectangleRounded(w - 2 * inset, h - 2 * inset, max(r - inset, 4))
            lst.append(Pos(0, 0, zc) * sk.faces()[0].outer_wire())
    o = M._thru(secs_o)
    ii = M._thru(secs_i)
    tube = o - ii
    flange = rbox(F["x0"] + C.BH_T["BH1"] / 2, x0, -210, 210, F["z_base"] - 170, F["z_base"] + 170, 8)
    # lightening aperture only: the tube wall lands on a full-width face; M10 bolts go in from the BH1 side into
    # floating nut plates riveted on the flange front face (inside the tube)
    flange -= Pos(0, 0, 0) * rr_prism_x(x0 - 30, x0 + 5, 0, F["z_base"], 220.0, 160.0, 30)
    pts = [(y, F["z_base"] + z) for y in (-170, 0, 170) for z in (-130, 130)] + [(-170, F["z_base"]), (170, F["z_base"])]
    flange -= holes_x(pts, 10.5, F["x0"], x0 + 5)
    flange = flange & RB.body_ruled(6)       # outline trimmed 6 mm inside the nose mould line
    return tube, flange


def side_impact_structures():
    """ST-C62 side impact tubes (CFRP, 2 per side, in the sidepod noses) with ST-C63 bonded Ti mounting cups."""
    S = C.SIS
    tubes, cups = None, None
    for sy in (1, -1):
        for z in S["z"]:
            y_wall = wall_hw(S["x"])
            t_ = cyl_y(S["x"], z, S["od"], sy * y_wall, sy * S["y_out"]) - cyl_y(S["x"], z, S["od"] - 2 * S["wall"], sy * y_wall, sy * S["y_out"])
            tubes = t_ if tubes is None else tubes + t_
            c_ = box(S["x"] - 70, S["x"] + 70, sy * y_wall, sy * (y_wall + 6), z - 70, z + 70)
            c_ += cyl_y(S["x"], z, S["od"] + 10.4, sy * y_wall, sy * (y_wall + 46)) - cyl_y(S["x"], z, S["od"] + 0.4, sy * (y_wall + 6), sy * (y_wall + 60))
            c_ -= holes_y([(S["x"] - 50, z - 50), (S["x"] + 50, z - 50), (S["x"] - 50, z + 50), (S["x"] + 50, z + 50)], 8.5, -1000, 1000)
            cups = c_ if cups is None else cups + c_
    return tubes, cups


def anti_intrusion_panels():
    """ST-C64 Zylon/CFRP anti-intrusion panels bonded inside the cockpit side walls."""
    x0, x1 = C.ZYLON_X
    z0, z1 = C.ZYLON_Z
    w = C.WALL_CELL
    layer = (iml(w) - iml(w + C.ZYLON_T)) & box(x0, x1, -1000, 1000, z0, z1)
    side = box(x0, x1, 250, 1000, z0, z1) + box(x0, x1, -1000, -250, z0, z1)
    return layer & side


def seat_and_restraints():
    """ST-C53 moulded CFRP seat shell (fitted to the pilot), ST-C54 EA seat-base pads (Al honeycomb, 4),
    ST-C51 harness anchor fittings (Ti lugs, 6)."""
    hx, _, hz = C.H_POINT
    a = math.radians(C.SEAT_BACK_ANGLE)
    zf = zb(hx) + C.WALL_CELL      # floor inner at the H-point
    pan_z = zf + C.SEAT_EA_STROKE + 12
    pan = Pos(hx + 170, 0, pan_z) * Rot(0, -12, 0) * rbox(-260, 260, -215, 215, 0, 6, 2.5)      # 6 mm CFRP (4 mm + local 6 at the pads)
    back = Pos(hx - 95, 0, pan_z + 10) * Rot(0, -C.SEAT_BACK_ANGLE, 0) * rbox(-2, 2, -215, 215, 0, 760, 1.5)  # 4 mm CFRP shell
    wings = None
    for sy in (1, -1):
        w_ = Pos(hx - 95, 0, pan_z + 10) * Rot(0, -C.SEAT_BACK_ANGLE, 0) * rbox(-5, 70, sy * 205, sy * 215, 80, 620, 3)
        b_ = Pos(hx + 170, 0, pan_z) * Rot(0, -12, 0) * rbox(-220, 220, sy * 205, sy * 215, 0, 85, 3)
        wings = (w_ + b_) if wings is None else wings + w_ + b_
    seat = pan + back + wings
    # EA pads under the pan
    pads = None
    for dx in (0.0, 260.0):
        for sy in (1, -1):
            p_ = box(hx - 32 + dx, hx + 32 + dx, sy * 90, sy * 152, zf, zf + C.SEAT_EA_STROKE)
            pads = p_ if pads is None else pads + p_
    # harness anchors: Ti lugs (eye 12.5 for 7/16 in bolt)
    anchors = None
    pts = []
    for kind, (x, y, z) in C.HARNESS_ANCHORS.items():
        for sy in (1, -1):
            if kind == "shoulder":
                l_ = rbox(x, x + 50, sy * y - 30, sy * y + 30, z - 30, z + 30, 5) - cyl_x(sy * y, z, 12.5, x - 5, x + 60)
                l_ -= cyl_y(x + 35, z, 14.0, sy * y - 40, sy * y + 40)
            else:
                zf2 = zb(x) + C.WALL_CELL
                l_ = rbox(x - 30, x + 30, sy * y - 25, sy * y + 25, zf2, zf2 + 45, 5) - cyl_z(x, sy * y, 12.5, zf2 - 40, zf2 + 50)
                l_ -= cyl_y(x, zf2 + 30, 14.0, sy * y - 40, sy * y + 40)
            pts.append((kind, x, sy * y, z))
            anchors = l_ if anchors is None else anchors + l_
    return seat, pads, anchors, pts


PEDAL_X = getattr(C, "PEDAL_X_D6", (1560.0, 1800.0))


def pedal_box():
    """ST-C55 adjustable pedal box: 7075 base rail plate on 4 x M8 floor inserts + BH1, 160 mm of slots, 2 yaw pedals."""
    x0, x1 = PEDAL_X
    zf = zb((x0 + x1) / 2) + C.WALL_CELL + 6.0
    base = rbox(x0, x1, -150, 150, zf, zf + 10, 4)
    for sy in (1, -1):
        base -= rr_prism_z((x0 + x1) / 2 - 10, sy * 110, 170, 9, 4.4, zf - 5, zf + 20)        # adjustment slots
    base -= holes_z([(xx, yy) for xx in (x0 + 25, x1 - 25) for yy in (-125, 125)], 8.5, zf - 5, zf + 20)   # 4 x M8 floor inserts
    pedals = None
    for sy in (1, -1):
        p_ = Pos(x1 - 70, sy * 75, zf + 10) * Rot(0, -25, 0) * rbox(-10, 10, -45, 45, 0, 210, 6)
        pedals = p_ if pedals is None else pedals + p_
    return base, pedals


def gear_fittings():
    """ST-C81 skid-strut pick-up fittings (Ti clevis): 2 under the floor beam, 2 under BH4."""
    out = None
    pts = []
    for x in (C.X_FLOOR_BEAM, C.X_FR1):
        zb = C.zb(x)
        for sy in (1, -1):
            y = sy * 300.0
            f = rbox(x - 50, x + 50, y - 40, y + 40, zb - 45, zb + 2, 5)
            f -= box(x - 12, x + 12, y - 45, y + 45, zb - 50, zb - 18)           # clevis slot
            f -= cyl_x(y, zb - 30, 12.5, x - 60, x + 60)
            f -= holes_z([(x - 35, y - 25), (x + 35, y - 25), (x - 35, y + 25), (x + 35, y + 25)], 8.5, zb - 60, zb + 20)
            pts.append((x, y, zb))
            out = f if out is None else out + f
    return out, pts


def tank_mounts():
    """ST-C71A front FIXED boss mount (7075, cantilever from BH3: takes the 16 g forward crash load into the firewall),
    ST-C71B rear SLIDING boss mount on BH4, ST-C72 two safety straps on FR1."""
    tz = B.H2_TANK_Z
    xf = X["BH3"] - C.BH_T["BH3"] / 2
    front = rbox(B.H2_TANK_X[0] + 10, xf - 12, -55, 55, tz - 55, tz + 55, 5)
    front += box(xf - 12, xf, -80, 80, tz - 80, tz + 80)                             # bolting flange on BH3
    front -= cyl_x(0, tz, 66.0, B.H2_TANK_X[0], B.H2_TANK_X[0] + 60)                 # boss neck clamp bore
    front -= box(B.H2_TANK_X[0] + 60, xf - 20, -47, 47, tz - 47, tz + 47)            # box section, 8 mm walls
    front -= holes_x([(y, tz + z) for y in (-55, 55) for z in (-55, 55)], 10.5, xf - 30, xf + 5)
    xr = X["BH4"] + C.BH_T["BH4"] / 2
    rear = rbox(xr, B.H2_TANK_X[1] - 10, -75, 75, tz - 75, tz + 75, 6)
    rear -= cyl_x(0, tz, 66.0, B.H2_TANK_X[1] - 70, B.H2_TANK_X[1])
    rear -= holes_x([(y, tz + z) for y in (-55, 55) for z in (-55, 55)], 10.5, xr - 5, xr + 30)
    straps = None
    r = B.H2_TANK_D / 2 + 3
    for x in (C.X_FR1 + 30,):
        s_ = cyl_x(0, tz, 2 * r + 6, x - 25, x + 25) - cyl_x(0, tz, 2 * r, x - 30, x + 30)
        s_ &= box(x - 30, x + 30, -400, 400, tz - 40, tz + 400)
        straps = s_
    return front, rear, straps


def battery_box():
    """ST-C73 buffer battery enclosures under the H2 tank, [ECO-D13] split into two modules either side of the FR-W
    lower band (CFRP walls, 2 mm Ti floor / fire barrier), each on 6 x M8 feet. Linked by one HV/LV pass-through."""
    zf = zb(-640.0) + C.WALL_REAR
    b_ = None
    feet = []
    for x0, x1 in ((C.X_FR1 + C.BH_T["FR1"] / 2 + 10, C.X_FRW - C.BH_T["FRW"] / 2 - 10),
                   (C.X_FRW + C.BH_T["FRW"] / 2 + 10, X["BH3"] - C.BH_T["BH3"] / 2 - 10)):
        m = rbox(x0, x1, -190, 190, zf + 2, zf + 190, 10)
        m -= rbox(x0 + 4, x1 - 4, -186, 186, zf + 6, zf + 186, 7)
        for x in (x0 + 40, (x0 + x1) / 2, x1 - 40):
            for sy in (1, -1):
                f = box(x - 20, x + 20, sy * 190, sy * 225, zf, zf + 6)
                f -= cyl_z(x, sy * 210, 8.5, zf - 5, zf + 10)
                m += f
                feet.append((x, sy * 210))
        b_ = m if b_ is None else b_ + m
    return b_, feet


def ea_plank():
    """ST-C65 energy-absorbing plank: Al honeycomb (8.1 pcf, crush 4.2 MPa) under the floor between the skids."""
    x0, x1 = C.EA_PLANK["x"]
    z0 = min(zb(x) for x in range(int(x1), int(x0), 50))
    p = rbox(x1, x0, -C.EA_PLANK["hw"], C.EA_PLANK["hw"], z0 - C.EA_PLANK["t"], z0 + 200, 20)
    lower = oml().moved(Location((0, 0, -C.EA_PLANK["t"])))
    return (p & lower) - oml()


# ------------------------------------------------------------------ assemble
def build(verbose=True):
    parts = {}

    def add(pid, solid, name, qty=1, material="", kind="BUILD", note="", **kw):
        parts[pid] = dict(solid=solid, name=name, qty=qty, material=material, kind=kind, note=note, **kw)
        if verbose:
            v = solid.volume / 1e6 if solid is not None else 0
            print("  %-8s %-48s %8.2f L" % (pid, name, v), flush=True)

    add("ST-C01", survival_cell(), "Survival cell (crew tub), BH1-BH3", material="CFRP prepreg / Al honeycomb sandwich 28 mm",
        lay="cell")
    add("ST-C02", rear_structure(), "Rear structure (tank bay + tail boom)", material="CFRP prepreg / Al honeycomb sandwich 22.8 mm",
        lay="rear")
    for i, pid in enumerate(("ST-C03", "ST-C04")):
        panel, doubler, pts = deck_hatch(i)
        add(pid, panel, "Tank-bay structural deck hatch" if i == 0 else "Tail-boom structural access hatch", material="CFRP / Al honeycomb 22.8 mm",
            fasteners=len(pts), lay="rear")
        add(pid + "D", doubler, ("Tank-bay" if i == 0 else "Boom") + " hatch doubler land", material="CFRP solid laminate 3 mm, Ti nut plates",
            lay="solid")
    nh, nh_pts = nose_hatch()
    add("ST-C05", nh, "Nose structural hatch (avionics access)", material="CFRP / Al honeycomb 28 mm", fasteners=len(nh_pts), lay="cell")
    bh = bulkheads()
    ids = {"BH1": "ST-C11", "BH2F": "ST-C12", "BH2R": "ST-C13", "BH3": "ST-C14", "FR1": "ST-C15", "BH4": "ST-C16",
           "BH5F": "ST-C17", "BH5R": "ST-C19", "BH6": "ST-C20", "FRW": "ST-C15W"}
    names = {"BH1": "BH1 front bulkhead (crash-nose mount)", "BH2F": "BH2F front carry-through web",
             "BH2R": "BH2R footwell bulkhead / carry-through web", "BH3": "BH3 seat-back bulkhead, firewall, hoop base",
             "FR1": "FR1 tank-bay ring frame", "BH4": "BH4 tank-aft / boom-root bulkhead", "BH5F": "FR5F boom carry-through frame",
             "BH5R": "FR5R boom carry-through frame", "BH6": "BH6 boom-end / fin-root frame",
             "FRW": "FR-W wing-attach U-frame (ECO-D10)"}
    for k, (s, info) in bh.items():
        lam = C.LAMINATE[k]
        add(ids[k], s, names[k], material="CFRP %.1f/%.1f + Al HC %.1f mm" % (lam[0], lam[2], lam[1]), x=X.get(k, C.X_FRW if k == "FRW" else C.X_FR1),
            thickness=C.BH_T[k], holes=info["holes"], lay=k)
    caps = ctb_caps()
    add("ST-C18", floor_beam(), "Floor cross-beam (seat / front gear)", material="CFRP solid laminate 5 mm", lay="solid")
    add("ST-C25", caps["CTB-F cap"], "Front carry-through box lower cap", material="CFRP solid laminate 8 mm", lay="solid")
    add("ST-C26", caps["CTB-R cap"], "Rear carry-through box lower cap", material="CFRP solid laminate 8 mm", lay="solid")
    hp = hardpoint_fittings()
    for d, (s, info) in hp.items():
        add("ST-C41-" + d, s, "Duct knuckle-pad fitting " + d, material="Ti-6Al-4V annealed plate 50 mm (machined)", qty=1,
            holes=info, lay="ti")
    hoop, feet, braces, bfeet, hoop_pts = main_hoop()
    add("ST-C21", hoop, "Main roll hoop", material="Ti-6Al-4V tube %.2f x %.2f" % C.HOOP_TUBE, lay="ti", centreline=hoop_pts)
    add("ST-C23", feet, "Main hoop foot fittings (pair)", material="Ti-6Al-4V machined", qty=1, lay="ti")
    add("ST-C22", braces, "Main hoop rear braces (pair)", material="Ti-6Al-4V tube %.2f x %.2f" % C.BRACE_TUBE, lay="ti")
    add("ST-C23B", bfeet, "Brace foot fittings (pair)", material="Ti-6Al-4V machined", lay="ti")
    fr, fr_pts = front_roll_structure()
    add("ST-C24", fr, "Front roll structure arch", material="Ti-6Al-4V tube 38.10 x 2.11", lay="ti", centreline=fr_pts)
    transp, frame, pods, cst = canopy_parts()
    add("ST-C31", transp, "Canopy transparency", material="Polycarbonate 10 mm, hard-coated", lay="pc")
    add("ST-C32", frame, "Canopy hood and frame", material="CFRP prepreg 3 mm skin + 36 x 22 box bows", lay="skin")
    add("ST-C35", pods, "Sidepod fairings (pair)", material="CFRP 3 mm, non-structural", lay="skin")
    hinges, latches = canopy_hardware(cst)
    add("ST-C33", hinges, "Canopy hinge brackets (pair)", material="Ti-6Al-4V machined", lay="ti")
    add("ST-C34", latches, "Canopy latch receivers (4)", material="Ti-6Al-4V machined", lay="ti")
    fis, fis_fl = front_impact_structure()
    add("ST-C61", fis, "Front impact structure (crash nose)", material="CFRP crush tube, wall %.1f mm" % C.FIS["wall"], lay="solid")
    add("ST-C61F", fis_fl, "Crash-nose base flange", material="7075-T7351 plate 10 mm", lay="al")
    sis, cups = side_impact_structures()
    add("ST-C62", sis, "Side impact tubes (4)", material="CFRP crush tube 90 x 3.2", lay="solid")
    add("ST-C63", cups, "Side impact tube cups (4)", material="Ti-6Al-4V machined", lay="ti")
    add("ST-C64", anti_intrusion_panels(), "Anti-intrusion side panels (pair)", material="Zylon/CFRP 6.2 mm", lay="zylon")
    if getattr(C, "REV_D6", False):
        # rev D.6 (ECO-D24): bought RECARO full bucket on a stroking EA cradle; shoulder anchors stay on BH3
        sys.path.insert(0, os.path.join(HERE, "seat_d6"))
        import seat_model as SM
        _seat, _pads, anchors, anc_pts = seat_and_restraints()
        sh = None
        for kind, (x, y, z) in C.HARNESS_ANCHORS.items():
            if kind != "shoulder":
                continue
            for sy in (1, -1):
                l_ = rbox(x, x + 34, sy * y - 30, sy * y + 30, z - 30, z + 30, 5) - cyl_x(sy * y, z, 12.5, x - 5, x + 60)
                l_ -= cyl_y(x + 21, z, 14.0, sy * y - 40, sy * y + 40)     # D.6: lug shortened 16 (seat back clears it over the full stroke)
                sh = l_ if sh is None else sh + l_
        add("ST-C53R", SM.recaro_envelope(), "RECARO FIA full-bucket seat (bought, envelope)", material="Bought: RECARO RS-G, FIA 8855-1999",
            kind="BUY", lay="seat", mass_fixed=4.6)
        for pid, (sol, info) in SM.cradle().items():
            add(pid, sol, info["name"], material=info["material"], lay=info["lay"])
        pp = SM.posts()
        add("ST-C58", pp["posts"][0], pp["posts"][1]["name"], material=pp["posts"][1]["material"], lay="ti")
        add("ST-C59", pp["tops"][0], pp["tops"][1]["name"], material=pp["tops"][1]["material"], lay="al")
        add("ST-C60", pp["bases"][0], pp["bases"][1]["name"], material=pp["bases"][1]["material"], lay="ti")
        add("ST-C54B", pp["carts"][0], pp["carts"][1]["name"], material=pp["carts"][1]["material"], lay="hc")
        add("ST-C51", sh, "Shoulder-harness anchor lugs (2, on BH3)", material="Ti-6Al-4V machined", lay="ti",
            anchors=[p for p in anc_pts if p[0] == "shoulder"])
    else:
        seat, pads, anchors, anc_pts = seat_and_restraints()
        add("ST-C53", seat, "Moulded seat shell (fitted)", material="CFRP 4-6 mm", lay="solid")
        add("ST-C54", pads, "EA seat-base crush pads (4)", material="Al honeycomb 5052 3.1 pcf, pre-crushed", lay="hc")
        add("ST-C51", anchors, "Harness anchor lugs (6)", material="Ti-6Al-4V machined", lay="ti", anchors=anc_pts)
    pb, pedals = pedal_box()
    add("ST-C55", pb, "Pedal-box base rail plate", material="7075-T7351 plate 10 mm", lay="al")
    add("ST-C56", pedals, "Yaw pedals (pair)", material="7075-T7351 machined", lay="al")
    gf, gpts = gear_fittings()
    add("ST-C81", gf, "Skid-strut pick-up fittings (4)", material="Ti-6Al-4V machined", lay="ti", points=gpts)
    tf, tr, ts = tank_mounts()
    add("ST-C71A", tf, "H2 tank front FIXED boss mount", material="7075-T7351 machined", lay="al")
    add("ST-C71B", tr, "H2 tank rear SLIDING boss mount", material="7075-T7351 machined, PTFE-lined", lay="al")
    add("ST-C72", ts, "H2 tank safety strap", material="Ti-6Al-4V strip 50 x 3 + EPDM liner", lay="ti")
    bb, feet_b = battery_box()
    add("ST-C73", bb, "Buffer battery enclosures (2 modules, ECO-D13)", material="CFRP 4 mm walls, Ti 2 mm floor", lay="solid", feet=feet_b)
    add("ST-C65", ea_plank(), "EA crush plank", material="Al honeycomb 5052 8.1 pcf + 1 mm CFRP skins", lay="hc")
    return parts


DENS = {  # effective density g/cm3 by layup tag (sandwich averaged over the modelled thickness)
    "cell": (2.4 * 1.55 + 1.6 * 1.55 + 24 * 0.05) / 28.0 * 1.20,      # +20 % ply drops, inserts, adhesive, doublers
    "rear": (1.6 * 1.55 + 1.2 * 1.55 + 20 * 0.05) / 22.8 * 1.20,
    "solid": 1.55, "frame": 1.55 * 0.30, "seat": 0.0, "ti": 4.43, "al": 2.81, "pc": 1.20, "skin": 1.55, "zylon": 1.45, "hc": 0.13,
}


def lay_density(p):
    lay = p.get("lay", "solid")
    if lay in DENS:
        return DENS[lay]
    lam = C.LAMINATE.get(lay)
    if lam:
        t = sum(lam)
        return (lam[0] * 1.55 + lam[2] * 1.55 + lam[1] * 0.05) / t * 1.15
    return 1.55


def export(parts):
    os.makedirs(STEP_DIR, exist_ok=True)
    os.makedirs(STL_DIR, exist_ok=True)
    meta = {}
    shapes = []
    for pid, p in parts.items():
        s = p["solid"]
        fn = pid + "_" + "".join(ch if ch.isalnum() else "-" for ch in p["name"])[:40].strip("-")
        export_step(s, os.path.join(STEP_DIR, fn + "_mm.step"))
        try:
            export_stl(s, os.path.join(STL_DIR, pid + ".stl"), tolerance=0.4, angular_tolerance=0.3)
        except Exception as e:
            print("stl fail", pid, e)
        bb = s.bounding_box()
        rho = lay_density(p)
        vol = s.volume
        meta[pid] = dict(name=p["name"], qty=p["qty"], material=p["material"], kind=p["kind"], step=fn + "_mm.step",
                         volume_cm3=round(vol / 1000, 1), density=round(rho, 3),
                         mass_kg=p.get("mass_fixed", round(vol / 1000 * rho / 1000, 2)),
                         bbox=[[round(v, 1) for v in (bb.min.X, bb.min.Y, bb.min.Z)], [round(v, 1) for v in (bb.max.X, bb.max.Y, bb.max.Z)]],
                         cg=[round(v, 1) for v in tuple(s.center())],
                         **{k: v for k, v in p.items() if k in ("holes", "x", "thickness", "anchors", "points", "feet", "fasteners", "centreline")})
        shapes.append(s)
    export_step(Compound(children=shapes), os.path.join(STEP_DIR, "HX1D-CHASSIS-ASM_mm.step"))
    json.dump(meta, open(os.path.join(OUT, "parts.json"), "w"), indent=1, default=lambda o: list(o) if isinstance(o, tuple) else str(o))
    tot = sum(m["mass_kg"] for m in meta.values())
    print("chassis mass (structure + fittings, excl. seat foam/paint): %.1f kg" % tot)
    return meta


if __name__ == "__main__":
    import time
    t0 = time.time()
    P = build()
    print("built in %.0f s" % (time.time() - t0))
    export(P)
    print("exported in %.0f s" % (time.time() - t0))
