"""JD 跟踪 AI runner: localagent(devin) 异步轮询 + openai_compat 同步双轨。

代理坑: 用户会话常带 HTTP_PROXY=127.0.0.1:1080 —— requests 会把它用在
localhost 上。凡走 localagent 的请求一律用 trust_env=False 的 Session。

运行状态机: running → finished(已取回原始输出) → imported(已回写库)
                     ↘ error / stopped
sync_run 用「进程内锁 + SQL 原子 UPDATE 认领」双保险, watcher 线程与 UI 轮询
并发调用也不会重复导入。
"""
import json
import threading
import time
import uuid
from datetime import datetime

import requests

from ..config import CFG, ROOT
from .db import con
from .prompts_track import TASK_KINDS, build_track_prompt, import_track_ai_output

LOCALAGENT = CFG.get("localagent_url", "http://127.0.0.1:8898")
POLL_INTERVAL = 4.0
WATCH_TIMEOUT = 30 * 60

_run_locks = {}
_run_locks_guard = threading.Lock()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _session():
    """绕过 HTTP_PROXY 的本地 Session (localagent 专用)。"""
    s = requests.Session()
    s.trust_env = False
    return s


def _lock_for(run_id):
    with _run_locks_guard:
        return _run_locks.setdefault(run_id, threading.Lock())


def _run_row(c, run_id):
    r = c.execute("SELECT * FROM job_ai_runs WHERE id=?", (run_id,)).fetchone()
    return dict(r) if r else None


def _remote_id(row):
    rid = row.get("id") or ""
    return rid.split(":", 1)[1] if row.get("engine") == "devin" and ":" in rid else rid


# ---------------- 引擎探测 ----------------

def ai_engines_status():
    """探测可用 AI 引擎: devin(localagent) + openai_compat(可选配置)。"""
    engines = []
    devin = {"id": "devin", "label": "Devin (localagent)", "online": False,
             "models": [], "error": ""}
    try:
        r = _session().get(LOCALAGENT + "/ai/models", timeout=3)
        if r.ok:
            data = r.json()
            models = data.get("models") if isinstance(data, dict) else data
            devin["models"] = models if isinstance(models, list) else []
            devin["default_model"] = data.get("default_model", "") if isinstance(data, dict) else ""
            devin["installed"] = bool(data.get("installed", True)) if isinstance(data, dict) else True
            devin["online"] = bool(devin["installed"])
        else:
            devin["error"] = f"HTTP {r.status_code}"
    except requests.RequestException as e:
        devin["error"] = f"localagent 不在线: {e.__class__.__name__}"
    engines.append(devin)

    compat = (CFG.get("ai") or {}).get("openai_compat") or {}
    engines.append({
        "id": "openai_compat", "label": "OpenAI 兼容接口",
        "online": bool(compat.get("base_url") and compat.get("api_key")),
        "configured": bool(compat),
        "base_url": compat.get("base_url", ""),
        "model": compat.get("model", ""),
    })
    return {"ok": True, "engines": engines, "task_kinds": list(TASK_KINDS)}


# ---------------- 启动 ----------------

def _insert_run(c, run_id, job_k, task_kind, engine, model, prompt):
    c.execute(
        "INSERT INTO job_ai_runs(id,job_k,task_kind,engine,model,status,"
        "prompt_preview,recent_steps,started_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (run_id, job_k, task_kind, engine, model, "running",
         prompt[:600], "[]", _now()))


def start_run(job_k, task_kind, *, engine="devin", model="", effort="",
              custom_focus="", agent_root=None):
    """启动一次 AI 任务。devin 走 localagent 异步 + watcher; openai_compat 同步。"""
    built = build_track_prompt(job_k, task_kind, custom_focus=custom_focus,
                               agent_root=agent_root)
    if not built.get("ok"):
        return built
    prompt = built["prompt"]

    if engine == "devin":
        return _start_devin(job_k, task_kind, model, effort, prompt, agent_root)
    if engine == "openai_compat":
        return _start_openai_compat(job_k, task_kind, model, prompt, agent_root)
    return {"ok": False, "error": f"unknown engine: {engine}"}


