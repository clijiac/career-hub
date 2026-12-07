"""数据源抓取: 官网公开接口 + 浏览器自采集 + 可选 DB/JobSpy。
每个 fetch 函数收关键词列表, 返回统一字段的 job dict 列表。"""
import html, json, re, sqlite3, sys, time
from datetime import datetime
from importlib import import_module
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

from ..config import CFG, DATA, ROOT
from .registry import BROWSER_SOURCES, BULK_SOURCES, SOURCES, register_source, register_source_fn

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"}
T = CFG.get("request_timeout", 20)


def _get(url, retries=2, **kw):
    """requests.get 带轻量重试: 网络错误/429/5xx 退避重试 (代理抖动高发),
    4xx 不重试。kw 原样透传 (headers/timeout/proxies/params)。"""
    last = None
    for i in range(retries + 1):
        try:
            r = requests.get(url, **kw)
            if r.status_code < 400:
                return r
            if r.status_code in (429, 500, 502, 503, 504):
                last = RuntimeError(f"HTTP {r.status_code}")
            else:
                return r  # 4xx 重试无意义, 直接返回由调用方判状态
        except Exception as e:
            last = e
        if i < retries:
            time.sleep(1.2 * (i + 1))
    if isinstance(last, Exception):
        raise last
    return r


def fetch_feishu_ats(host, source, keywords):
    """飞书 ATS 社招: 字节 jobs.bytedance.com / 小米 xiaomi.jobs.f.mioffice.cn"""
    s = requests.Session(); s.headers.update(UA)
    s.post(f"{host}/api/v1/csrf/token", timeout=T)
    token = unquote(s.cookies.get("atsx-csrf-token") or "")
    if not token:
        raise RuntimeError("未拿到 atsx-csrf-token")
    headers = {"Content-Type": "application/json", "x-csrf-token": token,
               "portal-platform": "pc", "Referer": f"{host}/experienced/position", "Origin": host}
    jobs = {}
    for kw in keywords:
        offset = 0
        while True:
            body = {"keyword": kw, "limit": 50, "offset": offset, "job_category_id_list": [],
                    "tag_id_list": [], "location_code_list": [], "subject_id_list": [],
                    "recruitment_id_list": [], "portal_type": 2, "job_function_id_list": [],
                    "portal_entrance": 1}
            r = s.post(f"{host}/api/v1/search/job/posts", json=body, headers=headers, timeout=T).json()
            if r.get("code") != 0:
                break
            d = r.get("data") or {}
            lst = d.get("job_post_list") or []
            for it in lst:
                jid = str(it.get("id") or "")
                if not jid:
                    continue
                city = "、".join(c.get("name") or "" for c in (it.get("city_list") or []) if isinstance(c, dict))
                cat = (it.get("job_category") or {}).get("name") or ""
                pub = ""
                if it.get("publish_time"):
                    try:
                        pub = datetime.fromtimestamp(int(it["publish_time"]) / 1000).strftime("%Y-%m-%d")
                    except Exception:
                        pass
                jobs[jid] = dict(source=source, job_id=jid, company=source.replace("(社招)", ""),
                                 title=(it.get("title") or "").strip(), category=cat, location=city,
                                 url=f"{host}/experienced/position/{jid}/detail",
                                 publish_time=pub, salary="", tags="",
                                 description=f"{it.get('requirement') or ''}\n{it.get('description') or ''}".strip())
            if len(lst) < 50 or len(jobs) >= 500:
                break
            offset += 50
    return list(jobs.values())


register_source_fn("bytedance", lambda k: fetch_feishu_ats("https://jobs.bytedance.com", "字节跳动(社招)", k))
register_source_fn("xiaomi", lambda k: fetch_feishu_ats("https://xiaomi.jobs.f.mioffice.cn", "小米(社招)", k))


