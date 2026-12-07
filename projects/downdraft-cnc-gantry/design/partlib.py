"""Part library: every MADE part is defined once here (local geometry + where it sits), and the 3D model,
the flat pattern / DXF and the detail drawing are all derived from that one definition.

Part kinds
  SM   sheet-metal part: base L x W x t (outside mould-line dims) + up to 4 edge flanges (90°, inside radius = t)
  MP   machined / plasma-cut plate: outline polygon + holes (thru, tapped, counterbored, countersunk) + slots + pockets
  PR   profile part: tube / angle / bar cut to length + holes on faces (weldment members, cut-list items)
  BUY  bought part: modelled to the maker's envelope numbers for the twin and the assembly views

Local frames: SM / MP lie in local XY with thickness along +Z; flanges rise along +Z ("up") or -Z ("down").
Placement: list of (origin, x_dir, z_dir) world vectors (one per instance).
Hole spec dicts:
  dict(x, y, d, kind="thru")                                  clearance / plain hole
  dict(x, y, kind="tap", thread="M6x1.0", depth=None|mm)      tapped (tap drill from TAP table); depth None = THRU
  dict(x, y, kind="cbore", d=6.6, cb=11.0, cbd=6.5)           counterbore for SHCS
  dict(x, y, kind="csk", d=6.6, cs=12.6)                      90° countersink
  dict(x, y, kind="rivnut", thread="M6")                      hole for a steel rivet nut (RIVNUT table)
  dict(x, y, kind="ream", d=8.0, fit="H7", depth=..)          reamed / dowel hole
  any hole may carry use="what goes in it"
"""
import math
import build123d as bd

TAP = {"M3x0.5": 2.5, "M4x0.7": 3.3, "M5x0.8": 4.2, "M6x1.0": 5.0, "M8x1.25": 6.8, "M10x1.5": 8.5, "M12x1.75": 10.2,
       "1/4-20": 5.1, "3/8-16": 7.9, "1/2-13": 10.7}
CLR = {"M3": 3.4, "M4": 4.5, "M5": 5.5, "M6": 6.6, "M8": 9.0, "M10": 11.0, "M12": 13.5}          # ISO 273 medium
CB = {"M4": (8.0, 4.4), "M5": (10.0, 5.4), "M6": (11.0, 6.5), "M8": (15.0, 8.6), "M10": (18.0, 10.8), "M12": (20.0, 13.0)}  # ISO 4762 cbore Ø, depth
RIVNUT = {"M5": 7.1, "M6": 9.1, "M8": 11.1}   # steel flat-head rivet nut hole, 0.5-3.0 grip


def hole_d(h):
    k = h.get("kind", "thru")
    if k == "cbore" and "d" not in h and "thread" in h:      # fill from ISO 273 / ISO 4762 tables
        h["d"] = CLR[h["thread"]]
        h.setdefault("cb", CB[h["thread"]][0])
        h.setdefault("cbd", CB[h["thread"]][1])
    if k == "tap":
        return TAP[h["thread"]]
    if k == "rivnut":
        return RIVNUT[h["thread"]]
    return h["d"]


def hole_callout(h, t=None):
    """dual-unit shop callout for one hole (without quantity)."""
    from mechsheet import mmi, fin
    k = h.get("kind", "thru")

    def D(v):
        return f"Ø{v:.1f} [Ø{fin(v)}]"
    if k == "thru":
        return f"{D(h['d'])} THRU" + (f" {h['tol']}" if h.get("tol") else "")
    if k == "tap":
        dep = "THRU" if not h.get("depth") else f"↧ {mmi(h['depth'])}"
        drill = f"TAP DRILL {D(TAP[h['thread']])}" + ("" if not h.get("depth") else f" ↧ {mmi(h['depth'] + 0.3 * TAP[h['thread']] + 2)}")
        return f"{h['thread']}-6H {dep}, {drill}"
    if k == "cbore":
        return f"{D(h['d'])} THRU, ⌴ Ø{h['cb']:.1f} [{fin(h['cb'])}] ↧ {mmi(h['cbd'])}"
    if k == "csk":
        return f"{D(h['d'])} THRU, ⌵ Ø{h['cs']:.1f} [{fin(h['cs'])}] x 90°"
    if k == "rivnut":
        return f"{D(RIVNUT[h['thread']])} THRU FOR {h['thread']} STEEL RIVNUT (0.5-3.0 GRIP), INSTALL AFTER COAT"
    if k == "ream":
        dep = "THRU" if not h.get("depth") else f"↧ {mmi(h['depth'])}"
        return f"Ø{h['d']:.3f} {h.get('fit', 'H7')} [{fin(h['d'], 4)}] {dep} REAM"
    return D(hole_d(h))


