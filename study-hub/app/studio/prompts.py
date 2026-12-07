"""AI-first Content Studio 提示词工厂。

生成可复制给大模型的中文提示词；提示词内嵌当前语料的 track、算法章节与主题清单，
并约束模型输出可校验/可导入的 ContentBundle v1。
"""
import json
import sqlite3
from pathlib import Path

from ..config import AGENT_ROOT, DATA, ROOT as STUDY_ROOT
from ..learn.themes import THEMES
from .validator import resolve_target

PROMPT_KINDS = {
    "interview_pack": {
        "title": "岗位面试备战包",
        "description": "一份 11-interview 讲义 + 一套 06-quiz 自测 + tracks.json 注册",
    },
    "quiz_only": {
        "title": "单套选择题自测",
        "description": "基于既有讲义或给定资料生成 06-quiz JSON，可挂到已有面试 track",
    },
    "note_module": {
        "title": "学习讲义/模块笔记",
        "description": "生成 02-notes 或 09-general 下的 Markdown 讲义，可合并模块元数据",
    },
    "algo_problem": {
        "title": "算法判题新题",
        "description": "生成 meta.json/cases.json/三语言 starter 的 08-algorithm 判题目录",
    },
    "article_summary": {
        "title": "文章精读摘要",
        "description": "把文章资料转成结构化中文精读 Markdown，并可登记到 MANIFEST",
    },
}
PROMPT_KIND_ORDER = tuple(PROMPT_KINDS)
WATCH_DB = DATA / "watch.db"
RESUME_JSON = STUDY_ROOT.parent / "resume.json"


def existing_tracks(root=AGENT_ROOT):
    path = Path(root) / "11-interview" / "tracks.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    return sorted(data) if isinstance(data, dict) else []


def _first_heading(path):
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[:80]:
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return ""


def algorithm_chapters(root=AGENT_ROOT):
    base = Path(root) / "08-algorithm"
    meta_names = []
    problems = base / "problems"
    if problems.is_dir():
        for f in sorted(problems.glob("*/meta.json")):
            try:
                chapter = json.loads(f.read_text(encoding="utf-8")).get("chapter")
            except Exception:
                continue
            if chapter and chapter not in meta_names:
                meta_names.append(chapter)
    out = []
    for f in sorted(base.glob("[0-9][0-9]-*.md")) if base.is_dir() else []:
        title = _first_heading(f)
        prefix = f.stem[:2]
        meta_name = next((c for c in meta_names if c.startswith(prefix + " ")), "")
        out.append({"slug": f.stem, "title": title, "meta_name": meta_name, "path": f"08-algorithm/{f.name}"})
    for chapter in meta_names:
        if not any(c.get("meta_name") == chapter for c in out):
            out.append({"slug": "", "title": chapter, "meta_name": chapter, "path": ""})
    return out


def _facts(root):
    tracks = existing_tracks(root)
    chapters = algorithm_chapters(root)
    chapter_text = "、".join(
        f"{c['slug']}（{c['title'] or c['slug']}" + (f"；meta.chapter={c['meta_name']}" if c.get("meta_name") else "") + ")"
        for c in chapters
    ) or "（当前语料未找到算法章节）"
    return {
        "tracks": tracks,
        "tracks_text": "、".join(tracks) or "（当前语料暂无面试 track）",
        "chapters": chapters,
        "chapters_text": chapter_text,
        "themes_text": "、".join(THEMES),
    }


