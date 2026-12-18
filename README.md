# SoundSpace music player

A Flask music player for listeners, creators, and admins, using Jinja templates, SQLite, and Flask-SQLAlchemy.

## Run on Windows

Open PowerShell in this folder:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:5000. The app initializes SQLAlchemy and calls `db.create_all()` at startup. The model classes in `app/models.py` define the tables; SQLite stores them in `instance/music_player.sqlite3`.

## Create an admin

```powershell
python create_admin.py
```

Or use `flask --app app create-admin`. The password is entered at the prompt and stored as a hash. Sign in at http://127.0.0.1:5000/auth/admin.

## Project layout

- `app/__init__.py`: Flask app setup, SQLAlchemy initialization, route registration, and table creation
- `app/models.py`: SQLAlchemy models for users, tracks, playlists, favorites, and reports
- `app/routes.py`: registers the authentication and music route groups
- `app/auth/` and `app/main/`: route implementations
- root `models.py` and `routes.py`: import entry points matching the reference layout
- `config.py`, `main.py`, `create_admin.py`: settings, app launcher, and admin creation
- `instance/`: generated SQLite database
- `static/` and `templates/`: browser assets and Jinja pages

No `schema.sql` is used.
