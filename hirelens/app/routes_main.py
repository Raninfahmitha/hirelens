import io
from datetime import datetime

import pandas as pd
from flask import Blueprint, Response, jsonify, render_template
from flask_login import login_required

from . import analytics
from .models import Application, ApplicationHistory, Job
from .mongo_store import store

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def dashboard():
    recommended = (Application.query.join(Job).filter(Job.status == "Open",
                   Application.status.in_(["Applied", "Under Review"]))
                   .order_by(Application.suitability.desc()).limit(8).all())
    recent = ApplicationHistory.query.order_by(ApplicationHistory.changed_at.desc()).limit(8).all()
    return render_template("dashboard.html", recommended=recommended, recent=recent, data=analytics.build_all())


@bp.route("/analytics")
@login_required
def analytics_page():
    return render_template("analytics.html", data=analytics.build_all())


@bp.route("/api/analytics")
@login_required
def analytics_api():
    return jsonify(analytics.build_all())


@bp.route("/export/applications.csv")
@login_required
def export_applications():
    """Analysis-ready dataset (one row per application) for Excel / Power BI."""
    df = analytics.applications_frame().drop(columns=[c for c in ["reached_Applied"]])
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=applications_{datetime.utcnow():%Y%m%d}.csv"})
