const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
let page = 1, favMode = false;

/* tabs */
$$('.tabs button').forEach(b => b.onclick = () => {
  $$('.tabs button').forEach(x => x.classList.remove('on')); b.classList.add('on');
  ['jobs','fav','trend','plat'].forEach(t => $('#tab-'+t).hidden = t !== b.dataset.tab);
  if (b.dataset.tab === 'fav') loadFav();
  if (b.dataset.tab === 'trend') loadTrend();
});

/* 来源+赛道下拉 */
fetch('/api/sources').then(r=>r.json()).then(list=>{
  for (const s of list) $('#fSource').insertAdjacentHTML('beforeend',
    `<option value="${s.source}">${s.source} (${s.count})</option>`);
});
let TRACKS = {}, STATUS_OPTS = [];
let JD_RX = {salary: [], email: null, wechat: null}, JD_CITIES = [];
const rxOrNull = (pattern, flags='') => {
  try { return pattern ? new RegExp(pattern, flags) : null; } catch(e) { return null; }
};
const configReady = fetch('/api/config').then(r=>r.json()).then(c=>{
  TRACKS = c.tracks || {};
  STATUS_OPTS = (c.statuses || []).map(s=>[s.value, s.label]);
  const rules = c.jd_rules || {};
  JD_CITIES = rules.city_words || [];
  JD_RX = {
    salary: (rules.salary_patterns || []).map(p=>rxOrNull(p, 'i')).filter(Boolean),
    email: rxOrNull(rules.email_pattern),
    wechat: rxOrNull(rules.wechat_pattern, 'i'),
  };
  if (c.learn_base) $('#learnLink').href = c.learn_base + '/';
  for (const t of Object.keys(TRACKS)) {
    $('#fTrack').insertAdjacentHTML('beforeend', `<option value="${t}">${t}</option>`);
    $('#tTrack').insertAdjacentHTML('beforeend', `<option value="${t}">${t}</option>`);
    const jdT = $('#jdTrack'); if (jdT) jdT.insertAdjacentHTML('beforeend', `<option value="${t}">${t}</option>`);
  }
  for (const [v,n] of STATUS_OPTS.filter(([v])=>v))
    $('#fStatus').insertAdjacentHTML('beforeend', `<option value="${v}">${n}</option>`);
  $('#srcList').innerHTML = (c.sources || []).map(s=>
    `<label><input type="checkbox" value="${s}" checked>${s}</label>`).join('')
    + '<span class="mini">不勾任何项 = 用配置默认源</span>';
  renderPlat(c.platforms || []);
}).catch(e=>console.warn('配置加载失败', e));

/* 平台目录: config.json platforms → 分组卡片; st 字段渲染采集状态徽标 */
const PLAT_ST = {
  auto:    ['已采集',   '面板自动监控'],
  semi:    ['半自动',   '浏览器源·需登录态，走本机 localagent'],
  scrape:  ['可爬未接入','已验证页面可解析，还没写成采集源'],
  manual:  ['仅手动',   '爬不了或不值得爬，只能手动刷'],
  blocked: ['大陆排除', '平台合同级排除中国大陆，别浪费时间'],
};
function renderPlat(groups){
  const legend = '<div class="plat-legend">标记：' + Object.entries(PLAT_ST).map(([k,[t]]) =>
    `<span class="plat-st st-${k}">${t}</span>`).join('') + '</div>';
  $('#platList').innerHTML = legend + groups.map(g => `
    <div class="sec-t">${esc(g.group)}</div>
    ${g.hint ? `<div class="plat-ghint">${esc(g.hint)}</div>` : ''}
    ${(g.items||[]).map(p => `
      <div class="plat">
        <div class="plat-head">
          <a class="plat-name" href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a>
          ${p.st && PLAT_ST[p.st] ? `<span class="plat-st st-${p.st}" title="${esc(PLAT_ST[p.st][1])}">${PLAT_ST[p.st][0]}</span>` : ''}
          ${(p.links||[]).map(([t,u])=>`<a class="plat-chip" href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>`).join('')}
        </div>
        ${p.desc ? `<div class="plat-desc">${esc(p.desc)}</div>` : ''}
        ${p.note ? `<div class="plat-note">${esc(p.note)}</div>` : ''}
      </div>`).join('')}
  `).join('') || '<div class="jobs-empty">config.json 里还没有 platforms 数据</div>';
}

