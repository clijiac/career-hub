# -*- coding: utf-8 -*-
"""存量数据一次性修复 (2026-11-26 爬取优化后):
- hn_hiring: 重新抓 Algolia 评论, 用新解析器回填 company/title/location/salary
- wwr: 从已存 description 提薪资; publish_time 旧值是 RFC822 截断串, 手工 strptime 纠正
幂等: 可重复跑, 只 UPDATE 不动 seen。"""
import io, re, sqlite3, sys
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, '.')
from app.jobs.sources import fetch_hn_hiring, _wwr_salary

con = sqlite3.connect('data/watch.db')

# --- hn_hiring ---
fresh = fetch_hn_hiring([])
by_id = {j['job_id']: j for j in fresh}
rows = [(k, k.split("::", 1)[1]) for (k,) in
        con.execute("SELECT k FROM jobs WHERE source='hn_hiring'").fetchall()]
n = 0
for k, jid in rows:
    j = by_id.get(str(jid))
    if not j:
        continue
    con.execute("UPDATE jobs SET company=?, title=?, location=?, salary=? WHERE k=?",
                (j['company'], j['title'], j['location'], j['salary'], k))
    n += 1
print(f"hn_hiring: 更新 {n}/{len(rows)} 行 (本月帖 {len(fresh)} 评论)")

# --- wwr ---
rows = con.execute("SELECT k, publish_time, salary, description FROM jobs WHERE source='weworkremotely'").fetchall()
n_sal = n_date = 0
for k, pub, sal, desc in rows:
    new_sal, new_pub = sal, pub
    if not sal and desc:
        s = _wwr_salary(desc)
        if s:
            new_sal = s
            n_sal += 1
    m = re.match(r"^[A-Z][a-z]{2}, (\d{2}) ([A-Z][a-z]{2}) (\d{4})", pub or "")
    if m:
        try:
            new_pub = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").strftime("%Y-%m-%d")
            if new_pub != pub:
                n_date += 1
        except ValueError:
            pass
    if new_sal != sal or new_pub != pub:
        con.execute("UPDATE jobs SET salary=?, publish_time=? WHERE k=?", (new_sal, new_pub, k))
print(f"wwr: 回填薪资 {n_sal} 行, 纠正日期 {n_date} 行 (共 {len(rows)})")

con.commit()
con.close()
