from flask import Blueprint, redirect, render_template, url_for
from app.models.parking import TariffRule
from app.routes.auth import login_required

web_bp = Blueprint("web", __name__)


@web_bp.get("/")
def index():
    return redirect(url_for("web.dashboard"))


@web_bp.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", active_page="dashboard")


@web_bp.get("/history")
@login_required
def history():
    return render_template("history.html", active_page="history")


@web_bp.get("/tariffs")
@login_required
def tariffs():
    rules = TariffRule.query.order_by(TariffRule.id.asc()).all()
    return render_template("tariffs.html", active_page="tariffs", rules=rules)
