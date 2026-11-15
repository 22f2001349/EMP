"""Isolated JWT authentication and RBAC verification tests."""

import os
import secrets
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Configure an isolated test environment before importing the application.
temp_dir = tempfile.TemporaryDirectory(prefix="emp-jwt-")
database_path = Path(temp_dir.name) / "jwt_test.db"

ADMIN_TEST_PASSWORD = secrets.token_urlsafe(24)
INITIAL_TEST_PASSWORD = secrets.token_urlsafe(24)
EXAMINER_TEST_PASSWORD = secrets.token_urlsafe(24)
STUDENT_TEST_PASSWORD = secrets.token_urlsafe(24)
VALID_TEST_PASSWORD = secrets.token_urlsafe(24)
WRONG_TEST_PASSWORD = secrets.token_urlsafe(24)
os.environ["DATABASE_URL"] = f"sqlite:///{database_path}"
os.environ["SEED_DEMO"] = "0"
os.environ["ALLOW_MANUAL_EXAMINERS"] = "1"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["ADMIN_EMAIL"] = "admin@jwt-test.local"
os.environ["ADMIN_PASSWORD"] = ADMIN_TEST_PASSWORD
os.environ["TOKEN_MAX_AGE_SECONDS"] = "3600"

from app import create_app
from app.models import db, User
from app.auth import create_token

app = create_app()
app.config["TESTING"] = True
client = app.test_client()

results = []


def check(name, condition, detail=""):
    passed = bool(condition)
    results.append((passed, name))
    suffix = f" - {detail}" if detail else ""
    print(f"[{'PASS' if passed else 'FAIL'}] {name}{suffix}")


