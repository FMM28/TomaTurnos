from flask import Blueprint, render_template
from flask_login import current_user, login_required

from app.auth.decorators import role_required
from app.services.atencion_service import AtencionService
from app.services.ticket_tramite_service import TicketTramiteService

from .utils import get_atencion_activa

dashboard_bp = Blueprint("dashboard", __name__)


def _formatear_hora(hora):
    return hora.strftime("%H:%M") if hora else None


def _serializar_atencion(atencion):
    return {
        "turno": atencion.ticket_tramite.ticket.turno,
        "tramite": atencion.tramite.name,
        "hora_inicio": _formatear_hora(atencion.hora_inicio),
        "hora_fin": _formatear_hora(atencion.hora_fin),
        "estado": atencion.estado,
    }


@dashboard_bp.get("/")
@login_required
@role_required("ventanilla")
def index():
    historial = AtencionService.get_atenciones_by_user(current_user.id_usuario)

    return render_template(
        "ventanilla/dashboard.html",
        turnos_en_espera=TicketTramiteService.get_cola_para_usuario(
            current_user.id_usuario
        ),
        turno_actual=get_atencion_activa(),
        usuario=current_user,
        historial_atencion={
            "turnos": [_serializar_atencion(atencion) for atencion in historial]
        },
    )


@dashboard_bp.get("/cola")
@login_required
@role_required("ventanilla")
def cola():
    turnos = TicketTramiteService.get_cola_para_usuario(current_user.id_usuario)

    return {
        "total": len(turnos),
        "cola": [
            {
                "ticket": tt.ticket.turno,
                "tramite": tt.tramite.name,
                "id_ticket_tramite": tt.id_ticket_tramite,
                "estado": tt.estado,
            }
            for tt in turnos
        ],
    }
