"""JSON and CSV import/export persistence layer with Windows-safe UTF-8/UTF-8-SIG handling."""

from __future__ import annotations

import csv
import io
import json
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


def save_json_file(filepath: Path, payload: dict[str, Any]) -> None:
    """写完同目录的临时文件再替换正式 JSON，写入中断时保留上次存档。"""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=filepath.parent, prefix=".saving-", suffix=".json", delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2)
        temporary.replace(filepath)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def load_json_file(filepath: Path) -> dict[str, Any]:
    """Load dataset from JSON."""
    with filepath.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_backup_payload(payload: dict[str, Any]) -> None:
    """检查恢复时必须读取的字段，同时允许旧备份省略可选集合。"""
    def records(parent: dict[str, Any], key: str, *text_fields: str) -> list[dict[str, Any]]:
        items = parent.get(key, [])
        if not isinstance(items, list):
            raise ValueError(f"{key} 必须是列表")
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"{key} 第 {index} 条必须是对象")
            for field in text_fields:
                if not isinstance(item.get(field), str) or not item[field].strip():
                    raise ValueError(f"{key} 第 {index} 条缺少有效的 {field}")
        return items

    def finite_numbers(record: dict[str, Any], *fields: str) -> None:
        for field in fields:
            if field in record and not isfinite(float(record[field])):
                raise ValueError(f"{field} 必须是有限数字")

    if not isinstance(payload, dict) or "courses" not in payload or "students" not in payload:
        raise ValueError("JSON 格式无效：缺少 courses 或 students 字段")
    if not isinstance(payload.get("meta", {}), dict):
        raise ValueError("meta 必须是对象")

    try:
        # Python 的解析器接受 NaN 和无穷大，浏览器无法读取含这些值的 JSON。
        json.dumps(payload, allow_nan=False)
        for course in records(payload, "courses", "course_id", "name"):
            finite_numbers(course, "credits", "regular_weight", "exam_weight")
        for teacher in records(payload, "teachers", "teacher_id", "name"):
            finite_numbers(teacher, "evaluation_score")
            course_ids = teacher.get("course_ids", [])
            if not isinstance(course_ids, list) or any(not isinstance(cid, str) for cid in course_ids):
                raise ValueError("教师的 course_ids 必须是课程号列表")
            for key in ("teaching_sessions", "homework_reviews", "qa_sessions"):
                records(teacher, key)
        for student in records(payload, "students", "student_id", "name"):
            for enrollment in records(student, "enrollments", "course_id"):
                finite_numbers(enrollment, "attendance_score", "homework_score", "regular_score", "exam_score")
            for key in ("attendance_records", "misconduct_records", "achievements"):
                records(student, key)
        records(payload, "users", "user_id", "name", "role", "password_hash")
        records(payload, "audit_logs")
        for notice in records(payload, "notifications", "notification_id", "title", "content",
                              "channel", "priority", "target_label", "created_at"):
            records(notice, "deliveries", "recipient_id")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"备份内容无效：{exc}") from exc


def export_students_csv(students: list[dict[str, Any]]) -> bytes:
    """Export student summary records to UTF-8-SIG CSV bytes (Excel-friendly)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "学号",
            "姓名",
            "班级",
            "专业",
            "年级",
            "邮箱",
            "手机",
            "选修课程数",
            "综合绩点(GPA)",
            "平均总评",
            "出勤率(%)",
            "不良记录数",
            "最高不良等级",
            "获奖竞赛成果数",
            "成果加权分",
            "学业预警等级",
        ]
    )
    for s in students:
        writer.writerow(
            [
                s["student_id"],
                s["name"],
                s.get("class_name", ""),
                s.get("major", ""),
                s.get("grade_year", ""),
                s.get("email", ""),
                s.get("phone", ""),
                len(s.get("enrollments", [])),
                s.get("gpa", 0.0),
                s.get("avg_score", 0.0),
                s.get("attendance_rate", 100.0),
                s.get("misconduct_count", 0),
                s.get("max_misconduct_label", "无不良记录"),
                s.get("achievement_count", 0),
                s.get("achievement_score", 0),
                s.get("warning_level", "正常"),
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def export_teachers_csv(teachers: list[dict[str, Any]], courses_by_id: dict[str, dict[str, Any]]) -> bytes:
    """Export teacher records to UTF-8-SIG CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "工号",
            "姓名",
            "职称",
            "所属学院",
            "邮箱",
            "手机",
            "任教课程",
            "授课效果评价",
            "授课学时",
            "批改作业份数",
            "答疑人次",
            "综合工作量评分",
        ]
    )
    for t in teachers:
        c_names = ";".join(
            f"{cid}:{courses_by_id.get(cid, {}).get('name', cid)}" for cid in t.get("course_ids", [])
        )
        writer.writerow(
            [
                t["teacher_id"],
                t["name"],
                t.get("title", ""),
                t.get("department", ""),
                t.get("email", ""),
                t.get("phone", ""),
                c_names,
                t.get("evaluation_score", 0.0),
                t.get("teaching_hours", 0),
                t.get("homework_graded_total", 0),
                t.get("qa_students_total", 0),
                t.get("workload_score", 0),
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def export_grades_csv(students: list[dict[str, Any]], courses_by_id: dict[str, dict[str, Any]]) -> bytes:
    """Export flattened student-course grade sheet to UTF-8-SIG CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "学号",
            "姓名",
            "班级",
            "课程号",
            "课程名称",
            "任课教师工号",
            "考勤分",
            "作业分",
            "平时分",
            "期末分",
            "总评成绩",
            "课程绩点",
        ]
    )
    for s in students:
        for enr in s.get("enrollments", []):
            cid = enr["course_id"]
            cname = courses_by_id.get(cid, {}).get("name", cid)
            writer.writerow(
                [
                    s["student_id"],
                    s["name"],
                    s.get("class_name", ""),
                    cid,
                    cname,
                    enr.get("teacher_id", ""),
                    enr.get("attendance_score", 0.0),
                    enr.get("homework_score", 0.0),
                    enr.get("regular_score", 0.0),
                    enr.get("exam_score", 0.0),
                    enr.get("final_score", 0.0),
                    enr.get("grade_point", 0.0),
                ]
            )
    return buf.getvalue().encode("utf-8-sig")


def parse_csv_bytes(raw_bytes: bytes) -> list[dict[str, str]]:
    """Decode CSV bytes supporting utf-8-sig, utf-8, and gbk."""
    text: str | None = None
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("无法识别 CSV 文件编码，请使用 UTF-8 或 GBK 编码保存")
    reader = csv.DictReader(io.StringIO(text), strict=True)
    rows = []
    try:
        for row in reader:
            if None in row:
                raise ValueError(f"CSV 第 {reader.line_num} 行的列数超过表头")
            rows.append({key.strip(): (value or "").strip() for key, value in row.items()})
    except csv.Error as exc:
        raise ValueError(f"CSV 第 {reader.line_num} 行的格式有误：{exc}") from exc
    return rows
