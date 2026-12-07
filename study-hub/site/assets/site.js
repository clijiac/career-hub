/* agent-learning site — all client behavior.
   localStorage namespace: agent-learning:v1:* */
(() => {
'use strict';
const NS = 'agent-learning:v1:';
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => [...(r || document).querySelectorAll(s)];
const store = {
  get(k, d) { try { const v = localStorage.getItem(NS + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(NS + k, JSON.stringify(v)); } catch {} },
  del(k) { try { localStorage.removeItem(NS + k); } catch {} },
  keys() { const o = []; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.startsWith(NS)) o.push(k); } return o; },
};
const assetsDir = () => {
  const s = $('script[src*="site.js"]');
  return s ? s.getAttribute('src').replace(/site\.js.*$/, '') : 'assets/';
};
// path prefix from the current page back to site root (search index paths are root-relative)
const rootRel = () => assetsDir().replace(/assets\/$/, '') || './';

/* ---------- progress state ---------- */
const DEFAULT_PROGRESS = { mastered: [], read: [], practice: [], algo: 0 };
const progress = () => Object.assign({}, DEFAULT_PROGRESS, store.get('progress', {}));
const saveProgress = p => store.set('progress', p);
function toggleSet(arr, v) { const i = arr.indexOf(v); if (i >= 0) arr.splice(i, 1); else arr.push(v); return arr; }
const parseListAttr = v => {
  if (!v) return null;
  try { const parsed = JSON.parse(v); if (Array.isArray(parsed)) return parsed; } catch {}
  return String(v).split(',').map(x => x.trim()).filter(Boolean);
};
const intAttr = (v, d = 0) => { const n = parseInt(v, 10); return Number.isFinite(n) ? n : d; };

function refreshProgressUI() {
  const p = progress();
  const pill = $('#progressPill');
  const strip = $('#progressStrip');
  const coreList = parseListAttr((pill && pill.dataset.coreMods) || (strip && strip.dataset.coreMods) || '') || [];
  const coreMods = coreList.map(x => +x).filter(Number.isFinite);
  const totalCore = intAttr((pill && pill.dataset.totalCore) || (strip && strip.dataset.totalCore), coreMods.length);
  const masteredCore = p.mastered.filter(n => coreMods.includes(n)).length;
  if (pill) pill.textContent = `${masteredCore}/${totalCore}`;
  // sidebar mastered ticks
  $$('.sb-link[data-mod]').forEach(a => {
    const n = +a.dataset.mod;
    const tick = $('.sb-tick', a);
    if (tick) tick.hidden = !p.mastered.includes(n);
  });
  // toggles everywhere
  $$('.tg[data-act]').forEach(b => {
    const act = b.dataset.act;
    let on = false;
    if (act === 'master') on = p.mastered.includes(+b.dataset.mod);
    else if (act === 'read') on = p.read.includes(+b.dataset.mod);
    else if (act === 'practice') on = p.practice.includes(b.dataset.practice);
    b.classList.toggle('on', on);
    b.textContent = (act === 'master' ? (on ? '已掌握 ✓' : '标记掌握')
      : act === 'read' ? (on ? '已读 ✓' : '标记已读')
      : (on ? '已完成 ✓' : '标记完成'));
  });
  $$('.mod-card[data-mod]').forEach(c => c.classList.toggle('mastered', p.mastered.includes(+c.dataset.mod)));
  // home counters
  if (strip) {
    const totalPractice = intAttr(strip.dataset.totalPractice, 0);
    const totalNotes = intAttr(strip.dataset.totalNotes, 0);
    const ps = {
      psModules: `${masteredCore}/${totalCore}`,
      psPractice: `${p.practice.length}/${totalPractice}`,
      psRead: `${p.read.length}/${totalNotes}`,
    };
    for (const [id, v] of Object.entries(ps)) { const el = document.getElementById(id); if (el) el.textContent = v; }
  }
  const algo = $('#psAlgo');
  if (algo) {
    const saved = store.get(algo.dataset.cb || 'cb:docs/08-algorithm/README.md', null);
    let n = p.algo, legacyTotal = 0;
    if (Array.isArray(saved)) {
      n = saved.filter(Boolean).length;
      legacyTotal = saved.length;
    } else if (saved && typeof saved === 'object') {
      const checked = saved.checked && typeof saved.checked === 'object' ? saved.checked : {};
      n = Object.keys(checked).filter(k => !!checked[k]).length;
    }
    algo.textContent = n;
    const tot = $('#psAlgoTotal');
    const algoTotal = intAttr((tot && tot.dataset.totalAlgo) || algo.dataset.totalAlgo || (strip && strip.dataset.totalAlgo), legacyTotal);
    if (tot) tot.textContent = '/' + (algoTotal || legacyTotal || 0);
  }
  const qp = $('#psQuiz');
  if (qp) {
    const themeIds = parseListAttr(qp.dataset.themeQuizIds || (strip && strip.dataset.themeQuizIds) || '');
    let passed = 0, total = intAttr(qp.dataset.total, 0);
    if (themeIds && themeIds.length) {
      total = themeIds.length;
      for (const qid of themeIds) if ((store.get('quiz:' + qid, {}) || {}).passed) passed++;
    } else {
      for (const k of store.keys()) {
        const kk = k.substring(NS.length);
        if (kk.startsWith('quiz:') && (store.get(kk, {}) || {}).passed) passed++;
      }
    }
    qp.textContent = `${passed}/${total}`;
  }
  const cb = $('#continueBtn');
  if (cb && window.__NOTE_URLS) {
    const next = coreMods.find(n => !p.mastered.includes(n));
    cb.href = next !== undefined ? (window.__NOTE_URLS[next] || 'route.html') : 'route.html';
    cb.textContent = next !== undefined ? `继续学习 → 模块 ${next}` : '全部掌握，去路线回顾 →';
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest('.tg[data-act]');
  if (!b) return;
  const p = progress();
  if (b.dataset.act === 'master') p.mastered = toggleSet(p.mastered, +b.dataset.mod);
  else if (b.dataset.act === 'read') p.read = toggleSet(p.read, +b.dataset.mod);
  else if (b.dataset.act === 'practice') p.practice = toggleSet(p.practice, b.dataset.practice);
  saveProgress(p); refreshProgressUI();
});

/* ---------- theme ---------- */
let mermaidLoaded = false, mermaidPending = false;
function currentTheme() { return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'; }
function applyTheme(t) {
  document.documentElement.dataset.theme = t;
  localStorage.setItem(NS + 'theme', t);
  rerenderMermaid();
}
$('#themeBtn') && $('#themeBtn').addEventListener('click', () => applyTheme(currentTheme() === 'dark' ? 'light' : 'dark'));

/* ---------- font scale ---------- */
const FONT_STEPS = [0.85, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5];
const fontScale = () => store.get('fontScale', 1);
function applyFontScale(v) {
  store.set('fontScale', v);
  document.documentElement.style.setProperty('--user-scale', v);
  const pct = Math.round(v * 100);
  const up = $('#fontUp'), dn = $('#fontDown');
  if (up) up.title = `放大字号（当前 ${pct}%）`;
  if (dn) dn.title = `缩小字号（当前 ${pct}%）`;
}
function stepFont(dir) {
  const cur = fontScale();
  let i = FONT_STEPS.indexOf(cur);
  if (i < 0) i = FONT_STEPS.reduce((b, s, j) => Math.abs(s - cur) < Math.abs(FONT_STEPS[b] - cur) ? j : b, 2);
  i = Math.min(FONT_STEPS.length - 1, Math.max(0, i + dir));
  applyFontScale(FONT_STEPS[i]);
  rerenderMermaid();
}
$('#fontUp') && $('#fontUp').addEventListener('click', () => stepFont(1));
$('#fontDown') && $('#fontDown').addEventListener('click', () => stepFont(-1));
applyFontScale(fontScale());   // sync button titles on load

/* ---------- mermaid → pele (lazy) ---------- */
// Pele: Obsidian 的 Mermaid12 兼容渲染器——同步、无依赖、--pele-* CSS 变量主题化，
// mount() 自适应容器宽度并自带缩放按钮；切主题无需重渲（变量实时生效），
// 仅字号变化需 update() 重新测量。
let mmOv = null, mmReturnFocus = null, mmSlot = null, mmSvgState = null;   // zoom-overlay state (used by renderMermaid)
const mermaidEls = () => $$('pre.mermaid');
function loadScript(src) {
  return new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s); });
}
async function renderMermaid() {
  const els = mermaidEls();
  if (!els.length) return;
  closeMmOverlay();   // a rerender would wipe the svg the overlay moved
  els.forEach(el => { if (!el.dataset.msrc) el.dataset.msrc = el.textContent; });
  if (!mermaidLoaded) {
    if (mermaidPending) return;
    mermaidPending = true;
    await loadScript(assetsDir() + 'vendor/pele.global.js');
    mermaidLoaded = true; mermaidPending = false;
  }
  els.forEach(el => {
    try {
      if (el._pele) el._pele.update(el.dataset.msrc);
      else el._pele = pele.mount(el, el.dataset.msrc);
    } catch (err) {
      el.textContent = '图渲染失败: ' + (err && err.message ? err.message : err);
      console.warn('pele:', err);
    }
  });
  addZoomButtons();
}
function rerenderMermaid() { if (mermaidLoaded || mermaidEls().length) renderMermaid(); }
if (mermaidEls().length) renderMermaid();

