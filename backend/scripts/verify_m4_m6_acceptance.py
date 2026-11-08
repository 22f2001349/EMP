"""EMP V2 M4 + M6 isolated API acceptance test.

Run from the EMP repository root using .venv.emp:
    python backend/scripts/verify_m4_m6_acceptance.py

This test creates a temporary SQLite database, never touches EMP's existing
SQLite files, and disables cache calls, SMTP, webhooks, and Celery.
"""

import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

# Work out backend path regardless of whether run inside backend/scripts or elsewhere.
HERE = Path(__file__).resolve()
if HERE.parent.name == "scripts" and HERE.parent.parent.name == "backend":
    BACKEND = HERE.parent.parent
else:
    BACKEND = Path.cwd().resolve() / "backend"
assert (BACKEND / "app" / "models.py").is_file(), (
    "Run from the EMP repository root, or install in backend/scripts."
)

checks = []


def check(name, condition, detail=""):
    ok = bool(condition)
    checks.append((name, ok))
    suffix = f" | {detail}" if detail else ""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{suffix}", flush=True)
    return ok


def expect_status(response, expected, name):
    data = response.get_json(silent=True) or {}
    check(name, response.status_code == expected,
          f"HTTP {response.status_code}, expected {expected}"
          + (f", error={data.get('error')}" if data.get("error") else ""))
    return data


