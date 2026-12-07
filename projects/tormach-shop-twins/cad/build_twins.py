"""Parametric 3D models of the five shop machines, sized from the published specifications in specs/.

Each machine is built as rigid motion groups (frame, table, saddle, head, gantry, carriage, ...). Every group is
written as a STEP solid and a GLB for the twin, and a rig.json tells the twin which machine axis moves which group.
World frame: mm, Z up, +Y away from the operator, +X to the operator's right; spindle/torch axis at X=0, Y=0 at
mid travel.

Grade: CONCEPT (envelope). Travels, table sizes, clearances and throat are the published numbers; castings,
covers and drive parts are styled stand-ins until the shop measurements in docs/measurement-checklist.md come in.
"""
import json, math, os, sys
from build123d import (Box, Cylinder, Cone, Sphere, Pos, Rot, Color, Compound, Align, fillet, chamfer,
                       export_gltf, export_step, Axis)

HERE = os.path.dirname(os.path.abspath(__file__))
SPECS = os.path.join(HERE, "..", "specs")
OUT = os.path.join(HERE, "out")            # STEP + rig.json per machine
SIM_MODELS = os.path.join(HERE, "..", "sim", "models")  # GLBs + rig.json the twin loads (relative URLs)

# ---------------------------------------------------------------- palette
C = {
    "cast": Color(0.23, 0.25, 0.28), "paint": Color(0.88, 0.89, 0.90), "paint2": Color(0.62, 0.65, 0.69),
    "dark": Color(0.10, 0.11, 0.12), "steel": Color(0.74, 0.76, 0.78), "ground": Color(0.83, 0.85, 0.87),
    "alu": Color(0.78, 0.80, 0.83), "accent": Color(0.95, 0.47, 0.10), "glass": Color(0.15, 0.22, 0.30),
    "rubber": Color(0.06, 0.06, 0.07), "brass": Color(0.78, 0.62, 0.28), "water": Color(0.20, 0.35, 0.45),
    "copper": Color(0.72, 0.45, 0.20), "mdf": Color(0.55, 0.48, 0.38),
}


def blk(x0, x1, y0, y1, z0, z1, col="paint", r=0.0, label=None, vertical_only=False):
    s = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    if r > 0:
        try:
            edges = s.edges().filter_by(Axis.Z) if vertical_only else s.edges()
            s = fillet(edges, min(r, 0.45 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))))
        except Exception:
            pass
    s.color = C[col]; s.label = label or col
    return s


def cyl(r, h, at=(0, 0, 0), axis="z", col="steel", label=None, fil=0.0):
    s = Cylinder(r, h)
    if fil:
        try: s = fillet(s.edges(), min(fil, r * 0.4, h * 0.4))
        except Exception: pass
    if axis == "x": s = Rot(0, 90, 0) * s
    if axis == "y": s = Rot(90, 0, 0) * s
    s = Pos(*at) * s; s.color = C[col]; s.label = label or col
    return s


def cone(r1, r2, h, at=(0, 0, 0), col="steel", label=None, flip=False):
    s = Cone(r1, r2, h)
    if flip: s = Rot(180, 0, 0) * s
    s = Pos(*at) * s; s.color = C[col]; s.label = label or col
    return s


def motor(at, axis="z", size=86, length=120, col="dark", servo=False, label="motor"):
    """NEMA-style motor with a flange, can and rear cap; axis = shaft direction (shaft points +axis)."""
    x, y, z = at
    parts = []
    h = size / 2
    def place(dx0, dx1, w, col_):
        # build along +Z then rotate
        return (dx0, dx1, w, col_)
    segs = [(0, 12, size * 1.02, "dark"), (12, length * (0.78 if servo else 0.9), size * (0.9 if servo else 1.0), col),
            (length * (0.78 if servo else 0.9), length, size * 0.8, "paint2" if servo else "dark")]
    out = []
    for a, b, w, cc in segs:
        s = Pos(0, 0, -(a + b) / 2) * Box(w, w, b - a)
        try: s = fillet(s.edges().filter_by(Axis.Z), w * 0.12)
        except Exception: pass
        s.color = C[cc]; s.label = label; out.append(s)
    sh = Pos(0, 0, 15) * Cylinder(size * 0.08, 30); sh.color = C["steel"]; sh.label = label; out.append(sh)
    if servo:
        cx = Pos(size * 0.35, 0, -length * 0.5) * Box(size * 0.35, size * 0.3, size * 0.25); cx.color = C["dark"]; cx.label = label; out.append(cx)
    rot = {"z": Rot(0, 0, 0), "-z": Rot(180, 0, 0), "x": Rot(0, 90, 0), "-x": Rot(0, -90, 0), "y": Rot(-90, 0, 0), "-y": Rot(90, 0, 0)}[axis]
    res = []
    for s in out:
        c = s.color; l = s.label
        s = Pos(x, y, z) * (rot * s); s.color = c; s.label = l; res.append(s)
    return res


def bellows(x0, x1, y0, y1, z0, z1, along="x", n=14, col="dark", label="way cover"):
    out = []
    L = (x1 - x0) if along == "x" else (y1 - y0)
    for i in range(n):
        a = i / n; b = (i + 0.55) / n
        if along == "x":
            out.append(blk(x0 + L * a, x0 + L * b, y0, y1, z0, z1, col, label=label))
            out.append(blk(x0 + L * b, x0 + L * (i + 1) / n, y0 + 3, y1 - 3, z0, z1 - 3, col, label=label))
        else:
            out.append(blk(x0, x1, y0 + L * a, y0 + L * b, z0, z1, col, label=label))
            out.append(blk(x0 + 3, x1 - 3, y0 + L * b, y0 + L * (i + 1) / n, z0, z1 - 3, col, label=label))
    return out


