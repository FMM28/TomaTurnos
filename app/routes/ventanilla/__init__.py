from flask import Blueprint

from .atencion import atencion_bp
from .dashboard import dashboard_bp
from .llamar import llamar_bp
from .reasignar import reasignar_bp

ventanilla_bp = Blueprint("ventanilla", __name__, url_prefix="/ventanilla")

ventanilla_bp.register_blueprint(dashboard_bp)
ventanilla_bp.register_blueprint(llamar_bp)
ventanilla_bp.register_blueprint(atencion_bp)
ventanilla_bp.register_blueprint(reasignar_bp)


ventanilla_bp.add_url_rule("/", endpoint="dashboard", build_only=True)
