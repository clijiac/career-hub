"""Build a single-file, zero-CDN offline HTML learning website for iPad & desktop."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
STUDY_HUB = ROOT / "study-hub"
LEARNING_ROOT = ROOT / "agent-learning"
INTERVIEW_DIR = LEARNING_ROOT / "11-interview"
QUIZ_DIR = LEARNING_ROOT / "06-quiz"
OUT_HTML = INTERVIEW_DIR / "rn-study-offline.html"

if str(STUDY_HUB) not in sys.path:
    sys.path.insert(0, str(STUDY_HUB))

from app.learn import render as learn_render  # noqa: E402

DOCS_META = [
    ("ts-advanced", "11-interview/ts-advanced.md", "第 1 章 · TypeScript", "C# 老兵换脑到 20 万行工程"),
    ("react-hooks", "11-interview/react-hooks.md", "第 2 章 · React Hooks", "渲染快照、Fiber 链表与 RN 实战"),
    ("zustand-guide", "11-interview/zustand-guide.md", "第 3 章 · Zustand", "Redux 迁移、useShallow 与中间件"),
    ("swr-guide", "11-interview/swr-guide.md", "第 4 章 · SWR", "服务端缓存、乐观回滚与 RN 适配"),
    ("zod-guide", "11-interview/zod-guide.md", "第 5 章 · Zod", "TS 运行时防线与表单/API 校验"),
    ("rn-boostcamp-prep", "11-interview/rn-boostcamp-prep.md", "冲刺 · Boostcamp 专项", "Expo / 新架构 / WatermelonDB / 原生"),
    ("rn-written-test", "11-interview/rn-written-test.md", "基础 · RN 笔试讲义", "架构 / 性能 / 手写编码默写"),
]

QUIZ_IDS = [
    "rn-boostcamp-drill",
    "ts-advanced",
    "rn-expo-perf",
    "rn-offline-native",
    "rn-core",
    "js-ts",
    "react-hooks",
]

EXTRA_DOC_QUIZZES = {
    "ts-advanced": ["ts-advanced", "js-ts"],
    "react-hooks": ["react-hooks", "rn-boostcamp-drill"],
    "zustand-guide": ["rn-offline-native", "rn-boostcamp-drill"],
    "swr-guide": ["rn-offline-native"],
    "zod-guide": ["ts-advanced"],
    "rn-boostcamp-prep": ["rn-boostcamp-drill", "rn-expo-perf", "rn-offline-native", "ts-advanced"],
    "rn-written-test": ["rn-core", "js-ts", "react-hooks"],
}


def rewrite_doc_html(raw_html: str, doc_ids: set[str], quiz_ids: set[str]) -> str:
    soup = BeautifulSoup(raw_html, "lxml")

    # Remove the top H1 inside body since our reader renders a structured header bar above content
    body = soup.body if soup.body else soup

    # 1. Rewrite <a> links pointing to sibling .md docs or /quiz/*.html
    for a in body.find_all("a"):
        href = (a.get("href") or "").strip()
        if not href:
            continue
        qm = re.match(r"^/?quiz/([a-z0-9_-]+)\.html$", href)
        if qm and qm.group(1) in quiz_ids:
            qid = qm.group(1)
            a["href"] = f"#quiz/{qid}"
            a["data-quiz-link"] = qid
            continue
        dm = re.match(r"^(?:11-interview/)?([a-z0-9_-]+)\.md(?:#(.*))?$", href)
        if dm and dm.group(1) in doc_ids:
            did = dm.group(1)
            slug = dm.group(2)
            a["href"] = f"#doc/{did}/{slug}" if slug else f"#doc/{did}"
            a["data-doc-link"] = did
            if slug:
                a["data-slug"] = slug

    # 2. Turn inline <code>/quiz/xxx.html</code> mentions into clickable quiz links
    for code_el in list(body.find_all("code")):
        if code_el.find_parent("pre"):
            continue
        txt = (code_el.get_text() or "").strip()
        qm = re.match(r"^/?quiz/([a-z0-9_-]+)\.html$", txt)
        if qm and qm.group(1) in quiz_ids:
            qid = qm.group(1)
            link = soup.new_tag("a", href=f"#quiz/{qid}")
            link["class"] = "quiz-inline-link"
            link["data-quiz-link"] = qid
            link.string = txt
            code_el.replace_with(link)

    # 3. Wrap tables in scrollable container for iPad & mobile touch
    for table in list(body.find_all("table")):
        if table.parent and "table-wrap" in (table.parent.get("class") or []):
            continue
        wrapper = soup.new_tag("div")
        wrapper["class"] = "table-wrap"
        table.wrap(wrapper)

    return "".join(str(child) for child in body.contents)


def build_payload() -> dict:
    doc_ids = {d[0] for d in DOCS_META}
    quiz_ids = set(QUIZ_IDS)

    quizzes = []
    quiz_map = {}
    for qid in QUIZ_IDS:
        qpath = QUIZ_DIR / f"{qid}.json"
        qdata = json.loads(qpath.read_text(encoding="utf-8"))
        note = qdata.get("note", "")
        note_doc = None
        nm = re.match(r"^/?docs/11-interview/([a-z0-9_-]+)\.html$", note)
        if nm and nm.group(1) in doc_ids:
            note_doc = nm.group(1)
        qobj = {
            "id": qdata["id"],
            "module": qdata["module"],
            "noteDoc": note_doc,
            "questions": [
                {
                    "q": item["q"],
                    "options": item["options"],
                    "answer": item["answer"],
                    "explain": item.get("explain", ""),
                }
                for item in qdata["questions"]
            ],
        }
        quizzes.append(qobj)
        quiz_map[qid] = qobj

    docs = []
    for did, rel, label, desc in DOCS_META:
        page = learn_render.render_page(rel)
        html = rewrite_doc_html(page["body_html"], doc_ids, quiz_ids)
        rel_quizzes = [
            {"id": qid, "module": quiz_map[qid]["module"], "count": len(quiz_map[qid]["questions"])}
            for qid in EXTRA_DOC_QUIZZES.get(did, [])
            if qid in quiz_map
        ]
        docs.append(
            {
                "id": did,
                "rel": rel,
                "label": label,
                "desc": desc,
                "title": page["title"],
                "headings": [h for h in page["headings"] if h["level"] in (2, 3)],
                "html": html,
                "quizzes": rel_quizzes,
            }
        )

    return {
        "docs": docs,
        "quizzes": quizzes,
        "stats": {
            "docCount": len(docs),
            "quizCount": len(quizzes),
            "questionCount": sum(len(q["questions"]) for q in quizzes),
        },
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<title>RN 现代技术栈 · 离线学习站</title>
<style>
  :root {
    --bg: #ffffff;
    --bg-soft: #f8fafc;
    --bg-card: #f1f5f9;
    --border: #e2e8f0;
    --text: #0f172a;
    --text-dim: #64748b;
    --accent: #2563eb;
    --accent-soft: #eff6ff;
    --ok: #16a34a;
    --ok-soft: #dcfce7;
    --err: #dc2626;
    --err-soft: #fee2e2;
    --code-bg: #f6f8fa;
    --code-inline: #be123c;
    --font-size: 16px;
    --hl-kw: #b03060;
    --hl-str: #3a7d1e;
    --hl-num: #a3621a;
    --hl-cmt: #8b95a5;
    --hl-fn: #1d5fd1;
    --hl-type: #0e7d86;
    --hl-attr: #7b45c9;
  }

  html[data-theme="sepia"] {
    --bg: #f7f1e3;
    --bg-soft: #efe7d4;
    --bg-card: #e7dec8;
    --border: #d8ccb2;
    --text: #2c2419;
    --text-dim: #6e604b;
    --accent: #1d4ed8;
    --accent-soft: #e6ecf5;
    --ok: #15803d;
    --ok-soft: #dcecd9;
    --err: #b91c1c;
    --err-soft: #f2dada;
    --code-bg: #ece3cf;
    --code-inline: #9f1239;
    --hl-kw: #9b224f;
    --hl-str: #2f6b18;
    --hl-num: #925412;
    --hl-cmt: #847863;
    --hl-fn: #1b4ea8;
    --hl-type: #0b6970;
    --hl-attr: #6636ab;
  }

  html[data-theme="dark"] {
    --bg: #0f172a;
    --bg-soft: #111c33;
    --bg-card: #1e293b;
    --border: #293548;
    --text: #e2e8f0;
    --text-dim: #94a3b8;
    --accent: #60a5fa;
    --accent-soft: #172554;
    --ok: #4ade80;
    --ok-soft: #052e16;
    --err: #f87171;
    --err-soft: #450a0a;
    --code-bg: #0b1220;
    --code-inline: #fda4af;
    --hl-kw: #ff8ab0;
    --hl-str: #a9e29b;
    --hl-num: #f5c97b;
    --hl-cmt: #6d7f9f;
    --hl-fn: #82b4ff;
    --hl-type: #6fd8e0;
    --hl-attr: #c9a5f5;
  }

  * { box-sizing: border-box; }
  html, body { height: 100%; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    -webkit-font-smoothing: antialiased;
    -webkit-tap-highlight-color: transparent;
  }

  .app {
    display: flex;
    min-height: 100vh;
  }

  /* Sidebar */
  .sidebar {
    width: 300px;
    flex-shrink: 0;
    background: var(--bg-soft);
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    position: sticky;
    top: 0;
    height: 100vh;
    z-index: 40;
  }

  .sb-head {
    padding: 16px 16px 12px;
    border-bottom: 1px solid var(--border);
  }

  .sb-brand {
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.04em;
    color: var(--accent);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .sb-progress {
    margin-top: 8px;
    font-size: 12px;
    color: var(--text-dim);
  }

  .prog-track {
    margin-top: 5px;
    height: 6px;
    border-radius: 999px;
    background: var(--bg-card);
    overflow: hidden;
  }

  .prog-fill {
    height: 100%;
    background: var(--accent);
    border-radius: 999px;
    transition: width 0.25s ease;
  }

  .sb-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
    padding: 10px 14px 6px;
  }

  .sb-tab {
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text-dim);
    border-radius: 8px;
    padding: 8px 6px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    min-height: 38px;
  }

  .sb-tab.active {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }

  .sb-search {
    padding: 6px 14px 10px;
    border-bottom: 1px solid var(--border);
  }

  .sb-search input {
    width: 100%;
    padding: 9px 12px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text);
    font-size: 14px;
    outline: none;
  }

  .sb-search input:focus {
    border-color: var(--accent);
  }

  .sb-list {
    flex: 1;
    overflow-y: auto;
    padding: 10px;
    -webkit-overflow-scrolling: touch;
  }

  .nav-item {
    width: 100%;
    text-align: left;
    border: 1px solid transparent;
    background: transparent;
    color: var(--text);
    padding: 10px 12px;
    border-radius: 10px;
    cursor: pointer;
    margin-bottom: 4px;
    display: block;
    transition: background 0.15s ease;
  }

  .nav-item:hover {
    background: var(--bg-card);
  }

  .nav-item.active {
    background: var(--accent-soft);
    border-color: var(--accent);
  }

  .nav-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .nav-title {
    font-size: 14px;
    font-weight: 700;
    line-height: 1.35;
  }

  .nav-desc {
    font-size: 12px;
    color: var(--text-dim);
    margin-top: 3px;
    line-height: 1.35;
  }

  .pill {
    flex-shrink: 0;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 999px;
    background: var(--bg-card);
    color: var(--text-dim);
  }

  .pill.done {
    background: var(--ok-soft);
    color: var(--ok);
  }

  .search-hit {
    padding: 8px 12px;
    border-radius: 8px;
    cursor: pointer;
    margin-bottom: 4px;
    border: 1px solid var(--border);
    background: var(--bg);
  }

  .search-hit:hover {
    border-color: var(--accent);
  }

  .search-hit-kind {
    font-size: 11px;
    font-weight: 700;
    color: var(--accent);
  }

  .search-hit-title {
    font-size: 13px;
    font-weight: 600;
    margin-top: 2px;
  }

  .backdrop {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.45);
    z-index: 35;
  }

  .backdrop.open { display: block; }

  /* Main Area */
  .main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  .topbar {
    position: sticky;
    top: 0;
    z-index: 25;
    background: var(--bg-soft);
    border-bottom: 1px solid var(--border);
    padding: 8px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }

  .tb-left {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    flex: 1;
  }

  .tb-title {
    font-size: 14px;
    font-weight: 700;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .tb-right {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }

  .btn {
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    min-height: 36px;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }

  .btn:hover { border-color: var(--accent); }
  .btn.active {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }

  .btn-menu { display: none; }

  .seg {
    display: inline-flex;
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    background: var(--bg);
  }

  .seg button {
    border: 0;
    background: transparent;
    color: var(--text-dim);
    padding: 6px 9px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    min-height: 34px;
  }

  .seg button + button { border-left: 1px solid var(--border); }
  .seg button.active {
    background: var(--accent);
    color: #fff;
  }

  /* Floating TOC drawer */
  .toc-panel {
    display: none;
    position: fixed;
    top: 56px;
    right: 16px;
    width: min(340px, calc(100vw - 32px));
    max-height: calc(100vh - 80px);
    overflow-y: auto;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 12px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.16);
    padding: 10px;
    z-index: 30;
  }

  .toc-panel.open { display: block; }

  .toc-head {
    font-size: 12px;
    font-weight: 800;
    color: var(--text-dim);
    padding: 4px 8px 8px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 6px;
  }

  .toc-link {
    display: block;
    width: 100%;
    text-align: left;
    border: 0;
    background: transparent;
    color: var(--text);
    padding: 7px 8px;
    border-radius: 6px;
    font-size: 13px;
    line-height: 1.35;
    cursor: pointer;
  }

  .toc-link.l3 {
    padding-left: 20px;
    color: var(--text-dim);
    font-size: 12.5px;
  }

  .toc-link:hover { background: var(--bg-card); color: var(--accent); }

  /* Document Container */
  .content-wrap {
    flex: 1;
    padding: 24px 28px 64px;
    max-width: 860px;
    width: 100%;
    margin: 0 auto;
    font-size: var(--font-size);
    line-height: 1.78;
  }

  .doc-banner {
    background: var(--accent-soft);
    border: 1px solid var(--border);
    border-left: 4px solid var(--accent);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 20px;
  }

  .doc-banner-top {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }

  .doc-kicker {
    font-size: 12px;
    font-weight: 700;
    color: var(--accent);
    margin-bottom: 4px;
  }

  .doc-main-title {
    margin: 0;
    font-size: 1.45em;
    line-height: 1.3;
  }

  .doc-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
  }

  .chip-btn {
    border: 1px solid var(--accent);
    background: var(--bg);
    color: var(--accent);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
  }

  .chip-btn:hover { background: var(--accent); color: #fff; }

  .doc h1 { display: none; }

  .doc h2 {
    font-size: 1.28em;
    margin-top: 1.8em;
    margin-bottom: 0.7em;
    padding-bottom: 0.3em;
    border-bottom: 2px solid var(--border);
    scroll-margin-top: 70px;
  }

  .doc h3 {
    font-size: 1.08em;
    color: var(--accent);
    margin-top: 1.4em;
    margin-bottom: 0.5em;
    scroll-margin-top: 70px;
  }

  .doc p { margin: 0.65em 0; }
  .doc ul, .doc ol { padding-left: 1.5em; margin: 0.6em 0; }
  .doc li { margin: 0.35em 0; }

  .doc blockquote {
    margin: 1em 0;
    padding: 0.7em 1em;
    border-left: 4px solid var(--accent);
    background: var(--accent-soft);
    border-radius: 6px;
  }

  .doc blockquote p { margin: 0.25em 0; }

  .doc a {
    color: var(--accent);
    text-decoration: underline;
    text-underline-offset: 2px;
  }

  .doc code {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 0.87em;
    color: var(--code-inline);
    background: var(--code-bg);
    padding: 0.12em 0.35em;
    border-radius: 4px;
    border: 1px solid var(--border);
  }

  .pre-box {
    position: relative;
    margin: 1em 0;
  }

  .copy-btn {
    position: absolute;
    top: 8px;
    right: 8px;
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text-dim);
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    z-index: 2;
  }

  .copy-btn:hover { color: var(--accent); border-color: var(--accent); }

  .doc pre {
    margin: 0;
    padding: 14px 16px;
    background: var(--code-bg);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: 8px;
    overflow-x: auto;
    font-size: 0.84em;
    line-height: 1.55;
    -webkit-overflow-scrolling: touch;
  }

  body.wrap-code .doc pre {
    white-space: pre-wrap;
    word-break: break-word;
    overflow-x: visible;
  }

  .doc pre code {
    background: transparent;
    border: 0;
    padding: 0;
    color: var(--text);
    font-size: 1em;
  }

  /* Pygments syntax highlighting */
  .doc pre code .k, .doc pre code .kd, .doc pre code .kn, .doc pre code .kp,
  .doc pre code .kr, .doc pre code .kt, .doc pre code .nb, .doc pre code .ow { color: var(--hl-kw); }
  .doc pre code .s, .doc pre code .s1, .doc pre code .s2, .doc pre code .sb,
  .doc pre code .sc, .doc pre code .sd, .doc pre code .se, .doc pre code .sh,
  .doc pre code .si, .doc pre code .sr, .doc pre code .ss, .doc pre code .sx { color: var(--hl-str); }
  .doc pre code .m, .doc pre code .mb, .doc pre code .mf, .doc pre code .mh,
  .doc pre code .mi, .doc pre code .mo, .doc pre code .il { color: var(--hl-num); }
  .doc pre code .c, .doc pre code .c1, .doc pre code .cm, .doc pre code .cp,
  .doc pre code .cs, .doc pre code .gh, .doc pre code .gu { color: var(--hl-cmt); font-style: italic; }
  .doc pre code .nf, .doc pre code .fm, .doc pre code .nv, .doc pre code .vc,
  .doc pre code .vg, .doc pre code .vi, .doc pre code .vm { color: var(--hl-fn); }
  .doc pre code .nc, .doc pre code .ne, .doc pre code .nn, .doc pre code .no,
  .doc pre code .bp, .doc pre code .nd { color: var(--hl-type); }
  .doc pre code .n, .doc pre code .na, .doc pre code .nl, .doc pre code .ni,
  .doc pre code .nt, .doc pre code .nx, .doc pre code .py, .doc pre code .w { color: var(--hl-attr); }

  .table-wrap {
    width: 100%;
    overflow-x: auto;
    margin: 1em 0;
    border: 1px solid var(--border);
    border-radius: 8px;
    -webkit-overflow-scrolling: touch;
  }

  .doc table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88em;
    line-height: 1.5;
  }

  .doc th, .doc td {
    padding: 9px 11px;
    border-bottom: 1px solid var(--border);
    border-right: 1px solid var(--border);
    text-align: left;
    vertical-align: top;
  }

  .doc th:last-child, .doc td:last-child { border-right: 0; }
  .doc tr:last-child td { border-bottom: 0; }
  .doc th { background: var(--bg-card); font-weight: 700; white-space: nowrap; }
  .doc tbody tr:nth-child(even) td { background: var(--bg-soft); }

  .doc-footer {
    margin-top: 36px;
    padding-top: 18px;
    border-top: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }

  /* Quiz UI */
  .quiz-header {
    background: var(--bg-soft);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 18px;
  }

  .quiz-controls {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    margin-top: 12px;
  }

  .quiz-summary {
    background: var(--accent-soft);
    border: 1px solid var(--accent);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }

  .quiz-summary.pass {
    background: var(--ok-soft);
    border-color: var(--ok);
  }

  .q-card {
    background: var(--bg-soft);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 16px;
  }

  .q-title {
    font-weight: 700;
    font-size: 1em;
    line-height: 1.55;
    white-space: pre-wrap;
    margin-bottom: 12px;
  }

  .q-opts {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .opt-btn {
    width: 100%;
    text-align: left;
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text);
    border-radius: 10px;
    padding: 11px 14px;
    font-size: 0.94em;
    line-height: 1.45;
    cursor: pointer;
    min-height: 48px;
    display: flex;
    align-items: flex-start;
    gap: 10px;
  }

  .opt-btn:hover { border-color: var(--accent); }
  .opt-btn.selected {
    border-color: var(--accent);
    background: var(--accent-soft);
    font-weight: 600;
  }
  .opt-btn.correct {
    border-color: var(--ok);
    background: var(--ok-soft);
    color: var(--text);
    font-weight: 600;
  }
  .opt-btn.wrong {
    border-color: var(--err);
    background: var(--err-soft);
    color: var(--text);
  }

  .opt-key {
    font-weight: 800;
    color: var(--accent);
    flex-shrink: 0;
  }

  .q-explain {
    margin-top: 12px;
    padding: 10px 12px;
    border-radius: 8px;
    background: var(--bg);
    border: 1px solid var(--border);
    border-left: 3px solid var(--ok);
    font-size: 0.9em;
    line-height: 1.55;
  }

  .q-explain.is-wrong {
    border-left-color: var(--err);
  }

  @media (max-width: 959px) {
    .sidebar {
      position: fixed;
      left: 0;
      top: 0;
      bottom: 0;
      transform: translateX(-105%);
      transition: transform 0.22s ease;
      width: min(310px, 86vw);
    }
    .sidebar.open {
      transform: translateX(0);
    }
    .btn-menu { display: inline-flex; }
    .content-wrap { padding: 16px 16px 56px; }
  }
</style>
</head>
<body>
<noscript>
  <div style="padding:24px;font-family:sans-serif;line-height:1.7;">
    <h2>需要启用 JavaScript 才能使用离线交互功能</h2>
    <p>如果你是在 iPad/iPhone 自带「文件」App 的预览界面中打开，系统默认会禁用本地 HTML 的脚本。</p>
    <p>建议使用免费 App（如 <b>Documents by Readdle</b>、<b>HTML Viewer Q</b> 或 <b>Koder</b>）打开本文件，即可完整浏览全部 7 篇讲义与 108 道互动自测题。</p>
  </div>
</noscript>

<div class="app">
  <div id="backdrop" class="backdrop"></div>
  <aside id="sidebar" class="sidebar">
    <div class="sb-head">
      <div class="sb-brand">
        <span>RN://OFFLINE HUB</span>
        <span id="sbStats" style="font-weight:600;color:var(--text-dim);"></span>
      </div>
      <div class="sb-progress">
        <span id="progText">学习进度计算中...</span>
        <div class="prog-track"><div id="progFill" class="prog-fill" style="width:0%"></div></div>
      </div>
    </div>

    <div class="sb-tabs">
      <button id="tabDocs" class="sb-tab active" type="button">讲义</button>
      <button id="tabQuizzes" class="sb-tab" type="button">自测刷题</button>
    </div>

    <div class="sb-search">
      <input id="searchInput" type="search" placeholder="搜索章节、标题、关键字..." />
    </div>

    <div id="sbList" class="sb-list"></div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div class="tb-left">
        <button id="menuBtn" class="btn btn-menu" type="button">☰ 目录</button>
        <div id="tbTitle" class="tb-title">加载中...</div>
      </div>
      <div class="tb-right">
        <button id="tocBtn" class="btn" type="button">本页大纲</button>
        <div class="seg" aria-label="字体大小">
          <button id="fontMinus" type="button" title="缩小字号">A-</button>
          <button id="fontPlus" type="button" title="放大字号">A+</button>
        </div>
        <div class="seg" aria-label="主题切换">
          <button data-theme-btn="light" type="button">浅色</button>
          <button data-theme-btn="sepia" type="button">护眼</button>
          <button data-theme-btn="dark" type="button">暗黑</button>
        </div>
        <button id="wrapBtn" class="btn" type="button" title="代码块自动折行">折行</button>
      </div>
    </header>

    <div id="tocPanel" class="toc-panel"></div>
    <div id="content" class="content-wrap"></div>
  </main>
</div>

<script id="offline-data" type="application/json">__PAYLOAD_JSON__</script>
<script>
(function () {
  var DATA = JSON.parse(document.getElementById("offline-data").textContent);
  var DOCS = DATA.docs;
  var QUIZZES = DATA.quizzes;
  var DOC_MAP = {};
  DOCS.forEach(function (d, idx) { d.idx = idx; DOC_MAP[d.id] = d; });
  var QUIZ_MAP = {};
  QUIZZES.forEach(function (q, idx) { q.idx = idx; QUIZ_MAP[q.id] = q; });

  var STORE_KEY = "rn_offline_study_v1";
  var memFallback = {};
  function loadState() {
    try {
      var raw = window.localStorage.getItem(STORE_KEY);
      if (raw) return JSON.parse(raw);
    } catch (e) {}
    return memFallback.data || {
      theme: "light",
      fontSize: 16,
      wrapCode: true,
      readDocs: {},
      quizBest: {},
      quizMode: "practice"
    };
  }
  function saveState(st) {
    memFallback.data = st;
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(st));
    } catch (e) {}
  }

  var state = loadState();
  if (!state.readDocs) state.readDocs = {};
  if (!state.quizBest) state.quizBest = {};
  if (!state.fontSize) state.fontSize = 16;
  if (typeof state.wrapCode !== "boolean") state.wrapCode = true;
  if (!state.theme) state.theme = "light";
  if (!state.quizMode) state.quizMode = "practice";

  var ui = {
    sbTab: "docs",
    query: "",
    viewType: "doc",
    currentId: DOCS[0].id,
    quizAnswers: {},
    quizSubmitted: false,
    onlyWrongFilter: false
  };

  var $sidebar = document.getElementById("sidebar");
  var $backdrop = document.getElementById("backdrop");
  var $sbList = document.getElementById("sbList");
  var $tabDocs = document.getElementById("tabDocs");
  var $tabQuizzes = document.getElementById("tabQuizzes");
  var $searchInput = document.getElementById("searchInput");
  var $tbTitle = document.getElementById("tbTitle");
  var $tocBtn = document.getElementById("tocBtn");
  var $tocPanel = document.getElementById("tocPanel");
  var $content = document.getElementById("content");
  var $wrapBtn = document.getElementById("wrapBtn");

  function escHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function applyPrefs() {
    document.documentElement.setAttribute("data-theme", state.theme);
    document.documentElement.style.setProperty("--font-size", state.fontSize + "px");
    document.body.classList.toggle("wrap-code", Boolean(state.wrapCode));
    $wrapBtn.classList.toggle("active", Boolean(state.wrapCode));
    document.querySelectorAll("[data-theme-btn]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-theme-btn") === state.theme);
    });
  }

  function closeSidebar() {
    $sidebar.classList.remove("open");
    $backdrop.classList.remove("open");
  }
  function closeToc() {
    $tocPanel.classList.remove("open");
  }

  function updateProgress() {
    var readCount = DOCS.filter(function (d) { return Boolean(state.readDocs[d.id]); }).length;
    var passCount = QUIZZES.filter(function (q) {
      var b = state.quizBest[q.id];
      return b && b.pct >= 80;
    }).length;
    document.getElementById("sbStats").textContent =
      DATA.stats.docCount + "章 · " + DATA.stats.questionCount + "题";
    document.getElementById("progText").textContent =
      "讲义 " + readCount + "/" + DOCS.length + " 已学 · 自测 " + passCount + "/" + QUIZZES.length + " 达标";
    var totalSteps = DOCS.length + QUIZZES.length;
    var pct = Math.round(((readCount + passCount) / totalSteps) * 100);
    document.getElementById("progFill").style.width = pct + "%";
  }

  function renderSidebar() {
    $tabDocs.textContent = "讲义 (" + DOCS.length + ")";
    $tabQuizzes.textContent = "自测 (" + DATA.stats.questionCount + "题)";
    $tabDocs.classList.toggle("active", ui.sbTab === "docs");
    $tabQuizzes.classList.toggle("active", ui.sbTab === "quizzes");

    var q = ui.query.trim().toLowerCase();
    if (q) {
      var hits = [];
      DOCS.forEach(function (d) {
        if ((d.title + " " + d.label + " " + d.desc).toLowerCase().indexOf(q) !== -1) {
          hits.push({ kind: "讲义", title: d.label + " · " + d.title, target: "#doc/" + d.id });
        }
        d.headings.forEach(function (h) {
          if (h.text.toLowerCase().indexOf(q) !== -1) {
            hits.push({
              kind: d.label + " · 小节",
              title: h.text,
              target: "#doc/" + d.id + "/" + h.slug
            });
          }
        });
      });
      QUIZZES.forEach(function (qz) {
        if (qz.module.toLowerCase().indexOf(q) !== -1) {
          hits.push({ kind: "自测套题", title: qz.module, target: "#quiz/" + qz.id });
        } else {
          var matchedQ = qz.questions.find(function (item) {
            return item.q.toLowerCase().indexOf(q) !== -1;
          });
          if (matchedQ) {
            hits.push({
              kind: qz.module + " · 题目命中",
              title: matchedQ.q.slice(0, 48) + (matchedQ.q.length > 48 ? "..." : ""),
              target: "#quiz/" + qz.id
            });
          }
        }
      });

      if (!hits.length) {
        $sbList.innerHTML = '<div style="padding:16px;font-size:13px;color:var(--text-dim);">未找到匹配“' + escHtml(ui.query) + '”的内容</div>';
        return;
      }
      $sbList.innerHTML = hits.slice(0, 40).map(function (h) {
        return '<div class="search-hit" data-nav="' + escHtml(h.target) + '">' +
          '<div class="search-hit-kind">' + escHtml(h.kind) + '</div>' +
          '<div class="search-hit-title">' + escHtml(h.title) + '</div></div>';
      }).join("");
      return;
    }

    if (ui.sbTab === "docs") {
      $sbList.innerHTML = DOCS.map(function (d) {
        var active = ui.viewType === "doc" && ui.currentId === d.id;
        var done = Boolean(state.readDocs[d.id]);
        return '<button type="button" class="nav-item' + (active ? " active" : "") + '" data-nav="#doc/' + d.id + '">' +
          '<div class="nav-row">' +
            '<span class="nav-title">' + escHtml(d.label) + '</span>' +
            '<span class="pill' + (done ? " done" : "") + '">' + (done ? "已学 ✓" : "未学") + '</span>' +
          '</div>' +
          '<div class="nav-desc">' + escHtml(d.desc) + '</div>' +
        '</button>';
      }).join("");
    } else {
      $sbList.innerHTML = QUIZZES.map(function (qz) {
        var active = ui.viewType === "quiz" && ui.currentId === qz.id;
        var best = state.quizBest[qz.id];
        var pillText = best ? best.pct + "% (" + best.correct + "/" + best.total + ")" : qz.questions.length + " 题";
        var passed = best && best.pct >= 80;
        return '<button type="button" class="nav-item' + (active ? " active" : "") + '" data-nav="#quiz/' + qz.id + '">' +
          '<div class="nav-row">' +
            '<span class="nav-title">' + escHtml(qz.module) + '</span>' +
            '<span class="pill' + (passed ? " done" : "") + '">' + escHtml(pillText) + '</span>' +
          '</div>' +
          '<div class="nav-desc">共 ' + qz.questions.length + ' 题 · ≥80% 达标</div>' +
        '</button>';
      }).join("");
    }
  }

  function copyText(txt, btn) {
    function ok() {
      var prev = btn.textContent;
      btn.textContent = "已复制 ✓";
      setTimeout(function () { btn.textContent = prev; }, 1400);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(ok).catch(fallback);
    } else {
      fallback();
    }
    function fallback() {
      try {
        var ta = document.createElement("textarea");
        ta.value = txt;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
        ok();
      } catch (e) {}
    }
  }

  function renderDoc(docId, slug) {
    var doc = DOC_MAP[docId] || DOCS[0];
    ui.viewType = "doc";
    ui.currentId = doc.id;
    ui.sbTab = "docs";
    $tbTitle.textContent = doc.label + " · " + doc.title;
    $tocBtn.style.display = "inline-flex";

    var done = Boolean(state.readDocs[doc.id]);
    var quizChips = doc.quizzes.map(function (q) {
      return '<button type="button" class="chip-btn" data-nav="#quiz/' + q.id + '">自测：' + escHtml(q.module) + ' (' + q.count + '题) →</button>';
    }).join("");

    var prevDoc = doc.idx > 0 ? DOCS[doc.idx - 1] : null;
    var nextDoc = doc.idx < DOCS.length - 1 ? DOCS[doc.idx + 1] : null;

    var footerHtml = '<div class="doc-footer">' +
      (prevDoc ? '<button type="button" class="btn" data-nav="#doc/' + prevDoc.id + '">← 上一章：' + escHtml(prevDoc.label) + '</button>' : '<span></span>') +
      (nextDoc ? '<button type="button" class="btn active" data-nav="#doc/' + nextDoc.id + '">下一章：' + escHtml(nextDoc.label) + ' →</button>' : '<span></span>') +
    '</div>';

    $content.innerHTML =
      '<div class="doc-banner">' +
        '<div class="doc-banner-top">' +
          '<div>' +
            '<div class="doc-kicker">' + escHtml(doc.label) + '</div>' +
            '<h1 class="doc-main-title">' + escHtml(doc.title) + '</h1>' +
          '</div>' +
          '<button id="markReadBtn" type="button" class="btn' + (done ? " active" : "") + '">' +
            (done ? "已学完 ✓" : "标记为已学") +
          '</button>' +
        '</div>' +
        (quizChips ? '<div class="doc-chips">' + quizChips + '</div>' : '') +
      '</div>' +
      '<article class="doc">' + doc.html + '</article>' +
      footerHtml;

    document.getElementById("markReadBtn").addEventListener("click", function () {
      if (state.readDocs[doc.id]) delete state.readDocs[doc.id];
      else state.readDocs[doc.id] = true;
      saveState(state);
      updateProgress();
      renderSidebar();
      renderDoc(doc.id);
    });

    // Inject copy buttons onto every code block
    $content.querySelectorAll(".doc pre").forEach(function (pre) {
      var box = document.createElement("div");
      box.className = "pre-box";
      pre.parentNode.insertBefore(box, pre);
      box.appendChild(pre);
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "copy-btn";
      btn.textContent = "复制";
      btn.addEventListener("click", function () { copyText(pre.textContent || "", btn); });
      box.appendChild(btn);
    });

    // Build TOC panel
    $tocPanel.innerHTML = '<div class="toc-head">本页大纲（' + doc.headings.length + ' 节）</div>' +
      doc.headings.map(function (h) {
        return '<button type="button" class="toc-link l' + h.level + '" data-slug="' + escHtml(h.slug) + '">' + escHtml(h.text) + '</button>';
      }).join("");

    renderSidebar();

    if (slug) {
      var target = document.getElementById(slug);
      if (target) {
        setTimeout(function () { target.scrollIntoView({ behavior: "smooth", block: "start" }); }, 30);
        return;
      }
    }
    window.scrollTo(0, 0);
  }

  function renderQuiz(qid) {
    var quiz = QUIZ_MAP[qid] || QUIZZES[0];
    if (ui.viewType !== "quiz" || ui.currentId !== quiz.id) {
      ui.quizAnswers = {};
      ui.quizSubmitted = false;
      ui.onlyWrongFilter = false;
    }
    ui.viewType = "quiz";
    ui.currentId = quiz.id;
    ui.sbTab = "quizzes";
    $tbTitle.textContent = quiz.module;
    $tocBtn.style.display = "none";
    closeToc();

    var total = quiz.questions.length;
    var answeredCount = Object.keys(ui.quizAnswers).length;
    var correctCount = 0;
    var wrongIndices = [];

    quiz.questions.forEach(function (item, idx) {
      if (typeof ui.quizAnswers[idx] === "number") {
        if (ui.quizAnswers[idx] === item.answer) correctCount++;
        else wrongIndices.push(idx);
      }
    });

    var isPractice = state.quizMode === "practice";
    var showScore = (isPractice && answeredCount === total) || (!isPractice && ui.quizSubmitted);

    if (showScore) {
      var pct = Math.round((correctCount / total) * 100);
      var prevBest = state.quizBest[quiz.id];
      if (!prevBest || pct >= prevBest.pct) {
        state.quizBest[quiz.id] = { pct: pct, correct: correctCount, total: total };
        saveState(state);
        updateProgress();
      }
    }

    var bestInfo = state.quizBest[quiz.id];
    var headerHtml =
      '<div class="quiz-header">' +
        '<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;">' +
          '<div>' +
            '<div class="doc-kicker">专项自测 · ' + total + ' 题（≥80% 达标）</div>' +
            '<h1 class="doc-main-title">' + escHtml(quiz.module) + '</h1>' +
          '</div>' +
          (quiz.noteDoc ? '<button type="button" class="btn" data-nav="#doc/' + quiz.noteDoc + '">回看配套讲义 →</button>' : '') +
        '</div>' +
        '<div class="quiz-controls">' +
          '<div class="seg">' +
            '<button type="button" id="modePractice" class="' + (isPractice ? "active" : "") + '">练习模式（即选即判）</button>' +
            '<button type="button" id="modeExam" class="' + (!isPractice ? "active" : "") + '">模拟测验（交卷批改）</button>' +
          '</div>' +
          '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">' +
            '<span style="font-size:13px;color:var(--text-dim);">已作答 ' + answeredCount + '/' + total + (bestInfo ? ' · 历史最佳 ' + bestInfo.pct + '%' : '') + '</span>' +
            (!isPractice && !ui.quizSubmitted ? '<button type="button" id="submitExamBtn" class="btn active">提交交卷</button>' : '') +
            '<button type="button" id="resetQuizBtn" class="btn">重测本套</button>' +
          '</div>' +
        '</div>' +
      '</div>';

    var summaryHtml = "";
    if (showScore) {
      var scorePct = Math.round((correctCount / total) * 100);
      var pass = scorePct >= 80;
      summaryHtml =
        '<div class="quiz-summary' + (pass ? " pass" : "") + '">' +
          '<div>' +
            '<div style="font-size:1.15em;font-weight:800;">得分：' + scorePct + '%（对 ' + correctCount + ' / ' + total + ' 题）' + (pass ? ' · 已达标 ✓' : ' · 建议复习讲义后重测') + '</div>' +
            '<div style="font-size:13px;color:var(--text-dim);margin-top:3px;">错题数：' + wrongIndices.length + ' 题</div>' +
          '</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            (wrongIndices.length > 0 ? '<button type="button" id="toggleWrongBtn" class="btn' + (ui.onlyWrongFilter ? " active" : "") + '">' + (ui.onlyWrongFilter ? "显示全部题" : "只看错题 (" + wrongIndices.length + ")") + '</button>' : '') +
            (wrongIndices.length > 0 ? '<button type="button" id="retryWrongBtn" class="btn active">只重做错题</button>' : '') +
          '</div>' +
        '</div>';
    }

    var letters = ["A", "B", "C", "D", "E"];
    var cardsHtml = quiz.questions.map(function (item, idx) {
      var chosen = ui.quizAnswers[idx];
      var hasChosen = typeof chosen === "number";
      var revealed = (isPractice && hasChosen) || (!isPractice && ui.quizSubmitted);
      if (ui.onlyWrongFilter && (!revealed || chosen === item.answer)) return "";

      var optsHtml = item.options.map(function (opt, oidx) {
        var cls = "opt-btn";
        if (revealed) {
          if (oidx === item.answer) cls += " correct";
          else if (hasChosen && oidx === chosen) cls += " wrong";
        } else if (hasChosen && oidx === chosen) {
          cls += " selected";
        }
        return '<button type="button" class="' + cls + '" data-q="' + idx + '" data-opt="' + oidx + '">' +
          '<span class="opt-key">' + (letters[oidx] || oidx) + '.</span>' +
          '<span>' + escHtml(opt) + '</span>' +
        '</button>';
      }).join("");

      var explainHtml = "";
      if (revealed) {
        var isWrong = chosen !== item.answer;
        explainHtml = '<div class="q-explain' + (isWrong ? " is-wrong" : "") + '">' +
          '<strong>' + (isWrong ? "✗ 解析（正确答案 " + letters[item.answer] + "）：" : "✓ 解析：") + '</strong>' +
          escHtml(item.explain) +
        '</div>';
      }

      return '<div class="q-card">' +
        '<div class="q-title">Q' + (idx + 1) + '. ' + escHtml(item.q) + '</div>' +
        '<div class="q-opts">' + optsHtml + '</div>' +
        explainHtml +
      '</div>';
    }).join("");

    $content.innerHTML = headerHtml + summaryHtml + cardsHtml;

    document.getElementById("modePractice").addEventListener("click", function () {
      state.quizMode = "practice";
      saveState(state);
      ui.quizSubmitted = false;
      renderQuiz(quiz.id);
    });
    document.getElementById("modeExam").addEventListener("click", function () {
      state.quizMode = "exam";
      saveState(state);
      ui.quizAnswers = {};
      ui.quizSubmitted = false;
      ui.onlyWrongFilter = false;
      renderQuiz(quiz.id);
    });
    document.getElementById("resetQuizBtn").addEventListener("click", function () {
      ui.quizAnswers = {};
      ui.quizSubmitted = false;
      ui.onlyWrongFilter = false;
      renderQuiz(quiz.id);
      window.scrollTo(0, 0);
    });
    var subBtn = document.getElementById("submitExamBtn");
    if (subBtn) {
      subBtn.addEventListener("click", function () {
        ui.quizSubmitted = true;
        renderQuiz(quiz.id);
        window.scrollTo(0, 0);
      });
    }
    var twBtn = document.getElementById("toggleWrongBtn");
    if (twBtn) {
      twBtn.addEventListener("click", function () {
        ui.onlyWrongFilter = !ui.onlyWrongFilter;
        renderQuiz(quiz.id);
      });
    }
    var rwBtn = document.getElementById("retryWrongBtn");
    if (rwBtn) {
      rwBtn.addEventListener("click", function () {
        wrongIndices.forEach(function (wi) { delete ui.quizAnswers[wi]; });
        ui.quizSubmitted = false;
        ui.onlyWrongFilter = false;
        renderQuiz(quiz.id);
        window.scrollTo(0, 0);
      });
    }

    $content.querySelectorAll(".opt-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var qIdx = Number(btn.getAttribute("data-q"));
        var oIdx = Number(btn.getAttribute("data-opt"));
        if (state.quizMode === "practice" && typeof ui.quizAnswers[qIdx] === "number") return;
        if (state.quizMode === "exam" && ui.quizSubmitted) return;
        ui.quizAnswers[qIdx] = oIdx;
        var y = window.scrollY;
        renderQuiz(quiz.id);
        window.scrollTo(0, y);
      });
    });

    renderSidebar();
  }

  function navigateHash(hash) {
    var clean = (hash || "").replace(/^#/, "");
    if (!clean) {
      renderDoc(DOCS[0].id);
      return;
    }
    var parts = clean.split("/");
    if (parts[0] === "quiz" && parts[1] && QUIZ_MAP[parts[1]]) {
      renderQuiz(parts[1]);
      return;
    }
    if (parts[0] === "doc" && parts[1] && DOC_MAP[parts[1]]) {
      renderDoc(parts[1], parts.slice(2).join("/"));
      return;
    }
    renderDoc(DOCS[0].id);
  }

  // Global event delegation for navigation & controls
  document.addEventListener("click", function (ev) {
    var navEl = ev.target.closest("[data-nav]");
    if (navEl) {
      ev.preventDefault();
      var target = navEl.getAttribute("data-nav");
      window.location.hash = target;
      closeSidebar();
      closeToc();
      return;
    }
    var docLink = ev.target.closest("[data-doc-link]");
    if (docLink) {
      ev.preventDefault();
      window.location.hash = docLink.getAttribute("href");
      closeToc();
      return;
    }
    var quizLink = ev.target.closest("[data-quiz-link]");
    if (quizLink) {
      ev.preventDefault();
      window.location.hash = quizLink.getAttribute("href");
      closeToc();
      return;
    }
    var slugBtn = ev.target.closest("[data-slug]");
    if (slugBtn && $tocPanel.contains(slugBtn)) {
      var el = document.getElementById(slugBtn.getAttribute("data-slug"));
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
      closeToc();
      return;
    }
    if ($tocPanel.classList.contains("open") && !ev.target.closest("#tocPanel") && !ev.target.closest("#tocBtn")) {
      closeToc();
    }
  });

  document.getElementById("menuBtn").addEventListener("click", function () {
    $sidebar.classList.toggle("open");
    $backdrop.classList.toggle("open");
  });
  $backdrop.addEventListener("click", closeSidebar);
  $tocBtn.addEventListener("click", function (ev) {
    ev.stopPropagation();
    $tocPanel.classList.toggle("open");
  });
  $tabDocs.addEventListener("click", function () { ui.sbTab = "docs"; renderSidebar(); });
  $tabQuizzes.addEventListener("click", function () { ui.sbTab = "quizzes"; renderSidebar(); });
  $searchInput.addEventListener("input", function () {
    ui.query = $searchInput.value;
    renderSidebar();
  });

  document.getElementById("fontMinus").addEventListener("click", function () {
    state.fontSize = Math.max(14, state.fontSize - 1);
    saveState(state);
    applyPrefs();
  });
  document.getElementById("fontPlus").addEventListener("click", function () {
    state.fontSize = Math.min(22, state.fontSize + 1);
    saveState(state);
    applyPrefs();
  });
  document.querySelectorAll("[data-theme-btn]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.theme = btn.getAttribute("data-theme-btn");
      saveState(state);
      applyPrefs();
    });
  });
  $wrapBtn.addEventListener("click", function () {
    state.wrapCode = !state.wrapCode;
    saveState(state);
    applyPrefs();
  });

  window.addEventListener("hashchange", function () { navigateHash(window.location.hash); });

  applyPrefs();
  updateProgress();
  navigateHash(window.location.hash);
})();
</script>
</body>
</html>
"""


def main() -> None:
    payload = build_payload()
    payload_json = (
        json.dumps(payload, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
    OUT_HTML.write_text(html, encoding="utf-8", newline="\n")
    print(
        f"Built {OUT_HTML} ({OUT_HTML.stat().st_size} bytes): "
        f"{payload['stats']['docCount']} docs, "
        f"{payload['stats']['quizCount']} quizzes, "
        f"{payload['stats']['questionCount']} questions"
    )


if __name__ == "__main__":
    main()