function esc(s){ const d=document.createElement('div'); d.textContent=s||''; return d.innerHTML; }

function canonKey(j){
  const n = s => (s||'').toLowerCase()
    .replace(/社招|校招|（社招）|\(社招\)|集团|有限公司|有限责任公司|股份有限公司/g,'')
    .replace(/[\s（）()【】\[\]·、，,。.\-—_/\\|｜]+/g,'');
  return n(j.company) + '|' + n(j.title);
}
function dedupeJobs(items){  /* 同一岗位多源重复 → 页内合并成一张卡，其余来源记 dups */
  const map = new Map();
  for (const j of items){
    j.dups = [];
    const k = canonKey(j);
    if (map.has(k)) map.get(k).dups.push(j.source + (j.location ? '｜'+j.location : ''));
    else map.set(k, j);
  }
  return [...map.values()];
}

function jobHtml(j){
  const meta = [j.location && '📍'+j.location, j.salary && '💰'+j.salary,
    j.publish_time && '🗓'+j.publish_time, j.first_seen && '入库 '+j.first_seen.slice(0,10)
  ].filter(Boolean).map(esc).join('');
  const stOpts = STATUS_OPTS.map(([v,n])=>
    `<option value="${v}"${j.status===v?' selected':''}>${n}</option>`).join('');
  return `<div class="job m${j.match||0}" data-k="${esc(j.k)}">
    <div class="job-head">
      <button class="star ${j.fav?'on':''}" title="收藏">${j.fav?'★':'☆'}</button>
      <span class="j-title">${j.url ? `<a href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a>` : esc(j.title)}</span>
      <span class="j-company">${esc(j.company)}</span>
      <span class="j-src">${esc(j.source)}</span>
      ${j.dups && j.dups.length ? `<span class="j-dup" title="同岗其他来源：&#10;${esc(j.dups.join('&#10;'))}">+${j.dups.length}同源</span>` : ''}
      <span class="j-match m${j.match||1}" title="CV匹配 ${j.match||'?'}/5（规则粗筛；要投的岗交给 career-ops 深评）&#10;命中：${esc((j.match_hits||[]).join('、')||'无')}">◆${j.match||'?'}</span>
      ${EVAL.results && EVAL.results[j.k] ? `<span class="j-eval" title="career-ops 深评结果">${esc(EVAL.results[j.k])}</span>` : ''}
      ${(j.track||'').split(',').filter(Boolean).map(t=>`<span class="j-track">${esc(t)}</span>`).join('')}
      <select class="j-status st-${esc(j.status||'')}" title="投递状态">${stOpts}</select>
      <span class="j-chev" title="展开/收起">▾</span>
    </div>
    <div class="j-meta">${meta}</div>
    <div class="j-detail">
      <div class="j-desc">加载中…</div>
      ${j.contact ? `<div class="j-contact">📮 ${esc(j.contact)}</div>` : ''}
      <div class="j-detail-bar">
        <button class="j-copy iconbtn wide" title="复制 Markdown 格式 JD，贴给 career-ops 做深度评估">📋 复制JD</button>
        <button class="j-evalbtn iconbtn wide" title="复制完整深评指令（含 JD 全文），贴给任意 agent 拿一行「分数 — 结论」">📋 深评指令</button>
        ${j.source === '录入' ? '<button class="j-edit iconbtn wide" title="编辑此录入 JD">✏️ 编辑</button><button class="j-del iconbtn wide" title="删除此录入 JD">🗑 删除</button>' : ''}
      </div>
      <input class="j-note" placeholder="备注（如：已投递 / 想去 / 技术栈匹配度）" value="${esc(j.note)}">
    </div>
  </div>`;
}

