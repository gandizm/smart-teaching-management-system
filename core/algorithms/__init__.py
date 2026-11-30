"""Hand-written core algorithms package."""

from core.algorithms.benchmark import (
    run_exact_search_benchmark,
    run_fuzzy_search_benchmark,
    run_sort_benchmark,
)
from core.algorithms.searching import (
    binary_search_exact,
    binary_search_range,
    hash_exact_search,
    linear_search,
    linear_search_exact,
)
from core.algorithms.sorting import (
    SortResult,
    bubble_sort,
    heap_sort,
    insertion_sort,
    merge_sort,
    quick_sort,
    sort_records,
)
from core.algorithms.string_matching import (
    kmp_build_lps,
    kmp_search,
    naive_search,
)

__all__ = [
    "SortResult",
    "quick_sort",
    "merge_sort",
    "heap_sort",
    "insertion_sort",
    "bubble_sort",
    "sort_records",
    "linear_search",
    "binary_search_exact",
    "binary_search_range",
    "hash_exact_search",
    "naive_search",
    "kmp_build_lps",
    "kmp_search",
    "run_sort_benchmark",
    "run_exact_search_benchmark",
    "run_fuzzy_search_benchmark",
]
