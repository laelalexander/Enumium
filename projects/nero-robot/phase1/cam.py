"""CAM for the Nero actuator family: 8L lathe + 440MX mill programs, checked against the CAD.

For every custom part of every size:
  * the lathe profile is read from the CAD (TURNED_ONLY solid, cell grid from its section edges),
  * every removed cell is classified by how a tool can reach it (OD turn, bore, face groove,
    OD / internal groove) and split between OP10 and OP20 (OP20 grips the finished max-OD band
    in soft jaws),
  * explicit rough + finish toolpaths are written as PathPilot lathe G-code (G7 diameter, G18, G95),
  * every lathe move is swept with its tool's insert envelope and checked against the part section
    (gouge) and against the stock (material left),
  * hole patterns (REC) and milled features (FEAT) become 440MX programs (spot, drill/peck, ream,
    thread mill, hand-tap stop, helical bores, pockets, 4th-axis keyseat); every mill tool volume is
    intersected with the finished solid (gouge) and the turned solid minus the cuts is compared with
    the finished solid (feature left uncut).

    python cam.py            # all sizes
    python cam.py NA-XL      # one size
Outputs: cam/<size>/<part>/*.nc, setup.json; cam/cam-report.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, box as sbox, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import actuator as A  # noqa: E402
from build123d import (Align, Box, BuildPart, Cone, Cylinder, Locations, Mode, Pos, Rot,  # noqa: E402
                       Vector)
from section_view import section_polys  # noqa: E402

CAM = HERE / "cam"
BRAND = "Noitavonne Manufacturing - NERO Design Studios"
STD_BAR_IN = [0.25, 0.375, 0.5, 0.625, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.25, 3.5,
              3.75, 4, 4.25, 4.5, 5, 5.5, 6, 6.5, 7, 8]
STD_DRILL = [1.5, 2.0, 2.05, 2.5, 2.9, 3.0, 3.3, 3.4, 3.5, 4.0, 4.2, 4.5, 5.0, 5.5, 6.0, 6.6, 6.8, 8.0,
             9.0, 10.0, 11.0, 12.0, 13.0]
STD_EM = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0]
PITCH = {2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25}
INV_TAP = {v: k for k, v in A.TAP.items()}
INV_CLR = {v: k for k, v in A.CLEAR.items()}
THREAD_MILL = {4: 2.4, 5: 3.2, 6: 3.8, 8: 5.0}       # single-profile thread mill cutting dia
LATHE_RPM_MAX = 3000          # 8L spindle cap used in G96 D-words (VERIFY against the 8L nameplate)
MILL_RPM_MAX = 10000          # PCNC 440 spindle
MILL_FEED_MAX = 3000          # mm/min
DOC_TURN, DOC_BORE, ALW_R, ALW_Z = 1.0, 0.8, 0.2, 0.1
DB = 9.5                      # boring bar body (3/8 in bar), mm
HOLDER = 40.0                 # turning holder reach above the tip, mm
PLATE_PARTS = ("106_rear_cap", "107_clamp_ring", "108_fs_clamp")
EPS = 1e-6

def f3(v):
    s = f"{v:.3f}"
    return "0.000" if s in ("-0.000",) else s

def rpm_for(vc, d, cap):
    return int(min(cap, vc * 1000 / (math.pi * max(d, 0.5))))

# ================================================================ profile grid
def profile_solid(fn, L):
    A.TURNED_ONLY = True
    try:
        return fn(L)
    finally:
        A.TURNED_ONLY = False

def grid_of(prof):
    polys = section_polys(prof)
    xs, zs = {0.0}, set()
    for pts, holes in polys:
        for ring in [pts, *holes]:
            for (x0, z0), (x1, z1) in zip(ring, ring[1:] + ring[:1]):
                if abs(x0 - x1) < 1e-4 and abs(z0 - z1) > 0.05:
                    xs.add(round(abs(x0), 4))
                if abs(z0 - z1) < 1e-4 and abs(x0 - x1) > 0.05:
                    zs.add(round(z0, 4))
    bb = prof.bounding_box()
    zs |= {round(bb.min.Z, 4), round(bb.max.Z, 4)}
    edges = sorted(xs)
    # 1 mm radial subdivision for reach tests (never closer than 0.3 mm to a real edge)
    xs |= {float(k) for k in range(1, int(max(edges)) + 1) if min(abs(k - e) for e in edges) > 0.3}
    rs = sorted(xs)
    zs = sorted(zs)
    solid = [[prof.is_inside(Vector((rs[i] + rs[i + 1]) / 2, 0, (zs[j] + zs[j + 1]) / 2))
              for j in range(len(zs) - 1)] for i in range(len(rs) - 1)]
    return rs, zs, solid

def bar_for(dmax, exact=False):
    if exact:
        return dmax, f"Ø{dmax:g} h6 ground rod (bought to size)"
    for d in STD_BAR_IN:
        if d * 25.4 >= dmax + 2.0:
            return d * 25.4, f'Ø{d:g} in [{d * 25.4:.1f} mm] round bar'
    raise ValueError(f"no bar >= {dmax}")

# ================================================================ lathe planning
class Lathe:
    """Cell model in part coordinates (r, z); ops in op coordinates (r, zp), zp = 0 at the faced end."""
    def __init__(self, pn, prof, material, exact_stock=False, rs_override=None, grid=None):
        self.pn, self.material = pn, material
        rs, zs, solid = grid or grid_of(prof)
        rs, solid = list(rs), [list(r) for r in solid]
        self.zmin, self.zmax = zs[0], zs[-1]
        rmax = max(rs[i + 1] for i in range(len(rs) - 1) for j in range(len(zs) - 1) if solid[i][j])
        self.Ds, self.stock_desc = bar_for(2 * rmax, exact_stock)
        if rs_override:
            self.Ds, self.stock_desc = 2 * rs_override, "framed plate (mill-turn)"
        self.Rs = self.Ds / 2
        if self.Rs - rmax > 1e-3:
            rs = rs + [float(k) for k in range(int(rmax) + 1, int(self.Rs)) if k - rmax > 0.3] + [self.Rs]
            solid = [row for row in solid] + [[False] * (len(zs) - 1) for _ in range(len(rs) - 1 - len(solid))]
        self.rs, self.zs, self.solid = rs, zs, solid
        self.ni, self.nj = len(rs) - 1, len(zs) - 1
        self.part_poly = unary_union([sbox(rs[i], zs[j], rs[i + 1], zs[j + 1])
                                      for i in range(self.ni) for j in range(self.nj) if solid[i][j]])
        self.flags = []
        self.milled = []
        self._plan()

    # ---- helpers
    def between(self, j, end):
        return range(j + 1, self.nj) if end > 0 else range(0, j)

    def cell(self, i, j):
        return (self.rs[i], self.zs[j], self.rs[i + 1], self.zs[j + 1])

    def reach_turn(self, i, j, end):
        return all(not self.solid[a][b] for b in self.between(j, end) for a in range(i, self.ni))

    def reach_bore(self, i, j, end):
        """Boring bar: insert tip at the cell's outer radius, bar body DB wide toward the axis, from the
        cell back to the end. Every cell overlapping that band, in this column and those between, is air."""
        r_hi = self.rs[i + 1]
        band = [a for a in range(self.ni) if self.rs[a + 1] > r_hi - DB + 1e-6 and self.rs[a] < r_hi - 1e-6]
        cols = list(self.between(j, end)) + [j]
        return all(not self.solid[a][b] for b in cols for a in band) and \
            all(not self.solid[a][b] for b in self.between(j, end) for a in range(0, i + 1))

    def reach_face(self, i, j, end):
        return all(not self.solid[i][b] for b in self.between(j, end))

    def radial_out(self, i, j):
        return all(not self.solid[a][j] for a in range(i + 1, self.ni))

    def radial_in(self, i, j):
        return all(not self.solid[a][j] for a in range(0, i))

    def _plan(self):
        ni, nj, rs, zs = self.ni, self.nj, self.rs, self.zs
        # outer radius per column; the max-OD band is finished in OP10 and gripped in OP20
        rout = [max((rs[i + 1] for i in range(ni) if self.solid[i][j]), default=0.0) for j in range(nj)]
        rm = max(rout)
        band = [j for j in range(nj) if rout[j] >= rm - 1e-6]
        # contiguous run of the band nearest an end
        runs, cur = [], [band[0]]
        for j in band[1:]:
            if j == cur[-1] + 1:
                cur.append(j)
            else:
                runs.append(cur); cur = [j]
        runs.append(cur)
        best = min(runs, key=lambda r: min(self.zmax - zs[r[-1] + 1], zs[r[0]] - self.zmin))
        zb0, zb1 = zs[best[0]], zs[best[-1] + 1]
        self.e1 = +1 if (self.zmax - zb1) <= (zb0 - self.zmin) else -1
        self.grip_d, self.grip_len = 2 * rm, zb1 - zb0
        # OP10 machines from its end through the far edge of the max band
        self.z_split = zb0 if self.e1 > 0 else zb1
        self.e2 = -self.e1
        if self.grip_len < 5.0:
            self.flags.append(f"OP20 grip band only {self.grip_len:.1f} mm long: stepped soft jaws, light cuts")

        def side(j):
            zc = (zs[j] + zs[j + 1]) / 2
            return 1 if (zc - self.z_split) * self.e1 > 0 else 2
        self.cls = {}     # (i, j) -> (op, kind)
        for j in range(nj):
            for i in range(ni):
                if self.solid[i][j]:
                    continue
                sd = side(j)
                e_own = self.e1 if sd == 1 else self.e2
                e_oth = -e_own
                op_own, op_oth = sd, 3 - sd
                if self.radial_out(i, j):
                    if self.reach_turn(i, j, e_own):
                        self.cls[(i, j)] = (op_own, "turn")
                    else:
                        self.cls[(i, j)] = (op_own, "od_groove")
                elif self.reach_bore(i, j, e_own):
                    self.cls[(i, j)] = (op_own, "bore")
                elif self.reach_bore(i, j, e_oth):
                    self.cls[(i, j)] = (op_oth, "bore")
                elif self.reach_face(i, j, e_own):
                    self.cls[(i, j)] = (op_own, "face_groove")
                elif self.reach_face(i, j, e_oth):
                    self.cls[(i, j)] = (op_oth, "face_groove")
                else:
                    self.cls[(i, j)] = (None, "pending")
        # internal grooves: radially open to a bored cell in the same column
        for (i, j), (op, kind) in list(self.cls.items()):
            if kind != "pending":
                continue
            ops = {self.cls[(a, j)][0] for a in range(0, i) if self.cls.get((a, j), (0, ""))[1] == "bore"}
            if self.radial_in(i, j) and ops:
                self.cls[(i, j)] = (min(ops), "id_groove")
            else:
                self.cls[(i, j)] = (None, "unreachable")
                self.flags.append(f"UNREACHABLE on the lathe: r {rs[i]:.2f}-{rs[i + 1]:.2f}, z {zs[j]:.2f}-{zs[j + 1]:.2f}")
        # a through bore: drill it once in OP10 (no step between the two ops)
        for j in range(nj):
            pass

    # ---- op coordinate transform
    def end_of(self, op):
        return self.e1 if op == 1 else self.e2

    def zp(self, z, op):
        e = self.end_of(op)
        return z - self.zmax if e > 0 else self.zmin - z

    def cell_op(self, i, j, op):
        r0, z0, r1, z1 = self.cell(i, j)
        a, b = sorted((self.zp(z0, op), self.zp(z1, op)))
        return r0, a, r1, b

    def cells(self, op, kind):
        return [(i, j) for (i, j), (o, k) in self.cls.items() if o == op and k == kind]

    def part_op(self, op):
        e = self.end_of(op)
        from shapely.affinity import affine_transform
        # zp = e*z - (zmax if e>0 else -zmin)
        off = -self.zmax if e > 0 else self.zmin
        return affine_transform(self.part_poly, [1, 0, 0, e, 0, off])

# ================================================================ lathe toolpaths
LATHE_TOOLS = {
    "turn":  dict(t=1, desc="OD turn/face RH, CCMT 32.51 (r0.4) 7075 polished, SCLCR 12 mm", occ=[(0, 3, 0, 3), (0, HOLDER, 0, 3)],
                  vc=250, f_r=0.18, f_f=0.08),
    "bore":  dict(t=2, desc="Boring bar 3/8 in, CCMT 21.51 (r0.4), min bore Ø12, reach 4xD", occ=[(-3, 0, 0, 3), (-DB, 0, 0, 300)],
                  vc=200, f_r=0.12, f_f=0.06),
    "od_groove": dict(t=3, desc="OD grooving W{w} mm, ref. corner = end side", occ=None, vc=150, f_r=0.04, f_f=0.03),
    "id_groove": dict(t=4, desc="Internal grooving W{w} mm, min bore Ø16, ref. corner = end side", occ=None,
                      vc=120, f_r=0.03, f_f=0.03),
    "face_groove": dict(t=5, desc="Face grooving W{w} mm (Ø range per setup sheet), ref. corner = inner", occ=None,
                        vc=120, f_r=0.03, f_f=0.03),
    "drill": dict(t=6, desc="Drill Ø{w} HSS-Co in tool-post drill holder on centre", occ=None, vc=40, f_r=0.08, f_f=0.08),
    "centre": dict(t=7, desc="Centre drill #2 (Ø5 x 60°)", occ=[(0, 1.75, 0, 3)], vc=40, f_r=0.05, f_f=0.05),
    "ream": dict(t=9, desc="Machine reamer Ø{w} H7 in tool-post drill holder", occ=None, vc=20, f_r=0.15, f_f=0.15),
    "part": dict(t=8, desc="Parting blade 2 mm", occ=None, vc=60, f_r=0.03, f_f=0.03),
}
GROOVE_W = [3.0, 2.0, 1.5, 1.0]

class Prog:
    def __init__(self):
        self.lines, self.moves = [], []      # moves: (tool_key, occ, r0, z0, r1, z1, rapid)
        self.pos = None
        self.tools = {}

    def say(self, s):
        self.lines.append(s)

    def tool(self, key, occ, w=None, vc=None, finish=False):
        d = LATHE_TOOLS[key]
        desc = d["desc"].format(w=f"{w:g}" if w else "")
        self.tools[d["t"]] = desc
        self.cur = (key, occ)
        self.say(f"(T{d['t']:02d} {desc})")
        self.say(f"T{d['t']:02d}{d['t']:02d}")
        self.say(f"G96 S{vc or d['vc']} D{LATHE_RPM_MAX} M3")
        self.say("M8")

    def mv(self, r, z, f=None, rapid=False):
        if self.pos is not None and (abs(self.pos[0] - r) > 1e-6 or abs(self.pos[1] - z) > 1e-6):
            self.moves.append((self.cur[0], self.cur[1], self.pos[0], self.pos[1], r, z, rapid))
        code = "G0" if rapid else "G1"
        self.say(f"{code} X{f3(2 * r)} Z{f3(z)}" + (f" F{f:.3f}" if f and not rapid else ""))
        self.pos = (r, z)

def segs_on_line(region, r, z_from, z_to):
    """Contiguous allowed segment on the horizontal line r=const starting at z_from (> 0) going -Z."""
    ln = LineString([(r, z_from), (r, z_to)])
    inter = ln.intersection(region)
    parts = [inter] if inter.geom_type == "LineString" else list(getattr(inter, "geoms", []))
    best = None
    for p in parts:
        if p.is_empty:
            continue
        zz = [c[1] for c in p.coords]
        if max(zz) >= z_from - 1e-6:
            best = min(zz)
    return best

def merge_runs(items):
    """[(key, a, b)] -> contiguous intervals merged per key."""
    by = {}
    for k, a, b in items:
        by.setdefault(k, []).append((a, b))
    out = []
    for k, iv in by.items():
        iv.sort()
        ca, cb = iv[0]
        for a, b in iv[1:]:
            if a <= cb + 1e-6:
                cb = max(cb, b)
            else:
                out.append((k, ca, cb)); ca, cb = a, b
        out.append((k, ca, cb))
    return out

def edges_of(L, op, cells, kind):
    """Finish edges of a class region in op coords: walls (r, za, zb) and floors (zp, r_lo, r_hi)."""
    e = L.end_of(op)
    walls, floors = [], []
    for i, j in cells:
        r0, za, r1, zb = L.cell_op(i, j, op)
        if kind == "turn" and i > 0 and L.solid[i - 1][j]:
            walls.append((round(r0, 4), za, zb))
        if kind == "bore" and i + 1 < L.ni and L.solid[i + 1][j]:
            walls.append((round(r1, 4), za, zb))
        jd = j - 1 if e > 0 else j + 1
        if 0 <= jd < L.nj and L.solid[i][jd]:
            floors.append((round(za, 4), r0, r1))
    return merge_runs(walls), merge_runs(floors)

def body_stop(partbuf, r_lo, r_hi):
    """Highest z of the (allowance-grown) part inside the radial band: a tool body there must stay above it."""
    inter = partbuf.intersection(sbox(r_lo, -1e4, r_hi, 1e4))
    polys = [g for g in getattr(inter, "geoms", [inter]) if g.area > 1e-6]   # ignore touching edges
    return -1e9 if not polys else max(g.bounds[3] for g in polys)

def lathe_op(L: Lathe, op, face_extra, drill_through, header):
    P = Prog()
    Rs = L.Rs
    clear_x, clear_z = Rs + 5.0, 5.0
    for h in header:
        P.say(h)
    P.say("G7 G18 G21 G40 G80 G90 G95")
    P.say("(WORK OFFSET G54: Z0 = FINISHED END FACE OF THIS OP, X0 = SPINDLE AXIS)")
    P.say("G54")
    part = L.part_op(op)
    pbuf = part.buffer(ALW_R, join_style=2)
    T = LATHE_TOOLS
    # through-hole radius already open at this end (bored in the other op)
    r_open = getattr(L, "r_through", 0.0) if op == 2 else 0.0
    # ---------------- facing
    P.tool("turn", T["turn"]["occ"])
    P.mv(clear_x, clear_z, rapid=True)
    zf = face_extra
    passes = []
    while zf > 0.2 + 1e-6:
        zf = max(0.2, zf - 1.0)
        passes.append(zf)
    passes.append(0.0)
    x_in = -0.4
    for zp_ in passes:
        P.mv(Rs + 1.0, zp_ + 0.5, rapid=True)
        P.mv(Rs + 1.0, zp_, rapid=True)
        P.mv(x_in, zp_, T["turn"]["f_r"] if zp_ > 0 else T["turn"]["f_f"])
        P.mv(x_in + 0.3, zp_ + 0.3, T["turn"]["f_f"])
        P.mv(x_in + 0.3, zp_ + 1.0, rapid=True)
        P.mv(Rs + 1.0, zp_ + 1.0, rapid=True)
    # ---------------- OD rough + finish
    turn = L.cells(op, "turn")
    if turn:
        reg = unary_union([sbox(*L.cell_op(i, j, op)) for i, j in turn] + [sbox(-1, 0, Rs + 3, 3)])
        allow = reg.difference(pbuf)
        rmin = min(L.cell_op(i, j, op)[0] for i, j in turn)
        r = Rs - DOC_TURN
        while r > rmin + ALW_R - 1e-6:
            zend = segs_on_line(allow, r, 1.0, -1e4)
            if zend is not None:
                zend = max(zend, body_stop(pbuf, r, Rs + 50))
            if zend is not None and zend < -0.05:
                P.mv(r + 0.5, 1.0, rapid=True)
                P.mv(r, 1.0, rapid=True)
                P.mv(r, zend, T["turn"]["f_r"])
                P.mv(r + 0.5, zend + 0.5, T["turn"]["f_r"])
                P.mv(r + 0.5, 1.0, rapid=True)
            r -= DOC_TURN
        walls, floors = edges_of(L, op, turn, "turn")
        P.say("(OD FINISH)")
        done = set()
        ff = T["turn"]["f_f"]
        for r_w, za, zb in sorted(walls, key=lambda w: (-w[2], w[0])):
            P.mv(Rs + 1.0, 1.0, rapid=True)
            P.mv(r_w + 0.5, 1.0, rapid=True)
            P.mv(r_w, 1.0 if zb >= -1e-6 else zb + 0.5, rapid=True) if zb < -1e-6 else P.mv(r_w, 1.0, rapid=True)
            P.mv(r_w, za, ff)
            fl = next((f for f in floors if abs(f[0] - za) < 1e-4 and abs(f[1] - r_w) < 1e-4), None)
            if fl:
                done.add(fl)
                P.mv(fl[2], za, ff)
                P.mv(fl[2] + 0.3, za + 0.3, ff)
            else:
                P.mv(r_w + 0.3, za + 0.3, ff)
            P.mv(Rs + 1.0, P.pos[1], rapid=True)
        for fl in floors:
            if fl in done:
                continue
            zf_, r_lo, r_hi = fl
            P.mv(Rs + 1.0, 1.0, rapid=True)
            P.mv(Rs + 1.0, zf_ + 0.3, rapid=True)
            P.mv(r_lo, zf_ + 0.3, rapid=True)
            P.mv(r_lo, zf_, ff)
            P.mv(r_hi, zf_, ff)
            P.mv(r_hi + 0.3, zf_ + 0.3, ff)
            P.mv(Rs + 1.0, zf_ + 0.3, rapid=True)
        P.mv(Rs + 1.0, 1.0, rapid=True)
    P.mv(clear_x, P.pos[1] if P.pos else clear_z, rapid=True)
    P.mv(clear_x, clear_z, rapid=True)
    # ---------------- OD grooves
    gc = L.cells(op, "od_groove")
    if gc:
        groove_pass(P, L, op, gc, "od_groove", part, clear_x, clear_z)
    # ---------------- centre drill + drill
    bore = L.cells(op, "bore")
    axis_cells = [c for c in bore if c[0] == 0]
    drill_d, r_start = None, r_open
    if (axis_cells or (drill_through and op == 1)) and r_open < 1e-6:
        # axial hole = narrowest real bore on the axis among this op's columns (through: whole part)
        cols_ax = {j for i, j in axis_cells} if not (drill_through and op == 1) else set(range(L.nj))
        r_axis = min(L.rs[min((i for i in range(L.ni) if L.solid[i][j]), default=L.ni)] for j in cols_ax
                     if any(L.solid[i][j] for i in range(L.ni)))
        depth = min(L.cell_op(i, j, op)[1] for i, j in axis_cells) if axis_cells else 0.0
        if drill_through and op == 1:
            depth = -(L.zmax - L.zmin) - 0.5
        D_hole = 2 * r_axis
        to_size = D_hole <= 13.0
        drill_d = max([d for d in STD_DRILL if d <= (D_hole - 0.15 if to_size else min(13.0, D_hole - 2.0)) + 1e-6],
                      default=None)
        if drill_d is None:
            L.flags.append(f"OP{op}0: axial hole Ø{D_hole:.2f} smaller than any drill on the list")
        else:
            if D_hole >= 6.0:
                P.tool("centre", T["centre"]["occ"], vc=40)
                P.say("G97 S1200 M3")
                P.mv(0, 2.0, rapid=True)
                P.mv(0, -1.5, 0.05)
                P.mv(0, 2.0, rapid=True)
                P.mv(clear_x, clear_z, rapid=True)
            P.tool("drill", [(0, drill_d / 2, 0, 3), (0, drill_d / 2, 0, 300)], w=drill_d)
            P.say(f"G97 S{rpm_for(40, drill_d, LATHE_RPM_MAX)} M3")
            P.mv(0, 2.0, rapid=True)
            z = 0.0
            peck = max(2.0, drill_d)
            while z > depth + 1e-6:
                z = max(depth, z - peck)
                P.mv(0, z, 0.08)
                P.mv(0, 1.0, rapid=True)
                if z > depth + 1e-6:
                    P.mv(0, z + 0.5, rapid=True)
            P.mv(clear_x, clear_z, rapid=True)
            r_start = drill_d / 2
            if to_size and D_hole - drill_d > 0.01:
                P.tool("ream", [(0, D_hole / 2, 0, 3), (0, D_hole / 2, 0, 300)], w=D_hole)
                P.say(f"G97 S{rpm_for(20, D_hole, LATHE_RPM_MAX)} M3")
                P.mv(0, 2.0, rapid=True)
                P.mv(0, depth + (0.3 if not (drill_through and op == 1) else 0.0), 0.15)
                P.mv(0, 2.0, 0.3)
                P.mv(clear_x, clear_z, rapid=True)
                r_start = D_hole / 2
            if drill_through and op == 1:
                L.r_through = r_start
    # ---------------- step drill: open the bar's way in when the axial hole is small
    extra = [sbox(-1, 0, Rs + 3, 3)]
    if axis_cells and drill_d:
        extra.append(sbox(-1, min(L.cell_op(i, j, op)[1] for i, j in axis_cells), r_start, 0))
    wide = [c for c in bore if L.cell_op(*c, op)[0] >= r_start - 1e-6]
    drilled, r_small = [], r_start
    if wide and 0 < r_start < 6.0:
        # deepest depth from the face where the open bore is >= 15 mm on the axis
        prof_cols = sorted({L.cell_op(i, j, op)[1:4:2] for i, j in bore}, key=lambda t: -t[1])

        def open_depth(D):
            dep = 0.0
            for z0, z1 in prof_cols:
                col = [c for c in bore if abs(L.cell_op(*c, op)[1] - z0) < 1e-6]
                r_air = 0.0
                for i in range(L.ni):
                    if any(cc[0] == i for cc in col):
                        r_air = L.rs[i + 1]
                    else:
                        break
                if r_air >= D / 2 + 1.0 - 1e-6 and abs(z1 - dep) < 1e-6:
                    dep = z0
                else:
                    break
            return dep
        Dbig, depth_ok = 13.0, 0.0
        for D in (13.0, 12.0, 11.0, 10.0, 9.0, 8.0):
            dep = open_depth(D)
            if dep + 0.3 * D + 0.3 <= -3.0:
                Dbig, depth_ok = D, dep
                break
        if Dbig < 12.0 and depth_ok < 0:
            L.flags.append(f"OP{op}0: step drill Ø{Dbig:g}, bore with a 1/4 in bar (min bore Ø8)")
        zdrill = depth_ok + 0.3 * Dbig + 0.3
        if zdrill <= -3.0:
            P.tool("drill", [(0, Dbig / 2, 0, 3), (0, Dbig / 2, 0, 300)], w=Dbig)
            P.say(f"G97 S{rpm_for(40, Dbig, LATHE_RPM_MAX)} M3")
            P.mv(0, 2.0, rapid=True)
            z = 0.0
            while z > zdrill + 1e-6:
                z = max(zdrill, z - Dbig)
                P.mv(0, z, 0.1)
                P.mv(0, 1.0, rapid=True)
                if z > zdrill + 1e-6:
                    P.mv(0, z + 0.5, rapid=True)
            P.mv(clear_x, clear_z, rapid=True)
            extra.append(sbox(-1, zdrill, Dbig / 2, 0))
            drilled.append((Dbig / 2, zdrill))
            r_small = r_start
            r_start = Dbig / 2
        else:
            # shallow recess around a small hole: circular pocket on the 440MX
            shallow = [c for c in wide if L.cell_op(*c, op)[1] >= -6.0 - 1e-6]
            for zfl in sorted({round(L.cell_op(*c, op)[1], 4) for c in shallow}):
                cc = [c for c in shallow if abs(L.cell_op(*c, op)[1] - zfl) < 1e-4]
                L.milled.append(dict(op=op, r0=0.0, r1=max(L.cell_op(*c, op)[2] for c in cc),
                                     zbot=zfl, ztop=max(L.cell_op(*c, op)[3] for c in cc), pocket=True))
            for c in shallow:
                L.cls[c] = (op, "milled")
            bore = [c for c in bore if c not in shallow]
            if shallow:
                L.flags.append(f"OP{op}0: shallow recess around the Ø{2 * r_start:.1f} hole milled on the 440MX "
                               f"(interpolated; finish pass, gauge H7 fits)")
    # ---------------- bore rough + finish
    if bore and r_start > 1e-6:
        reg = unary_union([sbox(*L.cell_op(i, j, op)) for i, j in bore] + extra)
        allow = reg.difference(pbuf)
        rmax_b = max(L.cell_op(i, j, op)[2] for i, j in bore)
        if 2 * r_start < 12.0 - 1e-6 and rmax_b > r_start + 0.05:
            L.flags.append(f"OP{op}0: boring from Ø{2 * r_start:.1f}, below the 3/8 in bar minimum Ø12 - use a 1/4 in bar")
        if rmax_b > r_start + 0.05:
            P.tool("bore", T["bore"]["occ"])
            P.mv(r_start - 0.3, clear_z, rapid=True)
            r = r_small
            while r < rmax_b - ALW_R - 1e-6:
                r = min(r + DOC_BORE, rmax_b - ALW_R)
                zend = segs_on_line(allow, r, 1.0, -1e4)
                if zend is not None:
                    zend = max(zend, body_stop(pbuf, r - DB, r))
                if zend is not None and any(r <= rd + 1e-6 and zend >= zd - 0.05 for rd, zd in drilled):
                    continue          # inside the step-drilled hole: nothing to cut
                if zend is not None and zend < -0.05:
                    P.mv(r - 0.5, 1.0, rapid=True)
                    P.mv(r, 1.0, rapid=True)
                    P.mv(r, zend, T["bore"]["f_r"])
                    back = 0.4 if body_stop(pbuf, r - 0.4 - DB, r - 0.4) <= zend + 0.4 else 0.0
                    P.mv(r - back, zend + 0.4, T["bore"]["f_r"])
                    P.mv(r - back, 1.0, rapid=True)
            walls, floors = edges_of(L, op, bore, "bore")
            shrink = part.buffer(-0.01, join_style=2)
            ff = T["bore"]["f_f"]
            P.say("(BORE FINISH)")
            done = set()
            for r_w, za, zb in sorted(walls, key=lambda w: (-w[2], -w[0])):
                if r_w < r_start + 0.05:
                    continue
                z_lim = max(za, body_stop(shrink, r_w - DB, r_w - 0.01))
                if z_lim >= zb - 1e-6:
                    L.flags.append(f"OP{op}0 bore wall Ø{2 * r_w:.2f}: bar cannot reach, left at roughing size")
                    continue
                P.mv(r_w - 0.5, 1.0, rapid=True)
                P.mv(r_w, 1.0, rapid=True) if zb >= -1e-6 else P.mv(r_w - 0.5, zb + 0.5, rapid=True)
                P.mv(r_w, min(zb, 1.0), ff)
                P.mv(r_w, z_lim, ff)
                fl = next((f for f in floors if abs(f[0] - za) < 1e-4 and abs(f[2] - r_w) < 1e-4), None)
                if fl and z_lim <= za + 1e-6:
                    done.add(fl)
                    r_end = fl[1]
                    while r_end < r_w and body_stop(shrink, r_end - DB, r_end - 0.01) > za + 1e-6:
                        r_end += 0.1
                    P.mv(r_end, za, ff)
                    P.mv(r_end + 0.3, za + 0.3, ff)
                else:
                    P.mv(r_w - 0.3, z_lim + 0.3, ff)
                P.mv(P.pos[0], 1.0, rapid=True)
            for fl in floors:
                if fl in done:
                    continue
                zf_, r_lo, r_hi = fl
                r_end = r_lo
                while r_end < r_hi and body_stop(shrink, r_end - DB, r_end - 0.01) > zf_ + 1e-6:
                    r_end += 0.1
                if r_end >= r_hi - 0.05:
                    continue
                P.mv(r_hi - 0.3, 1.0, rapid=True)
                P.mv(r_hi - 0.3, zf_ + 0.3, rapid=True)
                P.mv(r_hi, zf_, ff)
                P.mv(r_end, zf_, ff)
                P.mv(r_end + 0.3, zf_ + 0.3, ff)
                P.mv(r_end + 0.3, 1.0, rapid=True)
            P.mv(P.pos[0], clear_z, rapid=True)
            P.mv(clear_x, clear_z, rapid=True)
    # ---------------- face + internal grooves
    for key in ("face_groove", "id_groove"):
        gc = L.cells(op, key)
        if gc:
            groove_pass(P, L, op, gc, key, part, clear_x, clear_z)
    P.say("M9")
    P.say("M5")
    P.say(f"G0 X{f3(2 * clear_x)} Z{f3(25.0)}")
    P.say("M30")
    P.say("%")
    return P

def groove_pass(P, L, op, gc, key, part, clear_x, clear_z):
    boxes = [L.cell_op(i, j, op) for i, j in gc]
    reg = unary_union([sbox(*b) for b in boxes])
    geoms = list(reg.geoms) if reg.geom_type == "MultiPolygon" else [reg]
    for g in geoms:
        r0, z0, r1, z1 = g.bounds
        span = (r1 - r0) if key == "face_groove" else (z1 - z0)
        W = next((w for w in GROOVE_W if w <= span + 1e-6), None)
        if W is None:
            L.flags.append(f"OP{op}0 {key}: gap {span:.2f} mm narrower than 1 mm groove insert")
            continue
        if key == "face_groove" and -z0 > 25.0:
            L.milled.append(dict(op=op, r0=r0, r1=r1, zbot=z0, ztop=z1))
            L.flags.append(f"OP{op}0 annular pocket Ø{2 * r0:.1f}-Ø{2 * r1:.1f} at {-z0:.1f} mm reach: "
                           f"milled on the 440MX (long-reach end mill), not face grooved")
            continue
        P.tool(key, None, w=W)
        d = LATHE_TOOLS[key]
        if key == "face_groove":
            P.cur = (key, [(0, W, 0, 3), (0, W, 0, 300)])
            mine = [bx for bx in boxes if sbox(*bx).intersection(g).area > 1e-6]
            bands = {}
            for bx in mine:
                k = (round(bx[0], 4), round(bx[2], 4))
                bands[k] = min(bands.get(k, 1e9), bx[1])
            cand = set()
            for (b0, b1), v in bands.items():
                x = b0
                while x < b1 - W + 1e-6:
                    cand.add(round(x, 4)); x += 0.8 * W
                cand |= {round(b0, 4), round(b1 - W, 4)}
            xs = sorted(c for c in cand if r0 - 1e-6 <= c <= r1 - W + 1e-6)
            reach = -z0
            P.say(f"(FACE GROOVE Ø{2 * r0:.2f}-Ø{2 * r1:.2f}, DEPTH {reach:.2f} FROM FACE)")
            if reach > 20:
                L.flags.append(f"OP{op}0 face groove {reach:.1f} mm deep: long-reach face grooving tool")
            for x in xs:
                cov = [v for (a_, b_), v in bands.items() if a_ < x + W - 1e-6 and b_ > x + 1e-6]
                if not cov:
                    continue
                zbot = max(cov)
                P.mv(x, 1.0, rapid=True)
                z = 0.5
                while z > zbot + 1e-6:
                    z = max(zbot, z - 2.0)
                    P.mv(x, z, d["f_r"])
                    P.mv(x, min(z + 0.3, 1.0), rapid=True)
                    P.mv(x, z + 0.05, rapid=True) if z > zbot + 1e-6 else None
                P.mv(x, 1.0, rapid=True)
        else:
            inner = key == "id_groove"
            P.cur = (key, [(-3, 0, -W, 0)] if inner else [(0, 3, -W, 0), (0, HOLDER, -W, 0)])
            mine = [bx for bx in boxes if sbox(*bx).intersects(g) and sbox(*bx).intersection(g).area > 1e-6]
            # floor (OD: lowest r of the groove in a z band; ID: highest r) per z band
            bands = {}
            for bx in mine:
                k = (round(bx[1], 4), round(bx[3], 4))
                bands[k] = max(bands.get(k, -1e9), bx[2]) if inner else min(bands.get(k, 1e9), bx[0])

            def depth_at(zt):
                cov = [v for (a_, b_), v in bands.items() if a_ < zt - 1e-6 and b_ > zt - W + 1e-6]
                if not cov:
                    return None
                return min(cov) if inner else max(cov)
            cand = set()
            for (b0, b1), v in bands.items():
                z = b1
                while z > b0 + W - 1e-6:
                    cand.add(round(z, 4)); z -= 0.8 * W
                cand |= {round(b0 + W, 4), round(b1, 4)}
            cand = sorted((c for c in cand if z0 + W - 1e-6 <= c <= z1 + 1e-6), reverse=True)
            for zt in cand:
                dep = depth_at(zt)
                if dep is None:
                    continue
                if inner:
                    rstart = r0 - 0.3
                    P.mv(rstart, W + 1.0, rapid=True)
                    P.mv(rstart, zt, rapid=True)
                    P.mv(dep, zt, d["f_r"])
                    P.mv(rstart, zt, rapid=True)
                    P.mv(rstart, W + 1.0, rapid=True)
                else:
                    P.mv(L.Rs + 1.0, max(zt, W + 1.0), rapid=True)
                    P.mv(L.Rs + 1.0, zt, rapid=True)
                    P.mv(dep, zt, d["f_r"])
                    P.mv(L.Rs + 1.0, zt, rapid=True)
        P.mv(P.pos[0], clear_z + (W if key != "face_groove" else 0.0), rapid=True)
        P.mv(clear_x, clear_z + (W if key != "face_groove" else 0.0), rapid=True)

def sweep_check(L: Lathe, progs):
    """Sweep every feed move's insert envelope; report gouge area per op and material left."""
    res = {}
    removed = []
    for op, P in progs.items():
        part = L.part_op(op).buffer(-0.003, join_style=2)
        e = L.end_of(op)
        off = -L.zmax if e > 0 else L.zmin
        g_area, sw, hits = 0.0, [], []
        for key, occ, r0, z0, r1, z1, rapid in P.moves:
            if occ is None:
                continue
            for k_, o in enumerate(occ):
                a = sbox(r0 + o[0], z0 + o[2], r0 + o[1], z0 + o[3])
                b = sbox(r1 + o[0], z1 + o[2], r1 + o[1], z1 + o[3])
                hull = unary_union([a, b]).convex_hull
                if k_ == 0:
                    sw.append(hull)        # the cutting edge removes material
                gh = hull.intersection(part)
                if gh.area > 1e-3:
                    hits.append(dict(tool=key, move=[round(r0, 2), round(z0, 2), round(r1, 2), round(z1, 2)],
                                     mm2=round(gh.area, 3)))
        S = unary_union(sw)
        gouge = unary_union([h for h in []]) if False else S.intersection(part)
        g_area = gouge.area
        # back to part coordinates: z = (zp - off)/e
        from shapely.affinity import affine_transform
        removed.append(affine_transform(S, [1, 0, 0, e, 0, -off * e]))
        g_area = max(g_area, sum(h["mm2"] for h in hits))
        res[f"OP{op}0"] = dict(gouge_mm2=round(g_area, 4), hits=hits[:12],
                               gouge_at=[round(v, 2) for v in gouge.bounds] if g_area > 1e-3 else None)
    from shapely.affinity import affine_transform as _at
    for m in L.milled:
        e = L.end_of(m["op"])
        off = -L.zmax if e > 0 else L.zmin
        removed.append(_at(sbox(m["r0"], m["zbot"], m["r1"], m["ztop"] + 1.0), [1, 0, 0, e, 0, -off * e]))
    if getattr(L, "axis_hole", None):
        removed.append(sbox(0, L.zmin - 1, L.axis_hole, L.zmax + 1))
    stock = sbox(0, L.zmin - L.face_lo, getattr(L, "r_env", L.Rs), L.zmax + L.face_hi)
    left = stock.difference(L.part_poly).difference(unary_union(removed))
    parts = [p for p in (left.geoms if hasattr(left, "geoms") else [left]) if p.area > 0.05]
    # corners rounded by the 0.4 nose are expected (< 0.2 mm2 each); report the rest
    res["material_left"] = [dict(area_mm2=round(p.area, 3), r_z_box=[round(v, 2) for v in p.bounds]) for p in parts
                            if p.area > 1.0]
    return res

