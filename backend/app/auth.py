from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import g, jsonify, request

from app.models import User, db
from config import Config


def create_token(user):
    """Create a signed JWT for an authenticated user."""
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(seconds=Config.TOKEN_MAX_AGE_SECONDS),
    }

    return jwt.encode(
        payload,
        Config.SECRET_KEY,
        algorithm="HS256",
    )


def load_user_from_token(token):
    """Validate a JWT and load its active user from the database."""
    try:
        data = jwt.decode(
            token,
            Config.SECRET_KEY,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]},
        )
    except jwt.ExpiredSignatureError:
        return None, "Token expired. Please log in again."
    except jwt.InvalidTokenError:
        return None, "Invalid token. Please log in again."

    try:
        user_id = int(data["sub"])
    except (KeyError, TypeError, ValueError):
        return None, "Invalid token. Please log in again."

    user = db.session.get(User, user_id)

    if not user or user.status != "active":
        return None, "Account is inactive or not found."

    return user, None


def get_bearer_token():
    header = request.headers.get("Authorization", "")

    if header.startswith("Bearer "):
        return header[7:].strip()

    return None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = get_bearer_token()

        if not token:
            return jsonify({"error": "Authentication required."}), 401

        user, error = load_user_from_token(token)

        if error:
            return jsonify({"error": error}), 401

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            token = get_bearer_token()

            if not token:
                return jsonify({"error": "Authentication required."}), 401

            user, error = load_user_from_token(token)

            if error:
                return jsonify({"error": error}), 401

            if user.role not in roles:
                return jsonify({
                    "error": "You do not have permission for this action."
                }), 403

            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator
