"""Isolated M3 acceptance tests for the EMP admin API.

Uses a temporary SQLite database. Does not use the project database or Redis.
"""
import os
import secrets
import sys
import tempfile
from datetime import date, time, datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

temp_dir = tempfile.TemporaryDirectory(prefix="emp-admin-m3-")
database_path = Path(temp_dir.name) / "admin_m3.db"

INITIAL_TEST_PASSWORD = secrets.token_urlsafe(24)
VALID_TEST_PASSWORD = secrets.token_urlsafe(24)
os.environ["DATABASE_URL"] = f"sqlite:///{database_path}"
os.environ["SEED_DEMO"] = "0"
os.environ["ALLOW_MANUAL_EXAMINERS"] = "1"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(24)

from app import create_app
from app.models import (
    Booking,
    Course,
    ExamAssignment,
    ExamSlot,
    Examination,
    Evaluation,
    EvaluationItem,
    Rubric,
    User,
    db,
)

# Prevent test commits and dashboard requests from interacting with Redis.
import app.cache as cache_module
cache_module.invalidate_app_cache = lambda: None
cache_module.cache_get = lambda key: None
cache_module.cache_set = lambda key, value, *args, **kwargs: None

import app.routes.admin as admin_routes
admin_routes.cache_get = lambda key: None
admin_routes.cache_set = lambda key, value, *args, **kwargs: None

app = create_app()
app.config.update(TESTING=False)
client = app.test_client()
results = []


def check(name, condition, detail=""):
    passed = bool(condition)
    results.append((passed, name))
    suffix = f" | {detail}" if detail else ""
    print(f"[{'PASS' if passed else 'FAIL'}] {name}{suffix}")


def create_user(email, name, role):
    user = User(
        email=email,
        full_name=name,
        role=role,
        status="active",
        department="Engineering" if role == "examiner" else "",
    )
    user.set_password(INITIAL_TEST_PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user.id


def login(email):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": INITIAL_TEST_PASSWORD},
    )
    token = (response.get_json() or {}).get("token")
    return response, {"Authorization": f"Bearer {token}"} if token else {}