def _start_devin(job_k, task_kind, model, effort, prompt, agent_root):
    permission = "research" if task_kind == "research" else "readonly"
    body = {"task": prompt, "cwd": str(ROOT.parent),
            "permission_mode": permission, "job_k": job_k, "kind": task_kind}
    if model:
        body["model"] = model
    if effort:
        body["effort"] = effort
    try:
        r = _session().post(LOCALAGENT + "/ai/run", json=body, timeout=15)
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if not r.ok:
            raise RuntimeError((data.get("err") or data.get("error") or r.text[:200]))
        remote = data.get("run_id") or data.get("id") or ""
        if not remote:
            raise RuntimeError("localagent /ai/run 未返回 run_id")
    except Exception as e:
        run_id = f"devin:err-{uuid.uuid4().hex[:12]}"
        c = con()
        try:
            _insert_run(c, run_id, job_k, task_kind, "devin", model, prompt)
            c.execute("UPDATE job_ai_runs SET status='error', error=?, finished_at=? WHERE id=?",
                      (f"localagent 启动失败: {e}", _now(), run_id))
            c.commit()
            row = _run_row(c, run_id)
        finally:
            c.close()
        return {"ok": False, "error": str(e), "run": row}

    run_id = f"devin:{remote}"
    c = con()
    try:
        _insert_run(c, run_id, job_k, task_kind, "devin", model, prompt)
        c.commit()
        row = _run_row(c, run_id)
    finally:
        c.close()
    _spawn_watcher(run_id, agent_root)
    return {"ok": True, "run": row}