def tslot_table(cx, cy, L, W, H, top, slots, slot_w, col="ground", label="table"):
    """Table with real T-slots cut along X (slot pitch spread evenly across the width)."""
    t = Pos(cx, cy, top - H / 2) * Box(L, W, H)
    pitch = W / (slots + 1)
    for i in range(slots):
        y = cy - W / 2 + pitch * (i + 1)
        t = t - Pos(cx, y, top - slot_w * 0.85 / 2) * Box(L + 2, slot_w, slot_w * 0.85)
        t = t - Pos(cx, y, top - slot_w * 0.85 - slot_w * 0.6 / 2) * Box(L + 2, slot_w * 1.7, slot_w * 0.6)
    try: t = chamfer(t.edges().filter_by(Axis.Z), 3)
    except Exception: pass
    t.color = C[col]; t.label = label
    return t


def pendant(x, y, z, yaw=0.0, label="operator console"):
    """Control console: monitor + keyboard tray on an arm (control software runs here)."""
    out = [cyl(25, z - 300, at=(x, y, (z + 300) / 2 - 150), col="dark", label=label)]
    mon = blk(-250, 250, -25, 25, 0, 310, "dark", r=12, label=label)
    scr = blk(-232, 232, -27, -24, 18, 292, "glass", label="monitor")
    kb = blk(-230, 230, -230, -30, -120, -100, "paint2", r=6, label=label)
    estop = cyl(22, 25, at=(210, -40, 325), col="accent", label="E-stop")
    for s in (mon, scr, kb, estop):
        c, l = s.color, s.label
        s2 = Pos(x, y, z) * (Rot(0, 0, yaw) * s); s2.color = c; s2.label = l; out.append(s2)
    return out


def write_group(mid, name, parts, rig_entry, rig):
    os.makedirs(os.path.join(OUT, mid), exist_ok=True); os.makedirs(os.path.join(SIM_MODELS, mid), exist_ok=True)
    comp = Compound(children=parts, label=name)
    export_gltf(comp, os.path.join(SIM_MODELS, mid, f"{name}.glb"), binary=True, linear_deflection=0.6, angular_deflection=0.4)
    rig["groups"].append({"name": name, "file": f"{name}.glb", **rig_entry})
    return comp


def finish(mid, groups, rig, spec):
    asm = Compound(children=groups, label=f"{mid}-ASM")
    export_step(asm, os.path.join(OUT, mid, f"{mid}-ASM.step"))
    bb = asm.bounding_box()
    rig["bbox_mm"] = [[round(bb.min.X, 1), round(bb.min.Y, 1), round(bb.min.Z, 1)], [round(bb.max.X, 1), round(bb.max.Y, 1), round(bb.max.Z, 1)]]
    rig["grade"] = "CONCEPT (published envelope; castings and covers styled until measured)"
    for d in (OUT, SIM_MODELS):
        with open(os.path.join(d, mid, "rig.json"), "w") as f:
            json.dump(rig, f, indent=1)
    sizes = {g["file"]: os.path.getsize(os.path.join(SIM_MODELS, mid, g["file"])) for g in rig["groups"]}
    man_p = os.path.join(SIM_MODELS, "manifest.json")
    man = json.load(open(man_p)) if os.path.exists(man_p) else {}
    man[mid] = {"files": sizes, "total_bytes": sum(sizes.values())}
    json.dump(man, open(man_p, "w"), indent=1)
    print(mid, "bbox", rig["bbox_mm"], "groups", [g["name"] for g in rig["groups"]])


def ax(spec, n):
    return next(a for a in spec["axes"] if a["name"] == n)


