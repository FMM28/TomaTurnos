import json
import os
import threading
import time
from datetime import datetime, timedelta

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    stream_with_context,
    url_for,
)
from flask_login import current_user, login_required

from app.auth.decorators import role_required
from app.services.anuncio_service import AnuncioService
from app.services.area_service import AreaService
from app.services.asignacion_service import AsignacionService
from app.services.backup_service import BackupService
from app.services.report_service import ReportService
from app.services.suplente_service import SuplenteService
from app.services.tema_visual_service import TemaVisualService
from app.services.ticket_service import TicketService
from app.services.ticket_tramite_service import TicketTramiteService
from app.services.tramite_service import TramiteService
from app.services.user_service import UserService
from app.services.ventanilla_service import VentanillaService

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
backup_progress = {}

@admin_bp.route("/")
@login_required
@role_required("admin")
def dashboard():
    areas = AreaService.get_all_areas()
    info_areas = {}
    for area in areas:
        info_areas[area] = {
            "espera": len(TicketTramiteService.get_tickets_by_estados_and_area(["espera"], area.id_area)),
            "atendiendo": len(TicketTramiteService.get_tickets_by_estados_and_area(["atendiendo","llamado"], area.id_area))
        }
    info_general = {
        "tickets_activos": len(TicketService.get_tickets_by_estado("activo")),
        "tickets_espera": len(TicketTramiteService.get_tickets_by_estados(["espera"])),
        "tickets_atendiendo": len(TicketTramiteService.get_tickets_by_estados(["atendiendo","llamado"])),
        "tickets_atendidos_hoy": len(TicketService.get_tickets_atendidos_hoy())
    }
    return render_template("admin/dashboard.html", info_areas=info_areas, info_general=info_general)


@admin_bp.route("/users")
@login_required
@role_required("admin")
def users():
    users = UserService.get_all_users()
    return render_template("admin/users.html", users=users)