# ================================================================ mill planning
MILL_TOOLS = []

def mill_tool(tl, key, desc, dia, stick):
    for t in tl:
        if t["key"] == key:
            t["stick"] = max(t["stick"], stick)
            return t
    t = dict(n=len(tl) + 1, key=key, desc=desc, dia=dia, stick=stick)
    tl.append(t)
    return t

def hole_ops(rec):
    """Merge counterbores into their holes; classify each pattern."""
    out, used = [], set()
    for i, h in enumerate(rec):
        if i in used:
            continue
        cb = None
        for j, k in enumerate(rec):
            if j != i and j not in used and abs(k["pcd"] - h["pcd"]) < 1e-6 and k["n"] == h["n"] and k["d"] > h["d"] \
                    and k["depth"] < h["depth"] and k["down"] == h["down"] and abs(k["z"] - h["z"]) < 1e-6:
                cb = k; used.add(j)
        out.append((h, cb))
    return out

def classify(h, thick):
    d = h["d"]
    thru = h.get("thru", h["depth"] >= thick - 0.05)
    if h.get("ream"):
        return "dowel", None
    if d in INV_TAP and not thru and d not in (4.0, 5.0) or (d in INV_TAP and d not in INV_CLR and not (d in (4.0, 5.0) and h["n"] <= 4)):
        return "tap", INV_TAP[d]
    if d in (4.0, 5.0) and h["n"] <= 4 and not thru:
        return "dowel", None
    return "drill", None

