# PathPilot study (for our own NERO ShopCtl controller)

Purpose: learn what PathPilot does so that our controller runs the same programs and gives operators the same
functions on our Tormach machines. Rule: we study behaviour, documentation, configuration and the GPL source.
No PathPilot code goes into NERO ShopCtl; our code stays our own.

## 1. What PathPilot is

| Item | Finding | Source |
|---|---|---|
| Base | LinuxCNC (EMC2) fork. PathPilot 2 sits on LinuxCNC 2.8.0-pre. Tormach adds HAL components and a Python GUI under `~/tmc/python` and removes some modules. | LinuxCNC forum "PathPilot V2 source code"; Tormach article on bringing motion control in-house |
| Motion hardware | Real-time Linux kernel plus an FPGA motion card (33.3 MHz, about 30 ns jitter). Newer machines (770MX EtherCAT, 2026) use EtherCAT. Tormach keeps an IgH EtherLab fork on GitHub. | Tormach article; PathPilot 2.14 release notes; github.com/tormach |
| Versions | v2.14 (Feb 2026, adds 770MX EtherCAT), 2.14.1 to 2.14.3, and 2.14.4 (Jul 2026: USBIO user I/O, Limited Speed Mode). Our 1100MX screenshot shows 2.2.1 (simulator). | Tormach forum "PathPilot 2.14 Release"; SB0046 release notes PDFs |
| Updates | Shipped as `.tgp` files. These are GPG-encrypted packages, and `pathpilotmanager.py` installs them. | LinuxCNC forum thread |
| Licence | GPL for the LinuxCNC parts. The EULA (section 1.2) offers the complete Corresponding Source by mail: send a US$10 money order or check marked "Source Code for Machine Controller Software". The GUI and its artwork are Tormach's own. | Tormach forum right-to-repair thread |
| Robot | The ZA6 runs "PathPilot Robot", which is ROS 1 Noetic plus hal_ros_control on EtherCAT (Inovance SV660N). The ROS 2 drivers and URDF are BSD-3. | Tormach GitHub; ZA6 project |

## 2. G-code dialect (what our interpreter must accept)

Supported by PathPilot (Tormach "Supported G-codes", "Machine codes", and the post processor guidelines):
- Motion: G0, G1, G2/G3 (helical), G4, G33 (spindle-synced), G33.1 (rigid tap), G38.x (probe), G37/G37.1 (ETS tool measure, router/mill).
- Modes: G17/18/19, G20/21, G90/91, G90.1/91.1, G93/94/95, G96/97 (CSS), G7 (lathe diameter; G8 is NOT supported, and lathe is diameter-only), G61/G61.1, G64 P Q (put on its own line at the start).
- Offsets: G10 L1/L2/L10/L11/L20, G28/G28.1, G30/G30.1, G43/G49, G53, G54-G59.3, G54.1 P1-P500, G92 family.
- Cutter compensation: G40/G41/G42 and G41.1/G42.1. The entry must be a G1 line longer than the tool radius.
- Canned cycles: G73, G76 (thread), G80-G89 (including G84 tap, G85/G86/G88/G89 bore), G98/G99.
- Engraving: G47 (sequential serial number).
- M codes: M0/M1/M2/M30, M3/M4/M5, M6, M7/M8/M9, M10/M11 (collet closer), M48/M49, M50/M51 (override control), M61 (set current tool), M64/M65/M66 (I/O), M98/M99 (O-word subroutines), M301-M303 (USB camera). M0/M1 can show an image or message.
- Tools: mill/router T1-T1000 (`Txx M6`); lathe T1-T99 with `Txxnn` wear offsets, turret pockets T1-T8, and a QCTP that pauses automatically at a tool call.
- Not supported: mill/router G7, G9, G12, G13, G52, G74, G87, G88 (per the post guide; this conflicts with the supported list); lathe G7 (sic), G9, G32 (use G33.1), G50, G75, G70-G73 (turning cycles).
- Program rules: no `%` or `$`, no `;` line ends, and G28/G30 only in G90. G30 is recommended before each tool change.

## 3. Operator functions (from the 1100MX screen, the knowledge base and the twin)

Main, File, Settings, Offsets/Tool table, Conversational, Probe/ETS, Status, Alarms and ATC tabs. Also: single block, M01 break,
feed/spindle/maxvel overrides, DTG, jog shuttle, G30 go-to, and USB file transfer plus network share.
Conversational (generates G-code): Face, Profile, Pocket (rectangular and circular), Drill/Tap patterns, Thread Mill, Engrave,
and DXF import. Lathe adds OD/ID turn, Face, Chamfer/Radius, Groove/Part, Drill/Tap and Thread. Plasma adds its own cut
library and THC.

## 4. NERO ShopCtl today vs PathPilot (gap list)

| Area | NERO ShopCtl now | To add |
|---|---|---|
| Core motion and arcs, G33, G76, G73/81/82/83/85/89, G96/97, G93, G92, G7, single block, M01, overrides, DTG, G30 | done (twin) | - |
| Cutter compensation G41/G42 | parsed only | real offset path with the entry-move rule |
| G84 tapping, G86, G88, G33.1 rigid tap | partial | complete |
| G38.x probe, G37/G37.1 ETS | missing | add, with results in parameters 5061-5064 |
| G54.1 P1-P500, G10 L1/L10/L11, G28/G28.1, M61 | missing | add |
| O-word subroutines, M98/M99, loops and conditionals | missing | add |
| G64 P Q blending | junction deviation only | add tolerance-based blending |
| G47 engraving, M64-M66 I/O, M48-M51, M10/M11 | missing | add |
| Conversational and DXF | missing | write our own templates |
| Real machine link | sim only | real-time core (decision pending: our stack on the LinuxCNC core vs. fully our own) |

## 5. Next steps
1. Download the current PathPilot installer and update files on Yaeger, and record their format, signatures and EULA text.
   Do not break their encryption; we only use what Tormach makes readable.
2. Request the GPL Corresponding Source per EULA 1.2 (the user mails the US$10 order). This is the lawful way to read
   PathPilot's LinuxCNC layer.
3. From the user's own controllers, with the user present: export the INI/HAL machine configs, the tool table and the
   offsets, so our controller reproduces each machine's tuning exactly.
4. Build a conformance suite: every code above, run through PathPilot's simulator and through NERO ShopCtl, then compare the toolpaths.
5. Close the gap list, conversational first, since it is what the operators use most.
