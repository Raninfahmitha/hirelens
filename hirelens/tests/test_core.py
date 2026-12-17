import io

import pytest

from app.cleaning import clean_candidates, standardize_skills, standardize_title
from app.extensions import db
from app.matching import compute_match
from app.models import Application, Candidate, Job, User
from app.resume_parser import parse_resume
from app.services import WorkflowError, change_status, create_application
from conftest import login


# ---------------------------------------------------------------- matching
def test_match_weights_and_missing():
    m = compute_match({"SQL", "Python"}, 3, 70, {"SQL": True, "Excel": True, "Python": False}, 2)
    assert m.skill_match == 60.0                    # (2+1) / (2+2+1)
    assert m.missing == ["Excel"] and m.missing_mandatory == ["Excel"]
    assert m.verdict != "Recommended"               # mandatory gap blocks a recommendation
    assert m.suitability == pytest.approx(0.65 * 60 + 0.20 * 100 + 0.15 * 70, abs=0.1)


def test_match_perfect_candidate_is_recommended():
    m = compute_match({"SQL", "Excel"}, 5, 90, {"SQL": True, "Excel": True}, 2)
    assert m.skill_match == 100 and m.verdict == "Recommended"


# ---------------------------------------------------------------- parser
RESUME = """JANE DOE
jane.doe@mail.com | +65 9000 1111
EXPERIENCE
Analyst, Acme   Jan 2020 - Dec 2021
Senior Analyst, Beta   Jan 2022 - Present
EDUCATION
MBA, XYZ Business School
SKILLS
SQL, power bi, Machine Learning, Excel
"""


def test_parser_fields():
    p = parse_resume(RESUME)
    assert p["name"] == "Jane Doe" and p["email"] == "jane.doe@mail.com" and p["phone"] == "+65 9000 1111"
    assert p["highest_degree"] == "MBA"
    assert {"SQL", "Power BI", "Machine Learning", "Excel"} <= set(p["skills"])
    assert p["experience_years"] >= 4.5


def test_parser_does_not_treat_word_be_as_degree():
    assert parse_resume("A Person\nWill be responsible for reports")["education"] == []


# ---------------------------------------------------------------- cleaning
def test_cleaning_helpers():
    assert standardize_title("Sr. Data Analyst") == "Data Analyst"
    assert standardize_title("SDE") == "Software Developer"
    assert standardize_skills("sql ; PowerBI, pyhton, Excel") == "Excel, Power BI, Python, SQL"


def test_cleaning_pipeline_dedupes_and_imputes():
    import pandas as pd
    raw = pd.read_csv("data/raw/candidates_raw_dirty.csv")
    clean, report = clean_candidates(raw)
    assert len(clean) == 500 and clean.CandidateID.is_unique
    assert clean.isna().sum()[["ExperienceYears", "ResumeScore", "City"]].sum() == 0
    assert clean.JobRole.nunique() == 6 and clean.ResumeScore.between(0, 100).all()


# ---------------------------------------------------------------- auth & RBAC
def test_login_required_and_wrong_password(client):
    assert client.get("/candidates/").status_code == 302
    r = login(client, pw="wrong")
    assert b"Invalid email or password" in r.data


def test_password_is_hashed(app):
    with app.app_context():
        u = User.query.filter_by(email="rae@t.io").first()
        assert u.password_hash != "Passw0rd!" and u.password_hash.startswith("pbkdf2:")


def test_register_creates_recruiter_not_admin(client, app):
    client.post("/register", data={"name": "New Rec", "email": "new@t.io", "password": "Abcdef12", "confirm": "Abcdef12"})
    with app.app_context():
        assert User.query.filter_by(email="new@t.io").first().role == "recruiter"


def test_recruiter_cannot_access_admin_or_delete(client, app):
    login(client)
    assert client.get("/admin/users").status_code == 403
    with app.app_context():
        cid = Candidate.query.first().id
    assert client.post(f"/candidates/{cid}/delete").status_code == 403


