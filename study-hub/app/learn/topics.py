"""小主题层: 大主题(theme) 下的二级分组树 (theme -> sub-topics -> items)。

大主题 = themes.py 的 agent / algo / rn / interview; 小主题 = 主题内分组:
  - agent        -> modules.meta.json 阶段 (P1..S): 模块讲义 + 数字 id 自测紧跟讲义
  - algo         -> 讲义按章 + 刷题/判题工具
  - rn/interview -> 11-interview/tracks.json 每条 track = 一个小主题,
                    未认领材料进「补充资料」
  - topics.json  -> 可选手写声明 (agent-learning/topics.json): 在任意主题下
                    自建小主题, 或按 id 给已有小主题追加 docs/links/quizzes

quiz -> 小主题归属顺序:
  1. quiz json 的 "sub" / "topic" 字段 (自测自报小主题 id)
  2. tracks.json / topics.json 的 quizzes 列表 (显式认领)
  3. quiz.note -> 讲义 -> 讲义所在小主题 (自动推断)
  4. 兜底「未分组自测」
"""
import json
from pathlib import Path

from .corpus import (ROOT, TOPICS_FILE, _cache, all_md, interview_tracks,
                     meta, raw_href, rel_url, render_set)
from .data import modules_map, quizzes
from .render import page_title
from .themes import THEMES, doc_theme, quiz_theme

UNGROUPED_ID = "ungrouped"


# ---------- item / sub 构造 ----------

def _sub(sid, title, desc="", color="", meta_info=None):
    return {"id": sid, "title": title, "desc": desc, "color": color,
            "meta": meta_info or {}, "items": [], "_claims": set()}


def _doc_item(path, badge="", desc="", n=None):
    rel = (path or "").strip().lstrip("/")
    if not rel:
        return None
    if rel.endswith(".md") and rel in render_set():
        url, title = rel_url(rel), page_title(rel)
    elif (ROOT / rel).exists():
        url, title = raw_href(rel), Path(rel).stem
    else:
        return None
    it = {"type": "doc", "rel": rel, "title": title, "url": url}
    if badge:
        it["badge"] = badge
    if desc:
        it["desc"] = desc
    if n is not None:
        it["n"] = n
    return it


def _quiz_item(q):
    return {"type": "quiz", "id": q["id"],
            "title": q.get("module") or q["id"],
            "count": len(q.get("questions") or []),
            "url": f"/quiz/{q['id']}.html",
            "note": q.get("note", "")}


def _link_item(label, url):
    return {"type": "link", "label": label, "url": url}


def _sub_idx(subs, sid):
    for i, s in enumerate(subs):
        if s["id"] == sid or s["title"] == sid:
            return i
    return None


def _doc_sub_map(subs):
    out = {}
    for s in subs:
        for it in s["items"]:
            if it["type"] == "doc" and it["rel"] not in out:
                out[it["rel"]] = s["id"]
    return out


def _note_rel(note):
    n = (note or "").lstrip("/")
    if n.startswith("docs/") and n.endswith(".html"):
        return n[len("docs/"):-len(".html")] + ".md"
    if n.endswith(".md"):
        return n
    return None


# ---------- 各大主题的小主题 ----------

def _agent_subs():
    """阶段 = 小主题; 数字 id 自测紧跟对应模块讲义之后。"""
    quiz_by_id = {q.get("id"): q for q in quizzes()
                  if quiz_theme(q) == "agent"}
    mods = modules_map()
    subs = []
    for p in meta().get("phases", []):
        sub = _sub(p["id"], p["name"], desc=p.get("tag", ""),
                   color=p.get("color"))
        for n in p.get("modules", []):
            rel = (mods.get(n) or {}).get("note_rel")
            item = _doc_item(rel, badge=f"M{n:02d}", n=n) if rel else None
            if item:
                sub["items"].append(item)
            q = quiz_by_id.get(f"{n:02d}")
            if q:
                sub["items"].append(_quiz_item(q))
        subs.append(sub)
    return subs


def _algo_subs():
    ch = _sub("chapters", "讲义 · 按章", desc="代码随想录顺序 11 章")
    for rel in sorted(r for r in all_md()
                      if r.startswith("08-algorithm/") and r.endswith(".md")
                      and r != "08-algorithm/README.md"
                      and "/problems/" not in r):
        it = _doc_item(rel, badge=rel.rsplit("/", 1)[-1].split("-")[0])
        if it:
            ch["items"].append(it)
    tools = _sub("tools", "刷题与判题")
    it = _doc_item("08-algorithm/README.md", badge="单")
    if it:
        tools["items"].append(it)
    tools["items"].append(_link_item("判题台 · Algo IDE", "/algo/"))
    tools["items"].append(_link_item(
        "随想录题解库", "/03-materials/repos/leetcode-master/problems/"))
    return [ch, tools]


def _track_subs(tid):
    subs = []
    tracks = interview_tracks()
    if isinstance(tracks, dict):
        for slug, tr in tracks.items():
            if not isinstance(tr, dict) or tr.get("theme") != tid:
                continue
            sub = _sub(slug, tr.get("title") or slug,
                       desc=tr.get("summary", ""),
                       meta_info={k: tr[k] for k in
                                  ("status", "outDir", "rhythm") if tr.get(k)})
            for doc in tr.get("docs", []):
                if not isinstance(doc, dict):
                    continue
                it = _doc_item(doc.get("path", ""),
                               badge=doc.get("badge", ""),
                               desc=doc.get("desc", ""))
                if it:
                    sub["items"].append(it)
            for qid in tr.get("quizzes", []) or []:
                sub["_claims"].add(qid)
            subs.append(sub)
    return subs


