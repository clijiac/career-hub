"""study-hub ↔ career-ops 桥: 面板一键生成「深评指令」--一条自带 JD 全文的
prompt, 用户贴给任何 agent 会话 (deepseek-harness / 本会话 / 网页对话都行),
拿回一行「分数 - 结论」。

约定:
  - JD 同时落盘 data/evals/{safe}.md, prompt 里给路径--能读文件的 agent
    用文件, 不能读的用消息内全文, 两路都通。
  - 回读: agent 若在 career-ops 环境里可顺手往 data/agent-inbox.md 补
    `[x] ... evaluate <path> → result: ...` 行, inbox_items() 会解析回显到卡片;
    不能写文件的 agent 就直接把一行结论贴给用户的备注框。

永不自动投递/代发邮件; 这里只产出指令文本, 不拉起任何会话。
"""
import json, re
from datetime import datetime
from pathlib import Path

from ..config import CFG, ROOT, DATA

EVALS = DATA / "evals"


def co_dir():
    """career-ops 项目根。"""
    p = CFG.get("career_ops_dir")
    if p:
        return Path(p)
    return Path.home() / "Documents/deepseek-harness/default-workspace/career-ops"


def safe_name(k):
    """岗位 k 含 ::() 等 Windows 非法文件名字符 → 替换成 -。"""
    return re.sub(r'[\\/:*?"<>|()\s]+', "-", k).strip("-")


def _record_name_map(k):
    """safe 文件名 → 原始 k 的映射 (回读 inbox 结果时用)。"""
    mapf = EVALS / "_map.json"
    try:
        m = json.loads(mapf.read_text(encoding="utf-8"))
    except Exception:
        m = {}
    m[safe_name(k)] = k
    mapf.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")


def _raw_k(stem):
    try:
        return json.loads((EVALS / "_map.json").read_text(encoding="utf-8")).get(stem, stem)
    except Exception:
        return stem


def build_eval_prompt(job):
    """写 JD 文件 + 返回可直接粘贴给 agent 的深评指令。返回 (prompt, jd_path)。"""
    EVALS.mkdir(exist_ok=True)
    _record_name_map(job["k"])
    co = co_dir()
    jd = EVALS / f"{safe_name(job['k'])}.md"
    desc = job.get("description") or " (无 JD 正文, 以链接为准)"
    jd.write_text(
        f"# {job.get('title','')}\n\n"
        f"- 公司: {job.get('company','')}\n- 地点: {job.get('location','')}\n"
        f"- 薪资: {job.get('salary','')}\n- 来源: {job.get('source','')}\n"
        f"- 链接: {job.get('url','')}\n- 规则粗筛: {job.get('match','?')}/5\n\n"
        f"## JD\n\n{desc}\n",
        encoding="utf-8")

    prompt = f"""你是 career-ops 求职评估 agent。项目目录: {co}
 (若你已在该项目内可忽略路径; cv.md / config/profile.yml / modes/_profile.md 都在项目根下)

任务: 对下面的岗位做深度评估。

1. 读 cv.md、config/profile.yml、modes/_profile.md --评分以 _profile.md 的目标原型为准;
2. 按 1-5 分评估 (维度参考 modes/oferta.md: 岗位匹配 / 资历匹配 / 地点·远程 / 真实性 / 文化信号);
3. 完整评估报告写到 {co}/reports/{datetime.now():%Y-%m-%d}-<公司>-<岗位>.md;
4. 只回我一行结果, 格式: `X/5 - 一句话结论` (我贴回面板用)。
   如果你能写文件, 可在 {co}/data/agent-inbox.md 追加一行:
   `- [x] {datetime.now():%Y-%m-%d %H:%M} - evaluate {jd.as_posix()} → result: <同一行结论>`
   面板会自动回显; 不能写就只回那行文字。

岗位快照:
- 标题: {job.get('title','')}
- 公司: {job.get('company','')}
- 地点: {job.get('location','')}
- 薪资: {job.get('salary','')}
- 来源: {job.get('source','')}
- 链接: {job.get('url','')}
- 规则粗筛: {job.get('match','?')}/5 (标题命中 x2, 仅供参考)

## JD 正文
{desc}
"""
    return prompt, jd


def inbox_items():
    """解析 agent-inbox.md → {'pending': n, 'results': {k: result}}。
    agent 顺手补的 [x] → result: 行会回显到卡片上。"""
    inbox = co_dir() / "data" / "agent-inbox.md"
    out = {"pending": 0, "results": {}}
    if not inbox.exists():
        return out
    for line in inbox.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.match(r"\s*- \[ \]", line):
            out["pending"] += 1
        m = re.match(r"\s*- \[x\] .*evaluate (\S+?\.md).*→ result: (.*)$", line)
        if m:
            out["results"][_raw_k(Path(m.group(1)).stem)] = m.group(2).strip()
    return out
