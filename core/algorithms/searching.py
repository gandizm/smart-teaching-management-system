"""Hand-written searching algorithms: linear, binary exact/range, and hash lookup."""

from __future__ import annotations

import time
from typing import Any, Callable

from core.data_structures.hash_table import HashTable


def linear_search(
    items: list[Any],
    key_fn: Callable[[Any], Any],
    target: Any,
) -> tuple[list[Any], int, float]:
    """Sequential scan returning (matched_items, comparisons, elapsed_ms)."""
    t0 = time.perf_counter()
    matched: list[Any] = []
    comparisons = 0
    for item in items:
        comparisons += 1
        if key_fn(item) == target:
            matched.append(item)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return matched, comparisons, elapsed_ms


def linear_search_exact(
    items: list[Any],
    key_fn: Callable[[Any], Any],
    target: Any,
) -> tuple[Any | None, int, float]:
    """Sequential scan for unique keys that stops immediately upon match."""
    t0 = time.perf_counter()
    comparisons = 0
    for item in items:
        comparisons += 1
        if key_fn(item) == target:
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
            return item, comparisons, elapsed_ms
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return None, comparisons, elapsed_ms


def binary_search_exact(
    sorted_items: list[Any],
    key_fn: Callable[[Any], Any],
    target: Any,
) -> tuple[Any | None, int, float]:
    """Hand-written binary search on ascending sorted_items."""
    t0 = time.perf_counter()
    lo = 0
    hi = len(sorted_items) - 1
    comparisons = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        mid_val = key_fn(sorted_items[mid])
        comparisons += 1
        if mid_val == target:
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
            return sorted_items[mid], comparisons, elapsed_ms
        if mid_val < target:
            lo = mid + 1
        else:
            hi = mid - 1
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return None, comparisons, elapsed_ms


def _lower_bound(sorted_items: list[Any], key_fn: Callable[[Any], Any], target: Any) -> tuple[int, int]:
    lo = 0
    hi = len(sorted_items)
    comparisons = 0
    while lo < hi:
        mid = (lo + hi) // 2
        comparisons += 1
        if key_fn(sorted_items[mid]) < target:
            lo = mid + 1
        else:
            hi = mid
    return lo, comparisons


def _upper_bound(sorted_items: list[Any], key_fn: Callable[[Any], Any], target: Any) -> tuple[int, int]:
    lo = 0
    hi = len(sorted_items)
    comparisons = 0
    while lo < hi:
        mid = (lo + hi) // 2
        comparisons += 1
        if key_fn(sorted_items[mid]) <= target:
            lo = mid + 1
        else:
            hi = mid
    return lo, comparisons


def binary_search_range(
    sorted_items: list[Any],
    key_fn: Callable[[Any], Any],
    low: Any,
    high: Any,
) -> tuple[list[Any], int, float]:
    """Hand-written lower_bound + upper_bound range search for [low, high]."""
    t0 = time.perf_counter()
    if low > high or not sorted_items:
        return [], 0, 0.0
    left_idx, cmp_l = _lower_bound(sorted_items, key_fn, low)
    right_idx, cmp_r = _upper_bound(sorted_items, key_fn, high)
    matched = sorted_items[left_idx:right_idx] if left_idx < right_idx else []
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return matched, cmp_l + cmp_r, elapsed_ms


def hash_exact_search(hash_table: HashTable, key: str) -> tuple[bool, Any, int, float]:
    """O(1) average exact lookup via hand-written HashTable."""
    t0 = time.perf_counter()
    found, value, comparisons = hash_table.get_with_metrics(key)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return found, value, comparisons, elapsed_ms
