from flask import Blueprint
from flask_login import current_user, login_required

from app.auth.decorators import role_required
from app.extensions import socketio
from app.services.atencion_service import AtencionService
from app.services.audio_service import AudioService
from app.services.ticket_tramite_service import TicketTramiteService

from .utils import get_atencion_activa, notificar_cambio_turnos, volver_al_dashboard

SEGUNDOS_ENTRE_LLAMADOS = 5

llamar_bp = Blueprint("llamar", __name__)


def _volver_a_anunciar(atencion):
    AtencionService.rellamar(atencion)
    AudioService.anunciar_turno(
        atencion.ticket_tramite.ticket.turno, atencion.ventanilla.name
    )


@llamar_bp.post("/llamar-siguiente")
@login_required
@role_required("ventanilla")
def siguiente():
    if get_atencion_activa():
        return volver_al_dashboard("Ya tienes un turno en curso", "warning")

    ticket_tramite = TicketTramiteService.get_siguiente_para_usuario(
        current_user.id_usuario
    )
    if not ticket_tramite:
        return volver_al_dashboard("No hay turnos esperando", "warning")

    atencion, error = AtencionService.iniciar_atencion(
        ticket_tramite=ticket_tramite,
        id_usuario=current_user.id_usuario,
    )
    if error:
        return volver_al_dashboard(f"Error al llamar el turno: {error}", "error")

    notificar_cambio_turnos()
    socketio.sleep(0.1)  # deja salir los eventos antes de generar el audio
    AudioService.anunciar_turno(
        atencion.ticket_tramite.ticket.turno, atencion.ventanilla.name
    )

    return volver_al_dashboard("Turno llamado", "success")


@llamar_bp.post("/rellamar")
@login_required
@role_required("ventanilla")
def rellamar():
    atencion = get_atencion_activa()
    if not atencion:
        return volver_al_dashboard(
            "No hay turno activo para volver a llamar", "warning"
        )

    transcurrido = AtencionService.tiempo_desde_ultimo_llamado(atencion)
    if transcurrido is not None and transcurrido < SEGUNDOS_ENTRE_LLAMADOS:
        restante = SEGUNDOS_ENTRE_LLAMADOS - int(transcurrido)
        return volver_al_dashboard(
            f"Debes esperar {restante} segundo(s) antes de volver a llamar", "warning"
        )

    _volver_a_anunciar(atencion)
    return volver_al_dashboard("Turno vuelto a llamar", "success")


@llamar_bp.post("/llamar-asignado")
@login_required
@role_required("ventanilla")
def asignado():
    """Llama por primera vez un turno que asignó un administrador."""
    atencion = get_atencion_activa()
    if not atencion:
        return volver_al_dashboard("No hay turno asignado para llamar", "warning")

    _volver_a_anunciar(atencion)
    return volver_al_dashboard("Turno llamado correctamente", "success")
