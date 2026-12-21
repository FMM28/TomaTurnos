from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.tramite_service import TramiteService
from app.services.ventanilla_service import VentanillaService

from .helpers import get_tramite_del_area, get_ventanilla_del_area, redirect_next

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


@ventanillas_bp.route("/<int:id_ventanilla>/tramites")
@login_required
@role_required("admin_area")
def tramites(id_ventanilla):
    """Vista para asignar o desasignar trámites de una ventanilla"""
    ventanilla = get_ventanilla_del_area(id_ventanilla)

    if not ventanilla:
        return _ventanilla_no_encontrada()

    tramites_ventanilla = TramiteService.get_tramites_by_ventanilla(id_ventanilla)
    otros_tramites = TramiteService.get_tramites_by_area_excluyendo(
        ventanilla.id_area,
        {t.id_tramite for t in tramites_ventanilla},
    )

    return render_template(
        "admin_area/asignar_tramite_ventanilla.html",
        ventanilla=ventanilla,
        tramites_ventanilla=tramites_ventanilla,
        tramites_sin_ventanilla=[t for t in otros_tramites if not t.id_ventanilla],
        tramites_con_otra_ventanilla=[t for t in otros_tramites if t.id_ventanilla],
    )


@ventanillas_bp.route("/<int:id_ventanilla>/tramites/<int:id_tramite>", methods=["POST"])
@login_required
@role_required("admin_area")
def asignar_tramite(id_ventanilla, id_tramite):
    if not get_ventanilla_del_area(id_ventanilla) or not get_tramite_del_area(id_tramite):
        flash("Ventanilla o trámite no encontrados", "error")
        return redirect_next(url_for("admin_area.ventanillas.index"))

    _, error = TramiteService.asignar_tramite_a_ventanilla(id_tramite, id_ventanilla)

    if error:
        flash(error, "error")
    else:
        flash("Trámite asignado correctamente a la ventanilla", "success")

    return redirect_next(url_for("admin_area.ventanillas.tramites", id_ventanilla=id_ventanilla))


@ventanillas_bp.route("/<int:id_ventanilla>/tramites/<int:id_tramite>/delete", methods=["POST"])
@login_required
@role_required("admin_area")
def desasignar_tramite(id_ventanilla, id_tramite):
    tramite = get_tramite_del_area(id_tramite)

    if not tramite:
        flash("Trámite no encontrado", "error")
        return redirect_next(url_for("admin_area.ventanillas.index"))

    if tramite.id_ventanilla != id_ventanilla:
        flash("El trámite no está asignado a esta ventanilla", "warning")
        return redirect_next(url_for("admin_area.ventanillas.index"))

    _, error = TramiteService.desasignar_tramite_de_ventanilla(id_tramite)

    if error:
        flash(error, "error")
    else:
        flash("Trámite desasignado correctamente de la ventanilla", "success")

    return redirect_next(url_for("admin_area.ventanillas.tramites", id_ventanilla=id_ventanilla))
