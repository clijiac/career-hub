"""渲染层: markdown-it 管线 (fence→pre.mermaid、heading→slug+收集)、
front-matter、单页 render_page、轻量 page_title。

按请求渲染单页并缓存 (键 = 文件 mtime); page_title 走纯文本扫描,
不进渲染管线--侧栏给几十个兄弟页取标题就靠它省掉整页渲染。
"""
import re
import unicodedata
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt
from pygments import highlight as _pyg_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name, guess_lexer

from .corpus import ROOT, _cache


# ---------- GitHub slugger (去标点/符号、空白→-、重名加 -N) ----------
def _slug_base(text):
    t = re.sub(r"\s+", "-", text.strip().lower())
    return "".join(c for c in t
                   if c in "-_" or unicodedata.category(c)[0] in "LMN")


class Slugger:
    def __init__(self):
        self.used = {}

    def slug(self, text):
        base = _slug_base(text)
        n = self.used.get(base, 0)
        self.used[base] = n + 1
        return base if n == 0 else f"{base}-{n}"


# ---------- markdown-it ----------
_FMT = HtmlFormatter(nowrap=True)


def _hl(code, lang, _attrs):
    try:
        if lang:
            lex = get_lexer_by_name(lang)
        elif len(code) < 2000: # guess_lexer 大代码块秒级卡顿, 小块才猜
            lex = guess_lexer(code)
        else:
            return ""
        return _pyg_highlight(code, lex, _FMT)
    except Exception:
        return ""


md = MarkdownIt("default").enable("table")
md.options["html"] = True
md.options["breaks"] = True          # 源 md 从不硬换行排版, 保留 > 换行可见
md.options["highlight"] = _hl

_default_fence = md.renderer.rules["fence"]


def _fence(tokens, idx, options, env):
    t = tokens[idx]
    if (t.info.strip().split() or [""])[0] == "mermaid":
        env["has_mermaid"] = True
        return f'<pre class="mermaid">{escape(t.content)}</pre>\n'
    return _default_fence(tokens, idx, options, env)


def _inline_text(tok):
    s = ""
    for c in tok.children or []:
        if c.type in ("text", "code_inline"):
            s += c.content
        elif c.type in ("softbreak", "hardbreak"):
            s += " "
    return s


def _heading_open(tokens, idx, options, env):
    tag = tokens[idx].tag
    text = re.sub(r"\s+", " ", _inline_text(tokens[idx + 1])).strip()
    slug = env["slugger"].slug(text)
    env["headings"].append({"level": int(tag[1]), "text": text, "slug": slug})
    return f'<{tag} id="{slug}">'


md.renderer.rules["fence"] = _fence
md.renderer.rules["heading_open"] = _heading_open


# ---------- front-matter + 预处理 ----------
def parse_fm(src):
    m = re.match(r"^---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*\r?\n", src)
    if not m:
        return None, src
    fm = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^([\w-]+)\s*:\s*(.*)$", line)
        if mm:
            fm[mm.group(1)] = mm.group(2).strip().strip("\"'")
    return (fm or None), (src[m.end():] if fm else src)


def preprocess(body):
    body = body.replace("\r\n", "\n")
    # <details> 内的 markdown 要渲染: 强制补空行
    body = re.sub(r"(</summary>)[ \t]*\n(?!\n)", r"\1\n\n", body)
    body = re.sub(r"([^\n])\n([ \t]*</details>)", r"\1\n\n\2", body)
    return body


# ---------- 单页渲染 ----------
def render_page(rel):
    """rel = '02-notes/01-x.md' → page dict (body_html 未做链接改写)"""
    abs_p = ROOT / rel
    mt = abs_p.stat().st_mtime_ns
    cached = _cache["rendered"].get(rel)
    if cached and cached[0] == mt:
        return cached[1]
    raw = abs_p.read_text(encoding="utf8")
    fm, body = parse_fm(raw)
    env = {"headings": [], "slugger": Slugger(), "has_mermaid": False}
    body_html = md.render(preprocess(body), env)
    h1 = next((h for h in env["headings"] if h["level"] == 1), None)
    title = (fm and fm.get("title")) or (h1 and h1["text"]) or Path(rel).stem
    page = {"rel": rel, "fm": fm, "body_html": body_html, "title": title,
            "headings": env["headings"],
            "slugs": {h["slug"] for h in env["headings"]}}
    _cache["rendered"][rel] = (mt, page)
    return page


def _plain_inline(s):
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[*_`~]", "", s).strip()


def page_title(rel):
    """轻量标题: fm.title 或首个 # 标题 (不渲染, 侧栏/上下页批量用)"""
    abs_p = ROOT / rel
    try:
        mt = abs_p.stat().st_mtime_ns
    except OSError:
        return Path(rel).stem
    c = _cache["titles"].get(rel)
    if c and c[0] == mt:
        return c[1]
    title = Path(rel).stem
    try:
        fm, body = parse_fm(abs_p.read_text(encoding="utf8"))
        if fm and fm.get("title"):
            title = fm["title"]
        else:
            in_fence = False
            for line in body.splitlines():
                if line.lstrip().startswith("```"):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                m = re.match(r"^#\s+(.+?)\s*#*\s*$", line)
                if m:
                    title = _plain_inline(m.group(1))
                    break
    except OSError:
        pass
    _cache["titles"][rel] = (mt, title)
    return title
