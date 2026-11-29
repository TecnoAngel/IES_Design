"""Pestaña «Gráficos y distribuciones» (Diseño de la programación), en dos
apartados plegables:

    pintar()           ← lo llama app.py
      ├─ _grafico()      distribución por UNA columna: tabla y gráfica
      └─ tabla_dinamica()  tabla resumen por las columnas que se elijan, por niveles
                           (también se usa en «Ajuste de pesos»)

Los cálculos están en ``tools/distribuciones.py``. Lo elegido se recuerda en la
sesión (no va al proyecto).
"""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from tools import distribuciones as dist
from tools.situaciones_informe import (
    build_bar_png,
    build_html_table_copy_html,
    build_image_copy_html,
    build_pie_png_simple,
    render_word_table_html,
)
from ui.plegable import plegable, titulo

MAX_SECTORES = 12  # con más opciones la tarta no se lee: barras

# (título de la gráfica, rótulo de la leyenda, cabecera de la tabla)
_TEXTOS = {
    "col:IE": ("Peso por instrumento de evaluación", "Instrumento", "Instrumento de evaluación"),
}


def _guardar(destino: str, key: str) -> None:
    st.session_state[destino] = st.session_state.get(key)


def _grafico(il_rows, categorias, ce_p, titulos_sa: dict, tabla_html) -> None:
    ss = st.session_state
    cols = dist.columnas(il_rows, categorias)
    if not cols:
        st.info("Aún no hay indicadores de logro con datos que repartir.")
        return
    actual = ss.get("dist_col")
    ss.dist_w_col = actual if actual in cols else next(iter(cols))
    c_sel, _ = st.columns([2, 2.3], gap="large")
    col = c_sel.selectbox(
        "Distribución por", list(cols), key="dist_w_col",
        format_func=lambda c: cols[c]["nombre"] if c in cols else str(c),
        on_change=_guardar, args=("dist_col", "dist_w_col"),
    )
    nombre = cols[col]["nombre"]
    grafica, leyenda, cabecera = _TEXTOS.get(col, (f"Peso por {nombre}", nombre, nombre))
    datos, sin_valor = dist.distribucion(il_rows, categorias, ce_p, col)
    if col == "col:SA":
        datos = [(f"{k}: {titulos_sa[k]}" if titulos_sa.get(k) else k, v) for k, v in datos]

    headers = [cabecera, "% acumulado"]
    rows = [[k, dist.pct(v)] for k, v in datos]
    rows.append(["Total", dist.pct(sum(v for _, v in datos))])

    izq, der = st.columns([2, 2.3], gap="large")
    with izq:
        st.markdown(tabla_html(headers, rows, alto=520), unsafe_allow_html=True)
        if sin_valor > 0.005:
            st.caption(f"Quedan fuera los indicadores sin valor en esta columna ({dist.pct(sin_valor)}).")
        components.html(
            build_html_table_copy_html(
                render_word_table_html(headers, rows),
                btn_id="dist-copy-tab", fn="distCopyTab", label="Copiar tabla (Word)",
            ),
            height=40,
        )
    with der:
        etiquetas, valores = [k for k, _ in datos], [v / 100 for _, v in datos]
        if len(datos) > MAX_SECTORES:
            png = build_bar_png(etiquetas, valores, titulo=grafica)
        else:
            png = build_pie_png_simple(etiquetas, valores, titulo=grafica, leyenda=leyenda)
        st.image(png, use_container_width=True)
        g1, g2 = st.columns(2)
        with g1:
            components.html(build_image_copy_html(png), height=40)
        with g2:
            st.download_button(
                "Descargar PNG", data=png, file_name="distribucion_pesos.png",
                mime="image/png", key="dl_dist_png",
            )


def tabla_dinamica(il_rows, categorias, ce_p, *, prefijo: str) -> None:
    """Tabla resumen por niveles. ``prefijo`` distingue las dos pantallas que
    la usan (cada una recuerda lo suyo)."""
    ss = st.session_state
    cols = dist.columnas(il_rows, categorias)
    if not cols:
        st.info("Aún no hay indicadores de logro con datos que resumir.")
        return
    destino, key = f"{prefijo}_niveles", f"{prefijo}_w_niveles"
    guardado = ss.get(destino)
    if guardado is None:  # de entrada, las categorías (o el instrumento)
        guardado = [c for c in cols if c.startswith("cat:")] or [next(iter(cols))]
    ss[key] = [c for c in guardado if c in cols]
    niveles = st.multiselect(
        "Agrupar por (el orden en que se eligen son los niveles)", list(cols), key=key,
        format_func=lambda c: cols[c]["nombre"] if c in cols else str(c),
        placeholder="Elige una o varias columnas",
        on_change=_guardar, args=(destino, key),
    )
    if not niveles:
        st.caption("Elige al menos una columna.")
        return
    tabla = dist.tabla_dinamica_html(
        dist.tabla_dinamica(il_rows, categorias, ce_p, niveles),
        [cols[c]["nombre"] for c in niveles],
        con_ce="col:CE" not in niveles,
    )
    st.markdown(f'<div style="overflow-x:auto;margin-bottom:0.4rem">{tabla}</div>',
                unsafe_allow_html=True)
    components.html(
        build_html_table_copy_html(
            tabla, btn_id=f"{prefijo}-copy-din", fn=f"{prefijo}CopyDin", label="Copiar tabla (Word)",
        ),
        height=40,
    )


def pintar(il_rows, ce_p, sits, *, tabla_html) -> None:
    """``tabla_html(cabeceras, filas, alto=)`` viene de ``app.py``."""
    categorias = st.session_state.get("il_categorias", [])
    titulos_sa = {f"SA {s.sa}": s.dsa for s in sits if s.sa}
    with plegable("dist_graf", titulo("Distribución y gráfica")):
        _grafico(il_rows, categorias, ce_p, titulos_sa, tabla_html)
    with plegable("dist_din", titulo("Tabla resumen por niveles")):
        tabla_dinamica(il_rows, categorias, ce_p, prefijo="dist")