/* ---------- mermaid fullscreen zoom ---------- */
function addZoomButtons() {
  $$('pre.mermaid').forEach(pre => {
    const svg = pre.querySelector('svg');
    if (!svg) return;
    svg.style.cursor = 'zoom-in';
    if (!svg.dataset.mmClick) { svg.dataset.mmClick = '1'; svg.addEventListener('click', () => openMm(pre)); }
    if ($('.mm-zoom', pre)) return;
    const b = document.createElement('button');
    b.className = 'mm-zoom'; b.textContent = '⤢ 放大'; b.title = '放大查看（Esc 关闭）';
    b.addEventListener('click', e => { e.stopPropagation(); openMm(pre); });
    pre.appendChild(b);
  });
}
function openMm(pre) {
  const svg = pre.querySelector('svg');
  if (!svg || mmOv) return;
  mmReturnFocus = $('.mm-zoom', pre);
  mmSlot = document.createComment('mm-slot');
  pre.insertBefore(mmSlot, svg);
  mmSvgState = { style: svg.getAttribute('style'), width: svg.getAttribute('width'), height: svg.getAttribute('height') };
  mmOv = document.createElement('div'); mmOv.className = 'mm-ov';
  const close = document.createElement('button');
  close.className = 'mm-close'; close.textContent = '✕ 关闭（Esc）';
  mmOv.appendChild(close);
  mmOv.appendChild(svg);                     // MOVE, not clone — ids/markers must stay unique
  svg.setAttribute('width', '100%'); svg.setAttribute('height', '100%');
  svg.style.cssText = 'width:100%;height:100%;max-width:none;cursor:default';
  document.body.appendChild(mmOv);
  document.body.style.overflow = 'hidden';
  close.addEventListener('click', closeMmOverlay);
  mmOv.addEventListener('click', e => { if (e.target === mmOv) closeMmOverlay(); });
  close.focus();
}
function closeMmOverlay() {
  if (!mmOv) return;
  const svg = mmOv.querySelector('svg');
  if (svg && mmSlot && mmSlot.parentNode) {
    if (mmSvgState.style !== null) svg.setAttribute('style', mmSvgState.style); else svg.removeAttribute('style');
    if (mmSvgState.width !== null) svg.setAttribute('width', mmSvgState.width); else svg.removeAttribute('width');
    if (mmSvgState.height !== null) svg.setAttribute('height', mmSvgState.height); else svg.removeAttribute('height');
    mmSlot.parentNode.insertBefore(svg, mmSlot);
    mmSlot.remove();
  }
  mmOv.remove(); mmOv = null; mmSlot = null; mmSvgState = null;
  document.body.style.overflow = '';
  if (mmReturnFocus && mmReturnFocus.focus) mmReturnFocus.focus();
  mmReturnFocus = null;
}
document.addEventListener('keydown', e => { if (e.key === 'Escape' && mmOv) { e.preventDefault(); closeMmOverlay(); } });

