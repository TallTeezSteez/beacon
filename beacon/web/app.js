// Beacon's dashboard. Everything on screen is drawn from the state the local server sends.
// Data only ever goes in as text (textContent), never as markup.
(() => {
  const token = new URLSearchParams(location.hash.slice(1)).get('t') || sessionStorage.getItem('beacon-token') || '';
  try { sessionStorage.setItem('beacon-token', token); } catch {}
  const $ = (id) => document.getElementById(id);
  const fmt = new Intl.NumberFormat('en-US');
  const SVG = 'http://www.w3.org/2000/svg';
  let state = { sites: [], rules: {} };
  let current = '';
  try { current = localStorage.getItem('beacon-site') || ''; } catch {}
  let view = 'search';  // or 'market'
  try { view = localStorage.getItem('beacon-view') === 'market' ? 'market' : 'search'; } catch {}

  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const svg = (tag, attrs) => { const n = document.createElementNS(SVG, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); return n; };
  const say = (text, bad) => { $('status').textContent = text; $('status').classList.toggle('is-bad', !!bad); };
  const site = () => state.sites.find((s) => s.key === current) || state.sites[0];
  const label = (s, page) => (s.label && s.label[page]) || (page === 'index' ? 'Home' : page);
  const when = (iso) => (iso ? new Date(iso).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : 'never');

  async function call(path, method = 'GET', send) {
    const r = await fetch(path, { method, headers: { 'X-Beacon-Token': token }, body: send ? JSON.stringify(send) : undefined });
    const body = await r.json().catch(() => ({ error: 'Beacon sent something unreadable.' }));
    if (!r.ok) throw new Error(body.error || `Beacon answered ${r.status}.`);
    return body;
  }

  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; }
    catch {
      const t = el('textarea'); t.value = text; document.body.append(t); t.select();
      const ok = document.execCommand('copy'); t.remove(); return ok;
    }
  }

  function table(node, heads, rows, emptyText) {
    node.replaceChildren();
    if (!rows.length) { const p = el('p', 'note', emptyText); node.replaceWith(Object.assign(p, { id: node.id })); return; }
    if (node.tagName !== 'TABLE') { const t = el('table'); t.id = node.id; node.replaceWith(t); node = t; }
    const head = el('tr');
    heads.forEach((h) => head.append(el('th', h.num ? 'num' : '', h.name)));
    const body = el('tbody');
    rows.forEach((r) => { const tr = el('tr'); r.forEach((c, i) => {
      const td = el('td', (heads[i].num ? 'num ' : '') + ((c && c.cls) || ''));
      if (c && c.node) td.append(c.node); else td.textContent = c && c.text !== undefined ? c.text : c;
      tr.append(td);
    }); body.append(tr); });
    const thead = el('thead'); thead.append(head);
    node.append(thead, body);
  }

  // horizontal bars, one row each, with the value printed after the bar
  function bars(node, rows, caption) {
    node.replaceChildren();
    if (!rows.length) return;
    if (caption) node.append(el('p', 'chart__cap', caption));
    const width = Math.max(260, node.clientWidth || 600), rowH = 26;
    const s = svg('svg', { height: rows.length * rowH + 4, role: 'img', 'aria-label': caption || 'Bar chart' });
    node.append(s);
    const probe = rows.map((r) => { const t = svg('text', {}); t.textContent = r.name; s.append(t); return t; });
    const left = Math.ceil(Math.max(...probe.map((t) => t.getComputedTextLength()))) + 12;
    probe.forEach((t) => t.remove());
    const max = Math.max(1, ...rows.map((r) => r.value));
    const room = Math.max(40, width - left - 70);
    rows.forEach((r, i) => {
      const y = i * rowH + 2, w = Math.max(1, (r.value / max) * room);
      const name = svg('text', { x: left - 10, y: y + rowH / 2, dy: '0.35em', 'text-anchor': 'end' }); name.textContent = r.name;
      const val = svg('text', { class: 'val', x: left + w + 6, y: y + rowH / 2, dy: '0.35em' }); val.textContent = r.end || fmt.format(r.value);
      s.append(name, svg('rect', { class: r.soft ? 'bar bar--soft' : 'bar', x: left, y: y + 4, width: w, height: rowH - 10, rx: 3 }), val);
    });
  }

  // a small column chart over days
  function columns(node, days, caption) {
    node.replaceChildren();
    if (!days.length) { node.append(el('p', 'note', 'Nothing recorded yet. Press Refresh numbers.')); return; }
    if (caption) node.append(el('p', 'chart__cap', caption));
    const width = Math.max(260, node.clientWidth || 600), height = 140, bottom = 20, top = 16, left = 28;
    const s = svg('svg', { height, role: 'img', 'aria-label': caption || 'Chart by day' });
    node.append(s);
    const max = Math.max(1, ...days.map((d) => d.value));
    const step = (width - left) / days.length, bw = Math.max(2, step * 0.7);
    [0, max].forEach((v) => {
      const y = height - bottom - (v / max) * (height - bottom - top);
      s.append(svg('line', { class: 'grid', x1: left, x2: width, y1: y, y2: y }));
      const t = svg('text', { x: left - 6, y, dy: '0.35em', 'text-anchor': 'end' }); t.textContent = fmt.format(v); s.append(t);
    });
    days.forEach((d, i) => {
      const h = (d.value / max) * (height - bottom - top), x = left + i * step + (step - bw) / 2;
      const r = svg('rect', { class: 'bar', x, y: height - bottom - h, width: bw, height: Math.max(d.value ? 1 : 0, h), rx: 2 });
      const tip = svg('title', {}); tip.textContent = `${d.day}: ${fmt.format(d.value)}`; r.append(tip); s.append(r);
      if (d.value && days.length <= 16) { const v = svg('text', { class: 'val', x: x + bw / 2, y: height - bottom - h - 4, 'text-anchor': 'middle' }); v.textContent = fmt.format(d.value); s.append(v); }
    });
    [0, days.length - 1].filter((v, i, a) => a.indexOf(v) === i).forEach((i) => {
      const t = svg('text', { x: i === 0 ? left : width, y: height - 4, 'text-anchor': i === 0 ? 'start' : 'end' }); t.textContent = days[i].day.slice(5); s.append(t);
    });
  }

  function draw() {
    const picker = $('site');
    picker.replaceChildren(...state.sites.map((s) => Object.assign(el('option', '', s.name), { value: s.key })));
    const s = site();
    $('empty').hidden = !!s;
    $('site-view').hidden = !s || view !== 'search';
    $('market-view').hidden = !s || view !== 'market';
    [['view-search', 'search'], ['view-market', 'market']].forEach(([id, v]) => { $(id).classList.toggle('is-on', view === v); $(id).setAttribute('aria-pressed', String(view === v)); });
    document.querySelectorAll('.acts .btn').forEach((b) => { b.disabled = !s && b.id !== 'do-add-open'; });
    if (!s) return;
    current = s.key; picker.value = s.key;
    try { localStorage.setItem('beacon-site', current); } catch {}
    const c = s.check, n = s.numbers;
    const read = s.read ? `  ·  ${fmt.format(s.read.pages)} pages read${s.read.stopped ? ` (stopped early: ${s.read.stopped})` : ''}` : '';
    $('where').textContent = `${s.address || 'No address found yet'}  ·  checked ${when(c && c.checked_at)}${read}  ·  numbers from ${when(n && n.gathered_at)}`;
    $('do-tell').hidden = !!s.remote;
    ['tile-dl', 'tile-traffic', 'sec-downloads', 'sec-traffic'].forEach((id) => { $(id).hidden = !s.has_releases; });
    forgetArmed = false; $('do-forget').textContent = 'Remove from list';

    // tiles
    const fix = c ? c.counts.critical + c.counts.warning : null;
    $('t-fix').textContent = fix === null ? '—' : fmt.format(fix);
    $('t-fix').className = 'tile__num ' + (fix === null ? '' : c.counts.critical ? 'is-bad' : fix ? 'is-warn' : 'is-ok');
    $('t-fix-sub').textContent = c ? `${c.counts.critical} serious, ${c.counts.warning} worth fixing, ${c.counts.info} small` : 'Press Check now';
    const aeo = s.aeo;
    const score = aeo && aeo.average !== null && aeo.average !== undefined ? aeo.average : null;
    $('t-score').textContent = score === null ? '—' : fmt.format(score);
    $('t-score').className = 'tile__num ' + (score === null ? '' : score >= 70 ? 'is-ok' : score >= 40 ? 'is-warn' : 'is-bad');
    $('t-score-sub').textContent = score === null ? 'Press Check now' : `${aeo.label || ''}, from ${fmt.format(Object.keys(aeo.pages || {}).length)} pages`;
    const dl = n ? n.downloads.reduce((a, r) => a + r.downloads, 0) : null;
    const before = [...s.history].reverse().find((h) => h.downloads !== null && n && h.day !== n.day);
    $('t-dl').textContent = dl === null ? '—' : fmt.format(dl);
    $('t-dl-sub').textContent = dl === null ? 'Press Refresh numbers' : before ? `${dl - before.downloads >= 0 ? '+' : ''}${fmt.format(dl - before.downloads)} since ${before.day}` : 'all releases, all time';
    const lastDays = [...new Set(s.traffic.map((r) => r.day))].sort().slice(-14);
    const people = s.traffic.filter((r) => r.kind === 'views' && lastDays.includes(r.day)).reduce((a, r) => a + r.people, 0);
    $('t-traffic').textContent = s.traffic.length ? fmt.format(people) : '—';
    const gaps = n ? n.keywords.filter((r) => r.on_page !== 'yes' && r.engines >= 2).length : null;
    $('t-gaps').textContent = gaps === null ? '—' : fmt.format(gaps);
    $('t-gaps-sub').textContent = n ? `of ${fmt.format(n.keywords.length)} phrases, seen on 2 or more search engines` : '';

    // can an AI quote this page?
    const sig = (c ? c.pages : []).filter((p) => p.signals);
    const yes = (ok) => ({ node: el('span', `pill pill--${ok ? 'yes' : 'no'}`, ok ? 'yes' : 'no') });
    const opens = sig.filter((p) => p.signals.answer_first).length;
    $('t-answer').textContent = sig.length ? `${fmt.format(opens)} of ${fmt.format(sig.length)}` : '—';
    $('t-answer-sub').textContent = sig.length ? 'pages with a short, clear answer under the main heading' : 'Press Check now';
    const maybe = (v) => (v === undefined ? '—' : yes(v));  // a check saved before Beacon read this fact
    table($('ai-table'), [{ name: 'Page' }, { name: 'Answer up top' }, { name: 'Opening names the topic' }, { name: 'A figure in the opening' }, { name: 'Shows a date' }, { name: 'Says who is behind it' }, { name: 'Question headings', num: true }, { name: 'Figures', num: true }, { name: 'Lists', num: true }],
      sig.slice(0, 200).map((p) => [label(s, p.page), yes(p.signals.answer_first), maybe(p.signals.on_topic), maybe(p.signals.fact_up_top), yes(p.signals.dated), yes(p.signals.names_who), fmt.format(p.signals.questions), fmt.format(p.signals.figures), fmt.format(p.signals.lists)]),
      c ? 'Press Check now to read these off each page.' : 'No check yet. Press Check now.');

    // the plan: what to do first, and a brief a chat assistant can read
    const plan = s.plan;
    $('sec-plan').hidden = !plan;
    const planBox = $('plan'); planBox.replaceChildren();
    if (plan) {
      $('plan-note').textContent = plan.headline +
        (plan.score !== null && plan.score !== undefined ? ` The AI-answer score is ${plan.score} (${plan.score_label}).` : '') +
        (plan.counts.critical ? ' The score reads the writing and structure; the serious fixes above still matter.' : '');
      const words = { critical: 'serious', warning: 'worth fixing', info: 'small' };
      plan.actions.slice(0, 6).forEach((a, i) => {
        const card = el('article', 'plan');
        const head = el('div', 'plan__head');
        head.append(el('span', 'plan__n', String(i + 1)), el('h3', 'plan__title', a.title),
          el('span', `pill pill--${a.severity}`, words[a.severity] || a.severity),
          el('span', 'pill', a.effort === 'quick' ? 'quick win' : a.effort));
        card.append(head, el('p', 'plan__why', a.why));
        const steps = el('ol', 'plan__steps');
        a.steps.forEach((step) => steps.append(el('li', '', step)));
        card.append(steps);
        if (a.pages.length) {
          const names = a.pages.slice(0, 8).map((p) => label(s, p.page)).join(', ');
          card.append(el('p', 'plan__pages', `Pages: ${names}${a.pages.length > 8 ? ` and ${a.pages.length - 8} more` : ''}`));
        }
        planBox.append(card);
      });
      if (!plan.actions.length) planBox.append(el('p', 'allclear', 'Nothing to fix. The plan will fill in when a check finds something.'));
    }

    // search data imported from a file
    const search = s.search;
    $('sec-search').hidden = !search;
    if (search) {
      $('search-note').textContent = `${search.summary}. Read from a file you downloaded; nothing was sent anywhere.`;
      table($('search-table'), search.heads.map((h) => ({ name: h })), search.body.map((row) => row.map((cell) => String(cell ?? ''))), 'No rows.');
    }

    // changed by accident?
    const serious = (c && c.changed && c.changed.serious) || [];
    $('sec-changed').hidden = !serious.length;
    $('changed').replaceChildren(...serious.map((t) => el('li', '', t)));

    // since the last check: what got fixed, what is new
    const since = s.since;
    const moved = since ? since.fixed.length + since.new.length : 0;
    $('sec-since').hidden = !moved;
    if (moved) {
      const plain = (kind) => kind.replace(/-/g, ' ');
      $('since-note').textContent = `Set against ${/^\d{4}-/.test(since.since) ? 'the check on ' + since.since : since.since}: ${fmt.format(since.fixed.length)} fixed, ${fmt.format(since.new.length)} new.`;
      const line = (word, cls, r) => { const li = el('li'); li.append(el('span', `pill pill--${cls}`, word), ` ${label(s, r.page)}: ${plain(r.kind)}`); return li; };
      $('since').replaceChildren(...since.fixed.slice(0, 30).map((r) => line('fixed', 'yes', r)), ...since.new.slice(0, 30).map((r) => line('new', 'no', r)));
    }

    // what to fix
    const box = $('fix'); box.replaceChildren();
    if (!c) { $('fix-note').textContent = 'No check yet. Press Check now.'; }
    else if (!c.issues.length) { $('fix-note').textContent = ''; box.append(el('p', 'allclear', `Nothing to fix. ${c.pages.length} pages passed every check${c.live ? ', on the live site too' : ''}.`)); }
    else {
      $('fix-note').textContent = 'Most serious first. Each one says what it means and how to fix it.';
      const groups = new Map();
      c.issues.forEach((i) => { if (!groups.has(i.kind)) groups.set(i.kind, []); groups.get(i.kind).push(i); });
      groups.forEach((list, kind) => {
        const rule = state.rules[kind] || { severity: list[0].severity, means: kind, fix: '' };
        const card = el('article', `issue issue--${rule.severity}`);
        const head = el('div', 'issue__head');
        head.append(el('span', `pill pill--${rule.severity}`, rule.severity === 'critical' ? 'serious' : rule.severity === 'warning' ? 'worth fixing' : 'small'), el('span', 'issue__means', rule.means));
        const where = el('ul', 'issue__where');
        list.slice(0, 12).forEach((i) => where.append(el('li', '', `${label(s, i.page)}${i.detail ? ': ' + i.detail : ''}`)));
        if (list.length > 12) where.append(el('li', '', `and ${list.length - 12} more`));
        card.append(head, el('p', 'issue__fix', rule.fix), where);
        box.append(card);
      });
    }

    // downloads
    const byPage = new Map();
    (n ? n.downloads : []).forEach((r) => byPage.set(r.page, (byPage.get(r.page) || 0) + r.downloads));
    bars($('dl-chart'), [...byPage].sort((a, b) => b[1] - a[1]).map(([p, v]) => ({ name: label(s, p), value: v })));
    if (!n) $('dl-chart').append(el('p', 'note', 'Nothing gathered yet. Press Refresh numbers.'));
    const trend = s.history.filter((h) => h.downloads !== null);
    $('dl-trend').replaceChildren();
    if (trend.length >= 2) columns($('dl-trend'), trend.map((h) => ({ day: h.day, value: h.downloads })), 'All downloads, each time Beacon looked');
    table($('dl-table'), [{ name: 'App' }, { name: 'Version' }, { name: 'Released' }, { name: 'For' }, { name: 'Downloads', num: true }],
      (n ? n.downloads : []).slice().sort((a, b) => (a.released < b.released ? 1 : -1)).map((r) => [label(s, r.page), r.version, r.released, r.platform, fmt.format(r.downloads)]), 'No releases found.');

    // release-page traffic
    const perDay = new Map();
    s.traffic.filter((r) => r.kind === 'views').forEach((r) => perDay.set(r.day, (perDay.get(r.day) || 0) + r.people));
    columns($('traffic-chart'), [...perDay].sort().map(([day, value]) => ({ day, value })), perDay.size ? 'Visitors per day, all release pages' : '');

    // ranks
    table($('ranks-table'), [{ name: 'Page' }, { name: 'Phrase' }, { name: 'You' }, { name: 'First three results' }],
      (n ? n.ranks : []).map((r) => [label(s, r.page), r.phrase, r.position ? { text: `number ${r.position}`, cls: '' } : { text: 'not shown', cls: 'is-warn' }, r.first]),
      n ? 'Nothing here yet. Search engines turn away automatic rank checks, so ask the site-scout helper to look, or add the site to Bing Webmaster Tools and Google Search Console for real rankings.' : 'Nothing gathered yet. Press Refresh numbers.');

    // keywords
    const kwPage = $('kw-page');
    const pages = [...new Set((n ? n.keywords : []).map((r) => r.page))];
    const keep = kwPage.value;
    kwPage.replaceChildren(...pages.map((p) => Object.assign(el('option', '', label(s, p)), { value: p })));
    if (pages.includes(keep)) kwPage.value = keep;
    const rank = { no: 0, partly: 1, yes: 2 };
    const rows = (n ? n.keywords : []).filter((r) => r.page === kwPage.value && (!$('kw-gaps').checked || r.on_page !== 'yes'))
      .sort((a, b) => b.engines - a.engines || rank[a.on_page] - rank[b.on_page] || a.phrase.localeCompare(b.phrase)).slice(0, 40);
    table($('kw-table'), [{ name: 'Phrase people type' }, { name: 'Seen on' }, { name: 'Missing words' }, { name: 'On the page?' }],
      rows.map((r) => [r.phrase, r.kind === 'starting phrase' ? 'your starting phrase' : `${r.engines} of 3`, r.missing || '',
        { node: el('span', `pill pill--${r.on_page}`, r.on_page === 'yes' ? 'yes' : r.on_page === 'partly' ? 'some words' : 'no') }]),
      n ? 'Every phrase for this page already uses the page\'s words.' : 'Nothing gathered yet. Press Refresh numbers.');

    // questions people ask
    const asked = ((n && n.questions) || []).slice().sort((a, b) => (a.heading === 'yes') - (b.heading === 'yes') || b.engines - a.engines || a.question.localeCompare(b.question)).slice(0, 60);
    table($('q-table'), [{ name: 'Page' }, { name: 'Question people type' }, { name: 'Seen on' }, { name: 'A heading asks it' }, { name: 'Words the page never uses' }],
      asked.map((r) => [label(s, r.page), r.question, `${r.engines} of 3`, yes(r.heading === 'yes'), r.missing || '']),
      n ? 'No questions found. They come from each page\'s starting phrases (the "seeds" in the site\'s beacon.json); press Refresh numbers after adding some.' : 'Nothing gathered yet. Press Refresh numbers.');

    // mentions
    const m = $('mentions'); m.replaceChildren();
    if (!n) m.append(el('p', 'note', 'Nothing gathered yet. Press Refresh numbers.'));
    else if (!n.mentions.length) m.append(el('p', 'note', 'Nobody has posted the site\'s address on those three yet.'));
    else { const ul = el('ul', 'plain'); n.mentions.forEach((x) => { const li = el('li', '', `${x.where}, ${x.when}: ${x.title} `); if (/^https:\/\//.test(x.address)) li.append(Object.assign(el('a', '', 'open'), { href: x.address, rel: 'noopener', target: '_blank' })); ul.append(li); }); m.append(ul); }

    // phrases for each page: only redrawn when what is saved changes, so typing is never wiped
    const phRows = s.phrases || [];
    $('sec-phrases').hidden = !phRows.length;
    const phSig = JSON.stringify([s.key, phRows]);
    if (phSig !== phrasesShown) {
      phrasesShown = phSig;
      table($('ph-table'), [{ name: 'Page' }, { name: 'Starting phrases' }, { name: 'Found for' }, { name: 'Set in' }],
        phRows.map((r) => {
          const box = (value, hint, what) => { const i = Object.assign(el('input'), { type: 'text', value, placeholder: hint, autocomplete: 'off', spellcheck: false, maxLength: 480 }); i.dataset.page = r.page; i.dataset.what = what; i.setAttribute('aria-label', `${r.label}: ${what === 'seeds' ? 'starting phrases' : 'the phrase it should be found for'}`); return i; };
          return [r.label, { node: box(r.seeds.join(', '), 'like: duct size calculator, duct sizing chart', 'seeds') },
            { node: box(r.target, r.seeds.length ? `uses: ${r.seeds[0]}` : 'the first starting phrase', 'target') }, r.from || '—'];
        }), '');
      $('ph-note').textContent = '';
    }

    // pages
    const w = new Map((n ? n.weight : []).map((r) => [r.page, r]));
    table($('pages-table'), [{ name: 'Page' }, { name: 'Meant to be found for' }, { name: 'AI score', num: true }, { name: 'Title', num: true }, { name: 'Description', num: true }, { name: 'Words', num: true }, { name: 'Words a sentence', num: true }, { name: 'First load, KB', num: true }, { name: 'Later pictures, KB', num: true }, { name: 'Server, ms', num: true }],
      (c ? c.pages : []).map((p) => { const x = w.get(p.page) || {}; return [label(s, p.page), p.target || '—',
        { text: p.aeo === undefined || p.aeo === null ? '—' : p.aeo, cls: p.aeo >= 70 ? 'is-ok' : p.aeo !== null && p.aeo < 40 ? 'is-warn' : '' },
        { text: p.title_chars, cls: p.title_chars > 60 || p.title_chars < 10 ? 'is-warn' : '' }, { text: p.description_chars, cls: p.description_chars > 160 || p.description_chars < 70 ? 'is-warn' : '' },
        fmt.format(p.words), p.sentence_words ? { text: p.sentence_words, cls: p.sentence_words > 25 ? 'is-warn' : '' } : '—', x.first_load_kb !== undefined ? { text: fmt.format(x.first_load_kb), cls: x.first_load_kb > 400 ? 'is-warn' : '' } : '—',
        x.later_pictures_kb !== undefined ? fmt.format(x.later_pictures_kb) : '—', x.server_answer_ms ? fmt.format(x.server_answer_ms) : '—']; }),
      'No check yet. Press Check now.');

    // what Beacon can't see
    const notes = [...((n && n.notes) || []),
      'How often each phrase is searched, and your real Google rankings: free from Google Search Console once the site is added there.',
      'Links from other sites, and Bing\'s own search counts: free from Bing Webmaster Tools once the site is added there.',
      'Whether ChatGPT, Perplexity or Claude quote the site: there is no free way to ask them in bulk. The free view is Bing Webmaster Tools\' AI Performance report, which shows when Copilot and Bing\'s AI answers cite your pages.'];
    $('notes').replaceChildren(...notes.map((t) => el('li', '', t)));
    drawMarket(s);
  }

  // ---------- the marketing view: the notebook kept beside the check. Beacon sends nothing anywhere from here.
  async function change(body, done) {
    const s = site(); if (!s) return;
    try {
      const r = await call(`/api/site/${encodeURIComponent(s.key)}/market`, 'POST', body);
      state = r.state; draw();
      say(done ? done(r.said || []) : (r.said || [])[0] || 'Saved.');
    } catch (err) { say(err.message, true); }
  }
  const stepsOpen = new Set();  // which "show more" parts of the plan's cards are open
  const button = (text, cls, onClick) => { const b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', onClick); return b; };
  const copy = (text) => button('Copy', 'link', async (e) => {
    try { await navigator.clipboard.writeText(text); e.target.textContent = 'Copied'; setTimeout(() => { e.target.textContent = 'Copy'; }, 1500); }
    catch { say('Select the text and copy it by hand.', true); }
  });
  // removing asks twice
  const remover = (what, id) => { let armed = false; return button('Remove', 'link', (e) => { if (!armed) { armed = true; e.target.textContent = 'Press again to remove'; return; } change({ do: 'remove', what, id }); }); };
  let cardShown = '';
  let phrasesShown = '';
  $('ph-save').addEventListener('click', async () => {
    const s = site(); if (!s) return;
    const pages = new Map();
    document.querySelectorAll('#ph-table input').forEach((i) => { const row = pages.get(i.dataset.page) || { page: i.dataset.page }; row[i.dataset.what] = i.value; pages.set(i.dataset.page, row); });
    try {
      const r = await call(`/api/site/${encodeURIComponent(s.key)}/phrases`, 'POST', { pages: [...pages.values()] });
      phrasesShown = ''; state = r.state; draw();
      say((r.said || [])[0] || 'Saved.'); $('ph-note').textContent = 'Saved.';
    } catch (err) { say(err.message, true); $('ph-note').textContent = err.message; }
  });

  function drawMarket(s) {
    const m = s.market || { kind: '', kinds: {} };
    $('m-where').textContent = `${s.name}  ·  ${m.kind ? m.kinds[m.kind] : 'marketing not started'}`;
    $('m-start').hidden = !!m.kind;
    $('m-body').hidden = !m.kind;
    if (!m.kind) {
      $('m-kinds').replaceChildren(...Object.entries(m.kinds).map(([kind, text]) => button(text, 'btn', () => change({ do: 'kind', kind }))));
      return;
    }

    // tiles
    $('m-t-plan').textContent = `${fmt.format(m.done)} of ${fmt.format(m.steps)}`;
    $('m-t-plan').className = 'tile__num ' + (m.done === m.steps ? 'is-ok' : '');
    $('m-t-places').textContent = fmt.format(m.places.filter((p) => p.status === 'live').length);
    $('m-t-posts').textContent = fmt.format(m.posts.filter((p) => p.status === 'posted').length);
    const waiting = m.posts.filter((p) => p.status !== 'posted').length;
    $('m-t-posts-sub').textContent = `posted${waiting ? `, ${fmt.format(waiting)} waiting` : ''}`;

    // one step, as a card
    // a part of a card that a small button opens and closes; what is open is remembered, so saving something doesn't fold it shut
    const fold = (key, closed, opened, block) => {
      const b = button('', 'linkish', () => { stepsOpen.has(key) ? stepsOpen.delete(key) : stepsOpen.add(key); show(); });
      const show = () => { const on = stepsOpen.has(key); block.hidden = !on; b.textContent = on ? opened : closed; b.setAttribute('aria-expanded', String(on)); };
      show();
      return b;
    };
    const stepCard = (st, open, where) => {
      const card = el('article', `issue ${st.done ? 'issue--done' : st.costs ? 'issue--warning' : 'issue--info'}`);
      const head = el('div', 'issue__head step');
      const tick = el('label', 'step__tick');
      const box = Object.assign(el('input'), { type: 'checkbox', checked: st.done, disabled: st.by_beacon });
      box.addEventListener('change', () => change({ do: 'tick', id: st.id, done: box.checked }));
      tick.append(box, el('span', 'issue__means', st.title));
      head.append(tick);
      if (st.by_beacon) {
        const pill = el('span', `pill ${st.done ? 'pill--yes' : ''}`, st.done ? 'Beacon ticked this' : 'Beacon ticks this');
        pill.title = 'Beacon ticks this step itself, when its own check or numbers show it is done. You can\'t tick it by hand.';
        head.append(pill);
      }
      if (st.costs) head.append(el('span', 'pill pill--warning', 'costs money'));
      card.append(head);
      if (open) card.append(el('p', '', st.why), el('p', 'issue__fix', st.how));
      const acts = el('div', 'step__acts');

      // what holds the step back: the pages, and what is wrong on each
      if (st.items.length) {
        const held = el('div', 'step__more');
        st.items.forEach((g) => {
          held.append(el('p', '', g.means), el('p', 'issue__fix', g.fix));
          const list = el('ul', 'step__pages');
          g.pages.forEach((p) => { const li = el('li'); li.append(el('strong', '', p.page)); if (p.detail) li.append(el('span', 'note', `  ${p.detail}`)); list.append(li); });
          held.append(list);
        });
        held.append(button('Open the Search view', 'btn', () => setView('search')));
        acts.append(fold(`${where}:${st.id}:held`, `${st.detail}: show which`, `${st.detail}: hide`, held));
        card.append(held);
      } else if (st.detail) acts.append(el('span', 'note', st.detail));

      // more words: what it is, step by step, and when it counts as done
      const more = el('div', 'step__more');
      if (!open) more.append(el('p', '', st.why), el('p', 'issue__fix', st.how));
      st.more.forEach((line) => {
        const cut = line.indexOf(': ');
        const p = el('p');
        if (cut > 0 && cut < 28) p.append(el('strong', '', line.slice(0, cut + 1)), line.slice(cut + 1)); else p.textContent = line;
        more.append(p);
      });
      if (st.by_beacon && !st.done) more.append(el('p', 'note', 'The box is greyed out because Beacon ticks this step itself, when its own check or numbers show it is done.'));
      if (more.childNodes.length) { acts.append(fold(`${where}:${st.id}:more`, 'Show more', 'Show less', more)); card.append(more); }
      if (acts.childNodes.length) card.insertBefore(acts, card.querySelector('.step__more'));
      return card;
    };
    const todo = m.plan.filter((st) => !st.done && !st.costs).slice(0, 3);
    $('m-next').replaceChildren(...(todo.length ? todo.map((st) => stepCard(st, true, 'next')) : [el('p', 'allclear', 'Every free step on the plan is done. Keep the rhythm going.')]));
    const plan = $('m-plan'); plan.replaceChildren();
    let group = '';
    m.plan.forEach((st) => {
      if (st.group !== group) { group = st.group; plan.append(el('h3', 'group', group)); }
      plan.append(stepCard(st, !st.done, 'plan'));
    });

    // the business card: only redrawn when what is saved changes, so typing is never wiped
    const sig = JSON.stringify([s.key, m.kind, m.card]);
    if (sig !== cardShown) {
      cardShown = sig;
      const form = $('m-card'); form.replaceChildren();
      m.fields.forEach((f) => {
        const wrap = el('label', 'field');
        const input = Object.assign(el('input'), { type: 'text', name: f.key, value: m.card[f.key] || '', placeholder: f.hint, autocomplete: 'off' });
        wrap.append(el('span', '', f.label), input);
        form.append(wrap);
      });
      form.append(Object.assign(el('button', 'btn btn--main', 'Save the card'), { type: 'submit' }));
    }

    // review message (local businesses, once the review link is saved)
    $('m-sec-review').hidden = !m.review_ask;
    $('m-review').replaceChildren(m.review_ask, ' ', copy(m.review_ask));

    // places
    table($('m-places'), [{ name: 'Place' }, { name: 'Where it stands' }, { name: 'Its address, once live' }],
      m.places.map((p) => {
        const name = el('div'); name.append(el('strong', '', p.name), el('div', 'note', p.about));
        const link = Object.assign(el('input'), { type: 'text', value: p.link || '', placeholder: 'https://…', autocomplete: 'off', spellcheck: false });
        link.setAttribute('aria-label', `${p.name}: address of the listing`);
        const pick = el('select'); pick.setAttribute('aria-label', `${p.name}: where it stands`);
        ['not yet', 'sent in', 'live'].forEach((v) => pick.append(Object.assign(el('option', '', v), { value: v })));
        pick.value = p.status;
        const save = () => change({ do: 'place', name: p.name, status: pick.value, link: link.value });
        pick.addEventListener('change', save); link.addEventListener('change', save);
        return [{ node: name }, { node: pick }, { node: link }];
      }), '');

    // tagged links
    table($('m-links'), [{ name: 'Link to post' }, { name: 'Going to' }, { name: 'For' }, { name: 'Made' }, { name: '' }],
      m.links.map((l) => { const cell = el('div'); cell.append(el('span', 'mono', l.url), ' ', copy(l.url)); return [{ node: cell }, l.where, l.what || '', l.day, { node: remover('link', l.id) }]; }),
      'No tagged links yet. Make one above before you post a link anywhere.');

    // ideas, from what people ask
    table($('m-ideas'), [{ name: 'Idea' }, { name: 'Page' }, { name: 'Seen on' }, { name: '' }],
      m.ideas.map((i) => [i.text, i.page, `${i.seen} of 3`, { node: button('Start a post', 'link', () => { $('m-post-text').value = i.text.replace(/^Answer "(.*)"$/, '$1') + '\n\n'; $('m-post-text').focus(); }) }]),
      'No ideas yet. Give the pages starting phrases, then press Refresh numbers in the Search view.');

    // posts
    const next = { draft: ['ready', 'Mark ready'], ready: ['posted', 'Mark posted'], posted: ['draft', 'Back to draft'] };
    $('m-posts').replaceChildren(...m.posts.map((p) => {
      const card = el('article', `issue ${p.status === 'posted' ? 'issue--done' : 'issue--info'}`);
      const head = el('div', 'issue__head');
      head.append(el('span', `pill ${p.status === 'posted' ? 'pill--yes' : p.status === 'ready' ? 'pill--info' : ''}`, p.status), el('span', 'note', `${p.where ? p.where + '  ·  ' : ''}${p.day}`));
      const acts = el('div', 'row');
      acts.append(button(next[p.status][1], 'btn', () => change({ do: 'post-status', id: p.id, status: next[p.status][0] })), copy(p.text), remover('post', p.id));
      card.append(head, el('p', 'post-text', p.text), acts);
      return card;
    }));
  }
  $('m-card').addEventListener('submit', (e) => {
    e.preventDefault();
    const card = {}; new FormData(e.target).forEach((v, k) => { card[k] = v; });
    cardShown = ''; change({ do: 'card', card });
  });
  $('m-link').addEventListener('submit', (e) => {
    e.preventDefault();
    change({ do: 'link', page: $('m-link-page').value, where: $('m-link-where').value, medium: $('m-link-medium').value, what: $('m-link-what').value }, () => 'Link made. Copy it from the list.');
  });
  $('m-post').addEventListener('submit', (e) => {
    e.preventDefault();
    change({ do: 'post', text: $('m-post-text').value, where: $('m-post-where').value }, (said) => { $('m-post-text').value = ''; $('m-post-where').value = ''; return said[0] || 'Saved.'; });
  });

  async function act(action, working, done) {
    const s = site(); if (!s) return;
    const buttons = document.querySelectorAll('.btn'); buttons.forEach((b) => { b.disabled = true; });
    say(working);
    try {
      const r = await call(`/api/site/${encodeURIComponent(s.key)}/${action}`, 'POST');
      state = r.state; draw();
      say(done(r.said || []));
    } catch (err) { say(err.message, true); }
    buttons.forEach((b) => { b.disabled = false; });
  }
  const firstLine = (said) => said.find((t) => t.startsWith('Beacon check')) || said[0] || 'Checked.';
  $('do-check').addEventListener('click', () => act('check', site() && site().remote ? 'Reading the live site page by page. A big site takes a few minutes…' : 'Checking every page, and the live site…', firstLine));

  // add a site by its address or folder, then check it straight away
  const showAdd = (on) => { $('add-form').hidden = !on; if (on) $('add-where').focus(); };
  $('do-add-open').addEventListener('click', () => showAdd($('add-form').hidden));
  $('add-cancel').addEventListener('click', () => showAdd(false));
  $('add-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const where = $('add-where').value.trim(); if (!where) return;
    say('Finding the site…');
    try {
      const r = await call('/api/sites/add', 'POST', { where });
      state = r.state; current = r.added; $('add-where').value = ''; showAdd(false); draw();
      $('do-check').click();
    } catch (err) { say(err.message, true); }
  });

  // taking a site off the list asks twice, and removes nothing from disk
  let forgetArmed = false;
  $('do-forget').addEventListener('click', async () => {
    const s = site(); if (!s) return;
    if (!forgetArmed) { forgetArmed = true; $('do-forget').textContent = 'Press again to take it off the list (its saved numbers stay on this computer)'; return; }
    try { const r = await call(`/api/site/${encodeURIComponent(s.key)}/forget`, 'POST'); state = r.state; current = ''; draw(); say(`${s.name} is off the list.`); }
    catch (err) { say(err.message, true); }
  });
  $('do-numbers').addEventListener('click', () => act('numbers', 'Gathering numbers. This takes a minute or two…', () => 'Numbers are up to date.'));
  $('do-tell').addEventListener('click', () => act('tell', 'Telling Bing…', (said) => said[said.length - 1] || 'Done.'));
  $('do-brief').addEventListener('click', async () => {
    const s = site(); if (!s) return;
    say('Writing the brief…');
    try {
      const r = await call(`/api/site/${encodeURIComponent(s.key)}/brief`, 'POST');
      const ok = await copyText(r.brief || '');
      $('brief-note').textContent = ok ? 'Copied. Paste it into your chat assistant.' : 'Select the brief below and copy it.';
      say(ok ? 'Brief copied. Paste it into your chat assistant.' : 'Brief ready below.');
      if (!ok) $('plan').append(el('pre', 'brief-text', r.brief || ''));
    } catch (err) { say(err.message, true); }
  });
  $('do-accept').addEventListener('click', () => act('accept', 'Saving the new version as the one to guard…', () => 'Done. Beacon now guards the new version.'));
  $('site').addEventListener('change', (e) => { current = e.target.value; draw(); });
  $('kw-page').addEventListener('change', draw);
  $('kw-gaps').addEventListener('change', draw);
  let timer = 0;
  addEventListener('resize', () => { clearTimeout(timer); timer = setTimeout(draw, 150); });

  const setView = (v) => { view = v; try { localStorage.setItem('beacon-view', v); } catch {} draw(); };
  $('view-search').addEventListener('click', () => setView('search'));
  $('view-market').addEventListener('click', () => setView('market'));

  call('/api/state').then((s) => { state = s; draw(); }).catch((err) => { $('site-view').hidden = true; say(`${err.message} Close this tab and start Beacon again.`, true); });
})();
