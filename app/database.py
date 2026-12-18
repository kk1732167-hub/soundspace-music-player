from flask import current_app, g
import click
import sqlite3
from werkzeug.security import generate_password_hash
from app.models import db

def get_db():
    if "db" not in g:
        current_app.config["DATABASE"].parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()

def init_db():
    db.create_all()

@click.command("init-db")
def init_db_command():
    db.create_all()
    click.echo("Initialized the music player database.")

@click.command("create-admin")
@click.option("--email", prompt=True)
@click.option("--username", prompt="Admin name", default="Admin")
@click.password_option(confirmation_prompt=True)
def create_admin_command(email, username, password):
    connection = get_db()
    email, username = email.strip().lower(), username.strip()
    existing = connection.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    hashed = generate_password_hash(password)
    if existing:
        connection.execute("UPDATE users SET username=?, password_hash=?, role='admin', is_active=1 WHERE id=?", (username, hashed, existing["id"]))
    else:
        connection.execute("INSERT INTO users (username,email,password_hash,role) VALUES (?,?,?,'admin')", (username,email,hashed))
    connection.commit()
    click.echo(f"Admin account ready for {email}.")

def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
