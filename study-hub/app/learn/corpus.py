"""语料层: 目录遍历、mtime 指纹缓存、基础 URL 约定。

唯一知道「哪些文件存在」的一层--上层的侧栏、链接解析、搜索索引都从这里取清单。
缓存指纹 = (文件数, 最大 mtime, quiz/meta/tracks 指纹), 1.5s TTL; 变了就全量失效重来。
"""
import json
import os
import time
from pathlib import Path

from ..config import AGENT_ROOT as ROOT

META_FILE = ROOT / "modules.meta.json"
TRACKS_FILE = ROOT / "11-interview" / "tracks.json"
TOPICS_FILE = ROOT / "topics.json"
QUIZ_DIR = ROOT / "06-quiz"

SKIP_SEG = {"node_modules", ".venv", ".pydeps", ".tools", "site", "site-builder",
            ".git", "__pycache__", ".pytest_cache"}
_SKIP_DIR_PREFIXES = ("03-materials/repos/",
                      "03-materials/articles/transformer-circuits-framework/")
# 服务器已有路由: 这些根绝对链接原样放行
SERVER_ROUTES = ("/algo", "/jobs", "/api/", "/assets/", "/src/", "/03-materials/", "/healthz", "/quiz")

_cache = {"fp": None, "all_md": [], "render_set": None, "fp_ts": 0.0,
          "titles": {}, "rendered": {}, "quizzes": None,
          "modules": None, "search": None, "meta": None, "tracks": None,
          "topics": None, "topic_tree": None}
# rendered: rel -> (mtime_ns, page_dict); titles: rel -> (mtime_ns, title)


def rel_url(rel): # '02-notes/x.md' -> '/docs/02-notes/x.html'
    return "/docs/" + rel[:-3] + ".html"


def raw_href(rel): # 真实文件/目录的服务器 URL
    return "/" + rel if rel.startswith("03-materials/") else "/src/" + rel


def _walk_md():
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = Path(dirpath).relative_to(ROOT).as_posix()
        base = "" if rel_dir == "." else rel_dir + "/"
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_SEG and not d.startswith(".")
                       and not (base + d + "/").startswith(_SKIP_DIR_PREFIXES)]
        for f in filenames:
            if f.endswith(".md"):
                out.append((base + f, (Path(dirpath) / f).stat().st_mtime_ns))
    return sorted(out)


def _mtime_ns(path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return -1


def _fingerprint():
    items = _walk_md()
    quiz_files = []
    if QUIZ_DIR.is_dir():
        for f in sorted(QUIZ_DIR.glob("*.json")):
            quiz_files.append((f.name, _mtime_ns(f)))
    return (len(items), max((m for _, m in items), default=0),
            len(quiz_files), tuple(quiz_files),
            _mtime_ns(META_FILE), _mtime_ns(TRACKS_FILE),
            _mtime_ns(TOPICS_FILE)), [r for r, _ in items]


def _refresh_cache():
    now = time.time()
    if _cache["fp"] is not None and now - _cache["fp_ts"] < 1.5:
        return
    _cache["fp_ts"] = now
    fp, rels = _fingerprint()
    if _cache["fp"] != fp:
        _cache.update(fp=fp, all_md=rels, render_set=None, titles={},
                      rendered={}, quizzes=None, modules=None, search=None,
                      meta=None, tracks=None, topics=None, topic_tree=None)


def all_md():
    """语料里全部可渲染 md 的相对路径。1.5s TTL 内不重扫。"""
    _refresh_cache()
    return _cache["all_md"]


def meta():
    """agent-learning/modules.meta.json, 按指纹热更新。"""
    _refresh_cache()
    if _cache["meta"] is None:
        _cache["meta"] = json.loads(META_FILE.read_text(encoding="utf8"))
    return _cache["meta"]


def interview_tracks():
    """11-interview/tracks.json, 按指纹热更新; 文件缺失时视为无赛道。"""
    _refresh_cache()
    if _cache["tracks"] is None:
        _cache["tracks"] = (json.loads(TRACKS_FILE.read_text(encoding="utf8"))
                            if TRACKS_FILE.is_file() else {})
    return _cache["tracks"]


def render_set():
    if _cache["render_set"] is None:
        _cache["render_set"] = set(all_md())
    return _cache["render_set"]


def dir_page_url(d):
    """目录 → 渲染页 URL: README/index.md 渲染页, 否则动态目录页。"""
    d = d.strip("/")
    rs = render_set()
    pre = (d + "/") if d else ""
    for idx in ("README.md", "index.md"):
        if pre + idx in rs:
            return rel_url(pre + idx)
    if any(r.startswith(pre) for r in all_md()):
        return "/docs/index.html" if not d else f"/docs/{d}/index.html"
    return None
