"""Blueprint del administrador de área.
"""
from flask import Blueprint

from .asignacion import asignacion_bp
from .estadisticas import estadisticas_bp
from .suplentes import suplentes_bp
from .tickets import tickets_bp
from .tramites import tramites_bp
from .users import users_bp
from .ventanillas import ventanillas_bp

admin_area_bp = Blueprint("admin_area", __name__, url_prefix="/admin_area")

admin_area_bp.register_blueprint(asignacion_bp)
admin_area_bp.register_blueprint(estadisticas_bp)
admin_area_bp.register_blueprint(suplentes_bp)
admin_area_bp.register_blueprint(tickets_bp)
admin_area_bp.register_blueprint(tramites_bp)
admin_area_bp.register_blueprint(users_bp)
admin_area_bp.register_blueprint(ventanillas_bp)


from . import dashboard  # noqa: E402,F401
