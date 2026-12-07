#!/usr/bin/env python3
"""入口 shim: python watch.py ≡ python -m app.jobs.collector (参数不变)。"""
from app.jobs.collector import main

if __name__ == "__main__":
    main()
