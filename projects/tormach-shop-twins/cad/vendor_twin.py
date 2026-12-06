"""Rebuild a twin's motion groups from the manufacturer's published STEP model (1:1 geometry).

The manufacturer's files are proprietary: this tool reads them where they sit on the shop PC and writes the
result to sim/models-vendor/<id>/, which is git-ignored and never synced. The twin loads models-vendor/ in place
of models/ when it is there, so the public copy keeps the styled CONCEPT geometry.

Usage
  python vendor_twin.py list  <config.json>   # print every solid (index, label, bbox in the twin frame)
  python vendor_twin.py build <config.json>   # write GLBs + rig.json + manifest entry

Config (one per machine, kept beside the vendor files, see vendor-configs/*.example.json):
  machine_id     twin id, e.g. "tm-440"
  step           path to the vendor STEP (absolute, or relative to the config file)
  up             vendor up axis: "Y" (SolidWorks default) or "Z"
  yaw_deg        rotation about the twin's Z after the up fix, so +X is to the operator's right and +Y away
  offset_mm      [dx, dy, dz] after rotation: puts the spindle/torch axis at X=0 Y=0 and the floor at Z=0
  model_pose     machine position (mm, machine coords) at which the vendor drew the moving parts
  groups         ordered list; each {name, axis, sign, zero, ...rig fields..., select, colour, force_colour}
                 select: list of solid indices | {"labels": [regex]} | {"box": [[x0,y0,z0],[x1,y1,z1]]}
                         (solid centre inside the box) | {"cut_box": [[...],[...]]} (boolean-splits whatever
                         remains by the box) | "rest" (everything not yet taken; use for the frame)
  keep_twin      group names copied from the CONCEPT twin (e.g. the tool, when the vendor model has none)
  rig            extra rig fields measured on the vendor model: table_top_z, tool_z_at_home, spindle_axis,
                 slat_top_z, torch_axis (and for lathes carriage.origin_x, cross_slide.tip_y, spindle.centre)
Groups are moved from model_pose to the twin's zero pose with the same offsets the twin applies at run time,
so a group is exported exactly where the twin expects it.
"""
import json, os, re, shutil, sys
from build123d import Color, Compound, Location, Box, Pos, export_gltf, import_step, Axis

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SPECS = os.path.join(ROOT, "specs")
VENDOR_MODELS = os.path.join(ROOT, "sim", "models-vendor")
CONCEPT_MODELS = os.path.join(ROOT, "sim", "models")

COL = {"cast": (0.23, 0.25, 0.28), "paint": (0.88, 0.89, 0.90), "paint2": (0.62, 0.65, 0.69), "dark": (0.10, 0.11, 0.12),
       "steel": (0.74, 0.76, 0.78), "alu": (0.78, 0.80, 0.83), "accent": (0.95, 0.47, 0.10), "glass": (0.15, 0.22, 0.30)}


def load_cfg(p):
    cfg = json.load(open(p)); base = os.path.dirname(os.path.abspath(p))
    if not os.path.isabs(cfg["step"]): cfg["step"] = os.path.join(base, cfg["step"])
    return cfg


def solids_in_twin_frame(cfg):
    shape = import_step(cfg["step"])
    sols = list(shape.solids())
    named = []  # (TShape partner, label path) from the assembly tree; vendor part names survive the import here

    def walk(node, path):
        lab = node.label or ""
        p = f"{path}/{lab}" if lab else path
        kids = list(getattr(node, "children", []) or [])
        if kids:
            for k in kids: walk(k, p)
        else:
            for so in node.solids(): named.append((so.wrapped, p.strip("/")))
    walk(shape, "")
    loc = Location()
    if cfg.get("up", "Y").upper() == "Y": loc = Location((0, 0, 0), (1, 0, 0), 90) * loc  # Y up -> Z up
    if cfg.get("yaw_deg"): loc = Location((0, 0, 0), (0, 0, 1), cfg["yaw_deg"]) * loc
    off = cfg.get("offset_mm", [0, 0, 0]); loc = Location(tuple(off)) * loc
    out = []
    for i, s in enumerate(sols):
        lab = next((n for w, n in named if w.IsPartner(s.wrapped)), "")
        t = s.moved(loc); t.label = lab or f"solid{i}"; out.append(t)
    return out


def centre(s):
    b = s.bounding_box(); return ((b.min.X + b.max.X) / 2, (b.min.Y + b.max.Y) / 2, (b.min.Z + b.max.Z) / 2)


