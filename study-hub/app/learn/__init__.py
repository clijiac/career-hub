"""agent-learning 学习站: md → HTML 按请求渲染 (无构建步骤)。

分层 (单向依赖):
  corpus  语料遍历/指纹缓存/URL 约定
  render  markdown-it 管线 + slugger + 单页渲染
  links   href/src 解析 + 校验上下文
  data    源 md 表格 → 结构化数据 (模块/自测/资料库)
  topics  大主题→小主题树 (tracks/topics.json/quiz 归属推断)
  chrome  骨架家具 (topbar/侧栏/TOC/面包屑/shell)
  pages   页面装配 (doc/目录索引/首页/路线/资料库/自测)
  search  搜索索引 JS
  check   链接校验 (python -m app.learn check)
"""
from .check import check
from .corpus import ROOT, dir_page_url, render_set
from .pages import (dir_index_page, doc_page, home_page, library_page,
                    quiz_index_page, quiz_page, route_page)
from .render import render_page
from .search import search_index_js

__all__ = ["ROOT", "check", "dir_index_page", "dir_page_url", "doc_page",
           "home_page", "library_page", "quiz_index_page", "quiz_page",
           "render_page", "render_set", "route_page", "search_index_js"]
