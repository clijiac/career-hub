# 02 · 链表

> 随想录第 2 章。链表题不考数据结构本身，考**指针操作不把自己绕晕**。三个工具走天下：**虚拟头节点、快慢指针、反转模板**。
> 核心心法一句话：**cur 永远停在「待处理节点的前一个」，操作的对象是 `cur.next` 而不是 `cur`**。

## 为什么是"操作前一个"

链表只有 `next` 单向指针。要删除/插入/交换节点 X，必须拿到 X 的前驱才能改链——X 自己帮不上忙。所以所有链表题的通用视角是：**指针停在前驱，干活的是 `.next`**。记住这一条，下面的工具全是它的推论。

```text
dummy → [a] → [b] → [c] → None
        ↑cur
要删 b：cur.next = cur.next.next   # a.next 直接跳到 c，b 被"绕过去"
        （b 自己没有引用改，全靠 a 的 next 改道）
```

## 工具一：虚拟头节点（dummy）

### 解决什么问题

「删除/交换/合并」类题，头节点可能是操作对象——如果 `cur` 从 `head` 开始，删头就要写一段特判（"删的恰好是头"）。在头部前面垫一个 dummy，**让真头和其他节点地位完全一样**：

```python
def removeElements(head, val):
    dummy = ListNode(0, head)     # dummy.next = head，dummy 是"头的前驱"
    cur = dummy
    while cur.next:               # 检查的是 cur.next（当前节点的下一个）
        if cur.next.val == val:
            cur.next = cur.next.next   # 跳过目标节点；cur 不动——
                                       # 因为新的 cur.next 还没检查过
        else:
            cur = cur.next        # 安全才前进
    return dummy.next             # 真头：可能是原 head，也可能被删了
```

两个容易写错的地方：

1. **删节点后 `cur` 不前进**：`cur.next` 已换成新节点，它还没检查过，下一轮循环要看的还是它。
2. **返回 `dummy.next` 不是 `head`**：原 head 可能已被删，dummy.next 才是真正的头。

**判断什么时候该用 dummy**：只要代码里可能出现"对头节点做结构操作"（删除、交换、插到头部），就先垫上。代价只有一个节点，省掉所有特判。

## 工具二：快慢指针

### 一个思想，四种用法

快慢指针 = 两个指针同向走、速度不同。用它做"定位"题：不用知道链表长度就能找到相对位置。

| 要干什么 | 怎么摆 | 原理 |
|---|---|---|
| 找中点（偶数取后半第一个） | `slow` 1 步、`fast` 2 步，fast 到尾 slow 在中点 | 速度比 1:2 → 路程比 1:2 |
| 找倒数第 k 个 | `fast` 先走 k 步，再同步走；fast 到尾时 slow 距尾 k 步 | 保持间距 k，fast 探路 |
| 判环 | `slow` 1 步、`fast` 2 步；能相遇 ⇒ 有环 | 环内 fast 每步比 slow 多走 1，必然追上 |
| 找环入口 | 相遇后，一个指针回头部同步走，再相遇即入口 | 见下方推导 |

### 判环（LC 141）

```python
def hasCycle(head):
    slow = fast = head
    while fast and fast.next:     # fast 走两步，要保它和它.next 都非空
        slow, fast = slow.next, fast.next.next
        if slow is fast:          # ★ 用 is 比身份，不是 == 比值
            return True
    return False                  # fast 走到 None → 无环
```

为什么 `while fast and fast.next`：`fast.next.next` 要求 fast 和 fast.next 都存在。写成 `while fast.next and fast.next.next` 也能跑，但会漏判"只剩两个节点"的边界——**记标准写法就行**。

### 找环入口（LC 142，推导必须会）

设头到入口距离 `a`、入口到相遇点 `b`、相遇点回入口 `c`（环长 `b+c`）：

```text
        a           b
  head ───→ 入口 ───→ 相遇点
              ↑          │
              └─── c ────┘

相遇时：slow 走了 a + b
       fast 走了 a + b + k(b+c)   （k 圈，k ≥ 1，套圈次数）
且 fast = 2 × slow：

  a + b + k(b+c) = 2(a + b)
  ⇒ a = k(b+c) - b = (k-1)(b+c) + c
```

结论：**a = (k-1) 圈环长 + c**。即"从头走 a 步" 和 "从相遇点先绕 k-1 圈再走 c 步" 都落在入口。所以：

```python
def detectCycle(head):
    slow = fast = head
    while fast and fast.next:
        slow, fast = slow.next, fast.next.next
        if slow is fast:
            p = head                  # 阶段2：一个回头部
            while p is not slow:      # 同步走，相遇即入口
                p, slow = p.next, slow.next
            return p
    return None
```

### 找倒数第 k 个（LC 19）

