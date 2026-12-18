from flask import Flask
from config import Config
from app.models import db
from app.database import init_app
from app.routes import register_routes

def create_app(config_class=Config):
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_object(config_class)
    db.init_app(app)
    init_app(app)
    register_routes(app)
    with app.app_context():
        db.create_all()
    return app

app = create_app()