function bindJobs(el){
  el.querySelectorAll('.job').forEach(card=>{
    const k = card.dataset.k;
    card.querySelector('.job-head').addEventListener('click', async e=>{
      if (e.target.classList.contains('star') || e.target.tagName==='A'
          || e.target.closest('.j-status')) return;
      card.classList.toggle('open');
      const d = card.querySelector('.j-desc');
      if (card.classList.contains('open') && d.textContent==='加载中…'){
        card._jd = await fetch('/api/job?k='+encodeURIComponent(k)).then(r=>r.json());
        d.textContent = card._jd.description || '（该源无 JD 正文）';
      }
    });
    card.querySelector('.j-copy').addEventListener('click', async e=>{
      e.stopPropagation();
      if (!card._jd)
        card._jd = await fetch('/api/job?k='+encodeURIComponent(k)).then(r=>r.json());
      const j = card._jd;
      const md = `# ${j.title||''}\n\n- 公司：${j.company||''}\n- 地点：${j.location||''}\n- 薪资：${j.salary||''}\n- 来源：${j.source||''}\n- 链接：${j.url||''}\n\n## JD\n\n${j.description||'（无 JD 正文，见链接）'}\n`;
      await navigator.clipboard.writeText(md);
      e.target.textContent = '✓ 已复制';
      setTimeout(()=>e.target.textContent='📋 复制JD', 1500);
    });
    card.querySelector('.j-evalbtn').addEventListener('click', async e=>{
      e.stopPropagation();
      const r = await fetch('/api/eval',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({k})}).then(r=>r.json());
      if (r.ok) {
        await navigator.clipboard.writeText(r.prompt);
        e.target.textContent = '✓ 指令已复制';
        e.target.title = '贴给任意 agent 会话；JD 已另存 ' + r.jd;
        setTimeout(()=>e.target.textContent='📋 深评指令', 2000);
      } else {
        e.target.textContent = '✗ 失败';
        setTimeout(()=>e.target.textContent='📋 深评指令', 2000);
      }
    });
    card.querySelector('.star').addEventListener('click', async e=>{
      e.stopPropagation();
      const now = e.target.classList.toggle('on');
      e.target.textContent = now ? '★' : '☆';
      await fetch('/api/fav',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({k, fav: now?1:0, note: card.querySelector('.j-note').value})});
    });
    card.querySelector('.j-status').addEventListener('change', async e=>{
      e.target.className = 'j-status st-' + e.target.value;
      await fetch('/api/status',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({k, status: e.target.value})});
    });
    card.querySelector('.j-note').addEventListener('change', async e=>{
      await fetch('/api/fav',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({k, fav: card.querySelector('.star').classList.contains('on')?1:0, note: e.target.value})});
    });
    const editBtn = card.querySelector('.j-edit');
    if (editBtn) editBtn.addEventListener('click', async e=>{
      e.stopPropagation();
      if (!card._jd)
        card._jd = await fetch('/api/job?k='+encodeURIComponent(k)).then(r=>r.json());
      openJdModal(card._jd);
    });
    const delBtn = card.querySelector('.j-del');
    if (delBtn) delBtn.addEventListener('click', async e=>{
      e.stopPropagation();
      if (!confirm('确定删除这条录入 JD？（连带收藏备注一起清掉）')) return;
      const r = await fetch('/api/jd/delete',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({k})}).then(r=>r.json());
      if (r.ok) { card.remove(); loadJobs(); }
      else alert(r.error || '删除失败');
    });
  });
}

/* career-ops 深评：回读 agent-inbox 里已 resolve 的结果到卡片徽标 */
let EVAL = {pending:0, results:{}};
async function loadEval(){
  try { EVAL = await fetch('/api/eval/status').then(r=>r.json()); } catch(e) {}
}

