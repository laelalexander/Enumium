// Builds the presentation page from the data the generator inlined into index.html.
const D = JSON.parse(document.getElementById('site-data').textContent || '{}');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const on = k => D.sections ? D.sections[k] !== false : true;
const basis = b => b && !/^(observed|measured|verified)$/i.test(b) ? `<span class="basis">${esc(b)}</span>` : '';
const para = t => String(t || '').split(/\n\s*\n/).map(p => `<p>${esc(p)}</p>`).join('');
const imgTag = (r, alt, eager) => r ? `<img src="${esc(r.src)}" alt="${esc(alt || '')}" ${r.w ? `width="${r.w}" height="${r.h}"` : ''} ${eager ? '' : 'loading="lazy"'} decoding="async">` : '';

const app = document.getElementById('app');
const sections = [];
const add = (id, label, html, alt) => { if (html) sections.push({ id, label, html, alt }); };

// ---------------------------------------------------------------- overview
if (on('overview') && ((D.summary || []).length || (D.highlights || []).length || D.status)) {
  const hl = (D.highlights || []).map(h => typeof h === 'string' ? `<div class="i">${esc(h)}</div>` : `<div class="i"><b>${esc(h.title)}</b>${esc(h.text || '')}</div>`).join('');
  const st = D.status;
  const status = st && (st.trl || st.headline || (st.verified || []).length) ? `<div class="status"><h4>Development status</h4>
      ${st.headline ? `<p style="margin:0 0 12px;color:var(--ink)">${esc(st.headline)}</p>` : ''}
      <div class="lv">${st.trl ? `<span class="chip acc">TRL ${esc(String(st.trl).split(' ')[0])}</span>` : ''}${st.mrl ? `<span class="chip">MRL ${esc(String(st.mrl).split(' ')[0])}</span>` : ''}</div>
      ${st.trl_note ? `<div style="color:var(--ink2);font-size:14.5px">${esc(st.trl_note)}</div>` : ''}
      ${(st.verified || []).length ? `<div style="margin-top:12px"><span class="chip ok">Verified</span><ul class="ul">${st.verified.slice(0, 6).map(v => `<li>${esc(typeof v === 'string' ? v : v.item || v.text || v.what || JSON.stringify(v))}</li>`).join('')}</ul></div>` : ''}
    </div>` : '';
  add('overview', 'Overview', `<div class="wrap"><div class="sh"><h2>Overview</h2></div>
    ${hl || status ? `<div class="cols"><div class="prose">${(D.summary || []).map(p => `<p>${esc(p)}</p>`).join('')}</div><div>${hl ? `<div class="hl">${hl}</div>` : ''}${status}</div></div>` : `<div class="prose">${(D.summary || []).map(p => `<p>${esc(p)}</p>`).join('')}</div>`}</div>`);
}

// ---------------------------------------------------------------- 3D model (own section when the hero shows a picture)
const modelInHero = D.model && D.hero && D.hero.mode === 'model';
if (on('model') && D.model && !modelInHero)
  add('model', '3D model', `<div class="wrap"><div class="sh"><h2>Explore the design in 3D</h2><p>Drag to orbit, scroll to zoom, click any part to see what it is.</p></div><div class="modelbox" id="model-host"></div></div>`, true);

// ---------------------------------------------------------------- gallery
const G = D.gallery || [];
if (on('gallery') && G.length)
  add('gallery', 'Gallery', `<div class="wrap"><div class="sh"><h2>Gallery</h2><p>Renders of the engineered design.</p></div>
    <div class="gal">${G.map((g, i) => `<figure data-lb="gallery" data-i="${i}">${imgTag(g, g.caption)}${g.caption ? `<figcaption>${esc(g.caption)}</figcaption>` : ''}</figure>`).join('')}</div></div>`);

// ---------------------------------------------------------------- specifications
if (on('specs') && (D.specs || []).length)
  add('specs', 'Specifications', `<div class="wrap"><div class="sh"><h2>Specifications</h2><p>Values marked <span class="basis">estimate</span> or <span class="basis">documented</span> are not yet measured on a built unit.</p></div>
    <dl class="specs">${D.specs.map(s => `<div class="spec"><dt>${esc(s.label)}</dt><dd>${esc(s.value)}${basis(s.basis)}</dd></div>`).join('')}</dl></div>`, true);

