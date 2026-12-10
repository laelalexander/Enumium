#!/usr/bin/env python3
"""Wire the Present tab into an installed Anatomy app folder (server.js, sync.js, public/results.js).

    python patch_app.py <app folder>          # e.g. C:\\Anatomy\\_app

Idempotent: a file that already has the change is left alone. present.js and public/present-ui.js must be
copied into the app folder, and tools/present/ into <app>/skill/tools/present/, before or after this runs.
Each changed file is first copied to <file>.bak-present-<date>.
"""
import datetime
import os
import shutil
import sys

EDITS = {
    "server.js": [
        ("const hubSync = require('./sync');",
         "const hubSync = require('./sync');\nconst presentMod = require('./present'); // client presentation sites + private links",
         "require('./present')"),
        ("hub.start();",
         "hub.start();\nconst present = presentMod.create({ projectDir, readMeta, send, readBody, realPython: typeof realPython === 'function' ? realPython : null, hub, hubRequest: (m, p, b) => hub.api(m, p, b) });",
         "presentMod.create("),
        ("parts[0] === 'xometry.js' ||",
         "parts[0] === 'xometry.js' || parts[0] === 'present-ui.js' ||",
         "'present-ui.js'"),
        ("      if (action === 'upload' && req.method === 'POST') {",
         "      if (action === 'present') return present.handle(req, res, id, parts[4]);\n      if (action === 'upload' && req.method === 'POST') {",
         "action === 'present'"),
    ],
    "sync.js": [
        ("  return { config, saveConfig, status, syncAll, syncProject, start, lock, unlock, test, remoteProjects: () => state.remote || [] };",
         "  // JSON call to the hub's API (presentation links).\n"
         "  const api = (method, p, body) => request(method, p, body === undefined ? {} : { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } });\n"
         "  return { config, saveConfig, status, syncAll, syncProject, start, lock, unlock, test, api, remoteProjects: () => state.remote || [] };",
         "const api = (method, p, body)"),
    ],
    "public/results.js": [
        ("    ['build', 'Build', true],",
         "    ['build', 'Build', true],\n    ['present', 'Present', true],",
         "['present', 'Present', true]"),
        ("({ overview, build, sim, run,",
         "({ overview, build, present, sim, run,",
         "build, present, sim"),
        ("// ---------------------------------------------------------------- Try it",
         "// ---------------------------------------------------------------- Present (client presentation site + private link)\n"
         "async function present(el) {\n"
         "  try { const m = await import('./present-ui.js'); await m.presentTab(el, S); }\n"
         "  catch (e) { el.innerHTML = `<div class=\"alert\">The Present tab could not load: ${esc(e.message || e)}</div>`; }\n"
         "}\n\n"
         "// ---------------------------------------------------------------- Try it",
         "async function present(el)"),
    ],
}


def main(app):
    stamp = datetime.date.today().strftime("%Y%m%d")
    ok = True
    for rel, edits in EDITS.items():
        f = os.path.join(app, *rel.split("/"))
        if not os.path.isfile(f):
            print(f"missing: {rel}")
            ok = False
            continue
        s = open(f, encoding="utf-8", newline="").read()
        orig = s
        for old, new, marker in edits:
            if marker in s:
                continue
            nl = "\r\n" if "\r\n" in s else "\n"
            old, new = old.replace("\n", nl), new.replace("\n", nl)
            if s.count(old) != 1:
                print(f"{rel}: anchor not found once ({old[:60]!r}); not changed")
                ok = False
                continue
            s = s.replace(old, new)
        if s != orig:
            shutil.copyfile(f, f + f".bak-present-{stamp}")
            open(f, "w", encoding="utf-8", newline="").write(s)
            print(f"patched: {rel}")
        else:
            print(f"already done: {rel}")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1]) else 1)
