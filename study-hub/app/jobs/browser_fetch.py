"""Boss直聘 / 猎聘 / LinkedIn 浏览器自采集 (基于 DrissionPage 真 Chrome 接管)。

核心采集模型:
- Boss: 首页拟人搜索 + 真实滚轮加载 + 跳过 watch.db 已知岗 + 逐新卡点击并以
  tab.listen 原生拦截 /wapi/zpgeek/job/detail.json, 命中风控时触发熔断保留已抓结果。
- 猎聘: tab.listen 拦截 com.liepin.searchfront4c.pc-search-job (POST) 被动收列表 JSON;
  仅对新岗补 JD, 优先用 Cookie 接力的轻量 SessionPage 抓取, 失败自动回退浏览器 tab.get。
- LinkedIn: 独立海外代理 Chromium 实例 (9323), 容器内真实滚轮 + 增量跳点 + 详情防串台校验。
- 登录态: 独立持久化目录 data/dp-profile-domestic / data/dp-profile-intl;
  单轮采集内共享同一浏览器实例, 避免反复冷启动与会话 Cookie 丢失。
"""
from __future__ import annotations

import json
import re
import sys
import time
from contextlib import nullcontext
from urllib.parse import quote

from ..config import CFG
from . import db as jobdb
from .dp_engine import (
    SESSION,
    CircuitBreaker,
    LoginRequired,
    _cfg_bool,
    _cfg_int,
    _cfg_str,
    cookies_dict,
    ele_text,
    extract_packet_json,
    find_ele,
    find_eles,
    human_click,
    human_pause,
    human_scroll,
    human_type,
    is_tab_alive,
    make_session_page,
    sleep_r,
    wait_gate,
)

PAGES = int(CFG.get("browser_pages", 3))
MAX_CARDS = int(CFG.get("browser_max_cards", 60))
LI_MAX = int(CFG.get("browser_linkedin_max", 20))
DESC_MAX = int(CFG.get("browser_desc_max", 30))
WAIT_LOGIN = int(CFG.get("browser_wait_login_sec", 600))


def browser_session_scope(*, skip_seen: bool | None = None, force_close: bool = False):
    """对外暴露的会话作用域: 供 collector 跨多个浏览器源复用同一 Chrome 实例。"""
    return SESSION.session_scope(skip_seen=skip_seen, force_close=force_close)


def _ensure_scope(*, skip_seen: bool | None = None):
    if SESSION.in_scope:
        return nullcontext(SESSION)
    return SESSION.session_scope(skip_seen=skip_seen)


def job(source, jid, title, company, url, loc, salary, desc="", cat="", pub=""):
    return dict(
        source=source,
        job_id=jid,
        company=company,
        title=title,
        url=url,
        location=loc,
        salary=salary,
        publish_time=pub,
        description=desc,
        category=cat,
    )


def _known_ids(source_label: str) -> set[str]:
    """查询 watch.db 中同源且已有完整 JD 的 job_id 集合, 用于增量跳过重复点击。"""
    if SESSION.skip_seen_override is False:
        return set()
    if SESSION.skip_seen_override is None and not _cfg_bool("browser_skip_seen", True):
        return set()
    prefix = f"{source_label}::"
    c = None
    try:
        c = jobdb.con()
        rows = c.execute(
            "SELECT k FROM jobs WHERE source = ? AND LENGTH(TRIM(COALESCE(description, ''))) > 40",
            (source_label,),
        ).fetchall()
        out = set()
        for r in rows:
            k = str(r[0] or "")
            if k.startswith(prefix):
                out.add(k[len(prefix):])
        return out
    except Exception:
        return set()
    finally:
        if c is not None:
            try:
                c.close()
            except Exception:
                pass


def scroll_all(tab, card_sel: str, max_rounds: int = 50) -> list:
    """渐进真实滚轮加载列表, 计数稳定后触底再确认。"""
    last, stable = 0, 0
    for _ in range(max_rounds):
        human_scroll(tab, rounds=1, delta_range=(420, 760))
        sleep_r(0.9, 1.6)
        n = len(find_eles(tab, card_sel, timeout=0))
        if n == last:
            stable += 1
            if stable == 3:
                try:
                    tab.scroll.to_bottom()
                except Exception:
                    pass
            if stable >= 6:
                break
        else:
            stable, last = 0, n
    return find_eles(tab, card_sel, timeout=0)


# ---------------- Boss直聘 (拟人搜索 + detail.json 监听) ----------------

BOSS_CARD = "ul.rec-job-list li.job-card-box, li.job-card-box"
BOSS_LOGIN = ".btn-sign-switch, a[ka='403_login'], .btn-login"
BOSS_SECURITY = ("verify-slider", "zpverify", "/web/user/safe/", "/zp/verify", "/web/passport/")
BOSS_LOGIN_COOKIES = {"bst", "wt2", "zp_at", "geek_zp_token"}