class MillProg:
    def __init__(self, title, header):
        self.l = list(header)
        self.l += ["G17 G21 G40 G49 G54 G80 G90 G94 G98"]
        if not any("G54" in h for h in header):
            self.l.append("(WORK OFFSET G54: X0 Y0 = PART AXIS, Z0 = TOP FACE OF THIS SETUP)")
        self.tools = []
        self.cuts = []           # (kind, params) for the 3D check, in setup coordinates
        self.cur = None

    def tc(self, key, desc, dia, stick, rpm, coolant=True):
        t = mill_tool(self.tools, key, desc, dia, stick)
        if self.cur != key:
            if self.cur is not None:
                self.l += ["G80", "G0 Z25.000", "M9", "M5"]
            self.l += [f"(T{t['n']} {desc})", f"T{t['n']} M6", f"G43 H{t['n']}", f"S{rpm} M3"]
            if coolant:
                self.l.append("M8")
            self.l.append("G0 Z25.000")
            self.cur = key
        else:
            t["stick"] = max(t["stick"], stick)
        return t

    def end(self):
        self.l += ["G80", "G0 Z25.000", "M9", "M5", "G30", "M30", "%"]

def pattern_xy(h, flip):
    pts = []
    for q in range(h["n"]):
        a = math.radians(h["start"] + 360 * q / h["n"])
        x, y = h["pcd"] / 2 * math.cos(a), h["pcd"] / 2 * math.sin(a)
        pts.append((x, -y if flip else y))
    return pts

