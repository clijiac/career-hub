"""学习站 JSON API: SSR 页面数据的结构化版本。

 blueprint 挂在 web.py; 所有语料/渲染/链接逻辑仍走 learn 包既有分层,
 不复制 markdown 渲染管线。返回的 URL 与 SSR 页面完全一致, doc 的 page_key
 也保持 legacy data-page 形式以兼容浏览器 localStorage 进度。
"""
import posixpath
import re
from pathlib import Path

from flask import Blueprint, jsonify, request

from . import chrome, corpus, data, links, pages, render, search, themes, topics

bp = Blueprint("learn_api", __name__)


# ---------- 通用结构化数据 ----------

def _phase_copy(p):
    out = {k: p.get(k) for k in ("id", "name", "tag", "color", "countable")}
    out["modules"] = list(p.get("modules", []))
    return out


def _note_url(rel):
    return corpus.rel_url(rel) if rel and rel in corpus.render_set() else None


def _note_entry(n, phase):
    mods = data.modules_map()
    nf = data.note_file_map()
    m = mods.get(n, {})
    rel = m.get("note_rel") or nf.get(n)
    title = m.get("title") or (render.page_title(rel) if rel else "")
    return {"n": n, "title": title, "rel": rel, "url": _note_url(rel),
            "phase": phase.get("id"), "phase_color": phase.get("color")}


def _notes_tree():
    out = []
    for p in corpus.meta().get("phases", []):
        phase = _phase_copy(p)
        phase["modules"] = [_note_entry(n, p) for n in p.get("modules", [])]
        out.append(phase)
    return out


def _note_urls():
    return {str(n): corpus.rel_url(rel)
            for n, rel in data.note_file_map().items()
            if rel in corpus.render_set()}


def _totals():
    core_mods = data.countable_modules()
    note_ids, practice_slugs = set(), set()
    for rel in corpus.all_md():
        nm = re.match(r"^02-notes/(\d+)-[^/]+\.md$", rel)
        if nm:
            note_ids.add(int(nm.group(1)))
        pm = re.match(r"^04-practice/([^/]+)/README\.md$", rel)
        if pm:
            practice_slugs.add(pm.group(1))
    agent_quiz_ids = [q["id"] for q in data.quizzes()
                      if themes.quiz_theme(q) == "agent"]
    algo_total = sum(1 for line in data.read_lines("08-algorithm/README.md")
                     if re.match(r"^\s*- \[[ xX]\]", line))
    return {"core": len(core_mods), "notes": len(note_ids),
            "practice": len(practice_slugs), "algo_total": algo_total,
            "agent_quiz_ids": agent_quiz_ids, "core_mods": core_mods}


def _top_dirs():
    out = []
    for e in sorted(corpus.ROOT.iterdir(), key=pages._natkey_path):
        if (not e.is_dir() or e.name.startswith(".")
                or e.name in corpus.SKIP_SEG):
            continue
        rel = e.name
        out.append({"name": e.name, "path": rel,
                    "url": corpus.dir_page_url(rel) or corpus.raw_href(rel),
                    "title": e.name, "is_dir": True})
    return out


# ---------- tracks / quiz ----------

def _quiz_summary(q):
    return {"id": q.get("id", ""), "module": q.get("module", ""),
            "note": q.get("note", ""),
            "count": len(q.get("questions") or [])}


def _track_doc_payload(doc):
    path = doc.get("path", "") if isinstance(doc, dict) else ""
    title = (render.page_title(path) if path in corpus.render_set()
             else (Path(path).stem if path else ""))
    return {"title": title, "url": pages._track_doc_href(path),
            "rel": path, "badge": doc.get("badge", "") if isinstance(doc, dict) else "",
            "desc": doc.get("desc", "") if isinstance(doc, dict) else ""}


def _track_payload(slug, tr):
    qbyid = {q["id"]: q for q in data.quizzes()}
    return {"slug": slug, "title": tr.get("title") or slug,
            "summary": tr.get("summary", ""),
            "status": tr.get("status", ""),
            "outDir": tr.get("outDir", ""),
            "rhythm": tr.get("rhythm", ""),
            "docs": [_track_doc_payload(doc) for doc in tr.get("docs", [])
                     if isinstance(doc, dict)],
            "quizzes": [_quiz_summary(qbyid[qid])
                        for qid in tr.get("quizzes", []) if qid in qbyid]}


