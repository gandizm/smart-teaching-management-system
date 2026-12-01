"""JSON and CSV import/export persistence layer with Windows-safe UTF-8/UTF-8-SIG handling."""

from __future__ import annotations

import csv
import io
import json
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
    reader = csv.DictReader(io.StringIO(text))
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]
