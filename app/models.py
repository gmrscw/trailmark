from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    """Used from Phase 2 (login)."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class Link(db.Model):
    __tablename__ = "links"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False)
    long_url = db.Column(db.String(2048), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    expires_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    def is_expired(self):
        if self.expires_at is None:
            return False
        expires = self.expires_at
        if expires.tzinfo is None:  # SQLite (tests) drops the timezone
            expires = expires.replace(tzinfo=timezone.utc)
        return expires <= utcnow()


class Click(db.Model):
    """Used from Phase 3 (analytics)."""

    __tablename__ = "clicks"
    __table_args__ = (db.Index("ix_clicks_link_time", "link_id", "clicked_at"),)

    id = db.Column(db.Integer, primary_key=True)
    link_id = db.Column(db.Integer, db.ForeignKey("links.id", ondelete="CASCADE"), nullable=False)
    clicked_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    visitor_hash = db.Column(db.String(64))
    referrer = db.Column(db.String(512))
    device = db.Column(db.String(32))
    browser = db.Column(db.String(32))
    country = db.Column(db.String(2))
