"""out/<slug>/ 目录桥: 投递产物 (jd/jd-zh/email/resume.pdf) 的只读索引与安全回读。

目录约定 (resume 仓根, 即 study-hub 的父目录):
  out/<slug>/jd.md        JD 原文
  out/<slug>/jd-zh.md     JD 中文翻译 (可选)
  out/<slug>/email*.md    投递邮件草稿
  out/<slug>/*.pdf        简历产物
"""
import json
import re
from datetime import datetime
from pathlib import Path

from ..config import AGENT_ROOT, ROOT

OUT_ROOT = ROOT.parent / "out"
LEARN_BASE_DOCS = "/docs/"
LEARN_BASE_QUIZ = "/quiz/"


def _norm(s):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", (s or "").lower())


def _norm_slug(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def list_out_dirs(out_root=None):
    """扫描 out/ → [{slug, file_count, has_jd_zh, has_email, has_resume_pdf}]。"""
    root = Path(out_root) if out_root else OUT_ROOT
    out = []
    if not root.is_dir():
        return out
    for d in sorted(root.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        try:
            files = [f for f in d.iterdir() if f.is_file()]
        except OSError:
            continue
        names = [f.name.lower() for f in files]
        out.append({
            "slug": d.name,
            "file_count": len(files),
            "has_jd_zh": any(n.startswith("jd") and "zh" in n for n in names),
            "has_email": any(n.startswith("email") for n in names),
            "has_resume_pdf": any(n.endswith(".pdf") for n in names),
        })
    return out


def guess_out_dir(company: str, title: str, out_root=None) -> str:
    """公司/职位名 → out slug 猜测 (归一化匹配: Acme Corp→acme,
    /umbra→umbra, Bridge Co→bridgeco, Zy-X→zyx)。"""
    root = Path(out_root) if out_root else OUT_ROOT
    if not root.is_dir():
        return ""
    cn = _norm_slug(company)
    cwords = re.findall(r"[a-z0-9]+", (company or "").lower())
    tn = _norm_slug(title)
    best, best_score = "", 0
    for d in sorted(root.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        sn = _norm_slug(d.name)
        if not sn:
            continue
        score = 0
        if cn:
            if sn == cn:
                score = 100
            elif sn in cwords:
                score = 95
            elif cn.startswith(sn) and len(sn) >= 5:
                score = 80 + len(sn)
            elif sn.startswith(cn) and len(cn) >= 4:
                score = 60 + len(cn)
            elif sn in cn and len(sn) >= 5:
                score = 50 + len(sn)
        if tn:
            if tn == sn:
                score = max(score, 90)
            elif sn in tn and len(sn) >= 5:
                score = max(score, 40 + len(sn))
        if score > best_score:
            best, best_score = d.name, score
    return best


def resolve_out_file(slug: str, filename: str, out_root=None):
    """严格防穿越解析 out/<slug>/<filename>。返回 (Path|None, err|None)。"""
    root = Path(out_root) if out_root else OUT_ROOT
    slug = (slug or "").strip().strip("/\\")
    filename = (filename or "").strip().replace("\\", "/").lstrip("/")
    if not slug or slug in (".", ".."):
        return None, "bad slug"
    if not filename:
        return None, "bad filename"
    base = (root / slug).resolve()
    target = (base / filename).resolve()
    try:
        inside = target.is_relative_to(base)
    except (OSError, ValueError):
        inside = False
    if not inside:
        return None, "forbidden"
    if not target.is_file():
        return target, "not found"
    return target, None


def _file_kind(name):
    n = name.lower()
    if n.startswith("email"):
        return "email"
    if n.startswith("jd") and "zh" in n:
        return "jd_zh"
    if n.startswith("jd"):
        return "jd"
    if n.endswith(".pdf"):
        return "resume_pdf"
    if "cover" in n:
        return "cover_letter"
    return "other"


def inspect_out_dir(slug: str, out_root=None) -> dict:
    """{slug, exists, files:[{name, kind, size, mtime}]}"""
    root = Path(out_root) if out_root else OUT_ROOT
    slug = (slug or "").strip().strip("/\\")
    info = {"slug": slug, "exists": False, "files": []}
    if not slug or slug in (".", ".."):
        return info
    d = root / slug
    try:
        if not d.is_dir():
            return info
        files = sorted((f for f in d.iterdir() if f.is_file()), key=lambda f: f.name)
    except OSError:
        return info
    info["exists"] = True
    for f in files:
        try:
            st = f.stat()
        except OSError:
            continue
        info["files"].append({
            "name": f.name,
            "kind": _file_kind(f.name),
            "size": st.st_size,
            "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        })
    return info


# ---------------- 面试 track (agent-learning/11-interview/tracks.json) ----------------

def _doc_url(path):
    path = (path or "").strip().lstrip("/")
    if path.startswith("docs/") and path.endswith(".html"):
        return "/" + path
    if path.endswith(".md"):
        return f"{LEARN_BASE_DOCS}{path[:-3]}.html"
    return ""


def _enrich_track(slug, track):
    t = dict(track or {})
    t["slug"] = slug
    docs = []
    for doc in t.get("docs") or []:
        if isinstance(doc, dict):
            d = dict(doc)
            d["url"] = _doc_url(doc.get("path"))
            docs.append(d)
        elif isinstance(doc, str):
            docs.append({"path": doc, "url": _doc_url(doc)})
    t["docs"] = docs
    t["quiz_links"] = [{"id": q, "url": f"{LEARN_BASE_QUIZ}{q}.html"}
                       for q in (t.get("quizzes") or []) if q]
    return t


def list_interview_tracks(agent_root=None):
    """tracks.json → [{slug, theme, title, ..., docs[*].url, quiz_links}]。"""
    root = Path(agent_root) if agent_root else AGENT_ROOT
    path = root / "11-interview" / "tracks.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(data, dict):
        return []
    return [_enrich_track(slug, data[slug]) for slug in sorted(data)]


def get_interview_track(slug, agent_root=None):
    """单条 track; slug 不存在返回 None。"""
    slug = (slug or "").strip()
    if not slug:
        return None
    root = Path(agent_root) if agent_root else AGENT_ROOT
    path = root / "11-interview" / "tracks.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    track = data.get(slug)
    if not isinstance(track, dict):
        return None
    return _enrich_track(slug, track)
