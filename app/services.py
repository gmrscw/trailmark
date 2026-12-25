import secrets
import string
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError

from .models import Link, db

ALPHABET = string.ascii_letters + string.digits  # Base62
CODE_LENGTH = 7
MAX_URL_LENGTH = 2048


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


def create_link(long_url, attempts=5):
    """Insert with a random code; the unique constraint catches collisions."""
    for _ in range(attempts):
        link = Link(code=generate_code(), long_url=long_url)
        db.session.add(link)
        try:
            db.session.commit()
            return link
        except IntegrityError:
            db.session.rollback()
    raise RuntimeError("Could not generate a unique short code.")
