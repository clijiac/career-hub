# 07 · 二叉树

> 随想录第 6 章。二叉树 = **递归的直觉训练场**。所有题归结为三句话：**确定递归函数的返回值含义 → 用左右子树的结果组合出当前答案 → 想好终止条件**。
> 写树题的正确姿势：先想清楚递归定义写在纸上，再动手。90% 写错的树题，错在"函数到底返回什么"没定义清就往下写。

## 递归三要素（每题写前先默念）

1. **函数签名 + 返回值含义**：`depth(node)` 返回"以 node 为根的树高"——定义清楚了递归才敢用；定义含糊，写出来必是错的。
2. **终止条件**：`node is None → 基准值`（深度 0、空路径 [] 等）。
3. **单层逻辑**：拿到左、右子树结果后，当前层做什么（取 max？相加？判断？）。

### 为什么"返回值含义"最重要

拿最大深度举例。两种定义方式：

```python
# 定义 A：depth(node) = 以 node 为根的树高（空树为 0）
def maxDepth(root):
    if not root: return 0                     # 空 → 0
    return max(maxDepth(root.left), maxDepth(root.right)) + 1
    # 当前层逻辑：左右取大 + 自己这层 1

# 定义 B：递归带参数，depth(node, cur) = 走到 node 时累计深度
def maxDepth_v2(root, cur=0):
    if not root: return cur                   # 空 → 已走的深度
    return max(maxDepth_v2(root.left, cur+1), maxDepth_v2(root.right, cur+1))
```

两种都对，但**混着写就死**——比如用定义 A 却忘了 `+1`，或用定义 B 却在终止条件返回 0。**写之前在注释里把定义钉死**。

## 三种遍历的统一记忆

遍历顺序 = "根节点在什么时候处理"：

| 顺序 | 访问序列 | 什么时候用它 |
|---|---|---|
| **前序（根左右）** | 根→左→右 | 复制树、序列化、路径收集（根先入手） |
| **中序（左根右）** | 左→根→右 | **BST 专属——BST 中序 = 升序**：判 BST/找第 k 小/恢复 BST 全靠它 |
| **后序（左右根）** | 左→右→根 | 要把子树信息汇总到根——深度、平衡、直径、路径和、删除节点 |

```python
# 递归版统一模板（以中序为例，把 root.val 挪位置就换序）
def inorder(root):
    return inorder(root.left) + [root.val] + inorder(root.right) if root else []

# 显式栈版（中序）：左链一路压栈到底，弹一个处理一个，然后转右子树
def inorder_iter(root):
    st, cur, out = [], root, []
    while cur or st:
        while cur: st.append(cur); cur = cur.left     # 左链压到底
        cur = st.pop()
        out.append(cur.val)                            # 弹出的就是"根"
        cur = cur.right                                # 转右
    return out
```

**面试策略**：递归版三行写完先给；被问"空间复杂度"（递归隐式栈 O(h)，h 是树高，退化成链 O(n)）再补迭代版。

## 层序遍历（BFS，deque）

```python
from collections import deque
def levelOrder(root):
    if not root: return []
    q, out = deque([root]), []
    while q:
        lv = []
        for _ in range(len(q)):          # ★ 锁死本层长度——分层的关键
            n = q.popleft()
            lv.append(n.val)
            q += filter(None, (n.left, n.right))
        out.append(lv)
    return out
```

`len(q)` 在循环前固定——层内逐个弹出的同时压入下一层，层边界不混。**忘记固定 `len(q)` 是层序最高频 bug**：写 `for n in q` 或 `while q` 会把下一层也弹进来。

变形全是它：最短深度（第一层有叶子就返）、Z 字层序（奇数层 `lv[::-1]`）、右视图（每层取最后一个）。

## BST 专用性质

BST 的递归判定**必须带上下界**，不能只比父子：

```python
def isValidBST(root, lo=float('-inf'), hi=float('inf')):
    if not root: return True
    if not (lo < root.val < hi): return False          # 当前必须在开区间 (lo, hi)
    return isValidBST(root.left, lo, root.val) and isValidBST(root.right, root.val, hi)
    #           左子树上界 = 当前值                     右子树下界 = 当前值
```

**为什么不能只比父子**：BST 要求的是"左子树**所有**节点 < 根"，不是"左孩子 < 根"。`[5,4,6,null,null,3,7]` 中 3 比父亲 6 小，但 < 祖先 5——不是 BST。

其他 BST 技巧：
- 找第 k 小：中序走 k 步（BST 中序 = 升序）
- 插入/删除：按大小递归找位置

## 高频题型对照

| 题 | 套路 | 返回值含义 |
|---|---|---|
| 最大深度/平衡树 | 后序 | 返回高度，顺便判平衡（不平衡返回 -1 剪枝） |
| 树的直径 | 后序 | 返回高度；直径 = 左高+右高，全局变量记最大 |
| 对称树 | 双指针递归 | `mirror(l, r)` = 两树是否镜像：值相等 + `mirror(l.left,r.right)` + `mirror(l.right,r.left)` |
| 路径总和 | 前序 | 带 `target - node.val` 下传，叶子处判等 |
| 最近公共祖先 LCA | 后序 | 返回值 = "子树里有没有 p 或 q"；左右都非空 → 当前就是 LCA |
| 翻转/合并树 | 前/后序 | 一行递归交换/合并子树 |

### 对称树的判定（常写错）

```python
def isMirror(l, r):
    if not l and not r: return True         # 都空 → 对称
    if not l or not r: return False         # 一空一不空 → 不对称
    return l.val == r.val and isMirror(l.left, r.right) and isMirror(l.right, r.left)
    #                            外侧对外侧                  内侧对内侧
```

记法：**外侧对外侧、内侧对内侧**。写成 `l.left vs r.left` 就是判"相等树"不是"镜像树"了。

## 常见坑

| 坑 | 后果 | 正确做法 |
|---|---|---|
| 直径和深度混在一个返回值里 | 递归返回错 | 直径用外部变量记，函数只返高度 |
| 判对称比成 `l.left vs r.left` | 判了相等树不是镜像 | `l.left vs r.right` + `l.right vs r.left` |
| 层序在 `for` 里改 `len(q)` | 本层和下一层串了 | `for _ in range(len(q))` 锁死 |
| 「路径总和 III」纯递归 | 漏掉"不从根开始"的路径 | 前缀和哈希或双重递归 |
| BST 只比父子 | `[5,4,6,x,x,3,7]` 误判 | 递归带 (lo, hi) 上下界 |

## 对应题单

[二叉树节全部题目 → README](README.md) （做：94/144/145 遍历、104、101、226、112、236、102）

## 在线练习

本章 5 题可在站内提交运行（Python / JavaScript / TypeScript）：

- [▶ 101. 对称二叉树](/algo/?p=101-symmetric)
- [▶ 102. 二叉树的层序遍历](/algo/?p=102-level-order)
- [▶ 104. 二叉树的最大深度](/algo/?p=104-max-depth)
- [▶ 112. 路径总和](/algo/?p=112-path-sum)
- [▶ 226. 翻转二叉树](/algo/?p=226-invert-tree)
