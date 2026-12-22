# NAT-500 rev B calculations, fiberglass

Preliminary engineering. A Professional Engineer must review and seal it. Laminate strength must be proven by coupons and a full-size vacuum test. Treatment results are predictions.

40 checks, 0 failing. Source: `design/params.py`.

## Volumes

| Item | Result | Limit or basis | |
|---|---|---|---|
| Trash tank | 1,237 gal | ≥ 300 gal and ≥ 500 gal daily flow, 10-2(b)(1) | OK |
| Aeration, outside the cone | 987 gal, 47 h | engineered |  |
| Cone clarifier | 202 gal, 9.7 h | ≥ 6 h average (small-plant practice) | OK |
| Pump tank to inlet invert | 1,216 gal | ≥ 1,000 gal, twice daily flow, 10-2(b)(4) | OK |
| Pump tank, pump-off to half full | 510 gal | ≥ 500 gal, one full day | OK |
| Liquid depth | 60, 58, 59 in | 36 to 78 in, 7-4(d) | OK |
| Air space over liquid, trash tank rim | 22 in to the crown | ≥ 8 in, 7-4(d) | OK |
| Trash outlet tee leg | 30 % of depth | 20 to 40 %, 10-2(b)(1) | OK |

## Biology at 300 mg/L BOD5, 350 mg/L TSS, 70 mg/L TKN

| Item | Result | Limit or basis | |
|---|---|---|---|
| Carriers | 0.93 m³ (33 ft³), 467 m² | 25 % fill, 500 m²/m³ |  |
| BOD load on carriers | 0.85 g/m²·d | ≤ 1.5 so nitrification runs | OK |
| Nitrogen load on carriers | 0.24 g/m²·d | calculated rate 0.38 at 10 °C | OK |
| Nitrogen removal, predicted | 64 % | > 50 % for NSF/ANSI 245 | OK |
| Alkalinity used | 292 mg/L | test sewage is only guaranteed > 175 mg/L: open risk |  |
| Sludge after 34 weeks at full strength | 31 % of trash tank | ≤ 60 %, no pump-out allowed in the test | OK |
| Oxygen delivered at peak hour | 6.16 kg/d | needs 3.41; 6 % transfer per metre assumed | OK |
| Air pressure | 2.57 psi | HP-200 gives 200 L/min at 2.9 psi | OK |
| Mixing air on the open surface | 5.3 m³/m²·h | ≥ 4 to roll carriers (rule of thumb, prove in the pilot) | OK |
| Clarifier overflow, average / peak | 47 / 133 gpd/ft² | ≤ 200 / 400 | OK |
| Velocity through carrier screen | 1.8 mm/s | ≤ 15 | OK |

## Laminate, from ply data (coupon tests must confirm)

| Item | Result | Limit or basis | |
|---|---|---|---|
| Dome | 11.6 mm (0.46 in), E 9.4 GPa, tensile 121 MPa | rule of mixtures |  |
| Tank wall | 9.6 mm (0.38 in), E 9.1 GPa, tensile 117 MPa | rule of mixtures |  |
| Cone | 6.5 mm (0.26 in), E 9.1 GPa | rule of mixtures |  |
| Floor skins | 5.6 mm each over 38 mm foam | sandwich |  |

## Tank shell (24 in cover, saturated soil and water to grade, tank pumped empty)

| Item | Result | Limit or basis | |
|---|---|---|---|
| Wall buckling, 0 to 17 in | factor 4.0 (42 kPa applied) | ≥ 2.5 | OK |
| Wall buckling, 17 to 34 in | factor 4.7 (36 kPa applied) | ≥ 2.5 | OK |
| Wall buckling, 34 to 51 in | factor 5.7 (29 kPa applied) | ≥ 2.5 | OK |
| Wall buckling, 51 to 70 in | factor 6.5 (22 kPa applied) | ≥ 2.5 | OK |
| Wall hoop compression | 4.3 MPa | factor 27 on 117 MPa, ≥ 4 | OK |
| IAPMO Z1000 wall load | designed for 100 lb/ft³ fluid | standard asks 30 lb/ft³ (2013 edition, as quoted in a public submittal) | OK |
| IAPMO Z1000 thickness | thinnest tank part 0.38 in, cone 0.26 in | ≥ 0.25 in outside walls, 0.19 in inside | OK |
| Rib 1 ring stability | factor 3.4 | ≥ 2.5 | OK |
| Rib 2 ring stability | factor 4.1 | ≥ 2.5 | OK |
| Rib 3 ring stability | factor 5.0 | ≥ 2.5 | OK |
| Floor bending, water uplift on the empty tank | 13 MPa | factor 7.6 on 98 MPa, ≥ 4 | OK |
| Floor core shear | 0.30 MPa | factor 5.4, ≥ 3 | OK |
| Floor deflection | 14 mm | ≤ 33 mm (span/60) | OK |
| Dome load at the crown | 26 kPa | 24 in wet soil plus 300 lb/ft²; IAPMO Z1000 asks 500 lb/ft² (24 kPa) | OK |
| Dome buckling | factor 2.9 | ≥ 2.5 with a 0.2 knockdown for shape error | OK |
| Dome stress at the neck | 6.0 MPa | factor 20, 3 x membrane, ≥ 4 | OK |
| Rim flange ring tension from dome thrust | 10.0 MPa | factor 8 on 80 MPa, soil support ignored, ≥ 4 | OK |
| Cone skirt, emptied with aeration full | factor 19.4 | ≥ 2.5 | OK |
| Cone wall, emptied with aeration full | factor 8.6 | ≥ 2.5, equivalent cylinder | OK |
| Cone beams, cone full and aeration drained | 52 MPa | factor 4.0 on 207 MPa pultruded, ≥ 3 | OK |

## Weight and flotation (tank empty, water at grade, 12 in cover)

| Item | Result | Limit or basis | |
|---|---|---|---|
| Tank body / dome with one neck / dome with two | 292 / 75 / 80 kg (644 / 165 / 176 lb) | calculated |  |
| Uplift on one tank | 13,992 lb | water displaced |  |
| Without the anchor slab | factor 0.25 | below 1: the anchor slab is mandatory |  |
| With the 100 x 97.5 x 6 in slab | factor 1.50 | ≥ 1.2, soil friction ignored | OK |
| Load per anchor clip, at 1.5 x uplift | 6.5 kN (1,458 lb) | 12 clips, 1/2 in galvanized anchor rated ≥ 3,000 lb in the slab (check maker's table) | OK |
| Lip bending at a clip | 36 MPa | factor 3.3 on 120 MPa flexural, ≥ 2.5 | OK |
| Lip bond shear, 75 mm overlay | 0.46 MPa | factor 15 on 7 MPa secondary bond, ≥ 5 | OK |
