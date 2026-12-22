"""Draw every rev B sheet, check text size and branding, merge the PDF.   python3 drawings/build_all.py"""
import re
from concurrent.futures import ProcessPoolExecutor
from kit import *
import tanks as t, internals as i, molds as m, elec as e
import branding as B
def pdf(n):
    import cairosvg
    cairosvg.svg2png(url=str(OUT/f"{n}.svg"), write_to=f"/tmp/vb/{n}.png", output_width=2000) if pathlib.Path("/tmp/vb").exists() else None
    return n, cairosvg.svg2pdf(url=str(OUT/f"{n}.svg"))
if __name__ == "__main__":
    for p in OUT.glob("*.svg"): p.unlink()
    for f in (t.ga, t.process, t.body, t.laminate, t.drilling, t.domes, t.cone_s, t.beams, i.pipes, i.screen, i.air, i.airlift, i.anchor, i.install, i.pedestal, i.plate, i.itp, e.schematic, e.panel, m.body_mold, m.dome_mold, m.cone_mold, m.jig): f()
    t.cover([("FG-000", "COVER, INDEX AND DESIGN BASIS")]+INDEX); names = ["FG-000"]+[n for n, _ in INDEX]
    for k, n in enumerate(names):
        q = OUT/f"{n}.svg"; s = q.read_text().replace("ARCH D · 1 of 1", f"ARCH D · {k+1} of {len(names)}"); q.write_text(s)
        small = {float(x) for x in re.findall(r'font-size="([\d.]+)"', s) if float(x)*25.4/96 < 3.4}; bad = B.check_branding(re.sub(r"<image[^>]*>|<[^>]+>", " ", s)); c = re.findall(r">([^<]*…)<", s)
        if small or bad or c: print("CHECK", n, small, bad, c)
    import pymupdf
    doc = pymupdf.open()
    with ProcessPoolExecutor(4) as ex:
        for n, b in ex.map(pdf, names): doc.insert_pdf(pymupdf.open("pdf", b))
    doc.set_toc([[1, f"{n} {tt}", k+1] for k, (n, tt) in enumerate([("FG-000", "COVER")]+INDEX)]); B.pdf_metadata(doc, "NAT-500 aerobic treatment system, fiberglass, drawing set rev B"); doc.save(str(ROOT/"drawings/NAT-500-rev-B-drawing-set.pdf"), garbage=4, deflate=True); print(len(names), "sheets")
