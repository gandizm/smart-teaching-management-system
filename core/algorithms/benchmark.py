"""Algorithm performance benchmark lab engine."""

from __future__ import annotations

import time
import random
from typing import Any

from core.algorithms.searching import binary_search_exact, hash_exact_search, linear_search_exact
from core.algorithms.sorting import (
    bubble_sort,
    heap_sort,
    insertion_sort,
    merge_sort,
    quick_sort,
)
from core.algorithms.string_matching import kmp_build_lps, kmp_search, naive_search
from core.data_structures.hash_table import HashTable
from core.data_structures.trie import Trie


def _generate_sort_samples(scale: int, seed: int = 2026) -> list[dict[str, Any]]:
    rng = random.Random(seed + scale)
    samples: list[dict[str, Any]] = []
    for idx in range(scale):
        samples.append(
            {
                "student_id": f"S{20240000 + idx}",
                "gpa": round(rng.uniform(1.2, 4.0), 2),
                "avg_score": round(rng.uniform(48.0, 99.0), 1),
                "misconduct_severity": rng.choices([0, 1, 2, 3], weights=[82, 10, 5, 3])[0],
            }
        )
    return samples


def run_sort_benchmark(scale: int = 1000) -> dict[str, Any]:
    """Run QuickSort, MergeSort, HeapSort, InsertionSort, and BubbleSort on identical inputs."""
    n = max(50, min(int(scale), 10000))
    samples = _generate_sort_samples(n)
    key_specs = [(lambda r: r["gpa"], True), (lambda r: r["avg_score"], True)]

    runners = [
        ("quick", quick_sort),
        ("merge", merge_sort),
        ("heap", heap_sort),
    ]
    if n <= 3000:
        runners.append(("insertion", insertion_sort))
    if n <= 1500:
        runners.append(("bubble", bubble_sort))

    results: list[dict[str, Any]] = []
    repeat = 3 if n <= 500 else 1
    for algo_name, fn in runners:
        rounds = repeat if algo_name in ("quick", "merge", "heap") else 1
        res = fn(list(samples), key_specs)
        total_ms = res.elapsed_ms
        for _ in range(rounds - 1):
            extra = fn(list(samples), key_specs)
            total_ms += extra.elapsed_ms
        avg_ms = round(total_ms / rounds, 4)
        results.append(
            {
                "algorithm": res.algorithm,
                "label": res.algorithm_label,
                "elapsed_ms": avg_ms,
                "comparisons": res.comparisons,
                "swaps": res.swaps,
                "stable": res.stable,
                "time_complexity": res.time_complexity,
                "space_complexity": res.space_complexity,
                "skipped": False,
            }
        )

    if n > 3000:
        results.append(
            {
                "algorithm": "insertion",
                "label": "插入排序 (InsertionSort)",
                "elapsed_ms": None,
                "comparisons": None,
                "swaps": None,
                "stable": True,
                "time_complexity": "O(n²)",
                "space_complexity": "O(1)",
                "skipped": True,
                "note": f"规模 {n} 超过 O(n²) 安全阈值(3000)，已跳过以保护响应速度",
            }
        )
    if n > 1500:
        results.append(
            {
                "algorithm": "bubble",
                "label": "冒泡排序 (BubbleSort)",
                "elapsed_ms": None,
                "comparisons": None,
                "swaps": None,
                "stable": True,
                "time_complexity": "O(n²)",
                "space_complexity": "O(1)",
                "skipped": True,
                "note": f"规模 {n} 超过冒泡排序安全阈值(1500)，已跳过以保护响应速度",
            }
        )

    return {
        "benchmark_type": "sort",
        "scale": n,
        "target_description": f"对 {n} 条仿真学生记录按 (GPA 降序, 均分降序) 复合排序",
        "results": results,
    }


