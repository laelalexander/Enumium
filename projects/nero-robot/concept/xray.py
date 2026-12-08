"""Nero Robot rev C - see-through renders with the real actuator CAD inside the styled body, plus a cut-away actuator.

    python xray.py [--samples 64] [--res 1000x1500] [--views xray_front,xray_three_quarter,xray_side,cutaway]

Actuators come from ../phase1/out-revc (actuator_revc.py): every machined part and the bought motor, gear set and
bearings, placed at the joint centres of layout.json. Labels are added after the render at the projected positions.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

sys.argv, ARGS = [sys.argv[0]], sys.argv[1:]
import body_concept as B

HERE = Path(__file__).resolve().parent
ACT = HERE.parent / "phase1" / "out-revc"
OUT = HERE / "renders"

PART_MAT = {"101": "housing", "102": "housing", "105": "housing", "106": "cap", "103": "flange", "107": "flange",
            "104": "steel", "108": "steel", "109": "steel", "env_stator": "copper", "env_rotor": "magnet",
            "env_circular_spline": "steel", "env_flexspline": "steel", "env_wave_generator": "steel",
            "env_crossed_roller": "steel", "env_front_bearing": "steel", "env_rear_bearing": "steel"}

def materials():
    m = {}
    m["housing"] = B.mat("Hard-anodised 7075, black", (0.035, 0.037, 0.04), rough=0.32, metal=0.85)
    m["cap"] = B.mat("Anodised 6061, gunmetal", (0.12, 0.125, 0.13), rough=0.3, metal=0.9)
    m["flange"] = B.mat("7075 bead blast, clear anodise", (0.72, 0.73, 0.74), rough=0.35, metal=1.0)
    m["steel"] = B.mat("Bearing / gear steel", (0.55, 0.56, 0.57), rough=0.22, metal=1.0)
    m["copper"] = B.mat("Stator windings", (0.72, 0.36, 0.16), rough=0.35, metal=1.0)
    m["magnet"] = B.mat("Rotor (NdFeB, nickel)", (0.6, 0.6, 0.62), rough=0.25, metal=1.0)
    m["ghost"] = B.mat("Shell (see-through)", (0.85, 0.87, 0.9), rough=0.15, alpha=0.06)
    m["ghost_dark"] = B.mat("Dark panels (see-through)", (0.2, 0.22, 0.25), rough=0.2, alpha=0.10)
    m["batt"] = B.mat("Battery pack, 20S4P", (0.12, 0.34, 0.42), rough=0.45, metal=0.3)
    m["cpu"] = B.mat("Compute module", (0.25, 0.22, 0.12), rough=0.45, metal=0.4)
    return m

def smooth_by_angle(me, deg):
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    lim = math.radians(deg)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) != 2 or e.calc_face_angle(0) > lim)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me); bm.free()

def load_size(size, M, sub=""):
    """Import one actuator size once; returns {material: mesh data} centred on the actuator's own length."""
    d0 = ACT / size.lower()
    lay = json.loads((d0 / f"{size.lower()}.json").read_text())["layout"]
    d = d0 / sub if sub else d0
    zc = (lay["z_cap0"] + lay["z_fl1"]) / 2
    meshes = {}
    for stl in sorted(d.glob("*.stl")):
        key = stl.stem.split("-", 2)[-1]
        key = key if key.startswith("env_") else key.split("_")[0]
        mk = PART_MAT.get(key)
        if mk is None:
            continue
        bpy.ops.wm.stl_import(filepath=str(stl))
        ob = bpy.context.object
        ob.data.transform(Matrix.Translation((0, 0, -zc)))
        ob.data.transform(Matrix.Scale(0.001, 4))
        ob.data.materials.clear(); ob.data.materials.append(M[mk])
        for p in ob.data.polygons:
            p.use_smooth = False
        meshes.setdefault(mk, []).append(ob)
    out = {}
    for mk, obs in meshes.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        if len(obs) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = f"{size} {mk} (master)"
        smooth_by_angle(ob.data, 30)
        out[mk] = ob.data
        bpy.data.objects.remove(ob)
    return out

def place_actuators(M):
    lib = {}
    placed = []
    for j in B.LAY["joints"]:
        if "od_mm" not in j:
            continue
        size = j["size"]
        if size not in lib:
            lib[size] = load_size(size, M)
        ax = Vector(j["axis"]).normalized()
        y = j["at"][1]
        # output face (+z of the actuator) faces out of the body on the sides, down on vertical joints
        if abs(ax.y) > 0.9 and abs(y) > 1e-3:
            ax = Vector((0, math.copysign(1, y), 0))
        elif abs(ax.z) > 0.9:
            ax = Vector((0, 0, -1))
        rot = Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4()
        mw = Matrix.Translation(Vector(j["at"])) @ rot
        for mk, me in lib[size].items():
            ob = bpy.data.objects.new(f"REAL {j['name']} {mk}", me)
            ob.matrix_world = mw
            bpy.context.scene.collection.objects.link(ob)
            B.link(ob, "real")
        placed.append(j)
    for key, mk in (("battery", "batt"), ("compute", "cpu")):
        b = B.LAY["packaging"][key]
        bpy.ops.mesh.primitive_cube_add(size=1, location=b["centre"]); ob = bpy.context.object
        ob.scale = b["box_m"]; ob.name = f"REAL {key}"; ob.data.materials.append(M[mk])
        bv = ob.modifiers.new("bev", "BEVEL"); bv.width = 0.004; bv.segments = 3
        B.link(ob, "real")
    return placed

