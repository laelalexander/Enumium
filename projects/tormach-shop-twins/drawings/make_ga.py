"""General-arrangement sheets (A2, dual units) for the five shop machine twins, projected from the twin's STEP model.

Each sheet: front, right-side and top views with hidden lines, an isometric, overall dimensions in mm [in],
a published-spec table with sources, and the Noitavonne / NERO Design Studios title block.
Grade is CONCEPT: the envelope numbers are Tormach's published specifications; the part detail sheets for the
rebuild set follow the shop measurements (docs/measurement-checklist.md).
"""
import json, math, os, sys
from xml.sax.saxutils import escape
from build123d import import_step, Compound

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "..", "..", "skills", "anatomy", "tools"))
import branding  # noqa: E402

W, H = 594.0, 420.0  # A2 landscape, mm
IN = 25.4
SCALES = [5, 10, 15, 20, 25, 30, 40]
TXT = 3.5  # minimum text height on the printed sheet (ASME Y14.2 / ISO 3098)


def mmin(v):
    return f"{v:.0f} [{v / IN:.2f}]"


def polylines(edges, n=24):
    out = []
    for e in edges:
        try:
            gt = e.geom_type
            k = 2 if str(gt).endswith("LINE") else n
            pts = [e @ (i / (k - 1)) for i in range(k)]
            out.append([(p.X, p.Y) for p in pts])
        except Exception:
            pass
    return out


def view(asm, origin, up, look):
    vis, hid = asm.project_to_viewport(origin, up, look)
    pv, ph = polylines(vis), polylines(hid)
    xs = [x for pl in pv for x, _ in pl]; ys = [y for pl in pv for _, y in pl]
    return {"vis": pv, "hid": ph, "box": (min(xs), min(ys), max(xs), max(ys))}


def path_d(pl, tx, ty, s):
    return "M" + " L".join(f"{tx + x / s:.2f},{ty - y / s:.2f}" for x, y in pl)


def draw_view(v, cx, cy, s, label):
    """Place view v with its bbox centre at sheet (cx, cy), scale 1:s. Returns svg + sheet bbox."""
    x0, y0, x1, y1 = v["box"]
    tx = cx - (x0 + x1) / 2 / s; ty = cy + (y0 + y1) / 2 / s
    g = [f'<g fill="none" stroke-linecap="round">']
    for pl in v["hid"]:
        g.append(f'<path d="{path_d(pl, tx, ty, s)}" stroke="#777" stroke-width="0.18" stroke-dasharray="1.6,0.8"/>')
    for pl in v["vis"]:
        g.append(f'<path d="{path_d(pl, tx, ty, s)}" stroke="#111" stroke-width="0.35"/>')
    g.append("</g>")
    bx = (tx + x0 / s, ty - y1 / s, tx + x1 / s, ty - y0 / s)
    g.append(text(label, (bx[0] + bx[2]) / 2, bx[3] + 9 if label else 0, 4.5, anchor="middle", bold=True) if label else "")
    return "\n".join(g), bx


def text(t, x, y, size=TXT, anchor="start", bold=False, fill="#111", rot=0):
    tr = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-family="Arial,Helvetica,sans-serif" font-size="{size}" '
            f'text-anchor="{anchor}" fill="{fill}"{" font-weight=\"bold\"" if bold else ""}{tr}>{escape(t)}</text>')


def arrow(x, y, ang):
    a = math.radians(ang); L, w = 3.0, 0.9
    p1 = (x - L * math.cos(a) + w * math.sin(a), y - L * math.sin(a) - w * math.cos(a))
    p2 = (x - L * math.cos(a) - w * math.sin(a), y - L * math.sin(a) + w * math.cos(a))
    return f'<path d="M{x:.2f},{y:.2f} L{p1[0]:.2f},{p1[1]:.2f} L{p2[0]:.2f},{p2[1]:.2f} Z" fill="#111"/>'


