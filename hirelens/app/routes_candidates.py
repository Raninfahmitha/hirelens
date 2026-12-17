"""Modules 2, 3 - candidate management and resume parsing."""
import os
import uuid

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request,
                   send_file, url_for)
from flask_login import current_user, login_required
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from . import ml, resume_parser
from .auth import EMAIL_RE, roles_required
from .extensions import db
from .models import EDUCATION, SOURCES, Application, Candidate, CandidateSkill, Job, ResumeDetail, Skill
from .mongo_store import store
from .services import (WorkflowError, create_application, delete_candidate_files, match_for, refresh_candidate_matches,
                       set_candidate_skills, split_skills)
from .taxonomy import SKILLS

bp = Blueprint("candidates", __name__, url_prefix="/candidates")


def _allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_RESUME_EXT"]


def _save_resume(file_storage):
    name = secure_filename(file_storage.filename)
    path = os.path.join(current_app.config["UPLOAD_DIR"], f"{uuid.uuid4().hex}_{name}")
    file_storage.save(path)
    return path, name


def _store_parse(candidate, text, parsed):
    detail = candidate.resume_detail or ResumeDetail(candidate=candidate)
    detail.raw_text = text
    detail.parsed_name, detail.parsed_email, detail.parsed_phone = parsed["name"], parsed["email"], parsed["phone"]
    detail.education, detail.experience_years = parsed["education"], parsed["experience_years"]
    detail.skills, detail.quality_score = parsed["skills"], parsed["quality_score"]
    db.session.add(detail)
    store.insert("resume_documents", {"candidate": candidate.email, "text": text[:20000], "parsed": parsed})


@bp.route("/")
@login_required
def index():
    a = request.args
    q = Candidate.query
    if a.get("q"):
        like = f"%{a['q'].strip()}%"
        q = q.filter(or_(Candidate.name.ilike(like), Candidate.email.ilike(like), Candidate.code.ilike(like),
                         Candidate.id.in_(db.session.query(CandidateSkill.candidate_id).join(Skill)
                                          .filter(Skill.name.ilike(like)))))
    for col, key in [(Candidate.city, "city"), (Candidate.education, "education"), (Candidate.source, "source")]:
        if a.get(key):
            q = q.filter(col == a[key])
    if a.get("skill"):
        q = q.filter(Candidate.id.in_(db.session.query(CandidateSkill.candidate_id).join(Skill).filter(Skill.name == a["skill"])))
    if a.get("min_exp", type=float) is not None:
        q = q.filter(Candidate.experience_years >= a.get("min_exp", type=float))
    if a.get("max_exp", type=float) is not None:
        q = q.filter(Candidate.experience_years <= a.get("max_exp", type=float))
    if a.get("job") or a.get("status"):
        sub = Application.query.with_entities(Application.candidate_id)
        if a.get("job"):
            sub = sub.join(Job).filter(Job.title == a["job"])
        if a.get("status"):
            sub = sub.filter(Application.status == a["status"])
        q = q.filter(Candidate.id.in_(sub))
    sort = {"name": Candidate.name.asc(), "exp": Candidate.experience_years.desc(),
            "score": Candidate.resume_score.desc(), "new": Candidate.created_at.desc()}.get(a.get("sort"), Candidate.created_at.desc())
    page = q.order_by(sort, Candidate.id).paginate(page=a.get("page", 1, type=int), per_page=current_app.config["PAGE_SIZE"],
                                                  error_out=False)
    facets = {"cities": [c for (c,) in db.session.query(Candidate.city).distinct().order_by(Candidate.city) if c],
              "jobs": [t for (t,) in db.session.query(Job.title).distinct().order_by(Job.title)],
              "skills": [n for (n,) in db.session.query(Skill.name).order_by(Skill.name)]}
    return render_template("candidates/list.html", page=page, facets=facets, educations=EDUCATION, sources=SOURCES,
                           args={k: v for k, v in a.items() if k != "page"})


def _read_form(form, files, existing=None):
    """Validate + normalise candidate form input; returns (values, errors)."""
    v, errors = {}, []
    v["name"] = form.get("name", "").strip()
    v["email"] = form.get("email", "").strip().lower()
    v["phone"] = form.get("phone", "").strip()
    v["gender"], v["city"] = form.get("gender", "").strip(), form.get("city", "").strip()
    v["education"], v["source"] = form.get("education", "").strip(), form.get("source", "").strip()
    v["skills"] = split_skills(form.get("skills", ""))
    for key, lo, hi, cast in [("experience_years", 0, 50, float), ("resume_score", 0, 100, int)]:
        raw = form.get(key, "").strip()
        try:
            v[key] = cast(raw) if raw else None
            if v[key] is not None and not lo <= v[key] <= hi:
                raise ValueError
        except ValueError:
            errors.append(f"{key.replace('_', ' ').capitalize()} must be between {lo} and {hi}.")
    if not v["name"]:
        errors.append("Name is required.")
    if not EMAIL_RE.match(v["email"]):
        errors.append("A valid email is required.")
    else:
        dup = Candidate.query.filter(Candidate.email == v["email"])
        if existing:
            dup = dup.filter(Candidate.id != existing.id)
        if dup.first():
            errors.append("Another candidate already uses this email.")
    f = files.get("resume")
    if f and f.filename and not _allowed(f.filename):
        errors.append("Resume must be a PDF or DOCX file.")
    return v, errors


