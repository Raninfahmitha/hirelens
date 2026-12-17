from datetime import datetime

from .models import PIPELINE

STATUS_CLASS = {"Applied": "applied", "Under Review": "review", "Shortlisted": "shortlisted",
                "Interview Scheduled": "interview", "Selected": "selected", "Rejected": "rejected"}


def register_filters(app):
    @app.template_filter("date")
    def fmt_date(v, fmt="%d %b %Y"):
        return v.strftime(fmt) if isinstance(v, datetime) else (v or "-")

    @app.template_filter("datetime")
    def fmt_dt(v):
        return v.strftime("%d %b %Y, %H:%M") if isinstance(v, datetime) else "-"

    @app.template_filter("ago")
    def ago(v):
        if not isinstance(v, datetime):
            return "-"
        days = (datetime.utcnow() - v).days
        return "today" if days <= 0 else f"{days}d ago" if days < 60 else v.strftime("%b %Y")

    app.jinja_env.globals.update(STATUS_CLASS=STATUS_CLASS, PIPELINE=PIPELINE,
                                 stage_index=lambda s: PIPELINE.index(s) + 1 if s in PIPELINE else 0)
