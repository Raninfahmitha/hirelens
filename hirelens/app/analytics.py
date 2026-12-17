"""Recruitment KPIs and dashboard datasets, computed with Pandas on top of the relational tables."""
import numpy as np
import pandas as pd
from sqlalchemy import text

from .extensions import db
from .models import PIPELINE, STATUSES

SHORTLIST_STAGES = ["Shortlisted", "Interview Scheduled", "Selected"]
FUNNEL = PIPELINE  # Applied -> Under Review -> Shortlisted -> Interview Scheduled -> Selected


def applications_frame():
    """One row per application, joined with candidate + job, plus 'ever reached stage' flags from the history."""
    df = pd.read_sql(text("""
        SELECT a.id AS application_id, a.status, a.applied_at, a.decided_at, a.skill_match, a.suitability,
               c.id AS candidate_id, c.name, c.gender, c.education, c.experience_years, c.city, c.source,
               c.resume_score, j.id AS job_id, j.title, j.code AS job_code, j.status AS job_status, j.openings
        FROM applications a
        JOIN candidates c ON c.id = a.candidate_id
        JOIN jobs j ON j.id = a.job_id"""), db.engine, parse_dates=["applied_at", "decided_at"])
    hist = pd.read_sql(text("SELECT application_id, to_status FROM application_history"), db.engine)
    reached = hist.assign(v=1).pivot_table(index="application_id", columns="to_status", values="v",
                                           aggfunc="max", fill_value=0)
    for stage in FUNNEL:
        df[f"reached_{stage}"] = df["application_id"].map(reached[stage] if stage in reached else {}).fillna(0).astype(int)
    df["reached_Applied"] = 1
    df["days_to_decision"] = (df["decided_at"] - df["applied_at"]).dt.total_seconds() / 86400
    df["time_to_hire"] = df["days_to_decision"].where(df["status"] == "Selected")
    df["month"] = df["applied_at"].dt.to_period("M").astype(str)
    df["hire_month"] = df["decided_at"].where(df["status"] == "Selected").dt.to_period("M").astype(str)
    return df


def _rate(n, d):
    return round(100 * n / d, 1) if d else 0.0


def kpis(df, n_jobs=None, n_open=None):
    total = len(df)
    sel = int((df.status == "Selected").sum())
    interviewed = int(df["reached_Interview Scheduled"].sum())
    return {
        "total_applications": total,
        "shortlisting_rate": _rate(df["reached_Shortlisted"].sum(), total),
        "selection_rate": _rate(sel, total),
        "rejection_rate": _rate((df.status == "Rejected").sum(), total),
        "avg_time_to_hire": round(float(df.time_to_hire.mean()), 1) if sel else None,
        "median_time_to_hire": round(float(df.time_to_hire.median()), 1) if sel else None,
        "applications_per_vacancy": round(total / n_jobs, 1) if n_jobs else None,
        "interview_to_selection": _rate(sel, interviewed),
        "selected": sel, "open_vacancies": n_open, "vacancies": n_jobs,
        "active_pipeline": int(df.status.isin(["Applied", "Under Review", "Shortlisted", "Interview Scheduled"]).sum()),
        "avg_suitability": round(float(df.suitability.mean()), 1) if total else 0,
    }


def funnel(df):
    counts = [int(df[f"reached_{s}"].sum()) for s in FUNNEL]
    return [{"stage": s, "count": c, "pct_of_applied": _rate(c, counts[0]),
             "step_conversion": _rate(c, counts[i - 1]) if i else 100.0}
            for i, (s, c) in enumerate(zip(FUNNEL, counts))]


def _group(df, col, order=None):
    g = df.groupby(col).agg(applications=("application_id", "count"),
                            shortlisted=("reached_Shortlisted", "sum"),
                            selected=("status", lambda s: int((s == "Selected").sum())),
                            avg_resume=("resume_score", "mean"), avg_suitability=("suitability", "mean"),
                            avg_tth=("time_to_hire", "mean")).reset_index()
    g["shortlist_rate"] = (100 * g.shortlisted / g.applications).round(1)
    g["selection_rate"] = (100 * g.selected / g.applications).round(1)
    g[["avg_resume", "avg_suitability", "avg_tth"]] = g[["avg_resume", "avg_suitability", "avg_tth"]].round(1)
    g = g.sort_values("applications", ascending=False) if order is None else g.set_index(col).reindex(order).reset_index()
    return g.replace({np.nan: None}).to_dict("records")