@bp.route("/parse-preview", methods=["POST"])
@login_required
def parse_preview():
    """AJAX: parse an uploaded resume and return fields to pre-fill the form (nothing is saved)."""
    f = request.files.get("resume")
    if not f or not _allowed(f.filename or ""):
        return jsonify(error="Upload a PDF or DOCX file."), 400
    path, _ = _save_resume(f)
    try:
        text = resume_parser.extract_text(path)
        if len(text) < 30:
            return jsonify(error="No readable text found (scanned image PDFs are not supported)."), 422
        return jsonify(resume_parser.parse_resume(text))
    except Exception:
        current_app.logger.exception("resume parse failed")
        return jsonify(error="Could not read this file."), 422
    finally:
        os.remove(path)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        v, errors = _read_form(request.form, request.files)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("candidates/form.html", c=None, form=request.form, educations=EDUCATION,
                                   sources=SOURCES, taxonomy=sorted(SKILLS)), 400
        c = Candidate(name=v["name"], email=v["email"], phone=v["phone"], gender=v["gender"], city=v["city"],
                      education=v["education"], source=v["source"] or "Other", created_by=current_user.id,
                      experience_years=v["experience_years"] or 0, resume_score=v["resume_score"])
        db.session.add(c)
        db.session.flush()
        c.code = f"C{c.id:04d}"
        skills = set(v["skills"])
        f = request.files.get("resume")
        if f and f.filename:
            c.resume_path, c.resume_filename = _save_resume(f)
            try:
                text = resume_parser.extract_text(c.resume_path)
                parsed = resume_parser.parse_resume(text)
                skills |= set(parsed["skills"])
                c.resume_score = c.resume_score if c.resume_score is not None else parsed["quality_score"]
                c.education = c.education or parsed["highest_degree"] or ""
                if not v["experience_years"] and parsed["experience_years"]:
                    c.experience_years = parsed["experience_years"]
                _store_parse(c, text, parsed)
            except Exception:
                current_app.logger.exception("resume parse failed")
                flash("Candidate saved, but the resume could not be parsed.", "warning")
        set_candidate_skills(c, sorted(skills))
        db.session.commit()
        flash("Candidate added.", "success")
        return redirect(url_for("candidates.detail", cid=c.id))
    return render_template("candidates/form.html", c=None, form={}, educations=EDUCATION, sources=SOURCES,
                           taxonomy=sorted(SKILLS))


@bp.route("/<int:cid>")
@login_required
def detail(cid):
    c = db.get_or_404(Candidate, cid)
    open_jobs = [j for j in Job.query.filter_by(status="Open").order_by(Job.title).all()
                 if j.id not in {a.job_id for a in c.applications}]
    best = sorted(((j, match_for(c, j)) for j in open_jobs), key=lambda t: -t[1].suitability)
    return render_template("candidates/detail.html", c=c, best_jobs=best)


@bp.route("/<int:cid>/edit", methods=["GET", "POST"])
@login_required
def edit(cid):
    c = db.get_or_404(Candidate, cid)
    if request.method == "POST":
        v, errors = _read_form(request.form, request.files, existing=c)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("candidates/form.html", c=c, form=request.form, educations=EDUCATION,
                                   sources=SOURCES, taxonomy=sorted(SKILLS)), 400
        for k in ("name", "email", "phone", "gender", "city", "education", "source"):
            setattr(c, k, v[k])
        c.experience_years = v["experience_years"] or 0
        c.resume_score = v["resume_score"]
        skills = set(v["skills"])
        f = request.files.get("resume")
        if f and f.filename:
            delete_candidate_files(c)
            c.resume_path, c.resume_filename = _save_resume(f)
            text = resume_parser.extract_text(c.resume_path)
            parsed = resume_parser.parse_resume(text)
            skills |= set(parsed["skills"])
            _store_parse(c, text, parsed)
        set_candidate_skills(c, sorted(skills))
        db.session.flush()
        refresh_candidate_matches(c)
        db.session.commit()
        flash("Candidate updated.", "success")
        return redirect(url_for("candidates.detail", cid=c.id))
    form = {"name": c.name, "email": c.email, "phone": c.phone, "gender": c.gender, "city": c.city,
            "education": c.education, "source": c.source, "experience_years": c.experience_years,
            "resume_score": c.resume_score, "skills": ", ".join(c.skill_names)}
    return render_template("candidates/form.html", c=c, form=form, educations=EDUCATION, sources=SOURCES,
                           taxonomy=sorted(SKILLS))


@bp.route("/<int:cid>/delete", methods=["POST"])
@roles_required("admin")
def delete(cid):
    c = db.get_or_404(Candidate, cid)
    delete_candidate_files(c)
    store.insert("audit_events", {"event": "candidate_deleted", "candidate": c.email, "user": current_user.email})
    db.session.delete(c)
    db.session.commit()
    flash("Candidate deleted.", "info")
    return redirect(url_for("candidates.index"))


@bp.route("/<int:cid>/resume")
@login_required
def resume(cid):
    c = db.get_or_404(Candidate, cid)
    if not c.resume_path or not os.path.exists(c.resume_path):
        abort(404)
    return send_file(c.resume_path, download_name=c.resume_filename, as_attachment=False)


@bp.route("/<int:cid>/apply", methods=["POST"])
@login_required
def apply(cid):
    c = db.get_or_404(Candidate, cid)
    job = db.get_or_404(Job, request.form.get("job_id", type=int) or 0)
    try:
        app_ = create_application(c, job, current_user)
        db.session.commit()
        ml.score_pending(current_app)
        flash(f"Added to {job.title} ({job.code}).", "success")
        return redirect(url_for("applications.detail", aid=app_.id))
    except WorkflowError as e:
        flash(str(e), "danger")
        return redirect(url_for("candidates.detail", cid=cid))