def hdim(x0, x1, y_obj, y_dim, value):
    s = [f'<g stroke="#111" stroke-width="0.25">',
         f'<line x1="{x0:.2f}" y1="{y_obj + 1.5:.2f}" x2="{x0:.2f}" y2="{y_dim + 2:.2f}"/>',
         f'<line x1="{x1:.2f}" y1="{y_obj + 1.5:.2f}" x2="{x1:.2f}" y2="{y_dim + 2:.2f}"/>',
         f'<line x1="{x0:.2f}" y1="{y_dim:.2f}" x2="{x1:.2f}" y2="{y_dim:.2f}"/></g>',
         arrow(x0, y_dim, 180), arrow(x1, y_dim, 0), text(mmin(value), (x0 + x1) / 2, y_dim - 1.5, TXT, "middle")]
    return "\n".join(s)


def vdim(y0, y1, x_obj, x_dim, value):
    s = [f'<g stroke="#111" stroke-width="0.25">',
         f'<line x1="{x_obj - 1.5:.2f}" y1="{y0:.2f}" x2="{x_dim - 2:.2f}" y2="{y0:.2f}"/>',
         f'<line x1="{x_obj - 1.5:.2f}" y1="{y1:.2f}" x2="{x_dim - 2:.2f}" y2="{y1:.2f}"/>',
         f'<line x1="{x_dim:.2f}" y1="{y0:.2f}" x2="{x_dim:.2f}" y2="{y1:.2f}"/></g>',
         arrow(x_dim, y0, -90), arrow(x_dim, y1, 90), text(mmin(value), x_dim - 1.5, (y0 + y1) / 2, TXT, "middle", rot=-90)]
    return "\n".join(s)


def spec_rows(m):
    r = []
    for a in m["axes"]:
        r.append((f"{a['name']} travel", f"{mmin(a['travel_mm'])}"))
        r.append((f"{a['name']} max feed / accel", f"{a['vmax_mm_min']:.0f} mm/min [{a['published']['max_ipm']} IPM] / {a['accel_mm_s2']:.0f} mm/s²"))
    w = m["work"]
    if "table_mm" in w: r.append(("Table", f"{w['table_mm'][0]:.0f} x {w['table_mm'][1]:.0f} [{w['table_mm'][0] / IN:.2f} x {w['table_mm'][1] / IN:.2f}]"))
    if "t_slots" in w: r.append(("T-slots", f"{w['t_slots']['count']} x {w['t_slots']['width_mm']:.2f} [{w['t_slots']['width_mm'] / IN:.3f}]"))
    if "spindle_nose_to_table_max_mm" in w: r.append(("Nose to table, max", mmin(w["spindle_nose_to_table_max_mm"]) + (" *" if "assumed_fields" in w else "")))
    if "spindle_to_column_mm" in w: r.append(("Spindle to column", mmin(w["spindle_to_column_mm"])))
    if "swing_over_bed_mm" in w: r.append(("Swing over bed / carriage", f"{mmin(w['swing_over_bed_mm'])} / {mmin(w['swing_over_carriage_mm'])}"))
    sp = m.get("spindle")
    if sp: r.append(("Spindle", f"{sp.get('taper') or ''} {str(sp['power_kw']) + ' kW' if sp.get('power_kw') else '(nameplate) *'}"))
    if sp: r.append(("Speed ranges", ", ".join(f"{x['min_rpm']}-{x['max_rpm']}" for x in sp["ranges"]) + " rpm"))
    if m.get("torch"): r.append(("Plasma source / THC", f"{m['torch']['fitted'] or 'none fitted (table only)'} / {m['torch']['thc']}"))
    if m.get("order", {}).get("package"): r.append(("Ordered package", m["order"]["package"]))
    opts = [k for k, v in (("enclosure", m.get("enclosure", {}).get("fitted")), ("tool setter", m.get("tooling", {}).get("tool_setter")),
                           ("vacuum table pump", m.get("vacuum", {}).get("fitted")), ("dust collector", m.get("dust_collection")),
                           ("coolant", m.get("coolant", {}).get("flood")), ("leveling casters", m.get("casters"))) if v]
    if opts: r.append(("Options fitted", ", ".join(opts)))
    if m.get("tooling", {}).get("changer") is None and m["family"] in ("mill", "router"): r.append(("Tool change", "manual"))
    p = m["power"]; r.append(("Power", f"{p['phase']}-ph {p['volts']} V{' +' + str(p['volts_tol_pct']) + ' %' if p.get('volts_tol_pct') else ''}, {p['breaker_a']} A, {'/'.join(map(str, p['hz']))} Hz"))
    r.append(("Mass (system)", f"{m['physical']['mass_kg']} kg [{m['physical']['mass_kg'] * 2.2046:.0f} lb]"))
    r.append(("Footprint (published)", f"{m['physical']['footprint_mm'][0]:.0f} x {m['physical']['footprint_mm'][1]:.0f} [{m['physical']['footprint_mm'][0] / IN:.0f} x {m['physical']['footprint_mm'][1] / IN:.0f}]"))
    return r


