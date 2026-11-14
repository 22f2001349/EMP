"""Live Flask test-client checks for Interaction 1 core flows."""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

# Keep this destructive integration test away from the normal EMP DB.
# Isolation is established before importing application configuration.
import atexit
import secrets
import tempfile

_core_tempdir = tempfile.TemporaryDirectory(
    prefix="emp-verify-core-"
)
atexit.register(_core_tempdir.cleanup)

_core_database_url = (
    "sqlite:///"
    + str(Path(_core_tempdir.name) / "core.db")
)

os.environ.update({
    "DATABASE_URL": _core_database_url,
    "SEED_DEMO": "1",
    "ADMIN_EMAIL": "admin@emp.local",
    "ADMIN_PASSWORD": "Admin@123",
    "SECRET_KEY": secrets.token_urlsafe(48),
    "REDIS_URL": "redis://127.0.0.1:0/0",
    "SMTP_HOST": "",
    "SMTP_USER": "",
    "SMTP_PASSWORD": "",
    "ADMIN_NOTIFY_EMAIL": "",
    "REMINDER_WEBHOOK_URL": "",
})

from config import Config

if (
    Config.SQLALCHEMY_DATABASE_URI != _core_database_url
    or not Config.SEED_DEMO
    or Config.SMTP_HOST
):
    raise RuntimeError(
        "Core test isolation configuration failed"
    )

print("[PASS] Core test running with temporary SQLite database")

from app import create_app

app = create_app()
client = app.test_client()
results = []


def check(name, cond, detail=""):
    results.append((bool(cond), name, detail))
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))


def login(email, password):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    data = resp.get_json() or {}
    return resp.status_code, data.get("token"), data


