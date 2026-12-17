import os
import re
import shutil
import uuid
from contextlib import suppress

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.extensions import db
from app.licensing import licensed
from app.models import TemaVisual, TemaVisualValor


class TemaVisualService:

    UPLOAD_FOLDER = os.path.join("app", "static", "uploads", "temas")
    REL_FOLDER = "uploads/temas"

    IMAGE_EXT = {"jpg", "jpeg", "png", "webp"}
    MAX_FILE_SIZE = 20 * 1024 * 1024
    MAX_PIXELS = 50_000_000
    MAX_DIM = 8000

    FORMATOS = {
        "webp": ("WEBP", "webp"),
        "png": ("PNG", "png"),
        "jpeg": ("JPEG", "jpg"),
    }
    MODOS = {"cover", "contain", "stretch"}

    # Claves que aceptan imagen o color y pueden cambiar de tipo
    CLAVES_FONDO = {"kiosco.area.fondo", "kiosco.tramite.fondo"}

    COLOR_REGEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
    CLAVE_REGEX = re.compile(r"^[a-z0-9_.\-]{1,80}$")

    @staticmethod
    def _theme_dir(id_tema: int) -> str:
        return os.path.join(TemaVisualService.UPLOAD_FOLDER, str(int(id_tema)))

    @staticmethod
    def _abs_path(rel_path: str) -> str:
        return os.path.join("app", "static", rel_path)

    @staticmethod
    def _valid_color(valor) -> bool:
        return isinstance(valor, str) and bool(
            TemaVisualService.COLOR_REGEX.match(valor.strip())
        )

    @staticmethod
    def _valid_clave(clave) -> bool:
        return isinstance(clave, str) and bool(
            TemaVisualService.CLAVE_REGEX.match(clave)
        )

    @staticmethod
    def _file_size(file: FileStorage) -> int:
        file.stream.seek(0, os.SEEK_END)
        size = file.stream.tell()
        file.stream.seek(0)
        return size

    @staticmethod
    def _delete_file(rel_path):
        """Borra un archivo solo si está dentro de la carpeta de temas."""
        if not rel_path or not rel_path.startswith(TemaVisualService.REL_FOLDER + "/"):
            return

        base = os.path.abspath(TemaVisualService.UPLOAD_FOLDER)
        path = os.path.abspath(TemaVisualService._abs_path(rel_path))

        if os.path.commonpath([base, path]) != base:
            return

        with suppress(Exception):
            if os.path.exists(path):
                os.remove(path)

    @staticmethod
    def _dim(valor, nombre):
        """Valida un ancho/alto opcional. Devuelve (valor, error)."""
        if valor in (None, ""):
            return None, None
        try:
            valor = int(valor)
        except (TypeError, ValueError):
            return None, f"{nombre} inválido"
        if not 1 <= valor <= TemaVisualService.MAX_DIM:
            return None, f"{nombre} debe estar entre 1 y {TemaVisualService.MAX_DIM}"
        return valor, None

    @staticmethod
    def _resize(img: Image.Image, ancho, alto, modo) -> Image.Image:
        if not ancho and not alto:
            return img

        if not (ancho and alto):
            ratio = ancho / img.width if ancho else alto / img.height
            size = (max(1, round(img.width * ratio)), max(1, round(img.height * ratio)))
            return img.resize(size, Image.LANCZOS)

        if modo == "cover":
            return ImageOps.fit(img, (ancho, alto), Image.LANCZOS, centering=(0.5, 0.5))
        if modo == "contain":
            img = img.copy()
            img.thumbnail((ancho, alto), Image.LANCZOS)
            return img
        return img.resize((ancho, alto), Image.LANCZOS)

    @staticmethod
    def _process_and_save(file: FileStorage, id_tema, clave, ancho, alto,
                          modo, formato, calidad):
        """Valida, procesa y guarda la imagen. Devuelve (ruta_relativa, error)."""
        if not file or not file.filename:
            return None, "Archivo inválido"

        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in TemaVisualService.IMAGE_EXT:
            return None, "Formato no permitido"

        if TemaVisualService._file_size(file) > TemaVisualService.MAX_FILE_SIZE:
            return None, "Archivo demasiado grande"

        ancho, error = TemaVisualService._dim(ancho, "Ancho")
        if error:
            return None, error
        alto, error = TemaVisualService._dim(alto, "Alto")
        if error:
            return None, error

        modo = modo or "cover"
        if modo not in TemaVisualService.MODOS:
            return None, f"Modo inválido ({', '.join(sorted(TemaVisualService.MODOS))})"

        formato = (formato or "webp").lower()
        if formato not in TemaVisualService.FORMATOS:
            return None, f"Formato de salida inválido ({', '.join(TemaVisualService.FORMATOS)})"

        try:
            calidad = int(calidad)
        except (TypeError, ValueError):
            return None, "Calidad inválida"
        if not 1 <= calidad <= 100:
            return None, "Calidad debe estar entre 1 y 100"

        try:
            img = Image.open(file.stream)
            if img.format not in ("JPEG", "PNG", "WEBP"):
                return None, "El contenido no es una imagen válida"
            if img.width * img.height > TemaVisualService.MAX_PIXELS:
                return None, "Imagen con demasiados píxeles"
            img = ImageOps.exif_transpose(img)  # respeta orientación de celulares
            img.load()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
            return None, "El contenido no es una imagen válida"

        img = TemaVisualService._resize(img, ancho, alto, modo)

        pil_format, out_ext = TemaVisualService.FORMATOS[formato]

        if pil_format == "JPEG":
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                fondo = Image.new("RGB", img.size, (255, 255, 255))
                fondo.paste(img, mask=img.getchannel("A"))
                img = fondo
            elif img.mode != "RGB":
                img = img.convert("RGB")
            save_kwargs = {"quality": calidad, "optimize": True}
        elif pil_format == "WEBP":
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.getbands() or img.mode == "P" else "RGB")
            save_kwargs = {"quality": calidad, "method": 4}
        else:  # PNG
            if img.mode not in ("RGB", "RGBA", "L", "LA"):
                img = img.convert("RGBA")
            save_kwargs = {}

        folder = TemaVisualService._theme_dir(id_tema)
        os.makedirs(folder, exist_ok=True)

        base = secure_filename(clave.replace(".", "_")) or "imagen"
        final_name = f"{base}_{uuid.uuid4().hex}.{out_ext}"
        final_path = os.path.join(folder, final_name)

        try:
            img.save(final_path, pil_format, **save_kwargs)
        except Exception:
            with suppress(Exception):
                os.remove(final_path)
            return None, "Error al procesar la imagen"

        return f"{TemaVisualService.REL_FOLDER}/{int(id_tema)}/{final_name}", None

    @staticmethod
    def _get_valor(id_tema, clave):
        return TemaVisualValor.query.filter_by(id_tema=id_tema, clave=clave).first()

    @staticmethod
    def get_tema_activo():
        return TemaVisual.query.filter_by(activo=True).first()

    @staticmethod
    def get_config(id_tema=None, prefijo=None) -> dict:
        """
        {clave: valor} del tema activo (o del indicado). Si no hay tema,
        devuelve {} y las vistas usan sus valores de fábrica:

            cfg = TemaVisualService.get_config(prefijo="kiosco.")
            color = cfg.get("kiosco.color_principal", "#0d6efd")

        """
        tema = (
            TemaVisual.query.get(id_tema) if id_tema
            else TemaVisualService.get_tema_activo()
        )
        if not tema:
            return {}

        query = TemaVisualValor.query.filter_by(id_tema=tema.id_tema)
        if prefijo:
            like = prefijo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            query = query.filter(TemaVisualValor.clave.like(like, escape="\\"))

        return {v.clave: v.valor for v in query.all() if v.valor}

    @staticmethod
    def get_valores(id_tema):
        """Lista completa de valores de un tema (para el panel de administración)."""
        return TemaVisualValor.query.filter_by(id_tema=id_tema).order_by(
            TemaVisualValor.clave
        ).all()

    @staticmethod
    def get_all():
        return TemaVisual.query.order_by(TemaVisual.id_tema.asc()).all()

    @staticmethod
    def get_by_id(id_tema):
        return TemaVisual.query.get(id_tema)

    @staticmethod
    @licensed
    def crear_tema(nombre, descripcion=None, copiar_de=None):

        nombre = (nombre or "").strip()
        if not nombre:
            return None, "Nombre requerido"
        if TemaVisual.query.filter_by(nombre=nombre).first():
            return None, "Ya existe un tema con ese nombre"

        origen = None
        if copiar_de:
            origen = TemaVisual.query.get(copiar_de)
            if not origen:
                return None, "Tema origen no encontrado"

        tema = TemaVisual(
            nombre=nombre,
            descripcion=(descripcion or "").strip() or None,
            activo=TemaVisual.query.count() == 0,
        )

        try:
            db.session.add(tema)
            db.session.flush()  # obtiene id_tema

            if origen:
                for v in origen.valores:
                    nuevo_valor = v.valor
                    if v.tipo == "imagen" and v.valor:
                        nuevo_valor = TemaVisualService._copy_image(v.valor, tema.id_tema)
                    db.session.add(TemaVisualValor(
                        id_tema=tema.id_tema,
                        clave=v.clave,
                        tipo=v.tipo,
                        valor=nuevo_valor,
                    ))

            db.session.commit()
        except Exception:
            db.session.rollback()
            if tema.id_tema:
                shutil.rmtree(TemaVisualService._theme_dir(tema.id_tema), ignore_errors=True)
            return None, "Error al crear el tema"

        return tema, None

    @staticmethod
    def _copy_image(rel_path, id_tema_destino):
        src = TemaVisualService._abs_path(rel_path)
        if not os.path.exists(src):
            return None

        folder = TemaVisualService._theme_dir(id_tema_destino)
        os.makedirs(folder, exist_ok=True)

        name = os.path.basename(rel_path)
        stem, ext = os.path.splitext(name)
        stem = stem.rsplit("_", 1)[0] if "_" in stem else stem
        new_name = f"{stem}_{uuid.uuid4().hex}{ext}"

        shutil.copy2(src, os.path.join(folder, new_name))
        return f"{TemaVisualService.REL_FOLDER}/{int(id_tema_destino)}/{new_name}"

    @staticmethod
    @licensed
    def actualizar_tema(id_tema, nombre=None, descripcion=None):
        tema = TemaVisual.query.get(id_tema)
        if not tema:
            return None, "No encontrado"

        if nombre is not None:
            nombre = nombre.strip()
            if not nombre:
                return None, "Nombre requerido"
            existe = TemaVisual.query.filter(
                TemaVisual.nombre == nombre, TemaVisual.id_tema != id_tema
            ).first()
            if existe:
                return None, "Ya existe un tema con ese nombre"
            tema.nombre = nombre

        if descripcion is not None:
            tema.descripcion = descripcion.strip() or None

        db.session.commit()
        return tema, None

    @staticmethod
    @licensed
    def activar_tema(id_tema):
        """Activa un tema y desactiva los demás (ej. pasar a 'Navideño')."""
        tema = TemaVisual.query.get(id_tema)
        if not tema:
            return None, "No encontrado"

        TemaVisual.query.filter(TemaVisual.id_tema != id_tema).update({"activo": False})
        tema.activo = True
        db.session.commit()
        return tema, None

    @staticmethod
    @licensed
    def eliminar_tema(id_tema):
        tema = TemaVisual.query.get(id_tema)
        if not tema:
            return False, "No encontrado"
        if tema.activo:
            return False, "No se puede eliminar el tema activo"

        db.session.delete(tema)  # borra sus valores en cascada
        db.session.commit()

        shutil.rmtree(TemaVisualService._theme_dir(id_tema), ignore_errors=True)
        return True, None

    @staticmethod
    @licensed
    def set_color(id_tema, clave, valor):
        if not TemaVisual.query.get(id_tema):
            return None, "Tema no encontrado"
        if not TemaVisualService._valid_clave(clave):
            return None, "Clave inválida (a-z, 0-9, _ . -)"
        if not TemaVisualService._valid_color(valor):
            return None, "Color inválido (usa formato #RRGGBB)"

        item = TemaVisualService._get_valor(id_tema, clave)
        if item and item.tipo != "color" and clave not in TemaVisualService.CLAVES_FONDO:
            return None, f"'{clave}' ya existe como {item.tipo}"

        ruta_anterior = item.valor if item and item.tipo == "imagen" else None
        if not item:
            item = TemaVisualValor(id_tema=id_tema, clave=clave, tipo="color")
            db.session.add(item)

        item.tipo = "color"
        item.valor = valor.strip().lower()
        db.session.commit()

        # Si el fondo era una imagen, se borra cuando el color ya quedó en BD
        TemaVisualService._delete_file(ruta_anterior)
        return item, None

    @staticmethod
    @licensed
    def set_image(id_tema, clave, archivo, ancho=None, alto=None,
                  modo="cover", formato="webp", calidad=85):

        if not TemaVisual.query.get(id_tema):
            return None, "Tema no encontrado"
        if not TemaVisualService._valid_clave(clave):
            return None, "Clave inválida (a-z, 0-9, _ . -)"

        item = TemaVisualService._get_valor(id_tema, clave)
        if item and item.tipo != "imagen" and clave not in TemaVisualService.CLAVES_FONDO:
            return None, f"'{clave}' ya existe como {item.tipo}"

        ruta, error = TemaVisualService._process_and_save(
            archivo, id_tema, clave, ancho, alto, modo, formato, calidad
        )
        if error:
            return None, error

        ruta_anterior = item.valor if item and item.tipo == "imagen" else None
        if not item:
            item = TemaVisualValor(id_tema=id_tema, clave=clave, tipo="imagen")
            db.session.add(item)
        item.tipo = "imagen"
        item.valor = ruta

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            TemaVisualService._delete_file(ruta)
            return None, "Error al guardar la configuración"

        # La anterior se borra solo cuando la nueva ya quedó en BD
        TemaVisualService._delete_file(ruta_anterior)
        return item, None

    @staticmethod
    @licensed
    def quitar_valor(id_tema, clave):
        """Quita un valor del tema (la vista vuelve a su valor de fábrica)."""
        item = TemaVisualService._get_valor(id_tema, clave)
        if not item:
            return True, None

        ruta = item.valor if item.tipo == "imagen" else None
        db.session.delete(item)
        db.session.commit()

        TemaVisualService._delete_file(ruta)
        return True, None