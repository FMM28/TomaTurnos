from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.anuncio_service import AnuncioService

anuncios_bp = Blueprint("anuncios", __name__, url_prefix="/anuncios")


@anuncios_bp.get("")
def listar():
    return render_template("admin/anuncios.html", anuncios=AnuncioService.get_all())


@anuncios_bp.route("/nuevo", methods=["GET", "POST"])
def crear():
    if request.method == "POST":
        _, error = AnuncioService.create(
            archivo=request.files.get("archivo"),
            titulo=request.form.get("titulo"),
            tipo=request.form.get("tipo"),
            duracion=request.form.get("duracion", type=int),
        )

        if error:
            flash(error, "error")
            return redirect(request.url)

        flash("Anuncio creado correctamente", "success")
        return redirect(url_for("admin.anuncios.listar"))

    return render_template("admin/form_anuncio.html", anuncio=None)


@anuncios_bp.route("/<int:id_anuncio>/editar", methods=["GET", "POST"])
def editar(id_anuncio):
    anuncio = AnuncioService.get_by_id(id_anuncio)
    if not anuncio:
        flash("Anuncio no encontrado", "error")
        return redirect(url_for("admin.anuncios.listar"))

    if request.method == "POST":
        _, error = AnuncioService.update(
            id_anuncio=id_anuncio,
            archivo=request.files.get("archivo"),
            duracion=request.form.get("duracion", type=int),
            activo=bool(request.form.get("activo")),
        )

        if error:
            flash(error, "error")
            return redirect(request.url)

        flash("Anuncio actualizado correctamente", "success")
        return redirect(url_for("admin.anuncios.listar"))

    return render_template("admin/form_anuncio.html", anuncio=anuncio)


def _alternar_activo(id_anuncio, accion):
    anuncio, error = AnuncioService.toggle_active(id_anuncio)

    if anuncio:
        flash(f"Anuncio {accion}do correctamente", "success")
    else:
        flash(f"No se pudo {accion}r el anuncio: {error}", "error")

    return redirect(url_for("admin.anuncios.listar"))


@anuncios_bp.post("/<int:id_anuncio>/desactivar")
def desactivar(id_anuncio):
    return _alternar_activo(id_anuncio, "desactiva")


@anuncios_bp.post("/<int:id_anuncio>/activar")
def activar(id_anuncio):
    return _alternar_activo(id_anuncio, "activa")


@anuncios_bp.post("/<int:id_anuncio>/eliminar")
def eliminar(id_anuncio):
    if AnuncioService.delete(id_anuncio):
        flash("Anuncio eliminado", "success")
    else:
        flash("No se pudo eliminar el anuncio", "error")

    return redirect(url_for("admin.anuncios.listar"))
