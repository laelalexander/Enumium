"""Machine definitions for the five shop Tormach machines, from Tormach's published specifications.

Every number keeps its published value (usually inches/IPM) and the source it came from; the JSON written
next to this file is in SI-ish shop units (mm, mm/min, mm/s^2, kW, kg) for the twin and the shop software.
Anything not published is marked "assumed": true with the reason, to be replaced by a measurement or the
machine's nameplate.
"""
import json, os

IN = 25.4
HERE = os.path.dirname(os.path.abspath(__file__))

SRC = {
    "kin": ("Tormach knowledge base, Machine Kinematics (Max Feed, Travel Limits, Accelerations)",
            "https://tormach.atlassian.net/wiki/spaces/IMK/pages/3352756231/Machine+Kinematics+Max+Feed+Travel+Limits+Accelerations"),
    "440": ("Tormach knowledge base, PCNC 440 machine specifications", "https://knowledgebase.tormach.com/pcnc-440/machine-specifications"),
    "440m": ("Tormach 440M CNC milling machine spec sheet (11/26), supplied by the user", "https://tormach.com/440m"),
    "440m_cert": ("Tormach TD10886 440M certificate of inspection (1026A), supplied by the user", "https://tormach.com/440m"),
    "1100mx": ("Tormach knowledge base, 1100MX machine specifications",
               "https://tormach.atlassian.net/wiki/spaces/1100MX/pages/3659694082/1100MX+Machine+Specifications"),
    "1100mx_tech": ("Tormach 1100MX technical specifications", "https://tormach.com/support/mill/1100mx-technical-specifications"),
    "24r": ("Tormach knowledge base, 24R machine specifications", "https://knowledgebase.tormach.com/24r/machine-specifications"),
    "8l": ("Tormach knowledge base, 8L machine specifications", "https://knowledgebase.tormach.com/8l/machine-specifications"),
    "1300pl": ("Tormach 1300PL plasma table technical specifications",
               "https://tormach.com/support/plasma/1300pl-plasma-table-technical-specifications"),
}


def axis(name, travel_in, ipm, accel_in_s2, drive, src, home="max", kind="linear", **extra):
    a = {"name": name, "kind": kind, "travel_mm": round(travel_in * IN, 2), "min_mm": 0.0,
         "max_mm": round(travel_in * IN, 2), "home": home, "vmax_mm_min": round(ipm * IN, 1),
         "accel_mm_s2": round(accel_in_s2 * IN, 1), "drive": drive,
         "published": {"travel_in": travel_in, "max_ipm": ipm, "accel_in_s2": accel_in_s2}, "source": src}
    a.update(extra)
    return a


def src(*keys):
    return [{"id": k, "title": SRC[k][0], "url": SRC[k][1]} for k in keys]


