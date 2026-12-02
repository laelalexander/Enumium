"""RECARO RS-G-type FIA full bucket (bought part, replaces the moulded seat ST-C53): geometry taken from the
customer-supplied RECARO dimension drawing (side + front views, mm). The side profile is traced in the drawing's
own frame (1 px = 1.017 mm after the 918 mm H-point-to-top and 297 mm mount-pitch dimensions were used to scale it)
and transformed to the seat frame: a = forward, b = up, origin at the H-point, base mounting plane horizontal.
Every [verify] value must be checked on the delivered seat (first-article check FA-S1) before the brackets are cut."""
import math
import numpy as np

# ---------------------------------------------------------------- drawing scale and frame
PX = 918.0 / 903.0                 # mm per traced px (918 dimension = 903 px; 297 pitch = 293 px -> 1.014, agree to 0.3 %)
H_IMG = (398.0, 850.0)             # H-point mark in the traced image (x right = rearward, y down)
RAIL = np.array([680.0, 45.0]) / math.hypot(680.0, 45.0)   # base plane direction in the image (3.8 deg rear-down)
UP = np.array([RAIL[1], -RAIL[0]])
REF_TILT = math.degrees(math.atan2(45.0, 680.0))            # 3.8 deg: base-plane slope in the drawing's reference attitude

# side silhouette (image px), clockwise from the cushion front lip
_SIL = [(40, 800), (42, 830), (60, 895), (100, 945), (100, 958), (300, 972), (520, 990), (600, 985), (625, 880),
        (690, 700), (725, 560), (745, 470), (745, 300), (735, 180), (722, 110), (700, 88), (680, 88), (668, 100),
        (665, 200), (655, 280), (630, 360), (600, 430), (575, 500), (540, 580), (500, 640), (470, 690), (455, 740),
        (455, 800), (470, 830), (400, 815), (330, 778), (240, 768), (150, 772), (90, 785)]
# occupant contact line (seat back surface at the spine, then the cushion surface)
_CONTACT = [(675, 110), (650, 300), (600, 470), (530, 620), (470, 760), (420, 835), (398, 850), (300, 845), (200, 835),
            (100, 822)]


def to_seat(pts):
    p = (np.asarray(pts, float) - H_IMG) * PX
    return np.c_[-(p @ RAIL), p @ UP]          # a forward (= image left), b up


SIL = to_seat(_SIL)
CONTACT = to_seat(_CONTACT)

# ---------------------------------------------------------------- key dimensions (drawing values, mm)
DIM = dict(back_w_outer=517.0, back_w_inner=502.0, w_at_side_mounts=539.0, w_mount_faces=511.0, base_rail_pitch_y=406.0,
           mount_pitch_x=297.0, h_to_rear_mount_x=128.0, h_to_top=918.0 - 0.0, h_to_shoulder_slot=530.0,
           cushion_len=483.0, cushion_front_to_h=362.0)
H_ABOVE_BASE = float(-to_seat([(773.0, 1005.0)])[0][1])     # [verify] H-point above the base mounting plane (~135)
TORSO_REF = 25.0                  # [verify] torso line from vertical in the drawing's reference attitude (SAE 25 deg design)
TORSO_SEAT = TORSO_REF - REF_TILT  # torso line from the seat-frame normal (base plane horizontal): 21.2 deg
SLOT = (to_seat([(715.0, 362.0)])[0])          # shoulder-belt slot centre in the seat frame (b ~ 500)
SLOT_HW = 75.0                    # [verify] slot centres +-75 from the seat centreline (FIA 8853 strap spacing)
# bottom mounting points (front/rear on each side): a = +169 / -128 from the H-point on the base plane, y +-203
MOUNTS = [(a, sy * 203.0, -H_ABOVE_BASE) for a in (297.0 - 128.0, -128.0) for sy in (1, -1)]
MASS = 4.6                         # kg [datasheet, RS-G retailer figure 4.5-4.7 kg incl. covers; weigh on receipt]
FIA = "FIA 8855-1999 (seat) [verify label + expiry year on the delivered seat]"

# plan (half-width, mm) along the seat frame b (height) for the back, and a (fwd) for the cushion: 3D envelope build
BACK_HW = [(-140, 255.0), (150, 258.5), (420, 258.5), (560, 251.0), (700, 175.0), (790, 150.0)]   # [verify] head-wing taper from the photo
CUSH_HW = [(-200, 255.0), (0, 255.5), (200, 240.0), (330, 232.5)]                                  # cushion width 465 at the front


def place(pts, H, phi_deg):
    """Seat-frame (a, b) points -> vehicle (x, z): seat rotated rearward by phi (front of the cushion rises)."""
    f = math.radians(phi_deg)
    pts = np.asarray(pts, float)
    a, b = pts[:, 0], pts[:, 1]
    return np.c_[H[0] + a * math.cos(f) - b * math.sin(f), H[1] + a * math.sin(f) + b * math.cos(f)]


def phi_for_torso(torso_deg):
    """Rearward seat rotation from base-plane-level that gives the wanted torso angle from vertical."""
    return torso_deg - TORSO_SEAT


if __name__ == "__main__":
    print("H above base %.1f, slot %s, torso_seat %.1f, ref tilt %.2f" % (H_ABOVE_BASE, SLOT.round(1), TORSO_SEAT, REF_TILT))
    print("mounts", MOUNTS)
    print("sil a range %.0f..%.0f b range %.0f..%.0f" % (SIL[:, 0].min(), SIL[:, 0].max(), SIL[:, 1].min(), SIL[:, 1].max()))
