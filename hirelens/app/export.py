"""Star-schema export for Power BI (dimension + fact tables as CSV)."""
import os

import pandas as pd
from sqlalchemy import text

from .extensions import db


def export_star_schema(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    q = lambda sql: pd.read_sql(text(sql), db.engine)
    fact = q("""SELECT a.id AS ApplicationID, a.candidate_id AS CandidateKey, a.job_id AS JobKey, a.status AS Status,
                       a.applied_at AS AppliedAt, a.decided_at AS DecidedAt, a.skill_match AS SkillMatchPct,
                       a.suitability AS Suitability FROM applications a""")
    fact["AppliedDate"] = pd.to_datetime(fact.AppliedAt).dt.date
    fact["TimeToHireDays"] = ((pd.to_datetime(fact.DecidedAt) - pd.to_datetime(fact.AppliedAt)).dt.total_seconds() / 86400) \
        .where(fact.Status == "Selected").round(1)
    hist = q("SELECT application_id AS ApplicationID, from_status AS FromStatus, to_status AS ToStatus, changed_at AS ChangedAt FROM application_history")
    tables = {
        "fact_applications": fact.drop(columns=["AppliedAt", "DecidedAt"]),
        "fact_application_history": hist,
        "dim_candidate": q("SELECT id AS CandidateKey, code AS CandidateID, name AS CandidateName, gender AS Gender, city AS City, education AS Education, experience_years AS ExperienceYears, source AS Source, resume_score AS ResumeScore FROM candidates"),
        "dim_job": q("SELECT id AS JobKey, code AS JobCode, title AS JobTitle, department AS Department, location AS Location, min_experience AS MinExperience, openings AS Openings, status AS JobStatus FROM jobs"),
        "dim_skill": q("SELECT id AS SkillKey, name AS Skill, category AS Category FROM skills"),
        "bridge_candidate_skill": q("SELECT candidate_id AS CandidateKey, skill_id AS SkillKey FROM candidate_skills"),
        "bridge_job_skill": q("SELECT job_id AS JobKey, skill_id AS SkillKey, is_mandatory AS IsMandatory FROM job_skills"),
    }
    dates = pd.date_range(fact.AppliedDate.min(), pd.Timestamp(fact.AppliedDate.max()) + pd.offsets.MonthEnd(2))
    tables["dim_date"] = pd.DataFrame({"Date": dates.date, "Year": dates.year, "MonthNumber": dates.month,
                                       "Month": dates.strftime("%b"), "YearMonth": dates.strftime("%Y-%m"),
                                       "Quarter": "Q" + dates.quarter.astype(str)})
    for name, t in tables.items():
        t.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)
    return {k: len(v) for k, v in tables.items()}
