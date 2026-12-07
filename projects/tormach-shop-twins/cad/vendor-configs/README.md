# Manufacturer geometry (1:1) for the shop twins

Tormach publishes simplified STEP/IGES models of its machines. They are proprietary, so they stay on the shop PC:
the downloads live in `_vendor-cad/<machine>/` and the GLBs built from them in `sim/models-vendor/`. Both folders
are git-ignored and must also be excluded from hub sync. The twin uses `models-vendor/` when it is present and
falls back to the CONCEPT models everywhere else (GitHub, pyrails.com, the hub).

Steps per machine
1. `python cad/vendor_twin.py list <config>`: every solid with its part name and box in the twin frame
   (mm, Z up, +X operator's right, +Y away from the operator, spindle/torch axis at X=0 Y=0, floor at Z=0).
2. Set `up`, `yaw_deg` and `offset_mm` until the frame sits that way, read `model_pose` (where the vendor drew the
   moving parts, in machine coordinates) and assign solids to motion groups by part name or box.
   If a moving part is fused into one solid with the frame, split it with `cut_box`.
3. Measure the rig numbers on the model (table_top_z, tool_z_at_home, spindle_axis; slat_top_z, torch_axis for the
   plasma table; carriage origin_x, cross_slide tip_y, spindle centre for the lathe).
4. `python cad/vendor_twin.py build <config>`, open the twin, jog every axis to both ends and check that nothing
   runs through the frame, and that the overall box matches the footprint drawing.

Config files hold only coordinates and part-name patterns (no manufacturer geometry), so they may be committed.
`tm-440.example.json` shows the format.
