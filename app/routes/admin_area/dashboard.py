from flask import render_template
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.atencion_service import AtencionService
from app.services.ticket_tramite_service import TicketTramiteService
from app.services.tramite_service import TramiteService
from app.services.user_service import UserService

from . import admin_area_bp


@admin_area_bp.route("/")
@login_required
@role_required("admin_area")
def dashboard():
    resumen_tramites = []

    for tramite in TramiteService.get_tramites_by_area(current_user.area_id):
        tickets_espera = TicketTramiteService.get_tickets_en_espera_por_tramite(tramite.id_tramite)
        atenciones_activas = AtencionService.get_atenciones_activas_por_tramite(tramite.id_tramite)

        resumen_tramites.append({
            "tramite": tramite,
            "en_espera": len(tickets_espera),
            "atendiendo": len(atenciones_activas),
            "tickets_espera": tickets_espera,
        })

    resumen_tramites.sort(key=lambda item: item["en_espera"], reverse=True)

    return render_template("admin_area/dashboard.html", resumen_tramites=resumen_tramites)


@admin_area_bp.route("/monitoreo_usuarios")
@login_required
@role_required("admin_area")
def monitoreo_usuarios():
    usuarios_info = [
        {
            "usuario": usuario,
            "atencion_activa": AtencionService.get_atencion_activa_por_usuario(usuario.id_usuario),
        }
        for usuario in UserService.get_usuarios_by_area(current_user.area_id)
    ]

    return render_template("admin_area/monitoreo_usuarios.html", usuarios_info=usuarios_info)
