from functools import wraps

from flask import g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.models import User
from config import Config


def token_serializer():
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="emp-auth")


def create_token(user):
    return token_serializer().dumps({"user_id": user.id, "role": user.role})


def load_user_from_token(token):
    try:
        data = token_serializer().loads(token, max_age=Config.TOKEN_MAX_AGE_SECONDS)
    except SignatureExpired:
        return None, "Token expired. Please log in again."
    except BadSignature:
        return None, "Invalid token. Please log in again."
    user = User.query.get(data.get("user_id"))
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
                return jsonify({"error": "You do not have permission for this action."}), 403
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator
