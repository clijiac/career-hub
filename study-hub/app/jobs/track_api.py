"""JD 跟踪 API: /api/track/* —— 进度/事件/邮件/日程/模拟题/产物/AI 双轨。"""
import json
import re
from datetime import datetime
from pathlib import Path

from flask import Blueprint, Response, request, send_file

from ..config import AGENT_ROOT
from ..studio.importer import atomic_write_text, invalidate_corpus_cache
from . import ai_runner, out_bridge
from .api import JOB_STATUSES, STATUS_LABELS, STATUS_OPTIONS
from .db import con
from .email_parser import build_ics, parse_raw_email
from .prompts_track import (
    build_track_prompt, import_track_ai_output, _import_mock_questions,
)

bp = Blueprint("jobs_track", __name__)

TRACK_COLS = ("tracked", "round_label", "priority", "applied_at", "channel",
              "hr_name", "hr_contact", "expected_salary", "offered_salary",
              "out_dir", "track_slug", "next_action", "next_action_at", "summary")


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _body():
    return request.get_json(force=True, silent=True) or {}


def _slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:48] or "job"


# ---------------- 跟踪主表 ----------------

@bp.get("/api/track/list")
def track_list():
    status_f = request.args.get("status", "")
    prio_f = request.args.get("priority", "")
    q = (request.args.get("q") or "").strip()
    where, args = ["t.tracked = 1"], []
    if status_f:
        where.append("j.status = ?"); args.append(status_f)
    if prio_f:
        try:
            where.append("t.priority = ?"); args.append(int(prio_f))
        except ValueError:
            pass
    if q:
        where.append("(j.company LIKE ? OR j.title LIKE ? OR t.round_label LIKE ? OR t.next_action LIKE ?)")
        args += [f"%{q}%"] * 4
    c = con()
    try:
        rows = c.execute(
            "SELECT j.k, j.company, j.title, j.location, j.salary, j.status, "
            "       j.source, j.url, j.first_seen, t.*, "
            "  (SELECT COUNT(*) FROM job_emails e WHERE e.job_k=j.k) AS email_count, "
            "  (SELECT COUNT(*) FROM job_schedules s WHERE s.job_k=j.k AND s.status='upcoming') AS upcoming_count, "
            "  (SELECT MIN(s.start_at) FROM job_schedules s WHERE s.job_k=j.k AND s.status='upcoming') AS next_schedule_at, "
            "  (SELECT COUNT(*) FROM job_mock_questions m WHERE m.job_k=j.k) AS mock_count, "
            "  (SELECT COUNT(*) FROM job_mock_questions m WHERE m.job_k=j.k AND m.mastery='solid') AS mock_solid_count, "
            "  (SELECT COUNT(*) FROM job_artifacts a WHERE a.job_k=j.k AND a.kind='research') AS research_count, "
            "  (SELECT COUNT(*) FROM job_artifacts a WHERE a.job_k=j.k AND a.kind IN ('study_doc','study_quiz')) AS study_count "
            "FROM job_tracking t JOIN jobs j ON j.k = t.k "
            f"WHERE {' AND '.join(where)} "
            "ORDER BY t.priority ASC, COALESCE(NULLIF(t.next_action_at,''),'9999') ASC, "
            "         t.updated_at DESC", args).fetchall()
        sc_rows = c.execute(
            "SELECT COALESCE(j.status,'') AS st, COUNT(*) AS cnt "
            "FROM job_tracking t JOIN jobs j ON j.k=t.k WHERE t.tracked=1 GROUP BY j.status"
        ).fetchall()
        up_rows = c.execute(
            "SELECT s.*, j.company, j.title AS job_title FROM job_schedules s "
            "JOIN jobs j ON j.k=s.job_k "
            "LEFT JOIN job_tracking t ON t.k=j.k "
            "WHERE s.status='upcoming' AND COALESCE(t.tracked,1)=1 "
            "ORDER BY s.start_at ASC LIMIT 30"
        ).fetchall()
        return {
            "ok": True,
            "items": [dict(r) for r in rows],
            "status_counts": {r["st"]: r["cnt"] for r in sc_rows},
            "upcoming_schedules": [dict(r) for r in up_rows],
            "statuses": [{"value": v, "label": lbl} for v, lbl in STATUS_OPTIONS],
        }
    finally:
        c.close()


