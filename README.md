# career-hub

求职/学习工作台代码仓。只含代码与通用题库，不含简历内容、投递记录、学习笔记等私人数据。

## 目录

| 目录 | 说明 |
|---|---|
| `study-hub/` | 职位聚合 + 学习追踪 Web 应用：FastAPI 后端（多招聘源采集/去重/追踪/邮件解析/ICS 日程导出）+ React 前端 |
| `agent-learning/` | AI Agent 学习项目的代码部分：`04-practice` 练习代码、`08-algorithm` 算法题 starter 等 |
| `themes/` | JSON Resume 主题（jsonresume-theme-architects 中/英文版） |
| `scripts/` | 简历渲染与导出工具（PDF/EPUB/静态站点） |

## study-hub 快速上手

```bash
cd study-hub
pip install -r requirements.txt
python server.py
```

配置见 `config.json`（招聘源开关、浏览器采集端口、代理等）。前端在 `study-hub/web/`（Rsbuild + React）。

## 测试

```bash
cd study-hub
python -m unittest discover tests -v
```
