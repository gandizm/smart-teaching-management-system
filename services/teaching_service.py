"""Core business service layer orchestrating hand-written data structures and algorithms."""

from __future__ import annotations

import time
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from core.algorithms.sorting import sort_records
from core.algorithms.string_matching import kmp_search
from core.data_structures.binary_heap import BinaryHeap
from core.data_structures.graph_index import AdjacencyGraphIndex
from core.data_structures.hash_table import HashTable
from core.data_structures.linked_list import DoublyLinkedList
from core.data_structures.trie import Trie
from models.entities import (
    MISCONDUCT_LABELS,
    hash_password,
    recompute_student_metrics,
    recompute_teacher_metrics,
    verify_password,
)
from services.data_generator import generate_demo_dataset
from services.grades import apply_grade_input
from services.search import search_records
from services.storage import (
    export_grades_csv,
    export_students_csv,
    export_teachers_csv,
    load_json_file,
    parse_csv_bytes,
    save_json_file,
    validate_backup_payload,
)

AUDIT_LOG_LIMIT = 250


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class TeachingService:
    """Stateful service backed by hand-written HashTable, Trie, BinaryHeap, GraphIndex, and DoublyLinkedList."""

    def __init__(
        self,
        data_path: Path | str | None = None,
        auto_persist: bool = True,
        *,
        _initial_payload: dict[str, Any] | None = None,
    ) -> None:
        self.data_path = Path(data_path) if data_path else Path("data/database.json")
        self.auto_persist = auto_persist
        self.write_lock = RLock()

        self.course_table = HashTable(16)
        self.teacher_table = HashTable(32)
        self.student_table = HashTable(256)
        self.user_table = HashTable(256)
        self.search_trie = Trie()
        self.graph_index = AdjacencyGraphIndex()
        self.audit_logs = DoublyLinkedList(max_size=AUDIT_LOG_LIMIT)
        self.notifications: list[dict[str, Any]] = []
        self.meta: dict[str, Any] = {}
        self._gpa_sorted_cache: list[dict[str, Any]] = []
        self._gpa_cache_dirty = True

        if _initial_payload is not None:
            self._load_payload(deepcopy(_initial_payload))
        elif self.data_path.exists():
            self._load_payload(load_json_file(self.data_path))
        else:
            self._load_payload(generate_demo_dataset())
            self._persist()

    def _persist(self, snapshot: dict[str, Any] | None = None) -> None:
        """平常导出内存中的记录。成绩录入也可传入已重算的候选快照。"""
        if not self.auto_persist:
            return
        save_json_file(self.data_path, self.export_payload() if snapshot is None else snapshot)

    def _log_action(self, actor: str, action: str, detail: str) -> None:
        self.audit_logs.append(self._action_entry(actor, action, detail))

    @staticmethod
    def _action_entry(actor: str, action: str, detail: str) -> dict[str, str]:
        return {"timestamp": _now_str(), "actor": actor, "action": action, "detail": detail}

    def _index_student_trie(self, student: dict[str, Any], courses_by_id: dict[str, dict[str, Any]]) -> None:
        sid = student["student_id"]
        self.search_trie.insert_with_suffixes(sid, sid, max_suffixes=10)
        self.search_trie.insert_with_suffixes(student["name"], sid, max_suffixes=6)
        self.search_trie.insert_with_suffixes(student.get("class_name", ""), sid, max_suffixes=6)
        for enr in student.get("enrollments", []):
            cid = enr["course_id"]
            cname = courses_by_id.get(cid, {}).get("name", "")
            self.search_trie.insert_with_suffixes(cid, sid, max_suffixes=6)
            self.search_trie.insert_with_suffixes(cname, sid, max_suffixes=10)
        for ach in student.get("achievements", []):
            self.search_trie.insert_with_suffixes(ach.get("title", ""), sid, max_suffixes=12)
            self.search_trie.insert_with_suffixes(ach.get("category", ""), sid, max_suffixes=4)
            self.search_trie.insert_with_suffixes(ach.get("level", ""), sid, max_suffixes=4)
        for mc in student.get("misconduct_records", []):
            self.search_trie.insert_with_suffixes(mc.get("description", ""), sid, max_suffixes=12)
            self.search_trie.insert_with_suffixes(mc.get("severity_label", ""), sid, max_suffixes=4)

    def _index_teacher_trie(self, teacher: dict[str, Any], courses_by_id: dict[str, dict[str, Any]]) -> None:
        tid = teacher["teacher_id"]
        self.search_trie.insert_with_suffixes(tid, tid, max_suffixes=8)
        self.search_trie.insert_with_suffixes(teacher["name"], tid, max_suffixes=6)
        self.search_trie.insert_with_suffixes(teacher.get("title", ""), tid, max_suffixes=4)
        for cid in teacher.get("course_ids", []):
            cname = courses_by_id.get(cid, {}).get("name", "")
            self.search_trie.insert_with_suffixes(cid, tid, max_suffixes=6)
            self.search_trie.insert_with_suffixes(cname, tid, max_suffixes=10)

    def _index_course_trie(self, course: dict[str, Any]) -> None:
        cid = course["course_id"]
        self.search_trie.insert_with_suffixes(cid, cid, max_suffixes=6)
        self.search_trie.insert_with_suffixes(course["name"], cid, max_suffixes=10)

    def _rebuild_search_trie(self, courses_by_id: dict[str, dict[str, Any]] | None = None) -> None:
        """Rebuild Trie index cleanly from current HashTable entities."""
        if courses_by_id is None:
            courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        self.search_trie.clear()
        for course in courses_by_id.values():
            self._index_course_trie(course)
        for teacher in self.teacher_table.values():
            self._index_teacher_trie(teacher, courses_by_id)
        for student in self.student_table.values():
            self._index_student_trie(student, courses_by_id)

    def rebuild_indexes(self) -> None:
        """Rebuild Trie and AdjacencyGraphIndex from current HashTable entities."""
        self.search_trie.clear()
        self.graph_index.clear()
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}

        for course in courses_by_id.values():
            self._index_course_trie(course)

        for teacher in self.teacher_table.values():
            recompute_teacher_metrics(teacher)
            for cid in teacher.get("course_ids", []):
                self.graph_index.link_teacher_course(teacher["teacher_id"], cid)
            self._index_teacher_trie(teacher, courses_by_id)

        for student in self.student_table.values():
            recompute_student_metrics(student, courses_by_id)
            for enr in student.get("enrollments", []):
                self.graph_index.link_student_course(
                    student["student_id"],
                    enr["course_id"],
                    enr.get("teacher_id"),
                )
            self._index_student_trie(student, courses_by_id)

        self._gpa_cache_dirty = True

    def get_students_sorted_by_gpa(self) -> list[dict[str, Any]]:
        """Return students sorted ascending by GPA using a lazy MergeSort cache."""
        if self._gpa_cache_dirty:
            self._gpa_sorted_cache = sort_records(
                self.student_table.values(),
                [(lambda s: s.get("gpa", 0.0), False)],
                "merge",
            ).items
            self._gpa_cache_dirty = False
        return self._gpa_sorted_cache

    def _load_payload(self, payload: dict[str, Any]) -> None:
        """从备份填充新建的业务表和索引。"""
        self.meta = dict(payload.get("meta", {"version": "1.0.0"}))
        for c in payload.get("courses", []):
            self.course_table.put(c["course_id"], c)
        for t in payload.get("teachers", []):
            for key in ("course_ids", "teaching_sessions", "homework_reviews", "qa_sessions"):
                t.setdefault(key, [])
            self.teacher_table.put(t["teacher_id"], t)
        for s in payload.get("students", []):
            for key in ("enrollments", "attendance_records", "misconduct_records", "achievements"):
                s.setdefault(key, [])
            self.student_table.put(s["student_id"], s)

        users = payload.get("users", [])
        if not users:
            self.user_table.put(
                "admin",
                {
                    "user_id": "admin",
                    "role": "admin",
                    "name": "教务管理员",
                    "password_hash": hash_password("admin123", "admin_salt_2026"),
                },
            )
            for t in self.teacher_table.values():
                self.user_table.put(
                    t["teacher_id"],
                    {
                        "user_id": t["teacher_id"],
                        "role": "teacher",
                        "name": t["name"],
                        "password_hash": hash_password("123456", "teacher_salt_2026"),
                    },
                )
            for s in self.student_table.values():
                self.user_table.put(
                    s["student_id"],
                    {
                        "user_id": s["student_id"],
                        "role": "student",
                        "name": s["name"],
                        "password_hash": hash_password("123456", "student_salt_2026"),
                    },
                )
        else:
            for u in users:
                self.user_table.put(u["user_id"], u)

        self.notifications = list(payload.get("notifications", []))
        for log in payload.get("audit_logs", []):
            self.audit_logs.append(log)

        self.rebuild_indexes()

    def export_payload(self) -> dict[str, Any]:
        courses = sort_records(self.course_table.values(), [(lambda c: c["course_id"], False)], "merge").items
        teachers = sort_records(self.teacher_table.values(), [(lambda t: t["teacher_id"], False)], "merge").items
        students = sort_records(self.student_table.values(), [(lambda s: s["student_id"], False)], "merge").items
        return {
            "meta": self.meta,
            "courses": courses,
            "teachers": teachers,
            "students": students,
            "users": self.user_table.values(),
            "notifications": self.notifications,
            "audit_logs": self.audit_logs.to_list(),
        }

    def reset_demo_data(self, actor: str = "admin") -> dict[str, Any]:
        with self.write_lock:
            draft = self._draft_dataset(generate_demo_dataset())
            draft._log_action(actor, "RESET_DEMO", "重置为默认教学仿真数据集")
            self._commit_dataset(draft)
            return self.get_overview()

    # ------------------------------------------------------------------
    # Authentication & Role Switcher
    # ------------------------------------------------------------------
    def authenticate(self, user_id: str, password: str) -> dict[str, Any]:
        user = self.user_table.get(user_id.strip())
        if not user or not verify_password(password, user["password_hash"]):
            raise ValueError("账号或密码错误（默认管理员 admin/admin123，教师/学生密码 123456）")
        self._log_action(user["user_id"], "LOGIN", f"{user['role']} {user['name']} 登录系统")
        self._persist()
        return {
            "user_id": user["user_id"],
            "role": user["role"],
            "name": user["name"],
        }

    def get_role_options(self) -> dict[str, Any]:
        teachers = sort_records(self.teacher_table.values(), [(lambda t: t["teacher_id"], False)], "merge").items
        students = sort_records(self.student_table.values(), [(lambda s: s["student_id"], False)], "merge").items
        return {
            "admin": [{"user_id": "admin", "name": "教务管理员", "role": "admin"}],
            "teachers": [
                {
                    "user_id": t["teacher_id"],
                    "name": t["name"],
                    "role": "teacher",
                    "course_ids": t.get("course_ids", []),
                    "title": t.get("title", ""),
                }
                for t in teachers
            ],
            "students": [
                {
                    "user_id": s["student_id"],
                    "name": s["name"],
                    "role": "student",
                    "class_name": s.get("class_name", ""),
                    "gpa": s.get("gpa", 0.0),
                }
                for s in students[:30]
            ],
        }

    # ------------------------------------------------------------------
    # Overview & Data Structure Telemetry
    # ------------------------------------------------------------------
    def get_ds_stats(self) -> dict[str, Any]:
        return {
            "student_hash_table": self.student_table.stats(),
            "teacher_hash_table": self.teacher_table.stats(),
            "course_hash_table": self.course_table.stats(),
            "search_trie": self.search_trie.stats(),
            "graph_index": self.graph_index.stats(),
            "audit_linked_list": {"size": self.audit_logs.size, "max_size": AUDIT_LOG_LIMIT},
        }

    def get_overview(self) -> dict[str, Any]:
        courses = sort_records(self.course_table.values(), [(lambda c: c["course_id"], False)], "merge").items
        teachers = self.teacher_table.values()
        students = self.student_table.values()

        # Single pass over all students for score histogram, course metrics, GPA, warnings, achievements, misconduct
        buckets = {"<60 (不及格)": 0, "60-69": 0, "70-79": 0, "80-89": 0, "90-100": 0}
        course_score_sum: dict[str, float] = {}
        course_score_cnt: dict[str, int] = {}
        course_att_present: dict[str, int] = {}
        course_att_total: dict[str, int] = {}
        ach_counts = {"竞赛": 0, "获奖": 0, "学术交流": 0}
        misconduct_counts = {1: 0, 2: 0, 3: 0}
        warning_count = 0
        high_warning_count = 0
        gpa_sum = 0.0

        for s in students:
            enrollments = s.get("enrollments", [])
            enrolled_courses = {enrollment["course_id"] for enrollment in enrollments}
            gpa_sum += s.get("gpa", 0.0)
            if s.get("warning_score", 0.0) >= 15:
                warning_count += 1
            if s.get("warning_score", 0.0) >= 60:
                high_warning_count += 1
            for enr in enrollments:
                cid = enr["course_id"]
                sc = enr["final_score"]
                course_score_sum[cid] = course_score_sum.get(cid, 0.0) + sc
                course_score_cnt[cid] = course_score_cnt.get(cid, 0) + 1
                if sc < 60:
                    buckets["<60 (不及格)"] += 1
                elif sc < 70:
                    buckets["60-69"] += 1
                elif sc < 80:
                    buckets["70-79"] += 1
                elif sc < 90:
                    buckets["80-89"] += 1
                else:
                    buckets["90-100"] += 1
            for att in s.get("attendance_records", []):
                cid = att.get("course_id", "")
                if cid in enrolled_courses:
                    course_att_total[cid] = course_att_total.get(cid, 0) + 1
                    if att.get("status") != "缺勤":
                        course_att_present[cid] = course_att_present.get(cid, 0) + 1
            for a in s.get("achievements", []):
                cat = a.get("category", "获奖")
                ach_counts[cat] = ach_counts.get(cat, 0) + 1
            for m in s.get("misconduct_records", []):
                sev = int(m.get("severity", 1))
                misconduct_counts[sev] = misconduct_counts.get(sev, 0) + 1

        course_compliance: list[dict[str, Any]] = []
        course_attendance_chart: list[dict[str, Any]] = []
        for c in courses:
            cid = c["course_id"]
            t_ids = self.graph_index.get_course_teachers(cid)
            s_ids = self.graph_index.get_course_students(cid)
            cnt = course_score_cnt.get(cid, 0)
            avg_c_score = round(course_score_sum.get(cid, 0.0) / cnt, 1) if cnt else 0.0
            total_att_cnt = course_att_total.get(cid, 0)
            att_rate = round(course_att_present.get(cid, 0) / total_att_cnt * 100, 1) if total_att_cnt else 100.0
            course_compliance.append(
                {
                    "course_id": cid,
                    "name": c["name"],
                    "teacher_count": len(t_ids),
                    "student_count": len(s_ids),
                    "teacher_ok": len(t_ids) >= 3,
                    "student_ok": len(s_ids) >= 70,
                    "avg_score": avg_c_score,
                    "attendance_rate": att_rate,
                }
            )
            course_attendance_chart.append(
                {
                    "label": cid,
                    "full_name": c["name"],
                    "attendance_rate": att_rate,
                    "avg_score": avg_c_score,
                }
            )

        # Top teachers by evaluation for chart
        sorted_teachers = sort_records(
            teachers,
            [(lambda t: t.get("evaluation_score", 0.0), True)],
            "merge",
        ).items
        teacher_chart = [
            {
                "teacher_id": t["teacher_id"],
                "name": t["name"],
                "evaluation_score": t.get("evaluation_score", 0.0),
                "workload_score": t.get("workload_score", 0),
                "course_id": (t.get("course_ids") or [""])[0],
            }
            for t in sorted_teachers[:8]
        ]

        avg_gpa = round(gpa_sum / len(students), 2) if students else 0.0

        return {
            "kpi": {
                "course_count": len(courses),
                "teacher_count": len(teachers),
                "student_count": len(students),
                "avg_gpa": avg_gpa,
                "warning_count": warning_count,
                "high_warning_count": high_warning_count,
                "notification_count": len(self.notifications),
                "compliance_passed": all(item["teacher_ok"] and item["student_ok"] for item in course_compliance),
            },
            "course_compliance": course_compliance,
            "charts": {
                "score_distribution": [{"label": k, "value": v} for k, v in buckets.items()],
                "teacher_comparison": teacher_chart,
                "course_stats": course_attendance_chart,
                "achievement_breakdown": [{"label": k, "value": v} for k, v in ach_counts.items()],
                "misconduct_breakdown": [
                    {"label": f"{MISCONDUCT_LABELS[k]}不良", "value": v}
                    for k, v in misconduct_counts.items()
                ],
            },
            "ds_stats": self.get_ds_stats(),
        }

    # ------------------------------------------------------------------
    # Courses
    # ------------------------------------------------------------------
    def list_courses(self) -> list[dict[str, Any]]:
        courses = sort_records(self.course_table.values(), [(lambda c: c["course_id"], False)], "merge").items
        result: list[dict[str, Any]] = []
        for c in courses:
            cid = c["course_id"]
            t_ids = self.graph_index.get_course_teachers(cid)
            s_ids = self.graph_index.get_course_students(cid)
            teachers = [
                {
                    "teacher_id": tid,
                    "name": self.teacher_table.get(tid)["name"],
                    "title": self.teacher_table.get(tid).get("title", ""),
                    "evaluation_score": self.teacher_table.get(tid).get("evaluation_score", 0.0),
                }
                for tid in t_ids
                if self.teacher_table.get(tid) is not None
            ]
            item = dict(c)
            item["teacher_count"] = len(t_ids)
            item["student_count"] = len(s_ids)
            item["teachers"] = teachers
            item["compliant"] = len(t_ids) >= 3 and len(s_ids) >= 70
            result.append(item)
        return result

    def add_course(self, payload: dict[str, Any], actor: str = "admin") -> dict[str, Any]:
        cid = str(payload.get("course_id", "")).strip().upper()
        name = str(payload.get("name", "")).strip()
        if not cid or not name:
            raise ValueError("课程号与课程名称不能为空")
        if self.course_table.contains(cid):
            raise ValueError(f"课程号 {cid} 已存在")
        reg_w = float(payload.get("regular_weight", 0.4))
        exam_w = float(payload.get("exam_weight", round(1.0 - reg_w, 2)))
        if reg_w < 0 or exam_w < 0 or abs(reg_w + exam_w - 1.0) > 0.02:
            raise ValueError("平时分权重与期末权重之和必须等于 1.0")
        course = {
            "course_id": cid,
            "name": name,
            "credits": float(payload.get("credits", 3.0)),
            "semester": str(payload.get("semester", "2026-2027 秋")).strip(),
            "regular_weight": round(reg_w, 2),
            "exam_weight": round(exam_w, 2),
            "description": str(payload.get("description", "")).strip(),
        }
        self.course_table.put(cid, course)
        self._index_course_trie(course)
        self._log_action(actor, "ADD_COURSE", f"新增课程 {cid} {name}")
        self._persist()
        return course

    def update_course_weights(self, course_id: str, regular_weight: float, actor: str = "admin") -> dict[str, Any]:
        course = self.course_table.get(course_id)
        if not course:
            raise KeyError(f"课程 {course_id} 不存在")
        reg_w = round(float(regular_weight), 2)
        if reg_w < 0.0 or reg_w > 1.0:
            raise ValueError("平时成绩权重必须在 0.0 到 1.0 之间")
        course["regular_weight"] = reg_w
        course["exam_weight"] = round(1.0 - reg_w, 2)

        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        affected_sids = self.graph_index.get_course_students(course_id)
        for sid in affected_sids:
            stu = self.student_table.get(sid)
            if stu:
                recompute_student_metrics(stu, courses_by_id)

        self._log_action(
            actor,
            "UPDATE_WEIGHTS",
            f"调整课程 {course_id} 权重为 平时 {course['regular_weight']} / 期末 {course['exam_weight']}，重算 {len(affected_sids)} 名学生成绩",
        )
        self._gpa_cache_dirty = True
        self._persist()
        return course

    # ------------------------------------------------------------------
    # Teachers & Teaching Activities
    # ------------------------------------------------------------------
    def _enrich_teacher(self, teacher: dict[str, Any]) -> dict[str, Any]:
        item = dict(teacher)
        c_names = []
        for cid in teacher.get("course_ids", []):
            c = self.course_table.get(cid)
            c_names.append(f"{cid} {c['name']}" if c else cid)
        item["course_names"] = c_names
        item["primary_course_id"] = (teacher.get("course_ids") or [""])[0]
        item["student_count"] = len(self.graph_index.get_teacher_students(teacher["teacher_id"]))
        return item

    def list_teachers(
        self,
        course_id: str | None = None,
        sort_by: str = "evaluation",
        order: str = "desc",
        algorithm: str = "merge",
        keyword: str | None = None,
    ) -> dict[str, Any]:
        if course_id:
            t_ids = self.graph_index.get_course_teachers(course_id)
            pool = [self.teacher_table.get(tid) for tid in t_ids if self.teacher_table.get(tid) is not None]
        else:
            pool = self.teacher_table.values()

        kw = (keyword or "").strip()
        if kw:
            filtered = []
            for t in pool:
                haystack = f"{t['teacher_id']} {t['name']} {t.get('title', '')} {' '.join(t.get('course_ids', []))}"
                pos, _ = kmp_search(haystack, kw)
                if pos:
                    filtered.append(t)
            pool = filtered

        enriched = [self._enrich_teacher(t) for t in pool]
        reverse = order.lower() != "asc"

        key_map = {
            "id": [(lambda t: t["teacher_id"], reverse)],
            "course": [(lambda t: t["primary_course_id"], reverse), (lambda t: t["evaluation_score"], True)],
            "evaluation": [(lambda t: t.get("evaluation_score", 0.0), reverse), (lambda t: t["teacher_id"], False)],
            "workload": [(lambda t: t.get("workload_score", 0), reverse), (lambda t: t["evaluation_score"], True)],
            "homework": [(lambda t: t.get("homework_graded_total", 0), reverse)],
            "qa": [(lambda t: t.get("qa_students_total", 0), reverse)],
        }
        specs = key_map.get(sort_by, key_map["evaluation"])
        res = sort_records(enriched, specs, algorithm=algorithm)
        return {"items": res.items, "metrics": res.metrics()}

    def get_teacher(self, teacher_id: str) -> dict[str, Any]:
        teacher = self.teacher_table.get(teacher_id)
        if not teacher:
            raise KeyError(f"教师 {teacher_id} 不存在")
        item = self._enrich_teacher(teacher)
        s_ids = self.graph_index.get_teacher_students(teacher_id)
        students = []
        for sid in s_ids:
            stu = self.student_table.get(sid)
            if stu:
                students.append(
                    {
                        "student_id": stu["student_id"],
                        "name": stu["name"],
                        "class_name": stu.get("class_name", ""),
                        "gpa": stu.get("gpa", 0.0),
                        "warning_level": stu.get("warning_level", "正常"),
                    }
                )
        item["students"] = students
        return item

    def add_teacher(self, payload: dict[str, Any], actor: str = "admin") -> dict[str, Any]:
        tid = str(payload.get("teacher_id", "")).strip().upper()
        name = str(payload.get("name", "")).strip()
        if not tid or not name:
            raise ValueError("工号与教师姓名不能为空")
        if self.teacher_table.contains(tid):
            raise ValueError(f"工号 {tid} 已存在")
        course_ids = [str(c).strip().upper() for c in payload.get("course_ids", []) if str(c).strip()]
        for cid in course_ids:
            if not self.course_table.contains(cid):
                raise ValueError(f"课程 {cid} 不存在")

        teacher = {
            "teacher_id": tid,
            "name": name,
            "title": str(payload.get("title", "讲师")).strip(),
            "department": str(payload.get("department", "计算机科学与技术学院")).strip(),
            "email": str(payload.get("email", f"{tid.lower()}@smartteach.edu.cn")).strip(),
            "phone": str(payload.get("phone", "13800009999")).strip(),
            "course_ids": course_ids,
            "evaluation_score": round(float(payload.get("evaluation_score", 88.0)), 1),
            "teaching_sessions": [],
            "homework_reviews": [],
            "qa_sessions": [],
        }
        recompute_teacher_metrics(teacher)
        self.teacher_table.put(tid, teacher)
        self.user_table.put(
            tid,
            {
                "user_id": tid,
                "role": "teacher",
                "name": name,
                "password_hash": hash_password("123456", "teacher_salt_2026"),
            },
        )
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        for cid in course_ids:
            self.graph_index.link_teacher_course(tid, cid)
        self._index_teacher_trie(teacher, courses_by_id)
        self._log_action(actor, "ADD_TEACHER", f"新增教师 {tid} {name}")
        self._persist()
        return self._enrich_teacher(teacher)

    def add_teaching_session(self, teacher_id: str, payload: dict[str, Any], actor: str | None = None) -> dict[str, Any]:
        teacher = self.teacher_table.get(teacher_id)
        if not teacher:
            raise KeyError(f"教师 {teacher_id} 不存在")
        cid = str(payload.get("course_id") or (teacher.get("course_ids") or [""])[0]).strip().upper()
        topic = str(payload.get("topic", "")).strip()
        if not topic:
            raise ValueError("授课主题不能为空")
        entry = {
            "session_id": f"TS-{teacher_id}-{len(teacher['teaching_sessions']) + 1:02d}",
            "course_id": cid,
            "date": str(payload.get("date") or datetime.now().strftime("%Y-%m-%d")),
            "topic": topic,
            "hours": max(1, int(payload.get("hours", 2))),
            "notes": str(payload.get("notes", "")).strip(),
        }
        teacher["teaching_sessions"].insert(0, entry)
        recompute_teacher_metrics(teacher)
        self._log_action(actor or teacher_id, "ADD_TEACHING_SESSION", f"{teacher_id} 登记授课：{topic} ({entry['hours']}学时)")
        self._persist()
        return self._enrich_teacher(teacher)

    def add_homework_review(self, teacher_id: str, payload: dict[str, Any], actor: str | None = None) -> dict[str, Any]:
        teacher = self.teacher_table.get(teacher_id)
        if not teacher:
            raise KeyError(f"教师 {teacher_id} 不存在")
        cid = str(payload.get("course_id") or (teacher.get("course_ids") or [""])[0]).strip().upper()
        title = str(payload.get("title", "")).strip()
        if not title:
            raise ValueError("作业名称不能为空")
        entry = {
            "review_id": f"HW-{teacher_id}-{len(teacher['homework_reviews']) + 1:02d}",
            "course_id": cid,
            "date": str(payload.get("date") or datetime.now().strftime("%Y-%m-%d")),
            "title": title,
            "graded_count": max(1, int(payload.get("graded_count", 25))),
            "avg_score": round(float(payload.get("avg_score", 85.0)), 1),
            "notes": str(payload.get("notes", "")).strip(),
        }
        teacher["homework_reviews"].insert(0, entry)
        recompute_teacher_metrics(teacher)
        self._log_action(actor or teacher_id, "ADD_HOMEWORK_REVIEW", f"{teacher_id} 批改作业：{title} ({entry['graded_count']}份)")
        self._persist()
        return self._enrich_teacher(teacher)

    def add_qa_session(self, teacher_id: str, payload: dict[str, Any], actor: str | None = None) -> dict[str, Any]:
        teacher = self.teacher_table.get(teacher_id)
        if not teacher:
            raise KeyError(f"教师 {teacher_id} 不存在")
        cid = str(payload.get("course_id") or (teacher.get("course_ids") or [""])[0]).strip().upper()
        topic = str(payload.get("topic", "")).strip()
        if not topic:
            raise ValueError("答疑/辅导主题不能为空")
        entry = {
            "qa_id": f"QA-{teacher_id}-{len(teacher['qa_sessions']) + 1:02d}",
            "course_id": cid,
            "date": str(payload.get("date") or datetime.now().strftime("%Y-%m-%d")),
            "topic": topic,
            "student_count": max(1, int(payload.get("student_count", 5))),
            "duration_minutes": max(10, int(payload.get("duration_minutes", 60))),
            "notes": str(payload.get("notes", "")).strip(),
        }
        teacher["qa_sessions"].insert(0, entry)
        recompute_teacher_metrics(teacher)
        self._log_action(actor or teacher_id, "ADD_QA_SESSION", f"{teacher_id} 登记答疑：{topic} ({entry['student_count']}人次)")
        self._persist()
        return self._enrich_teacher(teacher)

    # ------------------------------------------------------------------
    # Students, Grades, Attendance, Misconduct, Achievements
    # ------------------------------------------------------------------
    def _student_course_score(self, student: dict[str, Any], course_id: str | None) -> float:
        if course_id:
            for enr in student.get("enrollments", []):
                if enr["course_id"] == course_id:
                    return float(enr.get("final_score", 0.0))
        return float(student.get("avg_score", 0.0))

    def _enrich_student(
        self,
        student: dict[str, Any],
        courses_by_id: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        item = dict(student)
        if courses_by_id is None:
            courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        enriched_enr = []
        for enr in student.get("enrollments", []):
            cid = enr["course_id"]
            tid = enr.get("teacher_id", "")
            t = self.teacher_table.get(tid)
            c = courses_by_id.get(cid, {})
            e_copy = dict(enr)
            e_copy["course_name"] = c.get("name", cid)
            e_copy["credits"] = c.get("credits", 3.0)
            e_copy["teacher_name"] = t["name"] if t else tid
            enriched_enr.append(e_copy)
        item["enrollments"] = enriched_enr
        item["primary_course_id"] = enriched_enr[0]["course_id"] if enriched_enr else ""
        return item

    def list_students(
        self,
        course_id: str | None = None,
        teacher_id: str | None = None,
        sort_by: str = "gpa",
        secondary_sort: str = "none",
        order: str = "desc",
        algorithm: str = "merge",
        min_gpa: float | None = None,
        max_gpa: float | None = None,
        has_misconduct: bool | None = None,
        has_achievement: bool | None = None,
        keyword: str | None = None,
    ) -> dict[str, Any]:
        if teacher_id:
            s_ids = self.graph_index.get_teacher_students(teacher_id, course_id=course_id or None)
            pool = [self.student_table.get(sid) for sid in s_ids if self.student_table.get(sid) is not None]
        elif course_id:
            s_ids = self.graph_index.get_course_students(course_id)
            pool = [self.student_table.get(sid) for sid in s_ids if self.student_table.get(sid) is not None]
        else:
            pool = self.student_table.values()

        filtered: list[dict[str, Any]] = []
        kw = (keyword or "").strip()
        for s in pool:
            if min_gpa is not None and s.get("gpa", 0.0) < min_gpa:
                continue
            if max_gpa is not None and s.get("gpa", 0.0) > max_gpa:
                continue
            if has_misconduct is True and s.get("misconduct_count", 0) == 0:
                continue
            if has_misconduct is False and s.get("misconduct_count", 0) > 0:
                continue
            if has_achievement is True and s.get("achievement_count", 0) == 0:
                continue
            if kw:
                ach_text = " ".join(a.get("title", "") + " " + a.get("level", "") for a in s.get("achievements", []))
                mc_text = " ".join(m.get("description", "") for m in s.get("misconduct_records", []))
                haystack = f"{s['student_id']} {s['name']} {s.get('class_name', '')} {ach_text} {mc_text}"
                pos, _ = kmp_search(haystack, kw)
                if not pos:
                    continue
            filtered.append(s)

        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        enriched = [self._enrich_student(s, courses_by_id) for s in filtered]
        reverse = order.lower() != "asc"

        def build_key(field: str, rev: bool):
            if field == "gpa":
                return (lambda s: s.get("gpa", 0.0), rev)
            if field == "course_score":
                return (lambda s: self._student_course_score(s, course_id), rev)
            if field == "avg_score":
                return (lambda s: s.get("avg_score", 0.0), rev)
            if field == "misconduct":
                return (lambda s: (s.get("max_misconduct_severity", 0), s.get("misconduct_score", 0)), rev)
            if field == "achievement":
                return (lambda s: s.get("achievement_score", 0), rev)
            if field == "attendance":
                return (lambda s: s.get("attendance_rate", 100.0), rev)
            if field == "warning":
                return (lambda s: s.get("warning_score", 0.0), rev)
            if field == "course":
                return (lambda s: s.get("primary_course_id", ""), rev)
            return (lambda s: s["student_id"], rev)

        specs = [build_key(sort_by, reverse)]
        if secondary_sort and secondary_sort != "none" and secondary_sort != sort_by:
            specs.append(
                build_key(
                    secondary_sort,
                    True if secondary_sort in ("gpa", "avg_score", "achievement", "misconduct") else False,
                )
            )
        specs.append((lambda s: s["student_id"], False))

        res = sort_records(enriched, specs, algorithm=algorithm)
        return {"items": res.items, "metrics": res.metrics()}

    def get_student(self, student_id: str) -> dict[str, Any]:
        student = self.student_table.get(student_id)
        if not student:
            raise KeyError(f"学生 {student_id} 不存在")
        return self._enrich_student(student)

    def add_student(self, payload: dict[str, Any], actor: str = "admin") -> dict[str, Any]:
        sid = str(payload.get("student_id", "")).strip().upper()
        name = str(payload.get("name", "")).strip()
        if not sid or not name:
            raise ValueError("学号与姓名不能为空")
        if self.student_table.contains(sid):
            raise ValueError(f"学号 {sid} 已存在")

        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        raw_course_ids = payload.get("course_ids") or ["CS101"]
        enrollments: list[dict[str, Any]] = []
        for cid in raw_course_ids:
            cid_u = str(cid).strip().upper()
            if cid_u not in courses_by_id:
                raise ValueError(f"课程 {cid_u} 不存在")
            t_list = self.graph_index.get_course_teachers(cid_u)
            tid = str(payload.get("teacher_id") or (t_list[0] if t_list else ""))
            enrollments.append(
                {
                    "course_id": cid_u,
                    "teacher_id": tid,
                    "attendance_score": 95.0,
                    "homework_score": 85.0,
                    "regular_score": 89.0,
                    "exam_score": 82.0,
                    "final_score": 84.8,
                    "grade_point": 3.3,
                    "manual_regular_override": False,
                }
            )

        student = {
            "student_id": sid,
            "name": name,
            "class_name": str(payload.get("class_name", "计科2401")).strip(),
            "major": str(payload.get("major", "计算机科学与技术")).strip(),
            "grade_year": str(payload.get("grade_year", "2024级")).strip(),
            "email": str(payload.get("email", f"{sid.lower()}@stu.smartteach.edu.cn")).strip(),
            "phone": str(payload.get("phone", "13900009999")).strip(),
            "enrollments": enrollments,
            "attendance_records": [],
            "misconduct_records": [],
            "achievements": [],
        }
        recompute_student_metrics(student, courses_by_id)
        self.student_table.put(sid, student)
        self.user_table.put(
            sid,
            {
                "user_id": sid,
                "role": "student",
                "name": name,
                "password_hash": hash_password("123456", "student_salt_2026"),
            },
        )
        for enr in enrollments:
            self.graph_index.link_student_course(sid, enr["course_id"], enr.get("teacher_id"))
        self._index_student_trie(student, courses_by_id)
        self._gpa_cache_dirty = True
        self._log_action(actor, "ADD_STUDENT", f"新增学生 {sid} {name}")
        self._persist()
        return self._enrich_student(student, courses_by_id)

    def add_attendance(self, student_id: str, payload: dict[str, Any], actor: str = "teacher") -> dict[str, Any]:
        student = self.student_table.get(student_id)
        if not student:
            raise KeyError(f"学生 {student_id} 不存在")
        course_ids = [entry["course_id"] for entry in student["enrollments"]]
        if not course_ids:
            raise ValueError("该学生尚未选课，无法登记考勤")
        cid = str(payload.get("course_id", "")).strip().upper() or course_ids[0]
        if cid not in course_ids or not self.course_table.contains(cid):
            raise ValueError(f"该学生未选修课程 {cid}")
        status = str(payload.get("status", "出勤")).strip()
        if status not in ("出勤", "迟到", "请假", "缺勤"):
            raise ValueError("考勤状态必须为：出勤 / 迟到 / 请假 / 缺勤")

        entry = {
            "record_id": f"ATT-{student_id}-{len(student['attendance_records']) + 1:03d}",
            "course_id": cid,
            "date": str(payload.get("date") or datetime.now().strftime("%Y-%m-%d")),
            "status": status,
            "remark": str(payload.get("remark", "课堂考勤登记")).strip(),
        }
        student["attendance_records"].insert(0, entry)
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        recompute_student_metrics(student, courses_by_id)
        self._gpa_cache_dirty = True
        self._log_action(actor, "ADD_ATTENDANCE", f"登记 {student_id} ({student['name']}) {cid} 考勤：{status}")
        self._persist()
        return self._enrich_student(student, courses_by_id)

    def update_grade(
        self,
        student_id: str,
        course_id: str,
        payload: dict[str, Any],
        actor: str = "teacher",
    ) -> dict[str, Any]:
        """找到选课，在学生副本上录入、重算，再提交成绩和日志。"""
        with self.write_lock:
            student = self.student_table.get(student_id)
            if not student:
                raise KeyError(f"学生 {student_id} 不存在")
            cid = course_id.strip().upper()
            draft = deepcopy(student)
            enrollment = next((e for e in draft.get("enrollments", []) if e["course_id"] == cid), None)
            if enrollment is None:
                raise KeyError(f"学生 {student_id} 未选修课程 {cid}")

            apply_grade_input(enrollment, payload)
            # GPA 和预警由所有选课共同决定，录入一门也要重算该生的汇总。
            courses_by_id = {course["course_id"]: course for course in self.course_table.values()}
            recompute_student_metrics(draft, courses_by_id)

            result = self._enrich_student(draft)
            log = self._action_entry(
                actor,
                "UPDATE_GRADE",
                f"更新 {student_id} {cid} 成绩 -> 总评 {enrollment['final_score']} (GPA {draft['gpa']})",
            )
            self._commit_grade(student, draft, log)
            return result

    def _commit_grade(self, student: dict[str, Any], draft: dict[str, Any], log: dict[str, str]) -> None:
        # 快照只替换本次修改的学生。成绩和日志落盘成功后再更新内存。
        if self.auto_persist:
            snapshot = self.export_payload()
            snapshot["students"] = [
                draft if row["student_id"] == draft["student_id"] else row
                for row in snapshot["students"]
            ]
            snapshot["audit_logs"] = [*snapshot["audit_logs"], log][-AUDIT_LOG_LIMIT:]
            self._persist(snapshot)
        student.update(draft)
        self.audit_logs.append(log)
        self._gpa_cache_dirty = True

    def add_misconduct(self, student_id: str, payload: dict[str, Any], actor: str = "admin") -> dict[str, Any]:
        student = self.student_table.get(student_id)
        if not student:
            raise KeyError(f"学生 {student_id} 不存在")
        severity = int(payload.get("severity", 1))
        if severity not in (1, 2, 3):
            raise ValueError("不良记录严重等级必须为 1(轻微)/2(一般)/3(严重)")
        desc = str(payload.get("description", "")).strip()
        if not desc:
            raise ValueError("不良记录说明不能为空")

        entry = {
            "record_id": f"MC-{student_id}-{uuid4().hex}",
            "date": str(payload.get("date") or datetime.now().strftime("%Y-%m-%d")),
            "severity": severity,
            "severity_label": MISCONDUCT_LABELS[severity],
            "description": desc,
            "handler": str(payload.get("handler", actor)).strip(),
        }
        student["misconduct_records"].insert(0, entry)
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        recompute_student_metrics(student, courses_by_id)
        self._index_student_trie(student, courses_by_id)
        self._gpa_cache_dirty = True
        self._log_action(actor, "ADD_MISCONDUCT", f"登记 {student_id} {MISCONDUCT_LABELS[severity]}不良记录：{desc}")
        self._persist()
        return self._enrich_student(student, courses_by_id)

    def delete_misconduct(self, student_id: str, record_id: str, actor: str = "admin") -> dict[str, Any]:
        student = self.student_table.get(student_id)
        if not student:
            raise KeyError(f"学生 {student_id} 不存在")
        before = len(student["misconduct_records"])
        student["misconduct_records"] = [m for m in student["misconduct_records"] if m.get("record_id") != record_id]
        if len(student["misconduct_records"]) == before:
            raise KeyError(f"不良记录 {record_id} 不存在")
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        recompute_student_metrics(student, courses_by_id)
        self._rebuild_search_trie(courses_by_id)
        self._gpa_cache_dirty = True
        self._log_action(actor, "DELETE_MISCONDUCT", f"撤销 {student_id} 不良记录 {record_id}")
        self._persist()
        return self._enrich_student(student, courses_by_id)

    def add_achievement(self, student_id: str, payload: dict[str, Any], actor: str = "admin") -> dict[str, Any]:
        student = self.student_table.get(student_id)
        if not student:
            raise KeyError(f"学生 {student_id} 不存在")
        category = str(payload.get("category", "获奖")).strip()
        if category not in ("获奖", "竞赛", "学术交流"):
            raise ValueError("成果类别必须为：获奖 / 竞赛 / 学术交流")
        level = str(payload.get("level", "校级")).strip()
        if level not in ("校级", "省级", "国家级", "国际级"):
            raise ValueError("成果级别必须为：校级 / 省级 / 国家级 / 国际级")
        title = str(payload.get("title", "")).strip()
        if not title:
            raise ValueError("成果名称不能为空")

        entry = {
            "record_id": f"ACH-{student_id}-{uuid4().hex}",
            "category": category,
            "title": title,
            "level": level,
            "date": str(payload.get("date") or datetime.now().strftime("%Y-%m-%d")),
            "remark": str(payload.get("remark", "学院审核通过")).strip(),
        }
        student["achievements"].insert(0, entry)
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        recompute_student_metrics(student, courses_by_id)
        self._index_student_trie(student, courses_by_id)
        self._gpa_cache_dirty = True
        self._log_action(actor, "ADD_ACHIEVEMENT", f"登记 {student_id} {level}{category}：{title}")
        self._persist()
        return self._enrich_student(student, courses_by_id)

    def delete_achievement(self, student_id: str, record_id: str, actor: str = "admin") -> dict[str, Any]:
        student = self.student_table.get(student_id)
        if not student:
            raise KeyError(f"学生 {student_id} 不存在")
        before = len(student["achievements"])
        student["achievements"] = [a for a in student["achievements"] if a.get("record_id") != record_id]
        if len(student["achievements"]) == before:
            raise KeyError(f"成果记录 {record_id} 不存在")
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        recompute_student_metrics(student, courses_by_id)
        self._rebuild_search_trie(courses_by_id)
        self._gpa_cache_dirty = True
        self._log_action(actor, "DELETE_ACHIEVEMENT", f"删除 {student_id} 成果记录 {record_id}")
        self._persist()
        return self._enrich_student(student, courses_by_id)

    def search(
        self,
        mode: str = "fuzzy",
        target: str = "all",
        query: str = "",
        min_gpa: float | None = None,
        max_gpa: float | None = None,
        course_id: str | None = None,
        min_severity: int | None = None,
    ) -> dict[str, Any]:
        # 保留 Flask 使用的入口，三种查找的实现集中在 services/search.py。
        return search_records(
            self,
            mode=mode,
            target=target,
            query=query,
            min_gpa=min_gpa,
            max_gpa=max_gpa,
            course_id=course_id,
            min_severity=min_severity,
        )

    # ------------------------------------------------------------------
    # Academic Warnings (BinaryHeap Top-K)
    # ------------------------------------------------------------------
    def get_warnings(self, top_k: int = 50, min_risk: float = 15.0) -> dict[str, Any]:
        t0 = time.perf_counter()
        heap = BinaryHeap(is_max=True)
        for stu in self.student_table.values():
            score = float(stu.get("warning_score", 0.0))
            if score >= min_risk:
                heap.push(score, stu)

        ranked = heap.top_k(top_k)
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        items: list[dict[str, Any]] = []
        for _, stu in ranked:
            enriched = self._enrich_student(stu, courses_by_id)
            items.append(enriched)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 4)
        return {
            "items": items,
            "total_flagged": len(heap),
            "metrics": {
                "algorithm": "手写最大堆 BinaryHeap Top-K 优先级提取",
                "heap_size": len(heap),
                "elapsed_ms": elapsed_ms,
            },
        }

    # ------------------------------------------------------------------
    # Simulated Multi-Channel Notifications (Priority Heap Queue + Inbox)
    # ------------------------------------------------------------------
    def _resolve_recipients(
        self,
        scope: str,
        course_id: str | None = None,
        teacher_id: str | None = None,
        recipient_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str]:
        recipients: list[dict[str, Any]] = []
        seen: dict[str, bool] = {}

        def add_teacher(t: dict[str, Any]) -> None:
            tid = t["teacher_id"]
            if tid not in seen:
                seen[tid] = True
                recipients.append(
                    {
                        "id": tid,
                        "name": t["name"],
                        "role": "teacher",
                        "email": t.get("email", ""),
                        "phone": t.get("phone", ""),
                    }
                )

        def add_student(s: dict[str, Any]) -> None:
            sid = s["student_id"]
            if sid not in seen:
                seen[sid] = True
                recipients.append(
                    {
                        "id": sid,
                        "name": s["name"],
                        "role": "student",
                        "email": s.get("email", ""),
                        "phone": s.get("phone", ""),
                    }
                )

        if scope == "all":
            for t in self.teacher_table.values():
                add_teacher(t)
            for s in self.student_table.values():
                add_student(s)
            label = "全院师生"
        elif scope == "all_teachers":
            for t in self.teacher_table.values():
                add_teacher(t)
            label = "全体教师"
        elif scope == "all_students":
            for s in self.student_table.values():
                add_student(s)
            label = "全体学生"
        elif scope == "course":
            cid = (course_id or "").strip().upper()
            for tid in self.graph_index.get_course_teachers(cid):
                t = self.teacher_table.get(tid)
                if t:
                    add_teacher(t)
            for sid in self.graph_index.get_course_students(cid):
                s = self.student_table.get(sid)
                if s:
                    add_student(s)
            label = f"课程 {cid} 全体师生"
        elif scope == "teacher_class":
            tid = (teacher_id or "").strip().upper()
            for sid in self.graph_index.get_teacher_students(tid):
                s = self.student_table.get(sid)
                if s:
                    add_student(s)
            t = self.teacher_table.get(tid)
            label = f"{t['name'] if t else tid} 任教班级学生"
        elif scope == "warning_students":
            for s in self.student_table.values():
                if s.get("warning_score", 0.0) >= 15.0:
                    add_student(s)
                    for enr in s.get("enrollments", []):
                        t = self.teacher_table.get(enr.get("teacher_id", ""))
                        if t:
                            add_teacher(t)
            label = "学业预警学生及任课教师"
        elif scope == "single":
            rid = (recipient_id or "").strip().upper()
            s = self.student_table.get(rid)
            t = self.teacher_table.get(rid)
            if s:
                add_student(s)
                label = f"个人：{s['name']} ({rid})"
            elif t:
                add_teacher(t)
                label = f"个人：{t['name']} ({rid})"
            else:
                raise KeyError(f"未找到收件人 {rid}")
        else:
            raise ValueError(f"不支持的群发范围：{scope}")

        if not recipients:
            raise ValueError("当前所选范围没有可投递的收件人")
        return recipients, label

    def send_notification(self, payload: dict[str, Any], actor: str = "admin", actor_name: str = "教务管理员") -> dict[str, Any]:
        title = str(payload.get("title", "")).strip()
        content = str(payload.get("content", "")).strip()
        if not title or not content:
            raise ValueError("通知标题与正文不能为空")
        channel = str(payload.get("channel", "both")).strip().lower()
        if channel not in ("email", "sms", "both"):
            raise ValueError("通知渠道必须为 email / sms / both")
        priority = str(payload.get("priority", "normal")).strip().lower()
        priority_map = {"urgent": 100, "high": 70, "normal": 30}
        priority_score = priority_map.get(priority, 30)

        scope = str(payload.get("target_scope", "all")).strip()
        recipients, target_label = self._resolve_recipients(
            scope=scope,
            course_id=payload.get("course_id"),
            teacher_id=payload.get("teacher_id"),
            recipient_id=payload.get("recipient_id"),
        )

        # Simulate priority-queue dispatch using hand-written BinaryHeap
        dispatch_heap = BinaryHeap(is_max=True)
        for idx, rec in enumerate(recipients):
            # Teachers slightly prioritized on urgent/high notices
            item_prio = priority_score + (5 if rec["role"] == "teacher" else 0) - idx * 0.001
            dispatch_heap.push(item_prio, rec)

        now_str = _now_str()
        deliveries: list[dict[str, Any]] = []
        while not dispatch_heap.is_empty():
            popped = dispatch_heap.pop()
            if popped is None:
                break
            _, rec = popped
            deliveries.append(
                {
                    "recipient_id": rec["id"],
                    "recipient_name": rec["name"],
                    "recipient_role": rec["role"],
                    "email": rec["email"],
                    "phone": rec["phone"],
                    "channel": channel,
                    "status": "已送达（模拟网关）",
                    "read": False,
                    "delivered_at": now_str,
                }
            )

        notif_id = f"NTF-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{len(self.notifications) + 1:03d}"
        record = {
            "notification_id": notif_id,
            "title": title,
            "content": content,
            "channel": channel,
            "priority": priority,
            "priority_score": priority_score,
            "target_scope": scope,
            "target_label": target_label,
            "sender_id": actor,
            "sender_name": actor_name,
            "created_at": now_str,
            "deliveries": deliveries,
        }
        self.notifications.insert(0, record)
        self._log_action(actor, "SEND_NOTIFICATION", f"[{channel}/{priority}] 发送通知《{title}》至 {target_label}（{len(deliveries)}人）")
        self._persist()
        return self._summarize_notification(record)

    @staticmethod
    def _summarize_notification(record: dict[str, Any]) -> dict[str, Any]:
        deliveries = record.get("deliveries", [])
        read_count = sum(1 for d in deliveries if d.get("read"))
        summary = dict(record)
        summary["total_recipients"] = len(deliveries)
        summary["read_count"] = read_count
        summary["sample_deliveries"] = deliveries[:15]
        return summary

    def list_notifications(self) -> list[dict[str, Any]]:
        return [self._summarize_notification(n) for n in self.notifications]

    def get_inbox(self, user_id: str, role: str) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        unread_count = 0
        for n in self.notifications:
            matched_delivery = None
            for d in n.get("deliveries", []):
                if d.get("recipient_id") == user_id:
                    matched_delivery = d
                    break
            if matched_delivery is not None or role == "admin":
                is_read = matched_delivery.get("read", False) if matched_delivery else True
                if matched_delivery and not is_read:
                    unread_count += 1
                items.append(
                    {
                        "notification_id": n["notification_id"],
                        "title": n["title"],
                        "content": n["content"],
                        "channel": n["channel"],
                        "priority": n["priority"],
                        "target_label": n["target_label"],
                        "sender_name": n.get("sender_name", "系统"),
                        "created_at": n["created_at"],
                        "read": is_read,
                        "delivery": matched_delivery,
                    }
                )
        return {"items": items, "unread_count": unread_count}

    def mark_notification_read(self, notification_id: str, user_id: str) -> dict[str, Any]:
        for n in self.notifications:
            if n["notification_id"] == notification_id:
                for d in n.get("deliveries", []):
                    if d.get("recipient_id") == user_id:
                        d["read"] = True
                        d["status"] = "已读"
                        self._persist()
                        return {"notification_id": notification_id, "user_id": user_id, "read": True}
                return {"notification_id": notification_id, "user_id": user_id, "read": True}
        raise KeyError(f"通知 {notification_id} 不存在")

    # ------------------------------------------------------------------
    # I/O & Audit Logs
    # ------------------------------------------------------------------
    def _draft_dataset(self, payload: dict[str, Any]) -> TeachingService:
        return TeachingService(self.data_path, auto_persist=False, _initial_payload=payload)

    def _commit_dataset(self, draft: TeachingService) -> None:
        # 草稿中的记录和索引已经配套。存档替换成功后，再让后续请求使用同一套数据。
        self._persist(draft.export_payload())
        self.course_table = draft.course_table
        self.teacher_table = draft.teacher_table
        self.student_table = draft.student_table
        self.user_table = draft.user_table
        self.search_trie = draft.search_trie
        self.graph_index = draft.graph_index
        self.audit_logs = draft.audit_logs
        self.notifications = draft.notifications
        self.meta = draft.meta
        self._gpa_sorted_cache = []
        self._gpa_cache_dirty = True

    def import_json_payload(self, payload: dict[str, Any], actor: str = "admin") -> dict[str, Any]:
        validate_backup_payload(payload)
        with self.write_lock:
            try:
                draft = self._draft_dataset(payload)
                draft._log_action(actor, "IMPORT_JSON", f"导入 JSON 数据集：{draft.course_table.size} 门课程、{draft.student_table.size} 名学生")
                overview = draft.get_overview()
            except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"备份内容无效：{exc}") from exc
            self._commit_dataset(draft)
            return overview

    def export_csv(self, entity: str) -> tuple[bytes, str]:
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        students = sort_records(self.student_table.values(), [(lambda s: s["student_id"], False)], "merge").items
        teachers = sort_records(self.teacher_table.values(), [(lambda t: t["teacher_id"], False)], "merge").items

        if entity == "students":
            return export_students_csv(students), "students_export.csv"
        if entity == "teachers":
            return export_teachers_csv(teachers, courses_by_id), "teachers_export.csv"
        if entity == "grades":
            return export_grades_csv(students, courses_by_id), "grades_export.csv"
        raise ValueError(f"不支持导出的 CSV 类型：{entity}")

    def import_csv_bytes(self, entity: str, raw_bytes: bytes, actor: str = "admin") -> dict[str, Any]:
        rows = parse_csv_bytes(raw_bytes)
        if not rows:
            raise ValueError("CSV 文件内容为空")
        if entity not in ("students", "grades"):
            raise ValueError("目前支持导入 students 或 grades 类型 CSV")
        with self.write_lock:
            draft = self._draft_dataset(self.export_payload())
            result = draft._apply_csv_rows(entity, rows)
            draft.rebuild_indexes()
            draft._log_action(actor, "IMPORT_CSV", f"导入 {entity} CSV：新增 {result['created']} 条，更新 {result['updated']} 条")
            self._commit_dataset(draft)
            return result

    def _apply_csv_rows(self, entity: str, rows: list[dict[str, str]]) -> dict[str, int]:
        courses_by_id = {c["course_id"]: c for c in self.course_table.values()}
        updated = 0
        created = 0

        if entity == "students":
            for row in rows:
                sid = (row.get("学号") or row.get("student_id") or "").strip().upper()
                name = (row.get("姓名") or row.get("name") or "").strip()
                if not sid or not name:
                    continue
                existing = self.student_table.get(sid)
                if existing:
                    existing["name"] = name
                    if row.get("班级") or row.get("class_name"):
                        existing["class_name"] = row.get("班级") or row.get("class_name") or existing["class_name"]
                    if row.get("邮箱") or row.get("email"):
                        existing["email"] = row.get("邮箱") or row.get("email") or existing["email"]
                    if row.get("手机") or row.get("phone"):
                        existing["phone"] = row.get("手机") or row.get("phone") or existing["phone"]
                    updated += 1
                else:
                    default_cid = next(iter(courses_by_id.keys()), "CS101")
                    t_list = self.graph_index.get_course_teachers(default_cid)
                    stu = {
                        "student_id": sid,
                        "name": name,
                        "class_name": row.get("班级") or row.get("class_name") or "计科2401",
                        "major": row.get("专业") or row.get("major") or "计算机科学与技术",
                        "grade_year": row.get("年级") or row.get("grade_year") or "2024级",
                        "email": row.get("邮箱") or row.get("email") or f"{sid.lower()}@stu.smartteach.edu.cn",
                        "phone": row.get("手机") or row.get("phone") or "13900009999",
                        "enrollments": [
                            {
                                "course_id": default_cid,
                                "teacher_id": t_list[0] if t_list else "",
                                "attendance_score": 90.0,
                                "homework_score": 85.0,
                                "regular_score": 87.0,
                                "exam_score": 82.0,
                                "final_score": 84.0,
                                "grade_point": 3.3,
                                "manual_regular_override": False,
                            }
                        ],
                        "attendance_records": [],
                        "misconduct_records": [],
                        "achievements": [],
                    }
                    recompute_student_metrics(stu, courses_by_id)
                    self.student_table.put(sid, stu)
                    self.user_table.put(
                        sid,
                        {
                            "user_id": sid,
                            "role": "student",
                            "name": name,
                            "password_hash": hash_password("123456", "student_salt_2026"),
                        },
                    )
                    created += 1
        else:  # 成绩文件只修改已有选课。
            for row_number, row in enumerate(rows, start=2):
                sid = (row.get("学号") or row.get("student_id") or "").strip().upper()
                cid = (row.get("课程号") or row.get("course_id") or "").strip().upper()
                stu = self.student_table.get(sid)
                if not stu or not cid:
                    continue
                for enr in stu.get("enrollments", []):
                    if enr["course_id"] == cid:
                        fields = {}
                        for header, field in (("作业分", "homework_score"), ("期末分", "exam_score")):
                            value = row.get(header) or row.get(field)
                            if value:
                                fields[field] = value
                        if not fields:
                            break
                        try:
                            old_homework = enr.get("homework_score")
                            old_override = enr.get("manual_regular_override", False)
                            apply_grade_input(enr, fields)
                            # 原样导回本系统的成绩表时，作业分没有改动，保留手工平时分。
                            if enr.get("homework_score") == old_homework:
                                enr["manual_regular_override"] = old_override
                        except ValueError as exc:
                            raise ValueError(f"CSV 第 {row_number} 条记录的成绩有误：{exc}") from exc
                        recompute_student_metrics(stu, courses_by_id)
                        updated += 1
                        break
        return {"created": created, "updated": updated}

    def get_logs(self) -> dict[str, Any]:
        return {
            "logs": self.audit_logs.to_list(limit=120, reverse=True),
            "ds_stats": self.get_ds_stats(),
        }
