import sys

from .check import check

if len(sys.argv) > 1 and sys.argv[1] == "check":
    raise SystemExit(check())
print("usage: python -m app.learn check")
