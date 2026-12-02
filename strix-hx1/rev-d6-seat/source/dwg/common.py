"""Shared constants for the Strix HX-1 rev D chassis drawing set (title block, revision, index)."""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
sys.path.insert(0, WORK)
OUT = os.environ.get("HX_OUT", os.path.join(WORK, "out"))
DRAW = os.path.join(OUT, "drawings")
CACHE = os.path.join(OUT, ".dwgcache")
INDEX_DIR = os.path.join(CACHE, "index")
for d in (DRAW, CACHE, INDEX_DIR):
    os.makedirs(d, exist_ok=True)


def _src_hash():
    h = hashlib.sha1()
    for f in ("chassis_params.py", "chassis_model.py", "hx1_params.py", "hx1_model.py", "seat_d6/seat_model.py"):
        h.update(open(os.path.join(WORK, f), "rb").read())
    return h.hexdigest()[:8].upper()


SRC_HASH = _src_hash()
DATE = datetime.date.today().isoformat()
REV = "D.6" if os.environ.get("HX_REV", "D5") >= "D6" else "D"
PROJECT = "STRIX HX-1"
COMPANY = "CREW-RATED RACING CHASSIS"
SUBTITLE = "single-seat H2-electric racing eVTOL"
TOOL = "NERO Design Studios"
STATUS = ("DESIGN REVISION D.6 - " if REV == "D.6" else "DESIGN REVISION D - ") + "ENGINEERING RELEASE FOR PROTOTYPE BUILD AND TEST. NOT FLIGHT CLEARED UNTIL THE TEST PLAN IS COMPLETE."
REVNOTES = {}


def register(number, title, pdf, pages, lines, pngs):
    json.dump({"number": number, "title": title, "file": os.path.basename(pdf), "pages": pages, "parts": sorted(set(lines)),
               "previews": [os.path.basename(p) for p in pngs]},
              open(os.path.join(INDEX_DIR, number + ".json"), "w"), indent=1)


def inch(mm, dec=3):
    return f"{mm / 25.4:.{dec}f}"


def fmt(mm, dec=1):
    return "%.*f [%.3f]" % (dec, mm, mm / 25.4)