```python
def removeNthFromEnd(head, n):
    dummy = ListNode(0, head)
    fast = slow = dummy
    for _ in range(n): fast = fast.next     # fast 先走 n 步
    while fast.next:                        # 同步走直到 fast 到尾节点
        fast, slow = fast.next, slow.next
    slow.next = slow.next.next              # slow 停在倒数第 n+1 个 → 删 .next
    return dummy.next
```

细节：`while fast.next` 让 fast 停在**最后一个节点**（不是 None），此时 slow 恰好在待删节点的前驱——又是"操作前一个"视角。

## 工具三：反转链表（必背，LC 206）

### 直觉

逐个把 `cur.next` 的箭头掰向身后。掰之前先存原后继 `nxt`——**不存就丢链**：

```python
def reverseList(head):
    prev, cur = None, head       # prev = 已反转部分的头（初始为空）
    while cur:
        nxt = cur.next           # 1. 先存后继，防止断链丢失
        cur.next = prev          # 2. 当前箭头反转
        prev = cur               # 3. prev 前进（新的已反转头）
        cur = nxt                # 4. cur 前进
    return prev                  # 循环结束时 prev = 原尾节点 = 新头
```

四步的顺序是铁律：**先存 `nxt`，再改 `cur.next`，然后 prev、cur 依次前移**。任何顺序调换都会丢链或死循环。

### 推演（1 → 2 → 3）

| 轮 | cur | nxt | 操作后 prev→ | cur |
|----|-----|-----|-------------|-----|
| 初 | 1 | — | None | 1 |
| 1 | 1 | 2 | 1 | 2 |
| 2 | 2 | 3 | 2→1 | 3 |
| 3 | 3 | None | 3→2→1 | None |

返回 prev=3 → `3→2→1`。完成。

### 变体（都是模板的局部改造）

- **反转前 N 个**：递归 `reverseN(head.next, n-1)`，返回的 head.next 指向剩余链表
- **反转 [m, n] 区间**：先走到 m 前驱停住（又是"前一个"），按模板反转 n-m+1 个节点再接回
- **K 个一组反转（LC 25）**：每段先检查够不够 k 个，够就按 [m,n] 模板反转，不够直接连上

## 合并与排序

### 合并两个有序链表（LC 21）

```python
def mergeTwoLists(a, b):
    dummy = cur = ListNode()      # 结果链也要 dummy
    while a and b:
        if a.val <= b.val: cur.next, a = a, a.next
        else:              cur.next, b = b, b.next
        cur = cur.next
    cur.next = a or b             # 谁没走完，整段接上
    return dummy.next
```

注意 `a or b` 的写法：a 为空就接 b，反之接 a——不用判断谁空，一行搞定收尾。

### 链表排序（LC 148，O(n log n) 标准答案）

归并排序三步走，正好把本章工具全用上：

```python
def sortList(head):
    if not head or not head.next: return head
    slow, fast = head, head.next      # fast 先走一步 → slow 停在前半末尾
    while fast and fast.next:
        slow, fast = slow.next, fast.next.next
    mid, slow.next = slow.next, None  # 断开：前半 [head, slow]
    a, b = sortList(head), sortList(mid)
    return mergeTwoLists(a, b)
```

**为什么 fast 初始 = head.next**：保证 slow 停在前半段**末尾**而不是中点后一个——断开 `slow.next = None` 需要前驱视角（又是它）。这是链表排序最易错的一步。

## 常见坑

| 坑 | 后果 | 正确做法 |
|---|---|---|
| 先改 `cur.next` 再存后继 | 丢链 | 永远 `nxt = cur.next` 先行 |
| 删节点后 `cur` 前进 | 漏检新 `cur.next` | 删除时 `cur` 原地不动 |
| 判环写 `while fast.next and fast.next.next` | 边界情况 fast 本身为 None 炸 | `while fast and fast.next` |
| 相交链表找"相同值" | 值相同节点不同会误判 | 比 `pa is pb`（节点身份） |
| 链表排序 slow 停错位置 | 断开后两半不均/死循环 | `fast = head.next` 起步 |
| 返回 `head` 而非 `dummy.next` | 头被操作时返回错节点 | 永远 `return dummy.next` |

## 对应题单

[链表节全部题目 → README](README.md) （做：203、206、24、19、141、142、21）

## 在线练习

本章 5 题可在站内提交运行（Python / JavaScript / TypeScript）：

- [▶ 19. 删除链表的倒数第 N 个结点](/algo/?p=019-remove-nth)
- [▶ 24. 两两交换链表中的节点](/algo/?p=024-swap-pairs)
- [▶ 141. 环形链表](/algo/?p=141-linked-list-cycle)
- [▶ 203. 移除链表元素](/algo/?p=203-remove-linked-elements)
- [▶ 206. 反转链表](/algo/?p=206-reverse-linked-list)
