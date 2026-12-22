"""Parametric solid model of the NAT-500 and PT-1300: STEP per made part, assembly STEP, coloured GLB, true masses.

  python cad/build.py
"""
import json, math, pathlib, sys
from build123d import *
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "design"))
import params as P
from params import IN
OUT = ROOT / "cad/out"; OUT.mkdir(parents=True, exist_ok=True)

def bx(x0, x1, y0, y1, z0, z1): return Pos((x0+x1)/2, (y0+y1)/2, (z0+z1)/2) * Box(x1-x0, y1-y0, z1-z0)
def cz(x, y, z0, z1, d): return Pos(x, y, (z0+z1)/2) * Cylinder(d/2, z1-z0)
def cx(x0, x1, y, z, d): return Pos((x0+x1)/2, y, z) * Rot(0, 90, 0) * Cylinder(d/2, x1-x0)
def cy(y0, y1, x, z, d): return Pos(x, (y0+y1)/2, z) * Rot(90, 0, 0) * Cylinder(d/2, y1-y0)
def core(x0, x1, w):
    """tapered inside void: full size at the floor side is SMALLER; it opens by DRAFT per face at the rim."""
    return extrude(Pos((x0+x1)/2, 0, 0) * Rectangle(x1-x0, w), P.H + 1, taper=-math.degrees(math.atan(P.DRAFT/P.H)))
def tube(pts, od, wall):
    """round pipe along a polyline with ball elbows, hollow right through."""
    def solid(r, ext):
        o = None
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            v = (Vector(*b) - Vector(*a)); u = v.normalized()
            a0 = Vector(*a) - u * (ext if i == 0 else 0); l = v.length + (ext if i == 0 else 0) + (ext if i == len(pts) - 2 else 0)
            c = extrude(Plane(origin=a0, z_dir=u) * Circle(r), l)
            o = c if o is None else o + c
        for q in pts[1:-1]:
            o = o + Pos(*q) * Sphere(r)
        return o
    return solid(od/2, 0) - solid(od/2 - wall, 1)

parts = []
def add(no, name, shape, color, mat, x=0.0, z=0.0, made=True, rho=None):
    shape = Pos(x, 0, z) * shape if (x or z) else shape
    if rho is None: rho = {"concrete": 2400, "PVC": 1400, "PP": 910, "304 SS": 7930, "HDPE": 955, "EPDM": 1150, "grout": 2000}.get(mat, 1000)
    kg = shape.volume / 1e9 * rho
    parts.append(dict(no=no, name=name, shape=shape, color=color, mat=mat, kg=kg, made=made))

GREY, DGREY, WHITE, BLUE, GREEN, STEEL, BLACK = (.72,.71,.68), (.6,.6,.58), (.93,.93,.9), (.15,.35,.65), (.13,.4,.24), (.75,.77,.8), (.12,.12,.13)
PIPE4, W4 = 114.3, 6.0

# ------------------------------------------------ NAT-101 body
T, TF = P.T, P.TF
body = bx(-T, P.LI+T, -P.WO/2, P.WO/2, -TF, P.H) + bx(-T-P.LIP, P.LI+T+P.LIP, -P.WO/2-P.LIP, P.WO/2+P.LIP, -TF, 0)
for x0, l in ((P.X1, P.L1), (P.X2, P.L2), (P.X3, P.L3)):
    body -= core(x0, x0+l, P.W)
BOOT = 152.4                                                      # cast-in boot opening for 4 in pipe
body -= cx(-T-5, 5, 0, P.INV_IN + PIPE4/2 - W4, BOOT)
body -= cx(P.LI-10, P.LI+T+5, 0, P.WL + PIPE4/2 - W4, BOOT)
body -= cx(P.X2-T-10, P.X2+10, 0, P.WL1 + PIPE4/2 - W4, BOOT)       # trash transfer
body -= cx(P.X3-T-10, P.X3+10, 0, P.PORT_Z, P.PORT_D)              # clarifier port
YS = 18*IN
XH, XD = P.X3+60, P.X1+6*IN                                        # recycle header at the clarifier wall, discharge by the inlet tee
REC_Z = lambda x: P.AL_DIS_Z - 22*(XH-x)/(XH-XD)                    # header falls 22 mm to the inlet end
for xp in (P.X2-T, P.X3-T):
    body -= cx(xp-10, xp+T+10, YS, REC_Z(xp+T/2), 88.9)                # recycle sleeve
    body -= cx(xp-10, xp+T+10, -YS, P.AL_DIS_Z, 101.6)              # vent
