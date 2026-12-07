"""链接校验: 全量渲染 + 锚点核对 + 未解析链接报告 + 内容结构校验。

`python -m app.learn check`; 有 unresolved 或 validation error 退出码 1。
03-materials/articles/ 是镜像语料, 其锚点缺失只汇总为 mirror_warnings, 不使校验失败。
"""
import json
import re
import time
from urllib.parse import unquote

from .corpus import META_FILE, QUIZ_DIR, ROOT, TOPICS_FILE, TRACKS_FILE, all_md
from .data import parse_tables, read_lines
from .links import new_ctx, rewrite_body
from .render import render_page
from .themes import THEMES


def _load_json(path, label, errors):
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except Exception as e:
        errors.append(f"{label}: invalid JSON ({e})")
        return None


def _note_md(note):
    n = (note or "").lstrip("/")
    if n.startswith("docs/") and n.endswith(".html"):
        return n[len("docs/"):-len(".html")] + ".md"
    if n.endswith(".md"):
        return n
    return None


def _validate_quizzes(errors, pages):
    quizzes_by_id = {}
    ids = set()
    required = {"id", "module", "note", "questions"}
    for f in sorted(QUIZ_DIR.glob("*.json")):
        label = f"06-quiz/{f.name}"
        data = _load_json(f, label, errors)
        if data is None:
            continue
        if not isinstance(data, dict):
            errors.append(f"{label}: top-level value must be an object")
            continue
        missing = sorted(required - set(data))
        if missing:
            errors.append(f"{label}: missing required keys {missing}")
        qid = data.get("id")
        if not isinstance(qid, str) or not qid:
            errors.append(f"{label}: id must be a non-empty string")
        elif qid in ids:
            errors.append(f"{label}: duplicate quiz id {qid}")
        else:
            ids.add(qid)
            quizzes_by_id[qid] = data
        if data.get("theme") is not None and data.get("theme") not in THEMES:
            errors.append(f"{label}: invalid theme {data.get('theme')!r}")
        for key in ("sub", "topic"):
            if data.get(key) is not None and not isinstance(data.get(key), str):
                errors.append(f"{label}: {key} must be a string (sub-topic id)")

        note_rel = _note_md(data.get("note"))
        note_page = None
        if not note_rel:
            errors.append(f"{label}: note must be a docs/*.html or *.md path")
        elif not (ROOT / note_rel).is_file():
            errors.append(f"{label}: note md does not exist: {note_rel}")
        else:
            note_page = pages.get(note_rel)
            if note_page is None:
                try:
                    note_page = render_page(note_rel)
                except Exception as e:
                    errors.append(f"{label}: note md failed to render: {note_rel} ({e})")

        questions = data.get("questions")
        if not isinstance(questions, list):
            errors.append(f"{label}: questions must be a list")
            continue
        for i, q in enumerate(questions, 1):
            qlabel = f"{label} Q{i}"
            if not isinstance(q, dict):
                errors.append(f"{qlabel}: question must be an object")
                continue
            options = q.get("options")
            answer = q.get("answer")
            if not isinstance(options, list) or not options:
                errors.append(f"{qlabel}: options must be a non-empty list")
            elif (not isinstance(answer, int) or isinstance(answer, bool)
                  or not 0 <= answer < len(options)):
                errors.append(f"{qlabel}: answer out of range (answer={answer!r}, options={len(options)})")
            ref = q.get("ref") or ""
            if ref:
                if not isinstance(ref, str) or not ref.startswith("#"):
                    errors.append(f"{qlabel}: ref must be a #anchor")
                elif note_page and unquote(ref[1:]) not in note_page["slugs"]:
                    errors.append(f"{qlabel}: ref anchor {ref} not found in {note_rel}")
    return quizzes_by_id


