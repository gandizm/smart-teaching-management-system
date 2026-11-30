"""Flask application entry point and REST API for Smart Teaching Management System."""

from __future__ import annotations

import argparse
import json
import os
import socket
import threading
import webbrowser
from pathlib import Path
from typing import Any

from flask import Flask, Response, g, jsonify, request, send_from_directory

from core.algorithms.benchmark import (
    run_exact_search_benchmark,
    run_fuzzy_search_benchmark,
    run_sort_benchmark,
)
from services.teaching_service import TeachingService

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def _ok(data: Any, status: int = 200) -> tuple[Response, int]:
    return jsonify({"ok": True, "data": data}), status


def _err(message: str, status: int = 400) -> tuple[Response, int]:
    return jsonify({"ok": False, "error": message}), status


def _actor() -> tuple[str, str]:
    actor_id = request.headers.get("X-Actor-Id", "admin").strip() or "admin"
    actor_name = request.headers.get("X-Actor-Name", actor_id).strip() or actor_id
    return actor_id, actor_name


def _parse_bool_arg(val: str | None) -> bool | None:
    if val is None or val == "":
        return None
    low = val.strip().lower()
    if low in ("1", "true", "yes"):
        return True
    if low in ("0", "false", "no"):
        return False
    return None


def _parse_float_arg(val: str | None) -> float | None:
    if val is None or val.strip() == "":
        return None
    return float(val)


def _parse_int_arg(val: str | None) -> int | None:
    if val is None or val.strip() == "":
        return None
    return int(val)


