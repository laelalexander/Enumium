"""Build the complete HX-1 rev D chassis drawing set and the merged PDF; checks the customer-facing branding."""
import glob
import os
import sys

import fitz

import common as C
import branding as BR


def main(skip_parts=False):
    import sheets_parts
    import sheets_more
    if not skip_parts:
        sheets_parts.make_all()
        sheets_more.run()
        import sheets_tooling
        sheets_tooling.run()
    import importlib
    import kit
    importlib.reload(kit)
    import sheets_special as S
    importlib.reload(S)
    import assembly_guide as AG
    importlib.reload(AG)
    for f in (S.ga, S.cockpit, S.sections, S.assembly, S.loads, AG.main, S.cover):
        f()
    merge_sets()


def _num(p):
    return int(os.path.basename(p)[5:8])


def merge_sets():
    """Three merged PDFs: chassis + chassis tooling (HX-D-000..199), lifting surfaces + wing tooling (HX-D-200..299),
    and the whole vehicle (cover index first). Every page is checked for the customer-facing branding rules."""
    pdfs = sorted(glob.glob(os.path.join(C.DRAW, "HX-D-*.pdf")))
    sets = [("HX-1D_chassis-drawing-set.pdf", "STRIX HX-1 REV D chassis + tooling drawing set", [p for p in pdfs if _num(p) < 200]),
            ("HX-1D_wings-drawing-set.pdf", "STRIX HX-1 REV D.2 lifting surfaces + tooling drawing set", [p for p in pdfs if 200 <= _num(p) < 300]),
            ("HX-1D_exterior-styling-drawing-set.pdf", "STRIX HX-1 REV D.3 exterior styling, bodywork + tooling drawing set",
             [p for p in pdfs if 300 <= _num(p) < 400]),
            ("HX-1D_vehicle-drawing-set.pdf", "STRIX HX-1 REV D.3 vehicle drawing set", pdfs)]
    for fn, title, lst in sets:
        doc = fitz.open()
        bad = []
        for p in lst:
            with fitz.open(p) as d:
                for page in d:
                    bad += [(os.path.basename(p), w) for w in BR.FORBIDDEN if w.lower() in page.get_text().lower()]
                doc.insert_pdf(d)
        BR.pdf_metadata(doc, title)
        out = os.path.join(C.DRAW, fn)
        doc.save(out, deflate=True, garbage=3)
        print("set:", out, len(doc), "pages; branding problems:", bad)


if __name__ == "__main__":
    main("--skip-parts" in sys.argv)
