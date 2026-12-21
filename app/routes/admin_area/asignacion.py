from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.extensions import socketio
from app.services.asignacion_service import AsignacionService
from app.services.atencion_service import AtencionService
from app.services.ticket_tramite_service import TicketTramiteService

from .helpers import (
    es_de_mi_area,
    get_tramite_del_area,
    get_usuario_del_area,
    notificar_cola_actualizada,
)

asignacion_bp = Blueprint("asignacion", __name__)


@asignacion_bp.route("/asignacion-manual/<int:id_tramite>")
@login_required
@role_required("admin_area")
def manual(id_tramite):
    """Vista para asignar manualmente tickets a usuarios"""
    tramite = get_tramite_del_area(id_tramite)

    if not tramite:
        flash("Trámite no encontrado o no pertenece a tu área", "error")
        return redirect(url_for("admin_area.dashboard"))

    tickets_espera = TicketTramiteService.get_tickets_en_espera_por_tramite(id_tramite)
    usuarios_disponibles = AsignacionService.get_usuarios_disponibles_para_tramite(id_tramite)
    usuarios_area = AsignacionService.get_usuarios_disponibles_del_area(
        id_area=current_user.area_id,
        excluir_ids={u.id_usuario for u in usuarios_disponibles},
    )

    return render_template(
        "admin_area/asignacion_manual.html",
        tramite=tramite,
        tickets_espera=tickets_espera,
        usuarios_disponibles=usuarios_disponibles,
        usuarios_area=usuarios_area,
    )


@asignacion_bp.route("/asignar-ticket", methods=["POST"])
@login_required
@role_required("admin_area")
def asignar_ticket():
    """Asigna manualmente un ticket en espera a un usuario del área"""
    id_ticket_tramite = request.form.get("id_ticket_tramite", type=int)
    id_usuario = request.form.get("id_usuario", type=int)

    if not id_ticket_tramite or not id_usuario:
        flash("Datos incompletos", "error")
        return redirect(url_for("admin_area.dashboard"))

    ticket_tramite = TicketTramiteService.get_by_id(id_ticket_tramite)

    if (
        not ticket_tramite
        or ticket_tramite.estado != "espera"
        or not es_de_mi_area(ticket_tramite.tramite.id_area)
    ):
        flash("Ticket no válido o no está en espera", "error")
        return redirect(url_for("admin_area.dashboard"))

    usuario = get_usuario_del_area(id_usuario)

    if not usuario:
        flash("Usuario no válido", "error")
        return redirect(url_for("admin_area.dashboard"))

    url_asignacion = url_for("admin_area.asignacion.manual", id_tramite=ticket_tramite.id_tramite)

    if AtencionService.usuario_tiene_turno_activo(id_usuario):
        flash("El usuario ya tiene un turno activo", "warning")
        return redirect(url_asignacion)

    _, error = AtencionService.iniciar_atencion(
        ticket_tramite=ticket_tramite,
        id_usuario=id_usuario,
    )

    if error:
        flash(error, "error")
        return redirect(url_asignacion)

    socketio.emit(
        "ticket_asignado",
        {
            "turno": ticket_tramite.ticket.turno,
            "tramite": ticket_tramite.tramite.name,
        },
        room=f"usuario_{id_usuario}",
    )
    notificar_cola_actualizada()

    flash(f"Ticket {ticket_tramite.ticket.turno} asignado exitosamente a {usuario.nombre}", "success")
    return redirect(url_for("admin_area.dashboard"))
