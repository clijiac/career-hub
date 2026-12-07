# study-hub — 岗位监控 + 学习站一体服务

三部分：

1. **采集器** `watch.py`：手动/脚本抓一轮，过滤各赛道岗位，去重后写 `data/watch.db` +
   `data/digest-*.md` 摘要（可推 Telegram）。
2. **一体服务** `server.py`（Flask）：`python server.py` → <http://localhost:8788>
   - 站点分两个平级区域（侧边栏顶部 `STUDY | JOBS` 入口切换）：
     **学习区** = 学习站（`app/learn/` 包按请求渲染 `agent-learning/*.md` → HTML，无构建步骤）
     + `/algo/` 判题 + `/studio` AI 录入；**求职区** = `/jobs/` 岗位面板（看板/收藏/追踪/趋势短板/平台目录）。
   - 学习区导航两级：**大主题**（agent / algo / rn / interview 胶囊切换）→ **小主题**
     （`app/learn/topics.py` 构建的分组树：agent=阶段、algo=章节+工具、rn/interview=track+补充资料；
     `agent-learning/topics.json` 可手写声明小主题）。自测直接挂在小主题/讲义上。
   - `/03-materials/`、`/src/` 原始文件（资料库、练习目录、讲义 .md 源文件，带目录列表）
   - `/api/*` 面板 API
3. **IIS 托管** `http://study.imlocal.com/`：HttpPlatformHandler 模式（同 QAViewer）——
   IIS 拉起 `python server.py` 并注入 `HTTP_PLATFORM_PORT`，`app/web.py` 优先绑该端口，
   全部路由（学习站/面板/判题/API）都过 Python，不再是静态站。
   `deploy/iis/setup-iis.cmd` 是旧静态 vdir 版 appcmd 脚本（路径已自适应，仅归档备查；勿执行覆盖当前 HttpPlatform 站）。

## 环境

- **Python >= 3.12**；安装运行依赖：`pip install -r requirements.txt`
- 可选源按需取消 `requirements.txt` 末尾注释：Boss/猎聘浏览器采集使用 `DrissionPage>=4.1.1`（接管本机真 Chrome），LinkedIn/Indeed 用 python-jobspy。

## 算法学习与判题（/algo/）

- **讲义**：`agent-learning/08-algorithm/` 按代码随想录顺序的 11 章（核心思想 + Python 模板 + 坑 + 题单），站点里在「Algorithm」栏目下，README 保留 145 题勾选清单。
- **题库**：`08-algorithm/problems/<pid>/` = `meta.json`（题面/难度/章节/函数名）+ `cases.json`（判题用例数据）+ `starter.{py,js,ts}`（三语言骨架），公共库 `lc_common.py` / `lc_common.mjs`（链表/树构造序列化）。
- **判题契约**：`cases.json` 声明 `fn/args/expect/mode`——参数标记 `{"$list":..,"$pos":n}`/`{"$tree":..}` 由 runner 转链表/树；mode 支持 `eq`(默认)/`inplace`(原地改数组)/`unordered`(乱序比对)/`set`/`twosum`。
- **接口**：`/api/algo/problems`（题单）、`/api/algo/problem?id=`（题面+三语言骨架）、`/api/algo/run`（POST `{id, lang, code}` → 子进程跑 `app/algo/runner.py`(Python) 或 `app/algo/runner.mjs`(JS/TS，node≥22.18 原生擦 TS 类型)，10s 超时）。
- **加题**：`problems/` 下建目录写 `meta.json` + `cases.json` + 至少一个 `starter.*`，题单按 `chapter` 自动分组，`?p=<pid>` 直达。
- IIS 站下判题同样可用（请求进 Python 进程）。注意判题子进程要能找到 `python.exe`/`node.exe`——app pool 账户的 PATH 可能与你的不同，若 /algo/ 报「运行时缺失」，给 pool 换成本机账户或在 web.config `<httpPlatform>` 下加 `<environmentVariables>` 注入 PATH。

## 学习区信息架构（大主题 → 小主题 → 材料/自测）

侧栏「入口」两个平级区域：**STUDY**（学习）与 **JOBS**（求职）。学习区内：

- **大主题** = 四颗胶囊（agent/algo/rn/interview，cookie `sh_theme`）。
- **小主题** = `app/learn/topics.py` 统一构建的分组，每个小主题下混排 `doc`（讲义/材料）、
  `quiz`（自测）、`link`（工具外链）三类条目：
  - `agent`：`modules.meta.json` 阶段（P1–S）= 小主题；数字 id 自测紧跟对应模块讲义。
  - `algo`：讲义按章 + 「刷题与判题」工具组。
  - `rn` / `interview`：`11-interview/tracks.json` 每条 track = 一个小主题（docs+quizzes）；
    未被认领的 `11-interview/*.md` 自动进「补充资料」。
