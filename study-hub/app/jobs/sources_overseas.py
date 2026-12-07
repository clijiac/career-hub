"""海外英文源 (2026-11 调研后新增, 解析方案均经实测验证):

- remoteai   RemoteAI (remoteai.io) Laravel Livewire SSR 列表: 卡片直出标题/公司/
             地点/薪资/技能标签, 10 张/页, ?page=N 翻页。location 带远程范围
             ("Lecce, Italy; Remote: Italy"), worldwide 与否是投递关键信息。
- terac      Terac (terac.com/opportunities) Next.js 流式渲染: 机会对象完整嵌在
             self.__next_f blob (JSON 字符串块拼接), 均衡括号提取。
             偏专家兼职 (调研/可用性测试/AI 数据), 非全职岗。
- hn_jobs    HN 官方 job 帖 (Algolia tags=job): YC 公司直发, 与 hn_hiring 月帖互补。
"""
import json
import re
import sys
from datetime import datetime, timedelta

import requests

from .registry import register_source

# 注意: 不从 .sources 做模块级导入 —— sources.py 末尾注册本模块, 直接 import 会循环。
# 沿用项目里 browser_fetch wrapper 同款懒加载: 函数体内 from .sources import ...。

_BS = chr(92)  # 反斜杠, 规避源码转义问题


# ---------------- RemoteAI ----------------

_CAT_URLS = [
    "https://remoteai.io/v2/jobs",
    "https://remoteai.io/v2/jobs/ai-ml-engineering",
    "https://remoteai.io/v2/jobs/nlp-prompt-engineering",
    "https://remoteai.io/v2/jobs/mlops-infrastructure",
]

_RE_POSTED = re.compile(r"Posted\s+(\d+)\s+(hour|day|week|month)s?\s+ago", re.I)
_RE_TITLE = re.compile(
    r'<a href="(https://remoteai\.io/v2/jobs/[a-z0-9-]+)"\s+class="transition[^"]*">\s*(.*?)\s*</a>', re.S)
_RE_COMPANY = re.compile(r'<p class="mb-0\.5 text-xs font-semibold text-\[#414651\]">(.*?)</p>', re.S)
_RE_LOC = re.compile(r'<p class="text-xs font-medium text-\[#667085\]">(?!Posted)(.*?)</p>', re.S)
_RE_SAL = re.compile(r'<span class="text-sm font-medium">\s*(\$[^<]{3,40}?)\s*</span>')
_RE_SKILL = re.compile(r'/v2/jobs/skill/([a-z0-9-]+)"')
_RE_PID = re.compile(r"post_id === (\d+)")


def _rel_date(text):
    m = _RE_POSTED.search(text or "")
    if not m:
        return ""
    n, unit = int(m.group(1)), m.group(2).lower()
    days = n if unit == "day" else n / 24 if unit == "hour" else n * 7 if unit == "week" else n * 30
    return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")


@register_source("remoteai", bulk=True)
def fetch_remoteai(_kws):
    from .sources import UA, T, _proxies, _STRIP, _get
    jobs = {}
    for cat_url in _CAT_URLS:
        for page in (1, 2):
            url = cat_url + (f"?page={page}" if page > 1 else "")
            try:
                r = _get(url, headers=UA, timeout=T, proxies=_proxies(), retries=1)
                if r.status_code != 200:
                    print(f"  [remoteai] {url}: HTTP {r.status_code}", file=sys.stderr)
                    break
                h = r.text
            except Exception as e:
                print(f"  [remoteai] {url}: {e}", file=sys.stderr)
                break
            marks = list(_RE_PID.finditer(h))
            if not marks:
                break  # 无卡片 = 翻页到底
            for idx, m in enumerate(marks):
                seg = h[m.start(): marks[idx + 1].start() if idx + 1 < len(marks) else m.start() + 9000]
                tm = _RE_TITLE.search(seg)
                if not tm:
                    continue
                link, title = tm.group(1), _STRIP.sub("", tm.group(2)).strip()
                pid = m.group(1)
                cm = _RE_COMPANY.search(seg)
                lm = _RE_LOC.search(seg)
                sm = _RE_SAL.search(seg)
                skills = sorted(set(_RE_SKILL.findall(seg)))
                desc_parts = []
                if skills:
                    desc_parts.append("skills: " + ", ".join(skills))
                txt = re.sub(r"\s+", " ", _STRIP.sub(" ", seg)).strip()
                desc_parts.append(txt[:1200])
                jobs[pid] = dict(
                    source="remoteai", job_id=pid,
                    company=(cm.group(1).strip() if cm else ""),
                    title=title, url=link,
                    location=(lm.group(1).strip() if lm else "Remote"),
                    salary=(sm.group(1).strip() if sm else ""),
                    publish_time=_rel_date(seg),
                    description=" ".join(desc_parts)[:8000],
                    tags=",".join(skills), category="")
            if page >= 2 or len(marks) < 10:
                break  # 每分类最多 2 页; 不足 10 张说明没下一页
    return list(jobs.values())


