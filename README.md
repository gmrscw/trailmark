# Trailmark

A URL shortener with an analytics dashboard, built with Flask, PostgreSQL and Redis. Redirects are served from a cache, and clicks are recorded in the background so tracking does not slow them down.

## Screenshots

*The analytics shown use generated sample data.*

![Analytics dashboard](docs/screenshots/analytics.png)

| Create a link | My links |
|---|---|
| ![Create a link](docs/screenshots/create-link.png) | ![My links](docs/screenshots/my-links.png) |

## Features
- Accounts, custom aliases, expiry, QR codes, disable and delete
- Clicks over time, unique visitors, referrer, device, browser, country
- Redis redirect cache, background click logging, sliding window rate limiting

## Run locally (Windows)

Requires Python 3.12+ and Docker Desktop.

```
git clone https://github.com/gmrscw/trailmark.git
cd trailmark
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
docker compose up -d
flask --app run init-db
python run.py
```

Set your own `SECRET_KEY` in `.env`, then open http://127.0.0.1:5000.

Sample analytics (after registering): `flask --app run seed-demo you@example.com`

Tests: `python -m pytest`

## Architecture

```
GET /<code> -> Redis cache --hit--> 302
                   |miss
               PostgreSQL -> fill cache -> 302
Click event -> in-memory queue -> writer thread -> PostgreSQL (batched)
```

## Design decisions
- **Random 7-character Base62 codes:** not guessable in sequence; a unique constraint catches collisions.
- **302, not 301:** browsers cache a 301, which would hide later clicks.
- **Cache invalidation:** disable and delete remove the key; the TTL never outlives the link's expiry.
- **Fail soft:** if Redis is down, redirects use the database and rate limiting allows requests.
- **Privacy:** visitor IPs are not stored, only a keyed hash.
- **Ownership:** another user's link returns 404.

## Load test

Run the server with `python serve.py`, then in a second terminal:

```
python scripts/load_test.py <code>
```

For the no-cache run, restart the server after `$env:CACHE_ENABLED="0"`.

## Country lookup
Local clicks come from 127.0.0.1, so the country is Unknown. For real traffic, set `GEOIP_DB`
to a country `.mmdb` file (GeoLite2 or DB-IP Lite).

## Limitations
- The click queue lives in memory, so events are lost if the process is killed. A durable queue (Redis Streams) would fix this.
- A redirect racing with "disable" could re-cache the link until the TTL ends.
- No password reset or email verification.
