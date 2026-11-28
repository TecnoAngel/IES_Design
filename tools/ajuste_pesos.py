"""Ajuste de pesos con restricciones (sin pantalla; la pantalla es ``ui/ajuste.py``).

La incógnita es el **peso de cada indicador sobre la programación**
``w = (PIL/ΣPIL del CE) · (P/ΣP)`` (en %, suman 100). Con ella, «los
instrumentos X deben pesar un 30 %» (o lo mismo sobre cualquier columna) es una
**ecuación lineal**, y de ``w`` salen directamente los pesos:
``P del CE = Σ w de sus indicadores`` y ``PIL = w``.

El docente da una lista ordenada de restricciones:

* **exacta**: se cumple tal cual. Se añaden una a una (el orden es la
  prioridad); antes de añadir cada porcentaje se calcula entre qué valores puede
  estar con lo ya fijado, y si el pedido queda fuera es **incompatible** (se
  deja fuera y se explica).
* **aprox**: se cumple lo más cerca posible sin estropear las exactas; la que
  está antes en la lista manda sobre las siguientes.

Con los **grados de libertad** que sobren, los pesos quedan lo más parecidos
posible a los actuales.

Qué se puede mover (``variables``): ``ambos`` (P y PIL), ``p`` (solo P de los
criterios) o ``pil`` (solo el reparto de PIL dentro de cada criterio).

Configuración (se guarda en el proyecto)::

    {"variables": "ambos", "minimo": 20.0,
     "restricciones": [{"col": "col:IE", "modo": "exacta",
                        "objetivos": {"Portfolio": 30.0}}]}

``minimo``: ningún indicador pesa menos de ese % del peso medio (100/nº de IL).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.optimize import linprog, nnls

HORAS = "horas"          # restricción especial: reparto horario de las SA
MODOS = ("exacta", "aprox")
VARIABLES = ("ambos", "p", "pil")
MINIMO_POR_DEFECTO = 20.0
TOL = 0.05               # puntos porcentuales: lo que se perdona al redondear

# Columnas de los indicadores sobre las que se puede restringir:
# (clave de la fila, nombre que se enseña).
COLUMNAS = [
    ("IE", "Instrumento de evaluación"),
    ("CC", "Criterio de calificación"),
    ("AE", "Agente evaluador"),
    ("SA", "Situación de aprendizaje"),
    ("COMP", "Competencia específica"),
    ("CE", "Criterio de evaluación"),
]


def _s(v: Any) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _orden_natural(s: str):
    partes = s.split(".")
    if all(p.isdigit() for p in partes):
        return (0, [int(p) for p in partes], "")
    return (1, [], s.lower())


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " %"


# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
def normalizar_config(cfg) -> dict:
    """Configuración válida a partir de lo que venga (archivo o sesión)."""
    cfg = cfg if isinstance(cfg, dict) else {}
    try:
        minimo = min(100.0, max(0.0, float(cfg.get("minimo", MINIMO_POR_DEFECTO))))
    except (TypeError, ValueError):
        minimo = MINIMO_POR_DEFECTO
    out = {
        "variables": cfg.get("variables") if cfg.get("variables") in VARIABLES else "ambos",
        "minimo": minimo,
        "restricciones": [],
    }
    vistas = set()
    for r in cfg.get("restricciones") or []:
        if not isinstance(r, dict) or not r.get("col") or r["col"] in vistas:
            continue
        vistas.add(r["col"])
        objetivos = {}
        for k, v in (r.get("objetivos") or {}).items():
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if v == v:
                objetivos[str(k)] = min(100.0, max(0.0, v))
        out["restricciones"].append({
            "col": str(r["col"]),
            "modo": r.get("modo") if r.get("modo") in MODOS else "exacta",
            "objetivos": objetivos,
        })
    return out


# ---------------------------------------------------------------------------
# Columnas disponibles
# ---------------------------------------------------------------------------
def columnas(il_rows, categorias=()) -> dict[str, dict]:
    """Todo sobre lo que se puede restringir: las columnas de los indicadores y
    las categorías del docente. Devuelve ``{id: {"nombre", "opciones":
    [(id, nombre)], "valores": [id de opción o "" de cada indicador]}}`` con los
    indicadores (filas con IL) en su orden. Ids: ``col:IE``…, ``cat:5``,
    ``horas``."""
    filas = [r for r in il_rows if _s(r.get("IL"))]
    out: dict[str, dict] = {}

    for clave, titulo in COLUMNAS:
        if clave == "COMP":
            valores = [_s(r.get("CE")).split(".")[0] for r in filas]
        else:
            valores = [_s(r.get(clave)) for r in filas]
        usados = sorted({v for v in valores if v}, key=_orden_natural)
        if not usados:
            continue
        prefijo = {"SA": "SA ", "COMP": "CE esp. ", "CE": "CE "}.get(clave, "")
        out[f"col:{clave}"] = {"nombre": titulo, "valores": valores,
                               "opciones": [(v, prefijo + v) for v in usados]}
    if "col:SA" in out:
        out[HORAS] = {**out["col:SA"], "nombre": "Horas de las situaciones de aprendizaje"}

    lista = [c for c in categorias or [] if _s(c.get("nombre"))]
    nombres = [{o["id"]: _s(o["nombre"]) for o in c.get("opciones", []) if _s(o["nombre"])}
               for c in lista]
    for k, c in enumerate(lista):
        # Categoría de un nivel inferior: un indicador sin opción aquí cuenta
        # con la de la categoría anterior (la primera que tenga).
        valores, orden = [], {}
        for r in filas:
            asign = r.get("CAT") or {}
            etiqueta = ""
            for j in range(k, -1, -1):
                o = asign.get(lista[j]["id"])
                if o in nombres[j]:
                    etiqueta = nombres[j][o]
                    pos = (list(nombres[0]).index(asign[lista[0]["id"]])
                           if asign.get(lista[0]["id"]) in nombres[0] else 999, k - j)
                    orden[etiqueta] = min(pos, orden.get(etiqueta, pos))
                    break
            valores.append(etiqueta)
        if orden:
            out[f"cat:{c['id']}"] = {
                "nombre": _s(c["nombre"]), "valores": valores,
                "opciones": [(e, e) for e in sorted(orden, key=lambda e: (orden[e], e))],
            }
    return out


def reparto_horario(sits) -> dict[str, float]:
    """% de cada SA = HSA / ΣHSA · 100 (clave: nº de SA como texto)."""
    horas: dict[str, float] = {}
    for s in sits:
        get = s.get if isinstance(s, dict) else lambda k, s=s: getattr(s, k.lower(), None)
        try:
            sa, h = int(get("SA")), float(get("HSA"))
        except (TypeError, ValueError):
            continue
        if h > 0:
            horas[str(sa)] = h
    total = sum(horas.values())
    return {sa: h / total * 100 for sa, h in horas.items()} if total else {}


# ---------------------------------------------------------------------------
# Pesos actuales
# ---------------------------------------------------------------------------
def pesos_globales(il_rows, ce_p: dict[str, float]) -> dict[str, float]:
    """% que pesa cada indicador sobre la programación = (PIL/ΣPIL del CE) ·
    (P/ΣP), en puntos porcentuales (suman 100 salvo CE con peso y sin IL)."""
    filas = [r for r in il_rows if _s(r.get("IL"))]
    suma_pil: dict[str, float] = {}
    for r in filas:
        suma_pil[_s(r.get("CE"))] = suma_pil.get(_s(r.get("CE")), 0.0) + float(r.get("PIL") or 0)
    suma_p = sum(float(p or 0) for p in (ce_p or {}).values())
    out: dict[str, float] = {}
    for r in filas:
        ce = _s(r.get("CE"))
        pil = float(r.get("PIL") or 0)
        frac = pil / suma_pil[ce] if suma_pil.get(ce) else 0.0
        out[_s(r.get("IL"))] = frac * (float((ce_p or {}).get(ce, 0) or 0) / suma_p * 100 if suma_p else 0.0)
    return out


# ---------------------------------------------------------------------------
# Álgebra
# ---------------------------------------------------------------------------
def _rango(fila, A, b, lb) -> tuple[float, float] | None:
    """Mínimo y máximo de ``fila·z`` con ``A z = b`` y ``z ≥ lb``."""
    extremos = []
    for signo in (1.0, -1.0):
        res = linprog(signo * fila, A_eq=A, b_eq=b, bounds=[(x, None) for x in lb], method="highs")
        if res.status != 0:
            return None
        extremos.append(float(fila @ res.x))
    return min(extremos), max(extremos)


def _rank(A) -> int:
    return int(np.linalg.matrix_rank(A, tol=1e-8)) if len(A) else 0


def _resolver_z(A, b, lb, blandas, D, d) -> np.ndarray:
    """``z ≥ lb`` que cumple ``A z = b``, se acerca a las restricciones blandas
    (por orden de prioridad) y, con lo que quede libre, a ``D z ≈ d``.
    Mínimos cuadrados no negativos con pesos muy distintos por nivel."""
    bloques = [(1e5, A, b)]
    bloques += [(10.0 / 30**k, B, t) for k, (B, t) in enumerate(blandas)]
    bloques.append((1e-3 / 30 ** max(0, len(blandas) - 1), D, d))
    M = np.vstack([w * B for w, B, _ in bloques])
    v = np.concatenate([w * (t - B @ lb) for w, B, t in bloques])
    y, _ = nnls(M, v, maxiter=50 * M.shape[1] + 1000)
    # Remate: las exactas, a precisión de máquina (corrección mínima sobre las
    # incógnitas que no están en su mínimo).
    libres = y > 1e-9
    if libres.any():
        falta = b - A @ (lb + y)
        corr = np.linalg.lstsq(A[:, libres], falta, rcond=1e-10)[0]
        if np.all(y[libres] + corr >= -1e-9):
            y[libres] = np.maximum(0.0, y[libres] + corr)
    return lb + y


# ---------------------------------------------------------------------------
# Resolución
# ---------------------------------------------------------------------------
def resolver(il_rows, ce_p: dict, ce_list: list[str], sits, categorias, config) -> dict:
    """Calcula los pesos que cumplen la configuración. Devuelve::

        {"error": "" | texto,
         "p_por_ce": {CE: P} | None,        # None = no se toca
         "pil_por_il": {IL: PIL} | None,
         "ce_nuevo": {CE: % resultante}, "ce_actual": {CE: %},
         "il": [(IL, CE, % actual, % resultante)],
         "restricciones": [{"col", "nombre", "modo", "estado", "mensajes",
                            "sin_valor": nº, "opciones": [{"id", "nombre",
                            "actual", "min", "max", "objetivo", "resultado",
                            "incompatible"}]}],
         "libertad": nº de grados de libertad, "incognitas": nº,
         "candidatas": [{"col", "nombre", "opciones": nº, "fijables": nº}],
         "avisos": [texto]}

    ``estado``: ``cumplida`` · ``aproximada`` · ``incompatible`` · ``vacia``
    (sin objetivos) · ``sin_datos`` (la columna ya no existe).
    ``min``/``max``: entre qué valores puede estar la opción con las exactas que
    van antes (y los porcentajes de encima en la misma restricción)."""
    cfg = normalizar_config(config)
    filas = [r for r in il_rows if _s(r.get("IL"))]
    if not filas:
        return {"error": "Todavía no hay indicadores de logro."}
    cols = columnas(filas, categorias)
    n = len(filas)
    ils = [_s(r["IL"]) for r in filas]
    ce_de = [_s(r.get("CE")) for r in filas]
    ces = list(dict.fromkeys(ce_de))
    idx_ce = {c: [i for i, x in enumerate(ce_de) if x == c] for c in ces}
    avisos: list[str] = []

    pesos = pesos_globales(filas, ce_p)
    w0 = np.array([pesos[il] for il in ils])
    if w0.sum() <= 0:
        if cfg["variables"] == "pil":
            return {"error": "Todos los criterios tienen peso 0: no hay nada que repartir "
                             "moviendo solo los PIL."}
        w0 = np.ones(n)
    w0 = w0 / w0.sum() * 100

    # Incógnitas z y matriz M tal que w = M·z
    minimo = cfg["minimo"] / 100 * 100 / n
    modo_var = cfg["variables"]
    base_A, base_b = [], []
    if modo_var == "p":
        M = np.zeros((n, len(ces)))
        for j, c in enumerate(ces):
            pil = np.array([max(0.0, float(filas[i].get("PIL") or 0)) for i in idx_ce[c]])
            if pil.sum() <= 0:
                pil = np.ones_like(pil)
            M[idx_ce[c], j] = pil / pil.sum()
        lb = np.array([max((minimo / s for s in M[:, j] if s > 0), default=0.0)
                       for j in range(len(ces))])
        if lb.sum() > 100:
            lb *= 99.0 / lb.sum()
            avisos.append("El mínimo por indicador no cabe con los PIL actuales: se ha rebajado.")
    else:
        M = np.eye(n)
        lb = np.full(n, minimo)
        if modo_var == "pil":
            suma_p = sum(float(ce_p.get(c, 0) or 0) for c in ces)
            rebajado = False
            for c in ces:
                objetivo = float(ce_p.get(c, 0) or 0) / suma_p * 100
                fila = np.zeros(n)
                fila[idx_ce[c]] = 1
                base_A.append(fila)
                base_b.append(objetivo)
                tope = objetivo / len(idx_ce[c])
                if tope < minimo:
                    lb[idx_ce[c]] = tope
                    rebajado = True
            if rebajado:
                avisos.append("Hay criterios con tan poco peso que sus indicadores quedan "
                              "por debajo del mínimo.")
    m = M.shape[1]
    base_A.append(M.sum(axis=0))
    base_b.append(100.0)
    A = np.array(base_A)
    b = np.array(base_b)

    def filas_de(col: dict) -> dict[str, np.ndarray]:
        return {oid: np.array([1.0 if v == oid else 0.0 for v in col["valores"]]) @ M
                for oid, _ in col["opciones"]}

    horas = reparto_horario(sits)

    def objetivos_de(r: dict, col: dict) -> dict[str, float]:
        ids = [oid for oid, _ in col["opciones"]]
        if r["col"] != HORAS:
            return {k: v for k, v in r["objetivos"].items() if k in ids}
        con_il = {oid: horas[oid] for oid in ids if oid in horas}
        total = sum(con_il.values())
        if not total:
            return {}
        con_sa = float(sum(w for w, v in zip(w0, col["valores"]) if v in con_il))
        if len([v for v in col["valores"] if v in con_il]) == n:
            con_sa = 100.0
        return {oid: h / total * con_sa for oid, h in con_il.items()}

    informes: list[dict] = []
    blandas: list[tuple[np.ndarray, np.ndarray]] = []
    pendientes_rango: list[tuple[dict, dict]] = []

    # 1) Las exactas, una a una, en orden de prioridad.
    for r in cfg["restricciones"]:
        col = cols.get(r["col"])
        if col is None:
            informes.append({"col": r["col"], "nombre": r["col"], "modo": r["modo"],
                             "estado": "sin_datos", "opciones": [], "sin_valor": 0,
                             "mensajes": ["Esa columna ya no tiene datos en los indicadores."]})
            continue
        obj = objetivos_de(r, col)
        vectores = filas_de(col)
        opciones = {
            oid: {"id": oid, "nombre": nombre, "objetivo": obj.get(oid), "min": None, "max": None,
                  "actual": float(sum(w for w, v in zip(w0, col["valores"]) if v == oid)),
                  "resultado": 0.0, "incompatible": False}
            for oid, nombre in col["opciones"]
        }
        inf = {"col": r["col"], "nombre": col["nombre"], "modo": r["modo"],
               "estado": "vacia" if not obj else "cumplida", "mensajes": [],
               "sin_valor": sum(1 for v in col["valores"] if not v),
               "opciones": list(opciones.values())}
        informes.append(inf)
        if r["col"] == HORAS:
            if not horas:
                inf["mensajes"].append("Las situaciones de aprendizaje no tienen horas.")
            sin_il =[sa for sa in horas if sa not in opciones]
            if sin_il:
                inf["mensajes"].append(
                    "Con horas pero sin indicadores: SA " + ", ".join(sorted(sin_il, key=int))
                    + " (sus horas no cuentan).")
        if r["modo"] == "aprox":
            if obj:
                blandas.append((np.array([vectores[k] for k in obj]), np.array(list(obj.values()))))
            pendientes_rango.append((opciones, vectores))
            continue
        for oid, o in opciones.items():
            if oid not in obj:
                continue
            rango = _rango(vectores[oid], A, b, lb)
            if rango is None:
                inf["mensajes"].append("No se ha podido calcular el rango.")
                continue
            lo, hi = o["min"], o["max"] = rango
            t = obj[oid]
            if lo - TOL <= t <= hi + TOL:
                fijado = float(min(hi, max(lo, t)))
                A2, b2 = np.vstack([A, vectores[oid]]), np.append(b, fijado)
                A, b = A2, b2
            else:
                o["incompatible"] = True
                inf["estado"] = "incompatible"
                posible = (f"queda obligado en {_fmt(lo)}" if hi - lo < TOL
                           else f"solo puede estar entre {_fmt(lo)} y {_fmt(hi)}")
                inf["mensajes"].append(f"«{o['nombre']}» = {_fmt(t)} es imposible: {posible}.")
        # rangos de las que no tienen objetivo, con todo lo anterior ya fijado
        for oid, o in opciones.items():
            if oid not in obj:
                rango = _rango(vectores[oid], A, b, lb)
                if rango:
                    o["min"], o["max"] = rango

    # 2) Rangos de las aproximadas: lo que dejan las exactas.
    for opciones, vectores in pendientes_rango:
        for oid, o in opciones.items():
            rango = _rango(vectores[oid], A, b, lb)
            if rango:
                o["min"], o["max"] = rango

    # 3) Solución: lo más cerca posible de los pesos actuales.
    escala = 1.0 / np.sqrt(w0 + 100.0 / n * 0.1)
    z = _resolver_z(A, b, lb, blandas, M * escala[:, None], w0 * escala)
    w = M @ z
    if np.max(np.abs(A @ z - b)) > TOL:
        avisos.append("No se ha podido cumplir con precisión: revisa las restricciones.")

    for inf in informes:
        col = cols.get(inf["col"])
        if col is None:
            continue
        for o in inf["opciones"]:
            o["resultado"] = float(sum(x for x, v in zip(w, col["valores"]) if v == o["id"]))
        if inf["estado"] == "cumplida" and any(
            o["objetivo"] is not None and abs(o["resultado"] - o["objetivo"]) > TOL
            for o in inf["opciones"]
        ):
            inf["estado"] = "aproximada"

    # Grados de libertad y qué más se puede restringir.
    rango_A = _rank(A)
    libertad = m - rango_A
    usadas = {r["col"] for r in cfg["restricciones"]}
    candidatas = []
    for cid, col in cols.items():
        if cid in usadas:
            continue
        extra = _rank(np.vstack([A, np.array(list(filas_de(col).values()))])) - rango_A
        candidatas.append({"col": cid, "nombre": col["nombre"],
                           "opciones": len(col["opciones"]), "fijables": extra})

    il_w = {il: float(x) for il, x in zip(ils, w)}
    ce_nuevo = {c: float(w[idx_ce[c]].sum()) for c in ces}
    sin_il = [c for c in ce_list if c not in ce_nuevo and float(ce_p.get(c, 0) or 0) > 0]
    if sin_il and modo_var != "pil":
        avisos.append("Criterios sin indicadores (se quedan con P = 0): " + ", ".join(sin_il))
    pil = None if modo_var == "p" else {il: round(v, 4) for il, v in il_w.items()}
    p = None
    if modo_var != "pil":
        p = {c: 0.0 for c in ce_list}
        for c in ces:
            p[c] = round(sum(pil[ils[i]] for i in idx_ce[c]) if pil else ce_nuevo[c], 4)
    return {
        "error": "",
        "p_por_ce": p,
        "pil_por_il": pil,
        "ce_nuevo": ce_nuevo,
        "ce_actual": {c: float(w0[idx_ce[c]].sum()) for c in ces},
        "il": [(il, ce, float(a), il_w[il]) for il, ce, a in zip(ils, ce_de, w0)],
        "restricciones": informes,
        "libertad": libertad,
        "incognitas": m,
        "candidatas": candidatas,
        "avisos": avisos,
    }
