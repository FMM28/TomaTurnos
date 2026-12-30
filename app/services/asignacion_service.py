from typing import List, Optional, Tuple

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.sql import exists, or_, select

from app.extensions import db
from app.licensing import licensed
from app.models import Asignacion, Atencion, Suplente, Usuario


class AsignacionService:
    
    @staticmethod
    @licensed
    def get_asignaciones_by_tramite(tramite_id: int) -> List[Asignacion]:
        """Obtiene todas las asignaciones de un trámite específico"""
        try:
            return Asignacion.query.filter_by(id_tramite=tramite_id).order_by(Asignacion.id_asignacion).all()
        except SQLAlchemyError as e:
            print(f"Error al obtener asignaciones del trámite {tramite_id}: {e}")
            return []
    
    @staticmethod
    def get_asignacion_by_id(asignacion_id: int) -> Optional[Asignacion]:
        """Obtiene una asignación por su ID"""
        try:
            return Asignacion.query.get(asignacion_id)
        except SQLAlchemyError as e:
            print(f"Error al obtener asignación {asignacion_id}: {e}")
            return None
        
    @staticmethod
    def get_asignaciones_by_usuario(usuario_id: int) -> List[Asignacion]:
        """Obtiene todas las asignaciones de un usuario específico"""
        try:
            return Asignacion.query.filter_by(id_usuario=usuario_id).order_by(Asignacion.id_asignacion).all()
        except SQLAlchemyError as e:
            print(f"Error al obtener asignaciones del usuario {usuario_id}: {e}")
            return []
        
    @staticmethod
    def get_usuarios_by_tramite(tramite_id: int) -> List[int]:
        """Obtiene los IDs de los usuarios asignados a un trámite específico"""
        try:
            asignaciones = Asignacion.query.filter_by(id_tramite=tramite_id).all()
            return [asignacion.id_usuario for asignacion in asignaciones]
        except SQLAlchemyError as e:
            print(f"Error al obtener usuarios del trámite {tramite_id}: {e}")
            return []
    
    @staticmethod
    @licensed
    def create_asignacion(id_tramite: int, id_usuario: int) -> Tuple[Optional[Asignacion], Optional[str]]:
        """Crea una nueva asignación"""
        try:
            nueva_asignacion = Asignacion(
                id_tramite=id_tramite,
                id_usuario=id_usuario
            )
            db.session.add(nueva_asignacion)
            db.session.commit()
            return nueva_asignacion, None
        except SQLAlchemyError as e:
            db.session.rollback()
            error_msg = f"Error al crear asignación: {e}"
            print(error_msg)
            return None, error_msg
        
    @staticmethod
    @licensed
    def delete_asignacion(asignacion_id: int) -> Optional[str]:
        """Elimina una asignación por su ID"""
        try:
            asignacion = Asignacion.query.get(asignacion_id)
            if not asignacion:
                return "Asignación no encontrada."
            
            db.session.delete(asignacion)
            db.session.commit()
            return None
        except SQLAlchemyError as e:
            db.session.rollback()
            error_msg = f"Error al eliminar asignación: {e}"
            print(error_msg)
            return error_msg
        
    @staticmethod
    def _marcar_turno_activo(usuarios: List[Usuario]) -> None:
        """
        Marca a quienes no pueden recibir otro turno: ya tienen uno en curso
        o su ventanilla está ocupada por otro usuario
        """
        activas = (
            db.session.query(Atencion.id_usuario, Atencion.id_ventanilla)
            .filter(Atencion.estado.in_(["atendiendo", "llamado"]))
            .all()
        )
        ids_usuarios = {a.id_usuario for a in activas}
        ids_ventanillas = {a.id_ventanilla for a in activas}

        for usuario in usuarios:
            usuario.tiene_turno_activo = (
                usuario.id_usuario in ids_usuarios
                or usuario.id_ventanilla in ids_ventanillas
            )

    @staticmethod
    @licensed
    def get_usuarios_disponibles_para_tramite(id_tramite: int) -> List[Usuario]:

        suplente_activo_para_usuario = (
            db.session.query(Suplente.id_suplente)
            .filter(Suplente.id_usuario == Usuario.id_usuario)
            .exists()
        )

        usuarios_que_cubre = (
            select(Suplente.id_usuario)
            .where(Suplente.id_suplente_usuario == Usuario.id_usuario)
        )

        usuarios = (
            db.session.query(Usuario)
            .join(Asignacion, Asignacion.id_tramite == id_tramite)
            .filter(
                Usuario.role == "ventanilla",
                Usuario.deleted_at.is_(None),
                Usuario.id_ventanilla.isnot(None),

                db.or_(
                    db.and_(
                        Asignacion.id_usuario == Usuario.id_usuario,
                        ~suplente_activo_para_usuario
                    ),

                    Asignacion.id_usuario.in_(usuarios_que_cubre)
                )
            )
            .distinct()
            .all()
        )

        AsignacionService._marcar_turno_activo(usuarios)

        return usuarios
    
    @staticmethod
    @licensed
    def get_usuarios_disponibles_del_area(
        id_area: int,
        excluir_ids: List[int]
    ) -> List[Usuario]:

        try:
            suplente_activo_para_usuario = (
                db.session.query(Suplente.id_suplente)
                .filter(Suplente.id_usuario == Usuario.id_usuario)
                .exists()
            )

            usuarios = (
                db.session.query(Usuario)
                .filter(
                    Usuario.area_id == id_area,
                    Usuario.role == "ventanilla",
                    Usuario.deleted_at.is_(None),
                    Usuario.id_ventanilla.isnot(None),
                    ~suplente_activo_para_usuario,
                    Usuario.id_usuario.notin_(excluir_ids)
                )
                .all()
            )
            AsignacionService._marcar_turno_activo(usuarios)

            return usuarios

        except SQLAlchemyError as e:
            print(f"Error al obtener usuarios del área {id_area}: {e}")
            return []
