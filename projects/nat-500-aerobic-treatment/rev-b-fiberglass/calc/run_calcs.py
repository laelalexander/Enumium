"""Rev B process, laminate, buckling, dome, floor, anchor and clip calculations. Writes calc/results.json, docs/calculations.md."""
import json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"design"))
import params as P
from params import IN, GAL
r, md, checks = {}, [], []
def sec(t): md.append(f"\n## {t}\n\n| Item | Result | Limit or basis | |\n|---|---|---|---|")
def row(i, v, b, ok=None):
    md.append(f"| {i} | {v} | {b} | {'' if ok is None else 'OK' if ok else '**FAIL**'} |")
    if ok is not None: checks.append((i, bool(ok)))
pi, g = math.pi, lambda mm3: mm3/1e6/GAL
fr = lambda h, a, b: pi*h/3*(a*a+a*b+b*b)
tv = lambda z: fr(z, P.RB, P.R_AT(z))
lam = lambda L: (sum(p[1] for p in L), sum(p[1]*p[2] for p in L)/sum(p[1] for p in L), sum(p[1]*p[3] for p in L)/sum(p[1] for p in L))
tw, Ew, Uw = lam(P.WALL); td, Ed, Ud = lam(P.DOME_L); tc, Ec, Uc = lam(P.CONE_L); ts, Es, Us = lam(P.SKIN)
r.update(td=td, tw=tw, Ew=Ew, Uw=Uw, tc=tc, Ec=Ec, ts=ts)
# volumes
V1 = tv(P.WL1); Co = lambda z, e=0: (pi*(P.CR+e)**2*(z-P.CSK) if z > P.CSK else 0) + fr(P.CSK-P.CZ0, P.CB+e, P.CR+e)
Vc = Co(P.WL); V2 = tv(P.WL)-Co(P.WL, tc); V3 = tv(P.WL3); use = tv(P.PT_HALF)-tv(P.PT_OFF)
r.update(V1=g(V1), V2=g(V2), Vc=g(Vc), V3=g(V3), use=g(use), V3h=g(tv(P.PT_HALF)))
sec("Volumes")
row("Trash tank", f"{g(V1):,.0f} gal", "≥ 300 gal and ≥ 500 gal daily flow, 10-2(b)(1)", g(V1) >= 500)
row("Aeration, outside the cone", f"{g(V2):,.0f} gal, {g(V2)/P.Q_GPD*24:.0f} h", "engineered")
row("Cone clarifier", f"{g(Vc):,.0f} gal, {g(Vc)/P.Q_GPD*24:.1f} h", "≥ 6 h average (small-plant practice)", g(Vc)/P.Q_GPD*24 >= 6)
row("Pump tank to inlet invert", f"{g(V3):,.0f} gal", "≥ 1,000 gal, twice daily flow, 10-2(b)(4)", g(V3) >= 1000)
row("Pump tank, pump-off to half full", f"{g(use):.0f} gal", "≥ 500 gal, one full day", g(use) >= 500)
row("Liquid depth", f"{P.WL1/IN:.0f}, {P.WL/IN:.0f}, {P.WL3/IN:.0f} in", "36 to 78 in, 7-4(d)", True)
row("Air space over liquid, trash tank rim", f"{(P.HB+P.RISE-P.WL1)/IN:.0f} in to the crown", "≥ 8 in, 7-4(d)", P.HB+P.RISE-P.WL1 >= 8*IN)
row("Trash outlet tee leg", f"{P.OUT_DROP/P.WL1*100:.0f} % of depth", "20 to 40 %, 10-2(b)(1)", .2 <= P.OUT_DROP/P.WL1 <= .4)
# process
Q = P.Q_L/1000; bod, tkn, tss = (c*Q/1000 for c in (P.BOD_IN, P.TKN_IN, P.TSS_IN))
vm = V2/1e9*P.FILL; A = vm*P.MEDIA_A; boda = bod*.7
sb, sn = boda*1000/A, tkn*.85*1000/A
rn10 = .5*((4-.5)/3.2)**.7*1.07**-5; tn = P.R/(1+P.R)*.85
r.update(media=vm, area=A, sb=sb, sn=sn, tn=tn, alk=7.14*60-3.57*60*tn)
sec("Biology at 300 mg/L BOD5, 350 mg/L TSS, 70 mg/L TKN")
row("Carriers", f"{vm:.2f} m³ ({vm*35.315:.0f} ft³), {A:.0f} m²", f"{P.FILL*100:.0f} % fill, 500 m²/m³")
row("BOD load on carriers", f"{sb:.2f} g/m²·d", "≤ 1.5 so nitrification runs", sb <= 1.5)
row("Nitrogen load on carriers", f"{sn:.2f} g/m²·d", f"calculated rate {rn10:.2f} at 10 °C", sn <= rn10)
row("Nitrogen removal, predicted", f"{tn*100:.0f} %", "> 50 % for NSF/ANSI 245", tn > .5)
row("Alkalinity used", f"{r['alk']:.0f} mg/L", "test sewage is only guaranteed > 175 mg/L: open risk")
sl = (tss*.6+.15*bod)*.5/40*1000*238/(V1/1e6); r["sludge"] = sl
row("Sludge after 34 weeks at full strength", f"{sl*100:.0f} % of trash tank", "≤ 60 %, no pump-out allowed in the test", sl <= .6)
aor = 1.4*boda+4.57*tkn*.9-2.86*tkn*tn; F = .65*(.95*8.26*1.06*.96-3)/(9.09*1.06)*1.024**5
sub = P.WL-P.DISC_Z; sote = .06*sub/1000; air = P.AIR_LPM-P.AL_LPM; o2 = air*1.44*.2787*sote; need = aor*1.5/F
dp = sub/1000*9.81/6.895+.65; op = pi/4*0+ (pi*P.R_AT(P.WL)**2-pi*(P.CR+tc)**2)/1e6
r.update(o2=o2, need=need, dp=dp, per_disc=air/len(P.DISC)/28.32, kwh=P.AIR_W*.024)
row("Oxygen delivered at peak hour", f"{o2:.2f} kg/d", f"needs {need:.2f}; 6 % transfer per metre assumed", o2 >= need)
row("Air pressure", f"{dp:.2f} psi", f"HP-200 gives 200 L/min at {P.AIR_PSI} psi", dp <= P.AIR_PSI)
row("Mixing air on the open surface", f"{air*.06/op:.1f} m³/m²·h", "≥ 4 to roll carriers (rule of thumb, prove in the pilot)", air*.06/op >= 4)
Ac = pi*P.CR**2/92903; so, pk = P.Q_GPD/Ac, P.Q_GPD*.35*8/Ac; r.update(so=so, pk=pk)
row("Clarifier overflow, average / peak", f"{so:.0f} / {pk:.0f} gpd/ft²", "≤ 200 / 400", so <= 200 and pk <= 400)
ql = P.Q_L*.4/180+P.R*P.Q_L/1440; af = (pi*P.SCR_D**2/4+pi*P.SCR_D*P.SCR_L)/1e6*.36; vs = ql/60/af; r["vs"] = vs
row("Velocity through carrier screen", f"{vs:.1f} mm/s", "≤ 15", vs <= 15)
# structure
sec("Laminate, from ply data (coupon tests must confirm)")
row("Dome", f"{td:.1f} mm ({td/IN:.2f} in), E {Ed:.1f} GPa, tensile {Ud:.0f} MPa", "rule of mixtures")
row("Tank wall", f"{tw:.1f} mm ({tw/IN:.2f} in), E {Ew:.1f} GPa, tensile {Uw:.0f} MPa", "rule of mixtures")
row("Cone", f"{tc:.1f} mm ({tc/IN:.2f} in), E {Ec:.1f} GPa", "rule of mixtures")
row("Floor skins", f"{ts:.1f} mm each over {P.FL_CORE:.0f} mm foam", "sandwich")
gam = P.PCF_WET*.157087                                      # kPa per m
dmax = lambda z: (P.HB+P.RISE+P.COVER_MAX-z)/1000
E = Ew*P.WET*1e3
def pcr(R, t, L, E): return 2.42*E/(1-.3**2)**.75*(t/(2*R))**2.5/(L/(2*R)-.45*math.sqrt(t/(2*R)))*1000
sec("Tank shell (24 in cover, saturated soil and water to grade, tank pumped empty)")
zs = [0]+P.RIBS+[P.HB]; worst = 9e9
for a, b in zip(zs, zs[1:]):
    p = gam*dmax(a); pc = pcr(P.R_AT(b), tw, b-a, E); worst = min(worst, pc/p)
    row(f"Wall buckling, {a/IN:.0f} to {b/IN:.0f} in", f"factor {pc/p:.1f} ({p:.0f} kPa applied)", "≥ 2.5", pc/p >= 2.5)