# ---------------- Terac ----------------

def _nextf_blob(h):
    """拼接 next.js 流式 chunk: self.__next_f.push([1,"..."]) 的 JSON 字符串字面量。"""
    out = []
    anchor = "self.__next_f.push([1,"
    start = 0
    while True:
        i = h.find(anchor, start)
        if i < 0:
            break
        i += len(anchor)
        if i < len(h) and h[i] == '"':
            try:
                s, end = json.JSONDecoder().raw_decode(h[i:])
                out.append(s)
            except Exception:
                pass
        start = i
    return "".join(out)


def _balanced_objects(blob, key):
    """找含指定键的完整 JSON 对象 (回溯到最近的 '{"id"' 再括号平衡)。"""
    objs, pos = [], 0
    while True:
        i = blob.find(key, pos)
        if i < 0:
            break
        pos = i + 1
        start = blob.rfind('{"id"', max(0, i - 4000), i)
        if start < 0:
            continue
        depth, j = 0, start
        while j < len(blob):
            c = blob[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
            elif c == '"':
                j += 1
                while j < len(blob) and blob[j] != '"':
                    if blob[j] == _BS:
                        j += 1
                    j += 1
            j += 1
        try:
            objs.append(json.loads(blob[start:j + 1]))
        except Exception:
            pass
    return objs


def _clean_date(v):
    """next_f 的日期是 '$D2026-11-20T...' 形式。"""
    s = str(v or "")
    if s.startswith("$D"):
        s = s[2:]
    return s[:10]


@register_source("terac", bulk=True)
def fetch_terac(_kws):
    from .sources import UA, T, _proxies, _STRIP, _get
    r = _get("https://terac.com/opportunities", headers=UA, timeout=T, proxies=_proxies())
    if r.status_code != 200:
        print(f"  [terac] HTTP {r.status_code}", file=sys.stderr)
        return []
    objs = _balanced_objects(_nextf_blob(r.text), '"opportunityType"')
    jobs = []
    for o in objs:
        oid = str(o.get("id") or o.get("token") or "")
        title = (o.get("title") or "").strip()
        if not oid or not title or o.get("listingStatus") not in (None, "PUBLISHED"):
            continue
        tags = ",".join(o.get("tags") or [])
        cat = o.get("category") or ""
        if isinstance(cat, dict):
            cat = cat.get("name") or ""
        pay = ""
        if o.get("payRateAmount"):
            pay = f"{o['payRateAmount']} {o.get('payRateCurrency') or 'USD'}/{o.get('payRateFrequency') or ''}"
        loc = o.get("location") or ""
        if isinstance(loc, dict):
            loc = loc.get("name") or ""
        mode = o.get("workMode") or ""
        otype = (o.get("opportunityType") or "").replace("_", " ").title()
        desc = "\n".join(x for x in [
            o.get("shortDescription") or "",
            f"type: {otype}", f"workMode: {mode}", f"tags: {tags}",
            f"duration: {o.get('estimatedDurationMins') or '?'}min",
        ] if x)
        jobs.append(dict(
            source="terac", job_id=oid, company="Terac",
            title=title, url="https://terac.com/opportunities",
            location=loc or ("Remote" if mode == "REMOTE" else mode),
            salary=pay, publish_time=_clean_date(o.get("publishedAt")),
            description=desc[:8000], tags=tags,
            category=cat or otype))
    return jobs


# ---------------- HN Jobs (Algolia tags=job) ----------------

@register_source("hn_jobs", bulk=True)
def fetch_hn_jobs(_kws):
    from .sources import UA, T, _proxies, _STRIP, _get
    """YC 公司直发 job 帖。与 hn_hiring (月帖评论) 互补: 这是独立 job item。"""
    jobs = []
    for page in (0, 1):
        try:
            hits = _get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params={"tags": "job", "hitsPerPage": 100, "page": page},
                headers=UA, timeout=T, proxies=_proxies()).json().get("hits") or []
        except Exception as e:
            print(f"  [hn_jobs] {e}", file=sys.stderr)
            break
        if not hits:
            break
        for hit in hits:
            oid = str(hit.get("objectID") or "")
            title = (hit.get("title") or "").strip()
            if not oid or not title:
                continue
            comp = re.split(r"\s*[\(（]YC|\s+is hiring|\s+Is Hiring", title)[0].strip()
            url = hit.get("url") or f"https://news.ycombinator.com/item?id={oid}"
            txt = re.sub(r"\s+", " ", _STRIP.sub(" ", hit.get("story_text") or "")).strip()
            jobs.append(dict(
                source="hn_jobs", job_id=oid, company=comp[:60], title=title,
                url=url, location="", salary="",
                publish_time=(hit.get("created_at") or "")[:10],
                description=(txt + f"\nhn_points: {hit.get('points') or 0}").strip()[:8000],
                tags="", category=""))
        if len(hits) < 100:
            break
    return jobs



