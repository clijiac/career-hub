# 算法刷题清单

按《代码随想录》题型顺序编排，每类内部从易到难。**★ = LeetCode Hot 100 高频题**（加粗）。共 145 题。

用法：**先读对应章节的讲义再做题**——讲义给了模板和坑，题单按章节刷。每题 `- [ ]` 可勾选，进度存浏览器；做一题勾一题。建议节奏：工作日晚上 1~2 题，卡壳超过 30 分钟看题解再用自己话写一遍，隔天重做昨天错的题。

> 注意：勾选按题在列表中的位置记忆，**不要删行或调整顺序**；想加题就加到对应小节末尾。

## 12 周排期（晚间算法线 19:30-21:00，与 `05-tracking/plan-gantt.md` 同锚点）

> **算法线是最高优先级**——原帖结论：中大厂必考算法题，这是拿面试的门票；时间冲突先砍主线不砍这条。
> 起始 2026-11-16（周一），周末双休；每天 ~2 题。每周**周一晚读讲义**（30-40min），周二-五做题。
> 顺序对齐 `00-original-post/04-algorithm-plan.md` 三阶段（基础→核心→冲刺），主算法线 W1-W11 收官，W12 保温。

| 周 | 起始日 | 章节 | 站内判题 | 清单 | 阶段 |
| --- | --- | --- | --- | --- | --- |
| W1 | 11-16 | [01 数组与二分](01-array-binary.md) | 5 题 | 15 题 | 基础 |
| W2 | 11-23 | [03 哈希表](03-hash-table.md) | 4 题 | 10 题 | 基础 |
| W3 | 11-30 | [04 字符串](04-string.md) | 4 题 | 7 题 | 基础 |
| W4 | 12-07 | [05 双指针](05-two-pointers.md) | 3 题 | 数组节挑 | 基础 |
| W5 | 12-14 | [02 链表](02-linked-list.md) | 5 题 | 14 题 | 核心 |
| W6 | 12-21 | [06 栈与队列](06-stack-queue.md) | 4 题 | 10 题 | 核心 |
| W7 | 12-28 | [07 二叉树](07-binary-tree.md) | 5 题 | 19 题 | 核心 |
| W8 | 01-04 | [08 回溯](08-backtracking.md) | 4 题 | 14 题 | 冲刺 |
| W9 | 01-11 | [09 贪心](09-greedy.md) | 4 题 | 15 题 | 冲刺 |
| W10 | 01-18 | [10 动态规划](10-dynamic-programming.md) | 6 题 | 25 题 | 冲刺 |
| W11 | 01-25 | [11 单调栈与图论](11-monotonic-and-graph.md) + ★错题重刷 | 3 题 | 13 题 | 冲刺 |
| W12 | 02-01 | 保温（可选）：每天 1 题 🔥/错题维持手感 | — | — | 收尾 |

判题全做（47）+ 清单按 🔥/★ 挑刷 ~60 ≈ **目标 110 题**（与原帖一致）。位运算与其他 3 题不计排期，有余力穿插。

### 过关自测（做不到就留级重刷，别往下赶）

- **W1**：默写二分两种区间模板 + 滑窗框架；704 / 209 限时 15min AC
- **W2**：set / dict / Counter 三件套选不错；两数之和 10min
- **W3**：说出「字符串题 = 双指针变装」；344 / 151 一遍过
- **W4**：对撞/快慢/滑窗三形态判定不犹豫；15 三数之和讲清去重
- **W5**：dummy / 快慢 / 反转三模板默写；206 闭眼写
- **W6**：单调栈不变式讲得出来；739 / 20 AC
- **W7**：递归三要素默写；102 / 104 / 226 一遍过
- **W8**：回溯模板 + 同层去重默写；46 / 78 一遍过
- **W9**：每题能口头论证局部最优；53 / 55 AC
- **W10**：五部曲走一遍不卡壳、背包正逆序不写反；70 / 198 / 322 AC
- **W11**：BFS 模板 + 拓扑排序默写；200 / 207 AC；周末限时模拟 2 套（45min × 2M）

