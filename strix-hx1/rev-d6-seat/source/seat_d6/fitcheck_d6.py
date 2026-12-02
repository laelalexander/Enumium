"""Rev D.6 seat fit check on the CAD meshes (HX_REV=D6, out_d6/stl): static clashes of the seat installation with the
chassis, the 75 mm stroke sweep (seat + cradle moved down in 5 mm steps against every fixed part), helmet clearance to
the roll-over line / canopy / hump inner skin / BH3, eye position and over-nose vision, pedal reach."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("HX_REV", "D6")
import numpy as np                                    # noqa: E402
import trimesh                                        # noqa: E402
import chassis_params as C                            # noqa: E402
import revd_body as RB                                # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "out_d6")
ST = os.path.join(OUT, "stl")
MOVING = ["ST-C53R", "ST-C57-1", "ST-C57-2", "ST-C57-3"]
GUIDED = ["ST-C58", "ST-C59", "ST-C60", "ST-C54B"]     # the stroking system itself (bushings slide on the posts)
mesh = {os.path.basename(f)[:-4]: trimesh.load(os.path.join(ST, f), force="mesh") for f in os.listdir(ST) if f.endswith(".stl")}
fixed = [k for k in mesh if k not in MOVING + GUIDED]
res = dict(static=[], stroke=[], helmet={}, vision={}, pedals={})


def clash(a, b, dz=0.0, n=6000):
    A = mesh[a].copy()
    A.apply_translation([0, 0, -dz])
    lo = np.maximum(A.bounds[0], mesh[b].bounds[0]) - 1
    hi = np.minimum(A.bounds[1], mesh[b].bounds[1]) + 1
    if np.any(hi < lo):
        return 0
    P = A.sample(n)
    P = P[np.all((P >= lo) & (P <= hi), axis=1)]
    if not len(P):
        return 0
    return int(mesh[b].contains(P).sum())


for m in MOVING + GUIDED:
    for f in fixed:
        if m in ("ST-C58", "ST-C60", "ST-C54B") and f in ("ST-C01", "ST-C64"):
            continue      # posts / bases / cartridges stand on the floor (contact by design)
        if m == "ST-C59" and f in ("ST-C01", "ST-C64"):
            continue      # top brackets bolt to the side wall through the Zylon panel
        n = clash(m, f)
        if n:
            res["static"].append(dict(part=m, against=f, n=n))
for dz in range(5, int(C.SEAT_EA_STROKE) + 1, 5):
    hits = []
    for m in MOVING:
        for f in fixed + ["ST-C58", "ST-C59", "ST-C60"]:
            n = clash(m, f, dz, 4000)
            if n and not (m == "ST-C57-2" and f in ("ST-C58",)):
                hits.append((m, f, n))
    res["stroke"].append(dict(dz=dz, hits=hits))
# minimum vertical gap under the moving parts (ray cast down, cradle + seat) at rest
P = np.vstack([mesh[m].sample(20000) for m in MOVING])
P = P[np.argsort(P[:, 2])][:4000]
others = trimesh.util.concatenate([mesh[f] for f in fixed])
loc, idx_ray, _ = others.ray.intersects_location(P, np.tile([0, 0, -1.0], (len(P), 1)), multiple_hits=False)
gaps = P[idx_ray][:, 2] - loc[:, 2]
res["min_gap_under_moving_mm"] = round(float(gaps.min()), 1)
res["min_gap_at"] = [round(v) for v in P[idx_ray][np.argmin(gaps)]]
# helmet
p = C.pilot_points()
hc = np.array([p["head_c"][0], 0.0, p["head_c"][1]])
sph = trimesh.creation.icosphere(subdivisions=3, radius=C.HELMET_R)
sph.apply_translation(hc)
inner = {}
for f in ("ST-C01", "ST-C02", "ST-C31", "ST-C32", "ST-C14", "ST-C21", "ST-C53R"):
    q = trimesh.proximity.closest_point(mesh[f], sph.vertices)
    d = np.linalg.norm(q[0] - sph.vertices, axis=1)
    inside = mesh[f].contains(sph.vertices)
    inner[f] = round(float(np.where(inside, -d, d).min()), 1)
rl = C.rollover_line_z(p["head_top"][0]) - p["head_top"][1]
res["helmet"] = dict(centre=[round(v) for v in hc], top=round(p["head_top"][1]), clearance_to_parts_mm=inner,
                     rollover_clearance_mm=round(rl, 1), rollover_required_mm=C.ROLLOVER_CLEARANCE_MIN)
# vision: eye to the opaque nose / hood ahead of the glass (STA >= 1410) at the centreline
ex, ez = p["eye"]
ang = max(math.degrees(math.atan2(RB.ztop(x) - ez, x - ex)) for x in np.arange(1410, 3200, 10))
res["vision"] = dict(eye=[round(ex), round(ez)], over_nose_deg=round(-ang, 1), rev_d_over_nose_deg=-1.0)
x0, x1 = C.PEDAL_X_D6
res["pedals"] = dict(heel_95=[round(v) for v in p["heel"]], pedal_box=[x0, x1], adjust=C.PEDAL_ADJUST,
                     note="95th-pct heel at STA %.0f; pedal faces adjust STA %.0f..%.0f" % (p["heel"][0], x0 + 74, x0 + 74 + C.PEDAL_ADJUST))
json.dump(res, open(os.path.join(OUT, "fitcheck_d6.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
