"""Part detail sheets of the HX-1 rev D chassis: bulkheads (one per sheet), generic multi-view part sheets with hole
tables, and the multi-part sheets (hoop, canopy, fittings, crash structures, seat, mounts)."""
import math

import numpy as np

import common as C  # noqa  (adds the work dir to sys.path)
import chassis_params as P
import common as C
import kit
import layout as L
from drawlib import RED, Sheet, finish, fmt

HT_W = [9, 27, 74, 13, 27, 27, 27]          # hole table column widths (7 columns)


def _table_cols(rows, axes):
    """Keep only the coordinate columns for the given axes (0 X, 1 Y, 2 Z)."""
    keep = [0, 1, 2, 3] + [4 + a for a in axes]
    return [[r[i] for i in keep] for r in rows], [HT_W[i] for i in keep]


def lam_text(name):
    a, core, b = P.LAMINATE[name]
    return "SKINS %.1f [%.3f] / CORE %.1f [%.3f] / %.1f [%.3f]" % (a, a / 25.4, core, core / 25.4, b, b / 25.4)


# ------------------------------------------------------------------ bulkheads / frames (one per sheet)
BH_SHEETS = [  # number, part, bulkhead key, title, special notes
    ("HX-D-021", "ST-C11", "BH1", "BH1 front bulkhead", [
        "Carries the crash nose (ST-C61) through 8 x M10 into floating nut plates on the nose flange (ST-C61F).",
        "Avionics harness grommet Ø40 below the nose flange. The front wing hangs from a clamp band on the crash-nose tip (WG-F21, HX-D-211).",
        "Front face: 1 extra 0/90 ply 300 x 300 [11.81 x 11.81] centred on the nose flange (crash load spreader)."]),
    ("HX-D-022", "ST-C12", "BH2F", "BH2F front carry-through web", [
        "Forward web of the front duct carry-through box. The front knuckle-pad fittings (ST-C41-FL/FR) bolt to it",
        "through 6 x M10 per side (pad flange holes). Box lower cap ST-C25 bonds + bolts to the web via Ti angles.",
        "Low wiring aperture below the cap: edges closed with 2 plies wrapped over the core chamfer (45 deg) before potting."]),
    ("HX-D-023", "ST-C13", "BH2R", "BH2R footwell bulkhead / carry-through web", [
        "Aft web of the front carry-through box and front wall of the footwell (heels stop aft of it).",
        "Front roll structure arch (ST-C24) lands above it; Ø50 harness pass-through on the centre line.",
        "Aperture edges closed as BH2F."]),
    ("HX-D-024", "ST-C14", "BH3", "BH3 seat-back bulkhead + firewall", [
        "Main roll hoop base: 2 x 6 M10 foot-fitting inserts through the 8 [.315] Ti foot doubler (both faces).",
        "Shoulder-harness anchors: 2 x M12 at the shoulder-strap line (ST-C51). H2 tank front FIXED mount (ST-C71A).",
        "FIREWALL: aft face gets 0.5 [.020] Ti foil + intumescent layer (H2 bay side). All pass-throughs fire-sealed."]),
    ("HX-D-025", "ST-C15", "FR1", "FR1 tank-bay ring frame", [
        "Ring frame with a central aperture for the tank; 2 x M8 tank-strap anchors (ST-C72) above it.",
        "Brace-foot fittings (ST-C23B) land on the deck at FR1; rear skid-strut pick-ups (ST-C81) below.",
        "Side-wing REAR spar stubs (WG-S31): 6 x M8 per side through the web for the inner Ti attach angles WG-S33 (HX-D-202)."]),
    ("HX-D-020", "ST-C15W", "FRW", "FR-W wing-attach U-frame (ECO-D10)", [
        "New frame at STA -314 [-12.36] carrying the side-wing FRONT spar stubs (WG-S30 LH / RH): 6 x M8 per side through the web for the",
        "inner Ti attach angles (WG-S32), potted 8.4 / 13.2 / 8.4 build-up. Open above WL 990 [38.98] for the ballistic parachute pack.",
        "Battery modules (ST-C73, ECO-D13) sit either side of the frame; the frame lower band passes between them."]),
    ("HX-D-026", "ST-C16", "BH4", "BH4 tank-aft / boom-root bulkhead", [
        "H2 tank rear SLIDING mount (ST-C71B) on 4 x M10. Root of the tail boom: carries the boom bending into the tub.",
        "2 x Ø80 HV / coolant pass-throughs with edge grommets. Power-unit bay forward face (aft side, ECO-D1)."]),
    ("HX-D-027", "ST-C17", "BH5F", "FR5F boom carry-through frame", [
        "Forward web of the rear duct carry-through box in the tail boom (closed frame, Ø60 harness pass-through).",
        "Rear knuckle-pad fittings (ST-C41-RL/RR) bolt to its flanges. Knuckle windows on the boom tilt axis (ECO-D2)."]),
    ("HX-D-028", "ST-C19", "BH5R", "FR5R boom carry-through frame", [
        "Aft web of the rear duct carry-through box, as FR5F. Rear box cap ST-C26 bonds + bolts between FR5F and FR5R.",
        "Fin dorsal torque fitting WG-V21 on the aft face: 4 x M10 (HX-D-221)."]),
    ("HX-D-029", "ST-C20", "BH6", "BH6 boom-end / fin-root frame", [
        "Closes the tail boom; Ø90 pass-through for the tail harness and control runs.",
        "Fin root: fin main fitting WG-V20 on 4 x M10 at BL ±45 [1.77], WL 905 / 1045 (HX-D-221); rear-wing loads arrive through the fin."]),
]