@bp.get("/api/track/detail")
def track_detail():
    k = request.args.get("k", "")
    c = con()
    try:
        job = c.execute(
            "SELECT k,source,company,title,url,location,salary,publish_time,"
            "track,status,contact,first_seen,description FROM jobs WHERE k=?",
            (k,)).fetchone()
        if not job:
            return {"ok": False, "error": "not found"}, 404
        tracking = c.execute("SELECT * FROM job_tracking WHERE k=?", (k,)).fetchone()
        events = c.execute(
            "SELECT * FROM job_events WHERE job_k=? ORDER BY event_at DESC, id DESC LIMIT 200",
            (k,)).fetchall()
        emails = c.execute(
            "SELECT * FROM job_emails WHERE job_k=? ORDER BY sent_at DESC, id DESC LIMIT 100",
            (k,)).fetchall()
        schedules = c.execute(
            "SELECT * FROM job_schedules WHERE job_k=? ORDER BY start_at DESC, id DESC LIMIT 100",
            (k,)).fetchall()
        mocks = c.execute(
            "SELECT * FROM job_mock_questions WHERE job_k=? ORDER BY id DESC LIMIT 200",
            (k,)).fetchall()
        artifacts = c.execute(
            "SELECT * FROM job_artifacts WHERE job_k=? ORDER BY id DESC LIMIT 100",
            (k,)).fetchall()
        runs = c.execute(
            "SELECT id,task_kind,engine,model,status,prompt_preview,recent_steps,"
            "raw_output,result_summary,error,started_at,finished_at FROM job_ai_runs "
            "WHERE job_k=? ORDER BY started_at DESC LIMIT 20", (k,)).fetchall()
    finally:
        c.close()
    t = dict(tracking) if tracking else {}
    suggested_out = out_bridge.guess_out_dir(job["company"], job["title"])
    out_slug = t.get("out_dir") or suggested_out
    track_slug = t.get("track_slug") or ""
    return {
        "ok": True,
        "job": dict(job),
        "tracking": t,
        "events": [dict(r) for r in events],
        "emails": [dict(r) for r in emails],
        "schedules": [dict(r) for r in schedules],
        "mock_questions": [dict(r) for r in mocks],
        "artifacts": [dict(r) for r in artifacts],
        "ai_runs": [dict(r) for r in runs],
        "out": out_bridge.inspect_out_dir(out_slug) if out_slug else
               {"slug": "", "exists": False, "files": []},
        "suggested_out_dir": suggested_out,
        "out_dir_candidates": out_bridge.list_out_dirs(),
        "interview_track": out_bridge.get_interview_track(track_slug) if track_slug else None,
        "available_tracks": out_bridge.list_interview_tracks(),
        "statuses": [{"value": v, "label": lbl} for v, lbl in STATUS_OPTIONS],
    }