MACHINES = [
 {
  "id": "tm-440", "make": "Tormach", "model": "PCNC 440MX", "model_year": 2024, "model_source": "owner 2026-12-07", "family": "mill", "asset_tag": None, "serial": None,
  "axes": [axis("X", 10, 240, 15, {"type": "ball screw", "motor": "stepper"}, "440m", accel_assumed=True),
           axis("Y", 6.25, 240, 15, {"type": "ball screw", "motor": "stepper"}, "440m", accel_assumed=True),
           axis("Z", 10, 240, 15, {"type": "ball screw", "motor": "stepper"}, "440m", accel_assumed=True,
                note="Acceleration not published for the 440M; PCNC 440 value (15 in/s^2) used until measured.")],
  "spindle": {"kind": "milling", "taper": "TTS / R8", "power_kw": 1.1, "drive": "Poly-V belt, belt-change ranges",
              "ranges": [{"name": "low", "min_rpm": 300, "max_rpm": 4500}, {"name": "high", "min_rpm": 650, "max_rpm": 10000}],
              "ranges_assumed": True, "ranges_note": "440M spec sheet gives 10,000 rpm max only; belt ranges taken from the PCNC 440 until read off the machine.",
              "reversible": True, "rigid_tap": False, "source": "440m"},
  "work": {"table_mm": [457.2, 160.0], "t_slots": {"count": 3, "width_mm": 9.5, "centres_mm": 50}, "max_table_load_kg": 68,
           "spindle_nose_to_table_max_mm": 355, "spindle_nose_to_table_min_mm": 101, "spindle_to_column_mm": 165.1,
           "assumed_fields": ["spindle_to_column_mm"], "source": "440m",
           "note": "Spindle centre to column from the PCNC 440 (not on the 440M sheet)."},
  "tooling": {"changer": {"type": "ATC", "pockets": 8, "pn": "35900"}, "power_drawbar": {"pn": "35927"},
              "tool_table_size": 1000, "assumed": False, "source": "order",
              "note": "From the owner's PCNC 440 Premium Package order (2026-12-07): 8-pocket ATC 35900 with power drawbar 35927."},
  "coolant": {"flood": True, "mist": False, "kit": "35719", "source": "order",
              "note": "Flood coolant kit 35719 on the order; mist not ordered."},
  "options": {"enclosure": "51469", "door_switch": "38825", "stand": "51497", "chip_pan": "51499",
              "fourth_axis": {"name": "microARC 4, 100 mm", "pn": ["38412", "38712"]},
              "usb_mcode_io": "32616", "controller": "50848", "probe": "passive probe", "cam": "SprutCAM 16",
              "source": "order", "note": "Probing and workholding lines on the order still to be itemised against the machine."},
  "accuracy": {"source": "440M certificate of inspection TD10886 (1026A), factory tolerances",
               "repeatability_mm": 0.02, "lost_motion_mm": {"X": 0.03, "Y": 0.03, "Z": 0.04},
               "spindle_runout_mm": {"at_face": 0.02, "at_100mm": 0.03}, "xy_squareness_mm_per_200": 0.04,
               "spindle_to_table_perp_mm_per_200": 0.04, "table_load_displacement_mm": 0.04},
  "power": {"phase": 1, "volts": 115, "breaker_a": 15, "hz": [50, 60], "plug": "NEMA 5-15P", "source": "440m"},
  "physical": {"footprint_mm": [1066.8, 914.4], "height_mm": 2083, "mass_kg": 410, "source": "440m",
               "construction": "cast iron frame and table, hand-scraped hydrodynamic ways, PTFE-filled acetal way surfaces, solid Y way cover, Z bellows"},
  "order": {"package": "PCNC 440 Premium Package With ATC", "order_total_usd": 85296.85, "order_total_covers": "whole order: 2x ZA6 starter, AF50, PCNC 440", "source": "owner order list 2026-12-07",
            "model_to_confirm": False,
            "note": "Owner 2026-12-07: the shop's mill is a PCNC 440MX, 2024 model year, bought as the PCNC 440 Premium Package (SKU 37236). Tormach's public pages list PCNC 440 and 440M but no '440MX', so the nameplate is to be read in the survey. Twin geometry is PCNC 440; 440M sheet values (axes, mass, certificate TD10886) are kept, marked to check against the nameplate."},
  "controller": {"original": "Tormach PathPilot (not used or copied)", "twin": "NERO ShopCtl twin controller"},
  "sources": src("440m", "440m_cert"),
 },
 {
  "id": "tm-1100mx", "make": "Tormach", "model": "1100MX", "family": "mill", "asset_tag": None, "serial": None,
  "axes": [axis("X", 18, 300, 30, {"type": "ball screw", "motor": "servo"}, "kin"),
           axis("Y", 11, 300, 30, {"type": "ball screw", "motor": "servo"}, "kin"),
           axis("Z", 16.25, 230, 19.1, {"type": "ball screw", "motor": "servo"}, "kin")],
  "spindle": {"kind": "milling", "taper": "BT30", "power_kw": 1.5, "drive": "Poly-V belt, two pulley ranges",
              "ranges": [{"name": "low", "min_rpm": 70, "max_rpm": 2000}, {"name": "high", "min_rpm": 250, "max_rpm": 10000}],
              "reversible": True, "rigid_tap": True, "source": "1100mx"},
  "work": {"table_mm": [863.6, 241.3], "t_slots": {"count": 3, "width_mm": 15.88}, "max_table_load_kg": 227,
           "spindle_nose_to_table_max_mm": 457.2, "spindle_to_column_mm": 279.4, "source": "1100mx",
           "note": "One Tormach page gives 17.25 in (438 mm) nose-to-table; the KB page gives 18 in. Measure."},
  "tooling": {"changer": None, "tool_table_size": 1000, "holders": "BT30 (BT30 Operator's Kit, inch)",
              "note": "No ATC on the order: tools are changed by hand at the spindle."},
  "coolant": {"flood": True, "mist": False, "pump": "33128 (1/8 HP) in coolant tank assembly 37530", "note": "Owner confirmed 2026-12-07: flood coolant pump fitted (stand coolant tank rolls in under the chip-tray drain, UM10586 p303-307). Smart Cool mist not ordered."},
  "enclosure": {"fitted": True, "part": "39044"},
  "reference_envelope": {
      "source": "Tormach footprint drawing 37998 rev A (1100M machine footprint, same frame as 1100MX), supplied by the user; envelope numbers only",
      "overall_width_mm": 1753, "overall_depth_mm": 1422, "overall_height_mm": 2438, "head_cover_top_mm": 2057,
      "with_service_width_mm": 2261, "with_service_depth_mm": 1702, "service_clearance_rear_mm": 508, "service_clearance_side_mm": 508,
      "control_arm_swing_r_mm": 864,
      "scaled_from_drawing": {"enclosure_top_mm": 1905, "enclosure_floor_mm": 792, "stand_top_mm": 653, "stand_width_mm": 960,
                              "enclosure_depth_mm": 1200, "note": "approximate, scaled off the 1:16 sheet; confirm in the survey"}},
  "order": {"package": "1100MX Standard Package", "ordered": "2026-12-05", "items": [
      ["39314", "1100MX Mill"], ["39287", "1100MX Machine Owner's Kit"], ["39129", "1100M / 1100MX Stand"],
      ["39377", "1100MX Chip Tray"], ["39044", "1100MX Enclosure Kit"], ["38953", "Manual Oil Pump"],
      ["31446", "Lifting Bar Kit"], ["39293", "BT30 Operator's Kit (Inch)"], ["51718", "PathPilot Controller"],
      ["50382", "PathPilot Controller VESA Mount"], ["35575", "Touch Screen Kit"], ["38722", "Waterproof Mouse"],
      ["38437", "Waterproof Mini-Keyboard"], ["30616", "Jog Shuttle Controller"], ["38791", "Controller Arm"]]},
  "accuracy": {"resolution_mm": 0.00254, "positional_mm_per_ft": 0.033, "ballscrew_mm_per_ft": 0.0152, "source": "1100mx"},
  "power": {"phase": 1, "volts": 230, "breaker_a": 20, "hz": [50, 60], "plug": "NEMA 6-20P", "source": "1100mx_tech"},
  "physical": {"footprint_mm": [1752.6, 1435.1], "height_mm": 2438.4, "mass_kg": 726, "mass_with_atc_kg": 840, "source": "1100mx_tech"},
  "fourth_axis": {"fitted": False, "note": "Not on the order."},
  "controller": {"original": "Tormach PathPilot (not used or copied)", "twin": "NERO ShopCtl twin controller"},
  "sources": src("kin", "1100mx", "1100mx_tech"),
 },
 {
  "id": "tm-24r", "make": "Tormach", "model": "24R", "family": "router", "asset_tag": None, "serial": None,
  "axes": [axis("X", 24.75, 200, 60, {"type": "ball screw 16 mm", "motor": "stepper"}, "kin"),
           axis("Y", 55.75, 200, 60, {"type": "ball screw 16 mm", "motor": "stepper"}, "kin"),
           axis("Z", 6.7, 200, 15, {"type": "ball screw 16 mm", "motor": "stepper"}, "kin")],
  "spindle": {"kind": "router electrospindle", "taper": "ER20 collet", "power_kw": 1.5, "drive": "direct, liquid cooled",
              "ranges": [{"name": "single", "min_rpm": 10000, "max_rpm": 24000}], "reversible": True, "rigid_tap": False, "source": "24r"},
  "work": {"table_mm": [678.2, 1651.0], "table_type": "integrated vacuum table", "gantry_clearance_mm": 154, "source": "24r",
           "spindle_nose_to_table_max_mm": 200, "assumed_fields": ["spindle_nose_to_table_max_mm"],
           "note": "Nose-to-table at Z home is not published; 200 mm assumed (Z travel 170 mm + 30 mm). Measure."},
  "tooling": {"changer": None, "tool_table_size": 1000, "tool_setter": {"fitted": True, "part": "50388", "type": "electronic tool setter"},
              "note": "No ATC (Pro package; the dust hose ordered is the non-ATC version)."},
  "dust_collection": {"fitted": True, "part": "50395", "type": "1 HP dust collector, 30 micron bag", "hose": "3 in ID x 5 m (50396)"},
  "software": ["Aspire (31962)"],
  "order": {"package": "24R CNC Router Pro Package", "ordered": "2026-12-05", "items": [
      ["39300", "24R CNC Router"], ["39534", "24R Machine Owner's Kit"], ["No-Upgrade", "Standard height adjustable machine foot"],
      ["50395", "1HP Dust Collector with 30 micron bag filter"], ["50396", "Dust Collection Hose 3 in ID x 5 m (not for ATC)"],
      ["51718", "PathPilot Controller"], ["35575", "Touch Screen Kit"], ["38722", "Waterproof Mouse"], ["38437", "Waterproof Mini-Keyboard"],
      ["38791", "Controller Arm"], ["50382", "PathPilot Controller VESA Mount"], ["30616", "Jog Shuttle Controller"],
      ["50388", "Electronic Tool Setter for 24R"], ["50462", "Storm Vacuum Pump for 24R"], ["50463", "Storm Vacuum System Canister Filter"],
      ["50464", "Storm Vacuum Adapter Kit for 24R"], ["51069", "Gasket, 5/16 in vacuum neoprene foam, 20 ft"],
      ["50470", "24R Starter Cutting Tool Kit by Amana Tools"], ["31962", "Aspire"]]},
  "accuracy": {"resolution_mm": 0.00635, "ballscrew_mm_per_300mm": 0.05, "repeatability_mm": 0.0254, "source": "24r"},
  "power": {"phase": 1, "volts": 115, "breaker_a": 15, "hz": [50, 60], "source": "24r"},
  "physical": {"footprint_mm": [1803.4, 990.6], "height_mm": 1955.8, "mass_kg": 408, "source": "24r",
               "construction": "cast iron base, welded steel stand, aluminum gantry bridge and supports"},
  "reference_envelope": {
      "source": "Tormach footprint drawing 39300 rev A (24R machine footprint) and 24R spec sheet (02/25), supplied by the user; envelope numbers only",
      "overall_length_mm": 1810, "body_width_mm": 870, "width_with_frame_mm": 890, "width_with_x_motor_mm": 990,
      "overall_height_mm": 1900, "service_clearance_mm": {"left": 710, "right": 300, "front": 1220},
      "scaled_from_drawing": {"table_top_mm": 978, "stand_width_mm": 686, "note": "approximate, scaled off the 1:17 sheet; confirm in the survey"}},
  "spindle_cooling": {"type": "water-cooled electrospindle, chiller included", "source": "24R spec sheet 02/25"},
  "dust_shoe": {"fitted": True, "note": "included with the machine (spec sheet 02/25)"},
  "vacuum": {"fitted": True, "pump": "Storm Vacuum Pump for 24R (50462) with canister filter (50463) and adapter kit (50464)"},
  "controller": {"original": "Tormach PathPilot (not used or copied)", "twin": "NERO ShopCtl twin controller"},
  "sources": src("kin", "24r"),
 },
 {
  "id": "tm-8l", "make": "Tormach", "model": "8L", "family": "lathe", "asset_tag": None, "serial": None,
  "axes": [axis("X", 4.5, 150, 30, {"type": "ball screw", "motor": "stepper", "assumed": True}, "kin", home="max",
                min_mm=-5.0, max_mm=round(4.5 * IN - 5, 2), note="X is tool-tip radius from the spindle axis (-5 mm lets tools cross centre). The KB spec page says 10 in, the kinematics table 4.5 in; 4.5 in used. Measure."),
           axis("Z", 10, 150, 30, {"type": "ball screw", "motor": "stepper", "assumed": True}, "kin", home="max")],
  "spindle": {"kind": "lathe headstock", "bore_mm": 25.4, "power_kw": None, "power_note": "Read from motor nameplate",
              "ranges": [{"name": "low", "min_rpm": 180, "max_rpm": 2500}, {"name": "high", "min_rpm": 350, "max_rpm": 5000}],
              "reversible": True, "css": True, "source": "8l"},
  "work": {"swing_over_bed_mm": 203.2, "swing_over_carriage_mm": 101.6, "max_length_with_tailstock_mm": 254,
           "table_mm": [190.5, 101.6], "source": "8l"},
  "tailstock": {"taper": "MT2", "quill_dia_mm": 22.86, "quill_travel_mm": 55.88, "source": "8l"},
  "tooling": {"changer": None, "kind": "0XA quick-change tool post (0XA Tool Holder Kit for 8L, 50929)", "tool_table_size": 99,
              "kit": "Deluxe Professional Lathe Tool Kit (37177)"},
  "coolant": {"flood": True, "tank_l": 23, "kit": "8L Machine Stand Coolant kit (50931)", "source": "8l"},
  "order": {"package": "8L Premium Package", "ordered": "2026-12-05", "items": [
      ["37900", "8L Lathe (package base)"], ["50520", "8L Lathe Stand"], ["50816", "8L Lathe Machine Owners Kit"],
      ["50926", "8L Lathe PathPilot Operator Console"], ["38437", "Waterproof Mini-Keyboard"], ["38722", "Waterproof Mouse"],
      ["37177", "Deluxe Professional Lathe Tool Kit"], ["50929", "0XA Tool Holder Kit for 8L"], ["50931", "8L Machine Stand Coolant kit"]]},
  "power": {"phase": 1, "volts": 115, "breaker_a": 15, "hz": [50, 60], "source": "8l"},
  "physical": {"footprint_mm": [1066.8, 914.4], "height_mm": 1320.8, "mass_kg": 272, "source": "8l",
               "note": "KB lists height as 52 in (1.8 m); the inch figure is used."},
  "program": {"diameter_mode": True},
  "controller": {"original": "Tormach PathPilot (not used or copied)", "twin": "NERO ShopCtl twin controller"},
  "sources": src("kin", "8l"),
 },
 {
  "id": "tm-1300pl", "make": "Tormach", "model": "1300PL", "family": "plasma", "asset_tag": None, "serial": None,
  "axes": [axis("X", 48.5, 1000, 30, {"type": "rack, planetary gearbox", "motor": "servo"}, "1300pl",
                rapid_mm_min=round(1200 * IN, 1), note="Kinematics table gives 1200 IPM; spec sheet 1000 IPM cut max."),
           axis("Y", 50, 1000, 30, {"type": "5 mm HTD belt", "motor": "servo"}, "1300pl", rapid_mm_min=round(1200 * IN, 1)),
           axis("Z", 3.9, 120, 30, {"type": "lead screw (floating head)", "motor": "NEMA 23 stepper"}, "1300pl",
                note="Kinematics table gives Z 90 IPM; spec sheet 120 IPM.")],
  "torch": {"sources": ["Hypertherm Powermax45 XP", "Powermax65 SYNC", "Powermax85 SYNC", "Powermax105 SYNC"],
            "fitted": None, "assumed": False, "dry_run": True, "note": "Table only: confirmed by the owner 2026-12-05 that no plasma cutter is fitted (none on the order). The twin runs plasma programs as dry runs (motion and torch logic, no arc). Sources listed are the ones the table supports.", "thc": "digital, velocity locking", "floating_head": True,
            "breakaway": True, "air_psi": [90, 120], "air_cfm": 6.7, "source": "1300pl"},
  "order": {"package": "1300PL Standard Package", "ordered": "2026-12-05", "items": [
      ["50000", "1300PL Plasma Table"], ["50727", "1300PL Owner's Kit"], ["39708", "Leveling Caster Kit, 1000 kg"],
      ["51718", "PathPilot Controller"], ["35575", "Touch Screen Kit"], ["38437", "Waterproof Mini-Keyboard"], ["38722", "Waterproof Mouse"],
      ["30616", "Jog Shuttle Controller"], ["38791", "Controller Arm"], ["50382", "PathPilot Controller VESA Mount"]]},
  "casters": {"fitted": True, "part": "39708"},
  "work": {"table_mm": [1300, 1300], "table_type": "water table", "water_l": 223, "max_material_kg": 340, "source": "1300pl"},
  "accuracy": {"resolution_mm": 0.0127, "repeatability_mm": 0.0254, "positional_mm_per_300mm": 0.13, "source": "1300pl"},
  "power": {"phase": 1, "volts": 240, "volts_tol_pct": 10, "breaker_a": 20, "hz": [50, 60], "source": "owner", "note": "Owner-supplied rating 2026-12-05: 240 VAC +10 %, 20 A, 50/60 Hz."},
  "physical": {"footprint_mm": [1981.2, 1778.0], "height_mm": 1397, "mass_kg": 559, "source": "1300pl"},
  "controller": {"original": "Tormach PathPilot (not used or copied)", "twin": "NERO ShopCtl twin controller"},
  "sources": src("kin", "1300pl"),
 },
]

if __name__ == "__main__":
    for m in MACHINES:
        with open(os.path.join(HERE, m["id"] + ".json"), "w") as f:
            json.dump(m, f, indent=1)
    with open(os.path.join(HERE, "shop.json"), "w") as f:
        json.dump({"shop": "Main shop", "machines": [m["id"] for m in MACHINES]}, f, indent=1)
    sim_data = os.path.join(HERE, "..", "sim", "data"); os.makedirs(sim_data, exist_ok=True)
    with open(os.path.join(sim_data, "machines.json"), "w") as f:
        json.dump({"machines": MACHINES}, f, indent=1)
    print("wrote", len(MACHINES))
