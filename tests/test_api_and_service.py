"""End-to-end tests for TeachingService and Flask REST API."""

import json
from pathlib import Path

import pytest

from app import create_app


def _make_client(tmp_path):
    db_file = tmp_path / "test_db.json"
    flask_app = create_app(data_path=db_file, auto_persist=True)
    flask_app.config["TESTING"] = True
    return flask_app.test_client(), flask_app.config["TEACHING_SERVICE"]


def test_default_dataset_compliance_and_overview(tmp_path):
    client, _ = _make_client(tmp_path)
    resp = client.get("/api/overview")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["ok"] is True
    kpi = payload["data"]["kpi"]
    assert kpi["course_count"] >= 4
    assert kpi["compliance_passed"] is True
    for c in payload["data"]["course_compliance"]:
        assert c["teacher_count"] >= 3
        assert c["student_count"] >= 70


def test_teaching_and_learning_actions_cascade_recalculation(tmp_path):
    client, _ = _make_client(tmp_path)

    # 1. Teacher logs teaching/homework/QA
    res_t = client.post(
        "/api/teachers/T1001/teaching",
        json={"course_id": "CS101", "topic": "图论与最小生成树", "hours": 3},
    )
    assert res_t.status_code == 201
    assert res_t.get_json()["data"]["teaching_hours"] >= 3

    res_hw = client.post(
        "/api/teachers/T1001/homework",
        json={"course_id": "CS101", "title": "手写哈希表作业", "graded_count": 30, "avg_score": 88},
    )
    assert res_hw.status_code == 201

    # 2. Student grade, attendance, misconduct, achievement cascade
    before_stu = client.get("/api/students/S2024001").get_json()["data"]
    cid = before_stu["enrollments"][0]["course_id"]

    upd = client.put(
        f"/api/students/S2024001/grades/{cid}",
        json={"homework_score": 98, "exam_score": 96},
    )
    assert upd.status_code == 200
    after_stu = upd.get_json()["data"]
    assert after_stu["enrollments"][0]["final_score"] >= 90

    att = client.post(
        "/api/students/S2024001/attendance",
        json={"course_id": cid, "status": "缺勤", "remark": "测试缺勤联动"},
    )
    assert att.status_code == 201
    assert att.get_json()["data"]["attendance_summary"]["absent"] >= 1

    mc = client.post(
        "/api/students/S2024001/misconduct",
        json={"severity": 3, "description": "严重考纪测试"},
    )
    assert mc.status_code == 201
    assert mc.get_json()["data"]["max_misconduct_severity"] == 3

    ach = client.post(
        "/api/students/S2024001/achievements",
        json={"category": "竞赛", "level": "国家级", "title": "全国算法设计一等奖"},
    )
    assert ach.status_code == 201
    assert ach.get_json()["data"]["achievement_score"] >= 35


def test_grade_input_preserves_null_and_attendance_rules(tmp_path):
    client, service = _make_client(tmp_path)
    student = service.get_student("S2024001")
    enrollment = student["enrollments"][0]
    course_id = enrollment["course_id"]
    url = f"/api/students/S2024001/grades/{course_id}"

    def record_grade(fields):
        response = client.put(url, json=fields)
        assert response.status_code == 200
        return response.get_json()["data"]["enrollments"][0]

    manual = record_grade({"regular_score": "91.4", "exam_score": 90})
    assert manual["manual_regular_override"]
    assert manual["regular_score"] == 91.4
    with_nulls = record_grade({"homework_score": None, "regular_score": 30, "exam_score": None})
    assert with_nulls == manual

    changed = record_grade({"attendance_score": 0, "homework_score": 0})
    assert not changed["manual_regular_override"]
    assert changed["homework_score"] == 0
    assert changed["attendance_score"] == enrollment["attendance_score"]
    assert changed["regular_score"] == round(enrollment["attendance_score"] * 0.4, 1)
    assert create_app(service.data_path, auto_persist=False).config["TEACHING_SERVICE"].get_student(
        "S2024001"
    )["enrollments"][0] == changed


def test_failed_grade_update_keeps_student_log_and_snapshot(tmp_path, monkeypatch):
    client, service = _make_client(tmp_path)
    original = service.get_student("S2024001")
    url = f"/api/students/S2024001/grades/{original['enrollments'][0]['course_id']}"
    old_bytes = service.data_path.read_bytes()
    old_logs = service.audit_logs.to_list()

    invalid = client.put(url, json={"homework_score": 20, "exam_score": 101})
    assert invalid.status_code == 400
    assert service.get_student("S2024001") == original

    def fail_replace(temporary, destination):
        raise OSError("模拟存档无法替换")

    monkeypatch.setattr(Path, "replace", fail_replace)
    with pytest.raises(OSError, match="模拟存档无法替换"):
        client.put(url, json={"exam_score": 99})
    assert service.get_student("S2024001") == original
    assert service.audit_logs.to_list() == old_logs
    assert service.data_path.read_bytes() == old_bytes
    assert not list(tmp_path.glob(".saving-*.json"))