@register_source("tencent")
def fetch_tencent(keywords):
    jobs = {}
    for kw in keywords:
        page = 1
        while True:
            r = requests.get("https://careers.tencent.com/tencentcareer/api/post/Query", params={
                "timestamp": int(time.time() * 1000), "keyword": kw,
                "pageIndex": page, "pageSize": 50, "language": "zh-cn", "area": "cn"},
                headers={**UA, "Referer": "https://careers.tencent.com/search.html"}, timeout=T).json()
            if r.get("Code") != 200:
                break
            lst = (r.get("Data") or {}).get("Posts") or []
            for it in lst:
                jid = str(it.get("PostId") or it.get("RecruitPostId") or "")
                if not jid:
                    continue
                jobs[jid] = dict(source="腾讯(社招)", job_id=jid, company="腾讯",
                                 title=(it.get("RecruitPostName") or "").strip(),
                                 category=it.get("CategoryName") or "",
                                 location=it.get("LocationName") or "",
                                 url=it.get("PostURL") or f"https://careers.tencent.com/jobdesc.html?postId={jid}",
                                 publish_time=(it.get("LastUpdateTime") or "")[:10], salary="",
                                 tags=it.get("BGName") or "",
                                 description=(it.get("Responsibility") or "") + "\n" + (it.get("RequireWorkYearsName") or ""))
            if len(lst) < 50 or page > 10:
                break
            page += 1
    return list(jobs.values())


@register_source("baidu")
def fetch_baidu(keywords):
    s = requests.Session(); s.headers.update(UA)
    # 先拿 Cookie, 否则接口返回 no-auth/fail
    s.get("https://talent.baidu.com/jobs/list", headers={"Referer": "https://talent.baidu.com"}, timeout=T)
    headers = {"Content-Type": "application/x-www-form-urlencoded",
               "Referer": "https://talent.baidu.com/jobs/list", "Origin": "https://talent.baidu.com"}
    jobs = {}
    for kw in keywords:
        page = 1
        while True:
            r = s.post("https://talent.baidu.com/httservice/getPostListNew",
                       data={"recruitType": "SOCIAL", "keyWord": kw, "curPage": page, "pageSize": 20},
                       headers=headers, timeout=T).json()
            if r.get("status") != "ok":
                break
            d = r.get("data") or {}
            lst = d.get("list") or []
            for it in lst:
                jid = str(it.get("postId") or it.get("jobId") or "")
                if not jid:
                    continue
                jobs[jid] = dict(source="百度(社招)", job_id=jid, company="百度",
                                 title=(it.get("name") or "").strip(),
                                 category=it.get("postType") or "",
                                 location=it.get("workPlace") or it.get("workPlaceCodeName") or "",
                                 url=f"https://talent.baidu.com/jobs/detail?postId={jid}",
                                 publish_time=(it.get("publishDate") or "")[:10], salary="", tags="",
                                 description=(it.get("serviceCondition") or "") + "\n" + (it.get("workContent") or ""))
            total = int(d.get("total") or 0)
            if len(lst) < 20 or page * 20 >= total or page > 10:
                break
            page += 1
    return list(jobs.values())


@register_source("meituan")
def fetch_meituan(keywords):
    headers = {**UA, "Content-Type": "application/json", "Origin": "https://zhaopin.meituan.com",
               "Referer": "https://zhaopin.meituan.com/web/position?hiringType=2_3"}
    jobs = {}
    for kw in keywords:
        page = 1
        while True:
            r = requests.post("https://zhaopin.meituan.com/api/official/job/getJobList",
                              json={"page": {"pageNo": page, "pageSize": 20}, "keywords": kw},
                              headers=headers, timeout=T).json()
            d = r.get("data") or {}
            lst = [it for it in (d.get("list") or []) if str(it.get("jobType")) == "3"]
            for it in lst:
                jid = str(it.get("jobUnionId") or it.get("id") or it.get("jobId") or "")
                if not jid:
                    continue
                city = "、".join(c.get("name") or "" for c in (it.get("cityList") or []) if isinstance(c, dict))
                dept = "、".join(d.get("name") or "" for d in (it.get("department") or []) if isinstance(d, dict))
                jobs[jid] = dict(source="美团(社招)", job_id=jid, company="美团",
                                 title=(it.get("name") or it.get("jobName") or "").strip(),
                                 category=it.get("jobFamily") or "", location=city,
                                 url=f"https://zhaopin.meituan.com/web/position/detail?jobUnionId={jid}",
                                 publish_time=(it.get("updateTime") or "")[:10], salary="", tags=dept,
                                 description="\n".join(x for x in (it.get("desc"), it.get("jobDuty"), it.get("jobDuties"), it.get("jobRequirement")) if x))
            tp = (d.get("page") or {}).get("totalPage") or 1
            if page >= tp or page > 10:
                break
            page += 1
            time.sleep(0.3)
    return list(jobs.values())


