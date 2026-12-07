"""Build a mobile-optimized EPUB 3 handbook from the RN modern stack guides."""
from __future__ import annotations

import copy
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from lxml import etree
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
INTERVIEW_DIR = ROOT / "agent-learning" / "11-interview"
OUT_EPUB = INTERVIEW_DIR / "rn-modern-stack-handbook.epub"

XHTML_NS = "http://www.w3.org/1999/xhtml"

CHAPTERS = [
    ("ts-advanced.md", "第 1 章 TypeScript：从 C# 平移到 20 万行工程"),
    ("react-hooks.md", "第 2 章 React Hooks：心智迁移与 RN 实战"),
    ("zustand-guide.md", "第 3 章 Zustand：极简客户端全局状态管理"),
    ("swr-guide.md", "第 4 章 SWR：服务端状态缓存与 RN 适配"),
    ("zod-guide.md", "第 5 章 Zod：TypeScript 运行时契约防线"),
    ("rn-boostcamp-prep.md", "附录：Boostcamp RN 全栈面试速查与话术"),
]

PREFACE = """# 前言：RN 现代技术栈学习路线与全貌

本书汇总了 React Native 现代中型/大型生产代码库（如 Boostcamp）最核心的五个基础与工程专题，专为有多年 C# + JavaScript/React Native 实战经验的开发者编写，跳过冗长废话，直接讲清心智模型、高频陷阱与生产实践。

## 五个技术如何协同工作？

| 层级 | 选用工具 | 一句话职责 |
|---|---|---|
| 语言与契约 | **TypeScript** | 编译期静态类型约束，守住大型仓库内部逻辑自洽 |
| 运行时边界 | **Zod** | 接口、表单、本地缓存入口校验 + `z.infer` 单一事实源 |
| UI 逻辑组织 | **React Hooks** | 函数组件状态与外部系统同步机制（防旧闭包/泄漏） |
| 客户端全局状态 | **Zustand** | 轻量 UI/会话状态（计时器/筛选/持久化设置） |
| 服务端缓存状态 | **SWR** | 接口秒开缓存、自动去重、乐观更新与 `AppState`/`NetInfo` 刷新 |

## 推荐阅读顺序

1. **第 1 章 TypeScript**（把 C# 强类型直觉平移过来，看懂 `unknown`、`satisfies` 与 `noUncheckedIndexedAccess`）
2. **第 5 章 Zod**（趁热打铁，理解「编译期擦除 + 运行时防线」）
3. **第 2 章 React Hooks**（先把 `useEffect` 同步心智与反模式纠偏，再看 RN 模板）
4. **第 3 章 Zustand**（记住 `useShallow` 与组件外读写，10 分钟替代 Redux 样板）
5. **第 4 章 SWR**（分清 `isLoading` vs `isValidating`，掌握 `AppState`/`NetInfo` 适配）
6. **附录**（结合 Expo CNG、新架构、WatermelonDB 离线同步与 Live Activity 串成完整面试表达）
"""

