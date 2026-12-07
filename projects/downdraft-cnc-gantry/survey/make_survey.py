"""Survey of the user's own Diversi-Tech DOWNDRAFT 3x8 EO (ser 11684-0809-1118) before cutting metal.

Every value the maker does not publish and that the rebuild or the gantry depends on is a TO MEASURE line here, with the value the
build set uses today. Fill in the MEASURED column, then update design/params.py and re-run the build.

  python survey/make_survey.py   -> survey/DDT-38-survey.pdf (+ .csv to fill in)
"""
import csv
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "design")]
import cairosvg  # noqa: E402
import fitz  # noqa: E402
import mechsheet as ms  # noqa: E402
import branding as B  # noqa: E402
import params as P  # noqa: E402


def mi(v):
    return f"{v:.0f} [{v / 25.4:.2f}]"


ITEMS = [
    # (group, item, how, build value)
    ("ENVELOPE", "Overall length incl. blower box", "Tape at floor level, left end of blower box to right end panel", mi(P.OVERALL_L)),
    ("ENVELOPE", "Top box length x depth", "Outside of the top-box rim", f"{mi(P.TOP_L)} x {mi(P.TOP_D)}"),
    ("ENVELOPE", "Work surface height", "Floor to top of the perforated plates, 4 corners", mi(P.WORK_Z)),
    ("ENVELOPE", "Hood top height", "Floor to top of the back hood", mi(P.HOOD_Z)),
    ("ENVELOPE", "Hood wing: front vertical edge height and flat top depth", "From the deck; flat top measured from the back face", f"{mi(P.WING_FRONT_H)} / {mi(P.WING_TOP_D)}"),
    ("ENVELOPE", "Blower box width x height", "Outside", f"{mi(P.BLOWER_W)} x {mi(P.BLOWER_TOP_Z)}"),
    ("ENVELOPE", "Cabinet front and back faces from the top-box front edge", "Plumb line from the rim", f"{mi(P.CAB_Y0)} / {mi(P.CAB_Y1)}"),
    ("TOP", "Perforated plate: count, size, thickness, hole size and pitch", "Lift one plate, calipers on 5 holes", f"4 x {P.PLATE_W:.0f} x {P.PLATE_D:.0f} x 4.76, Ø12.7 @ 17.46"),
    ("TOP", "Plate support ledges: width and height below the rim", "Calipers", "20 bearing, ledge at work height - 4.76"),
    ("TOP", "Baffle / spark trays under the plates: count and spacing", "Photo + tape", "4 trays"),
    ("TOP", "Centre divider rail: width and position", "Tape from the left end", "at 1232"),
    ("FILTERS", "Cartridge part number, OD x ID x length, flange", "Read the label; calipers", "12.75 x 8.38 x 16 in, 14.25 x 16 flange"),
    ("FILTERS", "Cartridges per bay and mounting (yoke, tie rod, knob)", "Open both doors; photo", "build: 2 per bay (4)"),
    ("FILTERS", "Tube-sheet height above the floor", "Tape through the door", mi(P.TUBESHEET_Z)),
    ("FILTERS", "Door opening w x h and sill height", "Tape", f"{P.DOOR['w']:.0f} x {P.DOOR['h']:.0f}"),
    ("FILTERS", "Door gasket section and latch type", "Photo; calipers", "EPDM 1/2 x 1/4 in, 2 latches"),
    ("BLOWER", "Fan nameplate: maker, model, size, rpm, arrangement", "Remove the top cover, photo the label", "Twin City BCPL-135 class"),
    ("BLOWER", "Wheel diameter and inlet cone diameter", "Tape across the wheel; calipers", f"{P.BLOWER['wheel_d']:.0f}"),
    ("BLOWER", "Motor nameplate: frame, FLA, service factor, mounting (C-face?)", "Photo", "215TC, FLA 11.9 A"),
    ("BLOWER", "After-filter size and grade", "Read the frame label", "24 x 24 x 12 MERV 14 + mesh"),
    ("BLOWER", "Static pressure at the plenum, clean and with today's filters", "Manometer port on the plenum, blower on", f"{P.airflow()['sp_clean_in']:.1f} in w.c. clean (design)"),
    ("BLOWER", "Face velocity over the grille (9 points)", "Vane anemometer 25 mm above the plates", f"{P.airflow()['face_fpm']:.0f} fpm (design)"),
    ("ELECTRICAL", "Starter: brand, contactor and overload part numbers, overload setting", "Open the starter box (power locked out)", "3RT2025 + 3RV2021 set 12.5 A (build)"),
    ("ELECTRICAL", "Control transformer VA and taps", "Label", "150 VA 480/120 (build)"),
    ("ELECTRICAL", "Supply: breaker size at the shop panel, cable size, distance", "Shop panel schedule", "20 A Class J (build)"),
    ("ELECTRICAL", "Spare 240 V 1-ph 30 A circuit near the table for the gantry", "Shop panel", "required for DCG-38"),
    ("FRAME", "Caster make/size, how many, plate bolt pattern", "Read the caster; calipers", "Albion 16 series 5 x 2, 10 off"),
    ("FRAME", "Lifting angles: position and hole size", "Tape; calipers", "-"),
    ("GANTRY FIT", "Free space in front of and behind the top box for the gantry beams", "Tape from the rim to the nearest obstruction", ">= 120 front and back"),
    ("GANTRY FIT", "Top-box rim flatness along the front and back (for the beam brackets)", "String line or straightedge + feelers at 300 pitch", "within 3 (brackets shim)"),
    ("GANTRY FIT", "Floor flatness under the casters", "Level / laser", "-"),
    ("GANTRY FIT", "Wall / column clearance at both ends for X over-travel and the drag chain", "Tape", ">= 400 right end"),
]


