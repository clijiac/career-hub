#!/usr/bin/env python3
"""入口 shim: python server.py ≡ python -m app.web (保任务计划/习惯用法兼容)。"""
from app.web import main

if __name__ == "__main__":
    main()
