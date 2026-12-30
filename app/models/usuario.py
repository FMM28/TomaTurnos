from app.extensions import db, bcrypt
from .base import BaseModel
from flask_login import UserMixin

class Usuario(UserMixin, BaseModel):
    __tablename__ = "usuario"

    id_usuario = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(45), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    ap_paterno = db.Column(db.String(45), nullable=False)
    ap_materno = db.Column(db.String(45), nullable=True)
    role = db.Column(db.String(45), nullable=False)
    area_id = db.Column(db.Integer, db.ForeignKey("area.id_area"), nullable=True)

    id_ventanilla = db.Column(
        db.Integer,
        db.ForeignKey(
            "ventanilla.id_ventanilla",
            name="fk_usuario_ventanilla",
            ondelete="SET NULL"
        ),
        nullable=True
    )

    deleted_at = db.Column(db.DateTime, nullable=True)

    asignaciones = db.relationship(
        "Asignacion",
        back_populates="usuario",
        passive_deletes=True
    )

    atenciones = db.relationship(
        "Atencion",
        back_populates="usuario",
        passive_deletes=True
    )

    suplentes_asignados = db.relationship(
        "Suplente",
        foreign_keys="Suplente.id_usuario",
        back_populates="usuario",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    suplencias = db.relationship(
        "Suplente",
        foreign_keys="Suplente.id_suplente_usuario",
        back_populates="suplente_usuario",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    
    area = db.relationship(
        "Area",
        back_populates="usuarios",
        passive_deletes=True
    )

    ventanilla = db.relationship(
        "Ventanilla",
        back_populates="usuarios"
    )

    def set_password(self, raw_password):
        self.password = bcrypt.generate_password_hash(
            raw_password
        ).decode("utf-8")

    def check_password(self, raw_password):
        return bcrypt.check_password_hash(
            self.password,
            raw_password
        )

    def get_id(self):
        return str(self.id_usuario)
    
    @property
    def id(self):
        return self.id_usuario
