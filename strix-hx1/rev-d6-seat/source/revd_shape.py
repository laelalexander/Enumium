"""Strix HX-1 rev D outer shape: section stations derived from the traced reference photos (trace.py), option B
scale (photo ducts = our duct OD 1186). Two lofts: the TUB (nose, cockpit, canopy hump, tail boom) and the SIDEPODS
(wide flat-sided shoulders beside the cockpit). Station tuples as rev B: (x, hw, zb, z_maxwidth, ztop, kb, kt)."""
import numpy as np
from trace import SA_S, SA_T, GROUND, XMID_S, CL, XMID_T

K = 1.27
S_S, S_T = SA_S * K, SA_T * K          # 10.147 mm/px side, 10.728 mm/px top


def side_x(px):
    return (px - XMID_S) * S_S


def top_x(px):
    return (px - XMID_T) * S_T


def zpx(py):
    return (GROUND - py) * S_S


# side profile lines (side px)
TOP = [(662, 261), (650, 254), (625, 245), (600, 237), (575, 230), (550, 224), (525, 218), (500, 213), (475, 207), (450, 202),
       (425, 196), (400, 191), (375, 187), (350, 184), (330, 181), (310, 183), (290, 185), (250, 188), (205, 191), (150, 194),
       (100, 197)]
BOT = [(662, 262), (640, 266), (600, 269), (560, 274), (520, 280), (480, 287), (450, 290), (400, 293), (350, 295), (300, 295),
       (260, 285), (230, 260), (215, 235), (205, 222), (150, 222), (100, 222)]
SHOULDER = [(470, 240), (450, 233), (400, 230), (350, 228), (300, 215), (250, 205), (225, 205), (210, 212)]
# plan half-widths (top px, half-width px)
TUB_HW = [(676, 0), (650, 13), (600, 23), (550, 29), (500, 33), (450, 40), (420, 42), (380, 44), (340, 44), (300, 40),
          (270, 35), (250, 28), (240, 24), (200, 22), (110, 22)]
POD_HW = [(480, 42), (465, 54), (450, 62), (430, 67), (400, 69), (380, 70), (360, 72), (345, 72), (330, 67), (300, 60),
          (280, 54), (265, 45), (250, 34), (242, 26)]


def _f(pts, conv_x, conv_v):
    xs = np.array([conv_x(p[0]) for p in pts])
    vs = np.array([conv_v(p[1]) for p in pts])
    o = np.argsort(xs)
    return lambda x: float(np.interp(x, xs[o], vs[o]))


_ztop0 = _f(TOP, side_x, zpx)

# ---- rev D.6 (ECO-D24): RECARO seat fit. The canopy rear, dorsal hump and main roll hoop rise so the helmet keeps 70 mm
# under the roll-over line with the seat on a 75 mm stroking EA cradle. Plateau D6_HUMP over STA D6_X[1]..D6_X[2],
# cosine blends to zero at D6_X[0] (aft, boom) and D6_X[3] (forward, canopy glass); nose, sidepods and boom unchanged.
import os as _os
D6 = _os.environ.get("HX_REV", "D5") >= "D6"
D6_HUMP = 90.0
D6_X = (-1150.0, -300.0, 20.0, 820.0)


def hump_d6(x):
    a0, a1, b1, b0 = D6_X
    if x <= a0 or x >= b0:
        return 0.0
    if a1 <= x <= b1:
        return D6_HUMP
    t = (x - a0) / (a1 - a0) if x < a1 else (b0 - x) / (b0 - b1)
    return D6_HUMP * 0.5 * (1 - np.cos(np.pi * t))


def ztop(x):
    return _ztop0(x) + (hump_d6(x) if D6 else 0.0)
zbot = _f(BOT, side_x, zpx)
zsh = _f(SHOULDER, side_x, zpx)
hw_tub = _f(TUB_HW, top_x, lambda v: v * S_T)
hw_pod = _f(POD_HW, top_x, lambda v: v * S_T)

X_NOSE = side_x(662)            # 3257
X_TAIL = side_x(100)            # -2445 (fin carries on behind)
TUB_X = [X_NOSE - 2, 3150, 3000, 2800, 2550, 2300, 2050, 1800, 1550, 1300, 1050, 800, 550, 300, 100, -100, -300, -500, -700,
         -900, -1100, -1300, -1500, -1700, -1900, X_TAIL]
POD_X = [side_x(470), 1220, 1050, 800, 550, 300, 50, -200, -450, -700, -900, -1050, side_x(213)]


def kb_kt(x):
    """(kb, kt, max-width height fraction): flat keel with a low chine, sides leaning in to a narrow rounded top."""
    if x > 2300:
        return 0.93, 0.50, 0.22    # nose wedge
    if x > 1300:
        return 0.95, 0.45, 0.20
    if x > -800:
        return 0.95, 0.42, 0.18    # cockpit / canopy / hump
    return 0.90, 0.80, 0.50        # boom


def tub_stations():
    out = []
    for x in TUB_X:
        zb, zt = zbot(x), ztop(x)
        hw = max(hw_tub(x), 30.0)
        if x >= X_NOSE - 5:
            hw = 40.0
        kb, kt, fz = kb_kt(x)
        out.append((x, hw, zb, zb + fz * (zt - zb), zt, kb, kt))
    return out


def pod_stations():
    out = []
    for x in POD_X:
        zb, zt = zbot(x) + 15.0, zsh(x)
        out.append((x, hw_pod(x), zb, zb + 0.72 * (zt - zb), zt, 0.92, 0.92))
    return out


if __name__ == "__main__":
    for s in tub_stations():
        print("TUB %7.0f hw %4.0f zb %5.0f zt %5.0f" % (s[0], s[1], s[2], s[4]))
    for s in pod_stations():
        print("POD %7.0f hw %4.0f zb %5.0f zt %5.0f" % (s[0], s[1], s[2], s[4]))