class Part:
    kind = "?"

    def __init__(self, pn, name, material, qty=1, finish="", process="", notes=(), place=(), group="", mass_density=7.85e-6,
                 status="ENGINEERED", sheet=None):
        self.pn, self.name, self.material, self.qty, self.finish, self.process = pn, name, material, qty, finish, process
        self.notes = list(notes)
        self.place = list(place)
        self.group = group
        self.rho = mass_density
        if mass_density == 7.85e-6 and isinstance(material, str):          # density from the material name
            ml = material.lower()
            if "alumin" in ml:
                self.rho = 2.70e-6
            elif "copper" in ml or "c110" in ml:
                self.rho = 8.94e-6
            elif "uhmw" in ml or "hdpe" in ml:
                self.rho = 0.95e-6
            elif "mdf" in ml:
                self.rho = 0.75e-6
        self.status = status
        self.sheet = sheet
        self._solid = None

    def solid(self):
        if self._solid is None:
            self._solid = self.build()
        return self._solid

    def mass(self):
        try:
            return self.solid().volume * self.rho
        except Exception:
            return 0.0

    def placed(self):
        out = []
        for o, x, z in self.place:
            out.append(self.solid().moved(bd.Location(bd.Plane(origin=o, x_dir=x, z_dir=z))))
        return out


# ------------------------------------------------------------------------------------------------- sheet metal
class SM(Part):
    """Sheet part. L along local x, W along local y (outside dims), t thickness.
    flanges: {"S"|"N"|"W"|"E": dict(h=outside height, dir="up"|"down", holes=[(u, v, d or hole dict)])}
       S edge y=0, N edge y=W, W edge x=0, E edge x=L. u runs along the edge from its low-x / low-y end, v up from the base's outer face.
    holes: on the base (x, y from the outer corner) ; cutouts: list of polygons (closed, base coords) or dict(rect=(x, y, w, h), r=corner r)
    """
    kind = "SM"

    def __init__(self, pn, name, L, W, t, flanges=None, holes=(), cutouts=(), gauge="", profile=None, **kw):
        kw.setdefault("process", "Plasma cut on the 1300PL (fine-cut consumables), deburr, brake form (vendor or bench brake), powder coat")
        super().__init__(pn, name, **kw)
        self.L, self.W, self.t = L, W, t
        self.profile = [tuple(q) for q in profile] if profile else None     # base outline polygon (replaces the L x W rectangle)
        self.fl = flanges or {}
        self.holes = list(holes)
        self.cutouts = list(cutouts)
        self.gauge = gauge
        self.ri = t

    # --- 3D
    def _flange_box(self, e, f):
        L, W, t = self.L, self.W, self.t
        h = f["h"]
        z0, z1 = (0, h) if f.get("dir", "up") == "up" else (t - h, t)
        trimW = t if "W" in self.fl else 0.0
        trimE = t if "E" in self.fl else 0.0
        if e == "S":
            return (0, L, 0, t, z0, z1)
        if e == "N":
            return (0, L, W - t, W, z0, z1)
        y0 = t + 0.5 if "S" in self.fl else 0.0
        y1 = W - (t + 0.5) if "N" in self.fl else W
        if e == "W":
            return (0, t, y0, y1, z0, z1)
        return (L - t, L, y0, y1, z0, z1)

    def build(self):
        L, W, t = self.L, self.W, self.t
        if self.profile:
            with bd.BuildPart() as bp0:
                with bd.BuildSketch():
                    bd.Polygon(*self.profile, align=None)
                bd.extrude(amount=t)
            s = bp0.part
        else:
            s = bd.Pos(L / 2, W / 2, t / 2) * bd.Box(L, W, t)
        for e, f in self.fl.items():
            x0, x1, y0, y1, z0, z1 = self._flange_box(e, f)
            s = s + bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)
        cuts = []
        for h in self.holes:
            cuts.append(bd.Pos(h["x"], h["y"], t / 2) * bd.Cylinder(hole_d(h) / 2, t * 3))
        for c in self.cutouts:
            if isinstance(c, dict):
                x, y, w, hh = c["rect"]
                cuts.append(bd.Pos(x + w / 2, y + hh / 2, t / 2) * bd.Box(w, hh, t * 3))
            else:
                with bd.BuildPart() as bp:
                    with bd.BuildSketch():
                        bd.Polygon(*c, align=None)
                    bd.extrude(amount=t * 3)
                cuts.append(bp.part.moved(bd.Location((0, 0, -t))))
        for e, f in self.fl.items():
            for hh in f.get("holes", ()):
                u, v, d = hh[0], hh[1], (hh[2] if not isinstance(hh[2], dict) else hole_d(hh[2]))
                sgn = 1 if f.get("dir", "up") == "up" else -1
                zc = (v if sgn > 0 else t - v)
                if e == "S":
                    cuts.append(bd.Pos(u, t / 2, zc) * bd.Rot(90, 0, 0) * bd.Cylinder(d / 2, t * 3))
                elif e == "N":
                    cuts.append(bd.Pos(u, W - t / 2, zc) * bd.Rot(90, 0, 0) * bd.Cylinder(d / 2, t * 3))
                elif e == "W":
                    cuts.append(bd.Pos(t / 2, u, zc) * bd.Rot(0, 90, 0) * bd.Cylinder(d / 2, t * 3))
                else:
                    cuts.append(bd.Pos(L - t / 2, u, zc) * bd.Rot(0, 90, 0) * bd.Cylinder(d / 2, t * 3))
        for c in cuts:
            try:
                s = s - c
            except Exception:
                pass
        return s

    # --- flat pattern
    def bd_(self):
        import params as P
        return P.bend_deduction(self.t, self.ri)

    def ba_(self):
        import params as P
        return P.bend_allowance(self.t, self.ri)

    def flat(self):
        """returns dict(outline=[poly], holes=[(x, y, r, spec)], cut_polys, bends=[((x1, y1), (x2, y2), label)], size, map, BD, BA).
        Flat coordinates: origin at the lower-left of the flat blank; base outer point (x, y) maps to (x + fW - BD, y + fS - BD)."""
        from shapely.geometry import box as sbox
        from shapely.ops import unary_union
        t, BD, ba = self.t, self.bd_(), self.ba_()
        osb = t + self.ri
        h = {e: self.fl.get(e, {}).get("h", 0.0) for e in "SNWE"}
        dx0 = h["W"] - BD if h["W"] else 0.0
        dy0 = h["S"] - BD if h["S"] else 0.0
        FL = self.L + (h["W"] - BD if h["W"] else 0) + (h["E"] - BD if h["E"] else 0)
        FW = self.W + (h["S"] - BD if h["S"] else 0) + (h["N"] - BD if h["N"] else 0)

        def m(x, y):
            return x + dx0, y + dy0
        xs = (h["W"] - osb) if h["W"] else 0.0
        xe = FL - (h["E"] - osb) if h["E"] else FL
        ys = (h["S"] - osb) if h["S"] else 0.0
        ye = FW - (h["N"] - osb) if h["N"] else FW
        if self.profile:
            from shapely.geometry import Polygon as SPoly
            core = SPoly([m(*q) for q in self.profile])
            # trim the core back to the bend zones of the flanged edges
            core = core.intersection(sbox(xs if h["W"] else -1e6, ys if h["S"] else -1e6, xe if h["E"] else 1e6, ye if h["N"] else 1e6))
            rects = [core]
        else:
            rects = [sbox(xs, ys, xe, ye)]
        for e in self.fl:
            x0, x1, y0, y1, _, _ = self._flange_box(e, self.fl[e])
            if e == "S":
                rects.append(sbox(max(xs, m(x0, 0)[0]), 0, min(xe, m(x1, 0)[0]), max(ys, dy0) + 0.01))
            if e == "N":
                rects.append(sbox(max(xs, m(x0, 0)[0]), min(ye, m(0, self.W)[1]) - 0.01, min(xe, m(x1, 0)[0]), FW))
            if e == "W":
                rects.append(sbox(0, max(ys, m(0, y0)[1]), max(xs, dx0) + 0.01, min(ye, m(0, y1)[1])))
            if e == "E":
                rects.append(sbox(min(xe, m(self.L, 0)[0]) - 0.01, max(ys, m(0, y0)[1]), FL, min(ye, m(0, y1)[1])))
        poly = unary_union(rects).simplify(0.02)
        out = [(round(x, 3), round(y, 3)) for x, y in list(poly.exterior.coords)[:-1]]
        holes = []
        for hd in self.holes:
            x, y = m(hd["x"], hd["y"])
            holes.append((x, y, hole_d(hd) / 2, hd))
        cut_polys = []
        for c in self.cutouts:
            if isinstance(c, dict):
                x, y, w, hh = c["rect"]
                p0 = m(x, y)
                cut_polys.append([(p0[0], p0[1]), (p0[0] + w, p0[1]), (p0[0] + w, p0[1] + hh), (p0[0], p0[1] + hh)])
            else:
                cut_polys.append([m(*q) for q in c])
        bends = []
        for e, f in self.fl.items():
            lab = f"BEND {f.get('dir', 'up').upper()} 90° R{self.ri:.1f} [{self.ri / 25.4:.3f}]"
            if e == "W":
                bends.append(((xs + ba / 2, ys), (xs + ba / 2, ye), lab))
            if e == "E":
                bends.append(((xe - ba / 2, ys), (xe - ba / 2, ye), lab))
            if e == "S":
                bends.append(((xs, ys + ba / 2), (xe, ys + ba / 2), lab))
            if e == "N":
                bends.append(((xs, ye - ba / 2), (xe, ye - ba / 2), lab))
            for hh in f.get("holes", ()):
                u, v = hh[0], hh[1]
                spec = hh[2] if isinstance(hh[2], dict) else dict(kind="thru", d=hh[2])
                r = hole_d(spec) / 2
                vflat = v - osb
                if e == "S":
                    x, y = m(u, 0)[0], ys - vflat
                elif e == "N":
                    x, y = m(u, 0)[0], ye + vflat
                elif e == "W":
                    x, y = xs - vflat, m(0, u)[1]
                else:
                    x, y = xe + vflat, m(0, u)[1]
                holes.append((x, y, r, dict(spec, flange=e)))
        return dict(outline=out, holes=holes, cut_polys=cut_polys, bends=bends, size=(FL, FW), map=m, BD=BD, BA=ba)


