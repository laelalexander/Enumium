"""Draw every sheet, check text size and branding, and merge the drawing set PDF.   python drawings/build_all.py"""
import re, sys
from concurrent.futures import ProcessPoolExecutor
from kit import *
import tanks as t, internals as i, forms as f, elec as e
import branding as B
def pdf(n):
    import cairosvg
    return n, cairosvg.svg2pdf(url=str(OUT/f"{n}.svg"))
if __name__ == "__main__":
    for p in OUT.glob("*.svg"): p.unlink()
    t.ga(); t.process(); t.body(); t.rebar(); t.slab("NAT-103", P.OPEN, P.LO, t.NP, "NAT-500")
    i.hopper(); i.pipes(); i.screen(); i.air(); i.airlift(); i.install(); e.plate(); e.itp()
    t.pump_tank(); t.slab("PT-103", P.PT_OPEN, P.LPO, t.PP, "PT-1300"); e.schematic(); e.panel(); f.assembly(); f.cores(); f.jacket()
    t.index_and_cover([("NAT-000", "COVER, INDEX AND DESIGN BASIS")]+INDEX)
    names = ["NAT-000"]+[n for n, _ in INDEX]
    for k, n in enumerate(names):
        q = OUT/f"{n}.svg"; s = q.read_text().replace("ARCH D · 1 of 1", f"ARCH D · {k+1} of {len(names)}"); q.write_text(s)
        small = {float(x) for x in re.findall(r'font-size="([\d.]+)"', s) if float(x)*25.4/96 < 3.4}
        bad = B.check_branding(re.sub(r"<image[^>]*>|<[^>]+>", " ", s))
        cut_ = re.findall(r">([^<]*…)<", s)
        if small or bad or cut_: print("CHECK", n, small, bad, cut_)
    import pymupdf
    doc = pymupdf.open()
    with ProcessPoolExecutor(4) as ex:
        for n, b in ex.map(pdf, names): doc.insert_pdf(pymupdf.open("pdf", b))
    doc.set_toc([[1, f"{n} {tt}", k+1] for k, (n, tt) in enumerate([("NAT-000", "COVER")]+INDEX)])
    B.pdf_metadata(doc, "NAT-500 aerobic treatment unit, drawing set rev A"); doc.save(str(ROOT/"drawings/NAT-500-drawing-set.pdf"), garbage=4, deflate=True)
    print(len(names), "sheets")
