import threading
from datetime import datetime, time
from typing import List, Optional, Tuple

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, socketio
from app.licensing import licensed
from app.models import Atencion, TicketTramite, Usuario
from app.models.ventanilla import Ventanilla
from app.services.turno_service import TurnoService

TIEMPO_LLAMADO = 10

_llamado_timers: dict[int, threading.Timer] = {}


class AtencionService:
    """
    Servicio responsable del ciclo de vida de una atención
    """

    @staticmethod
    @licensed
    def iniciar_atencion(ticket_tramite: TicketTramite, id_usuario: int) -> Tuple[Optional[Atencion], Optional[str]]:

        """
        Llama un turno desde la ventanilla del usuario.

        Bloquea usuario, ventanilla y trámite (en ese orden) para que dos
        peticiones simultáneas no abran dos atenciones ni llamen el mismo turno.
        """
        try:
            usuario = (
                Usuario.query
                .filter(Usuario.id_usuario == id_usuario, Usuario.deleted_at.is_(None))
                .with_for_update()
                .populate_existing()
                .first()
            )

            if not usuario:
                return AtencionService._rechazar("Usuario no encontrado")

            if not usuario.id_ventanilla:
                return AtencionService._rechazar("El usuario no tiene ventanilla asignada")

            ventanilla = (
                Ventanilla.query
                .filter(Ventanilla.id_ventanilla == usuario.id_ventanilla)
                .with_for_update()
                .populate_existing()
                .first()
            )

            ticket_tramite = (
                TicketTramite.query
                .filter(TicketTramite.id_ticket_tramite == ticket_tramite.id_ticket_tramite)
                .with_for_update()
                .populate_existing()
                .first()
            )

            if not ticket_tramite or ticket_tramite.estado != "espera":
                return AtencionService._rechazar(
                    "El turno ya no está en espera, es posible que otro usuario lo haya llamado"
                )

            if AtencionService._get_activa_con_bloqueo(Atencion.id_usuario == id_usuario):
                return AtencionService._rechazar("El usuario ya tiene un turno en curso")

            ocupada = AtencionService._get_activa_con_bloqueo(
                Atencion.id_ventanilla == ventanilla.id_ventanilla
            )
            if ocupada:
                return AtencionService._rechazar(
                    f"{ventanilla.name} está ocupada: {ocupada.usuario.nombre} "
                    f"{ocupada.usuario.ap_paterno} tiene en curso el turno "
                    f"{ocupada.ticket_tramite.ticket.turno}"
                )

            atencion = Atencion(
                id_ticket_tramite=ticket_tramite.id_ticket_tramite,
                id_ventanilla=ventanilla.id_ventanilla,
                id_usuario=id_usuario,
                estado="llamado",
                hora_inicio=datetime.now(),
                id_tramite=ticket_tramite.id_tramite
            )

            ticket_tramite.estado = "llamado"

            db.session.add(atencion)
            db.session.commit()
            
            app = current_app._get_current_object()

            timer = threading.Timer(
                TIEMPO_LLAMADO,
                AtencionService.set_atendiendo,
                args=(app,atencion.id_atencion,)
            )

            _llamado_timers[atencion.id_atencion] = timer
            timer.start()

            return atencion, None

        except SQLAlchemyError as e:
            db.session.rollback()
            return None, str(e)

    @staticmethod
    def _rechazar(mensaje: str) -> Tuple[None, str]:
        """Libera los bloqueos y devuelve el error"""
        db.session.rollback()
        return None, mensaje

    @staticmethod
    def _get_activa_con_bloqueo(condicion) -> Optional[Atencion]:

        return (
            Atencion.query
            .filter(condicion, Atencion.estado.in_(["llamado", "atendiendo"]))
            .with_for_update()
            .first()
        )

    @staticmethod
    def set_atendiendo(app, id_atencion: int) -> None:
        with app.app_context():
            try:
                atencion = Atencion.query.get(id_atencion)

                if not atencion:
                    return

                if atencion.estado != "llamado":
                    return

                atencion.estado = "atendiendo"
                atencion.ticket_tramite.estado = "atendiendo"

                db.session.commit()

                _llamado_timers.pop(id_atencion, None)

                socketio.emit("turnos_en_llamado", TurnoService.get_turnos_en_llamado())

            except SQLAlchemyError:
                db.session.rollback()

    @staticmethod
    @licensed
    def rellamar(atencion: Atencion) -> None:
        app = current_app._get_current_object()
        
        if (timer := _llamado_timers.pop(atencion.id_atencion, None)):
            timer.cancel()

        atencion.estado = "llamado"
        atencion.hora_inicio = datetime.now()
        atencion.ticket_tramite.estado = "llamado"

        db.session.commit()

        socketio.emit("turnos_en_llamado", TurnoService.get_turnos_en_llamado())

        nuevo_timer = threading.Timer(
            TIEMPO_LLAMADO,
            AtencionService.set_atendiendo,
            args=(app,atencion.id_atencion,)
        )

        _llamado_timers[atencion.id_atencion] = nuevo_timer
        nuevo_timer.start()

    @staticmethod
    @licensed
    def finalizar_atencion(
        atencion: Atencion,
        descripcion: Optional[str] = None
    ) -> None:

        if (timer := _llamado_timers.pop(atencion.id_atencion, None)):
            timer.cancel()

        atencion.estado = "finalizado"
        atencion.hora_fin = datetime.now()
        atencion.descripcion_estado = descripcion

        atencion.ticket_tramite.estado = "atendido"

        db.session.commit()

        socketio.emit(
            "turnos_en_llamado",
            TurnoService.get_turnos_en_llamado()
        )
        
    @staticmethod
    @licensed
    def cancelar_atencion(
        atencion: Atencion,
        descripcion: Optional[str] = None
    ) -> None:

        if (timer := _llamado_timers.pop(atencion.id_atencion, None)):
            timer.cancel()

        atencion.estado = "cancelado"
        atencion.hora_fin = datetime.now()
        atencion.descripcion_estado = descripcion

        atencion.ticket_tramite.estado = "cancelado"

        db.session.commit()

        socketio.emit(
            "turnos_en_llamado",
            TurnoService.get_turnos_en_llamado()
        )

    @staticmethod
    @licensed
    def reasignar(
        atencion: Atencion,
        descripcion: Optional[str] = None
    ) -> None:
        
        atencion.estado = "reasignado"
        atencion.hora_fin = datetime.now()
        atencion.descripcion_estado = descripcion

        db.session.commit()

    @staticmethod
    @licensed
    def get_atencion_activa_por_usuario(
        id_usuario: int
    ) -> Optional[Atencion]:

        return (
            Atencion.query
            .filter(
                Atencion.id_usuario == id_usuario,
                Atencion.estado.in_(["llamado", "atendiendo"])
            )
            .order_by(Atencion.hora_inicio.desc())
            .first()
        )

    @staticmethod
    def get_atencion_by_id(id_atencion: int) -> Optional[Atencion]:
        return Atencion.query.get(id_atencion)

    @staticmethod
    def get_turnos_en_llamado(limit: int = 14) -> List[Atencion]:
        return (
            Atencion.query
            .filter(Atencion.estado == "llamado")
            .order_by(Atencion.hora_inicio.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def tiempo_desde_ultimo_llamado(atencion:Atencion) -> int:
        """
        Calcula el tiempo transcurrido desde el último llamado
        """

        ahora = datetime.now()
        return (ahora - atencion.hora_inicio).total_seconds()

    @staticmethod
    def get_atenciones_by_user(id_user: int) -> List[Atencion]:
        hoy = datetime.now().date()

        inicio_dia = datetime.combine(hoy, time.min)
        fin_dia = datetime.combine(hoy, time.max)

        return (
            Atencion.query
            .filter(Atencion.id_usuario == id_user)
            .filter(Atencion.hora_fin >= inicio_dia)
            .filter(Atencion.hora_fin <= fin_dia)
            .filter(Atencion.estado.in_(["finalizado", "reasignado", "cancelado"]))
            .order_by(Atencion.hora_inicio.desc())
            .all()
        )
        
    @staticmethod
    @licensed
    def get_atenciones_activas_por_tramite(id_tramite: int) -> List[Atencion]:
        return db.session.query(Atencion).join(
            TicketTramite, Atencion.id_ticket_tramite == TicketTramite.id_ticket_tramite
        ).filter(
            TicketTramite.id_tramite == id_tramite,
            Atencion.estado.in_(["atendiendo", "llamado"])
        ).all()
        
    @staticmethod
    def usuario_tiene_turno_activo(id_usuario):

        atencion_activa = db.session.query(Atencion).filter(
            Atencion.id_usuario == id_usuario,
            Atencion.estado.in_(["atendiendo", "llamado"])
        ).first()
        
        return atencion_activa is not None
