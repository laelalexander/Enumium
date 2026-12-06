# Nero Machine Logic - notes for sessions working here

- This is our own in-house machine control and CAM software, Nero Machine Logic. It is not a copy of PathPilot. Never copy PathPilot code. LinuxCNC is used as a separate program through its public interfaces; its code is not pasted into ours.
- Customer-facing text credits Noitavonne Manufacturing / NERO Design Studios. Never name libraries or tools in the UI or on drawings.
- Run `node sim/run-tests.js` after any change to `sim/js`. Every test must pass before a commit. Add a test to `sim/js/tests.js` for every new controller or CAM feature.
- The simulator must load from static files with relative URLs (it is served from the Anatomy hub). The loading screen is in `sim/boot.js`.
- `sim/models-vendor/` (manufacturer CAD) never goes to GitHub. Uploading it to the hub is fine.
- Machine values marked *assumed* or TO CONFIRM come from the copied controller configs or the shop survey. Do not invent them.
