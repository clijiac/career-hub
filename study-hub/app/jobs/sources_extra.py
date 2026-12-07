"""移植自 refs/wenke-radar-ref/scrapers/ 的社招源。

全部是官方公开 JSON 接口 (不登录、无签名)。均为"抓全量 → 本地分类"的
bulk 源: 忽略关键词参数, 交给 keep()/classify_tracks 过滤归类。

- bilibili      B站社招 (X-Channel=society 走 campus 路径 + 伪造前端会话头)
- xiaohongshu   小红书社招 (recruitType=social)
- didi          滴滴社招 (自研 recruit-portal-service; WAF 限流需限速翻页)
- beisen        北森(zhiye.com)平台通用器: 按 config.beisen_companies 循环
"""
import re
import sys
import time
import uuid

import requests

from ..config import CFG
from .sources import UA, T
from .registry import register_source


def _session():
    s = requests.Session()
    s.headers.update(UA)
    return s


def _job(source, company, job_id, title, url, location="",
         publish_time="", description="", category=""):
    return dict(source=source, job_id=str(job_id), company=company, title=title,
                url=url, location=location, salary="", publish_time=publish_time,
                description=description, category=category)


# ---------------- B站 (社招) ----------------

@register_source("bilibili", bulk=True)
def fetch_bilibili(_keywords):
    """POST jobs.bilibili.com/api/campus/position/positionList
    社招复用 campus 接口, 靠 X-Channel=society 区分; X-CSRF/Lunar-Id 是前端生成的随机头。"""
    url = "https://jobs.bilibili.com/api/campus/position/positionList"
    headers = {
        "Content-Type": "application/json",
        "X-UserType": "2",
        "X-AppKey": "ops.ehr-api.auth",
        "Lunar-Id": f"lunar-{int(time.time() * 1000)}-{uuid.uuid4().int % 10**13}",
        "X-CSRF": str(uuid.uuid4()),
        "X-Channel": "society",
        "Referer": "https://jobs.bilibili.com/society/positions",
        "Origin": "https://jobs.bilibili.com",
    }
    s, jobs, page, page_size = _session(), [], 1, 50
    while True:
        body = {"pageSize": page_size, "pageNum": page, "positionName": "",
                "postCode": [], "postCodeList": [], "workLocationList": [],
                "workTypeList": [], "positionTypeList": [], "deptCodeList": [],
                "recruitType": 1, "practiceTypes": [], "onlyHotRecruit": 0}
        r = s.post(url, json=body, headers=headers, timeout=T)
        data = r.json()
        if data.get("code") != 0:
            break
        d = data.get("data") or {}
        items = d.get("list") or []
        if not items:
            break
        for it in items:
            jid = str(it.get("id") or "")
            jobs.append(_job(
                "B站(社招)", "哔哩哔哩", jid,
                (it.get("positionName") or "").strip(),
                f"https://jobs.bilibili.com/society/positions/{jid}",
                location=it.get("workLocation") or "",
                publish_time=(it.get("pushTime") or "")[:10],
                category=it.get("postCodeName") or ""))
        total = d.get("total") or 0
        if (total and len(jobs) >= total) or len(items) < page_size:
            break
        page += 1
        if page > 30:
            break
    return jobs


# ---------------- 小红书 (社招) ----------------

_XHS_JOB_TYPES = {"tech": "技术类", "pro": "产品类", "om": "运营类",
                  "design": "设计类", "market": "销售类", "function": "职能类"}


@register_source("xiaohongshu", bulk=True)
def fetch_xiaohongshu(_keywords):
    """POST job.xiaohongshu.com/websiterecruit/position/pageQueryPosition
    recruitType=social 即社招。"""
    url = "https://job.xiaohongshu.com/websiterecruit/position/pageQueryPosition"
    headers = {"Content-Type": "application/json",
               "Referer": "https://job.xiaohongshu.com/social/position"}
    s, jobs, page = _session(), [], 1
    while page <= 20:
        r = s.post(url, headers=headers, timeout=T, json={
            "recruitType": "social", "positionName": "",
            "pageNum": page, "pageSize": 50, "workplaces": []})
        data = r.json()
        if not data.get("success"):
            break
        pd = data.get("data") or {}
        batch = pd.get("list") or []
        if not batch:
            break
        for it in batch:
            jid = str(it.get("positionId") or it.get("id") or it.get("code") or "")
            jobs.append(_job(
                "小红书(社招)", "小红书", jid,
                (it.get("positionName") or "").strip(),
                "https://job.xiaohongshu.com/social/position",
                location=it.get("workplace") or "",
                publish_time=(it.get("publishTime") or "")[:10],
                category=_XHS_JOB_TYPES.get(it.get("jobType") or "", "")))
        total = pd.get("total") or 0
        if total and len(jobs) >= total:
            break
        page += 1
    return jobs


