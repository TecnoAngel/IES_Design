"""Página «Ayuda › Tutorial»: animaciones en HTML de la carpeta ``tutoriales/``.

``motor.css`` y ``motor.js`` son comunes (escenario apaisado, piezas y botones).
Cada caso es un ``.html`` que los enlaza y añade sus datos y escenas. Para añadir
otro, copia uno y cambia las escenas: sale en el selector por orden de nombre
(``01_…``, ``02_…``) y con el nombre de su ``<title>``. GSAP y las letras se
cargan de internet.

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


def _montar(ruta: Path) -> str:
    """El HTML del caso con el motor común metido dentro (el iframe no puede
    pedir archivos sueltos del disco)."""
    html = ruta.read_text(encoding="utf-8-sig")
    for etiqueta, archivo, marca in (
        ('<link rel="stylesheet" href="motor.css">', "motor.css", "style"),
        ('<script src="motor.js"></script>', "motor.js", "script"),
    ):
        codigo = (TUTORIALES / archivo).read_text(encoding="utf-8-sig")
        html = html.replace(etiqueta, f"<{marca}>\n{codigo}\n</{marca}>")
    return html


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
    st.iframe(_montar(casos[elegido][1]), height="content")
