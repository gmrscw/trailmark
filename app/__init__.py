import os

import redis
from dotenv import load_dotenv
from flask import Flask, render_template
from flask_wtf import CSRFProtect

from .clicks import ClickLogger
from .models import db

csrf = CSRFProtect()


def env_flag(name, default=True):
    return os.getenv(name, "1" if default else "0").strip().lower() not in ("0", "false", "no", "")


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL"),
        BASE_URL=os.getenv("BASE_URL", "http://127.0.0.1:5000").rstrip("/"),
        REDIS_URL=os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"),
        CACHE_ENABLED=env_flag("CACHE_ENABLED"),
        CLICK_ASYNC=env_flag("CLICK_ASYNC"),
        GEOIP_DB=os.getenv("GEOIP_DB", ""),
        RATE_LIMITS={"login": (10, 60), "register": (5, 60), "create": (20, 60)},
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.config.update(config or {})

    missing = [k for k in ("SECRET_KEY", "SQLALCHEMY_DATABASE_URI") if not app.config.get(k)]
    if missing:
        raise RuntimeError(f"Missing settings: {', '.join(missing)}. Copy .env.example to .env.")

    db.init_app(app)
    csrf.init_app(app)

    # Short timeouts: if Redis is down we fall back to the database quickly.
    app.extensions["redis"] = app.config.get("REDIS_CLIENT") or redis.Redis.from_url(
        app.config["REDIS_URL"], decode_responses=True,
        socket_connect_timeout=0.2, socket_timeout=0.2,
    )
    app.extensions["clicks"] = ClickLogger(app)

    from .auth import bp as auth_bp, current_user
    from .routes import bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(bp)
    app.context_processor(lambda: {"current_user": current_user()})

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.cli.command("init-db")
    def init_db():
        """Create all database tables."""
        db.create_all()
        print("Database tables created.")

    from .seed import seed_demo

    app.cli.add_command(seed_demo)
    return app
