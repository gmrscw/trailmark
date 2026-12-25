from datetime import timedelta

import pytest

from app import create_app, services
from app.models import Link, db, utcnow


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "BASE_URL": "http://localhost",
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()


@pytest.fixture
def client(app):
    return app.test_client()


def test_shorten_and_redirect(client):
    assert client.post("/", data={"long_url": "https://example.com/a?b=1"}).status_code == 201
    link = db.session.execute(db.select(Link)).scalar_one()
    response = client.get(f"/{link.code}")
    assert response.status_code == 302
    assert response.headers["Location"] == "https://example.com/a?b=1"


@pytest.mark.parametrize("bad", [
    "", "example.com", "javascript:alert(1)", "ftp://example.com", "http://",
    "http://exa mple.com", "http://example.com:abc", "http://localhost/abc",
    "https://example.com/" + "a" * 2048,
])
def test_rejects_bad_urls(client, bad):
    assert client.post("/", data={"long_url": bad}).status_code == 400


def test_unknown_disabled_and_expired(client):
    assert client.get("/nope123").status_code == 404
    db.session.add_all([
        Link(code="off", long_url="https://example.com", is_active=False),
        Link(code="old", long_url="https://example.com", expires_at=utcnow() - timedelta(days=1)),
    ])
    db.session.commit()
    assert client.get("/off").status_code == 404
    assert client.get("/old").status_code == 410


def test_collision_is_retried(app, monkeypatch):
    codes = iter(["same", "same", "fresh"])
    monkeypatch.setattr(services, "generate_code", lambda: next(codes))
    assert services.create_link("https://example.com/1").code == "same"
    assert services.create_link("https://example.com/2").code == "fresh"
