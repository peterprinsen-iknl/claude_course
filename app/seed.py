"""Load the default question set once, the first time the application starts on a new database."""

from . import importer
from .db import get_db

SETTING = "default_questions_loaded"


def seed_default_questions(app):
    """Create the default questions unless this was done before.

    It is remembered in the database, so questions an examiner later edits or deletes are not
    brought back on the next start. Set SEED_DEFAULT_QUESTIONS=0 to start with an empty bank.
    """
    if not app.config.get("SEED_DEFAULT_QUESTIONS"):
        return
    with app.app_context():
        db = get_db()
        if db.execute("SELECT 1 FROM app_setting WHERE key = ?", (SETTING,)).fetchone():
            return
        # apply_plan skips questions that are already present, so a database that was filled with
        # `flask import-questions` earlier does not get duplicates.
        created, _already = importer.apply_plan(importer.load_default_plan())
        db.execute("INSERT INTO app_setting (key, value) VALUES (?, ?)", (SETTING, str(created)))
        app.logger.info("Loaded %s default questions.", created)
