"""Rutas de /admin/suplentes.
"""

from flask import Blueprint, flash, redirect, url_for

from app.services.suplente_service import SuplenteService

suplentes_bp = Blueprint("suplentes", __name__, url_prefix="/suplentes")


@suplentes_bp.post("/<int:id_suplente>/eliminar")
def eliminar(id_suplente):
    suplente = SuplenteService.get_suplente_by_id(id_suplente)
    if not suplente:
        flash("Suplente no encontrado", "error")
        return redirect(url_for("admin.users.listar"))

    id_usuario = suplente.id_usuario

    if error := SuplenteService.delete_suplente(id_suplente):
        flash(error, "danger")
    else:
        flash("Suplente desasignado", "success")

    return redirect(url_for("admin.users.suplentes", id_usuario=id_usuario))