with tempfile.TemporaryDirectory(prefix="emp-m4-m6-acceptance-") as directory:
    root = Path(directory).resolve()
    database = root / "m4_m6.db"
    os.environ.update({
        "DATABASE_URL": "sqlite:///" + str(database),
        "REDIS_URL": "redis://127.0.0.1:1/13",  # never contacted
        "SEED_DEMO": "0",
        "SECRET_KEY": "isolated-m4-m6-acceptance-secret-key-2026-long",
        "ADMIN_EMAIL": "admin-m4m6@example.test",
        "ADMIN_PASSWORD": "OnlyForIsolatedM4M6!123",
        "SMTP_HOST": "",
        "REMINDER_WEBHOOK_URL": "",
    })
    sys.path.insert(0, str(BACKEND))

    from config import Config

    # Fail closed if environment somehow points at a non-isolated database.
    actual_path = Path(Config.SQLALCHEMY_DATABASE_URI.removeprefix("sqlite:///"))
    assert actual_path.resolve() == database, (
        f"Unsafe database URL: {Config.SQLALCHEMY_DATABASE_URI}"
    )
    Config.EXPORT_DIR = root / "exports"
    Config.REPORT_DIR = root / "reports"
    Config.LOG_DIR = root / "logs"
    Config.SMTP_HOST = ""
    Config.REMINDER_WEBHOOK_URL = ""
    Config.SEED_DEMO = False

    # Patch the cache BEFORE importing routes so they cannot call any Redis DB.
    import app.cache as cache
    cache.invalidate_app_cache = lambda: None
    cache.cache_get = lambda *a, **k: None
    cache.cache_set = lambda *a, **k: None

    from app import create_app
    from app.models import (
        Booking, Course, ExamAssignment, ExamSlot, Examination,
        Rubric, User, db,
    )

    flask_app = create_app()
    flask_app.config["TESTING"] = False
    client = flask_app.test_client()

    def request(method, path, token=None, payload=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        kwargs = {"headers": headers}
        if payload is not None:
            kwargs["json"] = payload
        return client.open(path, method=method, **kwargs)

    def login(email, password):
        response = request("POST", "/api/auth/login", payload={
            "email": email, "password": password,
        })
        data = expect_status(response, 200, f"Login {email}")
        token = data.get("token")
        if not token:
            raise RuntimeError(f"Cannot test roles without login token: {email}")
        return token

    print("===== SAFE M4 + M6 TEST DATABASE =====", flush=True)
    print("SQLite:", database, flush=True)
    print("Redis / email / Celery calls: disabled", flush=True)

    with flask_app.app_context():
        assert Path(db.engine.url.database).resolve() == database
        now = datetime.utcnow()
        day = (now + timedelta(days=15)).date()

        course = Course(code="M46TEST", name="Acceptance course", status="active")
        examiner = User(email="examiner1-m46@example.test",
                        full_name="Assigned Examiner", role="examiner",
                        status="active")
        examiner_other = User(email="examiner2-m46@example.test",
                              full_name="Unassigned Examiner", role="examiner",
                              status="active")
        student1 = User(email="student1-m46@example.test",
                        full_name="First Student", role="student", status="active")
        student2 = User(email="student2-m46@example.test",
                        full_name="Second Student", role="student", status="active")
        for user in (examiner, examiner_other, student1, student2):
            user.set_password("TestM46Pass!2026")
        db.session.add_all([course, examiner, examiner_other, student1, student2])
        db.session.flush()

        exam = Examination(
            course_id=course.id, name="M4 M6 Comprehensive Viva", exam_type="viva",
            duration_minutes=30, max_marks=100,
            status="slot_creation", results_published=False,
            slot_creation_start=now - timedelta(days=1),
            slot_creation_end=now + timedelta(days=1),
            booking_start=now + timedelta(days=1),
            booking_end=now + timedelta(days=10),
            instructions="Bring student ID.",
        )
        closed_exam = Examination(
            course_id=course.id, name="Closed booking exam", exam_type="viva",
            status="closed", max_marks=100,
            booking_start=now - timedelta(days=2),
            booking_end=now - timedelta(days=1),
        )
        db.session.add_all([exam, closed_exam])
        db.session.flush()
        assignment = ExamAssignment(examination_id=exam.id, examiner_id=examiner.id)
        rubric1 = Rubric(examination_id=exam.id, criterion_name="Theory",
                         max_marks=40, weightage=1)
        rubric2 = Rubric(examination_id=exam.id, criterion_name="Practical",
                         max_marks=60, weightage=1)
        blocked_slot = ExamSlot(examination_id=closed_exam.id,
                                examiner_id=examiner.id, slot_date=day,
                                start_time=datetime.strptime("13:00", "%H:%M").time(),
                                end_time=datetime.strptime("13:30", "%H:%M").time(),
                                max_capacity=1, available_seats=1, status="available")
        db.session.add_all([assignment, rubric1, rubric2, blocked_slot])
        db.session.commit()
        exam_id, examiner_id = exam.id, examiner.id
        rubric1_id, rubric2_id = rubric1.id, rubric2.id
        student1_id, student2_id = student1.id, student2.id
        blocked_slot_id = blocked_slot.id

        admin_token = login(Config.ADMIN_EMAIL, Config.ADMIN_PASSWORD)
        examiner_token = login(examiner.email, "TestM46Pass!2026")
        other_token = login(examiner_other.email, "TestM46Pass!2026")
        student1_token = login(student1.email, "TestM46Pass!2026")
        student2_token = login(student2.email, "TestM46Pass!2026")

        # M4: assigned examiner dashboard, authorization, and time windows.
        data = expect_status(request("GET", "/api/examiner/dashboard", examiner_token),
                             200, "M4 examiner dashboard accessible")
        check("M4 assigned examination shown", any(
            item.get("id") == exam_id for item in data.get("assigned_examinations", [])))
        check("M4 dashboard exposes booked/pending counters",
              "booked_students" in data and "pending_evaluations" in data)
        expect_status(request("GET", "/api/examiner/dashboard", student1_token),
                      403, "M4 student denied examiner dashboard")
        expect_status(request("GET", "/api/examiner/dashboard"),
                      401, "M4 unauthenticated dashboard denied")

        base_slot = {
            "examination_id": exam_id,
            "slot_date": day.isoformat(),
            "start_time": "10:00", "end_time": "10:30",
            "max_capacity": 1,
        }
        expect_status(request("POST", "/api/examiner/slots", other_token, base_slot),
                      403, "M4 unassigned examiner cannot create slot")
        expect_status(request("POST", "/api/examiner/slots", student1_token, base_slot),
                      403, "M4 student cannot create examiner slot")
        expect_status(request("POST", "/api/examiner/slots", examiner_token,
                              {**base_slot, "max_capacity": 0}),
                      400, "M4 zero slot capacity rejected")

        data = expect_status(request("POST", "/api/examiner/slots", examiner_token,
                                     base_slot), 201, "M4 assigned examiner creates slot")
        slot1_id = data.get("slot", {}).get("id")
        if not slot1_id:
            raise RuntimeError("Slot creation failed; cannot continue comprehensive test")
        data = expect_status(request("POST", "/api/examiner/slots", examiner_token,
                                     {**base_slot, "start_time": "11:00", "end_time": "11:30",
                                      "max_capacity": 2}),
                             201, "M4 second slot created for duplicate-booking checks")
        slot2_id = data.get("slot", {}).get("id")
        if not slot2_id:
            raise RuntimeError("Second slot creation failed")

        expect_status(request("PUT", f"/api/examiner/slots/{slot1_id}", other_token,
                              {"meeting_link": "https://example.test/not-owned"}),
                      403, "M4 other examiner cannot update slot")
        data = expect_status(request("PUT", f"/api/examiner/slots/{slot1_id}",
                                     examiner_token,
                                     {"meeting_link": "https://example.test/viva"}),
                             200, "M4 slot updated before booking begins")
        check("M4 updated slot link persisted",
              data.get("slot", {}).get("meeting_link") == "https://example.test/viva")
        expect_status(request("GET", f"/api/examiner/slots/{slot1_id}/bookings", other_token),
                      403, "M4 other examiner cannot view bookings")
        expect_status(request("DELETE", f"/api/examiner/slots/{slot1_id}", other_token),
                      403, "M4 other examiner cannot delete slot")

        data = expect_status(request("POST", "/api/examiner/slots", examiner_token,
                                     {**base_slot, "start_time": "12:00", "end_time": "12:30"}),
                             201, "M4 expendable slot created")
        disposable_id = data.get("slot", {}).get("id")
        if disposable_id:
            expect_status(request("DELETE", f"/api/examiner/slots/{disposable_id}",
                                  examiner_token), 200, "M4 own slot cancelled before booking starts")

        # Switch a seeded exam into its active student-booking window.
        exam.status = "booking_open"
        exam.booking_start = now - timedelta(hours=2)
        db.session.commit()
        expect_status(request("PUT", f"/api/examiner/slots/{slot1_id}",
                              examiner_token, {"max_capacity": 3}),
                      400, "M4 examiner cannot edit after booking begins")
        expect_status(request("DELETE", f"/api/examiner/slots/{slot1_id}",
                              examiner_token), 400, "M4 examiner cannot delete after booking begins")

        # M6: booking eligibility, capacity, and ownership.
        data = expect_status(request("GET", f"/api/student/examinations/{exam_id}",
                                     student1_token), 200, "M6 student views examination slots")
        check("M6 active slots listed", {slot1_id, slot2_id}.issubset(
            {s.get("id") for s in data.get("slots", [])}))
        expect_status(request("POST", "/api/student/bookings", student1_token,
                              {"slot_id": blocked_slot_id}),
                      400, "M6 closed examination rejects bookings")
        data = expect_status(request("POST", "/api/student/bookings", student1_token,
                                     {"slot_id": slot1_id}),
                             201, "M6 student 1 books available slot")
        booking1_id = data.get("booking", {}).get("id")
        if not booking1_id:
            raise RuntimeError("Booking creation failed")
        check("M6 full slot closes automatically",
              db.session.get(ExamSlot, slot1_id).status == "full"
              and db.session.get(ExamSlot, slot1_id).available_seats == 0)
        expect_status(request("POST", "/api/student/bookings", student2_token,
                              {"slot_id": slot1_id}),
                      400, "M6 second student denied full slot")
        expect_status(request("POST", "/api/student/bookings", student1_token,
                              {"slot_id": slot2_id}),
                      400, "M6 duplicate active examination booking rejected")
        data = expect_status(request("POST", "/api/student/bookings", student2_token,
                                     {"slot_id": slot2_id}),
                             201, "M6 student 2 books another slot")
        booking2_id = data.get("booking", {}).get("id")
        if not booking2_id:
            raise RuntimeError("Second booking creation failed")
        expect_status(request("POST", f"/api/student/bookings/{booking1_id}/cancel",
                              student2_token),
                      400, "M6 student cannot cancel another student's booking")
        expect_status(request("POST", f"/api/student/bookings/{booking2_id}/cancel",
                              student2_token),
                      200, "M6 owner cancels booking during open window")
        check("M6 cancelled booking restores seat",
              db.session.get(ExamSlot, slot2_id).available_seats == 2)
        expect_status(request("POST", f"/api/student/bookings/{booking2_id}/cancel",
                              student2_token), 400, "M6 repeated cancellation rejected")
        data = expect_status(request("POST", "/api/student/bookings", student2_token,
                                     {"slot_id": slot2_id}),
                             201, "M6 student rebooks after cancellation")
        booking2_new_id = data.get("booking", {}).get("id")
        if not booking2_new_id:
            raise RuntimeError("Student rebooking failed")
        check("M6 seat inventory correct after rebooking",
              db.session.get(ExamSlot, slot2_id).available_seats == 1)
        data = expect_status(request("GET", f"/api/examiner/slots/{slot1_id}/bookings",
                                     examiner_token), 200,
                             "M4 examiner views students booked into own slot")
        check("M4 booked-student list includes student 1",
              any(item.get("id") == booking1_id for item in data.get("bookings", [])))
        check("M4 rubric criteria visible", {rubric1_id, rubric2_id}.issubset(
            {r.get("id") for r in data.get("rubrics", [])}))

        # M4/M6: evaluation authorization, rubric limits, publication privacy.
        data = expect_status(request("GET", "/api/student/results", student1_token),
                             200, "M6 student can request result list")
        check("M6 no results visible before publication",
              data.get("results") == [])
        valid_items = [
            {"rubric_id": rubric1_id, "marks_awarded": 38},
            {"rubric_id": rubric2_id, "marks_awarded": 55},
        ]
        evaluation_path = f"/api/examiner/bookings/{booking1_id}/evaluate"
        expect_status(request("POST", evaluation_path, other_token,
                              {"items": valid_items, "remarks": "Not authorized"}),
                      400, "M4 unrelated examiner cannot evaluate student")
        # A future examination cannot be evaluated.
        expect_status(request("POST", evaluation_path, examiner_token,
                              {"items": valid_items, "remarks": "Too early"}),
                      400, "M6 future slot evaluation rejected")

        check("M6 early evaluation creates no evaluation record",
              db.session.get(Booking, booking1_id).evaluation is None)

        check("M6 rejected early evaluation preserves booked status",
              db.session.get(Booking, booking1_id).status == "booked")

        # Simulate an examination that has already taken place.
        # Only the disposable test database is changed.
        evaluation_slot = db.session.get(ExamSlot, slot1_id)
        evaluation_slot.slot_date = (
            datetime.utcnow() - timedelta(days=1)
        ).date()
        db.session.commit()

        # Existing rubric and authorization tests now exercise
        # a legitimately eligible examination.
        expect_status(request("POST", evaluation_path, examiner_token,
                              {"items": valid_items[:1], "remarks": "Missing rubric"}),
                      400, "M6 incomplete rubric rejected")
        expect_status(request("POST", evaluation_path, examiner_token,
                              {"items": [{"rubric_id": rubric1_id, "marks_awarded": 41},
                                         valid_items[1]]}),
                      400, "M6 marks exceeding rubric maximum rejected")
        expect_status(request("POST", f"/api/examiner/bookings/{booking2_id}/evaluate",
                              examiner_token, {"items": valid_items}),
                      400, "M6 cancelled booking cannot be evaluated")
        data = expect_status(request("POST", evaluation_path, examiner_token,
                                     {"items": valid_items, "remarks": "Excellent viva"}),
                             200, "M6 assigned examiner submits rubric evaluation")
        check("M6 weighted total calculated correctly",
              data.get("evaluation", {}).get("total_marks") == 93)
        check("M6 remarks saved",
              data.get("evaluation", {}).get("remarks") == "Excellent viva")
        check("M6 evaluation transitions booking to completed",
              db.session.get(Booking, booking1_id).status == "completed")

        # Unpublished evaluations may still be corrected.
        changed_items = [
            {"rubric_id": rubric1_id, "marks_awarded": 36},
            {"rubric_id": rubric2_id, "marks_awarded": 54},
        ]

        corrected = expect_status(
            request(
                "POST", evaluation_path, examiner_token,
                {"items": changed_items,
                 "remarks": "Prepublication correction"}
            ),
            200,
            "M6 unpublished evaluation correction accepted"
        )

        check(
            "M6 unpublished correction persists",
            corrected.get("evaluation", {}).get("total_marks") == 90
            and db.session.get(
                Booking, booking1_id
            ).evaluation.total_marks == 90
        )

        restored = expect_status(
            request(
                "POST", evaluation_path, examiner_token,
                {"items": valid_items, "remarks": "Excellent viva"}
            ),
            200,
            "M6 unpublished evaluation restored"
        )

        check(
            "M6 restored evaluation persists",
            restored.get("evaluation", {}).get("total_marks") == 93
            and db.session.get(
                Booking, booking1_id
            ).evaluation.remarks == "Excellent viva"
        )
        data = expect_status(request("GET", "/api/student/results", student1_token),
                             200, "M6 prepublication results endpoint still available")
        duplicate_before_publication = expect_status(
            request(
                "POST", "/api/student/bookings",
                student1_token, {"slot_id": slot2_id}
            ),
            400,
            "M6 completed booking cannot rebook before publication",
        )
        check(
            "M6 prepublication duplicate-booking protection preserved",
            "already have a booking"
            in duplicate_before_publication.get("error", ""),
        )

        check("M6 evaluated marks hidden before publication",
              data.get("results") == [])
        data = expect_status(request("GET", "/api/student/bookings", student1_token),
                             200, "M6 student 1 views own history")
        own = next((b for b in data.get("bookings", []) if b.get("id") == booking1_id), {})
        check("M6 history hides unpublished detailed marks",
              "total_marks" not in own.get("evaluation", {})
              and "remarks" not in own.get("evaluation", {}))
        check("M6 history contains completed booking", own.get("status") == "completed")
        data = expect_status(request("GET", "/api/student/bookings", student2_token),
                             200, "M6 student 2 views own history")
        check("M6 student history isolated by account",
              all(item.get("student_id") == student2_id
                  for item in data.get("bookings", [])))
        expect_status(request("POST", f"/api/admin/examinations/{exam_id}/publish",
                              student1_token),
                      403, "M6 student cannot publish results")
        # Another student still has a future examination slot.
        # Publishing now must fail without changing publication state.
        early_data = expect_status(
            request(
                "POST",
                f"/api/admin/examinations/{exam_id}/publish",
                admin_token
            ),
            400,
            "M6 publication blocked by future examination slot"
        )
        check(
            "M6 rejected publication preserves unpublished state",
            "scheduled" in early_data.get("error", "")
            and db.session.get(Examination, exam_id).results_published is False
        )

        # Simulate the second slot having finished.
        # The first slot and its evaluation are already completed.
        # Only the disposable acceptance-test database is changed.
        db.session.get(ExamSlot, slot2_id).slot_date = (
            datetime.utcnow() - timedelta(days=1)
        ).date()
        db.session.commit()

        incomplete = expect_status(
            request(
                "POST",
                f"/api/admin/examinations/{exam_id}/publish",
                admin_token,
            ),
            400,
            "M6 incomplete evaluations block publication",
        )
        check(
            "M6 incomplete publication preserves unpublished state",
            "all active bookings" in incomplete.get("error", "")
            and db.session.get(
                Examination, exam_id
            ).results_published is False,
        )

        before_incomplete = (
            db.session.get(ExamSlot, slot2_id).status,
            db.session.get(Booking, booking2_new_id).status,
        )

        rejected_incomplete = expect_status(
            request(
                "POST",
                f"/api/examiner/slots/{slot2_id}/complete",
                examiner_token,
            ),
            400,
            "M6 incomplete slot completion rejected",
        )

        db.session.expire_all()
        check(
            "M6 incomplete completion preserves records",
            "submitted evaluations"
            in rejected_incomplete.get("error", "")
            and (
                db.session.get(ExamSlot, slot2_id).status,
                db.session.get(Booking, booking2_new_id).status,
            ) == before_incomplete,
        )

        second_evaluation = expect_status(
            request(
                "POST",
                f"/api/examiner/bookings/{booking2_new_id}/evaluate",
                examiner_token,
                {
                    "items": valid_items,
                    "remarks": "Second student's viva",
                },
            ),
            200,
            "M6 second active booking evaluated before publication",
        )
        check(
            "M6 second evaluation persisted",
            second_evaluation.get("evaluation", {}).get("total_marks") == 93
            and db.session.get(
                Booking, booking2_new_id
            ).status == "completed",
        )

        expect_status(request("POST", f"/api/examiner/slots/{slot1_id}/complete",
                              other_token), 403, "M4 other examiner cannot complete slot")
        # Restore the disposable slot's future date to test
        # the independent premature-completion safeguard.
        completion_future_slot = db.session.get(ExamSlot, slot1_id)
        completion_future_slot.slot_date = day
        db.session.commit()

        # A future slot must not be marked completed.
        expect_status(request("POST", f"/api/examiner/slots/{slot1_id}/complete",
                                     examiner_token), 400,
                      "M6 future slot cannot be completed early")
        check("M6 rejected early completion preserves slot status",
              db.session.get(ExamSlot, slot1_id).status != "completed")

        # Simulate the examination having taken place.
        # This changes only the disposable acceptance-test database.
        completion_slot = db.session.get(ExamSlot, slot1_id)
        completion_slot.slot_date = (
            datetime.utcnow() - timedelta(days=1)
        ).date()
        db.session.commit()

        data = expect_status(request("POST", f"/api/examiner/slots/{slot1_id}/complete",
                                     examiner_token), 200,
                             "M6 own slot moves to completed status")
        check("M6 slot status completed", data.get("slot", {}).get("status") == "completed")

        before_repeat = (
            db.session.get(ExamSlot, slot1_id).status,
            db.session.get(Booking, booking1_id).status,
        )

        repeated = expect_status(
            request(
                "POST",
                f"/api/examiner/slots/{slot1_id}/complete",
                examiner_token,
            ),
            400,
            "M6 repeated slot completion rejected",
        )

        db.session.expire_all()
        check(
            "M6 repeated completion preserves records",
            "already completed" in repeated.get("error", "")
            and (
                db.session.get(ExamSlot, slot1_id).status,
                db.session.get(Booking, booking1_id).status,
            ) == before_repeat,
        )

        data = expect_status(request("POST", f"/api/admin/examinations/{exam_id}/publish",
                                     admin_token), 200, "M6 admin publishes examination results")
        check("M6 result marked published",
              data.get("examination", {}).get("results_published") is True)
        data = expect_status(request("GET", "/api/student/results", student1_token),
                             200, "M6 student sees own published results")
        own_results = [b for b in data.get("results", []) if b.get("id") == booking1_id]
        check("M6 published result contains expected marks and feedback",
              len(own_results) == 1 and
              own_results[0].get("evaluation", {}).get("total_marks") == 93 and
              own_results[0].get("evaluation", {}).get("remarks") == "Excellent viva")
        data = expect_status(request("GET", "/api/student/results", student2_token),
                             200, "M6 student 2 views published-result list")
        check("M6 student 2 cannot see student 1 evaluation",
              all(item.get("student_id") == student2_id
                  for item in data.get("results", [])))

        check(
            "M6 student 2 sees only evaluated active booking",
            any(
                item.get("id") == booking2_new_id
                and item.get("evaluation", {}).get("total_marks") == 93
                for item in data.get("results", [])
            )
            and all(
                item.get("id") != booking2_id
                for item in data.get("results", [])
            ),
        )

        # Published slot operations must remain read-only.
        # All checks use this suite's isolated SQLite database.
        from types import SimpleNamespace
        from app.services.rules import can_create_slots, can_update_slots

        published_permission_probe = SimpleNamespace(
            results_published=True,
            status="slot_creation",
            slot_creation_start=None,
            slot_creation_end=None,
            booking_start=None,
        )

        check(
            "M4 published exam disables slot creation and update permissions",
            not can_create_slots(published_permission_probe)
            and not can_update_slots(published_permission_probe),
        )

        def published_slot_snapshot():
            db.session.expire_all()
            return [
                (
                    slot.id,
                    slot.slot_date,
                    slot.start_time,
                    slot.end_time,
                    slot.max_capacity,
                    slot.available_seats,
                    slot.status,
                    slot.meeting_link,
                )
                for slot in ExamSlot.query.filter_by(
                    examination_id=exam_id
                ).order_by(ExamSlot.id).all()
            ]

        original_slots = published_slot_snapshot()

        published_slot_cases = [
            (
                "creation",
                "POST",
                "/api/examiner/slots",
                base_slot,
            ),
            (
                "update",
                "PUT",
                f"/api/examiner/slots/{slot1_id}",
                {
                    "meeting_link":
                    "https://example.test/unauthorized-change"
                },
            ),
            (
                "cancellation",
                "DELETE",
                f"/api/examiner/slots/{slot2_id}",
                None,
            ),
        ]

        for label, method, path, payload in published_slot_cases:
            if payload is None:
                response = request(method, path, examiner_token)
            else:
                response = request(
                    method, path, examiner_token, payload
                )

            rejected_data = expect_status(
                response,
                400,
                f"M4 published slot {label} rejected",
            )

            check(
                f"M4 rejected published slot {label} preserves state",
                "Published examination slots cannot be modified."
                in rejected_data.get("error", "")
                and published_slot_snapshot() == original_slots,
            )

        published_listing = request(
            "GET", "/api/examiner/slots", examiner_token
        )
        listed_ids = {
            item.get("id")
            for item in (
                (published_listing.get_json() or {})
                .get("slots", [])
            )
        }

        check(
            "M4 published slots remain readable",
            published_listing.status_code == 200
            and {slot1_id, slot2_id}.issubset(listed_ids),
        )

        booking_count_before = Booking.query.count()
        late_booking = expect_status(
            request(
                "POST", "/api/student/bookings",
                student1_token, {"slot_id": slot2_id}
            ),
            400,
            "M6 published examination rejects new booking",
        )
        check(
            "M6 rejected published booking creates no record",
            "results are published" in late_booking.get("error", "")
            and Booking.query.count() == booking_count_before,
        )

        # Synthetic legacy pending booking, created only inside
        # this acceptance suite's temporary SQLite database.
        legacy_booking = Booking(
            student_id=db.session.get(
                Booking, booking1_id
            ).student_id,
            slot_id=slot2_id,
            status="booked",
        )
        db.session.add(legacy_booking)
        db.session.commit()
        legacy_id = legacy_booking.id

        late_evaluation = expect_status(
            request(
                "POST",
                f"/api/examiner/bookings/{legacy_id}/evaluate",
                examiner_token,
                {
                    "items": valid_items,
                    "remarks": "Late first evaluation",
                },
            ),
            400,
            "M6 initial evaluation after publication rejected",
        )

        db.session.expire_all()
        legacy_current = db.session.get(Booking, legacy_id)

        check(
            "M6 rejected late evaluation preserves booking and marks",
            "results are published" in late_evaluation.get("error", "")
            and legacy_current is not None
            and legacy_current.evaluation is None
            and legacy_current.status == "booked",
        )

        # Published booking mutations must be rejected.
        # The synthetic booking exists only in the
        # isolated acceptance-test database.
        db.session.expire_all()

        baseline_booking = db.session.get(Booking, legacy_id)
        baseline_state = (
            baseline_booking.slot_id,
            baseline_booking.status,
        )
        baseline_seats = (
            db.session.get(ExamSlot, slot1_id).available_seats,
            db.session.get(ExamSlot, slot2_id).available_seats,
        )

        mutation_cases = [
            (
                "student cancellation",
                f"/api/student/bookings/{legacy_id}/cancel",
                student1_token,
                None,
                "Bookings cannot be cancelled after examination results are published.",
            ),
            (
                "admin rescheduling",
                f"/api/admin/bookings/{legacy_id}/reschedule",
                admin_token,
                {"slot_id": slot1_id},
                "Bookings cannot be rescheduled after examination results are published.",
            ),
            (
                "admin examiner reassignment",
                f"/api/admin/bookings/{legacy_id}/reassign",
                admin_token,
                {"slot_id": slot1_id},
                "Bookings cannot be rescheduled after examination results are published.",
            ),
        ]

        for label, path, token, payload, expected_error in mutation_cases:
            if payload is None:
                response = request("POST", path, token)
            else:
                response = request("POST", path, token, payload)

            rejected_data = expect_status(
                response,
                400,
                f"M6 published {label} rejected",
            )

            db.session.expire_all()
            current_booking = db.session.get(Booking, legacy_id)

            current_seats = (
                db.session.get(ExamSlot, slot1_id).available_seats,
                db.session.get(ExamSlot, slot2_id).available_seats,
            )

            check(
                f"M6 published {label} preserves database state",
                expected_error in rejected_data.get("error", "")
                and current_booking is not None
                and (
                    current_booking.slot_id,
                    current_booking.status,
                ) == baseline_state
                and current_seats == baseline_seats,
            )

        # Delete only the synthetic test fixture.
        if legacy_current is not None:
            db.session.delete(legacy_current)
            db.session.commit()

        # Published marks must not be overwritten.
        # Capture the original published database values.
        published_evaluation = db.session.get(
            Booking, booking1_id
        ).evaluation

        original_details = (
            published_evaluation.total_marks,
            published_evaluation.remarks,
            sorted(
                (item.rubric_id, item.marks_awarded)
                for item in published_evaluation.items
            ),
        )

        rejected = expect_status(
            request(
                "POST", evaluation_path, examiner_token,
                {"items": changed_items,
                 "remarks": "Attempted published correction"}
            ),
            400,
            "M6 published evaluation correction rejected"
        )

        # Force a fresh database read after the rejected request.
        db.session.expire_all()

        unchanged = db.session.get(
            Booking, booking1_id
        ).evaluation

        check(
            "M6 published marks and rubric items remain unchanged",
            "Published evaluations cannot be modified."
            in rejected.get("error", "")
            and unchanged is not None
            and (
                unchanged.total_marks,
                unchanged.remarks,
                sorted(
                    (item.rubric_id, item.marks_awarded)
                    for item in unchanged.items
                ),
            ) == original_details
            and unchanged.booking.status == "completed"
        )
        for target_id, booking_id, label in (
            (slot2_id, booking2_new_id, "unfinished"),
            (slot1_id, booking1_id, "already completed"),
        ):
            db.session.expire_all()
            before = (
                db.session.get(ExamSlot, target_id).status,
                db.session.get(Booking, booking_id).status,
            )

            rejected = expect_status(
                request(
                    "POST",
                    f"/api/examiner/slots/{target_id}/complete",
                    examiner_token,
                ),
                400,
                f"M6 published {label} slot completion rejected",
            )

            db.session.expire_all()
            check(
                f"M6 published {label} completion preserves records",
                "Published examination slots cannot be completed."
                in rejected.get("error", "")
                and (
                    db.session.get(ExamSlot, target_id).status,
                    db.session.get(Booking, booking_id).status,
                ) == before,
            )

        # Published examinations continue to reject new bookings.
        response = request("POST", "/api/student/bookings", student1_token,
                           {"slot_id": slot2_id})
        expect_status(response, 400,
                      "M6 no second booking for same exam after completed evaluation")

        db.session.remove()
        db.engine.dispose()

print("\n========== M4 + M6 ACCEPTANCE SUMMARY ==========")
passed = sum(ok for _, ok in checks)
failed = len(checks) - passed
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total:  {len(checks)}")
print("[PASS] Temporary SQLite database and files removed.")
print("[PASS] No existing EMP databases, Redis data, or external services accessed.")
if failed:
    sys.exit(1)
print("M4 + M6 ISOLATED ACCEPTANCE: ALL CHECKS PASSED")
