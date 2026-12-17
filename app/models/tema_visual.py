from app.extensions import db
from .base import BaseModel


class TemaVisual(BaseModel):
    __tablename__ = "tema_visual"

    id_tema = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False, unique=True)
    descripcion = db.Column(db.String(255), nullable=True)
    activo = db.Column(db.Boolean, default=False, nullable=False)

    valores = db.relationship(
        "TemaVisualValor",
        backref="tema",
        cascade="all, delete-orphan",
        lazy="select",
    )