@register_source("jd")
def fetch_jd(keywords):
    s = requests.Session(); s.headers.update(UA)
    s.get("https://zhaopin.jd.com/web/job/job_info_list/3", timeout=T)
    headers = {"Content-Type": "application/x-www-form-urlencoded",
               "Referer": "https://zhaopin.jd.com/web/job/job_info_list/3",
               "Origin": "https://zhaopin.jd.com"}
    jobs = {}
    for kw in keywords:
        page = 1
        while True:
            body = (f"pageIndex={page}&pageSize=20&workCityJson=%5B%5D&jobTypeJson=%5B%5D"
                    f"&jobSearch={requests.utils.quote(kw)}&depTypeJson=%5B%5D")
            try:
                items = s.post("https://zhaopin.jd.com/web/job/job_list", data=body,
                               headers=headers, timeout=T).json()
            except ValueError:
                break
            if not isinstance(items, list) or not items:
                break
            for it in items:
                jid = str(it.get("positionId") or it.get("id") or "")
                if not jid:
                    continue
                pub = it.get("formatPublishTime") or ""
                if not pub and it.get("publishTime"):
                    try:
                        pub = datetime.fromtimestamp(it["publishTime"] / 1000).strftime("%Y-%m-%d")
                    except Exception:
                        pass
                jobs[jid] = dict(source="京东(社招)", job_id=jid, company="京东",
                                 title=(it.get("positionNameOpen") or it.get("positionName") or "").strip(),
                                 category=it.get("jobType") or "", location=it.get("workCity") or "",
                                 url="https://zhaopin.jd.com/web/job/job_info_list/3",
                                 publish_time=pub[:10], salary="", tags="",
                                 description=f"{it.get('qualification') or ''}\n{it.get('workContent') or ''}".strip())
            if len(items) < 20 or page > 10:
                break
            page += 1
    return list(jobs.values())


@register_source("getjobs_db", bulk=True)
def fetch_getjobs_db(_keywords):
    """读 get_jobs 的 SQLite: boss_data / liepin_data (它扫描时收集的全部岗位)"""
    db_path = Path(CFG.get("getjobs_db", "../refs/get_jobs/data/jobs.db"))
    if not db_path.is_absolute():
        db_path = (ROOT / db_path).resolve()
    if not db_path.exists():
        print(f"  [getjobs_db] 未找到 {db_path}, 跳过", file=sys.stderr)
        return []
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    jobs = []
    for r in con.execute("SELECT encrypt_id, company_name, job_name, salary, location, experience, "
                         "degree, industry, job_description, job_url, created_at FROM boss_data"):
        jobs.append(dict(source="boss直聘(get_jobs)", job_id=r[0] or r[9], company=r[1] or "",
                         title=r[2] or "", salary=r[3] or "", location=r[4] or "",
                         category=f"{r[7] or ''} {r[5] or ''} {r[6] or ''}".strip(),
                         url=r[9] or "", publish_time=(r[10] or "")[:10], tags="",
                         description=r[8] or ""))
    for r in con.execute("SELECT job_id, comp_name, job_title, job_salary_text, job_area, job_exp_req,"
                         " job_edu_req, comp_industry, job_link, job_publish_time FROM liepin_data"):
        jobs.append(dict(source="猎聘(get_jobs)", job_id=str(r[0]), company=r[1] or "",
                         title=r[2] or "", salary=r[3] or "", location=r[4] or "",
                         category=f"{r[7] or ''} {r[5] or ''} {r[6] or ''}".strip(),
                         url=r[8] or "", publish_time=(r[9] or "")[:10], tags="", description=""))
    con.close()
    return jobs


