"""Shared drawing helpers: sheet factory, tank sections and small component symbols, all from design/params.py."""
import math, pathlib, sys, json
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "design")]
import mechsheet as ms
import params as P
from params import IN
def mmi(v, d=None, tol=None):
    """dual units with inches to 2 decimals (1 when that is exact): tank and sheet work, not machining."""
    if d is None: d = 0 if abs(v - round(v)) < .05 else 1
    i = v / IN; t = f"{i:.1f}" if abs(i*10 - round(i*10)) < .02 else f"{i:.2f}"
    return f"{v:.{d}f} [{t[1:] if t.startswith('0.') else t}]" + (f" {tol}" if tol else "")
ms.mmi = mmi
def amark(v, x, y, t, right=True):
    """section letter with a viewing arrow."""
    a = v.p(x, y); v.S.add(f'<path d="M{a[0]},{a[1]} v-34" stroke="#111" stroke-width="3"/><path d="M{a[0]},{a[1]-46} l-8,16 h16 z"/><path d="M{a[0]-16},{a[1]} h32" stroke="#111" stroke-width="4"/>'); v.S.text(a[0], a[1]+28, t, 24, "middle", True)
OUT = ROOT / "drawings/out"; OUT.mkdir(parents=True, exist_ok=True)
DXF = ROOT / "dxf"; DXF.mkdir(exist_ok=True)
R = json.loads((ROOT / "calc/results.json").read_text())
OD4, OD2, OD1 = 114.3, 60.3, 33.4
INDEX = []
CONC = "CONCRETE 5,000 PSI AT 28 DAYS, MAX W/C 0.45, 5-7 % AIR, FIBER OPTIONAL · REBAR ASTM A615 GR 60 · RULE MINIMUM 4,000 PSI (OAC 252:641-7-2)"
CTOL = "CONCRETE: LENGTHS ±6 [±.25] · WALL THICKNESS +6/-3 [+.25/-.12] · OPENINGS ±6 [±.25] · INVERTS ±3 [±.12]"
FTOL = "FABRICATION: LINEAR ±1.5 [±.06] · HOLES ±0.5 [±.02] · ANGLES ±1°"

def sheet(no, title, proj="NAT-500 aerobic treatment unit, 500 gpd", tol=FTOL, **k):
    d = dict(title=title, number=no, project=proj, date=P.DATE, rev=P.REV, tol=tol, status="PROTOTYPE, FOR REVIEW", scale="AS SHOWN"); d.update(k)
    S = ms.Sheet(**d); S.no, S.ttl = no, title
    return S
def done(S):
    INDEX.append((S.no, S.ttl)); S.save(OUT / f"{S.no}.svg")
def lab(S, x, y, t, sub=""):
    S.text(x, y, t, 22, bold=True)
    if sub: S.text(x, y + 22, sub, 15)

PAT = "hC"
def cut(v, pts): v.hatch(pts, PAT)
def box(x0, x1, z0, z1): return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]

def tank_sec(v, comps, tw, opens, z=0.0, x=0.0, walls_only=False):
    """long section on the centreline: comps = [(x0, len)...]; tw = outer wall; draft shown true."""
    li = comps[-1][0] + comps[-1][1]; d = P.DRAFT
    X = lambda q: q + x; Z = lambda q: q + z
    cut(v, [(X(-tw-P.LIP), Z(-P.TF)), (X(li+tw+P.LIP), Z(-P.TF)), (X(li+tw+P.LIP), Z(0)), (X(-tw-P.LIP), Z(0))])
    cut(v, [(X(-tw), Z(0)), (X(0), Z(0)), (X(-d), Z(P.H)), (X(-tw), Z(P.H))])
    cut(v, [(X(li), Z(0)), (X(li+tw), Z(0)), (X(li+tw), Z(P.H)), (X(li+d), Z(P.H))])
    for (a, l), (b, _) in zip(comps, comps[1:]):
        cut(v, [(X(a+l), Z(0)), (X(b), Z(0)), (X(b-d), Z(P.H)), (X(a+l+d), Z(P.H))])
    if walls_only: return
    c0 = -tw
    for ox, _, dia, _ in sorted(opens):
        cut(v, box(X(c0), X(ox-dia/2), Z(P.H), Z(P.H+P.TS))); c0 = ox + dia/2
    cut(v, box(X(c0), X(li+tw), Z(P.H), Z(P.H+P.TS)))