try:
    with app.app_context():
        db.create_all()

        admin_id = create_user("admin@m3.test", "M3 Admin", "admin")
        examiner_id = create_user("examiner@m3.test", "M3 Examiner", "examiner")
        examiner2_id = create_user("examiner2@m3.test", "Second Examiner", "examiner")
        student_id = create_user("student@m3.test", "M3 Student", "student")

        admin_login, admin_headers = login("admin@m3.test")
        student_login, student_headers = login("student@m3.test")

        check("admin login", admin_login.status_code == 200 and bool(admin_headers))
        check("student login", student_login.status_code == 200 and bool(student_headers))

        # Authentication and role protection.
        unauthenticated = client.get("/api/admin/dashboard")
        denied = client.get("/api/admin/dashboard", headers=student_headers)
        check("admin dashboard requires authentication", unauthenticated.status_code == 401)
        check("student cannot access admin dashboard", denied.status_code == 403)

        # Dashboard initial totals.
        dashboard = client.get("/api/admin/dashboard", headers=admin_headers)
        totals = (dashboard.get_json() or {}).get("totals", {})
        check("dashboard endpoint", dashboard.status_code == 200)
        check(
            "dashboard exposes all six totals",
            all(key in totals for key in (
                "courses", "examinations", "students",
                "examiners", "slots", "bookings"
            )),
            str(totals),
        )

        # Course CRUD and validation.
        bad_course = client.post(
            "/api/admin/courses",
            json={"code": "", "name": "Invalid"},
            headers=admin_headers,
        )
        check("course creation rejects missing code", bad_course.status_code == 400)

        course_response = client.post(
            "/api/admin/courses",
            json={"code": " m3-test ", "name": "M3 Test Course"},
            headers=admin_headers,
        )
        course_data = course_response.get_json() or {}
        course = course_data.get("course") or {}
        course_id = course.get("id")
        check(
            "create course",
            course_response.status_code == 201
            and course.get("code") == "M3-TEST",
        )

        duplicate_course = client.post(
            "/api/admin/courses",
            json={"code": "M3-TEST", "name": "Duplicate"},
            headers=admin_headers,
        )
        check("reject duplicate course code", duplicate_course.status_code == 400)

        course_list = client.get("/api/admin/courses", headers=admin_headers)
        check(
            "list courses",
            course_list.status_code == 200
            and any(c.get("id") == course_id for c in
                    (course_list.get_json() or {}).get("courses", [])),
        )

        course_update = client.put(
            f"/api/admin/courses/{course_id}",
            json={"name": "Updated M3 Course", "description": "Updated description"},
            headers=admin_headers,
        )
        check(
            "update course",
            course_update.status_code == 200
            and (course_update.get_json() or {}).get("course", {}).get("name")
            == "Updated M3 Course",
        )

        # Examination CRUD and validation.
        bad_exam = client.post(
            "/api/admin/examinations",
            json={
                "course_id": course_id,
                "name": "Invalid exam",
                "exam_type": "not-a-type",
                "duration_minutes": 30,
                "max_marks": 100,
            },
            headers=admin_headers,
        )
        check("reject invalid examination type", bad_exam.status_code == 400)

        bad_duration = client.post(
            "/api/admin/examinations",
            json={
                "course_id": course_id,
                "name": "Invalid duration",
                "exam_type": "viva",
                "duration_minutes": 0,
                "max_marks": 100,
            },
            headers=admin_headers,
        )
        check("reject non-positive examination duration", bad_duration.status_code == 400)

        exam_response = client.post(
            "/api/admin/examinations",
            json={
                "course_id": course_id,
                "name": "M3 Practical Examination",
                "exam_type": "practical",
                "duration_minutes": 30,
                "max_marks": 100,
                "status": "slot_creation",
                "instructions": "M3 isolated test",
            },
            headers=admin_headers,
        )
        exam_data = exam_response.get_json() or {}
        exam = exam_data.get("examination") or {}
        exam_id = exam.get("id")
        check(
            "create examination",
            exam_response.status_code == 201
            and exam.get("status") == "slot_creation",
        )

        exam_list = client.get("/api/admin/examinations", headers=admin_headers)
        check(
            "list examinations",
            exam_list.status_code == 200
            and any(e.get("id") == exam_id for e in
                    (exam_list.get_json() or {}).get("examinations", [])),
        )

        exam_update = client.put(
            f"/api/admin/examinations/{exam_id}",
            json={"name": "Updated M3 Practical Examination", "max_marks": 80},
            headers=admin_headers,
        )
        check(
            "update examination",
            exam_update.status_code == 200
            and (exam_update.get_json() or {}).get("examination", {}).get("max_marks") == 80,
        )

        exam_path = f"/api/admin/examinations/{exam_id}"
        exam_payload = {
            "course_id": course_id, "name": "Invalid timeline fixture", "exam_type": "viva",
            "duration_minutes": 25, "max_marks": 100,
        }
        exam_count = db.session.query(Examination).count()
        invalid_create_cases = (
            {"slot_creation_start": "not-a-date"},
            {"booking_start": "2031-01-05T10:00:00Z", "booking_end": "2031-01-04T10:00:00Z"},
            {"slot_creation_start": "2031-01-05", "slot_creation_end": "2031-01-04"},
            {"max_marks": 40.5},
        )
        for fields in invalid_create_cases:
            response = client.post(
                "/api/admin/examinations", json={**exam_payload, **fields}, headers=admin_headers,
            )
            check(f"create examination rejects {tuple(fields)}",
                  response.status_code == 400 and Examination.query.count() == exam_count)

        configured = client.put(exam_path, headers=admin_headers, json={
            "booking_start": "2031-01-05T10:00:00+05:30",
            "booking_end": "2031-01-05T05:00:00Z",
        })
        check("examination window compares normalized UTC instants",
              configured.status_code == 200
              and configured.json["examination"]["booking_start"] == "2031-01-05T04:30:00")
        saved = db.session.get(Examination, exam_id).to_dict()
        for fields in ({"duration_minutes": "ten"}, {"max_marks": True},
                       {"booking_end": "2031-01-05T04:00:00Z"}, {"booking_start": "invalid"}):
            response = client.put(exam_path, headers=admin_headers,
                                  json={"name": "Must stay unchanged", **fields})
            db.session.expire_all()
            check(f"invalid edit preserves exam for {tuple(fields)}",
                  response.status_code == 400 and db.session.get(Examination, exam_id).to_dict() == saved)
        cleared = client.put(exam_path, headers=admin_headers,
                             json={"booking_start": None, "booking_end": ""})
        check("admin may explicitly clear optional examination deadlines",
              cleared.status_code == 200 and cleared.json["examination"]["booking_start"] is None
              and cleared.json["examination"]["booking_end"] is None)

        invalid_status = client.post(
            f"/api/admin/examinations/{exam_id}/status",
            json={"status": "unknown"},
            headers=admin_headers,
        )
        check("reject invalid examination status", invalid_status.status_code == 400)

        status_update = client.post(
            f"/api/admin/examinations/{exam_id}/status",
            json={"status": "booking_open"},
            headers=admin_headers,
        )
        check(
            "change examination status",
            status_update.status_code == 200
            and (status_update.get_json() or {}).get("examination", {}).get("status")
            == "booking_open",
        )

        # Rubric CRUD and validation.
        bad_rubric = client.post(
            f"/api/admin/examinations/{exam_id}/rubrics",
            json={"criterion_name": "Invalid marks", "max_marks": 0},
            headers=admin_headers,
        )
        check("reject non-positive rubric marks", bad_rubric.status_code == 400)

        rubric_response = client.post(
            f"/api/admin/examinations/{exam_id}/rubrics",
            json={
                "criterion_name": "Technical knowledge",
                "max_marks": 40,
                "weightage": 1.0,
                "description": "M3 test criterion",
            },
            headers=admin_headers,
        )
        rubric_data = rubric_response.get_json() or {}
        rubric_id = (rubric_data.get("rubric") or {}).get("id")
        check("create rubric", rubric_response.status_code == 201 and bool(rubric_id))

        rubric_list = client.get(
            f"/api/admin/examinations/{exam_id}/rubrics",
            headers=admin_headers,
        )
        check(
            "list rubrics",
            rubric_list.status_code == 200
            and any(r.get("id") == rubric_id for r in
                    (rubric_list.get_json() or {}).get("rubrics", [])),
        )

        rubric_update = client.put(
            f"/api/admin/rubrics/{rubric_id}",
            json={"criterion_name": "Updated technical knowledge", "max_marks": 35},
            headers=admin_headers,
        )
        check(
            "update rubric",
            rubric_update.status_code == 200
            and (rubric_update.get_json() or {}).get("rubric", {}).get("max_marks") == 35,
        )

        # Examiner management and assignments.
        examiner_list = client.get("/api/admin/examiners", headers=admin_headers)
        check(
            "list examiners",
            examiner_list.status_code == 200
            and len((examiner_list.get_json() or {}).get("examiners", [])) >= 2,
        )

        examiner_create = client.post(
            "/api/admin/examiners",
            json={
                "email": "new-examiner@m3.test",
                "full_name": "New M3 Examiner",
                "password": VALID_TEST_PASSWORD,
                "department": "Mechanical",
            },
            headers=admin_headers,
        )
        new_examiner = (examiner_create.get_json() or {}).get("examiner") or {}
        new_examiner_id = new_examiner.get("id")
        check("create examiner", examiner_create.status_code == 201 and bool(new_examiner_id))

        examiner_update = client.put(
            f"/api/admin/examiners/{new_examiner_id}",
            json={"full_name": "Updated M3 Examiner", "status": "inactive"},
            headers=admin_headers,
        )
        check(
            "update examiner",
            examiner_update.status_code == 200
            and (examiner_update.get_json() or {}).get("examiner", {}).get("status")
            == "inactive",
        )

        assignment_response = client.post(
            f"/api/admin/examinations/{exam_id}/assignments",
            json={"examiner_id": examiner_id},
            headers=admin_headers,
        )
        assignment = (assignment_response.get_json() or {}).get("assignment") or {}
        assignment_id = assignment.get("id")
        check("assign examiner to examination", assignment_response.status_code == 201)

        duplicate_assignment = client.post(
            f"/api/admin/examinations/{exam_id}/assignments",
            json={"examiner_id": examiner_id},
            headers=admin_headers,
        )
        check("reject duplicate examiner assignment", duplicate_assignment.status_code == 400)

        assignment_list = client.get(
            f"/api/admin/examinations/{exam_id}/assignments",
            headers=admin_headers,
        )
        check(
            "list examination assignments",
            assignment_list.status_code == 200
            and len((assignment_list.get_json() or {}).get("assignments", [])) == 1,
        )

        # Seed isolated slot and booking records for admin listing/search/rescheduling.
        slot = ExamSlot(
            examination_id=exam_id,
            examiner_id=examiner_id,
            slot_date=date(2030, 1, 15),
            start_time=time(10, 0),
            end_time=time(10, 30),
            max_capacity=1,
            available_seats=0,
            status="full",
        )
        target_slot = ExamSlot(
            examination_id=exam_id,
            examiner_id=examiner2_id,
            slot_date=date(2030, 1, 15),
            start_time=time(11, 0),
            end_time=time(11, 30),
            max_capacity=1,
            available_seats=1,
            status="available",
        )
        db.session.add_all([slot, target_slot])
        db.session.commit()

        booking = Booking(student_id=student_id, slot_id=slot.id, status="booked")
        db.session.add(booking)
        db.session.commit()
        booking_id = booking.id
        slot_id = slot.id
        target_slot_id = target_slot.id

        slots_response = client.get("/api/admin/slots", headers=admin_headers)
        check(
            "admin can view all slots",
            slots_response.status_code == 200
            and any(s.get("id") == slot_id for s in
                    (slots_response.get_json() or {}).get("slots", [])),
        )

        bookings_response = client.get("/api/admin/bookings", headers=admin_headers)
        check(
            "admin can view bookings",
            bookings_response.status_code == 200
            and any(b.get("id") == booking_id for b in
                    (bookings_response.get_json() or {}).get("bookings", [])),
        )

        future = datetime.utcnow() + timedelta(days=2)
        managed_exam = Examination(
            course_id=course_id, name="Admin-managed slots", exam_type="viva",
            status="slot_creation", booking_start=future + timedelta(days=1),
        )
        managed_slot = ExamSlot(
            examination=managed_exam, examiner_id=examiner_id,
            slot_date=future.date(), start_time=time(10), end_time=time(10, 30),
            max_capacity=1, available_seats=1, status="available",
        )
        db.session.add(managed_slot)
        db.session.commit()
        managed_path = f"/api/admin/slots/{managed_slot.id}"
        check("student cannot manage an admin slot", client.put(
            managed_path, headers=student_headers, json={"max_capacity": 3},
        ).status_code == 403)
        edited = client.put(managed_path, headers=admin_headers, json={"max_capacity": 3})
        check("administrator edits slot capacity", edited.status_code == 200
              and edited.json["slot"]["available_seats"] == 3)
        booked = Booking(student_id=student_id, slot_id=managed_slot.id, status="booked")
        managed_slot.available_seats = 2
        db.session.add(booked)
        db.session.commit()
        check("administrator cannot cancel an occupied slot", client.delete(
            managed_path, headers=admin_headers,
        ).status_code == 400)
        booked.status = "cancelled"
        managed_slot.available_seats = 3
        db.session.commit()
        check("administrator cancellation retains the slot and booking", client.delete(
            managed_path, headers=admin_headers,
        ).status_code == 200 and managed_slot.status == "cancelled"
              and db.session.get(Booking, booked.id) is not None)
        managed_exam.results_published = True
        db.session.commit()
        check("published examination blocks admin slot changes", client.put(
            managed_path, headers=admin_headers, json={"max_capacity": 4},
        ).status_code == 400)

        # Search coverage for all four supported entity types.
        search_all = client.get(
            "/api/admin/search?q=M3&type=all",
            headers=admin_headers,
        )
        search_data = search_all.get_json() or {}
        check("search endpoint", search_all.status_code == 200)
        check(
            "search includes all four entity groups",
            all(k in search_data for k in
                ("students", "examiners", "examinations", "bookings")),
        )

        search_student = client.get(
            "/api/admin/search?q=M3 Student&type=students",
            headers=admin_headers,
        )
        check(
            "search students",
            search_student.status_code == 200
            and bool((search_student.get_json() or {}).get("students")),
        )

        search_examiner = client.get(
            "/api/admin/search?q=M3 Examiner&type=examiners",
            headers=admin_headers,
        )
        check(
            "search examiners",
            search_examiner.status_code == 200
            and bool((search_examiner.get_json() or {}).get("examiners")),
        )

        search_exam = client.get(
            "/api/admin/search?q=Updated M3 Practical&type=examinations",
            headers=admin_headers,
        )
        check(
            "search examinations",
            search_exam.status_code == 200
            and bool((search_exam.get_json() or {}).get("examinations")),
        )

        search_booking = client.get(
            "/api/admin/search?q=M3 Student&type=bookings",
            headers=admin_headers,
        )
        check(
            "search bookings",
            search_booking.status_code == 200
            and bool((search_booking.get_json() or {}).get("bookings")),
        )

        missing_search = client.get("/api/admin/search", headers=admin_headers)
        check("search requires a query", missing_search.status_code == 400)

        same_examiner_slot = ExamSlot(
            examination_id=exam_id, examiner_id=examiner_id,
            slot_date=(datetime.utcnow() + timedelta(days=2)).date(),
            start_time=time(12), end_time=time(12, 30),
            max_capacity=1, available_seats=1, status="available",
        )
        past_slot = ExamSlot(
            examination_id=exam_id, examiner_id=examiner2_id,
            slot_date=(datetime.utcnow() - timedelta(days=1)).date(),
            start_time=time(12), end_time=time(12, 30),
            max_capacity=1, available_seats=1, status="available",
        )
        db.session.add_all([same_examiner_slot, past_slot])
        db.session.commit()
        reschedule_path = f"/api/admin/bookings/{booking_id}/reschedule"
        reassign_path = f"/api/admin/bookings/{booking_id}/reassign"

        invalid_target = client.post(reschedule_path, json={"slot_id": 999999}, headers=admin_headers)
        check("reschedule rejects missing target slot", invalid_target.status_code == 404)
        late_booking = client.post("/api/student/bookings", headers=student_headers,
                                   json={"slot_id": past_slot.id})
        check("student cannot reserve an ended slot in an open examination",
              late_booking.status_code == 400 and "already started" in late_booking.json.get("error", "")
              and past_slot.available_seats == 1)
        late_move = client.post(reschedule_path, headers=admin_headers, json={"slot_id": past_slot.id})
        check("admin cannot move a booking into an ended slot",
              late_move.status_code == 400 and "already started" in late_move.json.get("error", "")
              and booking.slot_id == slot_id and past_slot.available_seats == 1)
        same_examiner = client.post(reassign_path, json={"slot_id": same_examiner_slot.id}, headers=admin_headers)
        check("reassignment rejects the same examiner and preserves seat counts",
              same_examiner.status_code == 400 and "different examiner" in same_examiner.json.get("error", "")
              and booking.slot_id == slot_id and slot.available_seats == 0
              and same_examiner_slot.available_seats == 1)
        rescheduled = client.post(reschedule_path, json={"slot_id": same_examiner_slot.id}, headers=admin_headers)
        check("ordinary rescheduling allows the original examiner",
              rescheduled.status_code == 200 and rescheduled.json["booking"]["slot_id"] == same_examiner_slot.id)
        reassigned = client.post(reassign_path, json={"slot_id": target_slot_id}, headers=admin_headers)
        check("reassignment moves to a different examiner",
              reassigned.status_code == 200 and reassigned.json["booking"]["slot_id"] == target_slot_id
              and reassigned.json["booking"]["slot"]["examiner_id"] == examiner2_id)

        # Rubric deletion must remain available before
        # publication. Use a disposable criterion so the
        # later evaluation fixture retains its real rubric.
        removable_response = client.post(
            f"/api/admin/examinations/{exam_id}/rubrics",
            json={
                "criterion_name": "Temporary deletion criterion",
                "max_marks": 5,
            },
            headers=admin_headers,
        )
        removable_id = (
            (removable_response.get_json() or {})
            .get("rubric", {})
            .get("id")
        )

        check(
            "create disposable rubric before publication",
            removable_response.status_code == 201
            and bool(removable_id),
        )

        if removable_id:
            removable_delete = client.delete(
                f"/api/admin/rubrics/{removable_id}",
                headers=admin_headers,
            )
            removable_deleted = (
                removable_delete.status_code == 200
                and db.session.get(Rubric, removable_id) is None
            )
        else:
            removable_deleted = False

        check("delete rubric", removable_deleted)

        # Future examination slots must block publication.
        future_publish = client.post(
            f"/api/admin/examinations/{exam_id}/publish",
            headers=admin_headers,
        )
        future_error = (future_publish.get_json() or {}).get("error", "")
        check(
            "reject publication while future slots exist",
            future_publish.status_code == 400
            and "scheduled" in future_error,
        )
        check(
            "future publication rejection preserves unpublished state",
            db.session.get(Examination, exam_id).results_published is False,
        )

        # Move only the isolated test slots into the past.
        finished_day = (datetime.utcnow() - timedelta(days=1)).date()
        db.session.get(ExamSlot, slot_id).slot_date = finished_day
        db.session.get(ExamSlot, target_slot_id).slot_date = finished_day
        same_examiner_slot.slot_date = finished_day
        db.session.commit()

        # A finished examination with no evaluations must still
        # remain unpublished.
        empty_publish = client.post(
            f"/api/admin/examinations/{exam_id}/publish",
            headers=admin_headers,
        )
        empty_error = (empty_publish.get_json() or {}).get("error", "")
        check(
            "reject publication without submitted evaluations",
            empty_publish.status_code == 400
            and "evaluations" in empty_error,
        )
        check(
            "empty publication rejection preserves unpublished state",
            db.session.get(Examination, exam_id).results_published is False,
        )

        # Assignment deletion must remain possible before
        # examination results are published.
        assignment_delete = client.delete(
            f"/api/admin/assignments/{assignment_id}",
            headers=admin_headers,
        )
        check(
            "remove examiner assignment",
            assignment_delete.status_code == 200,
        )

        # Restore the assignment so the published
        # examination retains its assigned examiner.
        restored_assignment_response = client.post(
            f"/api/admin/examinations/{exam_id}/assignments",
            json={"examiner_id": examiner_id},
            headers=admin_headers,
        )
        restored_assignment = (
            (restored_assignment_response.get_json() or {})
            .get("assignment") or {}
        )
        assignment_id = restored_assignment.get("id")

        check(
            "restore examiner assignment before publication",
            restored_assignment_response.status_code == 201
            and isinstance(assignment_id, int)
            and restored_assignment.get("examiner_id") == examiner_id,
        )

        # Restore the M3 successful-publication scenario.
        # Create an evaluation only in this disposable database.
        fixture_evaluation = Evaluation(
            booking_id=booking_id,
            student_id=student_id,
            examiner_id=examiner2_id,
            total_marks=0,
            remarks="M3 publication acceptance fixture",
            status="submitted",
        )
        db.session.add(fixture_evaluation)
        db.session.flush()
        db.session.add(EvaluationItem(
            evaluation_id=fixture_evaluation.id,
            rubric_id=rubric_id,
            marks_awarded=0,
        ))
        db.session.commit()

        publish_response = client.post(
            f"/api/admin/examinations/{exam_id}/publish",
            headers=admin_headers,
        )
        check(
            "publish examination results",
            publish_response.status_code == 200
            and (publish_response.get_json() or {})
            .get("examination", {})
            .get("results_published") is True,
        )

        # Published examination assignments must be immutable.
        published_assignment_list = client.get(
            f"/api/admin/examinations/{exam_id}/assignments",
            headers=admin_headers,
        )
        published_assignments = (
            (published_assignment_list.get_json() or {})
            .get("assignments", [])
        )
        original_assignment_rows = sorted(
            (item.get("id"), item.get("examiner_id"))
            for item in published_assignments
        )

        check(
            "published examiner assignments remain readable",
            published_assignment_list.status_code == 200
            and (assignment_id, examiner_id)
            in original_assignment_rows,
        )

        blocked_assignment_create = client.post(
            f"/api/admin/examinations/{exam_id}/assignments",
            json={"examiner_id": examiner2_id},
            headers=admin_headers,
        )
        check(
            "reject examiner assignment creation after publication",
            blocked_assignment_create.status_code == 400
            and "Published examination assignments cannot be modified."
            in (blocked_assignment_create.get_json() or {})
            .get("error", ""),
        )

        db.session.expire_all()
        after_create_response = client.get(
            f"/api/admin/examinations/{exam_id}/assignments",
            headers=admin_headers,
        )
        after_create_rows = sorted(
            (item.get("id"), item.get("examiner_id"))
            for item in (
                (after_create_response.get_json() or {})
                .get("assignments", [])
            )
        )
        check(
            "rejected published assignment creation preserves records",
            after_create_response.status_code == 200
            and after_create_rows == original_assignment_rows,
        )

        blocked_assignment_delete = client.delete(
            f"/api/admin/assignments/{assignment_id}",
            headers=admin_headers,
        )
        check(
            "reject examiner assignment deletion after publication",
            blocked_assignment_delete.status_code == 400
            and "Published examination assignments cannot be modified."
            in (blocked_assignment_delete.get_json() or {})
            .get("error", ""),
        )

        db.session.expire_all()
        after_delete_response = client.get(
            f"/api/admin/examinations/{exam_id}/assignments",
            headers=admin_headers,
        )
        after_delete_rows = sorted(
            (item.get("id"), item.get("examiner_id"))
            for item in (
                (after_delete_response.get_json() or {})
                .get("assignments", [])
            )
        )
        check(
            "rejected published assignment deletion preserves records",
            after_delete_response.status_code == 200
            and after_delete_rows == original_assignment_rows,
        )

        # Verify repeated publication is read-only and idempotent.
        published_exam_snapshot = db.session.get(
            Examination, exam_id
        ).to_dict()

        published_eval_id = fixture_evaluation.id
        published_eval = db.session.get(
            Evaluation, published_eval_id
        )
        published_eval_snapshot = (
            published_eval.status,
            published_eval.total_marks,
            published_eval.remarks,
            tuple(sorted(
                (item.rubric_id, item.marks_awarded)
                for item in published_eval.items
            )),
        )

        repeated_publish = client.post(
            f"/api/admin/examinations/{exam_id}/publish",
            headers=admin_headers,
        )
        check(
            "repeated publication returns idempotent success",
            repeated_publish.status_code == 200
            and "already published" in (
                (repeated_publish.get_json() or {})
                .get("message", "").lower()
            ),
        )

        db.session.expire_all()
        repeated_eval = db.session.get(
            Evaluation, published_eval_id
        )
        check(
            "repeated publication preserves existing results",
            db.session.get(
                Examination, exam_id
            ).to_dict() == published_exam_snapshot
            and repeated_eval is not None
            and (
                repeated_eval.status,
                repeated_eval.total_marks,
                repeated_eval.remarks,
                tuple(sorted(
                    (item.rubric_id, item.marks_awarded)
                    for item in repeated_eval.items
                )),
            ) == published_eval_snapshot,
        )

        # Published exam metadata and status must remain immutable.
        blocked_exam_update = client.put(
            f"/api/admin/examinations/{exam_id}",
            json={
                "name": "Unauthorized published exam change",
                "max_marks": 1,
                "booking_start": "2040-01-01T12:00",
            },
            headers=admin_headers,
        )
        check(
            "reject published examination metadata update",
            blocked_exam_update.status_code == 400
            and "Published examination details" in (
                (blocked_exam_update.get_json() or {})
                .get("error", "")
            ),
        )

        blocked_status_update = client.post(
            f"/api/admin/examinations/{exam_id}/status",
            json={"status": "draft"},
            headers=admin_headers,
        )
        check(
            "reject published examination status update",
            blocked_status_update.status_code == 400
            and "Published examination status" in (
                (blocked_status_update.get_json() or {})
                .get("error", "")
            ),
        )

        db.session.expire_all()
        check(
            "published examination metadata and status unchanged",
            db.session.get(
                Examination, exam_id
            ).to_dict() == published_exam_snapshot,
        )

        # Remove only the evaluation created for this test,
        # preserving the original M3 deletion test sequence.
        db.session.delete(fixture_evaluation)
        db.session.commit()

        repeated_after_cleanup = client.post(
            f"/api/admin/examinations/{exam_id}/publish",
            headers=admin_headers,
        )
        check(
            "repeated publication skips initial validation",
            repeated_after_cleanup.status_code == 200
            and "already published" in (
                (repeated_after_cleanup.get_json() or {})
                .get("message", "").lower()
            )
            and db.session.get(
                Examination, exam_id
            ).results_published is True
            and db.session.get(
                Evaluation, published_eval_id
            ) is None,
        )

        # Published rubrics must remain immutable.
        # Capture the stored values before rejected requests.
        published_rubric = db.session.get(Rubric, rubric_id)
        published_snapshot = published_rubric.to_dict()
        published_count = Rubric.query.filter_by(
            examination_id=exam_id
        ).count()

        blocked_create = client.post(
            f"/api/admin/examinations/{exam_id}/rubrics",
            json={
                "criterion_name": "Late criterion",
                "max_marks": 10,
            },
            headers=admin_headers,
        )
        check(
            "reject rubric creation after publication",
            blocked_create.status_code == 400
            and "Published examination rubrics"
            in (blocked_create.get_json() or {}).get("error", ""),
        )

        blocked_update = client.put(
            f"/api/admin/rubrics/{rubric_id}",
            json={
                "criterion_name": "Unauthorized modification",
                "max_marks": 1,
                "weightage": 9,
            },
            headers=admin_headers,
        )
        check(
            "reject rubric update after publication",
            blocked_update.status_code == 400
            and "Published examination rubrics"
            in (blocked_update.get_json() or {}).get("error", ""),
        )

        blocked_delete = client.delete(
            f"/api/admin/rubrics/{rubric_id}",
            headers=admin_headers,
        )
        check(
            "reject rubric deletion after publication",
            blocked_delete.status_code == 400
            and "Published examination rubrics"
            in (blocked_delete.get_json() or {}).get("error", ""),
        )

        # Query the database afresh to verify no mutation.
        db.session.expire_all()

        unchanged_rubric = db.session.get(Rubric, rubric_id)

        check(
            "published rubric values remain unchanged",
            unchanged_rubric is not None
            and unchanged_rubric.to_dict() == published_snapshot,
        )

        check(
            "published rubric count remains unchanged",
            Rubric.query.filter_by(
                examination_id=exam_id
            ).count() == published_count,
        )

        published_list = client.get(
            f"/api/admin/examinations/{exam_id}/rubrics",
            headers=admin_headers,
        )
        check(
            "published rubrics remain readable",
            published_list.status_code == 200
            and any(
                item.get("id") == rubric_id
                for item in
                (published_list.get_json() or {}).get("rubrics", [])
            ),
        )

        # Assignment deletion is tested before publication.
        # Continue checking examination and course deletion guards.

        # M3: verify SQLite foreign-key enforcement.
        with db.engine.connect() as connection:
            foreign_keys_enabled = connection.exec_driver_sql(
                "PRAGMA foreign_keys"
            ).scalar()

        check(
            "SQLite foreign-key enforcement enabled",
            foreign_keys_enabled == 1,
            f"PRAGMA foreign_keys={foreign_keys_enabled}",
        )

        # Examination with a booking must retain its complete history.
        protected_exam_delete = client.delete(
            f"/api/admin/examinations/{exam_id}",
            headers=admin_headers,
        )
        check(
            "prevent deleting examination with booking history",
            protected_exam_delete.status_code == 400,
            (protected_exam_delete.get_json() or {}).get("error", ""),
        )

        # An examination without bookings can still be deleted.
        unused_exam = Examination(
            course_id=course_id,
            name="M3 Unused Examination",
            exam_type="oral",
            duration_minutes=30,
            max_marks=100,
        )
        db.session.add(unused_exam)
        db.session.commit()
        unused_exam_id = unused_exam.id

        unused_exam_delete = client.delete(
            f"/api/admin/examinations/{unused_exam_id}",
            headers=admin_headers,
        )
        check(
            "delete examination without booking history",
            unused_exam_delete.status_code == 200,
            (unused_exam_delete.get_json() or {}).get("error", ""),
        )

        # The exam has slots/bookings, so leave it in the temporary database.
        # Verify the course guard rather than deleting linked data.
        linked_course_delete = client.delete(
            f"/api/admin/courses/{course_id}",
            headers=admin_headers,
        )
        check("prevent deleting course with examinations", linked_course_delete.status_code == 400)

        # Create and delete an unused course to cover successful deletion.
        unused_course = client.post(
            "/api/admin/courses",
            json={"code": "M3-DELETE", "name": "Temporary Delete Course"},
            headers=admin_headers,
        )
        unused_course_id = ((unused_course.get_json() or {}).get("course") or {}).get("id")
        unused_delete = client.delete(
            f"/api/admin/courses/{unused_course_id}",
            headers=admin_headers,
        )
        check("delete unused course", unused_delete.status_code == 200)

        historical = Booking(student_id=student_id, slot_id=slot_id, status="cancelled")
        db.session.add(historical)
        db.session.commit()
        historical_records = client.get("/api/admin/bookings", headers=admin_headers).json["bookings"]
        check(
            "admin can view cancelled booking history",
            any(record["id"] == historical.id and record["status"] == "cancelled"
                for record in historical_records),
        )

        # Recheck dashboard counts after the test fixtures were created.
        final_dashboard = client.get("/api/admin/dashboard", headers=admin_headers)
        final_totals = (final_dashboard.get_json() or {}).get("totals", {})
        check(
            "dashboard counts reflect created M3 records",
            final_dashboard.status_code == 200
            and final_totals.get("courses", 0) >= 1
            and final_totals.get("examinations", 0) >= 1
            and final_totals.get("students", 0) >= 1
            and final_totals.get("examiners", 0) >= 2
            and final_totals.get("slots", 0) >= 2
            and final_totals.get("bookings") == len(historical_records),
            str(final_totals),
        )

finally:
    with app.app_context():
        db.session.remove()
        db.engine.dispose()
    temp_dir.cleanup()

passed = sum(1 for ok, _ in results if ok)
failed = len(results) - passed
print(f"\nM3 ADMIN ACCEPTANCE: {passed} passed, {failed} failed")
sys.exit(0 if failed == 0 else 1)
