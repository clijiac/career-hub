"""JD 跟踪双轨 AI: 提示词工厂 + 输出解析 + 回写导入。

三轨任务:
  study_pack      生成 11-interview/<slug>-prep.md + 06-quiz/<slug>.json 的
                  ContentBundle v1 (interview_pack), 走 studio.importer 落盘
  mock_questions  生成模拟面试题 JSON → job_mock_questions
  research        联网调研面经 → job_artifacts(kind='research')

AI 输出回写: POST /api/track/ai/import 或面板粘贴框 → import_track_ai_output。
"""
import json
import re
from datetime import datetime
from pathlib import Path

from ..config import AGENT_ROOT, ROOT
from ..studio.importer import import_bundle
from ..studio.prompts import _facts, _mission, _schema_block, skills_summary
from ..studio.validator import parse_raw_input, strip_outer_fence
from .db import con
from . import out_bridge

TASK_KINDS = ("study_pack", "mock_questions", "research")

_TASK_TITLES = {
    "study_pack": "岗位面试备战包",
    "mock_questions": "模拟面试题",
    "research": "公司面经调研",
}

IMPORT_URL = "http://localhost:8788/api/track/ai/import"


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug[:48] or "job"


# ---------------- 上下文装配 ----------------

def _load_job_and_tracking(job_k):
    c = con()
    try:
        job = c.execute(
            "SELECT k,title,company,location,salary,url,source,description,status "
            "FROM jobs WHERE k=?", (job_k,)).fetchone()
        tracking = c.execute(
            "SELECT * FROM job_tracking WHERE k=?", (job_k,)).fetchone()
        emails = c.execute(
            "SELECT direction,sent_at,sender,recipient,subject,summary,body "
            "FROM job_emails WHERE job_k=? ORDER BY sent_at DESC, id DESC LIMIT 5",
            (job_k,)).fetchall()
        schedules = c.execute(
            "SELECT kind,title,start_at,timezone,location_or_link,interviewer,status "
            "FROM job_schedules WHERE job_k=? AND status='upcoming' "
            "ORDER BY start_at LIMIT 5", (job_k,)).fetchall()
    finally:
        c.close()
    return (dict(job) if job else None,
            dict(tracking) if tracking else {},
            [dict(r) for r in emails],
            [dict(r) for r in schedules])


def _jd_zh_excerpt(out_dir, out_root=None, limit=3000):
    """绑定的 out/<slug>/ 里优先读 jd-zh 类文件, 没有就 jd.md 摘要。"""
    info = out_bridge.inspect_out_dir(out_dir, out_root=out_root)
    if not info["exists"]:
        return "", ""
    pick = next((f["name"] for f in info["files"] if f["kind"] == "jd_zh"), None)
    if pick is None:
        pick = next((f["name"] for f in info["files"] if f["kind"] == "jd"), None)
    if not pick:
        return "", ""
    target, err = out_bridge.resolve_out_file(out_dir, pick, out_root=out_root)
    if err or target is None:
        return "", ""
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "", ""
    suffix = "\n\n[……JD 翻译已截断]" if len(text) > limit else ""
    return pick, text[:limit] + suffix


