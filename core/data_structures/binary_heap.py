"""Hand-written binary heap (max-heap / min-heap priority queue)."""

from __future__ import annotations

from typing import Any


class BinaryHeap:
    """Array-backed binary heap without using Python's heapq module."""

    def __init__(self, is_max: bool = True) -> None:
        self._is_max = is_max
        # Each entry is (priority, sequence_number, payload)
        self._heap: list[tuple[float, int, Any]] = []
        self._seq = 0

    def __len__(self) -> int:
        return len(self._heap)

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def _higher_priority(self, a: tuple[float, int, Any], b: tuple[float, int, Any]) -> bool:
        """Return True if entry a should sit above entry b."""
        if a[0] != b[0]:
            return a[0] > b[0] if self._is_max else a[0] < b[0]
        # FIFO stability for equal priorities
        return a[1] < b[1]

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self._higher_priority(self._heap[idx], self._heap[parent]):
                self._heap[idx], self._heap[parent] = self._heap[parent], self._heap[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        n = len(self._heap)
        while True:
            best = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n and self._higher_priority(self._heap[left], self._heap[best]):
                best = left
            if right < n and self._higher_priority(self._heap[right], self._heap[best]):
                best = right
            if best == idx:
                break
            self._heap[idx], self._heap[best] = self._heap[best], self._heap[idx]
            idx = best

    def push(self, priority: float, item: Any) -> None:
        """Push an item with numeric priority into the heap."""
        self._seq += 1
        self._heap.append((float(priority), self._seq, item))
        self._sift_up(len(self._heap) - 1)

    def peek(self) -> tuple[float, Any] | None:
        """Return (priority, item) at top without removing."""
        if not self._heap:
            return None
        p, _, item = self._heap[0]
        return p, item

    def pop(self) -> tuple[float, Any] | None:
        """Remove and return (priority, item) at top of heap."""
        if not self._heap:
            return None
        top = self._heap[0]
        last = self._heap.pop()
        if self._heap:
            self._heap[0] = last
            self._sift_down(0)
        return top[0], top[2]

    def top_k(self, k: int) -> list[tuple[float, Any]]:
        """Non-destructively extract top-k items in priority order."""
        if k <= 0 or not self._heap:
            return []
        clone = BinaryHeap(is_max=self._is_max)
        clone._heap = list(self._heap)
        clone._seq = self._seq
        result: list[tuple[float, Any]] = []
        limit = min(k, len(clone))
        for _ in range(limit):
            popped = clone.pop()
            if popped is not None:
                result.append(popped)
        return result

    def clear(self) -> None:
        self._heap.clear()
        self._seq = 0