def test_search_sorting_warnings_and_simulated_notifications(tmp_path):
    client, _ = _make_client(tmp_path)

    # Exact search O(1)
    ex = client.get("/api/search?mode=exact&query=S2024001").get_json()["data"]
    assert ex["metrics"]["hit_count"] == 1
    assert ex["results"][0]["record"]["student_id"] == "S2024001"

    # Fuzzy search Trie+KMP
    fz = client.get("/api/search?mode=fuzzy&query=算法").get_json()["data"]
    assert fz["metrics"]["hit_count"] >= 1

    # Range search binary search
    rg = client.get("/api/search?mode=range&min_gpa=3.5&max_gpa=4.0").get_json()["data"]
    assert all(3.5 <= r["record"]["gpa"] <= 4.0 for r in rg["results"])

    # Multi-key sorting
    st_sorted = client.get("/api/students?sort_by=misconduct&secondary_sort=gpa&algorithm=quick&order=desc").get_json()["data"]
    assert st_sorted["metrics"]["algorithm"] == "quick"
    sevs = [s["max_misconduct_severity"] for s in st_sorted["items"]]
    assert sevs == sorted(sevs, reverse=True)

    # Warnings BinaryHeap
    warn = client.get("/api/warnings?top_k=10").get_json()["data"]
    assert len(warn["items"]) > 0
    scores = [w["warning_score"] for w in warn["items"]]
    assert scores == sorted(scores, reverse=True)

    # Simulated notification send -> recipient inbox -> mark read
    send_res = client.post(
        "/api/notifications/send",
        json={
            "title": "测试通知标题",
            "content": "请查看个人学业状态",
            "channel": "both",
            "priority": "urgent",
            "target_scope": "single",
            "recipient_id": "S2024001",
        },
    )
    assert send_res.status_code == 201
    nid = send_res.get_json()["data"]["notification_id"]

    inbox = client.get("/api/notifications/inbox?user_id=S2024001&role=student").get_json()["data"]
    assert inbox["unread_count"] >= 1

    read_res = client.post(f"/api/notifications/{nid}/read", json={"user_id": "S2024001"})
    assert read_res.status_code == 200
    inbox_after = client.get("/api/notifications/inbox?user_id=S2024001&role=student").get_json()["data"]
    assert inbox_after["unread_count"] < inbox["unread_count"]


def test_auth_io_export_import_and_benchmark_api(tmp_path):
    client, _ = _make_client(tmp_path)

    # Salted login
    ok_login = client.post("/api/auth/login", json={"user_id": "admin", "password": "admin123"})
    assert ok_login.status_code == 200
    bad_login = client.post("/api/auth/login", json={"user_id": "admin", "password": "wrong"})
    assert bad_login.status_code == 401

    # Export JSON & re-import
    exp_json = client.get("/api/io/export/json")
    assert exp_json.status_code == 200
    parsed = json.loads(exp_json.data.decode("utf-8"))
    assert len(parsed["students"]) == 160

    imp_json = client.post("/api/io/import/json", json=parsed)
    assert imp_json.status_code == 200

    # Export CSV (UTF-8-SIG BOM)
    exp_csv = client.get("/api/io/export/csv/students")
    assert exp_csv.status_code == 200
    assert exp_csv.data.startswith(b"\xef\xbb\xbf")

    # Benchmark endpoint
    bm = client.post("/api/benchmark/run", json={"type": "sort", "scale": 300})
    assert bm.status_code == 200
    assert bm.get_json()["data"]["scale"] == 300


def test_deleted_records_removed_from_trie_and_gpa_cache_invalidates(tmp_path):
    client, service = _make_client(tmp_path)

    # Add unique achievement & verify fuzzy search hits, then delete and verify no stale hit
    ach_res = client.post(
        "/api/students/S2024002/achievements",
        json={"category": "竞赛", "level": "国家级", "title": "独一无二量子优化特等奖"},
    )
    assert ach_res.status_code == 201
    rid = ach_res.get_json()["data"]["achievements"][0]["record_id"]
    hit_before = client.get("/api/search?mode=fuzzy&query=独一无二量子").get_json()["data"]
    assert hit_before["metrics"]["hit_count"] == 1

    del_res = client.delete(f"/api/students/S2024002/achievements/{rid}")
    assert del_res.status_code == 200
    assert service.search_trie.search_prefix("独一无二量子")[0] == []
    hit_after = client.get("/api/search?mode=fuzzy&query=独一无二量子").get_json()["data"]
    assert hit_after["metrics"]["hit_count"] == 0

    # Prime GPA cache, then update grade to 0 and verify range query reflects new GPA
    range_before = client.get("/api/search?mode=range&min_gpa=3.9&max_gpa=4.0").get_json()["data"]
    assert service._gpa_cache_dirty is False
    stu = service.get_student("S2024003")
    for enr in stu["enrollments"]:
        client.put(
            f"/api/students/S2024003/grades/{enr['course_id']}",
            json={"attendance_score": 0, "homework_score": 0, "exam_score": 0},
        )
    assert service._gpa_cache_dirty is True
    range_low = client.get("/api/search?mode=range&min_gpa=0.0&max_gpa=0.1").get_json()["data"]
    assert any(r["record"]["student_id"] == "S2024003" for r in range_low["results"])
    assert len(range_before["results"]) >= 0
