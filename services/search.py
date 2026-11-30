"""检索参数来自 Flask，命中记录与算法统计一起返回给页面。"""

from __future__ import annotations

from time import perf_counter
from typing import TYPE_CHECKING, Any

from core.algorithms.searching import binary_search_range, hash_exact_search
from core.algorithms.string_matching import kmp_build_lps, kmp_search

if TYPE_CHECKING:
    from services.teaching_service import TeachingService


def search_records(
    service: TeachingService,
    mode: str,
    target: str,
    query: str,
    min_gpa: float | None,
    max_gpa: float | None,
    course_id: str | None,
    min_severity: int | None,
) -> dict[str, Any]:
    """使用服务持有的索引查询，三个分支都返回网页使用的结果结构。"""
    mode = (mode or "fuzzy").strip().lower()
    target = (target or "all").strip().lower()
    query = (query or "").strip()
    if mode == "exact":
        return _search_exact(service, target, query)
    if mode == "range":
        return _search_range(service, min_gpa, max_gpa, course_id, min_severity)
    return _search_fuzzy(service, target, query, course_id, min_severity)


def _search_exact(service: TeachingService, target: str, query: str) -> dict[str, Any]:
    """先按编号查哈希桶。没有编号命中时，查 Trie 并核对完整姓名。"""
    start = perf_counter()
    hits = []
    comparisons = 0
    if query:
        key = query.upper()
        tables = (
            ("student", service.student_table, "学号 (HashTable O(1))"),
            ("teacher", service.teacher_table, "工号 (HashTable O(1))"),
            ("course", service.course_table, "课程号 (HashTable O(1))"),
        )
        for kind, table, label in tables:
            if target not in ("all", kind):
                continue
            found, record, probes, _ = hash_exact_search(table, key)
            comparisons += probes
            if found and record:
                hits.append(_hit(service, kind, record, label))

        if not hits:
            name_hits, trie_steps = _search_names(service, target, query)
            hits.extend(name_hits)
            comparisons += trie_steps
    return _response("exact", query, hits, "HashTable O(1) 链地址法精确检索",
                     comparisons, round((perf_counter() - start) * 1000, 4))


def _search_names(service: TeachingService, target: str, query: str) -> tuple[list[dict[str, Any]], int]:
    record_ids, trie_steps = service.search_trie.search_exact(query)
    hits = []
    name = query.lower()
    for record_id in record_ids:
        if record_id.startswith("S") and target in ("all", "student"):
            student = service.student_table.get(record_id)
            if student and student["name"].lower() == name:
                hits.append(_hit(service, "student", student, "姓名精确命中"))
        elif record_id.startswith("T") and target in ("all", "teacher"):
            teacher = service.teacher_table.get(record_id)
            if teacher and teacher["name"].lower() == name:
                hits.append(_hit(service, "teacher", teacher, "教师姓名精确命中"))
    return hits, trie_steps


def _search_range(
    service: TeachingService, min_gpa: float | None, max_gpa: float | None,
    course_id: str | None, min_severity: int | None,
) -> dict[str, Any]:
    """命中 GPA 升序缓存执行 O(log n) 二分边界查找，再按页面需要倒序输出。"""
    low = 0.0 if min_gpa is None else float(min_gpa)
    high = 4.0 if max_gpa is None else float(max_gpa)

    def gpa_key(student):
        return student.get("gpa", 0.0)

    ordered_students = service.get_students_sorted_by_gpa()
    matched, comparisons, lookup_ms = binary_search_range(ordered_students, gpa_key, low, high)
    label = f"GPA ∈ [{low:.2f}, {high:.2f}]"
    courses_by_id = {c["course_id"]: c for c in service.course_table.values()}
    hits = [
        _hit(service, "student", student, label, courses_by_id=courses_by_id)
        for student in reversed(matched)
        if _student_matches(student, course_id, min_severity)
    ]
    return _response("range", f"GPA [{low:.2f}, {high:.2f}]", hits,
                     "有序索引缓存 + 二分下界/上界区间查找 (O(log n))", comparisons, lookup_ms)


