"""Pestaña «Ajuste de pesos» (Diseño de la programación).

Pantalla compacta, de altura fija aunque haya muchas restricciones::

    [ Qué se ajusta ] [ Mínimo ▾ ] [ estado: grados de libertad, avisos ]
    ┌ restricciones (fichas) + Añadir ───────┐ ┌ resultado ──────────────┐
    │ la restricción elegida: modo, orden,   │ │ CE · IL · Qué más cabe  │
    │ borrar y su tabla de porcentajes       │ │ [Cargar los pesos]      │
    └────────────────────────────────────────┘ └─────────────────────────┘

Los cálculos están en ``tools/ajuste_pesos.py``. La configuración vive en
``st.session_state.ajuste`` (se guarda en el proyecto). No toca los pesos hasta
que se pulsa «Cargar los pesos».
"""

from __future__ import annotations

import hashlib
import json

import pandas as pd
import streamlit as st

from tools import ajuste_pesos as aj

_VARIABLES = {"ambos": "P y PIL", "p": "Solo P", "pil": "Solo PIL"}
_MODOS = {"exacta": "Exacta", "aprox": "Aproximar"}
_ICONOS = {"cumplida": "✓", "aproximada": "≈", "incompatible": "✕", "vacia": "…", "sin_datos": "?"}
_ALTO = 270

CSS = """
<style>
.aj-estado { display:flex; flex-wrap:wrap; gap:6px; align-items:center; min-height:36px; }
.aj-nota { font-size:0.82rem; color:#556170; line-height:1.35; }
</style>
"""


@st.cache_data(show_spinner="Calculando…", max_entries=30)
def _resolver(il_rows, ce_p, ce_list, sits, categorias, config) -> dict:
    return aj.resolver(il_rows, ce_p, ce_list, sits, categorias, config)


def _tag(clase: str, texto: str) -> str:
    return f'<span class="pa-tag {clase}">{texto}</span>'


def _cambiar(cfg: dict) -> None:
    """Guarda la configuración nueva y marca el proyecto como modificado."""
    st.session_state.ajuste = cfg
    st.session_state.pop("prog_out", None)


def _con(cfg: dict, i: int, **cambios) -> dict:
    lista = [dict(r, **cambios) if j == i else r for j, r in enumerate(cfg["restricciones"])]
    return dict(cfg, restricciones=lista)


# ── on_change / on_click ─────────────────────────────────────────────────────
def _al_cambiar_general(campo: str, key: str) -> None:
    valor = st.session_state.get(key)
    if valor is not None:
        _cambiar(dict(st.session_state.ajuste, **{campo: valor}))


def _al_elegir() -> None:
    if st.session_state.get("aj_w_sel") is not None:
        st.session_state.aj_sel = st.session_state.aj_w_sel


def _al_anadir() -> None:
    ss = st.session_state
    col = ss.get("aj_w_add")
    if not col:
        return
    nueva = {"col": col, "modo": "aprox" if col == aj.HORAS else "exacta", "objetivos": {}}
    _cambiar(dict(ss.ajuste, restricciones=ss.ajuste["restricciones"] + [nueva]))
    ss.aj_sel = col
    ss.aj_w_add = None


def _al_cambiar_modo(i: int, key: str) -> None:
    if st.session_state.get(key):
        _cambiar(_con(st.session_state.ajuste, i, modo=st.session_state[key]))


def _mover(i: int, paso: int) -> None:
    lista = list(st.session_state.ajuste["restricciones"])
    j = i + paso
    if 0 <= j < len(lista):
        lista[i], lista[j] = lista[j], lista[i]
        _cambiar(dict(st.session_state.ajuste, restricciones=lista))


def _borrar(i: int) -> None:
    lista = list(st.session_state.ajuste["restricciones"])
    del lista[i]
    _cambiar(dict(st.session_state.ajuste, restricciones=lista))
    st.session_state.pop("aj_sel", None)


def _objetivos(i: int, objetivos: dict) -> None:
    _cambiar(_con(st.session_state.ajuste, i, objetivos=objetivos))


