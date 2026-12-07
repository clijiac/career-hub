"""采集调度: 赛道过滤 → 去重入库 → 摘要 / Telegram。
CLI: python -m app.collector [--loop N] [--dry] [--sources a,b]"""
import argparse, html, sys, time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import datetime

import requests

from ..config import CFG, DATA, tracks
from . import db as jobdb
from . import matcher
from .registry import normalize_job
from .sources import SOURCES, BROWSER_SOURCES, BULK_SOURCES


def classify_tracks(job):
    """按赛道关键词给岗位打标签 (返回赛道名集合)。
    匹配词 = 该赛道的 search_keywords + include_keywords。"""
    text = f"{job.get('title','')} {job.get('category','')} {job.get('description','')}".lower()
    out = set()
    for tname, t in tracks().items():
        kws = (t.get("search_keywords") or []) + (t.get("include_keywords") or [])
        if any(matcher.kw_in_text(k, text) for k in kws):
            out.add(tname)
    return out


def keep(job, track_names):
    """过滤: 标题排除词/城市全局生效; 赛道有 include_keywords 时
    岗位须至少命中一个所属赛道的 include (空 include = 全收)。"""
    title_cat = f"{job['title']} {job['category']}".lower()
    desc = (job["description"] or "").lower()
    exc = CFG.get("exclude_title_keywords", [])
    cities = CFG.get("cities", [])
    if any(matcher.kw_in_text(k, job["title"]) for k in exc):
        return False
    if cities and job["location"] and not any(matcher.kw_in_text(c, job["location"]) for c in cities):
        return False
    tr = tracks()
    for tname in track_names:
        t = tr.get(tname) or {}
        inc = t.get("include_keywords") or []
        inc_desc = t.get("include_desc_keywords") or CFG.get("include_desc_keywords", [])
        if not inc and not inc_desc:
            return True
        if any(matcher.kw_in_text(k, title_cat) for k in inc) or any(matcher.kw_in_text(k, desc) for k in inc_desc):
            return True
    return not tr  # 无赛道配置时全收


# ---------------- 存储 ----------------


def merge_track(old, new):
    parts = {p for p in (old or "").split(",") if p} | set(new)
    return ",".join(sorted(parts))


def digest_text(new_jobs):
    lines = []
    for j in new_jobs:
        loc = f"📍{j['location']}" if j["location"] else ""
        sal = f"💰{j['salary']}" if j["salary"] else ""
        pub = f"🗓{j['publish_time']}" if j["publish_time"] else ""
        meta = "  ".join(x for x in (loc, sal, pub) if x)
        lines.append(f"[{j['source']}]{j['title']} - {j['company']}\n{meta}\n{j['url']}")
    return lines


def send_telegram(text):
    tg = CFG.get("telegram", {})
    if not tg.get("enabled"):
        return
    token = tg.get("bot_token") or ""
    chat_id = tg.get("chat_id") or ""
    if not token or not chat_id:
        print("  [telegram] 未配置 bot_token/chat_id, 跳过推送", file=sys.stderr)
        return
    proxies = {"https": CFG["proxy"], "http": CFG["proxy"]} if CFG.get("proxy") else None
    # 单条 ≤4000 字符, HTML 转义
    chunk, sent = [], 0
    for line in text.split("\n\n"):
        if sum(len(x) + 2 for x in chunk) + len(line) > 3800:
            _tg_post(token, chat_id, "\n\n".join(chunk), proxies); sent += 1; chunk = []
        chunk.append(line)
    if chunk:
        _tg_post(token, chat_id, "\n\n".join(chunk), proxies); sent += 1
    print(f"  [telegram] 已推送 {sent} 条")


def _tg_post(token, chat_id, text, proxies):
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
                      timeout=30, proxies=proxies)
    if r.status_code != 200:
        print(f"  [telegram] 推送失败 {r.status_code}: {r.text[:200]}", file=sys.stderr)


# ---------------- 主流程 ----------------

def prelogin_browser(sources, *, keep_session=False):
    """按 browser_prelogin_mode 决定采集前登录策略:
    - 'always'(默认): 弹/接管窗口, 仅打开本次待采站点, 全部确认登录后放行且复用同一浏览器;
    - 'auto' / 'never': 跳过前置弹窗 (auto 在抓取遇门禁时由 wait_gate 处理)。
    失败不中止: 登录态若仍有效, 后续 fetch 照常跑。"""
    mode = str(CFG.get("browser_prelogin_mode", "always") or "always").strip().lower()
    if mode != "always":
        return
    need = set(sources) & BROWSER_SOURCES
    if not need:
        return
    try:
        from . import browser_fetch
        browser_fetch.login_mode(
            domestic=bool(need & {"boss", "liepin"}),
            intl="linkedin" in need,
            targets=need,
            keep_session=keep_session,
        )
    except Exception as e:
        print(f"  登录前置失败 ({e}); 继续采集, 若登录态仍有效不受影响", file=sys.stderr)


