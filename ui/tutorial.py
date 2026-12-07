"""Página «Ayuda › Tutorial»: animaciones en HTML de la carpeta ``tutoriales/``.

Cada caso es un ``.html`` con su CSS y su JavaScript dentro. El primero sigue el
estilo del ejemplo «De indicadores a evaluación» y carga GSAP y las letras de
internet. Para añadir otro, crea el archivo: sale en el selector por orden de
nombre (``01_…``, ``02_…``) y con el nombre de su ``<title>``.

Solo se incrustan archivos del propio repositorio (``st.iframe`` ejecuta su
JavaScript: no pasarle nunca HTML subido o escrito por un usuario).
"""

from __future__ import annotations

import re
from pathlib import Path

import streamlit as st

TUTORIALES = Path(__file__).resolve().parent.parent / "tutoriales"


def _casos() -> dict[str, tuple[str, Path]]:
    """{archivo: (título, ruta)} en orden."""
    salida = {}
    for ruta in sorted(TUTORIALES.glob("*.html")):
        m = re.search(r"<title>(.*?)</title>", ruta.read_text(encoding="utf-8-sig"), re.S)
        salida[ruta.name] = (m.group(1).strip() if m else ruta.stem, ruta)
    return salida


def _recordar() -> None:
    if st.session_state.get("tuto_w_caso"):
        st.session_state.tuto_caso = st.session_state.tuto_w_caso


def pintar() -> None:
    ss = st.session_state
    casos = _casos()
    if not casos:
        st.info("No hay tutoriales en la carpeta «tutoriales».")
        return
    elegido = ss.get("tuto_caso") if ss.get("tuto_caso") in casos else next(iter(casos))
    st.markdown(f"#### {casos[elegido][0]}")
    if len(casos) > 1:  # el selector solo hace falta con más de un caso
        ss.tuto_w_caso = elegido
        st.segmented_control(
            "Caso", list(casos), key="tuto_w_caso", label_visibility="collapsed",
            format_func=lambda c: casos[c][0] if c in casos else str(c), on_change=_recordar,
        )
    st.iframe(casos[elegido][1], height="content")