def _extras_sub(tid, subs):
    """rn/interview: 未被 track 认领且属于本主题的 11-interview 材料。
    README 是备战中心总入口, 两个主题都保留。"""
    claimed = _doc_sub_map(subs)
    extras = _sub("extras", "补充资料", desc="未归入任何 track 的面试材料")
    for rel in sorted(r for r in all_md()
                      if r.startswith("11-interview/") and r.endswith(".md")):
        if rel in claimed:
            continue
        if doc_theme(rel) == tid or rel == "11-interview/README.md":
            it = _doc_item(rel)
            if it:
                extras["items"].append(it)
    return extras if extras["items"] else None


# ---------- topics.json 手写声明 ----------

def declared_topics():
    """agent-learning/topics.json: {theme: [小主题声明]}; 按指纹热更新。"""
    all_md()  # 触发指纹检查
    if _cache["topics"] is None:
        raw = {}
        if TOPICS_FILE.is_file():
            try:
                raw = json.loads(TOPICS_FILE.read_text(encoding="utf8"))
            except Exception:
                raw = {}
        _cache["topics"] = raw if isinstance(raw, dict) else {}
    return _cache["topics"]


def _merge_declared(tid, subs):
    decls = declared_topics().get(tid) or []
    if not isinstance(decls, list):
        return
    for i, d in enumerate(decls):
        if not isinstance(d, dict):
            continue
        sid = str(d.get("id") or f"extra-{i}")
        idx = _sub_idx(subs, sid)
        if idx is None:
            sub = _sub(sid, d.get("title") or sid, desc=d.get("desc", ""))
            subs.append(sub)
        else:
            sub = subs[idx]
            if d.get("title"):
                sub["title"] = d["title"]
        if d.get("desc"):
            sub["desc"] = d["desc"]
        have = {it["rel"] for it in sub["items"] if it["type"] == "doc"}
        for doc in d.get("docs", []) or []:
            if isinstance(doc, str):
                doc = {"path": doc}
            if not isinstance(doc, dict):
                continue
            it = _doc_item(doc.get("path", ""), badge=doc.get("badge", ""),
                           desc=doc.get("desc", ""))
            if it and it["rel"] not in have:
                sub["items"].append(it)
                have.add(it["rel"])
        for l in d.get("links", []) or []:
            if isinstance(l, dict) and l.get("url"):
                sub["items"].append(_link_item(l.get("label") or l["url"],
                                               l["url"]))
        for qid in d.get("quizzes", []) or []:
            sub["_claims"].add(qid)


# ---------- quiz 归属 ----------

def _assign_quizzes(tid, subs):
    placed = {it["id"] for s in subs for it in s["items"] if it["type"] == "quiz"}
    claimed = {}
    for i, s in enumerate(subs):
        for qid in s["_claims"]:
            claimed.setdefault(qid, i)
    doc2sub = _doc_sub_map(subs)
    for q in quizzes():
        if quiz_theme(q) != tid:
            continue
        qid = q.get("id")
        if not qid or qid in placed:
            continue
        idx = None
        want = q.get("sub") or q.get("topic")
        if want:
            idx = _sub_idx(subs, str(want))
            if idx is None:
                subs.append(_sub(str(want), str(want)))
                idx = len(subs) - 1
        elif qid in claimed:
            idx = claimed[qid]
        else:
            rel = _note_rel(q.get("note"))
            if rel in doc2sub:
                idx = _sub_idx(subs, doc2sub[rel])
        if idx is None:
            idx = _sub_idx(subs, UNGROUPED_ID)
            if idx is None:
                subs.append(_sub(UNGROUPED_ID, "未分组自测"))
                idx = len(subs) - 1
        subs[idx]["items"].append(_quiz_item(q))
        placed.add(qid)


# ---------- 对外 ----------

def _build(tid):
    if tid == "agent":
        subs = _agent_subs()
    elif tid == "algo":
        subs = _algo_subs()
    else:
        subs = _track_subs(tid)
        ex = _extras_sub(tid, subs)
        if ex:
            subs.append(ex)
    _merge_declared(tid, subs)
    _assign_quizzes(tid, subs)
    return [s for s in subs if s["items"]]


def _public(s):
    return {"id": s["id"], "title": s["title"], "desc": s["desc"],
            "color": s["color"], "meta": s["meta"], "items": s["items"]}


def topic_trees():
    """全部大主题的小主题树: {tid: [sub]}; 随语料指纹热更新。"""
    all_md()  # 触发指纹检查
    if _cache["topic_tree"] is None:
        _cache["topic_tree"] = {tid: [_public(s) for s in _build(tid)]
                                for tid in THEMES}
    return _cache["topic_tree"]


def topic_tree(tid):
    return topic_trees().get(tid, [])


def doc_subtopic(rel):
    """doc rel -> 所属小主题 {theme,id,title}; 没有则 None。"""
    for tid, subs in topic_trees().items():
        for s in subs:
            if any(it["type"] == "doc" and it["rel"] == rel
                   for it in s["items"]):
                return {"theme": tid, "id": s["id"], "title": s["title"]}
    return None


def doc_quizzes(rel):
    """挂在某讲义上的自测 (quiz.note -> rel)。"""
    return [q for q in quizzes() if _note_rel(q.get("note")) == rel]


def quiz_groups(tid):
    """自测索引分组: 有小主题的按小主题, QuizSummary 兼容字段。"""
    out = []
    for s in topic_tree(tid):
        qs = [it for it in s["items"] if it["type"] == "quiz"]
        if qs:
            out.append({"id": s["id"], "title": s["title"], "desc": s["desc"],
                        "quizzes": [{"id": q["id"], "module": q["title"],
                                     "note": q["note"], "count": q["count"]}
                                    for q in qs]})
    return out
