from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.database import get_db


auth_bp = Blueprint("auth", __name__)


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("auth.login"))
        user = get_db().execute(
            "SELECT role, is_active FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if user is None or not user["is_active"]:
            session.clear()
            flash("Please sign in with an active account.")
            return redirect(url_for("auth.login"))
        session["selected_role"] = user["role"]
        return view(**kwargs)

    return wrapped_view


def role_required(required_role):
    def decorator(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if session.get("selected_role") != required_role:
                return redirect(url_for("main.index"))
            return view(**kwargs)

        return wrapped_view

    return decorator


@auth_bp.route("/signup", methods=("GET", "POST"))
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "listener")
        db = get_db()

        if role not in {"listener", "creator"}:
            role = "listener"
        if not username or not email or len(password) < 8:
            flash("Enter a username and email, and use a password with at least 8 characters.")
        elif db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            flash("That email already has an account. Please log in.")
        else:
            cursor = db.execute(
                "INSERT INTO users (username, email, password_hash, role, is_active, created_at) VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)",
                (username, email, generate_password_hash(password), role),
            )
            db.commit()
            session.clear()
            flash("Account created. Please sign in to continue.")
            return redirect(url_for("auth.login", role=role))
    return render_template("auth/signup.html")


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        requested_role = request.form.get("role", "listener")
        if requested_role not in {"creator", "listener"}:
            requested_role = "listener"
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Email or password was not recognized.")
        elif not user["is_active"]:
            flash("This account is inactive. Contact the site administrator.")
        elif user["role"] != requested_role:
            flash(f"This account is set up as a {user['role']}. Choose the matching option.")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["selected_role"] = user["role"]
            if user["role"] == "creator":
                return redirect(url_for("main.creator_dashboard"))
            return redirect(url_for("main.dashboard"))
    return render_template("auth/login.html")


@auth_bp.route("/admin", methods=("GET", "POST"))
def admin_login():
    """Private admin sign-in; deliberately not linked from the public login UI."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if (
            user is None
            or user["role"] != "admin"
            or not user["is_active"]
            or not check_password_hash(user["password_hash"], password)
        ):
            flash("Admin email or password was not recognized.")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["selected_role"] = "admin"
            return redirect(url_for("main.admin_dashboard"))
    return render_template("auth/admin_login.html")


@auth_bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    return redirect(url_for("main.index"))