def helix(M, x, y, rp, ztop, zbot, pitch, feed, dt):
    """Helical interpolation (climb, G3 for a hole) ending with a flat full circle at zbot."""
    if rp < 0.05:
        M.l.append(f"G0 X{f3(x)} Y{f3(y)}")
        M.l.append(f"G0 Z{f3(ztop + 1.0)}")
        z = ztop
        while z > zbot + 1e-6:
            z = max(zbot, z - dt * 0.25)
            M.l.append(f"G1 Z{f3(z)} F{feed * 0.3:.0f}")
        M.l.append(f"G0 Z{f3(ztop + 2.0)}")
        return
    M.l.append(f"G0 X{f3(x + rp)} Y{f3(y)}")
    M.l.append(f"G0 Z{f3(ztop + 1.0)}")
    M.l.append(f"G1 Z{f3(ztop)} F{feed * 0.5:.0f}")
    z = ztop
    while z > zbot + 1e-6:
        z = max(zbot, z - pitch)
        M.l.append(f"G3 X{f3(x + rp)} Y{f3(y)} I{f3(-rp)} J0 Z{f3(z)} F{feed:.0f}")
    M.l.append(f"G3 X{f3(x + rp)} Y{f3(y)} I{f3(-rp)} J0 F{feed:.0f}")
    M.l.append(f"G1 X{f3(x + rp - min(0.3, rp))} Y{f3(y)}")
    M.l.append(f"G0 Z{f3(ztop + 2.0)}")

def em_for(d, need_core=True):
    c = [e for e in STD_EM if e <= 0.75 * d + 1e-6]
    if not c:
        return None
    return max(c) if not need_core else max(c)

