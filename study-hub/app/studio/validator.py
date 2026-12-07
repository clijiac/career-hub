"""Content Studio 输入解析、ContentBundle v1 校验与写入前预览。"""
import difflib
import json
import re
from pathlib import Path

from ..config import AGENT_ROOT
from ..learn.themes import THEMES

FORBIDDEN_SEGMENTS = {".git", ".venv", ".pydeps", "node_modules"}
ALLOWED_MODES = {"upsert", "create", "replace"}
QUIZ_REQUIRED = {"id", "module", "note", "questions"}
KNOWN_KINDS = {"interview_pack", "quiz_only", "note_module", "algo_problem", "article_summary"}


def is_version_one(value):
    return isinstance(value, int) and not isinstance(value, bool) and value == 1


def strip_outer_fence(text):
    """去掉整段输入最外层 markdown code fence（内部 fence 原样保留）。"""
    text = (text or "").strip()
    m = re.match(r"\A```[A-Za-z0-9_-]*[ \t]*\r?\n([\s\S]*)\r?\n?```[ \t]*\Z", text)
    return m.group(1).strip() if m else text


def _frontmatter_target(markdown_text):
    text = markdown_text.lstrip("\ufeff\n\r\t ")
    if not text.startswith("---"):
        return None
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            return None
        m = re.match(r"^target_path\s*:\s*(.+?)\s*$", line)
        if m:
            return m.group(1).strip().strip("\"'")
    return None


def parse_raw_input(raw_text: str) -> dict:
    """把 AI 原始输出规整为 ContentBundle v1。

    支持三种输入：标准 bundle JSON、裸 quiz JSON、带 target_path frontmatter 的裸 markdown。
    无法识别时抛 ValueError，调用方把它作为用户输入错误展示。
    """
    text = strip_outer_fence(raw_text)
    if not text:
        raise ValueError("empty input")

    data = None
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        pass

    if isinstance(data, dict):
        if is_version_one(data.get("version")) and isinstance(data.get("files"), list) and data.get("kind"):
            return data
        if all(k in data for k in ("id", "module", "questions")):
            qid = str(data.get("id") or "").strip()
            return {
                "version": 1,
                "kind": "quiz_only",
                "files": [{
                    "path": f"06-quiz/{qid}.json",
                    "content": data,
                    "mode": "upsert",
                }],
            }
        raise ValueError("JSON input is neither a ContentBundle v1 nor a bare quiz object")

    target = _frontmatter_target(text)
    if target:
        return {
            "version": 1,
            "kind": "note_module",
            "files": [{
                "path": target,
                "content": text,
                "mode": "upsert",
            }],
        }
    raise ValueError("input is not valid JSON and has no target_path YAML frontmatter")


def resolve_target(root, rel_path):
    """把 bundle 相对路径解析到 root 内；返回 (target, normalized_rel, error)。"""
    raw = str(rel_path or "").strip()
    if not raw:
        return None, "", "path must be a non-empty relative path"
    if "\x00" in raw:
        return None, "", "path contains NUL"
    slashed = raw.replace("\\", "/")
    if re.match(r"^[A-Za-z]:", slashed) or slashed.startswith("/"):
        return None, "", f"absolute paths are forbidden: {raw}"
    parts = []
    for part in slashed.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            return None, "", f"path traversal is forbidden: {raw}"
        if part.lower() in FORBIDDEN_SEGMENTS:
            return None, "", f"forbidden path segment {part!r}: {raw}"
        if ":" in part or any(ord(ch) < 32 for ch in part):
            return None, "", f"unsafe path segment {part!r}: {raw}"
        parts.append(part)
    if not parts:
        return None, "", "path must name a file inside the corpus root"
    norm = "/".join(parts)
    root_resolved = Path(root).resolve()
    target = (root_resolved / norm).resolve()
    try:
        inside = target.is_relative_to(root_resolved)
    except (OSError, ValueError):
        inside = False
    if not inside:
        return None, norm, f"path escapes corpus root: {raw}"
    return target, norm, None


def json_payload(content):
    """JSON 文件内容统一成 Python payload；返回 (payload, error)。"""
    if isinstance(content, str):
        try:
            return json.loads(content), None
        except ValueError as e:
            return None, f"invalid JSON content: {e}"
    if content is None or isinstance(content, (dict, list, int, float, bool)):
        try:
            json.dumps(content)
        except (TypeError, ValueError) as e:
            return None, f"content is not JSON serializable: {e}"
        return content, None
    return None, f"unsupported JSON content type: {type(content).__name__}"


