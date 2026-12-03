import os
from flask import Flask, jsonify
from app.config import CONFIG_MAP
from app.extensions import db


def create_app(config_name: str | None = None) -> Flask:
    env = config_name or os.getenv("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    db.init_app(app)

    from app.routes.auth import auth_bp, ensure_default_admin
    from app.routes.web import web_bp
    from app.routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp)

    with app.app_context():
        from app.models import parking  # noqa: F401
        from app.services.billing_service import ensure_default_tariffs

        db.create_all()
        ensure_default_admin()
        ensure_default_tariffs()

    @app.get("/health")
    def health():
        return jsonify({"status": "healthy", "app": "SmartPark"})

    return app
