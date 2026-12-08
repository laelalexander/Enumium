"""Half/full axial section of an actuator built by a module's build(), to PNG (true CAD section)."""
import sys, importlib
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from build123d import Plane, Face, Box, Pos

def section_polys(shape):
    """Faces of shape cut by the XZ plane -> list of polygon point lists (x, z)."""
    cutter = Plane.XZ
    sec = shape.intersect(Face.make_rect(400, 400, cutter)) if False else None
    polys = []
    try:
        res = shape & (Pos(0, 0, 0) * Box(400, 0.001, 400))
    except Exception:
        return polys
    for f in res.faces():
        n = f.normal_at()
        if abs(n.Y) < 0.9:
            continue
        for w in [f.outer_wire()]:
            pts = [(v.X, v.Z) for v in w.positions([i / 200 for i in range(201)])]
            polys.append((pts, [[(v.X, v.Z) for v in iw.positions([i / 120 for i in range(121)])] for iw in f.inner_wires()]))
    return polys

ARGS = []
def main(modname, out):
    mod = importlib.import_module(modname)
    parts, env, summary = mod.build(*ARGS)
    fig, ax = plt.subplots(figsize=(11, 8.5), dpi=150)
    pal = ["#8fa9c4", "#a9c48f", "#c4a98f", "#c48fa9", "#8fc4b8", "#b8b8b8", "#c4c08f", "#9f8fc4", "#666666"]
    for i, (name, part) in enumerate(parts.items()):
        for pts, holes in section_polys(part):
            ax.add_patch(Polygon(pts, closed=True, fc=pal[i % len(pal)], ec="k", lw=0.6, hatch="////", alpha=0.95))
        ax.plot([], [], color=pal[i % len(pal)], lw=8, label=name)
    for name, part in env.items():
        for pts, holes in section_polys(part):
            ax.add_patch(Polygon(pts, closed=True, fc="#f2e3b3", ec="#7a6a2a", lw=0.5, alpha=0.9))
    ax.plot([], [], color="#f2e3b3", lw=8, label="bought parts (envelopes)")
    ax.axhline(0, color="none")
    ax.set_aspect("equal"); ax.autoscale_view()
    ax.axvline(0, color="r", lw=0.5, ls="-.")
    ax.set_xlabel("radius [mm]"); ax.set_ylabel("axial Z [mm] (output up)")
    ax.legend(loc="upper left", fontsize=7, bbox_to_anchor=(1.01, 1))
    ax.set_title(f"{(ARGS[0] if ARGS else modname).upper()} axial section - CAD check view", fontsize=11)
    fig.tight_layout(); fig.savefig(out); print("wrote", out)

if __name__ == "__main__":
    ARGS.extend(sys.argv[3:]); main(sys.argv[1], sys.argv[2])
