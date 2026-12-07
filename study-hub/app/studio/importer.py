"""Content Studio 落盘层：原子写文件、注册表合并与语料缓存失效。"""
import copy
import json
import os
import posixpath
import tempfile
from pathlib import Path

from ..config import AGENT_ROOT
from ..learn.themes import THEMES
from .validator import (
    load_json_object,
    normalize_files,
    quiz_track_spec,
    reference_md_path,
    track_mapping,
    validate_and_preview,
)


def atomic_write_text(path: Path, text: str):
    """同目录临时文件 + os.replace，避免读者看到半截文件。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def atomic_write_bytes(path: Path, data: bytes):
    """二进制版原子写（upload-image 用）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def invalidate_corpus_cache(root):
    """只有写真实 AGENT_ROOT 时失效 learn.corpus 指纹；临时测试 root 不碰全局缓存。"""
    try:
        if Path(root).resolve() != Path(AGENT_ROOT).resolve():
            return
        from ..learn import corpus
        corpus._cache["fp"] = None
    except Exception:
        pass


def _json_text(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _load_json_or_default(path, default):
    if not Path(path).is_file():
        return copy.deepcopy(default)
    data, err = load_json_object(path)
    if err:
        raise ValueError(f"{path}: invalid JSON ({err})")
    return copy.deepcopy(data if data is not None else default)


def _coerce_module_ids(modules):
    out = []
    for item in modules or []:
        if isinstance(item, str) and item.isdigit():
            out.append(int(item))
        else:
            out.append(item)
    return out


def _dedupe_append(existing, additions):
    out = list(existing or [])
    seen = set()
    for item in out:
        try:
            seen.add(json.dumps(item, sort_keys=True, ensure_ascii=False))
        except TypeError:
            seen.add(repr(item))
    added = []
    for item in additions or []:
        try:
            key = json.dumps(item, sort_keys=True, ensure_ascii=False)
        except TypeError:
            key = repr(item)
        if key not in seen:
            seen.add(key)
            out.append(item)
            added.append(item)
    return out, added


def _merge_module_meta(base, patch):
    """合并 moduleFlags / practiceToModules，同时兼容单条便捷写法。"""
    merged = copy.deepcopy(base) if isinstance(base, dict) else {}
    merged.setdefault("phases", [])
    merged.setdefault("moduleFlags", {})
    merged.setdefault("practiceToModules", {})
    patch = copy.deepcopy(patch or {})

    if patch.get("practice") and patch.get("modules") is not None:
        practice = patch.pop("practice")
        modules = patch.pop("modules")
        if not isinstance(modules, list):
            modules = [modules]
        cur = merged["practiceToModules"].get(practice, [])
        merged["practiceToModules"][practice], _ = _dedupe_append(cur, _coerce_module_ids(modules))
    if patch.get("module") is not None and isinstance(patch.get("flags"), dict):
        module = str(patch.pop("module"))
        flags = patch.pop("flags")
        cur = merged["moduleFlags"].get(module, {})
        merged["moduleFlags"][module] = _deep_merge(cur, flags)

    for key, value in patch.items():
        if key == "practiceToModules" and isinstance(value, dict):
            for practice, modules in value.items():
                if not isinstance(modules, list):
                    modules = [modules]
                cur = merged["practiceToModules"].get(practice, [])
                merged["practiceToModules"][practice], _ = _dedupe_append(cur, _coerce_module_ids(modules))
        elif key == "moduleFlags" and isinstance(value, dict):
            for module, flags in value.items():
                cur = merged["moduleFlags"].get(str(module), {})
                merged["moduleFlags"][str(module)] = _deep_merge(cur, flags if isinstance(flags, dict) else {"value": flags})
        elif key == "phases" and isinstance(value, list):
            by_id = {p.get("id"): p for p in merged["phases"] if isinstance(p, dict)}
            for phase in value:
                if isinstance(phase, dict) and phase.get("id") in by_id:
                    by_id[phase["id"]].update(phase)
                else:
                    merged["phases"].append(copy.deepcopy(phase))
        elif isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _deep_merge(base, override):
    out = copy.deepcopy(base) if isinstance(base, dict) else {}
    for key, value in (override or {}).items():
        if isinstance(out.get(key), dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _md_cell(text):
    text = str(text or "").replace("\n", " ").strip()
    return text.replace("|", "\\|") or "—"


def _doc_link_from_interview(doc_rel):
    return posixpath.relpath(doc_rel, "11-interview")


def _track_readme_section(slug, track, docs):
    title = track.get("title") or track.get("name") or slug
    rows = []
    for doc in docs:
        doc_rel = reference_md_path(doc.get("path")) or doc.get("path")
        doc_title = doc.get("title") or doc.get("label") or Path(doc_rel).stem.replace("-", " ")
        desc = doc.get("desc") or track.get("description") or "AI 生成备战材料"
        link = _doc_link_from_interview(doc_rel)
        quizzes = []
        for qid in track.get("quizzes") or []:
            quizzes.append(f"[{qid}](/quiz/{qid}.html)")
        quiz_cell = " · ".join(quizzes) if quizzes else "—"
        rows.append(f"| [{_md_cell(doc_title)}]({link}) | {_md_cell(desc)} | {quiz_cell} |")
    table = "| 材料 | 说明 | 配套自测 |\n|---|---|---|\n" + "\n".join(rows)
    return f"## 求职面试备战 · {title}\n\n{table}\n"


def _append_interview_readme(root, mapping):
    if not mapping:
        return False
    readme = Path(root) / "11-interview" / "README.md"
    try:
        text = readme.read_text(encoding="utf-8") if readme.is_file() else "# 面试备战中心\n"
    except OSError:
        text = "# 面试备战中心\n"
    sections = []
    for slug, track in mapping.items():
        missing = []
        for doc in (track or {}).get("docs") or []:
            if not isinstance(doc, dict):
                continue
            doc_rel = reference_md_path(doc.get("path"))
            if not doc_rel:
                continue
            if doc_rel not in text and Path(doc_rel).name not in text:
                missing.append(doc)
        if missing:
            sections.append(_track_readme_section(slug, track, missing))
    if not sections:
        return False
    new_text = text.rstrip() + "\n\n" + "\n".join(s.rstrip() for s in sections) + "\n"
    atomic_write_text(readme, new_text)
    return True


def _manifest_entry(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        entries = [_manifest_entry(v) for v in value]
        return "\n".join(entry for entry in entries if entry).strip()
    if isinstance(value, dict):
        for key in ("markdown", "entry", "row", "text"):
            if isinstance(value.get(key), str) and value[key].strip():
                return value[key].strip()
        name = value.get("name") or value.get("title") or "未命名资料"
        url = value.get("source_url") or value.get("url") or "—"
        path = value.get("path") or value.get("local_path") or "—"
        status = value.get("status") or "✅"
        size = value.get("size") or "—"
        note = value.get("note") or value.get("desc") or ""
        return f"| {_md_cell(name)} | {_md_cell(url)} | {_md_cell(path)} | {_md_cell(status)} | {_md_cell(size)} | {_md_cell(note)} |"
    return ""


def _append_manifest(root, value):
    entry = _manifest_entry(value)
    if not entry:
        return False
    manifest = Path(root) / "03-materials" / "MANIFEST.md"
    text = manifest.read_text(encoding="utf-8") if manifest.is_file() else "# 离线资料清单 MANIFEST\n"
    if entry in text:
        return False
    atomic_write_text(manifest, text.rstrip() + "\n\n" + entry + "\n")
    return True


def _quiz_ids(records):
    out = []
    for rec in records:
        if rec["path"].startswith("06-quiz/") and rec["path"].endswith(".json"):
            payload = rec.get("payload")
            qid = payload.get("id") if isinstance(payload, dict) else None
            if qid and qid not in out:
                out.append(qid)
    return out


def _apply_register(bundle, root, records):
    register = bundle.get("register")
    if not isinstance(register, dict):
        return []
    root = Path(root)
    updated = []

    mapping = track_mapping(register.get("track"))
    spec = quiz_track_spec(register.get("quiz_track"), _quiz_ids(records)) if "quiz_track" in register else None
    if mapping or spec:
        tracks_path = root / "11-interview" / "tracks.json"
        tracks = _load_json_or_default(tracks_path, {})
        dirty = False
        for slug, track in mapping.items():
            tracks[slug] = track
            dirty = True
        if spec and spec.get("track"):
            slug = spec["track"]
            track = tracks.setdefault(slug, {"theme": "interview", "status": "active", "docs": [], "quizzes": []})
            quizzes = track.setdefault("quizzes", [])
            merged, added = _dedupe_append(quizzes, spec.get("quizzes") or [])
            if added:
                track["quizzes"] = merged
                dirty = True
        if dirty:
            atomic_write_text(tracks_path, _json_text(tracks))
            updated.append("11-interview/tracks.json")
        if mapping and _append_interview_readme(root, mapping):
            updated.append("11-interview/README.md")

    if "module_meta" in register:
        meta_path = root / "modules.meta.json"
        base = _load_json_or_default(meta_path, {"phases": [], "moduleFlags": {}, "practiceToModules": {}})
        merged = _merge_module_meta(base, register.get("module_meta") or {})
        atomic_write_text(meta_path, _json_text(merged))
        updated.append("modules.meta.json")

    if "manifest" in register and _append_manifest(root, register.get("manifest")):
        updated.append("03-materials/MANIFEST.md")
    return updated


def _doc_url(rel):
    return "/docs/" + rel[:-3] + ".html" if rel.endswith(".md") else None


def _links(records, bundle):
    urls = []

    def add(url):
        if url and url not in urls:
            urls.append(url)

    for rec in records:
        rel = rec["path"]
        if rel.endswith(".md"):
            add(_doc_url(rel))
        elif rel.startswith("06-quiz/") and rel.endswith(".json"):
            payload = rec.get("payload")
            qid = payload.get("id") if isinstance(payload, dict) else Path(rel).stem
            add(f"/quiz/{qid}.html")
        elif rel.startswith("08-algorithm/problems/"):
            add("/algo/")
    register = bundle.get("register") if isinstance(bundle, dict) else {}
    if isinstance(register, dict):
        for _slug, track in track_mapping(register.get("track")).items():
            theme = track.get("theme") if isinstance(track, dict) else None
            add(f"/theme/{theme if theme in THEMES else 'interview'}")
        if register.get("quiz_track"):
            add("/theme/interview")
    return urls


def import_bundle(bundle: dict, root: Path = AGENT_ROOT, dry_run: bool = False) -> dict:
    """校验 → dry-run/拒绝错误 bundle → 原子写文件 → 合并注册表。"""
    root = Path(root).resolve()
    preview = validate_and_preview(bundle, root=root)
    records, _ = normalize_files(bundle, root) if isinstance(bundle, dict) else ([], [])

    if preview["errors"]:
        return {
            "ok": False,
            "errors": preview["errors"],
            "warnings": preview["warnings"],
            "preview": preview,
            "written_files": [],
            "updated_registries": [],
            "check_summary": {"text": preview["summary"], "errors": len(preview["errors"])},
            "links": [],
        }

    if dry_run:
        out = dict(preview)
        out.update({
            "ok": True,
            "dry_run": True,
            "written_files": [],
            "updated_registries": [],
            "check_summary": {"text": preview["summary"], "errors": 0, "dry_run": True},
            "links": _links(records, bundle),
        })
        return out

    written = []
    try:
        for rec in records:
            atomic_write_text(rec["target"], rec["text"])
            written.append(rec["path"])
        updated = _apply_register(bundle, root, records)
    except Exception as e:
        return {
            "ok": False,
            "errors": [f"import failed after validation: {e}"],
            "warnings": preview["warnings"],
            "preview": preview,
            "written_files": written,
            "updated_registries": [],
            "check_summary": {"text": preview["summary"], "errors": 1},
            "links": [],
        }

    invalidate_corpus_cache(root)
    return {
        "ok": True,
        "written_files": written,
        "updated_registries": updated,
        "check_summary": {
            "text": preview["summary"],
            "errors": 0,
            "warnings": preview["warnings"],
            "written": len(written),
            "registries": len(updated),
        },
        "links": _links(records, bundle),
    }
