"""Nero Robot rev C - full-body layout at true scale (1.70 m, 72 kg, 20 kg payload class).

    python layout.py      # writes layout.json: joint centres, axes, actuator per joint, envelopes

Frame: metres, Z up, X forward, Y to the robot's left, origin on the floor between the feet.
Every joint lists its actuator from ../phase0/budget.json so the body is drawn around real parts.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = json.loads((HERE.parent / "phase0" / "budget.json").read_text())
FAM = B["family"]
JOINT_ACT = {r["joint"]: r["actuator"] for r in B["joints"]}

H = 1.70
ANKLE_Z = 0.085          # ankle axis above the floor
SHANK, THIGH = 0.41, 0.40
HIP_Y = 0.090            # hip joint to centreline (budget HIP_HALF)
KNEE_Z = ANKLE_Z + SHANK
HIP_Z = KNEE_Z + THIGH
WAIST_Z = HIP_Z + 0.115  # waist yaw / roll / pitch stack centre
SH_Z, SH_Y = 1.405, 0.19
UA, FA, HAND = 0.30, 0.26, 0.18
NECK_Z = 1.475
HEAD_C = 1.585

# real actuator CAD (phase1/actuator_revc.py): body OD, front mount flange OD, overall length
CAD = json.loads((HERE.parent / "phase1" / "out-revc" / "family_revc.json").read_text())

def act(joint):
    n = JOINT_ACT[joint]
    f = FAM[n]
    c = CAD[n]
    return dict(size=n, model=f["model"], od_mm=round(c["od"]), len_mm=round(c["length"], 1), flange_od_mm=round(c["mount_od"]),
                mass_kg=c["total_kg"], peak_Nm=f["peak"])

def side(s):
    y = s
    J = []
    # hip: yaw on top (in the pelvis), roll body behind the pitch drive on the roll axis line (the glute), pitch at the hip centre.
    # Envelopes clear each other by >= 4 mm (checked by check_clearance below).
    J.append(dict(name=f"hip yaw {'L' if s > 0 else 'R'}", at=[0, y * HIP_Y, HIP_Z + 0.108], axis=[0, 0, 1], **act("hip yaw")))
    J.append(dict(name=f"hip roll {'L' if s > 0 else 'R'}", at=[-0.119, y * HIP_Y, HIP_Z], axis=[1, 0, 0], **act("hip roll")))
    J.append(dict(name=f"hip pitch {'L' if s > 0 else 'R'}", at=[0, y * HIP_Y, HIP_Z], axis=[0, 1, 0], **act("hip pitch")))
    # knee actuator rides high in the thigh (low leg inertia) and drives the knee through a 4-bar linkage
    J.append(dict(name=f"knee {'L' if s > 0 else 'R'}", at=[-0.01, y * HIP_Y, HIP_Z - 0.165], axis=[0, 1, 0], **act("knee")))
    J.append(dict(name=f"knee joint {'L' if s > 0 else 'R'} (4-bar output)", at=[0, y * HIP_Y, KNEE_Z], axis=[0, 1, 0]))
    # two ankle actuators stacked in the calf (fore/aft room, narrow calf), push rods to the ankle cross
    for k, dz in (("A", 0.31), ("B", 0.205)):
        J.append(dict(name=f"ankle actuator {k} {'L' if s > 0 else 'R'}",
                      at=[-0.022, y * HIP_Y, ANKLE_Z + dz], axis=[0, 1, 0], **act("ankle actuator (x2 per leg)")))
    J.append(dict(name=f"ankle {'L' if s > 0 else 'R'} (passive, push rods)", at=[0, y * HIP_Y, ANKLE_Z], axis=[0, 1, 0]))
    J.append(dict(name=f"shoulder pitch {'L' if s > 0 else 'R'}", at=[0, y * (SH_Y - 0.0965), SH_Z - 0.004], axis=[0, 1, 0], **act("shoulder pitch")))
    J.append(dict(name=f"shoulder roll {'L' if s > 0 else 'R'}", at=[0, y * SH_Y, SH_Z], axis=[1, 0, 0], **act("shoulder roll")))
    J.append(dict(name=f"shoulder yaw {'L' if s > 0 else 'R'}", at=[0, y * SH_Y, SH_Z - 0.12], axis=[0, 0, 1], **act("shoulder yaw")))
    J.append(dict(name=f"elbow {'L' if s > 0 else 'R'}", at=[0, y * SH_Y, SH_Z - UA], axis=[0, 1, 0], **act("elbow")))
    # forearm stack under the elbow: roll drive, then the two wrist drives (push rods to the 2-DOF wrist)
    J.append(dict(name=f"forearm roll {'L' if s > 0 else 'R'}", at=[0, y * SH_Y, SH_Z - UA - 0.07], axis=[0, 0, 1], **act("forearm roll")))
    J.append(dict(name=f"wrist actuator A {'L' if s > 0 else 'R'}", at=[0, y * SH_Y, SH_Z - UA - 0.137], axis=[0, 1, 0], **act("wrist pitch")))
    J.append(dict(name=f"wrist actuator B {'L' if s > 0 else 'R'}", at=[0, y * SH_Y, SH_Z - UA - 0.2095], axis=[0, 1, 0], **act("wrist yaw")))
    J.append(dict(name=f"wrist {'L' if s > 0 else 'R'} (2-DOF, push rods)", at=[0, y * SH_Y, SH_Z - UA - FA], axis=[0, 1, 0]))
    return J

joints = side(1) + side(-1) + [
    dict(name="waist yaw", at=[0, 0, 1.003], axis=[0, 0, 1], **act("waist yaw")),
    # waist roll + pitch: two equal drives side by side driving a U-joint through push rods (parallel, like the ankle).
    # Both use the waist-pitch size; pitch torque = 2 drives, roll = differential.
    dict(name="waist actuator A (roll+pitch)", at=[0, 0.046, 1.089], axis=[0, 1, 0], **act("waist pitch")),
    dict(name="waist actuator B (roll+pitch)", at=[0, -0.046, 1.089], axis=[0, 1, 0], **act("waist pitch")),
    dict(name="neck yaw", at=[-0.005, 0, NECK_Z - 0.005], axis=[0, 0, 1], **act("neck yaw")),
    dict(name="neck pitch", at=[-0.01, 0, 1.537], axis=[0, 1, 0], **act("neck pitch")),
]
out = dict(
    rev="C", height_m=H, mass_kg=B["targets"]["mass_limit_kg"], payload_kg=20,
    levels=dict(ankle=ANKLE_Z, knee=KNEE_Z, hip=HIP_Z, waist=WAIST_Z, shoulder=SH_Z, neck=NECK_Z, head_centre=HEAD_C, top=H),
    lengths=dict(shank=SHANK, thigh=THIGH, upper_arm=UA, forearm=FA, hand=HAND, hip_half=HIP_Y, shoulder_half=SH_Y),
    packaging=dict(
        battery=dict(what="20S4P P45B hot-swap pack, 1.30 kWh, 72 V", box_m=[0.125, 0.15, 0.20], centre=[-0.04, 0, 1.245],
                     note="slides out of the back of the torso, dock latch; cells lie across (2 long x 5 deep x 9 high = 90 bays), 80 cells fitted + BMS; top stays under the shoulder pitch drives"),
        compute=dict(what="Jetson T5000 + carrier, ducted fan", box_m=[0.055, 0.095, 0.11], centre=[0.054, 0, 1.345]),
        head=dict(what="360 camera ring (6 cams), stereo pair, mic array, face display", centre=[0.01, 0, HEAD_C]),
    ),
    joints=joints, dof=31,
)
(HERE / "layout.json").write_text(json.dumps(out, indent=1))
def check_clearance(js, pk, gap=0.004):
    """Axis-aligned envelope check (real CAD body OD and length): every pair must clear by gap."""
    boxes = []
    for j in js:
        if "od_mm" not in j:
            continue
        r = j["od_mm"] / 2000; L = j["len_mm"] / 1000
        h = [L / 2 if abs(a) > 0.9 else r for a in j["axis"]]
        boxes.append((j["name"], [c - e for c, e in zip(j["at"], h)], [c + e for c, e in zip(j["at"], h)]))
    for k in ("battery", "compute"):
        b = pk[k]; boxes.append((k, [c - e / 2 for c, e in zip(b["centre"], b["box_m"])], [c + e / 2 for c, e in zip(b["centre"], b["box_m"])]))
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            ov = [min(a[2][k], b[2][k]) - max(a[1][k], b[1][k]) for k in range(3)]
            if min(ov) > -gap + 1e-4:
                bad.append((a[0], b[0], round(min(ov) * 1000, 1)))
    return bad

clash = check_clearance(joints, out["packaging"])
for c in clash:
    print("CLASH", c)
print(len(joints), "joint entries; hip", round(HIP_Z, 3), "knee", round(KNEE_Z, 3), "waist", round(WAIST_Z, 3))
