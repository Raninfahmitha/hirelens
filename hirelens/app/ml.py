"""Shortlist-likelihood model (scikit-learn).

Target: did the application reach the Shortlisted stage?  Trained on applications with a known outcome
(Rejected = 0, Shortlisted / Interview / Selected = 1).  Pending applications get a probability so
recruiters can prioritise review.  The model supports - it never replaces - the recruiter's decision.
"""
import json
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .extensions import db
from .models import EDU_LEVEL, Application

NUM = ["experience_years", "resume_score", "skill_match", "n_skills", "edu_level", "experience_gap"]
CAT = ["source", "title"]
MIN_USABLE_AUC = 0.60   # below this the model is not shown to users
POSITIVE = {"Shortlisted", "Interview Scheduled", "Selected"}


def _paths(app):
    return os.path.join(app.instance_path, "shortlist_model.joblib"), os.path.join(app.instance_path, "model_card.json")


def feature_frame():
    rows = []
    for a in Application.query.all():
        c, j = a.candidate, a.job
        rows.append({
            "app_id": a.id, "status": a.status, "experience_years": c.experience_years or 0,
            "resume_score": c.resume_score if c.resume_score is not None else 50,
            "skill_match": a.skill_match or 0, "n_skills": len(c.skills),
            "edu_level": EDU_LEVEL.get(c.education, 2), "source": c.source or "Other", "title": j.title,
            "experience_gap": (c.experience_years or 0) - (j.min_experience or 0)})
    return pd.DataFrame(rows)


def _pipeline(model):
    pre = ColumnTransformer([("num", StandardScaler(), NUM),
                             ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)])
    return Pipeline([("pre", pre), ("clf", model)])


def train(app):
    df = feature_frame()
    known = df[df.status.isin(POSITIVE | {"Rejected"})].copy()
    y = known.status.isin(POSITIVE).astype(int)
    X = known[NUM + CAT]
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    candidates = {
        "Logistic Regression": _pipeline(LogisticRegression(max_iter=1000)),
        "Random Forest": _pipeline(RandomForestClassifier(n_estimators=250, max_depth=6, random_state=42)),
    }
    scores = {n: cross_val_score(m, X, y, cv=cv, scoring="roc_auc") for n, m in candidates.items()}
    best = max(scores, key=lambda n: scores[n].mean())
    model = candidates[best].fit(X, y)
    names = model.named_steps["pre"].get_feature_names_out()
    clf = model.named_steps["clf"]
    imp = np.abs(clf.coef_[0]) if hasattr(clf, "coef_") else clf.feature_importances_
    top = sorted(zip(names, imp), key=lambda t: -t[1])[:6]
    usable = bool(scores[best].mean() >= MIN_USABLE_AUC)
    card = {"model": best, "usable": usable, "min_auc": MIN_USABLE_AUC, "rows": int(len(known)), "positive_rate": round(float(y.mean()), 3),
            "cv_roc_auc": {n: [round(float(s.mean()), 3), round(float(s.std()), 3)] for n, s in scores.items()},
            "top_features": [[n.split("__")[-1], round(float(v), 3)] for n, v in top],
            "note": ("Cross-validated ROC-AUC is above the usability threshold, so likelihoods are shown to recruiters."
                     if usable else
                     "ROC-AUC is close to 0.5 (a coin flip): in this dataset the outcomes are not explained by the available "
                     "features, so likelihoods are hidden. This is expected for the synthetic demo data; re-train on real "
                     "hiring outcomes.")}
    mp, cp = _paths(app)
    joblib.dump(model, mp)
    with open(cp, "w") as fh:
        json.dump(card, fh, indent=1)
    score_pending(app, model if usable else None)
    return card


def score_pending(app, model=None):
    mp, _ = _paths(app)
    card = model_card(app)
    if model is None:
        if not (card and card.get("usable")) or not os.path.exists(mp):
            Application.query.update({Application.shortlist_prob: None})   # hide stale/unusable estimates
            db.session.commit()
            return 0
        model = joblib.load(mp)
    df = feature_frame()
    pending = df[df.status.isin(["Applied", "Under Review"])]
    if pending.empty:
        return 0
    prob = model.predict_proba(pending[NUM + CAT])[:, 1]
    for app_id, p in zip(pending.app_id, prob):
        db.session.get(Application, int(app_id)).shortlist_prob = round(float(p), 3)
    db.session.commit()
    return len(pending)


def model_card(app):
    _, cp = _paths(app)
    if os.path.exists(cp):
        with open(cp) as fh:
            return json.load(fh)
    return None