def _context_sections(job, tracking, emails, schedules, custom_focus):
    sections = []
    desc = (job.get("description") or "")[:4500]
    sections.append(
        "## 目标岗位 JD\n\n"
        f"- 公司：{job.get('company') or '未知'}\n"
        f"- 标题：{job.get('title') or '未知'}\n"
        f"- 地点/薪资：{job.get('location') or '—'} / {job.get('salary') or '—'}\n"
        f"- 链接：{job.get('url') or '—'}\n"
        f"- 当前状态：{job.get('status') or '未处理'}\n\n"
        f"```text\n{desc}\n```")

    skills, warn = skills_summary()
    if skills:
        sections.append(f"## 候选人技能摘要（来自 resume.json）\n\n{skills}")

    track_lines = []
    if tracking.get("round_label"):
        track_lines.append(f"- 当前轮次：{tracking['round_label']}")
    if tracking.get("next_action"):
        nxt = tracking["next_action"]
        if tracking.get("next_action_at"):
            nxt += f"（{tracking['next_action_at']}）"
        track_lines.append(f"- 下一步：{nxt}")
    for key, label in (("channel", "渠道"), ("hr_name", "HR"),
                       ("expected_salary", "期望薪资"), ("offered_salary", "开出薪资")):
        if tracking.get(key):
            track_lines.append(f"- {label}：{tracking[key]}")
    if track_lines:
        sections.append("## 求职跟进状态\n\n" + "\n".join(track_lines))

    if schedules:
        rows = "\n".join(
            f"- {s['start_at']} [{s['kind']}] {s['title']}"
            + (f" · {s['interviewer']}" if s.get("interviewer") else "")
            for s in schedules)
        sections.append("## 即将到来的日程\n\n" + rows)

    if emails:
        rows = []
        for e in emails:
            direction = "发出" if e["direction"] == "outbound" else "收到"
            snippet = (e.get("summary") or e.get("body") or "")[:300]
            rows.append(f"- [{e['sent_at'] or '未定时间'}] {direction} · {e['subject']}\n"
                        f"  {snippet}")
        sections.append("## 最近往来邮件（最多 5 封）\n\n" + "\n".join(rows))

    out_dir = tracking.get("out_dir") or out_bridge.guess_out_dir(
        job.get("company"), job.get("title"))
    if out_dir:
        name, excerpt = _jd_zh_excerpt(out_dir)
        if excerpt:
            sections.append(f"## 已沉淀 JD 中文稿节选（out/{out_dir}/{name}）\n\n{excerpt}")

    if custom_focus:
        sections.append(f"## 用户指定关注点\n\n{custom_focus.strip()}")
    return sections, out_dir


def _writeback_note(task_kind):
    return (
        "## 输出回写\n\n"
        "完成后把上面的 JSON 原样交回：\n"
        f"- 面板粘贴：岗位跟踪 → AI 输出粘贴框（kind=`{task_kind}`）；或\n"
        f"- `POST {IMPORT_URL}`，body：`{{\"k\": \"<job_k>\", \"kind\": \"{task_kind}\", \"raw_text\": \"<你的完整输出>\"}}`。\n"
        "只输出 JSON 本体（可用 ```json 围栏），不要写解释文字。")


def _study_pack_prompt(job, sections, out_dir, agent_root):
    facts = _facts(Path(agent_root or AGENT_ROOT))
    slug_hint = out_dir or _slugify(job.get("company") or job.get("title"))
    parts = [
        "# 岗位面试备战包生成任务",
        _mission("interview_pack").strip(),
        f"建议 slug：`{_slugify(slug_hint)}`（如与已有 track 冲突可微调）。",
        _schema_block("interview_pack", facts).strip(),
        *sections,
        _writeback_note("study_pack"),
    ]
    return "\n\n".join(parts) + "\n"


def _mock_questions_prompt(job, sections):
    skeleton = json.dumps({
        "version": 1,
        "kind": "mock_questions",
        "focus": "<本轮重点方向，可空>",
        "questions": [{
            "category": "technical|system_design|behavioral|project|hr",
            "difficulty": "E|M|H",
            "question": "<面试官会问的原话>",
            "intent": "<这题在考察什么>",
            "reference_answer": "<要点式参考答案，中文>",
            "follow_ups": ["<可能的追问>"],
        }],
    }, ensure_ascii=False, indent=2)
    contract = f"""## 输出契约（必须逐条满足）

只输出一个 JSON 对象；可用 ```json 围栏，不要夹带第二个 JSON。

```json
{skeleton}
```

硬校验规则：
1. `version` 是数字 1；`kind` 精确为 `mock_questions`。
2. `questions` 是 10-15 条非空数组；`question` 非空且互相不重复。
3. `category` 只能取 technical/system_design/behavioral/project/hr；`difficulty` 取 E/M/H。
4. `follow_ups` 是数组（可为空）；`intent`/`reference_answer` 用中文要点。
5. 题目要贴着 JD 与候选人技能缺口出，不写通用题库水题；系统设计题给出取舍维度。"""
    parts = [
        "# 模拟面试题生成任务",
        "## 任务\n\n针对下面的岗位生成 10-15 道高仿真模拟面试题，混合技术深挖、系统设计取舍、项目复盘追问与 HR 常规题。",
        contract,
        *sections,
        _writeback_note("mock_questions"),
    ]
    return "\n\n".join(parts) + "\n"


