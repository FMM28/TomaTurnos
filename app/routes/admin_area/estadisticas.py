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
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.report_service import ReportService

estadisticas_bp = Blueprint("estadisticas", __name__, url_prefix="/estadisticas")

METRICAS = {
    "incluir_resumen": "resumen_general",
    "incluir_estadisticas_base": "estadisticas_base",
    "incluir_tiempos": "tiempos_atencion",
    "incluir_estados": "estados_atencion",
    "incluir_descripciones": "descripcion_estados",
    "incluir_horas_pico": "horas_pico",
    "incluir_horas_pico_semanal": "horas_pico_semanal",
    "incluir_top_tramites": "top_tramites",
    "incluir_top_usuarios": "top_usuarios",
    "incluir_tabla_cruzada": "tabla_cruzada",
}

TOTAL_METRICAS_FORMULARIO = 7

MODOS = {"tramites", "usuarios", "ambos"}

FORMATOS = {
    "excel": ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "pdf": ("pdf", "application/pdf"),
}


def _rango_por_defecto():
    """Del lunes de esta semana a hoy"""
    hoy = datetime.now().date()
    return hoy - timedelta(days=hoy.weekday()), hoy


def _parse_rango(fecha_inicio_str, fecha_fin_str):
    """Devuelve (fecha_inicio, fecha_fin, error)"""
    if not fecha_inicio_str or not fecha_fin_str:
        return (*_rango_por_defecto(), None)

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


def _nombre_archivo(fecha_inicio, fecha_fin, total_metricas, extension):
    if total_metricas < TOTAL_METRICAS_FORMULARIO:
        sufijo = f"{total_metricas}metricas"
    else:
        sufijo = "completo"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return (
        f"reporte_{current_user.area.name}_{fecha_inicio}_{fecha_fin}"
        f"_{sufijo}_{timestamp}.{extension}"
    )


@estadisticas_bp.route("")
@login_required
@role_required("admin_area")
def index():
    """Formulario de generación de reportes"""
    if not current_user.area_id:
        flash("No tienes un área asignada. Contacta al administrador.", "error")
        return redirect(url_for("admin_area.dashboard"))

    fecha_inicio, fecha_fin = _rango_por_defecto()

    return render_template(
        "admin_area/estadisticas.html",
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        area=current_user.area,
    )


@estadisticas_bp.route("/generar", methods=["POST"])
@login_required
@role_required("admin_area")
def generar():
    """Genera y descarga el reporte según los parámetros seleccionados"""
    if not current_user.area_id:
        flash("No tienes un área asignada. Contacta al administrador.", "error")
        return redirect(url_for("admin_area.dashboard"))

    modo = request.form.get("modo", "ambos")
    formato = request.form.get("formato", "excel")
    metricas = request.form.getlist("metricas")

    if not metricas:
        flash("Debes seleccionar al menos una métrica para el reporte.", "warning")
        return redirect(url_for("admin_area.estadisticas.index"))

    if modo not in MODOS or formato not in FORMATOS:
        flash("Tipo de análisis o formato no válido.", "error")
        return redirect(url_for("admin_area.estadisticas.index"))

    fecha_inicio, fecha_fin, error = _parse_rango(
        request.form.get("fecha_inicio"),
        request.form.get("fecha_fin"),
    )

    if error:
        flash(error, "error")
        return redirect(url_for("admin_area.estadisticas.index"))

    extension, mimetype = FORMATOS[formato]

    try:
        reporte = ReportService.generar_reporte(
            fecha_inicio=datetime.combine(fecha_inicio, datetime.min.time()),
            fecha_fin=datetime.combine(fecha_fin, datetime.max.time()),
            area_id=current_user.area_id,
            modo=modo,
            exportar=formato,
            metricas_config={opcion: valor in metricas for opcion, valor in METRICAS.items()},
        )

        return send_file(
            reporte,
            download_name=_nombre_archivo(fecha_inicio, fecha_fin, len(metricas), extension),
            as_attachment=True,
            mimetype=mimetype,
        )
    except Exception:
        current_app.logger.exception("Error al generar el reporte de estadísticas")
        flash("Error al generar el reporte. Inténtalo de nuevo.", "error")
        return redirect(url_for("admin_area.estadisticas.index"))
