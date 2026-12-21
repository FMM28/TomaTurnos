import json
import os
import threading
import time
from uuid import uuid4

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    send_file,
    url_for,
)

from app.services.backup_service import BackupService

respaldos_bp = Blueprint("respaldos", __name__, url_prefix="/respaldos")

backup_progress = {}


def _estado(status, message, error=None):
    return {
        "status": status,
        "message": message,
        "percentage": 0,
        "zip_path": None,
        "error": error,
    }


def _ejecutar_respaldo(app, progreso):
    """Genera el respaldo en un hilo de fondo y va actualizando `progreso`."""

    def actualizar(message, percentage):
        progreso.update(message=message, percentage=percentage, status="procesando")

    with app.app_context():
        try:
            zip_path, error = BackupService.crear_respaldo(progress_callback=actualizar)
        except Exception as e:
            app.logger.exception("Error al generar el respaldo")
            zip_path, error = None, f"Error al generar el respaldo: {e}"

    # `status` se asigna al final: es lo que indica que los demás datos están listos
    if error:
        progreso["error"] = error
        progreso["status"] = "error"
    else:
        progreso["zip_path"] = zip_path
        progreso["status"] = "completado"


@respaldos_bp.get("")
def index():
    return render_template("admin/respaldos.html")


@respaldos_bp.post("/generar")
def generar():
    """Inicia el proceso de respaldo en un hilo separado"""
    session_id = uuid4().hex
    progreso = _estado("iniciando", "Preparando respaldo...")
    backup_progress[session_id] = progreso

    threading.Thread(
        target=_ejecutar_respaldo,
        args=(current_app._get_current_object(), progreso),
        daemon=True,
    ).start()

    return redirect(url_for("admin.respaldos.progreso", session_id=session_id))


@respaldos_bp.get("/progreso/<session_id>")
def progreso(session_id):
    """Página que muestra el progreso del respaldo"""
    return render_template("admin/progreso_respaldo.html", session_id=session_id)


@respaldos_bp.get("/progreso/<session_id>/stream")
def stream(session_id):
    """Envía las actualizaciones de progreso (Server-Sent Events)"""

    def generate():
        while True:
            data = backup_progress.get(session_id)
            if data is None:
                mensaje = "Sesión de respaldo no encontrada"
                data = _estado("error", mensaje, error=mensaje)

            # Copia: el hilo de respaldo puede modificar el original mientras se envía
            data = dict(data)
            yield f"data: {json.dumps(data)}\n\n"

            if data["status"] in ("completado", "error"):
                break

            time.sleep(0.5)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@respaldos_bp.get("/descargar/<session_id>")
def descargar(session_id):
    """Descarga el archivo de respaldo generado"""
    data = backup_progress.get(session_id)

    if data is None:
        flash("Sesión de respaldo no encontrada", "error")
        return redirect(url_for("admin.respaldos.index"))

    if data["status"] != "completado":
        flash("El respaldo aún no ha sido completado", "error")
        return redirect(url_for("admin.respaldos.index"))

    zip_path = data["zip_path"]

    if not zip_path or not os.path.exists(zip_path):
        flash("Archivo de respaldo no encontrado", "error")
        return redirect(url_for("admin.respaldos.index"))

    backup_progress.pop(session_id, None)

    return send_file(
        zip_path,
        as_attachment=True,
        download_name=os.path.basename(zip_path),
        mimetype="application/zip",
    )
