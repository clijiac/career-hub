"""页面层: doc_page (md→整页)、dir_index_page、首页/路线/资料库/自测定制页。

doc_page 是唯一对每页都跑的: render → 链接改写 → 清单框/表格包装 → 骨架装配。
定制页从 data 层取结构化数据直接拼 body。
"""
import json
import re
from pathlib import Path

from .chrome import (crumb_html, esc, fm_bar, prev_next, section_of, shell,
                     siblings_sidebar, sidebar_for, toc_for, toggles_for)
from .corpus import (ROOT, SKIP_SEG, all_md, dir_page_url, interview_tracks,
                     meta, raw_href, rel_url, render_set)
from .data import (cell_codes, cell_links, cell_text, countable_modules,
                   modules_map, note_file_map, parse_tables, quizzes,
                   read_lines)
from .links import inject_checkboxes, md_to_href, new_ctx, rewrite_body, wrap_tables
from .render import md, page_title, render_page
from .themes import THEMES, current_theme, quiz_theme


def doc_page(rel, ctx=None):
    """完整 HTML; ctx 供 check() 注入锚点校验"""
    ctx = ctx or new_ctx()
    page = render_page(rel)
    ctx["slugs"][rel] = page["slugs"]
    body_re = wrap_tables(inject_checkboxes(rewrite_body(page, ctx)))
    tg = toggles_for(rel)
    own_h1 = any(h["level"] == 1 and h["text"] == page["title"]
                 for h in page["headings"])
    body_html = ((re.sub(r"<h1[^>]*>[\s\S]*?</h1>", lambda m: m.group(0) + tg,
                         body_re, count=1))
                 if own_h1 and tg else tg + body_re)
    title_h = "" if own_h1 else f'<h1 class="doc-title">{esc(page["title"])}</h1>\n'
    tg_b = f'<div class="doc-toggles-bottom">{tg}</div>' if tg else ""
    body = f'{fm_bar(page)}{title_h}{body_html}{tg_b}{prev_next(rel)}'
    active = ("interview" if rel == "02-notes/24-interview-qa-bank.md"
              else section_of(rel))
    return shell(page["title"], active, sidebar_for(rel), toc_for(page),
                 crumb_html(rel, raw_href(rel)), body, "docs/" + rel)


def _natkey_path(p):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name)]


def dir_index_page(d):
    d = d.strip("/")
    base = ROOT / d if d else ROOT
    children = []
    for e in sorted(base.iterdir(), key=_natkey_path):
        if e.name.startswith("."):
            continue
        rel = f"{d}/{e.name}" if d else e.name
        if any(s in SKIP_SEG for s in rel.split("/")[:-1]):
            continue
        if e.is_dir():
            du = dir_page_url(rel)
            children.append(f'<li><a href="{du or raw_href(rel)}" class="dim">'
                            f'{esc(e.name)}/</a></li>')
        elif e.name.endswith(".md") and rel in render_set():
            children.append(f'<li><a href="{rel_url(rel)}">{esc(e.name)}</a>'
                            f' <span class="dim">- {esc(page_title(rel))}</span></li>')
        elif e.is_file():
            children.append(f'<li><a href="{raw_href(rel)}" class="dim">'
                            f'{esc(e.name)}</a></li>')
    body = (f'<h1 class="doc-title mono">{esc(d if d else "agent-learning")}/</h1>'
            f'<ul class="dir-index">{"".join(children)}</ul>')
    crumb = ('' if not d else
             f'<nav class="crumb"><a href="/">agent-learning</a>'
             f'<span class="crumb-sep">/</span><span>{esc(d)}/</span></nav>')
    side = siblings_sidebar((d + "/x.md") if d else "x.md")
    return shell((d or "agent-learning") + "/", section_of((d or "x") + "/x.md"),
                 side, "", crumb, body, "docs/" + d + "/")


# ---------- 首页 ----------
def home_page():
    tid = current_theme()
    if tid in ("rn", "interview"):
        return tracks_home_page(tid)
    if tid == "algo":
        return algo_home_page()
    return agent_home_page()


