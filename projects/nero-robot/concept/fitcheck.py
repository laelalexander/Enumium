"""Packaging check: how much of each true-scale actuator envelope pokes out of the styled shells."""
import sys, math, json
sys.argv = [sys.argv[0]]
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import body_concept as B

B.build()
dg = bpy.context.evaluated_depsgraph_get()
trees = []
for ob in B.coll("body").objects:
    if ob.type != "MESH" or ob.hide_render and False:
        continue
    if any(k in ob.name for k in ("screw", "light", "camera", "push rod", "sole", "rib", "face glass", "cutter")):
        continue
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    verts = [ev.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    trees.append((ob.name, BVHTree.FromPolygons(verts, polys)))
    ev.to_mesh_clear()

def inside(p):
    for name, t in trees:
        hits = 0; o = p.copy(); d = Vector((0.0123, 0.9871, 0.1597)).normalized()
        while True:
            loc, n, i, dist = t.ray_cast(o, d)
            if loc is None:
                break
            hits += 1; o = loc + d * 1e-5
        if hits % 2 == 1:
            return True
    return False

res = []
for ob in B.coll("layout").objects:
    ev = ob.evaluated_get(dg); me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices][::2]
    out = sum(1 for p in pts if not inside(p))
    res.append((ob.name, round(100 * out / max(1, len(pts)))))
    ev.to_mesh_clear()
for n, pc in sorted(res, key=lambda r: -r[1]):
    print(f"{pc:4d}% outside  {n}")