def _validate_algorithm(errors):
    base = ROOT / "08-algorithm" / "problems"
    if not base.is_dir():
        errors.append("08-algorithm/problems: directory missing")
        return
    ext_map = {".py": "python", ".js": "javascript", ".mjs": "javascript", ".ts": "typescript"}
    dirs = sorted(d for d in base.iterdir()
                  if d.is_dir() and not d.name.startswith(".") and d.name != "__pycache__")
    for d in dirs:
        label = f"08-algorithm/problems/{d.name}"
        meta = _load_json(d / "meta.json", label + "/meta.json", errors)
        if meta is None:
            continue
        if not isinstance(meta, dict):
            errors.append(f"{label}/meta.json: top-level value must be an object")
            continue
        if meta.get("id") != d.name:
            errors.append(f"{label}: directory name != meta.id ({meta.get('id')!r})")

        starters = set()
        for f in sorted(d.glob("starter.*")):
            lang = ext_map.get(f.suffix)
            if lang:
                starters.add(lang)
            else:
                errors.append(f"{label}: unrecognized starter file {f.name}")
        langs = meta.get("langs")
        if not isinstance(langs, list) or not all(isinstance(x, str) for x in langs):
            errors.append(f"{label}: meta.langs must be a list of strings")
        elif set(langs) != starters:
            errors.append(f"{label}: meta.langs {sorted(langs)} != starter.* {sorted(starters)}")

        cases = _load_json(d / "cases.json", label + "/cases.json", errors)
        if cases is None:
            continue
        tests = cases.get("tests") if isinstance(cases, dict) else None
        if not isinstance(tests, list) or not tests:
            errors.append(f"{label}/cases.json: tests must be a non-empty list")
            continue
        meta_fn = meta.get("fn")
        for i, tc in enumerate(tests, 1):
            if not isinstance(tc, dict):
                errors.append(f"{label}/cases.json test {i}: must be an object")
                continue
            fn = tc.get("fn")
            if not isinstance(fn, str) or not fn:
                errors.append(f"{label}/cases.json test {i}: fn must be non-empty")
            elif meta_fn and fn != meta_fn:
                errors.append(f"{label}/cases.json test {i}: fn {fn!r} != meta.fn {meta_fn!r}")


def _validate_interview(errors, quizzes_by_id):
    tracks = _load_json(TRACKS_FILE, "11-interview/tracks.json", errors)
    if tracks is None:
        return
    if not isinstance(tracks, dict):
        errors.append("11-interview/tracks.json: top-level value must be an object")
        return
    registered = set()
    for slug, track in tracks.items():
        label = f"11-interview/tracks.json track {slug}"
        if not isinstance(track, dict):
            errors.append(f"{label}: must be an object")
            continue
        docs = track.get("docs")
        if not isinstance(docs, list):
            errors.append(f"{label}: docs must be a list")
        else:
            for i, doc in enumerate(docs, 1):
                if not isinstance(doc, dict) or not doc.get("path"):
                    errors.append(f"{label}: docs[{i}] must include path")
                    continue
                path = doc["path"]
                registered.add(path)
                if not (ROOT / path).is_file():
                    errors.append(f"{label}: referenced doc does not exist: {path}")
        quiz_ids = track.get("quizzes")
        if not isinstance(quiz_ids, list):
            errors.append(f"{label}: quizzes must be a list")
        else:
            for qid in quiz_ids:
                if qid not in quizzes_by_id:
                    errors.append(f"{label}: referenced quiz id does not exist: {qid}")

    interview_dir = ROOT / "11-interview"
    if interview_dir.is_dir():
        for f in sorted(interview_dir.glob("*.md")):
            if f.name == "README.md":
                continue
            rel = f.relative_to(ROOT).as_posix()
            if rel not in registered:
                errors.append(f"11-interview/{f.name}: not registered in tracks.json")


def _validate_topics(errors, quizzes_by_id):
    if not TOPICS_FILE.is_file():
        return
    topics = _load_json(TOPICS_FILE, "topics.json", errors)
    if not isinstance(topics, dict):
        if topics is not None:
            errors.append("topics.json: top-level value must be an object {theme: [sub]}")
        return
    for tid, decls in topics.items():
        label = f"topics.json theme {tid}"
        if tid not in THEMES:
            errors.append(f"{label}: unknown theme")
            continue
        if not isinstance(decls, list):
            errors.append(f"{label}: value must be a list of sub-topics")
            continue
        for i, d in enumerate(decls, 1):
            dlabel = f"{label}[{i}]"
            if not isinstance(d, dict) or not (d.get("id") or d.get("title")):
                errors.append(f"{dlabel}: must include id or title")
                continue
            for doc in d.get("docs", []) or []:
                path = doc if isinstance(doc, str) else doc.get("path") if isinstance(doc, dict) else None
                if not path:
                    errors.append(f"{dlabel}: docs entry must be path or {{path}}")
                elif not (ROOT / str(path).lstrip("/")).exists():
                    errors.append(f"{dlabel}: referenced doc does not exist: {path}")
            for qid in d.get("quizzes", []) or []:
                if qid not in quizzes_by_id:
                    errors.append(f"{dlabel}: referenced quiz id does not exist: {qid}")


def _validate_modules_meta(errors):
    mm = _load_json(META_FILE, "modules.meta.json", errors)
    if not isinstance(mm, dict):
        if mm is not None:
            errors.append("modules.meta.json: top-level value must be an object")
        return
    practice_map = mm.get("practiceToModules")
    if not isinstance(practice_map, dict):
        errors.append("modules.meta.json: practiceToModules must be an object")
    else:
        for slug in practice_map:
            if not (ROOT / "04-practice" / slug).is_dir():
                errors.append(f"modules.meta.json: practiceToModules directory missing: 04-practice/{slug}")

    expected = {
        "00-original-post/06-zero-to-agent-roadmap.md": ["#", "模块", "重点说明", "学习资料链接"],
        "05-tracking/progress-checklist.md": ["#", "模块", "阶段", "动手实践", "掌握标准", "达标"],
    }
    for rel, header in expected.items():
        try:
            tables = parse_tables(read_lines(rel))
        except OSError as e:
            errors.append(f"{rel}: unreadable ({e})")
            continue
        if not any(t and t[0] == header for t in tables):
            errors.append(f"{rel}: expected table header {header}")


def check():
    t0 = time.time()
    ctx = new_ctx(check_anchors=True)
    pages = {rel: render_page(rel) for rel in all_md()}
    ctx["slugs"] = {rel: p["slugs"] for rel, p in pages.items()}
    ctx["fm_source"] = {rel: (p["fm"] or {}).get("source_url", "")
                        for rel, p in pages.items()}
    n_links = 0
    for page in pages.values():
        body = rewrite_body(page, ctx)
        n_links += len(re.findall(r'(?:href|src)="', body))

    errors = []
    quizzes_by_id = _validate_quizzes(errors, pages)
    _validate_algorithm(errors)
    _validate_interview(errors, quizzes_by_id)
    _validate_topics(errors, quizzes_by_id)
    _validate_modules_meta(errors)

    print(f"pages: {len(pages)} · links scanned: {n_links}")
    print(f"warnings: {len(ctx['warnings'])}")
    for w in ctx["warnings"][:40]:
        print("  warn:", w)
    print(f"mirror_warnings: {len(ctx.get('mirror_warnings', []))}")
    print(f"unresolved: {len(ctx['unresolved'])}")
    for u in ctx["unresolved"][:60]:
        print("  UNRESOLVED:", u)
    print(f"validation errors: {len(errors)}")
    for e in errors[:80]:
        print("  ERROR:", e)
    print(f"externalized (article links -> upstream URL): {len(ctx['externalized'])}")
    print(f"check done in {time.time() - t0:.1f}s")
    return 1 if ctx["unresolved"] or errors else 0
