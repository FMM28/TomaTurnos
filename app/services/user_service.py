from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.licensing import licensed
from app.models import Atencion, Usuario
from app.models.ventanilla import Ventanilla


class UserService:

    @staticmethod
    def get_all_users(include_deleted: bool = False) -> List[Usuario]:
        """Obtiene todos los usuarios activos"""
        try:
            query = Usuario.query

            if not include_deleted:
                query = query.filter(Usuario.deleted_at.is_(None))

            return query.order_by(Usuario.id_usuario).all()
        except SQLAlchemyError as e:
            print(f"Error al obtener usuarios: {e}")
            return []

    @staticmethod
    def get_user_by_id(user_id: int, include_deleted: bool = False) -> Optional[Usuario]:
        """Obtiene un usuario por ID"""
        try:
            query = Usuario.query.filter_by(id_usuario=user_id)

            if not include_deleted:
                query = query.filter(Usuario.deleted_at.is_(None))

            return query.first()
        except SQLAlchemyError as e:
            print(f"Error al obtener usuario {user_id}: {e}")
            return None
        
    @staticmethod
    def get_user_by_username(username: str, include_deleted: bool = False) -> Optional[Usuario]:
        """Obtiene un usuario por username"""
        try:
            query = Usuario.query.filter_by(username=username)

            if not include_deleted:
                query = query.filter(Usuario.deleted_at.is_(None))

            return query.first()
        except SQLAlchemyError as e:
            print(f"Error al obtener usuario con username {username}: {e}")
            return None

    @staticmethod
    @licensed
    def get_usuarios_by_role(role: str) -> List[Usuario]:
        """Obtiene usuarios activos por rol"""
        try:
            return (
                Usuario.query
                .filter_by(role=role)
                .filter(Usuario.deleted_at.is_(None))
                .order_by(Usuario.username)
                .all()
            )
        except SQLAlchemyError as e:
            print(f"Error al obtener usuarios con rol {role}: {e}")
            return []
        
    @staticmethod
    @licensed
    def get_usuarios_by_area(area_id: int) -> List[Usuario]:
        """Obtiene usuarios activos por area"""
        try:
            return (
                Usuario.query
                .filter_by(area_id=area_id)
                .filter_by(role='ventanilla')
                .filter(Usuario.deleted_at.is_(None))
                .order_by(Usuario.username)
                .all()
            )
        except SQLAlchemyError as e:
            print(f"Error al obtener usuarios en el area {area_id}: {e}")
            return []

    @staticmethod
    def username_exists(username: str, exclude_user_id: Optional[int] = None) -> bool:
        """
        Verifica si ya existe un usuario con el username dado.
        """
        query = Usuario.query.filter(
            Usuario.username == username
        )

        if exclude_user_id:
            query = query.filter(Usuario.id_usuario != exclude_user_id)

        return db.session.query(query.exists()).scalar()

    @staticmethod
    def _validar_ventanilla(
        id_ventanilla: Optional[int],
        role: str,
        area_id: Optional[int]
    ) -> Tuple[Optional[int], Optional[str]]:
        """
        Devuelve (id_ventanilla, error). Solo el rol ventanilla puede tener una,
        y debe ser de su misma área.
        """
        if role != "ventanilla" or not id_ventanilla:
            return None, None

        ventanilla = db.session.get(Ventanilla, id_ventanilla)

        if not ventanilla:
            return None, "Ventanilla no encontrada"
        if ventanilla.id_area is None or ventanilla.id_area != area_id:
            return None, "La ventanilla no pertenece al área del usuario"

        return id_ventanilla, None

    @staticmethod
    def _tiene_turno_activo(user_id: int) -> bool:
        return (
            Atencion.query
            .filter(
                Atencion.id_usuario == user_id,
                Atencion.estado.in_(["llamado", "atendiendo"])
            )
            .with_for_update()
            .first()
            is not None
        )

    @staticmethod
    @licensed
    def create_user(
        username: str,
        nombre: str,
        ap_paterno: str,
        role: str,
        area_id: Optional[int],
        password: str,
        ap_materno: Optional[str] = None,
        id_ventanilla: Optional[int] = None
    ) -> Tuple[Optional[Usuario], Optional[str]]:

        try:
            username = username.strip()
            nombre = nombre.strip()
            ap_paterno = ap_paterno.strip()
            ap_materno = ap_materno.strip() if ap_materno else None

            if not username:
                return None, "El nombre de usuario es requerido"
            if not nombre:
                return None, "El nombre es requerido"
            if not ap_paterno:
                return None, "El apellido paterno es requerido"
            if not password:
                return None, "La contraseña es requerida"
            if not role:
                return None, "El rol es requerido"

            if UserService.username_exists(username):
                return None, f"Ya existe un usuario con el nombre de usuario '{username}'"

            id_ventanilla, error = UserService._validar_ventanilla(
                id_ventanilla, role, area_id
            )
            if error:
                return None, error

            user = Usuario(
                username=username,
                nombre=nombre,
                ap_paterno=ap_paterno,
                ap_materno=ap_materno,
                role=role,
                area_id=area_id or None,
                id_ventanilla=id_ventanilla
            )
            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            return user, None

        except SQLAlchemyError as e:
            db.session.rollback()
            return None, f"Error al crear el usuario: {e}"

    @staticmethod
    @licensed
    def update_user(
        user_id: int,
        username: str,
        nombre: str,
        ap_paterno: str,
        role: str,
        area_id: Optional[int],
        id_ventanilla: Optional[int],
        password: Optional[str] = None,
        ap_materno: Optional[str] = None
    ) -> Tuple[Optional[Usuario], Optional[str]]:

        try:
            user = Usuario.query.filter(
                Usuario.id_usuario == user_id,
                Usuario.deleted_at.is_(None)
            ).with_for_update().populate_existing().first()

            if not user:
                return None, "Usuario no encontrado"

            username = username.strip()

            if UserService.username_exists(username, exclude_user_id=user_id):
                return None, f"Ya existe otro usuario con el nombre de usuario '{username}'"

            id_ventanilla, error = UserService._validar_ventanilla(
                id_ventanilla, role, area_id
            )
            if error:
                return None, error

            if (
                id_ventanilla != user.id_ventanilla
                and UserService._tiene_turno_activo(user_id)
            ):
                return None, "No se puede cambiar la ventanilla: el usuario tiene un turno en curso"

            user.username = username
            user.nombre = nombre.strip()
            user.ap_paterno = ap_paterno.strip()
            user.ap_materno = ap_materno.strip() if ap_materno else None
            user.role = role
            user.area_id = area_id or None
            user.id_ventanilla = id_ventanilla

            if password:
                user.set_password(password)

            db.session.commit()
            return user, None

        except SQLAlchemyError as e:
            db.session.rollback()
            return None, f"Error al actualizar el usuario: {e}"

    @staticmethod
    @licensed
    def asignar_ventanilla(
        user_id: int,
        id_ventanilla: Optional[int]
    ) -> Tuple[Optional[Usuario], Optional[str]]:
        """Asigna la ventanilla del usuario; con None se la quita"""
        try:
            user = Usuario.query.filter(
                Usuario.id_usuario == user_id,
                Usuario.deleted_at.is_(None)
            ).with_for_update().populate_existing().first()

            if not user:
                return None, "Usuario no encontrado"

            if id_ventanilla and user.role != "ventanilla":
                return None, "Este usuario no atiende en ventanilla"

            id_ventanilla, error = UserService._validar_ventanilla(
                id_ventanilla, user.role, user.area_id
            )
            if error:
                return None, error

            if (
                id_ventanilla != user.id_ventanilla
                and UserService._tiene_turno_activo(user_id)
            ):
                return None, "No se puede cambiar la ventanilla: el usuario tiene un turno en curso"

            user.id_ventanilla = id_ventanilla
            db.session.commit()
            return user, None

        except SQLAlchemyError as e:
            db.session.rollback()
            return None, f"Error al asignar la ventanilla: {e}"

    @staticmethod
    @licensed
    def delete_user(user_id: int) -> Tuple[bool, Optional[str]]:
        """
        Marca el usuario como eliminado sin borrar registros relacionados
        """
        try:
            user = Usuario.query.filter(
                Usuario.id_usuario == user_id,
                Usuario.deleted_at.is_(None)
            ).first()

            if not user:
                return False, "Usuario no encontrado o ya eliminado"

            if UserService._tiene_turno_activo(user_id):
                return False, "No se puede eliminar: el usuario tiene un turno en curso"

            user.deleted_at = datetime.now()
            user.id_ventanilla = None

            db.session.commit()
            return True, None

        except SQLAlchemyError as e:
            db.session.rollback()
            return False, f"Error al eliminar el usuario: {e}"
