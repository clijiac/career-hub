"""JD Tracking + 双轨 AI runner 离线测试: 临时 DB / out / agent 语料根, localagent 全 mock。"""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from app.jobs import ai_runner, api as jobs_api, db as jobdb
from app.jobs import email_parser, out_bridge, prompts_track, track_api
from app.jobs.email_parser import build_ics, parse_raw_email
from app.studio import prompts as studio_prompts


def md_draft():
    return (
        "# Acme 投递邮件\n\n"
        "- **收件人**：hr@acme.example\n"
        "- **主题**：全栈工程师应聘 - 张三 - 简历附件\n"
        "- **附件**：out/acme/resume.pdf\n"
        "- 注意：附件务必带上\n\n"
        "---\n\n"
        "您好，\n\n看到贵方招聘，简历见附件。\n\n张三\n"
    )


def eml_raw():
    return (
        "From: =?UTF-8?B?SFIg5p2O6Zu3IDxockBhY21lLmV4YW1wbGU+?=\r\n"
        "To: me@example.com\r\n"
        "Subject: =?UTF-8?B?6Z2i6K+V6YKA6K+3?=\r\n"
        "Date: Tue, 02 Dec 2026 10:30:00 +0800\r\n"
        "MIME-Version: 1.0\r\n"
        "Content-Type: multipart/mixed; boundary=xx\r\n"
        "\r\n"
        "--xx\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        "\r\n"
        "您好，约您下周三面聊。\r\n"
        "--xx\r\n"
        "Content-Type: application/pdf; name=\"agenda.pdf\"\r\n"
        "Content-Disposition: attachment; filename=\"agenda.pdf\"\r\n"
        "Content-Transfer-Encoding: base64\r\n"
        "\r\n"
        "ZmFrZQ==\r\n"
        "--xx--\r\n"
    )


def interview_bundle(slug="acme"):
    return {
        "version": 1,
        "kind": "interview_pack",
        "files": [
            {"path": f"11-interview/{slug}-prep.md", "mode": "upsert",
             "content": f"# {slug} 备战讲义\n\n## 核心\n\n内容。\n"},
            {"path": f"06-quiz/{slug}.json", "mode": "upsert", "content": {
                "id": slug, "theme": "interview", "module": "Acme",
                "note": f"docs/11-interview/{slug}-prep.html",
                "questions": [{"q": "题?", "options": ["甲", "乙"], "answer": 0,
                               "explain": "解析"}],
            }},
        ],
        "register": {"track": {slug: {
            "theme": "interview", "status": "active", "outDir": f"out/{slug}/",
            "docs": [{"badge": "主", "path": f"11-interview/{slug}-prep.md",
                      "desc": "讲义"}],
            "quizzes": [slug],
        }}},
    }


def mock_payload(questions=None):
    return {
        "version": 1, "kind": "mock_questions", "focus": "系统设计",
        "questions": questions or [
            {"category": "technical", "difficulty": "M",
             "question": "RN 里 JS 线程与原生线程如何通信?",
             "intent": "桥接模型", "reference_answer": "Bridge/JSI",
             "follow_ups": ["新架构怎么变?"]},
            {"category": "system_design", "difficulty": "H",
             "question": "设计一个离线优先的移动 App 同步层",
             "intent": "取舍", "reference_answer": "队列+幂等+冲突策略",
             "follow_ups": []},
        ],
    }


def research_payload():
    return {
        "version": 1, "kind": "interview_research",
        "company_profile": "Acme：美国远程 SaaS",
        "confidence": "medium",
        "interview_process": [
            {"round": "R1", "duration": "45min", "format": "视频", "focus": "项目深挖"}],
        "experiences": [{"source_name": "Glassdoor", "url": "https://g.example/1",
                         "date": "2026-06", "role": "FS Eng",
                         "summary": "两轮技术面", "questions": ["讲讲离线同步"]}],
        "common_questions": ["讲讲离线同步", "如何处理多端冲突", "RN 新架构经验"],
        "pitfalls_and_tips": ["强调远程自驱"],
        "report_md": "# Acme 面经\n\n## 流程\n\n两轮技术面。\n",
    }