// ---------------------------------------------------------------- drawings
const DR = D.drawings;
if (on('drawings') && DR && DR.sheets.length)
  add('drawings', 'Engineering', `<div class="wrap"><div class="sh"><h2>Engineering drawings</h2><p>${DR.total > DR.sheets.length ? `${DR.sheets.length} of ${DR.total} sheets shown.` : `${DR.total} sheets.`} Every dimension in mm [in]. Click a sheet to enlarge, click again to zoom.</p></div>
    <div class="sheets">${DR.sheets.map((s, i) => `<div class="sheet" data-lb="drawings" data-i="${i}"><div class="im">${imgTag(s, s.title)}</div><div class="t">${esc(s.title)}</div></div>`).join('')}</div>
    ${DR.download ? `<p class="note"><a href="${esc(DR.download)}" download>Download the drawing set (PDF)</a></p>` : ''}</div>`);

// ---------------------------------------------------------------- key components
const C = D.components || [];
if (on('components') && C.length)
  add('components', 'Components', `<div class="wrap"><div class="sh"><h2>Key components</h2><p>Principal purchased components, from the project's bill of materials.</p></div>
    <div class="tblwrap"><table class="tbl"><thead><tr><th>Component</th><th>Manufacturer</th><th>Part number</th><th>Qty</th></tr></thead>
    <tbody>${C.map(c => `<tr><td>${esc(c.name)}</td><td>${esc(c.maker)}</td><td style="font-family:var(--mono);font-size:13px">${esc(c.part)}</td><td>${esc(c.qty)}</td></tr>`).join('')}</tbody></table></div></div>`, true);

// ---------------------------------------------------------------- build
const B = D.build;
if (on('build') && B && ((B.facts || []).length || (B.steps || []).length)) {
  const steps = (B.steps || []).filter(s => s.img || s.title);
  add('build', 'Build', `<div class="wrap"><div class="sh"><h2>Ready to build</h2><p>${esc(B.intro || 'A complete build package: purchase list, print files, cut files, illustrated assembly and bring-up tests.')}</p></div>
    <div class="facts">${(B.facts || []).map(f => `<div class="fact"><b>${esc(f[1])}</b><span>${esc(f[0])}</span></div>`).join('')}</div>
    ${steps.length ? `<div class="steps">${steps.map((s, i) => `<div class="step" data-lb="steps" data-i="${i}">${s.img ? `<div class="im">${imgTag(s.img, s.title)}</div>` : ''}<div class="t"><b>${esc(s.n ?? i + 1)}</b>${esc(s.title)}</div></div>`).join('')}</div>` : ''}</div>`);
}

// ---------------------------------------------------------------- production
const PR = D.production;
if (on('production') && PR && ((PR.stages || []).length || (PR.compliance || []).length)) {
  add('production', 'Production', `<div class="wrap"><div class="sh"><h2>Path to production</h2><p>${esc(PR.intro || 'From prototype to a product that can be sold, stage by stage.')}</p></div>
    ${(PR.stages || []).length ? `<div class="stages">${PR.stages.map(s => `<div class="stage"><div class="id">${esc(s.id)}</div><h4>${esc(s.name)}</h4><p>${esc(s.goal)}</p>${(s.exit || []).length ? `<ul class="ul">${s.exit.map(e => `<li>${esc(e)}</li>`).join('')}</ul>` : ''}<div class="m" style="margin-top:10px">${esc(s.months || '')}${s.capital ? ' · ' + esc(s.capital) : ''}</div></div>`).join('')}</div>` : ''}
    ${(PR.dfm || []).length ? `<div class="h3">Design for manufacture</div><div class="tblwrap"><table class="tbl"><thead><tr><th>Part</th><th>Prototype</th><th>Production</th></tr></thead><tbody>${PR.dfm.map(r => `<tr><td>${esc(r.part)}</td><td>${esc(r.prototype)}</td><td>${esc(r.production)}</td></tr>`).join('')}</tbody></table></div>` : ''}
    ${(PR.compliance || []).length ? `<div class="h3">Certification</div><div class="tblwrap"><table class="tbl"><thead><tr><th>Standard</th><th>Scope</th><th>Status</th></tr></thead><tbody>${PR.compliance.map(r => `<tr><td>${esc(r.standard)}</td><td>${esc(r.scope)}</td><td>${esc(r.status)}</td></tr>`).join('')}</tbody></table></div>` : ''}
    ${(PR.tiers || []).length ? `<div class="h3">Unit cost by volume <span class="basis">estimate</span></div><div class="facts">${PR.tiers.map(t => `<div class="fact"><b>${esc(t.unit_cost != null ? '$' + Number(t.unit_cost).toLocaleString('en-US', { maximumFractionDigits: 0 }) : '')}</b><span>${esc(t.label || (t.qty + ' units'))}</span></div>`).join('')}</div>` : ''}
  </div>`, true);
}