def create_user(email, name, role, status="active"):
    user = User(
        email=email,
        full_name=name,
        role=role,
        status=status,
    )
    user.set_password(INITIAL_TEST_PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


try:
    with app.app_context():
        db.create_all()

        admin = User.query.filter_by(email="admin@jwt-test.local").first()
        examiner = create_user(
            "examiner@jwt-test.local", "Test Examiner", "examiner"
        )
        student = create_user(
            "student@jwt-test.local", "Test Student", "student"
        )
        inactive = create_user(
            "inactive@jwt-test.local",
            "Inactive Student",
            "student",
            status="inactive",
        )

        # 1. Login tests.
        admin_login = client.post(
            "/api/auth/login",
            json={
                "email": "admin@jwt-test.local",
                "password": ADMIN_TEST_PASSWORD,
            },
        )
        admin_data = admin_login.get_json() or {}
        admin_token = admin_data.get("token")

        check(
            "Predefined admin login",
            admin_login.status_code == 200 and bool(admin_token),
        )

        examiner_login = client.post(
            "/api/auth/login",
            json={
                "email": "examiner@jwt-test.local",
                "password": INITIAL_TEST_PASSWORD,
            },
        )
        examiner_token = (examiner_login.get_json() or {}).get("token")

        check(
            "Examiner login",
            examiner_login.status_code == 200 and bool(examiner_token),
        )

        student_login = client.post(
            "/api/auth/login",
            json={
                "email": "student@jwt-test.local",
                "password": INITIAL_TEST_PASSWORD,
            },
        )
        student_token = (student_login.get_json() or {}).get("token")

        check(
            "Student login",
            student_login.status_code == 200 and bool(student_token),
        )

        # 2. JWT structure and claims.
        claims = jwt.decode(
            student_token,
            os.environ["SECRET_KEY"],
            algorithms=["HS256"],
        )

        check("JWT contains subject claim", claims.get("sub") == str(student.id))
        check("JWT contains role claim", claims.get("role") == "student")
        check("JWT contains issued-at claim", "iat" in claims)
        check("JWT contains expiry claim", "exp" in claims)

        # 3. Authenticated identity endpoint.
        student_headers = {"Authorization": f"Bearer {student_token}"}
        me_response = client.get("/api/auth/me", headers=student_headers)

        check(
            "Valid Bearer token accesses /me",
            me_response.status_code == 200
            and (me_response.get_json() or {}).get("user", {}).get("id")
            == student.id,
        )

        # 4. Missing, invalid and tampered tokens.
        missing_response = client.get("/api/auth/me")
        check("Missing token rejected with 401", missing_response.status_code == 401)

        invalid_response = client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer not.a.valid.jwt"},
        )
        check("Invalid token rejected with 401", invalid_response.status_code == 401)

        tampered_token = student_token[:-1] + (
            "a" if student_token[-1] != "a" else "b"
        )
        tampered_response = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {tampered_token}"},
        )
        check(
            "Tampered token rejected with 401",
            tampered_response.status_code == 401,
        )

        # 5. Expired token.
        now = datetime.now(timezone.utc)
        expired_token = jwt.encode(
            {
                "sub": str(student.id),
                "role": "student",
                "iat": now - timedelta(hours=2),
                "exp": now - timedelta(hours=1),
            },
            os.environ["SECRET_KEY"],
            algorithm="HS256",
        )
        expired_response = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        check(
            "Expired token rejected with 401",
            expired_response.status_code == 401
            and "expired" in (expired_response.get_json() or {}).get(
                "error", ""
            ).lower(),
        )

        # 6. Inactive account checks.
        inactive_login = client.post(
            "/api/auth/login",
            json={
                "email": "inactive@jwt-test.local",
                "password": INITIAL_TEST_PASSWORD,
            },
        )
        check(
            "Inactive account cannot log in",
            inactive_login.status_code == 403,
        )

        inactive_token = create_token(inactive)
        inactive_headers = {"Authorization": f"Bearer {inactive_token}"}
        inactive_me = client.get("/api/auth/me", headers=inactive_headers)

        check(
            "Inactive account token rejected with 401",
            inactive_me.status_code == 401,
        )

        # 7. Role-based access control.
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        examiner_headers = {"Authorization": f"Bearer {examiner_token}"}

        admin_courses = client.get(
            "/api/admin/courses", headers=admin_headers
        )
        check(
            "Admin can access admin courses endpoint",
            admin_courses.status_code == 200,
        )

        student_courses = client.get(
            "/api/admin/courses", headers=student_headers
        )
        check(
            "Student denied admin endpoint with 403",
            student_courses.status_code == 403,
        )

        examiner_courses = client.get(
            "/api/admin/courses", headers=examiner_headers
        )
        check(
            "Examiner denied admin endpoint with 403",
            examiner_courses.status_code == 403,
        )

        # 8. Examiner accounts can only be created by an Admin.
        examiner_payload = {
            "email": "newexaminer@jwt-test.local",
            "password": EXAMINER_TEST_PASSWORD,
            "full_name": "New Examiner",
            "department": "Computer Science",
        }

        admin_create_examiner = client.post(
            "/api/admin/examiners",
            headers=admin_headers,
            json=examiner_payload,
        )
        created_examiner = (
            admin_create_examiner.get_json() or {}
        ).get("examiner", {})

        check(
            "Admin can create an examiner",
            admin_create_examiner.status_code == 201
            and created_examiner.get("role") == "examiner",
        )

        student_create_examiner = client.post(
            "/api/admin/examiners",
            headers=student_headers,
            json={
                **examiner_payload,
                "email": "studentcreated@jwt-test.local",
            },
        )
        check(
            "Student cannot create an examiner",
            student_create_examiner.status_code == 403,
        )

        examiner_create_examiner = client.post(
            "/api/admin/examiners",
            headers=examiner_headers,
            json={
                **examiner_payload,
                "email": "examinercreated@jwt-test.local",
            },
        )
        check(
            "Examiner cannot create another examiner",
            examiner_create_examiner.status_code == 403,
        )

        anonymous_create_examiner = client.post(
            "/api/admin/examiners",
            json={
                **examiner_payload,
                "email": "anonymouscreated@jwt-test.local",
            },
        )
        check(
            "Unauthenticated user cannot create an examiner",
            anonymous_create_examiner.status_code == 401,
        )

        # 9. Public registration must never grant an elevated role.
        registration = client.post(
            "/api/auth/register",
            json={
                "email": "newstudent@jwt-test.local",
                "password": STUDENT_TEST_PASSWORD,
                "full_name": "New Student",
                "role": "admin",
            },
        )
        registered_user = (registration.get_json() or {}).get("user", {})

        check(
            "Public registration succeeds",
            registration.status_code == 201,
        )
        check(
            "Public registration forces student role",
            registered_user.get("role") == "student",
        )

        # 10. Malformed public registration input must return 400.
        malformed_cases = [
            (
                "Numeric email rejected",
                {
                    "email": 123,
                    "password": VALID_TEST_PASSWORD,
                    "full_name": "Test User",
                },
            ),
            (
                "Numeric full name rejected",
                {
                    "email": "numericname@jwt-test.local",
                    "password": VALID_TEST_PASSWORD,
                    "full_name": 123,
                },
            ),
            (
                "Numeric password rejected",
                {
                    "email": "numericpassword@jwt-test.local",
                    "password": 123456,
                    "full_name": "Test User",
                },
            ),
            (
                "Blank email rejected",
                {
                    "email": "   ",
                    "password": VALID_TEST_PASSWORD,
                    "full_name": "Test User",
                },
            ),
            (
                "Blank full name rejected",
                {
                    "email": "blankname@jwt-test.local",
                    "password": VALID_TEST_PASSWORD,
                    "full_name": "   ",
                },
            ),
            (
                "Non-string phone rejected",
                {
                    "email": "badphone@jwt-test.local",
                    "password": VALID_TEST_PASSWORD,
                    "full_name": "Test User",
                    "phone": 12345,
                },
            ),
        ]

        for test_name, malformed_payload in malformed_cases:
            malformed_response = client.post(
                "/api/auth/register",
                json=malformed_payload,
            )
            check(test_name, malformed_response.status_code == 400)

        # 11. Invalid credentials.
        wrong_password = client.post(
            "/api/auth/login",
            json={
                "email": "student@jwt-test.local",
                "password": WRONG_TEST_PASSWORD,
            },
        )
        check(
            "Incorrect password rejected with 401",
            wrong_password.status_code == 401,
        )

except Exception as exc:
    print(f"\n[ERROR] Verification script encountered an exception: {exc}")
    raise

finally:
    passed = sum(1 for result in results if result[0])
    failed = len(results) - passed

    print("\n========== JWT VERIFICATION SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total:  {len(results)}")

    if failed:
        print("\nFailed checks:")
        for success, name in results:
            if not success:
                print(f" - {name}")

    temp_dir.cleanup()

    if failed:
        sys.exit(1)