@register_source("jobspy", bulk=True)
def fetch_jobspy(keywords):
    try:
        from jobspy import scrape_jobs
    except ImportError:
        print("  [jobspy] 未安装, pip install python-jobspy 后可用", file=sys.stderr)
        return []
    proxies = CFG.get("proxy") or None
    jobs = {}  # 按 jid 去重: 同一岗位会命中多个关键词
    for site in CFG.get("jobspy_sites", ["linkedin", "indeed"]):
        for kw in keywords:
            try:
                df = scrape_jobs(site_name=[site], search_term=kw,
                                 location=CFG.get("jobspy_location", ""),
                                 results_wanted=CFG.get("jobspy_results", 50),
                                 proxies=[proxies] if proxies else None,
                                 hours_old=CFG.get("jobspy_hours_old", 72))
            except Exception as e:
                print(f"  [jobspy:{site}] {kw}: {e}", file=sys.stderr)
                continue
            for _, it in df.iterrows():
                jid = str(it.get("job_url") or it.get("id") or "")
                if not jid:
                    continue
                jobs[jid] = dict(source=f"{site}(jobspy)", job_id=jid,
                                 company=str(it.get("company") or ""), title=str(it.get("title") or ""),
                                 category="", location=str(it.get("location") or ""),
                                 url=jid, publish_time=str(it.get("date_posted") or "")[:10],
                                 salary=str(it.get("min_amount") or "") + "-" + str(it.get("max_amount") or ""),
                                 tags="", description=str(it.get("description") or ""))
    return list(jobs.values())

# ---------------- GitHub 招聘帖 (阮一峰「谁在招人」) ----------------

_MD_DECO = re.compile(r"^[#>*\s\-_`]+|[#*_`\s\-]+$")


def _gh_title(body):
    """首行有效文本做标题 (去 markdown 装饰符)。"""
    for ln in body.splitlines():
        t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", ln)
        t = _MD_DECO.sub("", t).strip()
        if len(t) >= 4:
            return t[:80]
    return "招聘贴"


def _gh_company(body):
    """公司名尽力而为: 「公司: xx」标注 > 首行首个[xx] (排除纯地名)> 首行 **加粗** > 空。"""
    m = re.search(r"公\s*司[名\s]*[:：]\s*([^\n，,。/|;；]{2,30})", body)
    if m:
        return m.group(1).strip()
    first = body.splitlines()[0]
    for m in re.finditer(r"【([^】\n]{2,30})】", first):
        seg = re.split(r"[｜|,，/]", m.group(1))[0].strip()
        if seg and not re.search(
                r"北京|上海|广州|深圳|杭州|成都|武汉|西安|远程|海外|新加坡|迪拜|内推|急招|社招|校招|全职|兼职|实习", seg):
            return seg
    m = re.search(r"\*\*([^*\n]{2,30})\*\*", first)
    return m.group(1).strip() if m else ""


@register_source("github_hiring", bulk=True)
def fetch_github_hiring(_keywords):
    """阮一峰周刊月度招聘帖: 每条评论一个岗位, job_id={issue}-{comment_id}。
    抓当前 issue 后跟随正文里的历史帖链接, 共抓 github_hiring_months 个月。"""
    issue_ref = CFG.get("github_hiring_issue", "ruanyf/weekly#12953")
    repo, _, issue_no = issue_ref.partition("#")
    months = int(CFG.get("github_hiring_months", 2))
    token = CFG.get("github_token") or ""
    proxies = {"https": CFG["proxy"], "http": CFG["proxy"]} if CFG.get("proxy") else None

    s = requests.Session()
    s.headers.update(UA)
    s.headers["Accept"] = "application/vnd.github+json"
    if token:
        s.headers["Authorization"] = f"Bearer {token}"
    api = f"https://api.github.com/repos/{repo}/issues"

    # 每月开新帖: open issues 里有更新的「谁在招人」就用最新的
    try:
        r = s.get(api, params={"state": "open", "per_page": 100}, timeout=T, proxies=proxies)
        if r.status_code == 200:
            latest = max(
                (int(i["number"]) for i in r.json()
                 if "谁在招人" in (i.get("title") or "") and i.get("pull_request") is None),
                default=0)
            if latest > int(issue_no):
                print(f"  [github_hiring] 发现新帖 #{latest} (配置 #{issue_no}), 自动使用", file=sys.stderr)
                issue_no = str(latest)
    except Exception as e:
        print(f"  [github_hiring] 检查最新帖失败: {e}", file=sys.stderr)

    issues = [issue_no]
    try:
        r = s.get(f"{api}/{issue_no}", timeout=T, proxies=proxies)
        if r.status_code == 200:
            for n in re.findall(r"/issues/(\d+)", r.json().get("body") or ""):
                if n != issue_no and n not in issues:
                    issues.append(n)
                if len(issues) >= months:
                    break
    except Exception as e:
        print(f"  [github_hiring] 取 issue 正文失败: {e}", file=sys.stderr)

    jobs = []
    for no in issues[:months]:
        page = 1
        while True:
            r = s.get(f"{api}/{no}/comments", params={"per_page": 100, "page": page},
                      timeout=T, proxies=proxies)
            if r.status_code == 403:
                print(f"  [github_hiring] 限流/403 ({r.headers.get('x-ratelimit-remaining','?')} 剩余), 提前结束", file=sys.stderr)
                return jobs
            if r.status_code != 200:
                print(f"  [github_hiring] issue {no}: HTTP {r.status_code}", file=sys.stderr)
                break
            batch = r.json()
            if not batch:
                break
            for c in batch:
                body = (c.get("body") or "").strip()
                if not body:
                    continue
                jobs.append(dict(
                    source="谁在招人(github)", job_id=f"{no}-{c['id']}",
                    company=_gh_company(body), title=_gh_title(body),
                    url=c["html_url"], location="", salary="",
                    publish_time=(c.get("created_at") or "")[:10],
                    description=body, category=""))
            if len(batch) < 100:
                break
            page += 1
    return jobs


