import re
import secrets
import string
from datetime import timedelta
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError

from .models import Link, db, utcnow

ALPHABET = string.ascii_letters + string.digits  # Base62
CODE_LENGTH = 7
MAX_URL_LENGTH = 2048
ALIAS = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
RESERVED = {"login", "logout", "register", "links", "static", "admin", "api"}
EXPIRY_CHOICES = {
    "never": ("Never", None),
    "1h": ("1 hour", timedelta(hours=1)),
    "1d": ("1 day", timedelta(days=1)),
    "7d": ("7 days", timedelta(days=7)),
    "30d": ("30 days", timedelta(days=30)),
}


def generate_code(length=CODE_LENGTH):
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def validate_url(raw, base_url):
    """Return (url, None) if usable, otherwise (None, error message)."""
    url = (raw or "").strip()
    if not url:
        return None, "Please enter a URL."
    if len(url) > MAX_URL_LENGTH:
        return None, "That URL is too long (maximum 2048 characters)."
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        return None, "A URL cannot contain spaces or control characters."
    try:
        parts = urlsplit(url)
        host = parts.hostname
        parts.port  # raises ValueError for an invalid port
    except ValueError:
        return None, "That does not look like a valid URL."
    if parts.scheme not in ("http", "https") or not host:
        return None, "Enter a full URL starting with http:// or https://"
    if parts.netloc.lower() == urlsplit(base_url).netloc.lower():
        return None, "This link already points to Trailmark."
    return url, None


def validate_alias(alias):
    """Return an error message, or None if the alias can be used."""
    if not ALIAS.match(alias):
        return "Alias must be 3 to 32 characters: letters, numbers, - or _"
    if alias.lower() in RESERVED:
        return "That alias is reserved."
    return None


def create_link(long_url, user_id=None, alias=None, expiry="never", attempts=5):
    """Insert the link; the unique constraint catches collisions. None means alias taken."""
    delta = EXPIRY_CHOICES[expiry][1]
    for _ in range(1 if alias else attempts):
        link = Link(code=alias or generate_code(), long_url=long_url, user_id=user_id,
                    expires_at=utcnow() + delta if delta else None)
        db.session.add(link)
        try:
            db.session.commit()
            return link
        except IntegrityError:
            db.session.rollback()
    if alias:
        return None
    raise RuntimeError("Could not generate a unique short code.")
