"""Content Studio validator/importer/prompts/API regression tests (stdlib unittest)."""
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from app.studio import api as studio_api
from app.studio.clipper import clip_source, html_to_markdown
from app.studio.importer import import_bundle
from app.studio.prompts import PROMPT_KIND_ORDER, render_prompt
from app.studio.validator import parse_raw_input, validate_and_preview


def quiz_payload(qid="probe", answer=0, note="docs/11-interview/probe-prep.html"):
    return {
        "id": qid,
        "theme": "interview",
        "module": "Probe 模块",
        "note": note,
        "questions": [
            {
                "q": "正确答案索引是否合法？",
                "options": ["甲", "乙"],
                "answer": answer,
                "explain": "answer 是 0-based index。",
            }
        ],
    }


def interview_bundle(slug="probe", answer=0):
    return {
        "version": 1,
        "kind": "interview_pack",
        "files": [
            {
                "path": f"11-interview/{slug}-prep.md",
                "mode": "upsert",
                "content": f"# {slug} 备战讲义\n\n## 核心\n\n内容。\n",
            },
            {
                "path": f"06-quiz/{slug}.json",
                "mode": "upsert",
                "content": quiz_payload(slug, answer=answer, note=f"docs/11-interview/{slug}-prep.html"),
            },
        ],
        "register": {
            "track": {
                slug: {
                    "theme": "interview",
                    "status": "active",
                    "outDir": f"out/{slug}/",
                    "docs": [{"badge": "主", "path": f"11-interview/{slug}-prep.md", "desc": "测试讲义"}],
                    "quizzes": [slug],
                }
            }
        },
    }


class StudioValidationTests(unittest.TestCase):
    def test_path_traversal_and_forbidden_paths_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix="studio-validate-") as td:
            root = Path(td)
            for bad in ("../x.md", "04-practice/../../x.md", "/etc/passwd", ".git/config", "x/.venv/y.md", "x/node_modules/y.md"):
                with self.subTest(path=bad):
                    bundle = {"version": 1, "kind": "note_module", "files": [{"path": bad, "content": "x"}]}
                    preview = validate_and_preview(bundle, root=root)
                    self.assertFalse(preview["ok"])
                    self.assertTrue(preview["errors"])
                    self.assertFalse((root / "x.md").exists())

    def test_bare_quiz_json_auto_wraps_and_invalid_answer_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="studio-quiz-") as td:
            root = Path(td)
            note = root / "11-interview" / "probe-prep.md"
            note.parent.mkdir(parents=True)
            note.write_text("# Probe\n", encoding="utf-8")

            raw = "```json\n" + json.dumps(quiz_payload(), ensure_ascii=False) + "\n```"
            bundle = parse_raw_input(raw)
            self.assertEqual(bundle["kind"], "quiz_only")
            self.assertEqual(bundle["files"][0]["path"], "06-quiz/probe.json")
            self.assertEqual(bundle["files"][0]["mode"], "upsert")
            preview = validate_and_preview(bundle, root=root)
            self.assertTrue(preview["ok"], preview["errors"])

            invalid = parse_raw_input(json.dumps(quiz_payload(answer=2), ensure_ascii=False))
            bad_preview = validate_and_preview(invalid, root=root)
            self.assertFalse(bad_preview["ok"])
            self.assertTrue(any("answer out of range" in e for e in bad_preview["errors"]))

    def test_frontmatter_markdown_auto_wraps(self):
        raw = "---\ntarget_path: 09-general/probe.md\ntitle: Probe\n---\n\n# Probe\n"
        bundle = parse_raw_input("```markdown\n" + raw + "\n```")
        self.assertEqual(bundle["kind"], "note_module")
        self.assertEqual(bundle["files"][0]["path"], "09-general/probe.md")

    def test_files_diff_reports_create_update_unchanged_and_preview_type(self):
        with tempfile.TemporaryDirectory(prefix="studio-diff-") as td:
            root = Path(td)
            target = root / "09-general" / "x.md"
            target.parent.mkdir(parents=True)
            target.write_text("# old\n", encoding="utf-8")
            bundle = {"version": 1, "kind": "note_module", "files": [{"path": "09-general/x.md", "content": "# new\n", "mode": "upsert"}]}
            preview = validate_and_preview(bundle, root=root)
            item = preview["files_diff"][0]
            self.assertEqual(item["action"], "update")
            self.assertEqual(item["preview_type"], "markdown")
            self.assertEqual(item["lines_before"], 1)
            self.assertEqual(item["lines_after"], 1)
            self.assertIn("-# old", item["diff"])
            self.assertIn("+# new", item["diff"])
            self.assertLessEqual(len(item["diff"].splitlines()), 80)

    def test_algo_problem_meta_id_and_cases_are_validated(self):
        bundle = {
            "version": 1,
            "kind": "algo_problem",
            "files": [
                {"path": "08-algorithm/problems/999-probe/meta.json", "content": {"id": "wrong", "tests": []}, "mode": "upsert"},
                {"path": "08-algorithm/problems/999-probe/cases.json", "content": {"tests": []}, "mode": "upsert"},
            ],
        }
        with tempfile.TemporaryDirectory(prefix="studio-algo-") as td:
            preview = validate_and_preview(bundle, root=Path(td))
            self.assertFalse(preview["ok"])
            self.assertTrue(any("meta.id" in e for e in preview["errors"]))
            self.assertTrue(any("tests must be a non-empty list" in e for e in preview["errors"]))

    def test_register_track_rejects_invalid_theme_and_missing_references(self):
        bundle = interview_bundle()
        track = bundle["register"]["track"]["probe"]
        track["theme"] = "bad-theme"
        track["docs"] = [{"path": "11-interview/missing.md"}]
        track["quizzes"] = ["missing-quiz"]
        with tempfile.TemporaryDirectory(prefix="studio-track-invalid-") as td:
            preview = validate_and_preview(bundle, root=Path(td))
            self.assertFalse(preview["ok"])
            self.assertTrue(any("theme must be" in e for e in preview["errors"]))
            self.assertTrue(any("referenced doc" in e for e in preview["errors"]))
            self.assertTrue(any("referenced quiz" in e for e in preview["errors"]))