@bp.post("/api/track/upsert")
def track_upsert():
    body = _body()
    k = body.get("k") or ""
    if not k:
        return {"ok": False, "error": "k 必填"}, 400
    status_val = body.get("status")
    if status_val is not None and status_val != "" and status_val not in JOB_STATUSES:
        return {"ok": False, "error": "bad status"}, 400
    sets, args = [], []
    for col in TRACK_COLS:
        if col in body:
            sets.append(f"{col}=?")
            args.append(body[col] if col not in ("tracked", "priority")
                        else int(body[col] or 0))
    now = _now()
    c = con()
    try:
        job_row = c.execute("SELECT status FROM jobs WHERE k=?", (k,)).fetchone()
        if not job_row:
            return {"ok": False, "error": "岗位不存在"}, 404
        prev_status = job_row["status"] or ""
        if status_val is not None and status_val != prev_status:
            c.execute("UPDATE jobs SET status=? WHERE k=?", (status_val, k))
            title = (f"{STATUS_LABELS.get(prev_status, prev_status)} → "
                     f"{STATUS_LABELS.get(status_val, status_val)}")
            c.execute("INSERT INTO job_events(job_k,event_type,title,body,event_at,created_at) "
                      "VALUES(?,?,?,?,?,?)",
                      (k, "status_change", title, "", now, now))
            if status_val == "applied" and "applied_at" not in body:
                c.execute("UPDATE job_tracking SET applied_at=? WHERE k=? AND COALESCE(applied_at,'')=''",
                          (now, k))
        exists = c.execute("SELECT 1 FROM job_tracking WHERE k=?", (k,)).fetchone()
        if exists:
            if sets:
                c.execute(f"UPDATE job_tracking SET {', '.join(sets)}, updated_at=? "
                          "WHERE k=?", args + [now, k])
        else:
            cols = ["k", "updated_at", "created_at"] + [s[:-2] for s in sets]
            vals = [k, now, now] + args
            if "tracked" not in [s[:-2] for s in sets]:
                cols.append("tracked"); vals.append(1)
            c.execute(f"INSERT INTO job_tracking({', '.join(cols)}) "
                      f"VALUES({', '.join('?' * len(cols))})", vals)
        if status_val == "applied" and "applied_at" not in body:
            c.execute("UPDATE job_tracking SET applied_at=? WHERE k=? AND COALESCE(applied_at,'')=''",
                      (now, k))
        c.commit()
        row = c.execute("SELECT * FROM job_tracking WHERE k=?", (k,)).fetchone()
        new_job = c.execute("SELECT status FROM jobs WHERE k=?", (k,)).fetchone()
        return {"ok": True, "tracking": dict(row), "status": new_job["status"] if new_job else ""}
    finally:
        c.close()


@bp.post("/api/track/untrack")
def track_untrack():
    k = _body().get("k") or ""
    c = con()
    try:
        c.execute("INSERT OR IGNORE INTO job_tracking(k,tracked,created_at,updated_at) "
                  "VALUES(?,0,?,?)", (k, _now(), _now()))
        c.execute("UPDATE job_tracking SET tracked=0, updated_at=? WHERE k=?",
                  (_now(), k))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


# ---------------- 事件时间线 ----------------

@bp.post("/api/track/events")
def events_add():
    body = _body()
    k = body.get("k") or ""
    c = con()
    try:
        cur = c.execute(
            "INSERT INTO job_events(job_k,event_type,title,body,event_at,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (k, body.get("event_type") or "note", body.get("title") or "",
             body.get("body") or "", body.get("event_at") or _now(), _now()))
        c.commit()
        return {"ok": True, "id": cur.lastrowid}
    finally:
        c.close()