async function loadJobs(){
  const p = new URLSearchParams({source:$('#fSource').value, q:$('#fQ').value,
    city:$('#fCity').value, days:$('#fDays').value, track:$('#fTrack').value,
    status:$('#fStatus').value, sort:$('#fSort').value, min_match:$('#fMin').value,
    page, size:50});
  const d = await fetch('/api/jobs?'+p).then(r=>r.json());
  const items = dedupeJobs(d.items);
  $('#jobsTotal').textContent = `共 ${d.total} 条岗位 · 第 ${d.page} 页` +
    (items.length < d.items.length ? ` · 本页合并显示 ${items.length} 条` : '');
  $('#jobsList').innerHTML = items.map(jobHtml).join('') || '<div class="jobs-empty">没有匹配的岗位<br><span class="mini">放宽筛选条件，或点「▶ 抓取一轮」采新数据</span></div>';
  bindJobs($('#jobsList'));
  $('#pgInfo').textContent = `${d.page} / ${Math.max(1,Math.ceil(d.total/50))}`;
  $('#pgPrev').disabled = d.page<=1; $('#pgNext').disabled = d.page>=Math.ceil(d.total/50);
}
$('#fGo').onclick = ()=>{ page=1; loadJobs(); };
$('#fQ').addEventListener('keydown', e=>{ if(e.key==='Enter'){page=1;loadJobs();} });
$('#pgPrev').onclick = ()=>{ page--; loadJobs(); };
$('#pgNext').onclick = ()=>{ page++; loadJobs(); };

async function loadFav(){
  const d = await fetch('/api/jobs?fav=1&size=200').then(r=>r.json());
  $('#favTotal').textContent = `已收藏 ${d.total} 条`;
  $('#favList').innerHTML = dedupeJobs(d.items).map(jobHtml).join('') || '<div class="jobs-empty">还没有收藏<br><span class="mini">在岗位页点 ☆ 收藏想投的岗位</span></div>';
  bindJobs($('#favList'));
}

async function loadTrend(){
  const track = $('#tTrack').value;
  const d = await fetch('/api/stats'+(track?`?track=${track}`:'')).then(r=>r.json());
  const fav = await fetch('/api/jobs?fav=1&size=1').then(r=>r.json());
  $('#statCards').innerHTML = [
    [d.total,'岗位总数'],[fav.total,'已收藏'],
    [Object.keys(d.sources).length,'数据源'],
    [d.recent7,'近7天新入库']
  ].map(([n,l])=>`<div class="sc"><div class="n">${n}</div><div class="l">${l}</div></div>`).join('');
  const groups = d.groups && Object.keys(d.groups).length ? d.groups : {'全部': Object.keys(d.skills)};
  let barsHtml = '';
  for (const [gname, members] of Object.entries(groups)) {
    const skills = members.filter(n=>d.skills[n]).map(n=>[n,d.skills[n]])
      .sort((a,b)=>b[1].count-a[1].count);
    if (!skills.length) continue;
    const max = skills[0][1].count || 1;
    barsHtml += `<div class="grp-t">${gname}</div>` + skills.map(([name,s])=>{
      const mods = s.modules.map(m=>{
        const lab = `${isNaN(m.id)?'G':'M'}${String(m.id).replace(/^g/i,'')} ${m.name}`;
        return m.url ? `<a href="${m.url}" target="_blank" rel="noopener">${lab}</a>` : lab;
      }).join(' · ');
      return `<div class="bar-row"><div class="bar-name">${name}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.round(s.count*100/max)}%"></div></div>
        <div class="bar-val">${s.count}（${s.pct}%）</div>
        <div class="bar-mod">${mods}</div></div>`;
    }).join('');
  }
  $('#skillBars').innerHTML = barsHtml;
  const tdist = {};
  for (const [t,n] of Object.entries(d.tracks||{}))
    for (const one of (t||'未标').split(',')) tdist[one||'未标'] = (tdist[one||'未标']||0)+n;
  const tds = Object.entries(tdist).sort((a,b)=>b[1]-a[1]);
  const tmax = tds[0]?.[1] || 1;
  $('#trackBars').innerHTML = tds.map(([t,n])=>
    `<div class="bar-row"><div class="bar-name">${esc(t)}</div>
     <div class="bar-track"><div class="bar-fill" style="width:${Math.round(n*100/tmax)}%"></div></div>
     <div class="bar-val">${n}</div></div>`).join('');
  const weeks = Object.entries(d.weekly).filter(([w])=>w!=='unknown').sort();
  const wmax = Math.max(...weeks.map(w=>w[1]),1);
  $('#weekChart').innerHTML = weeks.slice(-20).map(([w,n])=>
    `<div class="wk-col"><span class="wk-num">${n}</span>
     <div class="wk-bar" style="height:${Math.round(n*90/wmax)}px"></div>
     <span class="wk-lab">${w.slice(5)}</span></div>`).join('');
  const srcs = Object.entries(d.sources).sort((a,b)=>b[1]-a[1]);
  const smax = srcs[0]?.[1] || 1;
  $('#srcBars').innerHTML = srcs.map(([s,n])=>
    `<div class="bar-row"><div class="bar-name">${s}</div>
     <div class="bar-track"><div class="bar-fill" style="width:${Math.round(n*100/smax)}%"></div></div>
     <div class="bar-val">${n}</div></div>`).join('');
}
$('#tTrack').onchange = loadTrend;

