from sqlalchemy import text
from flask import Flask
from werkzeug.exceptions import HTTPException

from .config import Config
from .extensions import db, migrate, jwt, bcrypt, cors, socketio, limiter
from . import models
from .auth import auth_bp
from .auctions import auctions_bp
from .bidding.routes import bidding_bp
from .notifications import notifications_bp
from .sockets import events
from .me import me_bp
from .uploads import uploads_bp
from .admin import admin_bp

def create_app(test_config=None):
    app = Flask(__name__)

    # Load configuration
    app.config.from_object(Config)

    # Apply optional test configuration
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY") or not app.config.get("JWT_SECRET_KEY"):
        raise RuntimeError("SECRET_KEY and JWT_SECRET_KEY must be set")

    if "*" in app.config["FRONTEND_ORIGINS"]:
        raise RuntimeError(
            "FRONTEND_ORIGINS must list exact origins when cookies are used"
        )

    @jwt.user_lookup_loader
    def active_user(_header, payload):
        user = db.session.get(models.User, int(payload["sub"]))
        return user if user and user.is_active else None

    # Reject access tokens belonging to revoked refresh-token families
    @jwt.token_in_blocklist_loader
    def session_ended(_header, payload):
        return not models.RefreshToken.query.filter_by(
            family=payload.get("sid", ""),
            revoked_at=None
        ).first()

    jwt.revoked_token_loader(
        lambda *_: ({"error": "Session ended"}, 401)
    )

    jwt.user_lookup_error_loader(
        lambda *_: ({"error": "Account is unavailable"}, 401)
    )
    jwt.unauthorized_loader(
        lambda _: ({"error": "Authentication required"}, 401)
    )
    jwt.invalid_token_loader(
        lambda _: ({"error": "Invalid token"}, 401)
    )
    jwt.expired_token_loader(
        lambda *_: ({"error": "Token expired"}, 401)
    )

    app.register_error_handler(
        HTTPException,
        lambda e: e if e.code < 400 else ({"error": e.description}, e.code)
    )

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)

    socketio.init_app(
        app,
        cors_allowed_origins=app.config["FRONTEND_ORIGINS"],
        async_mode="threading",
        message_queue=(
            app.config["REDIS_URL"]
            if not app.config.get("TESTING")
            else None
        ),
    )

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(auctions_bp)
    app.register_blueprint(bidding_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(me_bp)
    app.register_blueprint(uploads_bp)
    app.register_blueprint(admin_bp)

    # Allow frontend communication
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["FRONTEND_ORIGINS"],
                "allow_headers": [
                    "Content-Type",
                    "Authorization",
                    "X-CSRF-Token"
                ],
                "methods": [
                    "GET",
                    "POST",
                    "PUT",
                    "PATCH",
                    "DELETE",
                    "OPTIONS"
                ]
            }
        },
        supports_credentials=True
    )

    # Basic health-check endpoint
    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    # Database health-check endpoint
    @app.get("/health/db")
    def database_health():
        try:
            db.session.execute(text("SELECT 1"))
            return {
                "status": "ok",
                "database": "connected"
            }, 200

        except Exception:
            app.logger.exception("Database health check failed")
            return {
                "status": "error",
                "database": "unavailable"
            }, 503

    return app