def content_to_text(content, rel_path):
    """按 importer 的最终写入格式生成文本（.json 统一 pretty-print）。"""
    if str(rel_path).lower().endswith(".json"):
        payload, err = json_payload(content)
        if err is None:
            return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        return content if isinstance(content, str) else str(content)
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, indent=2) + "\n"


def normalize_files(bundle, root):
    """校验并规范化 files 数组。返回 (records, errors)。

    record 包含 target/rel/mode/content/text/payload/json_error，供 preview 与 importer 共用。
    """
    errors = []
    records = []
    if not isinstance(bundle, dict):
        return records, ["bundle must be an object"]
    files = bundle.get("files")
    if not isinstance(files, list) or not files:
        return records, ["bundle.files must be a non-empty list"]

    seen = {}
    for i, entry in enumerate(files, 1):
        label = f"files[{i}]"
        if not isinstance(entry, dict):
            errors.append(f"{label}: file entry must be an object")
            continue
        if "content" not in entry:
            errors.append(f"{label}: missing required key 'content'")
            continue
        target, norm, err = resolve_target(root, entry.get("path"))
        if err:
            errors.append(f"{label}: {err}")
            continue
        if norm in seen:
            errors.append(f"{label}: duplicate path {norm!r} (first seen at files[{seen[norm]}])")
            continue
        seen[norm] = i
        mode = entry.get("mode", "upsert")
        if mode not in ALLOWED_MODES:
            errors.append(f"{label}: unsupported mode {mode!r} (allowed: {sorted(ALLOWED_MODES)})")
        if target.exists() and target.is_dir():
            errors.append(f"{label}: target is a directory: {norm}")
        if mode == "create" and target.exists():
            errors.append(f"{label}: mode=create but target already exists: {norm}")
        if mode == "replace" and not target.exists():
            errors.append(f"{label}: mode=replace but target does not exist: {norm}")

        payload = None
        json_error = None
        if norm.lower().endswith(".json"):
            payload, json_error = json_payload(entry.get("content"))
            if json_error:
                errors.append(f"{label}: {norm}: {json_error}")
        elif not isinstance(entry.get("content"), str):
            errors.append(f"{label}: non-JSON file content must be a string: {norm}")

        records.append({
            "index": i,
            "path": norm,
            "target": target,
            "mode": mode,
            "content": entry.get("content"),
            "text": content_to_text(entry.get("content"), norm),
            "payload": payload,
            "json_error": json_error,
        })
    return records, errors


def preview_type(rel_path):
    suffix = Path(rel_path).suffix.lower()
    if suffix in (".md", ".markdown"):
        return "markdown"
    if suffix == ".json":
        return "json"
    return "code"


def _read_existing(target):
    try:
        if target.is_file():
            return target.read_text(encoding="utf-8", errors="replace"), None
    except OSError as e:
        return "", str(e)
    return "", None


def _unified_diff(rel_path, before, after):
    lines = list(difflib.unified_diff(
        before.splitlines(), after.splitlines(),
        fromfile=f"a/{rel_path}", tofile=f"b/{rel_path}", lineterm="",
    ))
    if len(lines) > 80:
        more = len(lines) - 79
        lines = lines[:79] + [f"... diff truncated ({more} more lines)"]
    return "\n".join(lines)


def note_md_path(note):
    """quiz.note 支持 docs/x.html 或 x.md；返回语料内 md 相对路径。"""
    n = (note or "").strip().lstrip("/") if isinstance(note, str) else ""
    if n.startswith("docs/") and n.endswith(".html"):
        return n[len("docs/"):-len(".html")] + ".md"
    if n.endswith(".md"):
        return n
    return None


def reference_md_path(path):
    """track docs 引用兼容 md 与 docs/*.html 两种写法。"""
    return note_md_path(path) if isinstance(path, str) else None


