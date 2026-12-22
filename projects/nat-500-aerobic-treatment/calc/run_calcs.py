"""Process, air, hydraulic, structural and flotation calculations. Writes calc/results.json and docs/calculations.md."""
import json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "design"))
import params as P
from params import IN, GAL
r, md = {}, []
def sec(t): md.append(f"\n## {t}\n\n| Item | Result | Limit or basis | |\n|---|---|---|---|")
def row(item, val, basis, ok=None): md.append(f"| {item} | {val} | {basis} | {'' if ok is None else ('OK' if ok else '**FAIL**')} |"); checks.append((item, ok)) if ok is not None else None
checks = []
vol = lambda l, d: l * P.W * d / 1e6
g = lambda L: L / GAL
# ---- volumes
V1, V2, V3 = vol(P.L1, P.WL1), vol(P.L2, P.WL), vol(P.L3, P.WL)
hh = (P.HOP_TOP - P.HOP_BOT) / 2 * math.tan(math.radians(P.HOP_ANG))
hop1 = hh / 3 * (P.HOP_TOP**2 + P.HOP_BOT**2 + P.HOP_TOP * P.HOP_BOT) / 1e6
V3net = vol(P.L3, P.WL - P.HOP_Z0 - hh) + 2 * hop1
fillv = vol(P.L3, P.HOP_Z0 + hh) - 2 * hop1
Vp, Vph, Vpd = (P.LP * P.PT_W * d / 1e6 for d in (P.PT_WL, P.PT_HALF, P.PT_OFF))
use = g(Vph - Vpd)
r.update(V1=g(V1), V2=g(V2), V3=g(V3net), Vp=g(Vp), Vph=g(Vph), use=use, hop_h=hh, fill_m3=fillv / 1000)
sec("Volumes")
row("Trash / anoxic compartment", f"{g(V1):.0f} gal ({V1:.0f} L)", "≥ 300 gal and ≥ daily flow, OAC 252:641-10-2(b)(1)(B)", g(V1) >= max(300, P.Q_GPD))
row("Aeration compartment", f"{g(V2):.0f} gal ({V2:.0f} L), {V2/P.Q_L*24:.0f} h at rated flow", "engineered")
row("Clarifier, net of hopper fill", f"{g(V3net):.0f} gal ({V3net:.0f} L)", "engineered")
row("Pump tank to inlet invert", f"{g(Vp):.0f} gal", "≥ 2 x daily flow = 1,000 gal, 10-2(b)(4)(B)", g(Vp) >= 2 * P.Q_GPD)
row("Pump tank between pump-off and half full", f"{use:.0f} gal", "≥ one full day (500 gal), so night-only spraying never trips the half-full alarm", use >= P.Q_GPD)
row("Liquid depth", f"{P.WL1/IN:.0f} in and {P.WL/IN:.0f} in", "36 to 78 in, 7-4(d)", 36 <= P.WL1/IN <= 78)
row("Air space, trash compartment", f"{(P.H-P.WL1)/IN:.1f} in", "≥ 8 in, 7-4(d)", (P.H-P.WL1)/IN >= 8)
row("Trash outlet tee leg", f"{P.OUT_DROP/P.WL1*100:.0f} % of liquid depth", "20 to 40 %, 10-2(b)(1)(D)", .2 <= P.OUT_DROP/P.WL1 <= .4)
row("Inlet tee leg", f"{P.IN_DROP/IN:.0f} in", "≥ 6 in, 10-2(b)(1)(D)", P.IN_DROP >= 6*IN)
# ---- process
Q = P.Q_L / 1000
bod, tkn, tss = P.BOD_IN * Q / 1000, P.TKN_IN * Q / 1000, P.TSS_IN * Q / 1000
A = V2 / 1000 * P.FILL * P.MEDIA_A
bod_a = bod * .70
sal_b, sal_n = bod_a * 1000 / A, tkn * .85 * 1000 / A
DO = 4.0; Sn = (DO - .5) / 3.2; rn15 = .5 * Sn ** .7; rn10 = rn15 * 1.07 ** -5
nitr = min(1.0, rn15 / sal_n)
tnrem = P.R / (1 + P.R) * .85
r.update(bod=bod, tkn=tkn, area=A, media_m3=V2/1000*P.FILL, sal_b=sal_b, sal_n=sal_n, rn15=rn15, rn10=rn10, tnrem=tnrem)
sec("Biology at the hardest NSF influent (300 mg/L BOD5, 350 mg/L TSS, 70 mg/L TKN)")
row("BOD5 load", f"{bod:.3f} kg/d ({bod/.4536:.2f} lb/d)", "Oklahoma aerobic limit 2.5 lb/d, 10-1", bod/.4536 <= 2.5)
row("Carrier volume and area", f"{V2/1000*P.FILL:.2f} m³ ({V2/1000*P.FILL*35.31:.0f} ft³), {A:.0f} m²", "35 % fill, 500 m²/m³")
row("BOD load on carriers (no denitrification credit)", f"{sal_b:.2f} g/m²·d", "nitrification stops near 5; keep ≤ 1.5 (published MBBR data)", sal_b <= 1.5)
row("Nitrogen load on carriers", f"{sal_n:.2f} g N/m²·d", f"calculated rate {rn15:.2f} at 15 °C, {rn10:.2f} at 10 °C, DO 4 mg/L", sal_n <= rn10)
row("Total nitrogen removal, predicted", f"{tnrem*100:.0f} %", "NSF/ANSI 245 needs > 50 %; recycle 3 x flow, 85 % overall efficiency assumed", tnrem > .5)
alk_need = 7.14 * 60 - 3.57 * 60 * tnrem
row("Alkalinity used at 60 mg/L N oxidised", f"{alk_need:.0f} mg/L as CaCO₃", "NSF only guarantees > 175 mg/L. See the risk register")
r["alk"] = alk_need
sl_mass = tss * .6 + .15 * bod
sl = sl_mass * .5 / 40 * 1000
r["sludge_lpd"] = sl
row("Sludge stored in trash compartment after 34 weeks", f"{sl*238/V1*100:.0f} % of volume at maximum-strength influent, {sl*238/V1*100*.55:.0f} % at typical", "no pump-out is allowed during the test; keep ≤ 60 %", sl*238/V1 <= .6)
# ---- air
aor = 1.4 * bod_a + 4.57 * tkn * .9
credit = 2.86 * tkn * tnrem
aorp = (aor - credit) * 1.5
F = .65 * (.95 * 8.26 * 1.06 * .96 - 3.0) / (9.09 * 1.06) * 1.024 ** 5
sub = P.WL - P.DISC_Z
sote = .06 * sub / 1000
sorp = aorp / F
air = P.AIR_LPM - P.AL_LPM
o2 = air * 1440 / 1000 * .2787 * sote
dp = sub / 1000 * 9.81 / 6.895 + .45 + .20
r.update(aor=aor, aorp=aorp, F=F, sote=sote, sor=sorp, o2=o2, dp=dp, sub=sub, per_disc=air/P.DISC_N/28.32)
sec("Air")
row("Oxygen demand, average / evening peak", f"{aor-credit:.2f} / {aorp:.2f} kg O₂/d", "1.4 x BOD + 4.57 x N, less denitrification credit; peak 1.5 x")
row("Standard oxygen needed at peak", f"{sorp:.2f} kg/d", f"field factor {F:.2f} (alpha 0.65, 25 °C, DO 3 mg/L, 1,000 ft)")
row("Oxygen delivered", f"{o2:.2f} kg/d", f"{air:.0f} L/min at {sote*100:.1f} % transfer (6 %/m, assumed; get the maker's curve)", o2 >= sorp)
row("Pump pressure needed", f"{dp:.2f} psi", f"HP-150 gives 150 L/min at {P.AIR_PSI} psi", dp <= P.AIR_PSI)
row("Air per disc", f"{r['per_disc']:.2f} scfm", "SSI AFD270 range 0 to 7 scfm, design 1.5 to 3; low flux raises transfer")
fa = air * 60 / 1000 / (P.L2 * P.W / 1e6)
row("Mixing air per floor area", f"{fa:.1f} m³/m²·h", "≥ 4 to roll carriers (rule of thumb; prove in the pilot)", fa >= 4)
row("Energy", f"{P.AIR_W*24/1000:.1f} kWh/d", "150 W continuous")
r["kwh"] = P.AIR_W * 24 / 1000
# ---- clarifier + hydraulics
Ac = P.L3 * P.W / 1e6
sor = P.Q_GPD / (Ac * 10.764); pk = P.Q_GPD * .35 * 8 / (Ac * 10.764)
pkL = P.Q_L * .40 / 180 + P.R * P.Q_L / 1440
vs = pkL / 60000 / ((P.SCREEN/1000)**2 * .36)
r.update(sor_avg=sor, sor_pk=pk, recyc=P.R*P.Q_L/1440)
sec("Clarifier and recycle")
row("Surface overflow, average / 3-hour peak", f"{sor:.0f} / {pk:.0f} gpd/ft²", "≤ 200 average, ≤ 400 peak (small-plant practice)", sor <= 200 and pk <= 400)
row("Recycle, both airlifts", f"{P.R*P.Q_L/1440:.2f} L/min ({P.R*P.Q_GPD/1440:.2f} gpm)", "3 x rated flow, set with needle valves")
row("Velocity through the media screen", f"{vs*1000:.1f} mm/s", "≤ 15 mm/s, 36 % open area", vs*1000 <= 15)
val = math.degrees(math.atan(math.tan(math.radians(P.HOP_ANG)) / math.sqrt(2)))
row("Hopper valley angle", f"{val:.0f}°", "≥ 50° so sludge slides", val >= 50)
# ---- structure
D = lambda pcf: pcf * .157087          # kN/m3
top = P.COVER_MAX; zf = top + P.TS + P.H
def Mn(As, d, b=1000.0):
    a = As * P.FY / (.85 * P.FC * b); return .9 * As * P.FY * (d - a / 2) / 1e6
