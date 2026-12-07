"""岗位源注册表 + job dict 规范化。"""
from __future__ import annotations

from collections.abc import Callable

SOURCES: dict[str, Callable] = {}
BULK_SOURCES: set[str] = set()
BROWSER_SOURCES: set[str] = set()
JOB_KEYS = ("source", "job_id", "company", "title", "url", "location",
            "salary", "publish_time", "description", "tags", "category")


def register_source_fn(name, fn, bulk=False, browser=False):
    SOURCES[name] = fn
    if bulk:
        BULK_SOURCES.add(name)
    else:
        BULK_SOURCES.discard(name)
    if browser:
        BROWSER_SOURCES.add(name)
    else:
        BROWSER_SOURCES.discard(name)
    return fn


def register_source(name, bulk=False, browser=False):
    def deco(fn):
        return register_source_fn(name, fn, bulk=bulk, browser=browser)
    return deco


def normalize_job(j):
    out = dict(j or {})
    for k in JOB_KEYS:
        v = out.get(k, "")
        if v is None:
            v = ""
        elif not isinstance(v, str):
            v = str(v)
        out[k] = v
    return out