def _start_openai_compat(job_k, task_kind, model, prompt, agent_root):
    compat = (CFG.get("ai") or {}).get("openai_compat") or {}
    base = (compat.get("base_url") or "").rstrip("/")
    key = compat.get("api_key") or ""
    use_model = model or compat.get("model") or ""
    if not base or not key:
        return {"ok": False, "error": "openai_compat 未配置 (config.json ai.openai_compat)"}
    run_id = f"oai:{uuid.uuid4().hex[:12]}"
    c = con()
    try:
        _insert_run(c, run_id, job_k, task_kind, "openai_compat", use_model, prompt)
        c.commit()
    finally:
        c.close()
    try:
        r = requests.post(
            base + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": use_model,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=180)
        data = r.json()
        if not r.ok:
            raise RuntimeError(str(data)[:300])
        output = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
    except Exception as e:
        c = con()
        try:
            c.execute("UPDATE job_ai_runs SET status='error', error=?, finished_at=? WHERE id=?",
                      (f"openai_compat 调用失败: {e}", _now(), run_id))
            c.commit()
            row = _run_row(c, run_id)
        finally:
            c.close()
        return {"ok": False, "error": str(e), "run": row}
    c = con()
    try:
        c.execute("UPDATE job_ai_runs SET status='finished', raw_output=?, finished_at=? WHERE id=?",
                  (output, _now(), run_id))
        c.commit()
    finally:
        c.close()
    return sync_run(run_id, agent_root=agent_root)


# ---------------- 轮询 / 同步 / 回写 ----------------

def _fetch_remote(row):
    """查一次 remote 状态 → dict(status, output, steps, error) 或 None(网络失败)。"""
    if row.get("engine") != "devin":
        return None
    try:
        r = _session().get(f"{LOCALAGENT}/ai/status",
                           params={"run_id": _remote_id(row)}, timeout=10)
        if not r.ok:
            return {"status": "running", "steps": [f"poll HTTP {r.status_code}"]}
        data = r.json()
    except requests.RequestException as e:
        return {"status": "running", "steps": [f"poll fail: {e.__class__.__name__}"]}
    remote_status = (data.get("status") or "").lower()
    raw_steps = data.get("recent_steps") or data.get("steps") or []
    if not isinstance(raw_steps, list):
        raw_steps = [str(raw_steps)]
    steps = []
    for s in raw_steps[-20:]:
        if isinstance(s, dict):
            label = s.get("label") or s.get("kind") or ""
            st = s.get("status") or ""
            steps.append(f"{label} ({st})" if st else str(label))
        else:
            steps.append(str(s)[:200])
    out_text = data.get("final_text") or data.get("output") or data.get("result") or ""
    if remote_status in ("done", "finished", "completed", "success"):
        return {"status": "finished", "output": out_text, "steps": steps}
    if remote_status in ("error", "failed", "crashed"):
        return {"status": "error",
                "error": data.get("error") or data.get("err") or "remote error",
                "output": out_text, "steps": steps}
    if remote_status in ("stopped", "cancelled", "canceled"):
        return {"status": "stopped", "output": out_text, "steps": steps}
    return {"status": "running", "steps": steps}


def _claim_and_import(c, row, agent_root):
    """原子认领 finished 行 → 导入 → 写状态。返回 (claimed, import_result)。"""
    cur = c.execute(
        "UPDATE job_ai_runs SET status='importing' WHERE id=? AND status='finished'",
        (row["id"],))
    c.commit()
    if cur.rowcount != 1:
        return False, None
    result = import_track_ai_output(row["job_k"], row["task_kind"],
                                    row.get("raw_output") or "",
                                    agent_root=agent_root)
    now = _now()
    if result.get("ok"):
        summary = json.dumps({k: v for k, v in result.items() if k != "result"},
                             ensure_ascii=False)[:500]
        c.execute("UPDATE job_ai_runs SET status='imported', result_summary=?, "
                  "error='' WHERE id=?", (summary, row["id"]))
    else:
        c.execute("UPDATE job_ai_runs SET status='finished', error=? WHERE id=?",
                  (result.get("error") or "import failed", row["id"]))
    c.commit()
    return True, result


def sync_run(run_id, *, agent_root=None):
    """同步一次 run: 拉 remote 状态 + 完成后自动回写。可安全并发/重复调用。"""
    with _lock_for(run_id):
        c = con()
        try:
            row = _run_row(c, run_id)
            if not row:
                return {"ok": False, "error": "run 不存在", "run": None}
            if row["status"] == "running":
                remote = _fetch_remote(row)
                if remote:
                    steps = json.dumps(remote.get("steps") or [], ensure_ascii=False)
                    st = remote["status"]
                    if st == "running":
                        c.execute("UPDATE job_ai_runs SET recent_steps=? WHERE id=?",
                                  (steps, run_id))
                    else:
                        c.execute(
                            "UPDATE job_ai_runs SET status=?, raw_output=?, "
                            "recent_steps=?, error=?, finished_at=? WHERE id=?",
                            (st, remote.get("output") or row["raw_output"], steps,
                             remote.get("error") or "", _now(), run_id))
                    c.commit()
                    row = _run_row(c, run_id)
            result = None
            if row and row["status"] == "finished" and (row.get("raw_output") or "").strip():
                _claimed, result = _claim_and_import(c, row, agent_root)
                row = _run_row(c, run_id)
            out = {"ok": True, "run": row}
            if result is not None:
                out["import"] = result
            return out
        finally:
            c.close()


def _watch_loop(run_id, agent_root):
    deadline = time.time() + WATCH_TIMEOUT
    while time.time() < deadline:
        try:
            out = sync_run(run_id, agent_root=agent_root)
        except Exception:
            return
        if not out.get("ok") or (out.get("run") or {}).get("status") != "running":
            return
        time.sleep(POLL_INTERVAL)


def _spawn_watcher(run_id, agent_root):
    t = threading.Thread(target=_watch_loop, args=(run_id, agent_root),
                         daemon=True, name=f"ai-run-{run_id[:24]}")
    t.start()
    return t


def stop_run(run_id):
    """请求 remote 停止并把本地行标记 stopped。"""
    with _lock_for(run_id):
        c = con()
        try:
            row = _run_row(c, run_id)
            if not row:
                return {"ok": False, "error": "run 不存在"}
            remote_err = ""
            if row["engine"] == "devin" and row["status"] == "running":
                try:
                    _session().post(f"{LOCALAGENT}/ai/stop",
                                    json={"run_id": _remote_id(row)}, timeout=5)
                except requests.RequestException as e:
                    remote_err = f"remote stop 失败: {e.__class__.__name__}"
            c.execute("UPDATE job_ai_runs SET status='stopped', error=?, finished_at=? "
                      "WHERE id=?", (remote_err, _now(), run_id))
            c.commit()
            return {"ok": True, "run": _run_row(c, run_id)}
        finally:
            c.close()


def reimport_run(run_id, raw_text=None, *, agent_root=None):
    """用 (新)raw_text 重新触发回写导入。"""
    with _lock_for(run_id):
        c = con()
        try:
            row = _run_row(c, run_id)
            if not row:
                return {"ok": False, "error": "run 不存在"}
            if raw_text is not None:
                c.execute("UPDATE job_ai_runs SET raw_output=? WHERE id=?",
                          (raw_text, run_id))
                c.commit()
                row = _run_row(c, run_id)
            if not (row.get("raw_output") or "").strip():
                return {"ok": False, "error": "无 raw_output 可导入", "run": row}
            if row["status"] not in ("finished", "imported", "stopped", "error"):
                return {"ok": False, "error": f"状态 {row['status']} 不可导入", "run": row}
            c.execute("UPDATE job_ai_runs SET status='finished' WHERE id=?", (run_id,))
            c.commit()
            row = _run_row(c, run_id)
            _claimed, result = _claim_and_import(c, row, agent_root)
            return {"ok": bool(result and result.get("ok")), "import": result,
                    "run": _run_row(c, run_id)}
        finally:
            c.close()
