"""Content Studio Flask API 蓝图。"""
import posixpath
import secrets
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from flask import Blueprint, current_app, has_app_context, request

from ..config import AGENT_ROOT as CONFIG_AGENT_ROOT
from . import prompts as studio_prompts
from .clipper import clip_source
from .importer import atomic_write_bytes, atomic_write_text, import_bundle, invalidate_corpus_cache
from .validator import parse_raw_input, resolve_target, validate_and_preview

bp = Blueprint("studio", __name__)
AGENT_ROOT = CONFIG_AGENT_ROOT
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def _root():
    if has_app_context() and current_app.config.get("STUDIO_ROOT"):
        return Path(current_app.config["STUDIO_ROOT"]).resolve()
    return Path(AGENT_ROOT).resolve()


def _json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _bundle_from_body(body):
    if isinstance(body.get("bundle"), dict):
        return body["bundle"]
    if isinstance(body.get("raw_text"), str):
        return parse_raw_input(body["raw_text"])
    if body.get("version") == 1 and isinstance(body.get("files"), list):
        return body
    raise ValueError("request JSON must contain raw_text or bundle")


def _error(message, status=400, **extra):
    payload = {"ok": False, "error": str(message)}
    payload.update(extra)
    return payload, status


@bp.route("/api/studio/prompts", methods=["GET", "POST"])
def studio_prompts_endpoint():
    body = _json_body() if request.method == "POST" else {}
    values = dict(request.args)
    values.update(body)
    kind = values.get("kind")
    context_doc = values.get("context_doc") or values.get("doc")
    job_k = values.get("job_k") or values.get("job")
    try:
        if kind:
            return studio_prompts.generate_prompt(kind, context_doc=context_doc, job_k=job_k, root=_root())
        return {
            "ok": True,
            **studio_prompts.prompt_metadata(root=_root()),
            "prompts": studio_prompts.prompt_templates(root=_root()),
        }
    except ValueError as e:
        return _error(e, 400)


@bp.post("/api/studio/preview")
def studio_preview():
    body = _json_body()
    try:
        bundle = _bundle_from_body(body)
    except ValueError as e:
        return _error(e, 400, errors=[str(e)])
    return validate_and_preview(bundle, root=_root())


@bp.post("/api/studio/import")
def studio_import():
    body = _json_body()
    try:
        bundle = _bundle_from_body(body)
    except ValueError as e:
        return _error(e, 400, errors=[str(e)])
    result = import_bundle(bundle, root=_root(), dry_run=bool(body.get("dry_run")))
    return result, 200 if result.get("ok") else 400


@bp.post("/api/studio/clip")
def studio_clip():
    body = _json_body()
    result = clip_source(
        url=body.get("url"),
        arxiv_id=body.get("arxiv_id") or body.get("arxiv"),
        html=body.get("html"),
        slug=body.get("slug"),
        target_dir=body.get("target_dir") or "03-materials/articles",
        root=_root(),
    )
    return result, 200 if result.get("ok") else 400


def _md_target(rel):
    if not rel:
        return None, None, _error("missing path", 400)
    target, norm, err = resolve_target(_root(), rel)
    if err:
        return None, None, _error("forbidden", 403, path=str(rel))
    if not norm.lower().endswith(".md"):
        return None, None, _error("only .md files can be edited", 400, path=norm)
    return target, norm, None


@bp.route("/api/studio/file", methods=["GET", "PUT"])
def studio_file():
    rel = request.args.get("path") or (_json_body().get("path") if request.method == "PUT" else "")
    target, norm, error = _md_target(rel)
    if error:
        return error
    if request.method == "GET":
        if not target.is_file():
            return _error("not found", 404, path=norm)
        try:
            return {
                "ok": True,
                "path": norm,
                "content": target.read_text(encoding="utf-8"),
                "mtime": target.stat().st_mtime,
            }
        except OSError as e:
            return _error(e, 500, path=norm)

    body = _json_body()
    if "content" in body:
        content = body["content"]
    else:
        content = request.get_data(as_text=True)
    if not isinstance(content, str):
        return _error("content must be a string", 400, path=norm)
    try:
        atomic_write_text(target, content)
    except OSError as e:
        return _error(e, 500, path=norm)
    invalidate_corpus_cache(_root())
    return {"ok": True, "path": norm, "bytes": len(content.encode("utf-8")), "mtime": target.stat().st_mtime}


@bp.post("/api/studio/upload-image")
def studio_upload_image():
    upload = request.files.get("file")
    if upload is None:
        return _error("multipart field 'file' is required", 400)
    doc_rel = request.form.get("doc_rel") or request.args.get("doc_rel") or ""
    target_doc, doc_norm, error = _md_target(doc_rel)
    if error:
        return error
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in IMAGE_EXTS:
        return _error(f"unsupported image extension {ext!r}; allowed: {sorted(IMAGE_EXTS)}", 400)
    data = upload.read()
    if not data:
        return _error("empty image", 400)

    name = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(4) + ext
    target = target_doc.parent / "assets" / name
    try:
        atomic_write_bytes(target, data)
    except OSError as e:
        return _error(e, 500)
    rel = target.relative_to(_root()).as_posix()
    doc_dir = posixpath.dirname(doc_norm)
    rel_markdown_path = posixpath.relpath(rel, doc_dir) if doc_dir else rel
    return {
        "ok": True,
        "path": rel,
        "rel_markdown_path": rel_markdown_path,
        "url": "/src/" + quote(rel, safe="/"),
        "markdown": f"![image]({rel_markdown_path})",
    }


def _inbox_file():
    return _root() / "05-tracking" / "inbox.md"


def _read_inbox():
    path = _inbox_file()
    try:
        return path.read_text(encoding="utf-8") if path.is_file() else "", None
    except OSError as e:
        return "", str(e)


@bp.route("/api/studio/inbox", methods=["GET", "POST"])
def studio_inbox():
    if request.method == "GET":
        content, err = _read_inbox()
        if err:
            return _error(err, 500)
        items = [line for line in content.splitlines() if line.lstrip().startswith("- [")]
        return {"ok": True, "path": "05-tracking/inbox.md", "content": content, "items": items}

    body = _json_body()
    value = body.get("text", body.get("item", body.get("content")))
    if value is None and isinstance(body.get("items"), list):
        values = body["items"]
    else:
        values = [value]
    values = [str(v).strip() for v in values if isinstance(v, str) and v.strip()]
    if not values:
        return _error("text/item/content is required", 400)

    content, err = _read_inbox()
    if err:
        return _error(err, 500)
    if not content:
        content = "# Inbox\n\n"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entries = [f"- [{stamp}] {v.replace(chr(10), ' / ')}" for v in values]
    new_content = content.rstrip() + "\n\n" + "\n".join(entries) + "\n"
    try:
        atomic_write_text(_inbox_file(), new_content)
    except OSError as e:
        return _error(e, 500)
    invalidate_corpus_cache(_root())
    return {"ok": True, "path": "05-tracking/inbox.md", "added": entries, "content": new_content}
