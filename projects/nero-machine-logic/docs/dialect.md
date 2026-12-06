# G-code dialect

Nero Machine Logic reads RS-274/NGC in the LinuxCNC dialect that the shop's existing programs use. Programs
written for these machines run unchanged, and programs we post also run on the LinuxCNC core
([hardware-link.md](hardware-link.md)). An unknown code is an error that gives its line number. It is never
silently skipped.

## Supported codes

**G codes:**
- Motion: 0 1 2 3, 4 (dwell), 33 33.1, 76.
- Units and plane: 7 8, 17 18 19, 20 21.
- Coordinates and offsets: 10, 53, 54 to 59.3, 54.1, 90 90.1 91 91.1, 92 92.1 92.2 92.3.
- Stored positions: 28 28.1 30 30.1.
- Tool setter and probing: 37 37.1 (electronic tool setter), 38.2 to 38.5 (probe).
- Cutter compensation and tool length: 40, 41 41.1 42 42.1, 43 43.1 49.
- G47 engraving.
- Path control: 61 61.1 64.
- Canned cycles: 73, 80 to 89, 98 99.
- Feed and spindle modes: 93 94 95 96 97.

**M codes:**
- Program flow: 0 1 2 30.
- Spindle: 3 4 5; tool change: 6.
- Coolant: 7 8 9.
- 10 11.
- Overrides: 48 to 51.
- M61 sets the tool with no change.
- I/O: 62 to 66.
- Subprograms: 98 99.
- 301 to 303.
- M100 to M199 are user codes.

## Offsets and parameters
- G54..G59.3 are P1..P9. G54.1 P10..P500 gives the extended offsets. G10 L2/L20 accept P0..P500 (P0 = active).
- G10 L1/L10/L11 write the tool table. G37 measures a tool on the setter and stores its length; P checks the change.
- Probe results go to #5061..#5064 and contact goes to #5070. M66 input goes to #5399. Named parameters: #<_x> #<_y> #<_z>, #<_metric>, #<_current_tool>, #<_serial>.
- G28/G30 positions are #5161.. and #5181... G28/G30 accept G90 targets and the G91 "G91 G28 Z0" idiom.

## Program flow
- `o<name> sub/endsub/call [args]` with locals #1..#30, nesting depth 10.
- `if/elseif/else/endif`, `while/endwhile`, `do/while`, `repeat/endrepeat`, `break/continue`, `return`.
- External subroutine files and M98/M99.

## Machine behaviours
- **Manual tool change (no ATC fitted):** M6 stops with a prompt naming the tool. On the 8L, a T word stops for the quick-change post.
- **Belt ranges (440M, 1100MX, 8L):** a speed outside the current range stops for the operator to move the belt.
- **Spindle at speed:** feed waits until the spindle reaches its speed. The controller raises an alarm after the timeout.
- **G47:** text comes from the block comment, and `#` is replaced by the serial number. Arguments: Z depth, R retract, X/Y start, P width, Q height, D digits. The font is our own single-stroke font.
- **Lathe:** G7 diameter mode only (G8 is refused). Nose radius compensation uses imaginary tip orientation Q. G96 S with D as the rpm cap.
- **Plasma (1300PL):** no cutter is fitted, so torch codes run as a dry run (motion and torch logic, no arc).