/* 采集 */
/* 面板通用关闭: 点外面 / Esc (来源 <details> + 状态 .stat-pop) */
document.addEventListener('click', e=>{
  const d = $('#srcPick');
  if (d.open && !d.contains(e.target)) d.open = false;
  const pop = $('#statPop');
  if (pop.classList.contains('on') && !e.target.closest('.stat-wrap')) pop.classList.remove('on');
});
document.addEventListener('keydown', e=>{
  if (e.key === 'Escape') { $('#srcPick').open = false; $('#statPop').classList.remove('on'); }
});
$('#collectStatus').style.cursor = 'pointer';
$('#collectStatus').onclick = ()=> $('#statPop').classList.toggle('on');
$('#collectBtn').onclick = async ()=>{
  const checked = $$('#srcList input:checked').map(i=>i.value);
  const all = $$('#srcList input').length;
  const qs = (checked.length && checked.length < all) ? '?sources='+checked.join(',') : '';
  const r = await fetch('/api/harvest'+qs,{method:'POST'}).then(r=>r.json());
  $('#collectStatus').textContent = r.msg;
  $('#srcPick').open = false;
  poll();
};
$('#loginBtn').onclick = async ()=>{
  const r = await fetch('/api/harvest/login',{method:'POST'}).then(r=>r.json());
  $('#collectStatus').textContent = r.msg;
};
let polling = false;
function showStatus(s){
  const el = $('#collectStatus'), btn = $('#collectBtn');
  if (s.running) {
    el.textContent = '采集中…'; btn.disabled = true;
  } else {
    let txt = s.last || '';
    if (s.cooldown_until) {
      const left = Math.round((new Date(s.cooldown_until.replace(' ','T')) - Date.now())/60000);
      if (left > 0) { txt += ` · 冷却中(${left}分钟)`; btn.disabled = true; }
      else btn.disabled = false;
    } else btn.disabled = false;
    el.textContent = txt;
  }
  renderStatPop(s);
}
/* 状态详情面板: 末轮结果每源一行 + 历史轮次 (顶栏一行装不下) */
function renderStatPop(s){
  const pop = $('#statPop'); if(!pop) return;
  const fmt = t => esc(t).replaceAll(' | ', '</div><div class="sp-src">');
  let h = '';
  if (s.last) h += `<div class="sp-src">${fmt(s.last)}</div>`;
  const hist = (s.history||[]).slice(-5).reverse();
  if (hist.length)
    h += '<div class="sp-h">历史轮次</div>' + hist.map(t=>`<div class="sp-src sp-hist">${fmt(t)}</div>`).join('');
  pop.innerHTML = h || '<span class="mini">暂无采集记录</span>';
}
async function poll(){
  if (polling) return; polling = true;
  while (true) {
    await new Promise(r=>setTimeout(r,3000));
    const s = await fetch('/api/harvest/status').then(r=>r.json());
    showStatus(s);
    if (!s.running) break;
  }
  polling = false; loadJobs(); loadHealth();
}

/* 来源健康：每源最近一次采集表现 */
async function loadHealth(){
  const h = await fetch('/api/source_health').then(r=>r.json());
  $('#srcHealth').innerHTML = Object.entries(h).map(([s,r])=>
    `<div class="sh ${r.errors?'err':''}"><b>${esc(s)}</b> 抓${r.fetched} 匹配${r.matched} 新${r.new}` +
    `${r.errors ? ' ✗' : ''}<span class="mini">${(r.ts||'').slice(5,16)}</span></div>`).join('') ||
    '<span class="mini">尚无采集记录</span>';
}
fetch('/api/harvest/status').then(r=>r.json()).then(s=>{ showStatus(s); if(s.running) poll(); });
loadHealth();

