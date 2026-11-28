"""Hand-written separate-chaining hash table with polynomial rolling hash."""

from __future__ import annotations

from typing import Any


class _HashNode:
    """Singly-linked bucket node."""

    __slots__ = ("key", "value", "next")

    def __init__(self, key: str, value: Any, next_node: _HashNode | None = None) -> None:
        self.key = key
        self.value = value
        self.next = next_node


class HashTable:
    """Separate-chaining hash table supporting O(1) average lookup and auto-resizing."""

    LOAD_FACTOR_THRESHOLD = 0.75

    def __init__(self, initial_capacity: int = 16) -> None:
        if initial_capacity < 4:
            initial_capacity = 4
        self._capacity = initial_capacity
        self._buckets: list[_HashNode | None] = [None] * self._capacity
        self._size = 0

    def __len__(self) -> int:
        return self._size

    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return self._capacity

    @staticmethod
    def _hash_key(key: str, capacity: int) -> int:
        """Polynomial rolling hash over Unicode code points."""
        h = 0
        for ch in key:
            h = (h * 131 + ord(ch)) % capacity
        return h

    def _resize(self, new_capacity: int) -> None:
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * new_capacity
        for head in old_buckets:
            curr = head
            while curr is not None:
                nxt = curr.next
                idx = self._hash_key(curr.key, new_capacity)
                curr.next = self._buckets[idx]
                self._buckets[idx] = curr
                curr = nxt

    def put(self, key: str, value: Any) -> None:
        """Insert or update a key-value pair."""
        key_str = str(key)
        idx = self._hash_key(key_str, self._capacity)
        curr = self._buckets[idx]
        while curr is not None:
            if curr.key == key_str:
                curr.value = value
                return
            curr = curr.next

        self._buckets[idx] = _HashNode(key_str, value, self._buckets[idx])
        self._size += 1
        if self._size / self._capacity > self.LOAD_FACTOR_THRESHOLD:
            self._resize(self._capacity * 2)

    def get_with_metrics(self, key: str) -> tuple[bool, Any, int]:
        """Look up a key and return (found, value, comparisons)."""
        key_str = str(key)
        idx = self._hash_key(key_str, self._capacity)
        curr = self._buckets[idx]
        comparisons = 0
        while curr is not None:
            comparisons += 1
            if curr.key == key_str:
                return True, curr.value, comparisons
            curr = curr.next
        return False, None, max(1, comparisons)

    def get(self, key: str, default: Any = None) -> Any:
        """Return value for key if present, otherwise default."""
        found, value, _ = self.get_with_metrics(key)
        return value if found else default

    def contains(self, key: str) -> bool:
        """Return True if key exists in hash table."""
        found, _, _ = self.get_with_metrics(key)
        return found

    def __contains__(self, key: str) -> bool:
        return self.contains(key)

    def delete(self, key: str) -> bool:
        """Delete a key if present; returns True when removed."""
        key_str = str(key)
        idx = self._hash_key(key_str, self._capacity)
        curr = self._buckets[idx]
        prev: _HashNode | None = None
        while curr is not None:
            if curr.key == key_str:
                if prev is None:
                    self._buckets[idx] = curr.next
                else:
                    prev.next = curr.next
                self._size -= 1
                return True
            prev = curr
            curr = curr.next
        return False

    def clear(self) -> None:
        """Reset table back to empty state."""
        self._capacity = 16
        self._buckets = [None] * self._capacity
        self._size = 0

    def keys(self) -> list[str]:
        result: list[str] = []
        for head in self._buckets:
            curr = head
            while curr is not None:
                result.append(curr.key)
                curr = curr.next
        return result

    def values(self) -> list[Any]:
        result: list[Any] = []
        for head in self._buckets:
            curr = head
            while curr is not None:
                result.append(curr.value)
                curr = curr.next
        return result

    def items(self) -> list[tuple[str, Any]]:
        result: list[tuple[str, Any]] = []
        for head in self._buckets:
            curr = head
            while curr is not None:
                result.append((curr.key, curr.value))
                curr = curr.next
        return result

    def stats(self) -> dict[str, Any]:
        """Return internal bucket distribution metrics for monitoring & labs."""
        non_empty = 0
        max_chain = 0
        collisions = 0
        for head in self._buckets:
            if head is not None:
                non_empty += 1
                length = 0
                curr: _HashNode | None = head
                while curr is not None:
                    length += 1
                    curr = curr.next
                if length > max_chain:
                    max_chain = length
                if length > 1:
                    collisions += length - 1
        load_factor = round(self._size / self._capacity, 4) if self._capacity else 0.0
        return {
            "size": self._size,
            "capacity": self._capacity,
            "load_factor": load_factor,
            "non_empty_buckets": non_empty,
            "max_chain_length": max_chain,
            "collisions": collisions,
        }