def sheet(mid):
    m = json.load(open(os.path.join(ROOT, "specs", f"{mid}.json")))
    asm = import_step(os.path.join(ROOT, "cad", "out", mid, f"{mid}-ASM.step"))
    bb = asm.bounding_box(); c = ((bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, (bb.min.Z + bb.max.Z) / 2)
    D = 20000
    vf = view(asm, (c[0], c[1] - D, c[2]), (0, 0, 1), c)
    vs = view(asm, (c[0] + D, c[1], c[2]), (0, 0, 1), c)
    vt = view(asm, (c[0], c[1], c[2] + D), (0, 1, 0), c)
    vi = view(asm, (c[0] - D * 0.6, c[1] - D * 0.75, c[2] + D * 0.55), (0, 0, 1), c)
    dx, dy, dz = bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z
    area_w, area_h = W - 20 - 168, H - 20 - 20
    s = next(k for k in SCALES if (dx + dy) / k + 70 <= area_w and (dz + dy) / k + 70 <= area_h)
    fx = 10 + 30 + dx / s / 2; fy = 10 + 18 + dz / s / 2
    sx = fx + dx / s / 2 + 38 + dy / s / 2
    ty_ = fy + dz / s / 2 + 34 + dy / s / 2
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">',
           f'<rect x="0" y="0" width="{W}" height="{H}" fill="#fff"/>',
           f'<rect x="10" y="10" width="{W - 20}" height="{H - 20}" fill="none" stroke="#111" stroke-width="0.7"/>']
    g, bf = draw_view(vf, fx, fy, s, "FRONT VIEW"); out.append(g)
    g, bs = draw_view(vs, sx, fy, s, "RIGHT SIDE VIEW"); out.append(g)
    g, bt = draw_view(vt, fx, ty_, s, "TOP VIEW"); out.append(g)
    # isometric in the space right of the top view
    iso_space = (bt[2] + 20, bs[3] + 16, W - 10 - 168 - 6, H - 10 - 8)
    ix0, iy0, ix1, iy1 = vi["box"]
    sw, sh = max(iso_space[2] - iso_space[0], 1), max(iso_space[3] - iso_space[1] - 14, 1)
    si = next((k for k in SCALES + [50, 60, 80, 100] if k >= s and (ix1 - ix0) / k <= sw and (iy1 - iy0) / k <= sh), 100)
    g, bi = draw_view(vi, (iso_space[0] + iso_space[2]) / 2, (iso_space[1] + iso_space[3]) / 2 - 6, si, f"ISOMETRIC (1:{si:.0f}, reference)"); out.append(g)
    # overall dimensions
    out.append(hdim(bf[0], bf[2], bf[3], bf[3] + 16, dx))
    out.append(vdim(bf[1], bf[3], bf[0], bf[0] - 12, dz))
    out.append(hdim(bs[0], bs[2], bs[3], bs[3] + 16, dy))
    # right column: spec table
    x0 = W - 10 - 168; out.append(f'<line x1="{x0}" y1="10" x2="{x0}" y2="{H - 10}" stroke="#111" stroke-width="0.5"/>')
    y = 20; out.append(text(f"{m['make'].upper()} {m['model']} - DIGITAL TWIN", x0 + 4, y, 5, bold=True))
    y += 7; out.append(text("General arrangement and published envelope", x0 + 4, y, TXT))
    y += 8; out.append(text("PUBLISHED SPECIFICATION  mm [in]", x0 + 4, y, 4, bold=True)); y += 2
    for k, v in spec_rows(m):
        y += 6.2
        out.append(f'<line x1="{x0 + 3}" y1="{y + 1.8:.2f}" x2="{W - 13}" y2="{y + 1.8:.2f}" stroke="#bbb" stroke-width="0.2"/>')
        out.append(text(k, x0 + 4, y, TXT)); out.append(text(v, W - 14, y, TXT, "end"))
    y += 9
    notes = ["NOTES",
             "1. All dimensions mm [inches]. Overall dimensions include",
             "   the operator console and cabinet as modelled.",
             "2. Travels, table, clearances and kinematics are the",
             "   maker's published values (sources below); * = assumed",
             "   until measured on the shop machine.",
             "3. CONCEPT grade: castings, covers and drives are styled",
             "   to the published envelope. Part detail drawings for the",
             "   rebuild set follow the shop measurement survey.",
             "4. Machine coordinates: each axis homes to + end of travel.",
             "SOURCES"]
    for i, n in enumerate(notes):
        out.append(text(n, x0 + 4, y + i * 5.2, TXT, bold=(n in ("NOTES", "SOURCES"))))
    y += len(notes) * 5.2
    for sname in m["sources"]:
        t = sname["title"]
        import textwrap
        for chunk in textwrap.wrap(t, 60):
            out.append(text(chunk, x0 + 4, y, TXT)); y += 4.6
    # title block
    tb_y = H - 10 - 58
    out.append(f'<rect x="{x0}" y="{tb_y}" width="168" height="58" fill="none" stroke="#111" stroke-width="0.5"/>')
    rows = [("COMPANY", branding.COMPANY), ("DRAWN", branding.DRAWN_BY),
            ("TITLE", f"{m['model']} DIGITAL TWIN - GENERAL ARRANGEMENT"),
            ("DWG NO", f"TS-{m['model'].replace(' ', '')}-GA-001"), ("REV / GRADE", "A / CONCEPT"),
            ("SCALE / SHEET", f"1:{s} on A2 / 1 of 1"), ("UNITS", "mm [in]  -  third-angle projection")]
    for i, (k, v) in enumerate(rows):
        yy = tb_y + 7 + i * 7.6
        out.append(text(k, x0 + 4, yy, TXT, bold=True)); out.append(text(v, x0 + 40, yy, TXT))
        if i: out.append(f'<line x1="{x0}" y1="{yy - 5.4:.2f}" x2="{W - 10}" y2="{yy - 5.4:.2f}" stroke="#111" stroke-width="0.25"/>')
    out.append(text(branding.FOOTER, W / 2, H - 3.6, TXT, "middle", fill="#333"))
    out.append("</svg>")
    svg = "\n".join(out)
    assert not branding.check_branding(svg.replace(branding.FOOTER, "")), branding.check_branding(svg)
    p = os.path.join(HERE, f"{mid}_GA.svg"); open(p, "w").write(svg)
    return p, s


if __name__ == "__main__":
    import cairosvg, fitz
    ids = sys.argv[1:] or ["tm-440", "tm-1100mx", "tm-24r", "tm-8l", "tm-1300pl"]
    pdfs = []
    for mid in ids:
        p, s = sheet(mid)
        pdf = p.replace(".svg", ".pdf"); cairosvg.svg2pdf(url=p, write_to=pdf); pdfs.append(pdf)
        print(mid, "1:%d" % s, p)
    doc = fitz.open()
    for p in pdfs: doc.insert_pdf(fitz.open(p))
    branding.pdf_metadata(doc, "Shop machine digital twins - general arrangement set")
    doc.save(os.path.join(HERE, "shop-twins-GA-set.pdf"))