def mill_setup(pn, size, setup, holes, feats, ztop, thick, flip, workholding, mat, machine="440MX",
               prelude=None, postlude=None, extra_hdr=()):
    """One 440MX setup. holes: list of (h, cb); feats: FEAT dicts. Part -> setup coords:
    z_setup = z - ztop (not flipped) or ztop - z (flipped, ztop = part zmin)."""
    def zs(z):
        return (ztop - z) if flip else (z - ztop)
    hdr = ["%", f"(NERO ROBOT {pn}  {machine} SETUP {setup})", f"({BRAND})",
           f"(MATERIAL {mat.upper()}  WORKHOLDING: {workholding.upper()})", *extra_hdr]
    M = MillProg(pn, hdr)
    if prelude:
        prelude(M)
    vc_em, vc_dr = 250, 120
    # ---- spot all holes
    pats = []
    for h, cb in holes:
        kind, msize = classify(h, thick)
        pats.append((h, cb, kind, msize, pattern_xy(h, flip), zs(h["z"])))
    spot = [p for p in pats if p[0]["d"] >= 2.0]
    if spot:
        t = M.tc("spot", "Spot drill Ø6 90° carbide", 6.0, max(-p[5] for p in spot) + 8, rpm_for(100, 6, MILL_RPM_MAX))
        for h, cb, kind, ms_, pts, zf in spot:
            dd = (h["d"] + 0.4) if kind != "tap" else (ms_ + 0.3)
            dd = min(dd, 5.8)
            M.l.append(f"G0 X{f3(pts[0][0])} Y{f3(pts[0][1])}")
            M.l.append(f"G98 G81 X{f3(pts[0][0])} Y{f3(pts[0][1])} Z{f3(zf - dd / 2)} R{f3(zf + 1.0)} F250")
            for x, y in pts[1:]:
                M.l.append(f"X{f3(x)} Y{f3(y)}")
            M.l.append("G80")
            for x, y in pts:
                M.cuts.append(("cone", x, y, zf + 1.0, zf, dd / 2, zf - dd / 2))
    # ---- drill (tap drills, clearance, dowel pre-drill)
    for h, cb, kind, ms_, pts, zf in pats:
        d = h["d"] - 0.2 if kind == "dowel" else h["d"]
        thru = h.get("thru", h["depth"] >= thick - 0.05)
        zb = zf - h["depth"] - (0.3 * d + 0.5 if thru else 0.0)
        tip = 0.3 * d
        rpm = rpm_for(vc_dr, d, MILL_RPM_MAX)
        feed = min(MILL_FEED_MAX, rpm * 0.012 * d)
        M.tc(f"drill{d:g}", f"Drill Ø{d:g} carbide 140°" + (" (dowel pre-drill)" if kind == "dowel" else ""),
             d, -(zb - tip) + 5, rpm)
        depth_total = zf - (zb - (0 if thru else tip))
        cyc = f"G98 G83 Z{f3(zb - (0 if thru else tip))} R{f3(zf + 1.0)} Q{f3(max(1.0, d))} F{feed:.0f}" \
            if depth_total > 3 * d else f"G98 G81 Z{f3(zb - (0 if thru else tip))} R{f3(zf + 1.0)} F{feed:.0f}"
        M.l.append(f"G0 X{f3(pts[0][0])} Y{f3(pts[0][1])}")
        M.l.append(cyc.replace(" Z", f" X{f3(pts[0][0])} Y{f3(pts[0][1])} Z", 1))
        for x, y in pts[1:]:
            M.l.append(f"X{f3(x)} Y{f3(y)}")
        M.l.append("G80")
        for x, y in pts:
            M.cuts.append(("drill", x, y, zf + 1.0, zb, d / 2, tip if not thru else 0.0))
    # ---- ream dowel holes
    for h, cb, kind, ms_, pts, zf in pats:
        if kind != "dowel":
            continue
        d = h["d"]
        M.tc(f"ream{d:g}", f"Reamer Ø{d:g} H7 carbide", d, h["depth"] + 6, rpm_for(60, d, MILL_RPM_MAX))
        M.l.append(f"G0 X{f3(pts[0][0])} Y{f3(pts[0][1])}")
        zr = zf - h["depth"] - 1.0 if h.get("thru") else zf - h["depth"] + 0.3
        M.l.append(f"G98 G85 X{f3(pts[0][0])} Y{f3(pts[0][1])} Z{f3(zr)} R{f3(zf + 1.0)} "
                   f"F{rpm_for(60, d, MILL_RPM_MAX) * 0.12:.0f}")
        for x, y in pts[1:]:
            M.l.append(f"X{f3(x)} Y{f3(y)}")
        M.l.append("G80")
        for x, y in pts:
            M.cuts.append(("drill", x, y, zf + 1.0, zr, d / 2, 0.0))
    # ---- counterbores (helical with an end mill)
    for h, cb, kind, ms_, pts, zf in pats:
        if not cb:
            continue
        dt = em_for(cb["d"])
        rp = cb["d"] / 2 - dt / 2
        rpm = rpm_for(vc_em, dt, MILL_RPM_MAX)
        feed = min(MILL_FEED_MAX, rpm * 3 * 0.01 * dt) * (rp / (cb["d"] / 2) if rp > 0 else 1)
        M.tc(f"em{dt:g}", f"End mill Ø{dt:g} 3FL carbide (Al)", dt, cb["depth"] + 6, rpm)
        for x, y in pts:
            helix(M, x, y, rp, zf, zf - cb["depth"], 0.4, max(feed, 60), dt)
            M.cuts.append(("ring", x, y, zf + 1.0, zf - cb["depth"], max(0.0, rp - dt / 2), rp + dt / 2))
    # ---- threads
    for h, cb, kind, ms_, pts, zf in pats:
        if kind != "tap":
            continue
        p = PITCH[ms_]
        tdep = round(h["depth"] - 2 * p, 2)
        if ms_ >= 4:
            dt = THREAD_MILL[ms_]
            rp = ms_ / 2 - dt / 2
            rpm = rpm_for(150, dt, MILL_RPM_MAX)
            feed = max(60.0, min(MILL_FEED_MAX, rpm * 0.02 * 3) * rp / (ms_ / 2))
            M.tc(f"tm{ms_:g}", f"Thread mill M{ms_:g}x{p:g} single-profile, Ø{dt:g}", dt, tdep + 6, rpm)
            M.l.append(f"(THREAD MILL M{ms_:g}x{p:g} DEPTH {tdep:.2f}, CLIMB, BOTTOM UP, G3 = RH INTERNAL)")
            for x, y in pts:
                zb = zf - tdep
                M.l.append(f"G0 X{f3(x)} Y{f3(y)}")
                M.l.append(f"G0 Z{f3(zf + 1.0)}")
                M.l.append(f"G1 Z{f3(zb)} F{feed * 2:.0f}")
                M.l.append(f"G1 X{f3(x + rp)} F{feed:.0f}")
                z = zb
                while z < zf - 1e-6:
                    z = min(zf, z + p)
                    M.l.append(f"G3 X{f3(x + rp)} Y{f3(y)} I{f3(-rp)} J0 Z{f3(z)}")
                M.l.append(f"G1 X{f3(x)}")
                M.l.append(f"G0 Z{f3(zf + 2.0)}")
                M.cuts.append(("thread", x, y, zf, zb, ms_ / 2, h["d"] / 2))
        else:
            M.l += ["G80", "G0 Z25.000", "M9", "M5",
                    f"(HAND TAP M{ms_:g}x{p:g} TO DEPTH {tdep:.2f}: SPRING TAP GUIDE IN SPINDLE, PART STAYS CLAMPED)"]
            t = mill_tool(M.tools, f"guide", "Spring tap guide (hand tapping, spindle off)", 6.0, 20)
            M.l += [f"T{t['n']} M6", f"G43 H{t['n']}"]
            for i, (x, y) in enumerate(pts):
                M.l += [f"G0 X{f3(x)} Y{f3(y)}", f"G0 Z{f3(zf + 8.0)}",
                        f"M0 (HAND TAP M{ms_:g} HOLE {i + 1} OF {len(pts)}, THEN CYCLE START)"]
            M.l.append("G0 Z25.000")
            M.cur = "guide"
    # ---- milled features
    for ft in feats:
        if ft["kind"] == "circ":
            zf = zs(ft["z"])
            thru = True
            zb = zf - ft["depth"] - 0.3
            dt = em_for(ft["d"])
            if dt is None:
                continue
            dt = min(dt, 10.0)
            rpm = rpm_for(vc_em, dt, MILL_RPM_MAX)
            feed = min(MILL_FEED_MAX, rpm * 3 * 0.012 * dt)
            M.tc(f"em{dt:g}", f"End mill Ø{dt:g} 3FL carbide (Al)", dt, ft["depth"] + 8, rpm)
            M.l.append(f"({ft['what'].upper()}: {ft['n']} x Ø{ft['d']:.2f} THRU ON PCD {ft['pcd']:.2f})")
            R = ft["d"] / 2
            rp0 = R - dt / 2
            # how far in the part reaches into the circle: rings until covered
            c = ft["pcd"] / 2
            r_need = max(0.0, c - ft["r_part"] - 0.5) if ft.get("r_part") else 0.0
            rings = [rp0]
            while rings[-1] - dt / 2 > r_need + 1e-6:
                nxt = rings[-1] - 0.7 * dt
                if nxt <= 0.05:
                    rings.append(0.0); break
                rings.append(nxt)
            for x, y in pattern_xy(ft, flip):
                for rp in rings:
                    helix(M, x, y, rp, zf, zb, 1.0, feed * (max(rp, 0.1) / (rp + dt / 2)), dt)
                    M.cuts.append(("ring", x, y, zf + 1.0, zb, max(0.0, rp - dt / 2), rp + dt / 2))
        elif ft["kind"] == "ann":
            r0, r1, zt, zb = ft["r0"], ft["r1"], ft["ztop"], ft["zbot"]
            dt = max(e for e in STD_EM if e <= min(10.0, 0.8 * (r1 - r0)) + 1e-6)
            rpm = rpm_for(vc_em, dt, MILL_RPM_MAX)
            feed = min(MILL_FEED_MAX, rpm * 3 * 0.01 * dt) * 0.6
            M.tc(f"emL{dt:g}", f"End mill Ø{dt:g} 3FL long reach (Al)", dt, -zb + 5, rpm)
            M.l.append(f"(ANNULAR POCKET Ø{2 * r0:.2f}-Ø{2 * r1:.2f}, FLOOR Z{zb:.2f}, REACH {-zb:.1f} MM)")
            if ft.get("pocket"):
                dt = max(e for e in STD_EM if e <= min(10.0, 0.6 * r1) + 1e-6)
                M.tc(f"em{dt:g}", f"End mill Ø{dt:g} 3FL carbide (Al)", dt, -zb + 5, rpm_for(vc_em, dt, MILL_RPM_MAX))
            rings, rp = [], r1 - dt / 2
            while True:
                rings.append(rp)
                if rp - dt / 2 <= r0 + 1e-6:
                    break
                rp = max(rp - 0.7 * dt, (r0 + dt / 2) if r0 > 0 else 0.0)
            feed = min(MILL_FEED_MAX, rpm_for(vc_em, dt, MILL_RPM_MAX) * 3 * 0.01 * dt) * 0.6
            for rp in rings:
                M.l.append(f"G0 X0.000 Y0.000")
                helix(M, 0.0, 0.0, rp, zt, zb, 0.5, max(60.0, feed * max(rp, 0.1) / (rp + dt / 2)), dt)
                M.l.append("G0 Z25.000")
                M.cuts.append(("ring", 0.0, 0.0, zt + 1.0, zb, max(0.0, rp - dt / 2), rp + dt / 2))
        elif ft["kind"] == "rect":
            zf = zs(ft["z"])
            zb = zf - ft["depth"] - 0.3
            dt = 3.0
            rpm = rpm_for(vc_em, dt, MILL_RPM_MAX)
            feed = min(MILL_FEED_MAX, rpm * 3 * 0.01 * dt)
            M.tc(f"em{dt:g}", f"End mill Ø{dt:g} 3FL carbide (Al)", dt, ft["depth"] + 8, rpm)
            x0, y0 = ft["x"], (-ft["y"] if flip else ft["y"])
            hw, hh = ft["w"] / 2 - dt / 2, ft["h"] / 2 - dt / 2
            M.l.append(f"({ft['what'].upper()} {ft['w']:g} x {ft['h']:g} THRU, CORNER R{dt / 2:g})")
            loops = []
            a, b = hw, hh
            while a > 0 and b > 0:
                loops.append((a, b)); a -= 0.7 * dt; b -= 0.7 * dt
            M.l.append(f"G0 X{f3(x0)} Y{f3(y0)}")
            M.l.append(f"G0 Z{f3(zf + 1.0)}")
            z = zf
            while z > zb + 1e-6:
                z = max(zb, z - 0.75)
                M.l.append(f"G1 X{f3(x0)} Y{f3(y0 - hh)} Z{f3(z)} F{feed * 0.4:.0f}")
                M.l.append(f"G1 X{f3(x0)} Y{f3(y0 + hh)} F{feed:.0f}")
                for a, b in reversed(loops):
                    M.l += [f"G1 X{f3(x0 + a)} Y{f3(y0 + b)}", f"G1 X{f3(x0 + a)} Y{f3(y0 - b)}",
                            f"G1 X{f3(x0 - a)} Y{f3(y0 - b)}", f"G1 X{f3(x0 - a)} Y{f3(y0 + b)}",
                            f"G1 X{f3(x0 + a)} Y{f3(y0 + b)}"]
                M.l.append(f"G1 X{f3(x0)} Y{f3(y0)}")
            M.l.append(f"G0 Z{f3(zf + 2.0)}")
            M.cuts.append(("box", x0, y0, zf + 1.0, zb, ft["w"] / 2, ft["h"] / 2))
    if postlude:
        postlude(M)
    M.end()
    return M

def plate_contour(M, pn, r_out, r_in, zf, thick, flip):
    """ID by helical bore, OD by climb contour with 4 tabs (0.5 mm), for parts cut from plate."""
    zb = zf - thick - 0.3
    if r_in > 0.5:
        dt = min(6.0, em_for(2 * r_in) or 3.0)
        rpm = rpm_for(250, dt, MILL_RPM_MAX)
        feed = min(MILL_FEED_MAX, rpm * 3 * 0.01 * dt)
        M.tc(f"em{dt:g}", f"End mill Ø{dt:g} 3FL carbide (Al)", dt, thick + 8, rpm)
        M.l.append(f"(BORE Ø{2 * r_in:.2f} THRU, CORE FREE: STOP AND REMOVE SLUG IF NOT CUT)")
        rings = [r_in - dt / 2]
        while rings[-1] - dt / 2 > 1e-6:
            nxt = rings[-1] - 0.7 * dt
            if nxt <= 0.05:
                rings.append(0.0); break
            rings.append(nxt)
        for rp in rings:
            helix(M, 0.0, 0.0, rp, zf, zb, 0.6, feed * max(rp, 0.1) / (rp + dt / 2), dt)
            M.cuts.append(("ring", 0.0, 0.0, zf + 1.0, zb, max(0.0, rp - dt / 2), rp + dt / 2))
    dt = 6.0
    rpm = rpm_for(250, dt, MILL_RPM_MAX)
    feed = min(MILL_FEED_MAX, rpm * 3 * 0.012 * dt)
    M.tc("em6", "End mill Ø6 3FL carbide (Al)", dt, thick + 8, rpm)
    rp = r_out + dt / 2
    M.l.append(f"(OD Ø{2 * r_out:.2f} CONTOUR, 4 TABS 3 mm WIDE x 0.5 mm, CLIMB = G2 OUTSIDE)")
    M.l.append(f"G0 X{f3(rp)} Y0")
    M.l.append(f"G0 Z{f3(zf + 1.0)}")
    z = zf
    tab_top = zb + 0.3 + 0.5
    while z > zb + 1e-6:
        z = max(zb, z - 1.0)
        M.l.append(f"G1 Z{f3(max(z, tab_top) if z < tab_top else z)} F{feed * 0.3:.0f}")
        if z >= tab_top - 1e-6:
            M.l.append(f"G2 X{f3(rp)} Y0 I{f3(-rp)} J0 F{feed:.0f}")
        else:
            # final pass below tab height: arcs between tabs, lift over the tabs
            half = math.degrees((1.5 + dt / 2) / rp)
            for k in range(4):
                a0, a1 = -k * 90 - half, -(k + 1) * 90 + half
                xa, ya = rp * math.cos(math.radians(a0)), rp * math.sin(math.radians(a0))
                xb, yb = rp * math.cos(math.radians(a1)), rp * math.sin(math.radians(a1))
                M.l.append(f"G1 X{f3(xa)} Y{f3(ya)} Z{f3(tab_top)}")
                M.l.append(f"G1 Z{f3(z)}")
                M.l.append(f"G2 X{f3(xb)} Y{f3(yb)} I{f3(-xa)} J{f3(-ya)}")
                M.l.append(f"G1 Z{f3(tab_top)}")
    M.l.append(f"G0 Z{f3(zf + 2.0)}")
    M.cuts.append(("ring", 0.0, 0.0, zf + 1.0, zb, r_out, rp + dt / 2))

