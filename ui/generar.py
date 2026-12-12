"""Barra para generar un Word, la misma en las tres páginas de «Generación de
documentos»: Plantilla (desplegable) · Generar Word · Descargar, en una fila.

Guarda en la sesión ``<clave>_docx`` (el último Word generado), ``<clave>_msg``
(el error, si lo hubo) y ``<clave>_tpl`` (la plantilla propia subida).
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import streamlit as st

PLANTILLAS = Path(__file__).resolve().parent.parent / "templates"
MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def barra(clave: str, *, plantilla: str, archivo: str, generar: Callable) -> None:
    """``plantilla``: nombre del .docx por defecto en ``templates/``.
    ``archivo``: nombre con el que se descarga. ``generar(plantilla_subida)``
    devuelve los bytes del Word, o ``None`` si no se ha llegado a generar."""
    ss = st.session_state
    k_docx, k_msg, k_tpl = f"{clave}_docx", f"{clave}_msg", f"{clave}_tpl"
    propia = ss.get(k_tpl)

    with st.container(horizontal=True, vertical_alignment="center", gap="small", key=f"gen_{clave}"):
        with st.popover(f"Plantilla: {propia.name if propia else 'por defecto'}",
                        icon=":material/draft:"):
            # al cambiar de plantilla, el Word ya generado deja de valer
            st.file_uploader("Usar una plantilla propia", type=["docx"], key=k_tpl,
                             on_change=ss.pop, args=(k_docx, None))
            st.download_button(
                "Descargar la plantilla por defecto", data=(PLANTILLAS / plantilla).read_bytes(),
                file_name=plantilla, mime=MIME, key=f"{clave}_tpl_dl", icon=":material/download:",
            )
        if st.button("Generar Word", type="primary", key=f"{clave}_gen", icon=":material/description:"):
            ss[k_msg] = ""
            try:
                nuevo = generar(ss.get(k_tpl))
                if nuevo is not None:
                    ss[k_docx] = nuevo
            except Exception as exc:
                ss[k_msg] = f"No se ha podido generar: {exc}"
                ss.pop(k_docx, None)
        # va después de «Generar»: así se activa en la misma ejecución
        st.download_button(
            "Descargar", data=ss.get(k_docx) or b"", file_name=archivo, mime=MIME,
            key=f"{clave}_dl", icon=":material/download:", disabled=not ss.get(k_docx),
        )
    if ss.get(k_msg):
        st.error(ss[k_msg])
