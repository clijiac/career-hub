"""算法判题 API + 判题页: /api/algo/* 子进程调 runner.*, /algo/ 发 ui/algo.html。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from flask import Blueprint, redirect, request, send_file

from ..config import ROOT
from ..learn.corpus import ROOT as CORPUS_ROOT

bp = Blueprint("algo", __name__)
PROBLEMS = CORPUS_ROOT / "08-algorithm" / "problems"
ALGO_UI = ROOT / "ui" / "algo.html"
HERE = Path(__file__).parent
RUNNER = HERE / "runner.py"
RUNNER_MJS = HERE / "runner.mjs"


def _node():
    """node.exe 定位: tools/ 内置副本 → PATH → ALGO_NODE → fnm 版本目录。
    tools/node.exe 是给 IIS app pool 用的 (它读不到用户 PATH 和用户 profile)。"""
    bundled = ROOT / "tools" / "node.exe"
    if bundled.exists():
        return str(bundled)
    hit = shutil.which("node")
    if hit:
        return hit
    env = os.environ.get("ALGO_NODE")
    if env and Path(env).exists():
        return env
    candidates = sorted(Path(os.path.expandvars("%APPDATA%")).glob(
        "fnm/node-versions/*/installation/node.exe"))
    return str(candidates[-1]) if candidates else "node"

LANGS = {
    "python": {"ext": ".py", "runner": None},
    "javascript": {"ext": ".mjs", "runner": "mjs"},
    "typescript": {"ext": ".ts", "runner": "mjs"}, # node>=22.18 原生擦类型
}


def _problem_dir(pid):
    d = (PROBLEMS / (pid or "")).resolve()
    if not str(d).startswith(str(PROBLEMS.resolve())) or not (d / "meta.json").exists():
        return None
    return d


@bp.get("/api/algo/problems")
def algo_problems():
    out = []
    for d in sorted(PROBLEMS.iterdir()) if PROBLEMS.exists() else []:
        m = d / "meta.json"
        if m.exists():
            j = json.loads(m.read_text(encoding="utf-8"))
            out.append({k: j.get(k) for k in
                        ("id", "title", "difficulty", "chapter", "lc", "url", "hot")})
    return {"problems": out}


@bp.get("/api/algo/problem")
def algo_problem():
    d = _problem_dir(request.args.get("id", ""))
    if not d:
        return {"error": "unknown problem"}, 404
    j = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    ext_map = {".py": "python", ".js": "javascript", ".mjs": "javascript", ".ts": "typescript"}
    starters = {}
    for f in d.glob("starter.*"):
        lang = ext_map.get(f.suffix)
        if lang:
            starters[lang] = f.read_text(encoding="utf-8")
    j["starters"] = starters
    return j


@bp.post("/api/algo/run")
def algo_run():
    body = request.get_json(force=True) or {}
    d = _problem_dir(body.get("id", ""))
    if not d:
        return {"error": "unknown problem"}, 404
    lang = body.get("lang", "python")
    if lang not in LANGS:
        return {"error": f"unsupported lang: {lang}"}, 400
    code = body.get("code", "")
    if not code.strip():
        return {"error": "empty code"}, 400

    spec = LANGS[lang]
    if spec["runner"] is None:
        cmd = [sys.executable, str(RUNNER), str(d)]
    else:
        # JS/TS: 头部注入 lc_common 具名导入 (ListNode/l2n/t2n 等对提交代码可见)
        common_url = (PROBLEMS / "lc_common.mjs").resolve().as_uri()
        code = (f"import {{ ListNode, TreeNode, l2n, n2l, t2n, n2t }} "
                f"from {json.dumps(common_url)};\n") + code
        cmd = [_node(), str(RUNNER_MJS), str(d)]

    with tempfile.TemporaryDirectory(prefix="algo_") as td:
        cf = Path(td) / ("sub" + spec["ext"])
        result_file = Path(td) / "result.json"
        cf.write_text(code, encoding="utf-8")
        try:
            r = subprocess.run(
                cmd + [str(cf), "--out", str(result_file)],
                capture_output=True, text=True, timeout=10, cwd=td,
                encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return {"ok": False, "stage": "timeout",
                    "error": "运行超时 (>10s)--检查死循环或复杂度过高"}
        except FileNotFoundError as e:
            return {"ok": False, "stage": "env",
                    "error": f"运行时缺失: {e} (JavaScript/TypeScript 需要 node)"}
        result_text = ""
        if result_file.exists():
            result_text = result_file.read_text(encoding="utf-8", errors="replace")

    def parse_json(text):
        text = (text or "").strip()
        if not text.startswith("{"):
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    payload = parse_json(result_text) or parse_json(r.stdout)
    stdout = r.stdout.strip()[:2000]
    if payload is not None:
        if stdout:
            payload["stdout"] = stdout
        return payload
    resp = {"ok": False, "stage": "crash",
            "error": (r.stderr or r.stdout or "无输出").strip()[-2000:]}
    if stdout:
        resp["stdout"] = stdout
    return resp


@bp.get("/algo")
def algo_root():
    return redirect("/algo/")


@bp.get("/algo/")
def algo_page():
    return send_file(ALGO_UI)