def _proxies():
    return {"https": CFG["proxy"], "http": CFG["proxy"]} if CFG.get("proxy") else None


_STRIP = re.compile(r"<[^>]+>")


@register_source("remoteok", bulk=True)
def fetch_remoteok(_kws):
    """RemoteOK 公开 API (远程职位板, 走代理)。"""
    arr = _get("https://remoteok.com/api", headers=UA, timeout=T,
               proxies=_proxies()).json()
    jobs = []
    for it in arr[1:301]:  # [0] 是 legal meta; 按日期倒序取前300
        if not isinstance(it, dict) or not it.get("position"):
            continue
        sal = ""
        if it.get("salary_min") or it.get("salary_max"):
            sal = f"${it.get('salary_min') or ''}-${it.get('salary_max') or ''}"
        jobs.append(dict(source="remoteok", job_id=str(it.get("id") or it.get("url") or ""),
                         company=it.get("company") or "", title=(it["position"] or "").strip(),
                         url=it.get("url") or "", location=it.get("location") or "Remote",
                         salary=sal, publish_time=(it.get("date") or "")[:10],
                         description=_STRIP.sub(" ", it.get("description") or "")[:8000],
                         tags=",".join(it.get("tags") or []), category=""))
    return jobs


_WWR_SAL_RANGE = re.compile(
    r"\$\s?\d{2,3}(?:,\d{3})+\s*[-–—~]\s*\$?\s?\d{2,3}(?:,\d{3})+")


def _wwr_salary(desc):
    """WWR 的 RSS 不带薪资字段, 但 JD 正文常写年薪区间 ($150,000 - $200,000)。
    优先取 salary/compensation 关键词附近的区间, 其次全文第一个年薪级区间。"""
    head = desc[:4000]
    m = re.search(r"(?:salary|compensation|pay)\S*\s{0,20}is\s{0,20}|(?:salary|compensation)\s*[:\-–—]?\s*",
                  head, re.I)
    win = head[m.end():m.end() + 160] if m else ""
    r = _WWR_SAL_RANGE.search(win) if win else None
    if not r:
        r = _WWR_SAL_RANGE.search(head)
    if r:
        return re.sub(r"\s+", " ", r.group(0)).strip()[:40]
    return ""


@register_source("weworkremotely", bulk=True)
def fetch_wwr(_kws):
    """WeWorkRemotely 全站 RSS (远程职位板, 走代理)。"""
    import xml.etree.ElementTree as ET
    r = _get("https://weworkremotely.com/remote-jobs.rss", headers=UA,
             timeout=T, proxies=_proxies())
    jobs = []
    for it in ET.fromstring(r.content).iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        comp, _, pos = title.partition(": ")
        desc = re.sub(r"\s+", " ", _STRIP.sub(" ", it.findtext("description") or "")).strip()
        pub = ""
        try:
            pub = parsedate_to_datetime(it.findtext("pubDate") or "").strftime("%Y-%m-%d")
        except Exception:
            pass
        jobs.append(dict(source="weworkremotely", job_id=link, company=comp.strip(),
                         title=(pos or title).strip(), url=link,
                         location=(it.findtext("{*}region") or "").strip() or "Remote",
                         salary=_wwr_salary(desc), publish_time=pub,
                         description=desc[:8000],
                         tags="", category=""))
    return jobs


