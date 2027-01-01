import os

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture
def app(tmp_path):
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        db_path = tmp_path / "test_livebid.db"
        database_url = f"sqlite:///{db_path.as_posix()}"

    test_app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "JWT_SECRET_KEY": "test-secret-key-for-livebid-pytest-2026",
        "SECRET_KEY": "test-secret-key-for-livebid-pytest-2026",
        "RATELIMIT_ENABLED": False,
        "REDIS_URL": None,
        "RATELIMIT_STORAGE_URI": "memory://",
        "FRONTEND_ORIGINS": [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        "MAIL_SUPPRESS_SEND": True,
    })

    with test_app.app_context():
        db.create_all()

        try:
            yield test_app
        finally:
            db.session.remove()
            try:
                db.drop_all()
            finally:
                db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()
