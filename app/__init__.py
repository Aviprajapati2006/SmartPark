import os
from flask import Flask, jsonify
from app.config import CONFIG_MAP
from app.extensions import db


def create_app(config_name: str | None = None) -> Flask:
    env = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    db.init_app(app)

    with app.app_context():
        from app.models import parking  # noqa: F401
        db.create_all()

    @app.get("/health")
    def health():
        return jsonify({"status": "healthy", "app": "SmartPark"})

    return app
