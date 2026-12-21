from datetime import datetime, timedelta

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from app.services.area_service import AreaService
from app.services.report_service import ReportService

estadisticas_bp = Blueprint("estadisticas", __name__, url_prefix="/estadisticas")

MIMETYPE_EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MIMETYPE_PDF = "application/pdf"


def get_default_date_range():
    """Retorna el rango de fechas por defecto (lunes de esta semana - hoy)"""
    hoy = datetime.now().date()
    lunes = hoy - timedelta(days=hoy.weekday())
    return lunes, hoy


def parse_date_range(fecha_inicio_str, fecha_fin_str):
    """Retorna (fecha_inicio, fecha_fin, error)"""
    if not fecha_inicio_str or not fecha_fin_str:
        return *get_default_date_range(), None

    try:
        fecha_inicio = datetime.strptime(fecha_inicio_str, "%Y-%m-%d").date()
        fecha_fin = datetime.strptime(fecha_fin_str, "%Y-%m-%d").date()
    except ValueError:
        return None, None, "Formato de fecha inválido"

    if fecha_inicio > fecha_fin:
        return None, None, "La fecha de inicio no puede ser mayor a la fecha fin"

    if fecha_fin > datetime.now().date():
        return None, None, "No se pueden seleccionar fechas futuras"

    return fecha_inicio, fecha_fin, None


def parse_metricas(metricas):
    """Convierte las métricas seleccionadas en la configuración del reporte"""
    return {
        "incluir_resumen": "resumen_general" in metricas,
        "incluir_estadisticas_areas": "estadisticas_areas" in metricas,
        "incluir_horas_pico": "horas_pico" in metricas,
        "incluir_horas_pico_semanal": "horas_pico_semanal" in metricas,
    }


def _volver_con_mensaje(mensaje, categoria):
    flash(mensaje, categoria)
    return redirect(url_for("admin.estadisticas.index"))


@estadisticas_bp.get("")
def index():
    """Vista simple de generación de reportes"""
    fecha_inicio, fecha_fin = get_default_date_range()

    return render_template(
        "admin/estadisticas.html",
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        areas=AreaService.get_all_areas(),
    )


@estadisticas_bp.post("/generar")
def generar():
    """Genera y descarga el reporte según los parámetros seleccionados"""
    formato = request.form.get("formato", "excel")
    metricas = request.form.getlist("metricas")
    area_ids = request.form.getlist("area_ids")

    if not metricas:
        return _volver_con_mensaje(
            "Debes seleccionar al menos una métrica para el reporte.", "warning"
        )

    if not area_ids:
        return _volver_con_mensaje(
            "Debes seleccionar al menos un área para el reporte.", "warning"
        )

    fecha_inicio, fecha_fin, error = parse_date_range(
        request.form.get("fecha_inicio"),
        request.form.get("fecha_fin"),
    )
    if error:
        return _volver_con_mensaje(error, "error")

    es_excel = formato == "excel"
    extension = "xlsx" if es_excel else "pdf"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    try:
        reporte = ReportService.generar_reporte_admin_general(
            fecha_inicio=datetime.combine(fecha_inicio, datetime.min.time()),
            fecha_fin=datetime.combine(fecha_fin, datetime.max.time()),
            area_ids=area_ids,
            exportar=formato,
            metricas_config=parse_metricas(metricas),
        )

        return send_file(
            reporte,
            download_name=f"reporte_general_{fecha_inicio}_{fecha_fin}_{timestamp}.{extension}",
            as_attachment=True,
            mimetype=MIMETYPE_EXCEL if es_excel else MIMETYPE_PDF,
        )
    except Exception as e:
        current_app.logger.exception("Error al generar el reporte")
        return _volver_con_mensaje(f"Error al generar el reporte: {e}", "error")
