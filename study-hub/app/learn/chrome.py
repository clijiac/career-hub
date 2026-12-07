"""骨架层: topbar/侧栏/TOC/面包屑/front-matter 条/进度按钮/上一下一页/shell。

所有页面共用同一个 shell()--doc 页给侧栏+TOC+面包屑, 定制页给空。
"""
import html as _html
import re
from pathlib import Path

from .corpus import all_md, dir_page_url, meta, raw_href, rel_url
from .data import countable_modules, modules_map, note_file_map
from .render import page_title
from .themes import THEMES, current_theme, nav_items


def esc(s):
    return _html.escape(str(s), quote=True)


_EXTERNAL = ("/jobs/",)


def _nav_links(active):
    items = nav_items(current_theme())
    return "".join(
        f'<a href="{esc(h)}"{" class=\"on\"" if k == active else ""}'
        f'{" target=\"_blank\" rel=\"noopener\"" if h in _EXTERNAL else ""}>{esc(t)}</a>'
        for t, h, k in items)


def theme_switcher():
    """顶栏主题切换: 三分段链接, 当前主题高亮; /theme/<id> 端点写 cookie。"""
    tid = current_theme()
    links = ""
    for key, t in THEMES.items():
        on = key == tid
        st = ("padding:.12rem .45rem;border-radius:.35rem;font-size:.7rem;"
              "font-weight:600;text-decoration:none;letter-spacing:.02em;"
              + ("background:var(--accent);color:#fff;" if on
                 else "color:var(--fg-dim,#8fa1bd);"))
        links += f'<a href="/theme/{key}" style="{st}" title="切换到 {esc(t["name"])} 主题">{esc(t["short"])}</a>'
    return (f'<span style="display:inline-flex;gap:.1rem;align-items:center;'
            f'border:1px solid var(--accent-dim);border-radius:.45rem;padding:.1rem;margin-right:.35rem">{links}</span>')


def topbar(active):
    tid = current_theme()
    brand = THEMES.get(tid, THEMES["agent"])["brand"]
    core_mods = countable_modules()
    core_mods_attr = ",".join(str(n) for n in core_mods)
    return f'''<header class="topbar">
  <a class="brand" href="/">{brand}</a>
  <nav class="topnav">{_nav_links(active)}</nav>
  <div class="top-actions">
    {theme_switcher()}
    <button id="searchBtn" class="iconbtn" title="搜索 (/ 或 Ctrl+K)" aria-label="搜索">⌕</button>
    <button id="fontDown" class="iconbtn" title="缩小字号" aria-label="缩小字号">A−</button>
    <button id="fontUp" class="iconbtn" title="放大字号" aria-label="放大字号">A+</button>
    <button id="themeBtn" class="iconbtn" title="切换明暗" aria-label="切换明暗">◑</button>
    <span class="progress-pill" id="progressPill" title="模块掌握进度" data-total-core="{len(core_mods)}" data-core-mods="{core_mods_attr}">0/{len(core_mods)}</span>
    <button id="drawerBtn" class="iconbtn drawer-btn" title="目录 / 导航" aria-label="目录 / 导航">☰</button>
  </div>
</header>'''


def sb_nav(active):
    return f'<div class="sb-nav">{_nav_links(active)}</div>'


NOTE_RE = re.compile(r"^02-notes/(\d+)-[^/]+\.md$")
PRACTICE_RE = re.compile(r"^04-practice/(\d+-[^/]+)/README\.md$")


def notes_sidebar(current):
    mods = modules_map()
    nf = note_file_map()
    groups = []
    for p in meta()["phases"]:
        items = ""
        for n in p["modules"]:
            rel = nf.get(n)
            if not rel:
                continue
            m = mods.get(n, {})
            cur = ' class="sb-link cur"' if rel == current else ' class="sb-link"'
            items += (f'<a{cur} href="{rel_url(rel)}" data-mod="{n}">'
                      f'<span class="mono sb-num">M{n:02d}</span>'
                      f'<span class="sb-t">{esc(m.get("title") or Path(rel).stem)}</span>'
                      f'<span class="sb-tick" hidden>✓</span></a>')
        groups.append(f'<div class="sb-group"><div class="sb-gtitle mono" '
                      f'style="--pc:{p["color"]}">{p["id"]} {esc(p["name"])}</div>{items}</div>')
    return "".join(groups)


def siblings_sidebar(rel):
    d = rel.rsplit("/", 1)[0] if "/" in rel else ""
    sibs = sorted(r for r in all_md()
                  if (r.rsplit("/", 1)[0] if "/" in r else "") == d)
    lis = "".join(
        f'<a class="sb-link{" cur" if r == rel else ""}" href="{rel_url(r)}">'
        f'{esc(page_title(r))}</a>' for r in sibs)
    du = dir_page_url(d) if d else "/docs/index.html"
    label = d.split("/")[-1] if d else "总览"
    title = f'<a class="sb-glink" href="{du}">{esc(label)}</a>' if du else esc(label)
    return f'<div class="sb-group"><div class="sb-gtitle">{title}</div>{lis}</div>'


def sidebar_for(rel):
    return notes_sidebar(rel) if NOTE_RE.match(rel) else siblings_sidebar(rel)


