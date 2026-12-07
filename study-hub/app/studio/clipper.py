"""网页 / arXiv / 粘贴 HTML 剪藏为 articles/<slug>/index.md。"""
import re
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

from ..config import AGENT_ROOT
from .importer import atomic_write_text
from .validator import resolve_target

try:
    import requests
except Exception:  # pragma: no cover - requirements.txt 已声明 requests
    requests = None

try:
    from bs4 import BeautifulSoup, NavigableString, Tag
except Exception:  # pragma: no cover - bs4 是可选依赖
    BeautifulSoup = None
    NavigableString = ()
    Tag = ()


class _Node:
    def __init__(self, tag="document", attrs=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children = []


_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
_SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "canvas", "iframe", "head"}


class _TreeBuilder(HTMLParser):
    """stdlib HTMLParser fallback：构一个极简 DOM 后走同一套 Markdown 渲染。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node()
        self.stack = [self.root]
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        node = _Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in _VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if not self.skip_depth and tag not in _SKIP_TAGS:
            self.stack[-1].children.append(_Node(tag, dict(attrs)))

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
            return
        if self.skip_depth:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not self.skip_depth and data:
            self.stack[-1].children.append(data)


def _bs_to_node(bs_node):
    node = _Node(getattr(bs_node, "name", None) or "document", getattr(bs_node, "attrs", {}) or {})
    for child in getattr(bs_node, "children", []):
        if isinstance(child, NavigableString):
            node.children.append(str(child))
        elif isinstance(child, Tag):
            node.children.append(_bs_to_node(child))
    return node


def _parse_html(html):
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html or "", "html.parser")
        for bad in soup(list(_SKIP_TAGS - {"head"})):
            bad.decompose()
        content = (
            soup.select_one("#js_content") or soup.find("article") or soup.find("main")
            or soup.select_one(".markdown-body") or soup.select_one(".article-content")
            or soup.select_one(".post-content") or soup.body or soup
        )
        return _bs_to_node(content), soup
    parser = _TreeBuilder()
    parser.feed(html or "")
    parser.close()
    return parser.root, None


def _attr(node, name):
    value = node.attrs.get(name, "")
    if isinstance(value, list):
        return " ".join(str(v) for v in value)
    return str(value or "")


def _clean_ws(text):
    return re.sub(r"\s+", " ", text or "")


def _inline(node):
    if isinstance(node, str):
        return _clean_ws(node)
    tag = node.tag
    if tag in _SKIP_TAGS or tag in {"button", "select", "form", "nav", "footer", "aside"}:
        return ""
    if tag == "br":
        return "\n"
    if tag == "img":
        src = _attr(node, "src") or _attr(node, "data-src")
        alt = _clean_ws(_attr(node, "alt"))
        return f"![{alt}]({src})" if src else ""
    inner = "".join(_inline(c) for c in node.children).strip()
    if tag in ("strong", "b"):
        return f"**{inner}**" if inner else ""
    if tag in ("em", "i"):
        return f"*{inner}*" if inner else ""
    if tag == "code":
        raw = "".join(str(c) if isinstance(c, str) else _inline(c) for c in node.children).strip()
        return f"``{raw}``" if "`" in raw else f"`{raw}`"
    if tag == "a":
        href = _attr(node, "href")
        if inner == "#":
            return ""
        if href and inner:
            return f"[{inner}]({href})"
        return inner
    return inner if tag not in ("sub", "sup") else inner


def _text_content(node):
    if isinstance(node, str):
        return node
    return "".join(_text_content(c) for c in node.children)


def _render_list(node, ordered=False, indent=0):
    lines = []
    n = 1
    pad = " " * indent
    for child in node.children:
        if isinstance(child, str) or child.tag != "li":
            continue
        nested = [c for c in child.children if not isinstance(c, str) and c.tag in ("ul", "ol")]
        clone = _Node("li", child.attrs)
        clone.children = [c for c in child.children if c not in nested]
        text = _inline(clone).strip()
        marker = f"{n}." if ordered else "-"
        if text:
            lines.append(f"{pad}{marker} {text}")
        for sub in nested:
            lines.extend(_render_list(sub, ordered=(sub.tag == "ol"), indent=indent + 2))
        n += 1
    return lines


def _table_rows(node):
    rows = []
    for child in node.children:
        if isinstance(child, str):
            continue
        if child.tag == "tr":
            cells = []
            for cell in child.children:
                if not isinstance(cell, str) and cell.tag in ("th", "td"):
                    cells.append(_inline(cell).strip().replace("|", "\\|"))
            if cells:
                rows.append(cells)
        elif child.tag in ("thead", "tbody", "tfoot"):
            rows.extend(_table_rows(child))
    return rows


def _render_table(node):
    rows = _table_rows(node)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    out.extend("| " + " | ".join(r) + " |" for r in rows[1:])
    return "\n".join(out) + "\n\n"


def _render_blocks(node):
    if isinstance(node, str):
        text = _clean_ws(node).strip()
        return text + "\n\n" if text else ""
    tag = node.tag
    if tag in _SKIP_TAGS or tag in {"button", "select", "form", "nav", "footer", "aside"}:
        return ""
    if tag in ("document", "html", "body", "div", "section", "article", "main", "figure", "thead", "tbody"):
        return "".join(_render_blocks(c) for c in node.children)
    m = re.fullmatch(r"h([1-6])", tag)
    if m:
        text = _inline(node).strip()
        return ("#" * int(m.group(1)) + " " + text + "\n\n") if text else ""
    if tag in ("p", "figcaption", "figcaption", "dd", "dt"):
        text = _inline(node).strip()
        return text + "\n\n" if text else ""
    if tag == "pre":
        raw = _text_content(node).strip("\n")
        return f"```\n{raw}\n```\n\n" if raw.strip() else ""
    if tag in ("ul", "ol"):
        lines = _render_list(node, ordered=(tag == "ol"))
        return "\n".join(lines) + "\n\n" if lines else ""
    if tag == "blockquote":
        body = "".join(_render_blocks(c) for c in node.children).strip() or _inline(node).strip()
        return "\n".join("> " + line if line else ">" for line in body.splitlines()) + "\n\n" if body else ""
    if tag == "table":
        return _render_table(node)
    if tag == "hr":
        return "---\n\n"
    text = _inline(node).strip()
    return text + "\n\n" if text else ""


def _normalize_markdown(md):
    lines = [line.rstrip() for line in (md or "").splitlines()]
    out = "\n".join(lines)
    while "\n\n\n" in out:
        out = out.replace("\n\n\n", "\n\n")
    out = re.sub(r"(?m)^(#{1,6}\s+.*?)(?:\s*\[#\]\([^)]+\))+\s*$", r"\1", out)
    return out.strip() + "\n" if out.strip() else ""


def html_to_markdown(html):
    """HTML → 干净 Markdown；去 script/style 与标题尾部 [#](#...) permalink。"""
    root, _soup = _parse_html(html)
    return _normalize_markdown("".join(_render_blocks(c) for c in root.children))


def _extract_title(html, fallback=""):
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html or "", "html.parser")
        h1 = soup.find("h1")
        if h1 and h1.get_text(strip=True):
            return h1.get_text(" ", strip=True)
        if soup.title and soup.title.get_text(strip=True):
            return soup.title.get_text(" ", strip=True)
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html or "", re.I | re.S)
    if not m:
        m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.I | re.S)
    if m:
        return re.sub(r"<[^>]+>|\s+", " ", m.group(1)).strip()
    return fallback


