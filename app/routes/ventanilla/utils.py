"""Funciones compartidas por las rutas de ventanilla."""
from flask import flash, redirect, url_for
from flask_login import current_user

from app.extensions import socketio
from app.services.atencion_service import AtencionService
from app.services.turno_service import TurnoService


def get_atencion_activa():
    return AtencionService.get_atencion_activa_por_usuario(current_user.id_usuario)


def volver_al_dashboard(mensaje, categoria):
    flash(mensaje, categoria)
    return redirect(url_for("ventanilla.dashboard.index"))


def notificar_cambio_turnos():
    """Actualiza las pantallas públicas y la cola de todas las ventanillas."""
    socketio.emit("turnos_en_espera", TurnoService.get_turnos_en_espera())
    socketio.emit("turnos_en_llamado", TurnoService.get_turnos_en_llamado())
    socketio.emit("cola_actualizada")