def run_exact_search_benchmark(scale: int = 1000, queries: int = 250) -> dict[str, Any]:
    """Compare LinearSearch O(n), BinarySearch O(log n), and HashTable O(1)."""
    n = max(50, min(int(scale), 10000))
    q_count = max(50, min(int(queries), 500))
    rng = random.Random(2026 + n)

    records = [{"id": f"S{20240000 + i}", "score": round(rng.uniform(55, 99), 1)} for i in range(n)]
    unsorted_records = list(records)
    rng.shuffle(unsorted_records)

    t_sort0 = time.perf_counter()
    sorted_records = merge_sort(records, [(lambda r: r["id"], False)]).items
    sort_build_ms = round((time.perf_counter() - t_sort0) * 1000, 4)

    t_hash0 = time.perf_counter()
    table = HashTable(max(16, n // 4))
    for r in records:
        table.put(r["id"], r)
    hash_build_ms = round((time.perf_counter() - t_hash0) * 1000, 4)

    query_ids: list[str] = []
    for idx in range(q_count):
        if idx % 10 == 0:
            query_ids.append(f"S9999{idx:04d}")
        else:
            query_ids.append(records[rng.randrange(0, n)]["id"])

    # Linear exact search (stops on unique ID hit)
    t0 = time.perf_counter()
    lin_cmp_total = 0
    for q in query_ids:
        _, cmp_c, _ = linear_search_exact(unsorted_records, lambda r: r["id"], q)
        lin_cmp_total += cmp_c
    lin_ms = round((time.perf_counter() - t0) * 1000, 4)

    # Binary search
    t0 = time.perf_counter()
    bin_cmp_total = 0
    for q in query_ids:
        _, cmp_c, _ = binary_search_exact(sorted_records, lambda r: r["id"], q)
        bin_cmp_total += cmp_c
    bin_ms = round((time.perf_counter() - t0) * 1000, 4)

    # Hash table lookup
    t0 = time.perf_counter()
    hash_cmp_total = 0
    for q in query_ids:
        _, _, cmp_c, _ = hash_exact_search(table, q)
        hash_cmp_total += cmp_c
    hash_ms = round((time.perf_counter() - t0) * 1000, 4)

    return {
        "benchmark_type": "exact_search",
        "scale": n,
        "queries": q_count,
        "target_description": f"在 {n} 条学生档案中执行 {q_count} 次学号精确查找（含 10% 未命中样本）",
        "hash_stats": table.stats(),
        "results": [
            {
                "algorithm": "linear",
                "label": "顺序查找 (LinearSearch)",
                "total_ms": lin_ms,
                "build_ms": 0.0,
                "avg_us": round((lin_ms * 1000) / q_count, 3),
                "avg_comparisons": round(lin_cmp_total / q_count, 2),
                "time_complexity": "O(n)",
            },
            {
                "algorithm": "binary",
                "label": "二分查找 (BinarySearch)",
                "total_ms": bin_ms,
                "build_ms": sort_build_ms,
                "avg_us": round((bin_ms * 1000) / q_count, 3),
                "avg_comparisons": round(bin_cmp_total / q_count, 2),
                "time_complexity": "O(log n)",
            },
            {
                "algorithm": "hash",
                "label": "手写哈希表 (HashTable)",
                "total_ms": hash_ms,
                "build_ms": hash_build_ms,
                "avg_us": round((hash_ms * 1000) / q_count, 3),
                "avg_comparisons": round(hash_cmp_total / q_count, 2),
                "time_complexity": "O(1) 平均",
            },
        ],
    }


def run_fuzzy_search_benchmark(scale: int = 1000, keyword: str = "算法") -> dict[str, Any]:
    """Compare substring scans with Trie lookup on a fixed corpus."""
    n = max(50, min(int(scale), 10000))
    kw = (keyword or "算法").strip()

    templates = [
        "张伟 数据结构与算法基础 国家奖学金 蓝桥杯省一等奖",
        "李敏 计算机组成原理 校级三好学生 数学建模竞赛",
        "王强 操作系统 实验优秀 学术交流论坛汇报",
        "刘洋 计算机网络 旷课记录处理 算法竞赛集训队",
        "陈晨 算法设计与分析 ACM区域赛银牌 学术论文发表",
        "赵雪 人工智能导论 国家励志奖学金 创新创业大赛",
    ]
    corpus: dict[str, str] = {}
    for i in range(n):
        rid = f"S{20240000 + i}"
        base = templates[i % len(templates)]
        corpus[rid] = f"{rid} {base} 课程编号CS{101 + (i % 4)} aaaaabaaaaac"

    t_trie_build0 = time.perf_counter()
    trie = Trie()
    for rid, text in corpus.items():
        for token in text.split():
            trie.insert_with_suffixes(token, rid, max_suffixes=None)
    trie_build_ms = round((time.perf_counter() - t_trie_build0) * 1000, 4)

    # Naive full-corpus scan
    t0 = time.perf_counter()
    naive_cmp = 0
    naive_hits = 0
    for text in corpus.values():
        pos, cmp_c = naive_search(text, kw)
        naive_cmp += cmp_c
        if pos:
            naive_hits += 1
    naive_ms = round((time.perf_counter() - t0) * 1000, 4)

    # KMP full-corpus scan (build LPS once, reuse across corpus)
    t_prep0 = time.perf_counter()
    lps, prep_cmp = kmp_build_lps(kw.lower())
    kmp_prep_ms = round((time.perf_counter() - t_prep0) * 1000, 4)

    t0 = time.perf_counter()
    kmp_cmp = prep_cmp
    kmp_hits = 0
    for text in corpus.values():
        pos, cmp_c = kmp_search(text, kw, lps=lps)
        kmp_cmp += cmp_c
        if pos:
            kmp_hits += 1
    kmp_ms = round((time.perf_counter() - t0) * 1000, 4)

    # A cross-word match must contain its first token. Use the index to narrow the scan.
    t0 = time.perf_counter()
    first_token = kw.split(maxsplit=1)[0] if kw else ""
    trie_ids, trie_steps = trie.search_prefix(first_token, limit=n)
    needs_verification = first_token != kw
    trie_hits = len(trie_ids)
    if needs_verification:
        trie_hits = 0
        for rid in trie_ids:
            positions, comparisons = naive_search(corpus[rid], kw)
            trie_steps += comparisons
            if positions:
                trie_hits += 1
    trie_ms = round((time.perf_counter() - t0) * 1000, 4)

    return {
        "benchmark_type": "fuzzy_search",
        "scale": n,
        "keyword": kw,
        "target_description": f"在 {n} 条档案文本中检索关键词“{kw}”",
        "trie_stats": trie.stats(),
        "results": [
            {
                "algorithm": "naive",
                "label": "朴素暴力匹配 (Naive Scan)",
                "elapsed_ms": naive_ms,
                "build_ms": 0.0,
                "comparisons": naive_cmp,
                "hits": naive_hits,
                "time_complexity": "O(N · m)",
            },
            {
                "algorithm": "kmp",
                "label": "KMP 模式匹配 (KMP Scan)",
                "elapsed_ms": kmp_ms,
                "build_ms": kmp_prep_ms,
                "comparisons": kmp_cmp,
                "hits": kmp_hits,
                "time_complexity": "O(N + m)",
            },
            {
                "algorithm": "trie",
                "label": "Trie 索引 + 子串验证" if needs_verification else "手写 Trie 前缀索引 (Trie Index)",
                "elapsed_ms": trie_ms,
                "build_ms": trie_build_ms,
                "comparisons": trie_steps,
                "hits": trie_hits,
                "time_complexity": "索引检索 + 候选扫描" if needs_verification else "O(m + k) 索引检索",
            },
        ],
    }
