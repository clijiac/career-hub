// JS/TS 判题：按题目 cases.json 驱动（与 algo_runner.py 同契约）。
// 用法: node algo_runner.mjs <problem_dir> <user_code.mjs|.ts> [--out result.json]
// Node >=22.18 原生支持 .ts 类型擦除。
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const argv = process.argv.slice(2);
const positional = [];
let outPath = null;
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === '--out') outPath = argv[++i] || null;
  else positional.push(argv[i]);
}
const [pdirArg, codeArg] = positional;
const pdir = path.resolve(pdirArg);
const out = o => {
  const s = JSON.stringify(o);
  if (outPath) writeFileSync(outPath, s, 'utf8');
  else console.log(s);
};

try {
  const LC = await import(pathToFileURL(path.join(pdir, '..', 'lc_common.mjs')));
  const cases = JSON.parse(readFileSync(path.join(pdir, 'cases.json'), 'utf8'));

  let user;
  try {
    user = await import(pathToFileURL(path.resolve(codeArg)));
  } catch (e) {
    out({ ok: false, stage: 'syntax', error: `${e.constructor.name}: ${e.message}` });
    process.exit(0);
  }

  const buildArg = a => {
    if (a && typeof a === 'object' && !Array.isArray(a)) {
      if ('$list' in a) return LC.l2n(a.$list, a.$pos ?? -1);
      if ('$tree' in a) return LC.t2n(a.$tree);
    }
    return a;
  };
  const unmark = (e, ret) => {
    if (e && typeof e === 'object' && !Array.isArray(e)) {
      if ('$list_out' in e) return [LC.n2l(ret), e.$list_out];
      if ('$tree_out' in e) return [LC.n2t(ret), e.$tree_out];
    }
    return [ret, e];
  };
  const cmp = (a, b) => {
    if (typeof a === 'number' && typeof b === 'number') return a - b;
    if (typeof a === 'string' && typeof b === 'string') return a.localeCompare(b);
    return String(a).localeCompare(String(b));
  };
  const canon = v => v.map(x => JSON.stringify([...x].sort(cmp))).sort((a, b) => a.localeCompare(b));
  const sortSet = v => [...new Set(v)].sort(cmp);
  const show = (v, n = 140) => {
    const s = JSON.stringify(v);
    return s && s.length <= n ? s : (s || String(v)).slice(0, n) + '…';
  };
  const isObj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
  const deepEq = (a, b) => {
    if (typeof a === 'boolean' && typeof b === 'number') return deepEq(a ? 1 : 0, b);
    if (typeof a === 'number' && typeof b === 'boolean') return deepEq(a, b ? 1 : 0);
    if (a === b) return true;
    if (Array.isArray(a) || Array.isArray(b)) {
      return Array.isArray(a) && Array.isArray(b) && a.length === b.length
        && a.every((x, i) => deepEq(x, b[i]));
    }
    if (isObj(a) && isObj(b)) {
      const ka = Object.keys(a), kb = Object.keys(b);
      return ka.length === kb.length
        && ka.every(k => Object.prototype.hasOwnProperty.call(b, k) && deepEq(a[k], b[k]));
    }
    return false;
  };

  const results = [];
  for (const tc of cases.tests) {
    const { name, fn: fnName } = tc;
    const mode = tc.mode || 'eq';
    const f = user[fnName];
    if (typeof f !== 'function') {
      results.push({ name, ok: false, hint: `缺少导出函数 ${fnName}` });
      continue;
    }
    const args = tc.args.map(buildArg);
    let ret;
    try { ret = await f(...args); }
    catch (e) {
      results.push({ name, ok: false, hint: `${e.constructor.name}: ${e.message}` });
      continue;
    }
    const exp = tc.expect;
    let ok = true, hint = '';
    try {
      if (mode === 'twosum') {
        const [nums, target] = [tc.args[0], tc.args[1]];
        ok = Array.isArray(ret) && ret.length === 2 && ret[0] !== ret[1]
          && nums[ret[0]] + nums[ret[1]] === target;
        if (!ok) hint = `返回 ${show(ret)}，需要两个不同下标且和=${target}`;
      } else if (mode === 'inplace') {
        if ('ret' in exp && ret !== exp.ret) { ok = false; hint = `返回 ${show(ret)} 期望 ${show(exp.ret)}`; }
        if (ok && 'arg0' in exp && !deepEq(args[0], exp.arg0)) { ok = false; hint = `数组变为 ${show(args[0])}`; }
        if (ok && 'arg0_sorted' in exp && !deepEq([...args[0]].slice(0, ret).sort(cmp), exp.arg0_sorted)) {
          ok = false; hint = `前${ret}项 ${show([...args[0]].slice(0, ret))}`;
        }
      } else if (mode === 'unordered') {
        const [got, want] = unmark(exp, ret);
        ok = got != null && deepEq(canon(got), canon(want));
        if (!ok) hint = `得到 ${show(got)}`;
      } else if (mode === 'set') {
        const [got, want] = unmark(exp, ret);
        ok = got != null && deepEq(sortSet(got), sortSet(want));
        if (!ok) hint = `得到 ${show(got)}`;
      } else {
        const [got, want] = unmark(exp, ret);
        ok = deepEq(got, want);
        if (!ok) hint = `得到 ${show(got)} 期望 ${show(want)}`;
      }
    } catch (e) {
      ok = false; hint = `判题内部错误: ${e.message}`;
    }
    results.push({ name, ok, hint });
  }
  out({ ok: results.every(r => r.ok), results });
} catch (e) {
  out({ ok: false, stage: 'harness', error: `${e.stack || e}` });
}