def _qz_cards(qz_list):
    """qz-card 标记与 quiz_index 一致, 前端 js 会回填最佳成绩。"""
    cards = ""
    for qz in qz_list:
        cards += f'''<article class="qz-card">
  <div class="qz-head"><span class="qz-name">{esc(qz["module"])}</span>
    <span class="qz-score mono" data-quiz-best="{esc(qz["id"])}">未测</span></div>
  <div class="qz-meta dim">{len(qz["questions"])} 题 · ≥80% 通过</div>
  <div class="qz-links"><a href="/quiz/{esc(qz["id"])}.html">开始自测 →</a>
    <a href="/{esc(qz["note"])}">讲义</a></div>
</article>'''
    return f'<div class="qz-grid">{cards}</div>'


def _tracks_for_theme(tid):
    tracks = interview_tracks()
    if not isinstance(tracks, dict):
        return []
    return [(slug, tr) for slug, tr in tracks.items()
            if isinstance(tr, dict) and tr.get("theme") == tid]


def _track_doc_href(path):
    if path.endswith(".md") and path in render_set():
        return rel_url(path)
    if path and (ROOT / path).exists():
        return raw_href(path)
    return None


def _track_card(slug, tr):
    title = tr.get("title") or slug
    docs = ""
    for doc in tr.get("docs", []):
        if not isinstance(doc, dict):
            continue
        path = doc.get("path", "")
        href = _track_doc_href(path)
        label = page_title(path) if path in render_set() else Path(path).stem
        main = (f'<a href="{href}">{esc(label)}</a>' if href
                else f'<span class="dim">{esc(label)}</span>')
        desc = f' —— {esc(doc.get("desc", ""))}' if doc.get("desc") else ""
        docs += (f'<li><span class="fq mono">{esc(doc.get("badge", ""))}</span>'
                 f'{main}{desc}</li>')
    qbyid = {q["id"]: q for q in quizzes()}
    track_quizzes = [qbyid[qid] for qid in tr.get("quizzes", []) if qid in qbyid]
    quiz_html = _qz_cards(track_quizzes) if track_quizzes else ""
    rhythm = (f'<p class="rhythm">{esc(tr["rhythm"])}</p>'
              if tr.get("rhythm") else "")
    out_dir = (f'<p class="dim">输出目录 <span class="mono">{esc(tr.get("outDir", ""))}</span></p>'
               if tr.get("outDir") else "")
    return f"""<article class="track-card" id="track-{esc(slug)}">
  <div class="track-head"><h3>{esc(title)}</h3><span class="mono dim">{esc(tr.get("status", ""))}</span></div>
  {out_dir}
  <ul class="freq-list">{docs}</ul>
  {quiz_html}
  {rhythm}
</article>"""


def tracks_home_page(tid):
    entries = _tracks_for_theme(tid)
    active = [(slug, tr) for slug, tr in entries if tr.get("status") == "active"]
    archived = [(slug, tr) for slug, tr in entries if tr.get("status") != "active"]
    first_doc = next((doc.get("path") for _, tr in active
                      for doc in tr.get("docs", [])
                      if isinstance(doc, dict) and doc.get("path")), None)
    first_href = ((_track_doc_href(first_doc) if first_doc else None)
                  or "/docs/11-interview/README.html")
    subtitles = {
        "rn": "React Native 求职笔试/面试备战 · 按方向组织",
        "interview": "后端 / Full Stack 面试备战 · 按公司方向组织",
    }
    theme = THEMES[tid]
    brand_plain = re.sub(r"<[^>]+>", "", theme["brand"])
    sections = ""
    if active:
        cards = "".join(_track_card(slug, tr) for slug, tr in active)
        sections += (f'<section class="home-sec"><h2 class="hs-title mono">ACTIVE · 备战方向</h2>'
                     f'{cards}</section>')
    if archived:
        cards = "".join(_track_card(slug, tr) for slug, tr in archived)
        sections += (f'<section class="home-sec"><h2 class="hs-title mono">ARCHIVED · 归档方向</h2>'
                     f'{cards}</section>')
    if not sections:
        sections = '<p class="dim">当前主题还没有登记面试备战 track。</p>'
    body = f"""
<div class="hero">
  <div class="hero-grid" aria-hidden="true"></div>
  <h1 class="mono hero-title">{esc(brand_plain)}</h1>
  <p class="hero-sub">{esc(subtitles.get(tid, theme["name"]))}</p>
  <p class="hero-src dim">tracks 数据来自 <span class="mono">agent-learning/11-interview/tracks.json</span>；输出目录与各 track 讲义/自测如下。</p>
  <a class="continue-btn" href="{first_href}">进入备战 →</a>
</div>
{sections}"""
    return shell(theme["name"] + " 备战", "home", "", "", "", body, "index")