# ---------------------------------------------------------------- mills
def build_mill(spec, big):
    mid = spec["id"]; X, Y, Z = ax(spec, "X"), ax(spec, "Y"), ax(spec, "Z")
    tl, tw = spec["work"]["table_mm"]; clear = spec["work"]["spindle_nose_to_table_max_mm"]
    throat = spec["work"]["spindle_to_column_mm"]; slots = spec["work"]["t_slots"]
    k = 1.0 if big else 0.62  # casting proportion
    env = spec.get("reference_envelope")
    sc_ = (env or {}).get("scaled_from_drawing", {})
    stand_top = sc_.get("stand_top_mm", 820 if big else 760)  # base casting seat
    base_h = 260 * k; saddle_h = 85 * k; table_h = 70 * k
    table_top = stand_top + base_h + saddle_h + table_h
    rig = {"machine_id": mid, "units": "mm", "table_top_z": table_top, "groups": [],
           "tool_z_at_home": table_top + clear, "spindle_axis": [0, 0]}
    col_front = throat; col_depth = 330 * k; col_w = 380 * k
    # frame: stand + base casting + column
    f = []
    sw, sd = (1150, 900) if big else (760, 620)
    if env:  # stand + tapered chip pan under the enclosure, per the reference footprint
        sw = env["overall_width_mm"]; edep = sc_["enclosure_depth_mm"]
        ey1_ = throat + 330 * k - 20; ey0_ = ey1_ - edep; sd = edep
        st_w, st_top = sc_["stand_width_mm"], sc_["stand_top_mm"]
        f.append(blk(-st_w / 2, st_w / 2, ey0_ + 120, ey1_ - 120, 0, st_top, "paint", r=10, label="stand"))
        f.append(blk(-st_w / 2 + 120, st_w / 2 - 120, ey0_ + 115, ey0_ + 122, 90, st_top - 120, "paint2", r=6, label="stand door"))
        efl = sc_["enclosure_floor_mm"]
        for i, (w_, z0_, z1_) in enumerate([(st_w + 120, st_top - 40, st_top), (sw - 260, st_top, st_top + 60), (sw, st_top + 60, efl)]):
            f.append(blk(-w_ / 2, w_ / 2, ey0_ + 40 - (i * 20 if i else 0) + (60 if i == 0 else 0), ey1_ - (60 if i == 0 else 0), z0_, z1_, "paint2" if i < 2 else "dark", r=4, label="chip pan"))
    else:
        f.append(blk(-sw / 2, sw / 2, -sd / 2 + 60, sd / 2 + 120, 0, stand_top - 20, "paint", r=10, label="stand"))
        f.append(blk(-sw / 2 + 20, sw / 2 - 20, -sd / 2 + 55, -sd / 2 + 62, 120, stand_top - 120, "paint2", r=4, label="stand door"))
        f.append(blk(-sw / 2 - 10, sw / 2 + 10, -sd / 2 + 40, sd / 2 + 140, stand_top - 20, stand_top, "dark", r=4, label="chip tray"))
    bw, bd = (tw + 160 * k), (Y["travel_mm"] + tw + 120 * k)
    by0 = -Y["travel_mm"] / 2 - tw / 2 - 60 * k
    f.append(blk(-bw / 2, bw / 2, by0, col_front + 40, stand_top, stand_top + base_h, "cast", r=18 * k, label="base casting"))
    for sx in (-1, 1):  # Y ways (dovetail-style rails on the base)
        x = sx * (bw / 2 - 45 * k)
        f.append(blk(x - 28 * k, x + 28 * k, by0 + 20, col_front, stand_top + base_h, stand_top + base_h + 8, "ground", label="Y way"))
    f += bellows(-bw / 2 + 30, bw / 2 - 30, by0 + 5, by0 + 70, stand_top + base_h - 5, stand_top + base_h + 20, along="y", n=5, label="Y way cover")
    zmot_len = 150 if big else 95
    col_top = env["overall_height_mm"] - zmot_len if env else table_top + clear + 420 * k
    f.append(blk(-col_w / 2, col_w / 2, col_front, col_front + col_depth, stand_top + base_h - 10, col_top, "cast", r=22 * k, label="column"))
    for sx in (-1, 1):
        f.append(blk(sx * col_w / 2 - (12 if sx > 0 else -12) * 0, sx * col_w / 2 + sx * 10, col_front + 60, col_front + col_depth - 40, stand_top + base_h + 60, col_top - 80, "cast", r=4, label="column rib"))
    for sx in (-1, 1):  # Z ways on the column face
        x = sx * (col_w / 2 - 40 * k)
        f.append(blk(x - 26 * k, x + 26 * k, col_front - 8, col_front, stand_top + base_h + 120, col_top - 30, "ground", label="Z way"))
    f += motor((0, col_front + col_depth / 2, col_top), axis="-z", size=90 if big else 60, length=zmot_len,
               servo=big, col="dark", label="Z axis motor")
    if env:  # controller arm at the front-right corner (swing radius from the reference footprint), cabinet at the rear right
        r_ = env["control_arm_swing_r_mm"]; px, py = sw / 2, ey0_
        f.append(cyl(30, 700, at=(px + 40, py + 60, 1050), col="dark", label="controller arm post"))
        f.append(blk(px + 20, px + 20 + r_ * 0.55, py + 40, py + 80, 1380, 1410, "dark", r=6, label="controller arm"))
        f += pendant(px + r_ * 0.62, py - r_ * 0.42, 1250, yaw=-35)
        f.append(blk(sw / 2 - 470, sw / 2 - 60, ey1_ - 330, ey1_ - 30, efl, efl + 820, "paint2", r=8, label="electrical cabinet"))
    else:
        f += pendant(sw / 2 + 380, -sd / 2 - 200, 1250, yaw=-25)
        f.append(blk(-sw / 2 + 60, -sw / 2 + 420, sd / 2 + 130, sd / 2 + 420, 0, 900 if big else 700, "paint2", r=8, label="electrical cabinet"))
    groups = [write_group(mid, "frame", f, {"axis": None}, rig)]
    # saddle (Y)
    s = []
    sz0 = stand_top + base_h + 8; sz1 = sz0 + saddle_h
    s.append(blk(-bw / 2 + 15, bw / 2 - 15, -tw / 2 - 20 * k, tw / 2 + 20 * k, sz0, sz1, "cast", r=10 * k, label="saddle"))
    for sy in (-1, 1):
        s.append(blk(-tl / 2 * 0.55, tl / 2 * 0.55, sy * (tw / 2 - 45 * k) - 24 * k, sy * (tw / 2 - 45 * k) + 24 * k, sz1, sz1 + 7, "ground", label="X way"))
    s += motor((bw / 2 + 5, -tw / 2 - 30, sz0 + saddle_h / 2), axis="y", size=80 if big else 57, length=130 if big else 85, servo=big, label="Y axis motor")
    groups.append(write_group(mid, "saddle", s, {"axis": "Y", "sign": -1, "zero": "mid"}, rig))
    # table (X + Y)
    t = [tslot_table(0, 0, tl, tw, table_h - 7, table_top, slots["count"], slots["width_mm"], label="table")]
    t.append(blk(-tl / 2 - 10, -tl / 2, -tw / 2 + 10, tw / 2 - 10, table_top - table_h + 10, table_top - 12, "cast", label="table end"))
    t += motor((-tl / 2 - 16, 0, table_top - table_h / 2 - 4), axis="x", size=80 if big else 57, length=130 if big else 85, servo=big, label="X axis motor")
    t.append(cyl(32 * k, 22, at=(tl / 2 + 11, 0, table_top - table_h / 2), axis="x", col="dark", label="X handwheel cap"))
    groups.append(write_group(mid, "table", t, {"axis": "X", "sign": -1, "zero": "mid", "rides_on": "saddle"}, rig))
    # head (Z)
    h = []
    nose = table_top + clear
    hw = 260 * k; hd = col_front + 10
    kz = k if not env else min(k, (env["head_cover_top_mm"] - nose) / 870.0)  # head height fits the published cover height at Z home
    h.append(blk(-hw / 2, hw / 2, -170 * k, col_front - 8, nose + 110 * kz, nose + 520 * kz, "cast", r=24 * k, label="spindle head"))
    h.append(blk(-hw / 2 - 20, hw / 2 + 20, col_front - 70 * k, col_front - 8, nose + 60 * kz, nose + 560 * kz, "cast", r=10, label="head carriage"))
    h.append(cyl(62 * k, 110 * kz, at=(0, 0, nose + 55 * kz), col="steel", label="spindle cartridge", fil=4))
    h.append(cyl(42 * k, 14, at=(0, 0, nose + 7), col="ground", label="spindle nose"))
    h.append(blk(-hw / 2 + 10, hw / 2 - 10, -100 * k, col_front - 60 * k, nose + 520 * kz, nose + 640 * kz, "paint", r=16 * k, label="belt cover"))
    h += motor((0, col_front - 150 * k, nose + 640 * kz), axis="-z", size=150 if big else 110, length=(230 if big else 150) * kz / k, col="dark", label="spindle motor")
    groups.append(write_group(mid, "head", h, {"axis": "Z", "sign": 1, "zero": "max"}, rig))
    # tool (spindle-mounted, scaled to the tool length at runtime)
    tool = [cyl(6, 60, at=(0, 0, -30), col="ground", label="tool"), cyl(20 * k + 6, 40, at=(0, 0, 20), col="dark", label="tool holder")]
    groups.append(write_group(mid, "tool", tool, {"axis": "Z", "sign": 1, "zero": "max", "at_nose": nose, "spins": True}, rig))
    if spec.get("enclosure", {}).get("fitted"):  # 1100MX Enclosure Kit (39044): sheet-metal walls, windowed front doors
        e = []
        if env:
            ex0, ex1 = -sw / 2, sw / 2; ey0, ey1 = ey0_, ey1_; ez0 = sc_["enclosure_floor_mm"]; ez1 = sc_["enclosure_top_mm"]
        else:
            ex0, ex1 = -sw / 2 - 15, sw / 2 + 15; ey0 = -sd / 2 + 35; ey1 = col_front + 40; ez0 = stand_top; ez1 = table_top + 760
        lw = blk(ex0, ex0 + 3, ey0, ey1, ez0, ez1, "paint", label="enclosure side wall")
        lw = lw - Pos(ex0 + 1.5, (ey0 + ey1) / 2, (ez0 + 380 + ez1 - 120) / 2) * Box(10, ey1 - ey0 - 120, ez1 - 120 - ez0 - 380)
        lw.color = C["paint"]; lw.label = "enclosure side wall"; e.append(lw)
        e.append(blk(ex1 - 3, ex1, ey0, ey1, ez0, ez1, "paint", label="enclosure side wall"))
        e.append(blk(ex0 + 3, ex1 - 3, ey1 - 3, ey1, ez0, ez1, "paint", label="enclosure rear wall"))
        e.append(blk(ex0, ex0 + 3, ey0 + 60, ey1 - 60, ez0 + 380, ez1 - 120, "glass", label="side window"))
        for side in (-1, 1):  # two sliding front doors with windows
            dx0, dx1 = (ex0, 8) if side < 0 else (-8, ex1)
            fr = blk(dx0, dx1, ey0, ey0 + 4, ez0 + 30, ez1, "paint", label="enclosure door frame")
            fr = fr - Pos((dx0 + dx1) / 2, ey0 + 2, (ez0 + 210 + ez1 - 90) / 2) * Box(dx1 - dx0 - 140, 10, ez1 - 90 - ez0 - 210)
            fr.color = C["paint"]; fr.label = "enclosure door frame"; e.append(fr)
            e.append(blk(dx0 + 70, dx1 - 70, ey0 - 1, ey0 + 5, ez0 + 210, ez1 - 90, "glass", label="door window"))
            e.append(blk(dx1 - 40 if side < 0 else dx0 + 25, dx1 - 25 if side < 0 else dx0 + 40, ey0 - 30, ey0, ez0 + 300, ez0 + 520, "dark", r=5, label="door handle"))
        e.append(blk(ex0, ex1, ey0 - 30, ey0 + 4, ez1, ez1 + 25, "dark", label="door track"))
        hx = col_w / 2 + 30  # roof with an opening for the column and head
        e.append(blk(ex0, -hx, ey0, ey1, ez1 - 3, ez1, "paint", label="enclosure roof"))
        e.append(blk(hx, ex1, ey0, ey1, ez1 - 3, ez1, "paint", label="enclosure roof"))
        e.append(blk(-hx, hx, ey0, -260 * k, ez1 - 3, ez1, "paint", label="enclosure roof"))
        for sx in (-1, 1):  # roof vent grilles seen on the reference footprint
            e.append(blk(sx * (sw / 4 + 60) - 120, sx * (sw / 4 + 60) + 120, ey0 + 200, ey0 + 420, ez1, ez1 + 20, "dark", r=4, label="roof vent"))
        groups.append(write_group(mid, "enclosure", e, {"axis": None, "see_through": True}, rig))
    if spec.get("tooling", {}).get("changer"):
        a = []
        cx, cz = -col_w / 2 - 230, nose + 100
        a.append(cyl(210, 28, at=(cx, col_front - 140, cz), col="paint2", label="ATC carousel", fil=6))
        for i in range(10):
            ang = 2 * math.pi * i / 10
            a.append(cyl(24, 46, at=(cx + 170 * math.cos(ang), col_front - 140 + 170 * math.sin(ang), cz - 30), col="dark", label="ATC pocket"))
        a.append(blk(cx - 30, cx + 30, col_front - 140, col_front + 40, cz + 14, cz + 70, "cast", r=6, label="ATC arm"))
        a.append(cyl(45, 260, at=(cx, col_front + 10, cz + 170), col="steel", label="ATC slide cylinder"))
        groups.append(write_group(mid, "atc", a, {"axis": None}, rig))
    finish(mid, groups, rig, spec)