def test_admin_can_delete_candidate(client, app):
    login(client, "admin@t.io")
    with app.app_context():
        cid = Candidate.query.first().id
    assert client.post(f"/candidates/{cid}/delete", follow_redirects=True).status_code == 200
    with app.app_context():
        assert Candidate.query.count() == 0


def test_open_redirect_blocked(client):
    r = client.post("/login?next=//evil.example", data={"email": "rae@t.io", "password": "Passw0rd!"})
    assert "evil" not in r.headers["Location"]


def test_lockout_after_repeated_failures(client):
    for _ in range(5):
        login(client, pw="bad")
    assert login(client).status_code == 429


# ---------------------------------------------------------------- candidates & jobs
def test_add_candidate_with_resume_upload(client, app):
    login(client)
    with open("samples/meera_nair_data_analyst.pdf", "rb") as fh:
        data = {"name": "Meera Nair", "email": "meera@x.io", "skills": "", "resume": (io.BytesIO(fh.read()), "cv.pdf")}
    r = client.post("/candidates/new", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        c = Candidate.query.filter_by(email="meera@x.io").one()
        assert {"SQL", "Power BI"} <= set(c.skill_names) and c.resume_detail.parsed_name == "Meera Nair"
        assert c.experience_years == 3.0 and c.education == "B.Tech"


def test_rejects_non_pdf_resume(client):
    login(client)
    r = client.post("/candidates/new", data={"name": "A B", "email": "ab@x.io", "resume": (io.BytesIO(b"x"), "cv.exe")},
                    content_type="multipart/form-data")
    assert r.status_code == 400


def test_duplicate_email_rejected(client):
    login(client)
    assert client.post("/candidates/new", data={"name": "Dup", "email": "tp@example.com"}).status_code == 400


def test_search_and_filter(client):
    login(client)
    assert b"Test Person" in client.get("/candidates/?q=python").data
    assert b"Test Person" not in client.get("/candidates/?min_exp=10").data


def test_job_requires_skill_and_updates_matches(client, app):
    login(client)
    assert client.post("/jobs/new", data={"title": "X", "required": ""}).status_code == 400
    r = client.post("/jobs/new", data={"title": "ML Engineer", "required": "Python, Machine Learning", "preferred": "AWS", "min_experience": "1"})
    assert r.status_code == 302


# ---------------------------------------------------------------- workflow
def test_workflow_transitions_and_history(app):
    with app.app_context():
        c, j, u = Candidate.query.first(), Job.query.first(), User.query.first()
        a = create_application(c, j, u)
        db.session.commit()
        with pytest.raises(WorkflowError):
            change_status(a, "Selected", u)                       # cannot skip stages
        change_status(a, "Under Review", u)
        change_status(a, "Shortlisted", u)
        with pytest.raises(WorkflowError):
            change_status(a, "Interview Scheduled", u)            # needs a date
        from datetime import datetime
        change_status(a, "Interview Scheduled", u, interview={"scheduled_at": datetime(2026, 1, 5, 10, 0)})
        change_status(a, "Selected", u, "Offer accepted")
        db.session.commit()
        assert [h.to_status for h in a.history] == ["Applied", "Under Review", "Shortlisted", "Interview Scheduled", "Selected"]
        assert a.decided_at is not None and len(a.interviews) == 1
        with pytest.raises(WorkflowError):
            create_application(c, j, u)                           # duplicate application


def test_status_route_and_pages_render(client, app):
    login(client)
    with app.app_context():
        c, j = Candidate.query.first(), Job.query.first()
        a = create_application(c, j)
        db.session.commit()
        aid, cid, jid = a.id, c.id, j.id
    assert client.post(f"/applications/{aid}/status", data={"status": "Under Review"}).status_code == 302
    for url in ["/", "/analytics", "/candidates/", f"/candidates/{cid}", f"/candidates/{cid}/edit", "/candidates/new",
                "/jobs/", f"/jobs/{jid}", f"/jobs/{jid}/edit", "/jobs/new", "/applications/", f"/applications/{aid}",
                "/api/analytics", "/export/applications.csv"]:
        assert client.get(url).status_code == 200, url
