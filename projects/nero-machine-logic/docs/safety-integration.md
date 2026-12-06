# Safety integration

Software never forms the safety function. The E-stop chain and the guard interlocks are hardware: a safety relay
or a safety controller removes drive enable and spindle power on its own. Nero Machine Logic watches the same
signals so it can stop cleanly, tell the operator what happened and refuse to restart until they are healthy.

## Per machine (from `sim/data/machine-functions.json`; all *assumed* until checked on the machine)

| Machine | Chain inputs | Notes |
|---|---|---|
| 440M | E-stop, drives, limits, spindle drive | no enclosure on record |
| 1100MX | E-stop, drives, limits, spindle drive, enclosure door | enclosure 39044: door open gives feed hold and spindle stop |
| 24R | E-stop, drives, limits, spindle drive | dust collector and vacuum are switched by contactors, not part of the chain |
| 8L | E-stop, drives, limits, spindle drive, chuck guard | |
| 1300PL | E-stop, drives, limits, torch breakaway, plasma air | no plasma cutter fitted: programs are dry runs |

## What the software does on each signal (all covered by tests)

| Signal lost | Console action | To recover |
|---|---|---|
| E-stop | E-STOP mode, all motion, spindle and torch off, machine un-homed | release the E-stop, Reset, Home |
| Drive fault | ALARM, motion stopped, un-homed | clear the drive, Reset, Home |
| Limit switch | ALARM, motion stopped, un-homed | Reset, jog off the switch, Home |
| Spindle drive fault | ALARM, spindle and motion stopped | clear the VFD fault, Reset |
| Door open (1100MX) | feed hold, spindle stop; Cycle start refused | close the door, Cycle start (spindle restarts at its speed) |
| Chuck guard open (8L) | spindle and motion stopped, start refused | close the guard |
| Torch breakaway / air low (1300PL) | ALARM, cutting stopped | re-seat the torch or restore the air, Reset |
| Spindle not at speed | feed waits; ALARM after the timeout | check the belt and the drive, Reset, Run from line |

## Hardware to specify per machine (electrical sets in each machine's Anatomy project)

- Safety relay with dual-channel E-stop and forced-guided contacts. It switches drive enable (or STO, where the drives
  have it) and the spindle contactor. Its auxiliary contact goes to the `nero.estop-ok` input.
- Door switch: coded or locking. Dual channel to the safety relay, plus a monitor contact to `nero.door-closed`.
- Drive fault outputs in series to `nero.drives-ok`. VFD fault relay to `nero.vfd-ok`.
- Separate contactor circuits for the dust collector and the vacuum on the 24R, so they stop with the E-stop.

The real circuit, its safety category and performance level come from the risk assessment done with the
machines' existing wiring (survey items in the twins project). Until then, this table is the design intent, not
a rating.
