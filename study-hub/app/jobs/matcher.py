"""JD × CV 规则版匹配打分 (career-ops 思路的免费粗筛版: 面板列表先粗排,
真要投的岗位再走 career-ops 深度评估)。

关键词源: ../resume.json 的 skills[].keywords (JSON Resume 标准),
外加一小撮别名表把「React Native / RN / react-native」归一。
score_job() 返回 (1-5 分, 命中词列表)--标题命中权重 x2。
"""
import json, re
from functools import lru_cache
from pathlib import Path

from ..config import CFG, ROOT

# 关键词归一别名: 命中任一变体记为同一个技能
ALIASES = {
    "react native": ["react native", "reactnative", "rn", "rn、"],
    "react": ["react", "reactjs"],
    "typescript": ["typescript", "ts"],
    "javascript": ["javascript", "js", "js/"],
    "c#": ["c#", "csharp", ".net", "dotnet", "asp.net", "webapi", "web api"],
    "sql server": ["sql server", "sqlserver", "mssql", "t-sql", "tsql"],
    "ios": ["ios", "iphone", "xcode"],
    "android": ["android", "gradle", "apk"],
    "webpack": ["webpack", "rsbuild", "vite", "rollup"],
    "git": ["git", "github", "gitlab", "pull request", "pr"],
    "jenkins": ["jenkins", "fastlane", "ci/cd", "cicd"],
    "python": ["python"],
    "java": ["java"],
    "node": ["node.js", "nodejs", "node"],
    "远程": ["远程", "remote", "居家", "异地"],
    "英语": ["英语", "英文", "english", "全英文"],
    "跨端": ["跨端", "小程序", "flutter", "taro", "uniapp", "移动端", "app开发"],
}

_cv_kw_cache = (None, None)


@lru_cache(maxsize=2048)
def _ascii_kw_rx(kw):
    pat = re.escape(kw)
    if re.match(r"[a-z0-9_]", kw[0]):
        pat = r"(?<![a-z0-9_])" + pat
    if re.match(r"[a-z0-9_]", kw[-1]):
        pat += r"(?![a-z0-9_])"
    return re.compile(pat)


def kw_in_text(kw: str, text: str) -> bool:
    """ASCII 关键词按字母数字下划线边界匹配; 含非 ASCII 的词保持子串匹配。"""
    kw = (kw or "").strip().lower()
    text = (text or "").lower()
    if not kw:
        return False
    if not kw.isascii():
        return kw in text
    return _ascii_kw_rx(kw).search(text) is not None


def _load_cv_keywords():
    """resume.json skills 关键词 + 别名表键 → {规范名: [变体...]}"""
    global _cv_kw_cache
    cv_path = Path(CFG.get("cv_file") or (ROOT.parent / "resume.json"))
    try:
        mtime_ns = cv_path.stat().st_mtime_ns
    except OSError:
        mtime_ns = None
    cache_key = (str(cv_path), mtime_ns)
    if _cv_kw_cache[0] == cache_key and _cv_kw_cache[1] is not None:
        return _cv_kw_cache[1]
    kw = {}
    try:
        d = json.loads(cv_path.read_text(encoding="utf-8"))
        for s in d.get("skills", []):
            for k in s.get("keywords", []) or []:
                variants = [v.strip().lower() for v in re.split(r"[/／]", k) if v.strip()]
                if variants:
                    kw[variants[0]] = variants
    except Exception:
        pass
    for canon, variants in ALIASES.items():
        kw.setdefault(canon, [])
        for v in variants:
            if v not in kw[canon]:
                kw[canon].append(v)
    _cv_kw_cache = (cache_key, kw)
    return kw


def score_job(job):
    """返回 (score 1-5, hits)。标题命中 x2; description 为空时只按标题+类别打。"""
    title = (job.get("title") or "").lower()
    text = f"{title} {(job.get('category') or '').lower()} {(job.get('description') or '').lower()}"
    hits, pts = [], 0
    for canon, variants in _load_cv_keywords().items():
        in_title = any(kw_in_text(v, title) for v in variants)
        in_all = in_title or any(kw_in_text(v, text) for v in variants)
        if in_all:
            hits.append(canon + ("·题" if in_title else ""))
            pts += 2 if in_title else 1
    score = 1 if pts == 0 else 2 if pts <= 2 else 3 if pts <= 5 else 4 if pts <= 8 else 5
    return score, hits
