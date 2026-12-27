import io

import segno
from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request,
                   send_file, url_for)

from . import cache
from .analytics import link_stats
from .auth import current_user, login_required
from .clicks import build_event
from .models import Click, Link, db
from .ratelimit import rate_limit
from .services import EXPIRY_CHOICES, create_link, validate_alias, validate_url

bp = Blueprint("main", __name__)


def short_url(link):
    return f"{current_app.config['BASE_URL']}/{link.code}"


@bp.app_context_processor
def helpers():
    return {"short_url_for": short_url, "expiry_choices": EXPIRY_CHOICES}


def own_link(link_id):
    link = db.session.get(Link, link_id)
    if link is None or link.user_id != current_user().id:
        abort(404)  # do not reveal that someone else's link exists
    return link


@bp.route("/", methods=["GET", "POST"])
@login_required
@rate_limit("create")
def index():
    if request.method == "GET":
        return render_template("index.html")

    form = request.form
    url, error = validate_url(form.get("long_url"), current_app.config["BASE_URL"])
    alias = form.get("alias", "").strip()
    expiry = form.get("expiry", "never")
    if not error and alias:
        error = validate_alias(alias)
    if not error and expiry not in EXPIRY_CHOICES:
        error = "Choose a valid expiry."
    link = None
    if not error:
        link = create_link(url, current_user().id, alias or None, expiry)
        if link is None:
            error = "That alias is already taken."
    if error:
        return render_template("index.html", error=error, form=form), 400
    return render_template("index.html", link=link), 201


@bp.get("/links")
@login_required
def links():
    rows = db.session.execute(
        db.select(Link, db.func.count(Click.id))
        .outerjoin(Click, Click.link_id == Link.id)
        .where(Link.user_id == current_user().id)
        .group_by(Link.id)
        .order_by(Link.created_at.desc())
    ).all()
    return render_template("links.html", rows=rows)


@bp.get("/links/<int:link_id>")
@login_required
def stats(link_id):
    link = own_link(link_id)
    return render_template("stats.html", link=link, stats=link_stats(link.id))


@bp.get("/links/<int:link_id>/qr.png")
@login_required
def qr(link_id):
    buffer = io.BytesIO()
    segno.make(short_url(own_link(link_id)), error="m").save(buffer, kind="png", scale=8, border=4)
    buffer.seek(0)
    return send_file(buffer, mimetype="image/png")


@bp.post("/links/<int:link_id>/toggle")
@login_required
def toggle(link_id):
    link = own_link(link_id)
    link.is_active = not link.is_active
    db.session.commit()
    cache.invalidate(link.code)
    flash("Link enabled." if link.is_active else "Link disabled.")
    return redirect(url_for("main.links"))


@bp.post("/links/<int:link_id>/delete")
@login_required
def delete(link_id):
    link = own_link(link_id)
    code = link.code
    db.session.execute(db.delete(Click).where(Click.link_id == link.id))
    db.session.delete(link)
    db.session.commit()
    cache.invalidate(code)
    flash("Link deleted.")
    return redirect(url_for("main.links"))


@bp.get("/<code>")
def follow(code):
    data = cache.get(code)
    if data is None:
        link = db.session.execute(db.select(Link).filter_by(code=code)).scalar_one_or_none()
        if link is None or not link.is_active:
            abort(404)
        if link.is_expired():
            return render_template("expired.html"), 410
        data = cache.put(link)
    current_app.extensions["clicks"].record(build_event(data["id"], request, current_app.config))
    # 302, not 301: browsers cache a 301, so later clicks would never reach us.
    return redirect(data["url"], code=302)
