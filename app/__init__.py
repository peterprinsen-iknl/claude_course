import os
import secrets

from flask import Flask, g, render_template

from . import accounts, auth, cli, db, exam, invites, questions, results, security, seed


def _secret_key(instance_path):
    """SECRET_KEY from the environment, otherwise a random key kept in the instance folder."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(instance_path, "secret_key")
    if not os.path.exists(path):
        with open(path, "w") as handle:
            handle.write(secrets.token_hex(32))
    with open(path) as handle:
        return handle.read().strip()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "exam.sqlite"),
        BASE_URL=os.environ.get("BASE_URL"),
        CSRF_ENABLED=True,
        # The default questions are loaded once on a new database; set SEED_DEFAULT_QUESTIONS=0 to skip.
        SEED_DEFAULT_QUESTIONS=os.environ.get("SEED_DEFAULT_QUESTIONS", "1") != "0",
        # Set SESSION_COOKIE_SECURE=1 when served over https (required in production, NFR-003).
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAIL_SERVER=os.environ.get("MAIL_SERVER"),
        MAIL_PORT=int(os.environ.get("MAIL_PORT", "25")),
        MAIL_USERNAME=os.environ.get("MAIL_USERNAME"),
        MAIL_PASSWORD=os.environ.get("MAIL_PASSWORD"),
        MAIL_USE_TLS=os.environ.get("MAIL_USE_TLS") == "1",
        MAIL_FROM=os.environ.get("MAIL_FROM", "exam@localhost"),
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _secret_key(app.instance_path)

    app.extensions["outbox"] = []
    db.init_app(app)
    seed.seed_default_questions(app)
    cli.register(app)

    app.before_request(auth.load_user)
    app.before_request(security.check_csrf)
    app.jinja_env.globals["csrf_token"] = security.csrf_token

    @app.context_processor
    def inject_user():
        user = getattr(g, "user", None)
        links = [("Home", "home")]
        candidates = [
            ("Questions", "questions.question_list"),
            ("Invites", "invites.invite_list"),
            ("Results", "results.overview"),
        ]
        if user and user["role"] == "administrator":
            candidates.append(("Examiners", "accounts.examiner_list"))
        links += [(label, endpoint) for label, endpoint in candidates if endpoint in app.view_functions]
        return {"user": user, "nav_links": links}

    @app.after_request
    def no_store_for_examiner_pages(response):
        if getattr(g, "user", None) is not None:
            response.headers["Cache-Control"] = "no-store"  # back button must not reveal examiner data
        if app.config["SESSION_COOKIE_SECURE"]:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

    app.register_blueprint(auth.bp)
    app.register_blueprint(accounts.bp)
    app.register_blueprint(questions.bp)
    app.register_blueprint(invites.bp)
    app.register_blueprint(results.bp)
    app.register_blueprint(exam.bp)

    @app.get("/")
    @auth.examiner_required
    def home():
        return render_template("home.html")

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", title="Access denied", message="You do not have access to this page."), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", title="Not found", message="This page does not exist."), 404

    @app.errorhandler(400)
    def bad_request(error):
        message = getattr(error, "description", None) or "The request could not be processed."
        return render_template("error.html", title="Something went wrong", message=message), 400

    return app