@admin_bp.route("/users/create", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_user():
    if request.method == "POST":
        user, error = UserService.create_user(
            username=request.form["username"],
            role=request.form["role"],
            password=request.form["password"],
            nombre=request.form["nombre"],
            ap_paterno=request.form["ap_paterno"],
            ap_materno=request.form.get("ap_materno"),
            area_id=request.form.get("area", type=int)
        )
        
        if error:
            flash(error, "error")
        else:
            flash("Usuario creado exitosamente", "success")
            return redirect(url_for("admin.users"))
            
    return render_template(
        "admin/form_user.html",
        user=None,
        areas=AreaService.get_all_areas()
    )


@admin_bp.route("/users/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_user(id):
    user = UserService.get_user_by_id(id)

    if request.method == "POST":
        user_updated, error = UserService.update_user(
            user_id=id,
            username=request.form["username"],
            role=request.form["role"],
            password=request.form.get("password"),
            nombre=request.form["nombre"],
            ap_paterno=request.form["ap_paterno"],
            ap_materno=request.form.get("ap_materno"),
            area_id=request.form.get("area", type=int)
        )
        
        if error:
            flash(error, "error")
        else:
            flash("Usuario actualizado exitosamente", "success")
            return redirect(url_for("admin.users"))

    return render_template(
        "admin/form_user.html",
        user=user,
        areas=AreaService.get_all_areas()
    )


@admin_bp.route("/users/<int:id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_user(id):
    success, error = UserService.delete_user(id)
    
    if error:
        flash(error, "error")
    else:
        flash("Usuario eliminado exitosamente", "success")
    
    return redirect(url_for("admin.users"))


@admin_bp.route("/areas")
@login_required
@role_required("admin")
def areas():
    areas = AreaService.get_all_areas()
    return render_template("admin/areas.html", areas=areas)


@admin_bp.route("/areas/create", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_area():
    if request.method == "POST":
        nombre = request.form.get("nombre", "")
        
        area, error = AreaService.create_area(nombre)
        
        if error:
            flash(error, "error")
        else:
            flash("Área creada exitosamente", "success")
            return redirect(url_for("admin.areas"))
    
    return render_template("admin/form_area.html", area=None)


@admin_bp.route("/areas/<int:id_area>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_area(id_area):
    area = AreaService.get_area_by_id(id_area)
    
    if request.method == "POST":
        nombre = request.form.get("nombre", "")
        
        area_updated, error = AreaService.update_area(id_area, nombre)
        
        if error:
            flash(error, "error")
        else:
            flash("Área actualizada exitosamente", "success")
            return redirect(url_for("admin.areas"))
    
    return render_template("admin/form_area.html", area=area)


@admin_bp.route("/areas/<int:id_area>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_area(id_area):
    success, error = AreaService.delete_area(id_area)
    
    if error:
        flash(error, "error")
    else:
        flash("Área eliminada exitosamente", "success")
    
    return redirect(url_for("admin.areas"))


@admin_bp.route("/areas/<int:id_area>/tramites")
@login_required
@role_required("admin")
def tramites(id_area):
    area = AreaService.get_area_by_id(id_area)
    tramites = TramiteService.get_tramites_by_area(id_area)
    return render_template("admin/tramites.html", area=area, tramites=tramites)


@admin_bp.route("/areas/<int:id_area>/tramites/create", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_tramite(id_area):
    area = AreaService.get_area_by_id(id_area)
    
    if request.method == "POST":
        nombre = request.form.get("nombre", "")
        requerimientos = request.form.get("requerimientos", None)
        
        tramite, error = TramiteService.create_tramite(id_area, nombre, requerimientos)
        
        if error:
            flash(error, "error")
        else:
            flash("Trámite creado exitosamente", "success")
            return redirect(url_for("admin.tramites", id_area=id_area))
    
    return render_template("admin/form_tramite.html", area=area, tramite=None)


@admin_bp.route("/tramites/<int:id_tramite>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_tramite(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    area = tramite.area
    
    if request.method == "POST":
        nombre = request.form.get("nombre", "")
        requerimientos = request.form.get("requerimientos", None)
        
        tramite_updated, error = TramiteService.update_tramite(id_tramite, nombre, requerimientos)
        
        if error:
            flash(error, "error")
        else:
            flash("Trámite actualizado exitosamente", "success")
            return redirect(url_for("admin.tramites", id_area=tramite.id_area))
    
    return render_template("admin/form_tramite.html", area=area, tramite=tramite)


@admin_bp.route("/tramites/<int:id_tramite>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_tramite(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    id_area = tramite.id_area
    success, error = TramiteService.delete_tramite(id_tramite)
    
    if error:
        flash(error, "error")
        return redirect(url_for("admin.areas"))
    else:
        flash("Trámite eliminado exitosamente", "success")
        return redirect(url_for("admin.tramites", id_area=id_area))


@admin_bp.route('/ventanillas')
@login_required
@role_required("admin")
def ventanillas():
    ventanillas = VentanillaService.get_all_ventanillas()
    return render_template('admin/ventanillas.html', ventanillas=ventanillas)


@admin_bp.route('/ventanillas/create', methods=['GET', 'POST'])
@login_required
@role_required("admin")
def create_ventanilla():
    if request.method == 'POST':
        name = request.form.get('name', '')
        id_area = request.form.get('id_area', '')
        id_area = int(id_area) if id_area else None
        
        ventanilla, error = VentanillaService.create_ventanilla(name, id_area)
        
        if error:
            flash(error, 'error')
        else:
            flash('Ventanilla creada exitosamente', 'success')
            return redirect(url_for('admin.ventanillas'))
    
    areas = AreaService.get_all_areas()
    return render_template('admin/form_ventanilla.html', areas=areas)


@admin_bp.route('/ventanillas/<int:id_ventanilla>/edit', methods=['GET', 'POST'])
@login_required
@role_required("admin")
def edit_ventanilla(id_ventanilla):
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    
    if not ventanilla:
        flash('Ventanilla no encontrada', 'error')
        return redirect(url_for('admin.ventanillas'))
    
    if request.method == 'POST':
        name = request.form.get('name', '')
        id_area = request.form.get('id_area', '')
        id_area = int(id_area) if id_area else None
        
        ventanilla_updated, error = VentanillaService.update_ventanilla(
            id_ventanilla, name, id_area
        )
        
        if error:
            flash(error, 'error')
        else:
            flash('Ventanilla actualizada exitosamente', 'success')
            return redirect(url_for('admin.ventanillas'))
    
    areas = AreaService.get_all_areas()
    return render_template('admin/form_ventanilla.html', 
                         ventanilla=ventanilla, areas=areas)


@admin_bp.route('/ventanillas/<int:id_ventanilla>/delete', methods=['POST'])
@login_required
@role_required("admin")
def delete_ventanilla(id_ventanilla):
    success, error = VentanillaService.delete_ventanilla(id_ventanilla)
    
    if error:
        flash(error, 'error')
    else:
        flash('Ventanilla eliminada exitosamente', 'success')
    
    return redirect(url_for('admin.ventanillas'))


@admin_bp.route('/ventanillas/<int:id_ventanilla>/tramites')
@login_required
@role_required("admin")
def ventanilla_tramites(id_ventanilla):
    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    if not ventanilla:
        flash('Ventanilla no encontrada', 'danger')
        return redirect(url_for('admin.ventanillas'))

    tramites_ventanilla = TramiteService.get_tramites_by_ventanilla(
        id_ventanilla
    )

    tramites_area = TramiteService.get_tramites_by_area_excluyendo(
        ventanilla.id_area,
        {t.id_tramite for t in tramites_ventanilla}
    )

    tramites_sin_ventanilla = []
    tramites_con_otra_ventanilla = []

    for tramite in tramites_area:
        if not tramite.id_ventanilla:
            tramites_sin_ventanilla.append(tramite)
        else:
            tramites_con_otra_ventanilla.append(tramite)

    return render_template(
        'admin/asignar_tramite_ventanilla.html',
        ventanilla=ventanilla,
        tramites_ventanilla=tramites_ventanilla,
        tramites_sin_ventanilla=tramites_sin_ventanilla,
        tramites_con_otra_ventanilla=tramites_con_otra_ventanilla
    )


@admin_bp.route('/ventanillas/<int:id_ventanilla>/tramites/<int:id_tramite>', methods=['POST'])
@login_required
@role_required("admin")
def asignar_tramite_ventanilla(id_ventanilla, id_tramite):
    redirect_to = request.form.get('next')

    ventanilla = VentanillaService.get_ventanilla_by_id(id_ventanilla)
    tramite = TramiteService.get_tramite_by_id(id_tramite)

    if not ventanilla or not tramite:
        flash('Ventanilla o trámite no encontrados', 'error')
        return redirect(redirect_to)

    _, error = TramiteService.asignar_tramite_a_ventanilla(
        id_tramite,
        id_ventanilla
    )

    if error:
        flash(error, 'danger')
    else:
        flash('Trámite asignado correctamente a la ventanilla', 'success')
    
    return redirect(redirect_to)


@admin_bp.route('/ventanillas/<int:id_ventanilla>/tramites/<int:id_tramite>/delete', methods=['POST'])
@login_required
@role_required("admin")
def desasignar_tramite_ventanilla(id_ventanilla, id_tramite):
    redirect_to = request.form.get('next')

    tramite = TramiteService.get_tramite_by_id(id_tramite)

    if not tramite:
        flash('Trámite no encontrado', 'error')
        return redirect(redirect_to)

    _, error = TramiteService.desasignar_tramite_de_ventanilla(
        id_tramite
    )

    if error:
        flash(error, 'danger')
    else:
        flash('Trámite desasignado correctamente de la ventanilla', 'success')

    return redirect(redirect_to)


@admin_bp.route('/tramites/asignar-usuario/<int:id_tramite>', methods=['GET'])
@login_required
@role_required("admin")
def asignar_usuario_tramite(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)

    todos_usuarios = UserService.get_usuarios_by_role('ventanilla')

    usuarios_ids_asignados = AsignacionService.get_usuarios_by_tramite(id_tramite)

    usuarios_asignados = [u for u in todos_usuarios if u.id_usuario in usuarios_ids_asignados]
    usuarios_sin_asignar = [u for u in todos_usuarios if u.id_usuario not in usuarios_ids_asignados]

    return render_template(
        'admin/asignar_usuario_tramite.html',
        tramite=tramite,
        usuarios_asignados=usuarios_asignados,
        usuarios_sin_asignar=usuarios_sin_asignar
    )


@admin_bp.route('/tramites/asignar-usuario/<int:id_tramite>/<int:id_usuario>', methods=['POST'])
@login_required
@role_required("admin")
def asignar_usuario_tramite_post(id_tramite, id_usuario):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    usuario = UserService.get_user_by_id(id_usuario)

    redirect_to = request.form.get('next')

    if not tramite or not usuario:
        flash('Trámite o usuario no encontrado', 'danger')
        return redirect(redirect_to or url_for('admin.dashboard'))

    usuarios_ids_asignados = AsignacionService.get_usuarios_by_tramite(id_tramite)

    if id_usuario in usuarios_ids_asignados:
        flash('El usuario ya está asignado a este trámite', 'warning')
        return redirect(redirect_to)

    _, error = AsignacionService.create_asignacion(id_tramite, id_usuario)

    if error:
        flash(error, 'danger')
    else:
        flash('Usuario asignado correctamente al trámite', 'success')

    return redirect(redirect_to)


@admin_bp.route('/tramites/desasignar-usuario/<int:id_tramite>/<int:id_usuario>', methods=['POST'])
@login_required
@role_required("admin")
def desasignar_usuario_tramite(id_tramite, id_usuario):
    redirect_to = request.form.get('next')

    asignaciones = AsignacionService.get_asignaciones_by_tramite(id_tramite)

    asignacion = next(
        (a for a in asignaciones if a.id_usuario == id_usuario),
        None
    )

    if not asignacion:
        flash('El usuario no está asignado a este trámite', 'warning')
        return redirect(redirect_to)

    if error := AsignacionService.delete_asignacion(asignacion.id_asignacion):
        flash(error, 'danger')
    else:
        flash('Usuario desasignado correctamente del trámite', 'success')

    return redirect(redirect_to)


@admin_bp.route('/tramites/<int:id_tramite>/ventanilla')
@login_required
@role_required("admin")
def tramite_ventanilla(id_tramite):
    tramite = TramiteService.get_tramite_by_id(id_tramite)
    if not tramite:
        flash('Trámite no encontrado', 'danger')
        return redirect(url_for('admin.areas'))

    ventanillas = VentanillaService.get_ventanillas_by_area(tramite.id_area)

    return render_template('admin/form_tramite_ventanilla.html', tramite=tramite, ventanillas=ventanillas)


@admin_bp.route('/users/<int:id_usuario>/tramites')
@login_required
@role_required("admin")
def tramites_usuario(id_usuario):
    usuario = UserService.get_user_by_id(id_usuario)

    asignaciones = AsignacionService.get_asignaciones_by_usuario(id_usuario)

    tramites_asignados_ids = {
        asignacion.id_tramite for asignacion in asignaciones
    }

    tramites_asignados = [
        TramiteService.get_tramite_by_id(tramite_id)
        for tramite_id in tramites_asignados_ids
    ]

    areas = AreaService.get_all_areas()
    tramites_por_area = {}

    for area in areas:
        tramites_area = TramiteService.get_tramites_by_area(area.id_area)

        if tramites_no_asignados := [
            tramite for tramite in tramites_area
            if tramite.id_tramite not in tramites_asignados_ids
        ]:
            tramites_por_area[area] = tramites_no_asignados

    return render_template(
        'admin/user_tramites.html',
        usuario=usuario,
        tramites_asignados=tramites_asignados,
        tramites_por_area=tramites_por_area
    )


@admin_bp.route('/users/<int:id_usuario>/suplentes')
@login_required
@role_required("admin")
def suplentes_usuario(id_usuario):
    usuario = UserService.get_user_by_id(id_usuario)

    suplentes = SuplenteService.get_suplentes_by_usuario(id_usuario)

    suplentes_ids = [
        s.id_suplente_usuario for s in suplentes
    ]

    usuarios_no_asignados = SuplenteService.get_usuarios_disponibles(
        id_usuario=id_usuario,
        excluir_ids=suplentes_ids
    )

    return render_template(
        'admin/suplentes.html',
        usuario=usuario,
        suplentes=suplentes,
        usuarios_no_asignados=usuarios_no_asignados
    )


@admin_bp.route('/users/<int:id_usuario>/suplentes/asignar/<int:id_suplente_usuario>', methods=['POST'])
@login_required
@role_required("admin")
def asignar_suplente(id_usuario, id_suplente_usuario):
    _, error = SuplenteService.create_suplente(
        id_usuario=id_usuario,
        id_suplente_usuario=id_suplente_usuario
    )

    if error:
        flash(error, 'danger')
    else:
        flash('Suplente asignado correctamente', 'success')

    return redirect(url_for('admin.suplentes_usuario', id_usuario=id_usuario))


@admin_bp.route('/suplentes/<int:id_suplente>/eliminar', methods=['POST'])
@login_required
@role_required("admin")
def eliminar_suplente(id_suplente):
    suplente = SuplenteService.get_suplente_by_id(id_suplente)

    if error := SuplenteService.delete_suplente(id_suplente):
        flash(error, 'danger')
    else:
        flash('Suplente desasignado', 'success')

    return redirect(url_for('admin.suplentes_usuario', id_usuario=suplente.id_usuario))


@admin_bp.route("/anuncios")
@login_required
@role_required("admin")
def anuncios():
    return render_template(
        "admin/anuncios.html",
        anuncios=AnuncioService.get_all()
    )


@admin_bp.route("/anuncios/nuevo", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_anuncio():
    if request.method == "POST":

        anuncio, error = AnuncioService.create(
            archivo=request.files.get("archivo"),
            titulo=request.form.get("titulo"),
            tipo=request.form.get("tipo"),
            duracion=request.form.get("duracion", type=int)
        )

        if error:
            flash(error, "error")
            return redirect(request.url)

        flash("Anuncio creado correctamente", "success")
        return redirect(url_for("admin.anuncios"))

    return render_template("admin/form_anuncio.html", anuncio=None)


@admin_bp.route("/anuncios/<int:id_anuncio>/editar", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_anuncio(id_anuncio):
    anuncio = AnuncioService.get_by_id(id_anuncio)
    if not anuncio:
        flash("Anuncio no encontrado", "error")
        return redirect(url_for("admin.anuncios"))

    if request.method == "POST":
        anuncio, error = AnuncioService.update(
            id_anuncio=id_anuncio,
            archivo=request.files.get("archivo"),
            duracion=request.form.get("duracion", type=int),
            activo=bool(request.form.get("activo"))
        )

        if error:
            flash(error, "error")
            return redirect(request.url)

        flash("Anuncio actualizado correctamente", "success")
        return redirect(url_for("admin.anuncios"))

    return render_template("admin/form_anuncio.html", anuncio=anuncio)


@admin_bp.route("/anuncios/<int:id_anuncio>/desactivar", methods=["POST"])
@login_required
@role_required("admin")
def deactivate_anuncio(id_anuncio):
    anuncio, error = AnuncioService.toggle_active(id_anuncio)
    if anuncio:
        flash("Anuncio desactivado correctamente", "success")
    else:
        flash(f"No se pudo desactivar el anuncio: {error}", "error")

    return redirect(url_for("admin.anuncios"))


@admin_bp.route("/anuncios/<int:id_anuncio>/activar", methods=["POST"])
@login_required
@role_required("admin")
def activate_anuncio(id_anuncio):
    anuncio, error = AnuncioService.toggle_active(id_anuncio)
    if anuncio:
        flash("Anuncio activado correctamente", "success")
    else:
        flash(f"No se pudo activar el anuncio: {error}", "error")

    return redirect(url_for("admin.anuncios"))


@admin_bp.route("/anuncios/<int:id_anuncio>/eliminar", methods=["POST"])
@login_required
@role_required("admin")
def delete_anuncio(id_anuncio):
    if AnuncioService.delete(id_anuncio):
        flash("Anuncio eliminado", "success")
    else:
        flash("No se pudo eliminar el anuncio", "error")

    return redirect(url_for("admin.anuncios"))


@admin_bp.get("/respaldos")
@login_required
@role_required("admin")
def respaldos():
    return render_template("admin/respaldos.html")


@admin_bp.post("/respaldos/generar")
@login_required
@role_required("admin")
def generar_respaldo():
    """Inicia el proceso de respaldo en un hilo separado"""
    
    session_id = f"{current_user.id}_{datetime.now().timestamp()}"
    
    backup_progress[session_id] = {
        'status': 'iniciando',
        'message': 'Preparando respaldo...',
        'percentage': 0,
        'zip_path': None,
        'error': None
    }
    
    app = current_app._get_current_object()
    
    def run_backup():
        """Función que se ejecuta en el hilo de fondo"""
        
        with app.app_context():
            def update_progress(message: str, percentage: int):
                """Callback para actualizar el progreso"""
                backup_progress[session_id]['message'] = message
                backup_progress[session_id]['percentage'] = percentage
                backup_progress[session_id]['status'] = 'procesando'
            
            zip_path, error = BackupService.crear_respaldo(progress_callback=update_progress)
            
            if error:
                backup_progress[session_id]['status'] = 'error'
                backup_progress[session_id]['error'] = error
            else:
                backup_progress[session_id]['status'] = 'completado'
                backup_progress[session_id]['zip_path'] = zip_path
    
    thread = threading.Thread(target=run_backup)
    thread.daemon = True
    thread.start()
    
    return redirect(url_for('admin.progreso_respaldo', session_id=session_id))


@admin_bp.get("/respaldos/progreso/<session_id>")
@login_required
@role_required("admin")
def progreso_respaldo(session_id):
    """Página que muestra el progreso del respaldo"""
    return render_template("admin/progreso_respaldo.html", session_id=session_id)


@admin_bp.get("/respaldos/progreso/<session_id>/stream")
@login_required
@role_required("admin")
def stream_progreso(session_id):
    def generate():
        """Generador que envía actualizaciones de progreso"""
        while True:
            if session_id in backup_progress:
                data = backup_progress[session_id]
                yield f"data: {json.dumps(data)}\n\n"
                if data['status'] in ['completado', 'error']:
                    break
            
            time.sleep(0.5)
    
    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'
        }
    )


@admin_bp.get("/respaldos/descargar/<session_id>")
@login_required
@role_required("admin")
def descargar_respaldo(session_id):
    """Descarga el archivo de respaldo generado"""
    
    if session_id not in backup_progress:
        flash("Sesión de respaldo no encontrada", "error")
        return redirect(url_for("admin.respaldos"))
    
    data = backup_progress[session_id]
    
    if data['status'] != 'completado':
        flash("El respaldo aún no ha sido completado", "error")
        return redirect(url_for("admin.respaldos"))
    
    zip_path = data['zip_path']
    
    if not zip_path or not os.path.exists(zip_path):
        flash("Archivo de respaldo no encontrado", "error")
        return redirect(url_for("admin.respaldos"))
    
    del backup_progress[session_id]
    
    response = send_file(
        zip_path,
        as_attachment=True,
        download_name=os.path.basename(zip_path),
        mimetype="application/zip"
    )
    
    return response


def get_default_date_range():
    """Retorna el rango de fechas por defecto (lunes de esta semana - hoy)"""
    hoy = datetime.now().date()
    lunes = hoy - timedelta(days=hoy.weekday())
    return lunes, hoy


def parse_date_range(fecha_inicio_str, fecha_fin_str):
    try:
        if fecha_inicio_str and fecha_fin_str:
            fecha_inicio = datetime.strptime(fecha_inicio_str, "%Y-%m-%d").date()
            fecha_fin = datetime.strptime(fecha_fin_str, "%Y-%m-%d").date()
            
            if fecha_inicio > fecha_fin:
                return None, None, "La fecha de inicio no puede ser mayor a la fecha fin"
            
            if fecha_inicio > datetime.now().date() or fecha_fin > datetime.now().date():
                return None, None, "No se pueden seleccionar fechas futuras"
            
            return fecha_inicio, fecha_fin, None
        else:
            return get_default_date_range() + (None,)
    except ValueError:
        return None, None, "Formato de fecha inválido"


def parse_metricas(metricas_list):

    if not metricas_list:
        return None
    
    if isinstance(metricas_list, str):
        metricas_list = [metricas_list]
    
    config = {
        'incluir_resumen': 'resumen_general' in metricas_list,
        'incluir_estadisticas_areas': 'estadisticas_areas' in metricas_list,
        'incluir_horas_pico': 'horas_pico' in metricas_list,
        'incluir_horas_pico_semanal': 'horas_pico_semanal' in metricas_list,
    }
    
    return config


@admin_bp.route("/estadisticas", methods=["GET"])
@login_required
@role_required("admin")
def estadisticas():
    """Vista simple de generación de reportes"""
    
    fecha_inicio, fecha_fin = get_default_date_range()
    
    return render_template(
        "admin/estadisticas.html",
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        areas=AreaService.get_all_areas()
    )


@admin_bp.route("/estadisticas/generar", methods=["POST"])
@login_required
@role_required("admin")
def generar_reporte():
    """Genera y descarga el reporte según los parámetros seleccionados"""
    
    try:
        fecha_inicio_str = request.form.get("fecha_inicio")
        fecha_fin_str = request.form.get("fecha_fin")
        formato = request.form.get("formato", "excel")
        metricas = request.form.getlist("metricas")
        areas = request.form.getlist("area_ids")
        
        if not metricas:
            flash("Debes seleccionar al menos una métrica para el reporte.", "warning")
            return redirect(url_for('admin.estadisticas'))
        
        if not areas:
            flash("Debes seleccionar al menos un área para el reporte.", "warning")
            return redirect(url_for('admin.estadisticas'))
        
        fecha_inicio, fecha_fin, error = parse_date_range(fecha_inicio_str, fecha_fin_str)
        
        if error:
            flash(error, "error")
            return redirect(url_for('admin.estadisticas'))
        
        fecha_inicio_dt = datetime.combine(fecha_inicio, datetime.min.time())
        fecha_fin_dt = datetime.combine(fecha_fin, datetime.max.time())
        
        config_metricas = parse_metricas(metricas)
        
        reporte = ReportService.generar_reporte_admin_general(
            fecha_inicio=fecha_inicio_dt,
            fecha_fin=fecha_fin_dt,
            area_ids=areas,
            exportar=formato,
            metricas_config=config_metricas
        )
        
        extension = 'xlsx' if formato == 'excel' else 'pdf'
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f'reporte_general_{fecha_inicio}_{fecha_fin}_{timestamp}.{extension}'
        
        mimetype = (
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            if formato == 'excel'
            else 'application/pdf'
        )
        
        return send_file(
            reporte,
            download_name=filename,
            as_attachment=True,
            mimetype=mimetype
        )
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        flash(f"Error al generar el reporte: {str(e)}", "error")
        return redirect(url_for('admin.estadisticas'))
    
    
@admin_bp.get("/temas")
@login_required
@role_required("admin")
def temas():
    """Vista para gestionar los temas de la aplicación"""
    temas = TemaVisualService.get_all()
    return render_template("admin/temas.html", temas=temas)


@admin_bp.get("/temas/crear")
@login_required
@role_required("admin")
def temas_crear():
    """Vista para crear un nuevo tema"""
    temas = TemaVisualService.get_all()
    return render_template("admin/temas_crear.html", temas=temas)


@admin_bp.post("/temas/crear")
@login_required
@role_required("admin")
def temas_crear_post():
    """Vista para crear un nuevo tema"""
    nombre = request.form.get("nombre")
    descripcion = request.form.get("descripcion")
    copiar_de = request.form.get("copiar_de", type=int) or None
    
    tema, error = TemaVisualService.crear_tema(nombre, descripcion, copiar_de)
    
    if error:
        flash(error, "error")
        return redirect(url_for("admin.temas_crear"))
    
    flash("Tema creado exitosamente", "success")
    return redirect(url_for("admin.temas_editar", id_tema=tema.id_tema))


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

@admin_bp.get("/temas/editar/<int:id_tema>")
@login_required
@role_required("admin")
def temas_editar(id_tema):
    """Vista para editar un tema existente"""
    tema = TemaVisualService.get_by_id(id_tema)

    if not tema:
        flash("Tema no encontrado", "error")
        return redirect(url_for("admin.temas"))

    valores = {v.clave: v.valor for v in TemaVisualService.get_valores(id_tema)}

    return render_template("admin/temas_editar.html", tema=tema,
                           estilos_kiosco=ESTILOS_KIOSCO,
                           estilos_pantalla=ESTILOS_PANTALLA,
                           valores=valores)


@admin_bp.post("/temas/editar/<int:id_tema>")
@login_required
@role_required("admin")
def temas_editar_post(id_tema):
    """Vista para editar un tema existente"""
    nombre = request.form.get("nombre")
    descripcion = request.form.get("descripcion")
    
    _, error = TemaVisualService.actualizar_tema(id_tema, nombre, descripcion)
    
    if error:
        flash(error, "error")
        return redirect(url_for("admin.temas_editar", id_tema=id_tema))
    
    flash("Tema actualizado exitosamente", "success")
    return redirect(url_for("admin.temas_editar", id_tema=id_tema))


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

    return redirect(url_for("admin.temas_editar", id_tema=id_tema))


@admin_bp.post("/temas/editar/<int:id_tema>/estilos")
@login_required
@role_required("admin")
def temas_estilos_post(id_tema):
    return _guardar_estilos(id_tema, ESTILOS_KIOSCO)


@admin_bp.post("/temas/editar/<int:id_tema>/estilos-pantalla")
@login_required
@role_required("admin")
def temas_pantalla_post(id_tema):
    return _guardar_estilos(id_tema, ESTILOS_PANTALLA)


@admin_bp.post("/temas/activar/<int:id_tema>")
@login_required
@role_required("admin")
def temas_activar(id_tema):
    """Activa un tema visual"""
    _, error = TemaVisualService.activar_tema(id_tema)
    
    if error:
        flash(error, "error")
    else:
        flash("Tema activado exitosamente", "success")
    
    return redirect(url_for("admin.temas"))


@admin_bp.post("/temas/eliminar/<int:id_tema>")
@login_required
@role_required("admin")
def temas_eliminar(id_tema):
    """Elimina un tema visual"""
    _, error = TemaVisualService.eliminar_tema(id_tema)
    
    if error:
        flash(error, "error")
    else:
        flash("Tema eliminado exitosamente", "success")
    
    return redirect(url_for("admin.temas"))