/* ---------- JD 录入/编辑弹窗 ---------- */
let jdEditK = null;  /* null=新建, 否则=编辑该 k */
function openJdModal(j){
  jdEditK = j ? j.k : null;
  $('#jdmTitle').textContent = j ? '编辑录入 JD' : '录入 JD';
  $('#jdRaw').value = j ? (j.description||'') : '';
  $('#jdTitle').value = j ? (j.title||'') : '';
  $('#jdCompany').value = j ? (j.company||'') : '';
  $('#jdLocation').value = j ? (j.location||'') : '';
  $('#jdSalary').value = j ? (j.salary||'') : '';
  $('#jdContact').value = j ? (j.contact||'') : '';
  $('#jdUrl').value = j ? (j.url||'') : '';
  $('#jdTrack').value = j ? (j.track||'').split(',')[0] || '' : '';
  $('#jdPub').value = j ? (j.publish_time||'') : '';
  $('#jdmHint').textContent = '';
  $('#jdModal').hidden = false;
  if (!j) $('#jdRaw').focus();
}
function closeJdModal(){ $('#jdModal').hidden = true; jdEditK = null; }
$('#jdAddBtn').onclick = ()=> openJdModal(null);
$('#jdmClose').onclick = closeJdModal;
$('#jdModal').addEventListener('click', e=>{ if (e.target === $('#jdModal')) closeJdModal(); });
document.addEventListener('keydown', e=>{ if (e.key==='Escape' && !$('#jdModal').hidden) closeJdModal(); });

/* 粘贴正文时给空缺字段做本地预填（与服务端同规则，用户可见可改） */
$('#jdRaw').addEventListener('input', ()=>{
  if (jdEditK) return;  /* 编辑模式下不覆盖已有值 */
  const t = $('#jdRaw').value, hits = [];
  if (!$('#jdSalary').value) {
    for (const rx of JD_RX.salary) { const m = t.match(rx);
      if (m) { $('#jdSalary').value = m[0].trim(); hits.push('薪资'); break; } }
  }
  if (!$('#jdContact').value) {
    const m = (JD_RX.email && t.match(JD_RX.email)) || (JD_RX.wechat && t.match(JD_RX.wechat));
    if (m) { $('#jdContact').value = m[1] ? '微信:'+m[1] : m[0]; hits.push('联系方式'); }
  }
  if (!$('#jdLocation').value) {
    const pos = JD_CITIES.map(w=>[t.indexOf(w),w]).filter(p=>p[0]>=0).sort((a,b)=>a[0]-b[0]);
    if (pos.length) { $('#jdLocation').value = pos[0][1]; hits.push('地点'); }
  }
  if (!$('#jdTitle').value) {
    const ln = t.split('\n').map(x=>x.trim()).find(x=>x.length>=4 && x.length<=40);
    if (ln) $('#jdTitle').value = ln;
  }
  $('#jdmHint').textContent = hits.length ? '已自动抽取：'+hits.join('、')+'（可改）' : '';
});

$('#jdmSave').onclick = async ()=>{
  const body = {
    description: $('#jdRaw').value.trim(),
    title: $('#jdTitle').value.trim(), company: $('#jdCompany').value.trim(),
    location: $('#jdLocation').value.trim(), salary: $('#jdSalary').value.trim(),
    contact: $('#jdContact').value.trim(), url: $('#jdUrl').value.trim(),
    track: $('#jdTrack').value, publish_time: $('#jdPub').value,
  };
  if (!body.description) { $('#jdmHint').textContent = 'JD 正文必填'; return; }
  const url = jdEditK ? '/api/jd/update' : '/api/jd';
  if (jdEditK) body.k = jdEditK;
  const r = await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(body)}).then(r=>r.json());
  if (r.ok) { closeJdModal(); page = 1; loadJobs(); }
  else $('#jdmHint').textContent = r.error || '保存失败';
};

loadEval();
configReady.then(loadJobs);
