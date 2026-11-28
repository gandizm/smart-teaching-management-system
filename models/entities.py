"""Domain models, scoring formulas, and password security helpers."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

MISCONDUCT_LABELS: dict[int, str] = {
    0: "无不良记录",
    1: "轻微",
    2: "一般",
    3: "严重",
}

MISCONDUCT_WEIGHTS: dict[int, int] = {
    0: 0,
    1: 10,
    2: 25,
    3: 50,
}

ACHIEVEMENT_WEIGHTS: dict[str, int] = {
    "校级": 10,
    "省级": 20,
    "国家级": 35,
    "国际级": 50,
}

ATTENDANCE_POINTS: dict[str, float] = {
    "出勤": 100.0,
    "请假": 85.0,
    "迟到": 75.0,
    "缺勤": 0.0,
}


def score_to_grade_point(score: float) -> float:
    """Convert 100-point final score to standard 4.0 GPA scale."""
    if score >= 90:
        return 4.0
    if score >= 85:
        return 3.7
    if score >= 82:
        return 3.3
    if score >= 78:
        return 3.0
    if score >= 75:
        return 2.7
    if score >= 72:
        return 2.3
    if score >= 68:
        return 2.0
    if score >= 64:
        return 1.5
    if score >= 60:
        return 1.0
    return 0.0


def hash_password(password: str, salt: str | None = None) -> str:
    """Create salted PBKDF2-HMAC-SHA256 password hash."""
    actual_salt = salt or secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        12000,
    ).hex()
    return f"{actual_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification against salted PBKDF2-HMAC-SHA256 hash."""
    if "$" not in stored_hash:
        return False
    salt, _ = stored_hash.split("$", 1)
    candidate = hash_password(password, salt)
    return hmac.compare_digest(candidate, stored_hash)


def recompute_teacher_metrics(teacher: dict[str, Any]) -> dict[str, Any]:
    """Recompute teacher workload metrics from teaching/homework/QA logs."""
    teaching_hours = sum(int(item.get("hours", 2)) for item in teacher.get("teaching_sessions", []))
    homework_batches = len(teacher.get("homework_reviews", []))
    homework_graded = sum(int(item.get("graded_count", 0)) for item in teacher.get("homework_reviews", []))
    qa_count = len(teacher.get("qa_sessions", []))
    qa_students = sum(int(item.get("student_count", 1)) for item in teacher.get("qa_sessions", []))
    workload_score = homework_graded + qa_students * 2 + teaching_hours * 3

    teacher["teaching_hours"] = teaching_hours
    teacher["homework_batches"] = homework_batches
    teacher["homework_graded_total"] = homework_graded
    teacher["qa_count"] = qa_count
    teacher["qa_students_total"] = qa_students
    teacher["workload_score"] = workload_score
    return teacher


