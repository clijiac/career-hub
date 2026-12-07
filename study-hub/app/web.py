#!/usr/bin/env python3
"""study-hub 一体服务装配层: 学习站(learn) + 岗位面板(jobs) + 判题(algo)。

  python -m app.web   →  http://localhost:8788

路由分工:
  / /docs/* /quiz/* /route|library /jobs/ /algo/ /studio  Rsbuild SPA(web/dist 存在时)
  /legacy/*                         learn SSR + 旧 jobs/algo 单文件 UI 后备
  /jobs/ /api/jobs|fav|stats|collect|eval…   jobs.api 蓝图
  /algo/ /api/algo/*                         algo.api 蓝图
  /src/ /03-materials/            agent-learning 源文件树
  /api/config /healthz            通用端点
"""
import mimetypes
import os
import socket
import sys
from pathlib import Path

from flask import Flask, Response, redirect, request, send_file, send_from_directory

from .config import AGENT_ROOT, ROOT
from . import learn
from .learn import api as learn_api
from .studio import api as studio_api
from .algo.api import bp as algo_bp
from .jobs.api import bp as jobs_bp, cooldown_hours
from .jobs.track_api import bp as track_bp

mimetypes.add_type("text/markdown; charset=utf-8", ".md")

SITE = ROOT / "site"
MATERIALS = AGENT_ROOT / "03-materials"
WEB_DIST = ROOT / "web" / "dist"

# 学习站挂在站点根; 静态资产走 static_folder, 业务路由规则优先匹配
app = Flask(__name__, static_folder=str(SITE), static_url_path="")
app.register_blueprint(jobs_bp)
app.register_blueprint(track_bp)
app.register_blueprint(algo_bp)
app.register_blueprint(learn_api.bp)
app.register_blueprint(studio_api.bp)


def _use_spa():
    return (WEB_DIST / "index.html").is_file() and os.environ.get("STUDY_HUB_LEGACY") != "1"


def spa_index():
    return send_file(WEB_DIST / "index.html")


def spa_top_level_file(name):
    if (not name or name == "index.html" or name in (".", "..")
            or "/" in name or "\\" in name):
        return None
    root = WEB_DIST.resolve()
    target = (root / name).resolve()
    if target.parent != root or not target.is_file():
        return None
    return send_file(target)


@app.before_request
def spa_dispatch():
    if request.method in ("GET", "HEAD"):
        top_level = spa_top_level_file(request.path.lstrip("/"))
        if top_level is not None:
            return top_level
    if _use_spa() and (request.path in ("/jobs/", "/algo/", "/jobs/track")
                       or request.path.startswith("/jobs/track/")):
        return spa_index()
    return None


@app.get("/static/<path:p>")
def spa_static(p):
    return send_from_directory(WEB_DIST / "static", p)


# ---------------- 学习站 (learn 包动态渲染, 无构建步骤) ----------------

@app.get("/theme/<tid>")
def set_theme(tid):
    """主题切换端点: 写 cookie 并回首页(首页按 cookie 分发到对应主题主页)。"""
    from .learn.themes import COOKIE, valid
    if not valid(tid):
        return {"error": "unknown theme"}, 404
    resp = redirect("/")
    resp.set_cookie(COOKIE, tid, max_age=3600 * 24 * 365, path="/", samesite="Lax")
    return resp


@app.get("/")
def learn_home():
    if _use_spa():
        return spa_index()
    return learn.home_page()


@app.get("/index.html")
def index_html():
    if _use_spa():
        return spa_index()
    return redirect("/")


@app.get("/route")
@app.get("/route.html")
def route_page():
    if _use_spa():
        return spa_index()
    return learn.route_page()


@app.get("/library")
@app.get("/library.html")
def library_page():
    if _use_spa():
        return spa_index()
    return learn.library_page()


@app.get("/quiz/")
@app.get("/quiz/index.html")
def quiz_index():
    if _use_spa():
        return spa_index()
    return learn.quiz_index_page()


def legacy_quiz_page(qid):
    h = learn.quiz_page(qid)
    return h if h is not None else ({"error": "not found"}, 404)


@app.get("/quiz/<qid>.html")
def quiz_page(qid):
    if _use_spa():
        return spa_index()
    return legacy_quiz_page(qid)


def legacy_docs(p=""):
    rel_dir = p.strip("/")
    if rel_dir.endswith("index.html"):
        d = rel_dir[:-len("index.html")].rstrip("/")
        base = (d + "/") if d else ""
        for idx in ("README.md", "index.md"):
            if base + idx in learn.render_set():
                return learn.doc_page(base + idx)
        return learn.dir_index_page(d)
    if rel_dir.endswith(".html"):
        rel = rel_dir[:-5] + ".md"
        if rel in learn.render_set():
            return learn.doc_page(rel)
        return {"error": "not found"}, 404
    base = (rel_dir + "/") if rel_dir else ""
    for idx in ("README.md", "index.md"):
        if base + idx in learn.render_set():
            return learn.doc_page(base + idx)
    if rel_dir == "" or (learn.ROOT / rel_dir).is_dir():
        return learn.dir_index_page(rel_dir)
    return {"error": "not found"}, 404