# ---------------- 滴滴 (社招) ----------------

_DIDI_CODE_RE = re.compile(r"\s*\(J[A-Z0-9]+\)\s*$")


@register_source("didi", bulk=True)
def fetch_didi(_keywords):
    """GET talent.didiglobal.com/recruit-portal-service/api/job/front/list
    注意: 分页参数是 page (pageNum 会被静默忽略); pageSize 硬限 16;
    有 WAF 限流, 翻页必须限速; 列表顺序会变, 用 jdId 去重。"""
    host = "https://talent.didiglobal.com"
    url = f"{host}/recruit-portal-service/api/job/front/list"
    headers = {"Referer": f"{host}/social/list"}
    s = _session()
    seen, page, empty_streak, total = {}, 1, 0, None
    while True:
        r = s.get(url, params={"page": page, "pageSize": 16},
                  headers=headers, timeout=T)
        try:
            data = r.json()
        except ValueError:
            time.sleep(5)  # 疑似 WAF 限流, 缓一下重试一次
            r = s.get(url, params={"page": page, "pageSize": 16},
                      headers=headers, timeout=T)
            try:
                data = r.json()
            except ValueError:
                print(f"  [didi] 非JSON响应 (HTTP {r.status_code}), 疑似WAF, "
                      f"已抓 {len(seen)} 岗中断", file=sys.stderr)
                break
        if (data.get("meta") or {}).get("code") != 0:
            break
        d = data.get("data") or {}
        total = d.get("total") or total
        items = d.get("items") or []
        fresh = 0
        for it in items:
            jid = str(it.get("jdId") or "")
            if jid and jid not in seen:
                title = _DIDI_CODE_RE.sub("", (it.get("jobName") or "").strip())
                seen[jid] = _job(
                    "滴滴(社招)", "滴滴", jid, title,
                    f"{host}/social/p/{jid}",
                    location=it.get("workArea") or "",
                    publish_time=(it.get("refreshTime") or "")[:10],
                    description=it.get("deptName") or "")
                fresh += 1
        empty_streak = empty_streak + 1 if fresh == 0 else 0
        if not items or empty_streak >= 3 or (total and len(seen) >= total) or page > 120:
            break
        page += 1
        time.sleep(0.4)  # 翻页限速, 一天一跑慢点没关系
    return list(seen.values())


# ---------------- 北森 (zhiye.com)平台通用 ----------------

def _fetch_beisen_company(s, name, host, category=1, page_size=10):
    """POST {host}/api/Jobad/GetJobAdPageList  category: 1=社招 2=校招
    部分租户 pageSize 大会返回空/漏数据, 用公司配置里的 page_size;
    每页条数不稳定, 只按 Count 判停。"""
    host = host.rstrip("/")
    url = f"{host}/api/Jobad/GetJobAdPageList"
    headers = {"Content-Type": "application/json", "Origin": host,
               "Referer": f"{host}/campus/jobs"}
    items_all, page = [], 1
    while page <= 100:
        r = s.post(url, headers=headers, timeout=T, json={
            "pageIndex": page, "pageSize": page_size, "keyWord": "",
            "category": category, "langType": "zh_CN"})
        data = r.json()
        if data.get("Code") != 200:
            break
        items = data.get("Data") or []
        if not items:
            break
        items_all.extend(items)
        total = data.get("Count") or data.get("Total") or 0
        if total and len(items_all) >= total:
            break
        page += 1
    jobs = []
    for it in items_all:
        location = next(
            (it[k] for k in ("LocationName", "LocName", "WorkPlace", "WorkCity", "Location")
             if isinstance(it.get(k), str) and it.get(k)), "")
        pub = it.get("PostDate") or ""
        guid = it.get("Id") or ""
        jobs.append(_job(
            name, name.replace("(社招)", "").replace("(校招)", ""),
            it.get("JobAdId") or guid,
            (it.get("JobAdName") or "").strip(),
            f"{host}/job/detail?jobAdId={guid}" if guid else f"{host}/campus/jobs",
            location=location,
            publish_time="" if pub.startswith("0001") else pub[:10]))
    return jobs


@register_source("beisen", bulk=True)
def fetch_beisen(_keywords):
    """按 config.beisen_companies 循环各北森租户。"""
    jobs = []
    for c in CFG.get("beisen_companies") or []:
        try:
            got = _fetch_beisen_company(
                _session(), c["name"], c["host"],
                int(c.get("category", 1)), int(c.get("page_size", 10)))
            print(f"  [beisen] {c['name']}: {len(got)} 岗")
            jobs.extend(got)
        except Exception as e:
            print(f"  [beisen] {c.get('name')} 失败: {e}", file=sys.stderr)
    return jobs