def _calls_for(name, tr, bulk_kws):
    """官方接口按赛道分别查; 浏览器/DB/bulk 源合并关键词一次查完。"""
    if name in BULK_SOURCES:
        return [(None, bulk_kws)]
    return [(tname, t.get("search_keywords") or []) for tname, t in tr.items()]


def _fetch_source(name, calls):
    """跑一个源的全部 calls, 返回 (batches, failed, 耗时秒)。仅供线程池/主线程复用。"""
    fn = SOURCES[name]
    batches, failed = [], []
    t0 = time.time()
    for tname, kws in calls:
        try:
            batches.append((tname, fn(kws)))
        except Exception as e:
            print(f"  [{name}{':' + tname if tname else ''}] 抓取失败: {e}", file=sys.stderr)
            failed.append(f"{tname}({e})" if tname else str(e))
    return batches, failed, time.time() - t0


def _ingest(con, batches):
    """入库: 打赛道标签 → 过滤 → 去重 (已见岗位合并赛道标签)。返回 (raw, kept, new_jobs)。"""
    n_raw = n_kept = 0
    new_jobs = []
    for tname, raw in batches:
        n_raw += len(raw)
        for j in raw:
            j = normalize_job(j)
            jtracks = classify_tracks(j)
            if tname:
                jtracks.add(tname)
            if not jtracks:
                continue
            if not keep(j, jtracks):
                continue
            n_kept += 1
            k = f"{j['source']}::{j['job_id']}"
            if con.execute("SELECT 1 FROM seen WHERE k=?", (k,)).fetchone():
                row = con.execute("SELECT track FROM jobs WHERE k=?", (k,)).fetchone()
                old = row[0] if row else ""
                merged = merge_track(old, jtracks)
                if merged != old:
                    con.execute("UPDATE jobs SET track=? WHERE k=?", (merged, k))
                continue
            j["track"] = ",".join(sorted(jtracks))
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            con.execute("INSERT OR IGNORE INTO seen VALUES(?,?)", (k, now))
            con.execute("""INSERT OR REPLACE INTO jobs
                        (k,source,company,title,url,location,salary,publish_time,
                         description,track,first_seen)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (k, j["source"], j["company"], j["title"], j["url"], j["location"],
                         j["salary"], j["publish_time"], j["description"], j["track"], now))
            new_jobs.append(j)
    return n_raw, n_kept, new_jobs


def _browser_scope(sources, *, skip_seen=None):
    """仅当本轮包含浏览器源时懒加载 browser_fetch 并开启单轮复用作用域。"""
    if not (set(sources) & BROWSER_SOURCES):
        return nullcontext()
    from . import browser_fetch
    return browser_fetch.browser_session_scope(skip_seen=skip_seen)


def run_once(sources):
    """非浏览器源线程池并行抓取 (HTTP 都是 IO 等待, 全源墙钟≈最慢单源);
    浏览器源共享登录态/浏览器实例, 在主线程串行。入库统一在抓取结束后按配置顺序进行。"""
    tr = tracks()
    bulk_kws = sorted(CFG.get("browser_keywords") or
                      {k for t in tr.values()
                       for k in (t.get("browser_keywords") or t.get("search_keywords") or [])})
    all_new, stats = [], []
    con = jobdb.con()
    valid = []
    for name in sources:
        if name in SOURCES:
            valid.append(name)
        else:
            print(f"  未知数据源 {name}", file=sys.stderr)
    browser = [n for n in valid if n in BROWSER_SOURCES]
    httpish = [n for n in valid if n not in BROWSER_SOURCES]

    results = {}  # name -> (batches, failed, elapsed)
    workers = int(CFG.get("parallel_sources", 6))
    with _browser_scope(valid):
        prelogin_browser(valid, keep_session=True)
        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            futs = {n: ex.submit(_fetch_source, n, _calls_for(n, tr, bulk_kws)) for n in httpish}
            # 池子跑 HTTP 源的同时, 主线程串行跑浏览器源 (登录态/浏览器实例共享复用)
            for n in browser:
                results[n] = _fetch_source(n, _calls_for(n, tr, bulk_kws))
            for n, fut in futs.items():
                try:
                    results[n] = fut.result()
                except Exception as e:  # _fetch_source 已逐 call 隔离, 这里是兜底
                    print(f"  [{n}] 抓取失败: {e}", file=sys.stderr)
                    results[n] = ([], [str(e)], 0.0)

    try:
        for name in valid:  # 按配置顺序入库, 日志可复现
            batches, failed, elapsed = results.get(name, ([], [], 0.0))
            n_raw, n_kept, new_jobs = _ingest(con, batches)
            all_new.extend(new_jobs)
            con.commit()
            con.execute("INSERT INTO source_runs(ts,source,fetched,matched,new,errors) VALUES(?,?,?,?,?,?)",
                        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), name, n_raw, n_kept, len(new_jobs),
                         "; ".join(failed)[:500]))
            con.commit()
            msg = f"{name}: 抓{n_raw} 匹配{n_kept} 新{len(new_jobs)} ({elapsed:.0f}s)"
            if failed:
                msg += f" 失败{len(failed)}赛道"
            stats.append(msg)
    finally:
        con.close()
    return all_new, stats


def audit(sources):
    """排除词/分类审计: 各源抓到的岗位里, 被排除词杀掉哪些、多少岗零赛道 (不入库)。
    wenke 教训: 排除词会静默删数据, 加词前先量化。"""
    tr = tracks()
    bulk_kws = sorted(CFG.get("browser_keywords") or
                      {k for t in tr.values()
                       for k in (t.get("browser_keywords") or t.get("search_keywords") or [])})
    exc = [k.lower() for k in CFG.get("exclude_title_keywords", [])]
    with _browser_scope(sources, skip_seen=False):
        prelogin_browser(sources, keep_session=True)
        for name in sources:
            fn = SOURCES.get(name)
            if not fn:
                print(f"  未知数据源 {name}", file=sys.stderr); continue
            calls = _calls_for(name, tr, bulk_kws)
            kills, zero_track, n_raw, n_kept, errs = {}, 0, 0, 0, []
            for tname, kws in calls:
                try:
                    raw = fn(kws)
                except Exception as e:
                    errs.append(str(e)); continue
                n_raw += len(raw)
                for j in raw:
                    j = normalize_job(j)
                    hit = next((k for k in exc if matcher.kw_in_text(k, j["title"])), None)
                    jtracks = classify_tracks(j)
                    if tname:
                        jtracks.add(tname)
                    if hit:
                        kills.setdefault(hit, []).append((j.get("title") or "")[:50])
                    elif not jtracks:
                        zero_track += 1
                    elif keep(j, jtracks):
                        n_kept += 1
            print(f"\n== {name}: 抓{n_raw} 排除杀{sum(len(v) for v in kills.values())} "
                  f"零赛道{zero_track} 可入库{n_kept} ==")
            for kw, titles in sorted(kills.items(), key=lambda x: -len(x[1])):
                print(f"  [{kw}] x{len(titles)}  例: {'; '.join(titles[:4])}")
            for e in errs:
                print(f"  失败: {e}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=float, default=0, help="常驻循环, 每 N 小时一轮")
    ap.add_argument("--dry", action="store_true", help="不发 Telegram")
    ap.add_argument("--audit", action="store_true", help="审计模式: 看排除词杀了什么, 不入库")
    ap.add_argument("--sources", default=",".join(CFG.get("sources", [])))
    args = ap.parse_args()
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]

    if args.audit:
        audit(sources)
        return

    def one_round():
        print(f"\n=== {datetime.now():%Y-%m-%d %H:%M} 抓取 {len(sources)} 源 ===")
        new, stats = run_once(sources)
        for s in stats:
            print(" ", s)
        lines = digest_text(new)
        md = DATA / f"digest-{datetime.now():%Y%m%d-%H%M}.md"
        md.write_text(f"# 新岗位 {len(new)} ({datetime.now():%Y-%m-%d %H:%M})\n\n"
                      + "\n\n".join(lines) + "\n", encoding="utf-8")
        print(f"  新岗位 {len(new)}, 摘要已写 {md.name}")
        if new and not args.dry:
            head = f"📋 <b>新岗位 {len(new)}</b> ({datetime.now():%m-%d %H:%M})"
            send_telegram(head + "\n\n" + "\n\n".join(
                html.escape(x) for x in lines))
        elif new:
            print("\n".join(lines[:20]))

    one_round()
    while args.loop > 0:
        time.sleep(args.loop * 3600)
        one_round()


if __name__ == "__main__":
    main()