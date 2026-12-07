"""Build the 3D model from the part definitions: one STEP per made part (as drawn, in its own frame), assembly STEP per machine,
and a GLB per moving group for the twin / Nero Machine Logic (sim/models/<machine>/<group>.glb, Z-up, mm).

  python cad/build.py            # everything
  python cad/build.py glb        # only the GLBs
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "design"), str(ROOT / "tools")]
import build123d as bd  # noqa: E402
import params as P  # noqa: E402
import table  # noqa: E402
import gantry  # noqa: E402

OUT = HERE / "out"
STEP_DIR = HERE / "step"
GLB = ROOT / "sim" / "models"

COL = {"table.frame": (0.23, 0.25, 0.27), "table.cabinet": (0.36, 0.38, 0.40), "table.topbox": (0.33, 0.35, 0.37), "table.plates": (0.72, 0.74, 0.76),
       "table.hood": (0.40, 0.42, 0.44), "table.blower": (0.36, 0.38, 0.40), "table.filters": (0.93, 0.88, 0.74), "table.electrical": (0.86, 0.87, 0.85),
       "gantry.beams": (0.78, 0.80, 0.82), "gantry.x": (0.15, 0.16, 0.18), "gantry.bridge": (0.80, 0.82, 0.84), "gantry.y": (0.18, 0.20, 0.22),
       "gantry.z": (0.20, 0.22, 0.25), "gantry.elec": (0.85, 0.86, 0.84), "gantry.bed": (0.75, 0.77, 0.80)}

# moving groups for the twin: frame (table + beams), gantry (X), carriage (Y), head (Z)
MOVE = {"gantry.x": "gantry", "gantry.bridge": "gantry", "gantry.y": "carriage", "gantry.z": "head"}
Y_PARTS = {"DCG-401", "DCG-403", "DCG-405"}
Z_PARTS = {"DCG-402", "DCG-404", "DCG-406", "DCG-407", "DCG-B10", "DCG-B11", "DCG-B12", "DCG-B04"}


def mover(p):
    if p.pn in Z_PARTS:
        return "head"
    if p.pn in Y_PARTS:
        return "carriage"
    if p.pn == "DCG-B02":
        return None          # split below (X blocks ride with the gantry, Y blocks with the carriage)
    return MOVE.get(p.group, "frame")


def placed_by_group(parts, machine):
    groups = {}
    for p in parts:
        try:
            sols = p.placed()
        except Exception as e:
            print("skip", p.pn, e)
            continue
        for i, s in enumerate(sols):
            g = mover(p)
            if p.pn == "DCG-B02":
                g = "gantry" if i < 4 else "carriage"
            key = (machine if p.group.startswith("table") else "gantry-frame") if g == "frame" else g
            groups.setdefault(key, []).append((p, s))
    return groups


def export_glb(items, path):
    shapes = []
    for p, s in items:
        s.color = bd.Color(*COL.get(p.group, (0.5, 0.5, 0.5)))
        s.label = p.pn
        shapes.append(s)
    c = bd.Compound(children=shapes)
    path.parent.mkdir(parents=True, exist_ok=True)
    bd.export_gltf(c, str(path), binary=True, linear_deflection=0.6, angular_deflection=0.4)
    return path.stat().st_size


def main(only=None):
    tparts, gparts = table.PARTS, gantry.PARTS
    gt = placed_by_group(tparts, "table")
    gg = placed_by_group(gparts, "gantry")
    man = {}
    # table twin (no gantry)
    d = GLB / "ddt-38"
    sizes = {"table.glb": export_glb(gt["table"], d / "table.glb")}
    man["ddt-38"] = dict(files=sizes, total_bytes=sum(sizes.values()))
    # gantry machine: frame = table + beams, then gantry / carriage / head
    d = GLB / "dcg-38"
    sizes = {"frame.glb": export_glb(gt["table"] + gg.get("gantry-frame", []), d / "frame.glb")}
    for g in ("gantry", "carriage", "head"):
        sizes[f"{g}.glb"] = export_glb(gg[g], d / f"{g}.glb")
    man["dcg-38"] = dict(files=sizes, total_bytes=sum(sizes.values()))
    (GLB / "manifest.json").write_text(json.dumps(man, indent=1))
    print(json.dumps(man, indent=1))
    if only == "glb":
        return
    # STEP per made part + assemblies
    STEP_DIR.mkdir(exist_ok=True)
    masses = {}
    for p in tparts + gparts:
        try:
            s = p.solid()
        except Exception as e:
            print("solid fail", p.pn, e)
            continue
        masses[p.pn] = round(p.mass(), 3)
        if p.kind != "BUY":
            bd.export_step(s, str(STEP_DIR / f"{p.pn}.step"))
    (HERE / "masses.json").write_text(json.dumps(masses, indent=1))
    for name, items in (("DDT-38-ASM", gt["table"]), ("DCG-38-ASM", sum((gg[k] for k in gg), []))):
        c = bd.Compound(children=[s for _, s in items])
        bd.export_step(c, str(STEP_DIR / f"{name}.step"))
        print("wrote", name)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
