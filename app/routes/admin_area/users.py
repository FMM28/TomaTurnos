from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.auth.decorators import current_user, role_required
from app.services.asignacion_service import AsignacionService
from app.services.tramite_service import TramiteService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

from .helpers import get_usuario_del_area

users_bp = Blueprint("users", __name__, url_prefix="/users")


def _usuario_no_encontrado():
    flash("Usuario no encontrado o no pertenece a tu área", "error")
    return redirect(url_for("admin_area.users.index"))


@users_bp.route("")
@login_required
@role_required("admin_area")
def index():
    users = UserService.get_usuarios_by_area(current_user.area_id)
    return render_template("admin_area/users.html", users=users)


@users_bp.route("/create", methods=["GET", "POST"])
@login_required
@role_required("admin_area")
def create():
    if request.method == "POST":
        _, error = UserService.create_user(
            username=request.form["username"],
            role="ventanilla",
            password=request.form["password"],
            nombre=request.form["nombre"],
            ap_paterno=request.form["ap_paterno"],
            ap_materno=request.form.get("ap_materno"),
            area_id=current_user.area_id,
            id_ventanilla=request.form.get("id_ventanilla", type=int),
        )

        if error:
            flash(error, "error")
        else:
            flash("Usuario creado exitosamente", "success")
            return redirect(url_for("admin_area.users.index"))

    return render_template(
        "admin_area/form_user.html",
        user=None,
        ventanillas=VentanillaService.get_ventanillas_by_area(current_user.area_id),
    )


@users_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin_area")
def edit(id):
    user = get_usuario_del_area(id)

    if not user:
        return _usuario_no_encontrado()

    if request.method == "POST":
        _, error = UserService.update_user(
            user_id=id,
            username=request.form["username"],
            role="ventanilla",
            password=request.form.get("password"),
            nombre=request.form["nombre"],
            ap_paterno=request.form["ap_paterno"],
            ap_materno=request.form.get("ap_materno"),
            area_id=current_user.area_id,
            id_ventanilla=request.form.get("id_ventanilla", type=int),
        )

        if error:
            flash(error, "error")
        else:
            flash("Usuario actualizado exitosamente", "success")
            return redirect(url_for("admin_area.users.index"))

    return render_template(
        "admin_area/form_user.html",
        user=user,
        ventanillas=VentanillaService.get_ventanillas_by_area(current_user.area_id),
    )


@users_bp.route("/<int:id>/delete", methods=["POST"])
@login_required
@role_required("admin_area")
def delete(id):
    if not get_usuario_del_area(id):
        return _usuario_no_encontrado()

    _, error = UserService.delete_user(id)

    if error:
        flash(error, "error")
    else:
        flash("Usuario eliminado exitosamente", "success")

    return redirect(url_for("admin_area.users.index"))


@users_bp.route("/<int:id_usuario>/tramites")
@login_required
@role_required("admin_area")
def tramites(id_usuario):
    usuario = get_usuario_del_area(id_usuario)

    if not usuario:
        return _usuario_no_encontrado()

    ids_asignados = {
        a.id_tramite for a in AsignacionService.get_asignaciones_by_usuario(id_usuario)
    }
    tramites_asignados = [TramiteService.get_tramite_by_id(id_) for id_ in ids_asignados]
    tramites_disponibles = [
        t for t in TramiteService.get_tramites_by_area(current_user.area_id)
        if t.id_tramite not in ids_asignados
    ]

    return render_template(
        "admin_area/user_tramites.html",
        usuario=usuario,
        tramites_asignados=tramites_asignados,
        tramites=tramites_disponibles,
    )


@users_bp.route("/<int:id_usuario>/ventanilla")
@login_required
@role_required("admin_area")
def ventanilla(id_usuario):
    """Vista para asignar o quitar la ventanilla de un usuario"""
    usuario = get_usuario_del_area(id_usuario)

    if not usuario or usuario.role != "ventanilla":
        return _usuario_no_encontrado()

    return render_template(
        "admin_area/user_ventanilla.html",
        usuario=usuario,
        ventanillas=[
            v for v in VentanillaService.get_ventanillas_by_area(current_user.area_id)
            if v.id_ventanilla != usuario.id_ventanilla
        ],
    )