def algo_home_page():
    rows = ""
    base = "08-algorithm/"
    for rel in sorted(r for r in render_set()
                      if r.startswith(base) and r.endswith(".md")
                      and r != base + "README.md" and "/problems/" not in r):
        rows += (f'<li><a href="{rel_url(rel)}">{esc(page_title(rel))}</a></li>')
    body = f'''
<div class="hero">
  <div class="hero-grid" aria-hidden="true"></div>
  <h1 class="mono hero-title">ALGO://TRAINING</h1>
  <p class="hero-sub">算法刷题线 · 讲义 → 判题 → 清单勾选</p>
  <p class="hero-src dim">周一晚读讲义，周二-五做题；错题不勾、隔晚重做对了才勾。🔥 = LeetCode Hot 100 优先。</p>
  <a class="continue-btn" href="/docs/08-algorithm/README.html">进入刷题清单 →</a>
</div>

<section class="home-sec"><h2 class="hs-title mono">主线 · 三个入口</h2>
  <ul class="freq-list">
    <li><span class="fq mono">单</span><a href="/docs/08-algorithm/README.html">刷题清单</a> —— 12 周排期 + 145 题勾选（进度存本浏览器）</li>
    <li><span class="fq mono">判</span><a href="/algo/">判题台</a> —— 站内写代码判题（47 题覆盖各章）</li>
    <li><span class="fq mono">解</span><a href="/03-materials/repos/leetcode-master/problems/">随想录题解库</a> —— 卡题查本地 179 篇中文题解</li>
  </ul></section>

<section class="home-sec"><h2 class="hs-title mono">讲义 · 按章</h2>
  <ul class="freq-list">{rows}</ul></section>'''
    return shell("算法训练", "home", "", "", "", body, "index")


