from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.auth.decorators import role_required
from app.services.area_service import AreaService
from app.services.atencion_service import AtencionService
from app.services.ticket_tramite_service import TicketTramiteService
from app.services.tramite_service import TramiteService

from .utils import get_atencion_activa, notificar_cambio_turnos, volver_al_dashboard

reasignar_bp = Blueprint("reasignar", __name__)


@reasignar_bp.get("/reasignar")
@login_required
@role_required("ventanilla")
def index():
    atencion = get_atencion_activa()
    if not atencion:
        return volver_al_dashboard("No hay turno activo para reasignar", "warning")

    ticket_tramite = TicketTramiteService.get_by_id(atencion.id_ticket_tramite)

    id_area = request.args.get("id_area", type=int)
    area = AreaService.get_area_by_id(id_area) if id_area else None
    if not area:
        area = ticket_tramite.tramite.area

    return render_template(
        "ventanilla/reasignar.html",
        ticket_tramite=ticket_tramite,
        area=area,
        tramites=TramiteService.get_tramites_by_area(area.id_area),
        areas=AreaService.get_all_areas(),
    )


@reasignar_bp.post("/reasignar")
@login_required
@role_required("ventanilla")
def guardar():
    atencion = get_atencion_activa()
    if not atencion:
        return volver_al_dashboard("No hay turno activo para reasignar", "warning")

    id_tramite_nuevo = request.form.get("id_tramite_nuevo", type=int)
    tipo = request.form.get("tipo_reasignacion")

    if not id_tramite_nuevo or tipo not in ("error", "previo"):
        flash("Información incompleta para la reasignación", "warning")
        return redirect(url_for("ventanilla.reasignar.index"))

    if tipo == "error":
        AtencionService.reasignar(
            atencion, "El trabajador seleccionó el trámite incorrecto"
        )
        TicketTramiteService.reasignar(atencion.id_ticket_tramite, id_tramite_nuevo)
    else:
        AtencionService.reasignar(atencion, "Faltó realizar otro trámite previo")
        TicketTramiteService.insertar_tramite_prioritario(
            atencion.id_ticket_tramite, id_tramite_nuevo
        )

    notificar_cambio_turnos()
    return volver_al_dashboard("Ticket reasignado correctamente", "success")
