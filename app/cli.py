"""Initial setup: the first administrator is created here, never through the application (FR-016)."""

import sqlite3
import uuid

import click
from flask import current_app

from . import clock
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
