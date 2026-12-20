"""download-wikipedia: descarga una Wikipedia (sin imágenes) y la sirve sin conexión."""
from __future__ import annotations

import os

__version__ = "0.2.0"

# Wikimedia y Kiwix piden identificar a los clientes automatizados.
# Define DOWNLOAD_WIKIPEDIA_CONTACT con tu email o la URL del repo.
_CONTACT = os.environ.get("DOWNLOAD_WIKIPEDIA_CONTACT", "sin-contacto")
USER_AGENT = f"download-wikipedia/{__version__} (proyecto educativo; contacto: {_CONTACT})"
