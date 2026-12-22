"""Rev B solid model: STEP per made part, assembly STEP, coloured GLBs, masses and an interference check."""
import json, math, pathlib, sys
from build123d import *
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"design"))
import params as P
from params import IN
OUT = ROOT/"cad/out"; OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((ROOT/"calc/results.json").read_text()); tw, tc, ts, td = R["tw"], R["tc"], R["ts"], R["td"]
def rev(pts, x=0, y=0): return Pos(x, y, 0)*revolve(Plane.XZ*make_face(Polyline(*[(a, b) for a, b in pts], close=True)), Axis.Z)
def cz(x, y, z0, z1, d): return Pos(x, y, (z0+z1)/2)*Cylinder(d/2, z1-z0)
def cx(x0, x1, y, z, d): return Pos((x0+x1)/2, y, z)*Rot(0, 90, 0)*Cylinder(d/2, x1-x0)
def cyy(y0, y1, x, z, d): return Pos(x, (y0+y1)/2, z)*Rot(90, 0, 0)*Cylinder(d/2, y1-y0)
def bx(x0, x1, y0, y1, z0, z1): return Pos((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)*Box(x1-x0, y1-y0, z1-z0)
def tube(pts, od, wall):
    def solid(r, e):
        o = None
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            v = Vector(*b)-Vector(*a); u = v.normalized(); s = e if i == 0 else 0; f = e if i == len(pts)-2 else 0
            c = extrude(Plane(origin=Vector(*a)-u*s, z_dir=u)*Circle(r), v.length+s+f); o = c if o is None else o+c
        for q in pts[1:-1]: o = o+Pos(*q)*Sphere(r)
        return o
    return solid(od/2, 0)-solid(od/2-wall, 1)
RHO = {"FRP": 1500, "PVC": 1400, "304 SS": 7930, "HDPE": 955, "EPDM": 1150, "pultruded": 1800, "concrete": 2400, "steel": 7850}
parts = []
def add(no, name, sh, col, mat, x=0, z=0, made=True, kg=None, cut=False):
    parts.append(dict(no=no, name=name, shape=Pos(x, 0, z)*sh, color=col, mat=mat, made=made, cut=cut, kg=kg if kg else sh.volume/1e9*RHO.get(mat, 1000)))
TEAL, DOMEC, CONEC, WHITE, SLATE, STEEL, BLACK, GREY, BLUE = (.10,.36,.42), (.13,.42,.48), (.85,.87,.84), (.94,.94,.92), (.20,.24,.28), (.75,.77,.8), (.12,.12,.13), (.70,.69,.66), (.17,.45,.68)
fb = P.FL_CORE+2*ts                                            # floor sandwich thickness
hz = lambda z: P.R_AT(z)+tw
prof = [(0, -fb), (P.RB+tw+P.LIP, -fb), (P.RB+tw+P.LIP, -fb+P.LIP_T), (hz(0), -fb+P.LIP_T)]
for z in P.RIBS:
    w, c, h = P.RIB_W/2, P.RIB_CW/2, P.RIB_H+P.RIB_T; prof += [(hz(z-w), z-w), (hz(z)+h, z-c), (hz(z)+h, z+c), (hz(z+w), z+w)]
prof += [(hz(P.HB-P.FLG_T), P.HB-P.FLG_T), (P.RR+tw+P.FLG, P.HB-P.FLG_T), (P.RR+tw+P.FLG, P.HB), (P.RR, P.HB), (P.RB, 0), (0, 0)]
BODY = rev(prof)
BC = P.RR+tw+P.FLG*.55
holes = None
for i in range(P.NBOLT):
    a = 2*math.pi*(i+.5)/P.NBOLT; h = cz(BC*math.cos(a), BC*math.sin(a), P.HB-30, P.HB+40, 14.3); BODY -= h
def dome(necks, co=()):
    n = 24; ri = [P.RR*i/n for i in range(n+1)]
    f = lambda r, t: P.HB+math.sqrt((P.RS+t)**2-r*r)-(P.RS-P.RISE)
    rin = [(r, f(r, 0)) for r in ri]; ro_ = P.RR+tw*.6; rout = [(r, f(r, td)) for r in [ro_*i/n for i in range(n+1)]]
    zf = P.HB+P.FLG_T
    out = [p for p in rout if p[1] > zf+1]
    d = Rot(0, 0, 37)*rev([(0, rin[0][1])]+rin[1:]+[(P.RR+tw+P.FLG, P.HB), (P.RR+tw+P.FLG, zf), (out[-1][0]+4, zf)]+out[::-1][:-1]+[(0, rout[0][1])])
    top = P.HB+P.RISE+P.NECK_H
    for x in necks: d = d+(cz(x, 0, P.DOME(abs(x)+P.NECK/2)-8, top, P.NECK+2*td)-Rot(0, 0, 37)*rev([(0, P.HB-20)]+rin[1:-1]+[(P.RR-1, P.HB-20)]))
    for x, y, dia in co: d = d+(cz(x, y, P.DOME(math.hypot(x, y)+dia/2)-8, top, dia+2*td)-Rot(0, 0, 37)*rev([(0, P.HB-20)]+rin[1:-1]+[(P.RR-1, P.HB-20)]))
    for x in necks: d = d-cz(x, 0, P.HB-50, top+1, P.NECK)
    for x, y, dia in co: d = d-cz(x, y, P.HB-50, top+1, dia)
    for i in range(P.NBOLT):
        a = 2*math.pi*(i+.5)/P.NBOLT; d = d-cz(BC*math.cos(a), BC*math.sin(a), P.HB-30, P.HB+40, 14.3)
    return d
BOOT = 127.0; inv = lambda z: z+P.OD4/2-6
wall = lambda z: P.R_AT(z)
def holesx(b, lst):                                             # (side, y, z, dia)
    for s, y, z, d in lst: b = b-(cx(P.RB-160, P.RR+80, y, z, d) if s > 0 else cx(-P.RR-80, -P.RB+160, y, z, d))
    return b
ZI, ZT, ZO, Z3 = inv(P.INV_IN), inv(P.WL1), inv(P.WL), inv(P.WL3)
H1 = [(-1, 0, ZI, BOOT), (1, 0, ZT, BOOT), (1, P.REC_Y, P.REC_Z-15, 73)]
H2 = [(-1, 0, ZT-6, BOOT), (1, 0, ZO, BOOT), (-1, P.REC_Y, P.REC_Z-9, 73)]
H3 = [(-1, 0, Z3, BOOT), (1, 0, 64*IN, 48)]
B1, B2, B3 = holesx(BODY, H1), holesx(BODY, H2)-cyy(-P.RR-60, -P.RB+100, P.DISC[2][0]*IN, P.AIR_Z, 41), holesx(BODY, H3)
CO1 = [(P.XT_IN, 0, 6*IN)]
for n, b, x, z, k in ((1, B1, P.X1, 0, []), (2, B2, P.X2, 0, []), (3, B3, P.X3, -P.DROP3, [])): add(f"FG-101-{n}", ("Trash", "Aeration", "Pump")[n-1]+" tank body", b, TEAL, "FRP", x, z, kg=R["body"], cut=True)
DA, DB = dome([0], CO1), dome([P.MH_A, P.MH_C])
add("FG-111", "Dome, one manway", DA, DOMEC, "FRP", P.X1, cut=True); add("FG-112", "Dome, two manways", DB, DOMEC, "FRP", P.X2, cut=True); add("FG-111", "Dome, one manway", DA, DOMEC, "FRP", P.X3, -P.DROP3, cut=True)
# cone
a = math.radians(P.CANG); e = tc/math.sin(a)
cone = rev([(0, P.CZ0-tc), (P.CB+e*.6, P.CZ0-tc), (P.CR+tc, P.CSK-3), (P.CR+tc, P.CTOP-P.FLG_T*.8), (P.CR+3.2*IN, P.CTOP-P.FLG_T*.8), (P.CR+3.2*IN, P.CTOP), (P.CR, P.CTOP), (P.CR, P.CSK), (P.CB, P.CZ0), (0, P.CZ0)], P.CX)
cone = cone+cx(P.CX-P.CR-75, P.CX-P.CR+18, 0, P.PORT_Z, P.PORT_D+16)-(rev([(0, P.CZ0), (P.CB, P.CZ0), (P.CR, P.CSK), (P.CR, P.CTOP+1), (0, P.CTOP+1)], P.CX))
cone = cone-cx(P.CX-P.CR-90, P.CX-P.CR+40, 0, P.PORT_Z, P.PORT_D)-cx(P.CX+P.CR-90, P.CX+P.CR+30, 0, ZO, BOOT)-cx(P.CX-P.CR-30, P.CX, P.REC_Y, P.REC_Z-3, 76)
cone = cone+cx(P.CX-P.CR-75, P.CX-P.CR-65, 0, P.PORT_Z, 340)-cx(P.CX-P.CR-80, P.CX-P.CR-60, 0, P.PORT_Z, P.PORT_D)
xcut = P.R_AT(P.CTOP)-6
cone = cone & (cz(0, 0, -50, P.CTOP+20, 2*xcut))                                     # rim trimmed to clear the tank wall
add("FG-120", "Cone clarifier", cone, CONEC, "FRP", P.X2, cut=True)
h_, bf, tb = P.BEAM; ztb = P.CTOP-P.FLG_T*.8; half = math.sqrt(P.R_AT(62*IN)**2-(P.BEAM_Y+bf)**2)-6
for s in (-1, 1):
    y0, y1 = P.BEAM_Y, P.BEAM_Y+bf; m = lambda q0, q1: (min(s*q0, s*q1), max(s*q0, s*q1))
    b = bx(-half, half, *m(y1-tb, y1), ztb-h_, ztb)+bx(-half, half, *m(y0, y1), ztb-tb, ztb)+bx(-half, half, *m(y0, y1), ztb-h_, ztb-h_+tb)
    add("FG-121", "Cone beam, pultruded channel 4 in", b, STEEL, "pultruded", P.X2)
    for sx in (-1, 1):
        q = bx(min(sx*(half-90), sx*(half+80)), max(sx*(half-90), sx*(half+80)), *m(y0-20, y1+30), ztb-h_-110, ztb-h_)-bx(min(sx*(half-90), sx*(half-0)), max(sx*(half-90), sx*(half-0)), *m(y0-10, y1+20), ztb-h_-111, ztb-h_-8)
        q = q & rev([(0, 40*IN), (P.R_AT(40*IN)-.5, 40*IN), (P.R_AT(P.HB)-.5, P.HB), (0, P.HB)])
        add("FG-122", "Beam bracket", q, TEAL, "FRP", P.X2)
xs = P.CX-P.CR-75
scr = cx(xs-P.SCR_L, xs, 0, P.PORT_Z, P.SCR_D)-cx(xs-P.SCR_L+1.5, xs+1, 0, P.PORT_Z, P.SCR_D-3)+cx(xs-3, xs, 0, P.PORT_Z, 340)-cx(xs-4, xs+1, 0, P.PORT_Z, P.SCR_D-3)
add("FG-205", "Carrier screen basket", scr, STEEL, "304 SS", P.X2, z=0)
xd = P.CX-P.CR+215
add("FG-206", "Inlet downcomer, 8 in", tube([(P.CX-P.CR-20, 0, P.PORT_Z), (xd, 0, P.PORT_Z), (xd, 0, P.PORT_Z-11*IN)], 202, 5), WHITE, "PVC", P.X2)
# pipes, global x
W4 = 6.0; tee = lambda x, z0, z1: tube([(x, 0, z1), (x, 0, z0)], P.OD4, W4)
add("FG-203", "Inlet tee", tube([(-P.RR-200, 0, ZI), (P.XT_IN, 0, ZI)], P.OD4, W4)+tee(P.XT_IN, P.WL1-P.IN_DROP, P.HB+0), WHITE, "PVC")
add("FG-204", "Trash outlet tee and transfer", tee(P.XT_OUT, P.WL1-P.OUT_DROP, P.HB)+tube([(P.XT_OUT, 0, ZT), (P.X2-P.RR+5*IN, 0, ZT-7), (P.X2-P.RR+5*IN, 0, P.WL-9*IN)], P.OD4, W4), WHITE, "PVC")
xf = P.X2+P.XFILT
add("FG-207", "Outlet tee with effluent filter", tee(xf, P.WL-18*IN, P.CTOP-1*IN)+tube([(xf, 0, ZO), (P.X2+P.RR+150, 0, ZO)], P.OD4, W4), BLUE, "PVC")
xm = (P.X2+P.X3)/2; G = P.GRADE
add("B-07", "Tablet chlorinator", fillet(bx(xm-203, xm+203, -114, 114, ZO-115, ZO+105).edges(), 14)+cz(xm-70, 0, ZO+105, G+3*IN, 90)+cz(xm+70, 0, ZO+105, G+3*IN, 90), BLACK, "bought", made=False, kg=8)
z3 = Z3-P.DROP3
add("PL-01", "4 in line, unit to pump tank", tube([(P.X2+P.RR+152, 0, ZO), (xm-204, 0, ZO-6)], P.OD4, W4)+tube([(xm+204, 0, z3+6), (P.X3-P.RR+8*IN, 0, z3)], P.OD4, W4), WHITE, "PVC")
# air drops
for i, (dx, dy) in enumerate(P.DISC):
    X, Y = P.X2+dx*IN, dy*IN
    add("FG-208", "Air drop, 1 in", tube([(X, Y, P.DISC_Z-20), (X, Y, P.AIR_Z-P.OD1/2-1)], P.OD1, 3.4), WHITE, "PVC")
    add("B-02", "Membrane disc 9 in", cz(X, Y, P.DISC_Z-32, P.DISC_Z-20.5, P.DISC_D), BLACK, "EPDM", made=False, kg=.9)
q = [(P.X2+a*IN, b*IN, P.AIR_Z) for a, b in ((19, -26), (-4, -27), (-28, -11), (-28, 11), (-4, 27), (19, 26))]
man = tube(q, P.OD1, 3.4)+tube([(P.X2-4*IN, -P.RR-250, P.AIR_Z), (P.X2-4*IN, -27*IN, P.AIR_Z)], P.OD1, 3.4)
add("FG-209", "Air manifold, 1 in", man, WHITE, "PVC")
xc = P.X2+P.CX; yr = P.REC_Y
add("FG-210", "Airlift and recycle line, 2 in", tube([(xc, 0, P.CZ0+45), (xc, 0, P.REC_Z), (xc, yr, P.REC_Z), (P.XT_IN+5*IN, yr, P.REC_Z-28), (P.XT_IN+5*IN, yr, P.WL1-4*IN)], P.OD2, 3.9), BLUE, "PVC")
add("FG-211", "Airlift air line, 1/2 in", tube([(P.X2+19*IN+1, -26*IN+17, P.AIR_Z), (xc+3*IN, -5*IN, P.AIR_Z), (xc+3*IN, 0, P.AIR_Z), (xc+3*IN, 0, P.CZ0+8*IN), (xc+31, 0, P.CZ0+8*IN)], 21.3, 2.8), WHITE, "PVC")
# risers
top = P.HB+P.RISE+P.NECK_H
def riser(x, d, z=0):
    t = G+P.RISER_UP-z if z else G+P.RISER_UP
    o = d+2*td+2
    return cz(x, 0, top-60, t, o+44)-cz(x, 0, top-61, t+1, o)+cz(x, 0, t, t+42, o+70)
for x, n in ((P.X1, "MH-1"), (P.X2+P.MH_A, "MH-2"), (P.X2+P.MH_C, "MH-3")): add("B-04", "Riser and lid "+n, riser(x, P.NECK), SLATE, "HDPE", made=False, kg=17, cut=True)
add("B-04", "Riser and lid MH-4", riser(P.X3, P.NECK, -P.DROP3), SLATE, "HDPE", 0, -P.DROP3, False, 17, True)
for x, z in ((P.X1+P.XT_IN, 0), (P.X3+P.XT_IN, -P.DROP3)): add("B-05", "Cleanout riser 6 in", Pos(0,0,0)*riser(x, 6*IN, z), SLATE, "HDPE", 0, z, False, 3, True)
# pump
xp = P.X3; zp = -P.DROP3
add("B-08", "Effluent pump 1/2 hp", cz(xp, 0, 20, 680, 95), STEEL, "bought", 0, zp, False, 14)
add("FG-212", "Pump discharge, 1-1/4 in", tube([(xp, 0, 681), (xp, 0, 64*IN), (xp+P.RR+250, 0, 64*IN)], 42.2, 3.6), WHITE, "PVC", 0, zp)
# slabs, clips
zs1 = -fb
for x, z in ((P.X1, 0), (P.X2, 0), (P.X3, -P.DROP3)):
    add("FG-301", "Anchor slab", bx(x-(P.SLAB/2 if x == P.X1 else P.SLAB_X-P.SLAB/2), x+(P.SLAB_X-P.SLAB/2 if x == P.X1 else P.SLAB/2), -P.SLAB/2, P.SLAB/2, zs1-P.SLAB_T, zs1), GREY, "concrete", 0, z)
    for i in range(P.NCLIP):
        an = 2*math.pi*(i+.5)/P.NCLIP; c = bx(P.RB+tw+20, P.RB+tw+P.LIP+75, -50, 50, zs1+P.LIP_T+.5, zs1+P.LIP_T+10)+bx(P.RB+tw+P.LIP+5, P.RB+tw+P.LIP+75, -50, 50, zs1+.5, zs1+P.LIP_T+10)
        add("FG-302", "Hold-down clip", Pos(x, 0, 0)*Rot(0, 0, math.degrees(an))*c, STEEL, "steel", 0, z)
# service pedestal
px, py = P.X2-4*IN, -(P.RR+24*IN)
ped = Pos(px, py, G+100)*(extrude(RectangleRounded(560, 430, 60), 1050)-extrude(RectangleRounded(548, 418, 54), 1050))
for sx in (-1, 1):
    for k in range(7): ped -= bx(px+sx*280-12, px+sx*280+12, py-110, py+110, G+170+k*34, G+182+k*34)
cap = extrude(Pos(px, py, G+1150)*RectangleRounded(620, 490, 75), 28)+extrude(Pos(px, py, G+1178)*RectangleRounded(620, 490, 75), 55, taper=60)
cap = cap-extrude(Pos(px, py, G+1149)*RectangleRounded(606, 476, 68), 20)
ped = ped+Pos(px, py, G+1145)*(extrude(RectangleRounded(556, 426, 58), 26)-extrude(RectangleRounded(500, 370, 40), 26))
add("FG-401", "Service pedestal: air pump below, panel above", ped, TEAL, "FRP"); add("FG-403", "Pedestal rain cap", cap-Pos(px, py, G+1145)*extrude(RectangleRounded(562, 432, 60), 27), SLATE, "FRP"); add("FG-402", "Pedestal pad", bx(px-350, px+350, py-300, py+300, G-50, G+100), GREY, "concrete")
add("B-01", "Air pump HP-200", bx(px-190, px+190, py-110, py+110, G+110, G+350), STEEL, "bought", made=False, kg=9); add("E-CP1", "Control panel NEMA 4X", fillet(bx(px-152, px+152, py-216-118, py-216, G+650, G+1005).edges().filter_by(Axis.Y), 14)+fillet(bx(px-160, px+160, py-216-150, py-216-119, G+642, G+1013).edges(), 9)+cyy(py-216-158, py-216-149, px+130, G+830, 26), WHITE, "bought", made=False, kg=8); add("PL1", "Alarm beacon", Pos(px, py, G+1245)*(Cylinder(42, 22)+Pos(0, 0, 30)*Cylinder(33, 40)+Pos(0, 0, 50)*Sphere(33)), (.85,.06,.05), "bought", made=False, kg=.4)
if __name__ == "__main__":
    import trimesh
    seen = set(); kids = []
    for p in parts:
        sh = p["shape"]; assert sh.is_valid, p["name"]; sh.label = f"{p['no']} {p['name']}"; sh.color = Color(*p["color"]); kids.append(sh)
        if p["made"] and p["no"] not in seen: seen.add(p["no"]); export_step(sh, str(OUT/f"{p['no']}.step"))
    export_step(Compound(label="NAT-500 rev B", children=kids), str(OUT/"NAT-500B-assembly.step"))
    def glb(fn, sec):
        sc, meta = trimesh.Scene(), []; hb = Pos(3000, -5000, 1000)*Box(20000, 10000, 12000)
        for i, p in enumerate(parts):
            sh = p["shape"]
            bb = sh.bounding_box()
            if sec and bb.max.Y < 5: continue
            if sec and p["no"] not in ("FG-111", "FG-112") and (p["cut"] or p["no"] in ("FG-301", "FG-209")): sh = split(sh, Plane.XZ, keep=Keep.BOTTOM)
            if sec and p["no"] in ("FG-401", "FG-402", "B-01", "E-CP1", "PL1"): continue
            if not sh or not list(sh.solids()): continue
            v, f = sh.tessellate(1.0, .1); m = trimesh.Trimesh([[a.X, a.Z, -a.Y] for a in v], f, process=False)
            m.apply_scale(.001)
            if sec and p["no"] in ("FG-111", "FG-112"): m = m.slice_plane([0, 0, 0], [0, 0, -1])
            m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(name=p["no"], baseColorFactor=[*p["color"], 1.0], metallicFactor=.7 if p["mat"] in ("304 SS", "steel") else 0.0, roughnessFactor=.35 if p["mat"] == "FRP" else .55))
            nm = f"{i:02d}_{p['no']}"; sc.add_geometry(m, node_name=nm, geom_name=nm); meta.append(dict(node=nm, no=p["no"], name=p["name"], mat=p["mat"], kg=round(p["kg"], 2), made=p["made"], vol=round(p["shape"].volume), n=1))
        sc.export(str(OUT/fn)); return meta
    meta = glb("NAT-500B.glb", False); glb("NAT-500B-section.glb", True); (OUT/"parts.json").write_text(json.dumps(meta, indent=1))
    bad = []
    for i in range(len(parts)):
        bi = parts[i]["shape"].bounding_box()
        for j in range(i+1, len(parts)):
            bj = parts[j]["shape"].bounding_box()
            if any(getattr(bi.min, k) > getattr(bj.max, k)-.5 or getattr(bj.min, k) > getattr(bi.max, k)-.5 for k in "XYZ"): continue
            x = parts[i]["shape"] & parts[j]["shape"]; v = 0 if x is None else sum(s.volume for s in x.solids()) if hasattr(x, "solids") else 0
            if v > 300: bad.append((parts[i]["name"], parts[j]["name"], round(v)))
    done = set()
    for m in meta:
        if m["no"] not in done: done.add(m["no"]); print(m["no"], m["name"], m["kg"])
    print("FRP check, body by CAD volume with solid floor:", round(BODY.volume/1e9*1500), "calc", round(R["body"]))
    print("INTERFERENCE:", *bad, sep="\n ")