# hn_hiring 评论解析: 约定俗成 '公司 | 岗位 | 地点/远程 | ...' 开头但不守规矩的占两三成
_HN_LABELISH = re.compile(
    r"^(location|remote|salary|compensation|visa|jobs?|positions?|roles?|titles?|stack|tech|"
    r"contact|apply|hiring|onsite|on-site|type|relocation|internship)\b", re.I)
_HN_LOCISH = re.compile(
    r"remote|onsite|on-site|hybrid|worldwide|\b(SF|NYC|New York|London|Berlin|Europe|EU|US|USA|"
    r"United States|Canada|India|Amsterdam|Tokyo|Singapore|Australia|Bangalore)\b", re.I)
_HN_SAL = re.compile(
    r"([$€£]\s?\d{2,3}[kK](?:\s*[-–—~]\s*[$€£]?\s?\d{2,3}[kK])?"
    r"|[$€£]\s?\d{1,3}(?:,\d{3})+(?:\s*[-–—~]\s*[$€£]?\s?\d{1,3}(?:,\d{3})+)?)")


_HN_CITYST = re.compile(r"^[A-Z][a-zA-Z .]+,\s*[A-Z]{2}$")  # Berkeley, CA 式城市段
_HN_TYPEISH = re.compile(
    r"^(full[ -]?time|part[ -]?time|f/?t\b|p/?t\b|contract(or)?|freelance|perm(anent)?|"
    r"intern(ship)?s?\b|remote|onsite|on-site|hybrid)\b", re.I)


def _hn_mdstrip(s):
    return s.strip().strip("*_`#").strip()


def _hn_ok_field(s):
    return bool(s) and len(s) <= 70 and not _HN_LABELISH.match(s) and "http" not in s.lower()


def _hn_titleish(p):
    """能不能当标题: 非标签/非地点/非薪资/非就业类型段。"""
    if not p or _HN_LABELISH.match(p) or "http" in p.lower():
        return False
    if _HN_LOCISH.search(p) or _HN_SAL.search(p) or _HN_CITYST.match(p):
        return False
    if len(p) < 32 and _HN_TYPEISH.match(p):
        return False
    return True


def _hn_lines(raw_html):
    """Algolia 评论 HTML 里 <p>/<br> 是段落结构: 头部pipe行和正文是分开的段。
    先转 \n 再 strip, 保住结构——直接 collapse 成一行是旧版解析出垃圾字段的根因。"""
    t = re.sub(r"<p\s*/?>", "\n", raw_html)
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = html.unescape(_STRIP.sub(" ", t))
    return [re.sub(r"\s+", " ", ln).strip() for ln in t.split("\n")
            if re.sub(r"\s+", " ", ln).strip()]


def _parse_hn_hiring(lines, txt):
    """lines: 按段切分后的评论行; txt: 单行流 (薪资扫描/兜底用)。
    头部 pipe 行逐段校验: 标签样开头 (Location:/Remote:) 不当公司名; 标题跳过地点/薪资段,
    长段截断而非放弃; 地点优先含 remote 的行/段。返回 (company,title,loc,sal)。"""
    head = lines[0] if lines else ""
    parts = [p.strip() for p in head.split("|")]
    company = title = loc = sal = ""
    rest = parts
    if len(parts) > 1 and _hn_ok_field(parts[0]):
        company = _hn_mdstrip(parts[0])[:60]
        rest = parts[1:]
    for p in rest[:5]:
        if _hn_titleish(p):
            title = _hn_mdstrip(p)[:80]
            break
    if not title:  # 兜底: 第一行非标签文本
        for ln in lines[:4]:
            if not _HN_LABELISH.match(ln) and len(ln) >= 15:
                title = _hn_mdstrip(ln)[:80]
                break
    if not title:
        title = txt[:80]
    for p in parts[1:6]:
        if re.search(r"remote", p, re.I) and len(p) <= 90:
            loc = p[:60]
            break
    if not loc:
        for p in parts[1:6]:
            if _HN_LOCISH.search(p) and len(p) <= 90:
                loc = p[:60]
                break
    if not loc:  # pipe 段里没有就扫行 (Remote: Yes / Location: X 标签行)
        for ln in lines[:4]:
            if re.search(r"remote", ln, re.I) and len(ln) <= 90:
                loc = re.sub(r"^remote\s*[:\-–—]?\s*", "", ln, flags=re.I)[:60] or ln[:60]
                break
    if not loc:
        for ln in lines[:4]:
            if _HN_LOCISH.search(ln) and len(ln) <= 90:
                loc = re.sub(r"^location\s*[:\-–—]?\s*", "", ln, flags=re.I)[:60]
                break
    m = _HN_SAL.search(txt[:600])
    if m:
        sal = re.sub(r"\s+", " ", m.group(1)).strip()[:40]
    return company, title, loc, sal