### 复习规则

- **错题不勾**：当天错的题不勾，隔晚先重做，对了才勾——清单自动当错题本
- 每周末（可选）花 20min 把本周错题的坑写一行到 `05-tracking/learning-records/` 日报
- 🔥 = LeetCode Hot 100，判题页题单和站点清单里都标了——**时间只够做一半就先做 🔥**

### 资源

- **卡题查题解**：本地随想录仓库 `03-materials/repos/leetcode-master/problems/`（179 篇中文题解，判题页「随想录题解」直达，站外 [programmercarl.com](https://programmercarl.com/)）
- [LeetCode Hot 100](https://leetcode.cn/studyplan/top-100-liked/) 高频集 · [NeetCode 150](https://neetcode.io/) 题型分组+视频

## 讲义（随想录章节顺序，先学后刷）

| 章 | 内容 | 站内可判题 |
|---|---|---|
| [01 数组与二分](01-array-binary.md) | 二分模板、快慢指针、滑动窗口、前缀和 | 704/27/209/977/283 |
| [02 链表](02-linked-list.md) | 虚拟头、快慢指针、反转模板、环 | 206/141/203/24/19 |
| [03 哈希表](03-hash-table.md) | 反向查找、计数、前缀和哈希 | 242/1/349/202 |
| [04 字符串](04-string.md) | 双指针变体、滑窗、KMP 备查 | 344/541/151/28 |
| [05 双指针总览](05-two-pointers.md) | 对撞/快慢/滑窗三形态统一 | 11/15/26 |
| [06 栈与队列](06-stack-queue.md) | 配对、单调栈、单调队列 | 20/1047/150/496 |
| [07 二叉树](07-binary-tree.md) | 递归三要素、四种遍历、BST | 104/226/101/102/112 |
| [08 回溯](08-backtracking.md) | 万能模板、剪枝、去重 | 46/77/78/39 |
| [09 贪心](09-greedy.md) | 判断方法、区间调度、跳跃 | 455/53/122/55 |
| [10 动态规划](10-dynamic-programming.md) | 五部曲、线性/子序列/背包 | 70/198/300/62/746/322 |
| [11 单调栈进阶与图论](11-monotonic-and-graph.md) | 单调栈变种、BFS/DFS/拓扑 | 739/200/207 |

**在线判题** `/algo/`：47 题 × **Python / JavaScript / TypeScript** 三语言，选题 → 写代码 → 提交跑用例，进度存浏览器。章节页末尾「▶ 在线练习」直达对应题。

## 数组

- [ ] [704. 二分查找](https://leetcode.cn/problems/binary-search/) `E`
- [ ] [27. 移除元素](https://leetcode.cn/problems/remove-element/) `E`
- [ ] [977. 有序数组的平方](https://leetcode.cn/problems/squares-of-a-sorted-array/) `E`
- [ ] [**209. 长度最小的子数组**](https://leetcode.cn/problems/minimum-size-subarray-sum/) `M` ★
- [ ] [59. 螺旋矩阵 II](https://leetcode.cn/problems/spiral-matrix-ii/) `M`
- [ ] [**283. 移动零**](https://leetcode.cn/problems/move-zeroes/) `E` ★
- [ ] [**11. 盛最多水的容器**](https://leetcode.cn/problems/container-with-most-water/) `M` ★
- [ ] [**169. 多数元素**](https://leetcode.cn/problems/majority-element/) `E` ★
- [ ] [**75. 颜色分类**](https://leetcode.cn/problems/sort-colors/) `M` ★
- [ ] [**189. 轮转数组**](https://leetcode.cn/problems/rotate-array/) `M` ★
- [ ] [**31. 下一个排列**](https://leetcode.cn/problems/next-permutation/) `M` ★
- [ ] [**48. 旋转图像**](https://leetcode.cn/problems/rotate-image/) `M` ★
- [ ] [**238. 除自身以外数组的乘积**](https://leetcode.cn/problems/product-of-array-except-self/) `M` ★
- [ ] [**215. 数组中的第K个最大元素**](https://leetcode.cn/problems/kth-largest-element-in-an-array/) `M` ★
- [ ] [**287. 寻找重复数**](https://leetcode.cn/problems/find-the-duplicate-number/) `M` ★

## 链表

- [ ] [203. 移除链表元素](https://leetcode.cn/problems/remove-linked-list-elements/) `E`
- [ ] [707. 设计链表](https://leetcode.cn/problems/design-linked-list/) `M`
- [ ] [**206. 反转链表**](https://leetcode.cn/problems/reverse-linked-list/) `E` ★
- [ ] [**24. 两两交换链表中的节点**](https://leetcode.cn/problems/swap-nodes-in-pairs/) `M` ★
- [ ] [**19. 删除链表的倒数第 N 个结点**](https://leetcode.cn/problems/remove-nth-node-from-end-of-list/) `M` ★
- [ ] [**141. 环形链表**](https://leetcode.cn/problems/linked-list-cycle/) `E` ★
- [ ] [**142. 环形链表 II**](https://leetcode.cn/problems/linked-list-cycle-ii/) `M` ★
- [ ] [**160. 相交链表**](https://leetcode.cn/problems/intersection-of-two-linked-lists/) `E` ★
- [ ] [**21. 合并两个有序链表**](https://leetcode.cn/problems/merge-two-sorted-lists/) `E` ★
- [ ] [**2. 两数相加**](https://leetcode.cn/problems/add-two-numbers/) `M` ★
- [ ] [**234. 回文链表**](https://leetcode.cn/problems/palindrome-linked-list/) `E` ★
- [ ] [**138. 随机链表的复制**](https://leetcode.cn/problems/copy-list-with-random-pointer/) `M` ★
- [ ] [**148. 排序链表**](https://leetcode.cn/problems/sort-list/) `M` ★
- [ ] [**23. 合并 K 个升序链表**](https://leetcode.cn/problems/merge-k-sorted-lists/) `H` ★

## 哈希表

- [ ] [**242. 有效的字母异位词**](https://leetcode.cn/problems/valid-anagram/) `E` ★
- [ ] [349. 两个数组的交集](https://leetcode.cn/problems/intersection-of-two-arrays/) `E`
- [ ] [202. 快乐数](https://leetcode.cn/problems/happy-number/) `E`
- [ ] [**1. 两数之和**](https://leetcode.cn/problems/two-sum/) `E` ★
- [ ] [454. 四数相加 II](https://leetcode.cn/problems/4sum-ii/) `M`
- [ ] [383. 赎金信](https://leetcode.cn/problems/ransom-note/) `E`
- [ ] [**15. 三数之和**](https://leetcode.cn/problems/3sum/) `M` ★
- [ ] [**18. 四数之和**](https://leetcode.cn/problems/4sum/) `M` ★
- [ ] [**128. 最长连续序列**](https://leetcode.cn/problems/longest-consecutive-sequence/) `M` ★
- [ ] [**560. 和为 K 的子数组**](https://leetcode.cn/problems/subarray-sum-equals-k/) `M` ★

## 字符串

- [ ] [344. 反转字符串](https://leetcode.cn/problems/reverse-string/) `E`
- [ ] [541. 反转字符串 II](https://leetcode.cn/problems/reverse-string-ii/) `E`
- [ ] [**151. 反转字符串中的单词**](https://leetcode.cn/problems/reverse-words-in-a-string/) `M` ★
- [ ] [28. 找出字符串中第一个匹配项的下标（KMP）](https://leetcode.cn/problems/find-the-index-of-the-first-occurrence-in-a-string/) `M`
- [ ] [459. 重复的子字符串](https://leetcode.cn/problems/repeated-substring-pattern/) `E`
- [ ] [**3. 无重复字符的最长子串**](https://leetcode.cn/problems/longest-substring-without-repeating-characters/) `M` ★
- [ ] [**438. 找到字符串中所有字母异位词**](https://leetcode.cn/problems/find-all-anagrams-in-a-string/) `M` ★

## 栈与队列

- [ ] [232. 用栈实现队列](https://leetcode.cn/problems/implement-queue-using-stacks/) `E`
- [ ] [225. 用队列实现栈](https://leetcode.cn/problems/implement-stack-using-queues/) `E`
- [ ] [**20. 有效的括号**](https://leetcode.cn/problems/valid-parentheses/) `E` ★
- [ ] [1047. 删除字符串中的所有相邻重复项](https://leetcode.cn/problems/remove-all-adjacent-duplicates-in-string/) `E`
- [ ] [**150. 逆波兰表达式求值**](https://leetcode.cn/problems/evaluate-reverse-polish-notation/) `M` ★
- [ ] [**155. 最小栈**](https://leetcode.cn/problems/min-stack/) `M` ★
- [ ] [**394. 字符串解码**](https://leetcode.cn/problems/decode-string/) `M` ★
- [ ] [**32. 最长有效括号**](https://leetcode.cn/problems/longest-valid-parentheses/) `H` ★
- [ ] [**239. 滑动窗口最大值**](https://leetcode.cn/problems/sliding-window-maximum/) `H` ★
- [ ] [**347. 前 K 个高频元素**](https://leetcode.cn/problems/top-k-frequent-elements/) `M` ★

## 二叉树

- [ ] [**94. 二叉树的中序遍历**](https://leetcode.cn/problems/binary-tree-inorder-traversal/) `E` ★
- [ ] [144. 二叉树的前序遍历](https://leetcode.cn/problems/binary-tree-preorder-traversal/) `E`
- [ ] [145. 二叉树的后序遍历](https://leetcode.cn/problems/binary-tree-postorder-traversal/) `E`
- [ ] [**102. 二叉树的层序遍历**](https://leetcode.cn/problems/binary-tree-level-order-traversal/) `M` ★
- [ ] [**226. 翻转二叉树**](https://leetcode.cn/problems/invert-binary-tree/) `E` ★
- [ ] [**101. 对称二叉树**](https://leetcode.cn/problems/symmetric-tree/) `E` ★
- [ ] [**104. 二叉树的最大深度**](https://leetcode.cn/problems/maximum-depth-of-binary-tree/) `E` ★
- [ ] [111. 二叉树的最小深度](https://leetcode.cn/problems/minimum-depth-of-binary-tree/) `E`
- [ ] [110. 平衡二叉树](https://leetcode.cn/problems/balanced-binary-tree/) `E`
- [ ] [257. 二叉树的所有路径](https://leetcode.cn/problems/binary-tree-paths/) `E`
- [ ] [**543. 二叉树的直径**](https://leetcode.cn/problems/diameter-of-binary-tree/) `E` ★
- [ ] [**98. 验证二叉搜索树**](https://leetcode.cn/problems/validate-binary-search-tree/) `M` ★
- [ ] [700. 二叉搜索树中的搜索](https://leetcode.cn/problems/search-in-a-binary-search-tree/) `E`
- [ ] [**236. 二叉树的最近公共祖先**](https://leetcode.cn/problems/lowest-common-ancestor-of-a-binary-tree/) `M` ★
- [ ] [235. 二叉搜索树的最近公共祖先](https://leetcode.cn/problems/lowest-common-ancestor-of-a-binary-search-tree/) `M`
- [ ] [**105. 从前序与中序遍历序列构造二叉树**](https://leetcode.cn/problems/construct-binary-tree-from-preorder-and-inorder-traversal/) `M` ★
- [ ] [106. 从中序与后序遍历序列构造二叉树](https://leetcode.cn/problems/construct-binary-tree-from-inorder-and-postorder-traversal/) `M`
- [ ] [**437. 路径总和 III**](https://leetcode.cn/problems/path-sum-iii/) `M` ★
- [ ] [**124. 二叉树中的最大路径和**](https://leetcode.cn/problems/binary-tree-maximum-path-sum/) `H` ★

## 回溯

- [ ] [77. 组合](https://leetcode.cn/problems/combinations/) `M`
- [ ] [216. 组合总和 III](https://leetcode.cn/problems/combination-sum-iii/) `M`
- [ ] [**17. 电话号码的字母组合**](https://leetcode.cn/problems/letter-combinations-of-a-phone-number/) `M` ★
- [ ] [**39. 组合总和**](https://leetcode.cn/problems/combination-sum/) `M` ★
- [ ] [40. 组合总和 II](https://leetcode.cn/problems/combination-sum-ii/) `M`
- [ ] [**131. 分割回文串**](https://leetcode.cn/problems/palindrome-partitioning/) `M` ★
- [ ] [93. 复原 IP 地址](https://leetcode.cn/problems/restore-ip-addresses/) `M`
- [ ] [**78. 子集**](https://leetcode.cn/problems/subsets/) `M` ★
- [ ] [90. 子集 II](https://leetcode.cn/problems/subsets-ii/) `M`
- [ ] [491. 非递减子序列](https://leetcode.cn/problems/non-decreasing-subsequences/) `M`
- [ ] [**46. 全排列**](https://leetcode.cn/problems/permutations/) `M` ★
- [ ] [47. 全排列 II](https://leetcode.cn/problems/permutations-ii/) `M`
- [ ] [**51. N 皇后**](https://leetcode.cn/problems/n-queens/) `H` ★
- [ ] [37. 解数独](https://leetcode.cn/problems/sudoku-solver/) `H`

## 贪心

- [ ] [455. 分发饼干](https://leetcode.cn/problems/assign-cookies/) `E`
- [ ] [376. 摆动序列](https://leetcode.cn/problems/wiggle-subsequence/) `M`
- [ ] [**53. 最大子数组和**](https://leetcode.cn/problems/maximum-subarray/) `M` ★
- [ ] [**122. 买卖股票的最佳时机 II**](https://leetcode.cn/problems/best-time-to-buy-and-sell-stock-ii/) `M` ★
- [ ] [**55. 跳跃游戏**](https://leetcode.cn/problems/jump-game/) `M` ★
- [ ] [**45. 跳跃游戏 II**](https://leetcode.cn/problems/jump-game-ii/) `M` ★
- [ ] [1005. K 次取反后最大化的数组和](https://leetcode.cn/problems/maximize-sum-of-array-after-k-negations/) `E`
- [ ] [**134. 加油站**](https://leetcode.cn/problems/gas-station/) `M` ★
- [ ] [135. 分发糖果](https://leetcode.cn/problems/candy/) `H`
- [ ] [860. 柠檬水找零](https://leetcode.cn/problems/lemonade-change/) `E`
- [ ] [406. 根据身高重建队列](https://leetcode.cn/problems/queue-reconstruction-by-height/) `M`
- [ ] [452. 用最少数量的箭引爆气球](https://leetcode.cn/problems/minimum-number-of-arrows-to-burst-balloons/) `M`
- [ ] [**435. 无重叠区间**](https://leetcode.cn/problems/non-overlapping-intervals/) `M` ★
- [ ] [763. 划分字母区间](https://leetcode.cn/problems/partition-labels/) `M`
- [ ] [**56. 合并区间**](https://leetcode.cn/problems/merge-intervals/) `M` ★

## 动态规划

- [ ] [509. 斐波那契数](https://leetcode.cn/problems/fibonacci-number/) `E`
- [ ] [**70. 爬楼梯**](https://leetcode.cn/problems/climbing-stairs/) `E` ★
- [ ] [746. 使用最小花费爬楼梯](https://leetcode.cn/problems/min-cost-climbing-stairs/) `E`
- [ ] [**62. 不同路径**](https://leetcode.cn/problems/unique-paths/) `M` ★
- [ ] [343. 整数拆分](https://leetcode.cn/problems/integer-break/) `M`
- [ ] [**416. 分割等和子集**](https://leetcode.cn/problems/partition-equal-subset-sum/) `M` ★
- [ ] [**494. 目标和**](https://leetcode.cn/problems/target-sum/) `M` ★
- [ ] [518. 零钱兑换 II](https://leetcode.cn/problems/coin-change-ii/) `M`
- [ ] [**322. 零钱兑换**](https://leetcode.cn/problems/coin-change/) `M` ★
- [ ] [**279. 完全平方数**](https://leetcode.cn/problems/perfect-squares/) `M` ★
- [ ] [**139. 单词拆分**](https://leetcode.cn/problems/word-break/) `M` ★
- [ ] [**198. 打家劫舍**](https://leetcode.cn/problems/house-robber/) `M` ★
- [ ] [213. 打家劫舍 II](https://leetcode.cn/problems/house-robber-ii/) `M`
- [ ] [337. 打家劫舍 III](https://leetcode.cn/problems/house-robber-iii/) `M`
- [ ] [**121. 买卖股票的最佳时机**](https://leetcode.cn/problems/best-time-to-buy-and-sell-stock/) `E` ★
- [ ] [309. 买卖股票的最佳时机含冷冻期](https://leetcode.cn/problems/best-time-to-buy-and-sell-stock-with-cooldown/) `M`
- [ ] [**300. 最长递增子序列**](https://leetcode.cn/problems/longest-increasing-subsequence/) `M` ★
- [ ] [**1143. 最长公共子序列**](https://leetcode.cn/problems/longest-common-subsequence/) `M` ★
- [ ] [392. 判断子序列](https://leetcode.cn/problems/is-subsequence/) `E`
- [ ] [**72. 编辑距离**](https://leetcode.cn/problems/edit-distance/) `M` ★
- [ ] [**647. 回文子串**](https://leetcode.cn/problems/palindromic-substrings/) `M` ★
- [ ] [**5. 最长回文子串**](https://leetcode.cn/problems/longest-palindromic-substring/) `M` ★
- [ ] [516. 最长回文子序列](https://leetcode.cn/problems/longest-palindromic-subsequence/) `M`
- [ ] [**152. 乘积最大子数组**](https://leetcode.cn/problems/maximum-product-subarray/) `M` ★
- [ ] [**221. 最大正方形**](https://leetcode.cn/problems/maximal-square/) `M` ★

## 单调栈与堆

- [ ] [**739. 每日温度**](https://leetcode.cn/problems/daily-temperatures/) `M` ★
- [ ] [496. 下一个更大元素 I](https://leetcode.cn/problems/next-greater-element-i/) `E`
- [ ] [503. 下一个更大元素 II](https://leetcode.cn/problems/next-greater-element-ii/) `M`
- [ ] [**42. 接雨水**](https://leetcode.cn/problems/trapping-rain-water/) `H` ★
- [ ] [**84. 柱状图中最大的矩形**](https://leetcode.cn/problems/largest-rectangle-in-histogram/) `H` ★
- [ ] [**85. 最大矩形**](https://leetcode.cn/problems/maximal-rectangle/) `H` ★
- [ ] [**295. 数据流的中位数**](https://leetcode.cn/problems/find-median-from-data-stream/) `H` ★

## 图论

- [ ] [**200. 岛屿数量**](https://leetcode.cn/problems/number-of-islands/) `M` ★
- [ ] [695. 岛屿的最大面积](https://leetcode.cn/problems/max-area-of-island/) `M`
- [ ] [**994. 腐烂的橘子**](https://leetcode.cn/problems/rotting-oranges/) `M` ★
- [ ] [**207. 课程表**](https://leetcode.cn/problems/course-schedule/) `M` ★
- [ ] [**127. 单词接龙**](https://leetcode.cn/problems/word-ladder/) `H` ★
- [ ] [**399. 除法求值**](https://leetcode.cn/problems/evaluate-division/) `M` ★

## 位运算与其他

- [ ] [**136. 只出现一次的数字**](https://leetcode.cn/problems/single-number/) `E` ★
- [ ] [**338. 比特位计数**](https://leetcode.cn/problems/counting-bits/) `E` ★
- [ ] [**621. 任务调度器**](https://leetcode.cn/problems/task-scheduler/) `M` ★
