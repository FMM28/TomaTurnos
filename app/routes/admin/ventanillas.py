from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.area_service import AreaService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

from .utils import redirigir_a_next

ventanillas_bp = Blueprint("ventanillas", __name__, url_prefix="/ventanillas")


def _ventanilla_no_encontrada():
    flash("Ventanilla no encontrada", "error")
    return redirect(url_for("admin.ventanillas.listar"))


@ventanillas_bp.get("")
def listar():
    return render_template(
        "admin/ventanillas.html",
        ventanillas=VentanillaService.get_all_ventanillas(),
    )


@ventanillas_bp.route("/create", methods=["GET", "POST"])
def crear():
    if request.method == "POST":
        _, error = VentanillaService.create_ventanilla(
            request.form.get("name", ""),
            request.form.get("id_area", type=int),
        )

        if error:
            flash(error, "error")
        else:
            flash("Ventanilla creada exitosamente", "success")
            return redirect(url_for("admin.ventanillas.listar"))

    return render_template("admin/form_ventanilla.html", areas=AreaService.get_all_areas())


@ventanillas_bp.route("/<int:id_ventanilla>/edit", methods=["GET", "POST"])
def editar(id_ventanilla):
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    if not ventanilla:
        return _ventanilla_no_encontrada()

    if request.method == "POST":
        _, error = VentanillaService.update_ventanilla(
            id_ventanilla,
            request.form.get("name", ""),
            request.form.get("id_area", type=int),
        )

        if error:
            flash(error, "error")
        else:
            flash("Ventanilla actualizada exitosamente", "success")
            return redirect(url_for("admin.ventanillas.listar"))

    return render_template(
        "admin/form_ventanilla.html",
        ventanilla=ventanilla,
        areas=AreaService.get_all_areas(),
    )


@ventanillas_bp.post("/<int:id_ventanilla>/delete")
def eliminar(id_ventanilla):
    _, error = VentanillaService.delete_ventanilla(id_ventanilla)

    if error:
        flash(error, "error")
    else:
        flash("Ventanilla eliminada exitosamente", "success")

    return redirect(url_for("admin.ventanillas.listar"))


@ventanillas_bp.get("/<int:id_ventanilla>/usuarios")
def usuarios(id_ventanilla):
    """Muestra los usuarios asignados y disponibles para una ventanilla."""
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    if not ventanilla:
        return _ventanilla_no_encontrada()

    usuarios_area = (
        UserService.get_usuarios_by_area(ventanilla.id_area)
        if ventanilla.id_area
        else []
    )

    return render_template(
        "admin/asignar_usuario_ventanilla.html",
        ventanilla=ventanilla,
        usuarios_asignados=[u for u in usuarios_area if u.id_ventanilla == id_ventanilla],
        usuarios_disponibles=[u for u in usuarios_area if u.id_ventanilla != id_ventanilla],
    )


@ventanillas_bp.post("/<int:id_ventanilla>/usuarios/<int:id_usuario>")
def asignar_usuario(id_ventanilla, id_usuario):
    _, error = UserService.asignar_ventanilla(id_usuario, id_ventanilla)

    if error:
        flash(error, "danger")
    else:
        flash("Ventanilla asignada correctamente al usuario", "success")

    return redirigir_a_next("admin.ventanillas.usuarios", id_ventanilla=id_ventanilla)


@ventanillas_bp.post("/<int:id_ventanilla>/usuarios/<int:id_usuario>/delete")
def desasignar_usuario(id_ventanilla, id_usuario):
    usuario = UserService.get_user_by_id(id_usuario)

    if not usuario or usuario.id_ventanilla != id_ventanilla:
        flash("El usuario no está asignado a esta ventanilla", "warning")
    else:
        _, error = UserService.asignar_ventanilla(id_usuario, None)

        if error:
            flash(error, "danger")
        else:
            flash("Usuario desasignado correctamente de la ventanilla", "success")

    return redirigir_a_next("admin.ventanillas.usuarios", id_ventanilla=id_ventanilla)