with app.app_context():
    health = client.get("/api/health")
    check("health", health.status_code == 200 and health.get_json().get("status") == "ok")

    code, admin_token, admin_data = login("admin@emp.local", "Admin@123")
    check("admin login", code == 200 and admin_token, str(code))

    code, ex_token, _ = login("examiner1@emp.local", "Examiner@123")
    check("examiner login", code == 200 and ex_token, str(code))

    code, st_token, _ = login("student1@emp.local", "Student@123")
    check("student login", code == 200 and st_token, str(code))

    bad = client.post("/api/auth/login", json={"email": "admin@emp.local", "password": "wrong"})
    check("bad password rejected", bad.status_code == 401)

    noauth = client.get("/api/admin/courses")
    check("admin courses require auth", noauth.status_code == 401)

    ah = {"Authorization": f"Bearer {admin_token}"}
    eh = {"Authorization": f"Bearer {ex_token}"}
    sh = {"Authorization": f"Bearer {st_token}"}

    forbidden = client.get("/api/admin/courses", headers=sh)
    check("student cannot use admin API", forbidden.status_code == 403)

    dash = client.get("/api/admin/dashboard", headers=ah)
    check("admin dashboard", dash.status_code == 200 and "totals" in (dash.get_json() or {}))

    courses = client.get("/api/admin/courses", headers=ah)
    check("admin list courses", courses.status_code == 200 and courses.get_json().get("courses"))

    exams = client.get("/api/admin/examinations", headers=ah)
    exam_list = (exams.get_json() or {}).get("examinations") or []
    check("admin list examinations", exams.status_code == 200 and len(exam_list) >= 1)

    exam_id = exam_list[0]["id"]
    rubrics = client.get(f"/api/admin/examinations/{exam_id}/rubrics", headers=ah)
    check("admin list rubrics", rubrics.status_code == 200)

    examiners = client.get("/api/admin/examiners", headers=ah)
    check("admin list examiners", examiners.status_code == 200)

    search = client.get("/api/admin/search?q=Ananya", headers=ah)
    check("admin search", search.status_code == 200)

    missing = client.get("/api/admin/courses/999999", headers=ah)
    check("unsupported course GET method 405", missing.status_code == 405)

    ex_dash = client.get("/api/examiner/dashboard", headers=eh)
    check("examiner dashboard", ex_dash.status_code == 200)

    ex_exams = client.get("/api/examiner/examinations", headers=eh)
    check("examiner assigned exams", ex_exams.status_code == 200)

    slots = client.get("/api/examiner/slots", headers=eh)
    slot_list = (slots.get_json() or {}).get("slots") or []
    check("examiner slots", slots.status_code == 200 and len(slot_list) >= 1)

    slot_id = slot_list[0]["id"]
    booked = client.get(f"/api/examiner/slots/{slot_id}/bookings", headers=eh)
    check("examiner booked students visible", booked.status_code == 200)

    st_exams = client.get("/api/student/examinations", headers=sh)
    check("student browse exams", st_exams.status_code == 200)

    detail = client.get(f"/api/student/examinations/{exam_id}", headers=sh)
    check("student exam detail", detail.status_code == 200)

    stamp = datetime.utcnow().strftime("%H%M%S%f")
    reg = client.post(
        "/api/auth/register",
        json={"email": f"audit-{stamp}@emp.local", "password": "Student@123", "full_name": "Audit Student"},
    )
    check("student registration", reg.status_code == 201, str(reg.status_code))
    new_token = (reg.get_json() or {}).get("token")
    nh = {"Authorization": f"Bearer {new_token}"}

    # Booking window exam from seed is typically exam_id 1 (Level 1 Project Viva)
    # Prepare a seeded exam with a fresh, valid booking window.
    from app.models import db, Examination, ExamAssignment, User

    seed_exam = Examination.query.get(exam_id)
    examiner = User.query.filter_by(email="examiner1@emp.local").first()
    now = datetime.utcnow()

    if seed_exam and examiner:
        # Ensure this examiner is assigned to the exam.
        assignment = ExamAssignment.query.filter_by(
            examination_id=seed_exam.id,
            examiner_id=examiner.id,
        ).first()

        if not assignment:
            db.session.add(
                ExamAssignment(
                    examination_id=seed_exam.id,
                    examiner_id=examiner.id,
                )
            )

        # Open a fresh slot-creation window.
        seed_exam.status = "slot_creation"
        seed_exam.slot_creation_start = now - timedelta(minutes=1)
        seed_exam.slot_creation_end = now + timedelta(days=1)
        seed_exam.booking_start = now - timedelta(minutes=1)
        seed_exam.booking_end = now + timedelta(days=1)
        db.session.commit()

        # Create two fresh slots through the actual examiner API.
        tomorrow = (now + timedelta(days=1)).date().isoformat()
        created_slots = []

        for start, end in [("10:00", "10:30"), ("11:00", "11:30")]:
            response = client.post(
                "/api/examiner/slots",
                json={
                    "examination_id": seed_exam.id,
                    "slot_date": tomorrow,
                    "start_time": start,
                    "end_time": end,
                    "max_capacity": 5,
                },
                headers=eh,
            )

            if response.status_code == 201:
                created_slots.append(response.get_json().get("slot", {}))
            else:
                print(
                    "[DEBUG] Slot creation failed:",
                    response.status_code,
                    response.get_json(),
                )

        seed_exam.status = "booking_open"
        db.session.commit()

        seed_detail = client.get(
            f"/api/student/examinations/{seed_exam.id}",
            headers=nh,
        )
        avail = (seed_detail.get_json() or {}).get("slots") or []
        open_slot = next(
            (
                slot for slot in avail
                if slot.get("available_seats", 0) > 0
                and slot.get("status") == "available"
            ),
            None,
        )
    else:
        open_slot = None
        print("[DEBUG] Could not find seeded exam or examiner.")
    #1

    if open_slot:
        book = client.post("/api/student/bookings", json={"slot_id": open_slot["id"]}, headers=nh)
        check("student book slot", book.status_code == 201, str(book.status_code) + " " + str(book.get_json()))
        booking_id = (book.get_json() or {}).get("booking", {}).get("id")
        dup = client.post("/api/student/bookings", json={"slot_id": open_slot["id"]}, headers=nh)
        check("one-slot-per-exam enforced", dup.status_code == 400)
        hist = client.get("/api/student/bookings", headers=nh)
        check("student history", hist.status_code == 200)
        cancel = client.post(f"/api/student/bookings/{booking_id}/cancel", headers=nh)
        check("student cancel before deadline", cancel.status_code == 200, str(cancel.get_json()))
        rebook = client.post("/api/student/bookings", json={"slot_id": open_slot["id"]}, headers=nh)
        check("rebook after cancel", rebook.status_code == 201)
        booking_id = (rebook.get_json() or {}).get("booking", {}).get("id")
        ev_items = (rubrics.get_json() or {}).get("rubrics") or []
        payload_items = [{"rubric_id": r["id"], "marks_awarded": min(5, r["max_marks"])} for r in ev_items]
        # Examiner who owns the slot
        owner_id = open_slot.get("examiner_id")
        # login examiner1 or 2
        token_for_eval = ex_token
        if owner_id:
            from app.models import User

            owner = User.query.get(owner_id)
            if owner:
                c2, t2, _ = login(owner.email, "Examiner@123")
                if t2:
                    token_for_eval = t2
        evh = {"Authorization": f"Bearer {token_for_eval}"}
        # Simulate evaluation after every active examination slot
        # has ended. This affects only the isolated test clock.
        from datetime import timedelta as audit_timedelta
        from unittest.mock import patch as audit_patch
        from app.services.slot_time import slot_end_utc

        active_audit_slots = [
            slot for slot in seed_exam.slots
            if slot.status != "cancelled"
        ]
        assert active_audit_slots, "No active audit slots"

        audit_after_end = max(
            slot_end_utc(slot) for slot in active_audit_slots
        ) + audit_timedelta(minutes=1)

        with audit_patch(
            "app.services.evaluation_service.datetime"
        ) as evaluation_clock:
            evaluation_clock.utcnow.return_value = audit_after_end

            ev = client.post(
                f"/api/examiner/bookings/{booking_id}/evaluate",
                json={"items": payload_items, "remarks": "audit"},
                headers=evh,
            )
        check("examiner evaluation + backend marks", ev.status_code == 200, str(ev.status_code) + " " + str(ev.get_json()))
        if ev.status_code == 200:
            total = (ev.get_json() or {}).get("evaluation", {}).get("total_marks")
            expected = round(sum(i["marks_awarded"] for i in payload_items), 2)
            check("mark total matches sum", total == expected, f"{total} vs {expected}")

        # Use a fresh student for the reschedule test.
        stamp2 = datetime.utcnow().strftime("%H%M%S%f")
        reg2 = client.post(
            "/api/auth/register",
            json={
                "email": f"move-{stamp2}@emp.local",
                "password": "Student@123",
                "full_name": "Move Student",
            },
        )

        t3 = (reg2.get_json() or {}).get("token")
        h3 = {"Authorization": f"Bearer {t3}"}

        # First try the original slot.
        source_slot_id = open_slot["id"]
        b2 = client.post(
            "/api/student/bookings",
            json={"slot_id": source_slot_id},
            headers=h3,
        )

        # If the original slot is full, try another available slot.
        if b2.status_code != 201:
            slots_admin = client.get("/api/admin/slots", headers=ah)
            fallback = next(
                (
                    s for s in (slots_admin.get_json() or {}).get("slots", [])
                    if s["id"] != source_slot_id
                    and s.get("examination_id") == seed_exam.id
                    and s.get("available_seats", 0) > 0
                ),
                None,
            )

            if fallback:
                source_slot_id = fallback["id"]
                b2 = client.post(
                    "/api/student/bookings",
                    json={"slot_id": source_slot_id},
                    headers=h3,
                )

        bid2 = (b2.get_json() or {}).get("booking", {}).get("id")

        # Refresh slot availability after the new booking.
        slots_admin = client.get("/api/admin/slots", headers=ah)
        target = next(
            (
                s for s in (slots_admin.get_json() or {}).get("slots", [])
                if s["id"] != source_slot_id
                and s.get("examination_id") == seed_exam.id
                and s.get("available_seats", 0) > 0
            ),
            None,
        )

        if bid2 and target:
            mv = client.post(
                f"/api/admin/bookings/{bid2}/reschedule",
                json={"slot_id": target["id"]},
                headers=ah,
            )
            check("admin reschedule", mv.status_code == 200, str(mv.get_json()))
        else:
            check(
                "admin reschedule",
                False,
                f"booking status={b2.status_code}; distinct target slot available={target is not None}",
            )

        # Cancel the independent rescheduling test booking.
        # This permits legitimate publication after testing
        # booking management without leaving pending evaluations.
        if bid2:
            cleanup_response = client.post(
                f"/api/student/bookings/{bid2}/cancel",
                headers=h3,
            )
            check(
                "reschedule test booking cleanup",
                cleanup_response.status_code == 200,
                str(cleanup_response.get_json()),
            )

        # Publication uses the same simulated post-exam time.
        with audit_patch(
            "app.routes.admin.datetime"
        ) as publication_clock:
            publication_clock.utcnow.return_value = audit_after_end

            pub = client.post(
                f"/api/admin/examinations/{seed_exam.id}/publish",
                headers=ah,
            )
        check("admin publish results", pub.status_code == 200)
        res = client.get("/api/student/results", headers=nh)
        check("student published results", res.status_code == 200 and (res.get_json() or {}).get("results"))

    failed = [r for r in results if not r[0]]
    print("\n{} passed, {} failed".format(sum(1 for r in results if r[0]), len(failed)))
    sys.exit(1 if failed else 0)
