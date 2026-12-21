from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.asignacion_service import AsignacionService
from app.services.tramite_service import TramiteService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

from .helpers import get_tramite_del_area, get_usuario_del_area, redirect_next

tramites_bp = Blueprint("tramites", __name__, url_prefix="/tramites")


def _tramite_no_encontrado():
    flash("Trámite no encontrado o no pertenece a tu área", "error")
    return redirect(url_for("admin_area.tramites.index"))


@tramites_bp.route("")
@login_required
@role_required("admin_area")
def index():
    tramites = TramiteService.get_tramites_by_area(current_user.area_id)
    return render_template("admin_area/tramites.html", tramites=tramites)


@tramites_bp.route("/create", methods=["GET", "POST"])
@login_required
@role_required("admin_area")
def create():
    if request.method == "POST":
        _, error = TramiteService.create_tramite(
            current_user.area_id,
            request.form.get("nombre", ""),
            request.form.get("requerimientos"),
        )

        if error:
            flash(error, "error")
        else:
            flash("Trámite creado exitosamente", "success")
            return redirect(url_for("admin_area.tramites.index"))

    return render_template("admin_area/form_tramite.html", tramite=None)


@tramites_bp.route("/<int:id_tramite>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin_area")
def edit(id_tramite):
    tramite = get_tramite_del_area(id_tramite)

    if not tramite:
        return _tramite_no_encontrado()

    if request.method == "POST":
        _, error = TramiteService.update_tramite(
            id_tramite,
            request.form.get("nombre", ""),
            request.form.get("requerimientos"),
        )

        if error:
            flash(error, "error")
        else:
            flash("Trámite actualizado exitosamente", "success")
            return redirect(url_for("admin_area.tramites.index"))

    return render_template("admin_area/form_tramite.html", tramite=tramite)


@tramites_bp.route("/<int:id_tramite>/delete", methods=["POST"])
@login_required
@role_required("admin_area")
def delete(id_tramite):
    if not get_tramite_del_area(id_tramite):
        return _tramite_no_encontrado()

    _, error = TramiteService.delete_tramite(id_tramite)

    if error:
        flash(error, "error")
    else:
        flash("Trámite eliminado exitosamente", "success")

    return redirect(url_for("admin_area.tramites.index"))


@tramites_bp.route("/<int:id_tramite>/ventanilla")
@login_required
@role_required("admin_area")
def ventanilla(id_tramite):
    """Vista para elegir la ventanilla de un trámite"""
    tramite = get_tramite_del_area(id_tramite)

    if not tramite:
        return _tramite_no_encontrado()

    return render_template(
        "admin_area/form_tramite_ventanilla.html",
        tramite=tramite,
        ventanillas=VentanillaService.get_ventanillas_by_area(tramite.id_area),
    )


@tramites_bp.route("/asignar-usuario/<int:id_tramite>")
@login_required
@role_required("admin_area")
def usuarios(id_tramite):
    """Vista para asignar o desasignar usuarios de un trámite"""
    tramite = get_tramite_del_area(id_tramite)

    if not tramite:
        return _tramite_no_encontrado()

    usuarios_area = UserService.get_usuarios_by_area(current_user.area_id)
    ids_asignados = AsignacionService.get_usuarios_by_tramite(id_tramite)

    return render_template(
        "admin_area/asignar_usuario_tramite.html",
        tramite=tramite,
        usuarios_asignados=[u for u in usuarios_area if u.id_usuario in ids_asignados],
        usuarios_sin_asignar=[u for u in usuarios_area if u.id_usuario not in ids_asignados],
    )


@tramites_bp.route("/asignar-usuario/<int:id_tramite>/<int:id_usuario>", methods=["POST"])
@login_required
@role_required("admin_area")
def asignar_usuario(id_tramite, id_usuario):
    if not get_tramite_del_area(id_tramite) or not get_usuario_del_area(id_usuario):
        flash("Trámite o usuario no encontrado", "error")
        return redirect_next(url_for("admin_area.dashboard"))

    if id_usuario in AsignacionService.get_usuarios_by_tramite(id_tramite):
        flash("El usuario ya está asignado a este trámite", "warning")
    else:
        _, error = AsignacionService.create_asignacion(id_tramite, id_usuario)

        if error:
            flash(error, "error")
        else:
            flash("Usuario asignado correctamente al trámite", "success")

    return redirect_next(url_for("admin_area.tramites.usuarios", id_tramite=id_tramite))


@tramites_bp.route("/desasignar-usuario/<int:id_tramite>/<int:id_usuario>", methods=["POST"])
@login_required
@role_required("admin_area")
def desasignar_usuario(id_tramite, id_usuario):
    # Solo se valida el área del usuario: puede conservar trámites de otra área
    # y el administrador debe poder quitárselos.
    if not get_usuario_del_area(id_usuario):
        flash("Usuario no encontrado o no pertenece a tu área", "error")
        return redirect_next(url_for("admin_area.dashboard"))

    asignacion = next(
        (
            a for a in AsignacionService.get_asignaciones_by_tramite(id_tramite)
            if a.id_usuario == id_usuario
        ),
        None,
    )

    if not asignacion:
        flash("El usuario no está asignado a este trámite", "warning")
    elif error := AsignacionService.delete_asignacion(asignacion.id_asignacion):
        flash(error, "error")
    else:
        flash("Usuario desasignado correctamente del trámite", "success")

    return redirect_next(url_for("admin_area.users.tramites", id_usuario=id_usuario))
