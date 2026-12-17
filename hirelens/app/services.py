"""Business logic shared by routes, the seeder and the CLI."""
from datetime import datetime

from .extensions import db
from .matching import compute_match
from .models import (TRANSITIONS, Application, ApplicationHistory, Candidate, CandidateSkill, Interview,
                     Job, JobSkill, Skill)
from .mongo_store import store
from .taxonomy import CATEGORY, normalize_skill


class WorkflowError(ValueError):
    pass


# ----------------------------------------------------------------------------- skills
def split_skills(raw):
    return [s.strip() for s in (raw or "").replace(";", ",").replace("|", ",").replace("\n", ",").split(",") if s.strip()]


def get_or_create_skills(names):
    out, seen = [], set()
    for raw in names:
        name = normalize_skill(raw) or raw.strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        skill = Skill.query.filter(db.func.lower(Skill.name) == name.lower()).first()
        if not skill:
            skill = Skill(name=name, category=CATEGORY.get(name, "Other"))
            db.session.add(skill)
            db.session.flush()
        out.append(skill)
    return out


def set_candidate_skills(candidate, names):
    candidate.skills = [CandidateSkill(skill=s) for s in get_or_create_skills(names)]


def set_job_skills(job, required, preferred):
    req = get_or_create_skills(required)
    req_ids = {s.id for s in req}
    pref = [s for s in get_or_create_skills(preferred) if s.id not in req_ids]
    job.skills = [JobSkill(skill=s, is_mandatory=True) for s in req] + \
                 [JobSkill(skill=s, is_mandatory=False) for s in pref]


# ----------------------------------------------------------------------------- matching
def match_for(candidate, job):
    return compute_match(candidate.skill_names, candidate.experience_years, candidate.resume_score,
                         {js.skill.name: js.is_mandatory for js in job.skills}, job.min_experience)


def refresh_match(application):
    m = match_for(application.candidate, application.job)
    application.skill_match, application.suitability = m.skill_match, m.suitability
    return m


def refresh_candidate_matches(candidate):
    for app in candidate.applications:
        refresh_match(app)


def refresh_job_matches(job):
    for app in job.applications:
        refresh_match(app)


# ----------------------------------------------------------------------------- workflow
def create_application(candidate, job, user=None, applied_at=None):
    if Application.query.filter_by(candidate_id=candidate.id, job_id=job.id).first():
        raise WorkflowError("This candidate has already applied for this job.")
    if job.status != "Open":
        raise WorkflowError("This vacancy is closed.")
    app = Application(candidate=candidate, job=job, status="Applied", applied_at=applied_at or datetime.utcnow())
    db.session.add(app)
    db.session.flush()
    refresh_match(app)
    db.session.add(ApplicationHistory(application_id=app.id, from_status=None, to_status="Applied",
                                      changed_by=getattr(user, "id", None), changed_at=app.applied_at,
                                      note="Application created"))
    return app


def change_status(application, new_status, user, note=None, interview=None):
    """Validate the transition, write history, and (when needed) create the interview."""
    allowed = TRANSITIONS.get(application.status, [])
    if new_status not in allowed:
        raise WorkflowError(f"Cannot move from {application.status} to {new_status}.")
    if new_status == "Interview Scheduled":
        if not interview or not interview.get("scheduled_at"):
            raise WorkflowError("Choose an interview date and time.")
        db.session.add(Interview(application=application, interviewer_id=interview.get("interviewer_id"),
                                 scheduled_at=interview["scheduled_at"], mode=interview.get("mode", "Video"),
                                 round_no=len(application.interviews) + 1))
    old, now = application.status, datetime.utcnow()
    application.status = new_status
    application.decided_at = now if new_status in ("Selected", "Rejected") else None
    db.session.add(ApplicationHistory(application_id=application.id, from_status=old, to_status=new_status,
                                      changed_by=getattr(user, "id", None), changed_at=now, note=(note or "")[:255]))
    store.insert("audit_events", {"event": "status_change", "application_id": application.id,
                                  "from": old, "to": new_status, "user": getattr(user, "email", None)})


def delete_candidate_files(candidate):
    import os
    if candidate.resume_path and os.path.exists(candidate.resume_path):
        os.remove(candidate.resume_path)
