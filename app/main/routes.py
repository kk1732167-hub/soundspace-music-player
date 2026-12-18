from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

from app.auth.routes import login_required, role_required
from app.database import get_db


main_bp = Blueprint("main", __name__)
AUDIO_EXTENSIONS = {"mp3", "wav", "ogg", "m4a", "aac", "flac"}
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
CATEGORIES = {"song", "podcast", "audiobook"}


def _creator_track(track_id):
    track = get_db().execute(
        "SELECT * FROM tracks WHERE id = ? AND owner_id = ?",
        (track_id, session["user_id"]),
    ).fetchone()
    if track is None:
        abort(404)
    return track


def _remove_audio_file(audio_path):
    if not audio_path:
        return
    audio_folder = (Path(current_app.static_folder) / "audio").resolve()
    candidate = (Path(current_app.static_folder) / audio_path).resolve()
    try:
        candidate.relative_to(audio_folder)
    except ValueError:
        return
    if candidate.is_file():
        candidate.unlink()


def _remove_cover_file(cover_path):
    if not cover_path:
        return
    cover_folder = (Path(current_app.static_folder) / "covers").resolve()
    candidate = (Path(current_app.static_folder) / cover_path).resolve()
    try:
        candidate.relative_to(cover_folder)
    except ValueError:
        return
    if candidate.is_file():
        candidate.unlink()


@main_bp.route("/")
def index():
    if session.get("user_id"):
        role = session.get("selected_role", "listener")
        return redirect(url_for(f"main.{role}_dashboard" if role in {"admin", "creator"} else "main.dashboard"))
    return render_template("main/home.html")


@main_bp.route("/dashboard")
@login_required
@role_required("listener")
def dashboard():
    db = get_db()
    tracks = db.execute("SELECT * FROM tracks WHERE is_approved = 1 ORDER BY title").fetchall()
    favorites = {row["track_id"] for row in db.execute(
        "SELECT track_id FROM favorites WHERE user_id = ?", (session["user_id"],)
    )}
    playlists = db.execute(
        "SELECT p.*, COUNT(pt.track_id) AS track_count FROM playlists p "
        "LEFT JOIN playlist_tracks pt ON pt.playlist_id = p.id "
        "WHERE p.user_id = ? GROUP BY p.id ORDER BY p.created_at DESC",
        (session["user_id"],),
    ).fetchall()
    return render_template("main/dashboard.html", tracks=tracks, favorites=favorites, playlists=playlists)


@main_bp.route("/creator/dashboard")
@login_required
@role_required("creator")
def creator_dashboard():
    db = get_db()
    tracks = db.execute(
        "SELECT * FROM tracks WHERE owner_id = ? ORDER BY created_at DESC", (session["user_id"],)
    ).fetchall()
    total_plays = sum(track["play_count"] for track in tracks)
    return render_template("main/creator_dashboard.html", tracks=tracks, total_plays=total_plays)


@main_bp.route("/creator/tracks", methods=("POST",))
@login_required
@role_required("creator")
def create_track():
    title = request.form.get("title", "").strip()
    artist = request.form.get("artist", "").strip()
    category = request.form.get("category", "song").lower()
    audio = request.files.get("audio")
    cover = request.files.get("cover")
    filename = secure_filename(audio.filename) if audio and audio.filename else ""
    extension = Path(filename).suffix.lower().lstrip(".")
    if not title or not artist or category not in CATEGORIES or extension not in AUDIO_EXTENSIONS:
        flash("Enter a title and artist, choose a category, and upload a supported audio file.")
        return redirect(url_for("main.creator_dashboard"))

    cover_filename = secure_filename(cover.filename) if cover and cover.filename else ""
    cover_extension = Path(cover_filename).suffix.lower().lstrip(".")
    if cover_filename and cover_extension not in IMAGE_EXTENSIONS:
        flash("Cover image must be JPG, PNG, or WebP.")
        return redirect(url_for("main.creator_dashboard"))

    stored_name = f"{uuid4().hex}_{filename}"
    audio_folder = Path(current_app.static_folder) / "audio"
    audio_folder.mkdir(parents=True, exist_ok=True)
    audio.save(audio_folder / stored_name)
    cover_path = ""
    if cover_filename:
        stored_cover = f"{uuid4().hex}_{cover_filename}"
        cover_folder = Path(current_app.static_folder) / "covers"
        cover_folder.mkdir(parents=True, exist_ok=True)
        cover.save(cover_folder / stored_cover)
        cover_path = f"covers/{stored_cover}"
    get_db().execute(
        "INSERT INTO tracks (owner_id, title, artist, audio_path, cover_path, category, is_approved, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, 0, CURRENT_TIMESTAMP)",
        (session["user_id"], title, artist, f"audio/{stored_name}", cover_path, category),
    )
    get_db().commit()
    flash("Track uploaded and sent to admin review.")
    return redirect(url_for("main.creator_dashboard"))