- **自测归属顺序**（写题不用记结构）：
  `quiz json 的 "sub"/"topic" 字段` → `tracks.json`/`topics.json` 的 quizzes 列表 →
  `quiz.note` 指向的讲义所在小主题 → 兜底「未分组自测」。
  `/quiz` 索引页与侧栏树都按此分组；文档页顶部显示「本页自测」条（note 指向该页的 quiz）。

### topics.json 手写声明（面试补充资料等）

`agent-learning/topics.json`（可选）：`{theme: [小主题]}`，在任意大主题下自建小主题、
或按已有小主题 id 追加材料（track slug 即其 id）：

```json
{
  "interview": [
    {"id": "gen-supplement", "title": "通用补充",
     "desc": "跨方向的面试补充资料",
     "docs": [{"path": "02-notes/24-interview-qa-bank.md", "badge": "题", "desc": "高频题库"}],
     "quizzes": ["some-quiz-id"],
     "links": [{"label": "外部资料", "url": "https://…"}]}
  ]
}
```

- quiz json 里加 `"sub": "<小主题id>"`（或 `"topic"`）可直接把自测写进指定小主题；
  id 不存在时会以该 id 建一个新小主题。
- `npm run check` 会校验 topics.json 的结构与引用（doc 路径、quiz id 存在性）。
- API：`/api/learn/bootstrap` 返回 `topic_tree`；`/api/learn/doc` 返回 `quizzes`/`sub_topic`；
  `/api/learn/quizzes` 返回 `groups`。

## 数据源

| 源 | 说明 | 需要 |
| --- | --- | --- |
| 字节跳动(社招) | `jobs.bytedance.com` 官方接口，服务端关键词搜索 | 无 |
| 小米(社招) | 同一套飞书 ATS | 无 |
| 腾讯(社招) | `careers.tencent.com` 官方接口 | 无 |
| 百度(社招) | `talent.baidu.com` 官方接口 | 无 |
| 美团(社招) | `zhaopin.meituan.com` 官方接口 | 无 |
| 京东(社招) | `zhaopin.jd.com` 官方接口 | 无 |
| **boss直聘** | `app/jobs/browser_fetch.py` 自采集（DrissionPage+真 Chrome 接管） | **首次 `--login` 扫码** |
| **猎聘** | 同上 | 同上 |
| getjobs_db（可选） | 读 `../refs/get_jobs/db/getjobs.db` | 若在跑 get_jobs |
| jobspy（可选） | LinkedIn / Indeed | `pip install python-jobspy` + 代理 |
| **谁在招人(github)** | 阮一峰周刊月度招聘帖（`ruanyf/weekly` issue），评论=岗位；抓当前月 + 跟随历史链接抓 `github_hiring_months` 个月 | 无（可配 `github_token` 提额） |
| **B站(社招)** | `jobs.bilibili.com` 公开接口（society 通道） | 无 |
| **小红书(社招)** | `job.xiaohongshu.com` 公开接口（recruitType=social） | 无 |
| **滴滴(社招)** | `talent.didiglobal.com` 自研接口，全量翻页 | 无，但 **WAF 限流敏感**，0.4s/页限速，短时间重复采集会 501 封禁，下次自动恢复 |
| **beisen（北森平台）** | `*.zhiye.com` 通用接口，按 `beisen_companies` 配的公司循环（泡泡玛特/喜茶/蒙牛/名创优品…社招） | 无 |

大厂官网接口是**公开 JSON，不登录、不限流**，主力数据源。
Boss/猎聘是 DrissionPage 真 Chrome 接管直连（不依赖 get_jobs）：登录态存
`data/dp-profile-domestic`（海外 LinkedIn 代理实例存 `data/dp-profile-intl`），Cookie 一般几天有效，失效会在采集统计里报"需要登录"。

## 本地面板（岗位/收藏/趋势）

```powershell
cd E:\WorkPath\resume\study-hub
python server.py     # 面板 → http://localhost:8788/jobs/   学习站 → http://localhost:8788/
npm run serve        # 同上；学习站 md 按请求渲染，改即生效无需 sync
```

- **采集**：手动开关——顶栏「▶ 抓取一轮」触发，旁边「来源 ▾」可勾选只采哪几个源；
  **冷却限制：`collect_cooldown_hours`（默认 2h）内只能跑一轮**，冷却中按钮置灰并显示剩余分钟
  （时间戳存 watch.db 的 meta 表，重启服务不失效；API 有 `?force=1` 应急跳过）。
  状态行悬停看最近 20 次采集记录。