def _quiz_note_rel(note):
    n = (note or "").lstrip("/")
    if n.startswith("docs/") and n.endswith(".html"):
        return n[len("docs/"):-len(".html")] + ".md"
    if n.endswith(".md"):
        return n
    return None


# ---------- bootstrap / home ----------

@bp.get("/api/learn/bootstrap")
def learn_bootstrap():
    return {"themes": themes.THEMES,
            "current_theme": themes.current_theme(),
            "meta": corpus.meta(),
            "tracks": corpus.interview_tracks(),
            "totals": _totals(),
            "notes_tree": _notes_tree(),
            "topic_tree": topics.topic_trees(),
            "dirs": _top_dirs()}


def _flow_steps():
    fl = data.read_lines("LEARNING-FLOW.md")
    flow_t = next((t for t in data.parse_tables(fl)
                   if t[0] and "步骤" in t[0] and "产出" in t[0]), [])
    out = []
    for r in flow_t[1:]:
        if len(r) < 4:
            continue
        n, step, what, produced = (data.cell_text(r[i]) for i in range(4))
        files = []
        for l in data.cell_links(r[4] if len(r) > 4 else ""):
            files.append({"label": l["label"],
                          "url": links.md_to_href(l["url"], "")})
        out.append({"n": int(n) if n.isdigit() else n,
                    "step": step, "what": what, "out": produced,
                    "files": files})
    return out


def _home_phases():
    mods = data.modules_map()
    out = []
    for p in corpus.meta().get("phases", []):
        phase = _phase_copy(p)
        entries = []
        for n in p.get("modules", []):
            m = mods.get(n)
            if not m:
                continue
            base = _note_entry(n, p)
            base.update({"core": bool(m.get("core")),
                         "optional": bool(m.get("optional")),
                         "freq": m.get("freq", "")})
            entries.append(base)
        phase["modules"] = entries
        out.append(phase)
    return out


def _freq_modules():
    freq_t = next((t for t in data.parse_tables(
        data.read_lines("00-original-post/07-job-hunting.md"))
        if t[0] and "频率" in t[0][0]), [])
    out = []
    for r in freq_t[1:]:
        if len(r) < 3:
            continue
        row_links = []
        module_nums = []
        for l in data.cell_links(r[2]):
            url = links.md_to_href(l["url"], "00-original-post")
            row_links.append({"label": l["label"], "url": url})
            mnum = re.search(r"02-notes/(\d+)-", l["url"])
            if mnum and int(mnum.group(1)) not in module_nums:
                module_nums.append(int(mnum.group(1)))
        out.append({"freq": data.cell_text(r[0]),
                    "question": data.cell_text(r[1]),
                    "modules": module_nums, "links": row_links})
    return out


def _agent_home_payload():
    totals = _totals()
    return {"theme": "agent", "totals": totals,
            "core_mods": totals["core_mods"],
            "agent_quiz_ids": totals["agent_quiz_ids"],
            "flow_steps": _flow_steps(),
            "phases": _home_phases(),
            "freq_modules": _freq_modules(),
            "note_urls": _note_urls()}


def _algo_home_payload():
    base = "08-algorithm/"
    chapters = []
    for rel in sorted(r for r in corpus.render_set()
                      if r.startswith(base) and r.endswith(".md")
                      and r != base + "README.md" and "/problems/" not in r):
        chapters.append({"title": render.page_title(rel), "rel": rel,
                         "url": corpus.rel_url(rel)})
    problem_count = sum(1 for line in data.read_lines("08-algorithm/README.md")
                        if re.match(r"^\s*- \[[ xX]\]", line))
    return {"theme": "algo", "chapters": chapters,
            "readme_url": corpus.rel_url(base + "README.md"),
            "problem_count": problem_count}


def _tracks_home_payload(tid):
    return {"theme": tid,
            "tracks": [_track_payload(slug, tr)
                       for slug, tr in pages._tracks_for_theme(tid)]}


@bp.get("/api/learn/home")
def learn_home_api():
    raw = request.args.get("theme") or themes.current_theme()
    tid = themes.valid(raw)
    if not tid:
        return {"error": "unknown theme"}, 400
    if tid == "algo":
        return _algo_home_payload()
    if tid in ("rn", "interview"):
        return _tracks_home_payload(tid)
    return _agent_home_payload()


# ---------- 文档路径 ----------

