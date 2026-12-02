"""Rev D.6 (ECO-D24) seat installation solids: RECARO envelope (bought part), stroking cradle, guide posts, crush
cartridges, post brackets / bases, cradle harness lugs. Vehicle axes, mm. Imported by chassis_model.build()."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np                                  # noqa: E402
from build123d import Polyline, Pos, Solid, extrude, make_face, Plane, Location   # noqa: E402
import chassis_params as C                          # noqa: E402
import hx1_model as M                               # noqa: E402
import recaro as R                                  # noqa: E402
import revd_body as RB                              # noqa: E402

box, rbox, cyl_x, cyl_y, cyl_z = M.box, M.rbox, M.cyl_x, M.cyl_y, M.cyl_z


def floor_z(x):
    return RB.zb(x) + C.WALL_CELL


def seat_xz(a, b):
    p = R.place([(a, b)], (C.H_POINT[0], C.H_POINT[2]), C.SEAT_TILT)[0]
    return float(p[0]), float(p[1])


def _prism_xz(pts, y0, y1):
    """Extrude a closed (x, z) polygon between y0 and y1."""
    w = Polyline(*[(x, y0, z) for x, z in pts], close=True)
    return extrude(make_face(w), amount=y1 - y0, dir=(0, 1, 0))


def recaro_envelope():
    """ST-C53R: envelope of the RECARO full bucket from the customer drawing (side silhouette x width bands, seating
    cavity removed, belt slots and side-mount bosses). For fit, clearance and mass properties only: the seat is bought."""
    H = (C.H_POINT[0], C.H_POINT[2])
    sil = R.place(R.SIL, H, C.SEAT_TILT)
    body = _prism_xz([tuple(p) for p in sil], -255.5, 255.5)
    cav = R.place([(-178, -88), (-238, 170), (-262, 400), (-250, 600), (-235, 900), (700, 900), (700, -88)], H, C.SEAT_TILT)
    body -= _prism_xz([tuple(p) for p in cav], -212.0, 212.0)
    # head-restraint band narrower (half width 150 above b = 640) [verify FA-S1]
    for sy in (1, -1):
        cut = R.place([(-500, 640), (300, 640), (300, 1000), (-500, 1000)], H, C.SEAT_TILT)
        body -= _prism_xz([tuple(p) for p in cut], min(sy * 150.0, sy * 300.0), max(sy * 150.0, sy * 300.0))
    # shoulder-belt slots (2) through the back, 50 x 25
    for sy in (1, -1):
        a, b = R.SLOT
        slot = R.place([(a - 80, b - 12.5), (a + 80, b - 12.5), (a + 80, b + 12.5), (a - 80, b + 12.5)], H, C.SEAT_TILT)
        body -= _prism_xz([tuple(p) for p in slot], sy * 75.0 - 25.0, sy * 75.0 + 25.0)
    # side-mount bosses (4) M8, 30 dia, standing 0 .. 0 proud: boss face on y = +-255.5
    for a, b in C.SEAT_MOUNTS_AB:
        x, z = seat_xz(a, b)
        for sy in (1, -1):
            body += cyl_y(x, z, 30.0, sy * 240.0, sy * C.SEAT_MOUNT_FACE_Y)
            body -= cyl_y(x, z, 8.0, sy * 230.0, sy * 260.0)
    return body


def beam_z0(x):
    """Side-beam bottom at station x (rest position): inclined BEAM_RISE between the posts."""
    return C.BEAM_Z[0] + C.BEAM_RISE * (x - C.POST_X[0]) / (C.POST_X[1] - C.POST_X[0])


def beam_h():
    return C.BEAM_Z[1] - C.BEAM_Z[0]


def mount_points():
    return [(seat_xz(a, b), a) for a, b in C.SEAT_MOUNTS_AB]


def cradle():
    """ST-C57: stroking cradle. -1 side brackets L/R (FIA seat brackets, 7075-T7351 6 mm), -2 side beams L/R
    (7075-T7351 52 x 40 bar, 2 post bores each with PTFE-lined bushings), -3 front cross tube (7075 38.1 x 3.2) with
    crotch lugs, lap lugs on the side beams. Returns dict pid -> (solid, info)."""
    yf = C.SEAT_MOUNT_FACE_Y
    bz0, bz1 = C.BEAM_Z
    bx0, bx1 = C.BEAM_X
    yb0, yb1 = yf + 6.5, yf + 6.5 + C.BEAM_W            # beam inner / outer face |y|
    (xr, zr), _ = mount_points()[1]
    (xf, zf_), _ = mount_points()[0]
    out = {}
    brk, beams = None, None
    for sy in (1, -1):
        # -1 side bracket: plate in y [yf+0.5, yf+8.5], outline round both seat holes and down over the beam side face
        hh = beam_h()
        pts = [(bx0 + 30, beam_z0(bx0 + 30) + 4), (bx1 - 40, beam_z0(bx1 - 40) + 4), (bx1 - 40, beam_z0(bx1 - 40) + hh),
               (xf + 55, zf_ - 10), (xf + 30, zf_ + 30), (xf - 30, zf_ + 30), (xr + 40, zr + 30), (xr - 30, zr + 30),
               (bx0 + 30, beam_z0(bx0 + 30) + hh + 10)]
        b_ = _prism_xz(pts, min(sy * (yf + 0.5), sy * (yf + 6.5)), max(sy * (yf + 0.5), sy * (yf + 6.5)))
        for x, z in ((xr, zr), (xf, zf_)):
            b_ -= cyl_y(x, z, 8.5, sy * (yf - 5), sy * (yf + 15))                 # seat bolts M8 (FIA 253-16)
        for x in np.linspace(bx0 + 60, bx1 - 70, 4):
            b_ -= cyl_y(float(x), beam_z0(float(x)) + beam_h() / 2, 8.5, sy * (yf - 5), sy * (yf + 15))  # 4 x M8 into the beam
        brk = b_ if brk is None else brk + b_
        # -2 side beam with post bores and lap lug
        yc = sy * (yb0 + yb1) / 2
        hh = beam_h()
        prof = [(bx0, beam_z0(bx0)), (bx1, beam_z0(bx1)), (bx1, beam_z0(bx1) + hh), (bx0, beam_z0(bx0) + hh)]
        bm = _prism_xz(prof, min(sy * yb0, sy * yb1), max(sy * yb0, sy * yb1))
        for xp in C.POST_X:
            bm -= cyl_z(xp, sy * C.CRADLE_Y, 32.0, beam_z0(xp) - 5, beam_z0(xp) + hh + 5)   # bushing bore Ø32 H7 (PTFE-lined bush, ID 25 F7)
        for x in np.linspace(bx0 + 60, bx1 - 70, 4):
            bm -= cyl_y(float(x), beam_z0(float(x)) + hh / 2, 6.8, sy * (yb0 - 2), sy * (yb0 + 20))   # M8 tap drill
        # lightening pockets from below between bores
        for xa, xb in ((C.POST_X[0] + 40, C.POST_X[1] - 40),):
            pk = [(xa, beam_z0(xa) - 1), (xb, beam_z0(xb) - 1), (xb, beam_z0(xb) + hh - 6), (xa, beam_z0(xa) + hh - 6)]
            bm -= _prism_xz(pk, min(sy * (yb0 + 7), sy * (yb1 - 7)), max(sy * (yb0 + 7), sy * (yb1 - 7)))
        for xa, xb in ((bx0 + 2, C.POST_X[0] - 24), (C.POST_X[1] + 24, bx1 - 2)):
            if xb - xa > 12:
                pk = [(xa, beam_z0(xa) - 1), (xb, beam_z0(xb) - 1), (xb, beam_z0(xb) + hh - 6), (xa, beam_z0(xa) + hh - 6)]
                bm -= _prism_xz(pk, min(sy * (yb0 + 7), sy * (yb1 - 7)), max(sy * (yb0 + 7), sy * (yb1 - 7)))
        lx, ly, lz = C.HARNESS_ANCHORS["lap"]
        lug = rbox(lx - 30, lx + 30, min(sy * yb1, sy * (yb1 + 22)), max(sy * yb1, sy * (yb1 + 22)), beam_z0(lx), lz + 22, 4)
        lug -= cyl_y(lx, lz, 11.2, sy * (yb1 - 2), sy * (yb1 + 30))             # 7/16-20 UNF harness eye bolt clearance
        bm += lug
        # front cross-tube socket
        bm -= cyl_y(C.HARNESS_ANCHORS["crotch"][0] - 22, C.HARNESS_ANCHORS["crotch"][2], 38.2, sy * (yb0 - 1), sy * (yb0 + 25))
        beams = bm if beams is None else beams + bm
    out["ST-C57-1"] = (brk, dict(name="Seat side brackets L/R (FIA, on the RECARO side mounts)", material="7075-T7351 plate 6 mm",
                                 lay="al"))
    out["ST-C57-2"] = (beams, dict(name="Stroking cradle side beams L/R", material="7075-T7351 bar 52 x 40, machined", lay="al"))
    # -3 front cross tube + crotch lugs
    cx = C.HARNESS_ANCHORS["crotch"][0] - 22
    cz = C.HARNESS_ANCHORS["crotch"][2]
    tube = cyl_y(cx, cz, 38.1, -(yb0 + 24), yb0 + 24) - cyl_y(cx, cz, 31.7, -(yb0 + 30), yb0 + 30)
    for sy in (1, -1):
        cy = sy * C.HARNESS_ANCHORS["crotch"][1]
        lg = rbox(cx + 10, cx + 42, cy - 14, cy + 14, cz - 18, cz + 18, 4) - cyl_y(cx, cz, 38.0, cy - 20, cy + 20)
        lg -= cyl_y(C.HARNESS_ANCHORS["crotch"][0], cz, 11.2, cy - 20, cy + 20)
        tube += lg
    out["ST-C57-3"] = (tube, dict(name="Cradle front cross tube with crotch lugs", material="7075-T73 tube 38.1 x 3.2 + 7075 lugs (bonded + pinned)",
                                  lay="al"))
    return out


def posts():
    """ST-C58 guide posts (4, Ti-6Al-4V Ø25 h7), ST-C59 post top brackets (4, 7075, bolted to the cockpit side wall),
    ST-C60 post floor bases (4, Ti, 4 x M8 floor inserts), ST-C54B annular crush cartridges (4)."""
    p_, top, base, cart = None, None, None, None
    wall_y = None
    for xp in C.POST_X:
        zf = floor_z(xp)
        for sy in (1, -1):
            y = sy * C.CRADLE_Y
            ztop = beam_z0(xp) + beam_h() + 24.0
            post = cyl_z(xp, y, C.POST_D, zf + 2, ztop) - cyl_z(xp, y, C.POST_ID, zf + 12, ztop + 1)
            p_ = post if p_ is None else p_ + post
            b = rbox(xp - 42, xp + 42, min(sy * 264.0, sy * 334.0), max(sy * 264.0, sy * 334.0), zf, zf + 8, 3) + cyl_z(xp, y, 40.0, zf, zf + 20)
            b -= cyl_z(xp, y, C.POST_D, zf + 2, zf + 40)
            for dx in (-28, 28):
                for dy in (-14, 32):
                    b -= cyl_z(xp + dx, y + sy * dy, 8.5, zf - 5, zf + 15)
            base = b if base is None else base + b
            c = cyl_z(xp, y, C.CART_OD, zf + 20, beam_z0(xp)) - cyl_z(xp, y, C.CART_ID, zf + 10, beam_z0(xp) + 5)
            c += cyl_z(xp, y, C.CART_OD, zf + 8, zf + 20) - cyl_z(xp, y, 41.0, zf + 5, zf + 25)   # lower part round the base boss
            cart = c if cart is None else cart + c
            # top bracket out to the side wall (inner face incl. the Zylon panel)
            wy = RB.tub_hw(xp) - C.WALL_CELL - C.ZYLON_T - 1.0
            zt0 = beam_z0(xp) + beam_h()
            ztp = zt0 + 24.0
            t = rbox(xp - 15, xp + 15, min(y - 15 * sy, sy * wy), max(y - 15 * sy, sy * wy), zt0, zt0 + 18, 4)
            t += cyl_z(xp, y, 41.0, zt0, ztp)
            t = t + rbox(xp - 35, xp + 35, min(sy * (wy - 8), sy * wy), max(sy * (wy - 8), sy * wy), zt0, ztp + 36, 3)
            t -= cyl_z(xp, y, C.POST_D, zt0 - 5, ztp + 5)
            t -= cyl_y(xp, (zt0 + ztp) / 2, 6.0, y - 30, y + 30)          # cross pin Ø6 h7 (up-stop + post retention)
            for dx in (-25, 25):
                t -= cyl_y(xp + dx, ztp + 18, 8.5, sy * (wy - 20), sy * (wy + 5))
            top = t if top is None else top + t
    return dict(
        posts=(p_, dict(name="Seat guide posts (4)", material="Ti-6Al-4V bar Ø25 h7, ground, Ra 0.4", lay="ti")),
        tops=(top, dict(name="Guide-post top brackets (4)", material="7075-T7351 machined", lay="al")),
        bases=(base, dict(name="Guide-post floor bases (4)", material="Ti-6Al-4V machined", lay="ti")),
        carts=(cart, dict(name="EA crush cartridges (4, annular)", material="Al honeycomb 5052 3.1 pcf, pre-crushed, in CFRP sleeve", lay="hc")))