def keyseat_prog(pn, ft, L_z_max, mat):
    hdr = ["%", f"(NERO ROBOT {pn}  440MX SETUP K, microARC 4 FOURTH AXIS)", f"({BRAND})",
           f"(MATERIAL {mat.upper()}  WORKHOLDING: microARC 4 3-JAW CHUCK ON REAR JOURNAL, TAILSTOCK CENTRE IN ROD BORE)",
           "(G54: X0 = FREE END FACE OF HUB, Y0 Z0 = ROTARY AXIS, A0 = KEYSEAT ON TOP)"]
    M = MillProg(pn, hdr)
    b, t1 = ft["b"], ft["t1"]
    dt = max(e for e in STD_EM if e <= b - 0.4)
    r_sh = ft["shaft_d"] / 2
    rpm = rpm_for(200, dt, MILL_RPM_MAX)
    feed = min(MILL_FEED_MAX, rpm * 2 * 0.006 * dt)
    M.tc(f"em{dt:g}", f"End mill Ø{dt:g} 2FL carbide (keyseat)", dt, t1 + 6, rpm)
    x0, x1 = ft["z0"] - L_z_max + dt / 2, ft["z1"] - L_z_max - dt / 2
    zbot = r_sh - t1
    M.l += ["G0 A0", f"(KEYSEAT {b:g} P9 x {t1:g} DEEP, Ø{dt:g} TOOL, CENTRE + 2 SIDE PASSES)"]
    off = (b - dt) / 2
    M.l += [f"G0 X{f3(x0)} Y0", f"G0 Z{f3(r_sh + 2.0)}"]
    z = r_sh + 0.2
    while z > zbot + 1e-6:
        z = max(zbot, z - 0.4)
        M.l += [f"G1 Z{f3(z)} F{feed * 0.3:.0f}", f"G1 X{f3(x1)} F{feed:.0f}", f"G1 X{f3(x0)}"]
    for yy in (off, -off):
        M.l += [f"G1 Y{f3(yy)} F{feed * 0.5:.0f}", f"G1 X{f3(x1)} F{feed * 0.7:.0f}", f"G1 X{f3(x0)}", "G1 Y0"]
    M.l.append(f"G0 Z{f3(r_sh + 5.0)}")
    M.end()
    return M

# ---- mill-turn: axisymmetric parts too big for the 8L, cut from a framed plate on the 1100MX
MT_TOOLS = (10.0, 6.0, 3.0, 2.0)
FRAME_PINS = (76.0, 90.0, 104.0, 118.0)   # frame bolt/dowel patterns on the 1100MX sub-plate FX-1100-SUB
LATHE_SWING_MAX = 100.0       # 8L swing over the cross slide, mm (Tormach 8L machine specifications)

class RingProg:
    """Collects ring cuts in op coords for the sweep check (same format as Prog.moves)."""
    def __init__(self):
        self.moves, self.tools, self.lines = [], {}, []

def millturn_rings(L, op, M, R_, top_extra, tab_ring=None):
    """Rings of an end mill (axisymmetric envelope [rp-D/2, rp+D/2] x [zend, top]) clearing every air cell of
    this op, with rest machining by smaller tools. Returns the RingProg used by the sweep check."""
    part = L.part_op(op)
    cells = [c for c, (o, k) in L.cls.items() if o == op]
    allowed = unary_union([sbox(*L.cell_op(i, j, op)) for i, j in cells] + [sbox(-1, 0, L.Rs, top_extra + 5)]).buffer(
        1e-4, join_style=2)                     # closes float slivers between adjacent cells
    frame = sbox(L.Rs, -1e4, L.Rs + 200, 1e4)
    world = sbox(0, -1e4, L.Rs + 200, top_extra + 5)
    blocked0 = world.difference(allowed).union(frame).union(part)
    removed = Polygon()
    todo = allowed.intersection(sbox(0, -1e4, L.Rs, top_extra)).difference(part)
    if getattr(L, "axis_hole", None):       # drilled + reamed in the hole cycle of this setup
        todo = todo.difference(sbox(0, -1e4, L.axis_hole + 1e-3, 1e4))
    if tab_ring is not None:          # OP10 leaves a 0.5 mm skin under the parting plane; OP20's tab ring cuts it
        todo = todo.difference(sbox(tab_ring[0], -1e4, L.Rs, tab_ring[1] + 0.5))
        blocked0 = blocked0.union(sbox(tab_ring[0], -1e4, L.Rs, tab_ring[1] + 0.5))
    for D in MT_TOOLS:
        rings = []
        for alw, step in ((0.3, 0.4), (0.0, 0.6)):
            blocked = blocked0.union(part.buffer(alw, join_style=2)) if alw else blocked0
            grid = [D * 0.25]
            r = D * 0.25
            while r < L.Rs - D / 2 - 1e-6:
                r = min(r + step * D, L.Rs - D / 2); grid.append(r)
            if not alw:          # finishing rings exactly on every wall
                xs = {round(L.rs[i], 4) for i in range(L.ni + 1)}
                grid += [x + D / 2 for x in xs if x + D / 2 <= L.Rs - D / 2 + 1e-6] + \
                        [x - D / 2 for x in xs if x - D / 2 >= 0]
            for rp in sorted(set(round(g_, 4) for g_ in grid)):
                lo, hi = max(rp - D / 2, 0.0), rp + D / 2
                zstop = body_stop(blocked, lo, hi)
                if zstop >= top_extra - 1e-6:
                    continue
                sw = sbox(max(lo, 0), zstop, hi, top_extra + 1)
                gain = sw.intersection(todo).difference(removed).area
                if gain < 0.05:
                    continue
                rings.append((rp, zstop, alw))
                removed = removed.union(sw)
        if not rings:
            continue
        rpm = rpm_for(250, D, MILL_RPM_MAX)
        feed = min(MILL_FEED_MAX, rpm * 3 * 0.012 * D)
        M.tc(f"em{D:g}", f"End mill Ø{D:g} 3FL carbide (Al)", D, -min(z for _, z, _ in rings) + 5, rpm)
        M.l.append(f"(MILL-TURN Ø{D:g}: {len(rings)} RINGS, CLIMB G2 OUTSIDE / G3 INSIDE)")
        for rp, zstop, alw in rings:
            pitch = 1.0 if alw else 2.0
            if rp < 0.05:
                helix(M, 0.0, 0.0, 0.0, top_extra, zstop, pitch, feed * 0.4, D)
            else:
                helix(M, 0.0, 0.0, rp, top_extra, zstop, pitch, max(80.0, feed * rp / (rp + D / 2)), D)
            M.l.append("G0 Z25.000")
            R_.moves.append((f"em{D:g}", [(-D / 2, D / 2, 0, 300)], rp, top_extra + 1, rp, zstop, False))
    left = todo.difference(removed)
    tslot_rings(L, op, M, R_, left, blocked0, top_extra)
    return R_

TS_HEAD_D, TS_HEAD_H, TS_NECK_D = 25.0, 6.0, 11.0     # T-slot cutter for 12 mm slots (undercut reach 7 mm)

def tslot_rings(L, op, M, R_, left, blocked0, top_extra):
    """OD undercuts a vertical end mill cannot reach: T-slot cutter fed in radially, then a full circle."""
    Rh, Rn = TS_HEAD_D / 2, TS_NECK_D / 2
    comps = [g for g in getattr(left, "geoms", [left]) if g.area > 1.0]
    started = False
    H = TS_HEAD_H
    def clear(rc, rc_out, zc):
        q = unary_union([sbox(rc - Rh, zc, rc_out + Rh, zc + H),               # head path in + circle
                         sbox(rc - Rn, zc + H, rc_out + Rn, top_extra + 5),      # neck
                         sbox(rc_out - Rh, zc, rc_out + Rh, top_extra + 5)])     # descent outside
        hit = blocked0.intersection(q)
        return sum(h_.area for h_ in getattr(hit, "geoms", [hit])) < 1e-6
    for g in comps:
        _, zb, _, zt = g.bounds
        if zt - zb >= H:
            cand = []
            z = zb
            while z < zt - H - 1e-6:
                cand.append(z); z += H - 1.0
            cand.append(zt - H)
            zv = sorted({round(c[1], 4) for c in g.exterior.coords})     # floor steps: head bottom/top on each
            cand += [z for z in zv if zb - 1e-6 <= z <= zt - H + 1e-6] + [z - H for z in zv if zb - 1e-6 <= z - H <= zt - H + 1e-6]
            cand = sorted(set(round(c, 4) for c in cand))
        else:                               # short band: head overlaps it from below or above
            cand = [zt - H + k * 0.25 for k in range(int((H - (zt - zb)) / 0.25) + 1)]
        passes = []
        for zc0 in cand:
            done = False
            for dz in [k * 0.25 for k in range(int(H / 2 / 0.25) + 1)]:
                for zc in ((zc0 + dz, zc0 - dz) if dz else (zc0,)):
                    strip = g.intersection(sbox(0, zc, 1e4, zc + H))
                    if strip.area < 1e-6:
                        continue
                    rfl = strip.bounds[0]
                    above = blocked0.intersection(sbox(0, zc + H - 1e-3, L.Rs, top_extra + 5))
                    r_out = max([q.bounds[2] for q in getattr(above, "geoms", [above])
                                 if q.area > 1e-6 and q.bounds[0] < L.Rs - 1e-3] + [strip.bounds[2]])
                    rc_out = r_out + Rh + 0.5
                    if rc_out + Rh > L.Rs + 1e-6:
                        continue
                    rc = rfl + Rh
                    while rc < rc_out and not clear(rc, rc_out, zc):
                        rc += 0.25
                    if rc < rc_out and rc - Rh < strip.bounds[2] - 1e-3:
                        passes.append((round(zc, 3), rc, rc_out)); done = True; break
                if done:
                    break
        if not passes:
            L.flags.append(f"OP{op}0 undercut r{g.bounds[0]:.1f}-{g.bounds[2]:.1f} z{zb:.1f}-{zt:.1f}: "
                           "no T-slot position, needs a review")
            continue
        if not started:
            rpm = rpm_for(150, TS_HEAD_D, MILL_RPM_MAX)
            M.tc("tslot", f"T-slot cutter Ø{TS_HEAD_D:g} x {TS_HEAD_H:g}, neck Ø{TS_NECK_D:g} (undercuts)",
                 TS_HEAD_D, -zb + 5, rpm)
            started = True
        feed = 0.03 * 4 * rpm_for(150, TS_HEAD_D, MILL_RPM_MAX)
        M.l.append(f"(UNDERCUT R{g.bounds[0]:.2f}-{g.bounds[2]:.2f} FROM Z{zt:.2f} TO Z{zb:.2f}: "
                   "T-SLOT HEAD FED IN RADIALLY, CLIMB G2)")
        occ = [(-Rh, Rh, 0, H), (-Rn, Rn, H, 300)]
        for zc, rc, rc_out in sorted(set(passes)):
            M.l += [f"G0 X{f3(rc_out)} Y0", f"G0 Z{f3(top_extra + 2.0)}", f"G1 Z{f3(zc)} F{feed * 2:.0f}"]
            R_.moves.append(("tslot", occ, rc_out, top_extra + 2.0, rc_out, zc, True))
            steps = []
            r = rc_out
            while r > rc + 2.0 + 1e-6:
                r -= 2.0; steps.append(r)
            steps.append(rc)
            prev = rc_out
            for rr in steps:
                M.l += [f"G1 X{f3(rr)} F{feed * 0.5:.0f}", f"G2 X{f3(rr)} Y0 I{f3(-rr)} J0 F{feed * rr / (rr + Rh):.0f}"]
                R_.moves.append(("tslot", occ, prev, zc, rr, zc, False))
                prev = rr
            M.l += [f"G1 X{f3(rc_out)} F{feed:.0f}", f"G0 Z{f3(top_extra + 2.0)}"]
            R_.moves.append(("tslot", occ, rc, zc, rc_out, zc, True))
        M.l.append("G0 Z25.000")

def tab_ring_cut(L, op, M, D, z_sep, top_extra):
    """Separating ring through the parting plane with 4 tabs (3 mm wide, 0.5 mm high)."""
    rp = L.r_part + D / 2
    rpm = rpm_for(250, D, MILL_RPM_MAX)
    feed = min(MILL_FEED_MAX, rpm * 3 * 0.012 * D)
    M.tc(f"em{D:g}", f"End mill Ø{D:g} 3FL carbide (Al)", D, -z_sep + 5, rpm)
    M.l.append(f"(PARTING RING Ø{2 * rp:.2f}: 4 TABS 3 x 0.5 MM AT THE PARTING PLANE, PART STAYS IN THE FRAME)")
    zt = z_sep                      # OP20 already cleared the annulus to the parting plane
    helix(M, 0.0, 0.0, rp, top_extra, zt, 1.0, feed * 0.8, D)
    half = math.degrees((1.5 + D / 2) / rp)
    zb = z_sep - 0.5 - 0.3           # through the OP10 skin
    M.l.append(f"G0 X{f3(rp)} Y0")
    for k in range(4):
        a0, a1 = -k * 90 - half, -(k + 1) * 90 + half
        xa, ya = rp * math.cos(math.radians(a0)), rp * math.sin(math.radians(a0))
        xb, yb = rp * math.cos(math.radians(a1)), rp * math.sin(math.radians(a1))
        M.l += [f"G0 Z{f3(zt + 1.0)}", f"G0 X{f3(xa)} Y{f3(ya)}", f"G1 Z{f3(zb)} F{feed * 0.3:.0f}",
                f"G2 X{f3(xb)} Y{f3(yb)} I{f3(-xa)} J{f3(-ya)} F{feed * 0.6:.0f}"]
    M.l.append("G0 Z25.000")
    return (f"em{D:g}", [(-D / 2, D / 2, 0, 300)], rp, top_extra + 1, rp, zb, False)