def _safe_target(raw):
    root = corpus.ROOT.resolve()
    p = (raw or "").replace("\\", "/").strip().lstrip("/")
    if p == "docs":
        p = ""
    elif p.startswith("docs/"):
        p = p[len("docs/"):]
    if p == "index.html" or p.endswith("/index.html"):
        p = p[:-len("index.html")].rstrip("/")
    elif p.endswith(".html"):
        p = p[:-len(".html")] + ".md"
    p = p.strip("/")
    target = (root / p).resolve() if p else root
    if not target.is_relative_to(root):
        return None, None, True
    rel = "" if target == root else target.relative_to(root).as_posix()
    return rel, target, False


def _resolve_doc_target(raw):
    rel, target, forbidden = _safe_target(raw)
    if forbidden:
        return rel, target, "forbidden"
    if not target.exists():
        return rel, target, "missing"
    if target.is_dir():
        base = (rel + "/") if rel else ""
        for idx in ("README.md", "index.md"):
            cand = base + idx
            if cand in corpus.render_set():
                return cand, corpus.ROOT / cand, "doc"
        return rel, target, "dir"
    if target.is_file() and rel.endswith(".md") and rel in corpus.render_set():
        return rel, target, "doc"
    return rel, target, "missing"


def _natkey_rel(rel):
    name = rel.rsplit("/", 1)[-1]
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def _siblings_for(rel, is_dir=False):
    if rel == "02-notes" or rel.startswith("02-notes/"):
        tree = _notes_tree()
        for phase in tree:
            for mod in phase["modules"]:
                mod["current"] = mod.get("rel") == rel
        return tree
    d = rel if is_dir else (rel.rsplit("/", 1)[0] if "/" in rel else "")
    sibs = sorted((r for r in corpus.all_md()
                   if (r.rsplit("/", 1)[0] if "/" in r else "") == d),
                  key=_natkey_rel)
    return [{"rel": r, "title": render.page_title(r), "url": corpus.rel_url(r),
             "current": r == rel} for r in sibs]


def _crumbs_for(rel, is_dir=False):
    crumbs = [{"label": "agent-learning", "url": "/"}]
    segs = [s for s in rel.split("/") if s]
    if is_dir:
        for i, s in enumerate(segs):
            acc = "/".join(segs[:i + 1])
            last = i == len(segs) - 1
            crumbs.append({"label": s,
                           "url": None if last else (corpus.dir_page_url(acc) or
                                                     f"/docs/{acc}/index.html")})
        return crumbs
    acc = ""
    for s in segs[:-1]:
        acc = acc + "/" + s if acc else s
        crumbs.append({"label": s,
                       "url": corpus.dir_page_url(acc) or f"/docs/{acc}/index.html"})
    crumbs.append({"label": Path(rel).stem if rel else "agent-learning", "url": None})
    return crumbs


def _prev_next(rel):
    d = rel.rsplit("/", 1)[0] if "/" in rel else ""
    sibs = sorted((r for r in corpus.all_md()
                   if (r.rsplit("/", 1)[0] if "/" in r else "") == d),
                  key=_natkey_rel)
    if rel not in sibs:
        return None, None
    i = sibs.index(rel)

    def item(r):
        return {"rel": r, "title": render.page_title(r), "url": corpus.rel_url(r)}

    return (item(sibs[i - 1]) if i > 0 else None,
            item(sibs[i + 1]) if i < len(sibs) - 1 else None)


def _toggles_payload(rel):
    nm = chrome.NOTE_RE.match(rel)
    if nm:
        n = int(nm.group(1))
        return {"type": "note", "mod": n,
                "countable": n in data.countable_modules()}
    pm = chrome.PRACTICE_RE.match(rel)
    if pm:
        slug = pm.group(1)
        return {"type": "practice", "slug": slug,
                "links": {sub: corpus.raw_href(f"04-practice/{slug}/{sub}/")
                          for sub in ("starter", "solution", "tests")}}
    return None


def _doc_payload(rel):
    page = render.render_page(rel)
    ctx = links.new_ctx()
    ctx["slugs"][rel] = page["slugs"]
    body = links.wrap_tables(
        links.inject_checkboxes(links.rewrite_body(page, ctx)))
    prev, nxt = _prev_next(rel)
    return {"rel": rel, "title": page["title"], "fm": page["fm"],
            "html": body, "headings": page["headings"],
            "siblings": _siblings_for(rel),
            "crumbs": _crumbs_for(rel),
            "prev": prev, "next": nxt,
            "raw_url": corpus.raw_href(rel),
            "toggles": _toggles_payload(rel),
            "quizzes": [_quiz_summary(q) for q in topics.doc_quizzes(rel)],
            "sub_topic": topics.doc_subtopic(rel),
            "page_key": "docs/" + rel,
            "section": chrome.section_of(rel)}


