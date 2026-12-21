from urllib.parse import urljoin, urlsplit

from flask import redirect, request, url_for


def redirigir_a_next(endpoint, **valores):
    """Redirige al campo `next` del formulario si apunta a este mismo sitio.

    Si falta o apunta a otro dominio, redirige al endpoint indicado.
    """
    destino = request.form.get("next", "").strip()

    if destino:
        try:
            url = urlsplit(urljoin(request.base_url, destino))
        except ValueError:
            url = None

        if url and url.scheme in ("http", "https") and url.netloc == request.host:
            ruta = "/" + url.path.lstrip("/\\")
            if url.query:
                ruta += f"?{url.query}"
            if url.fragment:
                ruta += f"#{url.fragment}"
            return redirect(ruta)

    return redirect(url_for(endpoint, **valores))
