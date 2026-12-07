# DCG-38 gantry engineering

## Layout

The X beams are two 40 x 80 T-slot extrusions, 2456 mm long. They sit outside the grille on the table's front and rear overhang rails (DDT-110/111). The front beam rides on 7 welded brackets (DCG-100F). The rear beam sits on posts (DCG-105). Each beam carries an HGR20 rail on top and a m1.5 rack on its outer face. The bridge is an 80 x 160 T-slot extrusion. The Y carriage runs on 2 HGR20 rails with a third NEMA 34 driving rack and pinion. Z is an SFU1605 ball screw on 2 HGR15 rails, driven by a NEMA 23. A slat bed of 30 x 30 slats at 60 mm pitch (50 % open) lies on the plates and lifts off for plain downdraft work.

## Checks (`params.gantry_calcs()`)

| Check | Result |
|---|---|
| Bridge deflection, head at mid-span (cutting load + head mass) | 17 µm |
| Bridge self-weight deflection | 3 µm |
| X beam deflection between brackets | 13 µm |
| X force (1 g acceleration of the moving mass + cutting force) | 193 N |
| X pinion torque / motor torque through 3:1 | 2.9 / 1.07 N·m, so a 12 N·m motor has 5.6x margin |
| X motor speed at 15 m/min | 477 rpm (closed-loop NEMA 34 on 70 V holds torque there) |
| X resolution | 7.9 µm per count (1000-count encoder, 3:1, pinion PD 30) |
| Z motor torque needed / margin | 0.48 N·m, 3.1x on a 1.5 N·m usable rating |

## Z clearance

In the modelled head position (Z at the bottom of travel) the spindle nose is at 929 mm. That is 15 mm below the slat bed top at 944 mm. So Nero Machine Logic sets a Z soft minimum 20 mm above full travel, which keeps the collet nut 5 mm clear of the slats. With Z at the top, the nose is 165 mm above the bed. Usable stock thickness is that figure minus the tool stick-out.

## Interlock with the table

The spindle runs only when the downdraft is running. Input IN6 comes from the table's K1 aux contact through cable W20. An M-code pulses OUT3, which makes the gantry's K3 close across the table START button. The table's STOP button always wins. Drawings: DCG-E03 and DDT-E01.

## Open items

- Spindle: confirm the maker drawing before boring the DCG-407 clamp (Ø80 H7).
- VFD fuse F1: take the size from the WJ200 manual table for -022SF single-phase input.
- 7I96S input/output assignment is fixed in `nml/machines.dcg-38.json`. It matches DCG-E03.
