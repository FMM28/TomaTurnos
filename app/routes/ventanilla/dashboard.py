from flask import Blueprint, render_template
from flask_login import current_user, login_required

from app.auth.decorators import role_required
from app.services.asignacion_service import AsignacionService
from app.services.atencion_service import AtencionService
from app.services.suplente_service import SuplenteService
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


def _nombre_completo(usuario):
    partes = [usuario.nombre, usuario.ap_paterno, usuario.ap_materno]
    return " ".join(p for p in partes if p)


def _nombres_tramites(usuario_id):
    asignaciones = AsignacionService.get_asignaciones_by_usuario(usuario_id)
    return sorted({a.tramite.name for a in asignaciones})


@dashboard_bp.get("/")
@login_required
@role_required("ventanilla")
def index():
    historial = AtencionService.get_atenciones_by_user(current_user.id_usuario)

    # Personas a las que el usuario actual está supliendo
    suplencias = [
        {
            "nombre": _nombre_completo(s.usuario),
            "tramites": _nombres_tramites(s.id_usuario),
        }
        for s in SuplenteService.get_suplencias_de_usuario(current_user.id_usuario)
    ]

    # Personas que están supliendo al usuario actual
    me_suplen = [
        _nombre_completo(s.suplente_usuario)
        for s in SuplenteService.get_suplentes_by_usuario(current_user.id_usuario)
    ]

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
        mis_tramites=_nombres_tramites(current_user.id_usuario),
        suplencias=suplencias,
        me_suplen=me_suplen,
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