As = P.BAR_A * 1000 / P.BAR_S
twall = P.T - P.DRAFT / 2
dw = twall / 2
q = D(P.SOIL_PCF_WET)
pt, pb = q * (top + P.TS) / 1000, q * zf / 1000
def panel(lx, name, cap):
    a = lx + P.T; b = P.H + (P.TF + P.TS) / 2
    ratio = b / a
    ce = .0513 + (.0829 - .0513) * min(1, max(0, (ratio - 1) / 1)) * 1.0      # all edges fixed, uniform (long-edge moment, plate tables)
    p = pt + (pb - pt) * .60
    mu = 1.6 * ce * p * (min(a, b) / 1000) ** 2
    row(f"{name}: factored moment", f"{mu:.1f} kN·m/m", f"capacity {cap:.1f} kN·m/m, #4 at 8 in each way, centred", mu <= cap)
    vu = 1.6 * p * (a / 2000 - dw / 1000); vc = .75 * .17 * math.sqrt(P.FC) * 1000 * dw / 1000
    row(f"{name}: factored shear", f"{vu:.0f} kN/m", f"capacity {vc:.0f} kN/m", vu <= vc)
    return mu
sec("Concrete (24 in cover, saturated soil and groundwater to grade, tank empty)")
row("Lateral pressure, top / floor", f"{pt:.1f} / {pb:.1f} kPa", "100 lb/ft³ equivalent fluid (conservative assumption)")
capw = Mn(As, dw)
r["mu_end"] = panel(P.W, "End wall, 60 in span", capw)
panel(P.L1, "Side wall, 48 in span", capw)
sideP = 9.81 * P.WL1 / 1000
mpart = 1.4 * 1.2 * .035 * sideP * (P.W / 1000) ** 2
row("Partition, one side full, other empty", f"{mpart:.1f} kN·m/m", f"capacity {capw:.1f}", mpart <= capw)
wt = 1.2 * (P.COVER_MAX / 1000 * 18.85 + P.TS / 1000 * 23.5) + 1.6 * P.LIVE_PSF * .04788
ms = wt * ((P.W + P.T) / 1000) ** 2 / 8
caps = Mn(As, P.TS - 25.4 - P.BAR_D / 2)
r.update(slab_mu=ms, slab_cap=caps, wall_cap=capw)
row("Top slab, one-way across 60 in", f"{ms:.1f} kN·m/m", f"capacity {caps:.1f}, bottom steel #4 at 8 in; partitions ignored", ms <= caps)
pf = 1.6 * 9.81 * (zf + P.TF) / 1000 - .9 * 23.5 * P.TF / 1000
mf = .0600 * pf * ((P.L1 + P.T) / 1000) ** 2
row("Floor, uplift with tank empty", f"{mf:.1f} kN·m/m", f"capacity {Mn(As, P.TF/2):.1f}", mf <= Mn(As, P.TF/2))
sfy = .9 * P.FY * As
# PT long wall: 87 in span
b_, a_ = P.H + (P.TF+P.TS)/2, P.LP + P.PT_T
ppt = pt + (pb - pt) * .60
# ratio a/b = 1.18: short span vertical; interpolated all-fixed coefficient
mu = 1.6 * (.0513 + .0829*0 + (.0639-.0513) * min(1, (a_/b_-1)/.2)) * ppt * (b_/1000)**2
r["pt_mu"] = mu
As6 = P.BAR_A * 1000 / (6 * IN)
dp5 = (P.PT_T - P.DRAFT / 2) / 2; capp = Mn(As6, dp5)
row("PT-1300 side wall, 87 in span", f"{mu:.1f} kN·m/m", f"capacity {capp:.1f}, #4 at 6 in each way", mu <= capp)
vu = 1.6 * ppt * (b_ / 2000 - dp5 / 1000); vcp = .75 * .17 * math.sqrt(P.FC) * dp5
row('PT-1300 side wall: factored shear', f'{vu:.0f} kN/m', f'capacity {vcp:.0f} kN/m', vu <= vcp)
# ---- masses + flotation
def conc(li, parts):
    t, w = (P.T, P.W) if parts else (P.PT_T, P.PT_W)
    lo = li + 2 * t
    walls = (lo * P.WO - li * w) * P.H * .97
    part = parts * P.W * P.T * P.H * .97
    fl = (lo + 2 * P.LIP) * (P.WO + 2 * P.LIP) * P.TF
    nopen = 3 if parts else 1
    sl = (lo * P.WO - nopen * math.pi / 4 * P.RISER ** 2) * P.TS
    return (walls + part + fl) / 1e9 * P.RHO_C, sl / 1e9 * P.RHO_C
