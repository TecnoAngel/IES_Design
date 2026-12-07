"""Página «Ayuda › Documentación»: una pequeña wiki con los Markdown de ``docs/``.

Para cambiar un texto, edita su ``.md``. Para añadir un apartado, crea otro
``.md`` en ``docs/``: sale en el índice por orden de nombre de archivo
(``01_…``, ``02_…``) y su título es la primera línea que empiece por «# ».
Los enlaces entre archivos no funcionan: se navega con el índice.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

DOCS = Path(__file__).resolve().parent.parent / "docs"

# Títulos más contenidos que los de Streamlit, para leer de seguido.
CSS = """
<style>
.st-key-wiki h1 { font-size: 1.6rem; padding-top: 0; color: var(--c-azul); }
.st-key-wiki h2 { font-size: 1.2rem; }
.st-key-wiki h3 { font-size: 1.02rem; }
</style>
"""


def _apartados() -> dict[str, tuple[str, str]]:
    """{archivo: (título, texto)} en el orden del índice."""
    salida = {}
    for ruta in sorted(DOCS.glob("*.md")):
        texto = ruta.read_text(encoding="utf-8-sig")
        titulo = next((l[2:].strip() for l in texto.splitlines() if l.startswith("# ")), ruta.stem)
        salida[ruta.name] = (titulo, texto)
    return salida


def _recordar() -> None:
    st.session_state.ayuda_doc = st.session_state.ayuda_w_doc


def pintar() -> None:
    ss = st.session_state
    apartados = _apartados()
    if not apartados:
        st.info("No hay documentación en la carpeta «docs».")
        return
    # La elección se guarda aparte: Streamlit olvida la del widget al cambiar de página.
    ss.ayuda_w_doc = ss.get("ayuda_doc") if ss.get("ayuda_doc") in apartados else next(iter(apartados))

    indice, cuerpo = st.columns([1, 3.2], gap="large")
    elegido = indice.radio(
        "Índice", list(apartados), key="ayuda_w_doc",
        format_func=lambda a: apartados[a][0] if a in apartados else str(a),
        on_change=_recordar,
    )
    with cuerpo, st.container(key="wiki"):
        st.markdown(CSS, unsafe_allow_html=True)
        st.markdown(apartados[elegido][1])
