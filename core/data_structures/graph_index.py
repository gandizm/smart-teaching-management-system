"""Hand-written adjacency-list relationship index built on HashTable."""

from __future__ import annotations

from typing import Any

from core.data_structures.hash_table import HashTable


class _AdjNode:
    """Linked list node for adjacency entries."""

    __slots__ = ("target_id", "next")

    def __init__(self, target_id: str, next_node: _AdjNode | None = None) -> None:
        self.target_id = target_id
        self.next = next_node


class AdjacencyGraphIndex:
    """Maintains many-to-many Course <-> Teacher <-> Student graph edges."""

    def __init__(self) -> None:
        self._course_teachers = HashTable(16)
        self._teacher_courses = HashTable(32)
        self._course_students = HashTable(16)
        self._student_courses = HashTable(64)
        self._teacher_course_students = HashTable(64)
        self._student_course_teacher = HashTable(128)

    def clear(self) -> None:
        self._course_teachers.clear()
        self._teacher_courses.clear()
        self._course_students.clear()
        self._student_courses.clear()
        self._teacher_course_students.clear()
        self._student_course_teacher.clear()

    @staticmethod
    def _add_adj(table: HashTable, src: str, dst: str) -> bool:
        head: _AdjNode | None = table.get(src)
        curr = head
        while curr is not None:
            if curr.target_id == dst:
                return False
            curr = curr.next
        table.put(src, _AdjNode(dst, head))
        return True

    @staticmethod
    def _remove_adj(table: HashTable, src: str, dst: str) -> bool:
        head: _AdjNode | None = table.get(src)
        curr = head
        prev: _AdjNode | None = None
        while curr is not None:
            if curr.target_id == dst:
                if prev is None:
                    if curr.next is None:
                        table.delete(src)
                    else:
                        table.put(src, curr.next)
                else:
                    prev.next = curr.next
                return True
            prev = curr
            curr = curr.next
        return False

    @staticmethod
    def _list_adj(table: HashTable, src: str) -> list[str]:
        head: _AdjNode | None = table.get(src)
        items: list[str] = []
        curr = head
        while curr is not None:
            items.append(curr.target_id)
            curr = curr.next
        # Preserve insertion order by reversing prepend-order list
        left = 0
        right = len(items) - 1
        while left < right:
            items[left], items[right] = items[right], items[left]
            left += 1
            right -= 1
        return items

    def link_teacher_course(self, teacher_id: str, course_id: str) -> None:
        self._add_adj(self._course_teachers, course_id, teacher_id)
        self._add_adj(self._teacher_courses, teacher_id, course_id)

    def link_student_course(self, student_id: str, course_id: str, teacher_id: str | None = None) -> None:
        self._add_adj(self._course_students, course_id, student_id)
        self._add_adj(self._student_courses, student_id, course_id)
        if teacher_id:
            tc_key = f"{teacher_id}::{course_id}"
            sc_key = f"{student_id}::{course_id}"
            old_teacher = self._student_course_teacher.get(sc_key)
            if old_teacher and old_teacher != teacher_id:
                self._remove_adj(self._teacher_course_students, f"{old_teacher}::{course_id}", student_id)
            self._add_adj(self._teacher_course_students, tc_key, student_id)
            self._student_course_teacher.put(sc_key, teacher_id)

    def unlink_student_course(self, student_id: str, course_id: str) -> None:
        self._remove_adj(self._course_students, course_id, student_id)
        self._remove_adj(self._student_courses, student_id, course_id)
        sc_key = f"{student_id}::{course_id}"
        teacher_id = self._student_course_teacher.get(sc_key)
        if teacher_id:
            self._remove_adj(self._teacher_course_students, f"{teacher_id}::{course_id}", student_id)
            self._student_course_teacher.delete(sc_key)

    def get_course_teachers(self, course_id: str) -> list[str]:
        return self._list_adj(self._course_teachers, course_id)

    def get_teacher_courses(self, teacher_id: str) -> list[str]:
        return self._list_adj(self._teacher_courses, teacher_id)

    def get_course_students(self, course_id: str) -> list[str]:
        return self._list_adj(self._course_students, course_id)

    def get_student_courses(self, student_id: str) -> list[str]:
        return self._list_adj(self._student_courses, student_id)

    def get_teacher_students(self, teacher_id: str, course_id: str | None = None) -> list[str]:
        if course_id:
            return self._list_adj(self._teacher_course_students, f"{teacher_id}::{course_id}")
        seen: dict[str, bool] = {}
        result: list[str] = []
        for cid in self.get_teacher_courses(teacher_id):
            for sid in self._list_adj(self._teacher_course_students, f"{teacher_id}::{cid}"):
                if sid not in seen:
                    seen[sid] = True
                    result.append(sid)
        return result

    def get_student_teacher_for_course(self, student_id: str, course_id: str) -> str | None:
        return self._student_course_teacher.get(f"{student_id}::{course_id}")

    def stats(self) -> dict[str, Any]:
        teacher_course_edges = 0
        for cid in self._course_teachers.keys():
            teacher_course_edges += len(self.get_course_teachers(cid))
        student_course_edges = 0
        for cid in self._course_students.keys():
            student_course_edges += len(self.get_course_students(cid))
        return {
            "course_vertices": max(self._course_teachers.size, self._course_students.size),
            "teacher_vertices": self._teacher_courses.size,
            "student_vertices": self._student_courses.size,
            "teacher_course_edges": teacher_course_edges,
            "student_course_edges": student_course_edges,
            "total_directed_edges": (teacher_course_edges + student_course_edges) * 2,
        }
