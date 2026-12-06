// Loading screen with real progress for the shop twins. Plain script (no modules) so it paints first.
// app.js reports stages and byte counts through window.TwinLoad; any failure becomes a plain error with Try again.
(function () {
  const STAGES = [
    ['engine', '3D engine and controller code'],
    ['data', 'Machine definitions and programs'],
    ['model', '3D model'],
    ['scene', 'Building the scene'],
  ];
  const el = document.getElementById('loader');
  el.innerHTML = `
    <div class="ld-card">
      <div class="ld-brand">NERO Design Studios &middot; Shop Twins</div>
      <div class="ld-title" id="ld-title">Starting the machine twins</div>
      <div class="ld-bar"><div class="ld-fill" id="ld-fill"></div></div>
      <div class="ld-pct" id="ld-pct">0 %</div>
      <ul class="ld-stages">${STAGES.map(([k, t]) => `<li id="ld-${k}"><span class="ld-dot"></span>${t}<em></em></li>`).join('')}</ul>
      <div class="ld-err" id="ld-err" hidden>
        <b>The twin could not load.</b><p id="ld-msg"></p>
        <button id="ld-retry">Try again</button>
      </div>
    </div>`;
  const weights = { engine: 0.15, data: 0.1, model: 0.65, scene: 0.1 };
  const prog = { engine: 0, data: 0, model: 0, scene: 0 };
  let last = Date.now(), timer = null, failed = false;
  const fill = () => {
    let p = 0; for (const k in prog) p += weights[k] * prog[k];
    document.getElementById('ld-fill').style.width = (p * 100).toFixed(1) + '%';
    document.getElementById('ld-pct').textContent = Math.round(p * 100) + ' %';
  };
  const mark = (k, state, note) => {
    const li = document.getElementById('ld-' + k); if (!li) return;
    li.className = state; if (note !== undefined) li.querySelector('em').textContent = note;
  };
  const watchdog = () => {
    clearInterval(timer);
    timer = setInterval(() => { if (!failed && Date.now() - last > 45000) TwinLoad.fail('Nothing has arrived for 45 seconds. The network or the page server may have stopped.'); }, 2000);
  };
  window.TwinLoad = {
    show(title) {
      failed = false; TwinLoad.finished = false; TwinLoad.failed = false; TwinLoad.lastError = null; for (const k in prog) prog[k] = 0;
      STAGES.forEach(([k]) => mark(k, '', ''));
      document.getElementById('ld-title').textContent = title || 'Loading';
      document.getElementById('ld-err').hidden = true;
      el.hidden = false; last = Date.now(); fill(); watchdog();
    },
    stage(k, frac = 0, note) {
      last = Date.now(); prog[k] = Math.max(0, Math.min(1, frac));
      for (const [s] of STAGES) { if (s === k) break; if (prog[s] < 1) { prog[s] = 1; mark(s, 'done'); } }
      mark(k, frac >= 1 ? 'done' : 'active', note); fill();
    },
    bytes(k, got, total, file) {
      const mb = (b) => (b / 1048576).toFixed(1);
      this.stage(k, total ? got / total : 0, `${mb(got)} of ${mb(total)} MB${file ? ' - ' + file : ''}`);
    },
    done() { for (const k in prog) { prog[k] = 1; mark(k, 'done'); } fill(); clearInterval(timer); TwinLoad.finished = true; setTimeout(() => { el.hidden = true; }, 250); },
    // register the assembled model so checks (and the hub) can see how it stands
    model(object, THREE) { window.TwinModel = { object, THREE }; },
    fail(msg, file, status) {
      failed = true; TwinLoad.failed = true; clearInterval(timer);
      let m = msg; TwinLoad.lastError = msg + (file ? ' ' + file : '') + (status ? ' (HTTP ' + status + ')' : ''); if (file) m += `<br><code>${file}</code>`; if (status) m += ` (HTTP ${status})`;
      if (status === 404) m += '<br>The file is missing from this copy of the twin. Re-copy the sim folder.';
      document.getElementById('ld-msg').innerHTML = m;
      document.getElementById('ld-err').hidden = false; el.hidden = false;
    },
    onRetry: null,
  };
  document.getElementById('ld-retry').onclick = () => (TwinLoad.onRetry ? TwinLoad.onRetry() : location.reload());
  window.addEventListener('error', (e) => { if (!el.hidden) TwinLoad.fail('A script failed to load or run: ' + (e.message || 'unknown error'), e.filename); });
  window.addEventListener('unhandledrejection', (e) => { if (!el.hidden) TwinLoad.fail(String(e.reason?.message || e.reason)); });
  TwinLoad.show('Starting the machine twins');
  TwinLoad.stage('engine', 0.05, 'loading three.js');
})();
