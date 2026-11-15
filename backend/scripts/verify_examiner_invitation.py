"""Isolated examiner invitation contract tests. No real email or production DB."""

import os
import secrets
import re
import sys
import tempfile
import unittest
from email import message_from_string
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TEMP = tempfile.TemporaryDirectory(prefix="emp-invite-test-")
DB_PATH = Path(TEMP.name) / "invitation-test.db"

ADMIN_TEST_PASSWORD = secrets.token_urlsafe(24)
LEGACY_TEST_PASSWORD = secrets.token_urlsafe(24)
EXAMINER_TEST_PASSWORD = secrets.token_urlsafe(24)
REPLAY_TEST_PASSWORD = secrets.token_urlsafe(24)
MANUAL_TEST_PASSWORD = secrets.token_urlsafe(24)
TEMPORARY_TEST_PASSWORD = secrets.token_urlsafe(24)
VALID_TEST_PASSWORD = secrets.token_urlsafe(24)
STRONG_TEST_PASSWORD = secrets.token_urlsafe(24)
ALTERNATIVE_TEST_PASSWORD = secrets.token_urlsafe(24)
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"
os.environ["SEED_DEMO"] = "0"
os.environ["ALLOW_MANUAL_EXAMINERS"] = "1"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["ADMIN_EMAIL"] = "admin@invite-test.invalid"
os.environ["ADMIN_PASSWORD"] = ADMIN_TEST_PASSWORD
os.environ["SMTP_HOST"] = "smtp.invite-test.invalid"
os.environ["SMTP_PORT"] = "587"
os.environ["SMTP_FROM"] = "noreply@invite-test.invalid"
os.environ["SMTP_USER"] = ""
os.environ["SMTP_PASSWORD"] = ""
os.environ["EXAMINER_SETUP_URL"] = (
    "http://localhost:5173/examiner/setup"
)

from app import create_app
from app.models import User, db
from config import Config


class ExaminerInvitationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config["TESTING"] = True

        actual = cls.app.config.get("SQLALCHEMY_DATABASE_URI")
        expected = os.environ["DATABASE_URL"]

        if actual != expected:
            raise RuntimeError(
                "STOP: Application is not using the isolated test DB"
            )

        cls.ctx = cls.app.app_context()
        cls.ctx.push()
        db.create_all()

        admin = User.query.filter_by(
            email="admin@invite-test.invalid"
        ).first()

        if admin is None:
            admin = User(
                email="admin@invite-test.invalid",
                full_name="Invitation Test Admin",
                role="admin",
                status="active",
            )
            db.session.add(admin)

        admin.set_password(ADMIN_TEST_PASSWORD)
        db.session.commit()

        cls.client = cls.app.test_client()

        login = cls.client.post(
            "/api/auth/login",
            json={
                "email": "admin@invite-test.invalid",
                "password": ADMIN_TEST_PASSWORD,
            },
        )

        if login.status_code != 200:
            raise RuntimeError("Isolated admin login failed")

        cls.headers = {
            "Authorization": "Bearer " + login.json["token"]
        }

    @classmethod
    def tearDownClass(cls):
        db.session.remove()
        cls.ctx.pop()
        TEMP.cleanup()

    def test_01_existing_examiner_creation_still_works(self):
        response = self.client.post(
            "/api/admin/examiners",
            headers=self.headers,
            json={
                "email": "legacy@invite-test.invalid",
                "full_name": "Legacy Examiner",
                "password": LEGACY_TEST_PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 201)

        examiner = User.query.filter_by(
            email="legacy@invite-test.invalid"
        ).first()

        self.assertIsNotNone(examiner)
        self.assertEqual(examiner.status, "active")

    def test_02_email_invitation_and_one_time_setup(self):
        with patch("smtplib.SMTP") as smtp, patch(
            "smtplib.SMTP_SSL"
        ):
            response = self.client.post(
                "/api/admin/examiners",
                headers=self.headers,
                json={
                    "email": "invited@invite-test.invalid",
                    "full_name": "Invited Examiner",
                    "invite_by_email": True,
                },
            )

            self.assertEqual(response.status_code, 201)

            examiner = User.query.filter_by(
                email="invited@invite-test.invalid"
            ).first()

            self.assertIsNotNone(examiner)
            self.assertEqual(examiner.status, "invited")
            self.assertIsNotNone(examiner.examiner_profile.invited_at)
            premature = self.client.put(
                f"/api/admin/examiners/{examiner.id}", headers=self.headers,
                json={"status": "active", "password": EXAMINER_TEST_PASSWORD},
            )
            self.assertEqual(premature.status_code, 400)

            connection = smtp.return_value.__enter__.return_value
            connection.sendmail.assert_called_once()

            raw_message = connection.sendmail.call_args.args[2]
            message = message_from_string(raw_message)
            body = message.get_payload(decode=True).decode(
                "utf-8"
            )

            urls = re.findall(r"https?://[^\s<>]+", body)
            tokens = []

            for url in urls:
                parsed = urlparse(url)
                tokens.extend(
                    parse_qs(parsed.query).get("token", [])
                )

            self.assertEqual(len(tokens), 1)
            token = tokens[0]

            self.assertNotIn(
                LEGACY_TEST_PASSWORD, body
            )

        accepted = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": token,
                "password": EXAMINER_TEST_PASSWORD,
            },
        )

        self.assertEqual(accepted.status_code, 200)

        db.session.refresh(examiner)
        self.assertEqual(examiner.status, "pending_approval")
        self.assertEqual(self.client.post(
            "/api/auth/login", json={"email": examiner.email, "password": EXAMINER_TEST_PASSWORD},
        ).status_code, 403)
        denied = self.client.put(f"/api/admin/examiners/{examiner.id}", json={"status": "active"})
        self.assertEqual(denied.status_code, 401)
        approved = self.client.put(
            f"/api/admin/examiners/{examiner.id}", headers=self.headers, json={"status": "active"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertIsNotNone(examiner.examiner_profile.approved_at)

        login = self.client.post(
            "/api/auth/login",
            json={
                "email": "invited@invite-test.invalid",
                "password": EXAMINER_TEST_PASSWORD,
            },
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(self.client.get(
            "/api/examiner/dashboard", headers={"Authorization": "Bearer " + login.json["token"]},
        ).status_code, 200)

        replay = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": token,
                "password": REPLAY_TEST_PASSWORD,
            },
        )
        self.assertIn(replay.status_code, (400, 401, 410))

    def test_manual_creation_requires_local_opt_in(self):
        with patch.object(Config, "ALLOW_MANUAL_EXAMINERS", False):
            response = self.client.post(
                "/api/admin/examiners", headers=self.headers,
                json={"email": "manual@invite-test.invalid", "full_name": "Manual Examiner", "password": MANUAL_TEST_PASSWORD},
            )
        self.assertEqual(response.status_code, 400)

    def test_03_missing_smtp_must_not_create_account(self):
        original = Config.SMTP_HOST

        try:
            Config.SMTP_HOST = ""

            response = self.client.post(
                "/api/admin/examiners",
                headers=self.headers,
                json={
                    "email": "no-smtp@invite-test.invalid",
                    "full_name": "No SMTP Examiner",
                    "invite_by_email": True,
                },
            )

            self.assertEqual(
                response.status_code, 503, response.get_json()
            )
            self.assertRegex(
                response.get_json().get("error", "").lower(),
                r"email|smtp|deliver",
            )

            account = User.query.filter_by(
                email="no-smtp@invite-test.invalid"
            ).first()

            self.assertIsNone(account)
        finally:
            Config.SMTP_HOST = original


    def test_04_smtp_delivery_failure_does_not_create_account(self):
        with patch("smtplib.SMTP") as smtp:
            connection = smtp.return_value.__enter__.return_value
            connection.sendmail.side_effect = OSError(
                "Simulated SMTP delivery failure"
            )

            response = self.client.post(
                "/api/admin/examiners",
                headers=self.headers,
                json={
                    "email": "smtp-failure@invite-test.invalid",
                    "full_name": "SMTP Failure Examiner",
                    "invite_by_email": True,
                },
            )

            self.assertEqual(
                response.status_code, 503, response.get_json()
            )

            examiner = User.query.filter_by(
                email="smtp-failure@invite-test.invalid"
            ).first()

            self.assertIsNone(examiner)



    def _create_pending_examiner(self, email):
        examiner = User(
            email=email,
            full_name="Security Test Examiner",
            role="examiner",
            status="inactive",
        )
        examiner.set_password(TEMPORARY_TEST_PASSWORD)
        db.session.add(examiner)
        db.session.commit()
        return examiner

    def _sign_test_invitation(self, examiner, timestamp=None):
        from app.services.examiner_invitation import (
            _fingerprint,
            _serializer,
        )

        payload = {
            "version": 1,
            "user_id": examiner.id,
            "email": examiner.email,
            "password_fingerprint": _fingerprint(examiner),
        }

        if timestamp is None:
            return _serializer().dumps(payload)

        with patch(
            "itsdangerous.timed.TimestampSigner.get_timestamp",
            return_value=timestamp,
        ):
            return _serializer().dumps(payload)

    def test_05_invalid_token_rejected(self):
        response = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": "invalid.token.signature",
                "password": VALID_TEST_PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_06_expired_token_rejected(self):
        import time

        examiner = self._create_pending_examiner(
            "expired@invite-test.invalid"
        )

        token = self._sign_test_invitation(
            examiner,
            timestamp=int(time.time()) - (25 * 60 * 60),
        )

        response = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": token,
                "password": VALID_TEST_PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 410)

        db.session.refresh(examiner)
        self.assertEqual(examiner.status, "inactive")

    def test_07_pending_examiner_cannot_login(self):
        examiner = self._create_pending_examiner(
            "pending@invite-test.invalid"
        )

        response = self.client.post(
            "/api/auth/login",
            json={
                "email": examiner.email,
                "password": TEMPORARY_TEST_PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_08_weak_password_and_token_replay(self):
        examiner = self._create_pending_examiner(
            "weak-password@invite-test.invalid"
        )

        token = self._sign_test_invitation(examiner)

        weak = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": token,
                "password": "1234567",
            },
        )

        self.assertEqual(weak.status_code, 400)

        db.session.refresh(examiner)
        self.assertEqual(examiner.status, "inactive")

        valid = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": token,
                "password": STRONG_TEST_PASSWORD,
            },
        )

        self.assertEqual(valid.status_code, 200)

        replay = self.client.post(
            "/api/auth/accept-examiner-invite",
            json={
                "token": token,
                "password": ALTERNATIVE_TEST_PASSWORD,
            },
        )

        self.assertEqual(replay.status_code, 410)



if __name__ == "__main__":
    unittest.main(verbosity=2)
