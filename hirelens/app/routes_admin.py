from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from . import ml
from .auth import roles_required
from .extensions import db
from .models import User
from .mongo_store import store

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/users")
@roles_required("admin")
def users():
    return render_template("admin/users.html", users=User.query.order_by(User.role, User.name).all(),
                           events=store.recent("audit_events", 15), backend=store.backend)


@bp.route("/users/<int:uid>", methods=["POST"])
@roles_required("admin")
def update_user(uid):
    user = db.get_or_404(User, uid)
    if user.id == current_user.id:
        flash("You cannot change your own role or status.", "warning")
        return redirect(url_for("admin.users"))
    action = request.form.get("action")
    if action == "toggle_active":
        user.is_active_user = not user.is_active_user
    elif action == "set_role" and request.form.get("role") in ("admin", "recruiter"):
        user.role = request.form["role"]
    db.session.commit()
    store.insert("audit_events", {"event": f"user_{action}", "target": user.email, "user": current_user.email})
    flash("User updated.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/model", methods=["GET", "POST"])
@roles_required("admin")
def model():
    if request.method == "POST":
        ml.train(current_app)
        flash("Model retrained and pending applications re-scored.", "success")
        return redirect(url_for("admin.model"))
    return render_template("admin/model.html", card=ml.model_card(current_app))
