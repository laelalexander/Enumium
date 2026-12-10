// Keeps Anatomy usable when Windows runs out of file handles for the server ("EMFILE: too many open files").
//
// Node on Windows can hold about 8,000 open files at once. A leak (a file stream that is never closed) slowly
// uses them up and then every request fails, starting with the page itself. This module:
//  - keeps the app page (index.html) in memory, so the window still opens and can show what is wrong;
//  - turns an EMFILE failure into a plain message page that retries by itself, instead of a raw JSON error;
//  - when EMFILE keeps happening, restarts the server cleanly (only while no project run is going on), which
//    gives every handle back to Windows. The new server starts in a separate process and takes over the port.
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

function create({ publicDir, errLog, isBusy, beforeExit }) {
  const index = path.join(publicDir, 'index.html');
  let cache = null, cacheMtime = 0;
  function indexHtml() {
    // statSync needs no file handle, so this works even when handles have run out.
    let m = 0; try { m = fs.statSync(index).mtimeMs; } catch {}
    if (!cache || m !== cacheMtime) {
      try { cache = fs.readFileSync(index); cacheMtime = m; } catch (e) { if (!cache) throw e; }
    }
    return cache;
  }

  const isEmfile = e => !!e && (e.code === 'EMFILE' || e.code === 'ENFILE' || /EMFILE|ENFILE|too many open files/i.test(String(e.message || e)));
  const hits = [];
  let restarting = false, waitTimer = null;

  function log(line) { try { fs.appendFileSync(errLog, `${new Date().toISOString()} ${line}\n`); } catch {} }

  function restart(why) {
    if (restarting) return;
    if (isBusy()) {
      // A run is going on: restarting would cut it off. Try again when it has finished.
      if (!waitTimer) {
        log(`file handles exhausted (${why}); a run is active, restart waits for it to finish`);
        waitTimer = setInterval(() => { if (!isBusy()) { clearInterval(waitTimer); waitTimer = null; restart(why); } }, 15000);
        waitTimer.unref && waitTimer.unref();
      }
      return;
    }
    restarting = true;
    log(`file handles exhausted (${why}); restarting the server to release them`);
    try { beforeExit && beforeExit(); } catch {}
    // A small cmd.exe wrapper keeps the same log files as Anatomy.exe uses. ANATOMY_TAKEOVER tells the new
    // server to wait for this one to let go of the port.
    const server = path.join(__dirname, 'server.js');
    const env = { ...process.env, ANATOMY_TAKEOVER: '1' };
    try {
      if (process.platform === 'win32') {
        const out = path.join(__dirname, 'server.log');
        const cmd = `""${process.execPath}" "${server}" 1>>"${out}" 2>>"${errLog}""`;
        spawn('cmd.exe', ['/d', '/s', '/c', cmd], { detached: true, windowsHide: true, windowsVerbatimArguments: true, stdio: 'ignore', env, cwd: __dirname }).unref();
      } else {
        spawn(process.execPath, [server], { detached: true, stdio: 'ignore', env, cwd: __dirname }).unref();
      }
    } catch (e) { log('restart failed: ' + e.message); restarting = false; return; }
    setTimeout(() => process.exit(0), 500);
  }

  // Call for every error the server sees. Returns true when it was a handle-exhaustion error.
  function note(e) {
    if (!isEmfile(e)) return false;
    const now = Date.now();
    hits.push(now);
    while (hits.length && now - hits[0] > 60000) hits.shift();
    if (hits.length === 1) log('EMFILE: ' + ((e && e.message) || e));
    if (hits.length >= 5) restart(`${hits.length} failures in a minute`);
    return true;
  }

  // A page the window can show instead of a JSON error. It retries by itself until the server is back.
  function sendBusyPage(req, res) {
    const wantsHtml = /text\/html/.test(req.headers.accept || '') || req.url === '/' || req.url === '/index.html';
    if (res.headersSent) { try { res.destroy(); } catch {} return; }
    if (!wantsHtml) {
      res.writeHead(503, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', 'Retry-After': '5' });
      return res.end(JSON.stringify({ error: 'Anatomy is recovering: Windows ran out of file handles for the app. It restarts itself and is back in a few seconds.' }));
    }
    res.writeHead(503, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Retry-After': '5' });
    res.end(`<!doctype html><meta charset="utf-8"><title>Anatomy</title>
<style>body{font:16px system-ui,sans-serif;background:#0d1117;color:#e6edf3;display:grid;place-items:center;height:100vh;margin:0}
div{max-width:520px;text-align:center}h1{font-size:20px;font-weight:600}p{color:#9da7b3;line-height:1.5}</style>
<div><h1>Anatomy is recovering</h1>
<p>Windows ran out of file handles for the Anatomy server, so it is restarting itself to release them.
This page reloads by itself in a few seconds. Your projects and runs are not affected.</p></div>
<script>setTimeout(()=>location.reload(),5000)</script>`);
  }

  return { indexHtml, note, isEmfile, sendBusyPage, restart };
}

module.exports = { create };