def create_app(data_path: Path | str | None = None, auto_persist: bool = True) -> Flask:
    """Create and configure Flask application instance."""
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.json.ensure_ascii = False

    resolved_data_path = Path(data_path) if data_path else (BASE_DIR / "data" / "database.json")
    service = TeachingService(data_path=resolved_data_path, auto_persist=auto_persist)
    app.config["TEACHING_SERVICE"] = service

    @app.before_request
    def lock_teaching_data() -> None:
        # 接口在同一份内存数据上读写。查询也持锁，读到的记录和索引属于同一次更新。
        # 算法实验只使用自己的样本，可以和业务请求同时运行。
        if request.path.startswith("/api/") and request.endpoint != "api_run_benchmark":
            service.write_lock.acquire()
            g.teaching_data_locked = True

    @app.teardown_request
    def unlock_teaching_data(_error) -> None:
        if g.pop("teaching_data_locked", False):
            service.write_lock.release()

    @app.get("/")
    def index() -> Response:
        return send_from_directory(str(STATIC_DIR), "index.html")

    @app.get("/api/overview")
    def api_overview():
        return _ok(service.get_overview())

    # ------------------------------------------------------------------
    # Roles & Auth
    # ------------------------------------------------------------------
    @app.get("/api/roles/options")
    def api_role_options():
        return _ok(service.get_role_options())

    @app.post("/api/auth/login")
    def api_auth_login():
        body = request.get_json(silent=True) or {}
        try:
            user = service.authenticate(str(body.get("user_id", "")), str(body.get("password", "")))
            return _ok(user)
        except ValueError as exc:
            return _err(str(exc), 401)

    # ------------------------------------------------------------------
    # Courses
    # ------------------------------------------------------------------
    @app.get("/api/courses")
    def api_list_courses():
        return _ok(service.list_courses())

    @app.post("/api/courses")
    def api_add_course():
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_course(body, actor=actor_id), 201)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.put("/api/courses/<course_id>/weights")
    def api_update_course_weights(course_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            if "regular_weight" not in body:
                return _err("缺少 regular_weight 参数", 400)
            updated = service.update_course_weights(course_id, float(body["regular_weight"]), actor=actor_id)
            return _ok(updated)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    # ------------------------------------------------------------------
    # Teachers & Teaching Activities
    # ------------------------------------------------------------------
    @app.get("/api/teachers")
    def api_list_teachers():
        data = service.list_teachers(
            course_id=request.args.get("course_id") or None,
            sort_by=request.args.get("sort_by", "evaluation"),
            order=request.args.get("order", "desc"),
            algorithm=request.args.get("algorithm", "merge"),
            keyword=request.args.get("keyword"),
        )
        return _ok(data)

    @app.get("/api/teachers/<teacher_id>")
    def api_get_teacher(teacher_id: str):
        try:
            return _ok(service.get_teacher(teacher_id))
        except KeyError as exc:
            return _err(str(exc), 404)

    @app.post("/api/teachers")
    def api_add_teacher():
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_teacher(body, actor=actor_id), 201)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.post("/api/teachers/<teacher_id>/teaching")
    def api_add_teaching_session(teacher_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_teaching_session(teacher_id, body, actor=actor_id), 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.post("/api/teachers/<teacher_id>/homework")
    def api_add_homework_review(teacher_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_homework_review(teacher_id, body, actor=actor_id), 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.post("/api/teachers/<teacher_id>/qa")
    def api_add_qa_session(teacher_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_qa_session(teacher_id, body, actor=actor_id), 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    # ------------------------------------------------------------------
    # Students, Grades, Attendance, Misconduct, Achievements
    # ------------------------------------------------------------------
    @app.get("/api/students")
    def api_list_students():
        try:
            data = service.list_students(
                course_id=request.args.get("course_id") or None,
                teacher_id=request.args.get("teacher_id") or None,
                sort_by=request.args.get("sort_by", "gpa"),
                secondary_sort=request.args.get("secondary_sort", "none"),
                order=request.args.get("order", "desc"),
                algorithm=request.args.get("algorithm", "merge"),
                min_gpa=_parse_float_arg(request.args.get("min_gpa")),
                max_gpa=_parse_float_arg(request.args.get("max_gpa")),
                has_misconduct=_parse_bool_arg(request.args.get("has_misconduct")),
                has_achievement=_parse_bool_arg(request.args.get("has_achievement")),
                keyword=request.args.get("keyword"),
            )
            return _ok(data)
        except ValueError as exc:
            return _err(str(exc), 400)

    @app.get("/api/students/<student_id>")
    def api_get_student(student_id: str):
        try:
            return _ok(service.get_student(student_id))
        except KeyError as exc:
            return _err(str(exc), 404)

    @app.post("/api/students")
    def api_add_student():
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_student(body, actor=actor_id), 201)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.post("/api/students/<student_id>/attendance")
    def api_add_attendance(student_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_attendance(student_id, body, actor=actor_id), 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.put("/api/students/<student_id>/grades/<course_id>")
    def api_update_grade(student_id: str, course_id: str):
        # Flask 只收表单和记录操作者，录入规则与保存都由 TeachingService 执行。
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.update_grade(student_id, course_id, body, actor=actor_id))
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.post("/api/students/<student_id>/misconduct")
    def api_add_misconduct(student_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_misconduct(student_id, body, actor=actor_id), 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.delete("/api/students/<student_id>/misconduct/<record_id>")
    def api_delete_misconduct(student_id: str, record_id: str):
        actor_id, _ = _actor()
        try:
            return _ok(service.delete_misconduct(student_id, record_id, actor=actor_id))
        except KeyError as exc:
            return _err(str(exc), 404)

    @app.post("/api/students/<student_id>/achievements")
    def api_add_achievement(student_id: str):
        body = request.get_json(silent=True) or {}
        actor_id, _ = _actor()
        try:
            return _ok(service.add_achievement(student_id, body, actor=actor_id), 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.delete("/api/students/<student_id>/achievements/<record_id>")
    def api_delete_achievement(student_id: str, record_id: str):
        actor_id, _ = _actor()
        try:
            return _ok(service.delete_achievement(student_id, record_id, actor=actor_id))
        except KeyError as exc:
            return _err(str(exc), 404)

    # ------------------------------------------------------------------
    # Search, Warnings, Notifications
    # ------------------------------------------------------------------
    @app.get("/api/search")
    def api_search():
        try:
            data = service.search(
                mode=request.args.get("mode", "fuzzy"),
                target=request.args.get("target", "all"),
                query=request.args.get("query", ""),
                min_gpa=_parse_float_arg(request.args.get("min_gpa")),
                max_gpa=_parse_float_arg(request.args.get("max_gpa")),
                course_id=request.args.get("course_id") or None,
                min_severity=_parse_int_arg(request.args.get("min_severity")),
            )
            return _ok(data)
        except ValueError as exc:
            return _err(str(exc), 400)

    @app.get("/api/warnings")
    def api_warnings():
        top_k = _parse_int_arg(request.args.get("top_k")) or 50
        min_risk = _parse_float_arg(request.args.get("min_risk"))
        return _ok(service.get_warnings(top_k=top_k, min_risk=15.0 if min_risk is None else min_risk))

    @app.get("/api/notifications")
    def api_list_notifications():
        return _ok(service.list_notifications())

    @app.post("/api/notifications/send")
    def api_send_notification():
        body = request.get_json(silent=True) or {}
        actor_id, actor_name = _actor()
        try:
            res = service.send_notification(body, actor=actor_id, actor_name=actor_name)
            return _ok(res, 201)
        except KeyError as exc:
            return _err(str(exc), 404)
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)

    @app.get("/api/notifications/inbox")
    def api_notification_inbox():
        user_id = request.args.get("user_id") or _actor()[0]
        role = request.args.get("role", "student")
        return _ok(service.get_inbox(user_id=user_id, role=role))

    @app.post("/api/notifications/<notification_id>/read")
    def api_mark_notification_read(notification_id: str):
        body = request.get_json(silent=True) or {}
        user_id = str(body.get("user_id") or _actor()[0])
        try:
            return _ok(service.mark_notification_read(notification_id, user_id))
        except KeyError as exc:
            return _err(str(exc), 404)

    # ------------------------------------------------------------------
    # Benchmark Lab
    # ------------------------------------------------------------------
    @app.post("/api/benchmark/run")
    def api_run_benchmark():
        body = request.get_json(silent=True) or {}
        b_type = str(body.get("type", "sort")).strip().lower()
        scale = int(body.get("scale", 1000))
        keyword = str(body.get("keyword", "算法"))

        if b_type == "sort":
            return _ok(run_sort_benchmark(scale=scale))
        if b_type == "exact_search":
            return _ok(run_exact_search_benchmark(scale=scale))
        if b_type == "fuzzy_search":
            return _ok(run_fuzzy_search_benchmark(scale=scale, keyword=keyword))
        return _err(f"不支持的基准实验类型：{b_type}", 400)

    # ------------------------------------------------------------------
    # Data I/O & Audit Logs
    # ------------------------------------------------------------------
    @app.get("/api/io/export/json")
    def api_export_json():
        payload = service.export_payload()
        raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        return Response(
            raw,
            mimetype="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="smart_teaching_backup.json"'},
        )

    @app.post("/api/io/import/json")
    def api_import_json():
        actor_id, _ = _actor()
        try:
            if "file" in request.files:
                raw = request.files["file"].read().decode("utf-8")
                payload = json.loads(raw)
            else:
                payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return _err("请上传有效的 JSON 数据文件", 400)
            return _ok(service.import_json_payload(payload, actor=actor_id))
        except ValueError as exc:
            return _err(f"JSON 导入失败：{exc}", 400)
        except OSError:
            app.logger.exception("JSON 备份无法写入存档")
            return _err("无法保存 JSON 备份，现有数据已保留", 500)

    @app.get("/api/io/export/csv/<entity>")
    def api_export_csv(entity: str):
        try:
            csv_bytes, filename = service.export_csv(entity)
            return Response(
                csv_bytes,
                mimetype="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        except ValueError as exc:
            return _err(str(exc), 400)

    @app.post("/api/io/import/csv/<entity>")
    def api_import_csv(entity: str):
        actor_id, _ = _actor()
        try:
            if "file" in request.files:
                raw_bytes = request.files["file"].read()
            else:
                raw_bytes = request.get_data()
            return _ok(service.import_csv_bytes(entity, raw_bytes, actor=actor_id))
        except ValueError as exc:
            return _err(str(exc), 400)
        except OSError:
            app.logger.exception("CSV 导入结果无法写入存档")
            return _err("无法保存 CSV 导入结果，现有数据已保留", 500)

    @app.post("/api/io/reset")
    def api_reset_demo():
        actor_id, _ = _actor()
        try:
            return _ok(service.reset_demo_data(actor=actor_id))
        except OSError:
            app.logger.exception("初始演示数据无法写入存档")
            return _err("无法保存初始演示数据，现有数据已保留", 500)

    @app.get("/api/logs")
    def api_logs():
        return _ok(service.get_logs())

    return app


def _find_free_port(start_port: int = 5000, end_port: int = 5020) -> int:
    for port in range(start_port, end_port + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> None:
    parser = argparse.ArgumentParser(description="智慧教学管理系统 Web 服务")
    parser.add_argument("--port", type=int, default=0, help="指定监听端口（默认自动选择 5000-5020 空闲端口）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开浏览器")
    args = parser.parse_args()

    port = args.port if args.port > 0 else _find_free_port(5000, 5020)
    url = f"http://127.0.0.1:{port}"
    app = create_app()

    print("=" * 60)
    print("  智慧教学管理系统 已启动")
    print(f"  访问地址: {url}")
    print("  默认管理员账号: admin / admin123")
    print("  按 Ctrl+C 可关闭服务")
    print("=" * 60)

    if not args.no_browser and os.environ.get("NO_BROWSER") != "1":
        threading.Timer(0.9, lambda: webbrowser.open(url)).start()

    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
