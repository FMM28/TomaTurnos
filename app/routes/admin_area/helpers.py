"""Utilidades compartidas por las rutas de admin_area."""
from flask import redirect, request

from app.auth.decorators import current_user
from app.extensions import socketio
from app.services.tramite_service import TramiteService
from app.services.turno_service import TurnoService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService


def es_de_mi_area(area_id):
    return area_id is not None and area_id == current_user.area_id


def get_usuario_del_area(id_usuario):
    """Devuelve el usuario solo si existe y pertenece al área del administrador."""
    usuario = UserService.get_user_by_id(id_usuario)
    return usuario if usuario and es_de_mi_area(usuario.area_id) else None


def get_tramite_del_area(id_tramite):
    """Devuelve el trámite solo si existe y pertenece al área del administrador."""
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    return tramite if tramite and es_de_mi_area(tramite.id_area) else None


def get_ventanilla_del_area(id_ventanilla):
    """Devuelve la ventanilla solo si existe y pertenece al área del administrador."""
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    return ventanilla if ventanilla and es_de_mi_area(ventanilla.id_area) else None


def redirect_next(default_url):
    """Redirige al campo "next" del formulario si es una ruta local; si no, a default_url."""
    destino = request.form.get("next", "")
    es_local = (
        destino.startswith("/")
        and not destino.startswith("//")
        and "\\" not in destino
        and destino.isprintable()
    )
    return redirect(destino if es_local else default_url)


def notificar_cola_actualizada():
    """Avisa a los clientes conectados que la cola de turnos cambió."""
    socketio.emit("turnos_en_espera", TurnoService.get_turnos_en_espera())
    socketio.emit("cola_actualizada")