def _boss_card_eid(card) -> str:
    a = find_ele(card, "a[href*='job_detail']", timeout=0)
    if not a:
        return ""
    u = a.attr("href") or ""
    m = re.search(r"/job_detail/([0-9a-f]+)", u)
    return m.group(1) if m else ""


def boss_ui_search(tab, kw: str) -> bool:
    """首页搜索框逐字键入关键词; 失败则回退直接跳转。"""
    try:
        cur_url = getattr(tab, "url", "") or ""
        if "zhipin.com" not in cur_url or "/web/geek/" in cur_url:
            tab.get("https://www.zhipin.com")
            sleep_r(1.0, 1.8)
        inp = find_ele(tab, "input.ipt-search", timeout=10)
        if not inp:
            return False
        human_type(tab, inp, kw)
        sleep_r(0.5, 0.9)
        btn = find_ele(tab, "button.btn-search", timeout=1)
        if btn:
            human_click(tab, btn)
        else:
            inp.input("\n", clear=False)
        deadline = time.time() + 15
        while time.time() < deadline:
            if "/web/geek/jobs" in (getattr(tab, "url", "") or ""):
                return True
            time.sleep(0.4)
        return False
    except Exception:
        return False


def parse_boss_detail(body):
    """zpData.jobInfo/brandComInfo/bossInfo → 统一 job dict (兼容 dict 与 JSON str)。"""
    try:
        if isinstance(body, (str, bytes)):
            if isinstance(body, bytes):
                body = body.decode("utf-8", errors="replace")
            root = json.loads(body)
        elif isinstance(body, dict):
            root = body
        else:
            return None
        zd = root.get("zpData") or {}
        ji, br, bo = (zd.get(k) or {} for k in ("jobInfo", "brandComInfo", "bossInfo"))
        eid, name = ji.get("encryptId") or "", ji.get("jobName") or ""
        if not eid or not name:
            return None
        hr = " ".join(x for x in (bo.get("name"), bo.get("title"), bo.get("activeTimeDesc")) if x)
        desc = (ji.get("postDescription") or "")[:8000]
        if hr:
            desc = f"[HR {hr}]\n" + desc
        labels = ji.get("jobLabels") or ji.get("skills") or []
        cat = " ".join(x for x in [ji.get("experienceName"), ji.get("degreeName"), *labels] if x)
        pub = (
            ji.get("publishTime")
            or ji.get("showTime")
            or ji.get("jobTime")
            or zd.get("refreshTime")
            or ""
        )
        return job(
            "boss直聘",
            eid,
            name,
            br.get("brandName") or "",
            f"https://www.zhipin.com/job_detail/{eid}.html",
            ji.get("locationName") or ji.get("address") or "",
            ji.get("salaryDesc") or "",
            desc=desc,
            cat=cat[:200],
            pub=str(pub)[:19],
        )
    except Exception:
        return None


def boss_card_fallback(card):
    """detail.json 未拦到时的 DOM 兜底。"""
    a = find_ele(card, "a[href*='job_detail']", timeout=0)
    u = (a.attr("href") or "") if a else ""
    m = re.search(r"/job_detail/([0-9a-f]+)", u)
    if not m:
        return None
    return job(
        "boss直聘",
        m.group(1),
        ele_text(card, ".job-name"),
        ele_text(card, ".company-name, .boss-name"),
        "https://www.zhipin.com" + u if u.startswith("/") else u,
        ele_text(card, ".job-area, .company-location"),
        ele_text(card, ".salary"),
        pub=ele_text(card, ".job-time, .info-desc, .tag-list .job-card-tag"),
    )