def bulkhead_sheet(number, pid, key, title, notes):
    lo, hi = kit.bbox(pid)
    holes = kit.holes(pid, max_d=460)
    datum = (lo[0], lo[1], lo[2])
    rows = kit.hole_table(pid, holes, datum, sandwich=True, thk=P.BH_T[key], max_rows=22)
    rows, widths = _table_cols(rows, (1, 2))
    s = Sheet(number, title, pid, "CFRP / AL HONEYCOMB SANDWICH", "SEALED EDGES, PRIMER", "1:5", tol="SAND")
    views, n, _ = L.place(s, pid, (14, 150, 406, 284), [["front", "stbd"]], holes=holes, dim_views=("front", "stbd"))
    s.set_scale("1:%g" % n)
    # station call-out on the edge view
    vs = views["stbd"]
    vs.leader(((lo[0] + hi[0]) / 2, 0, hi[2]), "STA %s\nT = %s" % (fmt(P.X_BH.get(key, P.X_FRW if key == "FRW" else P.X_FR1), 0), fmt(P.BH_T[key], 1)), dx=14, dy=-4, fs=4.4)
    yb = s.table(14, 146, widths, rows, title="HOLE TABLE  (Y, Z FROM DATUM: MIN BL / MIN WL OF THE PANEL; FRONT VIEW)", fs=3.6, rh=3.7)
    m = kit.META[pid]
    lines = [
        "1. Panel: %s, %s. Cured flat (autoclave 120 °C [248 °F]), CNC-routed to the DXF profile." % (m["material"], lam_text(key)),
        "   Skins: T700/epoxy prepreg, quasi-isotropic [0/45/90/-45]s per 1.6 [.063]. Core: 5052 Al honeycomb 3/16-in cell, 4.5 pcf, film adhesive both faces.",
        "2. Inserts: drill potting bore, inject structural potting compound (e.g. EA 9396 / EC-3524), cure, finish drill to the table size.",
        "   Every insert gets a 0.15 mm [.006] Ti/CFRP face washer on bolt-up. Torque values: assembly sheet HX-D-090.",
        "3. Edge closeout: all routed edges and apertures sealed with potting compound (5 mm [.197] deep), then 1 wrap ply.",
        "4. Bonded to the cell / rear structure with a 0.5 mm [.020] structural paste bondline (e.g. Hysol EA 9394) + 2 CFRP angle",
        "   plies 50 [1.97] wide each face, both sides of the joint. Fit check: 1 mm [.039] max gap to the inner mould line.",
        "5. Cut file: DXF in mm and inch, layers CUT_OUTER / CUT_INNER / ENGRAVE (part mark %s REV D)." % pid,
        "6. Mass %.2f kg [%.2f lb] (CAD). Weigh every panel; record against the serial." % (m["mass_kg"], m["mass_kg"] * 2.2046),
    ]
    for i, t in enumerate(notes):
        lines.append(("7. " if i == 0 else "   ") + t)
    lines.append(L.station_note(lo))
    lines.append("Holes: " + "; ".join(kit.hole_summary(holes, True)))
    s.notes(14, 146, lines)
    for p in (pid,):
        kit.DRAWING_OF[p] = number
    return finish(number, title, "bulkhead-" + key.lower(), s, [pid])


