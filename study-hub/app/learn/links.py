"""链接层: md 渲染产物里的 href/src 解析成站内 URL + check() 用的校验。

解析规则与原 build.mjs 一致: .md→/docs/*.html、目录→渲染页或目录索引、
真实文件→/src/ 或 /03-materials/、根绝对白名单 (/algo /jobs /api/…)原样放行、
抓取文章 (03-materials/articles)的缺失链接按 fm.source_url 还原成上游 URL。
"""
import hashlib
import html as _html
import posixpath
import re
from urllib.parse import unquote, urljoin, urlparse

from .corpus import ROOT, SERVER_ROUTES, dir_page_url, raw_href, rel_url, render_set


def new_ctx(check_anchors=False):
    return {"warnings": [], "unresolved": [], "externalized": [],
            "mirror_warnings": [], "check_anchors": check_anchors,
            "slugs": {}, "fm_source": {}}


def resolve_url(src_rel, u, origin, ctx):
    if re.match(r"^(https?:|mailto:|data:|tel:|javascript:)", u, re.I):
        return u
    in_article = src_rel.startswith("03-materials/articles/")
    anchor_miss = ctx["mirror_warnings"].append if in_article else ctx["unresolved"].append
    if u.startswith("#"):
        if ctx["check_anchors"]:
            if unquote(u[1:]) not in ctx["slugs"].get(src_rel, set()):
                anchor_miss(f"{src_rel}: own anchor {u} not found")
                if in_article:
                    return "#"
        return u
    hash_idx = u.find("#")                       # 先在原始串上切, 防止 %23 被解码成 #
    frag = u[hash_idx:] if hash_idx >= 0 else ""
    try:
        p = unquote(u[:hash_idx] if hash_idx >= 0 else u)
    except Exception:
        p = u[:hash_idx] if hash_idx >= 0 else u
    if p.startswith("/"):
        if p.startswith(SERVER_ROUTES):
            return u
        if origin:
            return origin + u
        ctx["unresolved"].append(f"{src_rel}: root-absolute link {u} (no source_url to prefix)")
        return u
    if p == "":
        return u
    abs_rel = posixpath.normpath(posixpath.join(posixpath.dirname(src_rel), p))
    if abs_rel.endswith(".md") and abs_rel in render_set():
        if frag and ctx["check_anchors"]:
            frag_d = unquote(frag[1:])
            if frag_d not in ctx["slugs"].get(abs_rel, set()):
                anchor_miss(f"{src_rel} -> {u}: anchor missing in {abs_rel}")
                if in_article:
                    return rel_url(abs_rel)
        return rel_url(abs_rel) + frag
    abs_fs = ROOT / abs_rel
    if abs_fs.is_file():
        if abs_rel.endswith(".md"):
            ctx["warnings"].append(f"{src_rel}: link to excluded md {u} -> real file")
        return raw_href(abs_rel) + frag
    if abs_fs.is_dir() or p.endswith("/"):
        du = dir_page_url(abs_rel.rstrip("/"))
        if du:
            return du + frag
        if abs_fs.is_dir():
            return raw_href(abs_rel.rstrip("/")) + frag
    if in_article and origin: # 站内原文链接 → 还原成上游 URL
        ctx["externalized"].append(f"{src_rel}: {u}")
        if re.match(r"^[\w-]+(\.[\w-]+)+/", p):
            return "https://" + p
        try:
            return urljoin(ctx["fm_source"].get(src_rel, ""), p)
        except Exception:
            return u
    ctx["unresolved"].append(f"{src_rel}: unresolved link {u}")
    return u


def rewrite_body(page, ctx):
    src_rel = page["rel"]
    fm = page["fm"] or {}
    origin = None
    if fm.get("source_url"):
        o = urlparse(fm["source_url"])
        origin = f"{o.scheme}://{o.netloc}"
        ctx["fm_source"][src_rel] = fm["source_url"]

    def rep(m):
        return f'{m.group(1)}="{resolve_url(src_rel, m.group(2), origin, ctx)}"'

    return re.sub(r'(href|src)="([^"]+)"', rep, page["body_html"])


def inject_checkboxes(h):
    """把 md 任务清单转换成可持久化的 checkbox, 并分配页内稳定的 data-cb-id。"""
    used_counts, used_ids = {}, set()
    heading = ""
    token_re = re.compile(
        r"(<h[23][^>]*>[\s\S]*?</h[23]>|<li[^>]*>[\s\S]*?</li>|<tr[^>]*>[\s\S]*?</tr>)")

    def strip_markup(fragment):
        s = re.sub(r"<[^>]+>", " ", fragment)
        return re.sub(r"\s+", " ", _html.unescape(s)).strip()

    def norm_text(fragment):
        s = re.sub(r"\[[ xX]\]", " ", strip_markup(fragment))
        return re.sub(r"\s+", " ", s).strip()

    def next_id(fragment):
        norm = norm_text(fragment)
        m = re.search(r"problems/(\d+)-", fragment)
        if not m:
            m = re.match(r"^#?(\d{1,4})[.\s|]", norm)
        base = (f"lc{m.group(1)}" if m else
                hashlib.sha1(f"{heading}|{norm}".encode()).hexdigest()[:10])
        n = used_counts.get(base, 0) + 1
        ident = base if n == 1 else f"{base}_{n}"
        while ident in used_ids:
            n += 1
            ident = f"{base}_{n}"
        used_counts[base] = n
        used_ids.add(ident)
        return ident

    def checkbox_html(fragment, mark):
        return (f'<input type="checkbox" class="task-cb" data-cb-id="{next_id(fragment)}"'
                f'{"" if mark == " " else " checked"}>')

    def process_li(seg):
        def rep(m):
            return f'{m.group(1)}{checkbox_html(seg, m.group(2))} '
        return re.sub(r"(<li[^>]*>)\s*\[( |x|X)\]\s*", rep, seg, count=1)

    def process_tr(seg):
        def rep(m):
            return f'{m.group(1)}{checkbox_html(seg, m.group(2))}</td>'
        return re.sub(r"(<td[^>]*>)\s*\[( |x|X)\]\s*</td>", rep, seg)

    out = []
    for part in token_re.split(h):
        if re.match(r"<h[23][^>]*>", part):
            heading = strip_markup(part)
            out.append(part)
        elif part.startswith("<li"):
            out.append(process_li(part))
        elif part.startswith("<tr"):
            out.append(process_tr(part))
        else:
            out.append(part)
    return "".join(out)


def wrap_tables(h):
    return re.sub(r"<table>[\s\S]*?</table>",
                  lambda m: f'<div class="table-wrap">{m.group(0)}</div>', h)


def md_to_href(url, base_dir):
    """md 内链 → 站点 href (定制页数据合成用)"""
    if re.match(r"^https?:", url, re.I):
        return url
    p, _, frag = url.partition("#")
    rel = posixpath.normpath(posixpath.join(base_dir, p)) if base_dir else posixpath.normpath(p)
    if rel.startswith("../"):
        return None
    if rel.endswith(".md") and rel in render_set():
        return rel_url(rel) + ("#" + frag if frag else "")
    if p.endswith("/") or (ROOT / rel).is_dir():
        du = dir_page_url(rel.rstrip("/"))
        if du:
            return du + ("#" + frag if frag else "")
    return None