def agent_home_page():
    fl = read_lines("LEARNING-FLOW.md")
    flow_t = next((t for t in parse_tables(fl)
                   if t[0] and "步骤" in t[0] and "产出" in t[0]), [])
    flow_cards = ""
    for r in flow_t[1:]:
        n, step, what, out = (cell_text(r[i]) for i in range(4))
        resolved = [{"label": l["label"], "href": md_to_href(l["url"], "")}
                    for l in (cell_links(r[4]) if len(r) > 4 else [])]
        first = next((x for x in resolved if x["href"]), None)
        files = " ".join(f'<a href="{x["href"]}">{esc(x["label"])}</a>' if x["href"]
                         else f'<span class="dim">{esc(x["label"])}</span>'
                         for x in resolved)
        main = (f'<span class="fc-n mono">{esc(n.zfill(2))}</span>'
                f'<span class="fc-step">{esc(step)}</span>'
                f'<span class="fc-what">{esc(what)}</span>'
                f'<span class="fc-out dim">产出: {esc(out)}</span>')
        flow_cards += (f'<div class="flow-card" data-step="{esc(n)}">'
                       + (f'<a class="fc-main" href="{first["href"]}">{main}</a>'
                          if first else f'<span class="fc-main">{main}</span>')
                       + (f'<span class="fc-files mono">{files}</span>' if files else "")
                       + "</div>")

    mods = modules_map()
    phase_chips = "".join(
        f'<div class="phase-chip" style="--pc:{p["color"]}">'
        f'<div class="pc-head mono">{p["id"]} {esc(p["tag"])}</div>'
        f'<div class="pc-name">{esc(p["name"])}</div>'
        f'<div class="pc-mods dim">M{p["modules"][0]}-M{p["modules"][-1]}'
        + (" · " + esc(" · ".join(mods[n]["title"] for n in p["modules"]
                                 if mods.get(n, {}).get("title")))
           if any(mods.get(n, {}).get("title") for n in p["modules"]) else "")
        + "</div></div>"
        for p in meta()["phases"] if p["id"] != "S")

    freq_t = next((t for t in parse_tables(read_lines("00-original-post/07-job-hunting.md"))
                   if t[0] and "频率" in t[0][0]), [])
    freq_lis = ""
    for r in freq_t[1:]:
        links = " ".join(
            (f'<a href="{h}">{esc(l["label"])}</a>' if (h := md_to_href(l["url"], "00-original-post"))
             else esc(l["label"]))
            for l in cell_links(r[2]))
        freq_lis += (f'<li><span class="fq mono">{esc(cell_text(r[0]))}</span>'
                     f'{esc(cell_text(r[1]))}<span class="fq-links">{links}</span></li>')

    rhythm = next((l for l in fl if l.startswith("- **每天**")), "")
    daily = cell_text(re.sub(r"^- \*\*每天\*\*：", "", rhythm))
    nf = note_file_map()
    note_urls = {str(n): rel_url(r) for n, r in nf.items() if r in render_set()}

    core_mods = countable_modules()
    core_mods_attr = ",".join(str(n) for n in core_mods)
    note_ids, practice_slugs = set(), set()
    for rel in all_md():
        nm = re.match(r"^02-notes/(\d+)-[^/]+\.md$", rel)
        if nm:
            note_ids.add(int(nm.group(1)))
        pm = re.match(r"^04-practice/([^/]+)/README\.md$", rel)
        if pm:
            practice_slugs.add(pm.group(1))
    agent_quizzes = [q for q in quizzes() if quiz_theme(q) == "agent"]
    theme_quiz_ids = ",".join(q["id"] for q in agent_quizzes)
    algo_total = sum(1 for line in read_lines("08-algorithm/README.md")
                     if re.match(r"^\s*- \[[ xX]\]", line))
    body = f'''
<div class="hero">
  <div class="hero-grid" aria-hidden="true"></div>
  <h1 class="mono hero-title">AGENT://LEARNING</h1>
  <p class="hero-sub">社招后端 → AI Agent 工程师 · 全离线学习资料库</p>
  <p class="hero-src dim">内容整理自 Neo Lee 的原帖 <a href="https://linux.do/t/topic/3054536">《社招后端转型 Agent 路径 (已落地)》</a> (linux.do)及其评论区; 阶段划分参考 <a href="https://study.code1024.cc/">study.code1024.cc</a>。</p>
  <a class="continue-btn" id="continueBtn" href="{rel_url(nf[1]) if 1 in nf else "#"}">继续学习 →</a>
</div>

<section class="progress-strip" id="progressStrip" data-total-core="{len(core_mods)}" data-total-notes="{len(note_ids)}" data-total-practice="{len(practice_slugs)}" data-total-algo="{algo_total}" data-core-mods="{core_mods_attr}" data-theme-quiz-ids="{theme_quiz_ids}">
  <div class="ps-item"><span class="ps-num mono" id="psModules">0/{len(core_mods)}</span><span class="ps-lab">模块掌握</span></div>
  <div class="ps-item"><span class="ps-num mono" id="psPractice">0/{len(practice_slugs)}</span><span class="ps-lab">练习完成</span></div>
  <div class="ps-item"><span class="ps-num mono" id="psRead">0/{len(note_ids)}</span><span class="ps-lab">讲义已读</span></div>
  <div class="ps-item"><span class="ps-num mono" id="psQuiz" data-total="{len(agent_quizzes)}" data-theme-quiz-ids="{theme_quiz_ids}">0/{len(agent_quizzes)}</span><span class="ps-lab">自测通过</span></div>
  <a class="ps-item algo" href="{rel_url("08-algorithm/README.md")}" title="去算法清单勾选"><span class="ps-num mono"><span id="psAlgo" data-cb="cb:docs/08-algorithm/README.md" data-total-algo="{algo_total}">0</span><span class="ps-target" id="psAlgoTotal" data-total-algo="{algo_total}">/{algo_total}</span></span><span class="ps-lab">算法题</span></a>
</section>

<section class="home-sec"><h2 class="hs-title mono">FLOW · 八步流程</h2><div class="flow-cards">{flow_cards}</div></section>

<section class="home-sec"><h2 class="hs-title mono">PHASES · 六个阶段</h2><div class="phase-strip">{phase_chips}</div></section>

<section class="home-sec"><h2 class="hs-title mono">高频 · 评论区面试题</h2>
  <p class="dim">频率措辞为原帖作者原话 (见 <a href="{rel_url("00-original-post/07-job-hunting.md")}">07-job-hunting §4</a>)。</p>
  <ul class="freq-list">{freq_lis}</ul></section>

<section class="home-sec"><h2 class="hs-title mono">RHYTHM · 每日节奏</h2>
  <p class="rhythm">{esc(daily)}</p></section>

<section class="home-sec"><h2 class="hs-title mono">PROGRESS · 进度数据</h2>
  <div class="pg-actions">
    <button class="btn" id="exportBtn">导出进度 JSON</button>
    <button class="btn" id="importBtn">导入进度 JSON</button>
    <input type="file" id="importFile" accept=".json,application/json" hidden>
    <button class="btn danger" id="resetBtn">重置全部进度</button>
    <span class="dim">进度保存在本浏览器 localStorage (file:// 下按文件路径隔离, 用同一浏览器打开即共享)。</span>
  </div></section>
<script>window.__NOTE_URLS={json.dumps(note_urls, ensure_ascii=False)};</script>'''
    return shell("首页", "home", "", "", "", body, "index")