def white(v, x0, x1, z0, z1): v.rect(x0, z0, x1-x0, z1-z0, "vis", "#fff")
def vp(v, x, z0, z1, od, k="vis"):
    v.rect(x-od/2, z0, od, z1-z0, k, "#fff"); v.centre(x, z0-30, x, z1+30)
def hp(v, x0, x1, z, od, k="vis"): v.rect(x0, z-od/2, x1-x0, od, k, "#fff")
def water(v, x0, x1, z, t=""):
    v.line(x0, z, x1, z, "thin"); m = x0 + (x1-x0)*.72
    v.poly([(m-28, z+40), (m+28, z+40), (m, z)], "thin"); v.line(m-18, z-14, m+18, z-14, "thin"); v.line(m-9, z-26, m+9, z-26, "thin")
    if t: v.text(m+40, z+14, t, 15, "start")
NCOMP = [(P.X1, P.L1), (P.X2, P.L2), (P.X3, P.L3)]
PCOMP = [(0.0, P.LP)]
HH = R["hop_h"]
ZI, ZT, ZO = P.INV_IN + OD4/2 - 6, P.WL1 + OD4/2 - 6, P.WL + OD4/2 - 6
XC = P.X3 + P.L3/2; XA = P.X2 + P.L2/2

def risers(v, opens, grade, x=0.0, z=0.0):
    for ox, _, dia, _ in opens:
        b, t = P.H + P.TS + z, grade + 3*IN
        w = 25 if dia > 300 else 7
        for s in (-1, 1): v.rect(ox + x + (dia/2 if s > 0 else -dia/2 - w), b, w, t-b, "vis", "#fff")
        v.rect(ox + x - dia/2 - w - 12, t, dia + 2*w + 24, 40, "vis", "#dcefe2")
        if dia > 300: v.line(ox+x-dia/2, t-90, ox+x+dia/2, t-90, "hid")

def internals(v):
    """NAT-500 internals on the long section."""
    vp(v, 6*IN, P.WL1-P.IN_DROP, P.H-2*IN, OD4); hp(v, -P.T-150, 6*IN, ZI, OD4)
    xt = P.X2-P.T-5*IN; vp(v, xt, P.WL1-P.OUT_DROP, P.H-2*IN, OD4); hp(v, xt, P.X2+5*IN, ZT, OD4); vp(v, P.X2+5*IN, P.WL-9*IN, ZT, OD4)
    v.rect(P.X3-P.T, P.PORT_Z-P.PORT_D/2, P.T, P.PORT_D, "vis", "#fff")
    v.rect(P.X3-P.T-P.SCREEN_D, P.PORT_Z-P.SCREEN/2, P.SCREEN_D, P.SCREEN, "vis", "url(#hB)")
    v.poly([(P.X3, 43*IN), (P.X3+4*IN, 43*IN), (P.X3+4*IN, 28*IN)], "vis", False); v.line(P.X3+4*IN-9.5, 28*IN, P.X3+4*IN-9.5, 43*IN-9.5, "vis")
    for s in (-9*IN, 9*IN):
        xr = XA+s; v.rect(xr-OD1/2, 67, OD1, 66.5*IN-67, "vis", "#fff"); v.rect(xr-P.DISC_D/2, P.DISC_Z-30, P.DISC_D, 30, "vis", "#444")
    # hopper B beyond the section, hidden
    z0 = P.HOP_Z0; a, b = P.HOP_BOT/2, P.HOP_TOP/2
    v.poly([(XC-a, z0), (XC+a, z0), (XC+b, z0+HH), (XC-b, z0+HH)], "hid")
    v.line(P.X3, z0+HH, P.LI, z0+HH, "thin")
    v.rect(XC-OD2/2, z0+45, OD2, P.AL_DIS_Z-z0-45, "hid"); v.centre(XC, 0, XC, P.AL_DIS_Z+60)
    v.line(6*IN, P.AL_DIS_Z-22-OD2/2, P.X3+60, P.AL_DIS_Z-OD2/2, "hid"); v.line(6*IN, P.AL_DIS_Z-22+OD2/2, P.X3+60, P.AL_DIS_Z+OD2/2, "hid")
    xf = P.X3+P.L3-4.5*IN; vp(v, xf, P.WL-18*IN, P.WL+5*IN, OD4); hp(v, xf, P.LI+P.T+150, ZO, OD4)
