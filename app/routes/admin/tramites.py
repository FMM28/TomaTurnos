from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.asignacion_service import AsignacionService
from app.services.tramite_service import TramiteService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

from .utils import redirigir_a_next

tramites_bp = Blueprint("tramites", __name__, url_prefix="/tramites")


def _tramite_no_encontrado():
    flash("Trámite no encontrado", "error")
    return redirect(url_for("admin.areas.listar"))


@tramites_bp.route("/<int:id_tramite>/edit", methods=["GET", "POST"])
def editar(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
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
            return redirect(url_for("admin.areas.tramites", id_area=tramite.id_area))

    return render_template("admin/form_tramite.html", area=tramite.area, tramite=tramite)


@tramites_bp.post("/<int:id_tramite>/delete")
def eliminar(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    if not tramite:
        return _tramite_no_encontrado()

    id_area = tramite.id_area
    _, error = TramiteService.delete_tramite(id_tramite)

    if error:
        flash(error, "error")
        return redirect(url_for("admin.areas.listar"))

    flash("Trámite eliminado exitosamente", "success")
    return redirect(url_for("admin.areas.tramites", id_area=id_area))


@tramites_bp.get("/<int:id_tramite>/ventanilla")
def ventanilla(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    if not tramite:
        return _tramite_no_encontrado()

    return render_template(
        "admin/form_tramite_ventanilla.html",
        tramite=tramite,
        ventanillas=VentanillaService.get_ventanillas_by_area(tramite.id_area),
    )


@tramites_bp.get("/asignar-usuario/<int:id_tramite>")
def usuarios(id_tramite):
    """Muestra los usuarios asignados y disponibles para un trámite."""
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    if not tramite:
        return _tramite_no_encontrado()

    ids_asignados = AsignacionService.get_usuarios_by_tramite(id_tramite)
    usuarios_asignados = []
    usuarios_sin_asignar = []

    for usuario in UserService.get_usuarios_by_role("ventanilla"):
        if usuario.id_usuario in ids_asignados:
            usuarios_asignados.append(usuario)
        else:
            usuarios_sin_asignar.append(usuario)

    return render_template(
        "admin/asignar_usuario_tramite.html",
        tramite=tramite,
        usuarios_asignados=usuarios_asignados,
        usuarios_sin_asignar=usuarios_sin_asignar,
    )


@tramites_bp.post("/asignar-usuario/<int:id_tramite>/<int:id_usuario>")
def asignar_usuario(id_tramite, id_usuario):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    usuario = UserService.get_user_by_id(id_usuario)

    if not tramite or not usuario:
        flash("Trámite o usuario no encontrado", "danger")
        return redirigir_a_next("admin.dashboard")

    if id_usuario in AsignacionService.get_usuarios_by_tramite(id_tramite):
        flash("El usuario ya está asignado a este trámite", "warning")
    else:
        _, error = AsignacionService.create_asignacion(id_tramite, id_usuario)

        if error:
            flash(error, "danger")
        else:
            flash("Usuario asignado correctamente al trámite", "success")

    return redirigir_a_next("admin.tramites.usuarios", id_tramite=id_tramite)


@tramites_bp.post("/desasignar-usuario/<int:id_tramite>/<int:id_usuario>")
def desasignar_usuario(id_tramite, id_usuario):
    asignacion = next(
        (
            a
            for a in AsignacionService.get_asignaciones_by_tramite(id_tramite)
            if a.id_usuario == id_usuario
        ),
        None,
    )

    if not asignacion:
        flash("El usuario no está asignado a este trámite", "warning")
    elif error := AsignacionService.delete_asignacion(asignacion.id_asignacion):
        flash(error, "danger")
    else:
        flash("Usuario desasignado correctamente del trámite", "success")

    return redirigir_a_next("admin.tramites.usuarios", id_tramite=id_tramite)
