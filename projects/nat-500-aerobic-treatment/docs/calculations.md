# NAT-500 calculations, rev A

Preliminary engineering for the prototype. The concrete results need a licensed Professional Engineer's review and seal before tanks are sold. Biology and air are predictions; only the 26-week test decides.

29 checks, 0 failing. Source: `design/params.py`.

## Volumes

| Item | Result | Limit or basis | |
|---|---|---|---|
| Trash / anoxic compartment | 761 gal (2879 L) | ≥ 300 gal and ≥ daily flow, OAC 252:641-10-2(b)(1)(B) | OK |
| Aeration compartment | 623 gal (2360 L), 30 h at rated flow | engineered |  |
| Clarifier, net of hopper fill | 357 gal (1351 L) | engineered |  |
| Pump tank to inlet invert | 1311 gal | ≥ 2 x daily flow = 1,000 gal, 10-2(b)(4)(B) | OK |
| Pump tank between pump-off and half full | 524 gal | ≥ one full day (500 gal), so night-only spraying never trips the half-full alarm | OK |
| Liquid depth | 61 in and 60 in | 36 to 78 in, 7-4(d) | OK |
| Air space, trash compartment | 9.0 in | ≥ 8 in, 7-4(d) | OK |
| Trash outlet tee leg | 30 % of liquid depth | 20 to 40 %, 10-2(b)(1)(D) | OK |
| Inlet tee leg | 12 in | ≥ 6 in, 10-2(b)(1)(D) | OK |

## Biology at the hardest NSF influent (300 mg/L BOD5, 350 mg/L TSS, 70 mg/L TKN)

| Item | Result | Limit or basis | |
|---|---|---|---|
| BOD5 load | 0.568 kg/d (1.25 lb/d) | Oklahoma aerobic limit 2.5 lb/d, 10-1 | OK |
| Carrier volume and area | 0.83 m³ (29 ft³), 413 m² | 35 % fill, 500 m²/m³ |  |
| BOD load on carriers (no denitrification credit) | 0.96 g/m²·d | nitrification stops near 5; keep ≤ 1.5 (published MBBR data) | OK |
| Nitrogen load on carriers | 0.27 g N/m²·d | calculated rate 0.53 at 15 °C, 0.38 at 10 °C, DO 4 mg/L | OK |
| Total nitrogen removal, predicted | 64 % | NSF/ANSI 245 needs > 50 %; recycle 3 x flow, 85 % overall efficiency assumed | OK |
| Alkalinity used at 60 mg/L N oxidised | 292 mg/L as CaCO₃ | NSF only guarantees > 175 mg/L. See the risk register |  |
| Sludge stored in trash compartment after 34 weeks | 50 % of volume at maximum-strength influent, 27 % at typical | no pump-out is allowed during the test; keep ≤ 60 % | OK |

## Air

| Item | Result | Limit or basis | |
|---|---|---|---|
| Oxygen demand, average / evening peak | 0.86 / 1.29 kg O₂/d | 1.4 x BOD + 4.57 x N, less denitrification credit; peak 1.5 x |  |
| Standard oxygen needed at peak | 3.41 kg/d | field factor 0.38 (alpha 0.65, 25 °C, DO 3 mg/L, 1,000 ft) |  |
| Oxygen delivered | 4.71 kg/d | 140 L/min at 8.4 % transfer (6 %/m, assumed; get the maker's curve) | OK |
| Pump pressure needed | 2.64 psi | HP-150 gives 150 L/min at 2.9 psi | OK |
| Air per disc | 1.24 scfm | SSI AFD270 range 0 to 7 scfm, design 1.5 to 3; low flux raises transfer |  |
| Mixing air per floor area | 5.4 m³/m²·h | ≥ 4 to roll carriers (rule of thumb; prove in the pilot) | OK |
| Energy | 3.6 kWh/d | 150 W continuous |  |

## Clarifier and recycle

| Item | Result | Limit or basis | |
|---|---|---|---|
| Surface overflow, average / 3-hour peak | 40 / 112 gpd/ft² | ≤ 200 average, ≤ 400 peak (small-plant practice) | OK |
| Recycle, both airlifts | 3.94 L/min (1.04 gpm) | 3 x rated flow, set with needle valves |  |
| Velocity through the media screen | 3.0 mm/s | ≤ 15 mm/s, 36 % open area | OK |
| Hopper valley angle | 51° | ≥ 50° so sludge slides | OK |

## Concrete (24 in cover, saturated soil and groundwater to grade, tank empty)

| Item | Result | Limit or basis | |
|---|---|---|---|
| Lateral pressure, top / floor | 11.6 / 39.5 kPa | 100 lb/ft³ equivalent fluid (conservative assumption) |  |
| End wall, 60 in span: factored moment | 6.8 kN·m/m | capacity 10.6 kN·m/m, #4 at 8 in each way, centred | OK |
| End wall, 60 in span: factored shear | 35 kN/m | capacity 37 kN/m | OK |
| Side wall, 48 in span: factored moment | 5.1 kN·m/m | capacity 10.6 kN·m/m, #4 at 8 in each way, centred | OK |
| Side wall, 48 in span: factored shear | 28 kN/m | capacity 37 kN/m | OK |
| Partition, one side full, other empty | 2.1 kN·m/m | capacity 10.6 | OK |
| Top slab, one-way across 60 in | 13.3 kN·m/m | capacity 21.5, bottom steel #4 at 8 in; partitions ignored | OK |
| Floor, uplift with tank empty | 4.1 kN·m/m | capacity 10.9 | OK |
| PT-1300 side wall, 87 in span | 10.4 kN·m/m | capacity 17.6, #4 at 6 in each way | OK |
| PT-1300 side wall: factored shear | 40 kN/m | capacity 46 kN/m | OK |

## Weight and flotation

| Item | Result | Limit or basis | |
|---|---|---|---|
| NAT-500 body / slab | 7,264 kg (16,014 lb) / 1,525 kg (3,362 lb) | calculated; steel adds about 2 % |  |
| NAT-500 flotation safety, EMPTY, water at grade, 12 in cover | 1.21 | ≥ 1.10, soil wedge friction ignored | OK |
| PT-1300 body / slab | 5,511 kg (12,149 lb) / 1,208 kg (2,663 lb) | calculated; steel adds about 2 % |  |
| PT-1300 flotation safety, EMPTY, water at grade, 12 in cover | 1.22 | ≥ 1.10, soil wedge friction ignored | OK |
