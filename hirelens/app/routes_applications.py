"""Module 5 - application tracking: status workflow, interviews, history."""
from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .extensions import db
from .models import STATUSES, TRANSITIONS, Application, Interview, Job, User
from .services import WorkflowError, change_status, match_for

bp = Blueprint("applications", __name__, url_prefix="/applications")


@bp.route("/")
@login_required
def index():
    a = request.args
    q = Application.query.join(Job)
    if a.get("status") in STATUSES:
        q = q.filter(Application.status == a["status"])
    if a.get("job", type=int):
        q = q.filter(Application.job_id == a.get("job", type=int))
    order = {"match": Application.suitability.desc(), "prob": db.func.coalesce(Application.shortlist_prob, -1).desc()}.get(
        a.get("sort"), Application.updated_at.desc())
    page = q.order_by(order, Application.id).paginate(page=a.get("page", 1, type=int),
                                                       per_page=current_app.config["PAGE_SIZE"], error_out=False)
    counts = dict(db.session.query(Application.status, db.func.count(Application.id)).group_by(Application.status).all())
    return render_template("applications/list.html", page=page, counts=counts, jobs=Job.query.order_by(Job.title, Job.code).all(),
                           args={k: v for k, v in a.items() if k != "page"})


@bp.route("/<int:aid>")
@login_required
def detail(aid):
    app_ = db.get_or_404(Application, aid)
    return render_template("applications/detail.html", a=app_, m=match_for(app_.candidate, app_.job),
                           allowed=TRANSITIONS[app_.status], users=User.query.filter_by(is_active_user=True).all())


@bp.route("/<int:aid>/status", methods=["POST"])
@login_required
def status(aid):
    app_ = db.get_or_404(Application, aid)
    new, note = request.form.get("status", ""), request.form.get("note", "").strip()
    interview = None
    if new == "Interview Scheduled":
        try:
            when = datetime.strptime(request.form.get("scheduled_at", ""), "%Y-%m-%dT%H:%M")
        except ValueError:
            when = None
        interview = {"scheduled_at": when, "mode": request.form.get("mode", "Video"),
                     "interviewer_id": request.form.get("interviewer_id", type=int) or current_user.id}
    try:
        change_status(app_, new, current_user, note, interview)
        db.session.commit()
        flash(f"Status changed to {new}.", "success")
    except WorkflowError as e:
        db.session.rollback()
        flash(str(e), "danger")
    return redirect(url_for("applications.detail", aid=aid))


@bp.route("/<int:aid>/interviews/<int:iid>", methods=["POST"])
@login_required
def interview_result(aid, iid):
    iv = db.get_or_404(Interview, iid)
    if iv.application_id != aid:
        flash("Interview does not belong to this application.", "danger")
        return redirect(url_for("applications.detail", aid=aid))
    result = request.form.get("result", "")
    if result in ("Pass", "Fail", "No-show"):
        iv.result = result
        iv.rating = request.form.get("rating", type=int)
        iv.feedback = request.form.get("feedback", "").strip()[:1000]
        db.session.commit()
        flash("Interview outcome saved.", "success")
    return redirect(url_for("applications.detail", aid=aid))
