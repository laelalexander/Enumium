"""Rev B drawing helpers: sheet factory and the tank shell section, all from design/params.py."""
import math, pathlib, sys, json
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"design"), str(ROOT.parent/"tools")]
import mechsheet as ms
import params as P
from params import IN, OD4, OD2, OD1
def mmi(v, d=None, tol=None):
    if d is None: d = 0 if abs(v-round(v)) < .05 else 1
    i = v/IN; t = f"{i:.1f}" if abs(i*10-round(i*10)) < .02 else f"{i:.2f}"
    return f"{v:.{d}f} [{t[1:] if t.startswith('0.') else t}]"+(f" {tol}" if tol else "")
ms.mmi = mmi
OUT = ROOT/"drawings/out"; OUT.mkdir(parents=True, exist_ok=True); DXF = ROOT/"dxf"; DXF.mkdir(exist_ok=True)
R = json.loads((ROOT/"calc/results.json").read_text()); tw, td, tc, ts = R["tw"], R["td"], R["tc"], R["ts"]; FB = P.FL_CORE+2*ts
INDEX = []
FTOL = "FABRICATION: LINEAR ±1.5 [±.06] · HOLES ±0.5 [±.02] · ANGLES ±1°"
LTOL = "LAMINATE: DIAMETERS ±6 [±.25] · HEIGHTS ±6 [±.25] · THICKNESS -0/+3 [+.12] · NOZZLE HEIGHTS ±3 [±.12] · BOLT CIRCLE ±1.5 [±.06]"
FRP = "ISOPHTHALIC POLYESTER, C-VEIL + CSM INNER BARRIER, CSM / WOVEN ROVING STRUCTURE, GLASS 30-35 % BY WEIGHT"
def sheet(no, title, proj="NAT-500 rev B aerobic treatment system, fiberglass", tol=FTOL, **k):
    d = dict(title=title, number=no, project=proj, date=P.DATE, rev=P.REV, tol=tol, status="PROTOTYPE, FOR REVIEW", scale="AS SHOWN"); d.update(k)
    S = ms.Sheet(**d); S.no, S.ttl = no, title; return S
def done(S): INDEX.append((S.no, S.ttl)); S.save(OUT/f"{S.no}.svg")
def lab(S, x, y, t, sub=""):
    S.text(x, y, t, 22, bold=True)
    if sub: S.text(x, y+22, sub, 15)
def lb(kg): return f"{kg:.0f} kg [{kg*2.2046:.0f} lb]"
inv = lambda z: z+OD4/2-6
ZI, ZT, ZO, Z3 = inv(P.INV_IN), inv(P.WL1), inv(P.WL), inv(P.WL3)
ZC = P.HB+P.RISE; ZN = ZC+P.NECK_H; ov = P.FLG*.55; BC = P.RR+tw+ov; HAT = "#cfe3e6"
def ring(v, x, z, pts, k="vis", fill=HAT):
    """a cut profile (r, z) shown both sides of the centreline."""
    for s in (1, -1): v.poly([(x+s*a, z+b) for a, b in pts], k, True, fill)
