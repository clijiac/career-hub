"""pytest 共享配置：按 PRACTICE_IMPL 把每个练习的 starter/ 或 solution/ 加进 sys.path。

用法：
    pytest                                  # 测 starter（默认，学员自己的实现）
    PRACTICE_IMPL=solution pytest           # 测参考答案
    # PowerShell: $env:PRACTICE_IMPL='solution'; pytest
"""
import os
import sys
from pathlib import Path

IMPL = os.environ.get("PRACTICE_IMPL", "starter")
PRACTICE_ROOT = Path(__file__).resolve().parent

# common/ 提供离线 fake 与 LLM 工厂
sys.path.insert(0, str(PRACTICE_ROOT))

# pywin32 的 .pth 在 --target 安装下不会被执行，手动把 win32 子目录加进来
_pydeps = PRACTICE_ROOT.parent / ".pydeps"
for _sub in (_pydeps / "win32", _pydeps / "win32" / "lib"):
    if _sub.is_dir():
        sys.path.append(str(_sub))

for child in sorted(PRACTICE_ROOT.iterdir()):
    if not child.is_dir() or not child.name[:2].isdigit():
        continue
    impl_dir = child / IMPL
    # 练习 02 的 SDK 版参考实现在 solution_sdk/，始终可用
    for d in (impl_dir, child / "solution_sdk"):
        if d.is_dir():
            sys.path.insert(0, str(d))


def pytest_report_header(config):
    return f"PRACTICE_IMPL={IMPL}"