def _research_prompt(job, sections):
    skeleton = json.dumps({
        "version": 1,
        "kind": "interview_research",
        "company_profile": "<一段公司画像：业务/规模/技术栈>",
        "confidence": "high|medium|low",
        "interview_process": [{"round": "第N轮", "duration": "<时长>", "format": "<形式>", "focus": "<考察点>"}],
        "experiences": [{"source_name": "<来源名>", "url": "<原文链接>", "date": "<日期或空>", "role": "<岗位或空>",
                         "summary": "<面经要点>", "questions": ["<提到的真题>"]}],
        "common_questions": ["<高频题>"],
        "pitfalls_and_tips": ["<坑与提示>"],
        "report_md": "# <公司>面经调研\n\n<完整 Markdown 调研报告>",
    }, ensure_ascii=False, indent=2)
    contract = f"""## 调研要求与输出契约

你必须联网检索以下至少 4 类来源的真实面经/流程信息：
- Glassdoor / Blind / Levels.fyi / Reddit / Hacker News
- 一亩三分地 / 牛客网 / 知乎 / 掘金
- 公司官方技术博客 / engineering blog / GitHub org
- 面试官或 HR 公开分享（LinkedIn/即刻/博客）

纪律：
- **禁止编造 URL 与来源**——找不到就如实写 `confidence: "low"` 并在 report_md 里说明检索过什么；
- 每条 experience 必须给 `source_name` 与真实可访问的 `url`；
- 所有信息标注时间，超过 2 年的面经注明可能过时。

只输出一个 JSON 对象；可用 ```json 围栏。

```json
{skeleton}
```

硬校验规则：
1. `version` 是数字 1；`kind` 精确为 `interview_research`；`confidence` 三选一。
2. `experiences`/`interview_process`/`common_questions`/`pitfalls_and_tips` 均为数组。
3. `report_md` 是完整 Markdown 报告（含来源清单），供存为学习资料。"""
    parts = [
        "# 公司面经调研任务",
        "## 任务\n\n针对下面的公司与岗位做联网调研：面试流程、真实面经、高频题、薪资带宽与坑点。",
        contract,
        *sections,
        _writeback_note("research"),
    ]
    return "\n\n".join(parts) + "\n"


def build_track_prompt(job_k, task_kind, *, custom_focus="", agent_root=None) -> dict:
    """装配三轨任务提示词。返回 {ok, kind, title, prompt, warnings, job, out_dir}。"""
    if task_kind not in TASK_KINDS:
        return {"ok": False, "error": f"unknown task kind: {task_kind}"}
    job, tracking, emails, schedules = _load_job_and_tracking(job_k)
    if not job:
        return {"ok": False, "error": f"岗位不存在: {job_k}"}
    agent_root = agent_root or AGENT_ROOT
    sections, out_dir = _context_sections(job, tracking, emails, schedules,
                                          custom_focus)
    if task_kind == "study_pack":
        prompt = _study_pack_prompt(job, sections, out_dir, agent_root)
    elif task_kind == "mock_questions":
        prompt = _mock_questions_prompt(job, sections)
    else:
        prompt = _research_prompt(job, sections)
    return {
        "ok": True,
        "kind": task_kind,
        "title": _TASK_TITLES[task_kind],
        "prompt": prompt,
        "warnings": [],
        "job": {k: job.get(k) for k in ("k", "title", "company")},
        "out_dir": out_dir or "",
    }


# ---------------- JSON 抽取 ----------------

def _balanced_json_candidates(text):
    """扫描最外层 {...} 平衡块 (尊重 JSON 字符串与转义)。"""
    candidates = []
    depth, in_str, esc, start = 0, False, False, -1
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth:
                depth -= 1
                if depth == 0 and start >= 0:
                    candidates.append(text[start:i + 1])
                    start = -1
    return candidates


def extract_json_payload(raw_text: str) -> dict:
    """三层解析 AI 输出 → dict；失败抛 ValueError。"""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("empty input")
    # 1) 去掉最外层围栏后直接 loads
    try:
        data = json.loads(strip_outer_fence(text))
        if isinstance(data, dict):
            return data
    except (ValueError, TypeError):
        pass
    # 2) 围栏代码块, 最后一个往前找
    blocks = re.findall(r"```[A-Za-z0-9_-]*[ \t]*\r?\n([\s\S]*?)```", text)
    for block in reversed(blocks):
        try:
            data = json.loads(block.strip())
            if isinstance(data, dict):
                return data
        except (ValueError, TypeError):
            continue
    # 3) 平衡大括号扫描
    for cand in _balanced_json_candidates(text):
        try:
            data = json.loads(cand)
            if isinstance(data, dict):
                return data
        except (ValueError, TypeError):
            continue
    raise ValueError("no JSON object found in AI output")


