"""把成绩请求中的录入值写到一条选课记录，派生分数由模型重算。"""

from __future__ import annotations

from math import isfinite
from typing import Any


def apply_grade_input(enrollment: dict[str, Any], payload: dict[str, Any]) -> None:
    """录入考勤、作业、平时和期末分，未提供或为 None 的字段沿用原值。"""
    component_fields = ("homework_score", "attendance_score")
    updates = {}
    for field in component_fields:
        if field in payload and payload[field] is not None:
            updates[field] = _score(payload[field])
            updates["manual_regular_override"] = False

    # 请用单独的平时分字段手工覆盖。请求含分项字段时按分项处理。
    if "regular_score" in payload and payload["regular_score"] is not None:
        if all(field not in payload for field in component_fields):
            updates["regular_score"] = _score(payload["regular_score"])
            updates["manual_regular_override"] = True

    if "exam_score" in payload and payload["exam_score"] is not None:
        updates["exam_score"] = _score(payload["exam_score"])

    enrollment.update(updates)


def _score(value: Any) -> float:
    """接受表单数字和数字字符串，按现有规则保留一位小数。"""
    try:
        score = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("成绩必须是 0 到 100 之间的数字") from exc
    if not isfinite(score) or not 0 <= score <= 100:
        raise ValueError("成绩必须在 0 到 100 之间")
    return round(score, 1)
