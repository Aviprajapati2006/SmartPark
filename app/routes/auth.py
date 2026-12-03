from functools import wraps
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from app.extensions import db
from app.models.parking import Admin

auth_bp = Blueprint("auth", __name__)


def ensure_default_admin() -> None:
    """Create the initial admin account from environment variables if none exists."""
    username = current_app.config["ADMIN_USERNAME"]
    password = current_app.config["ADMIN_PASSWORD"]
    if not Admin.query.filter_by(username=username).first():
        admin = Admin(username=username, full_name="Facility Operations Admin")
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "admin_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapped


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "admin_id" in session:
        return redirect(url_for("web.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(username=username).first()

        if admin and admin.check_password(password):
            session["admin_id"] = admin.id
            session["admin_name"] = admin.full_name
            return redirect(url_for("web.dashboard"))

        flash("Invalid admin username or password.", "danger")

    return render_template(
        "login.html",
        demo_username=current_app.config["ADMIN_USERNAME"],
        demo_password=current_app.config["ADMIN_PASSWORD"],
    )


@auth_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
