import os

from flask import Flask, render_template

from .config import Config
from .extensions import csrf, db, login_manager
from .mongo_store import store


def create_app(config=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config)
    os.makedirs(app.instance_path, exist_ok=True)
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(app.instance_path, "hirelens.db")
    app.config.setdefault("UPLOAD_DIR", os.path.join(app.instance_path, "uploads"))
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    store.init_app(app)

    from . import models  # noqa: F401  (register tables)
    from .auth import bp as auth_bp
    from .routes_admin import bp as admin_bp
    from .routes_applications import bp as applications_bp
    from .routes_candidates import bp as candidates_bp
    from .routes_jobs import bp as jobs_bp
    from .routes_main import bp as main_bp
    for bp in (auth_bp, main_bp, candidates_bp, jobs_bp, applications_bp, admin_bp):
        app.register_blueprint(bp)

    from .cli import register_cli
    from .filters import register_filters
    register_cli(app)
    register_filters(app)

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403, title="Access denied",
                               message="Your role does not have permission to do that."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, title="Page not found",
                               message="The page you are looking for does not exist."), 404

    @app.errorhandler(413)
    def too_large(_e):
        return render_template("error.html", code=413, title="File too large",
                               message="Resumes must be 5 MB or smaller."), 413

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    with app.app_context():
        db.create_all()
    return app