def scan_quiz_ids(root):
    out = set()
    qdir = Path(root) / "06-quiz"
    if not qdir.is_dir():
        return out
    for f in sorted(qdir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and isinstance(data.get("id"), str) and data["id"]:
            out.add(data["id"])
        else:
            out.add(f.stem)
    return out


def load_json_object(path):
    try:
        if not Path(path).is_file():
            return {}, None
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        return None, str(e)
    if not isinstance(data, dict):
        return None, "top-level value must be an object"
    return data, None


def track_mapping(value):
    """兼容 {slug: track} 映射与 {slug, ...track fields} 单对象两种 register.track 写法。"""
    if value is None:
        return {}
    if isinstance(value, list):
        out = {}
        for item in value:
            out.update(track_mapping(item))
        return out
    if not isinstance(value, dict):
        return {}
    if isinstance(value.get("slug"), str) and value.get("slug"):
        slug = value["slug"]
        if isinstance(value.get("track"), dict):
            track = dict(value["track"])
            for k, v in value.items():
                if k not in ("slug", "track"):
                    track[k] = v
        else:
            track = {k: v for k, v in value.items() if k != "slug"}
        return {slug: track}
    return dict(value)


def quiz_track_spec(value, imported_quiz_ids):
    """兼容 quiz_track: 'slug' 与 quiz_track: {track, quizzes}。"""
    if isinstance(value, str) and value.strip():
        return {"track": value.strip(), "quizzes": list(imported_quiz_ids)}
    if isinstance(value, dict):
        slug = value.get("track") or value.get("slug") or value.get("id")
        quizzes = value.get("quizzes")
        if quizzes is None:
            quizzes = list(imported_quiz_ids)
        return {"track": slug, "quizzes": quizzes}
    return {"track": None, "quizzes": []}


def _validate_quiz_record(rec, root, bundle_paths, errors, warnings):
    rel = rec["path"]
    payload = rec.get("payload")
    if rec.get("json_error"):
        return None
    if not isinstance(payload, dict):
        errors.append(f"{rel}: quiz JSON top-level value must be an object")
        return None
    missing = sorted(QUIZ_REQUIRED - set(payload))
    if missing:
        errors.append(f"{rel}: missing required keys {missing}")
    qid = payload.get("id")
    if not isinstance(qid, str) or not qid.strip():
        errors.append(f"{rel}: id must be a non-empty string")
        qid = None
    else:
        qid = qid.strip()
        if Path(rel).stem != qid:
            warnings.append(f"{rel}: filename stem differs from quiz id {qid!r}")
    if payload.get("theme") is not None and payload.get("theme") not in THEMES:
        errors.append(f"{rel}: invalid theme {payload.get('theme')!r}")

    note_rel = note_md_path(payload.get("note"))
    if not note_rel:
        errors.append(f"{rel}: note must be a docs/*.html or *.md path")
    else:
        note_target, note_norm, note_err = resolve_target(root, note_rel)
        if note_err:
            errors.append(f"{rel}: invalid note path {payload.get('note')!r}: {note_err}")
        elif note_norm not in bundle_paths and not note_target.is_file():
            errors.append(f"{rel}: note target does not exist on disk or in bundle: {note_norm}")

    questions = payload.get("questions")
    if not isinstance(questions, list):
        errors.append(f"{rel}: questions must be a list")
    else:
        for i, q in enumerate(questions, 1):
            qlabel = f"{rel} Q{i}"
            if not isinstance(q, dict):
                errors.append(f"{qlabel}: question must be an object")
                continue
            options = q.get("options")
            answer = q.get("answer")
            if not isinstance(options, list) or not options:
                errors.append(f"{qlabel}: options must be a non-empty list")
            elif not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < len(options):
                errors.append(f"{qlabel}: answer out of range (answer={answer!r}, options={len(options)})")
    return qid


def _load_payload_from_disk(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")), None
    except Exception as e:
        return None, str(e)


def _validate_algo_records(records, root, kind, errors):
    groups = {}
    for rec in records:
        m = re.match(r"^08-algorithm/problems/([^/]+)/(.+)$", rec["path"])
        if m:
            groups.setdefault(m.group(1), {})[m.group(2)] = rec
    if kind == "algo_problem" and not groups:
        errors.append("algo_problem bundle contains no 08-algorithm/problems/<id>/ files")
    for pid, files in sorted(groups.items()):
        label = f"08-algorithm/problems/{pid}"
        meta_rec = files.get("meta.json")
        cases_rec = files.get("cases.json")
        if meta_rec is not None:
            meta, meta_err = meta_rec.get("payload"), meta_rec.get("json_error")
        else:
            meta_path = root / label / "meta.json"
            meta, meta_err = _load_payload_from_disk(meta_path) if meta_path.is_file() else (None, "missing")
        if cases_rec is not None:
            cases, cases_err = cases_rec.get("payload"), cases_rec.get("json_error")
        else:
            cases_path = root / label / "cases.json"
            cases, cases_err = _load_payload_from_disk(cases_path) if cases_path.is_file() else (None, "missing")

        if meta_err:
            errors.append(f"{label}/meta.json: {meta_err}")
        elif not isinstance(meta, dict):
            errors.append(f"{label}/meta.json: top-level value must be an object")
        elif meta.get("id") != pid:
            errors.append(f"{label}: directory name != meta.id ({meta.get('id')!r})")

        if cases_err:
            errors.append(f"{label}/cases.json: {cases_err}")
        elif not isinstance(cases, dict):
            errors.append(f"{label}/cases.json: top-level value must be an object")
        else:
            tests = cases.get("tests")
            if not isinstance(tests, list) or not tests:
                errors.append(f"{label}/cases.json: tests must be a non-empty list")


def _validate_register(bundle, root, records, bundle_quiz_ids, errors, warnings):
    register = bundle.get("register")
    preview = {}
    if register is None:
        return preview
    if not isinstance(register, dict):
        errors.append("bundle.register must be an object")
        return preview

    bundle_paths = {r["path"] for r in records}
    needs_tracks = "track" in register or "quiz_track" in register
    tracks = {}
    if needs_tracks:
        tracks, track_err = load_json_object(Path(root) / "11-interview" / "tracks.json")
        if track_err:
            errors.append(f"11-interview/tracks.json: invalid JSON ({track_err})")
            tracks = {}
    existing_quiz_ids = scan_quiz_ids(root)
    valid_quiz_ids = existing_quiz_ids | set(bundle_quiz_ids)

    if "track" in register:
        mapping = track_mapping(register.get("track"))
        if not mapping:
            errors.append("register.track must be a non-empty {slug: track} mapping")
        try:
            readme_text = (Path(root) / "11-interview" / "README.md").read_text(encoding="utf-8")
        except OSError:
            readme_text = ""
        track_preview = {"slugs": [], "readme_missing_docs": []}
        for slug, track in mapping.items():
            label = f"register.track[{slug!r}]"
            if not isinstance(slug, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]*$", slug):
                errors.append(f"{label}: invalid track slug")
                continue
            if not isinstance(track, dict):
                errors.append(f"{label}: track must be an object")
                continue
            theme = track.get("theme")
            if theme not in THEMES:
                errors.append(f"{label}: theme must be one of {sorted(THEMES)}")
            docs = track.get("docs")
            if not isinstance(docs, list):
                errors.append(f"{label}: docs must be a list")
            else:
                for i, doc in enumerate(docs, 1):
                    if not isinstance(doc, dict) or not doc.get("path"):
                        errors.append(f"{label}: docs[{i}] must include path")
                        continue
                    doc_rel = reference_md_path(doc.get("path"))
                    if not doc_rel:
                        errors.append(f"{label}: docs[{i}].path must be a *.md or docs/*.html path")
                        continue
                    target, norm, err = resolve_target(root, doc_rel)
                    if err:
                        errors.append(f"{label}: docs[{i}].path invalid: {err}")
                    elif norm not in bundle_paths and not target.is_file():
                        errors.append(f"{label}: referenced doc does not exist on disk or in bundle: {norm}")
                    elif norm not in readme_text and Path(norm).name not in readme_text:
                        track_preview["readme_missing_docs"].append(norm)
            quizzes = track.get("quizzes")
            if not isinstance(quizzes, list):
                errors.append(f"{label}: quizzes must be a list")
            else:
                for qid in quizzes:
                    if not isinstance(qid, str) or not qid:
                        errors.append(f"{label}: quiz id must be a non-empty string")
                    elif qid not in valid_quiz_ids:
                        errors.append(f"{label}: referenced quiz id does not exist on disk or in bundle: {qid}")
            track_preview["slugs"].append(slug)
        preview["track"] = track_preview

    if "quiz_track" in register:
        spec = quiz_track_spec(register.get("quiz_track"), bundle_quiz_ids)
        slug = spec.get("track")
        quizzes = spec.get("quizzes")
        if not isinstance(slug, str) or not slug:
            errors.append("register.quiz_track must name a track slug")
        else:
            new_tracks = track_mapping(register.get("track"))
            if slug not in tracks and slug not in new_tracks:
                errors.append(f"register.quiz_track references unknown track: {slug}")
        if not isinstance(quizzes, list):
            errors.append("register.quiz_track quizzes must be a list")
        else:
            for qid in quizzes:
                if qid not in valid_quiz_ids:
                    errors.append(f"register.quiz_track referenced quiz id does not exist on disk or in bundle: {qid}")
        preview["quiz_track"] = {"track": slug, "quizzes": quizzes if isinstance(quizzes, list) else []}

    if "module_meta" in register:
        if not isinstance(register.get("module_meta"), dict):
            errors.append("register.module_meta must be an object")
        preview["module_meta"] = {"keys": sorted(register.get("module_meta") or {})}

    if "manifest" in register:
        manifest = register.get("manifest")
        if not isinstance(manifest, (str, dict, list)):
            errors.append("register.manifest must be a string, object, or list")
        preview["manifest"] = True
    return preview


def validate_and_preview(bundle: dict, root: Path = AGENT_ROOT) -> dict:
    """校验 bundle 并计算每个文件的 unified diff 预览；不写磁盘。"""
    root = Path(root).resolve()
    errors = []
    warnings = []

    if not isinstance(bundle, dict):
        return {
            "ok": False,
            "detected_kind": "invalid",
            "summary": "invalid bundle: top-level value must be an object",
            "files_diff": [],
            "register_preview": {},
            "errors": ["bundle must be an object"],
            "warnings": [],
        }

    if not is_version_one(bundle.get("version")):
        errors.append("bundle.version must be integer 1")
    kind = bundle.get("kind")
    if not isinstance(kind, str) or not kind:
        errors.append("bundle.kind must be a non-empty string")
        kind = "unknown"
    elif kind not in KNOWN_KINDS:
        warnings.append(f"bundle.kind is not a known studio kind: {kind}")

    records, file_errors = normalize_files(bundle, root)
    errors.extend(file_errors)

    files_diff = []
    for rec in records:
        before, read_err = _read_existing(rec["target"])
        if read_err:
            warnings.append(f"{rec['path']}: existing file unreadable ({read_err})")
        after = rec["text"]
        exists = rec["target"].is_file()
        action = "unchanged" if exists and before == after else ("update" if exists else "create")
        files_diff.append({
            "path": rec["path"],
            "action": action,
            "lines_before": len(before.splitlines()) if exists else 0,
            "lines_after": len(after.splitlines()),
            "diff": "" if action == "unchanged" else _unified_diff(rec["path"], before, after),
            "preview_type": preview_type(rec["path"]),
        })

    bundle_paths = {r["path"] for r in records}
    bundle_quiz_ids = []
    for rec in records:
        if rec["path"].startswith("06-quiz/") and rec["path"].endswith(".json"):
            qid = _validate_quiz_record(rec, root, bundle_paths, errors, warnings)
            if qid:
                if qid in bundle_quiz_ids:
                    errors.append(f"duplicate quiz id in bundle: {qid}")
                else:
                    bundle_quiz_ids.append(qid)
    if kind == "quiz_only" and not any(r["path"].startswith("06-quiz/") for r in records):
        errors.append("quiz_only bundle must write at least one 06-quiz/*.json file")

    _validate_algo_records(records, root, kind, errors)
    register_preview = _validate_register(bundle, root, records, bundle_quiz_ids, errors, warnings)

    counts = {"create": 0, "update": 0, "unchanged": 0}
    for item in files_diff:
        counts[item["action"]] += 1
    summary = (
        f"{kind}: {len(files_diff)} file(s) "
        f"({counts['create']} create, {counts['update']} update, {counts['unchanged']} unchanged); "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
    )
    return {
        "ok": not errors,
        "detected_kind": kind,
        "summary": summary,
        "stats": {
            "files": len(files_diff),
            **counts,
            "errors": len(errors),
            "warnings": len(warnings),
        },
        "files_diff": files_diff,
        "register_preview": register_preview,
        "errors": errors,
        "warnings": warnings,
    }