body -= Pos(P.X2+P.L2/2, -P.WO/2+T/2, 66.5*IN) * Rot(90, 0, 0) * Rot(0, 0, 37) * Cylinder(25.4, T+60)   # air line entry
add("NAT-101", "Tank body, precast", body, GREY, "concrete")
# ------------------------------------------------ NAT-103 slab
slab = bx(-T, P.LI+T, -P.WO/2, P.WO/2, P.H, P.H+P.TS)
for x, y, d, _ in P.OPEN: slab -= cz(x, y, P.H-1, P.H+P.TS+1, d)
add("NAT-103", "Top slab, precast", slab, GREY, "concrete")
# ------------------------------------------------ hoppers
def hopper(yc):
    o = lambda s, z: Pos(P.X3+P.L3/2, yc, z) * Rectangle(s, s)
    h = (P.HOP_TOP-P.HOP_BOT)/2*math.tan(math.radians(P.HOP_ANG)); z0 = P.HOP_Z0
    t = P.HOP_T/math.sin(math.radians(P.HOP_ANG))
    outer = loft([o(P.HOP_BOT, z0), o(P.HOP_TOP, z0+h)])
    inner = loft([o(P.HOP_BOT-2*t, z0), o(P.HOP_TOP-2*t, z0+h)])
    return outer - inner + Pos(P.X3+P.L3/2, yc, z0+P.HOP_T/2) * Box(P.HOP_BOT-2*t, P.HOP_BOT-2*t, P.HOP_T), h, outer
XC = P.X3 + P.L3/2
hb = {}
for s, yc in (("A", 15*IN), ("B", -15*IN)):
    hp, HH, out = hopper(yc); hb[s] = out
    add("NAT-201", f"Clarifier hopper {s}", hp, WHITE, "PP")
fill = bx(P.X3+1, P.X3+P.L3-1, -P.W/2+1, P.W/2-1, 1, P.HOP_Z0+HH) - hb["A"] - hb["B"]
add("NAT-202", "Hopper backing fill, flowable grout", fill, DGREY, "grout", made=False)
# ------------------------------------------------ pipes
zi = P.INV_IN + PIPE4/2 - W4
add("NAT-203", "Inlet tee and drop leg", tube([(-T-150,0,zi),(6*IN,0,zi)],PIPE4,W4)+tube([(6*IN,0,P.H-2*IN),(6*IN,0,P.WL1-P.IN_DROP)],PIPE4,W4), WHITE, "PVC")
zt = P.WL1 + PIPE4/2 - W4; xt = P.X2-T-5*IN
add("NAT-204", "Trash outlet tee and transfer", tube([(xt,0,P.H-2*IN),(xt,0,P.WL1-P.OUT_DROP)],PIPE4,W4)+tube([(xt,0,zt),(P.X2+5*IN,0,zt),(P.X2+5*IN,0,P.WL-9*IN)],PIPE4,W4), WHITE, "PVC")
s = P.SCREEN; xs = P.X3-T
screen = bx(xs-P.SCREEN_D, xs, -s/2, s/2, P.PORT_Z-s/2, P.PORT_Z+s/2) - bx(xs-P.SCREEN_D+1.5, xs+1, -s/2+1.5, s/2-1.5, P.PORT_Z-s/2+1.5, P.PORT_Z+s/2-1.5)
screen += bx(xs-3, xs, -s/2-25, s/2+25, P.PORT_Z-s/2-25, P.PORT_Z+s/2+25) - bx(xs-4, xs+1, -s/2, s/2, P.PORT_Z-s/2, P.PORT_Z+s/2)
add("NAT-205", "Media screen basket", screen, STEEL, "304 SS")
d0, d1 = P.X3, P.X3+4*IN
defl = bx(d0, d1, -9*IN, 9*IN, 28*IN, 43*IN) - bx(d0-1, d1-9.5, -9*IN+9.5, 9*IN-9.5, 27*IN, 43*IN-9.5)
add("NAT-206", "Clarifier inlet downcomer", defl, WHITE, "PP")
xf = P.X3+P.L3-4.5*IN
add("NAT-207", "Outlet tee with effluent filter", tube([(xf,0,P.WL+5*IN),(xf,0,P.WL-18*IN)],PIPE4,W4)+tube([(xf,0,P.WL+PIPE4/2-W4),(P.LI+T+150,0,P.WL+PIPE4/2-W4)],PIPE4,W4), BLUE, "PVC")
# air racks
for n, dx in (("1", -9*IN), ("2", 9*IN)):
    xr = P.X2+P.L2/2+dx; zr = P.DISC_Z-60
    rk = tube([(xr,-16*IN,zr),(xr,16*IN,zr)],33.4,3.4)+tube([(xr,0,zr),(xr,0,66.5*IN),(xr,-18*IN,66.5*IN)],33.4,3.4)
    add("NAT-208", f"Air rack {n}", rk, WHITE, "PVC")
    for yy in (-12*IN, 12*IN):
        add("B-02", "Membrane disc diffuser 9 in", cz(xr,yy,zr+16,zr+30,50)+cz(xr,yy,zr+30,P.DISC_Z,P.DISC_D), BLACK, "EPDM", made=False)