# ------------------------------------------------------------------------------------------------- machined / cut plate
class MP(Part):
    kind = "MP"

    def __init__(self, pn, name, outline, t, holes=(), slots=(), pockets=(), chamfer=0.0, **kw):
        kw.setdefault("process", "Machine on the 1100MX (or 24R for aluminium plates over 457 mm), deburr")
        super().__init__(pn, name, **kw)
        if isinstance(outline, (tuple, list)) and len(outline) == 2 and not isinstance(outline[0], (tuple, list)):
            L, W = outline
            outline = [(0, 0), (L, 0), (L, W), (0, W)]
        self.outline = [tuple(p) for p in outline]
        self.t = t
        self.holes = list(holes)
        self.slots = list(slots)          # (x1, y1, x2, y2, w, thru|depth)
        self.pockets = list(pockets)      # dict(rect=(x, y, w, h), depth, r)
        xs = [p[0] for p in self.outline]; ys = [p[1] for p in self.outline]
        self.L, self.W = max(xs) - min(xs), max(ys) - min(ys)

    def build(self):
        t = self.t
        with bd.BuildPart() as bp:
            with bd.BuildSketch():
                bd.Polygon(*self.outline, align=None)
            bd.extrude(amount=t)
        s = bp.part
        for h in self.holes:
            k = h.get("kind", "thru")
            d = hole_d(h)
            dep = h.get("depth") or t * 3
            z_top = t if h.get("side", "top") == "top" else 0
            sg = -1 if z_top == t else 1
            c = bd.Pos(h["x"], h["y"], z_top + sg * dep / 2) * bd.Cylinder(d / 2, dep) if h.get("depth") else bd.Pos(h["x"], h["y"], t / 2) * bd.Cylinder(d / 2, t * 3)
            s = s - c
            if k == "cbore":
                s = s - bd.Pos(h["x"], h["y"], z_top + sg * h["cbd"] / 2) * bd.Cylinder(h["cb"] / 2, h["cbd"])
            if k == "csk":
                r = h["cs"] / 2
                s = s - bd.Pos(h["x"], h["y"], z_top - (r if z_top == t else -r) / 2 * 0 - (r / 2 if z_top == t else -r / 2)) * bd.Cone(0.01 if z_top == t else r, r if z_top == t else 0.01, r)
        for x1, y1, x2, y2, w, *dep in self.slots:
            L = math.hypot(x2 - x1, y2 - y1)
            ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
            with bd.BuildPart() as sp:
                with bd.BuildSketch(bd.Location(((x1 + x2) / 2, (y1 + y2) / 2, -t), (0, 0, ang))):
                    bd.SlotOverall(L + w, w)
                bd.extrude(amount=t * 3)
            s = s - sp.part
        for pk in self.pockets:
            x, y, w, hh = pk["rect"]
            dep = pk["depth"]
            z0 = t - dep if pk.get("side", "top") == "top" else 0
            s = s - bd.Pos(x + w / 2, y + hh / 2, z0 + dep / 2) * bd.Box(w, hh, dep)
        return s


