"""Rev D.6 (ECO-D24) seat-installation tooling: TL-S1 guide-post alignment + bonding fixture, TL-S2F floor drill
template (post bases), TL-S2W wall drill templates L/R (top brackets), TL-S3 RECARO bracket match-drill jig,
TL-S4 crush-cartridge pre-crush / acceptance platens. Exports out_d6/seat-tooling/{step,stl}/ + seat-tooling.json."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("HX_REV", "D6")
from build123d import export_step, export_stl      # noqa: E402
import chassis_params as C                          # noqa: E402
import hx1_model as M                               # noqa: E402
import revd_body as RB                              # noqa: E402
import seat_model as SM                             # noqa: E402

box, rbox, cyl_x, cyl_y, cyl_z = M.box, M.rbox, M.cyl_x, M.cyl_y, M.cyl_z
OUT = os.path.join(os.path.dirname(HERE), "out_d6", "seat-tooling")
PX, PY = C.POST_X, C.CRADLE_Y


def tl_s1():
    """Post alignment + bonding fixture: 20 mm MIC-6 plate frame at WL 330 with 4 Ø25 H7 hardened bushes on the post
    pattern (posts engage 34 mm), 4 screw-jack legs to the floor, and an aft datum arm that pins into the two BH3
    shoulder-anchor holes (STA -23 face, BL +-95, WL 780): locates x, y and z of every post to +-0.2."""
    z0 = C.POST_TOP_Z - 34.0
    x0, x1 = PX[0] - 60, PX[1] + 60
    f = rbox(x0, x1, -PY - 50, PY + 50, z0, z0 + 20, 6)
    f -= rbox(x0 + 70, x1 - 70, -PY + 60, PY - 60, z0 - 1, z0 + 21, 10)          # open centre (weight, access)
    for x in PX:
        for sy in (1, -1):
            f -= cyl_z(x, sy * PY, 25.0, z0 - 5, z0 + 25)                          # Ø25 H7 bush bores (posts)
            f += cyl_z(x, sy * PY, 40.0, z0 + 20, z0 + 45) - cyl_z(x, sy * PY, 25.0, z0 + 15, z0 + 50)   # bush bosses
    for x, sy in ((x0 + 25, 1), (x0 + 25, -1), (x1 - 25, 1), (x1 - 25, -1)):     # screw-jack legs (M16) to the floor
        zf = RB.zb(x) + C.WALL_CELL
        f += cyl_z(x, sy * (PY + 25), 30.0, zf + 6, z0) - cyl_z(x, sy * (PY + 25), 14.0, zf, z0 + 25)
        f += cyl_z(x, sy * (PY + 25), 60.0, zf, zf + 6)                            # swivel foot (rubber faced)
    # aft datum arm to BH3: 2 tubes up to a cross bar with Ø12 h6 pins into the shoulder-anchor holes
    xa = C.HARNESS_ANCHORS["shoulder"][0] - 20 + C.BH_T["BH3"] / 2            # BH3 front face STA
    za = C.HARNESS_ANCHORS["shoulder"][2]
    for sy in (1, -1):
        f += M.rod((x0 + 10, sy * 120, z0 + 10), (xa + 40, sy * 120, za), 30.0)
    f += rbox(xa + 2, xa + 42, -140, 140, za - 25, za + 25, 5)
    for sy in (1, -1):
        f += cyl_x(sy * C.HARNESS_ANCHORS["shoulder"][1], za, 12.0, xa - 30, xa + 2)   # datum pins Ø12 h6 into BH3
    for x in (x0 + 25, x1 - 25):
        f -= cyl_z(x, 0, 20.0, z0 - 5, z0 + 25)                                    # Ø20 H7 datum bushes (inspection)
    return f


def tl_s2f():
    """Floor drill template: 8 mm Al plate following the cockpit floor (each pad machined to the floor IML), 16 drill
    bushes Ø8.5 for the base inserts (pot bore Ø20 drilled after with the step bush), 2 Ø20 H7 datum bushes aligned to TL-S1."""
    t = None
    for x in PX:
        for sy in (1, -1):
            zf = RB.zb(x) + C.WALL_CELL
            p = rbox(x - 60, x + 60, sy * PY - 60, sy * PY + 60, zf, zf + 8, 4)
            for dx in (-28, 28):
                for dy in (-28, 28):
                    p -= cyl_z(x + dx, sy * PY + dy, 20.0, zf - 2, zf + 12)        # Ø20 step-bush bores (pot Ø20 / drill Ø8.5)
            p -= cyl_z(x, sy * PY, 25.0, zf - 2, zf + 12)                          # post datum bore Ø25 H7
            t = p if t is None else t + p
    zm = RB.zb(PX[0]) + C.WALL_CELL
    for sy in (1, -1):        # tie bars between the pads (fore-aft) and across
        t += box(PX[0] + 55, PX[1] - 55, sy * PY - 15, sy * PY + 15, zm + 8, zm + 20)
    for x in PX:
        zf = RB.zb(x) + C.WALL_CELL
        t += box(x - 15, x + 15, -PY + 55, PY - 55, zf + 8, zf + 20)
    return t


def tl_s2w():
    """Side-wall drill templates L/R: 6 mm Al plates on the Zylon panel face, 4 bush bores Ø20 per post bracket
    (M8 potted inserts), located on the bonded guide posts (Ø19 h7 spigot into the post bore)."""
    t = None
    for sy in (1, -1):
        for x in PX:
            wy = RB.tub_hw(x) - C.WALL_CELL - C.ZYLON_T
            ztp = SM.beam_z0(x) + SM.beam_h() + 24.0
            p = rbox(x - 60, x + 60, min(sy * (wy - 6), sy * wy), max(sy * (wy - 6), sy * wy), ztp - 20, ztp + 60, 4)
            for dx in (-25, 25):
                p -= cyl_y(x + dx, ztp + 18, 20.0, sy * (wy - 10), sy * (wy + 4))
            p += rbox(x - 15, x + 15, min(sy * PY, sy * (wy - 6)), max(sy * PY, sy * (wy - 6)), ztp + 40, ztp + 55, 3)
            p += cyl_z(x, sy * PY, 18.98, ztp - 20, ztp + 55)    # Ø19 h7 locating spigot into the bonded post bore
            t = p if t is None else t + p
    return t


def tl_s3():
    """RECARO bracket match-drill jig: two 15 mm side plates at the seat mount faces (BL +-255.5) on a base frame;
    hardened drill bushes on the seat's own hole pattern (verified on the delivered seat, FA-S1) drill both brackets
    ST-C57-1 as a pair. Jig works in the seat frame: base plane horizontal."""
    yf = C.SEAT_MOUNT_FACE_Y
    j = box(-260, 260, -yf - 40, yf + 40, -200, -185)                         # base plate (seat frame: a, y, b)
    for sy in (1, -1):
        sp = box(-230, 230, min(sy * yf, sy * (yf + 15)), max(sy * yf, sy * (yf + 15)), -185, 40)
        for a, b in C.SEAT_MOUNTS_AB:
            sp -= cyl_y(a, b, 12.0, sy * (yf - 2), sy * (yf + 20))                # Ø12 H7 bush bores (DIN 179 bush Ø8.5)
        sp -= cyl_y(0, -130, 20.0, sy * (yf - 2), sy * (yf + 20))                 # Ø20 datum bush (H-point plumb line)
        j += sp
        j += box(-30, 30, min(sy * (yf + 15), sy * (yf + 35)), max(sy * (yf + 15), sy * (yf + 35)), -185, -40)   # gussets
    return j


def tl_s4():
    """Crush-cartridge pre-crush / acceptance platens for a UTM: lower platen with a Ø27.8 h7 spigot (cartridge bore),
    upper platen with a Ø28.5 clearance bore; 3 mm pre-crush per cartridge, 1 per batch crushed 75 mm for the curve."""
    lo = cyl_z(0, 0, 160.0, -25, 0) + cyl_z(0, 0, 27.8, 0, 130)
    lo -= cyl_z(0, 0, 12.0, -30, 140)
    up = cyl_z(0, 0, 160.0, 160, 185) - cyl_z(0, 0, 28.5, 155, 190)
    up += cyl_z(0, 0, 50.0, 185, 235) - cyl_z(0, 0, 20.0, 200, 240)            # UTM adaptor shank (Ø20 pin)
    return lo + up


TOOLS = {
    "TL-S1": (tl_s1, "Guide-post alignment + bonding fixture", "MIC-6 Al plate 20, steel bushes"),
    "TL-S2F": (tl_s2f, "Floor drill template (post bases)", "6061-T6 plate 8, DIN 179 bushes"),
    "TL-S2W": (tl_s2w, "Side-wall drill templates L/R (top brackets)", "6061-T6 plate 6, DIN 179 bushes"),
    "TL-S3": (tl_s3, "RECARO bracket match-drill jig", "6061-T6 plate 15, hardened bushes"),
    "TL-S4": (tl_s4, "Crush-cartridge pre-crush / test platens", "4140 QT, ground"),
}


def run():
    for d in ("step", "stl"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    meta = {}
    for pid, (fn, nm, mat) in TOOLS.items():
        s = fn()
        f = pid + "_" + "".join(ch if ch.isalnum() else "-" for ch in nm)[:40].strip("-") + "_mm.step"
        export_step(s, os.path.join(OUT, "step", f))
        export_stl(s, os.path.join(OUT, "stl", pid + ".stl"), tolerance=0.3, angular_tolerance=0.2)
        bb = s.bounding_box()
        rho = 7.85 if "4140" in mat else 2.70
        meta[pid] = dict(name=nm, qty=1, material=mat, kind="TOOL", step=f, volume_cm3=round(s.volume / 1000, 1), density=rho,
                         mass_kg=round(s.volume / 1e6 * rho, 2),
                         bbox=[[round(v, 1) for v in (bb.min.X, bb.min.Y, bb.min.Z)], [round(v, 1) for v in (bb.max.X, bb.max.Y, bb.max.Z)]],
                         cg=[round(v, 1) for v in tuple(s.center())])
        print(pid, nm, meta[pid]["mass_kg"], "kg", meta[pid]["bbox"])
    json.dump(meta, open(os.path.join(OUT, "seat-tooling.json"), "w"), indent=1)


if __name__ == "__main__":
    run()
