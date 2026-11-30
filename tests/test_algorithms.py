"""Unit tests for hand-written sorting, searching, string matching, and benchmark algorithms."""

import random

from core.algorithms.benchmark import (
    run_exact_search_benchmark,
    run_fuzzy_search_benchmark,
    run_sort_benchmark,
)
from core.algorithms.searching import (
    binary_search_exact,
    binary_search_range,
    linear_search,
    linear_search_exact,
)
from core.algorithms.sorting import (
    bubble_sort,
    heap_sort,
    insertion_sort,
    merge_sort,
    quick_sort,
)
from core.algorithms.string_matching import kmp_build_lps, kmp_search, naive_search


def test_all_five_sorting_algorithms_and_stability():
    rng = random.Random(42)
    items = [{"id": i, "gpa": round(rng.uniform(1.0, 4.0), 1), "score": rng.randint(50, 100)} for i in range(180)]
    specs = [(lambda x: x["gpa"], True), (lambda x: x["score"], False)]
    expected = sorted(items, key=lambda x: (-x["gpa"], x["score"]))

    for fn in (quick_sort, merge_sort, heap_sort, insertion_sort, bubble_sort):
        res = fn(list(items), specs)
        assert [(x["gpa"], x["score"]) for x in res.items] == [(x["gpa"], x["score"]) for x in expected]
        assert res.comparisons > 0

    # Stability check for MergeSort on single key
    tied = [{"id": i, "k": i % 4} for i in range(40)]
    stable_res = merge_sort(tied, [(lambda x: x["k"], False)])
    for bucket in range(4):
        ids_in_bucket = [x["id"] for x in stable_res.items if x["k"] == bucket]
        assert ids_in_bucket == sorted(ids_in_bucket)


def test_quick_sort_handles_massive_duplicate_keys_without_recursion_error():
    heavy_dups = [{"id": i, "sev": 0 if i % 10 else 1} for i in range(2500)]
    res = quick_sort(heavy_dups, [(lambda x: x["sev"], True), (lambda x: x["id"], False)])
    assert len(res.items) == 2500
    assert res.items[0]["sev"] == 1
    assert res.items[-1]["sev"] == 0


def test_binary_search_exact_and_range_and_linear():
    records = [{"id": f"S{i:03d}", "gpa": round(1.5 + i * 0.1, 2)} for i in range(20)]
    found, cmp_b, _ = binary_search_exact(records, lambda r: r["id"], "S012")
    assert found is not None and found["id"] == "S012"
    assert cmp_b <= 6

    lin_hits, cmp_l, _ = linear_search(records, lambda r: r["id"], "S012")
    assert len(lin_hits) == 1 and cmp_l == 20

    r_hits, _, _ = binary_search_range(records, lambda r: r["gpa"], 2.0, 2.5)
    assert all(2.0 <= item["gpa"] <= 2.5 for item in r_hits)
    assert len(r_hits) == 6


def test_kmp_and_naive_string_matching():
    lps, _ = kmp_build_lps("ababcabaa")
    assert lps == [0, 0, 1, 2, 0, 1, 2, 3, 1]

    text = "张伟 蓝桥杯全国算法竞赛 算法设计"
    pos_kmp, cmp_kmp = kmp_search(text, "算法")
    pos_naive, cmp_naive = naive_search(text, "算法")
    assert pos_kmp == pos_naive == [8, 13]
    assert cmp_kmp > 0 and cmp_naive > 0


def test_benchmark_runners():
    s_res = run_sort_benchmark(200)
    assert s_res["scale"] == 200
    assert len(s_res["results"]) == 5

    e_res = run_exact_search_benchmark(200, queries=60)
    assert len(e_res["results"]) == 3

    f_res = run_fuzzy_search_benchmark(200, keyword="算法")
    assert len(f_res["results"]) == 3
    assert all(r["hits"] > 0 for r in f_res["results"])

    # Exact linear search early-exit verification: 90% hits should average well under 0.75 * N
    e_1000 = run_exact_search_benchmark(1000, queries=250)
    lin_entry = next(r for r in e_1000["results"] if r["algorithm"] == "linear")
    assert 350 < lin_entry["avg_comparisons"] < 750

    # KMP reused LPS beats naive on repetitive prefix pattern
    lps, _ = kmp_build_lps("aaaaab")
    rep_text = "aaaaaaaaaac " * 20 + "aaaaab"
    pos_n, cmp_n = naive_search(rep_text, "aaaaab")
    pos_k, cmp_k = kmp_search(rep_text, "aaaaab", lps=lps)
    assert pos_n == pos_k
    assert cmp_k < cmp_n

    # Fuzzy search full suffix match + honest Trie step count
    f_ac = run_fuzzy_search_benchmark(120, keyword="ac")
    hits_set = {r["hits"] for r in f_ac["results"]}
    assert hits_set == {120}
    trie_entry = next(r for r in f_ac["results"] if r["algorithm"] == "trie")
    assert trie_entry["comparisons"] >= 120


def test_fuzzy_benchmark_matches_substrings_in_a_fixed_corpus():
    cases = [
        ("数据结构与算法基础 国家奖学金", 17),
        ("cs101 aaaaab", 25),
        ("数据结构与算法基础 校级三好学生", 0),
        ("不存在", 0),
    ]
    for keyword, hits in cases:
        report = run_fuzzy_search_benchmark(100, keyword=keyword)
        assert [row["hits"] for row in report["results"]] == [hits] * 3, keyword
