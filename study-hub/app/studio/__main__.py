"""Content Studio CLI。

用法：
  python -m app.studio ingest <file> [--dry-run]
  python -m app.studio add-quiz <file> [--track <slug>]
  python -m app.studio clip <url> [--slug <slug>]
  python -m app.studio prompt <kind> [--doc <rel>] [--job <k>]
"""
import argparse
import json
import sys
from pathlib import Path

from .clipper import clip_source
from .importer import import_bundle
from .prompts import PROMPT_KIND_ORDER, render_prompt
from .validator import parse_raw_input


def _print_json(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _read_bundle_file(path):
    try:
        return parse_raw_input(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{path}: {e}") from e


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m app.studio", description="AI-first Content Studio")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ingest = sub.add_parser("ingest", help="导入 ContentBundle/裸quiz/frontmatter markdown 文件")
    p_ingest.add_argument("file")
    p_ingest.add_argument("--dry-run", action="store_true")

    p_quiz = sub.add_parser("add-quiz", help="导入 quiz JSON，可同时挂到面试 track")
    p_quiz.add_argument("file")
    p_quiz.add_argument("--track", help="11-interview/tracks.json 里的 track slug")
    p_quiz.add_argument("--dry-run", action="store_true")

    p_clip = sub.add_parser("clip", help="剪藏网页到 03-materials/articles/<slug>/index.md")
    p_clip.add_argument("url")
    p_clip.add_argument("--slug")
    p_clip.add_argument("--target-dir", default="03-materials/articles")

    p_prompt = sub.add_parser("prompt", help="输出 copy-ready 中文 AI 提示词")
    p_prompt.add_argument("kind", choices=PROMPT_KIND_ORDER)
    p_prompt.add_argument("--doc", dest="context_doc", help="语料内参考文档相对路径")
    p_prompt.add_argument("--job", dest="job_k", help="watch.db jobs.k 岗位 key")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "ingest":
            bundle = _read_bundle_file(args.file)
            result = import_bundle(bundle, dry_run=args.dry_run)
            _print_json(result)
            return 0 if result.get("ok") else 1

        if args.cmd == "add-quiz":
            bundle = _read_bundle_file(args.file)
            if args.track:
                bundle.setdefault("register", {})["quiz_track"] = args.track
            result = import_bundle(bundle, dry_run=args.dry_run)
            _print_json(result)
            return 0 if result.get("ok") else 1

        if args.cmd == "clip":
            result = clip_source(url=args.url, slug=args.slug, target_dir=args.target_dir)
            _print_json(result)
            return 0 if result.get("ok") else 1

        if args.cmd == "prompt":
            prompt, warnings = render_prompt(args.kind, context_doc=args.context_doc, job_k=args.job_k)
            print(prompt, end="")
            for warning in warnings:
                print(f"[warning] {warning}", file=sys.stderr)
            return 0
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