def _skeleton(kind):
    quiz = {
        "id": "<quiz-id>",
        "theme": "interview",
        "module": "<显示名>",
        "note": "docs/11-interview/<slug>-prep.html",
        "questions": [
            {
                "q": "<题干>",
                "options": ["<选项A>", "<选项B>", "<选项C>", "<选项D>"],
                "answer": 0,
                "explain": "<为什么选它，以及陷阱是什么>",
                "ref": "",
            }
        ],
    }
    if kind == "interview_pack":
        return {
            "version": 1,
            "kind": "interview_pack",
            "files": [
                {"path": "11-interview/<slug>-prep.md", "mode": "upsert", "content": "# <标题>\n\n<Markdown 讲义>"},
                {"path": "06-quiz/<slug>.json", "mode": "upsert", "content": quiz},
            ],
            "register": {
                "track": {
                    "<slug>": {
                        "theme": "interview",
                        "status": "active",
                        "outDir": "out/<slug>/",
                        "docs": [{"badge": "主", "path": "11-interview/<slug>-prep.md", "desc": "<一句话说明>"}],
                        "quizzes": ["<quiz-id>"],
                    }
                }
            },
        }
    if kind == "quiz_only":
        return {
            "version": 1,
            "kind": "quiz_only",
            "files": [{"path": "06-quiz/<quiz-id>.json", "mode": "upsert", "content": quiz}],
            "register": {"quiz_track": {"track": "<已有track-slug>", "quizzes": ["<quiz-id>"]}},
        }
    if kind == "note_module":
        return {
            "version": 1,
            "kind": "note_module",
            "files": [{"path": "02-notes/<NN>-<slug>.md", "mode": "upsert", "content": "# <标题>\n\n<Markdown 讲义>"}],
            "register": {
                "module_meta": {
                    "moduleFlags": {"<模块号>": {"core": True, "freq": "高频"}},
                    "practiceToModules": {"<04-practice目录slug>": [0]},
                }
            },
        }
    if kind == "algo_problem":
        return {
            "version": 1,
            "kind": "algo_problem",
            "files": [
                {
                    "path": "08-algorithm/problems/<NNN-slug>/meta.json",
                    "mode": "upsert",
                    "content": {
                        "id": "<NNN-slug>",
                        "title": "<题名>",
                        "difficulty": "E|M|H",
                        "chapter": "<现有meta.chapter，如 03 哈希表>",
                        "lc": 0,
                        "url": "<LeetCode链接或空字符串>",
                        "hot": False,
                        "langs": ["python", "javascript", "typescript"],
                        "fn": "<函数名>",
                    },
                },
                {
                    "path": "08-algorithm/problems/<NNN-slug>/cases.json",
                    "mode": "upsert",
                    "content": {"tests": [{"name": "sample", "fn": "<函数名>", "args": [], "expect": None, "mode": "eq"}]},
                },
                {"path": "08-algorithm/problems/<NNN-slug>/starter.py", "mode": "upsert", "content": "def <函数名>():\n    pass\n"},
                {"path": "08-algorithm/problems/<NNN-slug>/starter.js", "mode": "upsert", "content": "export function <函数名>() {\n}\n"},
                {"path": "08-algorithm/problems/<NNN-slug>/starter.ts", "mode": "upsert", "content": "export function <函数名>() {\n}\n"},
            ],
        }
    return {
        "version": 1,
        "kind": "article_summary",
        "files": [{"path": "03-materials/articles/<slug>/index.md", "mode": "upsert", "content": "---\ntitle: <标题>\nsource_url: <来源URL>\n---\n\n# <标题>\n\n<中文精读摘要>"}],
        "register": {
            "manifest": {
                "name": "<slug>",
                "source_url": "<来源URL>",
                "path": "articles/<slug>",
                "status": "✅",
                "size": "—",
                "note": "AI 精读摘要",
            }
        },
    }


def _schema_block(kind, facts):
    skeleton = json.dumps(_skeleton(kind), ensure_ascii=False, indent=2)
    return f"""## ContentBundle v1 输出契约（必须逐条满足）

只输出一个 JSON 对象；不要输出解释文字。可以用 ```json 围栏，但不要夹带第二个 JSON。

```json
{skeleton}
```

硬校验规则：
1. `version` 必须是数字 `1`；`kind` 必须精确为 `{kind}`；`files` 必须是非空数组。
2. 每个 file 必须有 `path` / `mode` / `content`；`mode` 用 `upsert`。
3. `path` 必须是语料根内 POSIX 相对路径，禁止 `..`、绝对路径、`.git/`、`.venv/`、`.pydeps/`、`node_modules/`。
4. `.json` 文件的 `content` 必须是 JSON object/array（不是 JSON 字符串）；导入器会统一 pretty-print。
5. quiz JSON 必填 `id/module/note/questions`；`id` 非空且建议等于文件名 stem；`theme` 只能取：{facts['themes_text']}；每题 `answer` 是 0-based index，必须满足 `0 <= answer < len(options)`。
6. quiz 的 `note` 必须指向真实存在或同一 bundle 内创建的 Markdown，可写 `docs/<相对路径去掉.md>.html` 或直接写 `<相对路径>.md`。
7. `register.track` 使用 `{{<track-slug>: {{theme,status,outDir,docs,quizzes}}}}`；`theme` 必须合法，`docs[].path` 与 `quizzes[]` 必须存在于磁盘或同一 bundle。
8. `register.quiz_track` 可写 `\"<已有track-slug>\"` 或 `{{\"track\":\"<已有track-slug>\",\"quizzes\":[...]}}`。
9. 算法题目录名必须等于 `meta.json` 的 `id`；`cases.json.tests` 必须是非空数组；`meta.langs` 要与 starter 文件语言一致。
10. 不要编造已存在文件；如需引用现有 track，只能从下面清单选择。

当前语料事实：
- 已有面试 track：{facts['tracks_text']}
- 已有算法章节：{facts['chapters_text']}
- 合法主题：{facts['themes_text']}
"""


