"""Hand-written string matching algorithms: Naive and KMP."""

from __future__ import annotations


def naive_search(
    text: str,
    pattern: str,
    case_sensitive: bool = False,
) -> tuple[list[int], int]:
    """Brute-force substring matching returning (start_indices, char_comparisons)."""
    if not pattern or not text:
        return [], 0
    src = text if case_sensitive else text.lower()
    pat = pattern if case_sensitive else pattern.lower()
    n = len(src)
    m = len(pat)
    if m > n:
        return [], 0

    positions: list[int] = []
    comparisons = 0
    for i in range(n - m + 1):
        matched = True
        for j in range(m):
            comparisons += 1
            if src[i + j] != pat[j]:
                matched = False
                break
        if matched:
            positions.append(i)
    return positions, comparisons


def kmp_build_lps(pattern: str) -> tuple[list[int], int]:
    """Build Longest Prefix-Suffix (LPS / next) table for KMP."""
    m = len(pattern)
    if m == 0:
        return [], 0
    lps = [0] * m
    length = 0
    i = 1
    comparisons = 0
    while i < m:
        comparisons += 1
        if pattern[i] == pattern[length]:
            length += 1
            lps[i] = length
            i += 1
        elif length != 0:
            length = lps[length - 1]
        else:
            lps[i] = 0
            i += 1
    return lps, comparisons


def kmp_search(
    text: str,
    pattern: str,
    case_sensitive: bool = False,
    lps: list[int] | None = None,
) -> tuple[list[int], int]:
    """Knuth-Morris-Pratt linear-time substring matching returning (start_indices, char_comparisons)."""
    if not pattern or not text:
        return [], 0
    src = text if case_sensitive else text.lower()
    pat = pattern if case_sensitive else pattern.lower()
    n = len(src)
    m = len(pat)
    if m > n:
        return [], 0

    if lps is None:
        lps, prep_cmp = kmp_build_lps(pat)
    else:
        prep_cmp = 0

    positions: list[int] = []
    comparisons = prep_cmp
    i = 0
    j = 0
    while n - i >= m - j:
        comparisons += 1
        if src[i] == pat[j]:
            i += 1
            j += 1
            if j == m:
                positions.append(i - j)
                j = lps[j - 1]
        else:
            if j != 0:
                j = lps[j - 1]
            else:
                i += 1
    return positions, comparisons