# ── Pantalla ─────────────────────────────────────────────────────────────────
def pintar(il_rows, ce_list, ce_p, sits, *, tabla_html, cargar) -> None:
    """``tabla_html(cabeceras, filas, alto=)`` y ``cargar(p_por_ce, pil_por_il)``
    vienen de ``app.py``."""
    ss = st.session_state
    st.markdown(CSS, unsafe_allow_html=True)
    if ss.pop("ipf_msg", None):
        st.success("Pesos cargados: las tablas y los gráficos ya están actualizados.")

    ss.ajuste = aj.normalizar_config(ss.get("ajuste"))
    cfg = ss.ajuste
    sits_d = [{"SA": s.sa, "HSA": s.hsa} for s in sits]
    res = _resolver(il_rows, ce_p, ce_list, sits_d, ss.get("il_categorias", []), cfg)

    c_var, c_min, c_est = st.columns([2.2, 1.2, 4.6], vertical_alignment="center")
    ss.aj_w_var = cfg["variables"]
    c_var.segmented_control(
        "Se ajusta", list(_VARIABLES), format_func=lambda v: _VARIABLES.get(v, v), key="aj_w_var",
        label_visibility="collapsed",
        on_change=_al_cambiar_general, args=("variables", "aj_w_var"),
    )
    with c_min.popover(f"Mínimo {cfg['minimo']:g} %"):
        ss.aj_w_min = float(cfg["minimo"])
        st.number_input(
            "Mínimo por indicador (% del peso medio)", 0.0, 100.0, step=5.0, format="%g",
            key="aj_w_min",
            help="Ningún indicador pesará menos de este porcentaje del peso medio "
                 "(100 % repartido entre todos los indicadores).",
            on_change=_al_cambiar_general, args=("minimo", "aj_w_min"),
        )
        st.caption("«P»: peso de cada criterio. «PIL»: peso de cada indicador dentro de su criterio.")
    if res["error"]:
        st.info(res["error"])
        return

    informes = res["restricciones"]
    malas = sum(1 for r in informes if r["estado"] == "incompatible")
    libres = res["libertad"]
    quedan = [c for c in res["candidatas"] if c["fijables"] > 0]
    estado = [_tag("info" if libres else "warn",
                   f"Grados de libertad: {libres} de {res['incognitas']} pesos")]
    if not libres:
        estado.append(_tag("warn", "Pesos totalmente determinados: no caben más restricciones exactas"))
    elif not quedan and res["candidatas"]:
        estado.append(_tag("warn", "Ninguna otra columna admite ya porcentajes exactos"))
    if malas:
        estado.append(_tag("warn", f"✕ {malas} con porcentajes imposibles"))
    elif informes:
        estado.append(_tag("ok", "✓ Sin conflictos"))
    c_est.markdown(f'<div class="aj-estado">{"".join(estado)}</div>', unsafe_allow_html=True)

    izq, der = st.columns([1.35, 1], gap="medium")
    with izq:
        _panel_restricciones(cfg, res)
    with der:
        _panel_resultado(res, tabla_html, cargar)
    for a in res["avisos"]:
        st.warning(a)