# ---------------------------------------------------------------- router
def build_router(spec):
    mid = spec["id"]; X, Y, Z = ax(spec, "X"), ax(spec, "Y"), ax(spec, "Z")
    tw, tl = spec["work"]["table_mm"]  # 678 x 1651 (X x Y)
    clear = spec["work"]["spindle_nose_to_table_max_mm"]
    env = spec["reference_envelope"]; sc_ = env["scaled_from_drawing"]
    base_h = 120; table_top = sc_["table_top_mm"]; stand_top = table_top - 40 - base_h
    rig = {"machine_id": mid, "units": "mm", "table_top_z": table_top, "groups": [], "tool_z_at_home": table_top + clear, "spindle_axis": [0, 0]}
    f = []
    L2 = env["overall_length_mm"] / 2; B2 = env["body_width_mm"] / 2; S2 = sc_["stand_width_mm"] / 2
    # welded steel stand: four legs, top and bottom rails, shelf, levelling feet (open frame, as on the reference footprint)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (S2 - 25), sy * (L2 - 160)
            f.append(blk(x - 25, x + 25, y - 25, y + 25, 30, stand_top, "dark", r=3, label="stand leg"))
            f.append(cyl(30, 12, at=(x, y, 6), col="rubber", label="height adjustable foot"))
            f.append(cyl(8, 24, at=(x, y, 20), col="steel", label="foot stud"))
    for z0_ in (120, stand_top - 60):
        for sx in (-1, 1):
            f.append(blk(sx * (S2 - 25) - 20, sx * (S2 - 25) + 20, -L2 + 160, L2 - 160, z0_, z0_ + 40, "dark", label="stand rail"))
        for sy in (-1, 1):
            f.append(blk(-S2, S2, sy * (L2 - 160) - 20, sy * (L2 - 160) + 20, z0_, z0_ + 40, "dark", label="stand rail"))
    f.append(blk(-S2 + 5, S2 - 5, -L2 + 170, L2 - 170, 160, 168, "paint2", label="stand shelf"))
    f.append(blk(-B2, B2, -L2, L2, stand_top, stand_top + base_h, "cast", r=14, label="cast iron base"))
    t = blk(-tw / 2, tw / 2, -tl / 2, tl / 2, stand_top + base_h, table_top, "alu", r=3, label="vacuum table")
    for i in range(1, 6):  # vacuum zone grooves
        t = t - Pos(0, -tl / 2 + tl * i / 6, table_top - 2) * Box(tw - 40, 6, 6)
    t.color = C["alu"]; t.label = "vacuum table"; f.append(t)
    f.append(blk(-tw / 2 + 2, tw / 2 - 2, -tl / 2 + 2, tl / 2 - 2, table_top, table_top + 0.5, "mdf", label="spoilboard"))
    rail_x = tw / 2 + 95
    for sx in (-1, 1):
        f.append(blk(sx * rail_x - 12, sx * rail_x + 12, -tl / 2 - 100, tl / 2 + 100, stand_top + base_h, stand_top + base_h + 22, "ground", label="Y linear guide"))
        f += bellows(sx * rail_x - 30, sx * rail_x + 30, -tl / 2 - 100, -tl / 2 + 140, stand_top + base_h + 20, stand_top + base_h + 45, along="y", n=4, label="Y screw cover")
    f += motor((rail_x, -tl / 2 - 130, stand_top + base_h + 60), axis="y", size=57, length=90, label="Y axis motor")
    f.append(blk(-S2 + 30, S2 - 30, L2 - 520, L2 - 200, 175, 640, "paint2", r=8, label="control electronics"))
    # spindle chiller (included), on the stand shelf
    f.append(blk(-S2 + 40, -S2 + 340, -L2 + 200, -L2 + 600, 168, 600, "paint", r=10, label="spindle chiller"))
    f += pendant(tw / 2 + 520, -tl / 2 + 200, 1180, yaw=-60)
    # Storm vacuum pump (50462) with canister filter (50463)
    f.append(blk(tw / 2 + 170, tw / 2 + 470, tl / 2 - 330, tl / 2 + 20, 0, 420, "dark", r=14, label="Storm vacuum pump"))
    f.append(cyl(95, 340, at=(tw / 2 + 320, tl / 2 - 160, 420 + 170), col="paint2", label="vacuum canister filter", fil=10))
    # 1 HP dust collector (50395): motor, impeller housing, 30 micron bag
    dcx, dcy = -tw / 2 - 520, -tl / 2 + 400
    f.append(blk(dcx - 260, dcx + 260, dcy - 160, dcy + 160, 0, 60, "dark", r=6, label="dust collector base"))
    f.append(cyl(170, 140, at=(dcx, dcy, 1050), col="paint", label="dust collector impeller housing", fil=8))
    f += motor((dcx, dcy, 1120), axis="z", size=120, length=170, label="dust collector motor 1 HP")
    f.append(cyl(5, 920, at=(dcx, dcy, 520), col="steel", label="dust collector post"))
    f.append(cyl(230, 700, at=(dcx, dcy + 0, 560), col="paint2", label="30 micron filter bag", fil=60))
    # electronic tool setter (50388) at the front-left table corner
    f.append(cyl(22, 40, at=(-tw / 2 + 60, -tl / 2 + 60, table_top + 20), col="dark", label="electronic tool setter"))
    f.append(cyl(12, 6, at=(-tw / 2 + 60, -tl / 2 + 60, table_top + 43), col="ground", label="tool setter contact"))
    groups = [write_group(mid, "frame", f, {"axis": None}, rig)]
    # gantry (Y): aluminum uprights + beam, beam bottom gives the 154 mm gantry clearance
    g = []
    gc = spec["work"]["gantry_clearance_mm"]
    beam_z0 = table_top + gc; beam_z1 = beam_z0 + 190
    for sx in (-1, 1):
        g.append(blk(sx * rail_x - 70, sx * rail_x + 70, -140, 140, stand_top + base_h + 22, beam_z0 + 40, "alu", r=12, label="gantry upright"))
    g.append(blk(-rail_x - 70, rail_x + 70, 40, 200, beam_z0, beam_z1, "alu", r=14, label="gantry beam"))
    for zz in (beam_z0 + 35, beam_z1 - 35):
        g.append(blk(-rail_x + 60, rail_x - 60, 30, 40, zz - 11, zz + 11, "ground", label="X linear guide"))
    g += motor((-rail_x - 75, 120, beam_z0 + 95), axis="x", size=57, length=90, label="X axis motor")
    g.append(blk(-rail_x - 40, rail_x + 40, 60, 190, beam_z1, beam_z1 + 70, "dark", r=6, label="cable chain"))
    groups.append(write_group(mid, "gantry", g, {"axis": "Y", "sign": 1, "zero": "mid"}, rig))
    # X carriage
    c = [blk(-110, 110, -25, 30, beam_z0 - 20, beam_z1 + 20, "alu", r=8, label="X carriage")]
    c += motor((0, -10, beam_z1 + 120), axis="-z", size=57, length=80, label="Z axis motor")
    top = env["overall_height_mm"]  # Z cable-chain tower sets the published 1.9 m [77 in] overall height
    c.append(blk(-35, 35, 20, 70, beam_z1 + 60, top, "dark", r=4, label="Z cable chain"))
    groups.append(write_group(mid, "carriage", c, {"axis": "X", "sign": 1, "zero": "mid", "rides_on": "gantry"}, rig))
    # Z slide + electrospindle
    nose = table_top + clear
    z = [blk(-85, 85, -75, -25, nose + 120, nose + 470, "alu", r=6, label="Z plate")]
    z.append(cyl(40, 250, at=(0, -125, nose + 125 + 20), col="paint", label="electrospindle 1.5 kW", fil=6))
    z.append(blk(-62, 62, -135, -25, nose + 200, nose + 260, "alu", r=4, label="spindle clamp"))
    z.append(cyl(18, 20, at=(0, -125, nose + 10), col="ground", label="ER20 nut"))
    z.append(cyl(6, 18, at=(55, -125, nose + 230), axis="y", col="copper", label="coolant fitting"))
    dust = cyl(70, 60, at=(0, -125, nose + 40), col="paint2", label="dust shoe", fil=4)
    dust = dust - Pos(0, -125, nose + 40) * Cylinder(46, 70); dust.color = C["paint2"]; dust.label = "dust shoe"; z.append(dust)
    z.append(cyl(38, 120, at=(0, -125 - 70, nose + 110), col="paint2", label="dust hose port"))
    groups.append(write_group(mid, "head", z, {"axis": "Z", "sign": 1, "zero": "max", "rides_on": "carriage"}, rig))
    rig["spindle_axis"] = [0, -125]
    tool = [cyl(3, 30, at=(0, 0, -15), col="ground", label="tool")]
    groups.append(write_group(mid, "tool", tool, {"axis": "Z", "sign": 1, "zero": "max", "at_nose": nose, "spins": True, "rides_on": "carriage"}, rig))
    finish(mid, groups, rig, spec)


