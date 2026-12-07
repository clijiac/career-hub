"""Offline core regression tests for study-hub (stdlib unittest only)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

from app.algo import api as algo_api
from app.jobs import browser_fetch, collector, db as jobdb, dp_engine, matcher
from app.jobs.collector import classify_tracks
from app.learn import corpus
from app.learn.links import inject_checkboxes
from app.learn.themes import COOKIE as THEME_COOKIE
from app.web import app as flask_app


def bump_mtime(path):
    ns = path.stat().st_mtime_ns + 1_000_000_000
    os.utime(path, ns=(ns, ns))


class KeywordBoundaryTests(unittest.TestCase):
    @staticmethod
    def hit_names(job):
        _score, hits = matcher.score_job(job)
        return {h.partition("·")[0] for h in hits}

    def test_javascript_does_not_trigger_java_or_backend(self):
        job = {
            "title": "JavaScript Frontend Engineer",
            "category": "",
            "description": "Modern JavaScript and TypeScript application development",
        }
        self.assertNotIn("backend", classify_tracks(job))
        hits = self.hit_names(job)
        self.assertNotIn("java", hits)
        self.assertIn("javascript", hits)
        self.assertIn("typescript", hits)
        self.assertFalse(matcher.kw_in_text("java", "JavaScript"))

    def test_mysql_postgresql_do_not_trigger_sql_server(self):
        for text in ("MySQL database administration", "PostgreSQL database administration"):
            with self.subTest(text=text):
                job = {"title": "Database Administrator", "category": "", "description": text}
                self.assertNotIn("sql server", self.hit_names(job))
                self.assertFalse(matcher.kw_in_text("sql server", text))

    def test_learn_does_not_trigger_rn(self):
        job = {
            "title": "Learn Platform Engineer",
            "category": "",
            "description": "Build a learn portal for education users",
        }
        self.assertNotIn("react native", self.hit_names(job))
        self.assertFalse(matcher.kw_in_text("rn", "learn"))

    def test_dotnet_react_native_typescript_match(self):
        backend_job = {
            "title": "C# .NET Backend Engineer",
            "category": "",
            "description": "ASP.NET Web API",
        }
        self.assertIn("backend", classify_tracks(backend_job))
        self.assertIn("c#", self.hit_names(backend_job))

        mobile_job = {
            "title": "React Native TypeScript Mobile Engineer",
            "category": "",
            "description": "React Native mobile application",
        }
        self.assertIn("frontend", classify_tracks(mobile_job))
        hits = self.hit_names(mobile_job)
        self.assertIn("react native", hits)
        self.assertIn("typescript", hits)

        for kw, text in (
            ("c#", "C#"),
            (".net", ".NET"),
            ("react native", "React Native"),
            ("typescript", "TypeScript"),
        ):
            with self.subTest(kw=kw, text=text):
                self.assertTrue(matcher.kw_in_text(kw, text))


class ServeTreeTests(unittest.TestCase):
    def test_nested_directory_links_are_prefix_stable(self):
        client = flask_app.test_client()
        for path in ("/src/04-practice/", "/src/04-practice/01-nano-agent/"):
            with self.subTest(path=path):
                resp = client.get(path)
                self.assertEqual(resp.status_code, 200)
                body = resp.get_data(as_text=True)
                hrefs = re.findall(r'href="([^"]+)"', body)
                self.assertTrue(hrefs, "directory listing should contain links")
                for href in hrefs:
                    self.assertTrue(href.startswith(path), href)
                    self.assertNotIn("04-practice/04-practice", href)
                    self.assertNotIn("01-nano-agent/01-nano-agent", href)

    def test_dotdot_traversal_is_forbidden(self):
        client = flask_app.test_client()
        for path in (
            "/src/../study-hub",
            "/src/04-practice/../../study-hub",
            "/src/%2e%2e/study-hub",
        ):
            with self.subTest(path=path):
                self.assertEqual(client.get(path).status_code, 403)


class CorpusFingerprintTests(unittest.TestCase):
    def assert_fingerprint_mtime_detected(self, target, fp_index):
        with tempfile.TemporaryDirectory(prefix="study-hub-fp-") as td:
            root = Path(td)
            quiz_dir = root / "06-quiz"
            tracks_dir = root / "11-interview"
            quiz_dir.mkdir(parents=True)
            tracks_dir.mkdir(parents=True)
            quiz_file = quiz_dir / "01-probe.json"
            meta_file = root / "modules.meta.json"
            tracks_file = tracks_dir / "tracks.json"
            quiz_file.write_text("{}", encoding="utf-8")
            meta_file.write_text("{}", encoding="utf-8")
            tracks_file.write_text("{}", encoding="utf-8")
            targets = {"quiz": quiz_file, "meta": meta_file, "tracks": tracks_file}

            patchers = (
                mock.patch.object(corpus, "_walk_md", return_value=[("fixed.md", 123)]),
                mock.patch.object(corpus, "QUIZ_DIR", quiz_dir),
                mock.patch.object(corpus, "META_FILE", meta_file),
                mock.patch.object(corpus, "TRACKS_FILE", tracks_file),
            )
            with ExitStack() as stack:
                for patcher in patchers:
                    stack.enter_context(patcher)
                before = corpus._fingerprint()[0]
                bump_mtime(targets[target])
                after = corpus._fingerprint()[0]
            self.assertNotEqual(before[fp_index], after[fp_index])

    def test_fingerprint_detects_data_file_mtime_changes(self):
        for target, fp_index in (("quiz", 3), ("meta", 4), ("tracks", 5)):
            with self.subTest(target=target):
                self.assert_fingerprint_mtime_detected(target, fp_index)


class MatcherCacheTests(unittest.TestCase):
    def test_cv_keywords_reload_when_resume_mtime_changes(self):
        original_cache = matcher._cv_kw_cache
        try:
            with tempfile.TemporaryDirectory(prefix="study-hub-cv-") as td:
                resume = Path(td) / "resume.json"
                resume.write_text(
                    json.dumps({"skills": [{"name": "probe", "keywords": ["cacheprobealpha"]}]}),
                    encoding="utf-8",
                )
                with mock.patch.dict(matcher.CFG, {"cv_file": str(resume)}):
                    matcher._cv_kw_cache = (None, None)
                    first = matcher._load_cv_keywords()
                    first_key = matcher._cv_kw_cache[0]
                    self.assertIn("cacheprobealpha", first)
                    self.assertNotIn("cacheprobebeta", first)

                    resume.write_text(
                        json.dumps({"skills": [{"name": "probe", "keywords": ["cacheprobebeta"]}]}),
                        encoding="utf-8",
                    )
                    bump_mtime(resume)
                    second = matcher._load_cv_keywords()
                    second_key = matcher._cv_kw_cache[0]

                    self.assertIsNot(first, second)
                    self.assertNotEqual(first_key, second_key)
                    self.assertIn("cacheprobebeta", second)
                    self.assertNotIn("cacheprobealpha", second)
        finally:
            matcher._cv_kw_cache = original_cache


class CheckboxIdTests(unittest.TestCase):
    @staticmethod
    def checkbox_ids(fragment):
        return re.findall(r'data-cb-id="([^"]+)"', fragment)

    def test_checkbox_ids_are_deterministic_and_insert_stable(self):
        source = (
            "<h2>Tasks</h2><ul>"
            "<li>[ ] Alpha item</li>"
            "<li>[x] Beta item</li>"
            "</ul>"
        )
        first = inject_checkboxes(source)
        second = inject_checkboxes(source)
        first_ids = self.checkbox_ids(first)
        self.assertEqual(first_ids, self.checkbox_ids(second))
        self.assertEqual(len(first_ids), 2)
        self.assertTrue(all(first_ids))

        prepended = inject_checkboxes(
            "<h2>Tasks</h2><ul>"
            "<li>[ ] Zero prepended</li>"
            "<li>[ ] Alpha item</li>"
            "<li>[x] Beta item</li>"
            "</ul>"
        )
        prepended_ids = self.checkbox_ids(prepended)
        self.assertEqual(len(prepended_ids), 3)
        self.assertEqual(first_ids, prepended_ids[1:])


def write_parity_problem(td):
    root = Path(td)
    parent = root / "problems"
    pdir = parent / "999-parity"
    pdir.mkdir(parents=True)
    shutil.copyfile(algo_api.PROBLEMS / "lc_common.py", parent / "lc_common.py")
    shutil.copyfile(algo_api.PROBLEMS / "lc_common.mjs", parent / "lc_common.mjs")

    cases = {
        "tests": [
            {
                "name": "eq-object-key-order",
                "fn": "solveEq",
                "args": [],
                "expect": {"a": 1, "b": {"x": [1, 2], "y": "z"}},
                "mode": "eq",
            },
            {
                "name": "set-numeric",
                "fn": "solveNumericSet",
                "args": [[3, 1, 2, 2]],
                "expect": [1, 2, 3],
                "mode": "set",
            },
            {
                "name": "set-strings",
                "fn": "solveStringSet",
                "args": [["b", "a", "b"]],
                "expect": ["a", "b"],
                "mode": "set",
            },
            {
                "name": "unordered",
                "fn": "solveUnordered",
                "args": [],
                "expect": [["eat", "tea"], ["tan"]],
                "mode": "unordered",
            },
        ]
    }
    (pdir / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    (pdir / "meta.json").write_text(json.dumps({"id": pdir.name}), encoding="utf-8")

    py_file = root / "submission.py"
    py_file.write_text(
        'print("debug")\n'
        "\n"
        "def solveEq():\n"
        '    return {"b": {"y": "z", "x": [1, 2]}, "a": 1}\n'
        "\n"
        "def solveNumericSet(values):\n"
        "    return list(reversed(values))\n"
        "\n"
        "def solveStringSet(values):\n"
        "    return list(reversed(values))\n"
        "\n"
        "def solveUnordered():\n"
        '    return [["tan"], ["tea", "eat"]]\n',
        encoding="utf-8",
    )
    js_file = root / "submission.mjs"
    js_file.write_text(
        'console.log("debug");\n'
        "\n"
        "export function solveEq() {\n"
        '  return { b: { y: "z", x: [1, 2] }, a: 1 };\n'
        "}\n"
        "\n"
        "export function solveNumericSet(values) {\n"
        "  return [...values].reverse();\n"
        "}\n"
        "\n"
        "export function solveStringSet(values) {\n"
        "  return [...values].reverse();\n"
        "}\n"
        "\n"
        "export function solveUnordered() {\n"
        '  return [["tan"], ["tea", "eat"]];\n'
        "}\n",
        encoding="utf-8",
    )
    return parent, pdir, py_file, js_file


class DualRunnerTests(unittest.TestCase):
    def run_runner(self, command, pdir, code_file, result_file):
        completed = subprocess.run(
            command + [str(pdir), str(code_file), "--out", str(result_file)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        self.assertEqual(
            completed.returncode,
            0,
            f"runner exited {completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}",
        )
        self.assertTrue(
            result_file.is_file(),
            f"result.json missing\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}",
        )
        raw = result_file.read_text(encoding="utf-8")
        self.assertEqual(raw, raw.strip())
        self.assertTrue(raw.startswith("{"), raw)
        self.assertTrue(raw.endswith("}"), raw)
        self.assertNotIn("debug", raw)
        self.assertNotIn("\n", raw)
        payload = json.loads(raw)
        self.assertIs(payload.get("ok"), True)
        self.assertIn("debug", completed.stdout)
        return payload

    def test_python_and_js_runners_have_parity_and_isolated_result_json(self):
        with tempfile.TemporaryDirectory(prefix="study-hub-algo-") as td:
            _parent, pdir, py_file, js_file = write_parity_problem(td)
            py_payload = self.run_runner(
                [sys.executable, str(algo_api.RUNNER)],
                pdir,
                py_file,
                Path(td) / "result-py.json",
            )
            js_payload = self.run_runner(
                [algo_api._node(), str(algo_api.RUNNER_MJS)],
                pdir,
                js_file,
                Path(td) / "result-js.json",
            )
            self.assertEqual(py_payload, js_payload)
            self.assertEqual(
                [r["name"] for r in py_payload["results"]],
                ["eq-object-key-order", "set-numeric", "set-strings", "unordered"],
            )
            self.assertTrue(all(r["ok"] for r in py_payload["results"]))

    def test_api_algo_run_returns_stdout_without_contaminating_result(self):
        with tempfile.TemporaryDirectory(prefix="study-hub-algo-api-") as td:
            parent, _pdir, py_file, js_file = write_parity_problem(td)
            client = flask_app.test_client()
            with mock.patch.object(algo_api, "PROBLEMS", parent):
                for lang, code_file in (("python", py_file), ("javascript", js_file)):
                    with self.subTest(lang=lang):
                        resp = client.post(
                            "/api/algo/run",
                            json={
                                "id": "999-parity",
                                "lang": lang,
                                "code": code_file.read_text(encoding="utf-8"),
                            },
                        )
                        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
                        payload = resp.get_json()
                        self.assertIsNotNone(payload)
                        self.assertIs(payload.get("ok"), True)
                        self.assertIn("stdout", payload)
                        self.assertIn("debug", payload["stdout"])
                        self.assertNotIn('"ok"', payload["stdout"])


class FlaskSmokeTests(unittest.TestCase):
    @staticmethod
    def response_body(resp):
        try:
            return resp.get_data(as_text=True)
        finally:
            resp.close()

    def test_theme_switch_endpoints_reach_their_home_pages(self):
        markers = {
            "agent": "AGENT://LEARNING",
            "algo": "ALGO://TRAINING",
            "rn": "RN://PREP",
            "interview": "INTERVIEW://PREP",
        }
        for tid, marker in markers.items():
            with self.subTest(theme=tid):
                client = flask_app.test_client()
                resp = client.get(f"/theme/{tid}")
                self.assertEqual(resp.status_code, 302)
                self.assertIn(f"{THEME_COOKIE}={tid}", resp.headers.get("Set-Cookie", ""))
                home = client.get("/legacy/")
                self.assertEqual(home.status_code, 200)
                self.assertIn(marker, self.response_body(home))

    def test_primary_pages_render_and_include_progress_hooks(self):
        client = flask_app.test_client()
        for path in (
            "/legacy/quiz/index.html",
            "/legacy/docs/11-interview/class8-prep.html",
            "/legacy/jobs/",
            "/legacy/algo/",
        ):
            with self.subTest(path=path):
                resp = client.get(path)
                self.assertEqual(resp.status_code, 200)
                self.response_body(resp)

        home = client.get("/legacy/")
        self.assertEqual(home.status_code, 200)
        home_body = self.response_body(home)
        quiz_ids = re.search(r'data-theme-quiz-ids="([^"]+)"', home_body)
        self.assertIsNotNone(quiz_ids)
        self.assertTrue(quiz_ids.group(1))

        algo_doc = client.get("/legacy/docs/08-algorithm/README.html")
        self.assertEqual(algo_doc.status_code, 200)
        self.assertRegex(self.response_body(algo_doc), r'data-cb-id="[^"]+"')

        jobs = client.get("/legacy/jobs/")
        self.assertEqual(jobs.status_code, 200)
        self.assertIn('<script src="/assets/panel.js"></script>', self.response_body(jobs))

    def test_spa_shell_is_default_for_learning_and_tool_pages(self):
        with mock.patch.dict(os.environ, {"STUDY_HUB_LEGACY": "0"}):
            client = flask_app.test_client()
            for path in ("/", "/jobs/", "/algo/", "/studio"):
                with self.subTest(path=path):
                    resp = client.get(path)
                    self.assertEqual(resp.status_code, 200)
                    body = self.response_body(resp)
                    self.assertIn("STUDY://HUB", body)
                    self.assertIn("/static/", body)

            home = client.get("/")
            home_body = self.response_body(home)
            asset = re.search(r'<script defer src="(/static/js/[^"]+)"', home_body)
            self.assertIsNotNone(asset)
            asset_resp = client.get(asset.group(1))
            self.assertEqual(asset_resp.status_code, 200)
            asset_resp.close()

    def test_learn_v2_api_payloads(self):
        client = flask_app.test_client()
        bootstrap_resp = client.get("/api/learn/bootstrap")
        self.assertEqual(bootstrap_resp.status_code, 200)
        bootstrap = bootstrap_resp.get_json()
        self.assertIsNotNone(bootstrap)
        for key in ("themes", "current_theme", "meta", "tracks", "totals", "notes_tree", "dirs"):
            self.assertIn(key, bootstrap)

        home_resp = client.get("/api/learn/home?theme=interview")
        self.assertEqual(home_resp.status_code, 200)
        home = home_resp.get_json()
        self.assertIsNotNone(home)
        self.assertEqual(home.get("theme"), "interview")
        self.assertIsInstance(home.get("tracks"), list)
        self.assertTrue(home["tracks"])

        doc_resp = client.get("/api/learn/doc?path=02-notes/01-agent-overview.md")
        self.assertEqual(doc_resp.status_code, 200)
        doc = doc_resp.get_json()
        self.assertIsNotNone(doc)
        for key in ("rel", "title", "html", "headings", "siblings", "crumbs", "page_key", "section"):
            self.assertIn(key, doc)
        self.assertEqual(doc["rel"], "02-notes/01-agent-overview.md")
        self.assertEqual(doc["page_key"], "docs/02-notes/01-agent-overview.md")
        self.assertTrue(doc["html"])
        self.assertIsInstance(doc["headings"], list)

    def test_study_hub_legacy_env_restores_legacy_shell(self):
        with mock.patch.dict(os.environ, {"STUDY_HUB_LEGACY": "1"}):
            client = flask_app.test_client()
            home = client.get("/")
            self.assertEqual(home.status_code, 200)
            home_body = self.response_body(home)
            self.assertIn("data-theme-quiz-ids=", home_body)
            self.assertNotIn("STUDY://HUB", home_body)

            jobs = client.get("/jobs/")
            self.assertEqual(jobs.status_code, 200)
            self.assertIn('<script src="/assets/panel.js"></script>', self.response_body(jobs))

            algo = client.get("/algo/")
            self.assertEqual(algo.status_code, 200)
            self.assertNotIn("STUDY://HUB", self.response_body(algo))

    def test_api_config_and_bad_pagination(self):
        client = flask_app.test_client()
        config = client.get("/api/config")
        self.assertEqual(config.status_code, 200)
        payload = config.get_json()
        self.assertIsNotNone(payload)
        self.assertIn("jd_rules", payload)
        self.assertIn("statuses", payload)
        self.assertTrue(payload["statuses"])

        bad = client.get("/api/jobs?page=bad&size=bad")
        self.assertNotEqual(bad.status_code, 500)
        self.assertEqual(bad.status_code, 200)
        bad_payload = bad.get_json()
        self.assertIsNotNone(bad_payload)
        self.assertIn("items", bad_payload)


class BrowserFetchDrissionTests(unittest.TestCase):
    def test_no_playwright_or_patchright_references_remain(self):
        root = Path(__file__).resolve().parent.parent
        for rel in ("app/jobs/dp_engine.py", "app/jobs/browser_fetch.py", "app/jobs/sources.py", "requirements.txt"):
            text = (root / rel).read_text(encoding="utf-8").lower()
            self.assertNotIn("playwright", text, rel)
            self.assertNotIn("patchright", text, rel)

    def test_build_options_domestic_and_intl_ports_profiles_and_clean_args(self):
        with tempfile.TemporaryDirectory(prefix="study-hub-dp-prof-") as td:
            dom_dir = Path(td) / "dom"
            intl_dir = Path(td) / "intl"
            with mock.patch.dict(
                dp_engine.CFG,
                {
                    "browser_domestic_port": 9422,
                    "browser_intl_port": 9423,
                    "browser_profile_domestic": str(dom_dir),
                    "browser_profile_intl": str(intl_dir),
                    "browser_attach_domestic": "",
                    "browser_attach_intl": "",
                    "browser_headless": True,
                    "proxy": "http://127.0.0.1:1080",
                },
            ):
                co_dom = dp_engine.build_options("domestic")
                self.assertEqual(co_dom.address, "127.0.0.1:9422")
                self.assertEqual(Path(co_dom.user_data_path), dom_dir)
                self.assertTrue(dom_dir.is_dir())
                self.assertFalse(getattr(co_dom, "is_auto_port", False))
                self.assertFalse(co_dom.proxy)
                args_dom = " ".join(co_dom.arguments)
                self.assertNotIn("--test-type", args_dom)
                self.assertNotIn("AutomationControlled", args_dom)
                self.assertNotIn("--no-sandbox", args_dom)

                co_intl = dp_engine.build_options("intl")
                self.assertEqual(co_intl.address, "127.0.0.1:9423")
                self.assertEqual(Path(co_intl.user_data_path), intl_dir)
                self.assertTrue(intl_dir.is_dir())
                self.assertEqual(co_intl.proxy, "http://127.0.0.1:1080")

    def test_packet_json_and_site_parsers_accept_dict_and_string(self):
        boss_payload = {
            "zpData": {
                "jobInfo": {
                    "encryptId": "abc123def",
                    "jobName": "Agent Engineer",
                    "postDescription": "Build LLM agents with Python.",
                    "locationName": "上海",
                    "salaryDesc": "30-50K",
                    "experienceName": "3-5年",
                    "degreeName": "本科",
                    "skills": ["Python", "LLM"],
                    "publishTime": "2026-12-01 10:00:00",
                },
                "brandComInfo": {"brandName": "AcmeAI"},
                "bossInfo": {"name": "张先生", "title": "CTO", "activeTimeDesc": "刚刚活跃"},
            }
        }
        lp_payload = {
            "data": {
                "data": {
                    "jobCardList": [
                        {
                            "job": {
                                "jobId": 987654,
                                "title": "高级前端工程师",
                                "link": "https://www.liepin.com/job/987654.shtml",
                                "dq": "杭州",
                                "salary": "25-40k",
                                "requireWorkYears": "3-5年",
                                "requireEduLevel": "本科",
                                "refreshTime": "2026-12-01",
                            },
                            "comp": {"compName": "BetaTech"},
                            "recruiter": {"recruiterName": "李女士", "recruiterTitle": "HRBP"},
                        }
                    ]
                }
            }
        }

        class FakeResp:
            def __init__(self, body):
                self.body = body

        class FakePacket:
            def __init__(self, body):
                self.response = FakeResp(body)

        self.assertEqual(dp_engine.extract_packet_json(FakePacket(boss_payload)), boss_payload)
        self.assertEqual(
            dp_engine.extract_packet_json(FakePacket(json.dumps(boss_payload).encode("utf-8"))),
            boss_payload,
        )
        self.assertIsNone(dp_engine.extract_packet_json(FakePacket("not-json")))

        for raw in (boss_payload, json.dumps(boss_payload)):
            parsed = browser_fetch.parse_boss_detail(raw)
            self.assertIsNotNone(parsed)
            self.assertEqual(parsed["source"], "boss直聘")
            self.assertEqual(parsed["job_id"], "abc123def")
            self.assertEqual(parsed["company"], "AcmeAI")
            self.assertIn("[HR 张先生 CTO 刚刚活跃]", parsed["description"])

        for raw in (lp_payload, json.dumps(lp_payload)):
            items = browser_fetch.parse_liepin_resp(raw)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["source"], "猎聘")
            self.assertEqual(items[0]["job_id"], "987654")
            self.assertEqual(items[0]["company"], "BetaTech")

    def test_circuit_breaker_trips_and_resets(self):
        cb = dp_engine.CircuitBreaker(max_failures=3, name="probe")
        self.assertFalse(cb.record_failure("err1"))
        self.assertFalse(cb.record_failure("err2"))
        self.assertFalse(cb.tripped)
        cb.record_success()
        self.assertFalse(cb.record_failure("err1"))
        self.assertFalse(cb.record_failure("err2"))
        self.assertTrue(cb.record_failure("err3"))
        self.assertTrue(cb.tripped)

    def test_known_ids_skips_only_jobs_with_description(self):
        with tempfile.TemporaryDirectory(prefix="study-hub-known-") as td:
            db_path = Path(td) / "watch.db"
            con = jobdb.sqlite3.connect(db_path)
            con.execute(
                "CREATE TABLE jobs (k TEXT PRIMARY KEY, source TEXT, description TEXT)"
            )
            con.execute(
                "INSERT INTO jobs VALUES (?, ?, ?)",
                ("boss直聘::id_full", "boss直聘", "A" * 80),
            )
            con.execute(
                "INSERT INTO jobs VALUES (?, ?, ?)",
                ("boss直聘::id_short", "boss直聘", "too short"),
            )
            con.execute(
                "INSERT INTO jobs VALUES (?, ?, ?)",
                ("猎聘::lp1", "猎聘", "B" * 80),
            )
            con.commit()
            con.close()

            def _open_tmp():
                return jobdb.sqlite3.connect(db_path)

            prev_override = dp_engine.SESSION.skip_seen_override
            try:
                dp_engine.SESSION.skip_seen_override = None
                with mock.patch.object(jobdb, "con", side_effect=_open_tmp), mock.patch.dict(
                    dp_engine.CFG, {"browser_skip_seen": True}
                ):
                    self.assertEqual(browser_fetch._known_ids("boss直聘"), {"id_full"})
                    self.assertEqual(browser_fetch._known_ids("猎聘"), {"lp1"})

                with mock.patch.object(jobdb, "con", side_effect=_open_tmp), mock.patch.dict(
                    dp_engine.CFG, {"browser_skip_seen": False}
                ):
                    self.assertEqual(browser_fetch._known_ids("boss直聘"), set())

                dp_engine.SESSION.skip_seen_override = False
                with mock.patch.object(jobdb, "con", side_effect=_open_tmp), mock.patch.dict(
                    dp_engine.CFG, {"browser_skip_seen": True}
                ):
                    self.assertEqual(browser_fetch._known_ids("boss直聘"), set())
            finally:
                dp_engine.SESSION.skip_seen_override = prev_override

    def test_login_mode_waits_for_all_sites_independently(self):
        class FakeStates:
            is_alive = True

        class FakeTab:
            def __init__(self, url, cookies, login_present=False):
                self.url = url
                self._cookies = cookies
                self.login_present = login_present
                self.states = FakeStates()

            def get(self, url):
                self.url = url

            def cookies(self, all_domains=False, all_info=False):
                return self._cookies

            def ele(self, locator, index=1, timeout=None):
                if self.login_present and ("login" in locator or "sign-switch" in locator):
                    return object()
                return None

            def run_js(self, _js):
                return 0

        boss_tab = FakeTab(
            "https://www.zhipin.com/web/geek/jobs",
            [{"name": "wt2", "value": "ok", "domain": ".zhipin.com"}],
            login_present=False,
        )
        liepin_tab = FakeTab(
            "https://www.liepin.com",
            [],
            login_present=True,
        )

        class FakeBrowser:
            def __init__(self, tab1, tab2):
                self.latest_tab = tab1
                self._tab2 = tab2

            def new_tab(self):
                return self._tab2

        fake_browser = FakeBrowser(boss_tab, liepin_tab)
        sleep_calls = 0

        def fake_sleep(_sec):
            nonlocal sleep_calls
            sleep_calls += 1
            if sleep_calls == 2:
                # 模拟用户在第 2 次轮询后才完成猎聘登录
                liepin_tab.login_present = False
                liepin_tab._cookies = [{"name": "UniqueKey", "value": "lp_ok", "domain": ".liepin.com"}]

        with mock.patch.object(dp_engine.SESSION, "get_browser", return_value=fake_browser), mock.patch.object(
            dp_engine.SESSION, "close_all"
        ) as close_mock, mock.patch.object(browser_fetch.time, "sleep", side_effect=fake_sleep), mock.patch.dict(
            dp_engine.CFG, {"browser_wait_login_sec": 30}
        ):
            browser_fetch.login_mode(domestic=True, intl=False, targets={"boss", "liepin"}, keep_session=True)
            # 前 2 次猎聘未登录 -> 不会因为 boss 已登录而提前退出; 完成猎聘后连续 2 次确认退出
            self.assertGreaterEqual(sleep_calls, 3)
            close_mock.assert_not_called()

    def test_prelogin_browser_respects_mode_and_targets(self):
        with mock.patch.object(browser_fetch, "login_mode") as lm:
            with mock.patch.dict(collector.CFG, {"browser_prelogin_mode": "never"}):
                collector.prelogin_browser(["boss", "liepin"], keep_session=True)
                lm.assert_not_called()

            with mock.patch.dict(collector.CFG, {"browser_prelogin_mode": "auto"}):
                collector.prelogin_browser(["boss", "liepin"], keep_session=True)
                lm.assert_not_called()

            with mock.patch.dict(collector.CFG, {"browser_prelogin_mode": "always"}):
                collector.prelogin_browser(["boss", "tencent"], keep_session=True)
                lm.assert_called_once_with(
                    domestic=True,
                    intl=False,
                    targets={"boss"},
                    keep_session=True,
                )


if __name__ == "__main__":
    unittest.main()