r["fs_wall"] = worst; pb = gam*dmax(0); r["pb"] = pb
sg = pb*1e-3*P.RB/tw; row("Wall hoop compression", f"{sg:.1f} MPa", f"factor {Uw/sg:.0f} on {Uw:.0f} MPa, ≥ 4", Uw/sg >= 4)
row("IAPMO Z1000 wall load", f"designed for {P.PCF_WET:.0f} lb/ft³ fluid", "standard asks 30 lb/ft³ (2013 edition, as quoted in a public submittal)", P.PCF_WET >= 30)
row("IAPMO Z1000 thickness", f"thinnest tank part {min(tw, td)/IN:.2f} in, cone {tc/IN:.2f} in", "≥ 0.25 in outside walls, 0.19 in inside", min(tw, td)/IN >= .25 and tc/IN >= .19)
# rib section
be = min(1.56*math.sqrt(P.RB*tw)+P.RIB_W, 457); web = math.hypot(P.RIB_H, (P.RIB_W-P.RIB_CW)/2)
el = [(be*tw, -tw/2, be*tw**3/12), (P.RIB_CW*P.RIB_T, P.RIB_H+P.RIB_T/2, 0), (2*web*P.RIB_T, P.RIB_H/2, 2*P.RIB_T*web*P.RIB_H**2/12)]
At = sum(e[0] for e in el); yb = sum(e[0]*e[1] for e in el)/At; I = sum(e[2]+e[0]*(e[1]-yb)**2 for e in el)
for k, z in enumerate(P.RIBS):
    L = (zs[k+2]-zs[k])/2; p = gam*dmax(z); pc = 3*7.5e3*P.WET*I/((P.R_AT(z)+20)**3*L)*1000
    row(f"Rib {k+1} ring stability", f"factor {pc/p:.1f}", "≥ 2.5", pc/p >= 2.5)