@register_source("hn_hiring", bulk=True)
def fetch_hn_hiring(_kws):
    """Hacker News 每月「Ask HN: Who is hiring」主贴评论 (Algolia API)。"""
    hits = _get("https://hn.algolia.com/api/v1/search_by_date",
                params={"tags": "story,author_whoishiring", "hitsPerPage": 15},
                headers=UA, timeout=T, proxies=_proxies()).json().get("hits") or []
    sid = next((h.get("objectID") for h in hits
                if "who is hiring" in (h.get("title") or "").lower()
                and "freelanc" not in (h.get("title") or "").lower()), None)
    if not sid:
        return []
    root = _get(f"https://hn.algolia.com/api/v1/items/{sid}",
                headers=UA, timeout=T, proxies=_proxies()).json()
    jobs = []
    for c in root.get("children") or []:
        lines = _hn_lines(c.get("text") or "")
        txt = " ".join(lines)
        if len(txt) < 30:
            continue
        comp, title, loc, sal = _parse_hn_hiring(lines, txt)
        jobs.append(dict(source="hn_hiring", job_id=str(c.get("id")),
                         company=comp, title=title,
                         url=f"https://news.ycombinator.com/item?id={c['id']}",
                         location=loc, salary=sal,
                         publish_time=(c.get("created_at") or "")[:10],
                         description=txt[:8000], tags="", category=""))
    return jobs


@register_source("v2ex", bulk=True)
def fetch_v2ex(_kws):
    """V2EX 酷工作节点 (国内远程/技术岗, 走代理)。"""
    arr = _get("https://www.v2ex.com/api/topics/show.json",
               params={"node_name": "cv"}, headers=UA, timeout=T,
               proxies=_proxies()).json()
    jobs = []
    for t in arr if isinstance(arr, list) else []:
        pub = ""
        try:
            pub = datetime.fromtimestamp(t.get("created", 0)).strftime("%Y-%m-%d")
        except Exception:
            pass
        jobs.append(dict(source="v2ex酷工作", job_id=str(t.get("id")),
                         company="", title=t.get("title") or "",
                         url=t.get("url") or f"https://www.v2ex.com/t/{t.get('id')}",
                         location="", salary="", publish_time=pub,
                         description=_STRIP.sub(" ", t.get("content") or "")[:8000],
                         tags="", category=""))
    return jobs


@register_source("boss", bulk=True, browser=True)
def _fetch_boss(kws):
    from . import browser_fetch
    return browser_fetch.fetch_boss(kws)


@register_source("liepin", bulk=True, browser=True)
def _fetch_liepin(kws):
    from . import browser_fetch
    return browser_fetch.fetch_liepin(kws)


@register_source("linkedin", bulk=True, browser=True)
def _fetch_linkedin(kws):
    from . import browser_fetch
    return browser_fetch.fetch_linkedin(kws)


@register_source("hiringcafe", bulk=True, browser=True)
def _fetch_hiringcafe(kws):
    from . import browser_fetch
    return browser_fetch.fetch_hiringcafe(kws)


@register_source("startupjobs", bulk=True, browser=True)
def _fetch_startupjobs(kws):
    from . import browser_fetch
    return browser_fetch.fetch_startupjobs(kws)


# DrissionPage 源需要真实浏览器(登录态/验证码),
# IIS/session-0 跑不了 → api 层把这些源委托给用户会话的 localagent。
# 新增 browser_fetch 源时在 wrapper 上用 register_source(..., browser=True);
# localagent/config.json 的 browser_sources 白名单也要同步加。

try: # 移植自 wenke-radar-ref 的额外源
    import_module(".sources_extra", __package__)
except Exception as _e:
    print(f"[sources] sources_extra 加载失败: {_e}", file=sys.stderr)

try: # 海外英文源 (remoteai/terac/hn_jobs)
    import_module(".sources_overseas", __package__)
except Exception as _e:
    print(f"[sources] sources_overseas 加载失败: {_e}", file=sys.stderr)