def recompute_student_metrics(student: dict[str, Any], courses_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Recompute enrollment scores, GPA, attendance rate, misconduct/achievement totals, and warning risk."""
    attendance_records: list[dict[str, Any]] = student.get("attendance_records", [])
    att_by_course: dict[str, list[dict[str, Any]]] = {}
    absent_count = 0
    late_count = 0
    present_count = 0
    leave_count = 0

    for rec in attendance_records:
        cid = rec.get("course_id", "")
        att_by_course.setdefault(cid, []).append(rec)
        status = rec.get("status", "出勤")
        if status == "缺勤":
            absent_count += 1
        elif status == "迟到":
            late_count += 1
        elif status == "请假":
            leave_count += 1
        else:
            present_count += 1

    total_att = len(attendance_records)
    absence_rate = round(absent_count / total_att, 4) if total_att > 0 else 0.0
    if total_att > 0:
        attendance_rate = round(
            max(0.0, (total_att - absent_count - 0.4 * late_count - 0.1 * leave_count) / total_att * 100.0),
            1,
        )
    else:
        attendance_rate = 100.0

    total_credits = 0.0
    weighted_gp = 0.0
    score_sum = 0.0
    failed_count = 0
    enrollments = student.get("enrollments", [])

    for enr in enrollments:
        cid = enr["course_id"]
        course = courses_by_id.get(cid, {})
        reg_w = float(course.get("regular_weight", 0.4))
        exam_w = float(course.get("exam_weight", 0.6))
        credits = float(course.get("credits", 3.0))

        course_att = att_by_course.get(cid, [])
        if course_att:
            pts = [ATTENDANCE_POINTS.get(r.get("status", "出勤"), 100.0) for r in course_att]
            enr["attendance_score"] = round(sum(pts) / len(pts), 1)
        else:
            enr["attendance_score"] = round(float(enr.get("attendance_score", 92.0)), 1)

        enr["homework_score"] = round(float(enr.get("homework_score", 85.0)), 1)
        if not enr.get("manual_regular_override"):
            enr["regular_score"] = round(enr["attendance_score"] * 0.4 + enr["homework_score"] * 0.6, 1)
        else:
            enr["regular_score"] = round(float(enr.get("regular_score", 85.0)), 1)

        enr["exam_score"] = round(float(enr.get("exam_score", 80.0)), 1)
        enr["final_score"] = round(enr["regular_score"] * reg_w + enr["exam_score"] * exam_w, 1)
        gp = score_to_grade_point(enr["final_score"])
        enr["grade_point"] = gp

        if enr["final_score"] < 60.0:
            failed_count += 1
        total_credits += credits
        weighted_gp += gp * credits
        score_sum += enr["final_score"]

    gpa = round(weighted_gp / total_credits, 2) if total_credits > 0 else 0.0
    avg_score = round(score_sum / len(enrollments), 1) if enrollments else 0.0

    misconducts = student.get("misconduct_records", [])
    max_sev = 0
    misconduct_score = 0
    for m in misconducts:
        sev = int(m.get("severity", 1))
        sev = max(1, min(3, sev))
        m["severity"] = sev
        m["severity_label"] = MISCONDUCT_LABELS.get(sev, "轻微")
        if sev > max_sev:
            max_sev = sev
        misconduct_score += MISCONDUCT_WEIGHTS.get(sev, 10)

    achievements = student.get("achievements", [])
    achievement_score = 0
    for a in achievements:
        lvl = a.get("level", "校级")
        pts = ACHIEVEMENT_WEIGHTS.get(lvl, 10)
        a["points"] = pts
        achievement_score += pts

    reasons: list[str] = []
    risk = 0.0
    if failed_count > 0:
        risk += failed_count * 35.0
        reasons.append(f"存在 {failed_count} 门课程不及格")
    if enrollments and gpa < 2.0:
        risk += (2.0 - gpa) * 20.0
        reasons.append(f"综合绩点偏低 ({gpa:.2f})")
    if total_att >= 3 and absence_rate >= 0.15:
        risk += absence_rate * 100.0 * 0.8
        reasons.append(f"缺勤率偏高 ({round(absence_rate * 100, 1)}%)")
    if misconduct_score > 0:
        risk += misconduct_score * 0.6
        reasons.append(f"存在不良记录 ({MISCONDUCT_LABELS.get(max_sev, '轻微')})")

    warning_score = round(risk, 1)
    if warning_score >= 60:
        warning_level = "高危"
    elif warning_score >= 30:
        warning_level = "中危"
    elif warning_score >= 15:
        warning_level = "关注"
    else:
        warning_level = "正常"

    student["gpa"] = gpa
    student["avg_score"] = avg_score
    student["failed_count"] = failed_count
    student["attendance_summary"] = {
        "total": total_att,
        "present": present_count,
        "leave": leave_count,
        "late": late_count,
        "absent": absent_count,
        "absence_rate": round(absence_rate * 100, 1),
        "attendance_rate": attendance_rate,
    }
    student["attendance_rate"] = attendance_rate
    student["misconduct_count"] = len(misconducts)
    student["max_misconduct_severity"] = max_sev
    student["max_misconduct_label"] = MISCONDUCT_LABELS.get(max_sev, "无不良记录")
    student["misconduct_score"] = misconduct_score
    student["achievement_count"] = len(achievements)
    student["achievement_score"] = achievement_score
    student["warning_score"] = warning_score
    student["warning_level"] = warning_level
    student["warning_reasons"] = reasons
    return student
