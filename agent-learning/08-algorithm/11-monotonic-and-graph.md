# 11 · 单调栈进阶与图论入门

> 收尾章：单调栈的进阶应用（接雨水/柱状图在 [06 章](06-stack-queue.md)已给模板），加上面试够用的图论三板斧——**BFS 最短路、DFS 连通性、拓扑排序**。
> 图论不追求深：会建图、会遍历、会判环/排序，面试就够用。

## 单调栈进阶

除「下一个更大元素」外，记两个变种（基础模板和方向判断见 06 章）：

### 柱状图最大矩形（LC 84）：递增栈 + 哨兵清仓

```python
def largestRectangleArea(h):
    st, ans, h = [-1], 0, h + [0]        # 末尾哨兵 0 强制清仓；st 存下标
    for i, x in enumerate(h):
        while h[st[-1]] > x:             # 矮柱出现 → 结算比它高的
            hh = h[st.pop()]
            ans = max(ans, hh * (i - st[-1] - 1))   # 宽 = 两侧矮柱间距
        st.append(i)
    return ans
```

**宽度怎么算**：栈顶高度 `hh` 的左右边界分别是"两侧第一个更矮的位置"。弹出栈顶后，`st[-1]`（新栈顶）就是左边界，`i` 就是右边界——所以宽 = `i - st[-1] - 1`（两端都不含）。单调栈一次遍历同时拿到左右两个"第一个更矮"，O(n)。

**为什么加哨兵**：末尾的 `0` 比所有柱子矮，强制把栈里剩的全部弹出结算；开头的 `-1` 让 `st[-1]` 永远有值，省掉栈空判断。没它们最后几段矩形结算不到。

### 接雨水（栈做法，对撞版见 05 章）

递减栈存下标，高柱出现 → 结算凹槽：`水 = (min(左高,右高) - 凹槽高) × 宽`。和对撞版同一个公式，只是实现工具不同。

## BFS 最短路（无权图）

### 直觉

BFS 按层扩展——第 k 层 = 距起点 k 步的所有节点。**第一次到达即最短**（这是 BFS 和 DFS 的本质差别：DFS 先钻到底，到达路径未必最短）。

```python
from collections import deque
def bfs(start, target, neighbors):
    q, seen, step = deque([start]), {start}, 0
    while q:
        for _ in range(len(q)):          # ★ 层序锁长度——这层的都是 step 步
            cur = q.popleft()
            if cur == target: return step
            for nb in neighbors(cur):
                if nb not in seen:
                    seen.add(nb); q.append(nb)   # 入队即标记
        step += 1
    return -1
```

### 两个不变式

1. **`seen` 入队时加，不是出队时加**——否则同一节点会被多个父节点各塞一次，队列爆炸。
2. **`for _ in range(len(q))` 锁层长**——`step` 才有意义（这层全是 step 步到达的）。

### 适用场景

| 题 | 图是什么 | 起点 |
|---|---|---|
| 单词接龙 | 词与"差一个字母"的词连边 | 单词 |
| 打开转盘锁 | 4 位数字串，转一格连边 | "0000" |
| 腐烂的橘子 | 网格相邻传染 | **所有烂橘子一起入队（多源 BFS）** |
| 矩阵 01 距离 | 每个格子到最近 0 的距离 | 所有 0 一起入队（反向想：0 扩散到 1） |

**多源 BFS** 是常见变形：把所有起点同时入队，等价于加一个"超级源点"连所有起点。

## DFS 连通性（flood fill）

### 直觉

"数连通块个数 / 改连通块颜色"——DFS/BFS 把一块淹掉，看能淹几个块。

```python
def numIslands(grid):
    def dfs(i, j):
        # 越界 或 不是陆地 → 停
        if i<0 or j<0 or i>=len(grid) or j>=len(grid[0]) or grid[i][j]!='1':
            return
        grid[i][j] = '0'                  # 原地标记沉水——省 seen 集
        for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
            dfs(i+di, j+dj)               # 四方向淹
    return sum(dfs(i,j) or 1              # 淹完这个岛，计数 +1
               for i in range(len(grid)) for j in range(len(grid[0]))
               if grid[i][j]=='1')
```