add("NAT-209", "Air manifold", tube([(P.X2+P.L2/2,-P.WO/2-300,66.5*IN),(P.X2+P.L2/2,-20*IN,66.5*IN)],33.4,3.4)+tube([(P.X2+P.L2/2-9*IN,-20*IN,66.5*IN),(P.X2+P.L2/2+9*IN,-20*IN,66.5*IN)],33.4,3.4), WHITE, "PVC")
# airlifts
al = None
for yc in (15*IN, -15*IN):
    t_ = tube([(XC,yc,P.HOP_Z0+45),(XC,yc,P.AL_DIS_Z)],P.AL_PIPE,3.9)
    al = t_ if al is None else al+t_
for yc in (15*IN, -15*IN): al += tube([(XC,yc,P.AL_DIS_Z),(XH,yc,P.AL_DIS_Z)],P.AL_PIPE,3.9)
al += tube([(XH,-15*IN,P.AL_DIS_Z),(XH,YS,P.AL_DIS_Z),(XD,YS,P.AL_DIS_Z-22),(XD,YS,P.WL1-4*IN)],P.AL_PIPE,3.9)
add("NAT-210", "Airlift and recycle header", al, GREEN, "PVC")
ax = P.X2+P.L2/2+12*IN; az = 67*IN
al2 = tube([(ax,-18*IN,az),(XC,-18*IN,az),(XC,-18*IN,P.AL_INJ_Z),(XC,-16.3*IN,P.AL_INJ_Z)],21.3,2.8)
al2 += tube([(P.X3+140,-18*IN,az),(P.X3+140,12*IN,az),(XC,12*IN,az),(XC,12*IN,P.AL_INJ_Z),(XC,13.7*IN,P.AL_INJ_Z)],21.3,2.8)
add("NAT-211","Airlift air lines, 1/2 in",al2,WHITE,"PVC")
# risers
G = P.H+P.TS+P.COVER_MAX/2                                    # shown at 12 in cover
def riser(x, y, d, base):
    top = G + 3*IN
    if d > 300: return cz(x,y,base,top,d+50)-cz(x,y,base-1,top+1,d)+cz(x,y,top,top+45,d+76)
    return cz(x,y,base,top,168)-cz(x,y,base-1,top+1,154)+cz(x,y,top,top+30,185)