# ---------- 路线页 ----------
def route_page():
    mods = modules_map()
    qz_of = {q["id"]: q for q in quizzes()}
    inline = lambda s: md.renderInline(s or "")
    secs = ""
    for p in meta()["phases"]:
        cards = ""
        for n in p["modules"]:
            m = mods.get(n)
            if not m:
                continue
            note = rel_url(m["note_rel"]) if m.get("note_rel") in render_set() else None
            badges = "".join([
                '<span class="badge core">🔥 CORE</span>' if m.get("core") else "",
                '<span class="badge opt">可选</span>' if m.get("optional") else "",
                f'<span class="badge freq">📌 {esc(m["freq"])}</span>' if m.get("freq") else "",
            ])
            practices = " · ".join(
                f'<a href="/docs/04-practice/{pr}/README.html">{esc(pr)}</a>'
                for pr in m.get("practices", []))
            mats = "".join(
                (f'<a href="{esc(h)}"{" target=\"_blank\" rel=\"noopener\"" if re.match(r"^https?:", h or "", re.I) else ""} title="{esc(l["label"])}">{esc(l["label"])}</a>'
                 if (h := md_to_href(l["url"], "00-original-post"))
                 else f'<span class="dim" title="{esc(l["label"])}">{esc(l["label"])}</span>')
                for l in cell_links(m.get("materials_md", "")))
            focus_det = (f'<details class="mod-focus"><summary>原帖重点说明</summary>'
                         f'<div class="mf-body">{inline(m["focus"])}</div></details>'
                         if m.get("focus") else "")
            ck = ""
            if m.get("practice") or m.get("standard"):
                ck = (f'<div class="mod-ck"><div class="ck-row"><span class="ck-l mono">动手实践</span>'
                      f'<span>{esc(m.get("practice") or "")}</span></div>'
                      f'<div class="ck-row"><span class="ck-l mono">掌握标准</span>'
                      f'<span>{esc(m.get("standard") or "")}</span></div>'
                      f'<div class="ck-src dim">动手实践 / 掌握标准来自 <a href="https://study.code1024.cc/">study.code1024.cc</a> 整理</div></div>')
            qid = f"{n:02d}"
            links = "".join([
                f'<a class="mc-note" href="{note}">讲义 {n:02d} →</a>' if note else "",
                f'<span class="mc-mats">{mats}</span>' if mats else "",
                f'<span class="mc-pra">练习: {practices}</span>' if practices else "",
                (f'<a class="mc-quiz" href="/quiz/{qid}.html">自测 →</a>'
                 if qid in qz_of else ""),
            ])
            cards += f'''<article class="mod-card" id="m{n}" data-mod="{n}"{' data-core="1"' if m.get("core") else ""}{' data-freq="1"' if m.get("freq") else ""} style="--pc:{p["color"]}">
        <div class="mc-head"><span class="mono mc-num">M{n:02d}</span>
          <h3 class="mc-title">{esc(m.get("title", ""))}</h3><span class="mono mc-phase" style="--pc:{p["color"]}">{p["id"]}</span>{badges}</div>
        {focus_det}{ck}
        <div class="mc-links">{links}</div>
        <div class="mc-toggles"><button class="tg" data-act="master" data-mod="{n}">标记掌握</button><button class="tg" data-act="read" data-mod="{n}">标记已读</button></div>
      </article>'''
        secs += (f'<section class="route-phase" style="--pc:{p["color"]}">'
                 f'<h2 class="rp-title mono"><span class="rp-id">{p["id"]}</span> {esc(p["name"])}</h2>'
                 f'<div class="mod-grid">{cards}</div></section>')
    body = f'''
<h1 class="doc-title">学习路线 · 6 阶段 20 模块</h1>
<p class="dim">🔥 = 原帖强调的重点 · 📌 = 评论区高频题 · 进度存在本浏览器。</p>
<div class="route-filters mono">
  <button class="rf on" data-f="all">全部</button>
  <button class="rf" data-f="todo">未掌握</button>
  <button class="rf" data-f="core">重点</button>
  <button class="rf" data-f="freq">高频</button>
</div>
{secs}'''
    return shell("学习路线", "route", "", "", "", body, "route")