# ---------------- Wellfound ----------------
# /jobs 着陆页 SSR: __NEXT_DATA__.props.pageProps.apolloState.data 里是
# Apollo 缓存实体 JobListing:<id> / Startup:<id>。裸 requests 直取 200。
# 仅限着陆页策展岗 (~47条); 真正岗位搜索需 talent 账号登录, 未覆盖。

_RE_ND = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)


@register_source("wellfound", bulk=True)
def fetch_wellfound(_kws):
    from .sources import UA, T, _proxies, _get
    jobs = {}
    try:
        r = _get("https://wellfound.com/jobs", headers=UA, timeout=T,
                 proxies=_proxies(), retries=1)
        if r.status_code != 200:
            print(f"  [wellfound] HTTP {r.status_code}", file=sys.stderr)
            return []
        m = _RE_ND.search(r.text)
        if not m:
            print("  [wellfound] 无 __NEXT_DATA__", file=sys.stderr)
            return []
        ap = json.loads(m.group(1))["props"]["pageProps"]["apolloState"]["data"]
    except Exception as e:
        print(f"  [wellfound] {e}", file=sys.stderr)
        return []
    for k, v in ap.items():
        if not k.startswith("JobListing:"):
            continue
        jid = str(v.get("id") or k.split(":", 1)[1])
        title = (v.get("title") or "").strip()
        slug = (v.get("slug") or "").strip()
        if not jid or not title:
            continue
        st_ref = (v.get("startup") or {}).get("__ref") or ""
        company = ((ap.get(st_ref) or {}).get("name") or "").strip()
        locs = list(v.get("locationNames") or [])
        if v.get("remote"):
            locs.append("Remote")
        acc = list(v.get("acceptedRemoteLocationNames") or [])
        if acc:
            locs.append("接受: " + ", ".join(acc))
        role = (v.get("primaryRole") or {}).get("slug") or ""
        ts = v.get("liveStartAt") or 0
        jobs[jid] = dict(
            source="wellfound", job_id=jid, company=company, title=title,
            url=f"https://wellfound.com/jobs/{jid}-{slug}",
            location=", ".join(locs),
            salary=(v.get("compensation") or ""),
            publish_time=datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
            description=(f"role: {role}\nremote: {v.get('remote')}\n"
                         f"accepted_remote: {', '.join(acc)}")[:8000],
            tags=role, category="")
    return list(jobs.values())