- **岗位**：赛道/来源/关键词/城市/时间/状态过滤，点行展开 JD 正文，☆ 收藏，备注；
  **投递状态下拉**（未处理/已投/面试中/Offer/已拒，`jobs.status` 列）；
  同一岗位多源重复时页内合并成一张卡（`+N同源` 徽标悬停看明细）。
- **收藏**：只列已收藏岗位；数据在 `data/watch.db` 的 `fav` 表，不丢。
- **来源健康**：「来源 ▾」下拉底部列出每源最近一次采集（抓/匹配/新/错误，`source_runs` 表）。
- **CV 匹配分**：每张卡 `◆N`（1-5，悬停看命中词）——`app/jobs/matcher.py` 用 `../resume.json`
  的 skills 关键词 + 别名表做规则粗筛（标题命中 x2）。筛选用「匹配≥N」，排序切「按匹配度」；
  API：`/api/jobs?sort=match&min_match=4`。**粗筛 ≠ 评估**：几百个岗先按分排，
  真要投的交给 career-ops 深评。
- **趋势·短板**：按赛道切换统计技能词频，分「Agent/AI」和「通用研发」两组；
  每条右侧标注对应学习模块 M 编号（`agent-learning/02-notes`）或通用清单 G 编号（`09-general`）——
  **占比高而没学的就是短板**；下方还有每周新岗位趋势、赛道分布和来源分布。
- 技能词表和模块映射在 `app/jobs/skills.py`，想加词直接改。

## 双层求职流（study-hub × career-ops）

```
study-hub（供给+粗筛）                career-ops（深度评估+投递）
9源采集→去重→入库→◆N粗筛            JD×CV打1-5分→定制简历→面试prep→追踪
              └── 卡片「📋复制JD」→ 贴给 career-ops ──┘
```

- career-ops 装在 `~/Documents/deepseek-harness/default-workspace/career-ops`
  （cv.md / config/profile.yml / modes/_profile.md 已个性化）。路径可配 `career_ops_dir`。
- 工作流：面板「按匹配度」排序 → 高分卡展开 → **📋深评指令** 一键复制
  完整评估 prompt（含 JD 全文 + career-ops 路径 + 评分要求）→
  **贴给任意 agent 会话**（deepseek-harness / 本会话 / 网页对话都行）→
  拿回一行「`X/5 — 结论`」。
- JD 同时落盘 `data/evals/{k}.md`，prompt 里给了路径——能读文件的 agent
  用文件，网页对话用消息内全文，两路都通。
- 回显：agent 若能写文件，按 prompt 往 `data/agent-inbox.md` 补一行
  `[x] → result:` 结论，卡片自动显示 `.j-eval` 徽标；不能写就把一行结论
  贴到卡的备注框。完整报告在 career-ops `reports/`。
- 边界：**不自动拉起会话、永不投递/代发邮件**——这里只产出指令文本。
  study-hub 的规则分只用来排序，不代替 LLM 评估。

## 用法（采集器）

```powershell
cd E:\WorkPath\resume\study-hub
python watch.py            # 跑一轮
python watch.py --dry      # 不发推送，只打印+写摘要
python watch.py --loop 4   # 常驻进程，每 4 小时一轮
python watch.py --sources bytedance,tencent
python watch.py --audit --sources bilibili,beisen   # 审计：排除词杀了什么、多少零赛道岗
```

**`--audit` 审计模式**（wenke-radar 的教训：排除词会静默删数据，"今天怎么这么少"不会自己报错）。
不入库，只报告：每个排除词杀了多少、杀了哪些（前 4 条样例）、多少岗因零赛道被丢、最终可入库数。
改 `exclude_title_keywords` 前先跑一遍量化。

### 定时运行（推荐，不占终端）

Windows 任务计划程序，每 4 小时跑一轮：

```powershell
schtasks /create /tn "study-hub" /tr "python E:\WorkPath\resume\study-hub\watch.py" `
  /sc hourly /mo 4 /f
