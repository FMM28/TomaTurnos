from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.suplente_service import SuplenteService

from .helpers import get_usuario_del_area

suplentes_bp = Blueprint("suplentes", __name__)


@suplentes_bp.route("/users/<int:id_usuario>/suplentes")
@login_required
@role_required("admin_area")
def index(id_usuario):
    usuario = get_usuario_del_area(id_usuario)

    if not usuario:
        flash("Usuario no encontrado o no pertenece a tu área", "error")
        return redirect(url_for("admin_area.users.index"))

    suplentes = SuplenteService.get_suplentes_by_usuario(id_usuario)
    usuarios_no_asignados = SuplenteService.get_usuarios_disponibles_por_area(
        area_id=current_user.area_id,
        id_usuario=id_usuario,
        excluir_ids=[s.id_suplente_usuario for s in suplentes],
    )

    return render_template(
        "admin_area/suplentes.html",
        usuario=usuario,
        suplentes=suplentes,
        usuarios_no_asignados=usuarios_no_asignados,
    )


@suplentes_bp.route(
    "/users/<int:id_usuario>/suplentes/asignar/<int:id_suplente_usuario>",
    methods=["POST"],
)
@login_required
@role_required("admin_area")
def asignar(id_usuario, id_suplente_usuario):
    if not get_usuario_del_area(id_usuario) or not get_usuario_del_area(id_suplente_usuario):
        flash("Usuario no encontrado o no pertenece a tu área", "error")
        return redirect(url_for("admin_area.users.index"))

    _, error = SuplenteService.create_suplente(
        id_usuario=id_usuario,
        id_suplente_usuario=id_suplente_usuario,
    )

    if error:
        flash(error, "error")
    else:
        flash("Suplente asignado correctamente", "success")

    return redirect(url_for("admin_area.suplentes.index", id_usuario=id_usuario))


@suplentes_bp.route("/suplentes/<int:id_suplente>/eliminar", methods=["POST"])
@login_required
@role_required("admin_area")
def eliminar(id_suplente):
    suplente = SuplenteService.get_suplente_by_id(id_suplente)

    if not suplente or not get_usuario_del_area(suplente.id_usuario):
        flash("Suplente no encontrado", "error")
        return redirect(url_for("admin_area.users.index"))

    # Se guarda antes de borrar: después el objeto ya no está ligado a la sesión.
    id_usuario = suplente.id_usuario

    if error := SuplenteService.delete_suplente(id_suplente):
        flash(error, "error")
    else:
        flash("Suplente desasignado", "success")

    return redirect(url_for("admin_area.suplentes.index", id_usuario=id_usuario))
