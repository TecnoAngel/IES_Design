"""Distribuciones del peso de la programación por cualquier columna de los
indicadores de logro o categoría del docente (sin pantalla).

El peso de cada indicador sobre la programación es ``(PIL/ΣPIL del CE) ·
(P/ΣP)``. Las columnas disponibles son las de ``ajuste_pesos.columnas``
(instrumento, criterio de calificación, agente, SA, competencia específica,
criterio y categorías).
"""

from __future__ import annotations

import html

from tools import ajuste_pesos as aj

# Columnas que se ordenan por su código; las demás, de mayor a menor peso.
_POR_CODIGO = ("col:SA", "col:COMP", "col:CE")


def _filas(il_rows) -> list[dict]:
    return [r for r in il_rows if aj._s(r.get("IL"))]


def columnas(il_rows, categorias=()) -> dict[str, dict]:
    """Como ``ajuste_pesos.columnas`` (sin la restricción de horas). Las
    categorías llevan además ``propios``: la opción que tiene puesta cada
    indicador en ESA categoría (sin heredar la de la anterior)."""
    cols = aj.columnas(il_rows, categorias)
    cols.pop(aj.HORAS, None)
    for c in categorias or []:
        col = cols.get(f"cat:{c['id']}")
        if col is None:
            continue
        nombres = {o["id"]: aj._s(o["nombre"]) for o in c.get("opciones", [])}
        col["propios"] = [nombres.get((r.get("CAT") or {}).get(c["id"]), "")
                          for r in _filas(il_rows)]
    return cols


def distribucion(il_rows, categorias, ce_p: dict, col: str) -> tuple[list[tuple[str, float]], float]:
    """``([(opción, %)], % sin valor en la columna)``."""
    cols = columnas(il_rows, categorias)
    if col not in cols:
        return [], 0.0
    w = aj.pesos_globales(il_rows, ce_p)
    suma: dict[str, float] = {}
    for r, v in zip(_filas(il_rows), cols[col]["valores"]):
        suma[v] = suma.get(v, 0.0) + w[aj._s(r["IL"])]
    datos = [(nombre, suma.get(oid, 0.0)) for oid, nombre in cols[col]["opciones"]]
    if col not in _POR_CODIGO:
        datos.sort(key=lambda kv: -kv[1])
    return datos, suma.get("", 0.0)


def tabla_dinamica(il_rows, categorias, ce_p: dict, niveles: list[str]) -> list[dict]:
    """Árbol de grupos: ``niveles`` son ids de columna, de fuera adentro. Cada
    nodo: ``{"nombre", "vacio", "peso" (%), "ce": [...], "hijos": [...]}``.

    Un indicador sin opción en una categoría de nivel inferior se queda en el
    grupo de su izquierda (nodo ``vacio`` con el mismo nombre)."""
    cols = columnas(il_rows, categorias)
    niveles = [n for n in niveles if n in cols]
    if not niveles:
        return []
    filas = _filas(il_rows)
    w = aj.pesos_globales(il_rows, ce_p)

    def montar(indices: list[int], k: int, padre: str) -> list[dict]:
        col = cols[niveles[k]]
        valores = col.get("propios", col["valores"])
        grupos: dict[str, list[int]] = {}
        for i in indices:
            grupos.setdefault(valores[i], []).append(i)
        orden = {oid: p for p, (oid, _) in enumerate(col["opciones"])}
        nombres = dict(col["opciones"])
        # sin valor: al final en el primer nivel, al principio en los demás
        vacio_pos = len(orden) if k == 0 else -1
        out = []
        for v in sorted(grupos, key=lambda v: orden.get(v, len(orden)) if v else vacio_pos):
            es_cat = niveles[k].startswith("cat:")
            if v:
                nombre = nombres.get(v, v)
            elif es_cat and k:
                nombre = padre
            else:
                nombre = "Sin categoría" if es_cat else "Sin valor"
            idx = grupos[v]
            out.append({
                "nombre": nombre,
                "vacio": not v,
                "peso": sum(w[aj._s(filas[i]["IL"])] for i in idx),
                "ce": sorted({aj._s(filas[i].get("CE")) for i in idx} - {""},
                             key=aj._orden_natural),
                "hijos": montar(idx, k + 1, nombre) if k + 1 < len(niveles) else [],
            })
        return out

    return montar(list(range(len(filas))), 0, "")


def pct(v: float) -> str:
    return f"{v:.2f}".replace(".", ",") + " %"


def tabla_dinamica_html(arbol: list[dict], titulos: list[str], *, con_ce: bool = True) -> str:
    """El árbol como tabla HTML con celdas combinadas (estilos en línea, para
    verla y para pegarla en Word)."""
    if not arbol:
        return ""
    borde = "1px solid #D6DEE8"
    th = f"padding:5px 9px;background:#0F5CA8;color:#fff;text-align:center;border:{borde};"
    e = html.escape

    def hojas(n: dict) -> int:
        return sum(hojas(h) for h in n["hijos"]) if n["hijos"] else 1

    lineas: list[list[str]] = []

    def recorrer(nodo: dict, k: int, previas: list, hermanos: int, estilo) -> None:
        # Un nodo sin valor y sin hermanos no subdivide nada: celdas en blanco.
        blanco = k > 0 and nodo["vacio"] and hermanos == 1
        n = hojas(nodo)
        span = f' rowspan="{n}"' if n > 1 else ""
        fuerte = "font-weight:700;" if k == 0 else ""
        propias = previas + [
            (span, fuerte, "" if blanco else e(nodo["nombre"])),
            (span, fuerte, "" if blanco else pct(nodo["peso"])),
        ]
        if not nodo["hijos"]:
            if con_ce:
                propias.append(("", "", e(" ".join(nodo["ce"]))))
            primera = not lineas or estilo["nueva"]
            estilo["nueva"] = False
            top = "border-top:3px solid #0F5CA8;" if primera else ""
            lineas.append([
                f'<td{s} style="padding:4px 9px;background:{estilo["fondo"]};border:{borde};'
                f'{top}vertical-align:middle;{f}">{t}</td>'
                for s, f, t in propias
            ])
            return
        for i, h in enumerate(nodo["hijos"]):
            # las celdas de los niveles de fuera solo van en la primera línea
            recorrer(h, k + 1, propias if i == 0 else [], len(nodo["hijos"]), estilo)

    for g, nodo in enumerate(arbol):
        estilo = {"fondo": "#E6EEF8" if g % 2 == 0 else "#FFFFFF", "nueva": True}
        recorrer(nodo, 0, [], len(arbol), estilo)

    cab = [x for t in titulos for x in (t, "Peso")] + (["Criterios"] if con_ce else [])
    total = sum(n["peso"] for n in arbol)
    pie = [f"<b>Total</b>", f"<b>{pct(total)}</b>"] + [""] * (len(cab) - 2)
    return (
        '<table style="border-collapse:collapse;width:100%;font-size:0.9rem;'
        'font-family:Calibri,Arial,sans-serif;"><thead><tr>'
        + "".join(f'<th style="{th}">{e(h)}</th>' for h in cab)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + "".join(l) + "</tr>" for l in lineas)
        + "<tr>"
        + "".join(f'<td style="padding:4px 9px;border:{borde};border-top:3px solid #0F5CA8;">{c}</td>'
                  for c in pie)
        + "</tr></tbody></table>"
    )
