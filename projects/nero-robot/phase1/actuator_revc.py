"""Rev C actuator family (20 kg payload class) on the rev B.1 template.

    python actuator_revc.py            # writes out-revc/<size>/ parts (STEP + STL) and family_revc.json

Adds the parts rev C needs: CSG-17 sets, RI50 and RI115 frameless motors. Values marked VERIFY come from the
catalog tables as read, not vendor STEP. NA-XXL (RI115 + in-house cycloid CY-21) has no cycloid stage drawn yet:
it is built here on the CSG-32 strain-wave stage as its body stand-in, so the motor, bearings and housings are real
but the reducer section is replaced in the cycloid design step.
"""
import json
import sys
from pathlib import Path

import actuator as A
from actuator import Spec

A.GEARS[17] = dict(cs_od=60.0, cs_w=12.0, cs_pcd=54.0, cs_n=12, cs_m=3, cs_hole=3.5, cs_tq=2.0,    # VERIFY
                   fs_pcd=20.0, fs_n=6, fs_m=4, fs_tq=5.4, fs_boss_z=23.0, cup_od=45.0,
                   boss_hole=10.0, wg_bore=8.0, wg_od=42.0, wg_z0=-3.5, wg_z1=8.0, mass=0.15)
A.MOTORS["RI50"] = dict(od=54.0, length=20.0, rotor_id=22.0, stator_id=34.0, mass=0.181)            # VERIFY
A.MOTORS["RI115"] = dict(od=115.0, length=30.0, rotor_id=74.0, stator_id=92.0, mass=1.108)         # VERIFY
A.KEY[8] = (3, 1.8)
A.TAP[2] = 1.6; A.CLEAR[2] = 2.4; A.HEAD_D[2] = 3.8; A.HEAD_H[2] = 2.0

A.OUT = Path(__file__).resolve().parent / "out-revc"
A.SPECS.clear()
A.SPECS.update({
    "NA-XS": Spec("NA-XS", "wrist x2, forearm roll, neck x2 (per side and head, x8)", "RI50", 14, 100, "CRBS 508", "6800", "6802",
                  2.5, mount_m=4, out_m=4, ring_m=2.5, lip_t=4.0, clamp_t=2.0, mount_t=5.0),
    "NA-S": Spec("NA-S", "shoulder yaw, elbow, waist yaw, hip yaw (x7)", "RI60", 17, 100, "CRBS 508", "6800", "6802",
                 2.5, mount_m=4, out_m=4, ring_m=2.5, lip_t=4.5, clamp_t=2.0, mount_t=5.0),
    "NA-M": Spec("NA-M", "shoulder pitch, shoulder roll (x4)", "RI80", 20, 100, "CRBS 608", "6802", "6804",
                 3.0, mount_m=4, out_m=4, ring_m=2.5, lip_t=5.0, clamp_t=2.0, mount_t=5.0),
    "NA-L": Spec("NA-L", "hip roll, ankle (2 per leg) (x6)", "RI80", 25, 50, "CRBS 708", "6802", "6804",
                 3.0, lip_t=5.0, clamp_t=2.5, genuine_hd=True),
    "NA-XL": Spec("NA-XL", "waist roll+pitch pair (x2)", "RI80", 25, 100, "CRBS 708", "6802", "6804",
                  3.0, lip_t=5.0, clamp_t=2.5, genuine_hd=True),
    "NA-XXL": Spec("NA-XXL", "hip pitch, knee (x4) - body on CSG-32 stand-in until the CY-21 stage is drawn", "RI115", 32, 50,
                   "CRBS 1008", "6803", "6805", 4.0, genuine_hd=True),
})

def cutaway(size="NA-L"):
    """Quarter cut-away meshes of one size (every machined and bought part), for the cut-away render."""
    from build123d import Box, Location
    parts, env, s = A.build(size, write=False)
    d = A.OUT / size.lower() / "cut"
    d.mkdir(parents=True, exist_ok=True)
    big = Box(400, 400, 400).moved(Location((200, -200, 0)))      # removes the x>0, y<0 quarter
    for pn, p in list(parts.items()) + [(f"{size}-env_{k}", v) for k, v in env.items()]:
        c = p - big
        A.export_stl(c, str(d / f"{pn}.stl"), tolerance=0.03, angular_tolerance=0.15)
    return d

if __name__ == "__main__" and sys.argv[1:2] == ["--cutaway"]:
    print(cutaway(sys.argv[2] if len(sys.argv) > 2 else "NA-L"))
elif __name__ == "__main__":
    fam = {}
    for n in sys.argv[1:] or list(A.SPECS):
        parts, env, s = A.build(n)
        fam[n] = dict(total_kg=s["total_mass_kg"], length=s["length_mm"], od=s["body_od_mm"], mount_od=s["mount_od_mm"],
                      valid=all(r["valid"] for r in s["custom_parts"]))
        # bought parts as meshes too, for the renders
        d = A.OUT / n.lower()
        for k, p in env.items():
            A.export_stl(p, str(d / f"{n}-env_{k}.stl"), tolerance=0.05, angular_tolerance=0.2)
        print(n, fam[n], flush=True)
    (A.OUT / "family_revc.json").write_text(json.dumps(fam, indent=2))