def shell(v, x=0, z=0, half=False):
    """body cut on the centreline, with ribs, lip and floor sandwich."""
    H = lambda q: P.R_AT(q)+tw
    side = (1,) if half else (1, -1)
    for s in side:
        q = lambda pts, f=HAT: v.poly([(x+s*a, z+b) for a, b in pts], "vis", True, f)
        q([(P.RB, 0), (P.RR, P.HB), (P.RR+tw+P.FLG, P.HB), (P.RR+tw+P.FLG, P.HB-P.FLG_T), (H(P.HB-P.FLG_T), P.HB-P.FLG_T), (H(0), -FB+P.LIP_T), (P.RB+tw+P.LIP, -FB+P.LIP_T), (P.RB+tw+P.LIP, -FB), (P.RB, -FB)])
        for c in P.RIBS:
            w, k, h = P.RIB_W/2, P.RIB_CW/2, P.RIB_H+P.RIB_T; q([(H(c-w), c-w), (H(c)+h, c-k), (H(c)+h, c+k), (H(c+w), c+w)])
            q([(H(c-w+9), c-w+9), (H(c)+h-P.RIB_T, c-k+3), (H(c)+h-P.RIB_T, c+k-3), (H(c+w-9), c+w-9)], "#fbf3d9")
    x0 = x if half else x-P.RB
    v.rect(x0, z-FB, x+P.RB-x0, ts, "vis", HAT); v.rect(x0, z-FB+ts, x+P.RB-x0, P.FL_CORE, "vis", "#fbf3d9"); v.rect(x0, z-ts, x+P.RB-x0, ts, "vis", HAT)
def dome(v, x=0, z=0, necks=(0,), co=()):
    """dome cut on the centreline; necks and cleanout as open cylinders."""
    n = 60; rs = [-P.RR+2*P.RR*i/n for i in range(n+1)]; gaps = [(a-P.NECK/2, a+P.NECK/2) for a in necks]+[(a-76, a+76) for a in co]
    f = lambda r, t: P.HB+math.sqrt((P.RS+t)**2-r*r)-(P.RS-P.RISE)
    ed = sorted([-P.RR]+[e for g in gaps for e in g]+[P.RR])
    for a, b in zip(ed[::2], ed[1::2]):
        m = [a]+[r for r in rs if a < r < b]+[b]; v.poly([(x+r, z+f(r, 0)) for r in m]+[(x+r, z+f(r, td)) for r in m[::-1]], "vis", True, HAT)
    for s in (1, -1): v.poly([(x+s*P.RR, z+P.HB), (x+s*(P.RR+tw+P.FLG), z+P.HB), (x+s*(P.RR+tw+P.FLG), z+P.HB+P.FLG_T), (x+s*P.RR*.985, z+P.HB+P.FLG_T)], "vis", True, HAT)
    for a, b in gaps:
        for e, s in ((a, -1), (b, 1)): zz = f(abs(e), 0); v.rect(x+(e-td if s < 0 else e), z+zz, td, ZN-zz, "vis", HAT)
def cone(v, x=0, z=0):
    """cone cut on the centreline, x = tank centre."""
    c = x+P.CX; e = tc/math.sin(math.radians(P.CANG)); t = P.FLG_T*.8; lim = P.R_AT(P.CTOP)-6-P.CX
    for s in (1, -1):
        w = P.CR+3.2*IN if s < 0 else lim; v.poly([(c+s*a, z+b) for a, b in [(P.CB, P.CZ0), (P.CR, P.CSK), (P.CR, P.CTOP), (w, P.CTOP), (w, P.CTOP-t), (P.CR+tc, P.CTOP-t), (P.CR+tc, P.CSK-3), (P.CB+e*.6, P.CZ0-tc)]], "vis", True, HAT)
    v.rect(c-P.CB-4, z+P.CZ0-tc, 2*P.CB+8, tc, "vis", HAT)
def hp(v, x0, x1, z, od, k="vis"): v.rect(min(x0, x1), z-od/2, abs(x1-x0), od, k, "#fff")
def vp(v, x, z0, z1, od, k="vis"): v.rect(x-od/2, z0, od, z1-z0, k, "#fff"); v.centre(x, z0-30, x, z1+30)
def water(v, x0, x1, z, t=""):
    v.line(x0, z, x1, z, "thin"); m = x0+(x1-x0)*.5
    v.poly([(m-28, z+40), (m+28, z+40), (m, z)], "thin"); v.line(m-18, z-14, m+18, z-14, "thin")
    if t: v.text(m+44, z+14, t, 15, "start")
def polar(r, a): return r*math.cos(math.radians(a)), r*math.sin(math.radians(a))