def ghost_body(M):
    for ob in B.coll("body").objects:
        if ob.type != "MESH" or not ob.data.materials:
            continue
        m0 = ob.data.materials[0]
        dark = m0 in (B.M["shell2"], B.M["joint"], B.M["knit"], B.M["rubber"], B.M["visor"], B.M["skin"])
        if m0 in (B.M["light"], B.M["metal"]):
            ob.hide_render = True
            continue
        ob.data.materials.clear(); ob.data.materials.append(M["ghost_dark" if dark else "ghost"])

ROLL = 270

def cutaway(M):
    """One NA-L, quarter cut away in the CAD (phase1/actuator_revc.py --cutaway), lying on its side."""
    lib = load_size("NA-L", M, sub="cut")
    for mk, me in lib.items():
        ob = bpy.data.objects.new(f"CUT NA-L {mk}", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = Matrix.Translation((0, 0, 0.6)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ Matrix.Rotation(math.radians(ROLL), 4, "Z")
        B.link(ob, "cutaway")

# NA-L callouts: (text, radius mm, z mm) in the actuator's own frame, on the cut face
CUT_CALLOUTS = [
    ("Frameless BLDC motor RI80 - stator (windings)", 35.7, -28.5),
    ("Rotor (magnets) on hollow rotor hub", 24.4, -28.5),
    ("Wave generator (strain-wave input)", 17.8, 3.0),
    ("Circular spline (clamped in the housing)", 37.5, 8.0),
    ("Flexspline cup, CSG-25-50 (genuine Harmonic Drive)", 31.0, 20.0),
    ("Crossed-roller output bearing CRBS 708", 39.0, 40.5),
    ("Output flange, 7075", 28.0, 47.0),
    ("Front / rear support bearings 6802, 6804", 15.0, -11.0),
    ("Rear cover: output + motor encoders", 20.0, -52.0),
    ("Housing, 7075 hard-anodised (made on the 440MX)", 45.5, -2.0),
]

CAMS = {
    "xray_front": ((4.4, 0, 1.0), (0, 0, 0.86), 85),
    "xray_three_quarter": ((3.4, 2.7, 1.15), (0, 0, 0.86), 85),
    "xray_side": ((0.0, 4.4, 1.0), (0, 0, 0.86), 85),
    "cutaway": ((0.36, -0.30, 0.74), (0.0, 0.0, 0.6), 85),
}

def camera(view):
    loc, tgt, lens = CAMS[view]
    cam = bpy.data.objects.get("cam")
    if cam is None:
        bpy.ops.object.camera_add(); cam = bpy.context.object; cam.name = "cam"; B.link(cam, "studio")
    cam.location = Vector(loc)
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y")
    cam.data.lens = lens
    bpy.context.scene.camera = cam
    return cam

def render(view, samples, res):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 32
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Base Contrast"
    cut = view == "cutaway"
    for name in ("body", "real", "layout"):
        if name in B.COLL:
            B.COLL[name].hide_render = cut or name == "layout"
    if "cutaway" in B.COLL:
        B.COLL["cutaway"].hide_render = not cut
    cam = camera(view)
    bpy.data.objects["studio cyc"].rotation_euler[2] = math.atan2(cam.location.y, cam.location.x)
    path = OUT / f"nero-revC-{view}.png"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    labels = []
    if not cut:
        for j in PLACED:
            if j["name"].endswith(" R") or "(R)" in j["name"]:
                continue
            p = world_to_camera_view(sc, cam, Vector(j["at"]))
            labels.append(dict(text=f"{j['size']}  {j['name'].replace(' L', '')}", x=p.x, y=1 - p.y, depth=p.z))
        for key in ("battery", "compute"):
            p = world_to_camera_view(sc, cam, Vector(B.LAY["packaging"][key]["centre"]))
            labels.append(dict(text={"battery": "Battery 1.30 kWh (hot-swap)", "compute": "Compute (Jetson T5000)"}[key], x=p.x, y=1 - p.y, depth=p.z))
    if cut:
        lay = json.loads((ACT / "na-l" / "na-l.json").read_text())["layout"]
        zc = (lay["z_cap0"] + lay["z_fl1"]) / 2
        mw = Matrix.Translation((0, 0, 0.6)) @ Matrix.Rotation(math.radians(90), 4, "Y") @ Matrix.Rotation(math.radians(ROLL), 4, "Z")
        for text, r, z in CUT_CALLOUTS:
            w = mw @ (Vector((0, -r, z - zc)) * 0.001)
            p = world_to_camera_view(sc, cam, w)
            labels.append(dict(text=text, x=p.x, y=1 - p.y, depth=p.z))
    (OUT / f"nero-revC-{view}.labels.json").write_text(json.dumps(labels, indent=1))
    return path

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1000x1500")
    ap.add_argument("--views", default="xray_front,xray_three_quarter,xray_side,cutaway")
    a = ap.parse_args(ARGS)
    res = tuple(int(v) for v in a.res.split("x"))
    views = a.views.split(",")
    body_views = [v for v in views if v != "cutaway"]
    if body_views:
        B.build()
        M = materials()
        ghost_body(M)
        PLACED = place_actuators(M)
        for v in body_views:
            print("rendered", render(v, a.samples, res), flush=True)
    if "cutaway" in views:            # clean scene: studio + one cut-away actuator
        B.COLL.clear()
        B.reset(); B.materials(); B.studio()
        M = materials()
        cutaway(M)
        PLACED = []
        print("rendered", render("cutaway", a.samples, (1400, 1000)), flush=True)
