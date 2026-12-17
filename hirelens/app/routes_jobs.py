"""Module 4 - job management, plus module 6 (matching & recommendations) on the job page."""
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from .auth import roles_required
from .extensions import db
from .models import STATUSES, Application, Candidate, Job
from .services import WorkflowError, create_application, match_for, refresh_job_matches, set_job_skills, split_skills
from .taxonomy import SKILLS

bp = Blueprint("jobs", __name__, url_prefix="/jobs")


@bp.route("/")
@login_required
def index():
    status = request.args.get("status", "")
    q = Job.query
    if status in ("Open", "Closed"):
        q = q.filter_by(status=status)
    if request.args.get("q"):
        q = q.filter(Job.title.ilike(f"%{request.args['q'].strip()}%") | Job.code.ilike(f"%{request.args['q'].strip()}%"))
    jobs = q.order_by(Job.status.desc(), Job.title, Job.code).all()
    counts = dict(db.session.query(Application.job_id, func.count(Application.id)).group_by(Application.job_id).all())
    sel = dict(db.session.query(Application.job_id, func.count(Application.id))
               .filter(Application.status == "Selected").group_by(Application.job_id).all())
    return render_template("jobs/list.html", jobs=jobs, counts=counts, selected=sel, status=status)


def _form_job(job, form):
    errors = []
    title = form.get("title", "").strip()
    if not title:
        errors.append("Job title is required.")
    try:
        min_exp, openings = float(form.get("min_experience") or 0), int(form.get("openings") or 1)
        if min_exp < 0 or min_exp > 40 or openings < 1:
            raise ValueError
    except ValueError:
        errors.append("Minimum experience must be 0-40 and openings at least 1.")
        min_exp, openings = 0, 1
    required, preferred = split_skills(form.get("required", "")), split_skills(form.get("preferred", ""))
    if not required:
        errors.append("Define at least one required skill.")
    if errors:
        return errors
    job.title, job.department, job.location = title, form.get("department", "").strip(), form.get("location", "").strip()
    job.description, job.min_experience, job.openings = form.get("description", "").strip(), min_exp, openings
    set_job_skills(job, required, preferred)
    return []


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        job = Job(created_by=current_user.id, status="Open")
        errors = _form_job(job, request.form)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("jobs/form.html", job=None, form=request.form, taxonomy=sorted(SKILLS)), 400
        db.session.add(job)
        db.session.flush()
        job.code = f"J{job.id:04d}"
        db.session.commit()
        flash("Vacancy created.", "success")
        return redirect(url_for("jobs.detail", jid=job.id))
    return render_template("jobs/form.html", job=None, form={}, taxonomy=sorted(SKILLS))


@bp.route("/<int:jid>")
@login_required
def detail(jid):
    job = db.get_or_404(Job, jid)
    status = request.args.get("status", "")
    apps = sorted(job.applications, key=lambda a: -(a.suitability or 0))
    if status in STATUSES:
        apps = [a for a in apps if a.status == status]
    rows = [(a, match_for(a.candidate, job)) for a in apps]
    applied_ids = {a.candidate_id for a in job.applications}
    pool = []
    if job.status == "Open":   # talent-pool suggestions: candidates who have not applied but fit well
        for c in Candidate.query.all():
            if c.id in applied_ids:
                continue
            m = match_for(c, job)
            if m.verdict == "Recommended":
                pool.append((c, m))
        pool = sorted(pool, key=lambda t: -t[1].suitability)[:6]
    counts = {s: sum(1 for a in job.applications if a.status == s) for s in STATUSES}
    return render_template("jobs/detail.html", job=job, rows=rows, pool=pool, counts=counts, status=status)


@bp.route("/<int:jid>/edit", methods=["GET", "POST"])
@login_required
def edit(jid):
    job = db.get_or_404(Job, jid)
    if request.method == "POST":
        errors = _form_job(job, request.form)
        if errors:
            db.session.rollback()
            for e in errors:
                flash(e, "danger")
            return render_template("jobs/form.html", job=job, form=request.form, taxonomy=sorted(SKILLS)), 400
        db.session.flush()
        refresh_job_matches(job)
        db.session.commit()
        flash("Vacancy updated; match scores recalculated.", "success")
        return redirect(url_for("jobs.detail", jid=job.id))
    form = {"title": job.title, "department": job.department, "location": job.location, "description": job.description,
            "min_experience": job.min_experience, "openings": job.openings,
            "required": ", ".join(job.required), "preferred": ", ".join(job.preferred)}
    return render_template("jobs/form.html", job=job, form=form, taxonomy=sorted(SKILLS))


@bp.route("/<int:jid>/toggle", methods=["POST"])
@login_required
def toggle(jid):
    job = db.get_or_404(Job, jid)
    if job.status == "Open":
        job.status, job.closed_at = "Closed", datetime.utcnow()
        if request.form.get("reject_pending"):
            from .services import change_status
            for a in job.applications:
                if a.status in ("Applied", "Under Review", "Shortlisted"):
                    change_status(a, "Rejected", current_user, "Vacancy closed")
    else:
        job.status, job.closed_at = "Open", None
    db.session.commit()
    flash(f"Vacancy {job.status.lower()}.", "success")
    return redirect(url_for("jobs.detail", jid=jid))


@bp.route("/<int:jid>/delete", methods=["POST"])
@roles_required("admin")
def delete(jid):
    job = db.get_or_404(Job, jid)
    db.session.delete(job)
    db.session.commit()
    flash("Vacancy deleted.", "info")
    return redirect(url_for("jobs.index"))
