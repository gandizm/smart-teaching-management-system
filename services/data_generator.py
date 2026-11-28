"""Deterministic realistic demo data generator (>=3 teachers & >=70 students per course)."""

from __future__ import annotations

import random
from typing import Any

from models.entities import (
    hash_password,
    recompute_student_metrics,
    recompute_teacher_metrics,
)

SURNAMES = list("张王李刘陈杨赵黄周吴徐孙朱马胡郭林何高罗郑梁谢宋唐许韩冯邓曹彭曾肖田董袁潘于蒋蔡余杜叶程魏")
GIVEN_CHARS = list("伟芳娜敏静秀英丽强磊军洋勇艳杰涛明超霞平刚桂英华晨宇轩梓涵浩宇雨泽欣怡嘉诚思远子墨若曦文博")

ACHIEVEMENT_CATALOG = [
    ("竞赛", "全国大学生程序设计竞赛 (ICPC)", "国家级"),
    ("竞赛", "蓝桥杯全国软件和信息技术专业人才大赛", "省级"),
    ("竞赛", "全国大学生数学建模竞赛", "国家级"),
    ("获奖", "校级一等学业奖学金", "校级"),
    ("获奖", "国家励志奖学金", "国家级"),
    ("获奖", "优秀学生干部荣誉称号", "校级"),
    ("学术交流", "CCF 中国计算机大会 (CNCC) 青年论坛墙报展示", "国家级"),
    ("学术交流", "IEEE 国际算法与软件工程研讨会学术交流", "国际级"),
    ("学术交流", "省高校人工智能与数据结构前沿夏令营", "省级"),
]

MISCONDUCT_CATALOG = [
    (1, "实验课未按规定提交签到与实验报告"),
    (1, "课堂使用手机娱乐被任课教师提醒"),
    (2, "连续两次无故缺席核心课程教学点名"),
    (2, "课程作业查重率偏高，经核查存在部分雷同"),
    (3, "期中测验存在违纪行为，给予通报批评"),
]


def _make_name(rng: random.Random, used_names: set[str]) -> str:
    for _ in range(20):
        surname = rng.choice(SURNAMES)
        length = 1 if rng.random() < 0.35 else 2
        given = "".join(rng.choice(GIVEN_CHARS) for _ in range(length))
        full = surname + given
        if full not in used_names:
            used_names.add(full)
            return full
    return f"{rng.choice(SURNAMES)}{rng.choice(GIVEN_CHARS)}{rng.randint(10, 99)}"


