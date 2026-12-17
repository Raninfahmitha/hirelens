"""Module 1 - authentication, sessions, roles."""
import re
from datetime import datetime, timedelta
from functools import wraps
from urllib.parse import urlparse

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for)
from flask_login import current_user, login_required, login_user, logout_user

from .extensions import db
from .models import User
from .mongo_store import store

bp = Blueprint("auth", __name__)
_failures = {}   # email -> (count, locked_until)  (in-memory; use Redis for multi-process deployments)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def roles_required(*roles):
    """Role-based access control decorator."""
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapper(*a, **kw):
            if current_user.role not in roles:
                store.insert("audit_events", {"event": "forbidden", "user": current_user.email, "path": request.path})
                abort(403)
            return fn(*a, **kw)
        return wrapper
    return deco


def _safe_next(target):
    if not target:
        return None
    p = urlparse(target)
    return target if not p.netloc and not p.scheme and target.startswith("/") and not target.startswith("//") else None


def password_problem(pw):
    if len(pw) < 8:
        return "Password must be at least 8 characters."
    if not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        return "Password must contain letters and numbers."
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        count, until = _failures.get(email, (0, None))
        if until and until > datetime.utcnow():
            flash(f"Too many failed attempts. Try again in a few minutes.", "danger")
            return render_template("auth/login.html"), 429
        user = User.query.filter_by(email=email).first()
        if user and user.is_active_user and user.check_password(password):
            _failures.pop(email, None)
            session.clear()
            login_user(user)
            session.permanent = True
            user.last_login_at = datetime.utcnow()
            db.session.commit()
            store.insert("audit_events", {"event": "login", "user": user.email})
            return redirect(_safe_next(request.args.get("next")) or url_for("main.dashboard"))
        count += 1
        lock = datetime.utcnow() + timedelta(minutes=current_app.config["LOCKOUT_MINUTES"]) \
            if count >= current_app.config["MAX_LOGIN_ATTEMPTS"] else None
        _failures[email] = (0 if lock else count, lock)
        store.insert("audit_events", {"event": "login_failed", "user": email})
        flash("Invalid email or password." if not (user and not user.is_active_user) else "This account is disabled.", "danger")
    return render_template("auth/login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        f = request.form
        name, email = f.get("name", "").strip(), f.get("email", "").strip().lower()
        pw, confirm = f.get("password", ""), f.get("confirm", "")
        error = ("Enter your full name." if len(name) < 2 else
                 "Enter a valid email address." if not EMAIL_RE.match(email) else
                 "That email is already registered." if User.query.filter_by(email=email).first() else
                 password_problem(pw) or ("Passwords do not match." if pw != confirm else None))
        if error:
            flash(error, "danger")
            return render_template("auth/register.html", form=f), 400
        user = User(name=name, email=email, role="recruiter")   # admins are created by an existing admin / CLI
        user.set_password(pw)
        db.session.add(user)
        db.session.commit()
        store.insert("audit_events", {"event": "register", "user": email})
        flash("Account created. Please sign in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form={})


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    store.insert("audit_events", {"event": "logout", "user": current_user.email})
    logout_user()
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