// ---------------------------------------------------------------- contact
const K = D.contact || {}, BR = D.brand || {};
if (on('contact')) {
  const links = [
    K.email && `<a class="l" href="mailto:${esc(K.email)}?subject=${encodeURIComponent(D.title || '')}"><span>Email</span>${esc(K.email)}</a>`,
    K.phone && `<a class="l" href="tel:${esc(K.phone.replace(/[^+\d]/g, ''))}"><span>Phone</span>${esc(K.phone)}</a>`,
    K.website && `<a class="l" href="${esc(/^https?:/.test(K.website) ? K.website : 'https://' + K.website)}" target="_blank" rel="noopener"><span>Web</span>${esc(K.website.replace(/^https?:\/\//, ''))}</a>`,
  ].filter(Boolean).join('');
  add('contact', 'Contact', `<div class="wrap contact"><div><div class="sh" style="margin-bottom:18px"><h2>Let's talk</h2></div>
      <p class="lead">${esc(K.note || 'Questions, a walkthrough of the full engineering package, or a quote for prototypes and production: get in touch.')}</p></div>
    <div class="ccard"><div class="co">${esc(K.company || BR.company)}</div><div class="st">${esc(K.studio || BR.studio)}${BR.disciplines ? ` · ${esc(BR.disciplines)}` : ''}</div>
      ${K.name ? `<div style="margin-bottom:12px">${esc(K.name)}</div>` : ''}${links}</div></div>`, true);
}

// ---------------------------------------------------------------- page
const heroViz = D.hero && D.hero.mode === 'model' && D.model ? `<div class="viz" id="hero-model"></div>`
  : D.hero && D.hero.mode === 'image' && D.hero.img ? `<div class="viz img">${imgTag(D.hero.img, D.title, true).replace('<img', '<img class="heroimg"')}</div>` : '';
const stats = (D.stats || []).filter(s => s && s.value);
app.innerHTML = `
<header class="top" id="top"><div class="wrap">
  <a class="brand" href="#"><span class="mk">N</span><b>${esc((BR.studio || '').toUpperCase())}</b><span>${esc(BR.company || '')}</span></a>
  <nav class="nav" id="nav">${sections.filter(s => s.id !== 'contact').map(s => `<a href="#${s.id}">${esc(s.label)}</a>`).join('')}${sections.some(s => s.id === 'contact') ? `<a class="cta" href="#contact">Contact</a>` : ''}</nav>
</div></header>
<section class="hero ${heroViz ? '' : 'noviz'}"><div class="wrap">
  <div>
    <p class="eyebrow">Project presentation${D.revision ? ` · Rev ${esc(D.revision)}` : ''}</p>
    <h1>${esc(D.title)}</h1>
    ${D.tagline ? `<p class="tag">${esc(D.tagline)}</p>` : ''}
    ${stats.length ? `<div class="stats">${stats.slice(0, 6).map(s => `<div class="stat"><b>${esc(s.value)}</b><span>${esc(s.label)}${basis(s.basis)}</span></div>`).join('')}</div>` : ''}
  </div>
  ${heroViz}
</div></section>
${sections.map(s => `<section class="s ${s.alt ? 'alt' : ''}" id="${s.id}"><div class="reveal">${s.html}</div></section>`).join('')}
<footer><div class="wrap">
  <div>${esc(BR.company)} · ${esc(BR.studio)} (${esc(BR.disciplines)})</div>
  <div class="conf">${esc(D.confidential || '')}</div>
  <div>${D.revision ? `Rev ${esc(D.revision)} · ` : ''}${esc(D.date || '')}</div>
</div></footer>
<div class="lb" id="lb"><div class="sc" id="lbsc"></div><div class="cap" id="lbcap"></div><button class="x" aria-label="Close">×</button><button class="pv" aria-label="Previous">‹</button><button class="nx" aria-label="Next">›</button></div>`;
document.title = D.title || document.title;

