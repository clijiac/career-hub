"""搜索索引: 全语料渲染 → 小节级条目 → window.__SEARCH_INDEX JS。

首次调用时全量渲染一遍 (~140 页, 秒级), 按语料指纹缓存;
md 任何变动指纹即失效重建。由 /assets/search-index.js 路由服务。
"""
import html as _html
import json
import re

from .corpus import _cache, all_md
from .data import quizzes
from .links import new_ctx, rewrite_body
from .render import render_page

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(h):
    return re.sub(r"\s+", " ", _html.unescape(_TAG_RE.sub(" ", h))).strip()


def _build_search_entries():
    ctx = new_ctx()
    entries = []
    for rel in all_md():
        page = render_page(rel)
        body = rewrite_body(page, ctx)
        is_article = rel.startswith("03-materials/articles/")
        p = "docs/" + rel[:-3] + ".html"
        entries.append({"p": p, "t": page["title"], "h": "", "a": "", "x": ""})
        hs = [h for h in page["headings"] if h["level"] in (2, 3)]
        for h in hs[: (40 if is_article else 60)]:
            i = body.find(f'id="{h["slug"]}"')
            rest = body[i:] if i >= 0 else ""
            nxt = re.search(r"<h[1-3][ >]", rest[10:]) if rest else None
            sec = rest if not nxt else rest[: nxt.start() + 10]
            entries.append({"p": p, "t": page["title"], "h": h["text"],
                            "a": h["slug"],
                            "x": _strip_tags(sec)[: (400 if is_article else 600)]})
    for qz in quizzes():
        entries.append({"p": f"quiz/{qz['id']}.html", "t": "自测 · " + qz["module"],
                        "h": "", "a": "",
                        "x": " ".join(q["q"] + " " + " ".join(q["options"])
                                      for q in qz["questions"])[:600]})
    return entries


def search_entries():
    """结构化搜索索引; 与 JS 索引共用 corpus 指纹失效的 _cache["search"]。"""
    all_md()
    cached = _cache.get("search")
    if isinstance(cached, dict) and cached.get("entries") is not None:
        return cached["entries"]
    entries = _build_search_entries()
    js = "window.__SEARCH_INDEX=" + json.dumps(
        entries, ensure_ascii=False) + ";\n"
    _cache["search"] = {"entries": entries, "js": js}
    return entries


def search_index_js():
    search_entries()
    return _cache["search"]["js"]