class StudioImportTests(unittest.TestCase):
    def test_import_bundle_writes_atomically_and_registers_track_without_touching_real_corpus(self):
        with tempfile.TemporaryDirectory(prefix="studio-import-") as td:
            root = Path(td)
            interview = root / "11-interview"
            interview.mkdir(parents=True)
            (interview / "tracks.json").write_text(json.dumps({
                "existing": {"theme": "rn", "status": "active", "docs": [], "quizzes": ["old-quiz"]}
            }, ensure_ascii=False), encoding="utf-8")
            (interview / "README.md").write_text("# 面试备战中心\n", encoding="utf-8")

            result = import_bundle(interview_bundle(), root=root)
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["written_files"], ["11-interview/probe-prep.md", "06-quiz/probe.json"])
            self.assertIn("11-interview/tracks.json", result["updated_registries"])
            self.assertIn("11-interview/README.md", result["updated_registries"])
            self.assertIn("/docs/11-interview/probe-prep.html", result["links"])
            self.assertIn("/quiz/probe.html", result["links"])
            self.assertIn("/theme/interview", result["links"])

            quiz_text = (root / "06-quiz" / "probe.json").read_text(encoding="utf-8")
            self.assertTrue(quiz_text.endswith("\n"))
            self.assertIn('\n  "id": "probe",', quiz_text)
            self.assertEqual(json.loads(quiz_text)["id"], "probe")

            tracks = json.loads((interview / "tracks.json").read_text(encoding="utf-8"))
            self.assertIn("existing", tracks)
            self.assertIn("probe", tracks)
            self.assertEqual(tracks["probe"]["quizzes"], ["probe"])
            readme = (interview / "README.md").read_text(encoding="utf-8")
            self.assertIn("probe-prep.md", readme)
            self.assertIn("/quiz/probe.html", readme)

            again = import_bundle(interview_bundle(), root=root)
            self.assertTrue(again["ok"], again)
            readme2 = (interview / "README.md").read_text(encoding="utf-8")
            self.assertEqual(readme2.count("probe-prep.md"), 1)

    def test_import_validation_error_aborts_before_any_write(self):
        with tempfile.TemporaryDirectory(prefix="studio-invalid-") as td:
            root = Path(td)
            result = import_bundle(interview_bundle(answer=9), root=root)
            self.assertFalse(result["ok"])
            self.assertTrue(result["errors"])
            self.assertFalse((root / "06-quiz").exists())
            self.assertFalse((root / "11-interview" / "probe-prep.md").exists())

    def test_dry_run_returns_preview_without_touching_disk(self):
        with tempfile.TemporaryDirectory(prefix="studio-dry-") as td:
            root = Path(td)
            result = import_bundle(interview_bundle(), root=root, dry_run=True)
            self.assertTrue(result["ok"])
            self.assertTrue(result["dry_run"])
            self.assertEqual(result["written_files"], [])
            self.assertFalse((root / "06-quiz").exists())
            self.assertFalse((root / "11-interview").exists())

    def test_quiz_track_appends_imported_quiz_ids_deduplicated(self):
        with tempfile.TemporaryDirectory(prefix="studio-quiz-track-") as td:
            root = Path(td)
            interview = root / "11-interview"
            interview.mkdir(parents=True)
            (interview / "base.md").write_text("# Base\n", encoding="utf-8")
            (interview / "tracks.json").write_text(json.dumps({
                "base": {"theme": "interview", "docs": [{"path": "11-interview/base.md"}], "quizzes": ["already"]}
            }), encoding="utf-8")
            bundle = {
                "version": 1,
                "kind": "quiz_only",
                "files": [{"path": "06-quiz/newq.json", "content": quiz_payload("newq", note="11-interview/base.md"), "mode": "upsert"}],
                "register": {"quiz_track": "base"},
            }
            for _ in range(2):
                result = import_bundle(bundle, root=root)
                self.assertTrue(result["ok"], result)
            tracks = json.loads((interview / "tracks.json").read_text(encoding="utf-8"))
            self.assertEqual(tracks["base"]["quizzes"], ["already", "newq"])

    def test_module_meta_and_manifest_registrations_merge_cleanly(self):
        with tempfile.TemporaryDirectory(prefix="studio-meta-") as td:
            root = Path(td)
            (root / "03-materials").mkdir(parents=True)
            (root / "03-materials" / "MANIFEST.md").write_text("# 离线资料清单 MANIFEST\n", encoding="utf-8")
            (root / "modules.meta.json").write_text(json.dumps({
                "phases": [], "moduleFlags": {"1": {"core": True}}, "practiceToModules": {"01-x": [1]}
            }), encoding="utf-8")
            bundle = {
                "version": 1,
                "kind": "article_summary",
                "files": [{"path": "03-materials/articles/probe/index.md", "content": "# Probe\n", "mode": "upsert"}],
                "register": {
                    "module_meta": {"practiceToModules": {"01-x": [1, 2]}, "moduleFlags": {"2": {"freq": "高频"}}},
                    "manifest": "| probe | https://example.test/x | articles/probe | ✅ | — | 测试 |",
                },
            }
            result = import_bundle(bundle, root=root)
            self.assertTrue(result["ok"], result)
            meta = json.loads((root / "modules.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["practiceToModules"]["01-x"], [1, 2])
            self.assertEqual(meta["moduleFlags"]["1"], {"core": True})
            self.assertEqual(meta["moduleFlags"]["2"], {"freq": "高频"})
            manifest = (root / "03-materials" / "MANIFEST.md").read_text(encoding="utf-8")
            self.assertIn("articles/probe", manifest)


class StudioPromptTests(unittest.TestCase):
    def test_five_templates_include_schema_facts_and_context_doc(self):
        with tempfile.TemporaryDirectory(prefix="studio-prompts-") as td:
            root = Path(td)
            (root / "11-interview").mkdir(parents=True)
            (root / "11-interview" / "tracks.json").write_text(json.dumps({"probe-track": {}}), encoding="utf-8")
            (root / "08-algorithm").mkdir(parents=True)
            (root / "08-algorithm" / "01-array-binary.md").write_text("# 数组与二分\n", encoding="utf-8")
            (root / "02-notes").mkdir(parents=True)
            (root / "02-notes" / "ctx.md").write_text("上下文" + "A" * 6100, encoding="utf-8")

            self.assertEqual(len(PROMPT_KIND_ORDER), 5)
            for kind in PROMPT_KIND_ORDER:
                with self.subTest(kind=kind):
                    prompt, warnings = render_prompt(kind, context_doc="02-notes/ctx.md", root=root)
                    self.assertEqual(warnings, [])
                    self.assertIn("ContentBundle v1", prompt)
                    self.assertIn('"version": 1', prompt)
                    self.assertIn("probe-track", prompt)
                    self.assertIn("01-array-binary", prompt)
                    self.assertIn("agent", prompt)
                    self.assertIn("algo", prompt)
                    self.assertIn("rn", prompt)
                    self.assertIn("interview", prompt)
                    self.assertIn("上下文", prompt)
                    self.assertIn("资料已截断", prompt)


class StudioClipperTests(unittest.TestCase):
    def test_pasted_html_clip_strips_noise_and_writes_frontmatter(self):
        html = (
            "<html><head><title>Probe title</title><style>x</style><script>bad()</script></head>"
            "<body><article><h2>Heading <a href='#heading'>#</a></h2>"
            "<p>Hello <strong>world</strong></p></article></body></html>"
        )
        md = html_to_markdown(html)
        self.assertIn("## Heading", md)
        self.assertNotIn("bad()", md)
        self.assertNotIn("[#](#heading)", md)
        with tempfile.TemporaryDirectory(prefix="studio-clip-") as td:
            result = clip_source(html=html, slug="probe-clip", root=Path(td))
            self.assertTrue(result["ok"], result)
            written = Path(td) / result["rel_path"]
            self.assertTrue(written.is_file())
            text = written.read_text(encoding="utf-8")
            self.assertIn('title: "Probe title"', text)
            self.assertIn("source_url:", text)
            self.assertIn("fetched_at:", text)


class StudioApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="studio-api-")
        self.root = Path(self.tmp.name)
        self.root_patcher = mock.patch.object(studio_api, "AGENT_ROOT", self.root)
        self.root_patcher.start()
        self.addCleanup(self.root_patcher.stop)
        self.addCleanup(self.tmp.cleanup)
        app = Flask(__name__)
        app.register_blueprint(studio_api.bp)
        self.client = app.test_client()

    def test_prompts_get_and_post(self):
        resp = self.client.get("/api/studio/prompts")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["kinds"]), 5)
        self.assertIn("quiz_only", payload["prompts"])

        resp = self.client.post("/api/studio/prompts", json={"kind": "quiz_only"})
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["kind"], "quiz_only")
        self.assertIn("ContentBundle v1", payload["prompt"])

    def test_preview_accepts_raw_quiz_json(self):
        note = self.root / "11-interview" / "probe-prep.md"
        note.parent.mkdir(parents=True)
        note.write_text("# Probe\n", encoding="utf-8")
        resp = self.client.post("/api/studio/preview", json={"raw_text": json.dumps(quiz_payload(), ensure_ascii=False)})
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertTrue(payload["ok"], payload)
        self.assertEqual(payload["detected_kind"], "quiz_only")
        self.assertEqual(payload["files_diff"][0]["preview_type"], "json")

    def test_import_endpoint_supports_dry_run_then_real_import(self):
        bundle = interview_bundle()
        dry = self.client.post("/api/studio/import", json={"bundle": bundle, "dry_run": True})
        self.assertEqual(dry.status_code, 200, dry.get_data(as_text=True))
        self.assertTrue(dry.get_json()["dry_run"])
        self.assertFalse((self.root / "06-quiz").exists())

        real = self.client.post("/api/studio/import", json={"bundle": bundle})
        self.assertEqual(real.status_code, 200, real.get_data(as_text=True))
        payload = real.get_json()
        self.assertTrue(payload["ok"])
        self.assertTrue((self.root / "06-quiz" / "probe.json").is_file())
        self.assertTrue((self.root / "11-interview" / "tracks.json").is_file())

    def test_file_get_put_and_traversal_403(self):
        for bad in ("../x.md", ".git/config", "/etc/passwd"):
            with self.subTest(path=bad):
                self.assertEqual(self.client.get(f"/api/studio/file?path={bad}").status_code, 403)

        put = self.client.put("/api/studio/file?path=09-general/api-test.md", json={"content": "# API\n"})
        self.assertEqual(put.status_code, 200, put.get_data(as_text=True))
        got = self.client.get("/api/studio/file?path=09-general/api-test.md")
        self.assertEqual(got.status_code, 200)
        self.assertEqual(got.get_json()["content"], "# API\n")

    def test_inbox_post_appends_timestamped_item(self):
        resp = self.client.post("/api/studio/inbox", json={"text": "整理面试错题"})
        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
        payload = resp.get_json()
        self.assertTrue(payload["ok"])
        self.assertRegex(payload["added"][0], r"\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}\]")
        got = self.client.get("/api/studio/inbox")
        self.assertEqual(got.status_code, 200)
        self.assertIn("整理面试错题", got.get_json()["content"])

    def test_upload_image_writes_sibling_assets(self):
        data = io.BytesIO(b"\x89PNG\r\n\x1a\nfake")
        resp = self.client.post(
            "/api/studio/upload-image?doc_rel=02-notes/probe.md",
            data={"file": (data, "probe.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
        payload = resp.get_json()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["rel_markdown_path"].startswith("assets/"))
        self.assertTrue(payload["url"].startswith("/src/02-notes/assets/"))
        self.assertTrue((self.root / payload["path"]).is_file())

    def test_clip_endpoint_accepts_pasted_html(self):
        resp = self.client.post("/api/studio/clip", json={"html": "<title>T</title><article><p>Body</p></article>", "slug": "api-clip"})
        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
        payload = resp.get_json()
        self.assertTrue(payload["ok"])
        self.assertTrue((self.root / payload["rel_path"]).is_file())


if __name__ == "__main__":
    unittest.main()
