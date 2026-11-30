"""Hand-written sorting algorithms with multi-key support and telemetry counters."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

KeySpec = tuple[Callable[[Any], Any], bool]


@dataclass
class SortResult:
    """Result wrapper containing sorted items and algorithm instrumentation."""

    items: list[Any]
    algorithm: str
    algorithm_label: str
    comparisons: int
    swaps: int
    elapsed_ms: float
    stable: bool
    time_complexity: str
    space_complexity: str

    def metrics(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "algorithm_label": self.algorithm_label,
            "count": len(self.items),
            "comparisons": self.comparisons,
            "swaps": self.swaps,
            "elapsed_ms": self.elapsed_ms,
            "stable": self.stable,
            "time_complexity": self.time_complexity,
            "space_complexity": self.space_complexity,
        }


def _normalize_specs(key_specs: list[KeySpec] | None) -> list[KeySpec]:
    if not key_specs:
        return [(lambda x: x, False)]
    return key_specs


def _prepare_entries(records: list[Any], key_specs: list[KeySpec]) -> tuple[list[tuple[list[Any], Any]], list[bool]]:
    reverses = [rev for _, rev in key_specs]
    entries: list[tuple[list[Any], Any]] = []
    for item in records:
        keys = [fn(item) for fn, _ in key_specs]
        entries.append((keys, item))
    return entries, reverses


def _compare_keys(keys_a: list[Any], keys_b: list[Any], reverses: list[bool]) -> int:
    """Compare two extracted key lists; returns -1, 0, or 1."""
    for idx in range(len(reverses)):
        va = keys_a[idx]
        vb = keys_b[idx]
        if va == vb:
            continue
        if reverses[idx]:
            return -1 if va > vb else 1
        return -1 if va < vb else 1
    return 0


def quick_sort(records: list[Any], key_specs: list[KeySpec] | None = None) -> SortResult:
    """Iterative 3-way QuickSort with median-of-three pivot selection."""
    specs = _normalize_specs(key_specs)
    entries, reverses = _prepare_entries(records, specs)
    n = len(entries)
    comparisons = 0
    swaps = 0
    t0 = time.perf_counter()

    if n > 1:
        stack: list[tuple[int, int]] = [(0, n - 1)]
        while stack:
            lo, hi = stack.pop()
            if lo >= hi:
                continue
            # Small subarray optimization: insertion sort avoids 3-way overhead on tiny partitions
            if hi - lo <= 12:
                for p in range(lo + 1, hi + 1):
                    curr = entries[p]
                    curr_k = curr[0]
                    q = p - 1
                    while q >= lo:
                        comparisons += 1
                        if _compare_keys(entries[q][0], curr_k, reverses) > 0:
                            entries[q + 1] = entries[q]
                            swaps += 1
                            q -= 1
                        else:
                            break
                    entries[q + 1] = curr
                continue

            # Median-of-three pivot selection
            mid = (lo + hi) // 2
            comparisons += 1
            if _compare_keys(entries[mid][0], entries[lo][0], reverses) < 0:
                entries[lo], entries[mid] = entries[mid], entries[lo]
                swaps += 1
            comparisons += 1
            if _compare_keys(entries[hi][0], entries[lo][0], reverses) < 0:
                entries[lo], entries[hi] = entries[hi], entries[lo]
                swaps += 1
            comparisons += 1
            if _compare_keys(entries[hi][0], entries[mid][0], reverses) < 0:
                entries[mid], entries[hi] = entries[hi], entries[mid]
                swaps += 1

            pivot_keys = entries[mid][0]
            # 3-way Dutch National Flag partition: [lo..lt-1] < pivot, [lt..gt] == pivot, [gt+1..hi] > pivot
            lt = lo
            i = lo
            gt = hi
            while i <= gt:
                comparisons += 1
                cmp_res = _compare_keys(entries[i][0], pivot_keys, reverses)
                if cmp_res < 0:
                    if i != lt:
                        entries[lt], entries[i] = entries[i], entries[lt]
                        swaps += 1
                    lt += 1
                    i += 1
                elif cmp_res > 0:
                    if i != gt:
                        entries[i], entries[gt] = entries[gt], entries[i]
                        swaps += 1
                    gt -= 1
                else:
                    i += 1

            # Push larger partition first to bound stack depth at O(log n)
            left_len = lt - lo
            right_len = hi - gt
            if left_len > right_len:
                if lo < lt - 1:
                    stack.append((lo, lt - 1))
                if gt + 1 < hi:
                    stack.append((gt + 1, hi))
            else:
                if gt + 1 < hi:
                    stack.append((gt + 1, hi))
                if lo < lt - 1:
                    stack.append((lo, lt - 1))

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return SortResult(
        items=[item for _, item in entries],
        algorithm="quick",
        algorithm_label="快速排序 (Iterative 3-Way QuickSort)",
        comparisons=comparisons,
        swaps=swaps,
        elapsed_ms=elapsed_ms,
        stable=False,
        time_complexity="O(n log n) 平均 / O(n²) 最坏",
        space_complexity="O(log n)",
    )


def merge_sort(records: list[Any], key_specs: list[KeySpec] | None = None) -> SortResult:
    """Stable bottom-up ping-pong MergeSort avoiding per-pass copy-back overhead."""
    specs = _normalize_specs(key_specs)
    entries, reverses = _prepare_entries(records, specs)
    n = len(entries)
    comparisons = 0
    moves = 0
    t0 = time.perf_counter()

    src: list[Any] = entries
    if n > 1:
        dst: list[Any] = [None] * n
        width = 1
        while width < n:
            lo = 0
            step = 2 * width
            while lo < n:
                mid = min(lo + width, n)
                hi = min(lo + step, n)
                if mid >= hi:
                    for idx in range(lo, hi):
                        dst[idx] = src[idx]
                        moves += 1
                else:
                    i = lo
                    j = mid
                    k = lo
                    while i < mid and j < hi:
                        comparisons += 1
                        if _compare_keys(src[i][0], src[j][0], reverses) <= 0:
                            dst[k] = src[i]
                            i += 1
                        else:
                            dst[k] = src[j]
                            j += 1
                        moves += 1
                        k += 1
                    while i < mid:
                        dst[k] = src[i]
                        i += 1
                        k += 1
                        moves += 1
                    while j < hi:
                        dst[k] = src[j]
                        j += 1
                        k += 1
                        moves += 1
                lo += step
            src, dst = dst, src
            width = step

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return SortResult(
        items=[item for _, item in src],
        algorithm="merge",
        algorithm_label="归并排序 (Stable MergeSort)",
        comparisons=comparisons,
        swaps=moves,
        elapsed_ms=elapsed_ms,
        stable=True,
        time_complexity="O(n log n)",
        space_complexity="O(n)",
    )


def heap_sort(records: list[Any], key_specs: list[KeySpec] | None = None) -> SortResult:
    """In-place HeapSort using max-heap sift-down."""
    specs = _normalize_specs(key_specs)
    entries, reverses = _prepare_entries(records, specs)
    n = len(entries)
    comparisons = 0
    swaps = 0
    t0 = time.perf_counter()

    def sift_down(start: int, end: int) -> None:
        nonlocal comparisons, swaps
        root = start
        while True:
            child = 2 * root + 1
            if child > end:
                break
            if child + 1 <= end:
                comparisons += 1
                if _compare_keys(entries[child][0], entries[child + 1][0], reverses) < 0:
                    child += 1
            comparisons += 1
            if _compare_keys(entries[root][0], entries[child][0], reverses) < 0:
                entries[root], entries[child] = entries[child], entries[root]
                swaps += 1
                root = child
            else:
                break

    if n > 1:
        for start in range((n - 2) // 2, -1, -1):
            sift_down(start, n - 1)
        for end in range(n - 1, 0, -1):
            entries[0], entries[end] = entries[end], entries[0]
            swaps += 1
            sift_down(0, end - 1)

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return SortResult(
        items=[item for _, item in entries],
        algorithm="heap",
        algorithm_label="堆排序 (In-Place HeapSort)",
        comparisons=comparisons,
        swaps=swaps,
        elapsed_ms=elapsed_ms,
        stable=False,
        time_complexity="O(n log n)",
        space_complexity="O(1)",
    )


def insertion_sort(records: list[Any], key_specs: list[KeySpec] | None = None) -> SortResult:
    """Stable InsertionSort as O(n^2) baseline."""
    specs = _normalize_specs(key_specs)
    entries, reverses = _prepare_entries(records, specs)
    n = len(entries)
    comparisons = 0
    swaps = 0
    t0 = time.perf_counter()

    for i in range(1, n):
        curr = entries[i]
        j = i - 1
        while j >= 0:
            comparisons += 1
            if _compare_keys(entries[j][0], curr[0], reverses) > 0:
                entries[j + 1] = entries[j]
                swaps += 1
                j -= 1
            else:
                break
        entries[j + 1] = curr

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return SortResult(
        items=[item for _, item in entries],
        algorithm="insertion",
        algorithm_label="插入排序 (InsertionSort)",
        comparisons=comparisons,
        swaps=swaps,
        elapsed_ms=elapsed_ms,
        stable=True,
        time_complexity="O(n²) 最坏 / O(n) 最好",
        space_complexity="O(1)",
    )


def bubble_sort(records: list[Any], key_specs: list[KeySpec] | None = None) -> SortResult:
    """Stable BubbleSort with early-exit flag as O(n^2) baseline."""
    specs = _normalize_specs(key_specs)
    entries, reverses = _prepare_entries(records, specs)
    n = len(entries)
    comparisons = 0
    swaps = 0
    t0 = time.perf_counter()

    for i in range(n - 1):
        swapped = False
        for j in range(0, n - 1 - i):
            comparisons += 1
            if _compare_keys(entries[j][0], entries[j + 1][0], reverses) > 0:
                entries[j], entries[j + 1] = entries[j + 1], entries[j]
                swaps += 1
                swapped = True
        if not swapped:
            break

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
    return SortResult(
        items=[item for _, item in entries],
        algorithm="bubble",
        algorithm_label="冒泡排序 (BubbleSort)",
        comparisons=comparisons,
        swaps=swaps,
        elapsed_ms=elapsed_ms,
        stable=True,
        time_complexity="O(n²)",
        space_complexity="O(1)",
    )


def sort_records(
    records: list[Any],
    key_specs: list[KeySpec] | None = None,
    algorithm: str = "merge",
) -> SortResult:
    """Dispatch sorting to the selected hand-written algorithm."""
    algo = (algorithm or "merge").strip().lower()
    if algo == "quick":
        return quick_sort(records, key_specs)
    if algo == "heap":
        return heap_sort(records, key_specs)
    if algo == "insertion":
        return insertion_sort(records, key_specs)
    if algo == "bubble":
        return bubble_sort(records, key_specs)
    return merge_sort(records, key_specs)