def _dir_items(d):
    base = corpus.ROOT / d if d else corpus.ROOT
    items = []
    for e in sorted(base.iterdir(), key=pages._natkey_path):
        if e.name.startswith(".") or e.name in corpus.SKIP_SEG:
            continue
        rel = f"{d}/{e.name}" if d else e.name
        if any(s in corpus.SKIP_SEG for s in rel.split("/")[:-1]):
            continue
        is_dir = e.is_dir()
        if is_dir:
            url = corpus.dir_page_url(rel) or corpus.raw_href(rel)
            title = e.name
        elif e.name.endswith(".md") and rel in corpus.render_set():
            url = corpus.rel_url(rel)
            title = render.page_title(rel)
        elif e.is_file():
            url = corpus.raw_href(rel)
            title = e.name
        else:
            continue
        items.append({"name": e.name, "path": rel, "url": url,
                      "title": title, "is_dir": is_dir})
    return items


def _dir_doc_payload(rel):
    items = _dir_items(rel)
    rows = ""
    for item in items:
        label = item["name"] + ("/" if item["is_dir"] else "")
        detail = (f' <span class="dim">- {chrome.esc(item["title"])}</span>'
                  if item["title"] != item["name"] else "")
        rows += (f'<li><a href="{chrome.esc(item["url"])}">'
                 f'{chrome.esc(label)}</a>{detail}</li>')
    title = (rel or "agent-learning") + "/"
    html = f'<h1 class="doc-title mono">{chrome.esc(title)}</h1><ul class="dir-index">{rows}</ul>'
    return {"rel": rel, "title": title, "fm": None, "html": html,
            "headings": [], "siblings": _siblings_for(rel, is_dir=True),
            "crumbs": _crumbs_for(rel, is_dir=True),
            "prev": None, "next": None,
            "raw_url": corpus.raw_href(rel) if rel else "/src/",
            "toggles": None,
            "page_key": "docs/" + ((rel + "/") if rel else ""),
            "section": chrome.section_of((rel or "x") + "/x.md")}


@bp.get("/api/learn/doc")
def learn_doc_api():
    rel, _target, kind = _resolve_doc_target(request.args.get("path", ""))
    if kind == "forbidden":
        return {"error": "forbidden"}, 403
    if kind == "missing":
        return {"error": "not found"}, 404
    if kind == "dir":
        return _dir_doc_payload(rel)
    return _doc_payload(rel)


@bp.get("/api/learn/dir")
def learn_dir_api():
    rel, target, forbidden = _safe_target(request.args.get("path", ""))
    if forbidden:
        return {"error": "forbidden"}, 403
    if not target.exists() or not target.is_dir():
        return {"error": "not found"}, 404
    return {"dir": rel, "items": _dir_items(rel)}


# ---------- 路线 ----------

def _route_module_payload(n, m):
    rel = m.get("note_rel")
    materials = []
    for l in data.cell_links(m.get("materials_md", "")):
        materials.append({"label": l["label"],
                          "url": links.md_to_href(l["url"], "00-original-post")})
    qid = f"{n:02d}"
    qz = next((q for q in data.quizzes() if q.get("id") == qid), None)
    return {"n": n, "title": m.get("title", ""),
            "focus": m.get("focus", ""),
            "practice": m.get("practice", ""),
            "standard": m.get("standard", ""),
            "phase": m.get("phase"), "phase_color": m.get("phase_color"),
            "phase_name": m.get("phase_name"),
            "core": bool(m.get("core")),
            "optional": bool(m.get("optional")),
            "freq": m.get("freq", ""),
            "note_rel": rel, "url": _note_url(rel),
            "practices": list(m.get("practices", [])),
            "materials": materials,
            "quiz": _quiz_summary(qz) if qz else None}


