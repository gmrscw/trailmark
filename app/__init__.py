import os

from dotenv import load_dotenv
from flask import Flask, render_template
from flask_wtf import CSRFProtect

from .models import db

csrf = CSRFProtect()


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL"),
        BASE_URL=os.getenv("BASE_URL", "http://127.0.0.1:5000").rstrip("/"),
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.config.update(config or {})

    missing = [k for k in ("SECRET_KEY", "SQLALCHEMY_DATABASE_URI") if not app.config.get(k)]
    if missing:
        raise RuntimeError(f"Missing settings: {', '.join(missing)}. Copy .env.example to .env.")

    db.init_app(app)
    csrf.init_app(app)

    from .routes import bp

    app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.cli.command("init-db")
    def init_db():
        """Create all database tables."""
        db.create_all()
        print("Database tables created.")

    return app