def inside(p, box):
    (x0, y0, z0), (x1, y1, z1) = box; return x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and z0 <= p[2] <= z1


def axis_spec(mid):
    spec = json.load(open(os.path.join(SPECS, f"{mid}.json")))
    return spec, {a["name"]: a for a in spec["axes"]}


def run_offset(family, name, P, A, rig):
    """The offset (twin frame, mm) the twin's applyPose adds to a group at machine position P."""
    md = lambda n: (A[n]["min_mm"] + A[n]["max_mm"]) / 2
    if family == "mill":
        dx, dy, dz = P["X"] - md("X"), P["Y"] - md("Y"), P["Z"] - A["Z"]["max_mm"]
        return {"table": (-dx, -dy, 0), "saddle": (0, -dy, 0), "head": (0, 0, dz)}.get(name, (0, 0, 0))
    if family in ("router", "plasma"):
        dx, dy, dz = P["X"] - md("X"), P["Y"] - md("Y"), P["Z"] - A["Z"]["max_mm"]
        return {"gantry": (0, dy, 0), "carriage": (dx, dy, 0), "head": (dx, dy, dz), "torch": (dx, dy, dz)}.get(name, (0, 0, 0))
    if family == "lathe":
        ox = rig["carriage"]["origin_x"]; ty = rig["cross_slide"]["tip_y"]
        return {"carriage": (ox + P["Z"], 0, 0), "cross_slide": (ox + P["Z"], P["X"] - ty, 0)}.get(name, (0, 0, 0))
    return (0, 0, 0)


def make_part(sel, spec):
    """A part the vendor model lacks, built from published dimensions (marked CONCEPT in the rig).
    {"make": "tslot_table", "centre": [x, y], "top_z": z, "h": mm}  table L x W, slot count and width from the spec
    {"make": "box", "bounds": [[x0, y0, z0], [x1, y1, z1]]}"""
    if sel["make"] == "box":
        (x0, y0, z0), (x1, y1, z1) = sel["bounds"]
        return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)
    if sel["make"] == "tslot_table":
        L, W = spec["work"]["table_mm"]; n = spec["work"]["t_slots"]["count"]; sw = spec["work"]["t_slots"]["width_mm"]
        (cx, cy), top, H = sel["centre"], sel["top_z"], sel["h"]
        t = Pos(cx, cy, top - H / 2) * Box(L, W, H)
        for i in range(n):
            y = cy - W / 2 + W / (n + 1) * (i + 1)
            t = t - Pos(cx, y, top - sw * 0.85 / 2) * Box(L + 2, sw, sw * 0.85)
            t = t - Pos(cx, y, top - sw * 0.85 - sw * 0.6 / 2) * Box(L + 2, sw * 1.7, sw * 0.6)
        return t
    raise ValueError(f"unknown make {sel['make']}")


_CONCEPT = {}


def concept_parts(mid, c):
    """Parts taken from the CONCEPT twin (cad/out/<id>/<id>-ASM.step, already in the twin frame), for shop options the
    vendor model does not show: {"labels": [regex], "exclude": [regex], "offset_mm": [dx, dy, dz]}. Placed with offset_mm."""
    if mid not in _CONCEPT:
        _CONCEPT[mid] = solids_in_twin_frame({"step": os.path.join(HERE, "out", mid, f"{mid}-ASM.step"), "up": "Z"})
    rx = [re.compile(r, re.I) for r in c["labels"]]; ex = [re.compile(r, re.I) for r in c.get("exclude", [])]
    off = c.get("offset_mm", [0, 0, 0]); out = []
    for s in _CONCEPT[mid]:
        name = s.label.split("/")[-1]
        if any(r.search(name) for r in rx) and not any(r.search(name) for r in ex):
            t = s.moved(Location(tuple(off))); t.label = name; t.color = s.color; out.append(t)
    return out


def cmd_list(cfg):
    for i, s in enumerate(solids_in_twin_frame(cfg)):
        b = s.bounding_box()
        print(f"{i:4d}  {s.label[:40]:40s}  min ({b.min.X:8.1f} {b.min.Y:8.1f} {b.min.Z:8.1f})  max ({b.max.X:8.1f} {b.max.Y:8.1f} {b.max.Z:8.1f})")


def cmd_build(cfg):
    mid = cfg["machine_id"]; spec, A = axis_spec(mid); fam = spec["family"]
    sols = solids_in_twin_frame(cfg); free = list(range(len(sols))); pieces = {i: sols[i] for i in free}
    extra = cfg.get("rig", {}); lathe_rig = {g["name"]: g for g in cfg["groups"]}
    os.makedirs(os.path.join(VENDOR_MODELS, mid), exist_ok=True)
    rig = {"machine_id": mid, "units": "mm", "groups": [], "source": "manufacturer STEP (private copy, not distributed)",
           **{k: v for k, v in extra.items()}}
    P = cfg["model_pose"]; P = {k: float(P[k]) for k in P}
    taken = {}
    for g in cfg["groups"]:
        sel = g.get("select", []); got = []
        if sel == "rest": got = [pieces[i] for i in free]; free = []
        elif isinstance(sel, list): got = [pieces[i] for i in sel if i in free]; free = [i for i in free if i not in sel]
        elif "concept" in sel:
            got = concept_parts(mid, sel["concept"])
        elif "labels" in sel:
            rx = [re.compile(r, re.I) for r in sel["labels"]]; hit = [i for i in free if any(r.search(pieces[i].label) for r in rx)]
            got = [pieces[i] for i in hit]; free = [i for i in free if i not in hit]
        elif "box" in sel and "make" not in sel:
            hit = [i for i in free if inside(centre(pieces[i]), sel["box"])]; got = [pieces[i] for i in hit]; free = [i for i in free if i not in hit]
        elif "cut_box" in sel:
            (x0, y0, z0), (x1, y1, z1) = sel["cut_box"]
            tool = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)
            for i in list(free):
                s = pieces[i]; a = s & tool
                if a is not None and a.volume > 1e-3:
                    got.append(a); r = s - tool; pieces[i] = r; r.label = s.label
        elif "make" in sel:
            got = [make_part(sel, spec)]
        if not got: print(f"warning: group {g['name']} selected nothing"); continue
        off = run_offset(fam, g["name"], P, A, lathe_rig)
        moved = [x.moved(Location((-off[0], -off[1], -off[2]))) for x in got]
        c = COL.get(g.get("colour", "paint"))
        for x, src in zip(moved, got):
            # keep the manufacturer's part colours; "colour" in the config only fills parts that have none
            x.color = src.color if (getattr(src, "color", None) is not None and not g.get("force_colour")) else Color(*c)
            if not x.label or x.label.startswith("solid"): x.label = g["name"]
        comp = Compound(children=moved, label=g["name"])
        export_gltf(comp, os.path.join(VENDOR_MODELS, mid, f"{g['name']}.glb"), binary=True, linear_deflection=0.4, angular_deflection=0.3)
        entry = {k: v for k, v in g.items() if k not in ("select", "colour", "force_colour")}; entry["file"] = f"{g['name']}.glb"
        rig["groups"].append(entry); taken[g["name"]] = comp
    if free: print(f"note: {len(free)} solids not assigned to any group (left out): {free[:20]}")
    if cfg.get("keep_twin"):
        crig = json.load(open(os.path.join(CONCEPT_MODELS, mid, "rig.json")))
        for g in crig["groups"]:
            if g["name"] in cfg["keep_twin"]:
                shutil.copy(os.path.join(CONCEPT_MODELS, mid, g["file"]), os.path.join(VENDOR_MODELS, mid, g["file"]))
                rig["groups"].append(g)
    asm = Compound(children=list(taken.values())); bb = asm.bounding_box()
    rig["bbox_mm"] = [[round(bb.min.X, 1), round(bb.min.Y, 1), round(bb.min.Z, 1)], [round(bb.max.X, 1), round(bb.max.Y, 1), round(bb.max.Z, 1)]]
    rig["grade"] = "MANUFACTURER GEOMETRY (published STEP, 1:1 exterior; internals and shop options per survey)"
    json.dump(rig, open(os.path.join(VENDOR_MODELS, mid, "rig.json"), "w"), indent=1)
    sizes = {g["file"]: os.path.getsize(os.path.join(VENDOR_MODELS, mid, g["file"])) for g in rig["groups"]}
    man_p = os.path.join(VENDOR_MODELS, "manifest.json"); man = json.load(open(man_p)) if os.path.exists(man_p) else {}
    man[mid] = {"files": sizes, "total_bytes": sum(sizes.values())}; json.dump(man, open(man_p, "w"), indent=1)
    print(mid, "bbox", rig["bbox_mm"], "groups", [g["name"] for g in rig["groups"]])


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("list", "build"): print(__doc__); sys.exit(2)
    c = load_cfg(sys.argv[2]); (cmd_list if sys.argv[1] == "list" else cmd_build)(c)
