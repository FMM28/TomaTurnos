from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.area_service import AreaService
from app.services.ticket_service import TicketService
from app.services.ticket_tramite_service import TicketTramiteService
from app.services.tramite_service import TramiteService

from .helpers import notificar_cola_actualizada

tickets_bp = Blueprint("tickets", __name__, url_prefix="/tickets")

POSICIONES_CON_REFERENCIA = {"antes", "despues"}
POSICIONES_VALIDAS = {"inicio", "final"} | POSICIONES_CON_REFERENCIA


def _contexto_seleccion_tramite():
    """Áreas y trámites para elegir; usa ?id_area= o, si falta o no existe, el área propia."""
    id_area = request.args.get("id_area", type=int)
    area = (AreaService.get_area_by_id(id_area) if id_area else None) or current_user.area

    return {
        "area": area,
        "tramites": TramiteService.get_tramites_by_area(area.id_area) if area else [],
        "areas": AreaService.get_all_areas(),
    }


@tickets_bp.route("")
@login_required
@role_required("admin_area")
def index():
    tickets_tramites = {
        ticket: TicketTramiteService.get_ticket_tramites_by_ticket(ticket.id_ticket)
        for ticket in TicketService.get_tickets_by_estado("activo")
    }
    return render_template("admin_area/tickets.html", tickets_tramites=tickets_tramites)


@tickets_bp.route("/cancelar/<int:id_ticket_tramite>")
@login_required
@role_required("admin_area")
def cancelar_tramite(id_ticket_tramite):
    """Cancela un solo trámite del ticket"""
    ticket_tramite = TicketTramiteService.get_by_id(id_ticket_tramite)

    if ticket_tramite:
        TicketTramiteService.cancelar_ticket_tramite(ticket_tramite.id_ticket_tramite)
        flash("Trámite cancelado exitosamente", "success")
        notificar_cola_actualizada()
    else:
        flash("Error al cancelar ticket tramite", "error")

    return redirect(url_for("admin_area.tickets.index"))


@tickets_bp.route("/cancelar-ticket/<int:id_ticket>")
@login_required
@role_required("admin_area")
def cancelar(id_ticket):
    """Cancela el ticket completo"""
    ticket = TicketService.get_ticket_by_id(id_ticket)

    if ticket:
        TicketService.cancelar_ticket(ticket.id_ticket)
        flash("Ticket cancelado exitosamente", "success")
        notificar_cola_actualizada()
    else:
        flash("Error al cancelar ticket", "error")

    return redirect(url_for("admin_area.tickets.index"))


@tickets_bp.get("/reasignar/<int:id_ticket_tramite>")
@login_required
@role_required("admin_area")
def reasignar(id_ticket_tramite):
    ticket_tramite = TicketTramiteService.get_by_id(id_ticket_tramite)

    if not ticket_tramite:
        flash("Ticket no encontrado", "error")
        return redirect(url_for("admin_area.tickets.index"))

    return render_template(
        "admin_area/reasignar.html",
        ticket=ticket_tramite,
        **_contexto_seleccion_tramite(),
    )


@tickets_bp.post("/reasignar/<int:id_ticket_tramite>")
@login_required
@role_required("admin_area")
def reasignar_post(id_ticket_tramite):
    id_tramite_nuevo = request.form.get("id_tramite_nuevo", type=int)
    tipo = request.form.get("tipo_reasignacion")

    if not id_tramite_nuevo or not tipo:
        flash("Información incompleta para la reasignación", "warning")
        return redirect(url_for("admin_area.tickets.index"))

    if not TicketTramiteService.get_by_id(id_ticket_tramite):
        flash("Ticket no encontrado", "error")
        return redirect(url_for("admin_area.tickets.index"))

    if tipo == "error":
        TicketTramiteService.reasignar(id_ticket_tramite, id_tramite_nuevo)
    elif tipo == "previo":
        TicketTramiteService.insertar_tramite_prioritario(id_ticket_tramite, id_tramite_nuevo)
    else:
        flash("Tipo de reasignación no válido", "error")
        return redirect(url_for("admin_area.tickets.index"))

    notificar_cola_actualizada()
    flash("Ticket reasignado correctamente", "success")
    return redirect(url_for("admin_area.tickets.index"))


@tickets_bp.get("/agregar-tramite/<int:id_ticket>")
@login_required
@role_required("admin_area")
def agregar_tramite(id_ticket):
    ticket = TicketService.get_ticket_by_id(id_ticket)

    if not ticket:
        flash("Ticket no encontrado", "error")
        return redirect(url_for("admin_area.tickets.index"))

    return render_template(
        "admin_area/agregar_tramite.html",
        ticket=ticket,
        **_contexto_seleccion_tramite(),
    )


@tickets_bp.post("/agregar-tramite/<int:id_ticket>")
@login_required
@role_required("admin_area")
def agregar_tramite_post(id_ticket):
    id_tramite = request.form.get("id_tramite", type=int)
    posicion_tipo = request.form.get("posicion_tipo")
    referencia_id = request.form.get("referencia_id", type=int)

    if not id_tramite or posicion_tipo not in POSICIONES_VALIDAS:
        flash("Datos incompletos para agregar trámite.", "error")
        return redirect(url_for("admin_area.tickets.index"))

    if posicion_tipo in POSICIONES_CON_REFERENCIA and not referencia_id:
        flash("Selecciona el trámite de referencia.", "error")
        return redirect(url_for("admin_area.tickets.agregar_tramite", id_ticket=id_ticket))

    try:
        success, error = TicketTramiteService.insertar_tramite_en_ticket(
            ticket_id=id_ticket,
            id_tramite=id_tramite,
            posicion_tipo=posicion_tipo,
            referencia_id=referencia_id,
        )
    except Exception:
        current_app.logger.exception("Error al agregar trámite al ticket %s", id_ticket)
        flash("Error inesperado al agregar el trámite.", "error")
        return redirect(url_for("admin_area.tickets.index"))

    if success:
        notificar_cola_actualizada()
        flash("Trámite agregado correctamente.", "success")
    else:
        flash(error or "No se pudo insertar el trámite.", "error")

    return redirect(url_for("admin_area.tickets.index"))