# ---------- 资料库 ----------
def library_page():
    entries = []
    cat = sub = ""
    for l in read_lines("01-resource-index.md"):
        h2, h3 = re.match(r"^##\s+(.+)", l), re.match(r"^###\s+(.+)", l)
        if h2:
            cat, sub = h2.group(1).strip(), ""
            continue
        if h3:
            sub = h3.group(1).strip()
            continue
        if not re.match(r"^\s*\|.*\|\s*$", l) or re.match(r"^\s*\|[\s:|-]+\|\s*$", l):
            continue
        cells = [c.strip() for c in re.sub(r"^\s*\|", "", re.sub(r"\|\s*$", "", l)).split("|")]
        if cells[0] == "资源" or not cells[0] or len(cells) < 4:
            continue
        entries.append({"cat": f"{cat} / {sub}" if sub else cat,
                        "name": cell_text(cells[0]), "type": cells[1],
                        "online": cell_links(cells[2]), "local": cells[3]})
    papers_dir = ROOT / "03-materials" / "papers"
    paper_files = {f.name for f in papers_dir.glob("*.pdf")} if papers_dir.is_dir() else set()
    for t in parse_tables(read_lines("03-materials/papers/README.md")):
        if not t[0] or t[0][0] != "arXiv":
            continue
        for r in t[1:]:
            pid = cell_text(r[0])
            pdf = next((f for f in paper_files if f.startswith(pid)), None)
            entries.append({
                "cat": "论文 (papers/)", "name": cell_text(r[1]), "type": "📑",
                "online": [{"label": f"arXiv {pid}", "url": f"https://arxiv.org/abs/{pid}"}],
                "local": f"03-materials/papers/{pdf}" if pdf else "03-materials/papers/",
                "note": cell_text(r[2]) if len(r) > 2 else "",
                "module": cell_text(r[3]) if len(r) > 3 else ""})

    def local_href(raw):
        codes = cell_codes(raw)
        if not codes:
            t = cell_text(raw)
            return f'<span class="dim">{esc(t or "仅链接")}</span>'
        out = []
        for c in codes:
            rel = c.rstrip("/")
            du = dir_page_url(rel)
            if du:
                out.append(f'<a href="{du}" title="本地渲染页">{esc(c)}</a>')
            elif (ROOT / rel).exists():
                out.append(f'<a href="{raw_href(rel)}">{esc(c)}</a>')
            else:
                out.append(f'<span class="dim">{esc(c)}</span>')
        return " · ".join(out)

    rows = ""
    for i, e in enumerate(entries):
        online = " ".join(f'<a href="{esc(l["url"])}" target="_blank" rel="noopener">{esc(l["label"])}</a>'
                          for l in e["online"])
        note = (f'<div class="lib-note dim">{esc(e.get("note", ""))}'
                f'{" · " + esc(e["module"]) if e.get("module") else ""}</div>'
                if e.get("note") or e.get("module") else "")
        onl = f'<span class="lib-online">🌐 {online}</span>' if online else ""
        rows += f'''<div class="lib-row" data-i="{i}">
      <div class="lib-cat mono dim">{esc(e["cat"])}</div>
      <div class="lib-main"><span class="lib-type">{esc(e["type"])}</span><span class="lib-name">{esc(e["name"])}</span>{note}
        <div class="lib-links">{onl}<span class="lib-local">📁 {local_href(e["local"])}</span></div></div>
    </div>'''
    cats = sorted({e["cat"].split(" / ")[0] for e in entries})
    types = sorted({e["type"] for e in entries if e["type"]})
    body = f'''
<h1 class="doc-title">资料库</h1>
<p class="dim">全部资源来自 <a href="{rel_url("01-resource-index.md")}">01-resource-index.md</a> 与 <a href="{rel_url("03-materials/papers/README.md")}">papers/README.md</a>。🌐 在线链接需要网络; 📁 为本地文件/目录或站内渲染页。</p>
<div class="lib-bar">
  <input id="libSearch" type="text" placeholder="搜索资源名 / 分类…">
  <select id="libCat"><option value="">全部分类</option>{"".join(f"<option>{esc(c)}</option>" for c in cats)}</select>
  <select id="libType"><option value="">全部类型</option>{"".join(f"<option>{esc(t)}</option>" for t in types)}</select>
  <span class="dim mono" id="libCount"></span>
</div>
<div class="lib-list" id="libList">{rows}</div>
<script>window.__LIB_COUNT={len(entries)};</script>'''
    return shell("资料库", "library", "", "", "", body, "library")


