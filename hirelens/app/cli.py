import os

import click

from .extensions import db
from .models import User


def register_cli(app):
    root = os.path.dirname(app.root_path)

    @app.cli.command("seed")
    @click.option("--reset", is_flag=True, help="Drop and recreate all tables first.")
    @click.option("--csv", default=os.path.join(root, "data/raw/candidates_original.csv"))
    def seed(reset, csv):
        """Load the 500-record dataset (cleaned) into the database and train the model."""
        from .ml import train
        from .seed import seed_database
        click.echo(seed_database(csv, reset=reset))
        card = train(app)
        click.echo(f"Model: {card['model']}  CV ROC-AUC: {card['cv_roc_auc']}")
        click.echo("Demo logins -> admin@hirelens.local / Admin@12345   priya@hirelens.local / Recruit@123")

    @app.cli.command("create-admin")
    @click.argument("email")
    @click.option("--name", default="Administrator")
    @click.password_option()
    def create_admin(email, name, password):
        """Create an admin account."""
        u = User(name=name, email=email.lower(), role="admin")
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        click.echo("Admin created.")

    @app.cli.command("train-model")
    def train_model():
        """Retrain the shortlist-likelihood model."""
        from .ml import train
        click.echo(train(app))

    @app.cli.command("export-powerbi")
    def export_powerbi():
        """Write star-schema CSVs for Power BI into powerbi/data/."""
        from .export import export_star_schema
        click.echo(export_star_schema(os.path.join(root, "powerbi", "data")))