def fetch_boss(kws):
    max_cards = _cfg_int("browser_max_cards", MAX_CARDS)
    known = _known_ids("boss直聘")
    jobs, seen = [], set()
    breaker = CircuitBreaker(max_failures=4, name="boss")

    with _ensure_scope():
        browser = SESSION.get_browser("domestic")
        tab = browser.latest_tab
        try:
            for kw in kws:
                if breaker.tripped:
                    break
                if not boss_ui_search(tab, kw):
                    tab.get(f"https://www.zhipin.com/web/geek/jobs?query={quote(kw)}")
                wait_gate(tab, "boss", BOSS_LOGIN, BOSS_CARD, BOSS_SECURITY)
                try:
                    tab.scroll.to_top()
                except Exception:
                    pass
                scroll_all(tab, BOSS_CARD)
                total = len(find_eles(tab, BOSS_CARD, timeout=0))
                cap = min(total, max_cards)
                skipped, clicked = 0, 0
                print(f"  [boss] {kw}: 列表 {total} 张, 扫描前 {cap} 张", file=sys.stderr)
                tab.listen.start("/wapi/zpgeek/job/detail.json", method="GET")
                try:
                    for i in range(cap):
                        if any(x in (getattr(tab, "url", "") or "") for x in BOSS_SECURITY):
                            wait_gate(tab, "boss", BOSS_LOGIN, BOSS_CARD, BOSS_SECURITY)
                        els = find_eles(tab, BOSS_CARD, timeout=0)
                        if i >= len(els):
                            break
                        card = els[i]
                        eid = _boss_card_eid(card)
                        if eid and (eid in seen or eid in known):
                            skipped += 1
                            continue

                        j = None
                        try:
                            if clicked == 0 and i == 0 and len(els) > 1:
                                # 首卡默认展开可能不发 detail 请求, 先轻点第 2 张再点回
                                human_click(tab, els[1])
                                sleep_r(1.0, 1.6)
                                els = find_eles(tab, BOSS_CARD, timeout=0)
                                if i >= len(els):
                                    break
                                card = els[i]
                            tab.listen.clear()
                            human_click(tab, card)
                            pkt = tab.listen.wait(timeout=12, raise_err=False)
                            j = parse_boss_detail(extract_packet_json(pkt))
                        except Exception:
                            j = None

                        if not j:
                            els = find_eles(tab, BOSS_CARD, timeout=0)
                            if i < len(els):
                                j = boss_card_fallback(els[i])

                        clicked += 1
                        if j and j["job_id"] not in seen:
                            seen.add(j["job_id"])
                            jobs.append(j)
                            breaker.record_success()
                        elif not j:
                            if breaker.record_failure("boss 卡片详情获取失败"):
                                print("  [boss] 连续失败触发熔断, 停止本轮并保留已抓数据", file=sys.stderr)
                                break
                        human_pause(clicked)
                finally:
                    try:
                        tab.listen.stop()
                    except Exception:
                        pass
                print(f"  [boss] {kw}: 点击 {clicked} 张, 跳过已知 {skipped} 张", file=sys.stderr)
                if not breaker.tripped and kw != kws[-1]:
                    sleep_r(10, 20)
        except Exception as e:
            print(f"  [boss] 采集中断 ({e}), 已抓 {len(jobs)} 条仍入库", file=sys.stderr)
    return jobs


# ---------------- 猎聘 (listen 拦截 searchfront + 混合 SessionPage 补 JD) ----------------

LP_CARD = "div[class*='jobCardPcContainer'], div[class*='job-card-pc-container']"
LP_LOGIN = ".login-form, #loginBox, .header-login-btn"
LP_API = "com.liepin.searchfront4c.pc-search-job"
LP_DESC = ".job-intro-content, dd[data-selector], [class*='job-intro']"
LP_NEXT = ".list-pagination-box li.ant-pagination-next"
LP_SUB_CLOSE = "div[class*='subscribe-close-btn']"
LP_SECURITY = ("safe.liepin.com", "/v/intercept/")
LIEPIN_LOGIN_COOKIES = {"UniqueKey", "lt_auth", "AccessTour", "c_flag", "user_roles"}


def parse_liepin_resp(body):
    """data.data.jobCardList / data.jobCardList → job dict 列表 (兼容 dict 与 JSON str)。"""
    try:
        if isinstance(body, (str, bytes)):
            if isinstance(body, bytes):
                body = body.decode("utf-8", errors="replace")
            root = json.loads(body)
        elif isinstance(body, dict):
            root = body
        else:
            return []
        data = root.get("data") or {}
        lst = (data.get("data") or {}).get("jobCardList") or data.get("jobCardList") or []
        out = []
        for it in lst:
            jb, comp, hr = (it.get(k) or {} for k in ("job", "comp", "recruiter"))
            jid = jb.get("jobId")
            if not jid:
                continue
            hr_s = " ".join(x for x in (hr.get("recruiterName"), hr.get("recruiterTitle")) if x)
            out.append(
                job(
                    "猎聘",
                    str(jid),
                    jb.get("title") or "",
                    comp.get("compName") or "",
                    jb.get("link") or "",
                    jb.get("dq") or "",
                    jb.get("salary") or "",
                    desc=f"[HR {hr_s}]\n" if hr_s else "",
                    cat=" ".join(
                        x for x in (jb.get("requireWorkYears"), jb.get("requireEduLevel")) if x
                    )[:200],
                    pub=(jb.get("refreshTime") or "")[:19],
                )
            )
        return out
    except Exception:
        return []


def _drain_liepin_packets(tab, jobs: list, seen: set, first_timeout: float = 8.0) -> int:
    """收干当前页触发的 searchfront4c 数据包 (POST 请求, 跳过 cond-init)。"""
    added = 0
    timeout = first_timeout
    for _ in range(12):
        pkt = tab.listen.wait(timeout=timeout, raise_err=False)
        if not pkt:
            break
        timeout = 0.8
        url = getattr(pkt, "url", "") or ""
        if LP_API not in url or "cond-init" in url:
            continue
        for j in parse_liepin_resp(extract_packet_json(pkt)):
            if j["job_id"] not in seen:
                seen.add(j["job_id"])
                jobs.append(j)
                added += 1
    return added