# ---------------- 输出回写导入 ----------------

def _add_event(c, job_k, event_type, title, body=""):
    c.execute(
        "INSERT INTO job_events(job_k,event_type,title,body,event_at,created_at) "
        "VALUES(?,?,?,?,?,?)",
        (job_k, event_type, title, body, _now(), _now()))


def _ensure_tracking_row(c, job_k):
    c.execute(
        "INSERT OR IGNORE INTO job_tracking(k,tracked,created_at,updated_at) "
        "VALUES(?,0,?,?)", (job_k, _now(), _now()))


def _learn_url_for(path, payload=None):
    if path.endswith(".md"):
        return "/docs/" + path[:-3] + ".html"
    if path.startswith("06-quiz/") and path.endswith(".json"):
        qid = (payload or {}).get("id") if isinstance(payload, dict) else None
        return f"/quiz/{qid or Path(path).stem}.html"
    return ""


def _import_study_pack(c, job_k, raw_text, agent_root):
    try:
        bundle = parse_raw_input(raw_text)
    except ValueError:
        bundle = extract_json_payload(raw_text)
    if not isinstance(bundle, dict) or not isinstance(bundle.get("files"), list):
        return {"ok": False, "error": "study_pack 输出不是 ContentBundle v1"}
    result = import_bundle(bundle, root=agent_root or AGENT_ROOT)
    if not result.get("ok"):
        return {"ok": False, "error": "; ".join(result.get("errors") or ["import failed"]),
                "result": result}

    now = _now()
    slug = ""
    register = bundle.get("register") or {}
    track_map = register.get("track")
    if isinstance(track_map, dict) and track_map:
        slug = next(iter(track_map))
    records = []
    try:
        from ..studio.validator import normalize_files
        records, _ = normalize_files(bundle, agent_root or AGENT_ROOT)
    except Exception:
        records = []
    payload_by_path = {r["path"]: r.get("payload") for r in records}
    for path in result.get("written_files") or []:
        if path.startswith("11-interview/") and path.endswith(".md"):
            kind, title = "study_doc", Path(path).stem
        elif path.startswith("06-quiz/"):
            kind, title = "study_quiz", Path(path).stem
        else:
            continue
        c.execute(
            "INSERT INTO job_artifacts(job_k,kind,title,summary,content_md,meta_json,"
            "file_path,learn_url,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (job_k, kind, title, "AI 备战包产物", "",
             json.dumps({"written": True}, ensure_ascii=False), path,
             _learn_url_for(path, payload_by_path.get(path)), now, now))
        if not slug and path.startswith("11-interview/"):
            slug = Path(path).stem.replace("-prep", "")
    if slug:
        _ensure_tracking_row(c, job_k)
        c.execute("UPDATE job_tracking SET track_slug=?, updated_at=? WHERE k=?",
                  (slug, now, job_k))
    _add_event(c, job_k, "ai_gen", f"备战包已导入 ({slug or 'no-track'})",
               "; ".join(result.get("written_files") or []))
    return {"ok": True, "kind": "study_pack", "slug": slug,
            "written_files": result.get("written_files") or [],
            "links": result.get("links") or []}


def _norm_q(text):
    return re.sub(r"\s+", "", (text or "").lower())


