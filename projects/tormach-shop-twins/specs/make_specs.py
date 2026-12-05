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
  "id": "tm-440", "make": "Tormach", "model": "PCNC 440", "family": "mill", "asset_tag": None, "serial": None,
  "axes": [axis("X", 10, 135, 15, {"type": "ball screw", "motor": "stepper"}, "kin"),
           axis("Y", 6.25, 135, 15, {"type": "ball screw", "motor": "stepper"}, "kin"),
           axis("Z", 10, 110, 15, {"type": "ball screw", "motor": "stepper"}, "kin")],
  "spindle": {"kind": "milling", "taper": "R8", "power_kw": 0.56, "drive": "Poly-V belt, two pulley ranges",
              "ranges": [{"name": "low", "min_rpm": 300, "max_rpm": 4500}, {"name": "high", "min_rpm": 650, "max_rpm": 10000}],
              "reversible": True, "rigid_tap": False, "source": "440"},
  "work": {"table_mm": [457.2, 160.0], "t_slots": {"count": 3, "width_mm": 9.53}, "max_table_load_kg": 68,
           "spindle_nose_to_table_max_mm": 304.8, "spindle_to_column_mm": 165.1, "source": "440"},
  "tooling": {"changer": None, "tool_table_size": 1000, "assumed": True,
              "note": "Manual tool change with Tormach Tooling System assumed until the user confirms options."},
  "coolant": {"flood": True, "mist": True, "assumed": True},
  "accuracy": {"resolution_mm": 0.00254, "positional_mm_per_254mm": 0.0406, "source": "440"},
  "power": {"phase": 1, "volts": 115, "breaker_a": 15, "hz": [50, 60], "source": "440"},
  "physical": {"footprint_mm": [1066.8, 914.4], "height_mm": 1828.8, "mass_kg": 272, "source": "440"},
  "controller": {"original": "Tormach PathPilot (not used or copied)", "twin": "NERO ShopCtl twin controller"},
  "sources": src("kin", "440"),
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
  "tooling": {"changer": {"type": "carousel ATC", "pockets": 10, "assumed": True,
                          "note": "ATC listed as an option; pocket count assumed until the user confirms."}, "tool_table_size": 1000},
  "coolant": {"flood": True, "mist": True, "note": "Smart Cool option", "assumed": True},
  "accuracy": {"resolution_mm": 0.00254, "positional_mm_per_ft": 0.033, "ballscrew_mm_per_ft": 0.0152, "source": "1100mx"},
  "power": {"phase": 1, "volts": 230, "breaker_a": 20, "hz": [50, 60], "plug": "NEMA 6-20P", "source": "1100mx_tech"},
  "physical": {"footprint_mm": [1752.6, 1435.1], "height_mm": 2438.4, "mass_kg": 726, "mass_with_atc_kg": 840, "source": "1100mx_tech"},
  "fourth_axis": {"fitted": False, "assumed": True, "note": "4th axis is an option; set fitted=true if present."},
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
  "tooling": {"changer": None, "tool_table_size": 1000, "assumed": True,
              "note": "Tormach sells an ATC for the 24R; assumed not fitted until the user confirms."},
  "accuracy": {"resolution_mm": 0.00635, "ballscrew_mm_per_300mm": 0.05, "repeatability_mm": 0.0254, "source": "24r"},
  "power": {"phase": 1, "volts": 115, "breaker_a": 15, "hz": [50, 60], "source": "24r"},
  "physical": {"footprint_mm": [1803.4, 990.6], "height_mm": 1955.8, "mass_kg": 408, "source": "24r",
               "construction": "cast iron base, welded steel stand, aluminum gantry bridge and supports"},
  "vacuum": {"fitted": True, "assumed": True},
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
  "tooling": {"changer": None, "kind": "gang plate / quick-change tool post", "assumed": True, "tool_table_size": 99},
  "coolant": {"flood": True, "tank_l": 23, "source": "8l"},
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
            "fitted": "Powermax45 XP", "assumed": True, "thc": "digital, velocity locking", "floating_head": True,
            "breakaway": True, "air_psi": [90, 120], "air_cfm": 6.7, "source": "1300pl"},
  "work": {"table_mm": [1300, 1300], "table_type": "water table", "water_l": 223, "max_material_kg": 340, "source": "1300pl"},
  "accuracy": {"resolution_mm": 0.0127, "repeatability_mm": 0.0254, "positional_mm_per_300mm": 0.13, "source": "1300pl"},
  "power": {"phase": 1, "volts": 230, "breaker_a": 20, "hz": [50, 60], "source": "1300pl"},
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
