from __future__ import annotations

from backend.routes.analysis import analysis_bp
from backend.routes.challenges import challenges_bp
from backend.routes.export import export_bp
from backend.routes.session import session_bp


def register_blueprints(app) -> None:
    app.register_blueprint(analysis_bp)
    app.register_blueprint(session_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(challenges_bp)