def fetch_liepin(kws):
    pages = _cfg_int("browser_pages", PAGES)
    desc_max = _cfg_int("browser_desc_max", DESC_MAX)
    use_session = _cfg_bool("browser_session_detail", True)
    known = _known_ids("猎聘")
    jobs, seen = [], set()

    with _ensure_scope():
        browser = SESSION.get_browser("domestic")
        tab = browser.latest_tab
        tab.listen.start(LP_API)
        try:
            for kw in kws:
                if kw != kws[0]:
                    sleep_r(5, 8)
                tab.listen.clear()
                tab.get(f"https://www.liepin.com/zhaopin/?key={quote(kw)}&currentPage=0")
                wait_gate(tab, "liepin", LP_LOGIN, LP_CARD, LP_SECURITY)
                before = len(jobs)
                for pg in range(pages):
                    _drain_liepin_packets(tab, jobs, seen, first_timeout=8.0 if pg == 0 else 6.0)
                    close_btn = find_ele(tab, LP_SUB_CLOSE, timeout=0)
                    if close_btn:
                        try:
                            human_click(tab, close_btn)
                        except Exception:
                            pass
                    if not find_ele(tab, LP_CARD, timeout=5):
                        break
                    sleep_r(1.5, 2.6)
                    nxt = find_ele(tab, LP_NEXT, timeout=0)
                    if not nxt or "ant-pagination-disabled" in (nxt.attr("class") or ""):
                        break
                    link_btn = find_ele(nxt, "button.ant-pagination-item-link", timeout=0) or nxt
                    tab.listen.clear()
                    human_click(tab, link_btn)
                    sleep_r(1.5, 2.5)
                print(f"  [liepin] {kw}: +{len(jobs) - before} 条", file=sys.stderr)
        except Exception as e:
            print(f"  [liepin] 列表采集中断 ({e}), 已抓 {len(jobs)} 条", file=sys.stderr)
        finally:
            try:
                tab.listen.stop()
            except Exception:
                pass

        # 按需补 JD 正文: 跳过 watch.db 已知岗, 优先 SessionPage Cookie 接力, 连续失败自动回退浏览器
        targets = [
            j for j in jobs
            if j["job_id"] not in known and len(j["description"]) <= 30 and j.get("url")
        ][:desc_max]
        skipped = sum(1 for j in jobs if j["job_id"] in known)
        sp = make_session_page(tab) if (use_session and targets) else None
        sess_n, brow_n, sess_misses = 0, 0, 0
        breaker = CircuitBreaker(max_failures=4, name="liepin-detail")

        for j in targets:
            if breaker.tripped:
                break
            got = ""
            if sp is not None:
                try:
                    sp.get(j["url"], timeout=15)
                    got = ele_text(sp, LP_DESC, timeout=0)
                    if got:
                        sess_n += 1
                        sess_misses = 0
                    else:
                        sess_misses += 1
                        if sess_misses >= 2:
                            sp = None  # 详情页强依赖 JS 或被拦截, 平滑降级到浏览器
                except Exception:
                    sess_misses += 1
                    if sess_misses >= 2:
                        sp = None
            if not got and sp is None:
                try:
                    tab.get(j["url"])
                    sleep_r(2.2, 3.6)
                    if any(x in (getattr(tab, "url", "") or "") for x in LP_SECURITY):
                        breaker.record_failure("liepin 详情页触发安全验证")
                        continue
                    got = ele_text(tab, LP_DESC, timeout=3)
                    if got:
                        brow_n += 1
                        breaker.record_success()
                    else:
                        breaker.record_failure("liepin 详情页正文为空")
                except Exception as e:
                    breaker.record_failure(str(e))
                    continue
            if got:
                j["description"] += got[:8000]
        print(
            f"  [liepin] 共 {len(jobs)} 条, 跳过已知 {skipped} 条, "
            f"补JD {sess_n + brow_n} 条 (session={sess_n}, browser={brow_n})",
            file=sys.stderr,
        )
    return jobs


# ---------------- LinkedIn (独立海外代理 Chromium 实例) ----------------

LI_CARD = "li[data-occludable-job-id], .job-card-container"
LI_LOGIN = ".login__form, .authwall, input[name='session_key']"
LI_SECURITY = ("authwall", "/checkpoint/", "security-verification", "challenge/")
LI_DETAIL = "#job-details, .jobs-description__content, .jobs-box__html-content"
LI_LIST = "div.jobs-search-results-list, ul.jobs-search__results-list"


def _li_job_from_card(card, jid: str):
    title = ele_text(card, ".job-card-list__title, .job-card-container__link strong, a[aria-label]")
    if not title:
        a = find_ele(card, "a[aria-label]", timeout=0)
        title = (a.attr("aria-label") or "").strip() if a else ""
    company = ele_text(card, ".artdeco-entity-lockup__subtitle, .job-card-container__primary-description")
    loc = ele_text(card, ".artdeco-entity-lockup__caption, .job-card-container__metadata-item")
    return job(
        "linkedin",
        jid,
        title,
        company,
        f"https://www.linkedin.com/jobs/view/{jid}/",
        loc,
        "",
    )


