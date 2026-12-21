from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.area_service import AreaService
from app.services.tramite_service import TramiteService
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


@ventanillas_bp.get("/<int:id_ventanilla>/tramites")
def tramites(id_ventanilla):
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    if not ventanilla:
        return _ventanilla_no_encontrada()

    tramites_ventanilla = TramiteService.get_tramites_by_ventanilla(id_ventanilla)
    tramites_area = TramiteService.get_tramites_by_area_excluyendo(
        ventanilla.id_area,
        {t.id_tramite for t in tramites_ventanilla},
    )

    tramites_sin_ventanilla = []
    tramites_con_otra_ventanilla = []

    for tramite in tramites_area:
        if tramite.id_ventanilla:
            tramites_con_otra_ventanilla.append(tramite)
        else:
            tramites_sin_ventanilla.append(tramite)

    return render_template(
        "admin/asignar_tramite_ventanilla.html",
        ventanilla=ventanilla,
        tramites_ventanilla=tramites_ventanilla,
        tramites_sin_ventanilla=tramites_sin_ventanilla,
        tramites_con_otra_ventanilla=tramites_con_otra_ventanilla,
    )


@ventanillas_bp.post("/<int:id_ventanilla>/tramites/<int:id_tramite>")
def asignar_tramite(id_ventanilla, id_tramite):
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    tramite = TramiteService.get_tramite_by_id(id_tramite)

    if not ventanilla or not tramite:
        flash("Ventanilla o trámite no encontrados", "error")
        return redirigir_a_next("admin.ventanillas.listar")

    _, error = TramiteService.asignar_tramite_a_ventanilla(id_tramite, id_ventanilla)

    if error:
        flash(error, "danger")
    else:
        flash("Trámite asignado correctamente a la ventanilla", "success")

    return redirigir_a_next("admin.ventanillas.tramites", id_ventanilla=id_ventanilla)


@ventanillas_bp.post("/<int:id_ventanilla>/tramites/<int:id_tramite>/delete")
def desasignar_tramite(id_ventanilla, id_tramite):
    if not TramiteService.get_tramite_by_id(id_tramite):
        flash("Trámite no encontrado", "error")
    else:
        _, error = TramiteService.desasignar_tramite_de_ventanilla(id_tramite)

        if error:
            flash(error, "danger")
        else:
            flash("Trámite desasignado correctamente de la ventanilla", "success")

    return redirigir_a_next("admin.ventanillas.tramites", id_ventanilla=id_ventanilla)