/* ---------- sidebar drawer ---------- */
const drawer = $('#drawerBtn'), sidebar = $('#sidebar'), mask = $('#sbMask');
if (drawer && sidebar) {
  const close = () => { sidebar.classList.remove('open'); mask.classList.remove('show'); };
  drawer.addEventListener('click', () => { sidebar.classList.toggle('open'); mask.classList.toggle('show'); });
  mask.addEventListener('click', close);
  sidebar.addEventListener('click', e => { if (e.target.closest('a') && innerWidth <= 1024) close(); });
}

/* ---------- TOC scrollspy ---------- */
const tocLinks = $$('.toc a');
if (tocLinks.length) {
  const map = new Map(tocLinks.map(a => [a.getAttribute('href').slice(1), a]));
  const heads = $$('.doc h2[id], .doc h3[id]');
  const spy = new IntersectionObserver(entries => {
    entries.forEach(en => {
      if (en.isIntersecting) {
        tocLinks.forEach(a => a.classList.remove('on'));
        const a = map.get(en.target.id); if (a) a.classList.add('on');
      }
    });
  }, { rootMargin: '-10% 0px -75% 0px' });
  heads.forEach(h => spy.observe(h));
}

/* ---------- checkbox persistence ---------- */
const cbs = $$('input.task-cb');
if (cbs.length) {
  const key = 'cb:' + document.body.dataset.page;
  const saved = store.get(key, null);
  const persist = () => {
    const checked = {};
    cbs.forEach(c => { if (c.checked && c.dataset.cbId) checked[c.dataset.cbId] = true; });
    store.set(key, { v: 2, checked });
    refreshCbProg();
  };
  if (Array.isArray(saved)) {
    const migrated = {};
    cbs.forEach((c, i) => {
      if (i < saved.length) c.checked = !!saved[i];
      if (saved[i] === true && c.dataset.cbId) migrated[c.dataset.cbId] = true;
    });
    store.set(key, { v: 2, checked: migrated });
    refreshCbProg();
  } else if (saved && typeof saved === 'object' && saved.checked && typeof saved.checked === 'object') {
    cbs.forEach(c => { c.checked = !!saved.checked[c.dataset.cbId]; });
  }
  cbs.forEach(c => c.addEventListener('change', persist));
}

