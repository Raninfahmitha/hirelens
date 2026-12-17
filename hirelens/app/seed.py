"""Loads the cleaned 500-record dataset into the relational schema (users, jobs, candidates, applications,
status history, interviews).  Deterministic (seeded RNG) so results are reproducible."""
import os
import random
import re
from datetime import timedelta

import pandas as pd

from .cleaning import clean_candidates
from .extensions import db
from .models import (Application, ApplicationHistory, Candidate, Interview, Job, ResumeDetail, Skill, User)
from .services import refresh_match, set_candidate_skills, set_job_skills, split_skills
from .taxonomy import CATEGORY, SKILLS

# role -> (department, mandatory skills, preferred skills, minimum experience)
JOB_SPECS = {
    "Data Analyst": ("Analytics", ["SQL", "Excel", "Power BI"], ["Python", "Tableau", "Statistics"], 1),
    "Data Scientist": ("Analytics", ["Python", "Statistics", "Machine Learning"], ["SQL", "Git", "AWS"], 2),
    "Software Developer": ("Engineering", ["Java", "Git", "SQL"], ["Python", "AWS", "HTML/CSS"], 1),
    "QA Engineer": ("Engineering", ["Git"], ["Python", "Java", "Communication"], 0),
    "Business Analyst": ("Business", ["Excel", "SQL", "Communication"], ["Power BI", "Tableau", "Statistics"], 2),
    "HR Analyst": ("People", ["Excel", "Statistics", "Communication"], ["Tableau", "Power BI", "SQL"], 1),
}
CODE = {"Data Analyst": "DA", "Data Scientist": "DS", "Software Developer": "SD", "QA Engineer": "QA",
        "Business Analyst": "BA", "HR Analyst": "HR"}
REGIONS = {"Singapore": "Singapore", "India": "India (Hybrid)"}
INDIA_CITIES = {"Chennai", "Coimbatore", "Hyderabad", "Bengaluru", "Mumbai", "Pune", "Kochi"}
REJECT_NOTES = ["Skills do not match the role", "Below minimum experience", "Position filled internally",
                "Did not clear screening", "Salary expectation mismatch"]
DEMO_PASSWORDS = {"admin@hirelens.local": "Admin@12345", "priya@hirelens.local": "Recruit@123",
                  "arjun@hirelens.local": "Recruit@123"}


def _email(name, taken):
    base = re.sub(r"[^a-z]+", ".", name.lower()).strip(".")
    email, n = f"{base}@example.com", 1
    while email in taken:
        n += 1
        email = f"{base}{n}@example.com"
    taken.add(email)
    return email


def _history(rng, status, applied, tth, users):
    """Return (history rows, decided_at) consistent with the final status."""
    h = [(None, "Applied", applied, "Application created")]
    d = lambda lo, hi: timedelta(days=rng.randint(lo, hi), hours=rng.randint(0, 6))
    if status == "Applied":
        return h, None
    if status == "Rejected":
        t = applied
        if rng.random() < 0.6:
            t += d(1, 4)
            h.append(("Applied", "Under Review", t, None))
            prev = "Under Review"
        else:
            prev = "Applied"
        t += d(2, 12)
        h.append((prev, "Rejected", t, rng.choice(REJECT_NOTES)))
        return h, t
    if status == "Selected":
        total = timedelta(days=int(tth or 21))
        marks = [(0.08, "Under Review"), (0.30, "Shortlisted"), (0.55, "Interview Scheduled"), (1.0, "Selected")]
    else:
        reach = ["Under Review", "Shortlisted", "Interview Scheduled"]
        keep = reach[: reach.index(status) + 1] if status in reach else []
        total, t, prev = timedelta(0), applied, "Applied"
        for s in keep:
            t += d(1, 5)
            h.append((prev, s, t, None))
            prev = s
        return h, None
    prev = "Applied"
    for frac, s in marks:
        h.append((prev, s, applied + total * frac, "Offer accepted" if s == "Selected" else None))
        prev = s
    return h, applied + total


