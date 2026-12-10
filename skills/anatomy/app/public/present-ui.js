// Present tab: build a client presentation website for the project and share it as one private link.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const human = n => n > 1e6 ? (n / 1e6).toFixed(1) + ' MB' : n > 1e3 ? Math.round(n / 1e3) + ' KB' : (n || 0) + ' B';
const when = t => { if (!t) return ''; const d = new Date(t); return isNaN(d) ? t : d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }); };
const SECTIONS = [['overview', 'Overview'], ['model', '3D model'], ['gallery', 'Gallery'], ['specs', 'Specifications'], ['drawings', 'Drawings'],
  ['components', 'Key components'], ['build', 'Build package'], ['production', 'Path to production'], ['contact', 'Contact']];
const PITCH = (g, t) => `Write the client presentation for this project. Follow the anatomy skill's references/presentation-site.md${g ? ` (a copy is at ${g})` : ''}: read what the project produced, then edit only present/present.json (title, tagline, summary, highlights, stats, specs, status, gallery captions and order, hero), keeping contact, options and sections as they are, and set "draft" to false. Then build the site with the skill's tools/present/make_present.py${t ? ` (${t})` : ''} on this folder and fix every warning it prints. Do not change any other project file.`;

export async function presentTab(el, S) {
  el.innerHTML = `<style>
    .present .pv-grid label { display: grid; gap: 4px; font-size: 13px; color: var(--muted, #9aa); }
    .present input:not([type=checkbox]), .present select { font: inherit; font-size: 14px; color: inherit; background: rgba(127,127,127,.08); border: 1px solid rgba(127,127,127,.28); border-radius: 8px; padding: 8px 10px; }
    .present input:not([type=checkbox]):focus, .present select:focus { outline: none; border-color: #8b8cf8; }
    .present .chk { display: inline-flex; gap: 6px; align-items: center; font-size: 14px; }
    .present .appcard { margin-bottom: 14px; }
  </style><div class="present" style="max-width:980px">
    <p class="lead">Turn this project into a presentation website you can send to a client or prospect as one private link: the 3D model they can turn, renders, drawings, specifications and the build and production story, branded Noitavonne Manufacturing / NERO Design Studios.</p>
    <div id="pv-body"><p class="empty">Loading…</p></div></div>`;
  const body = el.querySelector('#pv-body');
  let st;
  const load = async () => { st = await S.api(`/api/projects/${S.id}/present`).catch(e => ({ error: e.message })); draw(); };
  const post = (sub, data) => S.api(`/api/projects/${S.id}/present/${sub}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data || {}) });

  function draw() {
    if (st.error) { body.innerHTML = `<div class="alert">${esc(/not found|404/i.test(st.error) ? 'Presentations are made on a PC running the Anatomy app, not from the web console.' : st.error)}</div>`; return; }
    const c = st.config || {}, k = c.contact || {}, o = c.options || {}, sec = c.sections || {}, dr = (c.drawings && typeof c.drawings === 'object') ? c.drawings : {};
    const r = st.report;
    const hubOn = st.hub && st.hub.configured;
    const links = (st.links || []).filter(x => x.live);
    body.innerHTML = `
    <div class="appcard"><div class="t">1. Content</div>
      <div class="d">${!c.title ? 'No presentation yet. Build one to get a first draft from what the project already says, then let Claude write the pitch.' :
        c.draft ? '<b>The text is still the automatic draft.</b> Let Claude write the pitch before you share it.' : 'The text has been written for clients.'}</div>
      <div class="pv-grid" style="display:grid;grid-template-columns:1fr 1fr;gap:10px 16px;margin:12px 0">
        <label>Title<input id="pv-title" value="${esc(c.title || '')}" placeholder="From the project"></label>
        <label>One-line pitch<input id="pv-tag" value="${esc(c.tagline || '')}" placeholder="From the project"></label>
        <label>Contact name<input id="pv-cn" value="${esc(k.name || localStorage.getItem('anatomy.present.cn') || '')}"></label>
        <label>Contact email<input id="pv-ce" value="${esc(k.email || localStorage.getItem('anatomy.present.ce') || '')}"></label>
        <label>Contact phone<input id="pv-cp" value="${esc(k.phone || localStorage.getItem('anatomy.present.cp') || '')}"></label>
        <label>Website<input id="pv-cw" value="${esc(k.website || localStorage.getItem('anatomy.present.cw') || '')}"></label>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px 16px;margin:6px 0 10px">${SECTIONS.map(([id, l]) => `<label class="chk"><input type="checkbox" data-sec="${id}" ${sec[id] === false ? '' : 'checked'}> ${l}</label>`).join('')}</div>
      <div style="display:flex;flex-wrap:wrap;gap:6px 16px;margin:0 0 12px">
        <label class="chk"><input type="checkbox" id="pv-cost" ${o.show_costs ? 'checked' : ''}> Show prices and costs</label>
        <label class="chk"><input type="checkbox" id="pv-dl" ${dr.download ? 'checked' : ''}> Let them download the drawing set (PDF)</label>
        <label class="chk"><input type="checkbox" id="pv-light" ${o.theme === 'light' ? 'checked' : ''}> Light theme</label>
      </div>
      <div class="b" id="pv-b1"></div><div id="pv-msg"></div></div>

    <div class="appcard"><div class="t">2. Look at it</div>
      <div class="d">${st.built && r ? `Built ${esc(when(r.built))} · ${human(r.bytes)} · ${r.model_parts ? `3D model with ${r.model_parts} part${r.model_parts > 1 ? 's' : ''}` : 'no 3D model'} · sections: ${esc((r.sections || []).join(', '))}` : 'Not built yet.'}</div>
      ${r && (r.warnings || []).length ? `<ul class="pv-warn" style="margin:10px 0 0;padding-left:18px;color:var(--warn,#d9a441)">${r.warnings.map(w => `<li>${esc(w)}</li>`).join('')}</ul>` : ''}
      <div class="b" id="pv-b2"></div></div>

    <div class="appcard"><div class="t">3. Share it</div>
      <div class="d">${hubOn ? 'Each link is private and hard to guess, opens with no sign-in, shows only this presentation (never the project files), and can be turned off at any time. Make one link per client so you can turn each off on its own and see if they opened it.' :
        'Sharing needs this PC connected to the Anatomy Hub (pyrails.com). Connect it in Settings, then come back here.'}</div>
      ${hubOn ? `<div style="display:flex;gap:10px;margin:12px 0;flex-wrap:wrap"><input id="pv-label" placeholder="Who is this link for? (for example Acme, Jane Doe)" style="flex:1;min-width:240px">
        <select id="pv-days"><option value="0">Never expires</option><option value="7">Expires in 7 days</option><option value="30">Expires in 30 days</option><option value="90">Expires in 90 days</option></select></div>` : ''}
      <div class="b" id="pv-b3"></div><div id="pv-links" style="margin-top:12px"></div></div>`;

    const msg = (t, err) => { el.querySelector('#pv-msg').innerHTML = t ? `<div class="${err ? 'alert' : 'empty'}" style="margin-top:10px">${esc(t)}</div>` : ''; };
    const settings = () => {
      const v = id => el.querySelector(id).value.trim();
      for (const [id, key] of [['#pv-cn', 'cn'], ['#pv-ce', 'ce'], ['#pv-cp', 'cp'], ['#pv-cw', 'cw']]) try { localStorage.setItem('anatomy.present.' + key, v(id)); } catch {}
      const sections = {}; el.querySelectorAll('[data-sec]').forEach(x => sections[x.dataset.sec] = x.checked);
      return { title: v('#pv-title'), tagline: v('#pv-tag'), contact: { name: v('#pv-cn'), email: v('#pv-ce'), phone: v('#pv-cp'), website: v('#pv-cw') },
        sections, options: { show_costs: el.querySelector('#pv-cost').checked, theme: el.querySelector('#pv-light').checked ? 'light' : 'dark' },
        drawings: { download: el.querySelector('#pv-dl').checked } };
    };
    const b = (label, cls, fn) => { const x = document.createElement('button'); x.className = cls; x.textContent = label; x.onclick = fn; return x; };
    const busy = async (btn, text, fn) => { const t = btn.textContent; btn.disabled = true; btn.textContent = text; try { await fn(); } finally { btn.disabled = false; btn.textContent = t; } };

    const buildBtn = b(st.built ? 'Rebuild presentation' : 'Build presentation', c.draft || !c.title ? 'ghost' : 'primary', () => busy(buildBtn, 'Building… (first time can take a few minutes)', async () => {
      msg('');
      const res = await post('build', settings()).catch(e => ({ error: e.message }));
      if (res.error || res.ok === false) { msg(res.error || 'The build failed.', true); return; }
      st = { ...st, ...res }; await load();
    }));
    const pitchBtn = b('Write the pitch with Claude', c.draft || !c.title ? 'primary' : 'ghost', async () => {
      if (!st.built) { await busy(pitchBtn, 'Preparing…', async () => { await post('build', settings()).catch(() => null); }); }
      else await post('build', settings()).catch(() => null);
      if (S.startRun) S.startRun(PITCH(st.guidePath, st.toolPath));
    });
    el.querySelector('#pv-b1').append(pitchBtn, buildBtn);
    if (st.built) el.querySelector('#pv-b2').append(b('Preview', 'primary', () => window.open(st.preview, '_blank', 'width=1440,height=920')));

    if (hubOn) {
      const pub = b('Create private link', st.built ? 'primary' : 'ghost', () => busy(pub, 'Uploading and creating the link…', async () => {
        if (!st.built) { msg('Build the presentation first.', true); return; }
        if (c.draft && !confirm('The text is still the automatic draft. Share it anyway?')) return;
        const res = await post('publish', { label: el.querySelector('#pv-label').value.trim(), days: +el.querySelector('#pv-days').value }).catch(e => ({ error: e.message }));
        if (res.error) { el.querySelector('#pv-links').innerHTML = `<div class="alert">${esc(res.error)}</div>`; return; }
        await load();
        try { await navigator.clipboard.writeText(res.link.url); } catch {}
      }));
      el.querySelector('#pv-b3').append(pub);
      const box = el.querySelector('#pv-links');
      if (st.links === null) box.innerHTML = `<div class="empty">The hub could not be reached to list the links.</div>`;
      else if (!links.length) box.innerHTML = `<div class="empty">No live links yet.</div>`;
      else {
        const base = st.link && st.link.url ? st.link.url.replace(/[^/]+\/$/, '') : (st.hub.url || '').replace(/\/anatomy-hub\/?$/, '') + '/p/';
        box.innerHTML = links.map(x => `<div class="row1" style="align-items:center;gap:10px;flex-wrap:wrap">
          <span style="flex:1;min-width:260px"><b>${esc(x.label || 'Unlabelled link')}</b><br><code style="font-size:12px">${esc(base + x.token + '/')}</code><br>
          <span class="empty">made ${esc(when(x.created))}${x.expires ? ' · expires ' + esc(when(x.expires)) : ''} · opened ${x.views || 0} time${x.views === 1 ? '' : 's'}${x.lastView ? ', last ' + esc(when(x.lastView)) : ''}</span></span>
          <button class="ghost" data-copy="${esc(base + x.token + '/')}">Copy</button><button class="ghost" data-open="${esc(base + x.token + '/')}">Open</button><button class="ghost" data-off="${esc(x.token)}">Turn off</button></div>`).join('');
        box.querySelectorAll('[data-copy]').forEach(x => x.onclick = async () => { try { await navigator.clipboard.writeText(x.dataset.copy); x.textContent = 'Copied'; setTimeout(() => x.textContent = 'Copy', 1500); } catch { prompt('Copy this link:', x.dataset.copy); } });
        box.querySelectorAll('[data-open]').forEach(x => x.onclick = () => window.open(x.dataset.open, '_blank'));
        box.querySelectorAll('[data-off]').forEach(x => x.onclick = () => busy(x, 'Turning off…', async () => {
          if (!confirm('Turn this link off? Anyone who has it will see "This presentation link has been turned off".')) return;
          const res = await post('revoke', { token: x.dataset.off }).catch(e => ({ error: e.message }));
          if (res.error) alert(res.error); else await load();
        }));
      }
    }
  }
  await load();
}