# 100% mobile-reader-safe CSS: pure hex colors, explicit background-color, zero rgba(), LF-only.
MOBILE_CSS = """html {
  font-size: 100%;
}

body {
  font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  line-height: 1.75;
  margin: 0;
  padding: 0.5em 0.7em;
  word-wrap: break-word;
  overflow-wrap: break-word;
}

h1, h2, h3, h4 {
  line-height: 1.38;
  font-weight: 700;
  page-break-after: avoid;
}

h1 {
  font-size: 1.42em;
  color: #0f172a;
  background-color: #eff6ff;
  border-left: 4px solid #2563eb;
  padding: 0.45em 0.65em;
  margin-top: 0.4em;
  margin-bottom: 0.9em;
  border-radius: 4px;
}

h2 {
  font-size: 1.18em;
  color: #1e293b;
  border-bottom: 2px solid #cbd5e1;
  padding-bottom: 0.25em;
  margin-top: 1.5em;
  margin-bottom: 0.65em;
}

h3 {
  font-size: 1.05em;
  color: #1d4ed8;
  margin-top: 1.25em;
  margin-bottom: 0.45em;
}

h4 {
  font-size: 1em;
  color: #334155;
  margin-top: 1em;
  margin-bottom: 0.35em;
}

p {
  margin-top: 0.45em;
  margin-bottom: 0.65em;
}

ul, ol {
  padding-left: 1.35em;
  margin-top: 0.4em;
  margin-bottom: 0.75em;
}

li {
  margin-top: 0.3em;
  margin-bottom: 0.4em;
}

hr {
  border: 0;
  border-top: 1px solid #e2e8f0;
  margin: 1.4em 0;
}

blockquote {
  margin: 0.9em 0;
  padding: 0.55em 0.85em;
  border-left: 4px solid #3b82f6;
  background-color: #f0f7ff;
  color: #1e293b;
  border-radius: 4px;
}

blockquote p {
  margin: 0.25em 0;
}

code {
  font-family: Menlo, Consolas, "Courier New", monospace;
  font-size: 0.86em;
  color: #be123c;
  background-color: #f1f5f9;
  padding: 0.1em 0.32em;
  border-radius: 3px;
  word-wrap: break-word;
}

div.sourceCode,
pre {
  margin: 0.85em 0;
  padding: 0.7em 0.8em;
  background-color: #f6f8fa;
  border: 1px solid #d0d7de;
  border-left: 3px solid #2563eb;
  border-radius: 6px;
}

div.sourceCode pre.sourceCode {
  margin: 0;
  padding: 0;
  border: 0;
  background-color: transparent;
}

pre,
pre.sourceCode,
pre code,
pre > code.sourceCode {
  white-space: pre-wrap;
  word-wrap: break-word;
  font-family: Menlo, Consolas, "Courier New", monospace;
  font-size: 0.8em;
  line-height: 1.5;
  color: #1f2328;
  background-color: transparent;
}

pre code,
code.sourceCode,
code.sourceCode span {
  display: inline;
  padding: 0;
  background-color: transparent;
  color: inherit;
}

/* GitHub Light syntax colors (hex only) */
code span.kw,
code span.cf { color: #cf222e; font-weight: 700; }
code span.dt { color: #953800; }
code span.fu { color: #8250df; }
code span.st,
code span.ch,
code span.vs,
code span.ss { color: #0a3069; }
code span.co,
code span.do,
code span.cv,
code span.an { color: #6e7781; font-style: italic; }
code span.dv,
code span.bn,
code span.fl,
code span.cn { color: #0550ae; }
code span.op { color: #24292f; font-weight: 700; }
code span.va,
code span.ot { color: #1f2328; }
code span.at { color: #116329; }
code span.im { color: #cf222e; }
code span.er,
code span.al { color: #a40e26; font-weight: 700; }

/* Compact 2-3 column tables */
table {
  width: 100%;
  border-collapse: collapse;
  margin: 0.9em 0;
  font-size: 0.86em;
  line-height: 1.5;
}

th, td {
  border: 1px solid #cbd5e1;
  padding: 0.45em 0.55em;
  text-align: left;
  vertical-align: top;
  word-wrap: break-word;
}

th {
  background-color: #e2e8f0;
  color: #0f172a;
  font-weight: 700;
}

tbody tr:nth-child(even) td {
  background-color: #f8fafc;
}

/* Mobile cards for wide 4+ column tables */
.m-card-group {
  margin: 0.9em 0;
}

.m-card {
  margin-bottom: 0.75em;
  padding: 0.65em 0.8em;
  background-color: #f8fafc;
  border: 1px solid #cbd5e1;
  border-left: 3px solid #0284c7;
  border-radius: 6px;
  page-break-inside: avoid;
}

.m-card-head {
  font-weight: 700;
  font-size: 0.96em;
  color: #0f172a;
  padding-bottom: 0.35em;
  margin-bottom: 0.4em;
  border-bottom: 1px solid #e2e8f0;
}

.m-card-row {
  margin-top: 0.3em;
  margin-bottom: 0.3em;
  font-size: 0.9em;
  line-height: 1.55;
}

.m-label {
  font-weight: 700;
  color: #334155;
}

/* Interview Q&A callout */
p.qa-item {
  margin-top: 1.1em;
  margin-bottom: 0.5em;
  padding: 0.5em 0.75em;
  background-color: #f0fdf4;
  border-left: 3px solid #16a34a;
  border-radius: 4px;
  color: #14532d;
}

@media (prefers-color-scheme: dark) {
  h1 {
    color: #f8fafc;
    background-color: #172554;
    border-left-color: #60a5fa;
  }
  h2 {
    color: #e2e8f0;
    border-bottom-color: #334155;
  }
  h3 {
    color: #93c5fd;
  }
  h4 {
    color: #cbd5e1;
  }
  hr {
    border-top-color: #334155;
  }
  blockquote {
    background-color: #172554;
    border-left-color: #60a5fa;
    color: #e2e8f0;
  }
  code {
    color: #fda4af;
    background-color: #1e293b;
  }
  div.sourceCode,
  pre {
    background-color: #161b22;
    border-color: #30363d;
    border-left-color: #58a6ff;
  }
  pre,
  pre.sourceCode,
  pre code,
  pre > code.sourceCode {
    color: #e6edf3;
    background-color: transparent;
  }
  code span.kw,
  code span.cf,
  code span.im { color: #ff7b72; }
  code span.dt { color: #ffa657; }
  code span.fu { color: #d2a8ff; }
  code span.st,
  code span.ch,
  code span.vs,
  code span.ss { color: #a5d6ff; }
  code span.co,
  code span.do,
  code span.cv,
  code span.an { color: #8b949e; }
  code span.dv,
  code span.bn,
  code span.fl,
  code span.cn { color: #79c0ff; }
  code span.op { color: #e6edf3; }
  code span.va,
  code span.ot { color: #e6edf3; }
  code span.at { color: #7ee787; }
  code span.er,
  code span.al { color: #ffa198; }
  th {
    background-color: #1e293b;
    color: #f1f5f9;
  }
  th, td {
    border-color: #334155;
  }
  tbody tr:nth-child(even) td {
    background-color: #0f172a;
  }
  .m-card {
    background-color: #1e293b;
    border-color: #334155;
    border-left-color: #38bdf8;
  }
  .m-card-head {
    color: #f8fafc;
    border-bottom-color: #334155;
  }
  .m-label {
    color: #93c5fd;
  }
  p.qa-item {
    background-color: #052e16;
    border-left-color: #22c55e;
    color: #dcfce7;
  }
}
"""


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    raise RuntimeError(f"No valid font found in {candidates}")


