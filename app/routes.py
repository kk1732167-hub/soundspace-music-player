"""Register the authentication and music feature route groups."""
def register_routes(app):
    from app.auth.routes import auth_bp
    from app.main.routes import main_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")

from app.routes import register_routes
__all__ = ["register_routes"]