def seed_database(csv_path, reset=False):
    if reset:
        db.drop_all()
    db.create_all()
    if User.query.first():
        raise RuntimeError("Database already contains data. Use --reset to rebuild it.")
    rng = random.Random(42)
    df, _ = clean_candidates(pd.read_csv(csv_path))

    # users ------------------------------------------------------------------------------------------
    users = []
    for name, email, role in [("Aarav Admin", "admin@hirelens.local", "admin"),
                              ("Priya Raman", "priya@hirelens.local", "recruiter"),
                              ("Arjun Mehta", "arjun@hirelens.local", "recruiter")]:
        u = User(name=name, email=email, role=role)
        u.set_password(DEMO_PASSWORDS[email])
        db.session.add(u)
        users.append(u)
    db.session.flush()
    admin, recruiters = users[0], users[1:]

    # skills -----------------------------------------------------------------------------------------
    for name, cat in CATEGORY.items():
        db.session.add(Skill(name=name, category=cat))
    db.session.flush()

    # jobs: one requisition per role and region ------------------------------------------------------
    jobs = {}
    for title, (dept, req, pref, min_exp) in JOB_SPECS.items():
        for region, loc in REGIONS.items():
            job = Job(code=f"{CODE[title]}-{region[:2].upper()}-2025", title=title, department=dept, location=loc,
                      min_experience=min_exp, openings=1, status="Open", created_by=admin.id,
                      created_at=pd.Timestamp("2025-01-01").to_pydatetime(),
                      description=f"{title} for the {dept} team ({loc}). Own reporting, collaborate with stakeholders "
                                  f"and turn data into decisions.")
            set_job_skills(job, req, pref)
            db.session.add(job)
            jobs[(title, region)] = job
    db.session.flush()

    # candidates + applications ----------------------------------------------------------------------
    taken, selected_by_job = set(), {}
    for row in df.itertuples():
        region = "India" if row.City in INDIA_CITIES else "Singapore"
        job = jobs[(row.JobRole, region)]
        applied = row.ApplicationDate.to_pydatetime() + timedelta(hours=rng.randint(8, 18), minutes=rng.randint(0, 59))
        rec = rng.choice(recruiters)
        cand = Candidate(code=row.CandidateID, name=row.CandidateName, email=_email(row.CandidateName, taken),
                         phone=f"+{65 if region == 'Singapore' else 91}{rng.randint(80000000, 99999999)}"
                         if region == "Singapore" else f"+91{rng.randint(7000000000, 9999999999)}",
                         gender=row.Gender, city=row.City, education=row.Education,
                         experience_years=row.ExperienceYears, source=row.Source, resume_score=int(row.ResumeScore),
                         created_by=rec.id, created_at=applied)
        set_candidate_skills(cand, split_skills(row.Skills))
        db.session.add(cand)
        db.session.flush()
        app = Application(candidate=cand, job=job, status=row.Status, applied_at=applied, updated_at=applied)
        db.session.add(app)
        db.session.flush()
        refresh_match(app)
        hist, decided = _history(rng, row.Status, applied, None if pd.isna(row.TimeToHireDays) else row.TimeToHireDays, users)
        for frm, to, at, note in hist:
            db.session.add(ApplicationHistory(application_id=app.id, from_status=frm, to_status=to,
                                              changed_by=rec.id, changed_at=at, note=note))
        app.decided_at, app.updated_at = decided, hist[-1][2]
        if row.Status in ("Interview Scheduled", "Selected"):
            t_int = next(at for _f, to, at, _n in hist if to == "Interview Scheduled") + timedelta(days=rng.randint(2, 6))
            db.session.add(Interview(application=app, interviewer_id=rec.id, scheduled_at=t_int,
                                     mode=rng.choice(["Video", "Video", "On-site", "Phone"]),
                                     result="Pass" if row.Status == "Selected" else "Pending",
                                     rating=rng.randint(4, 5) if row.Status == "Selected" else None,
                                     feedback="Strong fundamentals, good communication." if row.Status == "Selected" else None))
        if row.Status == "Selected":
            selected_by_job[job.id] = selected_by_job.get(job.id, 0) + 1

    # openings: close a requisition once its vacancies are filled ------------------------------------
    for job in jobs.values():
        sel = selected_by_job.get(job.id, 0)
        job.openings = max(1, round(sel * rng.uniform(0.9, 1.5)))
        if sel and sel >= job.openings:
            job.status = "Closed"
            last = max((a.decided_at for a in job.applications if a.decided_at), default=None)
            job.closed_at = (last + timedelta(days=1)) if last else None
    db.session.commit()
    return {"users": len(users), "jobs": len(jobs), "candidates": len(df)}