def _li_card_jid(card) -> str:
    jid = (card.attr("data-occludable-job-id") or card.attr("data-job-id") or "").strip()
    if jid:
        return jid
    a = find_ele(card, "a[href*='/jobs/view/']", timeout=0)
    href = (a.attr("href") or "") if a else ""
    m = re.search(r"/jobs/view/(\d+)", href)
    return m.group(1) if m else ""


def fetch_linkedin(kws):
    li_max = _cfg_int("browser_linkedin_max", LI_MAX)
    kws = CFG.get("browser_linkedin_keywords") or kws
    known = _known_ids("linkedin")
    jobs, seen = [], set()
    breaker = CircuitBreaker(max_failures=4, name="linkedin")

    with _ensure_scope():
        browser = SESSION.get_browser("intl")
        tab = browser.latest_tab
        try:
            for kw in kws:
                if breaker.tripped:
                    break
                if kw != kws[0]:
                    sleep_r(5, 8)
                tab.get(f"https://www.linkedin.com/jobs/search/?keywords={quote(kw)}&f_TPR=r2592000")
                wait_gate(tab, "linkedin", LI_LOGIN, LI_CARD, LI_SECURITY)
                lst = find_ele(tab, LI_LIST, timeout=2)
                cards, stable, last = [], 0, 0
                for _ in range(30):
                    cards = find_eles(tab, LI_CARD, timeout=0)
                    if len(cards) == last:
                        stable += 1
                        if stable >= 3:
                            break
                    else:
                        stable, last = 0, len(cards)
                    if len(cards) >= li_max:
                        break
                    human_scroll(tab, rounds=1, delta_range=(360, 620), container_ele=lst)
                    sleep_r(1.3, 2.2)

                cap = min(len(find_eles(tab, LI_CARD, timeout=0)), li_max)
                print(f"  [linkedin] {kw}: 列表 {len(cards)} 张, 扫描前 {cap} 张", file=sys.stderr)
                before = len(jobs)
                skipped = 0
                for i in range(cap):
                    if any(x in (getattr(tab, "url", "") or "") for x in LI_SECURITY):
                        wait_gate(tab, "linkedin", LI_LOGIN, LI_CARD, LI_SECURITY)
                    try:
                        els = find_eles(tab, LI_CARD, timeout=0)
                        if i >= len(els):
                            break
                        card = els[i]
                        jid = _li_card_jid(card)
                        if not jid or jid in seen or jid in known:
                            if jid in known:
                                skipped += 1
                            continue
                        prev_desc = ele_text(tab, LI_DETAIL, timeout=0)
                        human_click(tab, card)
                        # 等右侧详情切换到新岗位, 防止读到上一张卡的残留 JD
                        det_text = ""
                        deadline = time.time() + 8.0
                        while time.time() < deadline:
                            cur_desc = ele_text(tab, LI_DETAIL, timeout=0)
                            cur_url = getattr(tab, "url", "") or ""
                            if cur_desc and (jid in cur_url or cur_desc != prev_desc):
                                det_text = cur_desc
                                break
                            time.sleep(0.4)
                        if not det_text:
                            det_text = ele_text(tab, LI_DETAIL, timeout=0)

                        j = _li_job_from_card(card, jid)
                        if det_text:
                            j["description"] = det_text[:8000]
                        seen.add(jid)
                        jobs.append(j)
                        breaker.record_success()
                    except Exception as e:
                        if breaker.record_failure(str(e)):
                            break
                        continue
                    sleep_r(1.2, 2.5)
                print(f"  [linkedin] {kw}: +{len(jobs) - before} 条 (跳过已知 {skipped} 条)", file=sys.stderr)
        except Exception as e:
            print(f"  [linkedin] 采集中断 ({e}), 已抓 {len(jobs)} 条", file=sys.stderr)
    return jobs


# ---------------- hiring.cafe (Cloudflare 站, 页面内 fetch 内部 API) ----------------

HC_HOME = "https://hiring.cafe/"
HC_API = "/api/search-jobs"
HC_SECURITY = ["cdn-cgi", "challenges.cloudflare", "Just a moment"]