@bp.post("/api/track/events/delete")
def events_delete():
    eid = _body().get("id")
    c = con()
    try:
        c.execute("DELETE FROM job_events WHERE id=?", (eid,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


# ---------------- 邮件 ----------------

def _insert_email(c, k, fields):
    return c.execute(
        "INSERT INTO job_emails(job_k,direction,sent_at,sender,recipient,subject,"
        "summary,body,attachments,source_file,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (k, fields.get("direction") or "outbound", fields.get("sent_at") or "",
         fields.get("sender") or "", fields.get("recipient") or "",
         fields.get("subject") or "", fields.get("summary") or "",
         fields.get("body") or "",
         fields.get("attachments") if isinstance(fields.get("attachments"), str)
         else json.dumps(fields.get("attachments") or [], ensure_ascii=False),
         fields.get("source_file") or "", _now(), _now()))


@bp.post("/api/track/emails")
def emails_add():
    """录入邮件: 可给 raw_text 先解析, 显式字段覆盖解析结果。"""
    body = _body()
    k = body.get("k") or ""
    if not k:
        return {"ok": False, "error": "k 必填"}, 400
    fields = {}
    if (body.get("raw_text") or "").strip():
        fields = parse_raw_email(body["raw_text"])
        if fields.get("direction_guess") and "direction" not in body:
            fields["direction"] = fields["direction_guess"]
    for col in ("direction", "sent_at", "sender", "recipient", "subject",
                "summary", "body", "attachments", "source_file"):
        if col in body:
            fields[col] = body[col]
    c = con()
    try:
        cur = _insert_email(c, k, fields)
        c.commit()
        return {"ok": True, "id": cur.lastrowid, "parsed": fields}
    finally:
        c.close()


@bp.post("/api/track/emails/delete")
def emails_delete():
    eid = _body().get("id")
    c = con()
    try:
        c.execute("DELETE FROM job_emails WHERE id=?", (eid,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@bp.post("/api/track/emails/parse")
def emails_parse():
    """只解析不落库: {raw_text} 或 {slug, file} 读 out 目录文件。"""
    body = _body()
    raw = body.get("raw_text") or ""
    if not raw.strip() and body.get("slug") and body.get("file"):
        target, err = out_bridge.resolve_out_file(body["slug"], body["file"])
        if err:
            return {"ok": False, "error": err}, (403 if err == "forbidden" else 404)
        raw = target.read_text(encoding="utf-8", errors="replace")
    if not raw.strip():
        return {"ok": False, "error": "raw_text 为空"}, 400
    return {"ok": True, "parsed": parse_raw_email(raw)}


@bp.post("/api/track/emails/import-out")
def emails_import_out():
    """把 out/<slug>/email*.md 草稿批量解析入库 (按 source_file 去重)。"""
    body = _body()
    k = body.get("k") or ""
    slug = (body.get("slug") or "").strip()
    c = con()
    try:
        if not slug:
            row = c.execute(
                "SELECT j.company, j.title, t.out_dir FROM jobs j "
                "LEFT JOIN job_tracking t ON t.k=j.k WHERE j.k=?", (k,)).fetchone()
            if row:
                slug = row["out_dir"] or out_bridge.guess_out_dir(
                    row["company"], row["title"])
        if not slug:
            return {"ok": False, "error": "无法定位 out 目录"}, 400
        info = out_bridge.inspect_out_dir(slug)
        if not info["exists"]:
            return {"ok": False, "error": f"out/{slug} 不存在"}, 404
        existing = {r[0] for r in c.execute(
            "SELECT source_file FROM job_emails WHERE job_k=?", (k,)).fetchall()}
        imported, skipped = [], []
        for f in info["files"]:
            if f["kind"] != "email":
                continue
            src = f"out/{slug}/{f['name']}"
            if src in existing:
                skipped.append(f["name"])
                continue
            target, err = out_bridge.resolve_out_file(slug, f["name"])
            if err:
                continue
            parsed = parse_raw_email(target.read_text(encoding="utf-8",
                                                      errors="replace"))
            parsed["source_file"] = src
            parsed["direction"] = parsed.get("direction_guess") or "outbound"
            if not parsed.get("subject"):
                parsed["subject"] = Path(f["name"]).stem
            cur = _insert_email(c, k, parsed)
            imported.append({"id": cur.lastrowid, "file": f["name"],
                             "subject": parsed["subject"]})
            existing.add(src)
        c.commit()
        return {"ok": True, "slug": slug, "imported": imported,
                "skipped": skipped}
    finally:
        c.close()


# ---------------- 日程 ----------------

SCHED_COLS = ("kind", "title", "start_at", "end_at", "timezone",
              "location_or_link", "interviewer", "status", "prep_note", "feedback")


@bp.get("/api/track/schedules")
def schedules_list():
    k = request.args.get("k", "")
    c = con()
    try:
        if k:
            rows = c.execute(
                "SELECT * FROM job_schedules WHERE job_k=? "
                "ORDER BY start_at DESC, id DESC LIMIT 200", (k,)).fetchall()
        else:
            rows = c.execute(
                "SELECT s.*, j.company, j.title AS job_title FROM job_schedules s "
                "JOIN jobs j ON j.k=s.job_k WHERE s.status='upcoming' "
                "ORDER BY s.start_at LIMIT 100").fetchall()
        return {"ok": True, "items": [dict(r) for r in rows]}
    finally:
        c.close()


@bp.post("/api/track/schedules")
def schedules_upsert():
    body = _body()
    k = body.get("k") or ""
    fields = {col: body[col] for col in SCHED_COLS if col in body}
    if body.get("id"):
        if not fields:
            return {"ok": False, "error": "无可更新字段"}, 400
        sets = ", ".join(f"{col}=?" for col in fields)
        c = con()
        try:
            c.execute(f"UPDATE job_schedules SET {sets}, updated_at=? WHERE id=?",
                      list(fields.values()) + [_now(), body["id"]])
            c.commit()
            return {"ok": True, "id": body["id"]}
        finally:
            c.close()
    if not k or not fields.get("title") or not fields.get("start_at"):
        return {"ok": False, "error": "k/title/start_at 必填"}, 400
    defaults = {"kind": "interview", "timezone": "Asia/Shanghai", "status": "upcoming"}
    vals = [fields.get(col) or defaults.get(col, "") for col in SCHED_COLS]
    c = con()
    try:
        cur = c.execute(
            f"INSERT INTO job_schedules(job_k,{', '.join(SCHED_COLS)},"
            "created_at,updated_at) "
            f"VALUES(?,{', '.join('?' * len(SCHED_COLS))},?,?)",
            [k] + vals + [_now(), _now()])
        c.commit()
        return {"ok": True, "id": cur.lastrowid}
    finally:
        c.close()


@bp.post("/api/track/schedules/delete")
def schedules_delete():
    sid = _body().get("id")
    c = con()
    try:
        c.execute("DELETE FROM job_schedules WHERE id=?", (sid,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@bp.get("/api/track/schedules.ics")
def schedules_ics():
    k = request.args.get("k", "")
    c = con()
    try:
        if k:
            rows = c.execute(
                "SELECT * FROM job_schedules WHERE job_k=? ORDER BY start_at",
                (k,)).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM job_schedules WHERE status='upcoming' "
                "ORDER BY start_at").fetchall()
    finally:
        c.close()
    ics = build_ics([dict(r) for r in rows])
    return Response(ics, mimetype="text/calendar", headers={
        "Content-Type": "text/calendar; charset=utf-8",
        "Content-Disposition": 'attachment; filename="schedules.ics"'})


# ---------------- 模拟题 ----------------

@bp.post("/api/track/mock")
def mock_add():
    body = _body()
    mid = body.get("id")
    if mid:
        sets, args = [], []
        for col in ("category", "difficulty", "question", "intent", "reference_answer",
                    "my_answer", "mastery", "source"):
            if col in body:
                sets.append(f"{col}=?")
                val = body[col] or ""
                if col == "difficulty":
                    val = (str(val) or "M").upper()[:1] or "M"
                args.append(val)
        if "follow_ups" in body:
            fu = body["follow_ups"]
            if not isinstance(fu, list):
                fu = [fu] if fu else []
            sets.append("follow_ups=?")
            args.append(json.dumps([str(f) for f in fu], ensure_ascii=False))
        if not sets:
            return {"ok": False, "error": "无可更新字段"}, 400
        c = con()
        try:
            c.execute(f"UPDATE job_mock_questions SET {', '.join(sets)}, updated_at=? WHERE id=?",
                      args + [_now(), mid])
            c.commit()
            return {"ok": True, "id": mid}
        finally:
            c.close()
    k = body.get("k") or ""
    question = (body.get("question") or "").strip()
    if not k or not question:
        return {"ok": False, "error": "k/question 必填"}, 400
    follow_ups = body.get("follow_ups")
    if not isinstance(follow_ups, list):
        follow_ups = [follow_ups] if follow_ups else []
    c = con()
    try:
        cur = c.execute(
            "INSERT INTO job_mock_questions(job_k,category,difficulty,question,intent,"
            "reference_answer,follow_ups,my_answer,mastery,source,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (k, body.get("category") or "technical",
             (body.get("difficulty") or "M").upper()[:1] or "M", question,
             body.get("intent") or "", body.get("reference_answer") or "",
             json.dumps([str(f) for f in follow_ups], ensure_ascii=False),
             body.get("my_answer") or "", body.get("mastery") or "unseen",
             body.get("source") or "manual", _now(), _now()))
        c.commit()
        return {"ok": True, "id": cur.lastrowid}
    finally:
        c.close()


@bp.post("/api/track/mock/delete")
def mock_delete():
    mid = _body().get("id")
    c = con()
    try:
        c.execute("DELETE FROM job_mock_questions WHERE id=?", (mid,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@bp.post("/api/track/mock/from-research")
def mock_from_research():
    """把 research 产物的 common_questions 转成模拟题 (去重)。"""
    body = _body()
    k = body.get("k") or ""
    c = con()
    try:
        if body.get("artifact_id"):
            row = c.execute(
                "SELECT meta_json FROM job_artifacts WHERE id=? AND job_k=?",
                (body["artifact_id"], k)).fetchone()
        else:
            row = c.execute(
                "SELECT meta_json FROM job_artifacts WHERE job_k=? AND kind='research' "
                "ORDER BY id DESC LIMIT 1", (k,)).fetchone()
        if not row:
            return {"ok": False, "error": "无 research 产物"}, 404
        try:
            meta = json.loads(row["meta_json"] or "{}")
        except ValueError:
            meta = {}
        questions = []
        for q in meta.get("common_questions") or []:
            if isinstance(q, str) and q.strip():
                questions.append({"question": q.strip(), "category": "technical",
                                  "difficulty": "M"})
            elif isinstance(q, dict) and (q.get("question") or "").strip():
                questions.append({
                    "question": q["question"].strip(),
                    "category": q.get("category") or "technical",
                    "difficulty": q.get("difficulty") or "M",
                    "intent": q.get("intent") or "",
                    "reference_answer": q.get("reference_answer") or q.get("answer") or "",
                    "follow_ups": q.get("follow_ups") or [],
                })
        if not questions:
            return {"ok": False, "error": "research 无 common_questions"}, 400
        result = _import_mock_questions(c, k, json.dumps(
            {"questions": questions}, ensure_ascii=False), source="research")
        if result.get("ok"):
            c.commit()
        return result
    finally:
        c.close()


# ---------------- 产物 ----------------

ARTIFACT_COLS = ("kind", "title", "summary", "content_md", "meta_json",
                 "file_path", "learn_url")


@bp.post("/api/track/artifacts")
def artifacts_add():
    body = _body()
    k = body.get("k") or ""
    if not k or not (body.get("kind") or "").strip():
        return {"ok": False, "error": "k/kind 必填"}, 400
    meta = body.get("meta_json")
    if isinstance(meta, (dict, list)):
        meta = json.dumps(meta, ensure_ascii=False)
    c = con()
    try:
        cur = c.execute(
            "INSERT INTO job_artifacts(job_k,kind,title,summary,content_md,meta_json,"
            "file_path,learn_url,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (k, body["kind"], body.get("title") or "", body.get("summary") or "",
             body.get("content_md") or "", meta or "{}",
             body.get("file_path") or "", body.get("learn_url") or "",
             _now(), _now()))
        c.commit()
        return {"ok": True, "id": cur.lastrowid}
    finally:
        c.close()


@bp.post("/api/track/artifacts/delete")
def artifacts_delete():
    aid = _body().get("id")
    c = con()
    try:
        c.execute("DELETE FROM job_artifacts WHERE id=?", (aid,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@bp.post("/api/track/artifacts/save-to-learn")
def artifacts_save_to_learn():
    """把 artifact 的 content_md 落盘到 agent-learning/11-interview/ 并回填链接。"""
    body = _body()
    aid = body.get("id")
    root = Path(body.get("agent_root") or AGENT_ROOT)
    c = con()
    try:
        row = c.execute(
            "SELECT a.*, t.track_slug, t.out_dir, j.company, j.title "
            "FROM job_artifacts a JOIN jobs j ON j.k=a.job_k "
            "LEFT JOIN job_tracking t ON t.k=a.job_k WHERE a.id=?",
            (aid,)).fetchone()
        if not row:
            return {"ok": False, "error": "artifact 不存在"}, 404
        content = (row["content_md"] or "").strip()
        if not content:
            return {"ok": False, "error": "content_md 为空"}, 400
        slug = (row["track_slug"] or row["out_dir"]
                or out_bridge.guess_out_dir(row["company"], row["title"])
                or _slugify(row["company"] or row["title"]))
        kind = row["kind"] or "note"
        fname = f"{_slugify(slug)}-{kind}.md"
        target = root / "11-interview" / fname
        atomic_write_text(target, content if content.endswith("\n") else content + "\n")
        invalidate_corpus_cache(root)
        rel = f"11-interview/{fname}"
        learn_url = f"/docs/11-interview/{fname[:-3]}.html"
        c.execute("UPDATE job_artifacts SET file_path=?, learn_url=?, updated_at=? "
                  "WHERE id=?", (rel, learn_url, _now(), aid))
        c.execute("INSERT INTO job_events(job_k,event_type,title,body,event_at,"
                  "created_at) VALUES(?,?,?,?,?,?)",
                  (row["job_k"], "ai_gen", f"产物已沉淀 {rel}", learn_url,
                   _now(), _now()))
        c.commit()
        return {"ok": True, "file_path": rel, "learn_url": learn_url}
    finally:
        c.close()


# ---------------- out 文件回读 ----------------

@bp.get("/api/track/out-file")
def out_file():
    slug = request.args.get("slug", "")
    fname = request.args.get("file", "")
    target, err = out_bridge.resolve_out_file(slug, fname)
    if err == "forbidden":
        return {"ok": False, "error": "forbidden"}, 403
    if err:
        return {"ok": False, "error": err}, 404
    if target.suffix.lower() in (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".epub"):
        return send_file(target)
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return {"ok": False, "error": str(e)}, 500
    return {"ok": True, "name": target.name, "kind": out_bridge._file_kind(target.name),
            "content": text}


# ---------------- AI 双轨 ----------------

@bp.get("/api/track/ai/engines")
def ai_engines():
    return ai_runner.ai_engines_status()


@bp.post("/api/track/ai/prompt")
def ai_prompt():
    body = _body()
    return build_track_prompt(body.get("k") or "", body.get("kind") or "",
                              custom_focus=body.get("custom_focus") or "",
                              agent_root=body.get("agent_root"))


@bp.post("/api/track/ai/run")
def ai_run_start():
    body = _body()
    return ai_runner.start_run(
        body.get("k") or "", body.get("kind") or "",
        engine=body.get("engine") or "devin", model=body.get("model") or "",
        effort=body.get("effort") or "",
        custom_focus=body.get("custom_focus") or "",
        agent_root=body.get("agent_root"))


@bp.get("/api/track/ai/run")
def ai_run_get():
    run_id = request.args.get("id", "")
    k = request.args.get("k", "")
    if run_id:
        return ai_runner.sync_run(run_id, agent_root=request.args.get("agent_root"))
    c = con()
    try:
        if k:
            rows = c.execute(
                "SELECT * FROM job_ai_runs WHERE job_k=? ORDER BY started_at DESC LIMIT 20",
                (k,)).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM job_ai_runs ORDER BY started_at DESC LIMIT 50").fetchall()
        return {"ok": True, "items": [dict(r) for r in rows]}
    finally:
        c.close()


@bp.post("/api/track/ai/stop")
def ai_run_stop():
    return ai_runner.stop_run(_body().get("id") or "")


@bp.post("/api/track/ai/import")
def ai_import():
    """AI 输出回写: {k, kind, raw_text} 直接导入; 或 {id/run_id, raw_text?} 重导入 run。"""
    body = _body()
    rid = body.get("id") or body.get("run_id")
    if rid:
        return ai_runner.reimport_run(
            rid, raw_text=body.get("raw_text"),
            agent_root=body.get("agent_root"))
    return import_track_ai_output(
        body.get("k") or body.get("job_k") or "",
        body.get("kind") or body.get("task_kind") or "",
        body.get("raw_text") or "",
        agent_root=body.get("agent_root"))