// ---------------------------------------------------------------- behaviour
const top = document.getElementById('top');
addEventListener('scroll', () => top.classList.toggle('scrolled', scrollY > 10), { passive: true });
const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
document.querySelectorAll('.reveal').forEach(el => io.observe(el));
const navLinks = [...document.querySelectorAll('#nav a')];
const so = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) navLinks.forEach(a => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id)); }), { rootMargin: '-45% 0px -50% 0px' });
document.querySelectorAll('section.s').forEach(s => so.observe(s));

// lightbox
const LB = { gallery: G.map(g => ({ src: g.src, cap: g.caption })), drawings: (DR ? DR.sheets : []).map(s => ({ src: s.src, cap: s.title })),
  steps: ((B && B.steps) || []).filter(s => s.img || s.title).map((s, i) => ({ src: s.img && s.img.src, cap: `${s.n ?? i + 1}. ${s.title}` })) };
const lb = document.getElementById('lb'), lbsc = document.getElementById('lbsc'), lbcap = document.getElementById('lbcap');
let cur = null, idx = 0;
function openLb(set, i) { cur = LB[set].filter(x => x.src); idx = Math.max(0, Math.min(i, cur.length - 1)); if (!cur.length) return; drawLb(); lb.classList.add('on'); document.body.style.overflow = 'hidden'; }
function drawLb() { const x = cur[idx]; lbsc.classList.remove('zoom'); lbsc.innerHTML = `<img src="${esc(x.src)}" alt="">`; lbcap.textContent = `${x.cap || ''}  ·  ${idx + 1} / ${cur.length}`; lbsc.querySelector('img').onclick = e => { e.stopPropagation(); lbsc.classList.toggle('zoom'); }; }
function closeLb() { lb.classList.remove('on'); document.body.style.overflow = ''; }
lb.querySelector('.x').onclick = closeLb;
lb.querySelector('.pv').onclick = () => { idx = (idx - 1 + cur.length) % cur.length; drawLb(); };
lb.querySelector('.nx').onclick = () => { idx = (idx + 1) % cur.length; drawLb(); };
lbsc.onclick = e => { if (e.target === lbsc) closeLb(); };
addEventListener('keydown', e => { if (!lb.classList.contains('on')) return; if (e.key === 'Escape') closeLb(); if (e.key === 'ArrowRight') lb.querySelector('.nx').click(); if (e.key === 'ArrowLeft') lb.querySelector('.pv').click(); });
document.querySelectorAll('[data-lb]').forEach(el => el.addEventListener('click', () => {
  const set = el.dataset.lb, i = +el.dataset.i;
  if (set === 'steps') { const list = LB.steps; const target = list[i]; const real = list.filter(x => x.src); openLb('steps', Math.max(0, real.indexOf(target))); }
  else openLb(set, i);
}));

// 3D viewer: loads only when it comes into view, so the page itself is instant.
const host = document.getElementById('hero-model') || document.getElementById('model-host');
if (host && D.model) {
  let started = false;
  const go = () => { if (started) return; started = true; import('./viewer.js').then(m => m.mountViewer(host, D.model)).catch(e => { host.innerHTML = `<div class="v3d"><div class="vload err"><div class="st">The 3D viewer could not start: ${esc(e.message || e)}</div><button onclick="location.reload()">Try again</button></div></div>`; }); };
  new IntersectionObserver((es, o) => { if (es.some(e => e.isIntersecting)) { o.disconnect(); go(); } }, { rootMargin: '200px' }).observe(host);
}