# ---------------------------------------------------------------- lathe
def build_lathe(spec):
    mid = spec["id"]; X, Z = ax(spec, "X"), ax(spec, "Z")
    swing = spec["work"]["swing_over_bed_mm"]
    stand_top = 760; bed_top = stand_top + 230; ctr_z = bed_top + swing / 2 + 25
    rig = {"machine_id": mid, "units": "mm", "groups": [], "centre_z": ctr_z}
    # world: spindle axis along world X (headstock on the left), tool approaches from the front (-Y), so tool tip
    # radius maps to -Y. Machine Z=0 is 40 mm from the chuck face.
    chuck_face = -260
    rig["chuck_face_x"] = chuck_face
    f = []
    f.append(blk(-560, 560, -330, 330, 0, stand_top, "paint", r=8, label="stand"))
    f.append(blk(-600, 600, -380, 360, stand_top, stand_top + 25, "dark", r=4, label="chip tray"))
    f.append(blk(-520, 470, -150, 160, stand_top + 25, bed_top, "cast", r=14, label="bed casting"))
    for yy in (-95, 95):
        f.append(blk(-330, 460, yy - 22, yy + 22, bed_top, bed_top + 10, "ground", label="Z way"))
    f.append(blk(-520, chuck_face - 60, -160, 170, bed_top, ctr_z + 130, "cast", r=18, label="headstock"))
    f.append(blk(-520, chuck_face - 60, -170, 180, ctr_z + 130, ctr_z + 175, "paint", r=10, label="belt cover"))
    f += motor((-410, 80, stand_top + 40), axis="-y", size=120, length=190, label="spindle motor")
    # tailstock (manual) at the right end
    f.append(blk(330, 450, -80, 80, bed_top + 10, ctr_z - 35, "cast", r=10, label="tailstock base"))
    f.append(cyl(42, 150, at=(390, 0, ctr_z), axis="x", col="cast", label="tailstock barrel", fil=4))
    f.append(cyl(11.4, 70, at=(290, 0, ctr_z), axis="x", col="ground", label="MT2 quill"))
    f.append(cone(11, 1.5, 22, at=(0, 0, 0), col="ground", label="live centre"))
    f[-1] = Pos(244, 0, ctr_z) * (Rot(0, -90, 0) * f[-1]); f[-1].color = C["ground"]; f[-1].label = "live centre"
    f.append(cyl(55, 26, at=(475, 0, ctr_z), axis="x", col="dark", label="tailstock handwheel"))
    # guard + enclosure frame (open front for visibility)
    f.append(blk(-560, 560, 240, 260, bed_top, bed_top + 520, "paint2", r=4, label="rear splash guard"))
    # stand coolant kit (50931): 23 L tank and pump in the stand, flexible nozzle on the headstock
    f.append(blk(-420, 120, -290, -60, 40, 300, "paint2", r=8, label="coolant tank 23 L"))
    f += motor((-300, -175, 300), axis="-z", size=70, length=90, label="coolant pump")
    for i in range(6):
        f.append(cyl(7, 30, at=(chuck_face - 70 + i * 24, -60 - i * 6, ctr_z + 140 - i * 22), col="dark", label="coolant nozzle segment"))
    f += pendant(720, -420, 1150, yaw=-30)
    groups = [write_group(mid, "frame", f, {"axis": None}, rig)]
    # spindle + chuck (rotates)
    sp = [cyl(78, 70, at=(chuck_face + 35, 0, ctr_z), axis="x", col="steel", label="3-jaw chuck 5 in", fil=4)]
    for i in range(3):
        a = 2 * math.pi * i / 3
        j = blk(-14, 14, -10, 10, 18, 58, "ground", label="chuck jaw")
        j = Pos(chuck_face + 76, 0, ctr_z) * (Rot(math.degrees(a), 0, 0) * j); j.color = C["ground"]; j.label = "chuck jaw"; sp.append(j)
    sp.append(cyl(55, 60, at=(chuck_face - 30, 0, ctr_z), axis="x", col="ground", label="spindle nose"))
    sp.append(cyl(12.7, 102, at=(chuck_face + 60 + 51, 0, ctr_z), axis="x", col="alu", label="workpiece 1 in bar"))
    groups.append(write_group(mid, "spindle", sp, {"axis": None, "spins": True, "spin_axis": "x", "centre": [0, 0, ctr_z]}, rig))
    # carriage (Z axis along world X)
    zx0 = chuck_face + 40  # machine Z=0 -> tool tip this far from the chuck face
    c = [blk(-90, 90, -150, 150, bed_top + 10, bed_top + 70, "cast", r=8, label="carriage saddle")]
    c.append(blk(-90, 90, -180, -150, bed_top - 60, bed_top + 70, "cast", r=6, label="apron"))
    c += motor((0, -200, bed_top - 10), axis="-y", size=57, length=85, label="X axis motor")
    for xx in (-55, 55):
        c.append(blk(xx - 14, xx + 14, -140, 140, bed_top + 70, bed_top + 77, "ground", label="X way"))
    groups.append(write_group(mid, "carriage", c, {"axis": "Z", "sign": 1, "zero": "min", "world_axis": "x", "origin_x": zx0}, rig))
    # cross slide with gang plate + tools (X axis along world -Y)
    xs = [blk(-85, 85, -20, 130, bed_top + 77, ctr_z - 40, "cast", r=6, label="cross slide")]
    xs.append(blk(-80, 80, -20, 110, ctr_z - 40, ctr_z - 14, "ground", label="tool plate"))
    xs.append(blk(-45, 45, -20, 60, ctr_z - 14, ctr_z + 40, "dark", r=4, label="quick-change tool post"))
    xs.append(blk(-8, 8, -60, -20, ctr_z - 14, ctr_z - 2, "steel", label="tool holder"))
    insert = blk(-6, 6, -72, -60, ctr_z - 4, ctr_z - 1, "brass", label="tool 1 insert")
    xs.append(insert)
    groups.append(write_group(mid, "cross_slide", xs, {"axis": "X", "sign": -1, "zero": "tip", "tip_y": -72, "note": "tool tip sits at +radius (rear tooling), cutting edge faces -Y", "rides_on": "carriage"}, rig))
    rig["z_travel_dir"] = "+x away from chuck"
    finish(mid, groups, rig, spec)


