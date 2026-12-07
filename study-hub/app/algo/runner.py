"""Python 判题: 按题目 cases.json 驱动。

用法: python algo_runner.py <problem_dir> <user_code.py> [--out result.json]
输出: {"ok": bool, "stage": str, "results": [{name, ok, hint}], "error": str}

cases.json 契约:
  tests: [{name, fn, args, expect, mode?}]
  参数标记: {"$list":[..], "$pos":n} 链表输入; {"$tree":[..]} 树输入
  期望标记: {"$list_out":[..]} / {"$tree_out":[..]} 序列化返回值再比
  mode: eq(默认) | inplace(ret/arg0/arg0_sorted) | unordered | set | twosum
"""
import argparse
import json
import sys
import traceback
import types
from pathlib import Path


def emit_result(obj, out_path=None):
    s = json.dumps(obj)
    if out_path:
        Path(out_path).write_text(s, encoding="utf-8")
    else:
        print(s)


def cli_out_arg():
    if "--out" not in sys.argv:
        return None
    i = sys.argv.index("--out")
    return sys.argv[i + 1] if i + 1 < len(sys.argv) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("problem_dir")
    ap.add_argument("user_code")
    ap.add_argument("--out")
    args = ap.parse_args()
    pdir, code_path = Path(args.problem_dir), Path(args.user_code)
    out_path = args.out
    sys.path.insert(0, str(pdir.parent))
    import lc_common as LC

    cases = json.loads((pdir / "cases.json").read_text(encoding="utf-8"))

    user = types.ModuleType("user")
    try:
        exec(compile(code_path.read_text(encoding="utf-8"),
                     "<submission>", "exec"), user.__dict__)
    except Exception as e:
        emit_result({"ok": False, "stage": "syntax",
                     "error": f"{type(e).__name__}: {e}"}, out_path)
        return

    def build_arg(a):
        if isinstance(a, dict) and "$list" in a:
            return LC.l2n(a["$list"], a.get("$pos", -1))
        if isinstance(a, dict) and "$tree" in a:
            return LC.t2n(a["$tree"])
        return a

    def unmark_expect(e, ret):
        """返回 (可比对的 ret, 可比对的 expect)。"""
        if isinstance(e, dict):
            if "$list_out" in e:
                return LC.n2l(ret), e["$list_out"]
            if "$tree_out" in e:
                return LC.n2t(ret), e["$tree_out"]
        return ret, e

    def canon(v): # list-of-lists 多重集合规范化
        return sorted(tuple(sorted(x)) for x in v)

    def show(v, n=140):
        s = repr(v)
        return s if len(s) <= n else s[:n] + "…"

    results = []
    for tc in cases["tests"]:
        name, fn_name = tc["name"], tc["fn"]
        mode = tc.get("mode", "eq")
        f = getattr(user, fn_name, None)
        if not callable(f):
            results.append({"name": name, "ok": False,
                            "hint": f"缺少函数 {fn_name}"})
            continue
        args = [build_arg(a) for a in tc["args"]]
        try:
            ret = f(*args)
        except Exception as e:
            results.append({"name": name, "ok": False,
                            "hint": f"{type(e).__name__}: {e}"})
            continue
        exp = tc.get("expect")
        try:
            if mode == "twosum":
                nums, target = args[0], tc["args"][1]
                ok = (isinstance(ret, (list, tuple)) and len(ret) == 2
                      and ret[0] != ret[1]
                      and nums[ret[0]] + nums[ret[1]] == target)
                hint = "" if ok else f"返回 {show(ret)}, 需要两个不同下标且和={target}"
            elif mode == "inplace":
                ok = True
                hint = ""
                if "ret" in exp and ret != exp["ret"]:
                    ok, hint = False, f"返回 {show(ret)} 期望 {show(exp['ret'])}"
                if ok and "arg0" in exp and list(args[0]) != exp["arg0"]:
                    ok, hint = False, f"数组变为 {show(list(args[0]))}"
                if ok and "arg0_sorted" in exp and \
                        sorted(list(args[0])[:ret]) != exp["arg0_sorted"]:
                    ok, hint = False, f"前{ret}项 {show(sorted(list(args[0])[:ret]))}"
            elif mode == "unordered":
                got, want = unmark_expect(exp, ret)
                ok = got is not None and canon(got) == canon(want)
                hint = "" if ok else f"得到 {show(got)}"
            elif mode == "set":
                got, want = unmark_expect(exp, ret)
                ok = got is not None and sorted(set(got)) == sorted(set(want))
                hint = "" if ok else f"得到 {show(got)}"
            else:
                got, want = unmark_expect(exp, ret)
                ok = got == want
                hint = "" if ok else f"得到 {show(got)} 期望 {show(want)}"
        except Exception as e:
            ok, hint = False, f"判题内部错误: {type(e).__name__}: {e}"
        results.append({"name": name, "ok": bool(ok), "hint": hint})

    emit_result({"ok": all(r["ok"] for r in results),
                 "results": results}, out_path)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        emit_result({"ok": False, "stage": "harness",
                     "error": traceback.format_exc(limit=4)}, cli_out_arg())
