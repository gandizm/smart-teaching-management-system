"""Hand-written doubly linked list for audit logs and chronological timelines."""

from __future__ import annotations

from typing import Any, Iterator


class _ListNode:
    """Internal node for doubly linked list."""

    __slots__ = ("value", "prev", "next")

    def __init__(self, value: Any = None) -> None:
        self.value = value
        self.prev: _ListNode | None = None
        self.next: _ListNode | None = None


class DoublyLinkedList:
    """Sentinel-based doubly linked list with optional bounded capacity."""

    def __init__(self, max_size: int | None = None) -> None:
        if max_size is not None and max_size <= 0:
            raise ValueError("max_size must be positive")
        self._max_size = max_size
        self._head = _ListNode()
        self._tail = _ListNode()
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def __len__(self) -> int:
        return self._size

    @property
    def size(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self._size == 0

    def append(self, value: Any) -> None:
        """Append an item at the tail (newest end) in O(1) time."""
        node = _ListNode(value)
        last = self._tail.prev
        assert last is not None
        last.next = node
        node.prev = last
        node.next = self._tail
        self._tail.prev = node
        self._size += 1
        if self._max_size is not None and self._size > self._max_size:
            self.pop_oldest()

    def prepend(self, value: Any) -> None:
        """Insert an item at the head (oldest end) in O(1) time."""
        node = _ListNode(value)
        first = self._head.next
        assert first is not None
        self._head.next = node
        node.prev = self._head
        node.next = first
        first.prev = node
        self._size += 1
        if self._max_size is not None and self._size > self._max_size:
            self.pop_newest()

    def pop_oldest(self) -> Any:
        """Remove and return the head item in O(1) time."""
        if self._size == 0:
            return None
        first = self._head.next
        assert first is not None and first is not self._tail
        nxt = first.next
        assert nxt is not None
        self._head.next = nxt
        nxt.prev = self._head
        first.prev = None
        first.next = None
        self._size -= 1
        return first.value

    def pop_newest(self) -> Any:
        """Remove and return the tail item in O(1) time."""
        if self._size == 0:
            return None
        last = self._tail.prev
        assert last is not None and last is not self._head
        prv = last.prev
        assert prv is not None
        prv.next = self._tail
        self._tail.prev = prv
        last.prev = None
        last.next = None
        self._size -= 1
        return last.value

    def clear(self) -> None:
        """Remove all items in O(1) time."""
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def to_list(self, limit: int | None = None, reverse: bool = False) -> list[Any]:
        """Materialize items into a Python list."""
        result: list[Any] = []
        if reverse:
            curr = self._tail.prev
            while curr is not None and curr is not self._head:
                result.append(curr.value)
                if limit is not None and len(result) >= limit:
                    break
                curr = curr.prev
        else:
            curr = self._head.next
            while curr is not None and curr is not self._tail:
                result.append(curr.value)
                if limit is not None and len(result) >= limit:
                    break
                curr = curr.next
        return result

    def __iter__(self) -> Iterator[Any]:
        curr = self._head.next
        while curr is not None and curr is not self._tail:
            yield curr.value
            curr = curr.next