`grid[i][j] = '0'` 原地标记是关键技巧——**用"改成水"代替 seen 集合**，省内存且 O(1) 判访问。

### 同类题

| 题 | 改动 |
|---|---|
| 岛屿最大面积 | `dfs` 返回计数而非 None |
| 被围绕的区域 | 先 DFS 四边界的 'O' 标记保护，再翻剩下的 |
| 省份数量 | 邻接矩阵版本 flood fill |

**改不改回标记**：岛屿类"淹掉"不用恢复（本来就要消除）；单词搜索类"走过的路要恢复"（`grid[i][j] = 原值` 在 dfs 返回前恢复现场）——**区分"消除"和"借用"两种语义**。

## 拓扑排序（有向无环图的顺序）

### 直觉

「课程依赖」问题：课 a 要先修课 b → 边 `b → a`（先修指向后继）。问能否排完 = 问**有没有环**。

Kahn 算法（BFS 删入度）：**入度 0 的课随时可修**——把它们全部入队，逐个弹出并让后继入度 -1，入度归零就入队。最后统计弹出的总数：

```python
from collections import deque
def canFinish(n, prereqs):
    g, ind = [[] for _ in range(n)], [0]*n
    for a, b in prereqs:
        g[b].append(a); ind[a] += 1        # b → a：a 入度 +1
    q = deque(i for i, d in enumerate(ind) if d == 0)
    done = 0
    while q:
        c = q.popleft(); done += 1
        for nb in g[c]:
            ind[nb] -= 1
            if ind[nb] == 0: q.append(nb)
    return done == n                        # 能排完 ⇔ 无环
```

**有环 ⇒ `done < n`**：环上节点入度永远 ≥1，进不了队。

课程表 II（要修课顺序）：在弹出时把节点按顺序收集，就是拓扑序。

**建图方向**：`b → a` 表示"修 b 才能修 a"。写反了（`a → b`）就变成"修 a 解锁 b"——语义反了整个答案反。**写之前把边的含义说出口**："`b → a`：b 是 a 的前置"。

## 并查集（备查）

「动态连通分组」——省份数量、冗余连接、等式可行性：

```python
def find(p, x):
    while p[x] != x: p[x] = p[p[x]]; x = p[x]   # 路径压缩：顺路全挂到根
    return x

def union(p, x, y):
    p[find(p, x)] = find(p, y)
```

`find` 返回元素所在组的根；`union` 把两组的根互挂合并。路径压缩让均摊复杂度近 O(1)。

**和 DFS 的差别**：DFS 是一次性数连通块；并查集支持**边加边查**（动态加边、随时问"x 和 y 连通吗"）。

## 常见坑

| 坑 | 后果 | 正确做法 |
|---|---|---|
| BFS 出队才标 `seen` | 同节点重复入队，爆炸 | **入队即标记** |
| BFS 忘了锁层长 | step 不准 | `for _ in range(len(q))` |
| DFS 网格不恢复现场 | 单词搜索类漏解 | 区分"消除"（不恢复）vs"借用"（恢复） |
| 拓扑建图方向反 | 答案语义反 | 先说边含义：`b→a` = b 是 a 的前置 |
| 柱状图没哨兵 | 末尾柱不结算 | `h + [0]` 清仓 + `st=[-1]` 保底 |
| 并查集忘路径压缩 | 退化 O(n) 查找 | `p[x] = p[p[x]]` 顺路压平 |

## 对应题单

[单调栈与图论节 → README](README.md) （做：496/503/42/84、200、695、207、210、133）

## 在线练习

本章 3 题可在站内提交运行（Python / JavaScript / TypeScript）：

- [▶ 200. 岛屿数量](/algo/?p=200-num-islands)
- [▶ 207. 课程表](/algo/?p=207-course-schedule)
- [▶ 739. 每日温度](/algo/?p=739-daily-temp)