for x,y,d,n in P.OPEN: add("B-04" if d>300 else "B-05", "Riser + lid "+n.split()[0], riser(x,y,d,P.H+P.TS), GREEN, "HDPE", made=False)
# ------------------------------------------------ PT-1300
XP = P.LI+T+60*IN; ZP = -P.PT_DROP; Tp = P.PT_T
pb = bx(-Tp,P.LP+Tp,-P.WO/2,P.WO/2,-TF,P.H)+bx(-Tp-P.LIP,P.LP+Tp+P.LIP,-P.WO/2-P.LIP,P.WO/2+P.LIP,-TF,0)-core(0,P.LP,P.PT_W)
pb -= cx(-Tp-5,10,0,P.PT_WL+PIPE4/2-W4,BOOT)
pb -= cy(P.PT_W/2-10,P.WO/2+5,P.LP-20*IN,62*IN,76.2)
add("PT-101","Pump tank body",pb,GREY,"concrete",XP,ZP)
ps = bx(-Tp,P.LP+Tp,-P.WO/2,P.WO/2,P.H,P.H+P.TS)
for x,y,d,_ in P.PT_OPEN: ps -= cz(x,y,P.H-1,P.H+P.TS+1,d)
add("PT-103","Pump tank slab",ps,GREY,"concrete",XP,ZP)
for x,y,d,n in P.PT_OPEN: add("B-04" if d>300 else "B-05","Riser + lid "+n.split()[0],riser(x,y,d,P.H+P.TS),GREEN,"HDPE",XP,ZP,False)
xq = P.LP-20*IN
add("B-08","Effluent pump, 1/2 hp bottom suction",cz(xq,0,20,680,95),STEEL,"bought",XP,ZP,False)
add("PT-201","Pump discharge",tube([(xq,0,680),(xq,0,62*IN),(xq,P.WO/2+300,62*IN)],42.2,3.6),WHITE,"PVC",XP,ZP)
# chlorinator between tanks
xm = P.LI+T+30*IN; zo = P.WL+PIPE4/2-W4
add("B-07","Tablet chlorinator",bx(xm-203,xm+203,-114,114,zo-110,zo+110)+cz(xm-70,0,zo+110,G+3*IN,90)+cz(xm+70,0,zo+110,G+3*IN,90),BLACK,"bought",made=False)
add("PL-01","4 in line, unit to pump tank",tube([(P.LI+T+150,0,zo),(xm-203,0,zo-8)],PIPE4,W4)+tube([(xm+203,0,zo-40),(XP-Tp-0+200,0,P.PT_WL+ZP+PIPE4/2-W4)],PIPE4,W4),WHITE,"PVC",made=True)
# air pump housing + panel on grade beside aeration
xh = P.X2+P.L2/2; yh = -P.WO/2-24*IN
add("NAT-301","Air pump pad",bx(xh-300,xh+300,yh-250,yh+250,G-60,G+40),GREY,"concrete")
add("B-01","Air pump HP-150 in vented housing",bx(xh-200,xh+200,yh-170,yh+170,G+40,G+340),GREEN,"HDPE",made=False)
add("E-CP1","Control panel NEMA 4X on post",bx(xh+450,xh+550,yh-50,yh+50,G-500,G+1100)+bx(xh+350,xh+650,yh+50,yh+200,G+700,G+1100),STEEL,"bought",made=False)
if __name__ == "__main__":
    asm = []
    seen = set()
    for i, p in enumerate(parts):
        sh = p["shape"]; sh.label = f"{p['no']} {p['name']}"; sh.color = Color(*p["color"]); asm.append(sh)
        if p["made"] and p["no"] not in seen:
            seen.add(p["no"]); export_step(sh, str(OUT / f"{p['no']}.step"))
        assert sh.is_valid, p["name"]
    c = Compound(label="NAT-500 + PT-1300", children=asm)
    export_step(c, str(OUT / "NAT-500-assembly.step"))
    import trimesh
    def glb(fn, section):
        """section=True cuts concrete, fill, risers, slab and housings on the centreline (y < 0 removed)."""
        sc, meta = trimesh.Scene(), []
        half = Pos(3000, -5000, 1000) * Box(20000, 10000, 10000)
        for i, p in enumerate(parts):
            sh = p["shape"]
            if section and p["no"] in ("NAT-101", "NAT-103", "PT-101", "PT-103", "NAT-202", "B-04", "B-05", "NAT-201", "NAT-206"): sh = sh - half
            if section and p["no"] in ("NAT-301", "B-01", "E-CP1"): continue
            if not sh or not list(sh.solids()): continue
            v, f = sh.tessellate(1.0, .12)
            m = trimesh.Trimesh([[a.X, a.Z, -a.Y] for a in v], f, process=False); m.apply_scale(.001)
            m.unmerge_vertices()
            m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(name=p["no"], baseColorFactor=[*p["color"], 1.0], metallicFactor=.6 if p["mat"] == "304 SS" else 0.0, roughnessFactor=.65))
            nm = f"{i:02d}_{p['no']}"; sc.add_geometry(m, node_name=nm, geom_name=nm)
            meta.append(dict(node=nm, no=p["no"], name=p["name"], mat=p["mat"], kg=round(p["kg"], 2), cz=round(p["shape"].center(CenterOf.MASS).Z, 1), made=p["made"]))
        sc.export(str(OUT / fn)); return meta
    meta = glb("NAT-500.glb", False); glb("NAT-500-section.glb", True)
    (OUT / "parts.json").write_text(json.dumps(meta, indent=1))
    bad = []
    JOINTS = {('NAT-207','PL-01'),('B-07','PL-01'),('NAT-208','B-02'),('NAT-208','NAT-209'),('NAT-210','NAT-211')}     # glued sockets and threads
    # interference: any two solids (not concrete joints) sharing volume
    bad = []
    for i in range(len(parts)):
        bi = parts[i]["shape"].bounding_box()
        for j in range(i+1, len(parts)):
            bj = parts[j]["shape"].bounding_box()
            if any(getattr(bi.min,k) > getattr(bj.max,k)-.5 or getattr(bj.min,k) > getattr(bi.max,k)-.5 for k in "XYZ"): continue
            x = parts[i]["shape"] & parts[j]["shape"]
            vol = 0 if x is None else sum(s.volume for s in x.solids()) if hasattr(x,"solids") else 0
            if vol > 200 and (parts[i]['no'],parts[j]['no']) not in JOINTS: bad.append((parts[i]["no"], parts[j]["no"], parts[i]["name"], parts[j]["name"], round(vol)))
    for m in meta: print(m["no"], m["name"], m["kg"])
    print("INTERFERENCE:", *bad, sep="\n ")
