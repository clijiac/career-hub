"""数据层: 从源 md 表格/目录提取定制页所需的结构化数据。

模块表 = roadmap 模块表 + progress-checklist 掌握标准表 + modules.meta.json
阶段/旗标 + 练习映射 + 讲义文件映射, 四源合成--同原 build.mjs。
"""
import json
import re
from pathlib import Path

from .corpus import QUIZ_DIR, ROOT, _cache, all_md, meta
from .render import page_title


def read_lines(rel):
    return (ROOT / rel).read_text(encoding="utf8").splitlines()


def parse_tables(lines):
    tables, cur = [], []
    for line in lines:
        if re.match(r"^\s*\|.*\|\s*$", line):
            cur.append(line)
        else:
            if cur:
                tables.append(cur)
            cur = []
    if cur:
        tables.append(cur)
    return [
        [[c.strip() for c in re.split(r"(?<!\\)\|",
            re.sub(r"^\s*\|", "", re.sub(r"\|\s*$", "", r)))]
         for r in rows if not re.match(r"^\s*\|[\s:|-]+\|\s*$", r)]
        for rows in tables]


_CELL_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")


def cell_text(c):
    return re.sub(r"[*`]", "", re.sub(r"<br\s*/?>", " ",
                  _CELL_LINK.sub(r"\1", c))).strip()


def cell_links(c):
    return [{"label": m.group(1), "url": m.group(2)} for m in _CELL_LINK.finditer(c)]


def cell_codes(c):
    return re.findall(r"`([^`]+)`", c)


def note_file_map():
    out = {}
    for r in all_md():
        m = re.match(r"^02-notes/(\d+)-[^/]+\.md$", r)
        if m:
            out[int(m.group(1))] = r
    return out


def countable_modules():
    """参与「掌握进度」统计的模块编号 (modules.meta.json 里 countable=true 的阶段)。"""
    return sorted({n for p in meta().get("phases", [])
                   if p.get("countable") for n in p.get("modules", [])})


def quizzes():
    all_md()  # 触发指纹检查; quiz json 变化会清掉 _cache["quizzes"]
    if _cache["quizzes"] is not None:
        return _cache["quizzes"]
    out = []
    if QUIZ_DIR.is_dir():
        for f in sorted(QUIZ_DIR.glob("*.json")):
            out.append(json.loads(f.read_text(encoding="utf8")))
    _cache["quizzes"] = out
    return out


def modules_map():
    """模块表: roadmap 模块表 + checklist 掌握标准 + meta() 阶段/旗标 + 练习映射"""
    if _cache["modules"] is not None:
        return _cache["modules"]
    mods = {}
    tables = parse_tables(read_lines("00-original-post/06-zero-to-agent-roadmap.md"))
    mod_t = next((t for t in tables
                  if t[0] and re.match(r"^#?$", t[0][0].replace(" ", "")) and "重点说明" in t[0]),
                 next((t for t in tables if t[0] and len(t[0]) >= 4 and t[0][1] == "模块"), None))
    if mod_t:
        for row in mod_t[1:]:
            n = int(row[0]) if row[0].strip().isdigit() else 0
            if not n:
                continue
            mods[n] = {"n": n, "title": cell_text(row[1]), "focus": row[2],
                       "materials_md": row[3] if len(row) > 3 else ""}
    ck_t = next((t for t in parse_tables(read_lines("05-tracking/progress-checklist.md"))
                 if t[0] and "掌握标准" in t[0]), None)
    if ck_t:
        for row in ck_t[1:]:
            n = int(row[0]) if row[0].strip().isdigit() else 0
            if not n or n not in mods:
                continue
            mods[n]["practice"] = row[3]
            mods[n]["standard"] = row[4]
            mods[n]["phase_label"] = cell_text(row[2])
    mm = meta()
    for p in mm["phases"]:
        for n in p["modules"]:
            m = mods.setdefault(n, {"n": n, "title": "", "focus": "", "materials_md": ""})
            m["phase"] = p["id"]
            m["phase_color"] = p["color"]
            m["phase_name"] = p["name"]
    for k, f in mm["moduleFlags"].items():
        mods.setdefault(int(k), {"n": int(k)}).update(f)
    for pr, ms in mm["practiceToModules"].items():
        for m in ms:
            mods.setdefault(m, {"n": m}).setdefault("practices", []).append(pr)
    nf = note_file_map()
    for m in mods.values():
        m["note_rel"] = nf.get(m["n"])
        if not m.get("title") and m["note_rel"]:
            m["title"] = re.sub(r"^\d+\s*·\s*", "", page_title(m["note_rel"]))
    _cache["modules"] = mods
    return mods