def _panel_restricciones(cfg: dict, res: dict) -> None:
    ss = st.session_state
    informes = res["restricciones"]
    ids = [r["col"] for r in informes]
    nombres = {r["col"]: f"{i + 1} · {r['nombre']} {_ICONOS[r['estado']]}"
               for i, r in enumerate(informes)}
    cand = {c["col"]: c for c in res["candidatas"]}

    def etiqueta_cand(cid):
        c = cand.get(cid)
        if c is None:
            return str(cid)
        if not c["fijables"]:
            return f"{c['nombre']} — ya determinada (solo aproximar)"
        return f"{c['nombre']} — admite {c['fijables']} % exactos"

    ss.setdefault("aj_w_add", None)
    if ss.aj_w_add not in cand:
        ss.aj_w_add = None
    st.selectbox(
        "Añadir restricción", list(cand), format_func=etiqueta_cand, key="aj_w_add",
        index=None, placeholder="➕ Añadir restricción…", label_visibility="collapsed",
        on_change=_al_anadir,
    )
    if not ids:
        st.info("Añade la primera restricción (p. ej. «Instrumento de evaluación») y escribe sus "
                "porcentajes. Luego puedes sumar las horas de las situaciones de aprendizaje u "
                "otras columnas. El orden es la prioridad.")
        return

    if ss.get("aj_sel") not in ids:
        ss.aj_sel = ids[0]
    ss.aj_w_sel = ss.aj_sel
    st.segmented_control(
        "Restricciones (por prioridad)", ids, format_func=lambda c: nombres.get(c, c),
        key="aj_w_sel", on_change=_al_elegir, label_visibility="collapsed",
    )
    i = ids.index(ss.aj_sel)
    r, inf = cfg["restricciones"][i], informes[i]

    c1, c2, c3, c4, c5, c6 = st.columns([2.3, 0.5, 0.5, 0.5, 1.35, 1], vertical_alignment="center")
    k_modo = f"aj_w_modo_{r['col']}"
    ss[k_modo] = r["modo"]
    c1.segmented_control(
        "Modo", list(_MODOS), format_func=lambda v: _MODOS.get(v, v), key=k_modo,
        label_visibility="collapsed", on_change=_al_cambiar_modo, args=(i, k_modo),
    )
    c2.button("", icon=":material/arrow_upward:", key="aj_w_sube", help="Más prioridad",
              disabled=i == 0, on_click=_mover, args=(i, -1))
    c3.button("", icon=":material/arrow_downward:", key="aj_w_baja", help="Menos prioridad",
              disabled=i == len(ids) - 1, on_click=_mover, args=(i, 1))
    c4.button("", icon=":material/delete:", key="aj_w_borra", help="Quitar esta restricción",
              on_click=_borrar, args=(i,))
    fija = r["col"] == aj.HORAS
    if not fija and inf["opciones"]:
        c5.button("Copiar actual", key="aj_w_copia", on_click=_objetivos, args=(
            i, {o["id"]: round(o["actual"], 2) for o in inf["opciones"]}))
        c6.button("Vaciar", key="aj_w_vacia", on_click=_objetivos, args=(i, {}))

    if inf["opciones"]:
        _rejilla(i, r, inf, editable=not fija)
    pie = []
    if not fija:
        suma = sum(r["objetivos"].get(o["id"], 0.0) for o in inf["opciones"])
        vacias = sum(1 for o in inf["opciones"] if o["objetivo"] is None)
        pie.append(f"Fijado: {suma:.2f} %" + (f" · {vacias} en blanco (libres)" if vacias else ""))
    if inf["sin_valor"]:
        pie.append(f"{inf['sin_valor']} indicadores sin valor en esta columna")
    if pie:
        st.markdown(f'<div class="aj-nota">{" · ".join(pie)}</div>', unsafe_allow_html=True)
    for m in inf["mensajes"][:3]:
        st.markdown(_tag("warn", m), unsafe_allow_html=True)
    if len(inf["mensajes"]) > 3:
        st.caption(f"… y {len(inf['mensajes']) - 3} avisos más.")


