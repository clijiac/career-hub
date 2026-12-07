"""study-hub 配置: 项目根、config.json、赛道定义。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 项目根 study-hub/
AGENT_ROOT = ROOT.parent / "agent-learning"             # agent-learning 语料根
DATA = ROOT / "data"


def _deep_merge(base, override):
    """递归合并 dict; 其他类型(含 list/标量)由 override 直接覆盖。"""
    out = dict(base)
    for key, value in override.items():
        if isinstance(out.get(key), dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _load_config():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    local = ROOT / "config.local.json"
    if local.is_file():
        cfg = _deep_merge(cfg, json.loads(local.read_text(encoding="utf-8")))
    return cfg


CFG = _load_config()


def tracks():
    """赛道配置: {name: {search_keywords, include_keywords, browser_keywords}}。
    无 tracks 配置时用旧的扁平关键词退化成单赛道。"""
    t = CFG.get("tracks")
    if t:
        return t
    return {"default": {
        "search_keywords": CFG.get("search_keywords", []),
        "include_keywords": CFG.get("include_keywords", []),
        "browser_keywords": CFG.get("search_keywords", []),
    }}
