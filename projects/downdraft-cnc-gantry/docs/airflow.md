# DDT-38 airflow and static pressure

The design point is 3500 cfm [1.65 m³/s] through 4 cartridges of 180 ft² each, with a 10 HP direct-drive plug fan (backward-curved, 13.5 in wheel, 3504 rpm).

| Item | Value |
|---|---|
| Grille area (4 perforated plates) | 25.8 ft² |
| Face velocity at 3500 cfm | 135 fpm |
| Air-to-media ratio | 4.9 : 1 (cartridge rule of thumb for metal dust: 4-6 : 1) |
| Plenum velocity | 2964 fpm |

## Static pressure budget (in w.c.)

| Element | Clean | At change-out |
|---|---|---|
| Grille + baffles | 0.35 | 0.35 |
| Cartridges | 1.20 | 4.00 |
| Clean plenum (velocity + turns) | 0.97 | 0.97 |
| Inlet cone | 0.25 | 0.25 |
| After-filter | 0.45 | 1.00 |
| Discharge | 0.20 | 0.20 |
| **Total** | **3.4** | **6.8** |

## Operating points on the fan curve

The fan curve comes from one catalog point (3990 cfm at 4.5 in, 3461 rpm). The other points are fan-law estimates, so get the certified curve before ordering.

| State | Flow | Static | Face velocity |
|---|---|---|---|
| Clean filters | about 4000 cfm | 4.5 in | about 155 fpm |
| Change-out (6.8 in system at 3500) | about 3200 cfm | 5.7 in | about 124 fpm |

Face velocity stays above 100 fpm even at change-out, which suits grinding and sanding dust. Change the cartridges when the plenum gauge reads 4 in w.c. across the filters, or when the face velocity measured at 25 mm above the plates drops under 110 fpm.

## Survey

Items 21-22 on DDT-S01 measure the user's own table: plenum static pressure and a 9-point face velocity reading. Compare them with the numbers above before you trust the rebuild's fan choice.
