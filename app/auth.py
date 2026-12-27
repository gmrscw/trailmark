import re
from functools import wraps

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .models import User, db
from .ratelimit import rate_limit

bp = Blueprint("auth", __name__)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def current_user():
    if "user" not in g:
        user_id = session.get("user_id")
        g.user = db.session.get(User, user_id) if user_id else None
    return g.user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in first.")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def _sign_in(user):
    session.clear()
    session["user_id"] = user.id
    g.pop("user", None)
    return redirect(url_for("main.index"))


@bp.route("/register", methods=["GET", "POST"])
@rate_limit("register")
def register():
    error = None
    email = request.form.get("email", "").strip().lower()
    if request.method == "POST":
        password = request.form.get("password", "")
        if not EMAIL.match(email) or len(email) > 255:
            error = "Enter a valid email address."
        elif not 8 <= len(password) <= 128:
            error = "Password must be 8 to 128 characters."
        else:
            user = User(email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            try:
                db.session.commit()
                return _sign_in(user)
            except IntegrityError:
                db.session.rollback()
                error = "That email is already registered."
    return render_template("auth.html", mode="register", error=error, email=email), 400 if error else 200


@bp.route("/login", methods=["GET", "POST"])
@rate_limit("login")
def login():
    error = None
    email = request.form.get("email", "").strip().lower()
    if request.method == "POST":
        user = db.session.execute(db.select(User).filter_by(email=email)).scalar_one_or_none()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            return _sign_in(user)
        error = "Wrong email or password."
    return render_template("auth.html", mode="login", error=error, email=email), 401 if error else 200


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
