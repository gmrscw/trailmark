from datetime import datetime, time, timedelta, timezone

from .models import Click, db, utcnow

DAYS = 30


def _breakdown(link_id, column, empty_label):
    rows = db.session.execute(
        db.select(column, db.func.count())
        .where(Click.link_id == link_id)
        .group_by(column)
        .order_by(db.func.count().desc())
        .limit(8)
    ).all()
    return {"labels": [r[0] or empty_label for r in rows], "values": [r[1] for r in rows]}


def link_stats(link_id):
    total, unique = db.session.execute(
        db.select(db.func.count(), db.func.count(db.distinct(Click.visitor_hash)))
        .where(Click.link_id == link_id)
    ).one()

    today = utcnow().date()
    start = today - timedelta(days=DAYS - 1)
    since = datetime.combine(start, time.min, tzinfo=timezone.utc)
    column = Click.clicked_at
    if db.engine.dialect.name == "postgresql":  # group by UTC days, whatever the server timezone
        column = db.func.timezone("UTC", column)
    day = db.func.date(column)
    per_day = {
        str(d): n for d, n in db.session.execute(
            db.select(day, db.func.count())
            .where(Click.link_id == link_id, Click.clicked_at >= since)
            .group_by(db.text("1"))
        ).all()
    }
    dates = [str(start + timedelta(days=i)) for i in range(DAYS)]
    return {
        "total": total,
        "unique": unique,
        "timeline": {"labels": [d[5:] for d in dates], "values": [per_day.get(d, 0) for d in dates]},
        "referrers": _breakdown(link_id, Click.referrer, "Direct"),
        "devices": _breakdown(link_id, Click.device, "Unknown"),
        "browsers": _breakdown(link_id, Click.browser, "Unknown"),
        "countries": _breakdown(link_id, Click.country, "Unknown"),
    }
