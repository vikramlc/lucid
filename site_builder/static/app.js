{
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const store = {
    get(k, d) { try { const v = JSON.parse(localStorage.getItem('lucid:' + k)); return v ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem('lucid:' + k, JSON.stringify(v)); } catch { /* private mode */ } },
  };
  const saved = new Set(store.get('saved', []));
  const read = new Set(store.get('read', []));
  const affinity = store.get('affinity', {});   // tag -> weight, for "For you"

  // ---- generated cover art: deterministic per article, drawn in the page's own colours ----
  const hash = str => { let h = 2166136261; for (const ch of str) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };
  const rng = seed => () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const MOTIF = { 'Agents': 'net', 'Reasoning': 'net', 'Retrieval & memory': 'net', 'Coding': 'net', 'Systems & hardware': 'net',
    'Audio & speech': 'wave', 'Video': 'wave', 'Robotics': 'wave', 'World models': 'wave', 'Reinforcement learning': 'wave',
    'Vision': 'dots', 'Image generation': 'dots', 'Multimodal': 'dots', 'Science': 'dots' };
  function cover(seed, tags) {
    const r = rng(hash(seed));
    const motif = MOTIF[tags[0]] || 'grid';
    const W = 320, H = 180, ink = 'var(--ink)', red = 'var(--red)';
    let g = '';
    if (motif === 'grid') {               // an attention map
      const cols = 16, rows = 9, cw = W / cols, ch = H / rows, hot = [Math.floor(r() * cols), Math.floor(r() * cols)];
      const cells = [];
      for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
        const diag = Math.exp(-(((x / cols) - (y / rows)) ** 2) * 18);
        cells.push({ x, y, v: 0.15 * r() + 0.7 * diag * r() + (hot.includes(x) ? 0.45 * r() : 0) });
      }
      const top = cells.map(c => c.v).sort((a, b) => b - a)[2];   // the 3 strongest cells glow red
      for (const { x, y, v } of cells) {
        if (v < 0.08) continue;
        const accent = v >= top;
        g += `<rect x="${(x * cw + 1).toFixed(1)}" y="${(y * ch + 1).toFixed(1)}" width="${(cw - 2).toFixed(1)}" height="${(ch - 2).toFixed(1)}" fill="${accent ? red : ink}" opacity="${accent ? 1 : Math.min(v, 0.85).toFixed(2)}"/>`;
      }
    } else if (motif === 'net') {         // agents and reasoning: a graph of steps
      const pts = Array.from({ length: 15 }, () => [20 + r() * (W - 40), 18 + r() * (H - 36)]);
      for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) {
        const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]);
        if (d < 85) g += `<line x1="${pts[i][0].toFixed(1)}" y1="${pts[i][1].toFixed(1)}" x2="${pts[j][0].toFixed(1)}" y2="${pts[j][1].toFixed(1)}" stroke="${ink}" stroke-width="1.5" opacity=".45"/>`;
      }
      const path = pts.slice(0, 5).map(p => p.map(n => n.toFixed(1)).join(',')).join(' ');
      g += `<polyline points="${path}" fill="none" stroke="${red}" stroke-width="3"/>`;
      pts.forEach((p, i) => { g += `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${i < 5 ? 7 : 4 + r() * 3}" fill="${i < 5 ? red : ink}"/>`; });
    } else if (motif === 'wave') {        // signals over time
      for (let k = 0; k < 9; k++) {
        const f = 1.5 + r() * 4, ph = r() * 6.28, amp = 6 + r() * 16, y0 = 14 + k * 19;
        let d = '';
        for (let x = 0; x <= W; x += 8) d += `${x === 0 ? 'M' : 'L'}${x},${(y0 + Math.sin(x / W * f * 6.28 + ph) * amp * Math.sin(x / W * 3.14)).toFixed(1)}`;
        g += `<path d="${d}" fill="none" stroke="${k === 4 ? red : ink}" stroke-width="${k === 4 ? 3.5 : 1.6}" opacity="${k === 4 ? 1 : 0.55}"/>`;
      }
    } else {                              // dots: images seen as a field of samples
      const cx = W * (0.3 + r() * 0.4), cy = H * (0.3 + r() * 0.4);
      for (let y = 10; y < H; y += 16) for (let x = 10; x < W; x += 16) {
        const d = Math.hypot(x - cx, y - cy) / 160, rad = Math.max(0, 6.5 * (1 - d) + r() * 1.5 - 0.5);
        if (rad > 0.6) g += `<circle cx="${x}" cy="${y}" r="${rad.toFixed(1)}" fill="${rad > 6 ? red : ink}" opacity="${rad > 6 ? 1 : 0.75}"/>`;
      }
    }
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${g}</svg>`;
  }
  const paintCovers = (root = document) => $$('.cover[data-seed]', root).forEach(el => {
    if (!el.firstChild) el.innerHTML = cover(el.dataset.seed, (el.dataset.tags || '').split(','));
  });

  // ---- saving ----
  function syncSave(btn) {
    const on = saved.has(btn.dataset.slug);
    btn.setAttribute('aria-pressed', on);
    btn.textContent = on ? 'Saved' : 'Save';
  }
  document.addEventListener('click', e => {
    const btn = e.target.closest('button.save');
    if (!btn) return;
    const slug = btn.dataset.slug;
    if (saved.has(slug)) saved.delete(slug);
    else {
      saved.add(slug);
      (btn.dataset.tags || document.body.dataset.tags || '').split(',').filter(Boolean)
        .forEach(t => { affinity[t] = (affinity[t] || 0) + 2; });
      store.set('affinity', affinity);
    }
    store.set('saved', [...saved]);
    $$(`button.save[data-slug="${CSS.escape(slug)}"]`).forEach(syncSave);
  });

  // ---- home page feed ----
  const dataEl = $('#data');
  if (dataEl) {
    const items = JSON.parse(dataEl.textContent);
    const st = { q: '', tag: '', level: '', kind: '', build: false, unread: false, sort: store.get('sort', 'date') };
    const feed = $('#feed'), status = $('#status');
    $('#sort').value = st.sort;

    const today = new Date(); today.setHours(0, 0, 0, 0);
    const toDate = iso => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d); };
    const dayLabel = iso => {
      const d = toDate(iso), diff = Math.round((today - d) / 864e5);
      const long = d.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
      return diff === 0 ? ['Today', long] : diff === 1 ? ['Yesterday', long] : [long, d.getFullYear() !== today.getFullYear() ? String(d.getFullYear()) : ''];
    };
    const forYou = a => a.tags.reduce((s, t) => s + (affinity[t] || 0), 0) + a.score / 10;

    const cardHTML = a => `
      <article class="card${read.has(a.slug) ? ' read' : ''}">
        <a href="a/${esc(a.slug)}.html">
          <div class="cover" data-seed="${esc(a.slug)}" data-tags="${esc(a.tags.join(','))}"></div>
          <span class="strip-tag">${esc(a.tags.join(' · '))}${a.kind === 'video' ? ' · Video' : ''}</span>
          <h3>${esc(a.headline)}</h3>
          <p class="one">${esc(a.one)}</p>
        </a>
        <div class="card-foot">
          <span>${a.min} min · ${esc(a.level[0].toUpperCase() + a.level.slice(1))}</span>
          <span class="verdict v-${esc(a.verdict)}">${esc(a.vlabel)}</span>
          ${a.build ? '<span>Build guide</span>' : ''}
          <button type="button" class="save" data-slug="${esc(a.slug)}" data-tags="${esc(a.tags.join(','))}" aria-pressed="false">Save</button>
        </div>
      </article>`;

    function render() {
      const savedOnly = location.hash === '#saved';
      $('#savedbar').hidden = !savedOnly;
      const words = st.q.toLowerCase().split(/\s+/).filter(Boolean);
      let list = items.filter(a => {
        if (savedOnly && !saved.has(a.slug)) return false;
        if (st.tag && !a.tags.includes(st.tag)) return false;
        if (st.level && a.level !== st.level) return false;
        if (st.kind && a.kind !== st.kind) return false;
        if (st.build && !a.build) return false;
        if (st.unread && read.has(a.slug)) return false;
        if (words.length) {
          const hay = `${a.headline} ${a.one} ${a.tldr} ${a.title} ${a.by} ${a.tags.join(' ')}`.toLowerCase();
          return words.every(w => hay.includes(w));
        }
        return true;
      });
      const by = { date: (a, b) => b.date.localeCompare(a.date) || b.score - a.score, buzz: (a, b) => b.score - a.score,
        pub: (a, b) => (b.pub || b.date).localeCompare(a.pub || a.date), quick: (a, b) => a.min - b.min,
        foryou: (a, b) => forYou(b) - forYou(a) };
      list.sort(by[st.sort] || by.date);

      status.textContent = savedOnly && !saved.size ? 'Nothing saved yet. Tap Save on any article to keep it here.'
        : `${list.length} article${list.length === 1 ? '' : 's'}${list.length < items.length ? ` of ${items.length}` : ''}`;
      if (st.sort === 'date') {
        const days = [];
        for (const a of list) { if (!days.length || days.at(-1).date !== a.date) days.push({ date: a.date, items: [] }); days.at(-1).items.push(a); }
        feed.innerHTML = days.map(d => { const [l, r] = dayLabel(d.date);
          return `<section class="day"><h2>${esc(l)} <span>${esc(r)}</span></h2><div class="grid">${d.items.map(cardHTML).join('')}</div></section>`; }).join('');
      } else {
        feed.innerHTML = `<div class="grid day">${list.map(cardHTML).join('')}</div>`;
      }
      paintCovers(feed);
      $$('button.save', feed).forEach(syncSave);
    }

    const seg = (id, key) => $(`#${id}`).addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      $$(`#${id} button`).forEach(x => x.setAttribute('aria-pressed', x === b));
      st[key] = b.dataset.v ?? b.dataset.tag ?? ''; render();
    });
    seg('tags', 'tag'); seg('level', 'level'); seg('kind', 'kind');
    $('#q').addEventListener('input', e => { st.q = e.target.value; render(); });
    $('#sort').addEventListener('change', e => { st.sort = e.target.value; store.set('sort', st.sort); render(); });
    $('#buildonly').addEventListener('change', e => { st.build = e.target.checked; render(); });
    $('#unread').addEventListener('change', e => { st.unread = e.target.checked; render(); });
    $('#clearsaved').addEventListener('click', e => { e.preventDefault(); history.replaceState(null, '', location.pathname); render(); });
    window.addEventListener('hashchange', render);
    document.addEventListener('keydown', e => {
      if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); $('#q').focus(); }
    });
    render();
  }

  // ---- article page ----
  const slug = document.body.dataset.slug;
  if (slug) {
    const tags = ($('.art-head .cover')?.dataset.tags || '').split(',').filter(Boolean);
    document.body.dataset.tags = tags.join(',');
    if (!read.has(slug)) {
      read.add(slug); store.set('read', [...read]);
      tags.forEach(t => { affinity[t] = (affinity[t] || 0) + 1; }); store.set('affinity', affinity);
    }

    // reading progress + current section in the section bar
    const bar = $('#progress'), links = $$('.toc a'), secs = links.map(a => $(a.getAttribute('href'))).filter(Boolean);
    const onScroll = () => {
      const el = $('.prose'), r = el.getBoundingClientRect();
      const p = Math.min(1, Math.max(0, -r.top / Math.max(1, r.height - innerHeight)));
      bar.style.width = (p * 100).toFixed(1) + '%';
      let cur = secs[0];
      for (const s of secs) if (s.getBoundingClientRect().top < 170) cur = s;
      links.forEach(a => a.classList.toggle('on', cur && a.getAttribute('href') === '#' + cur.id));
    };
    addEventListener('scroll', onScroll, { passive: true }); onScroll();

    // copy buttons on code
    $$('.codebox').forEach(box => $('.copy', box).addEventListener('click', async e => {
      const btn = e.currentTarget;
      try { await navigator.clipboard.writeText($('code', box).innerText); btn.textContent = 'Copied'; }
      catch { btn.textContent = 'Select and copy'; }
      setTimeout(() => { btn.textContent = 'Copy'; }, 1600);
    }));

    // quiz
    let answered = 0, right = 0;
    const qs = $$('.quiz .q');
    qs.forEach(q => q.addEventListener('click', e => {
      const b = e.target.closest('.opt'); if (!b || q.dataset.done) return;
      q.dataset.done = 1; answered++;
      const ok = Number(b.dataset.i) === Number(q.dataset.answer);
      if (ok) right++;
      b.classList.add(ok ? 'right' : 'wrong');
      $$('.opt', q).forEach(o => { o.disabled = true; if (Number(o.dataset.i) === Number(q.dataset.answer)) o.classList.add('right'); });
      $('.explain', q).hidden = false;
      if (answered === qs.length) $('#quizscore').textContent = `You got ${right} of ${qs.length}. ${right === qs.length ? 'Nailed it.' : 'The explanations above fill the gaps.'}`;
    }));

    // glossary terms become hover/tap definitions the first time they appear in the text
    const terms = $$('.gloss div').map(d => ({ term: $('dt', d).textContent.trim(), def: $('dd', d).textContent.trim() }))
      .filter(t => t.term.length > 2).sort((a, b) => b.term.length - a.term.length);
    const scope = $$('.prose section:not(#glossary):not(#quiz) p, .prose section:not(#glossary):not(#quiz) li');
    for (const t of terms) {
      const re = new RegExp(`\\b${t.term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i');
      outer: for (const el of scope) {
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: n => n.parentElement.closest('code,a,abbr,pre,h2,h3') ? 2 : 1 });
        let n;
        while ((n = walker.nextNode())) {
          const m = re.exec(n.nodeValue);
          if (!m) continue;
          const after = n.splitText(m.index); after.splitText(m[0].length);
          const ab = document.createElement('abbr');
          ab.className = 'term'; ab.tabIndex = 0; ab.dataset.def = t.def; ab.title = t.def;
          ab.textContent = after.nodeValue; after.replaceWith(ab);
          break outer;
        }
      }
    }
  }

  // ---- radar filter ----
  const rq = $('#rq');
  if (rq) rq.addEventListener('input', () => {
    const w = rq.value.toLowerCase().split(/\s+/).filter(Boolean);
    $$('.radar tbody tr').forEach(tr => { tr.hidden = w.length && !w.every(x => (tr.dataset.text || '').includes(x)); });
  });

  // phone tables: label each cell with its column name
  $$('.stack').forEach(t => { const heads = $$('th', t).map(th => th.textContent); $$('tbody tr', t).forEach(tr => $$('td', tr).forEach((td, i) => { td.dataset.l = heads[i] || ''; })); });

  paintCovers();
  $$('button.save').forEach(syncSave);
}