def _import_mock_questions(c, job_k, raw_text, source="ai"):
    payload = extract_json_payload(raw_text)
    questions = payload.get("questions")
    if not isinstance(questions, list) or not questions:
        return {"ok": False, "error": "mock_questions 输出缺少 questions 数组"}
    existing = {_norm_q(r[0]) for r in c.execute(
        "SELECT question FROM job_mock_questions WHERE job_k=?", (job_k,)).fetchall()}
    now = _now()
    added, skipped = [], 0
    for q in questions:
        if not isinstance(q, dict):
            continue
        text = (q.get("question") or "").strip()
        if not text or _norm_q(text) in existing:
            skipped += 1
            continue
        category = q.get("category") or "technical"
        difficulty = (q.get("difficulty") or "M").upper()[:1] or "M"
        follow_ups = q.get("follow_ups")
        if not isinstance(follow_ups, list):
            follow_ups = [follow_ups] if follow_ups else []
        cur = c.execute(
            "INSERT INTO job_mock_questions(job_k,category,difficulty,question,intent,"
            "reference_answer,follow_ups,source,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (job_k, category, difficulty, text, q.get("intent") or "",
             q.get("reference_answer") or "",
             json.dumps([str(f) for f in follow_ups], ensure_ascii=False),
             source, now, now))
        existing.add(_norm_q(text))
        added.append(cur.lastrowid)
    if added:
        _add_event(c, job_k, "ai_gen", f"新增 {len(added)} 道模拟题",
                   f"跳过重复 {skipped} 道")
    return {"ok": True, "kind": "mock_questions", "added": len(added),
            "skipped": skipped, "ids": added}


def _report_md_fallback(payload, job_k):
    parts = [f"# 面经调研 {job_k}"]
    if payload.get("company_profile"):
        parts.append(f"\n## 公司画像\n\n{payload['company_profile']}")
    if payload.get("interview_process"):
        rows = "\n".join(
            f"- {p.get('round','?')}（{p.get('duration','?')} · {p.get('format','?')}）：{p.get('focus','')}"
            for p in payload["interview_process"] if isinstance(p, dict))
        if rows:
            parts.append(f"\n## 面试流程\n\n{rows}")
    if payload.get("common_questions"):
        rows = "\n".join(f"- {q}" for q in payload["common_questions"])
        parts.append(f"\n## 高频题\n\n{rows}")
    if payload.get("pitfalls_and_tips"):
        rows = "\n".join(f"- {t}" for t in payload["pitfalls_and_tips"])
        parts.append(f"\n## 坑与提示\n\n{rows}")
    if payload.get("experiences"):
        rows = "\n".join(
            f"- [{e.get('source_name','来源')}]({e.get('url','')})"
            f"（{e.get('date','日期未知')}）：{e.get('summary','')}"
            for e in payload["experiences"] if isinstance(e, dict))
        if rows:
            parts.append(f"\n## 面经来源\n\n{rows}")
    return "\n".join(parts) + "\n"


def _import_research(c, job_k, raw_text, agent_root):
    payload = extract_json_payload(raw_text)
    report = payload.get("report_md")
    if not isinstance(report, str) or not report.strip():
        report = _report_md_fallback(payload, job_k)
    confidence = payload.get("confidence") or "low"
    title = f"面经调研 · {payload.get('company_profile', '')[:30] or job_k}"
    meta = {k: v for k, v in payload.items() if k != "report_md"}
    now = _now()
    cur = c.execute(
        "INSERT INTO job_artifacts(job_k,kind,title,summary,content_md,meta_json,"
        "file_path,learn_url,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (job_k, "research", title, f"confidence={confidence}",
         report, json.dumps(meta, ensure_ascii=False), "", "", now, now))
    _add_event(c, job_k, "ai_gen", f"面经调研已入库 (confidence={confidence})",
               f"{len(payload.get('experiences') or [])} 条来源")
    return {"ok": True, "kind": "research", "artifact_id": cur.lastrowid,
            "confidence": confidence}


def import_track_ai_output(job_k, task_kind, raw_text, *, agent_root=None) -> dict:
    """AI 输出统一回写入口 → {ok, kind, ...}。"""
    if task_kind not in TASK_KINDS:
        return {"ok": False, "error": f"unknown task kind: {task_kind}"}
    if not (raw_text or "").strip():
        return {"ok": False, "error": "raw_text 为空"}
    c = con()
    try:
        exists = c.execute("SELECT 1 FROM jobs WHERE k=?", (job_k,)).fetchone()
        if not exists:
            return {"ok": False, "error": f"岗位不存在: {job_k}"}
        try:
            if task_kind == "study_pack":
                result = _import_study_pack(c, job_k, raw_text, agent_root)
            elif task_kind == "mock_questions":
                result = _import_mock_questions(c, job_k, raw_text)
            else:
                result = _import_research(c, job_k, raw_text, agent_root)
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        if result.get("ok"):
            c.commit()
        return result
    finally:
        c.close()