/* 小节进度徽章：h2/h3 后面到同级标题之间的 task-cb 勾选数 → 标题后显示 x/y */
function refreshCbProg() {
  $$('.cb-prog').forEach(s => s.remove());
  const heads = $$('.doc h2, .doc h3');
  for (const h of heads) {
    const lvl = h.tagName;
    let n = 0, done = 0, el = h.nextElementSibling;
    while (el && !(el.tagName === 'H1' || el.tagName === 'H2' || (lvl === 'H3' && el.tagName === 'H3'))) {
      el.querySelectorAll('input.task-cb').forEach(c => { n++; if (c.checked) done++; });
      el = el.nextElementSibling;
    }
    if (n) h.insertAdjacentHTML('beforeend', ` <span class="cb-prog mono${done === n ? ' done' : ''}">${done}/${n}</span>`);
  }
}
refreshCbProg();

/* ---------- route filters ---------- */
const rfs = $$('.rf[data-f]');
if (rfs.length) {
  const apply = f => {
    const p = progress();
    $$('.mod-card[data-mod]').forEach(c => {
      const n = +c.dataset.mod;
      const show = f === 'all' ? true
        : f === 'todo' ? !p.mastered.includes(n)
        : f === 'core' ? !!c.dataset.core
        : !!c.dataset.freq;
      c.style.display = show ? '' : 'none';
    });
    $$('.route-phase').forEach(ph => {
      ph.style.display = $$('.mod-card', ph).some(c => c.style.display !== 'none') ? '' : 'none';
    });
    rfs.forEach(b => b.classList.toggle('on', b.dataset.f === f));
    store.set('routeFilter', f);
  };
  rfs.forEach(b => b.addEventListener('click', () => apply(b.dataset.f)));
  apply(store.get('routeFilter', 'all'));
  // 支持 #m10 直达
  if (location.hash) { const t = $(location.hash); if (t) t.scrollIntoView(); }
}

