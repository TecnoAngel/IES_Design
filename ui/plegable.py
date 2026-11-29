"""Apartados plegables: una flechita discreta a la izquierda del título.

    with plegable("clave_unica", "<div>título en HTML</div>"):
        ...cuerpo...

El cuerpo **se ejecuta siempre**; plegado solo se oculta (CSS). Así no se
pierde lo que hay en sus campos y rejillas, y el resto de la página puede usar
lo que se calcula dentro. Lo plegado se recuerda durante la sesión (no va al
proyecto).
"""

from __future__ import annotations

from contextlib import contextmanager
from html import escape

import streamlit as st

CSS = """
<style>
[class*="st-key-plegcab_"] { gap: 0.35rem !important; flex-wrap: nowrap !important; }
[class*="st-key-plegcab_"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-plegcab_"] .pa-sec { margin: 0; border-bottom: none; padding-bottom: 0; }
[class*="st-key-pleg_"] button {
    min-height: 1.5rem !important; height: 1.5rem; width: 1.5rem; padding: 0 !important;
    color: #556170 !important; }
[class*="st-key-pleg_"] button:hover { background: #E4ECF5 !important; color: #0F5CA8 !important; }
</style>
"""


def _alternar(clave: str) -> None:
    plegados = set(st.session_state.get("plegados", set()))
    plegados ^= {clave}
    st.session_state.plegados = plegados


def titulo(texto: str) -> str:
    """Título sencillo de un apartado (el estilo de las secciones)."""
    return f'<div class="pa-sec" role="heading" aria-level="3">{escape(texto)}</div>'


@contextmanager
def plegable(clave: str, titulo_html: str):
    """Cabecera con la flecha y, debajo, el cuerpo. Devuelve si está abierto."""
    abierto = clave not in st.session_state.get("plegados", set())
    with st.container(horizontal=True, vertical_alignment="center", key=f"plegcab_{clave}"):
        st.button(
            "", key=f"pleg_{clave}", type="tertiary",
            icon=":material/expand_more:" if abierto else ":material/chevron_right:",
            help="Plegar" if abierto else "Desplegar",
            on_click=_alternar, args=(clave,),
        )
        st.markdown(titulo_html, unsafe_allow_html=True)
    cuerpo = st.container(key=f"plegcuerpo_{clave}")
    if not abierto:
        st.html(f"<style>.st-key-plegcuerpo_{clave} {{ display: none !important; }}</style>")
    with cuerpo:
        yield abierto