@bp.get("/api/learn/route")
def learn_route_api():
    mods = data.modules_map()
    modules = {str(n): _route_module_payload(n, mods[n]) for n in sorted(mods)}
    quizzes_by_mod = {}
    for q in data.quizzes():
        qid = q.get("id", "")
        if qid.isdigit():
            quizzes_by_mod[str(int(qid))] = _quiz_summary(q)
    return {"phases": [_phase_copy(p) for p in corpus.meta().get("phases", [])],
            "modules": modules,
            "quizzes_by_mod": quizzes_by_mod,
            "note_urls": _note_urls()}


# ---------- 资料库 ----------

def _split_library_row(line):
    return [c.strip() for c in re.split(
        r"(?<!\\)\|",
        re.sub(r"^\s*\|", "", re.sub(r"\|\s*$", "", line)))]


def _online_links(cell):
    out = []
    for l in data.cell_links(cell):
        url = links.md_to_href(l["url"], "")
        if url is None and re.match(r"^https?:", l["url"], re.I):
            url = l["url"]
        out.append({"label": l["label"], "url": url})
    return out


def _local_refs(cell):
    root = corpus.ROOT.resolve()
    codes = data.cell_codes(cell)
    anchor = codes[0].rstrip("/") if codes and "/" in codes[0] else None
    refs = []
    for raw in codes:
        base = posixpath.normpath(raw.rstrip("/"))
        candidates = [base]
        if anchor and base != anchor:
            if base.startswith("-"):
                candidates.append(posixpath.normpath(anchor + base))
                head = posixpath.basename(anchor)
                for strip in range(1, min(4, len(head.split("-")))):
                    prefix = "-".join(head.split("-")[:-strip])
                    candidates.append(posixpath.normpath(
                        posixpath.join(posixpath.dirname(anchor), prefix + base)))
            candidates.extend([
                posixpath.normpath(posixpath.join(anchor, base)),
                posixpath.normpath(posixpath.join(posixpath.dirname(anchor), base)),
            ])
            if not base.startswith("03-materials/"):
                candidates.append(posixpath.normpath(posixpath.join("03-materials", base)))
        if "/" not in base:
            candidates.extend([
                posixpath.join("03-materials/repos", base),
                posixpath.join("03-materials/articles", base),
            ])
        candidates = list(dict.fromkeys(candidates))
        target = rel = exists = None
        for cand in candidates:
            t = (root / cand).resolve()
            if t.is_relative_to(root) and t.exists():
                target, rel, exists = t, t.relative_to(root).as_posix(), True
                break
        if target is None:
            target = (root / base).resolve()
            rel = (target.relative_to(root).as_posix()
                   if target.is_relative_to(root) and target != root else base)
            exists = False
        is_dir = (exists and target.is_dir()) or raw.endswith("/")
        url = None
        if rel.endswith(".md") and rel in corpus.render_set():
            url = corpus.rel_url(rel)
        elif is_dir:
            url = corpus.dir_page_url(rel)
            if not url and exists:
                url = corpus.raw_href(rel)
        elif exists:
            url = corpus.raw_href(rel)
        refs.append({"path": raw, "rel": rel, "url": url,
                     "exists": exists, "is_dir": is_dir})
    return refs


def _library_entry(cat_title, section_title, cells):
    return {"cat": f"{cat_title} / {section_title}" if section_title else cat_title,
            "category": cat_title, "section": section_title,
            "name": data.cell_text(cells[0]), "type": cells[1],
            "online": _online_links(cells[2]),
            "local": _local_refs(cells[3]),
            "local_text": data.cell_text(cells[3]),
            "usage": data.cell_text(cells[4]) if len(cells) > 4 else ""}