# 查看/删除：schtasks /query /tn study-hub ; schtasks /delete /tn study-hub /f
```

注意：开机没登录时不会跑；想更可靠就在「任务计划程序」GUI 里勾选「不管用户是否登录都要运行」。

## 配置（config.json + config.local.json）

- `config.local.json`：可选本机覆盖文件，不进 git（私人路径/Token/代理等本机差异；优先级高于 `config.json`）
- `sources`：启用哪些源（见上表 key，加 `"jobspy"` 开 LinkedIn/Indeed）
- `tracks`：**赛道**配置，目前是 `agent / backend / frontend / test / devops / data` 六个。
  每个赛道下：
  - `search_keywords`：喂给官方接口的搜索词（服务端搜索）；
  - `include_keywords`：标题/类别命中其一才保留（本地二道过滤），`[]` = 全收；
  - `browser_keywords`：Boss/猎聘/jobspy 这类浏览器/聚合源用的搜索词（合并去重后只跑一轮，词表宜小）。
  岗位入库时按赛道关键词自动打 `track` 标签（可多赛道），去重岗位会合并标签。
- `include_desc_keywords`：标题没命中、但 JD 正文含这些词也算（默认关，防噪音）
- `exclude_title_keywords`：标题含这些词直接丢（实习/外包/销售…）
- `cities`：城市过滤，`[]` = 不限
- `collect_cooldown_hours`：面板手动采集冷却（小时），默认 2h 内只能跑一轮
- `browser_headless/pages/desc_max/wait_login_sec`：Boss/猎聘浏览器抓取参数
- `getjobs_db`：get_jobs 数据库路径（可选源，当前指向 `../refs/get_jobs/db/getjobs.db`）
- `telegram.enabled/bot_token/chat_id`：推送开关
- `proxy`：Telegram/LinkedIn 需要的代理，如 `http://127.0.0.1:7890`；大厂接口不走代理
- `jobspy_*`：LinkedIn/Indeed 的站点、地区、条数、时间窗

## Telegram 推送设置（2 分钟）

1. Telegram 里找 **@BotFather** → 发 `/newbot` → 起名 → 得到 `bot_token`。
2. 给你新建的 bot 发一条消息（随便什么）。
3. 浏览器打开 `https://api.telegram.org/bot<你的token>/getUpdates`，
   找到 `"chat":{"id": 123456789` 里的数字填入 `chat_id`（群聊是负数）。
4. `telegram.enabled` 改 `true`；`api.telegram.org` 在国内要代理，填 `proxy`。
5. `python watch.py --dry` 先跑一遍确认抓取没问题，再去掉 `--dry` 开推送。

> `data/watch.db` 已经存过首轮基线，开推送后**只推新出现的岗位**，不会轰炸。

## Boss/猎聘 自采集（app/jobs/browser_fetch.py）

独立实现，不依赖 get_jobs，但**抓取逻辑参照其 worker 源码**（worker/boss、worker/liepin）：

- **Boss**：首页搜索框逐字键入关键词（拟人，降低风控）→ `/web/geek/jobs` 推荐列表
  真实滚轮加载 → 跳过 `watch.db` 已有完整 JD 的岗位，仅对新卡拟人点击并用 `tab.listen` 原生拦截 `/wapi/zpgeek/job/detail.json`，
  从 `zpData.jobInfo/brandComInfo/bossInfo` 拿 JD 全文、HR 姓名/职位/活跃时间、
  encryptId 拼详情 URL —— 零额外请求，卡片点击本身就是正常用户行为。
- **猎聘**：`tab.listen` 拦截 `searchfront4c.pc-search-job` 接口（翻页自动触发），
  直接解析 `jobCardList` JSON；JD 正文优先用 Cookie 接力的轻量 `SessionPage` 补全（失败自动回退浏览器 `tab.get`，受 `browser_desc_max` 限制）。
- DrissionPage + 独立持久化目录 `data/dp-profile-domestic`（端口 9322）/ `data/dp-profile-intl`（端口 9323）；单轮采集共享同一浏览器实例，登录失效报「需要登录」。

**一次性登录**（约 1 分钟）：

```powershell
python -m app.jobs.browser_fetch --login   # 弹浏览器：先登 Boss，回车；再登猎聘，回车
```

登录态存 `data/dp-profile-domestic/` 与 `data/dp-profile-intl/`（别删）。之后：

```powershell
python -m app.jobs.browser_fetch boss      # 自测：无头抓 Boss「Agent」关键词
python watch.py --sources boss    # 走完整采集流程
```

- 默认无头跑（`browser_headless`）；Cookie 失效/触发安全验证会在统计里报「需要登录」，重跑 `--login` 即可。
- `browser_pages`：每关键词翻页数（Boss 10条/页）；`browser_desc_max`：每轮最多补多少条 JD 正文（详情页逐个开，默认 30，设 0 只抓列表）。
- 风控实话：Boss/猎聘对自动化敏感，**低频**（2h 冷却正好是保护），遇到滑块在有头模式下人工拖一下。账号风险自担。

