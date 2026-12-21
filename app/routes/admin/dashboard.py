from flask import render_template

from app.services.area_service import AreaService
from app.services.ticket_service import TicketService
from app.services.ticket_tramite_service import TicketTramiteService

ESTADOS_ESPERA = ["espera"]
ESTADOS_ATENDIENDO = ["atendiendo", "llamado"]


def dashboard():
    info_areas = {
        area: {
            "espera": len(
                TicketTramiteService.get_tickets_by_estados_and_area(ESTADOS_ESPERA, area.id_area)
            ),
            "atendiendo": len(
                TicketTramiteService.get_tickets_by_estados_and_area(ESTADOS_ATENDIENDO, area.id_area)
            ),
        }
        for area in AreaService.get_all_areas()
    }
    info_general = {
        "tickets_activos": len(TicketService.get_tickets_by_estado("activo")),
        "tickets_espera": len(TicketTramiteService.get_tickets_by_estados(ESTADOS_ESPERA)),
        "tickets_atendiendo": len(TicketTramiteService.get_tickets_by_estados(ESTADOS_ATENDIENDO)),
        "tickets_atendidos_hoy": len(TicketService.get_tickets_atendidos_hoy()),
    }
    return render_template(
        "admin/dashboard.html",
        info_areas=info_areas,
        info_general=info_general,
    )