def _library_data():
    categories = []
    entries = []
    cat = None
    table = None
    for line in data.read_lines("01-resource-index.md"):
        h2 = re.match(r"^##\s+(.+)", line)
        if h2:
            cat = {"title": h2.group(1).strip(), "tables": []}
            categories.append(cat)
            table = None
            continue
        if cat is None:
            continue
        h3 = re.match(r"^###\s+(.+)", line)
        if h3:
            table = {"title": h3.group(1).strip(), "rows": []}
            cat["tables"].append(table)
            continue
        if not re.match(r"^\s*\|.*\|\s*$", line):
            continue
        if re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            continue
        cells = _split_library_row(line)
        if not cells or not cells[0]:
            continue
        if cells[0] == "资源":
            title = table["title"] if table else ""
            if table is None or table["rows"]:
                table = {"title": title, "rows": []}
                cat["tables"].append(table)
            continue
        if len(cells) < 4:
            continue
        if table is None:
            table = {"title": "", "rows": []}
            cat["tables"].append(table)
        entry = _library_entry(cat["title"], table["title"], cells)
        table["rows"].append(entry)
        entries.append(entry)

    papers_rel = "03-materials/papers/README.md"
    papers_file = corpus.ROOT / papers_rel
    if papers_file.is_file():
        papers_dir = corpus.ROOT / "03-materials" / "papers"
        paper_files = {f.name for f in papers_dir.glob("*.pdf")} if papers_dir.is_dir() else set()
        paper_rows = []
        for t in data.parse_tables(data.read_lines(papers_rel)):
            if not t[0] or t[0][0] != "arXiv":
                continue
            for r in t[1:]:
                pid = data.cell_text(r[0])
                pdf = next((f for f in paper_files if f.startswith(pid)), None)
                local_raw = f"03-materials/papers/{pdf}" if pdf else "03-materials/papers/"
                entry = {"cat": "论文 (papers/)", "category": "论文 (papers/)",
                         "section": "", "name": data.cell_text(r[1]), "type": "📑",
                         "online": [{"label": f"arXiv {pid}",
                                     "url": f"https://arxiv.org/abs/{pid}"}],
                         "local": _local_refs(f"`{local_raw}`"),
                         "local_text": local_raw,
                         "usage": data.cell_text(r[2]) if len(r) > 2 else "",
                         "note": data.cell_text(r[2]) if len(r) > 2 else "",
                         "module": data.cell_text(r[3]) if len(r) > 3 else ""}
                paper_rows.append(entry)
                entries.append(entry)
        if paper_rows:
            categories.append({"title": "论文 (papers/)",
                               "tables": [{"title": "", "rows": paper_rows}]})

    for c in categories:
        c["tables"] = [t for t in c["tables"] if t["rows"]]
    categories = [c for c in categories if c["tables"]]
    return {"categories": categories, "entries": entries, "count": len(entries)}


@bp.get("/api/learn/library")
def learn_library_api():
    return _library_data()


# ---------- 自测 / 搜索 / 主题 ----------

@bp.get("/api/learn/quizzes")
def learn_quizzes_api():
    raw = request.args.get("theme") or themes.current_theme()
    tid = themes.valid(raw)
    if not tid:
        return {"error": "unknown theme"}, 400
    mine = [q for q in data.quizzes() if themes.quiz_theme(q) == tid]
    qbyid = {q["id"]: q for q in mine}
    used = set()
    tracks = []
    for slug, tr in pages._tracks_for_theme(tid):
        qlist = [qbyid[qid] for qid in tr.get("quizzes", []) if qid in qbyid]
        if not qlist:
            continue
        used.update(q["id"] for q in qlist)
        tracks.append({"slug": slug, "title": tr.get("title") or slug,
                       "summary": tr.get("summary", ""),
                       "status": tr.get("status", ""),
                       "outDir": tr.get("outDir", ""),
                       "quizzes": [_quiz_summary(q) for q in qlist]})
    ungrouped = [_quiz_summary(q) for q in mine if q["id"] not in used]
    return {"theme": tid, "tracks": tracks,
            "quizzes": [_quiz_summary(q) for q in mine],
            "ungrouped": ungrouped,
            "groups": topics.quiz_groups(tid)}


@bp.get("/api/learn/quiz/<qid>")
def learn_quiz_api(qid):
    qz = next((q for q in data.quizzes() if q.get("id") == qid), None)
    if not qz:
        return {"error": "not found"}, 404
    out = dict(qz)
    note_rel = _quiz_note_rel(qz.get("note"))
    if note_rel and note_rel in corpus.render_set():
        out["note_rel"] = note_rel
        out["note_title"] = render.page_title(note_rel)
    else:
        out["note_rel"] = None
        out["note_title"] = None
    return out


@bp.get("/api/learn/search-index")
def learn_search_index_api():
    return search.search_entries()


@bp.post("/api/learn/theme")
def learn_theme_api():
    body = request.get_json(force=True, silent=True) or {}
    tid = themes.valid(body.get("theme"))
    if not tid:
        return {"ok": False, "error": "unknown theme"}, 400
    resp = jsonify({"ok": True, "theme": tid})
    resp.set_cookie(themes.COOKIE, tid, max_age=3600 * 24 * 365,
                    path="/", samesite="Lax")
    return resp
