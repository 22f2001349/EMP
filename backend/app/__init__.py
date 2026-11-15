from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import event, select
from sqlalchemy.dialects.sqlite import insert

from app.models import ExaminerProfile, User, db
from config import Config, INSTANCE_DIR


def create_app():
    app = Flask(__name__, instance_path=str(INSTANCE_DIR), instance_relative_config=True)
    app.config.from_object(Config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Set SECRET_KEY before starting EMP.")
    db.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    Config.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    Config.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    Config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    _register_cache_invalidation()

    from app.routes.admin import admin_bp
    from app.routes.auth import auth_bp
    from app.routes.examiner import examiner_bp
    from app.routes.student import student_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(examiner_bp, url_prefix="/api/examiner")
    app.register_blueprint(student_bp, url_prefix="/api/student")

    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({"error": "Bad request."}), 400

    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify({"error": "Authentication required."}), 401

    @app.errorhandler(403)
    def forbidden(error):
        return jsonify({"error": "You do not have permission for this action."}), 403

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(500)
    def server_error(error):
        return jsonify({"error": "Something went wrong on the server."}), 500

    @app.get("/api/health")
    def health():
        from app.cache import redis_status

        return jsonify({"status": "ok", "cache": redis_status()})

    with app.app_context():
        _register_sqlite_foreign_keys()
        db.create_all()
        backfill_examiner_profiles()
        ensure_admin()
        if Config.SEED_DEMO:
            from app.seed import seed_demo_data

            seed_demo_data()

    return app


def backfill_examiner_profiles():
    missing = select(User.id).where(
        User.role == "examiner",
        ~select(ExaminerProfile.user_id).where(ExaminerProfile.user_id == User.id).exists(),
    )
    if not db.session.scalar(select(missing.exists())):
        return
    statement = insert(ExaminerProfile).from_select(["user_id"], missing)
    db.session.execute(statement.on_conflict_do_nothing())
    db.session.commit()


def ensure_admin():
    admin = User.query.filter_by(role="admin").first()
    if admin:
        return admin
    if not Config.ADMIN_PASSWORD:
        raise RuntimeError("Set ADMIN_PASSWORD before initializing a new EMP database.")
    admin = User(
        email=Config.ADMIN_EMAIL.lower(),
        full_name="Portal Admin",
        role="admin",
        status="active",
        department="Administration",
    )
    admin.set_password(Config.ADMIN_PASSWORD)
    db.session.add(admin)
    db.session.commit()
    return admin


_CACHE_LISTENER = False


def _register_cache_invalidation():
    global _CACHE_LISTENER
    if _CACHE_LISTENER:
        return

    @event.listens_for(db.session, "after_commit")
    def _invalidate_cache(session):
        from app.cache import invalidate_app_cache

        invalidate_app_cache()

    _CACHE_LISTENER = True


def _register_sqlite_foreign_keys():
    """Enable SQLite foreign-key enforcement for every pooled connection."""
    engine = db.engine

    if engine.dialect.name != "sqlite":
        return

    def _enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    event.listen(engine, "connect", _enable_foreign_keys)
