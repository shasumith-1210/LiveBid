from sqlalchemy import text
from flask import Flask

from .config import Config
from .extensions import db, migrate, jwt, bcrypt, cors, socketio, limiter
from . import models
from .auth import auth_bp
from .auctions import auctions_bp
from .bidding.routes import bidding_bp
from .notifications import notifications_bp
from .sockets import events

def create_app(test_config=None):
    app = Flask(__name__)

    # Load configuration
    app.config.from_object(Config)
    # Apply optional test configuration
    if test_config:
        app.config.update(test_config)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)

    socketio.init_app(
        app,
        cors_allowed_origins=app.config["FRONTEND_ORIGINS"],
        async_mode="threading"
    )

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(auctions_bp)
    app.register_blueprint(bidding_bp)
    app.register_blueprint(notifications_bp)

    # Allow frontend communication
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["FRONTEND_ORIGINS"]
            }
        }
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