### 可选：读 get_jobs 库

如果 get_jobs 也在跑，`sources` 加 `"getjobs_db"` 会把它的 `boss_data`/`liepin_data` 一并读入（不冲突，按来源+岗位ID去重）。

## npm scripts（日常入口）

| 命令 | 作用 |
| --- | --- |
| `npm run css` | 只编译样式 `styles/app.css` → `site/assets/app.css`（改样式才需要） |
| `npm run check` | 链接/锚点全量校验 ≡ `python -m app.learn check` |
| `npm run serve` | 起 Flask 一体服务 ≡ `python server.py` |
| `npm run collect` | 手动采集一轮 ≡ `python watch.py` |
| `npm run login` | Boss/猎聘扫码登录 ≡ `python -m app.jobs.browser_fetch --login` |

## 文件

```
server.py / watch.py      入口 shim（→ app.web / app.jobs.collector，参数不变）
app/
  config.py               ROOT/DATA/config.json 加载 + 赛道定义 tracks()
  web.py                  装配层（~170行）：Flask app + 蓝图注册 + 学习站/源树路由 + main
  jobs/                   ★ 岗位域（采集→入库→匹配→API）
    db.py                 watch.db 读侧（con/get_meta/set_meta）
    sources.py            数据源抓取：官网接口 + boss/猎聘包装 + SOURCES 注册表
    sources_extra.py      移植自 refs/wenke-radar-ref 的社招源（B站/小红书/滴滴/北森平台）
    collector.py          采集调度：过滤→去重入库→摘要/TG + CLI(--loop/--dry/--sources)
    dp_engine.py          DrissionPage 真 Chrome 会话/拟人动作/抓包/熔断基础设施
    browser_fetch.py      Boss/猎聘/LinkedIn 浏览器自采集（DrissionPage）
    skills.py             技能词表 + 学习模块映射（趋势分析用）
    matcher.py            JD×CV 规则粗筛（resume.json skills → ◆1-5 分）
    careerops.py          career-ops 深评指令生成 + 结果回读
    api.py                /api/jobs|fav|status|sources|stats|collect|eval 蓝图 + /jobs/ 面板
  algo/                   ★ 判题域
    api.py                /api/algo/* 蓝图 + /algo/ 判题页（子进程调 runner）
    runner.py             Python 判题器（cases.json spec）
    runner.mjs            JS/TS 判题器（node≥22.18 原生擦 TS 类型）
  learn/                  ★ 学习站渲染包（md→HTML 按请求渲染，无构建；
                          corpus 语料/render 管线/links 链接/data 提取/
                          chrome 骨架/pages 装配/search 索引/check 校验/
                          topics 大主题→小主题树 + quiz 归属推断）
ui/index.html             面板前端（单文件，链 /assets/app.css）
styles/app.css            ★ 全系统唯一样式源（Tailwind v4 输入：令牌 + 组件层）
site/                     常驻资产（assets/app.css + site.js + panel.js + vendor/pele.global.js；
                          不再是生成目录）
web.config                HttpPlatformHandler 挂载（IIS → python server.py）
deploy/iis/setup-iis.cmd  旧静态 vdir 版 appcmd 脚本（归档备查；勿覆盖当前 HttpPlatform 站）
logs/                     IIS stdoutLog（httpPlatform 输出，本地忽略）
requirements.txt          Python 运行依赖（Python >= 3.12；可选源在末尾注释）
config.json               采集全部可调项（learn_base 可改学习站链接前缀，默认同源）
config.local.json         可选本机覆盖（不入库）
data/watch.db             seen(去重) + jobs(岗位+JD全文) + fav(收藏/备注) + meta(状态)
data/dp-profile-*/        Boss/猎聘/LinkedIn 登录态（DrissionPage profile，勿删勿外传）
data/digest-*.md          每轮新岗位摘要
node_modules/             tailwindcss + @tailwindcss/cli（构建用）
```

抓取逻辑参考 [wenke-radar](https://github.com/onism1767-creator/wenke-radar)（MIT），
参考实现副本在 `../wenke-radar-ref/`（它有 30+ 个公司抓取器可抄，但没做技术岗过滤）。

## 后续可加

- 更多公司抓取器（网易/快手/小红书/B站/拼多多/淘天/滴滴/米哈游——`../wenke-radar-ref/scrapers/` 里都有现成的，照抄改成关键词搜索即可）
- 把每日 digest 渲染进 `site/`（学习站已同根托管）
- 收藏岗位导出 Markdown（面试前整理成目标清单）