# ---------- 自测 ----------
def quiz_page(qid):
    qz = next((q for q in quizzes() if q["id"] == qid), None)
    if not qz:
        return None
    note_href = "/" + qz["note"]
    fields = ""
    for i, q in enumerate(qz["questions"]):
        opts = "".join(
            f'<label class="opt"><input type="radio" name="q{i}" value="{j}">'
            f'<span class="opt-t">{esc(o)}</span></label>'
            for j, o in enumerate(q["options"]))
        ref = (f'<a class="q-ref" href="{note_href}{q["ref"]}">→ 讲义对应小节</a>'
               if q.get("ref") else "")
        fields += f'''<fieldset class="q" data-answer="{q["answer"]}">
  <legend class="q-t"><span class="q-n mono">Q{i + 1}</span>{esc(q["q"])}</legend>
  {opts}
  <div class="q-fb" hidden><div class="q-ex">{esc(q["explain"])}</div>{ref}</div>
</fieldset>'''
    body = f'''<h1 class="doc-title">自测 · {esc(qz["module"])}</h1>
<p class="dim">{len(qz["questions"])} 题 · 选完立即给解析 · ≥80% 记为通过, 成绩只存本浏览器 · <a href="{note_href}">📖 回讲义复习</a></p>
<div class="quiz" id="quizBox" data-quiz="{qz["id"]}">{fields}
<div class="quiz-result" id="quizResult" hidden><span class="qr-num"></span><span class="qr-verdict"></span>
  <button class="tg" id="quizRetry">重测</button> <a href="{note_href}" class="qr-note">先去复习 →</a></div></div>'''
    return shell("自测 · " + qz["module"], "quiz", "", "", "", body,
                 "quiz/" + qz["id"])


def quiz_index_page():
    tid = current_theme()
    mine = [q for q in quizzes() if quiz_theme(q) == tid]
    tname = THEMES[tid]["name"]
    if not mine:
        body = f'''<h1 class="doc-title">模块自测</h1>
<p class="dim">「{esc(tname)}」主题下暂无选择题自测。算法线直接在 <a href="/algo/">判题台</a> 写代码判题；切换主题点顶栏右上分段按钮。</p>'''
        return shell("模块自测", "quiz", "", "", "", body, "quiz")

    cards_html = ""
    track_entries = _tracks_for_theme(tid)
    if track_entries:
        qbyid = {q["id"]: q for q in mine}
        used = set()
        for slug, tr in track_entries:
            qlist = [qbyid[qid] for qid in tr.get("quizzes", []) if qid in qbyid]
            if not qlist:
                continue
            used.update(q["id"] for q in qlist)
            title = tr.get("title") or slug
            out_dir = (f' · <span class="mono">{esc(tr.get("outDir", ""))}</span>'
                       if tr.get("outDir") else "")
            cards_html += (f'<section class="home-sec"><h2 class="hs-title mono">'
                           f'{esc(title)} <span class="dim">{esc(tr.get("status", ""))}</span></h2>'
                           f'<p class="dim">track <span class="mono">{esc(slug)}</span>{out_dir}</p>'
                           f'{_qz_cards(qlist)}</section>')
        rest = [q for q in mine if q["id"] not in used]
        if rest:
            cards_html += ('<section class="home-sec"><h2 class="hs-title mono">其他自测</h2>'
                           f'{_qz_cards(rest)}</section>')
    if not cards_html:
        cards_html = _qz_cards(mine)
    body = f'''<h1 class="doc-title">模块自测 · {esc(tname)}</h1>
<p class="dim">参照 teach-skill 的检索练习: 先测再看答, 答错回讲义/速查卡。成绩存在本浏览器；仅显示当前主题（{esc(tname)}）的自测。</p>
{cards_html}'''
    return shell("模块自测", "quiz", "", "", "", body, "quiz")
