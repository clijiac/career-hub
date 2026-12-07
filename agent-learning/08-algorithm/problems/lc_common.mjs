// 判题公共库（JS/TS）：链表/树节点构造与序列化
export class ListNode {
  constructor(val = 0, next = null) { this.val = val; this.next = next; }
}

export function l2n(vals, pos = -1) {
  const dummy = new ListNode(); let cur = dummy; const nodes = [];
  for (const v of vals) { cur.next = new ListNode(v); cur = cur.next; nodes.push(cur); }
  if (pos >= 0 && nodes.length) nodes[nodes.length - 1].next = nodes[pos];
  return dummy.next;
}

export function n2l(head, limit = 1000) {
  const out = []; let i = head;
  while (i && out.length < limit) { out.push(i.val); i = i.next; }
  return out;
}

export class TreeNode {
  constructor(val = 0, left = null, right = null) { this.val = val; this.left = left; this.right = right; }
}

export function t2n(vals) {
  if (!vals || !vals.length) return null;
  const root = new TreeNode(vals[0]); const q = [root]; let i = 1;
  while (q.length && i < vals.length) {
    const n = q.shift();
    if (vals[i] !== null && vals[i] !== undefined) { n.left = new TreeNode(vals[i]); q.push(n.left); }
    i++;
    if (i < vals.length) {
      if (vals[i] !== null && vals[i] !== undefined) { n.right = new TreeNode(vals[i]); q.push(n.right); }
      i++;
    }
  }
  return root;
}

export function n2t(root) {
  // 树 -> 层序数组（尾部 null 修剪）
  if (!root) return [];
  const out = []; const q = [root];
  while (q.length) {
    const n = q.shift();
    if (n === null) { out.push(null); continue; }
    out.push(n.val); q.push(n.left ?? null, n.right ?? null);
  }
  while (out.length && out[out.length - 1] === null) out.pop();
  return out;
}
