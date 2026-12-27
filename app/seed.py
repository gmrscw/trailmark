"""Demo data for screenshots. Locally every real click comes from 127.0.0.1."""
import random
import secrets
from datetime import timedelta

import click
from flask.cli import with_appcontext

from .models import Click, Link, User, db, utcnow


@click.command("seed-demo")
@click.argument("email")
@with_appcontext
def seed_demo(email):
    """Add a demo link with sample clicks to an existing account."""
    user = db.session.execute(db.select(User).filter_by(email=email.lower())).scalar_one_or_none()
    if user is None:
        raise click.ClickException("No such user. Register in the browser first.")
    link = Link(code=f"demo-{secrets.token_hex(3)}", long_url="https://example.com/sample-data",
                user_id=user.id)
    db.session.add(link)
    db.session.flush()
    pick = lambda options, weights: random.choices(options, weights)[0]
    db.session.add_all(Click(
        link_id=link.id,
        clicked_at=utcnow() - timedelta(days=random.randrange(30), minutes=random.randrange(600)),
        visitor_hash=f"demo{random.randrange(220)}",
        referrer=pick([None, "linkedin.com", "github.com", "google.com"], [4, 3, 2, 1]),
        device=pick(["Desktop", "Mobile", "Tablet"], [5, 4, 1]),
        browser=pick(["Chrome", "Edge", "Safari", "Firefox"], [6, 2, 2, 1]),
        country=pick(["IN", "US", "GB", "DE", "SG"], [6, 3, 1, 1, 1]),
    ) for _ in range(400))
    db.session.commit()
    print(f"Added sample data: link '{link.code}' with 400 clicks.")