def _rejilla(i: int, r: dict, inf: dict, *, editable: bool) -> None:
    """Tabla de porcentajes de una restricción. AgGrid y no ``st.data_editor``:
    en algunos navegadores las tablas nativas salían en negro."""
    from st_aggrid import AgGrid, GridOptionsBuilder, JsCode

    from tools.situaciones_informe import AGGRID_GRID_CSS

    def posible(o):
        if o["min"] is None:
            return ""
        if o["max"] - o["min"] < aj.TOL:
            return f"solo {o['min']:.2f}"
        return f"{o['min']:.2f} – {o['max']:.2f}"

    ids = [o["id"] for o in inf["opciones"]]
    df = pd.DataFrame({
        "Opción": [o["nombre"] for o in inf["opciones"]],
        "Actual": [round(o["actual"], 2) for o in inf["opciones"]],
        "Posible": [posible(o) for o in inf["opciones"]],
        "Objetivo": [None if o["objetivo"] is None else round(o["objetivo"], 2)
                     for o in inf["opciones"]],
        "Resultado": [round(o["resultado"], 2) for o in inf["opciones"]],
        "_mal": [o["incompatible"] for o in inf["opciones"]],
    })
    dos = JsCode("function(p){return p.value==null||p.value===''?'':Number(p.value).toFixed(2)}")
    gb = GridOptionsBuilder.from_dataframe(df)
    gb.configure_default_column(editable=False, resizable=True, sortable=False, filter=False,
                                suppressHeaderMenuButton=True)
    gb.configure_column("Opción", flex=1, minWidth=120, tooltipField="Opción")
    gb.configure_column("Actual", headerName="Actual", width=78, type=["numericColumn"],
                        valueFormatter=dos)
    gb.configure_column("Posible", headerName="Posible (%)", width=128,
                        headerTooltip="Entre qué valores puede estar con las restricciones "
                                      "exactas anteriores (y las filas de encima)")
    gb.configure_column(
        "Objetivo", headerName="Objetivo", width=94, type=["numericColumn"],
        editable=editable, valueFormatter=dos, singleClickEdit=True,
        valueParser=JsCode(
            "function(p){var t=String(p.newValue??'').replace(',','.').trim();"
            "if(t==='')return null;var n=parseFloat(t);"
            "return isNaN(n)?p.oldValue:Math.min(100,Math.max(0,Math.round(n*100)/100))}"
        ),
        cellStyle=JsCode(
            "function(p){if(p.data._mal)return {background:'#FCE8EC',color:'#8A2A3C',fontWeight:700};"
            + ("return {background:'#FFF8DB',fontWeight:700}}" if editable
               else "return {fontWeight:700}}")
        ),
    )
    gb.configure_column("Resultado", headerName="Sale", width=72, type=["numericColumn"],
                        valueFormatter=dos)
    gb.configure_column("_mal", hide=True)
    gb.configure_grid_options(rowHeight=28, headerHeight=30, enableBrowserTooltips=True,
                              stopEditingWhenCellsLoseFocus=True)
    # La rejilla se remonta cuando cambia lo que enseña (va en la key): así
    # nunca se queda con datos de antes.
    firma = hashlib.md5(
        (r["col"] + df.to_json() + json.dumps(editable)).encode("utf8")
    ).hexdigest()[:12]
    g = AgGrid(
        df, gridOptions=gb.build(), update_on=[("cellValueChanged", 200)],
        allow_unsafe_jscode=True, fit_columns_on_grid_load=False, custom_css=AGGRID_GRID_CSS,
        height=min(_ALTO, 36 + 28 * len(df) + 4), theme="balham", data_return_mode="AS_INPUT",
        key=f"aj_grid_{firma}",
    )
    datos = pd.DataFrame(g["data"])
    if not editable or "Objetivo" not in datos.columns or len(datos) != len(ids):
        return
    nuevos = {}
    for oid, v in zip(ids, datos["Objetivo"].tolist()):
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if v == v:
            nuevos[oid] = round(v, 2)
    antes = {k: round(v, 2) for k, v in r["objetivos"].items() if k in ids}
    if nuevos != antes:
        _objetivos(i, nuevos)
        st.rerun()


def _panel_resultado(res: dict, tabla_html, cargar) -> None:
    t_ce, t_il, t_mas = st.tabs([f"Por criterio ({len(res['ce_nuevo'])})",
                                 f"Por indicador ({len(res['il'])})", "Qué más cabe"])
    t_ce.markdown(
        tabla_html(
            ["CE", "% actual", "% nuevo"],
            [[ce, f"{res['ce_actual'][ce]:.2f}", f"{v:.2f}"] for ce, v in res["ce_nuevo"].items()],
            alto=_ALTO,
        ),
        unsafe_allow_html=True,
    )
    t_il.markdown(
        tabla_html(
            ["IL", "CE", "% actual", "% nuevo"],
            [[il, ce, f"{a:.2f}", f"{v:.2f}"] for il, ce, a, v in res["il"]],
            alto=_ALTO,
        ),
        unsafe_allow_html=True,
    )
    if res["candidatas"]:
        t_mas.markdown(
            tabla_html(
                ["Columna sin restringir", "Opciones", "% exactos que admite"],
                [[c["nombre"], c["opciones"], c["fijables"] or "ninguno"]
                 for c in res["candidatas"]],
                alto=_ALTO,
            ),
            unsafe_allow_html=True,
        )
    else:
        t_mas.caption("Ya están todas las columnas en la lista.")

    que = {"p_por_ce": res["p_por_ce"] is not None, "pil_por_il": res["pil_por_il"] is not None}
    texto = ("Cargar P y PIL" if all(que.values())
             else "Cargar P" if que["p_por_ce"] else "Cargar PIL")
    if st.button(texto, type="primary", key="aj_w_cargar", disabled=not res["restricciones"]):
        cargar(res["p_por_ce"], res["pil_por_il"])
    if any(r["estado"] == "incompatible" for r in res["restricciones"]):
        st.caption("Los porcentajes imposibles (en rojo) no se tienen en cuenta.")
