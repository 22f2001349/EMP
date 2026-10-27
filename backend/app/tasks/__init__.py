from app import create_app


def run_with_app(fn, *args, **kwargs):
    flask_app = create_app()
    with flask_app.app_context():
        return fn(*args, **kwargs)
