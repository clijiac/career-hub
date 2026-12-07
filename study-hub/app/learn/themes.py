"""主题层: agent / algo / rn / interview 四主题的内容归属、导航定义、当前主题识别。

设计:
- 主题状态 = cookie `sh_theme`(agent/algo/rn/interview), /theme/<tid> 端点写入并跳回 /
- chrome(顶栏/首页/quiz 索引)全站跟随 cookie 主题, 单一事实源
- 文档页内容跨主题始终可渲染(链接不断), 只是外壳是当前主题
- quiz 主题归属 = json 里显式 "theme" 字段, 缺省 agent
- 文档主题归属 = 路径前缀 + interview tracks(仅用于判断, 不做过滤)
"""
from .corpus import interview_tracks

DEFAULT_THEME = "agent"
COOKIE = "sh_theme"

THEMES = {
    "agent": {
        "name": "Agent 转型",
        "short": "AGENT",
        "brand": 'AGENT<span class="brand-dim">://</span>LEARNING',
        "home": "agent",
        "nav": [
            ("首页", "/", "home"),
            ("流程", "/docs/LEARNING-FLOW.html", "flow"),
            ("路线", "/route.html", "route"),
            ("讲义", "/docs/02-notes/index.html", "notes"),
            ("练习", "/docs/04-practice/README.html", "practice"),
            ("通用", "/docs/09-general/README.html", "general"),
            ("英文", "/docs/10-english/README.html", "english"),
            ("自测", "/quiz/index.html", "quiz"),
            ("速查", "/docs/07-cheatsheets/README.html", "cheat"),
            ("计划与追踪", "/docs/05-tracking/progress-checklist.html", "tracking"),
            ("资料库", "/library.html", "library"),
            ("面试", "/docs/02-notes/24-interview-qa-bank.html", "interview"),
        ],
    },
    "algo": {
        "name": "算法",
        "short": "ALGO",
        "brand": 'ALGO<span class="brand-dim">://</span>TRAINING',
        "home": "algo",
        "nav": [
            ("首页", "/", "home"),
            ("刷题清单", "/docs/08-algorithm/README.html", "algo"),
            ("判题台", "/algo/", "judge"),
        ],
    },
    "rn": {
        "name": "RN 求职",
        "short": "RN",
        "brand": 'RN<span class="brand-dim">://</span>PREP',
        "home": "rn",
        "nav": [
            ("首页", "/", "home"),
            ("笔试讲义", "/docs/11-interview/rn-written-test.html", "notes"),
            ("Hooks 速成", "/docs/11-interview/react-hooks.html", "hooks"),
            ("自测", "/quiz/index.html", "quiz"),
            ("备战中心", "/docs/11-interview/README.html", "interview"),
        ],
    },
    "interview": {
        "name": "后端/面试",
        "short": "INTV",
        "brand": 'INTERVIEW<span class="brand-dim">://</span>PREP',
        "home": "interview",
        "nav": [
            ("首页", "/", "home"),
            ("备战中心", "/docs/11-interview/README.html", "interview"),
            ("自测", "/quiz/index.html", "quiz"),
            ("通用", "/docs/09-general/README.html", "general"),
            ("英文", "/docs/10-english/README.html", "english"),
        ],
    },
}

# 外部链接(总是追加在主题导航末尾)
PANEL = ("面板 ↗", "/jobs/", "panel")

# 文档路径 → 主题(仅做归属判断, 不做访问过滤)
DOC_THEME_PREFIXES = [
    ("08-algorithm/", "algo"),
]


def doc_theme(rel):
    for prefix, tid in DOC_THEME_PREFIXES:
        if rel.startswith(prefix):
            return tid
    if rel.startswith("11-interview/"):
        tracks = interview_tracks()
        if isinstance(tracks, dict):
            for track in tracks.values():
                if not isinstance(track, dict):
                    continue
                for doc in track.get("docs", []):
                    if isinstance(doc, dict) and doc.get("path") == rel:
                        tid = track.get("theme")
                        return tid if tid in THEMES else "interview"
        return "interview"
    return "agent"


def quiz_theme(qz):
    t = qz.get("theme")
    return t if t in THEMES else "agent"


def valid(tid):
    return tid if tid in THEMES else None


def current_theme():
    """请求内读 cookie; 离线上下文(check 脚本等)回退默认主题。"""
    try:
        from flask import request
        t = request.cookies.get(COOKIE)
        if t in THEMES:
            return t
    except RuntimeError:
        pass
    return DEFAULT_THEME


def nav_items(tid):
    t = THEMES.get(tid, THEMES[DEFAULT_THEME])
    return list(t["nav"]) + [PANEL]