@app.get("/docs/")
@app.get("/docs/<path:p>")
def docs(p=""):
    if _use_spa():
        return spa_index()
    return legacy_docs(p)


@app.get("/dir/")
@app.get("/dir/<path:p>")
def dir_page(p=""):
    if _use_spa():
        return spa_index()
    return {"error": "not found"}, 404


@app.get("/studio")
@app.get("/studio/")
@app.get("/studio/<path:p>")
def studio_page(p=""):
    if _use_spa():
        return spa_index()
    return {"error": "not found"}, 404


# ---------------- legacy SSR / 单文件 UI 后备 ----------------

@app.get("/legacy/")
def legacy_home():
    return learn.home_page()


@app.get("/legacy/docs/")
@app.get("/legacy/docs/<path:p>")
def legacy_docs_route(p=""):
    return legacy_docs(p)


@app.get("/legacy/quiz/")
@app.get("/legacy/quiz/index.html")
def legacy_quiz_index():
    return learn.quiz_index_page()


@app.get("/legacy/quiz/<qid>.html")
def legacy_quiz(qid):
    return legacy_quiz_page(qid)


@app.get("/legacy/route.html")
def legacy_route():
    return learn.route_page()


@app.get("/legacy/library.html")
def legacy_library():
    return learn.library_page()


@app.get("/legacy/jobs/")
def legacy_jobs():
    return send_file(ROOT / "ui" / "index.html")


@app.get("/legacy/algo/")
def legacy_algo():
    return send_file(ROOT / "ui" / "algo.html")


@app.get("/assets/search-index.js")
def search_index_js():
    return Response(learn.search_index_js(), mimetype="application/javascript")


# ---------------- 源文件树 ----------------

def serve_tree(base, label, p):
    """目录文件服务 + 简单可点击的目录列表。"""
    base_resolved = base.resolve()
    target = (base_resolved / p).resolve()
    if not target.is_relative_to(base_resolved):
        return {"error": "forbidden"}, 403
    if target.is_dir():
        rows = []
        for e in sorted(target.iterdir()):
            name = e.name + ("/" if e.is_dir() else "")
            href = "/" + label + (p.rstrip("/") + "/" if p else "") + name
            rows.append(f'<li><a href="{href}">{name}</a></li>')
        return ("<!doctype html><meta charset='utf-8'><title>" + label + p +
                "</title><style>body{background:#0c1320;color:#d6e0ef;font:14px/1.8 monospace;padding:2rem}"
                "a{color:#7cd3ff;text-decoration:none}a:hover{text-decoration:underline}</style>" +
                f"<h2>{label}{p}</h2><ul>" + "".join(rows) + "</ul>")
    return send_from_directory(base, p)


@app.get("/03-materials/")
@app.get("/03-materials/<path:p>")
def materials(p=""):
    return serve_tree(MATERIALS, "03-materials/", p)


@app.get("/src/")
@app.get("/src/<path:p>")
def src_tree(p=""):
    """agent-learning 源文件 (练习目录、讲义 .md 原文、资料库之外的源文件)。"""
    return serve_tree(AGENT_ROOT, "src/", p)


# ---------------- 通用 ----------------

@app.after_request
def no_store_dynamic_html(resp):
    """动态渲染的 HTML 一律禁缓存: learn/jobs/algo 都是按请求渲染,
    浏览器启发式缓存会让用户看到重启前的旧页面(本次主题切换不生效即此因)。
    静态资产(css/js/字体)不受影响——它们的 mimetype 不是 text/html。"""
    if resp.mimetype == "text/html":
        resp.headers["Cache-Control"] = "no-store"
    return resp



@app.get("/favicon.ico")
def favicon():
    return "", 204


@app.get("/healthz")
def healthz():
    return {"ok": True}


def main():
    # IIS HttpPlatformHandler 注入 HTTP_PLATFORM_PORT: 绑定它并跳过端口守卫
    #  (端口由 IIS 动态分配)。手动启动走 8788。
    env_port = os.environ.get("HTTP_PLATFORM_PORT")
    if env_port:
        port = int(env_port)
    else:
        port = 8788
        # Windows 允许 SO_REUSEADDR 重复绑定同一端口--僵尸进程会让请求落到旧代码。
        # 起服务前先探活, 已有监听直接退出, 宁可不起来也不要两个进程抢一个端口。
        s = socket.socket()
        if s.connect_ex(("127.0.0.1", port)) == 0:
            s.close()
            print("错误: 8788 已被占用 (可能已有实例在跑)。先 taskkill 旧进程再启动。", file=sys.stderr)
            sys.exit(1)
        s.close()
        print(f"面板 → http://localhost:8788/jobs/  · 学习站 → http://localhost:8788/   (手动采集, 冷却 {cooldown_hours():g}h/轮)")
    app.run(host="127.0.0.1", port=port, threaded=True)


if __name__ == "__main__":
    main()