def _hc_page_fetch(tab, body: dict, timeout: float = 20.0):
    """SSR 取值: 导航 ?searchState=..., 等 __NEXT_DATA__ 水合前取 ssrHits。

    内部 API POST /api/search-jobs 已下线 (405 Method not allowed);
    搜索结果现在由 Next.js SSR 直出到 __NEXT_DATA__.props.pageProps.ssrHits,
    水合完成后 __NEXT_DATA__ 会被清掉, 必须导航后立即取。
    """
    import urllib.parse
    state = body.get("searchState") or {}
    url = HC_HOME + "?searchState=" + urllib.parse.quote(json.dumps(state))
    tab.get(url)
    sleep_r(3, 5)
    deadline = time.time() + timeout
    while time.time() < deadline:
        v = tab.run_js(
            "return (function(){const pp=(window.__NEXT_DATA__||{}).props;"
            "if(!pp)return null;const h=(pp.pageProps&&pp.pageProps.ssrHits)||[];"
            "return JSON.stringify({total:pp.pageProps.ssrTotalCount||0,"
            "page:pp.pageProps.ssrPage||0,results:h})})()"
        )
        if v:
            return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
        time.sleep(0.4)
    return ""


def _hc_norm(raw: dict) -> dict:
    """结果对象字段名随版本漂移 (v5_processed_* / job_information / 平铺), 多键兜底。"""
    j5 = raw.get("v5_processed_job_data") or {}
    c5 = raw.get("v5_processed_company_data") or {}
    info = raw.get("job_information") or {}
    title = j5.get("role_title") or j5.get("core_job_title") or raw.get("title") or info.get("title") or ""
    company = c5.get("name") or raw.get("company_name") or j5.get("company_name") or ""
    locs = j5.get("location") or j5.get("locations") or j5.get("workplace_countries") \
        or j5.get("boundless_workplace_countries") or raw.get("locations") or []
    if isinstance(locs, list):
        locs = ", ".join(str(x.get("country") or x.get("name") or x) if isinstance(x, dict) else str(x) for x in locs)
    loc = str(locs or "")
    wp = j5.get("workplace_type") or raw.get("workplace_type") or ""
    if wp:
        loc = (loc + " " + wp).strip()
    if j5.get("is_workplace_worldwide_ok"):
        loc = (loc + " worldwide").strip()
    sal = j5.get("yearly_min_compensation") or j5.get("salary") or raw.get("salary") or ""
    if isinstance(sal, (int, float)):
        sal = f"${int(sal):,}/yr"
    jid = raw.get("id") or raw.get("board_token") or raw.get("objectID") or raw.get("requisition_id") or ""
    url = raw.get("apply_url") or j5.get("apply_url") or raw.get("url") or ""
    desc = info.get("description") or j5.get("requirements_summary") or raw.get("description") or ""
    pub = raw.get("estimated_publish_date") or raw.get("processed_at") or ""
    return job("hiringcafe", str(jid), title, company, url, loc, str(sal), desc[:8000], pub=str(pub)[:19])


def fetch_hiringcafe(kws):
    """hiring.cafe 聚合器: 全量拉关键词搜索结果 (官方内部 API, 真实浏览器会话)。

    kws 取 tracks 的 browser_keywords / search_keywords; 也吃 CFG['hiringcafe_keywords']。
    """
    kws = CFG.get("hiringcafe_keywords") or kws
    known = _known_ids("hiringcafe")
    jobs, seen = [], set()

    with _ensure_scope():
        browser = SESSION.get_browser("intl")
        tab = browser.latest_tab
        try:
            tab.get(HC_HOME)
            sleep_r(2, 3)
            if any(x in (getattr(tab, "title", "") or "") for x in HC_SECURITY) or \
               any(x in (getattr(tab, "url", "") or "") for x in HC_SECURITY):
                wait_gate(tab, "hiringcafe", "__never__", "body", tuple(HC_SECURITY))
            for kw in kws:
                body = {"searchState": {"searchQuery": kw, "workplaceTypes": ["Remote"],
                                        "sortBy": "default"}}
                txt = _hc_page_fetch(tab, body)
                if not txt or txt.startswith("ERR:"):
                    print(f"  [hiringcafe] {kw}: fetch失败 {txt[:80]}", file=sys.stderr)
                    continue
                try:
                    data = json.loads(txt)
                except Exception:
                    print(f"  [hiringcafe] {kw}: 非JSON ({txt[:60]})", file=sys.stderr)
                    continue
                results = data.get("results") or []
                if not results:
                    print(f"  [hiringcafe] {kw}: SSR无hits", file=sys.stderr)
                    continue
                before = len(jobs)
                for raw in results:
                    j = _hc_norm(raw)
                    if not j["job_id"] or j["job_id"] in seen or j["job_id"] in known:
                        continue
                    seen.add(j["job_id"])
                    jobs.append(j)
                print(f"  [hiringcafe] {kw}: +{len(jobs)-before} (SSR {len(results)}/总{data.get('total')})", file=sys.stderr)
                sleep_r(2, 4)
        except Exception as e:
            print(f"  [hiringcafe] 采集中断 ({e}), 已抓 {len(jobs)} 条", file=sys.stderr)
    return jobs


# ---------------- startup.jobs (服务端渲染列表页, CF 拦 curl) ----------------

SJ_HOME = "https://startup.jobs/"
SJ_SECURITY = ["cdn-cgi", "challenges.cloudflare", "Just a moment"]


def _sj_search(tab, kw):
    """startup.jobs 首页: query 输入 + workplace 勾 remote, 触发 Algolia 搜索。"""
    tab.run_js(r'''const i=document.querySelector('input[name="alert[query]"]');
if(i){i.value=%s;
i.dispatchEvent(new Event('input',{bubbles:true}));
i.dispatchEvent(new Event('change',{bubbles:true}));}
document.querySelectorAll('input[name="alert[workplace_type_ids][]"]').forEach(c=>{
  const want=(c.value==='remote');
  if(c.checked!==want){c.checked=want;c.dispatchEvent(new Event('change',{bubbles:true}));c.dispatchEvent(new Event('input',{bubbles:true}));}
});''' % json.dumps(kw))
    sleep_r(5, 6)


def _sj_extract(tab):
    """解析 startup.jobs 列表卡片: a[href=/slug-<id>], 容器=div.isolate(卡片根)。"""
    return tab.run_js(r'''return (function(){
const cards=[];
document.querySelectorAll('div.isolate a[href]').forEach(a=>{
  const h=a.getAttribute('href')||'';
  if(!/^\/[a-z0-9-]+-[0-9]{5,}$/.test(h))return;
  const box=a.closest('div.isolate')||a;
  const lines=(box.innerText||'').split('\n').map(s=>s.trim()).filter(s=>s&&s!=='·');
  cards.push({href:h,title:(a.innerText||'').trim().split('\n')[0].trim(),lines});
});
return JSON.stringify(cards);
})()''')


def fetch_startupjobs(kws):
    """startup.jobs 聚合器: 首页 alert[query] 输入框触发 Algolia 搜索, 卡片 DOM 解析。

    池子偏美初创 (US-remote 多), 地理交下游筛; 卡片含 Today/New 时间行。
    """
    kws = CFG.get("startupjobs_keywords") or kws
    known = _known_ids("startupjobs")
    jobs, seen = [], set()

    with _ensure_scope():
        browser = SESSION.get_browser("intl")
        tab = browser.latest_tab
        try:
            tab.get(SJ_HOME)
            sleep_r(4, 6)
            if any(x in (getattr(tab, "title", "") or "") for x in SJ_SECURITY) or \
               any(x in (getattr(tab, "url", "") or "") for x in SJ_SECURITY):
                wait_gate(tab, "startupjobs", "__never__", "body", tuple(SJ_SECURITY))
            for kw in kws:
                _sj_search(tab, kw)
                txt = _sj_extract(tab)
                if not txt:
                    print(f"  [startupjobs] {kw}: 无卡片", file=sys.stderr)
                    continue
                try:
                    cards = json.loads(txt)
                except Exception:
                    print(f"  [startupjobs] {kw}: 非JSON", file=sys.stderr)
                    continue
                before = len(jobs)
                for c in cards:
                    m = re.search(r"-(\d{5,})$", c.get("href") or "")
                    jid = m.group(1) if m else ""
                    if not jid or jid in seen or jid in known:
                        continue
                    seen.add(jid)
                    lines = [l for l in c.get("lines") or []]
                    title = c.get("title") or (lines[0] if lines else "")
                    company = lines[1] if len(lines) > 1 else ""
                    ti = next((k for k in range(2, len(lines))
                               if re.search(r"day|hour|week|month|Today|ago|New", lines[k], re.I)), len(lines))
                    loc = ", ".join(lines[2:ti])
                    pub = lines[ti] if ti < len(lines) else ""
                    url = SJ_HOME.rstrip("/") + c["href"]
                    jobs.append(job("startupjobs", jid, title, company, url, loc, "", "", pub=pub))
                print(f"  [startupjobs] {kw}: +{len(jobs)-before} (卡片{len(cards)})", file=sys.stderr)
                sleep_r(2, 4)
        except Exception as e:
            print(f"  [startupjobs] 采集中断 ({e}), 已抓 {len(jobs)} 条", file=sys.stderr)
    return jobs


# ---------------- 分站登录校验与交互式登录 ----------------


def _boss_logged_in(tab) -> bool:
    if not is_tab_alive(tab):
        return False
    url = getattr(tab, "url", "") or ""
    if any(x in url for x in BOSS_SECURITY):
        return False
    if find_ele(tab, BOSS_LOGIN, timeout=0) is not None:
        return False
    ck = cookies_dict(tab, "zhipin.com")
    if any(ck.get(k) for k in BOSS_LOGIN_COOKIES):
        return True
    if "zhipin.com" in url and not ck:
        try:
            body_len = tab.run_js("return document.body ? document.body.innerText.length : 0") or 0
            return int(body_len) > 500
        except Exception:
            return False
    return False


def _liepin_logged_in(tab) -> bool:
    if not is_tab_alive(tab):
        return False
    url = getattr(tab, "url", "") or ""
    if any(x in url for x in LP_SECURITY):
        return False
    if find_ele(tab, LP_LOGIN, timeout=0) is not None:
        return False
    ck = cookies_dict(tab, "liepin.com")
    if any(ck.get(k) for k in LIEPIN_LOGIN_COOKIES):
        return True
    if "liepin.com" in url and not ck:
        try:
            body_len = tab.run_js("return document.body ? document.body.innerText.length : 0") or 0
            return int(body_len) > 500
        except Exception:
            return False
    return False


def _linkedin_logged_in(tab) -> bool:
    if not is_tab_alive(tab):
        return False
    url = getattr(tab, "url", "") or ""
    if "/login" in url or any(x in url for x in LI_SECURITY):
        return False
    ck = cookies_dict(tab, "linkedin.com")
    return bool(ck.get("li_at"))


_SITE_OPEN = {
    "boss": ("domestic", "https://www.zhipin.com/web/geek/jobs?query=react", _boss_logged_in),
    "liepin": ("domestic", "https://www.liepin.com", _liepin_logged_in),
    "linkedin": ("intl", "https://www.linkedin.com/login", _linkedin_logged_in),
}


def login_mode(domestic=True, intl=True, targets=None, keep_session=False):
    """有头弹出/接管 Chrome 让用户扫码过验证:
    - 按 targets 精确打开待采站点 (兼容 domestic/intl 布尔参数);
    - 分站独立检测登录态, 所有目标站点均确认后才放行;
    - keep_session=True 时不关闭浏览器, 直接交由后续 fetch_* 复用同一会话。
    """
    if targets is not None:
        need = [s for s in ("boss", "liepin", "linkedin") if s in set(targets)]
    else:
        need = []
        if domestic:
            need.extend(["boss", "liepin"])
        if intl:
            need.append("linkedin")
    if not need:
        return

    site_tabs: dict[str, object] = {}
    opened_dom = False
    for site in need:
        kind, url, _checker = _SITE_OPEN[site]
        browser = SESSION.get_browser(kind, headless=False)
        if kind == "domestic":
            if not opened_dom:
                tab = browser.latest_tab
                opened_dom = True
            else:
                tab = browser.new_tab()
        else:
            tab = browser.latest_tab
        tab.get(url)
        site_tabs[site] = tab

    dom_sites = [s for s in need if _SITE_OPEN[s][0] == "domestic"]
    if dom_sites:
        print(f"已打开 {' + '.join(dom_sites)} (国内直连)。")
    if "linkedin" in site_tabs:
        print("已打开 LinkedIn 登录页 (走代理)。")
    print("请登录 (有滑块请手动拖掉)。所有目标站点均确认登录或窗口全部关闭后自动继续。")

    wait_sec = _cfg_int("browser_wait_login_sec", WAIT_LOGIN)
    t0, ready_hits, last_log = time.time(), 0, 0.0
    try:
        while time.time() - t0 < wait_sec:
            alive_sites = {s: t for s, t in site_tabs.items() if is_tab_alive(t)}
            if not alive_sites:
                break
            statuses = {s: _SITE_OPEN[s][2](t) for s, t in alive_sites.items()}
            if len(statuses) == len(site_tabs) and all(statuses.values()):
                ready_hits += 1
                if ready_hits >= 2:
                    print("[登录] 所有目标站点已确认登录, 自动继续…")
                    break
            else:
                ready_hits = 0
                if time.time() - last_log >= 30:
                    summary = ", ".join(f"{s}={'已登录' if ok else '未登录'}" for s, ok in statuses.items())
                    print(f"  [登录] 等待确认: {summary}", file=sys.stderr)
                    last_log = time.time()
            time.sleep(3)
        else:
            print(f"[登录] 等待超时 {wait_sec}s, 按当前登录态继续")
    except Exception:
        pass

    if not keep_session:
        SESSION.close_all(force=False)
        print("登录态已保存到 data/dp-profile-*。之后跑采集即可。")


def selftest(name: str):
    fns = {"boss": fetch_boss, "liepin": fetch_liepin, "linkedin": fetch_linkedin,
           "hiringcafe": fetch_hiringcafe, "startupjobs": fetch_startupjobs}
    with browser_session_scope(skip_seen=False):
        jobs = fns[name](["agent engineer"])
    print(f"{name}: 抓到 {len(jobs)} 条")
    for j in jobs[:5]:
        print("  ", j["title"][:30], "|", j["company"], "|", j["salary"], "|", j["url"][:60])


if __name__ == "__main__":
    if "--login" in sys.argv:
        login_mode()
    elif len(sys.argv) > 1 and sys.argv[1] in ("boss", "liepin", "linkedin", "hiringcafe", "startupjobs"):
        selftest(sys.argv[1])
    else:
        print("用法: python -m app.jobs.browser_fetch --login | boss | liepin | linkedin | hiringcafe | startupjobs")
