# Trailmark

URL shortener with analytics. Flask + PostgreSQL.

## Run locally (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
docker compose up -d
flask --app run init-db
python run.py
```

Open http://127.0.0.1:5000. Set your own `SECRET_KEY` in `.env`. Docker Desktop must be running.

## Tests

```
python -m pytest
```

## Design decisions

- **Random 7-character Base62 codes:** 62^7 is about 3.5 trillion, and codes cannot be guessed in sequence. A unique constraint catches collisions and the insert is retried.
- **302 redirect:** a 301 is cached by browsers, which would hide later clicks.
- **URL validation:** only `http` and `https`, and no links back to Trailmark itself.