/* ---------- home: export/import/reset ---------- */
const ex = $('#exportBtn'), im = $('#importBtn'), imf = $('#importFile'), rs = $('#resetBtn');
if (ex) ex.addEventListener('click', () => {
  const data = { schema_version: 2 };
  store.keys().forEach(k => { data[k.slice(NS.length)] = store.get(k.slice(NS.length), null); });
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'agent-learning-progress.json'; a.click();
  URL.revokeObjectURL(a.href);
});
if (im && imf) {
  im.addEventListener('click', () => imf.click());
  imf.addEventListener('change', () => {
    const f = imf.files[0]; if (!f) return;
    const r = new FileReader();
    r.onload = () => {
      try {
        const data = JSON.parse(r.result);
        Object.entries(data).forEach(([k, v]) => { if (k !== 'schema_version') store.set(k, v); });
        refreshProgressUI();
        alert('导入完成。');
      } catch { alert('导入失败：不是有效的进度 JSON。'); }
    };
    r.readAsText(f); imf.value = '';
  });
}
if (rs) rs.addEventListener('click', () => {
  if (confirm('确定清空本浏览器里的全部学习进度（掌握/已读/练习/算法计数/清单勾选）？主题与字号设置会保留。')) {
    store.keys().forEach(k => {
      const key = k.slice(NS.length);
      if (key === 'theme' || key === 'fontScale') return;
      localStorage.removeItem(k);
    });
    refreshProgressUI();
    location.reload();
  }
});

/* ---------- library filters ---------- */
const libList = $('#libList');
if (libList) {
  const q = $('#libSearch'), cat = $('#libCat'), type = $('#libType'), cnt = $('#libCount');
  const rows = $$('.lib-row', libList);
  const apply = () => {
    const term = (q.value || '').trim().toLowerCase();
    const c = cat.value, t = type.value;
    let n = 0;
    rows.forEach(r => {
      const catText = $('.lib-cat', r).textContent;
      const typeText = $('.lib-type', r).textContent;
      const show = (!term || r.textContent.toLowerCase().includes(term))
        && (!c || catText.startsWith(c))
        && (!t || typeText === t);
      r.style.display = show ? '' : 'none';
      if (show) n++;
    });
    cnt.textContent = `${n} 条`;
  };
  [q, cat, type].forEach(el => el && el.addEventListener('input', apply));
  apply();
}

/* ---------- global search ---------- */
const overlay = $('#searchOverlay'), sInput = $('#searchInput'), sResults = $('#searchResults');
let searchIdx = null, selIdx = -1, curResults = [];
async function ensureIndex() {
  if (searchIdx) return;
  await loadScript(assetsDir() + 'search-index.js');
  searchIdx = window.__SEARCH_INDEX || [];
}
function openSearch() {
  overlay.hidden = false; sInput.value = ''; sResults.innerHTML = ''; selIdx = -1; sInput.focus();
  ensureIndex();
}
function closeSearch() { overlay.hidden = true; }
function doSearch() {
  const terms = (sInput.value || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!terms.length || !searchIdx) { sResults.innerHTML = ''; curResults = []; return; }
  const scored = [];
  for (const e of searchIdx) {
    const T = e.t.toLowerCase(), H = (e.h || '').toLowerCase(), X = e.x.toLowerCase();
    let ok = true, score = 0;
    for (const term of terms) {
      if (T.includes(term)) score += 100;
      else if (H.includes(term)) score += 60;
      else if (X.includes(term)) score += 10;
      else { ok = false; break; }
    }
    if (ok) scored.push([score + (e.h ? 5 : 0), e]);
  }
  scored.sort((a, b) => b[0] - a[0]);
  curResults = scored.slice(0, 40).map(s => s[1]);
  selIdx = curResults.length ? 0 : -1;
  sResults.innerHTML = curResults.length ? curResults.map((e, i) => {
    const xl = e.x.toLowerCase();
    const pos = terms.map(t => xl.indexOf(t)).filter(p => p >= 0).sort((a, b) => a - b)[0];
    const start = pos > 60 ? pos - 60 : 0;
    let snip = escapeHtmlLocal(e.x.slice(start, start + 220));
    for (const t of terms) snip = snip.replace(new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), m => `<mark>${m}</mark>`);
    const head = e.h ? escapeHtmlLocal(e.h) : escapeHtmlLocal(e.t);
    return `<a class="sr-item${i === selIdx ? ' sel' : ''}" href="${rootRel() + e.p}${e.a ? '#' + e.a : ''}">
      <span class="sr-path">${escapeHtmlLocal(e.p)}</span>
      <div class="sr-h">${head}</div>
      ${e.x ? `<div class="sr-x">…${snip}…</div>` : ''}</a>`;
  }).join('') : `<div class="sr-empty">无匹配结果</div>`;
}
const escapeHtmlLocal = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
if (overlay) {
  $('#searchBtn').addEventListener('click', openSearch);
  sInput.addEventListener('input', doSearch);
  sInput.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); selIdx = Math.min(selIdx + 1, curResults.length - 1); paint(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); selIdx = Math.max(selIdx - 1, 0); paint(); }
    else if (e.key === 'Enter' && selIdx >= 0 && curResults[selIdx]) { location.href = rootRel() + curResults[selIdx].p + (curResults[selIdx].a ? '#' + curResults[selIdx].a : ''); }
    else if (e.key === 'Escape') closeSearch();
  });
  overlay.addEventListener('click', e => { if (e.target === overlay) closeSearch(); });
  function paint() { $$('.sr-item', sResults).forEach((a, i) => a.classList.toggle('sel', i === selIdx)); const sel = $('.sr-item.sel', sResults); sel && sel.scrollIntoView({ block: 'nearest' }); }
}
document.addEventListener('keydown', e => {
  if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); openSearch(); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openSearch(); }
  else if (e.key === 'Escape' && overlay && !overlay.hidden) closeSearch();
});

