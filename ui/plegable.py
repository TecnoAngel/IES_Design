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
/* Caja de cada apartado: borde fino gris, sin esquinas, y la cabecera separada del cuerpo por una línea. */
[class*="st-key-plegcaja_"] { border: 1px solid #B9C4D1; border-radius: 0; background: #fff;
    padding: 0.7rem 1rem 0.9rem 1rem; margin-bottom: 1rem; gap: 0.6rem !important; }
[class*="st-key-plegcaja_"] [class*="st-key-plegcab_"] { padding-bottom: 0.55rem; border-bottom: 1px solid var(--c-linea); }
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
def plegable(clave: str, titulo_html: str, caja: bool = True):
    """Cabecera con la flecha y, debajo, el cuerpo. Devuelve si está abierto.
    ``caja=False`` si quien lo llama ya lo mete en su propio recuadro."""
    if caja:
        with st.container(key=f"plegcaja_{clave}"):
            with _plegable(clave, titulo_html) as abierto:
                yield abierto
    else:
        with _plegable(clave, titulo_html) as abierto:
            yield abierto


@contextmanager
def _plegable(clave: str, titulo_html: str):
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
