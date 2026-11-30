import os

from flask import Flask

from . import db, questions


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev"),
        DATABASE=os.path.join(app.instance_path, "exam.sqlite"),
        # Placeholder login until spec 007 (examiner login) is implemented.
        DEV_LOGIN=True,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    app.register_blueprint(questions.bp)

    if app.config["DEV_LOGIN"]:
        from . import auth

        app.register_blueprint(auth.dev_bp)

    return app