# ---- 3D check of mill cuts
def cut_solids(cuts, to_part):
    """Mill cuts (setup coords) -> list of (label, body solid, tip probe or None) in part coords.
    The body runs up to Z+5 so the tool shank is checked too; spot-drill chamfers are intended and skipped."""
    out = []
    for c in cuts:
        kind, x, y, ztop, zbot = c[:5]
        if kind == "cone":
            continue
        if kind == "thread":
            with BuildPart() as p:
                with Locations((x, y, zbot)):
                    Cylinder(c[5], ztop - zbot, align=A.MIN)
            expect = math.pi * (c[5] ** 2 - c[6] ** 2) * (ztop - zbot)
            out.append((f"thread M{2 * c[5]:g} at X{x:.2f} Y{y:.2f} to Z{zbot:.2f}", to_part(p.part), None, expect))
            continue
        top = 5.0
        h = top - zbot
        with BuildPart() as p:
            if kind == "drill":
                with Locations((x, y, zbot)):
                    Cylinder(c[5], h, align=A.MIN)
            elif kind == "ring":
                with Locations((x, y, zbot)):
                    Cylinder(c[6], h, align=A.MIN)
                    if c[5] > 0.01:
                        Cylinder(c[5], h, align=A.MIN, mode=Mode.SUBTRACT)
            else:
                with Locations((x, y, zbot)):
                    Box(2 * c[5], 2 * c[6], h, align=A.MIN)
        probe = None
        if kind == "drill" and c[6] > 0:
            with BuildPart() as q:     # 0.5 mm wall probe under the drill point
                with Locations((x, y, zbot - c[6] - 0.5)):
                    Cylinder(0.4, c[6] + 0.5, align=A.MIN)
            probe = to_part(q.part)
        out.append((f"{kind} at X{x:.2f} Y{y:.2f} to Z{zbot:.2f}", to_part(p.part), probe, 0.0))
    return out

def mill_check(full, turned, setups):
    """Gouge = tool volume inside the finished part (body included); point = drill point leaves < 0.5 mm wall;
    uncut = turned solid minus every cut minus the finished part (features the programs miss)."""
    gouge, thin, solids = [], [], []
    for M, to_part in setups:
        for label, s, probe, expect in cut_solids(M.cuts, to_part):
            solids.append(s)
            v = (s & full).volume - expect
            if v > 0.05 + 0.002 * expect:
                gouge.append(dict(cut=label, mm3=round(v, 3)))
            if probe is not None and abs((probe & full).volume - probe.volume) > 1e-3:
                thin.append(label)
    rem = turned
    for s in solids:
        rem = rem - s
    left = rem - full
    pieces = [so for so in left.solids() if so.volume > 1.0]
    return dict(gouges=gouge, thin_wall_under_point=thin, uncut_mm3=round(sum(so.volume for so in pieces), 3),
                uncut=[dict(mm3=round(so.volume, 2), at=[round(v, 2) for v in (so.bounding_box().center().X,
                       so.bounding_box().center().Y, so.bounding_box().center().Z)]) for so in pieces[:12]],
                uncut_below_1mm3=round(left.volume - sum(so.volume for so in pieces), 3))

# ================================================================ per part
def flip_to_part(zmin):
    def f(shape):
        # setup flipped about X: (x, y, z_s) -> (x, -y, zmin - z_s)
        return Pos(0, 0, zmin) * (Rot(180, 0, 0) * shape)
    return f

def up_to_part(zmax):
    def f(shape):
        return Pos(0, 0, zmax) * shape
    return f

def workholding_for(d):
    if d <= 95:
        return f"4 in vise, soft jaws bored Ø{d:.2f}"
    return f"fixture plate, spigot in the bore + 3 strap clamps (OD Ø{d:.2f})"

PLATE_IN = [0.5, 0.625, 0.75, 0.875, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0]

def do_millturn(size, suf, pn, mat, route, prof, full, rec, feats, G, d, rep, thick, zmin, zmax):
    D0 = MT_TOOLS[0]
    rs, zs, solid = G
    r_true = max(rs[i + 1] for i in range(len(rs) - 1) for j in range(len(zs) - 1) if solid[i][j])
    L = Lathe(pn, prof, mat, rs_override=r_true + D0, grid=G)
    if any(k == "od_groove" for (o, k) in L.cls.values()):     # room outside for the T-slot head
        L = Lathe(pn, prof, mat, rs_override=r_true + TS_HEAD_D + 3.0, grid=G)
    L.r_part, L.r_env = r_true, r_true + D0        # sweep check: the part and its parting ring
    plate_in = next(t for t in PLATE_IN if t * 25.4 >= thick + 1.0)
    plate_t = plate_in * 25.4
    face_each = (plate_t - thick) / 2
    L.face_hi = L.face_lo = face_each
    need = math.ceil((2 * L.Rs + 2 * 28.0) / 5) * 5 / 2 - 12.0
    pin = next(p for p in FRAME_PINS if p >= need - 1e-6)      # one of the patterns on FX-1100-SUB
    side = int(2 * pin + 24)
    rep["route"] = "AF50 saw plate blank > 1100MX OP10 / OP20 mill-turn in a frame (part too big for the 8L) > 440MX if needed"
    rep["stock"] = (f"{mat}, {plate_in:g} in [{plate_t:.2f} mm] plate, blank {side} x {side} mm "
                    f"[{side / 25.4:.2f} x {side / 25.4:.2f} in] (AF50)")
    rep["flags"] += L.flags
    rep["flags"].append(f"Ø{2 * r_true:.1f} part needs a Ø{L.Ds:.0f} blank, over the 8L 4 in [100 mm] swing over the cross slide: mill-turned on the 1100MX")
    wh = (f"framed plate {side}x{side}: 4 x M8 SHCS at ({pin:g}, {pin:g}) corners + 2 x Ø8 dowels at (+-{pin:g}, 0) "
          f"into the 1100MX sub-plate FX-1100-SUB; OP20 = flip about X onto the same dowels")
    # frame prep program
    F = MillProg(pn, ["%", f"(NERO ROBOT {pn}  1100MX FRAME PREP)", f"({BRAND})",
                      f"(BLANK {side} X {side} X {plate_t:.2f} ON PARALLELS CLEAR OF THE HOLE LINES, STRAP CLAMPS AT THE Y EDGE CENTRES)", "(G54 X0 Y0 = BLANK CENTRE, Z0 = TOP)"])
    F.tc("spot", "Spot drill Ø6 90° carbide", 6.0, 10, rpm_for(100, 6, MILL_RPM_MAX))
    corners = [(pin, pin), (-pin, pin), (-pin, -pin), (pin, -pin)]
    dowels = [(pin, 0.0), (-pin, 0.0)]
    F.l.append(f"G0 X{f3(corners[0][0])} Y{f3(corners[0][1])}")
    F.l.append(f"G98 G81 X{f3(corners[0][0])} Y{f3(corners[0][1])} Z-1.5 R1.0 F250")
    F.l += [f"X{f3(x)} Y{f3(y)}" for x, y in corners[1:] + dowels] + ["G80"]
    F.tc("drill9", "Drill Ø9 carbide", 9.0, plate_t + 10, rpm_for(120, 9, MILL_RPM_MAX))
    F.l.append(f"G0 X{f3(corners[0][0])} Y{f3(corners[0][1])}")
    F.l.append(f"G98 G83 X{f3(corners[0][0])} Y{f3(corners[0][1])} Z{f3(-plate_t - 3.2)} R1.0 Q9.0 F{rpm_for(120, 9, MILL_RPM_MAX) * 0.1:.0f}")
    F.l += [f"X{f3(x)} Y{f3(y)}" for x, y in corners[1:]] + ["G80"]
    F.tc("drill7.8", "Drill Ø7.8 carbide (dowel pre-drill)", 7.8, plate_t + 10, rpm_for(120, 7.8, MILL_RPM_MAX))
    F.l.append(f"G0 X{f3(dowels[0][0])} Y0.000")
    F.l.append(f"G98 G83 X{f3(dowels[0][0])} Y0.000 Z{f3(-plate_t - 2.8)} R1.0 Q7.8 F{rpm_for(120, 7.8, MILL_RPM_MAX) * 0.1:.0f}")
    F.l += [f"X{f3(dowels[1][0])} Y0.000", "G80"]
    F.tc("ream8", "Reamer Ø8 H7 carbide", 8.0, plate_t + 10, rpm_for(60, 8, MILL_RPM_MAX))
    F.l.append(f"G0 X{f3(dowels[0][0])} Y0.000")
    F.l.append(f"G98 G85 X{f3(dowels[0][0])} Y0.000 Z{f3(-plate_t - 1.0)} R1.0 F{rpm_for(60, 8, MILL_RPM_MAX) * 0.12:.0f}")
    F.l += [f"X{f3(dowels[1][0])} Y0.000", "G80"]
    F.end()
    (d / f"{pn}_FRAME_1100MX.nc").write_text("\n".join(F.l) + "\n")
    rep["programs"].append(dict(file=f"{pn}_FRAME_1100MX.nc", machine="1100MX", setup="FRAME", workholding=f"blank on two parallels clear of the hole lines, 2 strap clamps at the Y edge centres in the 1100MX table T-slots; holes drilled 3 mm past the bottom face",
                                tools=F.tools, lines=len(F.l)))
    # a small through hole on the axis (encoder rod seat) is drilled and reamed, not ring-milled
    r_ax = None
    if all(not L.solid[0][j] for j in range(L.nj)):
        r_ax = min(L.rs[min(i for i in range(L.ni) if L.solid[i][j])] for j in range(L.nj)
                   if any(L.solid[i][j] for i in range(L.ni)))
        if 2 * r_ax <= 8.0 + 1e-6:
            rec = rec + [dict(z=zmax, pcd=0.0, n=1, d=round(2 * r_ax, 3), depth=thick, start=0.0, down=True,
                              thru=True, ream=True)]
            L.axis_hole = r_ax
    hs = hole_ops(rec)
    up = [(h, cb) for h, cb in hs if h["down"]]
    dn = [(h, cb) for h, cb in hs if not h["down"]]
    fu = [f for f in feats if f.get("down", True) and f["kind"] in ("circ", "rect")]
    fd = [f for f in feats if not f.get("down", True) and f["kind"] in ("circ", "rect")]
    rmax_part = r_true
    for ft in feats:
        if ft["kind"] == "circ":
            ft["r_part"] = r_true
    progs, setups = {}, []
    z_sep2 = L.zp(L.z_split, 2)
    z_sep1 = L.zp(L.z_split, 1)
    for op in (1, 2):
        e = L.end_of(op)
        R_ = RingProg()
        pre = (lambda M, op=op, R_=R_: millturn_rings(L, op, M, R_, face_each,
                                                     tab_ring=(r_true, z_sep1) if op == 1 else None))
        post = (lambda M, R_=R_: R_.moves.append(tab_ring_cut(L, 2, M, D0, z_sep2, face_each))) if op == 2 else None
        hdr = (f"(OP{op}0 = {'+Z' if e > 0 else '-Z'} END UP. G54: X0 Y0 = BLANK CENTRE = PART AXIS, Z0 = FINISHED END FACE,"
               f" PLATE TOP AT Z+{face_each:.2f})",)
        M = mill_setup(pn, size, f"OP{op}0", up if e > 0 else dn, fu if e > 0 else fd, zmax if e > 0 else zmin, thick,
                       e < 0, wh, mat, machine="1100MX", prelude=pre, postlude=post, extra_hdr=hdr)
        progs[op] = R_
        fn_ = f"{pn}_OP{op}0_1100MX.nc"
        (d / fn_).write_text("\n".join(M.l) + "\n")
        rep["programs"].append(dict(file=fn_, machine="1100MX", setup=f"OP{op}0 ({'+Z' if e > 0 else '-Z'} end up)",
                                    workholding=wh, tools=M.tools, lines=len(M.l)))
        setups.append((M, up_to_part(zmax) if e > 0 else flip_to_part(zmin)))
    rep["lathe_check"] = sweep_check(L, progs)
    rep["op_split"] = dict(e1="+Z" if L.e1 > 0 else "-Z", z_split=round(L.z_split, 3), mill_turn=True, blank=side,
                           plate_in=plate_in)
    rep["mill_check"] = mill_check(full, prof, setups)
    return rep

