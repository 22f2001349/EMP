"""Secure examiner email invitations with one-time password setup."""

import hashlib
import hmac
import os
import re
import secrets
import smtplib
import ssl
from datetime import datetime
from email.mime.text import MIMEText
from urllib.parse import urlencode, urlsplit

from flask import current_app
from itsdangerous import (
    BadSignature,
    SignatureExpired,
    URLSafeTimedSerializer,
)

from app.models import User, db
from config import Config

INVITATION_MAX_AGE = 24 * 60 * 60
INVITATION_SALT = "emp-v2-examiner-invitation-v1"


def _serializer():
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"],
        salt=INVITATION_SALT,
    )


def _fingerprint(user):
    return hashlib.sha256(
        user.password_hash.encode("utf-8")
    ).hexdigest()


def _setup_link(token):
    base = os.environ.get("EXAMINER_SETUP_URL", "").strip()
    if not base:
        return None

    parsed = urlsplit(base)

    if parsed.scheme not in ("http", "https"):
        return None

    if not parsed.hostname or parsed.username or parsed.password:
        return None

    if parsed.query or parsed.fragment:
        return None

    if parsed.scheme == "http" and parsed.hostname not in (
        "localhost", "127.0.0.1",
    ):
        return None

    return base + "?" + urlencode({"token": token})


def create_invited_examiner(payload):
    """Return (examiner, error, HTTP status)."""

    if not isinstance(payload, dict):
        return None, "Invalid request body.", 400

    if "password" in payload:
        return None, "Do not supply a password with an email invitation.", 400

    email = payload.get("email")
    name = payload.get("full_name")
    phone = payload.get("phone", "")
    department = payload.get("department", "")

    if not all(
        isinstance(value, str)
        for value in (email, name, phone, department)
    ):
        return None, "Examiner details must be strings.", 400

    email = email.strip().lower()
    name = name.strip()
    phone = phone.strip()
    department = department.strip()

    if (
        not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
        or len(email) > 120
        or not name
        or len(name) > 120
        or len(phone) > 20
        or len(department) > 80
    ):
        return None, "Invalid examiner details.", 400

    if User.query.filter_by(email=email).first():
        return None, "Email already exists.", 400

    if not Config.SMTP_HOST or not Config.SMTP_FROM:
        return None, "Email delivery is not configured.", 503

    if not _setup_link("configuration-check"):
        return None, "Email invitation setup URL is not configured.", 503

    secret = current_app.config.get("SECRET_KEY")

    if not isinstance(secret, str) or len(secret) < 32:
        return None, "Secure invitation signing key is not configured.", 503

    examiner = User(
        email=email,
        full_name=name,
        role="examiner",
        phone=phone,
        department=department,
        status="invited",
    )

    # Unknown random password: not sent, returned or logged.
    examiner.set_password(secrets.token_urlsafe(48))

    try:
        db.session.add(examiner)
        db.session.flush()
        examiner.examiner_profile.invited_at = datetime.utcnow()

        token = _serializer().dumps({
            "version": 1,
            "user_id": examiner.id,
            "email": examiner.email,
            "password_fingerprint": _fingerprint(examiner),
        })

        link = _setup_link(token)

        body = (
            f"Hello {examiner.full_name},\n\n"
            "An administrator has created an EMP examiner account for you.\n"
            f"Login email: {examiner.email}\n\n"
            "Set your password using this link:\n"
            f"{link}\n\n"
            "This invitation expires after 24 hours and can be used once.\n"
            "An administrator will approve dashboard access after you set your password.\n"
            "If you did not expect this invitation, contact the administrator.\n"
        )

        message = MIMEText(body, _charset="utf-8")
        message["Subject"] = "EMP examiner account invitation"
        message["From"] = Config.SMTP_FROM
        message["To"] = examiner.email

        with smtplib.SMTP(
            Config.SMTP_HOST, Config.SMTP_PORT, timeout=8
        ) as smtp:
            smtp.starttls(context=ssl.create_default_context())

            if Config.SMTP_USER:
                smtp.login(
                    Config.SMTP_USER,
                    Config.SMTP_PASSWORD,
                )

            refused = smtp.sendmail(
                Config.SMTP_FROM,
                [examiner.email],
                message.as_string(),
            )

            if isinstance(refused, dict) and refused:
                raise RuntimeError("SMTP recipient refused")

        # Do not commit an account if delivery raised an error.
        db.session.commit()

    except Exception as exc:
        db.session.rollback()
        current_app.logger.warning(
            "Examiner invitation failed: %s",
            type(exc).__name__,
        )
        return None, "Email invitation delivery failed.", 503

    return examiner, None, 201


def accept_examiner_invitation(token, password):
    """Set the password for a signed invitation and request approval."""

    if (
        not isinstance(token, str)
        or not token
        or len(token) > 4096
        or not isinstance(password, str)
        or len(password) < 8
    ):
        return None, "Invalid token or password.", 400

    try:
        data = _serializer().loads(
            token, max_age=INVITATION_MAX_AGE
        )
    except SignatureExpired:
        return None, "Invitation expired.", 410
    except BadSignature:
        return None, "Invalid invitation.", 400

    if not isinstance(data, dict) or data.get("version") != 1:
        return None, "Invalid invitation.", 400

    user_id = data.get("user_id")

    if type(user_id) is not int:
        return None, "Invalid invitation.", 400

    examiner = db.session.get(User, user_id)

    if (
        examiner is None
        or examiner.role != "examiner"
        or examiner.status not in ("invited", "inactive")
        or examiner.email != data.get("email")
        or not isinstance(
            data.get("password_fingerprint"), str
        )
        or not hmac.compare_digest(
            _fingerprint(examiner),
            data["password_fingerprint"],
        )
    ):
        return None, "Invitation is no longer valid.", 410

    examiner.set_password(password)
    examiner.status = "pending_approval"
    db.session.commit()

    return examiner, None, 200