sec("Weight and flotation")
for nm, li, parts, water in (("NAT-500", P.LI, 2, 0.0), ("PT-1300", P.LP, 0, 0.0)):
    b, s = conc(li, parts); lo = li + 2 * (P.T if parts else P.PT_T)
    toe = ((lo + 2*P.LIP) * (P.WO + 2*P.LIP) - lo * P.WO) / 1e6
    extra = fillv / 1000 * 2000 if parts else 0
    up = (lo * P.WO * (P.TF + P.H + P.TS) / 1e9 + toe * P.TF / 1000) * 1000
    cov = 12 * IN / 1000
    down = b + s + extra + toe * ((P.H + P.TS) / 1000 + cov) * P.SOIL_BUOY + lo * P.WO / 1e6 * cov * P.SOIL_BUOY
    fs = down / up
    r[nm] = dict(body=b, slab=s, fs=fs, up=up)
    row(f"{nm} body / slab", f"{b:,.0f} kg ({b*2.2046:,.0f} lb) / {s:,.0f} kg ({s*2.2046:,.0f} lb)", "calculated; steel adds about 2 %")
    row(f"{nm} flotation safety, EMPTY, water at grade, 12 in cover", f"{fs:.2f}", "≥ 1.10, soil wedge friction ignored", fs >= 1.10)
bad = [c for c in checks if not c[1]]
head = ["# NAT-500 calculations, rev A", "", "Preliminary engineering for the prototype. The concrete results need a licensed Professional Engineer's review and seal before tanks are sold. Biology and air are predictions; only the 26-week test decides.", "",
        f"{len(checks)} checks, {len(bad)} failing. Source: `design/params.py`."]
(ROOT / "docs/calculations.md").write_text("\n".join(head + md) + "\n")
(ROOT / "calc/results.json").write_text(json.dumps(r, indent=1))
print("\n".join(md)); print("FAIL:", bad)