def do_part(size, suf, fn, mat, route, Lay, outdir):
    pn = f"{size}-{suf}"
    A.REC.clear(); A.FEAT.clear()
    full = fn(Lay)
    rec, feats = list(A.REC), list(A.FEAT)
    for h in rec:     # a hole is THRU when it breaks out into air in the CAD
        a = math.radians(h["start"])
        ze = h["z"] - h["depth"] - 0.2 if h["down"] else h["z"] + h["depth"] + 0.2
        h["thru"] = not full.is_inside(Vector(h["pcd"] / 2 * math.cos(a), h["pcd"] / 2 * math.sin(a), ze))
    prof = profile_solid(fn, Lay)
    bb = full.bounding_box()
    zmin, zmax = bb.min.Z, bb.max.Z
    thick = zmax - zmin
    d = outdir / pn
    d.mkdir(parents=True, exist_ok=True)
    rep = dict(part=pn, material=mat, route=route, programs=[], flags=[])
    hdr = lambda op, m: ["%", f"(NERO ROBOT {pn}  {op}  {m})", f"({BRAND})", f"(MATERIAL {mat.upper()})"]
    rmax_part = max(bb.size.X, bb.size.Y) / 2
    for ft in feats:
        if ft["kind"] == "circ":
            ft["r_part"] = rmax_part
    setups = []
    if suf in PLATE_PARTS:
        # one setup from plate: holes, features, ID, OD with tabs
        L = Lathe(pn, prof, mat)
        r_out = max(L.rs[i + 1] for i in range(L.ni) for j in range(L.nj) if L.solid[i][j])
        inner = [L.rs[i] for i in range(L.ni) for j in range(L.nj) if L.solid[i][j]]
        r_in = min(inner) if inner else 0.0
        plate_t = 25.4 * math.ceil(thick / 25.4 * 16) / 16 if thick > 2.1 else 2.03
        g_sp = math.ceil((r_out + 13.0) / math.sqrt(2) / 10.0) * 10.0    # M5 + Ø10 washer clear of the Ø6 contour tool
        side_p = max(math.ceil(2 * r_out + 14), int(2 * g_sp + 12))
        wh = (f"{plate_t:.2f} mm plate blank {side_p} sq on spoil plate FX-440-SPOIL, 4 x M5 SHCS + washer through "
              f"Ø5.5 corner holes at (±{g_sp:g}, ±{g_sp:g})")
        M = mill_setup(pn, size, "A", hole_ops(rec), feats, zmax, thick, False, wh, mat)
        M.l = M.l[:-7]   # reopen before end()
        plate_contour(M, pn, r_out, r_in, 0.0, thick, False)
        M.end()
        rep["stock"] = f"{mat}, {plate_t:.2f} mm [{plate_t / 25.4:.4f} in] plate, blank {side_p} x {side_p} mm with 4 x Ø5.5 holes at (±{g_sp:g}, ±{g_sp:g}) (AF50 / 24R)"
        (d / f"{pn}_A_440MX.nc").write_text("\n".join(M.l) + "\n")
        rep["programs"].append(dict(file=f"{pn}_A_440MX.nc", machine="PCNC 440MX", setup="A", workholding=wh,
                                    tools=M.tools, lines=len(M.l)))
        if thick < 2.05 and abs(thick - 2.0) < 0.1:
            rep["flags"].append("2.0 mm plate: buy 0.080 in [2.03 mm] 6061-T6 sheet, faces as supplied")
        elif abs(plate_t - thick) > 0.05:
            rep["flags"].append(f"face plate {plate_t:.2f} -> {thick:.2f} mm (fly-cut both sides before setup A)")
        setups.append((M, up_to_part(zmax)))
        rep["check"] = mill_check(full, prof, setups)
        return rep
    # ---------------- lathe (or mill-turn when the bar would not pass over the 8L cross slide)
    exact = suf == "109_encoder_rod"
    G = grid_of(prof)
    L = Lathe(pn, prof, mat, exact_stock=exact, grid=G)
    if L.Ds > LATHE_SWING_MAX and not exact:
        return do_millturn(size, suf, pn, mat, route, prof, full, rec, feats, G, d, rep, thick, zmin, zmax)
    r_true = max(L.rs[i + 1] for i in range(L.ni) for j in range(L.nj) if L.solid[i][j])
    for ft in feats:
        if ft["kind"] == "circ":
            ft["r_part"] = r_true
    rep["flags"] += L.flags
    # blank: OP10 grips raw bar on the far end; keep >= 10 mm of grip clear of OP10's cuts
    far = (L.z_split - L.zmin) if L.e1 > 0 else (L.zmax - L.z_split)
    grip_extra = max(0.0, 10.0 - (far - 3.0))
    L.face_hi, L.face_lo = (1.0, grip_extra + 1.0) if L.e1 > 0 else (grip_extra + 1.0, 1.0)
    blank = thick + 2.0 + grip_extra
    if exact:
        rep["stock"] = f"{L.stock_desc}, cut off on the 8L from bar (length {thick:.2f} + 2.0 parting/facing)"
    else:
        rep["stock"] = f"{mat}, {L.stock_desc}, AF50 sawn blank {blank:.1f} mm [{blank / 25.4:.3f} in] long"
    through = any(L.solid[0][j] is False for j in range(L.nj)) and all(not L.solid[0][j] for j in range(L.nj))
    progs = {}
    names = {1: "OP10", 2: "OP20"}
    for op in (1, 2):
        face_extra = 1.0 if op == 1 else (1.0 + grip_extra)
        e = L.end_of(op)
        hd = hdr(names[op], "8L LATHE")
        collet = L.Ds <= 6.0 + 1e-6          # ground rod: ER collet chuck instead of the 3-jaw
        if op == 1:
            hd.append(f"(STOCK: {rep['stock'].upper()}; GRIP RAW BLANK {min(10.0, far - 3.0 + grip_extra):.1f} MM IN "
                      + (f"AN ER16 COLLET {L.Ds:.1f} MM, ROD THROUGH THE SPINDLE)" if collet else "HARD JAWS)"))
        elif collet:
            hd.append(f"(FLIP. ER16 COLLET {L.grip_d:.2f} MM ON THE FINISHED ROD, PROTECT WITH A BRASS SHIM, {L.grip_len:.1f} MM IN)")
        else:
            hd.append(f"(FLIP. SOFT JAWS BORED TO {L.grip_d:.2f} MM, GRIP THE OP10 MAX-OD BAND, {L.grip_len:.1f} MM LONG)")
        hd.append(f"(Z0 = {'+Z' if e > 0 else '-Z'} END FACE OF THE PART AFTER THIS OP)")
        P = lathe_op(L, op, face_extra, through, hd)
        progs[op] = P
        fn_ = f"{pn}_{names[op]}_8L.nc"
        (d / fn_).write_text("\n".join(P.lines) + "\n")
        rep["programs"].append(dict(file=fn_, machine="8L lathe", setup=names[op],
                                    workholding=(f"ER16 collet chuck, Ø{L.Ds:g} collet" if collet else "3-jaw, hard jaws on raw blank") if op == 1
                                    else (f"ER16 collet chuck, Ø{L.grip_d:g} collet + brass shim" if collet else f"3-jaw soft jaws bored Ø{L.grip_d:.2f}"),
                                    end="+Z" if e > 0 else "-Z",
                                    tools=[dict(n=k, desc=v) for k, v in sorted(P.tools.items())], lines=len(P.lines)))
    rep["lathe_check"] = sweep_check(L, progs)
    rep["flags"] += [f for f in L.flags if f not in rep["flags"]]
    rep["classes"] = {}
    for (i, j), (op, k) in L.cls.items():
        rep["classes"][k] = rep["classes"].get(k, 0) + 1
    rep["op_split"] = dict(e1="+Z" if L.e1 > 0 else "-Z", z_split=round(L.z_split, 3), grip_d=round(L.grip_d, 3),
                           grip_len=round(L.grip_len, 3))
    # ---------------- mill setups
    hs = hole_ops(rec)
    up = [(h, cb) for h, cb in hs if h["down"]]
    dn = [(h, cb) for h, cb in hs if not h["down"]]
    fu = [f for f in feats if f.get("down", True) and f["kind"] in ("circ", "rect")]
    fd = [f for f in feats if not f.get("down", True) and f["kind"] in ("circ", "rect")]
    for m in L.milled:
        ft = dict(kind="ann", r0=m["r0"], r1=m["r1"], ztop=m["ztop"], zbot=m["zbot"], pocket=m.get("pocket", False))
        (fu if L.end_of(m["op"]) > 0 else fd).append(ft)
    if up or fu:
        wh = workholding_for(2 * rmax_part)
        M = mill_setup(pn, size, "A", up, fu, zmax, thick, False, wh, mat)
        (d / f"{pn}_A_440MX.nc").write_text("\n".join(M.l) + "\n")
        rep["programs"].append(dict(file=f"{pn}_A_440MX.nc", machine="PCNC 440MX", setup="A (+Z face up)", workholding=wh,
                                    tools=M.tools, lines=len(M.l)))
        setups.append((M, up_to_part(zmax)))
    if dn or fd:
        wh = workholding_for(2 * rmax_part)
        M = mill_setup(pn, size, "B", dn, fd, zmin, thick, True, wh, mat)
        (d / f"{pn}_B_440MX.nc").write_text("\n".join(M.l) + "\n")
        rep["programs"].append(dict(file=f"{pn}_B_440MX.nc", machine="PCNC 440MX", setup="B (-Z face up)", workholding=wh,
                                    tools=M.tools, lines=len(M.l)))
        setups.append((M, flip_to_part(zmin)))
    for ft in feats:
        if ft["kind"] == "keyseat":
            M = keyseat_prog(pn, ft, zmax, mat)
            (d / f"{pn}_K_440MX-4th.nc").write_text("\n".join(M.l) + "\n")
            rep["programs"].append(dict(file=f"{pn}_K_440MX-4th.nc", machine="PCNC 440MX + microARC 4", setup="K (4th axis)",
                                        workholding="microARC 4 chuck + tailstock", tools=M.tools, lines=len(M.l)))
            # keyseat as a box in part coords for the 3D check
            r_sh = ft["shaft_d"] / 2
            with BuildPart() as kb:
                with Locations((r_sh - ft["t1"], -ft["b"] / 2, ft["z0"])):
                    Box(ft["t1"] + 2.0, ft["b"], ft["z1"] - ft["z0"], align=(Align.MIN, Align.MIN, Align.MIN))
            M.cuts = []
            setups.append((M, None))
            rep.setdefault("_extra_cuts", []).append(kb.part)
    if setups:
        extra = rep.pop("_extra_cuts", [])
        real = [(M, t) for M, t in setups if t is not None]
        chk = mill_check(full, prof - extra[0] if extra else prof, real)
        rep["mill_check"] = chk
    return rep

def main(names):
    report = {}
    for name in names:
        Lay = A.Layout(A.SPECS[name])
        outdir = CAM / name.lower()
        if outdir.exists():
            import shutil
            shutil.rmtree(outdir)          # regenerate cleanly, never leave stale programs behind
        outdir.mkdir(parents=True, exist_ok=True)
        rows = []
        for suf, fn, mat, route in A.CUSTOM:
            r = do_part(name, suf, fn, mat, route, Lay, outdir)
            (outdir / r["part"] / "setup.json").write_text(json.dumps(r, indent=1, default=str))
            rows.append(r)
            lc = r.get("lathe_check", {})
            g = [k for k, v in lc.items() if isinstance(v, dict) and v.get("gouge_mm2", 0) > 1e-3]
            ml = lc.get("material_left", [])
            mc = r.get("mill_check") or r.get("check") or {}
            print(f"{r['part']:24s} progs {len(r['programs'])}  lathe gouge {g or '-'}  left {len(ml)}  "
                  f"mill gouge {len(mc.get('gouges', []))} uncut {mc.get('uncut_mm3')}  flags {len(r['flags'])}")
        report[name] = rows
    (CAM / "cam-report.json").write_text(json.dumps(report, indent=1, default=str))

if __name__ == "__main__":
    main(sys.argv[1:] or list(A.SPECS))