def read_context_doc(root, context_doc, limit=6000):
    """安全读取语料内参考文档，返回 (snippet, warning)。"""
    if not context_doc:
        return "", None
    target, norm, err = resolve_target(root, context_doc)
    if err:
        return "", f"context_doc 被拒绝：{err}"
    if not target.is_file():
        return "", f"context_doc 不存在：{norm}"
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return "", f"context_doc 读取失败：{e}"
    suffix = "\n\n[……资料已截断]" if len(text) > limit else ""
    return text[:limit] + suffix, None


def load_job(job_k):
    """按 jobs.k 读取岗位 title/company/description。"""
    if not job_k:
        return None, None
    if not WATCH_DB.is_file():
        return None, f"watch.db 不存在：{WATCH_DB}"
    try:
        con = sqlite3.connect(WATCH_DB, timeout=3)
        con.row_factory = sqlite3.Row
        try:
            row = con.execute(
                "SELECT k,title,company,location,salary,url,description FROM jobs WHERE k=?",
                (job_k,),
            ).fetchone()
        finally:
            con.close()
    except sqlite3.Error as e:
        return None, f"watch.db 读取失败：{e}"
    if not row:
        return None, f"岗位 k 未找到：{job_k}"
    return dict(row), None


def skills_summary(limit=1800):
    """从仓库根 resume.json 提取技能摘要（不暴露联系方式等无关字段）。"""
    try:
        data = json.loads(RESUME_JSON.read_text(encoding="utf-8"))
    except Exception as e:
        return "", f"resume.json 技能摘要读取失败：{e}"
    parts = []
    label = ((data.get("basics") or {}).get("label") or "").strip()
    if label:
        parts.append(f"定位：{label}")
    for group in data.get("skills") or []:
        name = group.get("name") or "技能"
        keywords = "；".join((group.get("keywords") or [])[:5])
        if keywords:
            parts.append(f"{name}：{keywords}")
    text = "\n".join(parts)
    return text[:limit] + ("\n[……技能摘要已截断]" if len(text) > limit else ""), None


def _context_sections(context_doc=None, job_k=None, root=AGENT_ROOT):
    warnings = []
    sections = []
    snippet, warn = read_context_doc(root, context_doc)
    if warn:
        warnings.append(warn)
    if snippet:
        sections.append(f"## 参考文档节选（来自 `{context_doc}`，最多 6000 字符）\n\n{snippet}")

    job, warn = load_job(job_k)
    if warn:
        warnings.append(warn)
    if job:
        desc = (job.get("description") or "")[:4500]
        sections.append(
            "## 目标岗位 JD\n\n"
            f"- 公司：{job.get('company') or '未知'}\n"
            f"- 标题：{job.get('title') or '未知'}\n"
            f"- 地点/薪资：{job.get('location') or '—'} / {job.get('salary') or '—'}\n"
            f"- 链接：{job.get('url') or '—'}\n\n"
            f"```text\n{desc}\n```"
        )
        skills, warn = skills_summary()
        if warn:
            warnings.append(warn)
        if skills:
            sections.append(f"## 候选人技能摘要（来自 resume.json）\n\n{skills}")
    return "\n\n".join(sections), warnings, job


