from app.extensions import db
from .base import BaseModel


class TemaVisualValor(BaseModel):
    __tablename__ = "tema_visual_valor"
    __table_args__ = (
        db.UniqueConstraint("id_tema", "clave", name="uq_tema_visual_valor_clave"),
    )

    id_valor = db.Column(db.Integer, primary_key=True)
    id_tema = db.Column(
        db.Integer,
        db.ForeignKey("tema_visual.id_tema", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    clave = db.Column(db.String(80), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)
    valor = db.Column(db.String(500), nullable=True)