# ------------------------------------------------------------------ generic part sheet
def part_sheet(number, title, pids, grid, tol, material, finish_txt, notes, slug, region=(14, 128, 406, 284), table_axes=(0, 1, 2),
               poly=False, max_rows=14, extra=None, table_title=None, holes_from=None, hidden=True, each=None, notes_at=None, wrap=None, tags=True):
    pids = [pids] if isinstance(pids, str) else pids
    lo, hi = kit.bbox(pids[0])
    hp = holes_from or pids[0]
    holes = kit.holes(hp)
    max_rows = 200 if max_rows else 0        # full hole table: it continues on further sheets when long
    rows = kit.hole_table(hp, holes, lo, sandwich=kit.sandwich(hp), max_rows=max(max_rows, 0))
    if max_rows <= 0:
        rows = rows[:1]
    s = Sheet(number, title, ", ".join(p.replace("-LH", "") for p in pids), material, finish_txt, "1:1", tol=tol)
    sheets = [s]
    if each:
        chunks = [pids[i:i + 3] for i in range(0, len(pids), 3)]
        for ci, ch in enumerate(chunks):
            if ci:
                s = Sheet(number, title, ", ".join(p.replace("-LH", "") for p in pids), material, finish_txt, "1:1", tol=tol)
                sheets.append(s)
            reg = (14, 76, 406, 280) if len(chunks) > 1 else (region[0], region[1], region[2], min(region[3], 280))
            L.place_each(s, ch, reg, views=each, holes_by_pid={hp: holes})
            s.set_scale("AS SHOWN")
        views, n = {}, None
        if len(chunks) > 1:
            region = (region[0], 74.0, region[2], region[3])
    else:
        views, n, _ = L.place(s, pids, region, grid, holes=holes, poly=poly, hidden=hidden, tags=tags)
        s.set_scale("1:%g" % n)
    ytab = region[1] - 4
    if len(rows) > 1:
        r2, w2 = _table_cols(rows, table_axes)
        ytab = s.table(14, region[1] - 4, w2, r2, title=table_title or ("HOLE TABLE %s  (FROM PART DATUM, VEHICLE AXES)" % hp), fs=3.6, rh=3.7) - 4
    lines = list(notes) + [L.station_note(lo)]
    if wrap:
        import textwrap
        lines = [w for t in lines for w in (textwrap.wrap(t, wrap, subsequent_indent="   ") or [""])]
    if extra:
        extra(s, views, n, ytab)
    if notes_at:
        s.notes(notes_at[0], notes_at[1], lines, fs=3.5, lh=3.6)
    else:
        s.notes(14, ytab, lines)
    for p in pids:
        kit.DRAWING_OF[p] = number
    return finish(number, title, slug, sheets, [p.replace("-LH", "") for p in pids])


def make_all():
    out = []
    for args in BH_SHEETS:
        out.append(bulkhead_sheet(*args))
    return out


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        for a in BH_SHEETS:
            if a[0] in sys.argv[1:]:
                bulkhead_sheet(*a)
    else:
        make_all()
