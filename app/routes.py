from flask import Blueprint, abort, current_app, redirect, render_template, request

from .models import Link, db
from .services import create_link, validate_url

bp = Blueprint("main", __name__)


@bp.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template("index.html")

    raw = request.form.get("long_url", "")
    url, error = validate_url(raw, current_app.config["BASE_URL"])
    if error:
        return render_template("index.html", error=error, long_url=raw), 400

    link = create_link(url)
    short_url = f"{current_app.config['BASE_URL']}/{link.code}"
    return render_template("index.html", short_url=short_url, long_url=url), 201


@bp.get("/<code>")
def follow(code):
    link = db.session.execute(db.select(Link).filter_by(code=code)).scalar_one_or_none()
    if link is None or not link.is_active:
        abort(404)
    if link.is_expired():
        return render_template("expired.html"), 410
    # 302, not 301: browsers cache a 301, so later clicks would never reach us.
    return redirect(link.long_url, code=302)
