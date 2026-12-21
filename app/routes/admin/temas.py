from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services.tema_visual_service import TemaVisualService

temas_bp = Blueprint("temas", __name__, url_prefix="/temas")

ESTILOS_KIOSCO = {
    "kiosco.area.banner": {"etiqueta": "Selector de área: banner", "tipo": "imagen"},
    "kiosco.area.banner_fondo": {"etiqueta": "Selector de área: fondo del banner", "tipo": "color", "defecto": "#3a3a3a"},
    "kiosco.area.fondo": {"etiqueta": "Selector de área: fondo", "tipo": "fondo", "defecto": "#f5f5f5"},
    "kiosco.tramite.fondo": {"etiqueta": "Selector de trámite: fondo", "tipo": "fondo", "defecto": "#f8f9fa"},
    "kiosco.tramite.color_principal": {"etiqueta": "Selector de trámite: color principal", "tipo": "color", "defecto": "#982e1b"},
}

ESTILOS_PANTALLA = {
    "pantalla.banner": {"etiqueta": "Banner", "tipo": "imagen"},
    "pantalla.banner_fondo": {"etiqueta": "Fondo del banner", "tipo": "color", "defecto": "#3a3a3a"},
    "pantalla.fondo": {"etiqueta": "Fondo general", "tipo": "fondo", "defecto": "#f5f5f5"},
}


@temas_bp.get("")
def listar():
    """Vista para gestionar los temas de la aplicación"""
    return render_template("admin/temas.html", temas=TemaVisualService.get_all())


@temas_bp.get("/crear")
def crear():
    """Formulario para crear un nuevo tema"""
    return render_template("admin/temas_crear.html", temas=TemaVisualService.get_all())


@temas_bp.post("/crear")
def crear_post():
    """Crea un nuevo tema"""
    tema, error = TemaVisualService.crear_tema(
        request.form.get("nombre"),
        request.form.get("descripcion"),
        request.form.get("copiar_de", type=int) or None,
    )

    if error:
        flash(error, "error")
        return redirect(url_for("admin.temas.crear"))

    flash("Tema creado exitosamente", "success")
    return redirect(url_for("admin.temas.editar", id_tema=tema.id_tema))


@temas_bp.get("/editar/<int:id_tema>")
def editar(id_tema):
    """Formulario para editar un tema existente"""
    tema = TemaVisualService.get_by_id(id_tema)

    if not tema:
        flash("Tema no encontrado", "error")
        return redirect(url_for("admin.temas.listar"))

    return render_template(
        "admin/temas_editar.html",
        tema=tema,
        estilos_kiosco=ESTILOS_KIOSCO,
        estilos_pantalla=ESTILOS_PANTALLA,
        valores={v.clave: v.valor for v in TemaVisualService.get_valores(id_tema)},
    )


@temas_bp.post("/editar/<int:id_tema>")
def editar_post(id_tema):
    """Actualiza el nombre y la descripción de un tema"""
    _, error = TemaVisualService.actualizar_tema(
        id_tema,
        request.form.get("nombre"),
        request.form.get("descripcion"),
    )

    if error:
        flash(error, "error")
    else:
        flash("Tema actualizado exitosamente", "success")

    return redirect(url_for("admin.temas.editar", id_tema=id_tema))


def _guardar_estilos(id_tema, estilos):
    """Guarda o restablece los estilos que cambiaron"""
    quitar = request.form.getlist("quitar")
    errores = []
    cambios = 0

    for clave, estilo in estilos.items():
        tipo = estilo["tipo"]
        if tipo == "fondo":
            tipo = request.form.get(f"tipo_{clave}", "imagen")

        if clave in quitar:
            _, error = TemaVisualService.quitar_valor(id_tema, clave)

        elif tipo == "color":
            campo = f"color_{clave}" if estilo["tipo"] == "fondo" else clave
            color = request.form.get(campo)
            if not color or color == request.form.get(f"original_{clave}"):
                continue
            _, error = TemaVisualService.set_color(id_tema, clave, color)

        else:
            archivo = request.files.get(clave)
            if not archivo or not archivo.filename:
                continue
            _, error = TemaVisualService.set_image(
                id_tema, clave, archivo, ancho=2560, alto=2560, modo="contain",
            )

        if error:
            errores.append(f"{estilo['etiqueta']}: {error}")
        else:
            cambios += 1

    for error in errores:
        flash(error, "error")
    if cambios:
        flash("Estilos guardados", "success")
    elif not errores:
        flash("No hay cambios que guardar", "info")

    return redirect(url_for("admin.temas.editar", id_tema=id_tema))


@temas_bp.post("/editar/<int:id_tema>/estilos")
def guardar_estilos_kiosco(id_tema):
    return _guardar_estilos(id_tema, ESTILOS_KIOSCO)


@temas_bp.post("/editar/<int:id_tema>/estilos-pantalla")
def guardar_estilos_pantalla(id_tema):
    return _guardar_estilos(id_tema, ESTILOS_PANTALLA)


@temas_bp.post("/activar/<int:id_tema>")
def activar(id_tema):
    """Activa un tema visual"""
    _, error = TemaVisualService.activar_tema(id_tema)

    if error:
        flash(error, "error")
    else:
        flash("Tema activado exitosamente", "success")

    return redirect(url_for("admin.temas.listar"))


@temas_bp.post("/eliminar/<int:id_tema>")
def eliminar(id_tema):
    """Elimina un tema visual"""
    _, error = TemaVisualService.eliminar_tema(id_tema)

    if error:
        flash(error, "error")
    else:
        flash("Tema eliminado exitosamente", "success")

    return redirect(url_for("admin.temas.listar"))