def monthly(df):
    apps = df.groupby("month").size()
    hires = df[df.status == "Selected"].groupby("hire_month").size()
    short = df[df["reached_Shortlisted"] == 1].groupby("month").size()
    idx = sorted(set(apps.index) | set(hires.index))
    return [{"month": m, "applications": int(apps.get(m, 0)), "shortlisted": int(short.get(m, 0)),
             "hires": int(hires.get(m, 0))} for m in idx]


def distribution(series, bins, labels):
    cut = pd.cut(series, bins=bins, labels=labels, right=False)
    return [{"label": str(k), "count": int(v)} for k, v in cut.value_counts().reindex(labels).fillna(0).items()]


def skills_demand():
    """Demand = how many vacancies ask for a skill; supply = applicants who have it; gap = unmet mandatory demand."""
    q = text("""
        SELECT s.name AS skill, s.category,
               COUNT(DISTINCT js.job_id) AS jobs_requiring,
               SUM(CASE WHEN js.is_mandatory THEN 1 ELSE 0 END) AS mandatory_for
        FROM skills s JOIN job_skills js ON js.skill_id = s.id GROUP BY s.name, s.category""")
    demand = pd.read_sql(q, db.engine)
    supply = pd.read_sql(text("""
        SELECT s.name AS skill, COUNT(DISTINCT cs.candidate_id) AS candidates,
               COUNT(DISTINCT CASE WHEN a.status IN ('Shortlisted','Interview Scheduled','Selected')
                     THEN cs.candidate_id END) AS shortlisted_candidates
        FROM skills s JOIN candidate_skills cs ON cs.skill_id = s.id
        LEFT JOIN applications a ON a.candidate_id = cs.candidate_id GROUP BY s.name"""), db.engine)
    top = supply.sort_values("candidates", ascending=False)
    out = {"supply": top.head(12).to_dict("records"),
           "demand": demand.sort_values(["jobs_requiring", "mandatory_for"], ascending=False).to_dict("records")}
    m = demand.merge(supply, on="skill", how="left").fillna(0)
    total_c = max(int(supply.candidates.max()), 1) if len(supply) else 1
    m["coverage_pct"] = (100 * m.candidates / pd.read_sql(text("SELECT COUNT(*) n FROM candidates"), db.engine).n[0]).round(1)
    out["gap"] = m.sort_values("coverage_pct").head(8)[["skill", "jobs_requiring", "candidates", "coverage_pct"]].to_dict("records")
    return out


def time_to_hire(df):
    s = df.time_to_hire.dropna()
    if s.empty:
        return {"stats": {}, "histogram": [], "by_title": [], "by_source": []}
    lab = ["<15", "15-19", "20-24", "25-29", "30-34", "35+"]
    hist = distribution(s, [0, 15, 20, 25, 30, 35, 1e9], lab)
    q = s.quantile([.25, .5, .75, .9])
    sel = df[df.status == "Selected"]
    by = lambda col: sel.groupby(col).time_to_hire.agg(["mean", "count"]).round(1).reset_index() \
        .rename(columns={"mean": "avg_days", "count": "hires"}).sort_values("avg_days").to_dict("records")
    return {"stats": {"mean": round(float(s.mean()), 1), "median": round(float(q[.5]), 1), "p25": round(float(q[.25]), 1),
                      "p75": round(float(q[.75]), 1), "p90": round(float(q[.9]), 1), "min": round(float(s.min()), 1),
                      "max": round(float(s.max()), 1), "n": int(len(s))},
            "histogram": hist, "by_title": by("title"), "by_source": by("source")}


def build_all():
    from .models import Job
    df = applications_frame()
    n_jobs, n_open = Job.query.count(), Job.query.filter_by(status="Open").count()
    if df.empty:
        return {"kpis": kpis(df, n_jobs, n_open), "empty": True}
    exp_labels = ["0", "1", "2", "3", "4-5", "6+"]
    return {
        "kpis": kpis(df, n_jobs, n_open),
        "funnel": funnel(df),
        "status": [{"status": s, "count": int((df.status == s).sum())} for s in STATUSES],
        "monthly": monthly(df),
        "demographics": {
            "gender": _group(df, "gender"), "education": _group(df, "education"), "city": _group(df, "city"),
            "experience": distribution(df.experience_years, [0, 1, 2, 3, 4, 6, 100], exp_labels),
        },
        "roles": _group(df, "title"),
        "jobs": _group(df, "job_code"),
        "sources": sorted(_group(df, "source"), key=lambda r: -r["selection_rate"]),
        "skills": skills_demand(),
        "time_to_hire": time_to_hire(df),
    }
