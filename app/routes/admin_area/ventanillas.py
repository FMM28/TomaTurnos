from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

from .helpers import get_usuario_del_area, get_ventanilla_del_area, redirect_next

ventanillas_bp = Blueprint("ventanillas", __name__, url_prefix="/ventanillas")


def _ventanilla_no_encontrada():
    flash("Ventanilla no encontrada", "error")
    return redirect(url_for("admin_area.ventanillas.index"))


@ventanillas_bp.route("")
@login_required
@role_required("admin_area")
def index():
    ventanillas = VentanillaService.get_ventanillas_by_area(current_user.area_id)
    return render_template("admin_area/ventanillas.html", ventanillas=ventanillas)


@ventanillas_bp.route("/create", methods=["GET", "POST"])
@login_required
@role_required("admin_area")
def create():
    if request.method == "POST":
        _, error = VentanillaService.create_ventanilla(
            request.form.get("name", ""),
            current_user.area_id,
        )

        if error:
            flash(error, "error")
        else:
            flash("Ventanilla creada exitosamente", "success")
            return redirect(url_for("admin_area.ventanillas.index"))

    return render_template("admin_area/form_ventanilla.html", ventanilla=None)


@ventanillas_bp.route("/<int:id_ventanilla>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin_area")
def edit(id_ventanilla):
    ventanilla = get_ventanilla_del_area(id_ventanilla)

    if not ventanilla:
        return _ventanilla_no_encontrada()

    if request.method == "POST":
        _, error = VentanillaService.update_ventanilla(
            id_ventanilla,
            request.form.get("name", ""),
            current_user.area_id,
        )

        if error:
            flash(error, "error")
        else:
            flash("Ventanilla actualizada exitosamente", "success")
            return redirect(url_for("admin_area.ventanillas.index"))

    return render_template("admin_area/form_ventanilla.html", ventanilla=ventanilla)


@ventanillas_bp.route("/<int:id_ventanilla>/delete", methods=["POST"])
@login_required
@role_required("admin_area")
def delete(id_ventanilla):
    if not get_ventanilla_del_area(id_ventanilla):
        return _ventanilla_no_encontrada()

    _, error = VentanillaService.delete_ventanilla(id_ventanilla)

    if error:
        flash(error, "error")
    else:
        flash("Ventanilla eliminada exitosamente", "success")

    return redirect(url_for("admin_area.ventanillas.index"))


@ventanillas_bp.route("/<int:id_ventanilla>/usuarios")
@login_required
@role_required("admin_area")
def usuarios(id_ventanilla):
    """Vista para asignar o desasignar usuarios de una ventanilla"""
    ventanilla = get_ventanilla_del_area(id_ventanilla)

    if not ventanilla:
        return _ventanilla_no_encontrada()

    usuarios_area = UserService.get_usuarios_by_area(current_user.area_id)

    return render_template(
        "admin_area/asignar_usuario_ventanilla.html",
        ventanilla=ventanilla,
        usuarios_asignados=[u for u in usuarios_area if u.id_ventanilla == id_ventanilla],
        usuarios_disponibles=[u for u in usuarios_area if u.id_ventanilla != id_ventanilla],
    )


@ventanillas_bp.route("/<int:id_ventanilla>/usuarios/<int:id_usuario>", methods=["POST"])
@login_required
@role_required("admin_area")
def asignar_usuario(id_ventanilla, id_usuario):
    if not get_ventanilla_del_area(id_ventanilla) or not get_usuario_del_area(id_usuario):
        flash("Ventanilla o usuario no encontrado", "error")
        return redirect_next(url_for("admin_area.ventanillas.index"))

    _, error = UserService.asignar_ventanilla(id_usuario, id_ventanilla)

    if error:
        flash(error, "error")
    else:
        flash("Ventanilla asignada correctamente al usuario", "success")

    return redirect_next(url_for("admin_area.ventanillas.usuarios", id_ventanilla=id_ventanilla))


@ventanillas_bp.route("/<int:id_ventanilla>/usuarios/<int:id_usuario>/delete", methods=["POST"])
@login_required
@role_required("admin_area")
def desasignar_usuario(id_ventanilla, id_usuario):
    usuario = get_usuario_del_area(id_usuario)

    if not usuario or usuario.id_ventanilla != id_ventanilla:
        flash("El usuario no está asignado a esta ventanilla", "warning")
        return redirect_next(url_for("admin_area.ventanillas.index"))

    _, error = UserService.asignar_ventanilla(id_usuario, None)

    if error:
        flash(error, "error")
    else:
        flash("Usuario desasignado correctamente de la ventanilla", "success")

    return redirect_next(url_for("admin_area.ventanillas.usuarios", id_ventanilla=id_ventanilla))
