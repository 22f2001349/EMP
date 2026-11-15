"""Isolated validation tests for admin examiner/student management routes."""
import os
import secrets
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Configure the temporary database BEFORE importing the Flask application.
temp_dir = tempfile.TemporaryDirectory(prefix="emp-validation-")
database_path = Path(temp_dir.name) / "validation.db"

INITIAL_TEST_PASSWORD = secrets.token_urlsafe(24)
VALID_TEST_PASSWORD = secrets.token_urlsafe(24)
UPDATED_TEST_PASSWORD = secrets.token_urlsafe(24)
os.environ["DATABASE_URL"] = f"sqlite:///{database_path}"
os.environ["SEED_DEMO"] = "0"
os.environ["ALLOW_MANUAL_EXAMINERS"] = "1"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(24)

from app import create_app
from app.models import db, User

app = create_app()
client = app.test_client()
results = []


def check(name, condition, detail=""):
    passed = bool(condition)
    results.append((passed, name))
    print(f"[{'PASS' if passed else 'FAIL'}] {name}" +
          (f" — {detail}" if detail else ""))


def create_user(email, name, role):
    user = User(
        email=email,
        full_name=name,
        role=role,
        status="active",
    )
    user.set_password(INITIAL_TEST_PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user.id


try:
    with app.app_context():
        db.create_all()

        admin_id = create_user("admin@test.local", "Test Admin", "admin")
        examiner_id = create_user("examiner@test.local", "Original Examiner", "examiner")
        student_id = create_user("student@test.local", "Original Student", "student")

        login = client.post(
            "/api/auth/login",
            json={"email": "admin@test.local", "password": INITIAL_TEST_PASSWORD},
        )
        token = (login.get_json() or {}).get("token")
        headers = {"Authorization": f"Bearer {token}"}
        check("temporary admin login", login.status_code == 200 and bool(token))

        # Examiner creation validation.
        response = client.post(
            "/api/admin/examiners",
            json={
                "email": "blank-name@test.local",
                "full_name": "   ",
                "password": VALID_TEST_PASSWORD,
            },
            headers=headers,
        )
        check("reject blank examiner name", response.status_code == 400)

        response = client.post(
            "/api/admin/examiners",
            json={
                "email": 123,
                "full_name": "Valid Name",
                "password": VALID_TEST_PASSWORD,
            },
            headers=headers,
        )
        check("reject non-string examiner email", response.status_code == 400)

        response = client.post(
            "/api/admin/examiners",
            json={
                "email": "bad-name@test.local",
                "full_name": 123,
                "password": VALID_TEST_PASSWORD,
            },
            headers=headers,
        )
        check("reject non-string examiner name", response.status_code == 400)

        response = client.post(
            "/api/admin/examiners",
            json={
                "email": "short-password@test.local",
                "full_name": "Valid Name",
                "password": "123",
            },
            headers=headers,
        )
        check("reject short examiner password", response.status_code == 400)

        response = client.post(
            "/api/admin/examiners",
            json={
                "email": "valid-examiner@test.local",
                "full_name": "  Valid Examiner  ",
                "password": VALID_TEST_PASSWORD,
                "phone": "1234567890",
                "department": "Computer Science",
            },
            headers=headers,
        )
        created_data = response.get_json() or {}
        created_examiner = created_data.get("examiner") or {}
        check(
            "create valid examiner",
            response.status_code == 201
            and created_examiner.get("full_name") == "Valid Examiner",
        )

        # Examiner update: invalid status must not partially update name.
        response = client.put(
            f"/api/admin/examiners/{examiner_id}",
            json={"full_name": "Changed Name", "status": "invalid"},
            headers=headers,
        )
        db.session.expire_all()
        examiner = db.session.get(User, examiner_id)
        check(
            "reject invalid examiner status",
            response.status_code == 400
            and examiner.full_name == "Original Examiner"
            and examiner.status == "active",
        )

        response = client.put(
            f"/api/admin/examiners/{examiner_id}",
            json={"password": "123"},
            headers=headers,
        )
        check("reject short examiner update password", response.status_code == 400)

        response = client.put(
            f"/api/admin/examiners/{examiner_id}",
            json={"full_name": 123},
            headers=headers,
        )
        check("reject non-string examiner update name", response.status_code == 400)

        response = client.put(
            f"/api/admin/examiners/{examiner_id}",
            json={
                "full_name": "  Updated Examiner  ",
                "status": "inactive",
                "phone": "9876543210",
                "department": "Physics",
                "password": UPDATED_TEST_PASSWORD,
            },
            headers=headers,
        )
        db.session.expire_all()
        examiner = db.session.get(User, examiner_id)
        check(
            "accept valid examiner update",
            response.status_code == 200
            and examiner.full_name == "Updated Examiner"
            and examiner.status == "inactive"
            and examiner.phone == "9876543210"
            and examiner.department == "Physics",
        )
        check(
            "examiner password remains hashed",
            examiner.password_hash != UPDATED_TEST_PASSWORD
            and examiner.check_password(UPDATED_TEST_PASSWORD),
        )

        # Student update: invalid status must not partially update name.
        response = client.put(
            f"/api/admin/students/{student_id}",
            json={"full_name": "Changed Student", "status": "invalid"},
            headers=headers,
        )
        db.session.expire_all()
        student = db.session.get(User, student_id)
        check(
            "reject invalid student status without partial update",
            response.status_code == 400
            and student.full_name == "Original Student"
            and student.status == "active",
        )

        response = client.put(
            f"/api/admin/students/{student_id}",
            json={"full_name": 123},
            headers=headers,
        )
        check("reject non-string student name", response.status_code == 400)

        response = client.put(
            f"/api/admin/students/{student_id}",
            json={"full_name": "  Updated Student  ", "status": "inactive"},
            headers=headers,
        )
        db.session.expire_all()
        student = db.session.get(User, student_id)
        check(
            "accept valid student update",
            response.status_code == 200
            and student.full_name == "Updated Student"
            and student.status == "inactive",
        )

        # Reactivate the test student so login succeeds and RBAC is tested separately.
        student.status = "active"
        db.session.commit()

        # Role protection: a student token cannot access examiner management.
        student_login = client.post(
            "/api/auth/login",
            json={"email": "student@test.local", "password": INITIAL_TEST_PASSWORD},
        )
        student_token = (student_login.get_json() or {}).get("token")
        student_headers = {"Authorization": f"Bearer {student_token}"}
        denied = client.post(
            "/api/admin/examiners",
            json={
                "email": "unauthorized@test.local",
                "full_name": "Unauthorized",
                "password": VALID_TEST_PASSWORD,
            },
            headers=student_headers,
        )
        check("student cannot create examiner", denied.status_code == 403)

finally:
    # Close the app's scoped session before removing the temporary database.
    with app.app_context():
        db.session.remove()
        db.engine.dispose()
    temp_dir.cleanup()

passed = sum(1 for result, _ in results if result)
failed = len(results) - passed
print(f"\n{passed} passed, {failed} failed")
sys.exit(0 if failed == 0 else 1)