def toc_for(page):
    items = [h for h in page["headings"] if h["level"] in (2, 3)]
    if not items:
        return ""
    lis = "".join(f'<a class="toc-l{h["level"]}" href="#{h["slug"]}">{esc(h["text"])}</a>'
                  for h in items)
    return f'<aside class="toc"><div class="toc-title mono">ON THIS PAGE</div>{lis}</aside>'


def crumb_html(rel, src_link):
    segs = rel.split("/")
    parts = ['<a href="/">agent-learning</a>']
    acc = ""
    for s in segs[:-1]:
        acc = acc + "/" + s if acc else s
        du = dir_page_url(acc) or f"/docs/{acc}/index.html"
        parts.append(f'<a href="{du}">{esc(s)}</a>')
    parts.append(f"<span>{esc(Path(rel).stem)}</span>")
    if src_link:
        parts.append(f'<a class="crumb-src" href="{src_link}">源 .md</a>')
    return '<nav class="crumb">' + '<span class="crumb-sep">/</span>'.join(parts) + "</nav>"


def fm_bar(page):
    f = page["fm"]
    if not f:
        return ""
    src = f' · <a href="{esc(f["source_url"])}">来源原文</a>' if f.get("source_url") else ""
    fetched = f' · <span class="dim">{esc(f["fetched_at"])}</span>' if f.get("fetched_at") else ""
    note = f'<div class="fm-note">{esc(f["note"])}</div>' if f.get("note") else ""
    return f'<div class="fm-bar mono">{esc(f.get("title", ""))}{src}{fetched}{note}</div>'


def toggles_for(rel):
    nm = NOTE_RE.match(rel)
    if nm:
        n = int(nm.group(1))
        master = (f'<button class="tg" data-act="master" data-mod="{n}">标记掌握</button>'
                  if n in countable_modules() else "")
        return (f'<div class="doc-toggles"><button class="tg" data-act="read" data-mod="{n}">'
                f'标记已读</button>{master}</div>')
    pm = PRACTICE_RE.match(rel)
    if pm:
        slug = pm.group(1)
        link = lambda sub: raw_href(f"04-practice/{slug}/{sub}/")
        return f'''<div class="practice-box mono"><span class="pb-t">练习目录</span>
      <a href="{link("starter")}">starter/ 开始写</a>
      <a href="{link("solution")}">solution/ 参考实现 (写完再看)</a>
      <a href="{link("tests")}">tests/ 离线测试</a>
      <button class="tg" data-act="practice" data-practice="{slug}">标记完成</button>
    </div>'''
    return ""


def _natkey(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


def prev_next(rel):
    d = rel.rsplit("/", 1)[0] if "/" in rel else ""
    sibs = sorted((r for r in all_md()
                   if (r.rsplit("/", 1)[0] if "/" in r else "") == d),
                  key=_natkey)
    if rel not in sibs:
        return ""
    i = sibs.index(rel)
    pv = (f'<a class="pn prev" href="{rel_url(sibs[i-1])}">← {esc(page_title(sibs[i-1]))}</a>'
          if i > 0 else "<span></span>")
    nx = (f'<a class="pn next" href="{rel_url(sibs[i+1])}">{esc(page_title(sibs[i+1]))} →</a>'
          if i < len(sibs) - 1 else "")
    return f'<nav class="prevnext">{pv}{nx}</nav>'


def section_of(rel):
    return ("interview" if rel == "02-notes/24-interview-qa-bank.md"
            else "notes" if rel.startswith("02-notes/")
            else "practice" if rel.startswith("04-practice/")
            else "cheat" if rel.startswith("07-cheatsheets/")
            else "algo" if rel.startswith("08-algorithm/")
            else "general" if rel.startswith("09-general/")
            else "english" if rel.startswith("10-english/")
            else "interview" if rel.startswith("11-interview/")
            else "tracking" if rel.startswith("05-tracking/")
            else "flow" if rel == "LEARNING-FLOW.md"
            else "")


def shell(title, active, sidebar, toc, crumb, body, page_key):
    return f'''<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · agent-learning</title>
<link rel="stylesheet" href="/assets/app.css">
<script>document.documentElement.dataset.theme=localStorage.getItem('agent-learning:v1:theme')||'dark';var __fs=parseFloat(localStorage.getItem('agent-learning:v1:fontScale'));if(__fs)document.documentElement.style.setProperty('--user-scale',__fs);</script>
</head>
<body data-page="{esc(page_key)}" class="{"has-sb" if sidebar else "no-sb"}">
{topbar(active)}
<div class="layout">
  <aside class="sidebar" id="sidebar">{sb_nav(active)}{sidebar}</aside>
  <div class="sb-mask" id="sbMask"></div>
  <main class="content">
    {crumb}
    <article class="doc">{body}</article>
  </main>
  {toc}
</div>
<div class="search-overlay" id="searchOverlay" hidden>
  <div class="search-box">
    <input id="searchInput" type="text" placeholder="搜索全部讲义与资料…  (Esc 关闭)" autocomplete="off">
    <div id="searchResults" class="search-results"></div>
  </div>
</div>
<script src="/assets/site.js"></script>
</body>
</html>'''
