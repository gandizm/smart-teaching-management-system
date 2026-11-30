"""End-to-end tests for TeachingService and Flask REST API."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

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


def test_invalid_json_import_keeps_dataset_and_supports_older_backups(tmp_path):
    client, service = _make_client(tmp_path)
    before = service.data_path.read_bytes()
    logs = service.audit_logs.to_list()

    bad_course = {"courses": [{"name": "缺少编号"}], "students": []}
    bad_enrollment = {
        "courses": [],
        "students": [{"student_id": "123", "name": "测试学生", "enrollments": [{"course_id": "CS101", "homework_score": "NaN"}]}],
    }
    for payload in (bad_course, bad_enrollment):
        rejected = client.post("/api/io/import/json", json=payload)
        assert rejected.status_code == 400
        assert service.student_table.size == 160
        assert service.data_path.read_bytes() == before
        assert service.audit_logs.to_list() == logs

    assert client.post("/api/courses", json={"course_id": "CS991", "name": "测试课程"}).status_code == 201
    assert len(json.loads(service.data_path.read_bytes())["students"]) == 160

    restored = client.post("/api/io/import/json", json={
        "courses": [],
        "students": [{"student_id": "123", "name": "旧版备份中的学生"}],
    })
    assert restored.status_code == 200
    profile = client.get("/api/students/123").get_json()["data"]
    for field in ("enrollments", "attendance_records", "misconduct_records", "achievements"):
        assert profile[field] == []


def test_grade_csv_rejects_bad_rows_atomically_and_preserves_manual_regular(tmp_path):
    client, service = _make_client(tmp_path)
    sid = "S2024001"
    cid = service.get_student(sid)["enrollments"][0]["course_id"]
    url = f"/api/students/{sid}/grades/{cid}"
    assert client.put(url, json={"regular_score": 15, "exam_score": 80}).status_code == 200
    before = service.get_student(sid)
    old_bytes = service.data_path.read_bytes()
    old_logs = service.audit_logs.to_list()
    client.get("/api/search?mode=range&min_gpa=0&max_gpa=4")
    old_cache = service._gpa_sorted_cache

    for score in ("NaN", "105", "分数缺失", "inf"):
        invalid = f"学号,课程号,作业分,期末分\n{sid},{cid},70,0\n{sid},{cid},80,{score}\n"
        response = client.post("/api/io/import/csv/grades", data=invalid.encode("utf-8"))
        assert response.status_code == 400
        assert "第 3 条" in response.get_json()["error"]
        assert service.get_student(sid) == before
        assert service.data_path.read_bytes() == old_bytes
        assert service.audit_logs.to_list() == old_logs
        assert service._gpa_sorted_cache is old_cache

    assert client.put(url, json={"exam_score": "NaN"}).status_code == 400
    assert client.put(url, json={"exam_score": []}).status_code == 400
    assert service.data_path.read_bytes() == old_bytes

    exported = client.get("/api/io/export/csv/grades")
    restored = client.post("/api/io/import/csv/grades", data=exported.data)
    assert restored.status_code == 200
    assert service.get_student(sid) == before


def test_import_keeps_memory_and_backup_if_disk_replace_fails(tmp_path, monkeypatch):
    client, service = _make_client(tmp_path)
    before = service.data_path.read_bytes()
    logs = service.audit_logs.to_list()

    def fail_replace(source, destination):
        raise OSError("模拟导入存档无法替换")

    monkeypatch.setattr(Path, "replace", fail_replace)
    restore = client.post("/api/io/import/json", json={"courses": [], "students": []})
    csv_import = client.post("/api/io/import/csv/students", data="学号,姓名\nS2024001,测试改名\n".encode("utf-8"))
    for response in (restore, csv_import):
        assert response.status_code == 500
        assert "现有数据已保留" in response.get_json()["error"]
    assert service.student_table.size == 160
    assert service.data_path.read_bytes() == before
    assert service.audit_logs.to_list() == logs
    assert not list(tmp_path.glob(".saving-*.json"))


def test_range_lookup_finishes_before_grade_update_invalidates_cache(tmp_path, monkeypatch):
    client, service = _make_client(tmp_path)
    app = client.application
    student = max(service.student_table.values(), key=lambda item: item["gpa"])
    sid = student["student_id"]
    courses = [row["course_id"] for row in student["enrollments"]]
    search = "/api/search?mode=range&min_gpa=0&max_gpa=0.1"
    sorted_ready = Event()
    release_reader = Event()
    writer_started = Event()
    get_sorted = service.get_students_sorted_by_gpa

    def wait_after_sort():
        rows = get_sorted()
        sorted_ready.set()
        assert release_reader.wait(10)
        return rows

    def update_grades():
        writer_started.set()
        with app.test_client() as writer:
            return [
                writer.put(f"/api/students/{sid}/grades/{cid}", json={"regular_score": 0, "exam_score": 0}).status_code
                for cid in courses
            ]

    monkeypatch.setattr(service, "get_students_sorted_by_gpa", wait_after_sort)
    with ThreadPoolExecutor(max_workers=2) as pool:
        reader = pool.submit(app.test_client().get, search)
        try:
            assert sorted_ready.wait(10)
            writer = pool.submit(update_grades)
            assert writer_started.wait(10)
            # 锁由查询持有。读请求返回之前，写入不能改变共享记录。
            lock_is_free = service.write_lock.acquire(blocking=False)
            if lock_is_free:
                service.write_lock.release()
            assert not lock_is_free
            assert not writer.done()
        finally:
            release_reader.set()
        assert reader.result(timeout=10).status_code == 200
        assert writer.result(timeout=10) == [200] * len(courses)

    assert service._gpa_cache_dirty
    results = client.get(search).get_json()["data"]["results"]
    assert any(row["record"]["student_id"] == sid for row in results)


def test_fuzzy_lookup_waits_until_deleted_record_index_is_rebuilt(tmp_path, monkeypatch):
    client, service = _make_client(tmp_path)
    app = client.application
    path = "/api/students/S2024001/achievements"
    created = client.post(path, json={"title": "用于并发测试的成果"})
    record_id = created.get_json()["data"]["achievements"][0]["record_id"]
    rebuilding, resume, reader_started = Event(), Event(), Event()
    index_course = service._index_course_trie

    def pause_rebuild(course):
        rebuilding.set()
        assert resume.wait(10)
        index_course(course)

    def lookup():
        reader_started.set()
        with app.test_client() as reader:
            return reader.get("/api/search", query_string={
                "mode": "fuzzy", "target": "course", "query": "计算机网络",
            }).get_json()["data"]["metrics"]["hit_count"]

    monkeypatch.setattr(service, "_index_course_trie", pause_rebuild)
    with ThreadPoolExecutor(max_workers=2) as pool:
        removal = pool.submit(app.test_client().delete, f"{path}/{record_id}")
        try:
            assert rebuilding.wait(10)
            reader = pool.submit(lookup)
            assert reader_started.wait(10)
            assert not reader.done()
        finally:
            resume.set()
        assert removal.result(timeout=10).status_code == 200
        assert reader.result(timeout=10) == 1


def test_fuzzy_search_uses_course_relations_and_real_ids(tmp_path):
    client, service = _make_client(tmp_path)
    cid = service.get_student("S2024001")["enrollments"][0]["course_id"]
    name = service.course_table.get(cid)["name"]
    for kind, expected, id_field in (
        ("student", service.graph_index.get_course_students(cid), "student_id"),
        ("teacher", service.graph_index.get_course_teachers(cid), "teacher_id"),
    ):
        response = client.get("/api/search", query_string={"mode": "fuzzy", "target": kind, "query": name})
        results = response.get_json()["data"]["results"]
        assert {row["record"][id_field] for row in results} == set(expected)

    assert client.post("/api/students", json={
        "student_id": "2026113050", "name": "Avery Example", "course_ids": [cid],
    }).status_code == 201
    for mode in ("exact", "fuzzy"):
        response = client.get("/api/search", query_string={"mode": mode, "target": "student", "query": "Avery Example"})
        results = response.get_json()["data"]["results"]
        assert [row["record"]["student_id"] for row in results] == ["2026113050"]
        other_course = next(row["course_id"] for row in service.list_courses() if row["course_id"] != cid)
        filtered = client.get("/api/search", query_string={
            "mode": mode, "target": "student", "query": "Avery Example", "course_id": other_course,
        })
        assert filtered.get_json()["data"]["results"] == []

    exact_id = client.get("/api/search", query_string={
        "mode": "exact", "target": "student", "query": "2026113050", "course_id": other_course,
    })
    assert exact_id.get_json()["data"]["results"] == []


def test_attendance_and_record_deletions_respect_student_records(tmp_path, monkeypatch):
    client, service = _make_client(tmp_path)
    sid = "S2024001"
    student = service.get_student(sid)
    enrolled = {row["course_id"] for row in student["enrollments"]}
    other = next(row["course_id"] for row in service.list_courses() if row["course_id"] not in enrolled)
    invalid = client.post(f"/api/students/{sid}/attendance", json={"course_id": other, "status": "缺勤"})
    assert invalid.status_code == 400
    assert service.get_student(sid) == student

    monkeypatch.setattr("services.teaching_service.time.time", lambda: 1800000000)
    for endpoint, field, records in (
        ("achievements", "title", "achievements"),
        ("misconduct", "description", "misconduct_records"),
    ):
        path = f"/api/students/{sid}/{endpoint}"

        def add(label):
            response = client.post(path, json={field: label})
            assert response.status_code == 201
            return response.get_json()["data"][records][0]["record_id"]

        first, second = add("测试记录甲"), add("测试记录乙")
        assert client.delete(f"{path}/{first}").status_code == 200
        third = add("测试记录丙")
        assert third != second
        response = client.delete(f"{path}/{third}")
        assert response.status_code == 200
        assert any(row["record_id"] == second for row in response.get_json()["data"][records])