def generate_cover(out_png: Path) -> None:
    w, h = 1200, 1600
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)

    # Vertical deep navy -> slate gradient
    top_rgb = (15, 23, 42)
    bot_rgb = (30, 41, 59)
    for y in range(h):
        t = y / (h - 1)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Left blue accent bar + subtle top-right geometric accents
    draw.rectangle([(0, 0), (28, h)], fill=(59, 130, 246))
    draw.rounded_rectangle([(860, 90), (1120, 260)], radius=24, fill=(29, 78, 216))
    draw.rounded_rectangle([(940, 210), (1150, 350)], radius=20, fill=(37, 99, 235))
    draw.rounded_rectangle([(820, 180), (960, 290)], radius=18, fill=(14, 165, 233))

    font_zh_bold = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
    ]
    font_zh_reg = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
    ]
    font_mono = [
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\consola.ttf",
    ]

    f_eyebrow = _load_font(font_mono, 34)
    f_title_en = _load_font(font_mono, 96)
    f_title_zh = _load_font(font_zh_bold, 108)
    f_sub = _load_font(font_mono, 36)
    f_pill = _load_font(font_mono, 32)
    f_footer = _load_font(font_zh_reg, 34)

    x0 = 110
    draw.text((x0, 175), "STUDY HUB · MOBILE HANDBOOK", font=f_eyebrow, fill=(96, 165, 250))
    draw.line([(x0, 245), (x0 + 180, 245)], fill=(59, 130, 246), width=6)

    draw.text((x0, 360), "React Native", font=f_title_en, fill=(248, 250, 252))
    draw.text((x0, 495), "现代技术栈", font=f_title_zh, fill=(248, 250, 252))
    draw.text((x0, 635), "从入门到深入", font=f_title_zh, fill=(147, 197, 253))

    draw.text((x0, 835), "TypeScript · React Hooks", font=f_sub, fill=(203, 213, 225))
    draw.text((x0, 895), "Zustand · SWR · Zod", font=f_sub, fill=(203, 213, 225))

    # 5 clean pill tags
    pills = ["TS", "Hooks", "Zustand", "SWR", "Zod"]
    px, py = x0, 1045
    for label in pills:
        bbox = draw.textbbox((0, 0), label, font=f_pill)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        pw = tw + 52
        ph = th + 34
        if px + pw > w - 90:
            px = x0
            py += ph + 22
        draw.rounded_rectangle(
            [(px, py), (px + pw, py + ph)],
            radius=ph // 2,
            fill=(30, 58, 138),
            outline=(96, 165, 250),
            width=2,
        )
        draw.text((px + 26, py + 12), label, font=f_pill, fill=(239, 246, 255))
        px += pw + 20

    draw.line([(x0, 1390), (w - 110, 1390)], fill=(51, 65, 85), width=2)
    draw.text((x0, 1435), "含 Boostcamp 全栈面试实战速查附录", font=f_footer, fill=(148, 163, 184))

    img.save(out_png, format="PNG")