def _search_fuzzy(
    service: TeachingService, target: str, query: str,
    course_id: str | None, min_severity: int | None,
) -> dict[str, Any]:
    """Trie 找候选编号，KMP（复用单次 LPS）在原版摘要里核对内容并记录起始位置。"""
    start = perf_counter()
    hits = []
    comparisons = 0
    if query:
        record_ids, comparisons = service.search_trie.search_prefix(query, limit=250)
        lps, prep_cmp = kmp_build_lps(query.lower())
        comparisons += prep_cmp
        courses_by_id = {c["course_id"]: c for c in service.course_table.values()}
        # 保留候选出现的顺序，同一条记录只验证一次。
        for record_id in dict.fromkeys(record_ids):
            candidate = _fuzzy_candidate(service, record_id, target, course_id, min_severity)
            if candidate is None:
                continue
            kind, record, summary = candidate
            positions, char_comparisons = kmp_search(summary, query, lps=lps)
            comparisons += char_comparisons
            if positions:
                hits.append(_hit(service, kind, record, "Trie+KMP 模糊命中",
                                 courses_by_id=courses_by_id,
                                 highlight_query=query, match_positions=positions))
    return _response("fuzzy", query, hits, "Trie 前缀索引 + KMP 模式匹配",
                     comparisons, round((perf_counter() - start) * 1000, 4))


def _fuzzy_candidate(
    service: TeachingService, record_id: str, target: str,
    course_id: str | None, min_severity: int | None,
) -> tuple[str, dict[str, Any], str] | None:
    """按编号取回实体，把允许参与模糊匹配的字段拼成摘要。"""
    if record_id.startswith("S") and target in ("all", "student"):
        student = service.student_table.get(record_id)
        if not student or not _student_matches(student, course_id, min_severity):
            return None
        achievements = " ".join(
            entry.get("title", "") + entry.get("level", "") for entry in student.get("achievements", [])
        )
        misconduct = " ".join(
            entry.get("description", "") + entry.get("severity_label", "")
            for entry in student.get("misconduct_records", [])
        )
        summary = " | ".join((student["student_id"], student["name"], student.get("class_name", ""),
                              achievements, misconduct))
        return "student", student, summary
    if record_id.startswith("T") and target in ("all", "teacher"):
        teacher = service.teacher_table.get(record_id)
        if not teacher or (course_id and course_id not in teacher.get("course_ids", [])):
            return None
        courses = " ".join(teacher.get("course_ids", []))
        summary = f"{teacher['teacher_id']} {teacher['name']} {teacher.get('title', '')} {courses}"
        return "teacher", teacher, summary
    if target in ("all", "course"):
        course = service.course_table.get(record_id)
        if course:
            summary = f"{course['course_id']} {course['name']} {course.get('description', '')}"
            return "course", course, summary
    return None


def _student_matches(student: dict[str, Any], course_id: str | None, min_severity: int | None) -> bool:
    if course_id and not any(entry["course_id"] == course_id for entry in student.get("enrollments", [])):
        return False
    return min_severity is None or student.get("max_misconduct_severity", 0) >= min_severity


def _hit(
    service: TeachingService,
    kind: str,
    record: dict[str, Any],
    label: str,
    courses_by_id: dict[str, dict[str, Any]] | None = None,
    **details: Any,
) -> dict[str, Any]:
    # 只有已命中的记录需要补齐课程名和师生关系，供页面显示。
    if kind == "student":
        record = service._enrich_student(record, courses_by_id=courses_by_id)
    elif kind == "teacher":
        record = service._enrich_teacher(record)
    return {"entity_type": kind, "matched_field": label, "record": record, **details}


def _response(
    mode: str,
    query: str,
    hits: list[dict[str, Any]],
    algorithm: str,
    comparisons: int,
    elapsed_ms: float,
) -> dict[str, Any]:
    return {
        "mode": mode,
        "query": query,
        "results": hits,
        "metrics": {
            "algorithm": algorithm,
            "comparisons": comparisons,
            "elapsed_ms": elapsed_ms,
            "hit_count": len(hits),
        },
    }
