from flask import Blueprint, g, jsonify, request

from app.auth import create_token, login_required, roles_required
from app.models import User, db
from app.services.rules import required_fields
from app.services.examiner_invitation import accept_examiner_invitation

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/accept-examiner-invite")
def accept_examiner_invite():
    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request."}), 400

    examiner, error, status = accept_examiner_invitation(
        payload.get("token"),
        payload.get("password"),
    )

    if error:
        return jsonify({"error": error}), status

    return jsonify({
        "message": "Password set. An administrator must approve dashboard access before you can sign in.",
        "examiner": examiner.to_dict(),
    }), 200


@auth_bp.post("/register")
def register():
    payload = request.get_json(silent=True) or {}
    missing = required_fields(payload, ["email", "password", "full_name"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    if not all(
        isinstance(payload[field], str)
        for field in ("email", "password", "full_name")
    ):
        return jsonify({
            "error": "Email, password and full_name must be strings."
        }), 400

    email = payload["email"].strip().lower()
    password = payload["password"]
    full_name = payload["full_name"].strip()
    phone = payload.get("phone") or ""

    if not email or not full_name:
        return jsonify({
            "error": "Email and full_name cannot be blank."
        }), 400

    if not isinstance(phone, str):
        return jsonify({"error": "Phone must be a string."}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 400

    user = User(
        email=email,
        full_name=full_name,
        role="student",  # public registration cannot choose admin/examiner
        phone=phone.strip(),
        department="",
        status="active",
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    token = create_token(user)
    return jsonify({"message": "Registration successful.", "token": token, "user": user.to_dict()}), 201


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    missing = required_fields(payload, ["email", "password"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    email = payload["email"].strip().lower()
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(payload["password"]):
        return jsonify({"error": "Invalid email or password."}), 401
    if user.status == "pending_approval":
        return jsonify({"error": "This examiner account is awaiting administrator approval."}), 403
    if user.status != "active":
        return jsonify({"error": "This account is inactive. Contact admin."}), 403

    token = create_token(user)
    return jsonify({"message": "Login successful.", "token": token, "user": user.to_dict()})


@auth_bp.post("/logout")
@login_required
def logout():
    # Token auth is stateless. Client deletes the stored token.
    return jsonify({"message": "Logged out."})


@auth_bp.get("/me")
@login_required
def me():
    return jsonify({"user": g.current_user.to_dict()})


@auth_bp.put("/profile")
@roles_required("student", "examiner", "admin")
def update_profile():
    payload = request.get_json(silent=True) or {}
    user = g.current_user
    if "full_name" in payload and payload["full_name"].strip():
        user.full_name = payload["full_name"].strip()
    if "phone" in payload:
        user.phone = str(payload["phone"]).strip()
    if user.role == "examiner" and "department" in payload:
        user.department = str(payload["department"]).strip()
    if payload.get("password"):
        if len(payload["password"]) < 6:
            return jsonify({"error": "Password must be at least 6 characters."}), 400
        user.set_password(payload["password"])
    db.session.commit()
    return jsonify({"message": "Profile updated.", "user": user.to_dict()})