def clean_chapter(filename: str, chapter_title: str) -> str:
    raw = (INTERVIEW_DIR / filename).read_text(encoding="utf-8")
    lines = raw.splitlines()
    out: list[str] = []
    replaced_h1 = False
    for line in lines:
        if not replaced_h1 and line.startswith("# "):
            out.append(f"# {chapter_title}")
            replaced_h1 = True
            continue
        if line.startswith("> ") and any(
            marker in line
            for marker in ("配套自测：", "关联讲义：", "基础盘补充：", "配套讲义：", "写给 class 时代过来的人：")
        ):
            continue
        out.append(line)

    text = "\n".join(out)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+\.md)\)", r"**\1**", text)
    text = re.sub(r"\[([^\]]+)\]\(/quiz/([^)]+)\)", r"`\1`", text)
    return text.strip()


def _tag_local(el: etree._Element) -> str:
    return etree.QName(el).localname


def _make_el(tag: str, cls: str | None = None) -> etree._Element:
    el = etree.Element(f"{{{XHTML_NS}}}{tag}")
    if cls:
        el.set("class", cls)
    return el


def _copy_cell_contents(src: etree._Element, dst: etree._Element) -> None:
    if src.text:
        if len(dst) == 0:
            dst.text = (dst.text or "") + src.text
        else:
            last = dst[-1]
            last.tail = (last.tail or "") + src.text
    for child in src:
        dst.append(copy.deepcopy(child))


def _cell_is_empty(cell: etree._Element) -> bool:
    txt = "".join(cell.itertext()).strip()
    return txt == ""


def _transform_chapter_xhtml(raw_bytes: bytes) -> tuple[bytes, int, int]:
    parser = etree.XMLParser(remove_blank_text=False)
    root = etree.fromstring(raw_bytes, parser=parser)

    # 1. Strip Pandoc inline <style> tags from <head>
    for style_el in list(root.xpath(".//*[local-name()='head']/*[local-name()='style']")):
        style_el.getparent().remove(style_el)

    # 2. Remove Pandoc's empty line-number anchor <a href="#cb..." aria-hidden="true"> inside code blocks
    for a_el in list(root.xpath(".//*[local-name()='pre']//*[local-name()='a']")):
        href = a_el.get("href") or ""
        if href.startswith("#cb") or a_el.get("aria-hidden") == "true":
            parent = a_el.getparent()
            idx = list(parent).index(a_el)
            tail = a_el.tail or ""
            inner = a_el.text or ""
            extra = inner + tail
            if extra:
                if idx == 0:
                    parent.text = (parent.text or "") + extra
                else:
                    prev = parent[idx - 1]
                    prev.tail = (prev.tail or "") + extra
            parent.remove(a_el)

    # 3. Convert wide tables (4+ columns) into mobile cards
    card_count = 0
    for table in list(root.xpath(".//*[local-name()='table']")):
        headers = ["".join(th.itertext()).strip() for th in table.xpath("./*[local-name()='thead']/*[local-name()='tr'][1]/*[local-name()='th']")]
        if len(headers) < 4:
            continue
        rows = table.xpath("./*[local-name()='tbody']/*[local-name()='tr']")
        if not rows:
            continue

        group = _make_el("div", "m-card-group")
        for tr in rows:
            cells = tr.xpath("./*[local-name()='td' or local-name()='th']")
            if not cells:
                continue
            card = _make_el("div", "m-card")
            head = _make_el("div", "m-card-head")
            _copy_cell_contents(cells[0], head)
            card.append(head)

            for i, cell in enumerate(cells[1:], start=1):
                if _cell_is_empty(cell):
                    continue
                row_div = _make_el("div", "m-card-row")
                label_span = _make_el("span", "m-label")
                hdr = headers[i] if i < len(headers) else f"项 {i + 1}"
                label_span.text = f"{hdr}："
                row_div.append(label_span)
                _copy_cell_contents(cell, row_div)
                card.append(row_div)

            group.append(card)
            card_count += 1

        parent = table.getparent()
        parent.replace(table, group)

    # 4. Highlight interview Q&A paragraphs
    qa_count = 0
    qa_re = re.compile(r"^Q\d*\s*[：:]")
    for p_el in root.xpath(".//*[local-name()='p']"):
        if len(p_el) > 0 and _tag_local(p_el[0]) == "strong" and not (p_el.text or "").strip():
            strong_txt = "".join(p_el[0].itertext()).strip()
            if qa_re.match(strong_txt):
                existing = p_el.get("class")
                p_el.set("class", f"{existing} qa-item".strip() if existing else "qa-item")
                qa_count += 1

    # Ensure <div/> or <p/> do not self-close into broken tags, keeping strict XML output
    out_bytes = etree.tostring(root, encoding="utf-8", xml_declaration=True, method="xml")
    return out_bytes, card_count, qa_count


def postprocess_epub(epub_path: Path) -> tuple[int, int]:
    total_cards = 0
    total_qa = 0
    css_bytes = (MOBILE_CSS.rstrip() + "\n").encode("utf-8")

    with zipfile.ZipFile(epub_path, "r") as zin:
        items: list[tuple[str, bytes, int]] = []
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "EPUB/styles/stylesheet1.css":
                data = css_bytes
            elif re.match(r"^EPUB/text/(cover|ch\d+)\.xhtml$", info.filename):
                data, cards, qas = _transform_chapter_xhtml(data)
                total_cards += cards
                total_qa += qas
            items.append((info.filename, data, info.compress_type))

    # Repack ensuring mimetype is first & uncompressed (ZIP_STORED)
    items.sort(key=lambda it: (0 if it[0] == "mimetype" else 1))
    tmp_out = epub_path.with_suffix(".epub.tmp")
    with zipfile.ZipFile(tmp_out, "w") as zout:
        for fname, data, _ctype in items:
            ctype = zipfile.ZIP_STORED if fname == "mimetype" else zipfile.ZIP_DEFLATED
            zinfo = zipfile.ZipInfo(fname)
            zinfo.compress_type = ctype
            zout.writestr(zinfo, data)
    tmp_out.replace(epub_path)
    return total_cards, total_qa


def validate_epub(epub_path: Path) -> None:
    with zipfile.ZipFile(epub_path, "r") as zf:
        names = zf.namelist()
        assert names and names[0] == "mimetype", f"First zip entry must be mimetype, got {names[:3]}"
        assert zf.getinfo("mimetype").compress_type == zipfile.ZIP_STORED, "mimetype must be stored uncompressed"

        css_text = zf.read("EPUB/styles/stylesheet1.css").decode("utf-8")
        assert "rgba(" not in css_text, "stylesheet1.css must not contain rgba()"
        assert "\r\n" not in css_text, "stylesheet1.css must use LF line endings"

        cover_files = [n for n in names if n.startswith("EPUB/media/") and n.endswith((".png", ".jpg", ".jpeg"))]
        assert cover_files and "EPUB/text/cover.xhtml" in names, f"Cover missing from EPUB entries: {names}"

        xml_files = [n for n in names if n.endswith((".xml", ".opf", ".xhtml", ".ncx"))]
        for xf in xml_files:
            doc = etree.fromstring(zf.read(xf))
            if re.match(r"^EPUB/text/(cover|ch\d+)\.xhtml$", xf):
                styles = doc.xpath(".//*[local-name()='style']")
                assert not styles, f"Inline <style> still present in {xf}"

        nav_xml = etree.fromstring(zf.read("EPUB/nav.xhtml"))
        toc_links = [
            "".join(el.itertext()).strip()
            for el in nav_xml.xpath("//*[local-name()='nav'][@*[local-name()='type']='toc']//*[local-name()='a']")
        ]
        print(f"EPUB validated: {len(names)} entries, {len(xml_files)} XML/XHTML files OK, cover={cover_files}")
        print("Top-level TOC items:", toc_links[:10])


def main() -> None:
    parts = [PREFACE.strip()]
    for fname, title in CHAPTERS:
        parts.append(clean_chapter(fname, title))
    combined = "\n\n".join(parts) + "\n"

    with tempfile.TemporaryDirectory(prefix="rn-epub-") as td:
        td_path = Path(td)
        md_file = td_path / "book.md"
        css_file = td_path / "style.css"
        cover_file = td_path / "cover.png"

        md_file.write_text(combined, encoding="utf-8")
        css_file.write_text(MOBILE_CSS.rstrip() + "\n", encoding="utf-8", newline="\n")
        generate_cover(cover_file)

        base_cmd = [
            "pandoc",
            str(md_file),
            "-f",
            "gfm",
            "-t",
            "epub3",
            "--toc",
            "--toc-depth=2",
            "--split-level=1",
            f"--epub-cover-image={cover_file}",
            f"--css={css_file}",
            "--metadata",
            "title=RN 现代技术栈从入门到深入",
            "--metadata",
            "subtitle=TypeScript · React Hooks · Zustand · SWR · Zod",
            "--metadata",
            "author=Study Hub",
            "--metadata",
            "lang=zh-CN",
            "-o",
            str(OUT_EPUB),
        ]
        res = subprocess.run(base_cmd + ["--syntax-highlighting=tango"], capture_output=True, text=True)
        if res.returncode != 0 and "syntax-highlighting" in res.stderr:
            res = subprocess.run(base_cmd + ["--highlight-style=tango"], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"pandoc failed ({res.returncode}):\n{res.stderr}")
        if res.stderr.strip():
            print("pandoc stderr:", res.stderr.strip())

    cards, qas = postprocess_epub(OUT_EPUB)
    print(f"Post-processed EPUB: {cards} mobile table cards, {qas} Q&A blocks")
    validate_epub(OUT_EPUB)
    print(f"Wrote {OUT_EPUB} ({OUT_EPUB.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
