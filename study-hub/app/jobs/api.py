"""岗位 API + 面板页: /api/jobs|fav|status|sources|stats|collect|eval → db/matcher/collector/careerops。"""
import re
import threading
from datetime import datetime, timedelta

import requests

from flask import Blueprint, redirect, request, send_file

from ..config import CFG, ROOT, tracks
from ..learn.corpus import ROOT as AGENT
from ..learn.data import modules_map
from . import careerops
from . import collector as watch  # 复用采集: run_once / SOURCES / CFG
from . import skills as SK
from .sources import BROWSER_SOURCES, SOURCES
from .db import con, get_meta, set_meta
from .matcher import score_job

bp = Blueprint("jobs", __name__)
UI = ROOT / "ui" / "index.html"
LEARN_BASE = CFG.get("learn_base", "")


# ---------------- 面板 + 学习站深链 ----------------

def learn_urls():
    """扫描 agent-learning 源目录, 建立 模块编号 -> 页面 URL。
    02-notes/NN-*.md 用模块号 int, 09-general/0N-*.md 用 gN。"""
    urls = {}
    d = AGENT / "02-notes"
    if d.is_dir():
        for f in d.glob("*.md"):
            m = re.match(r"(\d+)-", f.name)
            if m:
                urls[int(m.group(1))] = f"{LEARN_BASE}/docs/02-notes/{f.stem}.html"
    d = AGENT / "09-general"
    if d.is_dir():
        for f in d.glob("*.md"):
            m = re.match(r"0*(\d+)-", f.name)
            if m and f.name != "README.md":
                urls[f"g{m.group(1)}"] = f"{LEARN_BASE}/docs/09-general/{f.stem}.html"
    urls["_algo"] = f"{LEARN_BASE}/docs/08-algorithm/README.html"
    urls["_quiz"] = f"{LEARN_BASE}/quiz/index.html"
    return urls


@bp.get("/jobs")
def jobs_root():
    return redirect("/jobs/")


@bp.get("/jobs/")
def panel():
    return send_file(UI)


# ---------------- 岗位查询 ----------------

JCOLS = ("j.k, j.source, j.company, j.title, j.url, j.location, j.salary, "
         "j.publish_time, j.track, j.first_seen, j.description, "
         "COALESCE(j.contact,'') AS contact, "
         "COALESCE(j.status,'') AS status, "
         "COALESCE(f.fav,0) AS fav, COALESCE(f.note,'') AS note, "
         "COALESCE(t.tracked,0) AS tracked, "
         "COALESCE(t.round_label,'') AS round_label, "
         "COALESCE(t.next_action,'') AS next_action")
JOIN = ("FROM jobs j LEFT JOIN fav f ON f.k = j.k "
        "LEFT JOIN job_tracking t ON t.k = j.k")


def int_arg(name, default=0):
    try:
        return int(request.args.get(name, default) or default)
    except (TypeError, ValueError):
        return default


@bp.get("/api/jobs")
def jobs():
    source = request.args.get("source", "")
    q = request.args.get("q", "")
    city = request.args.get("city", "")
    fav = int_arg("fav", 0)
    days = int_arg("days", 0)
    track = request.args.get("track", "")
    page = max(1, int_arg("page", 1))
    size = min(max(1, int_arg("size", 50)), 200)
    where, args = [], []
    if source:
        where.append("j.source = ?"); args.append(source)
    if track:
        where.append("(','||j.track||',') LIKE ?"); args.append(f"%,{track},%")
    if q:
        where.append("(j.title LIKE ? OR j.company LIKE ? OR j.description LIKE ?)")
        args += [f"%{q}%"] * 3
    if city:
        where.append("j.location LIKE ?"); args.append(f"%{city}%")
    if fav:
        where.append("COALESCE(f.fav,0) = 1")
    status = request.args.get("status", "")
    if status:
        where.append("j.status = ?"); args.append(status)
    if days:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        where.append("j.first_seen >= ?"); args.append(cutoff)
    sort_match = request.args.get("sort") == "match"
    min_match = int_arg("min_match", 0)
    w = ("WHERE " + " AND ".join(where)) if where else ""
    c = con()
    if sort_match or min_match:
        # 评分要走 Python: 全量取匹配行 → 打分 → 过滤/排序 → 切片分页
        rows = c.execute(
            f"SELECT {JCOLS} {JOIN} {w} ORDER BY j.publish_time DESC, j.first_seen DESC",
            args).fetchall()
    else:
        total = c.execute(f"SELECT COUNT(*) {JOIN} {w}", args).fetchone()[0]
        rows = c.execute(
            f"SELECT {JCOLS} {JOIN} {w} ORDER BY j.publish_time DESC, j.first_seen DESC "
            f"LIMIT ? OFFSET ?", args + [size, (page - 1) * size]).fetchall()
    c.close()
    items = []
    for r in rows:
        d = dict(r)
        d["match"], d["match_hits"] = score_job(d)
        d.pop("description", None)  # JD 只用于打分, 不进列表 payload
        items.append(d)
    if min_match:
        items = [d for d in items if d["match"] >= min_match]
    if sort_match:
        items.sort(key=lambda d: (d["match"], d["publish_time"] or "",
                                  d["first_seen"] or ""), reverse=True)
    if sort_match or min_match:
        total = len(items)
        items = items[(page - 1) * size: page * size]
    return {"total": total, "page": page, "items": items}


@bp.get("/api/job")
def job_detail():
    k = request.args.get("k", "")
    c = con()
    try:
        r = c.execute(f"SELECT {JCOLS} {JOIN} WHERE j.k=?", (k,)).fetchone()
    finally:
        c.close()
    return dict(r) if r else ({"error": "not found"}, 404)


@bp.post("/api/fav")
def set_fav():
    body = request.get_json(force=True, silent=True) or {}
    k = body.get("k") or ""
    c = con()
    c.execute("""INSERT INTO fav(k,fav,note,updated_at) VALUES(?,?,?,?)
                 ON CONFLICT(k) DO UPDATE SET fav=excluded.fav,
                   note=CASE WHEN excluded.note='' THEN fav.note ELSE excluded.note END,
                   updated_at=excluded.updated_at""",
              (k, int(body.get("fav", 1)), body.get("note", ""),
               datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    c.commit(); c.close()
    return {"ok": True}


STATUS_OPTIONS = [("", "未处理"), ("preparing", "准备中"), ("applied", "已投"),
                  ("screening", "筛选/沟通"), ("assessment", "笔试/作业"),
                  ("interview", "面试中"), ("offer", "Offer"),
                  ("rejected", "已拒"), ("withdrawn", "已撤回")]
JOB_STATUSES = {v for v, _label in STATUS_OPTIONS if v}
STATUS_LABELS = dict(STATUS_OPTIONS)


@bp.post("/api/status")
def set_status():
    """投递状态: 非空即自动进入 job_tracking + 记 status_change 事件。"""
    body = request.get_json(force=True, silent=True) or {}
    status = body.get("status") or ""
    if status not in JOB_STATUSES and status != "":
        return {"ok": False, "error": "bad status"}, 400
    k = body.get("k") or ""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c = con()
    old = c.execute("SELECT status FROM jobs WHERE k=?", (k,)).fetchone()
    prev = (old[0] or "") if old else ""
    c.execute("UPDATE jobs SET status=? WHERE k=?", (status, k))
    if status:
        c.execute("""INSERT INTO job_tracking(k,tracked,created_at,updated_at)
                     VALUES(?,1,?,?) ON CONFLICT(k) DO UPDATE SET
                       tracked=1, updated_at=excluded.updated_at""", (k, now, now))
        if status == "applied":
            c.execute("""UPDATE job_tracking SET applied_at=? WHERE k=?
                         AND COALESCE(applied_at,'')=''""", (now, k))
    if status != prev:
        title = (f"{STATUS_LABELS.get(prev, prev)} → "
                 f"{STATUS_LABELS.get(status, status)}")
        c.execute("""INSERT INTO job_events(job_k,event_type,title,body,event_at,created_at)
                     VALUES(?,?,?,?,?,?)""",
                  (k, "status_change", title, "", now, now))
    c.commit(); c.close()
    return {"ok": True}


# ---------------- 手动录入 JD ----------------

MANUAL_SRC = "录入"

CITY_WORDS = ["远程", "武汉", "上海", "北京", "深圳", "广州", "杭州", "成都",
              "南京", "苏州", "西安", "长沙", "合肥", "厦门", "重庆", "天津"]
SALARY_RES = [
    re.compile(r"\d+\s*[-~–—]\s*\d+\s*[Kk][·x×]?\s*\d{0,2}\s*薪?"),
    re.compile(r"\d+\s*[-~–—]\s*\d+\s*元\s*/?\s*(?:小时|时)"),
    re.compile(r"(?:USD|usd)\s*\$?\s*\d+\s*[-~–—]\s*\$?\s*\d+\s*/?\s*(?:小时|hour|hr|时)?", re.I),
    re.compile(r"\$\s*\d[\d,]*\s*[-~–—]\s*\$?\s*\d[\d,]*\s*/?\s*(?:小时|hour|hr|时)?", re.I),
    re.compile(r"\d+(?:\.\d+)?\s*[-~–—]\s*\d+(?:\.\d+)?\s*万\s*/?\s*年?"),
]
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
WECHAT_RE = re.compile(r"(?:微信|wechat|vx)\s*[:：]?\s*([a-zA-Z][\w-]{5,19})", re.I)


@bp.get("/api/config")
def config():
    return {"tracks": {k: {"search_keywords": v.get("search_keywords")}
                       for k, v in tracks().items()},
            "sources": list(SOURCES.keys()),
            "platforms": CFG.get("platforms") or [],
            "learn_base": LEARN_BASE,
            "jd_rules": {
                "city_words": CITY_WORDS,
                "salary_patterns": [r.pattern for r in SALARY_RES],
                "email_pattern": EMAIL_RE.pattern,
                "wechat_pattern": WECHAT_RE.pattern,
            },
            "statuses": [{"value": v, "label": label} for v, label in STATUS_OPTIONS]}


def parse_jd_text(text):
    """从粘贴的 JD 全文兜底抽取字段（只补空缺，不覆盖手填）。"""
    out = {}
    for rx in SALARY_RES:
        m = rx.search(text)
        if m:
            out["salary"] = m.group(0).strip()
            break
    m = EMAIL_RE.search(text)
    if m:
        out["contact"] = m.group(0)
    else:
        m = WECHAT_RE.search(text)
        if m:
            out["contact"] = "微信:" + m.group(1)
    pos = [(text.find(w), w) for w in CITY_WORDS if text.find(w) >= 0]
    if pos:
        out["location"] = min(pos)[1]
    first = next((ln.strip() for ln in text.splitlines() if 4 <= len(ln.strip()) <= 40), "")
    if first:
        out["title_guess"] = first
    return out


@bp.post("/api/jd")
def jd_create():
    """手动录入 JD: 必填 title+description; salary/location/contact 空缺时从正文抽取。
    source 固定「录入」, k = manual:<hash12>。"""
    body = request.get_json(force=True, silent=True) or {}
    text = (body.get("description") or "").strip()
    if not text:
        return {"ok": False, "error": "description 必填"}, 400
    auto = parse_jd_text(text)
    title = (body.get("title") or "").strip() or auto.get("title_guess", "")
    if not title:
        return {"ok": False, "error": "title 必填（正文首行也无法识别）"}, 400
    import hashlib
    now = datetime.now()
    k = "manual:" + hashlib.md5(
        f"{title}|{body.get('company','')}|{now.isoformat()}".encode()).hexdigest()[:12]
    c = con()
    c.execute("""INSERT INTO jobs(k, source, company, title, url, location, salary,
                 publish_time, description, track, first_seen, status, contact)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (k, MANUAL_SRC, body.get("company", ""), title, body.get("url", ""),
               body.get("location", "") or auto.get("location", ""),
               body.get("salary", "") or auto.get("salary", ""),
               body.get("publish_time", "") or now.strftime("%Y-%m-%d"),
               text, body.get("track", ""), now.strftime("%Y-%m-%d %H:%M:%S"),
               body.get("status", ""),
               body.get("contact", "") or auto.get("contact", "")))
    c.commit(); c.close()
    return {"ok": True, "k": k, "auto": auto}


@bp.post("/api/jd/update")
def jd_update():
    """编辑录入 JD（仅 source=录入 的行）。"""
    body = request.get_json(force=True, silent=True) or {}
    k = body.get("k") or ""
    c = con()
    row = c.execute("SELECT source, description FROM jobs WHERE k=?", (k,)).fetchone()
    if not row or row["source"] != MANUAL_SRC:
        c.close()
        return {"ok": False, "error": "仅录入来源可编辑"}, 403
    fields, args = [], []
    for col in ("title", "company", "location", "salary", "url", "track", "publish_time", "contact"):
        if col in body:
            fields.append(f"{col}=?"); args.append(body[col] or "")
    if "description" in body and (body["description"] or "").strip():
        fields.append("description=?"); args.append(body["description"].strip())
    if fields:
        args.append(k)
        c.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE k=?", args)
        c.commit()
    c.close()
    return {"ok": True}


@bp.post("/api/jd/delete")
def jd_delete():
    """删除录入 JD（仅 source=录入 的行）, 连带清 fav。"""
    body = request.get_json(force=True, silent=True) or {}
    k = body.get("k") or ""
    c = con()
    row = c.execute("SELECT source FROM jobs WHERE k=?", (k,)).fetchone()
    if not row or row["source"] != MANUAL_SRC:
        c.close()
        return {"ok": False, "error": "仅录入来源可删除"}, 403
    c.execute("DELETE FROM jobs WHERE k=?", (k,))
    c.execute("DELETE FROM fav WHERE k=?", (k,))
    for table in ("job_tracking", "job_events", "job_emails", "job_schedules",
                  "job_mock_questions", "job_artifacts"):
        c.execute(f"DELETE FROM {table} WHERE {'k' if table == 'job_tracking' else 'job_k'}=?",
                  (k,))
    c.execute("DELETE FROM job_ai_runs WHERE job_k=?", (k,))
    c.commit(); c.close()
    return {"ok": True}


@bp.get("/api/source_health")
def source_health():
    """每个源最近一次采集的表现 (抓/匹配/新/错误)。"""
    c = con()
    rows = c.execute("""SELECT source, fetched, matched, new, errors, ts FROM source_runs
                        WHERE id IN (SELECT MAX(id) FROM source_runs GROUP BY source)""").fetchall()
    c.close()
    return {r["source"]: dict(r) for r in rows}


@bp.get("/api/sources")
def sources():
    c = con()
    rows = c.execute("SELECT source, COUNT(*) n FROM jobs GROUP BY source ORDER BY n DESC").fetchall()
    c.close()
    return [{"source": r[0], "count": r[1]} for r in rows]


# ---------------- 趋势分析 ----------------

@bp.get("/api/stats")
def stats():
    track = request.args.get("track", "")
    c = con()
    w = "WHERE (','||track||',') LIKE ?" if track else ""
    args = [f"%,{track},%"] if track else []
    rows = c.execute(
        f"SELECT title, description, publish_time, first_seen, source FROM jobs {w}",
        args).fetchall()
    total = len(rows)
    lu = learn_urls()
    live_modules = modules_map()
    per_skill = {}
    for name, (kws, mods) in SK.SKILLS.items():
        n, weekly = 0, {}
        for title, desc, pub, seen, src in rows:
            text = f"{title} {desc}".lower()
            if not any(k.lower() in text for k in kws):
                continue
            n += 1
            wk = week_of(pub or seen)
            weekly[wk] = weekly.get(wk, 0) + 1
        per_skill[name] = {
            "count": n, "pct": round(n * 100 / total, 1) if total else 0,
            "modules": [{"id": m,
                         "name": (live_modules.get(m) or {}).get("title") or SK.MODULE_NAMES.get(m, ""),
                         "url": lu.get(m, "")} for m in mods],
            "weekly": weekly,
        }
    week_counts = {}
    recent7 = 0
    cutoff = datetime.now() - timedelta(days=7)
    for title, desc, pub, seen, src in rows:
        wk = week_of(pub or seen)
        week_counts[wk] = week_counts.get(wk, 0) + 1
        dt = parse_date(seen)
        if dt and dt > cutoff:
            recent7 += 1
    per_source = {}
    for title, desc, pub, seen, src in rows:
        per_source[src] = per_source.get(src, 0) + 1
    per_track = {r[0] or "": r[1] for r in c.execute(
        "SELECT track, COUNT(*) FROM jobs GROUP BY track").fetchall()}
    c.close()
    return {"total": total, "recent7": recent7, "skills": per_skill,
            "weekly": week_counts, "sources": per_source, "tracks": per_track,
            "groups": getattr(SK, "GROUPS", {}), "learn_base": LEARN_BASE}


def parse_date(d):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y年%m月%d日", "%Y年%m月%d", "%Y年%m月"):
        try:
            return datetime.strptime(d.strip(), fmt)
        except Exception:
            pass
    try:
        return datetime.strptime(d[:10], "%Y-%m-%d")
    except Exception:
        return None


def week_of(d):
    dt = parse_date(d or "")
    return dt.strftime("%G-W%V") if dt else "unknown"


# ---------------- 采集 (手动开关 + 冷却) ----------------

_collect = {"running": False, "last": "", "history": [], "cooldown_until": ""}
_collect_lock = threading.Lock()

# 需要真实浏览器的源委托给用户会话的 localagent（集合定义在 sources.py
# 的 BROWSER_SOURCES, 挨着 browser_fetch wrapper 登记）
# (skillTools/localagent, Node-RED 127.0.0.1:8898; 它 spawn 本目录 watch.py)
LOCALAGENT = CFG.get("localagent_url", "http://127.0.0.1:8898")


def delegate_browser_sources(src_list):
    """boss/liepin 交给 localagent 在用户会话跑; 返回提示语 (离线则说明)。"""
    try:
        r = requests.post(LOCALAGENT + "/collect",
                          json={"sources": ",".join(src_list)}, timeout=10,
                          proxies={"http": None, "https": None})
        if r.ok:
            return f"浏览器源({','.join(src_list)})已交给 localagent"
        return f"localagent 拒绝浏览器源: {r.text[:80]}"
    except requests.RequestException:
        return f"浏览器源({','.join(src_list)})需要 localagent, 但它不在线 (start-localagent.ps1)"


def default_sources():
    return [s.strip() for s in ",".join(CFG.get("sources", [])).split(",") if s.strip()]


def cooldown_hours():
    return float(CFG.get("collect_cooldown_hours", 2))


def run_collect(src_list):
    with _collect_lock:
        _collect["running"] = True
        try:
            new, stats = watch.run_once(src_list)
            msg = f"{datetime.now():%m-%d %H:%M} 完成: {' | '.join(stats)}"
        except Exception as e:
            msg = f"{datetime.now():%m-%d %H:%M} 失败: {e}"
        _collect["last"] = msg
        _collect["history"] = ([msg] + _collect["history"])[:20]
        set_meta("last_collect_msg", msg)
        _collect["running"] = False
        return msg


# 路径避开 collect 字样: 广告/隐私拦截扩展(EasyPrivacy 等)按路径名
# 拦截遥测上报端点, POST /api/collect 会被 ERR_BLOCKED_BY_CLIENT 直接掐掉。
@bp.post("/api/harvest")
def collect():
    sources_arg = request.args.get("sources", "")
    force = int(request.args.get("force", 0) or 0)
    if _collect["running"]:
        return {"ok": False, "msg": "采集中, 请稍候"}
    last_at = get_meta("last_collect_at")
    if last_at and not force:
        last = parse_date(last_at)
        until = last + timedelta(hours=cooldown_hours())
        if datetime.now() < until:
            wait = until - datetime.now()
            return {"ok": False,
                    "msg": f"冷却中: 上一轮 {last:%H:%M}, 还需等 {int(wait.total_seconds()//60)} 分钟",
                    "cooldown_until": until.strftime("%Y-%m-%d %H:%M:%S")}
    set_meta("last_collect_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    _collect["cooldown_until"] = (
        datetime.now() + timedelta(hours=cooldown_hours())).strftime("%Y-%m-%d %H:%M:%S")
    src_list = [s.strip() for s in sources_arg.split(",") if s.strip()] or default_sources()
    browser = [s for s in src_list if s in BROWSER_SOURCES]
    local = [s for s in src_list if s not in BROWSER_SOURCES]
    msg = f"已开始采集 {len(local)} 个源"
    if browser:
        msg += "; " + delegate_browser_sources(browser)
    if local:
        threading.Thread(target=run_collect, args=(local,), daemon=True).start()
    return {"ok": True, "msg": msg}


@bp.post("/api/harvest/login")
def collect_login():
    """弹出浏览器让用户登录 boss/liepin; 窗口在用户会话里开 → 走 localagent。"""
    try:
        r = requests.post(LOCALAGENT + "/collect/login", json={}, timeout=10,
                          proxies={"http": None, "https": None})
        if r.ok:
            d = r.json()
            return {"ok": True,
                    "msg": d.get("msg") or "浏览器已弹出, 登录完直接关窗口"}
        return {"ok": False, "msg": f"localagent: {r.text[:80]}"}
    except requests.RequestException:
        return {"ok": False,
                "msg": "localagent 不在线, 无法弹登录窗口 (start-localagent.ps1)"}


@bp.get("/api/harvest/status")
def collect_status():
    if not _collect["last"]:
        _collect["last"] = get_meta("last_collect_msg")
    last_at = get_meta("last_collect_at")
    if last_at:
        until = parse_date(last_at) + timedelta(hours=cooldown_hours())
        _collect["cooldown_until"] = until.strftime("%Y-%m-%d %H:%M:%S") if until > datetime.now() else ""
    return _collect


# ---------------- career-ops 深评 (生成可粘贴指令 / 回读结果) ----------------


@bp.post("/api/eval")
def eval_prompt():
    """生成自带 JD 全文的深评指令, 前端复制后贴给任意 agent 会话。"""
    body = request.get_json(force=True, silent=True) or {}
    c = con()
    try:
        r = c.execute(
            "SELECT k,title,company,location,salary,source,url,description "
            "FROM jobs WHERE k=?", (body.get("k") or "",)).fetchone()
    finally:
        c.close()
    if not r:
        return {"ok": False, "msg": "岗位不存在"}, 404
    d = dict(r)
    d["match"], _ = score_job(d)
    prompt, jd = careerops.build_eval_prompt(d)
    return {"ok": True, "prompt": prompt, "jd": str(jd)}


@bp.get("/api/eval/status")
def eval_status():
    """收件箱状态 + 已出结果的 {k: 一行结果} 映射, 供卡片回显。"""
    st = careerops.inbox_items()
    st["available"] = careerops.co_dir().exists()
    return st
