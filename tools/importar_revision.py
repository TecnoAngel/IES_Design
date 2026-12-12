"""Carga en ``curriculo.db`` los CONTENIDOS de los Excel de revisión de los departamentos.

    .venv\\Scripts\\python.exe -m tools.importar_revision <carpeta>             (solo informa)
    .venv\\Scripts\\python.exe -m tools.importar_revision <carpeta> --aplicar   (escribe)

La carpeta es la que genera ``tools/exportar_revision.py``. De la hoja «Contenidos»
de cada Excel sale la lista completa de la materia, en el orden de las filas:

- sin «Acción» o «Correcto»: se queda el texto actual;
- «Corregir»: el «Texto corregido»;
- «Eliminar»: la fila no se carga;
- «Añadir» (filas del final): código, bloque y texto.

Todos los códigos tienen que ser ``A.1.1`` y no repetirse; si un Excel no cumple,
esa materia no se toca. Criterios y competencias todavía no se cargan.

Solo para uso de desarrollo: necesita ``openpyxl``.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

DB = Path(__file__).resolve().parent.parent / "curriculo.db"
CODIGO = re.compile(r"[A-Z]\.\d+\.\d+")

# Materias que no se cargan salvo con --todas, y por qué.
PROTEGIDAS = {
    "tecnologia-e-ingenieria-1bach": "lista del centro; el Excel de 12/2026 trae la del decreto",
    "tecnologia-e-ingenieria-2bach": "lista del centro; el Excel de 12/2026 trae la del decreto",
}


def _t(valor) -> str:
    return "" if valor is None else str(valor).strip()


def leer_excel(ruta: Path) -> tuple[str, list[tuple[str, str, str]], list[str]]:
    """(id de la materia, [(código, bloque, texto)], errores)."""
    wb = load_workbook(ruta, data_only=True)
    materia = next(_t(f[1]) for f in wb["Leeme"].iter_rows(values_only=True)
                   if _t(f[0]).startswith("Identificador"))
    filas, errores = [], []
    for n, fila in enumerate(list(wb["Contenidos"].iter_rows(values_only=True))[1:], 2):
        codigo, bloque, actual, accion, corregido = (_t(v) for v in (list(fila) + [None] * 5)[:5])
        if codigo.startswith("Elementos que FALTAN") or not (codigo or actual or corregido):
            continue
        if accion == "Eliminar":
            continue
        texto = corregido if accion in ("Corregir", "Añadir") and corregido else actual
        if accion == "Corregir" and not corregido:
            errores.append(f"fila {n}: «Corregir» sin texto corregido")
        if not CODIGO.fullmatch(codigo):
            errores.append(f"fila {n}: código «{codigo}» no es del tipo A.1.1")
        if not bloque or not texto:
            errores.append(f"fila {n} ({codigo}): falta el bloque o el texto")
        filas.append((codigo, bloque, texto))
    errores += [f"código repetido: {c}" for c, n in Counter(f[0] for f in filas).items() if n > 1]
    if not filas:
        errores.append("no hay ningún contenido")
    return materia, filas, errores


def importar(carpeta: Path, *, aplicar: bool, todas: bool = False, db: Path = DB) -> None:
    con = sqlite3.connect(db)
    cambiadas, iguales, saltadas = [], 0, []
    for ruta in sorted(carpeta.rglob("*.xlsx")):
        if ruta.name == "Indice.xlsx" or ruta.name.startswith("~$"):
            continue
        materia, filas, errores = leer_excel(ruta)
        if not con.execute("SELECT 1 FROM materias WHERE id = ?", (materia,)).fetchone():
            errores.append("la materia no está en la base")
        actuales = con.execute(
            "SELECT codigo, bloque, descripcion FROM contenidos WHERE materia_id = ? ORDER BY orden",
            (materia,)).fetchall()
        if [tuple(_t(v) for v in f) for f in actuales] == filas:
            iguales += 1
            continue
        if materia in PROTEGIDAS and not todas:
            saltadas.append(f"{materia}: protegida ({PROTEGIDAS[materia]})")
            continue
        if errores:
            saltadas.append(f"{materia}: " + "; ".join(errores[:5]))
            continue
        cambiadas.append(f"{materia}: {len(actuales)} -> {len(filas)} contenidos")
        if aplicar:
            con.execute("DELETE FROM contenidos WHERE materia_id = ?", (materia,))
            con.executemany(
                "INSERT INTO contenidos (materia_id, codigo, bloque, descripcion, orden) VALUES (?, ?, ?, ?, ?)",
                [(materia, *f, i) for i, f in enumerate(filas)])
    if aplicar:
        con.commit()
    con.close()
    print("\n".join(cambiadas))
    print(f"\n{'Actualizadas' if aplicar else 'Se actualizarían'}: {len(cambiadas)} · sin cambios: {iguales}"
          f" · sin tocar: {len(saltadas)}")
    print("\n".join(f"  - {s}" for s in saltadas))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    importar(Path(args[0]), aplicar="--aplicar" in sys.argv, todas="--todas" in sys.argv)