@main_bp.route("/creator/tracks/<int:track_id>/edit", methods=("POST",))
@login_required
@role_required("creator")
def edit_track(track_id):
    _creator_track(track_id)
    title = request.form.get("title", "").strip()
    artist = request.form.get("artist", "").strip()
    category = request.form.get("category", "song").lower()
    if not title or not artist or category not in CATEGORIES:
        flash("Track title, artist, or category is invalid.")
    else:
        get_db().execute(
            "UPDATE tracks SET title = ?, artist = ?, category = ?, is_approved = 0 WHERE id = ? AND owner_id = ?",
            (title, artist, category, track_id, session["user_id"]),
        )
        get_db().commit()
        flash("Track details updated.")
    return redirect(url_for("main.creator_dashboard"))


@main_bp.route("/creator/tracks/<int:track_id>/delete", methods=("POST",))
@login_required
@role_required("creator")
def delete_track(track_id):
    track = _creator_track(track_id)
    get_db().execute("DELETE FROM tracks WHERE id = ? AND owner_id = ?", (track_id, session["user_id"]))
    get_db().commit()
    _remove_audio_file(track["audio_path"])
    _remove_cover_file(track["cover_path"])
    flash("Track removed from your catalog.")
    return redirect(url_for("main.creator_dashboard"))


@main_bp.route("/tracks/<int:track_id>/play", methods=("POST",))
@login_required
def record_play(track_id):
    cursor = get_db().execute(
        "UPDATE tracks SET play_count = play_count + 1 WHERE id = ? AND is_approved = 1", (track_id,)
    )
    get_db().commit()
    if cursor.rowcount == 0:
        abort(404)
    return jsonify(ok=True)


@main_bp.route("/tracks/<int:track_id>/favorite", methods=("POST",))
@login_required
@role_required("listener")
def toggle_favorite(track_id):
    db = get_db()
    if db.execute("SELECT id FROM tracks WHERE id = ? AND is_approved = 1", (track_id,)).fetchone() is None:
        abort(404)
    favorite = db.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND track_id = ?", (session["user_id"], track_id)
    ).fetchone()
    if favorite:
        db.execute("DELETE FROM favorites WHERE user_id = ? AND track_id = ?", (session["user_id"], track_id))
        flash("Removed from liked songs.")
    else:
        db.execute("INSERT INTO favorites (user_id, track_id) VALUES (?, ?)", (session["user_id"], track_id))
        flash("Added to liked songs.")
    db.commit()
    return redirect(url_for("main.dashboard"))


@main_bp.route("/playlists", methods=("POST",))
@login_required
@role_required("listener")
def create_playlist():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Enter a name for your playlist.")
    else:
        get_db().execute("INSERT INTO playlists (user_id, name) VALUES (?, ?)", (session["user_id"], name[:80]))
        get_db().commit()
        flash("Playlist created.")
    return redirect(url_for("main.dashboard", _anchor="playlists"))


@main_bp.route("/playlists/add-track", methods=("POST",))
@login_required
@role_required("listener")
def add_to_playlist():
    db = get_db()
    playlist_id = request.form.get("playlist_id", type=int)
    playlist = db.execute(
        "SELECT id FROM playlists WHERE id = ? AND user_id = ?", (playlist_id, session["user_id"])
    ).fetchone()
    track_id = request.form.get("track_id", type=int)
    track = db.execute("SELECT id FROM tracks WHERE id = ? AND is_approved = 1", (track_id,)).fetchone()
    if playlist is None or track is None:
        abort(404)
    db.execute(
        "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id) VALUES (?, ?)", (playlist_id, track_id)
    )
    db.commit()
    flash("Added to playlist.")
    return redirect(url_for("main.dashboard", _anchor="library"))


@main_bp.route("/playlists/<int:playlist_id>")
@login_required
@role_required("listener")
def view_playlist(playlist_id):
    db = get_db()
    playlist = db.execute(
        "SELECT * FROM playlists WHERE id = ? AND user_id = ?", (playlist_id, session["user_id"])
    ).fetchone()
    if playlist is None:
        abort(404)
    tracks = db.execute(
        "SELECT tracks.* FROM playlist_tracks JOIN tracks ON tracks.id = playlist_tracks.track_id "
        "WHERE playlist_tracks.playlist_id = ? AND tracks.is_approved = 1 "
        "ORDER BY playlist_tracks.position, tracks.title",
        (playlist_id,),
    ).fetchall()
    return render_template("main/playlist.html", playlist=playlist, tracks=tracks)


