"""Hand-written Trie (prefix tree) supporting Unicode prefix retrieval."""

from __future__ import annotations

from typing import Any


class _TrieNode:
    """Trie node storing sorted (char, child_node) transitions for binary search."""

    __slots__ = ("children", "record_ids", "is_end")

    def __init__(self) -> None:
        self.children: list[tuple[str, _TrieNode]] = []
        self.record_ids: list[str] = []
        self.is_end: bool = False

    def find_child(self, ch: str) -> tuple[_TrieNode | None, int]:
        """Binary search sorted children list; returns (child, comparisons)."""
        lo = 0
        hi = len(self.children) - 1
        comparisons = 0
        while lo <= hi:
            mid = (lo + hi) // 2
            mid_ch, mid_node = self.children[mid]
            comparisons += 1
            if mid_ch == ch:
                return mid_node, comparisons
            if mid_ch < ch:
                lo = mid + 1
            else:
                hi = mid - 1
        return None, max(1, comparisons) if self.children else 0

    def get_or_insert_child(self, ch: str) -> tuple[_TrieNode, bool]:
        """Insert child in sorted order if missing; returns (node, created)."""
        lo = 0
        hi = len(self.children) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            mid_ch, mid_node = self.children[mid]
            if mid_ch == ch:
                return mid_node, False
            if mid_ch < ch:
                lo = mid + 1
            else:
                hi = mid - 1
        new_node = _TrieNode()
        self.children.insert(lo, (ch, new_node))
        return new_node, True


class Trie:
    """Prefix tree mapping indexed terms (Chinese/English/IDs) to record IDs."""

    def __init__(self) -> None:
        self._root = _TrieNode()
        self._node_count = 1
        self._word_count = 0
        self._max_depth = 0

    def clear(self) -> None:
        self._root = _TrieNode()
        self._node_count = 1
        self._word_count = 0
        self._max_depth = 0

    @staticmethod
    def _append_unique(target: list[str], value: str) -> None:
        """Keep record_ids sorted and unique in O(log k) (O(1) fast path for ascending IDs)."""
        if not target or value > target[-1]:
            target.append(value)
            return
        if value == target[-1]:
            return
        lo = 0
        hi = len(target) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            mid_val = target[mid]
            if mid_val == value:
                return
            if mid_val < value:
                lo = mid + 1
            else:
                hi = mid - 1
        target.insert(lo, value)

    def insert(self, text: str, record_id: str) -> None:
        """Insert normalized text associated with record_id."""
        cleaned = text.strip().lower()
        if not cleaned:
            return
        node = self._root
        depth = 0
        for ch in cleaned:
            node, created = node.get_or_insert_child(ch)
            if created:
                self._node_count += 1
            depth += 1
        if not node.is_end:
            node.is_end = True
            self._word_count += 1
        if depth > self._max_depth:
            self._max_depth = depth
        self._append_unique(node.record_ids, record_id)

    def insert_with_suffixes(self, text: str, record_id: str, max_suffixes: int | None = None) -> None:
        """Insert text and its trailing substrings so Chinese/multi-word partial queries hit fast."""
        cleaned = text.strip().lower()
        if not cleaned:
            return
        limit = len(cleaned) if max_suffixes is None else min(len(cleaned), max_suffixes)
        for i in range(limit):
            self.insert(cleaned[i:], record_id)

    def search_prefix(self, prefix: str, limit: int = 200) -> tuple[list[str], int]:
        """Return (matching record_ids, step_comparisons) for the given prefix."""
        cleaned = prefix.strip().lower()
        if not cleaned:
            return [], 0

        node = self._root
        steps = 0
        for ch in cleaned:
            nxt, cmp_count = node.find_child(ch)
            steps += max(1, cmp_count)
            if nxt is None:
                return [], steps
            node = nxt

        # Iterative DFS to collect unique record IDs in the subtree
        results: list[str] = []
        seen: dict[str, bool] = {}
        stack: list[_TrieNode] = [node]
        while stack:
            curr = stack.pop()
            steps += 1
            if curr.is_end:
                for rid in curr.record_ids:
                    steps += 1
                    if rid not in seen:
                        seen[rid] = True
                        results.append(rid)
                        if len(results) >= limit:
                            return results, steps
            # Push children in reverse so alphabetical order pops first
            for idx in range(len(curr.children) - 1, -1, -1):
                stack.append(curr.children[idx][1])
        return results, steps

    def search_exact(self, term: str) -> tuple[list[str], int]:
        """Return (exact matching record_ids, comparisons)."""
        cleaned = term.strip().lower()
        if not cleaned:
            return [], 0
        node = self._root
        steps = 0
        for ch in cleaned:
            nxt, cmp_count = node.find_child(ch)
            steps += max(1, cmp_count)
            if nxt is None:
                return [], steps
            node = nxt
        if node.is_end:
            return list(node.record_ids), steps
        return [], steps

    def stats(self) -> dict[str, Any]:
        return {
            "node_count": self._node_count,
            "word_count": self._word_count,
            "max_depth": self._max_depth,
        }
