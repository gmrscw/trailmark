from datetime import timedelta

import fakeredis
import pytest

from app import create_app, services
from app.clicks import parse_user_agent
from app.models import Click, Link, db, utcnow


def make_app(**extra):
    return create_app({
        "TESTING": True, "SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "BASE_URL": "http://localhost", "WTF_CSRF_ENABLED": False, "CLICK_ASYNC": False,
        "CACHE_ENABLED": True, "GEOIP_DB": "",
        "REDIS_CLIENT": fakeredis.FakeRedis(decode_responses=True), **extra,
    })


@pytest.fixture
def app():
    app = make_app()
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()


@pytest.fixture
def client(app):
    client = app.test_client()
    register(client, "a@example.com")
    return client


def register(client, email, password="password123"):
    return client.post("/register", data={"email": email, "password": password})


def shorten(client, **data):
    return client.post("/", data={"long_url": "https://example.com/a?b=1", **data})


def only_link():
    return db.session.execute(db.select(Link)).scalar_one()


def test_login_required(app):
    assert app.test_client().get("/").headers["Location"].endswith("/login")


def test_register_login_logout(client):
    client.post("/logout")
    assert register(client, "a@example.com").status_code == 400
    bad = client.post("/login", data={"email": "a@example.com", "password": "nope"})
    assert bad.status_code == 401
    good = client.post("/login", data={"email": "A@example.com", "password": "password123"})
    assert good.status_code == 302


def test_redirect_is_cached_and_logged(client, app):
    assert shorten(client).status_code == 201
    code = only_link().code
    for _ in range(2):
        response = client.get(f"/{code}", headers={"Referer": "https://github.com/x"})
        assert response.status_code == 302
        assert response.headers["Location"] == "https://example.com/a?b=1"
    assert app.extensions["redis"].exists(f"link:{code}")
    clicks = db.session.execute(db.select(Click)).scalars().all()
    assert [c.referrer for c in clicks] == ["github.com", "github.com"]
    assert len({c.visitor_hash for c in clicks}) == 1


def test_alias_rules(client):
    assert shorten(client, alias="resume").status_code == 201
    assert shorten(client, alias="resume").status_code == 400
    for bad in ("ab", "login", "has space", "a/b"):
        assert shorten(client, alias=bad).status_code == 400
    assert shorten(client, expiry="forever").status_code == 400


@pytest.mark.parametrize("bad", ["", "example.com", "javascript:alert(1)", "http://localhost/x"])
def test_rejects_bad_urls(client, bad):
    assert client.post("/", data={"long_url": bad}).status_code == 400


def test_disable_and_delete_clear_the_cache(client):
    shorten(client, alias="resume")
    link_id = only_link().id
    assert client.get("/resume").status_code == 302
    client.post(f"/links/{link_id}/toggle")
    assert client.get("/resume").status_code == 404
    client.post(f"/links/{link_id}/toggle")
    assert client.get("/resume").status_code == 302
    client.post(f"/links/{link_id}/delete")
    assert client.get("/resume").status_code == 404
    assert db.session.execute(db.select(db.func.count(Click.id))).scalar() == 0


def test_expired(client):
    db.session.add(Link(code="old", long_url="https://example.com",
                        expires_at=utcnow() - timedelta(days=1)))
    db.session.commit()
    assert client.get("/old").status_code == 410


def test_pages_and_ownership(client, app):
    shorten(client, alias="mine")
    client.get("/mine")
    link_id = only_link().id
    assert b"1 clicks" in client.get("/links").data
    assert b"Total clicks" in client.get(f"/links/{link_id}").data
    assert client.get(f"/links/{link_id}/qr.png").data.startswith(b"\x89PNG")
    other = app.test_client()
    register(other, "b@example.com")
    for path in ("", "/qr.png"):
        assert other.get(f"/links/{link_id}{path}").status_code == 404
    for action in ("toggle", "delete"):
        assert other.post(f"/links/{link_id}/{action}").status_code == 404


def test_rate_limit(client, app):
    app.config["RATE_LIMITS"] = {**app.config["RATE_LIMITS"], "create": (2, 60)}
    assert [shorten(client).status_code for _ in range(3)] == [201, 201, 429]


def test_works_when_redis_is_down():
    server = fakeredis.FakeServer()
    server.connected = False
    app = make_app(REDIS_CLIENT=fakeredis.FakeRedis(server=server, decode_responses=True))
    with app.app_context():
        db.create_all()
        client = app.test_client()
        register(client, "a@example.com")
        assert shorten(client, alias="resume").status_code == 201
        assert client.get("/resume").status_code == 302
        db.session.remove()


def test_collision_is_retried(app, monkeypatch):
    codes = iter(["same", "same", "fresh"])
    monkeypatch.setattr(services, "generate_code", lambda: next(codes))
    assert services.create_link("https://example.com/1").code == "same"
    assert services.create_link("https://example.com/2").code == "fresh"


def test_user_agent():
    edge = "Mozilla/5.0 (Windows NT 10.0) Chrome/120 Safari/537 Edg/120"
    assert parse_user_agent(edge) == ("Desktop", "Edge")
    iphone = "Mozilla/5.0 (iPhone) Version/17 Mobile Safari/604"
    assert parse_user_agent(iphone) == ("Mobile", "Safari")