def _mission(kind):
    return {
        "interview_pack": """## 任务

为目标岗位生成一套可直接导入 study-hub 的面试备战包：
- `11-interview/<slug>-prep.md`：中文实战讲义，聚焦 JD 真实考点、系统设计取舍、行为面试故事桥、候选人经验翻译话术；不要写空泛百科。
- `06-quiz/<slug>.json`：12-16 道高质量四选一，覆盖高频概念、取舍判断、陷阱识别和面试策略；解析要具体，能反哺讲义。
- `register.track`：注册新 track，theme 通常用 `interview`（RN 岗位才用 `rn`）。
- slug 用短小英文 kebab-case；quiz id 建议与 slug 相同。
""",
        "quiz_only": """## 任务

基于指定讲义/参考资料生成一套可直接导入的选择题自测：
- 12-16 道四选一，题干具体，选项必须有迷惑性但不能有歧义。
- 每题写清 `explain`：为什么正确、错误选项典型误区是什么。
- `note` 必须指回来源讲义；如果资料属于某个既有面试 track，`register.quiz_track` 使用已有 slug。
""",
        "note_module": """## 任务

生成一篇中文学习讲义/模块笔记：
- 面向有 10 年后端/全栈经验、正在转 AI Agent 的工程师，少讲常识，多讲工程判断、坑和迁移桥。
- 结构建议：学习目标 → 核心心智模型 → 分节深入 → 最小实践 → 面试/实战话术 → 自测清单。
- 若需要更新模块元数据，使用 `register.module_meta`；不要修改与你任务无关的映射。
""",
        "algo_problem": """## 任务

生成一道新的站内算法判题题：
- 选题必须落入当前已有算法章节之一，难度与题型匹配。
- `cases.json` 至少 6 组测试，覆盖样例、边界、性能压力；所有测试的 `fn` 与 `meta.fn` 完全一致。
- starter.py/js/ts 只给函数签名与必要类型提示，不泄露答案。
- `meta.id` 必须等于目录名；`langs` 必须正好对应三个 starter。
""",
        "article_summary": """## 任务

把输入文章整理成中文精读摘要 Markdown：
- 不是逐段翻译：提炼核心论点、架构/流程、关键术语、可执行 takeaway、与 Agent 学习主线的关系。
- 保留必要原文术语与来源链接；不确定处明确标注，不编造。
- frontmatter 至少含 `title/source_url`；如资料值得入库，填写 `register.manifest`。
""",
    }[kind]


def _render_prompt(kind, root, context=""):
    facts = _facts(root)
    parts = [
        f"# {PROMPT_KINDS[kind]['title']}生成任务",
        _mission(kind).strip(),
        _schema_block(kind, facts).strip(),
    ]
    if context:
        parts.append(context)
    parts.append(
        "## 最后检查\n\n"
        "输出前逐项自检 ContentBundle v1 硬校验规则；尤其检查路径、quiz answer 下标、note 目标、track/theme、算法 meta.id 与 cases.tests。"
    )
    return "\n\n".join(parts) + "\n"


def render_prompt(kind, context_doc=None, job_k=None, root=AGENT_ROOT):
    """渲染单个提示词模板，返回 (prompt_text, warnings)。"""
    if kind not in PROMPT_KINDS:
        raise ValueError(f"unknown prompt kind: {kind}")
    root = Path(root).resolve()
    context, warnings, _job = _context_sections(context_doc=context_doc, job_k=job_k, root=root)
    return _render_prompt(kind, root, context), warnings


def generate_prompt(kind, context_doc=None, job_k=None, root=AGENT_ROOT):
    """生成单个提示词并返回结构化元数据。"""
    if kind not in PROMPT_KINDS:
        raise ValueError(f"unknown prompt kind: {kind}")
    root = Path(root).resolve()
    context, warnings, job = _context_sections(context_doc=context_doc, job_k=job_k, root=root)
    return {
        "ok": True,
        "kind": kind,
        "title": PROMPT_KINDS[kind]["title"],
        "prompt": _render_prompt(kind, root, context),
        "warnings": warnings,
        "context_doc": context_doc or None,
        "job": ({k: job.get(k) for k in ("k", "title", "company")} if job else None),
    }


def prompt_templates(root=AGENT_ROOT):
    """五类模板全集：{kind: prompt_text}。"""
    return {kind: render_prompt(kind, root=root)[0] for kind in PROMPT_KIND_ORDER}


def prompt_metadata(root=AGENT_ROOT):
    facts = _facts(root)
    return {
        "kinds": [{"id": k, **PROMPT_KINDS[k]} for k in PROMPT_KIND_ORDER],
        "tracks": facts["tracks"],
        "algorithm_chapters": facts["chapters"],
        "themes": list(THEMES),
    }