/* ---------- quiz ---------- */
(function quizInit() {
  const box = $('#quizBox');
  if (box) {
    const qid = box.dataset.quiz;
    const qs = $$('fieldset.q', box);
    let answered = 0, correct = 0;
    const finish = () => {
      const pct = Math.round(correct * 100 / qs.length);
      const prev = store.get('quiz:' + qid, {});
      const best = Math.max(prev.best || 0, pct);
      store.set('quiz:' + qid, { best, passed: (prev.passed || pct >= 80), at: Date.now() });
      const res = $('#quizResult');
      res.hidden = false;
      res.className = 'quiz-result ' + (pct >= 80 ? 'pass' : 'fail');
      $('.qr-num', res).textContent = `${correct}/${qs.length}（${pct}%）`;
      $('.qr-verdict', res).textContent = pct >= 80 ? '✓ 已通过' : '未达 80%，建议复习后重测';
      res.scrollIntoView({ behavior: 'smooth', block: 'center' });
    };
    qs.forEach(fs => {
      const ans = +fs.dataset.answer;
      fs.addEventListener('change', () => {
        if (fs.dataset.done) return;
        fs.dataset.done = '1';
        const sel = +fs.querySelector('input:checked').value;
        $$('.opt', fs).forEach((o, i) => {
          if (i === ans) o.classList.add('right');
          else if (i === sel) o.classList.add('wrong');
          o.querySelector('input').disabled = true;
        });
        if (sel === ans) correct++;
        const fb = $('.q-fb', fs); if (fb) fb.hidden = false;
        if (++answered === qs.length) finish();
      });
    });
    const retry = $('#quizRetry');
    if (retry) retry.addEventListener('click', () => {
      answered = correct = 0;
      qs.forEach(fs => {
        delete fs.dataset.done;
        $$('.opt', fs).forEach(o => { o.classList.remove('right', 'wrong'); o.querySelector('input').disabled = false; o.querySelector('input').checked = false; });
        const fb = $('.q-fb', fs); if (fb) fb.hidden = true;
      });
      $('#quizResult').hidden = true;
      box.scrollIntoView({ behavior: 'smooth' });
    });
  }
  // quiz/index.html 分数徽章
  $$('[data-quiz-best]').forEach(el => {
    const r = store.get('quiz:' + el.dataset.quizBest, null);
    if (r) { el.textContent = (r.passed ? '✓ ' : '') + `最高 ${r.best}%`; el.classList.toggle('ok', !!r.passed); }
    else el.textContent = '未测';
  });
})();

refreshProgressUI();
})();
