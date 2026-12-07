"""Nero Machine Logic profile for the DCG-38 gantry (and the DDT-38 table as its dust/fume system), in the same shapes as the
NML data files (sim/data/machines.json entry, sim/data/machine-functions.json entry, sim/models/<id>/rig.json).
The NML project adopts these files; this project never edits NML code.

  python nml/make_profile.py   -> nml/machines.dcg-38.json, nml/machine-functions.dcg-38.json, sim/models/dcg-38/rig.json, sim/models/dcg-38/tool.glb
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "design")]
import build123d as bd  # noqa: E402
import params as P  # noqa: E402
import gantry as G  # noqa: E402

by = {p.pn: p for p in G.PARTS}
gc = P.gantry_calcs()
sp = by["DCG-B10"].placed()[0].bounding_box()
NOSE_Z = sp.min.Z                         # spindle nose in the modelled head position
X_MIN = by["DCG-101"].place[0][0][0] + 30.0 + P.GANTRY_W / 2
X_MODEL = G.GX0 - X_MIN                    # how far along X the model sits
Z_SOFT_MIN = max(0.0, (P.CNC_BED_Z + 5.0) - NOSE_Z)   # keep the collet nut 5 mm above the slats
NOSE_TO_BED_ZMAX = NOSE_Z + P.Z_TRAVEL - P.CNC_BED_Z

machine = {
    "id": "dcg-38", "make": "Noitavonne (in house)", "model": "DCG-38 router gantry on DDT-38 downdraft table", "family": "router",
    "asset_tag": None, "serial": None,
    "axes": [
        {"name": "X", "kind": "linear", "travel_mm": round(gc["x_travel"], 1), "min_mm": 0.0, "max_mm": round(gc["x_travel"], 1), "home": "min",
         "vmax_mm_min": 15000.0, "accel_mm_s2": 1500.0, "gantry_joints": ["X1", "X2"], "squaring": "home switches B1/B2, per-joint offsets",
         "drive": {"type": "rack and pinion m1.5 z20 + 3:1 HTD 5M", "motor": "closed-loop stepper NEMA 34 x2", "mm_per_rev": round(3.14159265 * 30.0 / 3, 3)},
         "source": "dcg-38 design (gantry_calcs)"},
        {"name": "Y", "kind": "linear", "travel_mm": gc["y_travel"], "min_mm": 0.0, "max_mm": gc["y_travel"], "home": "max",
         "vmax_mm_min": 15000.0, "accel_mm_s2": 1500.0, "drive": {"type": "rack and pinion m1.5 z20 + 3:1 HTD 5M", "motor": "closed-loop stepper NEMA 34"},
         "source": "dcg-38 design"},
        {"name": "Z", "kind": "linear", "travel_mm": gc["z_travel"], "min_mm": round(Z_SOFT_MIN, 1), "max_mm": gc["z_travel"], "home": "max",
         "vmax_mm_min": 5000.0, "accel_mm_s2": 800.0, "drive": {"type": "ball screw SFU1605 direct", "motor": "closed-loop stepper NEMA 23", "mm_per_rev": 5.0},
         "note": f"Z soft min {Z_SOFT_MIN:.0f} mm above full travel keeps the collet nut 5 mm above the slat bed.", "source": "dcg-38 design"},
    ],
    "spindle": {"kind": "router electrospindle", "taper": "ER20 collet", "power_kw": P.SPINDLE["kw"], "drive": "Hitachi WJ200-022SF VFD, 0-10 V from the 7I96S, water cooled",
                "ranges": [{"name": "single", "min_rpm": P.SPINDLE["rpm_min"], "max_rpm": P.SPINDLE["rpm_max"]}], "reversible": False, "rigid_tap": False,
                "source": "DCG-B10 / DCG-E03"},
    "work": {"table_mm": [round(gc["x_travel"]), round(gc["y_travel"])], "table_type": "aluminium slat bed over the downdraft grille (lift off for plain downdraft work)",
             "bed_top_z_mm": P.CNC_BED_Z, "spindle_nose_to_table_max_mm": round(NOSE_TO_BED_ZMAX, 1), "source": "dcg-38 design"},
    "tooling": {"changer": None, "tool_table_size": 200, "tool_setter": {"fitted": True, "part": "B6 (NO contact on IN7)", "type": "fixed tool length setter"}},
    "dust_collection": {"fitted": True, "part": "DDT-38", "type": "the downdraft table itself (10 HP, 3500 cfm, 4 cartridges)",
                        "interlock": "spindle runs only with the downdraft running (IN6); M-code pulses OUT3 to start the blower"},
    "power": {"supply": "240 V 1-ph 60 Hz 30 A (gantry) + 460 V 3-ph 11.8 A (table)", "drawings": ["DCG-E01", "DDT-E01"]},
    "physical": {"footprint_mm": [round(P.OVERALL_L), 1300], "mass_kg_calc": None},
    "controller": {"board": "Mesa 7I96S (Ethernet)", "core": "LinuxCNC real-time core under Nero Machine Logic",
                   "io": {"IN0": "home X1", "IN1": "home X2", "IN2": "home Y", "IN3": "home Z", "IN4": "safety chain OK (PNOZ Y32)", "IN5": "VFD OK",
                          "IN6": "downdraft running", "IN7": "tool setter", "IN8": "drivers OK", "IN9": "spindle coolant flow", "IN10": "spare (probe)",
                          "OUT0": "spindle run (VFD FW)", "OUT1": "spindle coolant pump", "OUT2": "drivers enable", "OUT3": "downdraft start pulse",
                          "OUT4": "spare", "OUT5": "spare", "PWM0/SPINDLE": "spindle speed 0-10 V",
                          "STEP0": "X1", "STEP1": "X2", "STEP2": "Y", "STEP3": "Z"}},
}

functions = {
    "spindle": {"at_speed_pct": 95, "at_speed_timeout_s": 8, "belt_change": False,
                "fault_inputs": ["vfd_ok", "spindle_coolant_flow", "downdraft_running"], "warm_up": "6000 rpm 2 min, 12000 rpm 2 min, 18000 rpm 1 min (bearing warm-up)",
                "assumed": True},
    "coolant": None,
    "dust": {"fitted": True, "units": ["DDT-38 downdraft table"], "auto_with_spindle": True, "off_delay_s": 30,
             "outputs": {"start_pulse": "OUT3"}, "feedback": "IN6", "note": "The table's STOP button always wins; the gantry can only start it.", "assumed": False},
    "atc": {"fitted": False},
    "tool_setter": {"fitted": True, "input": "IN7"},
    "probe": {"fitted": False, "input": "IN10 (spare)"},
    "safety": {"chain": ["estop (PNOZ s4, 2 channel)", "drives (alarm chain IN8)", "vfd (IN5, safe stop GS1/GS2)", "downdraft (IN6)", "spindle coolant (IN9)"],
               "enclosure_interlock": False, "assumed": False, "drawing": "DCG-E03"},
    "calibration": {"backlash_mm": {"X": 0.0, "Y": 0.0, "Z": 0.0}, "screw_comp": None, "squareness_um_per_100mm": {"XY": 0},
                    "gantry_square": "X1/X2 home offsets from a 3-4-5 or diagonal check", "ets_height_mm": None, "assumed": True},
    "lubrication": {"kind": "grease", "oil": "lithium NLGI 2 (HIWIN G05 class) for rails and blocks; rack and pinion: dry PTFE spray",
                    "schedule": [{"what": "linear rail blocks (12)", "every_days": 90, "amount": "0.3 cm3 per block"},
                                 {"what": "racks and pinions", "every_days": 30, "amount": "wipe clean, light PTFE spray"},
                                 {"what": "Z ball screw", "every_days": 90, "amount": "a few pumps at the nut"}],
                    "how": "Grease blocks through their nipples every 3 months; keep the racks clean and dry-lubed (dust from the bed).", "assumed": True},
    "services": {"air": None, "water": "spindle coolant loop: 10 L tank, 24 V pump, flow switch", "power_switch": "Q0 on the gantry enclosure + table starter",
                 "warm_up": "spindle warm-up cycle, then start the downdraft", "assumed": True},
}

rig = {
    "machine_id": "dcg-38", "pose": "generic", "units": "mm", "gltf": "glTF 2.0 binary, metres, Y-up (standard); multiply by 1000 for the mm frame below (Z-up)",
    "table_top_z": P.CNC_BED_Z,
    "groups": [
        {"name": "frame", "file": "frame.glb", "axis": None},
        {"name": "gantry", "file": "gantry.glb", "axis": "X", "sign": 1, "zero": "pos", "model_pos_mm": round(X_MODEL, 1)},
        {"name": "carriage", "file": "carriage.glb", "axis": "Y", "sign": 1, "zero": "mid", "rides_on": "gantry"},
        {"name": "head", "file": "head.glb", "axis": "Z", "sign": 1, "zero": "pos", "model_pos_mm": 0.0, "rides_on": "carriage"},
        {"name": "tool", "file": "tool.glb", "axis": "Z", "sign": 1, "zero": "pos", "model_pos_mm": 0.0, "at_nose": round(NOSE_Z, 1), "spins": True, "rides_on": "carriage"},
    ],
    "tool_z_at_home": round(NOSE_Z + P.Z_TRAVEL, 1),
    "spindle_axis": [round((sp.min.X + sp.max.X) / 2, 1), round((sp.min.Y + sp.max.Y) / 2, 1)],
    "grade": "ENGINEERED (in-house design; the table's own dimensions are survey items, DDT-S01)",
}


def tool_glb(path):
    nut = bd.Cylinder(17.5, 20, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX))
    cut = bd.Cylinder(3.0, 45, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX)).moved(bd.Location((0, 0, -20)))
    c = bd.Compound(children=[nut, cut]).moved(bd.Location((rig["spindle_axis"][0], rig["spindle_axis"][1], NOSE_Z)))
    bd.export_gltf(c, str(path), binary=True)


if __name__ == "__main__":
    (HERE / "machines.dcg-38.json").write_text(json.dumps(machine, indent=1, ensure_ascii=False))
    (HERE / "machine-functions.dcg-38.json").write_text(json.dumps(functions, indent=1, ensure_ascii=False))
    d = ROOT / "sim" / "models" / "dcg-38"
    (d / "rig.json").write_text(json.dumps(rig, indent=1))
    tool_glb(d / "tool.glb")
    print("nose", round(NOSE_Z, 1), "x model", round(X_MODEL, 1), "z soft min", round(Z_SOFT_MIN, 1), "nose-to-bed at Z max", round(NOSE_TO_BED_ZMAX, 1))
    man_p = ROOT / "sim" / "models" / "manifest.json"
    man = json.loads(man_p.read_text())
    man["dcg-38"]["files"]["tool.glb"] = (d / "tool.glb").stat().st_size
    man["dcg-38"]["total_bytes"] = sum(man["dcg-38"]["files"].values())
    man_p.write_text(json.dumps(man, indent=1))
