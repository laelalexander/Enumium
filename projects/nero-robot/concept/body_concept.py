"""Nero Robot rev C - full-body concept model and renders (Blender / bpy).

    python body_concept.py [--samples 128] [--views front,three_quarter,side,back,layout] [--res 1200x1800]

Builds the styled body around layout.json (true scale, real actuator envelopes) and renders studio views to renders/.
The shells here are the styling master for Phase 5 (Class-A surfaces + moulds); precision parts stay in the
parametric CAD. Saves nero_body_concept.blend next to the renders.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
LAY = json.loads((HERE / "layout.json").read_text())
LV, LN = LAY["levels"], LAY["lengths"]
OUT = HERE / "renders"

# ------------------------------------------------------------------ scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    return sc

def mat(name, base, rough=0.35, metal=0.0, coat=0.0, emit=None, estr=0.0, sheen=0.0, alpha=1.0, trans=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*base, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.08
    p.inputs["Sheen Weight"].default_value = sheen
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = estr
    if trans:
        p.inputs["Transmission Weight"].default_value = trans
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    return m

M = {}
def materials():
    M["shell"] = mat("Nero satin white (PA12/PC-ABS shell, painted)", (0.80, 0.80, 0.79), rough=0.42, coat=0.15)
    M["shell2"] = mat("Nero graphite (flanks, inner limbs)", (0.028, 0.03, 0.033), rough=0.5, coat=0.1)
    M["joint"] = mat("Anthracite satin (actuator housings)", (0.045, 0.048, 0.052), rough=0.38, metal=0.6)
    M["metal"] = mat("Machined 7075 (bead blast)", (0.62, 0.63, 0.64), rough=0.42, metal=1.0)
    M["knit"] = mat("Dark technical knit (joint covers)", (0.03, 0.032, 0.035), rough=0.85, sheen=0.6)
    M["rubber"] = mat("Sole rubber", (0.02, 0.02, 0.02), rough=0.75)
    M["visor"] = mat("Visor smoked glass", (0.006, 0.007, 0.009), rough=0.12, coat=1.0)
    M["skin"] = mat("Tactile skin (palm, finger pads)", (0.06, 0.062, 0.066), rough=0.7)
    M["light"] = mat("Status light", (0.6, 0.85, 1.0), emit=(0.55, 0.85, 1.0), estr=3.0)
    M["floor"] = mat("Studio cyc", (0.16, 0.165, 0.175), rough=0.55)
    M["xray"] = mat("Shell x-ray", (0.8, 0.85, 0.9), rough=0.1, trans=0.0, alpha=0.12)
    for k, col in (("act_S", (0.95, 0.65, 0.1)), ("act_M", (0.2, 0.6, 1.0)), ("act_L", (0.35, 0.85, 0.35)),
                   ("act_XL", (0.85, 0.3, 0.85)), ("act_XXL", (0.95, 0.25, 0.2)), ("batt", (0.2, 0.9, 0.8)),
                   ("cpu", (1.0, 0.9, 0.2))):
        M[k] = mat(k, col, rough=0.4)

COLL = {}
def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
        COLL[name] = c
    return COLL[name]

def link(ob, group):
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll(group).objects.link(ob)
    return ob

def smooth(ob, levels=2, crease=None):
    for p in ob.data.polygons:
        p.use_smooth = True
    md = ob.modifiers.new("subd", "SUBSURF")
    md.levels, md.render_levels = 1, levels
    return ob

# ------------------------------------------------------------------ geometry helpers
def superellipse(w, d, n, k=32, cx=0.0, cy=0.0):
    pts = []
    for i in range(k):
        a = 2 * math.pi * i / k
        c, s = math.cos(a), math.sin(a)
        x = d * math.copysign(abs(c) ** (2 / n), c) + cx
        y = w * math.copysign(abs(s) ** (2 / n), s) + cy
        pts.append((x, y))
    return pts

WALL = 0.004   # shell wall + clearance around every actuator envelope, m
FIT_LOG = []

def _acts():
    out = []
    for j in LAY["joints"]:
        if "od_mm" in j:
            od = j["od_mm"] / 1000
            out.append((j["name"], Vector(j["at"]), Vector(j["axis"]).normalized(), od / 2, j["len_mm"] / 1000))
    for key in ("battery", "compute"):
        b = LAY["packaging"][key]
        out.append((key, Vector(b["centre"]), None, Vector(b["box_m"]) / 2, None))
    return out
ACTS = None

def _ring_at(rings, t):
    if t < rings[0][0] or t > rings[-1][0]:
        return None
    for a, b in zip(rings, rings[1:]):
        if a[0] <= t <= b[0]:
            f = 0 if b[0] == a[0] else (t - a[0]) / (b[0] - a[0])
            return [a[i] + (b[i] - a[i]) * f for i in range(6)]

def _extent(act, t):
    """Half-extents (x0, x1, y0, y1) of an actuator envelope cut at height t, or None."""
    name, c, ax, r, L = act
    if ax is None:                                  # box
        if abs(t - c.z) > r.z:
            return None
        return (c.x - r.x, c.x + r.x, c.y - r.y, c.y + r.y)
    dz = t - c.z
    if abs(ax.z) > 0.9:                             # vertical cylinder: its slice is a circle
        if abs(dz) > L / 2:
            return None
        return ("circle", c.x, c.y, r)
    if abs(dz) >= r:
        return None
    ch = math.sqrt(r * r - dz * dz)
    # real housings carry a CH end chamfer (end cap / flange is smaller than the body), so the section is an octagon
    if abs(ax.y) > 0.9:
        return ("oct", c.x, c.y, ch, L / 2)
    return ("oct", c.x, c.y, L / 2, ch)

CH = 0.008

def _pts(e):
    """Outline points (x, y) of a section from _extent, grown by WALL."""
    if e[0] == "circle":
        return [(e[1] + (e[3] + WALL) * math.cos(a_), e[2] + (e[3] + WALL) * math.sin(a_)) for a_ in [i * math.pi / 12 for i in range(24)]]
    if e[0] == "oct":
        _, x0, y0, hx, hy = e
        hx, hy = hx + WALL, hy + WALL
        c = min(CH, hx * 0.4, hy * 0.4)
        return [(x0 + sx * a, y0 + sy * b) for sx in (1, -1) for sy in (1, -1) for a, b in ((hx, hy - c), (hx - c, hy))]
    return [(X, Y) for X in (e[0] - WALL, e[1] + WALL) for Y in (e[2] - WALL, e[3] + WALL)]

def fit_rings(name, rings):
    """Grow each ring (keeping its shape) so every actuator whose centre lies inside this shell is wrapped with WALL."""
    global ACTS
    ACTS = ACTS or _acts()
    if rings[0][0] > rings[-1][0]:
        return fit_rings(name, rings[::-1])[::-1]
    mine = []
    for a in ACTS:
        if name.startswith("head") and a[0].startswith("neck"):
            continue
        if any(name.startswith(k) and any(a[0].startswith(x) for x in v) for k, v in FIT_EXCLUDE.items()):
            continue          # wrapped by the neighbouring shell (overlap zone)          # neck drives sit in their own housing; the battery's back face is the swap door
        rg = _ring_at(rings, a[1].z)
        if rg is None:
            continue
        t, w, d, n, cx, cy = rg
        q = (abs(a[1].x - cx) / d) ** n + (abs(a[1].y - cy) / w) ** n
        if q <= 1.0:
            mine.append(a)
    if not mine:
        return rings
    lo, hi = rings[0][0], rings[-1][0]
    ts = sorted({r[0] for r in rings} | {lo + (hi - lo) * i / max(1, int((hi - lo) / 0.01)) for i in range(int((hi - lo) / 0.01) + 1)})
    base, fs, P = [], [], []
    for t in ts:
        t_, w, d, n, cx, cy = _ring_at(rings, t)
        f = 1.0
        pn = []
        for a in mine:
            e = _extent(a, t)
            if e is None:
                continue
            pts = _pts(e)
            for X, Y in pts:
                f = max(f, ((abs(X - cx) / d) ** n + (abs(Y - cy) / w) ** n) ** (1 / n))
                pn.append((abs(X - cx) / d, abs(Y - cy) / w, n))
        base.append((t, w, d, n, cx, cy)); fs.append(f); P.append(pn)
    # smooth the growth along the limb (no lumps): running max over +-40 mm, then a running mean
    K = 4
    fm = [max(fs[max(0, i - K):i + K + 1]) for i in range(len(fs))]
    fm = [sum(fm[max(0, i - 2):i + 3]) / len(fm[max(0, i - 2):i + 3]) for i in range(len(fm))]
    fm = [max(a, b) for a, b in zip(fm, fs)]
    worst = max(range(len(fs)), key=lambda i: fs[i])
    FIT_LOG.append((name, [a[0] for a in mine], round(fs[worst], 3), round(base[worst][0], 3)))
    if not GROW:
        return rings
    # grow only the designer's own rings (keeps the surface smooth): each takes the worst need in its half-spans
    out = []
    for i, r in enumerate(rings):
        a = (rings[i - 1][0] + r[0]) / 2 if i else r[0]
        b = (rings[i + 1][0] + r[0]) / 2 if i < len(rings) - 1 else r[0]
        pts = [p for k, (t, *_r) in enumerate(base) if a - 1e-9 <= t <= b + 1e-9 for p in P[k]]
        t, w, d, n, cx, cy = r
        if not pts or max(fs[k] for k, (tt, *_r) in enumerate(base) if a - 1e-9 <= tt <= b + 1e-9) <= 1.0:
            out.append(r); continue
        # anisotropic growth: the smallest (depth, width) scale pair that wraps every point, so a limb only
        # grows in the direction the actuator needs
        best = None
        for i_ in range(0, 61):
            for j_ in range(0, 61):
                ka, kb = 1 + 0.02 * i_, 1 + 0.02 * j_
                if best and ka * kb >= best[0]:
                    continue
                if all((x / ka) ** nn + (y / kb) ** nn <= 1.0 for x, y, nn in pts):
                    best = (ka * kb, ka, kb)
        _, ka, kb = best or (0, 2.2, 2.2)
        out.append((t, w * kb * 1.01, d * ka * 1.01, n, cx, cy))
    return out

GROW = True
# shells that overlap: the actuator is wrapped by the other one
FIT_EXCLUDE = {"pelvis": ("hip pitch",), "thigh": ("hip roll", "hip yaw"), "collar": ("neck",)}

def loft(name, rings, mat_, group="body", k=32, frame=None, cap=True, levels=2):
    """rings: list of (t, w, d, n, cx, cy) along local +Z. frame: 4x4 Matrix placing the local frame in the world.
    World-Z shells are grown to wrap the real actuator envelopes they contain (fit_rings)."""
    cap = True
    if frame is None and mat_ in (M["shell"], M["shell2"]) and group == "body":
        rings = fit_rings(name, rings)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    loops = []
    for t, w, d, n, cx, cy in rings:
        loops.append([bm.verts.new((x, y, t)) for x, y in superellipse(w, d, n, k, cx, cy)])
    for a, b in zip(loops, loops[1:]):
        for i in range(k):
            bm.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]))
    if cap:
        for lp, rev in ((loops[0], True), (loops[-1], False)):
            c = bm.verts.new(sum((v.co for v in lp), Vector()) / k)
            for i in range(k):
                f = (lp[i], lp[(i + 1) % k], c)
                bm.faces.new(tuple(reversed(f)) if rev else f)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if frame is not None:
        ob.matrix_world = frame
    ob.data.materials.append(mat_)
    smooth(ob, levels)
    return link(ob, group)

def frame_from(p0, axis, up=(1, 0, 0)):
    z = Vector(axis).normalized()
    x = Vector(up)
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(p0)
    return m

def cyl(name, p, axis, r, h, mat_, group="body", bev=0.003, verts=48, centred=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h)
    ob = bpy.context.object
    ob.name = name
    z = Vector(axis).normalized()
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(z)
    ob.location = Vector(p) if centred else Vector(p) + z * h / 2
    if bev:
        b = ob.modifiers.new("bev", "BEVEL"); b.width = bev; b.segments = 3; b.limit_method = "ANGLE"
    for f in ob.data.polygons:
        f.use_smooth = True
    ob.data.materials.append(mat_)
    try:
        ob.data.shade_auto_smooth(angle=math.radians(35))
    except Exception:
        pass
    return link(ob, group)

def torus(name, p, axis, R, r, mat_, group="body"):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=64, minor_segments=12)
    ob = bpy.context.object; ob.name = name
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    ob.location = p
    for f in ob.data.polygons:
        f.use_smooth = True
    ob.data.materials.append(mat_)
    return link(ob, group)

def capsule(name, p0, p1, r, mat_, group="body"):
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    rings = [(0, r * 0.2, r * 0.2, 2, 0, 0), (r * 0.3, r * 0.85, r * 0.85, 2, 0, 0)] + \
            [(L * f, r, r, 2.2, 0, 0) for f in (0.3, 0.7)] + [(L - r * 0.3, r * 0.85, r * 0.85, 2, 0, 0), (L, r * 0.2, r * 0.2, 2, 0, 0)]
    return loft(name, rings, mat_, group, k=16, frame=frame_from(p0, p1 - p0), levels=2)

def joint_cap(name, p, axis, od, depth, group="body", light=True):
    """Visible actuator end: anthracite housing + machined bezel + status light ring."""
    z = Vector(axis).normalized()
    cyl(name + " housing", p, z, od / 2, depth, M["joint"], group, bev=0.004)
    cyl(name + " bezel", Vector(p) + z * (depth / 2), z, od / 2 * 0.86, 0.004, M["metal"], group, bev=0.0015)
    cyl(name + " cap", Vector(p) + z * (depth / 2 + 0.002), z, od / 2 * 0.62, 0.004, M["joint"], group, bev=0.0015)
    bolts(name, Vector(p) + z * (depth / 2 + 0.004), z, od / 2 * 0.74, 8 if od > 0.06 else 6, 0.0028 if od > 0.06 else 0.002, group)
    if light and od > 0.09:
        torus(name + " light", Vector(p) + z * (depth / 2 + 0.0035), z, od / 2 * 0.53, 0.0009, M["light"], group)

def bolts(name, c, axis, pcd_r, n, rh, group="body"):
    z = Vector(axis).normalized()
    x = (Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((1, 0, 0)))
    x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        cyl(f"{name} screw {i}", c + (x * math.cos(a) + y * math.sin(a)) * pcd_r, z, rh, 0.002, M["metal"], group, bev=0.0006, verts=16)

def two_tone(ob, box_loc, box_size, mat_, name=None):
    """Second colour on part of a shell: the shell intersected with a box, pushed out 0.6 mm."""
    dup = ob.copy(); dup.data = ob.data.copy(); dup.name = name or ob.name + " flank"
    bpy.context.scene.collection.objects.link(dup); link(dup, "body")
    dup.data.materials.clear(); dup.data.materials.append(mat_)
    disp = dup.modifiers.new("push", "DISPLACE"); disp.strength = 0.0006; disp.mid_level = 0.0
    bpy.ops.mesh.primitive_cube_add(size=1, location=box_loc); box = bpy.context.object
    box.scale = box_size; box.name = dup.name + " cutter"; box.hide_render = True; box.hide_viewport = True
    md = dup.modifiers.new("keep", "BOOLEAN"); md.object = box; md.operation = "INTERSECT"; md.solver = "EXACT"
    return dup

def act_dims(j):
    od = j.get("od_mm", 80) / 1000
    return od, od * 0.9

J = {j["name"]: j for j in LAY["joints"]}

# ------------------------------------------------------------------ body
def head():
    hc = LV["head_centre"]
    rings = [(-0.112, 0.024, 0.030, 2.2, 0.016, 0), (-0.102, 0.046, 0.058, 2.4, 0.016, 0), (-0.072, 0.064, 0.082, 2.6, 0.012, 0),
             (-0.02, 0.073, 0.093, 2.7, 0.006, 0), (0.04, 0.074, 0.094, 2.7, -0.002, 0), (0.085, 0.062, 0.082, 2.5, -0.008, 0),
             (0.112, 0.026, 0.036, 2.1, -0.012, 0)]
    loft("head shell", [(t + hc, w, d, n, cx, cy) for t, w, d, n, cx, cy in rings], M["shell"], k=48)
    # face: smoked-glass panel following the head surface 1 mm proud, rounded-rectangle outline
    def ring_at(t):
        for (t0, *a0), (t1, *a1) in zip(rings, rings[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0)
                return [x + (y - x) * f for x, y in zip(a0, a1)]
    zs = [-0.100 + i * 0.0113 for i in range(16)]            # chin to brow
    me = bpy.data.meshes.new("face glass"); bm = bmesh.new(); grid = []
    for i, t in enumerate(zs):
        w, d, n, cx, cy = ring_at(t)
        u = (t - zs[0]) / (zs[-1] - zs[0])
        span = math.radians(28 + 58 * math.sin(math.pi * min(1.0, 0.10 + u * 0.96)) ** 0.4)   # face outline: narrow chin, wide at the eyes, round brow
        row = []
        for j in range(17):
            a = -span + 2 * span * j / 16
            c, si = math.cos(a), math.sin(a)
            x = d * math.copysign(abs(c) ** (2 / n), c) + cx
            y = w * math.copysign(abs(si) ** (2 / n), si) + cy
            nrm = Vector((x - cx, y - cy, 0)).normalized()
            row.append(bm.verts.new((x + nrm.x * 0.0012, y + nrm.y * 0.0012, t + hc)))
        grid.append(row)
    for a, b in zip(grid, grid[1:]):
        for j in range(16):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    bm.to_mesh(me); bm.free()
    face = bpy.data.objects.new("face glass", me); bpy.context.scene.collection.objects.link(face)
    face.data.materials.append(M["visor"]); smooth(face, 2); link(face, "body")
    sol = face.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.0015; sol.offset = 1.0
    # camera windows of the 360 ring (6) on the crown band
    for i in range(6):
        a = math.radians(30 + 60 * i)
        w_, d_, n_, cx_, cy_ = ring_at(0.058)
        c_, si_ = math.cos(a), math.sin(a)
        p = Vector((d_ * math.copysign(abs(c_) ** (2 / n_), c_) + cx_, w_ * math.copysign(abs(si_) ** (2 / n_), si_), hc + 0.058))
        nv = Vector((p.x - cx_, p.y, 0.25)).normalized()
        cyl(f"360 camera {i + 1}", p - nv * 0.0012, nv, 0.0058, 0.003, M["visor"], bev=0.001)
    # ear pods (mic arrays) with light rings
    for s in (1, -1):   # side: mic array grille + status light slit (no false "eye")
        loft(f"side light {'L' if s > 0 else 'R'}", [(hc - 0.035, 0.0015, 0.0025, 2.2, -0.03, s * 0.0722), (hc + 0.02, 0.0015, 0.0025, 2.2, -0.03, s * 0.0722)],
             M["light"], k=16)
    # neck: actuator stack inside a knit sleeve
    nz = LV["neck"]
    for nm in ("neck yaw", "neck pitch"):
        j = J[nm]; od = j["od_mm"] / 1000
        cyl(nm + " housing", j["at"], j["axis"], od / 2 + WALL, od * 0.85 + 0.004, M["joint"], bev=0.004)
    loft("neck sleeve", [(nz - 0.02, 0.045, 0.048, 2, -0.01, 0), (nz + 0.03, 0.040, 0.043, 2, -0.008, 0), (nz + 0.075, 0.042, 0.046, 2, -0.006, 0)],
         M["knit"], k=32, cap=False)

def torso():
    w0 = LV["waist"]
    sz = LV["shoulder"]
    # abdomen: graphite core band between the pelvis and the rib cage, waist pitch actuator inside
    loft("abdomen shell", [(w0 + 0.012, 0.094, 0.076, 2.8, -0.004, 0), (w0 + 0.03, 0.098, 0.080, 2.8, -0.004, 0), (w0 + 0.07, 0.100, 0.084, 3.0, -0.002, 0),
                           (w0 + 0.12, 0.102, 0.086, 3.0, 0.0, 0), (w0 + 0.15, 0.100, 0.084, 2.8, 0.0, 0)], M["shell2"], k=48)
    # chest: V-taper to square shoulders, battery + compute inside
    rings = [(w0 + 0.095, 0.100, 0.090, 3.0, -0.010, 0), (w0 + 0.118, 0.104, 0.094, 3.0, -0.010, 0), (w0 + 0.19, 0.114, 0.104, 3.2, -0.010, 0), (w0 + 0.26, 0.130, 0.106, 3.3, -0.007, 0),
             (w0 + 0.33, 0.150, 0.108, 3.7, -0.008, 0), (sz - 0.005, 0.164, 0.102, 4.2, -0.009, 0), (sz + 0.035, 0.160, 0.086, 3.8, -0.011, 0),
             (sz + 0.058, 0.118, 0.066, 2.8, -0.012, 0), (sz + 0.068, 0.056, 0.046, 2.2, -0.012, 0)]
    ch = loft("chest shell", rings, M["shell"], k=56)
    for sg in (1, -1):        # graphite side flanks under the arms (separate panel, follows the rib cage)
        two_tone(ch, (-0.01, sg * 0.235, w0 + 0.22), (0.40, 0.20, 0.30), M["shell2"], f"chest flank {sg}")
    # sternum light bar
    loft("chest light", [(w0 + 0.235, 0.040, 0.002, 6, 0.1075, 0), (w0 + 0.239, 0.040, 0.002, 6, 0.1075, 0)], M["light"], k=24, levels=1)
    # back: flush hot-swap battery door (graphite) with handle recess and charge gauge
    b = LAY["packaging"]["battery"]
    bx, by, bz = b["box_m"]
    cz = b["centre"][2]
    two_tone(ch, (-0.16, 0, cz + 0.005), (0.12, by + 0.02, bz + 0.02), M["shell2"], "battery door")
    loft("battery handle", [(cz + bz / 2 - 0.04, 0.05, 0.006, 3, -0.118, 0), (cz + bz / 2 - 0.026, 0.05, 0.006, 3, -0.118, 0)], M["metal"], k=24)
    for i, s in enumerate((-1, 0, 1)):
        cyl(f"battery gauge {i}", (-0.1165, s * 0.016, cz - bz / 2 + 0.04), (-1, 0, 0), 0.003, 0.003, M["light"], bev=0.0008)
    # neck yoke
    loft("collar yoke", [(sz + 0.05, 0.090, 0.066, 2.6, -0.012, 0), (sz + 0.064, 0.064, 0.054, 2.4, -0.012, 0), (sz + 0.074, 0.046, 0.044, 2.2, -0.012, 0)],
         M["shell2"], k=48)
    # waist: knit bellows over the yaw / roll stack
    loft("waist bellows", [(w0 - 0.035, 0.112, 0.088, 2.6, -0.004, 0), (w0 + 0.0, 0.100, 0.080, 2.5, -0.004, 0),
                           (w0 + 0.045, 0.098, 0.080, 2.6, -0.004, 0)], M["knit"], k=48, cap=False)
    for i in range(3):
        z = w0 - 0.018 + i * 0.022
        torus(f"bellows rib {i}", (-0.004, 0, z), (0, 0, 1), 0.091, 0.0026, M["knit"])
    # pelvis: graphite, hip yaw + roll inside; thighs emerge below
    hz = LV["hip"]
    # pelvis: hip yaw drives on top; the hip roll drives sit behind the hip pitch drives, in the glutes
    pv = loft("pelvis shell", [(hz - 0.045, 0.138, 0.088, 3.6, -0.004, 0), (hz - 0.01, 0.150, 0.096, 3.8, -0.006, 0), (hz + 0.07, 0.154, 0.100, 3.8, -0.008, 0),
                          (hz + 0.125, 0.140, 0.094, 3.2, -0.006, 0), (hz + 0.15, 0.124, 0.088, 2.8, -0.004, 0)], M["shell"], k=56)
    for sg in (1, -1):        # hip roll drives: exposed anthracite housings behind the hips, machined end caps
        sd = 'L' if sg > 0 else 'R'
        j = J[f"hip roll {sd}"]; od = j["od_mm"] / 1000
        x0 = j["at"][0]
        cyl(f"hip roll housing {sd}", (x0, sg * LN["hip_half"], hz), (1, 0, 0), od / 2 + WALL, od * 0.85 + 2 * WALL, M["joint"], bev=0.006)
        joint_cap(f"hip roll {sd}", (x0 - od * 0.425 - 0.004, sg * LN["hip_half"], hz), (-1, 0, 0), od * 0.8, 0.006)
    two_tone(pv, (0.05, 0, hz - 0.03), (0.2, 0.4, 0.1), M["shell2"], "pelvis lower")

def shoulder(s):
    side = "L" if s > 0 else "R"
    sz, sy = LV["shoulder"], LN["shoulder_half"]
    od = J[f"shoulder roll {side}"]["od_mm"] / 1000
    # shoulder cap over the roll actuator (square, ties into the chest line)
    # shoulder cap over the roll drive (square, ties into the chest line)
    loft(f"deltoid {side}", [(sz - 0.075, 0.044, 0.046, 2.6, 0.0, s * (sy + 0.002)), (sz - 0.04, 0.056, 0.056, 3.2, 0.0, s * (sy + 0.004)),
                             (sz + 0.01, 0.060, 0.058, 3.6, -0.002, s * sy), (sz + 0.045, 0.054, 0.054, 3.2, -0.004, s * (sy - 0.008)),
                             (sz + 0.062, 0.030, 0.034, 2.4, -0.006, s * (sy - 0.016))], M["shell"], k=48)
    joint_cap(f"shoulder pitch {side}", (0, s * (sy + 0.058), sz - 0.012), (0, s, 0), od * 0.62, 0.008)

def arm(s):
    side = "L" if s > 0 else "R"
    sz, sy = LV["shoulder"], LN["shoulder_half"]
    ez = sz - LN["upper_arm"]
    wz = ez - LN["forearm"]
    ua = loft(f"upper arm {side}", [(sz - 0.07, 0.041, 0.043, 2.6, 0, s * sy), (sz - 0.11, 0.045, 0.047, 2.8, 0.002, s * sy),
                                    (ez + 0.09, 0.043, 0.045, 2.8, 0.004, s * sy), (ez + 0.05, 0.038, 0.040, 2.6, 0.004, s * sy),
                                    (ez + 0.035, 0.034, 0.036, 2.4, 0.004, s * sy)], M["shell"], k=40)
    two_tone(ua, (-0.07, s * sy, ez + 0.15), (0.1, 0.2, 0.4), M["shell2"], f"upper arm back {side}")
    loft(f"upper arm band {side}", [(sz - 0.078, 0.041, 0.043, 2.4, 0, s * sy), (sz - 0.062, 0.042, 0.044, 2.4, 0, s * sy)], M["knit"], k=40, cap=False)
    eod = J[f"elbow {side}"]["od_mm"] / 1000
    joint_cap(f"elbow {side}", (0, s * sy, ez), (0, s, 0), eod + 2 * WALL, eod * 0.85 + 0.006)
    # forearm gauntlet: roll + both wrist drives inside, push rods to the 2-DOF wrist
    fa = loft(f"forearm {side}", [(ez - 0.035, 0.040, 0.043, 2.6, 0.0, s * sy), (ez - 0.07, 0.044, 0.047, 2.9, 0.002, s * sy),
                                  (wz + 0.10, 0.042, 0.045, 3.0, 0.004, s * sy), (wz + 0.04, 0.039, 0.042, 2.9, 0.004, s * sy),
                                  (wz + 0.016, 0.036, 0.038, 2.7, 0.002, s * sy), (wz + 0.006, 0.030, 0.032, 2.4, 0.002, s * sy)], M["shell"], k=40)
    two_tone(fa, (0, s * sy - s * 0.075, (ez + wz) / 2), (0.2, 0.1, 0.4), M["shell2"], f"forearm inner {side}")
    loft(f"forearm roll band {side}", [(ez - 0.038, 0.039, 0.042, 2.4, 0, s * sy), (ez - 0.03, 0.040, 0.043, 2.4, 0, s * sy)], M["metal"], k=40, cap=False)
    loft(f"wrist {side}", [(wz + 0.03, 0.027, 0.030, 2.2, 0, s * sy), (wz - 0.012, 0.025, 0.028, 2.2, 0, s * sy)], M["joint"], k=32)
    hand(s, Vector((0, s * sy, wz - 0.012)))

def hand(s, w):
    side = "L" if s > 0 else "R"
    # palm faces the body (-s*Y); width runs along X
    palm = [(0.0, 0.017, 0.040, 2.6, 0, 0), (-0.03, 0.019, 0.044, 3.0, 0, 0), (-0.07, 0.017, 0.045, 3.2, 0, 0), (-0.092, 0.013, 0.043, 3.0, 0, 0)]
    loft(f"hand back {side}", [(t + w.z, wd, d, n, cx + w.x, cy + w.y + s * 0.002) for t, wd, d, n, cx, cy in palm], M["shell"], k=32)
    loft(f"palm pad {side}", [(w.z - 0.025, 0.006, 0.036, 2.4, w.x, w.y - s * 0.014), (w.z - 0.085, 0.006, 0.038, 2.4, w.x, w.y - s * 0.014)], M["skin"], k=24)
    cyl(f"palm camera {side}", (w.x, w.y - s * 0.0205, w.z - 0.05), (0, -s, 0), 0.005, 0.003, M["visor"], bev=0.001)
    xs = [0.030, 0.010, -0.010, -0.029]
    lens = [(0.046, 0.028, 0.024), (0.050, 0.031, 0.025), (0.047, 0.029, 0.024), (0.038, 0.023, 0.021)]
    curl = [math.radians(a) for a in (14, 24, 18)]
    for i, (x, ls) in enumerate(zip(xs, lens)):
        p = Vector((w.x + x, w.y, w.z - 0.094))
        ang = 0.0
        r = 0.0092 - 0.0006 * i
        for k, L in enumerate(ls):
            ang += curl[k]
            d = Vector((0, -s * math.sin(ang), -math.cos(ang)))
            q = p + d * L
            capsule(f"finger {i + 1}.{k + 1} {side}", p, q, r * (1 - 0.1 * k), M["skin"] if k == 2 else M["joint"])
            if k < 2:
                capsule(f"finger {i + 1}.{k + 1} cover {side}", p + d * 0.006 + Vector((0, s * 0.003, 0)), q - d * 0.006 + Vector((0, s * 0.003, 0)),
                        r * 0.9 * (1 - 0.1 * k), M["shell"])
            p = q
    # thumb: from the palm front edge, opposed
    p = Vector((w.x + 0.04, w.y - s * 0.012, w.z - 0.03))
    for k, (L, dv) in enumerate(((0.036, (0.55, -s * 0.45, -0.7)), (0.03, (0.35, -s * 0.65, -0.68)), (0.024, (0.15, -s * 0.8, -0.58)))):
        d = Vector(dv).normalized()
        q = p + d * L
        capsule(f"thumb {k + 1} {side}", p, q, 0.0105 - 0.001 * k, M["skin"] if k == 2 else M["joint"])
        p = q

def leg(s):
    side = "L" if s > 0 else "R"
    hy = LN["hip_half"]
    hz, kz, az = LV["hip"], LV["knee"], LV["ankle"]
    hod = J[f"hip pitch {side}"]["od_mm"] / 1000
    kod = J[f"knee {side}"]["od_mm"] / 1000
    kaz = J[f"knee {side}"]["at"][2]
    # thigh: hip pitch + knee actuators (NA-XXL) in its upper two thirds, tapering hard to a slim knee (4-bar drive)
    th = loft(f"thigh {side}", [(hz + 0.075, 0.058, 0.066, 3.0, 0.0, s * hy), (hz + 0.04, 0.070, 0.084, 3.4, 0.0, s * hy), (hz - 0.005, 0.073, 0.088, 3.6, 0.0, s * (hy + 0.002)),
                                (hz - 0.08, 0.072, 0.086, 3.6, -0.002, s * (hy + 0.002)), (kaz, 0.073, 0.093, 3.8, -0.008, s * hy),
                                (kaz - 0.075, 0.062, 0.076, 3.2, -0.002, s * hy), (kz + 0.11, 0.052, 0.060, 2.8, 0.006, s * hy),
                                (kz + 0.055, 0.046, 0.052, 2.5, 0.006, s * hy)], M["shell"], k=48)
    two_tone(th, (-0.11, s * hy, (hz + kz) / 2), (0.14, 0.3, 0.6), M["shell2"], f"thigh back {side}")
    two_tone(th, (0, s * (hy + 0.115), kaz + 0.02), (0.30, 0.1, 0.30), M["shell2"], f"thigh side {side}")
    # visible actuator ends: hip pitch on the hip, knee drive on the outer thigh
    joint_cap(f"hip pitch {side}", (0, s * (hy + 0.072), hz), (0, s, 0), hod * 0.72, 0.012)
    joint_cap(f"knee drive {side}", (-0.008, s * (hy + 0.072), kaz), (0, s, 0), kod * 0.62, 0.008)
    # knee: 4-bar output joint, slim and dark, white kneecap guard
    cyl(f"knee joint {side}", (0, s * hy, kz), (0, 1, 0), 0.036, 0.094, M["joint"], bev=0.004)
    for sg in (1, -1):
        cyl(f"knee pin cap {side}{sg}", (0, s * hy + sg * 0.048, kz), (0, sg, 0), 0.027, 0.004, M["metal"], bev=0.001)
    loft(f"knee guard {side}", [(kz - 0.035, 0.040, 0.014, 2.4, 0.042, s * hy), (kz + 0.005, 0.046, 0.019, 2.6, 0.049, s * hy),
                                (kz + 0.045, 0.042, 0.015, 2.4, 0.044, s * hy)], M["shell"], k=32)
    # 4-bar links on the inside of the knee (machined)
    for dy in (0.04, -0.04):
        capsule(f"knee link {side} {dy:+.2f}", (-0.03, s * hy + dy, kaz - 0.02), (-0.03, s * hy + dy, kz + 0.02), 0.007, M["metal"])
    # shank: both ankle actuators in the calf (behind the shin line), push rods to the ankle
    shk = loft(f"shank {side}", [(kz - 0.04, 0.046, 0.052, 2.6, -0.006, s * hy), (kz - 0.085, 0.052, 0.068, 3.2, -0.020, s * hy),
                                 (az + 0.245, 0.052, 0.068, 3.3, -0.024, s * hy), (az + 0.17, 0.050, 0.064, 3.2, -0.022, s * hy),
                                 (az + 0.115, 0.040, 0.050, 2.8, -0.014, s * hy), (az + 0.06, 0.031, 0.036, 2.3, -0.006, s * hy),
                                 (az + 0.035, 0.029, 0.033, 2.2, -0.004, s * hy)], M["shell"], k=48)
    two_tone(shk, (-0.115, s * hy, (kz + az) / 2), (0.16, 0.3, 0.5), M["shell2"], f"calf {side}")
    for dy in (0.024, -0.024):
        capsule(f"ankle push rod {side} {dy:+.3f}", (-0.07, s * hy + dy, az + 0.16), (-0.05, s * hy + dy, az + 0.012), 0.0055, M["metal"])
    cyl(f"ankle {side}", (0, s * hy, az), (0, 1, 0), 0.03, 0.072, M["joint"])
    for sg in (1, -1):
        cyl(f"ankle pin cap {side}{sg}", (0, s * hy + sg * 0.037, az), (0, sg, 0), 0.022, 0.003, M["metal"], bev=0.001)
    # foot: low chamfered upper, split toe, rubber sole
    fl = [(-0.075, 0.030, 0.010, 3.0, 0.0, 0), (-0.06, 0.040, 0.030, 3.4, 0.0, 0), (0.0, 0.046, 0.036, 3.8, -0.004, 0), (0.09, 0.047, 0.022, 4.0, -0.012, 0),
          (0.125, 0.045, 0.012, 3.6, -0.018, 0)]
    loft(f"foot upper {side}", fl, M["shell"], k=48, frame=frame_from((0, s * hy, 0.052), (1, 0, 0), up=(0, 0, 1)))
    loft(f"toe {side}", [(0.128, 0.045, 0.014, 3.6, 0, 0), (0.165, 0.043, 0.012, 3.6, 0, 0), (0.185, 0.035, 0.008, 3.0, 0, 0)], M["shell2"], k=32,
         frame=frame_from((0, s * hy, 0.03), (1, 0, 0), up=(0, 0, 1)))
    sole = [(-0.085, 0.040, 0.012, 3.4, 0, 0), (-0.07, 0.051, 0.013, 4.0, 0, 0), (0.17, 0.051, 0.013, 4.0, 0, 0), (0.19, 0.040, 0.012, 3.4, 0, 0)]
    loft(f"sole {side}", sole, M["rubber"], k=48, frame=frame_from((0, s * hy, 0.012), (1, 0, 0), up=(0, 0, 1)))

def internals(group="layout"):
    """True-scale actuator envelopes from the budget, coloured by size, for the layout render."""
    colour = {"NA-XS": "act_S", "NA-S": "act_S", "NA-M": "act_M", "NA-L": "act_L", "NA-XL": "act_XL", "NA-XXL": "act_XXL"}
    for j in LAY["joints"]:
        if "od_mm" not in j:
            continue
        od, ln = act_dims(j)
        cyl("ACT " + j["name"], j["at"], j["axis"], od / 2, od * 0.85, M[colour[j["size"]]], group, bev=CH)
    b = LAY["packaging"]["battery"]
    bpy.ops.mesh.primitive_cube_add(size=1, location=b["centre"]); ob = bpy.context.object
    ob.scale = b["box_m"]; ob.name = "BATTERY"; ob.data.materials.append(M["batt"]); link(ob, group)
    c = LAY["packaging"]["compute"]
    bpy.ops.mesh.primitive_cube_add(size=1, location=c["centre"]); ob = bpy.context.object
    ob.scale = c["box_m"]; ob.name = "COMPUTE"; ob.data.materials.append(M["cpu"]); link(ob, group)

def studio():
    # cyclorama: floor sweeping up into a back wall
    me = bpy.data.meshes.new("cyc")
    bm = bmesh.new()
    prof = [(3.0, 0.0)] + [(-1.6 - 0.6 * math.sin(a), 0.6 - 0.6 * math.cos(a)) for a in [math.radians(x) for x in range(0, 91, 10)]] + [(-2.2, 4.0)]
    rows = []
    for y in (-4.0, 4.0):
        rows.append([bm.verts.new((x, y, z)) for x, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("studio cyc", me); bpy.context.scene.collection.objects.link(ob)
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(M["floor"]); link(ob, "studio")
    def area(name, loc, rot, size, energy, col=(1, 1, 1)):
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
        l = bpy.context.object; l.name = name; l.data.size = size; l.data.energy = energy; l.data.color = col
        link(l, "studio")
    area("key", (2.2, 1.6, 2.4), (math.radians(55), 0, math.radians(125)), 1.6, 260)
    area("fill", (2.0, -2.2, 1.2), (math.radians(75), 0, math.radians(45)), 2.5, 70, (0.9, 0.95, 1.0))
    area("rim L", (-1.2, 1.4, 2.4), (math.radians(-40), 0, math.radians(135)), 1.0, 260)
    area("rim R", (-1.2, -1.4, 2.4), (math.radians(-40), 0, math.radians(45)), 1.0, 200)
    area("top", (0.2, 0.0, 3.2), (0, 0, 0), 1.2, 60)
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.06, 0.065, 0.07, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.25

def camera(view):
    target = Vector((0, 0, 0.86))
    if view == "front":
        loc = Vector((4.4, 0, 1.0))
    elif view == "three_quarter":
        loc = Vector((3.4, 2.7, 1.15))
    elif view == "side":
        loc = Vector((0.0, 4.4, 1.0))
    elif view == "back":
        loc = Vector((-3.4, -2.6, 1.2))
    elif view == "layout":
        loc = Vector((3.2, 2.9, 1.05))
    elif view == "head":
        loc = Vector((1.3, 0.8, 1.66)); target = Vector((0, 0, 1.575))
    cam = bpy.data.objects.get("cam")
    if cam is None:
        bpy.ops.object.camera_add(); cam = bpy.context.object; cam.name = "cam"; link(cam, "studio")
    cam.location = loc
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (target - loc).to_track_quat("-Z", "Y")
    cam.data.lens = 85 if view != "head" else 70
    cam.data.dof.use_dof = False
    bpy.context.scene.camera = cam

def render(view, samples, res):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    show_layout = view == "layout"
    for ob in coll("body").objects:
        ob.hide_render = False
        if show_layout:
            ob.hide_render = not (ob.name.startswith("sole") or ob.name.startswith("ankle push"))
    if "layout" in COLL:
        for ob in coll("layout").objects:
            ob.hide_render = not show_layout
    camera(view)
    cl = bpy.context.scene.camera.location
    bpy.data.objects["studio cyc"].rotation_euler[2] = math.atan2(cl.y, cl.x)
    OUT.mkdir(exist_ok=True)
    sc.render.filepath = str(OUT / f"nero-revC-{view}.png")
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath

def build():
    reset(); materials()
    head(); torso()
    for s in (1, -1):
        shoulder(s); arm(s); leg(s)
    internals()
    studio()

def report_fit():
    for n, acts, f, t in FIT_LOG:
        flag = "OK " if f <= 1.0 else "BIG"
        print(f"FIT {flag} {n:24s} needs x{f:<6} at z {t:<6} to wrap {', '.join(acts)}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--views", default="front,three_quarter,side,back,layout,head")
    ap.add_argument("--res", default="1200x1800")
    a = ap.parse_args(sys.argv[1:])
    build()
    report_fit()
    OUT.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "nero_body_concept.blend"))
    res = tuple(int(v) for v in a.res.split("x"))
    for v in a.views.split(","):
        print("rendered", render(v, a.samples, res if v != "head" else (1400, 1400)), flush=True)