def build():
    rows = [[i + 1, g, it, how, val, "", ""] for i, (g, it, how, val) in enumerate(ITEMS)]
    with open(HERE / "DDT-38-survey.csv", "w", newline="") as f:
        c = csv.writer(f)
        c.writerow(["#", "group", "item", "how to measure", "value the build uses", "MEASURED", "by / date"])
        c.writerows(rows)
    S = ms.Sheet(title="SURVEY - USER'S DOWNDRAFT 3x8 EO", number="DDT-S01", project="DDT-38 downdraft table · built in house · rev A",
                 material="-", finish="-", mass="-", qty="1", sheet="1 of 1", date="2026-12-07", scale="NONE", status="TO MEASURE")
    S.text(80, 120, f"Table: Diversi-Tech DOWNDRAFT 3x8 EO, serial {P.NAMEPLATE['serial']}, built {P.NAMEPLATE['mfg_date']}, "
           f"{P.NAMEPLATE['motor_hp']} HP {P.NAMEPLATE['volts']} V 3-ph, {P.NAMEPLATE['max_amps']} A max, {P.NAMEPLATE['control_volts']} V control.", fs=17)
    S.text(80, 148, "Fill the MEASURED column in mm [in]. Lock out the starter before opening the panel or the blower box. Photograph every label.", fs=17)
    cols = [("#", 44), ("GROUP", 130), ("ITEM", 560), ("HOW", 560), ("BUILD VALUE", 420), ("MEASURED", 300), ("BY / DATE", 150)]
    S.table(80, 190, cols, [[r[0], r[1], r[2], r[3], r[4], "", ""] for r in rows], title="TO MEASURE", fs=15, rh=42)
    svg = S.svg()
    assert not B.check_branding(svg)
    (HERE / "DDT-S01.svg").write_text(svg)
    cairosvg.svg2pdf(bytestring=svg.encode(), write_to=str(HERE / "DDT-38-survey.pdf"))
    doc = fitz.open(str(HERE / "DDT-38-survey.pdf"))
    B.pdf_metadata(doc, "DDT-38 survey")
    doc.saveIncr()
    print(len(rows), "survey items")


if __name__ == "__main__":
    build()
