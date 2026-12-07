# 04 · 字符串

> 随想录第 4 章。字符串题本质是**双指针的变装**——Python 里字符串不可变，几乎所有「原地」操作都要先 `list(s)` 转成字符数组再操作，最后 `''.join` 回去。
> 记住这一点，字符串题就退化成数组题：反转 = 对撞双指针、最长子串 = 滑窗、匹配 = 指针/KMP。

## Python 不可变字符串的第一课

```python
s = "abc"
s[0] = 'x'          # ✗ TypeError——字符串不可变

t = list(s)         # ['a','b','c'] 转成列表随便改
t[0] = 'x'
s = ''.join(t)      # 'xbc' 拼回去
```

所以"原地修改字符串"在 Python 里是伪命题——要么题目直接给 `List[str]`，要么自己先转。

## 三个高频模式

### 反转（对撞双指针）

最基础的双指针：两端各一个指针，交换后同时向中间走。

```python
def reverseString(s):            # s: List[str] 原地修改
    l, r = 0, len(s) - 1
    while l < r:
        s[l], s[r] = s[r], s[l]
        l += 1; r -= 1
```

**为什么循环条件是 `l < r` 而不是 `<=`**：`l == r` 是中间元素，自己跟自己交换无意义（也不会错，但多一次无谓操作）；写成 `<=` 不会错但面试会被挑。

#### 反转单词顺序（LC 151）的两种做法

```python
# 做法一：Python 内置三行（面试先给这个，省时间）
def reverseWords(s):
    return ' '.join(s.split()[::-1])   # split 自动吃掉首尾空格和多空格

# 做法二：两次反转（展示算法思想）
# "the sky is blue" → 整体反转 "eulb si yks eht" → 逐词反转 "blue is sky the"
def reverseWords_manual(s):
    chars = list(s)
    reverse(chars, 0, len(chars)-1)
    # 然后扫出每个单词的 [l, r) 区间，各自 reverse
```

整体反转 + 逐词反转 = 把"词序颠倒"转成"字符序颠倒"——**这是反转类题的标准分解思路**。

### 滑动窗口（最长无重复子串，LC 3）

和 01 章滑窗同框架，但"收缩条件"换成了**字符重复**：

```python
def lengthOfLongestSubstring(s):
    last, l, best = {}, -1, 0      # last[c] = 字符 c 上次出现的下标；l = 窗口左外一格
    for r, c in enumerate(s):
        if c in last and last[c] > l:   # 重复字符在窗口内 → 左边界直接跳过它
            l = last[c]                 #   （跳到上次出现位置之后，不是 l+1）
        last[c] = r                     # 更新 c 的最新位置
        best = max(best, r - l)         # 窗口 (l, r] 长度 = r - l
    return best
```

**和普通滑窗的差别**：普通滑窗 `l += 1` 逐个吐字符，这里用 `last` 哈希直接跳到重复位之后——**左边界"跳"而不是"爬"**，同一个 O(n) 但常数更小。

推演 `s = "abcabcbb"`：

| r | c | last[c]>l? | l | 窗口 | best |
|---|---|-----------|---|------|------|
| 0 | a | — | -1 | a | 1 |
| 1 | b | — | -1 | ab | 2 |
| 2 | c | — | -1 | abc | 3 |
| 3 | a | 是(0) | 0 | bca | 3 |
| 4 | b | 是(1) | 1 | cab | 3 |
| 5 | c | 是(2) | 2 | abc | 3 |
| 6 | b | 是(4) | 4 | cb | 3 |
| 7 | b | 是(6) | 6 | b | 3 |

### 回文判定

```python
def isPalindrome(s):
    t = [c.lower() for c in s if c.isalnum()]   # 先过滤非字母数字并统一大小写
    return t == t[::-1]                          # 反转比较
```

#### 回文子串类（LC 5/647）：中心扩展法

思路：**回文串都有一个"中心"**——奇数长中心是单字符，偶数长中心是两字符间隙。以每个可能中心向两边扩，扩到不等为止。

```python
def countSubstrings(s):
    def expand(l, r):
        cnt = 0
        while l >= 0 and r < len(s) and s[l] == s[r]:
            cnt += 1; l -= 1; r += 1
        return cnt
    return sum(expand(i, i) + expand(i, i+1) for i in range(len(s)))
    #              奇数中心        偶数中心
```

O(n²) 但好写好对——**面试首选**。Manacher 算法能做到 O(n)，知道存在即可，考到的概率约等于中彩票。

## KMP（知道思路，模板备查）

「在 haystack 里找 needle」：

- 暴力双循环 O(nm)：haystack 每个起点都从头比对 needle
- KMP O(n+m)：匹配失败时**利用已匹配过的信息**，needle 指针回退到 `next[j-1]` 而不是归零，haystack 指针永不回头

`next[i]` 的含义：needle 前 i 个字符中，**最长的"真前缀 = 真后缀"长度**——它告诉你"失配时 needle 已经匹配好的前缀有多少可以直接复用"。

```python
def strStr(haystack, needle):
    m = len(needle)
    nxt = [0] * m
    j = 0
    for i in range(1, m):               # 建 next 表（needle 自己匹配自己）
        while j and needle[i] != needle[j]: j = nxt[j-1]
        j += needle[i] == needle[j]
        nxt[i] = j
    j = 0
    for i, c in enumerate(haystack):    # 主匹配
        while j and c != needle[j]: j = nxt[j-1]   # 失配回退（不回头扫 haystack）
        j += c == needle[j]
        if j == m: return i - m + 1     # needle 走完 → 起点下标
    return -1
```

**面试策略**：先写 `haystack.find(needle)` 或双循环 O(nm)，被追问复杂度再讲 KMP 思想（"复用已匹配前缀信息，needle 的 j 指针回退而非 haystack 的 i 指针回退"）。能手推 `next` 数组就够用，代码背不下来不丢人。

## Python 特有提醒

- `s[i:j]` 切片是 **O(k) 拷贝**——循环里大量切片会把复杂度抬上去，能用下标别切片
- `' '.join(list)` 拼字符串 O(n)；循环里 `s += c` 每次也 O(len(s)) 拷贝，**大量拼接用 list 收集最后 join**
- `isalnum()`、`isdigit()`、`isalpha()`、`lower()`/`upper()` 判定字符类题够用
- `s[::-1]` 是反转最简写法；`reversed(s)` 返回迭代器要 `''.join` 或 `list()` 包

## 对应题单

[字符串节全部题目 → README](README.md) （做：344、541、151、28）

## 在线练习

本章 4 题可在站内提交运行（Python / JavaScript / TypeScript）：

- [▶ 28. 找出字符串中第一个匹配项的下标](/algo/?p=028-strstr)
- [▶ 151. 反转字符串中的单词](/algo/?p=151-reverse-words)
- [▶ 344. 反转字符串](/algo/?p=344-reverse-string)
- [▶ 541. 反转字符串 II](/algo/?p=541-reverse-str-ii)