def generate_demo_dataset(seed: int = 2026) -> dict[str, Any]:
    """Generate 4 courses, 16 teachers (4/course), 160 students (>=80/course)."""
    rng = random.Random(seed)
    used_names: set[str] = set()

    courses: list[dict[str, Any]] = [
        {
            "course_id": "CS101",
            "name": "数据结构与算法基础",
            "credits": 4.0,
            "semester": "2026-2027 秋",
            "regular_weight": 0.4,
            "exam_weight": 0.6,
            "description": "线性表、树、图、哈希表、排序与经典算法设计与复杂度分析",
        },
        {
            "course_id": "CS102",
            "name": "计算机组成原理",
            "credits": 3.5,
            "semester": "2026-2027 秋",
            "regular_weight": 0.4,
            "exam_weight": 0.6,
            "description": "指令系统、CPU 流水线、存储层次结构与总线系统",
        },
        {
            "course_id": "CS201",
            "name": "操作系统",
            "credits": 3.5,
            "semester": "2026-2027 秋",
            "regular_weight": 0.35,
            "exam_weight": 0.65,
            "description": "进程调度、内存管理、文件系统与并发同步机制",
        },
        {
            "course_id": "CS202",
            "name": "计算机网络",
            "credits": 3.0,
            "semester": "2026-2027 秋",
            "regular_weight": 0.4,
            "exam_weight": 0.6,
            "description": "TCP/IP 协议栈、路由算法、拥塞控制与网络安全基础",
        },
    ]
    courses_by_id = {c["course_id"]: c for c in courses}

    teacher_titles = ["教授", "副教授", "讲师", "副教授"]
    teachers: list[dict[str, Any]] = []
    course_teacher_ids: dict[str, list[str]] = {c["course_id"]: [] for c in courses}

    t_idx = 1
    for c_idx, course in enumerate(courses):
        cid = course["course_id"]
        for slot in range(4):  # 4 teachers per course (>= 3)
            tid = f"T{1000 + t_idx}"
            t_idx += 1
            name = _make_name(rng, used_names)
            eval_score = round(rng.uniform(81.5, 97.8), 1)
            teaching_sessions = [
                {
                    "session_id": f"TS-{tid}-01",
                    "course_id": cid,
                    "date": f"2026-10-{10 + slot:02d}",
                    "topic": f"{course['name']}核心章节精讲（第{slot + 1}周）",
                    "hours": 2,
                    "notes": "课堂互动良好，随堂测验完成率高",
                },
                {
                    "session_id": f"TS-{tid}-02",
                    "course_id": cid,
                    "date": f"2026-11-{12 + slot:02d}",
                    "topic": f"{course['name']}实验设计与算法剖析",
                    "hours": 3 if slot % 2 == 0 else 2,
                    "notes": "开展分组讨论与现场代码演示",
                },
            ]
            homework_reviews = [
                {
                    "review_id": f"HW-{tid}-01",
                    "course_id": cid,
                    "date": f"2026-10-{18 + slot:02d}",
                    "title": "第一次课后编程与理论作业",
                    "graded_count": rng.randint(20, 26),
                    "avg_score": round(rng.uniform(76.0, 91.0), 1),
                    "notes": "重点批注时间复杂度分析与边界条件",
                },
                {
                    "review_id": f"HW-{tid}-02",
                    "course_id": cid,
                    "date": f"2026-11-{16 + slot:02d}",
                    "title": "阶段综合实验作业",
                    "graded_count": rng.randint(19, 25),
                    "avg_score": round(rng.uniform(78.0, 93.0), 1),
                    "notes": "完成全部代码审阅与逐人反馈",
                },
            ]
            qa_sessions = [
                {
                    "qa_id": f"QA-{tid}-01",
                    "course_id": cid,
                    "date": f"2026-11-{10 + slot:02d}",
                    "topic": "重难点答疑与考前专题辅导",
                    "student_count": rng.randint(5, 14),
                    "duration_minutes": rng.choice([45, 60, 90]),
                    "notes": "针对基础薄弱同学进行一对一梳理",
                }
            ]
            if slot % 2 == 0:
                qa_sessions.append(
                    {
                        "qa_id": f"QA-{tid}-02",
                        "course_id": cid,
                        "date": f"2026-11-{20 + slot:02d}",
                        "topic": "课程项目算法优化答疑",
                        "student_count": rng.randint(6, 12),
                        "duration_minutes": 60,
                        "notes": "指导学生手写数据结构调优",
                    }
                )

            teacher = {
                "teacher_id": tid,
                "name": name,
                "title": teacher_titles[(c_idx + slot) % len(teacher_titles)],
                "department": "计算机科学与技术学院",
                "email": f"{tid.lower()}@smartteach.edu.cn",
                "phone": f"138{10000000 + t_idx:08d}",
                "course_ids": [cid],
                "evaluation_score": eval_score,
                "teaching_sessions": teaching_sessions,
                "homework_reviews": homework_reviews,
                "qa_sessions": qa_sessions,
            }
            recompute_teacher_metrics(teacher)
            teachers.append(teacher)
            course_teacher_ids[cid].append(tid)

    # 160 students; each student takes 2 or 3 courses so every course has ~90-100 students (>= 70)
    students: list[dict[str, Any]] = []
    classes = ["计科2401", "计科2402", "计科2403", "计科2404"]
    course_ids = [c["course_id"] for c in courses]

    for idx in range(1, 161):
        sid = f"S2024{idx:03d}"
        name = _make_name(rng, used_names)
        class_name = classes[(idx - 1) % len(classes)]

        # Deterministic course assignment: 2 primary + 1 extra for ~40% students -> ~96 students per course
        c1 = course_ids[(idx - 1) % 4]
        c2 = course_ids[(idx) % 4]
        assigned_courses = [c1, c2]
        if idx % 5 in (0, 2):
            c3 = course_ids[(idx + 1) % 4]
            if c3 not in assigned_courses:
                assigned_courses.append(c3)

        # Tier students into realistic academic profiles (with ~11% warning-risk profile)
        is_risk_profile = idx % 9 == 0
        is_top_profile = (not is_risk_profile) and (idx % 4 == 1)

        enrollments: list[dict[str, Any]] = []
        attendance_records: list[dict[str, Any]] = []
        for c_offset, cid in enumerate(assigned_courses):
            t_pool = course_teacher_ids[cid]
            assigned_tid = t_pool[(idx + c_offset) % len(t_pool)]

            if is_risk_profile:
                hw = round(rng.uniform(52.0, 74.0), 1)
                exam = round(rng.uniform(38.0, 63.0), 1)
                statuses = ["出勤", "出勤", "缺勤", "迟到"]
            elif is_top_profile:
                hw = round(rng.uniform(88.0, 98.0), 1)
                exam = round(rng.uniform(86.0, 97.5), 1)
                statuses = ["出勤", "出勤", "出勤", "出勤"]
            else:
                hw = round(rng.uniform(72.0, 92.0), 1)
                exam = round(rng.uniform(66.0, 89.0), 1)
                statuses = ["出勤", "出勤", "出勤", "请假" if rng.random() < 0.1 else "出勤"]

            for w in range(1, 5):
                status = rng.choice(statuses)
                attendance_records.append(
                    {
                        "record_id": f"ATT-{sid}-{cid}-{w}",
                        "course_id": cid,
                        "date": f"2026-11-{w * 5:02d}",
                        "status": status,
                        "remark": "常规课堂点名" if status == "出勤" else f"第{w}次课堂考勤:{status}",
                    }
                )

            enrollments.append(
                {
                    "course_id": cid,
                    "teacher_id": assigned_tid,
                    "attendance_score": 90.0,
                    "homework_score": hw,
                    "regular_score": 85.0,
                    "exam_score": exam,
                    "final_score": 82.0,
                    "grade_point": 3.0,
                    "manual_regular_override": False,
                }
            )

        misconduct_records: list[dict[str, Any]] = []
        if is_risk_profile or idx % 13 == 0:
            sev, desc = rng.choice(MISCONDUCT_CATALOG)
            if is_risk_profile and rng.random() < 0.55:
                sev, desc = rng.choice([m for m in MISCONDUCT_CATALOG if m[0] >= 2])
            misconduct_records.append(
                {
                    "record_id": f"MC-{sid}-01",
                    "date": f"2026-11-{rng.randint(3, 24):02d}",
                    "severity": sev,
                    "description": desc,
                    "handler": "教务处",
                }
            )

        achievements: list[dict[str, Any]] = []
        if is_top_profile or (not is_risk_profile and idx % 5 == 0):
            count = 2 if is_top_profile and idx % 3 == 0 else 1
            chosen = rng.sample(ACHIEVEMENT_CATALOG, k=count)
            for a_i, (category, title, level) in enumerate(chosen, start=1):
                achievements.append(
                    {
                        "record_id": f"ACH-{sid}-{a_i:02d}",
                        "category": category,
                        "title": title,
                        "level": level,
                        "date": f"2026-{rng.randint(5, 11):02d}-{rng.randint(10, 26):02d}",
                        "remark": "学院审核认证通过",
                    }
                )

        student = {
            "student_id": sid,
            "name": name,
            "class_name": class_name,
            "major": "计算机科学与技术",
            "grade_year": "2024级",
            "email": f"{sid.lower()}@stu.smartteach.edu.cn",
            "phone": f"139{20240000 + idx:08d}",
            "enrollments": enrollments,
            "attendance_records": attendance_records,
            "misconduct_records": misconduct_records,
            "achievements": achievements,
        }
        recompute_student_metrics(student, courses_by_id)
        students.append(student)

    # Salted PBKDF2 user accounts for role authentication
    admin_hash = hash_password("admin123", "admin_salt_2026")
    teacher_default_hash = hash_password("123456", "teacher_salt_2026")
    student_default_hash = hash_password("123456", "student_salt_2026")
    users: list[dict[str, Any]] = [
        {
            "user_id": "admin",
            "role": "admin",
            "name": "教务管理员",
            "password_hash": admin_hash,
        }
    ]
    for t in teachers:
        users.append(
            {
                "user_id": t["teacher_id"],
                "role": "teacher",
                "name": t["name"],
                "password_hash": teacher_default_hash,
            }
        )
    for s in students:
        users.append(
            {
                "user_id": s["student_id"],
                "role": "student",
                "name": s["name"],
                "password_hash": student_default_hash,
            }
        )

    sample_notifications = [
        {
            "notification_id": "NTF-20261125-001",
            "title": "关于开展2026秋学期期中教学检查与算法实践周的通知",
            "content": "请各任课教师于本周五前完成期中作业批改与课堂考勤核对，并组织学生参加数据结构算法基准实验开放日。",
            "channel": "both",
            "priority": "high",
            "priority_score": 70,
            "target_scope": "all",
            "target_label": "全院师生",
            "sender_id": "admin",
            "sender_name": "教务管理员",
            "created_at": "2026-11-25 09:30:00",
            "deliveries": [
                {
                    "recipient_id": t["teacher_id"],
                    "recipient_name": t["name"],
                    "recipient_role": "teacher",
                    "email": t["email"],
                    "phone": t["phone"],
                    "channel": "both",
                    "status": "已读" if i < 6 else "已送达",
                    "read": i < 6,
                    "delivered_at": "2026-11-25 09:30:02",
                }
                for i, t in enumerate(teachers[:8])
            ]
            + [
                {
                    "recipient_id": s["student_id"],
                    "recipient_name": s["name"],
                    "recipient_role": "student",
                    "email": s["email"],
                    "phone": s["phone"],
                    "channel": "both",
                    "status": "已读" if i < 5 else "已送达",
                    "read": i < 5,
                    "delivered_at": "2026-11-25 09:30:03",
                }
                for i, s in enumerate(students[:12])
            ],
        }
    ]

    return {
        "meta": {
            "version": "1.0.0",
            "seed": seed,
            "generated_at": "2026-11-27 22:00:00",
        },
        "courses": courses,
        "teachers": teachers,
        "students": students,
        "users": users,
        "notifications": sample_notifications,
        "audit_logs": [
            {
                "timestamp": "2026-11-27 22:00:00",
                "actor": "system",
                "action": "INIT_DATASET",
                "detail": "初始化 4 门课程、16 名教师（每门 4 人 ≥ 3）、160 名学生仿真教学数据",
            }
        ],
    }