class FakeResp:
    def __init__(self, data, status=200):
        self._data = data
        self.status_code = status
        self.ok = 200 <= status < 300
        self.headers = {"content-type": "application/json"}
        self.text = data if isinstance(data, str) else json.dumps(data)

    def json(self):
        return self._data


class FakeSession:
    """按 'METHOD /path' 路由返回 FakeResp; 记录调用。"""

    def __init__(self, routes=None):
        self.routes = routes or {}
        self.calls = []
        self.trust_env = True  # _session() 应把它置 False

    def _handle(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for (m, suffix), resp in self.routes.items():
            if m == method and url.endswith(suffix):
                return resp(self.calls[-1]) if callable(resp) else FakeResp(resp)
        return FakeResp({"error": f"no route {method} {url}"}, status=404)

    def get(self, url, **kw):
        return self._handle("GET", url, **kw)

    def post(self, url, **kw):
        return self._handle("POST", url, **kw)


class TrackBase(unittest.TestCase):
    """每个用例独立临时 DB / out / agent-learning / resume.json。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="track-")
        root = Path(self.tmp.name)
        self.db_path = root / "watch.db"
        self.out_root = root / "out"
        self.agent_root = root / "agent-learning"
        self.out_root.mkdir(parents=True)
        (self.agent_root / "11-interview").mkdir(parents=True)
        (self.agent_root / "11-interview" / "tracks.json").write_text(
            "{}", encoding="utf-8")
        (self.agent_root / "11-interview" / "README.md").write_text(
            "# 面试备战中心\n", encoding="utf-8")
        resume = root / "resume.json"
        resume.write_text(json.dumps({
            "basics": {"label": "全栈", "email": "me@example.com", "name": "张三"},
            "skills": [{"name": "前端", "keywords": ["React Native", "TypeScript"]}],
        }, ensure_ascii=False), encoding="utf-8")

        patchers = [
            mock.patch.object(jobdb, "DB", self.db_path),
            mock.patch.object(out_bridge, "OUT_ROOT", self.out_root),
            mock.patch.object(prompts_track, "AGENT_ROOT", self.agent_root),
            mock.patch.object(studio_prompts, "RESUME_JSON", resume),
            mock.patch.object(email_parser, "RESUME_JSON", resume),
            mock.patch.object(ai_runner, "_spawn_watcher", lambda *a, **kw: None),
        ]
        for p in patchers:
            p.start()
            self.addCleanup(p.stop)
        jobdb.reset_schema_cache()
        self.addCleanup(jobdb.reset_schema_cache)
        self.addCleanup(self.tmp.cleanup)

        app = Flask(__name__)
        app.register_blueprint(jobs_api.bp)
        app.register_blueprint(track_api.bp)
        self.client = app.test_client()

    def insert_job(self, k="manual:t1", company="Acme Corp",
                   title="React Native 工程师", status=""):
        c = jobdb.con()
        c.execute(
            "INSERT INTO jobs(k,source,company,title,url,location,salary,"
            "publish_time,description,track,status,contact,first_seen) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (k, "录入", company, title, "https://x.example/j", "远程",
             "80-120元/小时", "2026-12-01",
             "JD: React Native TypeScript 远程", "", status, "",
             "2026-12-01 10:00:00"))
        c.commit()
        c.close()
        return k

    def query(self, sql, args=()):
        c = jobdb.con()
        try:
            return [dict(r) for r in c.execute(sql, args).fetchall()]
        finally:
            c.close()


class SchemaBackfillTests(TrackBase):
    def test_seven_tables_and_indexes_exist(self):
        names = {r["name"] for r in self.query(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        for t in ("job_tracking", "job_events", "job_emails", "job_schedules",
                  "job_mock_questions", "job_artifacts", "job_ai_runs"):
            self.assertIn(t, names)
        idx = {r["name"] for r in self.query(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        for i in ("idx_job_events_k", "idx_job_emails_k", "idx_job_schedules_k",
                  "idx_job_schedules_time", "idx_job_mock_k",
                  "idx_job_artifacts_k", "idx_job_ai_runs_k"):
            self.assertIn(i, idx)

    def test_backfill_existing_status_jobs(self):
        self.insert_job("manual:a", status="applied")
        self.insert_job("manual:b", status="")
        jobdb.reset_schema_cache()  # 让 ensure_schema 重跑 backfill
        c = jobdb.con()
        c.close()
        rows = {r["k"]: r for r in self.query("SELECT * FROM job_tracking")}
        self.assertEqual(rows["manual:a"]["tracked"], 1)
        self.assertNotIn("manual:b", rows)
        # 再跑仍幂等
        jobdb.reset_schema_cache()
        jobdb.con().close()
        self.assertEqual(len(self.query("SELECT * FROM job_tracking")), 1)


class StatusSyncTests(TrackBase):
    def test_status_auto_tracks_and_logs_and_cascade_delete(self):
        k = self.insert_job()
        resp = self.client.post("/api/status", json={"k": k, "status": "applied"})
        self.assertTrue(resp.get_json()["ok"])
        t = self.query("SELECT * FROM job_tracking WHERE k=?", (k,))[0]
        self.assertEqual(t["tracked"], 1)
        self.assertTrue(t["applied_at"])
        events = self.query(
            "SELECT * FROM job_events WHERE job_k=? AND event_type='status_change'", (k,))
        self.assertEqual(len(events), 1)
        self.assertIn("已投", events[0]["title"])

        # 同状态不再重复记事件
        self.client.post("/api/status", json={"k": k, "status": "applied"})
        self.assertEqual(len(self.query(
            "SELECT * FROM job_events WHERE job_k=? AND event_type='status_change'",
            (k,))), 1)

        self.client.post("/api/status", json={"k": k, "status": "interview"})
        self.assertEqual(len(self.query(
            "SELECT * FROM job_events WHERE job_k=? AND event_type='status_change'",
            (k,))), 2)

        # /api/jobs 列表带出 tracked 字段
        items = self.client.get("/api/jobs").get_json()["items"]
        self.assertEqual(items[0]["tracked"], 1)

        # 造齐 7 表数据后级联删除
        self.client.post("/api/track/events", json={"k": k, "title": "备注"})
        self.client.post("/api/track/emails", json={"k": k, "subject": "s"})
        self.client.post("/api/track/schedules", json={
            "k": k, "title": "一面", "start_at": "2026-12-10 10:00"})
        self.client.post("/api/track/mock", json={"k": k, "question": "Q?"})
        self.client.post("/api/track/artifacts", json={"k": k, "kind": "note"})
        c = jobdb.con()
        c.execute("INSERT INTO job_ai_runs(id,job_k,task_kind) VALUES(?,?,?)",
                  ("r1", k, "mock_questions"))
        c.commit()
        c.close()
        resp = self.client.post("/api/jd/delete", json={"k": k})
        self.assertTrue(resp.get_json()["ok"])
        for table, col in (("job_tracking", "k"), ("job_events", "job_k"),
                           ("job_emails", "job_k"), ("job_schedules", "job_k"),
                           ("job_mock_questions", "job_k"),
                           ("job_artifacts", "job_k"), ("job_ai_runs", "job_k")):
            self.assertEqual(
                self.query(f"SELECT * FROM {table} WHERE {col}=?", (k,)), [])

    def test_untrack_and_upsert(self):
        k = self.insert_job()
        resp = self.client.post("/api/track/upsert", json={
            "k": k, "round_label": "一面", "priority": 1,
            "next_action": "等通知", "next_action_at": "2026-12-09"})
        self.assertTrue(resp.get_json()["ok"])
        self.assertEqual(resp.get_json()["tracking"]["round_label"], "一面")
        listed = self.client.get("/api/track/list").get_json()["items"]
        self.assertEqual(len(listed), 1)
        self.client.post("/api/track/untrack", json={"k": k})
        self.assertEqual(self.client.get("/api/track/list").get_json()["items"], [])


class EmailTests(TrackBase):
    def test_parse_md_draft(self):
        p = parse_raw_email(md_draft())
        self.assertEqual(p["recipient"], "hr@acme.example")
        self.assertEqual(p["subject"], "全栈工程师应聘 - 张三 - 简历附件")
        self.assertEqual(p["direction_guess"], "outbound")
        self.assertIn("out/acme/resume.pdf", p["attachments"])
        self.assertIn("简历见附件", p["body"])
        self.assertNotIn("收件人", p["body"])

    def test_parse_eml(self):
        p = parse_raw_email(eml_raw())
        self.assertEqual(p["sender"], "HR 李雷 <hr@acme.example>")
        self.assertEqual(p["recipient"], "me@example.com")
        self.assertEqual(p["subject"], "面试邀请")
        self.assertTrue(p["sent_at"].startswith("2026-12-02"))
        self.assertEqual(p["direction_guess"], "inbound")
        self.assertIn("面聊", p["body"])
        self.assertIn("agenda.pdf", p["attachments"])

    def test_parse_loose_headers(self):
        p = parse_raw_email(
            "发件人: hr@x.com\n收件人: me@example.com\n主题: 约面\n"
            "时间: 2026-12-01 09:00\n\n正文第一行\n\n第二行")
        self.assertEqual(p["sender"], "hr@x.com")
        self.assertEqual(p["recipient"], "me@example.com")
        self.assertEqual(p["subject"], "约面")
        self.assertIn("第二行", p["body"])
        self.assertEqual(p["direction_guess"], "inbound")

    def test_emails_endpoint_parse_and_insert(self):
        k = self.insert_job()
        parsed = self.client.post("/api/track/emails/parse",
                                  json={"raw_text": md_draft()}).get_json()
        self.assertTrue(parsed["ok"])
        resp = self.client.post("/api/track/emails",
                                json={"k": k, "raw_text": md_draft()})
        self.assertTrue(resp.get_json()["ok"])
        detail = self.client.get(f"/api/track/detail?k={k}").get_json()
        self.assertEqual(len(detail["emails"]), 1)
        self.assertEqual(detail["emails"][0]["direction"], "outbound")

    def test_import_out_dedupes_by_source_file(self):
        k = self.insert_job()
        d = self.out_root / "acme"
        d.mkdir()
        (d / "email.md").write_text(md_draft(), encoding="utf-8")
        (d / "email-zh.md").write_text(md_draft() + "\n(中文版)", encoding="utf-8")
        (d / "jd.md").write_text("# JD\n", encoding="utf-8")

        first = self.client.post("/api/track/emails/import-out",
                                 json={"k": k, "slug": "acme"}).get_json()
        self.assertTrue(first["ok"])
        self.assertEqual(len(first["imported"]), 2)
        second = self.client.post("/api/track/emails/import-out",
                                  json={"k": k, "slug": "acme"}).get_json()
        self.assertEqual(len(second["imported"]), 0)
        self.assertEqual(len(second["skipped"]), 2)
        self.assertEqual(len(self.query(
            "SELECT * FROM job_emails WHERE job_k=?", (k,))), 2)

    def test_guess_out_dir_and_traversal_403(self):
        for slug in ("acme", "umbra", "bridgeco", "zyx"):
            (self.out_root / slug).mkdir()
        self.assertEqual(out_bridge.guess_out_dir("Acme Corp", "RN"), "acme")
        self.assertEqual(out_bridge.guess_out_dir("/umbra", "FS"), "umbra")
        self.assertEqual(out_bridge.guess_out_dir("Bridge Co", "Analyst"), "bridgeco")
        self.assertEqual(out_bridge.guess_out_dir("Zy-X", "Dev"), "zyx")

        (self.out_root / "acme" / "jd.md").write_text("# jd\n", encoding="utf-8")
        ok = self.client.get("/api/track/out-file?slug=acme&file=jd.md")
        self.assertEqual(ok.status_code, 200)
        self.assertIn("# jd", ok.get_json()["content"])
        for bad in ("../secret.md", "..%2F..%2Fetc", "jd.md/../../x"):
            resp = self.client.get(f"/api/track/out-file?slug=acme&file={bad}")
            self.assertEqual(resp.status_code, 403, bad)


class ScheduleTests(TrackBase):
    def test_crud_and_ics(self):
        k = self.insert_job()
        resp = self.client.post("/api/track/schedules", json={
            "k": k, "title": "一面 · 技术面", "start_at": "2026-12-10 10:00",
            "interviewer": "张工", "location_or_link": "https://meet.example/x"})
        self.assertTrue(resp.get_json()["ok"])
        sid = resp.get_json()["id"]
        items = self.client.get(f"/api/track/schedules?k={k}").get_json()["items"]
        self.assertEqual(items[0]["timezone"], "Asia/Shanghai")
        self.assertEqual(items[0]["status"], "upcoming")

        ics = self.client.get(f"/api/track/schedules.ics?k={k}")
        self.assertEqual(ics.status_code, 200)
        self.assertIn("text/calendar", ics.headers["Content-Type"])
        self.assertIn("attachment", ics.headers["Content-Disposition"])
        body = ics.get_data(as_text=True)
        self.assertIn("BEGIN:VCALENDAR", body)
        self.assertIn("BEGIN:VEVENT", body)
        self.assertIn("DTSTART;TZID=Asia/Shanghai:20261210T100000", body)
        self.assertIn("DTEND;TZID=Asia/Shanghai:20261210T110000", body)
        self.assertIn("TRIGGER:-PT30M", body)
        self.assertIn("SUMMARY:一面 · 技术面", body)
        self.assertIn("\r\n", body)

        self.client.post("/api/track/schedules",
                         json={"id": sid, "status": "done", "feedback": "表现 ok"})
        item = self.client.get(f"/api/track/schedules?k={k}").get_json()["items"][0]
        self.assertEqual(item["status"], "done")
        self.client.post("/api/track/schedules/delete", json={"id": sid})
        self.assertEqual(
            self.client.get(f"/api/track/schedules?k={k}").get_json()["items"], [])


class MockQuestionTests(TrackBase):
    def test_add_and_from_research(self):
        k = self.insert_job()
        resp = self.client.post("/api/track/mock", json={
            "k": k, "question": "手写题?", "category": "technical"})
        self.assertTrue(resp.get_json()["ok"])

        art = self.client.post("/api/track/artifacts", json={
            "k": k, "kind": "research", "title": "调研",
            "meta_json": research_payload()}).get_json()
        res = self.client.post("/api/track/mock/from-research",
                               json={"k": k, "artifact_id": art["id"]}).get_json()
        self.assertTrue(res["ok"])
        self.assertEqual(res["added"], 3)
        again = self.client.post("/api/track/mock/from-research",
                                 json={"k": k, "artifact_id": art["id"]}).get_json()
        self.assertEqual(again["added"], 0)
        self.assertEqual(again["skipped"], 3)
        detail = self.client.get(f"/api/track/detail?k={k}").get_json()
        self.assertEqual(len(detail["mock_questions"]), 4)


class AiImportTests(TrackBase):
    def test_study_pack_writes_bundle_and_updates_tracking(self):
        k = self.insert_job()
        resp = self.client.post("/api/track/ai/import", json={
            "k": k, "kind": "study_pack",
            "raw_text": "```json\n" + json.dumps(interview_bundle(),
                                               ensure_ascii=False) + "\n```",
            "agent_root": str(self.agent_root)})
        payload = resp.get_json()
        self.assertTrue(payload["ok"], payload)
        self.assertEqual(payload["slug"], "acme")
        self.assertTrue((self.agent_root / "11-interview" / "acme-prep.md").is_file())
        self.assertTrue((self.agent_root / "06-quiz" / "acme.json").is_file())
        tracks = json.loads(
            (self.agent_root / "11-interview" / "tracks.json").read_text(encoding="utf-8"))
        self.assertIn("acme", tracks)
        t = self.query("SELECT * FROM job_tracking WHERE k=?", (k,))[0]
        self.assertEqual(t["track_slug"], "acme")
        kinds = {r["kind"] for r in self.query(
            "SELECT * FROM job_artifacts WHERE job_k=?", (k,))}
        self.assertEqual(kinds, {"study_doc", "study_quiz"})
        events = self.query(
            "SELECT * FROM job_events WHERE job_k=? AND event_type='ai_gen'", (k,))
        self.assertEqual(len(events), 1)

    def test_mock_questions_import_and_dedupe(self):
        k = self.insert_job()
        first = prompts_track.import_track_ai_output(
            k, "mock_questions", json.dumps(mock_payload(), ensure_ascii=False),
            agent_root=self.agent_root)
        self.assertTrue(first["ok"])
        self.assertEqual(first["added"], 2)
        dup = prompts_track.import_track_ai_output(
            k, "mock_questions", json.dumps(mock_payload(), ensure_ascii=False))
        self.assertEqual(dup["added"], 0)
        self.assertEqual(dup["skipped"], 2)

    def test_research_import_and_save_to_learn(self):
        k = self.insert_job()
        (self.out_root / "acme").mkdir(exist_ok=True)
        res = prompts_track.import_track_ai_output(
            k, "research", json.dumps(research_payload(), ensure_ascii=False),
            agent_root=self.agent_root)
        self.assertTrue(res["ok"], res)
        aid = res["artifact_id"]
        saved = self.client.post("/api/track/artifacts/save-to-learn", json={
            "id": aid, "agent_root": str(self.agent_root)}).get_json()
        self.assertTrue(saved["ok"], saved)
        target = self.agent_root / saved["file_path"]
        self.assertTrue(target.is_file())
        self.assertIn("面经", target.read_text(encoding="utf-8"))
        self.assertEqual(saved["learn_url"], "/docs/11-interview/acme-research.html")

    def test_extract_json_payload_three_layers(self):
        data = {"a": 1, "b": {"c": "x{y"}}
        self.assertEqual(prompts_track.extract_json_payload(json.dumps(data)), data)
        fenced = "前置说明\n```json\n" + json.dumps(data) + "\n```\n收尾"
        self.assertEqual(prompts_track.extract_json_payload(fenced), data)
        embedded = '结果： {"a": "含}括号", "n": [1,2]} 完毕'
        self.assertEqual(prompts_track.extract_json_payload(embedded),
                         {"a": "含}括号", "n": [1, 2]})
        with self.assertRaises(ValueError):
            prompts_track.extract_json_payload("没有 JSON")

    def test_reimport_run(self):
        k = self.insert_job()
        c = jobdb.con()
        c.execute("INSERT INTO job_ai_runs(id,job_k,task_kind,engine,status,"
                  "raw_output,started_at,finished_at) VALUES(?,?,?,?,?,?,?,?)",
                  ("oai:x1", k, "mock_questions", "openai_compat", "finished",
                   json.dumps(mock_payload(), ensure_ascii=False),
                   "2026-12-04 10:00:00", "2026-12-04 10:01:00"))
        c.commit()
        c.close()
        res = ai_runner.reimport_run("oai:x1", agent_root=self.agent_root)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["run"]["status"], "imported")
        self.assertEqual(len(self.query(
            "SELECT * FROM job_mock_questions WHERE job_k=?", (k,))), 2)


class AiRunnerTests(TrackBase):
    def test_engines_status_and_devin_run_sync_no_double_import(self):
        k = self.insert_job()
        sess = FakeSession({
            ("GET", "/ai/models"): {"installed": True, "default_model": "swe-2-1-high", "models": [{"id": "swe-2-1-high", "name": "SWE-2.1 High"}]},
            ("POST", "/ai/run"): {"ok": True, "run_id": "ai-remote-1"},
            ("GET", "/ai/status"): {
                "ok": True, "status": "done",
                "recent_steps": [{"kind": "tool", "label": "生成中", "status": "completed"}],
                "final_text": json.dumps(mock_payload(), ensure_ascii=False)},
            ("POST", "/ai/stop"): {"ok": True, "stopped": True},
        })
        with mock.patch.object(ai_runner.requests, "Session", return_value=sess):
            engines = ai_runner.ai_engines_status()
            self.assertTrue(engines["engines"][0]["online"])
            self.assertEqual(engines["engines"][0]["default_model"], "swe-2-1-high")
            self.assertFalse(sess.trust_env)

            started = ai_runner.start_run(k, "mock_questions", engine="devin",
                                          agent_root=self.agent_root)
            self.assertTrue(started["ok"], started)
            run_id = started["run"]["id"]
            self.assertEqual(run_id, "devin:ai-remote-1")
            self.assertEqual(started["run"]["status"], "running")
            body = next(c for c in sess.calls if c[1].endswith("/ai/run"))
            self.assertEqual(body[2]["json"]["permission_mode"], "readonly")
            self.assertIn("task", body[2]["json"])
            from app.config import ROOT
            self.assertEqual(body[2]["json"]["cwd"], str(ROOT.parent))

            synced = ai_runner.sync_run(run_id, agent_root=self.agent_root)
            self.assertTrue(synced["ok"])
            self.assertEqual(synced["run"]["status"], "imported")
            self.assertEqual(len(self.query(
                "SELECT * FROM job_mock_questions WHERE job_k=?", (k,))), 2)

            again = ai_runner.sync_run(run_id, agent_root=self.agent_root)
            self.assertEqual(again["run"]["status"], "imported")
            self.assertEqual(len(self.query(
                "SELECT * FROM job_mock_questions WHERE job_k=?", (k,))), 2)

    def test_devin_start_failure_records_error_run(self):
        k = self.insert_job()
        sess = FakeSession()  # 无路由 → 404
        with mock.patch.object(ai_runner.requests, "Session", return_value=sess):
            out = ai_runner.start_run(k, "research", engine="devin")
            self.assertFalse(out["ok"])
            self.assertEqual(out["run"]["status"], "error")

    def test_stop_run(self):
        k = self.insert_job()
        c = jobdb.con()
        c.execute("INSERT INTO job_ai_runs(id,job_k,task_kind,engine,status) "
                  "VALUES(?,?,?,?,?)", ("devin:rr", k, "research", "devin", "running"))
        c.commit()
        c.close()
        sess = FakeSession({("POST", "/ai/stop"): {"ok": True}})
        with mock.patch.object(ai_runner.requests, "Session", return_value=sess):
            res = ai_runner.stop_run("devin:rr")
            self.assertTrue(res["ok"])
            self.assertEqual(res["run"]["status"], "stopped")
            stop_call = next(c for c in sess.calls if c[1].endswith("/ai/stop"))
            self.assertEqual(stop_call[2]["json"]["run_id"], "rr")

    def test_prompt_endpoint_injects_tracking_context(self):
        k = self.insert_job()
        self.client.post("/api/track/upsert", json={
            "k": k, "round_label": "二面", "next_action": "准备系统设计"})
        resp = self.client.post("/api/track/ai/prompt", json={
            "k": k, "kind": "mock_questions", "custom_focus": "RN 新架构"})
        p = resp.get_json()
        self.assertTrue(p["ok"], p)
        self.assertIn("二面", p["prompt"])
        self.assertIn("准备系统设计", p["prompt"])
        self.assertIn("RN 新架构", p["prompt"])
        self.assertIn("Acme Corp", p["prompt"])
        self.assertIn("/api/track/ai/import", p["prompt"])


class SpaRouteTests(unittest.TestCase):
    def test_jobs_track_spa_and_legacy_non_regression(self):
        from app.web import app as flask_app
        client = flask_app.test_client()
        for path in ("/jobs/track", "/jobs/track/", "/jobs/track/manual:x"):
            with self.subTest(path=path):
                resp = client.get(path)
                self.assertEqual(resp.status_code, 200)
                self.assertIn("STUDY://HUB", resp.get_data(as_text=True))
        legacy = client.get("/legacy/jobs/")
        self.assertEqual(legacy.status_code, 200)
        self.assertIn('<script src="/assets/panel.js"></script>',
                      legacy.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
