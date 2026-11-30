"""Initial setup: the first administrator is created here, never through the application (FR-016)."""

import sqlite3
import uuid

import click
from flask import current_app

from . import clock, importer
from .auth import hash_password, normalize_email, password_error
from .db import get_db


def register(app):
    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin(name, email, password):
        """Create an administrator account (an examiner with extra rights)."""
        email = normalize_email(email)
        if not name.strip() or "@" not in email:
            raise click.ClickException("Enter a name and a valid email address.")
        error = password_error(password)
        if error:
            raise click.ClickException(error)
        try:
            get_db().execute(
                """INSERT INTO examiner (id, name, email, role, status, password_hash, created_at)
                   VALUES (?, ?, ?, 'administrator', 'active', ?, ?)""",
                (str(uuid.uuid4()), name.strip(), email, hash_password(password), clock.iso()),
            )
        except sqlite3.IntegrityError:
            raise click.ClickException("An account with this email address already exists.")
        click.echo(f"Administrator {email} created in {current_app.config['DATABASE']}.")

    @app.cli.command("import-questions")
    @click.option("--questions", "questions_path", required=True, type=click.Path(exists=True, dir_okay=False), help="Questions PDF.")
    @click.option("--answers", "answers_path", required=True, type=click.Path(exists=True, dir_okay=False), help="Answers PDF.")
    @click.option("--examiner", "examiner_email", default=None, help="Credit this existing examiner (default: a 'Question import' service account).")
    @click.option("--dry-run", is_flag=True, help="Show what would be imported without changing the database.")
    def import_questions(questions_path, answers_path, examiner_email, dry_run):
        """Import an IWF Technical Officials' Examination (multiple-choice, true/false and bodyweight-category questions)."""
        plan = importer.build_plan(importer.read_pdf_text(questions_path), importer.read_pdf_text(answers_path))
        counts = {}
        for item in plan.items:
            kind = importer.describe(item).split(":")[0]
            counts[kind] = counts.get(kind, 0) + 1
        click.echo(f"Importable: {len(plan.items)} ({', '.join(f'{n} {kind}' for kind, n in sorted(counts.items()))})")
        click.echo(f"Skipped: {len(plan.skipped)}")
        for number, reason in plan.skipped:
            click.echo(f"  Q.{number}: {reason}")
        if dry_run:
            click.echo("Dry run: nothing was written.")
            return
        try:
            created, already = importer.apply_plan(plan, examiner_email)
        except LookupError as error:
            raise click.ClickException(str(error))
        click.echo(f"Created {created} question(s); {already} were already in the question bank.")
