from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.area_service import AreaService
from app.services.tramite_service import TramiteService

areas_bp = Blueprint("areas", __name__, url_prefix="/areas")


def _area_no_encontrada():
    flash("Área no encontrada", "error")
    return redirect(url_for("admin.areas.listar"))


@areas_bp.get("")
def listar():
    return render_template("admin/areas.html", areas=AreaService.get_all_areas())


@areas_bp.route("/create", methods=["GET", "POST"])
def crear():
    if request.method == "POST":
        _, error = AreaService.create_area(request.form.get("nombre", ""))

        if error:
            flash(error, "error")
        else:
            flash("Área creada exitosamente", "success")
            return redirect(url_for("admin.areas.listar"))

    return render_template("admin/form_area.html", area=None)


@areas_bp.route("/<int:id_area>/edit", methods=["GET", "POST"])
def editar(id_area):
    area = AreaService.get_area_by_id(id_area)
    if not area:
        return _area_no_encontrada()

    if request.method == "POST":
        _, error = AreaService.update_area(id_area, request.form.get("nombre", ""))

        if error:
            flash(error, "error")
        else:
            flash("Área actualizada exitosamente", "success")
            return redirect(url_for("admin.areas.listar"))

    return render_template("admin/form_area.html", area=area)


@areas_bp.post("/<int:id_area>/delete")
def eliminar(id_area):
    _, error = AreaService.delete_area(id_area)

    if error:
        flash(error, "error")
    else:
        flash("Área eliminada exitosamente", "success")

    return redirect(url_for("admin.areas.listar"))


@areas_bp.get("/<int:id_area>/tramites")
def tramites(id_area):
    area = AreaService.get_area_by_id(id_area)
    if not area:
        return _area_no_encontrada()

    return render_template(
        "admin/tramites.html",
        area=area,
        tramites=TramiteService.get_tramites_by_area(id_area),
    )


@areas_bp.route("/<int:id_area>/tramites/create", methods=["GET", "POST"])
def crear_tramite(id_area):
    area = AreaService.get_area_by_id(id_area)
    if not area:
        return _area_no_encontrada()

    if request.method == "POST":
        _, error = TramiteService.create_tramite(
            id_area,
            request.form.get("nombre", ""),
            request.form.get("requerimientos"),
        )

        if error:
            flash(error, "error")
        else:
            flash("Trámite creado exitosamente", "success")
            return redirect(url_for("admin.areas.tramites", id_area=id_area))

    return render_template("admin/form_tramite.html", area=area, tramite=None)
