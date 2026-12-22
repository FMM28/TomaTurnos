from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from app.auth.decorators import role_required
from app.services.atencion_service import AtencionService
from app.services.ticket_tramite_service import TicketTramiteService

from .utils import get_atencion_activa, notificar_cambio_turnos, volver_al_dashboard

MOTIVOS_CANCELACION = {
    "trabajador_no_acudio": "El trabajador no acudió al llamado",
    "error_registro": "Error de registro",
}

atencion_bp = Blueprint("atencion", __name__)


def _get_ticket_tramite_del_formulario():
    """Devuelve (ticket_tramite, error) a partir del campo id_ticket_tramite."""
    id_ticket_tramite = request.form.get("id_ticket_tramite", type=int)
    if not id_ticket_tramite:
        return None, "No se pudo identificar el trámite"

    ticket_tramite = TicketTramiteService.get_by_id(id_ticket_tramite)
    if not ticket_tramite:
        return None, "Trámite no encontrado"

    return ticket_tramite, None


@atencion_bp.post("/finalizar")
@login_required
@role_required("ventanilla")
def finalizar():
    atencion = get_atencion_activa()
    if not atencion:
        return volver_al_dashboard("No hay turno activo para finalizar", "warning")

    AtencionService.finalizar_atencion(atencion, request.form.get("descripcion"))

    siguiente, error = TicketTramiteService.get_siguiente_espera(
        atencion.ticket_tramite
    )

    if (
        siguiente
        and not error
        and TicketTramiteService.usuario_puede_atender(
            siguiente, current_user.id_usuario
        )
    ):

        return render_template(
            "ventanilla/siguiente_tramite.html",
            siguiente_tramite=siguiente,
            usuario=current_user,
        )

    notificar_cambio_turnos()
    return volver_al_dashboard("Turno finalizado", "success")


@atencion_bp.post("/atender-siguiente")
@login_required
@role_required("ventanilla")
def atender_siguiente():
    """Atiende el siguiente trámite del mismo ticket sin volver a llamarlo."""
    if get_atencion_activa():
        return volver_al_dashboard("Ya tienes un turno en curso", "warning")

    ticket_tramite, error = _get_ticket_tramite_del_formulario()
    if error:
        return volver_al_dashboard(error, "error")

    if not TicketTramiteService.usuario_puede_atender(
        ticket_tramite, current_user.id_usuario
    ):
        return volver_al_dashboard(
            "No tienes permisos para atender este trámite", "error"
        )

    _, error = AtencionService.iniciar_atencion(
        ticket_tramite=ticket_tramite,
        id_usuario=current_user.id_usuario,
    )
    if error:
        return volver_al_dashboard(f"Error al iniciar la atención: {error}", "error")

    notificar_cambio_turnos()
    return volver_al_dashboard(
        "Atendiendo siguiente trámite del mismo ticket", "success"
    )


@atencion_bp.post("/dejar-en-espera")
@login_required
@role_required("ventanilla")
def dejar_en_espera():
    """Deja el siguiente trámite en espera para que lo llame quien lo tome."""
    _, error = _get_ticket_tramite_del_formulario()
    if error:
        return volver_al_dashboard(error, "error")

    # No cambia el trámite, igual que en el código original; solo avisa.
    notificar_cambio_turnos()
    return volver_al_dashboard(
        "Trámite finalizado. El siguiente quedó en espera", "success"
    )


@atencion_bp.post("/ventanilla/cancelar")
@login_required
@role_required("ventanilla")
def cancelar():
    atencion = get_atencion_activa()
    if not atencion:
        return volver_al_dashboard("No hay turno activo para cancelar", "warning")

    motivo = request.form.get("motivo_cancelacion")
    if motivo == "otro":
        descripcion = request.form.get("motivo_otro")
    else:
        descripcion = MOTIVOS_CANCELACION.get(motivo)

    AtencionService.cancelar_atencion(atencion, descripcion)
    TicketTramiteService.get_siguiente_espera(atencion.ticket_tramite)

    notificar_cambio_turnos()
    return volver_al_dashboard("Trámite cancelado correctamente", "warning")
