from flask import Blueprint, render_template

from app.services.tema_visual_service import TemaVisualService

anuncios_bp = Blueprint("anuncios", __name__, url_prefix="/anuncios")

@anuncios_bp.route("/")
def listar_anuncios():
    cfg = TemaVisualService.get_config(prefijo="pantalla.")
    return render_template("anuncios/pantalla.html", cfg=cfg)