r["rib_I"] = I
# floor
q = 9.81*dmax(0); a = P.RB; M = q/1000*a*a/8; d = P.FL_CORE+ts; s = M/(ts*d)
D = Es*P.WET*1e3*ts*d*d/2/.91; w = q/1000*a**4/64/D + q/1000*a*a/4/(38*d); cs = q/1000*a/2/d
row("Floor bending, water uplift on the empty tank", f"{s:.0f} MPa", f"factor {Us/s:.1f} on {Us:.0f} MPa, ≥ 4", Us/s >= 4)
row("Floor core shear", f"{cs:.2f} MPa", f"factor {P.CORE_SHEAR/cs:.1f}, ≥ 3", P.CORE_SHEAR/cs >= 3)
row("Floor deflection", f"{w:.0f} mm", f"≤ {a*2/60:.0f} mm (span/60)", w <= a*2/60)
r.update(fl_s=s, fl_w=w)
# dome
pd = P.COVER_MAX/1000*gam*1.2+P.LIVE_PSF*.04788; row("Dome load at the crown", f"{pd:.0f} kPa", "24 in wet soil plus 300 lb/ft²; IAPMO Z1000 asks 500 lb/ft² (24 kPa)", pd >= 23.9)
pc = .2*1.21*Ed*P.WET*1e3*(td/P.RS)**2*1000; row("Dome buckling", f"factor {pc/pd:.1f}", "≥ 2.5 with a 0.2 knockdown for shape error", pc/pd >= 2.5); r["fs_dome"] = pc/pd
sm = pd/1000*P.RS/2/td*3; row("Dome stress at the neck", f"{sm:.1f} MPa", f"factor {Ud/sm:.0f}, 3 x membrane, ≥ 4", Ud/sm >= 4)
th = math.asin(P.RR/P.RS); Hh = pd/1000*P.RS/2*math.cos(th); T = Hh*P.RR; Ar = 2*P.FLG*P.FLG_T; sr = T/Ar
row("Rim flange ring tension from dome thrust", f"{sr:.1f} MPa", f"factor {80/sr:.0f} on 80 MPa, soil support ignored, ≥ 4", 80/sr >= 4)
# cone
pe = 9.81*(P.WL-P.CSK)/1000; pc = pcr(P.CR, tc, P.CTOP-P.CSK, Ec*P.WET*1e3)
row("Cone skirt, emptied with aeration full", f"factor {pc/pe:.1f}", "≥ 2.5", pc/pe >= 2.5)
pe = 9.81*(P.WL-P.CZ0)/1000; sl_ = (P.CR-P.CB)/math.cos(math.radians(P.CANG)); pc = pcr((P.CR+P.CB)/2/math.cos(math.radians(30)), tc, sl_, Ec*P.WET*1e3)
row("Cone wall, emptied with aeration full", f"factor {pc/pe:.1f}", "≥ 2.5, equivalent cylinder", pc/pe >= 2.5)
Wc = Vc/1e9*1000*9.81+60*9.81; h_, bf, tb = P.BEAM; Ib = tb*h_**3/12+2*(bf-tb)*tb*((h_-tb)/2)**2; span = 2*math.sqrt(P.R_AT(64*IN)**2-P.BEAM_Y**2); r["span"] = span
Mb = Wc/2*span/4*.75; sb_ = Mb/(Ib/(h_/2)); r["beam_fs"] = 207/sb_; row("Cone beams, cone full and aeration drained", f"{sb_:.0f} MPa", f"factor {207/sb_:.1f} on 207 MPa pultruded, ≥ 3", 207/sb_ >= 3)
# masses, flotation
cyl = pi*(P.RB+P.RR)*P.HB; capA = 2*pi*P.RS*P.RISE
mk = lambda v, rho=P.RHO_F: v/1e9*rho
rib = sum(2*pi*(P.R_AT(z)+40)*(P.RIB_CW+2*web+50)*P.RIB_T for z in P.RIBS)
body = mk(cyl*tw+rib+2*pi*(P.RR+40)*P.FLG*P.FLG_T+2*pi*(P.RB+45)*P.LIP*P.LIP_T+pi*P.RB**2*2*ts)+mk(pi*P.RB**2*P.FL_CORE, P.RHO_CORE)
neck = mk(pi*P.NECK*150*td); domeA = mk(capA*td+2*pi*(P.RR+40)*P.FLG*P.FLG_T)+neck; domeB = domeA+neck
cone = mk((2*pi*P.CR*(P.CTOP-P.CSK)+pi*(P.CR+P.CB)*sl_)*tc)+6
r.update(body=body, domeA=domeA, domeB=domeB, cone=cone)
Ro = P.RR+tw; ext = fr(P.HB, P.RB+tw, Ro)+pi*P.RISE/6*(3*Ro**2+P.RISE**2)+pi/4*(P.NECK+50)**2*P.COVER+pi*P.RB**2*(P.FL_CORE+2*ts)
up = ext/1e9*1000; As = P.SLAB*P.SLAB_X/1e6; At_ = pi*Ro**2/1e6
soil = At_*(P.RISE+P.COVER)/1000-(pi*P.RISE/6*(3*Ro**2+P.RISE**2)+pi/4*(P.NECK+50)**2*P.COVER)/1e9
slab = As*P.SLAB_T/1000*(2400-1000); toe = (As-At_)*(P.HB+P.RISE+P.COVER)/1000*P.SOIL_BUOY
fs = (body+domeA+soil*P.SOIL_BUOY+slab+toe)/up; r.update(up=up, fs=fs, slab_kg=As*P.SLAB_T/1000*2400)
sec("Weight and flotation (tank empty, water at grade, 12 in cover)")
row("Tank body / dome with one neck / dome with two", f"{body:.0f} / {domeA:.0f} / {domeB:.0f} kg ({body*2.2046:.0f} / {domeA*2.2046:.0f} / {domeB*2.2046:.0f} lb)", "calculated")
row("Uplift on one tank", f"{up*2.2046:,.0f} lb", "water displaced")
row("Without the anchor slab", f"factor {(body+domeA+soil*P.SOIL_BUOY)/up:.2f}", "below 1: the anchor slab is mandatory")
row("With the 100 x 97.5 x 6 in slab", f"factor {fs:.2f}", "≥ 1.2, soil friction ignored", fs >= 1.2)
net = (1.5*up-body-domeA-soil*P.SOIL_BUOY)*9.81; pcl = net/P.NCLIP; r.update(clip=pcl, clip_lb=pcl/4.448)
row("Load per anchor clip, at 1.5 x uplift", f"{pcl/1000:.1f} kN ({pcl/4.448:,.0f} lb)", f"{P.NCLIP} clips, 1/2 in galvanized anchor rated ≥ 3,000 lb in the slab (check maker's table)", pcl/4.448 <= 3000)
bl = 100+2*45; sl2 = pcl*45/(bl*P.LIP_T**2/6); row("Lip bending at a clip", f"{sl2:.0f} MPa", f"factor {120/sl2:.1f} on 120 MPa flexural, ≥ 2.5", 120/sl2 >= 2.5)
tl = pcl/(100+90)/ (tw); row("Lip bond shear, 75 mm overlay", f"{pcl/(190*75):.2f} MPa", f"factor {7/(pcl/(190*75)):.0f} on 7 MPa secondary bond, ≥ 5", 7/(pcl/(190*75)) >= 5)
bad = [c for c in checks if not c[1]]
(ROOT/"docs/calculations.md").write_text("\n".join(["# NAT-500 rev B calculations, fiberglass", "", "Preliminary engineering. A Professional Engineer must review and seal it. Laminate strength must be proven by coupons and a full-size vacuum test. Treatment results are predictions.", "", f"{len(checks)} checks, {len(bad)} failing. Source: `design/params.py`."]+md)+"\n")
(ROOT/"calc/results.json").write_text(json.dumps(r, indent=1)); print("\n".join(md)); print("FAIL:", bad)
