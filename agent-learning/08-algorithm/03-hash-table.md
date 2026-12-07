# 03 · 哈希表

> 随想录第 3 章。哈希表只有一句话：**「用 O(1) 查找换空间」**。
> 面试里它出现往往不是答案本身，而是把 O(n²) 降成 O(n) 的那一步——识别出"哪一层循环只是在查存在性"，把那层换成哈希表，就结束了。

## 什么时候想到哈希

| 题目信号 | 对应用法 |
|---|---|
| 「是否出现过 / 有无重复 / 找另一个数」 | `set` / `dict` 存见过的东西 |
| 需要计数（频次统计、众数） | `Counter` / `defaultdict(int)` |
| 需要「值 → 位置/下标」反查 | `dict` 存映射 |
| 两重循环找配对 | 内层循环 = 查存在性 → 换哈希砍成 O(n) |

一个粗略但好用的判定：**暴力解里有一层循环"只是为了找一个值是否存在"**，那一层几乎必然能被哈希表消掉。

## Python 三件套

```python
seen = set()                    # 只关心存在性
seen.add(x)
x in seen                       # O(1) 存在性查询

cnt = Counter(s)                # 频次统计：Counter("aab") -> {'a':2, 'b':1}
cnt['a'] += 1

idx = {}                        # 值 -> 下标 反查
idx[x] = i
```

顺手技巧：`defaultdict(int)` 比 `dict.get(k, 0)` 更适合边遍历边计数——`cnt[k] += 1` 不会因为 KeyError 炸掉，少写一层 if。

```python
from collections import defaultdict
cnt = defaultdict(int)
for x in nums:
    cnt[x] += 1                 # k 不存在时自动当 0，直接 +1
```

## 经典模式

### 两数之和（反向查找的标杆，LC 1）

暴力：外层固定 `nums[i]`，内层扫 `nums[j]` 找 `target - nums[i]`——内层这层"找存在"换哈希：

```python
def twoSum(nums, target):
    idx = {}                              # 值 -> 下标
    for i, x in enumerate(nums):
        if target - x in idx:             # 历史里有没有另一半？
            return [idx[target - x], i]
        idx[x] = i                        # 自己登记进历史
```

**"边扫边查"的两层好处**：

1. 查的是**已扫过的部分**——`idx` 里只有自己左边的元素，天然避免 `nums[i]` 配 `nums[i]` 自己（除非真有两个相同值，那也合法）。
2. 一趟循环搞定，不用先建表再查第二遍。

**顺序不能反**：先 `idx[x] = i` 再查，`x == target - x` 时会把自己当另一半。

为什么不能用"排序 + 双指针"：题目要返回**下标**——排序会打乱原始位置。如果只要值或对下标无所谓，排序+对撞指针才是更省空间的做法（见 05 章）。

### 字母异位词（频次签名，LC 242）

```python
def isAnagram(s, t):
    return Counter(s) == Counter(t)       # 频次完全相同 = 异位词
```

一行，但要说得出门道：**异位词的本质是两个串的字符频次签名相同**。`Counter` 是 O(n)；`sorted(s) == sorted(t)` 也能过但是 O(n log n)，面试要说出差别。

分组异位词（LC 49）：把签名升级成 key 分组——

```python
from collections import defaultdict
groups = defaultdict(list)
for s in strs:
    groups[tuple(sorted(s))].append(s)   # 排序后的元组当签名
# 或更优：groups[tuple(Counter 的 26 元组)]，O(n·k) 而非 O(n·k log k)
```

### 最长连续序列（O(n) 代表作，LC 128）

题目：无序数组找最长连续整数段长度，要求 O(n)。

直觉：每个数都想往两边数 → O(n²)。关键观察——**一段连续序列只需要从它的"头"数一遍**：如果 `x-1` 在集合里，x 就不是头，跳过；只有 `x-1` 不在时 x 是头，从它往右数到头为止。每段只走一遍 → 总 O(n)。

```python
def longestConsecutive(nums):
    s = set(nums); best = 0
    for x in s:
        if x - 1 not in s:              # ★ 跳过非起点——这是 O(n) 的关键
            y = x
            while y + 1 in s: y += 1    # 从起点往右数
            best = max(best, y - x + 1)
    return best
```

去掉 `if x - 1 not in s` 这行，每段会被内部每个元素各数一遍 → 退化 O(n²)。**优化的本质：识别"只有谁能当起点"，让重复劳动消失。**

### 前缀和 + 哈希

「子数组和 = K」= `pre[r] - pre[l] == K` → 扫到 r 时查"历史里有几个 `pre[r]-K`"。模板和哨兵细节见 [01 章前缀和模板](01-array-binary.md)。这类"和/积满足某关系"的题都是同一个思想：**把"找符合条件的子区间"转成"查历史上某个前缀状态出现过几次"**。

## set / dict 选型

| 需求 | 选 |
|---|---|
| 只要"在不在" | `set`（省内存、语义清楚） |
| 要带信息（下标/计数/映射） | `dict` |
| 键是不可哈希对象（列表等） | 转成 `tuple` 或字符串签名 |
| 顺序有要求（按插入序） | `dict`（Python 3.7+ 保序），`set` 不保证 |

## 常见坑

| 坑 | 后果 | 正确做法 |
|---|---|---|
| 遍历 `dict` 时增删键 | RuntimeError | 先 `list(d)` 或收集改动最后统一改 |
| 两数之和先存后查 | `x + x == target` 把自己配对 | 先查 `target - x` 再存自己 |
| 用 `sorted` 比异位词 | O(n log n) 被追问时露怯 | 主动说 Counter O(n)，sort 是备选 |
| 哈希存值不存下标 | 要下标的题返回错 | 想清楚 key/value 各该是什么 |

## 对应题单

[哈希表节全部题目 → README](README.md) （做：242、349、1、15、128、560）

## 在线练习

本章 4 题可在站内提交运行（Python / JavaScript / TypeScript）：

- [▶ 1. 两数之和](/algo/?p=001-two-sum)
- [▶ 202. 快乐数](/algo/?p=202-happy-number)
- [▶ 242. 有效的字母异位词](/algo/?p=242-valid-anagram)
- [▶ 349. 两个数组的交集](/algo/?p=349-intersection)