# ---------------------------------------------------------------- plasma
def build_plasma(spec):
    mid = spec["id"]; X, Y, Z = ax(spec, "X"), ax(spec, "Y"), ax(spec, "Z")
    tx, ty = spec["work"]["table_mm"]
    rail_top = 920; slat_top = 800
    rig = {"machine_id": mid, "units": "mm", "slat_top_z": slat_top, "groups": [], "torch_axis": [0, 0]}
    f = []
    f.append(blk(-tx / 2 - 120, tx / 2 + 120, -ty / 2 - 60, ty / 2 + 60, 110, slat_top - 180, "paint", r=6, label="welded base"))
    pan = blk(-tx / 2 - 40, tx / 2 + 40, -ty / 2 - 40, ty / 2 + 40, slat_top - 260, slat_top + 30, "paint2", r=6, label="water pan")
    pan = pan - Pos(0, 0, slat_top - 60) * Box(tx + 40, ty + 40, 200)
    pan.color = C["paint2"]; pan.label = "water pan"; f.append(pan)
    f.append(blk(-tx / 2, tx / 2, -ty / 2, ty / 2, slat_top - 120, slat_top - 115, "water", label="water"))
    for i in range(14):  # slats
        x = -tx / 2 + 50 + i * (tx - 100) / 13
        f.append(blk(x - 2.5, x + 2.5, -ty / 2 + 10, ty / 2 - 10, slat_top - 110, slat_top, "steel", label="slat"))
    for sx in (-1, 1):
        x = sx * (tx / 2 + 90)
        f.append(blk(x - 45, x + 45, -ty / 2 - 160, ty / 2 + 160, slat_top - 180, rail_top - 30, "paint", r=6, label="side rail beam"))
        f.append(blk(x - 12, x + 12, -ty / 2 - 160, ty / 2 + 160, rail_top - 30, rail_top, "ground", label="Y linear guide"))
        f.append(blk(x + (20 if sx > 0 else -32), x + (32 if sx > 0 else -20), -ty / 2 - 160, ty / 2 + 160, rail_top - 60, rail_top - 25, "dark", label="Y belt"))
    for sx in (-1, 1):  # leveling caster kit, 1000 kg (39708)
        for sy in (-1, 1):
            cx_, cy_ = sx * (tx / 2 + 60), sy * (ty / 2 + 20)
            f.append(blk(cx_ - 55, cx_ + 55, cy_ - 55, cy_ + 55, 95, 110, "dark", r=4, label="caster plate"))
            f.append(cyl(45, 60, at=(cx_, cy_, 55), axis="x", col="rubber", label="caster wheel"))
            f.append(cyl(40, 12, at=(cx_ + 70 * sx, cy_, 6), col="rubber", label="leveling foot"))
    f += pendant(tx / 2 + 450, -ty / 2 - 150, 1150, yaw=-40)
    if (spec.get("torch") or {}).get("fitted"):  # owner confirmed 2026-12-05: table only, no cutter fitted
        f.append(blk(-tx / 2 - 520, -tx / 2 - 160, -200, 260, 0, 450, "accent", r=10, label=f"plasma source ({spec['torch']['fitted']})"))
    groups = [write_group(mid, "frame", f, {"axis": None}, rig)]
    g = []
    for sx in (-1, 1):
        x = sx * (tx / 2 + 90)
        g.append(blk(x - 55, x + 55, -110, 110, rail_top, rail_top + 180, "paint", r=10, label="gantry end"))
        g += motor((x + sx * 70, 0, rail_top + 60), axis="x" if sx > 0 else "-x", size=60, length=110, servo=True, label="Y servo")
    g.append(blk(-tx / 2 - 60, tx / 2 + 60, -60, 60, rail_top + 120, rail_top + 240, "alu", r=12, label="gantry bridge"))
    g.append(blk(-tx / 2, tx / 2, -64, -60, rail_top + 140, rail_top + 160, "ground", label="X linear guide"))
    g.append(blk(-tx / 2 - 40, tx / 2 + 40, -40, 40, rail_top + 240, rail_top + 290, "dark", r=6, label="cable chain"))
    groups.append(write_group(mid, "gantry", g, {"axis": "Y", "sign": 1, "zero": "mid"}, rig))
    c = [blk(-90, 90, -150, -60, rail_top + 80, rail_top + 250, "alu", r=8, label="X carriage")]
    c += motor((60, -105, rail_top + 290), axis="-z", size=60, length=110, servo=True, label="X servo + planetary")
    c += motor((-50, -105, rail_top + 330), axis="-z", size=57, length=70, label="Z stepper (NEMA 23)")
    groups.append(write_group(mid, "carriage", c, {"axis": "X", "sign": 1, "zero": "mid", "rides_on": "gantry"}, rig))
    # torch on the floating head; tip at machine Z (height above slats) at home = Z max
    tip = slat_top + Z["max_mm"]
    t = [blk(-45, 45, -180, -150, tip + 120, tip + 330, "alu", r=4, label="floating head")]
    t.append(cyl(16, 160, at=(0, -200, tip + 80), col="dark", label="machine torch", fil=3))
    t.append(cone(12, 5, 18, at=(0, -200, tip - 9), col="copper", label="shield cap", flip=False))
    t[-1] = Pos(0, 0, 0) * t[-1]
    t.append(blk(-30, 30, -215, -150, tip + 150, tip + 200, "dark", r=4, label="breakaway mount"))
    groups.append(write_group(mid, "torch", t, {"axis": "Z", "sign": 1, "zero": "max", "rides_on": "carriage"}, rig))
    rig["torch_axis"] = [0, -200]
    finish(mid, groups, rig, spec)


if __name__ == "__main__":
    want = sys.argv[1:]
    for f in sorted(os.listdir(SPECS)):
        if not f.startswith("tm-") or not f.endswith(".json"): continue
        spec = json.load(open(os.path.join(SPECS, f)))
        if want and spec["id"] not in want: continue
        fam = spec["family"]
        if fam == "mill": build_mill(spec, big=spec["id"] != "tm-440")
        elif fam == "router": build_router(spec)
        elif fam == "lathe": build_lathe(spec)
        elif fam == "plasma": build_plasma(spec)