@main_bp.route("/playlists/<int:playlist_id>/delete", methods=("POST",))
@login_required
@role_required("listener")
def delete_playlist(playlist_id):
    get_db().execute("DELETE FROM playlists WHERE id = ? AND user_id = ?", (playlist_id, session["user_id"]))
    get_db().commit()
    flash("Playlist deleted.")
    return redirect(url_for("main.dashboard", _anchor="playlists"))


@main_bp.route("/tracks/<int:track_id>/report", methods=("POST",))
@login_required
@role_required("listener")
def report_track(track_id):
    allowed_reasons = {"copyright concern", "inappropriate content", "incorrect information"}
    reason = request.form.get("reason", "").strip()
    track = get_db().execute("SELECT id FROM tracks WHERE id = ? AND is_approved = 1", (track_id,)).fetchone()
    if reason not in allowed_reasons or track is None:
        flash("Choose a reason before reporting a track.")
    else:
        get_db().execute(
            "INSERT INTO reports (reporter_id, track_id, reason) "
            "SELECT ?, id, ? FROM tracks WHERE id = ? AND is_approved = 1",
            (session["user_id"], reason[:300], track_id),
        )
        get_db().commit()
        flash("Report sent to the admin team.")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/admin/dashboard")
@login_required
@role_required("admin")
def admin_dashboard():
    db = get_db()
    users = db.execute("SELECT id, username, email, role, is_active, created_at FROM users ORDER BY created_at DESC").fetchall()
    tracks = db.execute(
        "SELECT tracks.*, users.username AS creator_name FROM tracks "
        "LEFT JOIN users ON users.id = tracks.owner_id ORDER BY tracks.created_at DESC"
    ).fetchall()
    reports = db.execute(
        "SELECT reports.*, tracks.title AS track_title, users.username AS reporter_name "
        "FROM reports JOIN tracks ON tracks.id = reports.track_id "
        "JOIN users ON users.id = reports.reporter_id WHERE reports.status = 'open' "
        "ORDER BY reports.created_at DESC"
    ).fetchall()
    counts = {
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "creators": db.execute("SELECT COUNT(*) FROM users WHERE role = 'creator'").fetchone()[0],
        "tracks": db.execute("SELECT COUNT(*) FROM tracks").fetchone()[0],
        "pending": db.execute("SELECT COUNT(*) FROM tracks WHERE is_approved = 0").fetchone()[0],
    }
    return render_template("main/admin_dashboard.html", users=users, tracks=tracks, reports=reports, counts=counts)


@main_bp.route("/admin/tracks/<int:track_id>/review", methods=("POST",))
@login_required
@role_required("admin")
def review_track(track_id):
    approved = request.form.get("approved") == "1"
    get_db().execute("UPDATE tracks SET is_approved = ? WHERE id = ?", (int(approved), track_id))
    get_db().commit()
    flash("Track review saved.")
    return redirect(url_for("main.admin_dashboard"))


@main_bp.route("/admin/tracks/<int:track_id>/delete", methods=("POST",))
@login_required
@role_required("admin")
def admin_delete_track(track_id):
    track = get_db().execute("SELECT audio_path, cover_path FROM tracks WHERE id = ?", (track_id,)).fetchone()
    if track is not None:
        _remove_audio_file(track["audio_path"])
        _remove_cover_file(track["cover_path"])
    get_db().execute("DELETE FROM tracks WHERE id = ?", (track_id,))
    get_db().commit()
    flash("Track deleted.")
    return redirect(url_for("main.admin_dashboard"))


@main_bp.route("/admin/users/<int:user_id>/toggle", methods=("POST",))
@login_required
@role_required("admin")
def toggle_user(user_id):
    if user_id == session["user_id"]:
        flash("You cannot deactivate your own admin account.")
    else:
        get_db().execute("UPDATE users SET is_active = 1 - is_active WHERE id = ?", (user_id,))
        get_db().commit()
        flash("Account status updated.")
    return redirect(url_for("main.admin_dashboard"))


@main_bp.route("/admin/reports/<int:report_id>/resolve", methods=("POST",))
@login_required
@role_required("admin")
def resolve_report(report_id):
    get_db().execute("UPDATE reports SET status = 'resolved' WHERE id = ?", (report_id,))
    get_db().commit()
    flash("Report marked resolved.")
    return redirect(url_for("main.admin_dashboard"))