def _fetch(url):
    if requests is None:
        raise RuntimeError("requests is not installed")
    if urlparse(url or "").scheme not in ("http", "https"):
        raise ValueError("only http/https URLs are supported")
    resp = requests.get(url, timeout=25, headers={"User-Agent": "study-hub-content-studio/1.0 (+local learning corpus)"})
    resp.raise_for_status()
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def slugify(text, default="clip"):
    text = unquote(str(text or "")).strip().lower()
    text = re.sub(r"\.(html?|php|aspx?|jsp)$", "", text)
    text = re.sub(r"[^\w\-]+", "-", text, flags=re.UNICODE)
    text = re.sub(r"-{2,}", "-", text).strip("-_")
    return (text or default)[:90].strip("-") or default


def _slug_from_url(url):
    path = urlparse(url or "").path.strip("/")
    if not path:
        return ""
    return slugify(path.split("/")[-1], default="")


def _yaml_quote(value):
    return '"' + str(value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip() + '"'


def _arxiv_markdown(html, arxiv_id):
    if BeautifulSoup is None:
        return "", ""
    soup = BeautifulSoup(html or "", "html.parser")
    title_el = soup.select_one("h1.title")
    authors_el = soup.select_one("div.authors")
    abstract_el = soup.select_one("blockquote.abstract")
    if not (title_el and abstract_el):
        return "", ""
    title = title_el.get_text(" ", strip=True)
    title = re.sub(r"^Title:\s*", "", title)
    authors = authors_el.get_text(" ", strip=True) if authors_el else ""
    authors = re.sub(r"^Authors?:\s*", "", authors)
    abstract = abstract_el.get_text(" ", strip=True)
    abstract = re.sub(r"^Abstract:\s*", "", abstract)
    md = f"# {title}\n\n"
    if authors:
        md += f"**Authors:** {authors}\n\n"
    md += f"## Abstract\n\n{abstract}\n"
    return title, md


def clip_source(url=None, arxiv_id=None, html=None, slug=None, target_dir="03-materials/articles", root=AGENT_ROOT) -> dict:
    """剪藏网页/arXiv/粘贴 HTML，原子写入 `<root>/<target_dir>/<slug>/index.md`。"""
    try:
        root = Path(root).resolve()
        if not (url or arxiv_id or html is not None):
            raise ValueError("url, arxiv_id, html 至少提供一个")

        source_url = url or ""
        if not arxiv_id and url and html is None:
            parsed = urlparse(url)
            host = (parsed.hostname or "").lower()
            if (host == "arxiv.org" or host.endswith(".arxiv.org")) and parsed.path.startswith("/abs/"):
                arxiv_id = unquote(parsed.path[len("/abs/"):].strip("/"))
        if arxiv_id:
            if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$", arxiv_id) or ".." in arxiv_id:
                raise ValueError(f"invalid arXiv id: {arxiv_id}")
            source_url = f"https://arxiv.org/abs/{arxiv_id}"
            fetched = _fetch(source_url)
            title, body = _arxiv_markdown(fetched, arxiv_id)
            if not body:
                title = _extract_title(fetched, fallback=arxiv_id)
                body = html_to_markdown(fetched)
            default_slug = "arxiv-" + slugify(arxiv_id.replace("/", "-"))
        elif html is not None:
            title = _extract_title(html, fallback=slug or "Pasted article")
            body = html_to_markdown(html)
            default_slug = _slug_from_url(url) if url else slugify(title, default="pasted-article")
        else:
            fetched = _fetch(url)
            title = _extract_title(fetched, fallback=_slug_from_url(url) or "clip")
            body = html_to_markdown(fetched)
            default_slug = _slug_from_url(url) or slugify(title)

        if not body.strip():
            raise ValueError("converted markdown is empty")
        final_slug = slugify(slug or default_slug)
        target_base, target_norm, err = resolve_target(root, target_dir)
        if err:
            raise ValueError(f"invalid target_dir: {err}")

        front = (
            "---\n"
            f"title: {_yaml_quote(title)}\n"
            f"source_url: {_yaml_quote(source_url)}\n"
            f"fetched_at: {date.today().isoformat()}\n"
            "---\n\n"
        )
        markdown = front + body.strip() + "\n"
        rel = f"{target_norm}/{final_slug}/index.md"
        target = target_base / final_slug / "index.md"
        atomic_write_text(target, markdown)
        return {
            "ok": True,
            "rel_path": rel,
            "title": title,
            "preview_md": markdown[:1600],
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}