# ------------------------------------------------------------------------------------------------- profiles
class PR(Part):
    """Profile cut to length along local x. section: ("tube", B, H, t) | ("angle", a, b, t) | ("flat", w, t) | ("round", d) | ("chan", h, b, t)
    holes: dict(x along length, face="top"|"bottom"|"front"|"back"|"leg1"|"leg2", y across face from its centre, d / kind)"""
    kind = "PR"

    def __init__(self, pn, name, section, length, holes=(), miters=(0, 0), notches=(), **kw):
        kw.setdefault("process", "Saw cut on the AF50 (square or as noted), drill on the 1100MX or mag drill, deburr")
        super().__init__(pn, name, **kw)
        self.sec, self.length, self.holes, self.miters = section, length, list(holes), miters
        self.notches = list(notches)      # angle only: (x centre, width, depth from the toe of leg1)

    def build(self):
        k = self.sec[0]
        L = self.length
        if k == "tube":
            _, B, H, t = self.sec
            s = bd.Pos(L / 2, 0, 0) * (bd.Box(L, B, H) - bd.Box(L * 1.1, B - 2 * t, H - 2 * t))
        elif k == "angle":
            _, a, b, t = self.sec
            s = bd.Pos(L / 2, a / 2, t / 2) * bd.Box(L, a, t) + bd.Pos(L / 2, t / 2, b / 2) * bd.Box(L, t, b)
        elif k == "flat":
            _, w, t = self.sec
            s = bd.Pos(L / 2, 0, t / 2) * bd.Box(L, w, t)
        elif k == "round":
            s = bd.Pos(L / 2, 0, 0) * bd.Rot(0, 90, 0) * bd.Cylinder(self.sec[1] / 2, L)
        elif k == "chan":
            _, h, b, t = self.sec
            s = (bd.Pos(L / 2, 0, t / 2) * bd.Box(L, h, t) + bd.Pos(L / 2, -h / 2 + t / 2, b / 2) * bd.Box(L, t, b)
                 + bd.Pos(L / 2, h / 2 - t / 2, b / 2) * bd.Box(L, t, b))
        else:
            raise ValueError(k)
        for h in self.holes:
            d = hole_d(h)
            f = h.get("face", "top")
            if k == "tube":
                _, B, H, t = self.sec
                if f in ("top", "bottom"):
                    c = bd.Pos(h["x"], h.get("y", 0), (H / 2 - t / 2) * (1 if f == "top" else -1)) * bd.Cylinder(d / 2, t * 3)
                    if h.get("through_both"):
                        c = bd.Pos(h["x"], h.get("y", 0), 0) * bd.Cylinder(d / 2, H * 1.5)
                else:
                    c = bd.Pos(h["x"], (B / 2 - t / 2) * (1 if f == "back" else -1), h.get("y", 0)) * bd.Rot(90, 0, 0) * bd.Cylinder(d / 2, t * 3)
                    if h.get("through_both"):
                        c = bd.Pos(h["x"], 0, h.get("y", 0)) * bd.Rot(90, 0, 0) * bd.Cylinder(d / 2, B * 1.5)
            elif k == "angle":
                _, a, b, t = self.sec
                if f == "leg1":
                    c = bd.Pos(h["x"], h["y"], t / 2) * bd.Cylinder(d / 2, t * 3)
                else:
                    c = bd.Pos(h["x"], t / 2, h["y"]) * bd.Rot(90, 0, 0) * bd.Cylinder(d / 2, t * 3)
            elif k == "flat":
                _, w, t = self.sec
                c = bd.Pos(h["x"], h.get("y", 0), t / 2) * bd.Cylinder(d / 2, t * 3)
            elif k == "chan":
                _, hh, b, t = self.sec
                c = bd.Pos(h["x"], h.get("y", 0), t / 2) * bd.Cylinder(d / 2, t * 3)
            else:
                continue
            s = s - c
        if k == "angle":
            _, a, b, t = self.sec
            for xc, w, dep in self.notches:
                s = s - bd.Pos(xc, a - dep / 2, t / 2) * bd.Box(w, dep, t * 3)
        return s


# ------------------------------------------------------------------------------------------------- bought
class BUY(Part):
    kind = "BUY"

    def __init__(self, pn, name, maker_pn, builder, vendor="", unit_usd=None, **kw):
        kw.setdefault("material", "-")
        super().__init__(pn, name, **kw)
        self.maker_pn, self.builder, self.vendor, self.unit_usd = maker_pn, builder, vendor, unit_usd

    def build(self):
        return self.builder()


def bolt_row(a, b, pitch=150.0, end=25.0):
    """evenly spaced positions from a+end to b-end with spacing <= pitch."""
    L = b - a - 2 * end
    if L <= 0:
        return [(a + b) / 2]
    n = max(1, math.ceil(L / pitch))
    return [a + end + L * i / n for i in range(n + 1)]
