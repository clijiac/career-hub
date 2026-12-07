"""判题公共库：链表/树节点构造与序列化。"""


class ListNode:
    def __init__(self, val=0, next=None):
        self.val, self.next = val, next


def l2n(vals, pos=-1):
    """vals->链表；pos>=0 时把尾节点接回第 pos 个节点（造环）。"""
    dummy = cur = ListNode()
    nodes = []
    for v in vals:
        cur.next = ListNode(v)
        cur = cur.next
        nodes.append(cur)
    if pos >= 0 and nodes:
        nodes[-1].next = nodes[pos]
    return dummy.next


def n2l(head, limit=1000):
    out, i = [], head
    while i and len(out) < limit:
        out.append(i.val)
        i = i.next
    return out


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val, self.left, self.right = val, left, right


def t2n(vals):
    """层序列表(含None)->TreeNode。"""
    if not vals:
        return None
    it = iter(vals)
    root = TreeNode(next(it))
    q = [root]
    for v in it:
        n = q.pop(0)
        if v is not None:
            n.left = TreeNode(v)
            q.append(n.left)
        try:
            v = next(it)
            if v is not None:
                n.right = TreeNode(v)
                q.append(n.right)
        except StopIteration:
            pass
    return root


def n2t(root):
    """TreeNode->层序列表（尾部 None 修剪）。"""
    if not root:
        return []
    from collections import deque
    out, q = [], deque([root])
    while q:
        n = q.popleft()
        if n is None:
            out.append(None)
            continue
        out.append(n.val)
        q += [n.left, n.right]
    while out and out[-1] is None:
        out.pop()
    return out
