# HireLens - Recruitment Analytics Platform

Flask web application for managing candidates and vacancies, parsing resumes, matching candidates to jobs, tracking applications
and analysing hiring performance with Pandas and Power BI. It upgrades the earlier PHP + single-table project to a relational
design, keeping the original 500-record dataset as the seed data.

| Area | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript, Bootstrap 5, Chart.js |
| Backend | Python, Flask, Flask-Login, Flask-WTF (CSRF), SQLAlchemy |
| Database | MySQL (SQLite by default for local runs) + MongoDB (JSON-file fallback) |
| Resume parsing | PyMuPDF, python-docx, regular expressions |
| Analytics | Pandas, NumPy, Matplotlib, SQL, Power BI (DAX) |
| Machine learning | scikit-learn (optional shortlist model) |
| Tests | pytest (20 tests) |

## Run it
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app run seed --reset                              # loads 500 candidates, 12 vacancies, history, interviews
flask --app run run                                     # http://127.0.0.1:5000
```
Demo logins: `admin@hirelens.local / Admin@12345` (admin), `priya@hirelens.local / Recruit@123` (recruiter). Change them before any real use.

**MySQL:** create a database, then `set DATABASE_URL=mysql+pymysql://user:pass@localhost/hirelens` (see `.env.example`) and run the seed command.
**MongoDB:** set `MONGO_URI`; otherwise documents go to `instance/mongo_fallback/`.

## Modules
| # | Module | Where |
|---|---|---|
| 1 | Authentication, roles, sessions | `app/auth.py` - PBKDF2 hashing, admin/recruiter RBAC (`roles_required`), 45-min idle timeout, CSRF, login lockout, safe redirects, audit log |
| 2 | Candidate management | `app/routes_candidates.py` - add/edit/delete (delete is admin-only), search + 9 filters, sorting, pagination |
| 3 | Resume parsing | `app/resume_parser.py` - name, email, phone, education, experience (explicit statement or merged date ranges), skills; drag-and-drop upload pre-fills the form |
| 4 | Job management | `app/routes_jobs.py` - required vs preferred skills, minimum experience, open/close, ranked applicants |
| 5 | Application tracking | `app/routes_applications.py` + `services.change_status` - validated workflow, interviews, full history |
| 6 | Candidate matching | `app/matching.py` - skill-match %, missing skills, ranking, recommendations, talent-pool suggestions |
| 7 | Cleaning & preprocessing | `app/cleaning.py`, `analytics/clean_data.py` |
| 8 | EDA | `analytics/eda.py` -> `analytics/output/*.png` |
| 9 | KPI analysis | `app/analytics.py`, `sql/kpi_queries.sql`, `powerbi/measures.dax` |
| 10 | Dashboards | in-app **Overview** and **Analytics** pages, and the Power BI model in `powerbi/` |

## Data analytics workflow
```bash
python analytics/make_dirty_data.py                       # optional: build a messy copy of the dataset
python analytics/clean_data.py data/raw/candidates_raw_dirty.csv   # see data/processed/cleaning_report.md
python analytics/clean_data.py && python analytics/eda.py
flask --app run export-powerbi                            # star-schema CSVs in powerbi/data/
```
On the messy copy the pipeline recovers all 500 records: 34 duplicates removed, 27 job-title variants mapped to 6, mixed date
formats parsed, impossible values blanked, missing values imputed by role median. See `data/processed/cleaning_report_dirty_demo.md`.

## Things to know
- **The dataset is synthetic.** Names and genders are unrelated, and outcomes are unrelated to skills or resume scores.
  Insights from it demonstrate the tooling, not real hiring truths.
- **Shortlist model:** cross-validated ROC-AUC is about 0.5 on this data (no learnable signal), so the app hides the
  predictions and the admin *Shortlist model* page explains why. It activates automatically when AUC >= 0.60 after retraining on real outcomes.
- KPI definitions: shortlisting rate = applications that ever reached Shortlisted / total; time-to-hire = application to selection, selected candidates only.
  The seeded numbers reproduce your original dataset (47.6% / 15.8% / 21.5 days).
- Demo status history and interview records are generated to be consistent with each candidate's final status.
- Run the tests with `python -m pytest tests`. Docs: `docs/DATABASE.md` (ER diagram, matching formula), `powerbi/data_model.md`.
