from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.area_service import AreaService
from app.services.asignacion_service import AsignacionService
from app.services.suplente_service import SuplenteService
from app.services.tramite_service import TramiteService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

users_bp = Blueprint("users", __name__, url_prefix="/users")


def _usuario_no_encontrado():
    flash("Usuario no encontrado", "error")
    return redirect(url_for("admin.users.listar"))


@users_bp.get("")
def listar():
    return render_template("admin/users.html", users=UserService.get_all_users())


@users_bp.route("/create", methods=["GET", "POST"])
def crear():
    if request.method == "POST":
        _, error = UserService.create_user(
            username=request.form["username"],
            role=request.form["role"],
            password=request.form["password"],
            nombre=request.form["nombre"],
            ap_paterno=request.form["ap_paterno"],
            ap_materno=request.form.get("ap_materno"),
            area_id=request.form.get("area", type=int),
            id_ventanilla=request.form.get("id_ventanilla", type=int),
        )

        if error:
            flash(error, "error")
        else:
            flash("Usuario creado exitosamente", "success")
            return redirect(url_for("admin.users.listar"))

    return render_template(
        "admin/form_user.html",
        user=None,
        areas=AreaService.get_all_areas(),
        ventanillas=VentanillaService.get_all_ventanillas(),
    )


@users_bp.route("/<int:id>/edit", methods=["GET", "POST"])
def editar(id):
    user = UserService.get_user_by_id(id)
    if not user:
        return _usuario_no_encontrado()

    if request.method == "POST":
        _, error = UserService.update_user(
            user_id=id,
            username=request.form["username"],
            role=request.form["role"],
            password=request.form.get("password"),
            nombre=request.form["nombre"],
            ap_paterno=request.form["ap_paterno"],
            ap_materno=request.form.get("ap_materno"),
            area_id=request.form.get("area", type=int),
            id_ventanilla=request.form.get("id_ventanilla", type=int),
        )

        if error:
            flash(error, "error")
        else:
            flash("Usuario actualizado exitosamente", "success")
            return redirect(url_for("admin.users.listar"))

    return render_template(
        "admin/form_user.html",
        user=user,
        areas=AreaService.get_all_areas(),
        ventanillas=VentanillaService.get_all_ventanillas(),
    )


@users_bp.post("/<int:id>/delete")
def eliminar(id):
    _, error = UserService.delete_user(id)

    if error:
        flash(error, "error")
    else:
        flash("Usuario eliminado exitosamente", "success")

    return redirect(url_for("admin.users.listar"))


@users_bp.get("/<int:id_usuario>/tramites")
def tramites(id_usuario):
    usuario = UserService.get_user_by_id(id_usuario)
    if not usuario:
        return _usuario_no_encontrado()

    ids_asignados = {
        asignacion.id_tramite
        for asignacion in AsignacionService.get_asignaciones_by_usuario(id_usuario)
    }
    tramites_asignados = [
        TramiteService.get_tramite_by_id(id_tramite) for id_tramite in ids_asignados
    ]

    tramites_por_area = {}
    for area in AreaService.get_all_areas():
        no_asignados = [
            tramite
            for tramite in TramiteService.get_tramites_by_area(area.id_area)
            if tramite.id_tramite not in ids_asignados
        ]
        if no_asignados:
            tramites_por_area[area] = no_asignados

    return render_template(
        "admin/user_tramites.html",
        usuario=usuario,
        tramites_asignados=tramites_asignados,
        tramites_por_area=tramites_por_area,
    )


@users_bp.get("/<int:id_usuario>/ventanilla")
def ventanilla(id_usuario):
    """Muestra la ventanilla del usuario y las que se le pueden asignar."""
    usuario = UserService.get_user_by_id(id_usuario)
    if not usuario or usuario.role != "ventanilla":
        return _usuario_no_encontrado()

    ventanillas_area = (
        VentanillaService.get_ventanillas_by_area(usuario.area_id)
        if usuario.area_id
        else []
    )

    return render_template(
        "admin/user_ventanilla.html",
        usuario=usuario,
        ventanillas=[
            v for v in ventanillas_area if v.id_ventanilla != usuario.id_ventanilla
        ],
    )


@users_bp.get("/<int:id_usuario>/suplentes")
def suplentes(id_usuario):
    usuario = UserService.get_user_by_id(id_usuario)
    if not usuario:
        return _usuario_no_encontrado()

    suplentes_usuario = SuplenteService.get_suplentes_by_usuario(id_usuario)
    usuarios_no_asignados = SuplenteService.get_usuarios_disponibles(
        id_usuario=id_usuario,
        excluir_ids=[s.id_suplente_usuario for s in suplentes_usuario],
    )

    return render_template(
        "admin/suplentes.html",
        usuario=usuario,
        suplentes=suplentes_usuario,
        usuarios_no_asignados=usuarios_no_asignados,
    )


@users_bp.post("/<int:id_usuario>/suplentes/asignar/<int:id_suplente_usuario>")
def asignar_suplente(id_usuario, id_suplente_usuario):
    _, error = SuplenteService.create_suplente(
        id_usuario=id_usuario,
        id_suplente_usuario=id_suplente_usuario,
    )

    if error:
        flash(error, "danger")
    else:
        flash("Suplente asignado correctamente", "success")

    return redirect(url_for("admin.users.suplentes", id_usuario=id_usuario))
