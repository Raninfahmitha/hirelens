"""Relational schema (10 tables) - see docs/DATABASE.md for the ER diagram."""
from datetime import datetime

from flask_login import UserMixin
from sqlalchemy.dialects import mysql
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager

STATUSES = ["Applied", "Under Review", "Shortlisted", "Interview Scheduled", "Selected", "Rejected"]
PIPELINE = STATUSES[:5]
TRANSITIONS = {
    "Applied": ["Under Review", "Rejected"],
    "Under Review": ["Shortlisted", "Rejected"],
    "Shortlisted": ["Interview Scheduled", "Rejected"],
    "Interview Scheduled": ["Selected", "Rejected"],
    "Selected": [],
    "Rejected": ["Under Review"],  # allows a recruiter to reopen a decision
}
EDUCATION = ["Diploma", "B.Sc", "BCA", "B.E.", "B.Tech", "MBA", "MCA", "M.Sc", "M.Tech", "PhD"]
EDU_LEVEL = {"Diploma": 1, "B.Sc": 2, "BCA": 2, "B.E.": 2, "B.Tech": 2,
             "MBA": 3, "MCA": 3, "M.Sc": 3, "M.Tech": 3, "PhD": 4}
SOURCES = ["LinkedIn", "Indeed", "Company Website", "Naukri", "Referral", "Job Fair", "Other"]
LONGTEXT = db.Text().with_variant(mysql.LONGTEXT(), "mysql")


def utcnow():
    return datetime.utcnow()


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="recruiter")  # admin | recruiter
    is_active_user = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    last_login_at = db.Column(db.DateTime)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):  # Flask-Login hook
        return self.is_active_user

    @property
    def is_admin(self):
        return self.role == "admin"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class Skill(db.Model):
    __tablename__ = "skills"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    category = db.Column(db.String(40), default="Other")


class Candidate(db.Model):
    __tablename__ = "candidates"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    email = db.Column(db.String(160), unique=True, nullable=False)
    phone = db.Column(db.String(30))
    gender = db.Column(db.String(20))
    city = db.Column(db.String(80), index=True)
    education = db.Column(db.String(40))
    experience_years = db.Column(db.Float, default=0)
    source = db.Column(db.String(40), index=True)
    resume_score = db.Column(db.Integer)           # 0-100 profile / resume quality score
    resume_path = db.Column(db.String(255))
    resume_filename = db.Column(db.String(255))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=utcnow)

    skills = db.relationship("CandidateSkill", cascade="all, delete-orphan", back_populates="candidate")
    applications = db.relationship("Application", cascade="all, delete-orphan", back_populates="candidate")
    resume_detail = db.relationship("ResumeDetail", uselist=False, cascade="all, delete-orphan",
                                    back_populates="candidate")

    @property
    def skill_names(self):
        return sorted(cs.skill.name for cs in self.skills)


class CandidateSkill(db.Model):
    __tablename__ = "candidate_skills"
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id", ondelete="CASCADE"), primary_key=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), primary_key=True)
    candidate = db.relationship("Candidate", back_populates="skills")
    skill = db.relationship("Skill")


class Job(db.Model):
    __tablename__ = "jobs"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(24), unique=True)
    title = db.Column(db.String(120), nullable=False, index=True)
    department = db.Column(db.String(80))
    location = db.Column(db.String(80))
    description = db.Column(db.Text)
    min_experience = db.Column(db.Float, default=0)
    openings = db.Column(db.Integer, default=1)
    status = db.Column(db.String(10), default="Open", index=True)   # Open | Closed
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=utcnow)
    closed_at = db.Column(db.DateTime)

    skills = db.relationship("JobSkill", cascade="all, delete-orphan", back_populates="job")
    applications = db.relationship("Application", cascade="all, delete-orphan", back_populates="job")

    @property
    def required(self):
        return sorted(js.skill.name for js in self.skills if js.is_mandatory)

    @property
    def preferred(self):
        return sorted(js.skill.name for js in self.skills if not js.is_mandatory)


class JobSkill(db.Model):
    __tablename__ = "job_skills"
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    skill_id = db.Column(db.Integer, db.ForeignKey("skills.id"), primary_key=True)
    is_mandatory = db.Column(db.Boolean, default=True, nullable=False)
    job = db.relationship("Job", back_populates="skills")
    skill = db.relationship("Skill")


class Application(db.Model):
    __tablename__ = "applications"
    __table_args__ = (db.UniqueConstraint("candidate_id", "job_id", name="uq_candidate_job"),)
    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(24), default="Applied", nullable=False, index=True)
    applied_at = db.Column(db.DateTime, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    decided_at = db.Column(db.DateTime)            # set when Selected / Rejected
    skill_match = db.Column(db.Float)              # % of weighted job skills matched
    suitability = db.Column(db.Float)              # composite 0-100 ranking score
    shortlist_prob = db.Column(db.Float)           # ML estimate, 0-1 (pending applications only)

    candidate = db.relationship("Candidate", back_populates="applications")
    job = db.relationship("Job", back_populates="applications")
    history = db.relationship("ApplicationHistory", cascade="all, delete-orphan",
                              order_by="ApplicationHistory.changed_at, ApplicationHistory.id",
                              back_populates="application")
    interviews = db.relationship("Interview", cascade="all, delete-orphan",
                                 order_by="Interview.scheduled_at", back_populates="application")

    @property
    def days_to_decision(self):
        if self.decided_at and self.applied_at:
            return (self.decided_at - self.applied_at).days
        return None


class Interview(db.Model):
    __tablename__ = "interviews"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    interviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    round_no = db.Column(db.Integer, default=1)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    mode = db.Column(db.String(20), default="Video")      # Video | On-site | Phone
    result = db.Column(db.String(12), default="Pending")  # Pending | Pass | Fail | No-show
    rating = db.Column(db.Integer)
    feedback = db.Column(db.Text)
    application = db.relationship("Application", back_populates="interviews")
    interviewer = db.relationship("User")


class ResumeDetail(db.Model):
    __tablename__ = "resume_details"
    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidates.id", ondelete="CASCADE"), unique=True, nullable=False)
    raw_text = db.Column(LONGTEXT)
    parsed_name = db.Column(db.String(120))
    parsed_email = db.Column(db.String(160))
    parsed_phone = db.Column(db.String(30))
    education = db.Column(db.JSON)       # list of degrees found
    experience_years = db.Column(db.Float)
    skills = db.Column(db.JSON)          # canonical skills found
    quality_score = db.Column(db.Integer)
    parsed_at = db.Column(db.DateTime, default=utcnow)
    candidate = db.relationship("Candidate", back_populates="resume_detail")


class ApplicationHistory(db.Model):
    __tablename__ = "application_history"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status = db.Column(db.String(24))
    to_status = db.Column(db.String(24), nullable=False, index=True)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    changed_at = db.Column(db.DateTime, default=utcnow, index=True)
    note = db.Column(db.String(255))
    application = db.relationship("Application", back_populates="history")
    user = db.relationship("User")
