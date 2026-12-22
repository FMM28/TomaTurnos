from flask import Blueprint, request
from flask_login import login_required

from app.auth.decorators import role_required

from .anuncios import anuncios_bp
from .areas import areas_bp
from .dashboard import dashboard
from .estadisticas import estadisticas_bp
from .respaldos import respaldos_bp
from .suplentes import suplentes_bp
from .temas import temas_bp
from .tramites import tramites_bp
from .users import users_bp
from .ventanillas import ventanillas_bp

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@login_required
@role_required("admin")
def _verificar_admin():
    return None


@admin_bp.before_request
def requerir_admin():
    """Protege todas las rutas de /admin, incluidas las de los blueprints hijos."""
    if request.method != "OPTIONS":
        return _verificar_admin()


admin_bp.add_url_rule("/", view_func=dashboard)

for blueprint in (
    users_bp,
    areas_bp,
    tramites_bp,
    ventanillas_bp,
    suplentes_bp,
    anuncios_bp,
    respaldos_bp,
    estadisticas_bp,
    temas_bp,
):
    admin_bp.register_blueprint(blueprint)
