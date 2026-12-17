import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402
from app.config import TestConfig  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Candidate, Job, Skill, User  # noqa: E402
from app.services import set_candidate_skills, set_job_skills  # noqa: E402
from app.taxonomy import CATEGORY  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    class Cfg(TestConfig):
        UPLOAD_DIR = str(tmp_path / "uploads")
    from app import auth
    auth._failures.clear()          # lockout state is process-global
    app = create_app(Cfg)
    app.instance_path = str(tmp_path)
    with app.app_context():
        db.drop_all()
        db.create_all()
        for n, c in CATEGORY.items():
            db.session.add(Skill(name=n, category=c))
        for name, email, role in [("Ada Admin", "admin@t.io", "admin"), ("Rae Recruiter", "rae@t.io", "recruiter")]:
            u = User(name=name, email=email, role=role)
            u.set_password("Passw0rd!")
            db.session.add(u)
        job = Job(code="J1", title="Data Analyst", min_experience=2, openings=1, status="Open")
        set_job_skills(job, ["SQL", "Excel"], ["Python"])
        c = Candidate(code="C1", name="Test Person", email="tp@example.com", experience_years=3, resume_score=70, city="Chennai", source="LinkedIn", education="B.Tech")
        set_candidate_skills(c, ["SQL", "Python"])
        db.session.add_all([job, c])
        db.session.commit()
        yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, email="rae@t.io", pw="Passw0rd!"):
    return client.post("/login", data={"email": email, "password": pw}, follow_redirects=True)
