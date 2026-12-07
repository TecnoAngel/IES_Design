"""Exporta el currículo a carpetas por departamento para que lo revise el profesorado.

    .venv\\Scripts\\python.exe -m tools.exportar_revision [carpeta_de_salida]

Estructura (una carpeta por nivel)::

    Revision_Curriculo/
      LEEME.txt
      Indice.xlsx                      (una fila por asignatura, para seguir el avance)
      <Departamento>/
        <Etapa>/                       ESO · Diversificación · Bachillerato
          <Curso>/                     1º ESO · 3º Diversificación · 2º Bachillerato…
            <Asignatura>/
              <Asignatura>.xlsx        hojas: Leeme · Contenidos · Criterios · Competencias

En cada hoja, las columnas grises son lo que hay hoy en ``curriculo.db`` (no se
tocan) y las amarillas son las que rellena el departamento: «Acción»
(Correcto / Corregir / Eliminar / Añadir), «Texto corregido» y «Observaciones».
Al final de cada hoja hay filas en blanco para elementos que falten.

El departamento de cada asignatura sale del diccionario ``DEPARTAMENTOS`` (por
nombre de materia, igual en todos los cursos): corregirlo ahí y volver a ejecutar.

Solo para uso de desarrollo: necesita ``openpyxl`` (la app no lo usa).
"""

from __future__ import annotations

import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "curriculo.db"
NORMATIVA_DIVER = "Orden EDU/1332/2023"
ACCIONES = ["Correcto", "Corregir", "Eliminar", "Añadir"]
FILAS_NUEVAS = 10

# ---------------------------------------------------------------------------
# Departamento de cada materia (por nombre). Ajustar aquí lo que no cuadre.
# ---------------------------------------------------------------------------
DEPARTAMENTOS: dict[str, str] = {
    # Lengua
    "Lengua Castellana y Literatura": "Lengua Castellana y Literatura",
    "Lengua Castellana y Literatura I": "Lengua Castellana y Literatura",
    "Lengua Castellana y Literatura II": "Lengua Castellana y Literatura",
    "Conocimiento del Lenguaje": "Lengua Castellana y Literatura",
    "Literatura Universal": "Lengua Castellana y Literatura",
    "Literatura Dramática": "Lengua Castellana y Literatura",
    "Artes Escénicas I": "Lengua Castellana y Literatura",
    "Artes Escénicas II": "Lengua Castellana y Literatura",
    "Taller de Artes Escénicas": "Lengua Castellana y Literatura",
    # Matemáticas
    "Matemáticas": "Matemáticas",
    "Matemáticas A": "Matemáticas",
    "Matemáticas B": "Matemáticas",
    "Matemáticas I": "Matemáticas",
    "Matemáticas II": "Matemáticas",
    "Matemáticas Generales": "Matemáticas",
    "Matemáticas Aplicadas a las Ciencias Sociales I": "Matemáticas",
    "Matemáticas Aplicadas a las Ciencias Sociales II": "Matemáticas",
    "Conocimiento de las Matemáticas": "Matemáticas",
    "Resolución de Problemas": "Matemáticas",
    # Física y Química
    "Física y Química": "Física y Química",
    "Física": "Física y Química",
    "Química": "Física y Química",
    # Biología y Geología
    "Biología y Geología": "Biología y Geología",
    "Biología, Geología y Ciencias Ambientales": "Biología y Geología",
    "Biología": "Biología y Geología",
    "Geología y Ciencias Ambientales": "Biología y Geología",
    "Anatomía Aplicada": "Biología y Geología",
    "Cultura Científica": "Biología y Geología",
    "Ciencias Generales": "Biología y Geología",
    "Laboratorio de Ciencias": "Biología y Geología",
    # Geografía e Historia
    "Geografía e Historia": "Geografía e Historia",
    "Geografía": "Geografía e Historia",
    "Geografía Económica": "Geografía e Historia",
    "Historia de España": "Geografía e Historia",
    "Historia del Mundo Contemporáneo": "Geografía e Historia",
    "Historia del Arte": "Geografía e Historia",
    "Movimientos Culturales y Artísticos": "Geografía e Historia",
    # Idiomas
    "Lengua Extranjera": "Inglés",
    "Lengua Extranjera I": "Inglés",
    "Lengua Extranjera II": "Inglés",
    "Segunda Lengua Extranjera": "Francés",
    "Segunda Lengua Extranjera I": "Francés",
    "Segunda Lengua Extranjera II": "Francés",
    "Lengua y Cultura China": "Chino",
    # Clásicas
    "Latín": "Latín y Griego",
    "Latín I": "Latín y Griego",
    "Latín II": "Latín y Griego",
    "Griego I": "Latín y Griego",
    "Griego II": "Latín y Griego",
    "Cultura Clásica": "Latín y Griego",
    # Filosofía
    "Filosofía": "Filosofía",
    "Historia de la Filosofía": "Filosofía",
    "Psicología": "Filosofía",
    "Taller de Filosofía": "Filosofía",
    "Educación en Valores Cívicos y Éticos": "Filosofía",
    # Economía
    "Economía": "Economía",
    "Economía y Emprendimiento": "Economía",
    "Economía, Emprendimiento y Actividad Empresarial": "Economía",
    "Educación Financiera": "Economía",
    "Formación para la Empresa y el Empleo": "Economía",
    "Formación y Orientación Personal y Profesional": "Economía",
    "Iniciación a la Actividad Emprendedora y Empresarial": "Economía",
    "Empresa y Diseño de Modelos de Negocio": "Economía",
    "Fundamentos de Administración y Gestión": "Economía",
    # Tecnología e Informática
    "Tecnología y Digitalización": "Tecnología",
    "Tecnología": "Tecnología",
    "Digitalización": "Tecnología",
    "Control y Robótica": "Tecnología",
    "Programación Informática": "Tecnología",
    "Tecnología e Ingeniería I": "Tecnología",
    "Tecnología e Ingeniería II": "Tecnología",
    "Tecnologías de la Información y la Comunicación I": "Tecnología",
    "Tecnologías de la Información y la Comunicación II": "Tecnología",
    # Educación Física
    "Educación Física": "Educación Física",
    # Música
    "Música": "Música",
    "Taller de Expresión Musical": "Música",
    "Análisis Musical I": "Música",
    "Análisis Musical II": "Música",
    "Coro y Técnica Vocal I": "Música",
    "Coro y Técnica Vocal II": "Música",
    "Lenguaje y Práctica Musical": "Música",
    "Historia de la Música y de la Danza": "Música",
    # Dibujo / Artes plásticas
    "Educación Plástica, Visual y Audiovisual": "Dibujo y Artes Plásticas",
    "Taller de Artes Plásticas": "Dibujo y Artes Plásticas",
    "Expresión Artística": "Dibujo y Artes Plásticas",
    "Dibujo Artístico I": "Dibujo y Artes Plásticas",
    "Dibujo Artístico II": "Dibujo y Artes Plásticas",
    "Dibujo Técnico I": "Dibujo y Artes Plásticas",
    "Dibujo Técnico II": "Dibujo y Artes Plásticas",
    "Dibujo Técnico Aplicado a las Artes Plásticas y al Diseño I": "Dibujo y Artes Plásticas",
    "Dibujo Técnico Aplicado a las Artes Plásticas y al Diseño II": "Dibujo y Artes Plásticas",
    "Cultura Audiovisual": "Dibujo y Artes Plásticas",
    "Proyectos Artísticos": "Dibujo y Artes Plásticas",
    "Volumen": "Dibujo y Artes Plásticas",
    "Diseño": "Dibujo y Artes Plásticas",
    "Fundamentos Artísticos": "Dibujo y Artes Plásticas",
    "Técnicas de Expresión Gráfico-plástica": "Dibujo y Artes Plásticas",
    # Diversificación
    "Ámbito Científico-Tecnológico": "Orientación (Diversificación)",
    "Ámbito Lingüístico y Social": "Orientación (Diversificación)",
    "Ámbito Práctico": "Tecnología",
}
SIN_DEPARTAMENTO = "Sin asignar"

# ---------------------------------------------------------------------------
# Estilo (plano: sin degradados ni sombras)
# ---------------------------------------------------------------------------
TINTA = "17212E"
GRIS = PatternFill("solid", fgColor="EEF1F5")
AMARILLO = PatternFill("solid", fgColor="FFF8D6")
CABECERA = PatternFill("solid", fgColor=TINTA)
SEPARADOR = PatternFill("solid", fgColor="D6DEE8")
LINEA = Side(style="thin", color="C3CDD9")
BORDE = Border(left=LINEA, right=LINEA, top=LINEA, bottom=LINEA)
ARRIBA = Alignment(wrap_text=True, vertical="top")


def _limpio(nombre: str) -> str:
    """Nombre válido como carpeta/archivo de Windows."""
    return re.sub(r'[<>:"/\\|?*]+', "-", nombre).strip(" .")


def _etapa_curso(m: dict) -> tuple[str, str]:
    n = m["curso"]
    if m["normativa"] == NORMATIVA_DIVER:
        return "Diversificación", f"{n}º Diversificación"
    if m["etapa"] == "BACH":
        return "Bachillerato", f"{n}º Bachillerato"
    return "ESO", f"{n}º ESO"


def _hoja(wb: Workbook, titulo: str, columnas: list[tuple[str, int, str]], filas: list[list],
          *, col_accion: int, nuevas: int = FILAS_NUEVAS, aviso: str = "") -> None:
    """``columnas`` = (cabecera, ancho, 'g' gris | 'a' amarilla). ``col_accion`` = índice
    (0-based) de la columna «Acción», que lleva desplegable."""
    ws = wb.create_sheet(titulo)
    ws.append([c[0] for c in columnas])
    for j, (_, ancho, _t) in enumerate(columnas, 1):
        ws.column_dimensions[get_column_letter(j)].width = ancho
        c = ws.cell(1, j)
        c.fill, c.font, c.border = CABECERA, Font(bold=True, color="FFFFFF"), BORDE
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 32
    for fila in filas:
        ws.append(fila)
    ultima = ws.max_row
    # separador + filas para elementos que falten
    ws.append([None] * len(columnas))
    sep = ws.max_row
    ws.cell(sep, 1, "Elementos que FALTAN (rellena solo si echas algo en falta)")
    for j in range(1, len(columnas) + 1):
        ws.cell(sep, j).fill = SEPARADOR
        ws.cell(sep, j).font = Font(bold=True, color=TINTA)
    for _ in range(nuevas):
        ws.append([None] * len(columnas))
        ws.cell(ws.max_row, col_accion + 1, "Añadir")
    for r in range(2, ws.max_row + 1):
        nueva = r > sep
        for j, (_, _w, tipo) in enumerate(columnas, 1):
            c = ws.cell(r, j)
            c.alignment = ARRIBA
            if r == sep:
                continue
            c.border = BORDE
            c.fill = GRIS if (tipo == "g" and not nueva) else AMARILLO
    dv = DataValidation(type="list", formula1='"' + ",".join(ACCIONES) + '"', allow_blank=True)
    dv.error, dv.errorTitle = "Elige un valor de la lista.", "Acción"
    ws.add_data_validation(dv)
    letra = get_column_letter(col_accion + 1)
    dv.add(f"{letra}2:{letra}{ws.max_row}")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(columnas))}{ultima}"
    ws.sheet_view.zoomScale = 100


def _leeme(wb: Workbook, m: dict, depto: str, fecha: str) -> None:
    ws = wb.active
    ws.title = "Leeme"
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 100
    datos = [
        ("Asignatura", m["nombre"]),
        ("Curso", _etapa_curso(m)[1]),
        ("Departamento", depto),
        ("Normativa", m["normativa"]),
        ("Identificador (no tocar)", m["id"]),
        ("Generado el", fecha),
    ]
    for k, v in datos:
        ws.append([k, v])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
    ws.append([])
    texto = [
        "CÓMO REVISAR",
        "1. Las columnas GRISES son lo que hay hoy en la base de datos. No las cambies.",
        "2. Las columnas AMARILLAS son para ti: «Acción», «Texto corregido» y «Observaciones».",
        "3. En cada fila elige la Acción: Correcto (está bien) · Corregir (escribe el texto bueno en «Texto corregido») "
        "· Eliminar (sobra; explícalo en Observaciones).",
        "4. Una fila SIN acción cuenta como «no revisada»: marca «Correcto» en las que estén bien para saber que las has mirado.",
        "5. Si falta algo, usa las filas del final de cada hoja (Acción «Añadir»): código, bloque y texto.",
        "6. En criterios y competencias, los descriptores del Perfil de salida van como códigos (CCL1, STEM2…); "
        "corrígelos en «Descriptores corregidos» si no son los que corresponden.",
        "7. Contenidos: lo más importante es que estén todos, bien redactados y bien agrupados por bloques, "
        "porque son la base de las programaciones.",
        "8. Guarda el archivo con el mismo nombre y en la misma carpeta.",
    ]
    for t in texto:
        ws.append([t])
        c = ws.cell(ws.max_row, 1)
        c.alignment = Alignment(wrap_text=False)
        if t == "CÓMO REVISAR":
            c.font = Font(bold=True, size=12)


def _libro(con: sqlite3.Connection, m: dict, depto: str, fecha: str) -> Workbook:
    wb = Workbook()
    _leeme(wb, m, depto, fecha)
    mid = m["id"]

    cont = con.execute(
        "SELECT codigo, bloque, descripcion FROM contenidos WHERE materia_id = ? ORDER BY orden", (mid,)
    ).fetchall()
    _hoja(wb, "Contenidos", [
        ("Código", 11, "g"), ("Bloque", 38, "g"), ("Texto actual", 70, "g"),
        ("Acción", 13, "a"), ("Texto corregido", 70, "a"), ("Observaciones", 40, "a"),
    ], [[c, b or "", d or "", None, None, None] for c, b, d in cont], col_accion=3)

    dos: dict[str, list[str]] = {}
    for crit, des in con.execute(
        "SELECT criterio, descriptor FROM criterio_descriptores WHERE materia_id = ? ORDER BY criterio, orden", (mid,)
    ):
        dos.setdefault(crit, []).append(des)
    crits = con.execute(
        "SELECT codigo, ce_numero, descripcion FROM criterios WHERE materia_id = ? ORDER BY orden", (mid,)
    ).fetchall()
    _hoja(wb, "Criterios", [
        ("Código", 9, "g"), ("Comp. específica", 11, "g"), ("Texto actual", 70, "g"),
        ("Descriptores actuales", 28, "g"),
        ("Acción", 13, "a"), ("Texto corregido", 70, "a"), ("Descriptores corregidos", 28, "a"),
        ("Observaciones", 40, "a"),
    ], [[c, n, d or "", ", ".join(dos.get(c, [])), None, None, None, None] for c, n, d in crits], col_accion=4)

    comps = con.execute(
        "SELECT numero, descripcion, descriptores FROM competencias_especificas WHERE materia_id = ? ORDER BY numero",
        (mid,),
    ).fetchall()
    _hoja(wb, "Competencias", [
        ("Nº", 7, "g"), ("Texto actual", 75, "g"), ("Descriptores actuales", 28, "g"),
        ("Acción", 13, "a"), ("Texto corregido", 75, "a"), ("Descriptores corregidos", 28, "a"),
        ("Observaciones", 40, "a"),
    ], [[n, d or "", ds or "", None, None, None, None] for n, d, ds in comps], col_accion=3, nuevas=3)
    return wb


def exportar(salida: Path, db: Path = DB) -> list[dict]:
    con = sqlite3.connect(db)
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    mats = [
        dict(zip(("id", "nombre", "etapa", "curso", "normativa"), r))
        for r in con.execute("SELECT id, nombre, etapa, curso, normativa FROM materias ORDER BY etapa, curso, nombre")
    ]
    indice = []
    for m in mats:
        depto = DEPARTAMENTOS.get(m["nombre"], SIN_DEPARTAMENTO)
        etapa, curso = _etapa_curso(m)
        carpeta = salida / _limpio(depto) / etapa / curso / _limpio(m["nombre"])
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo = carpeta / f"{_limpio(m['nombre'])}.xlsx"
        _libro(con, m, depto, fecha).save(archivo)
        n = {t: con.execute(f"SELECT COUNT(*) FROM {t} WHERE materia_id = ?", (m["id"],)).fetchone()[0]
             for t in ("contenidos", "criterios", "competencias_especificas")}
        indice.append({"Departamento": depto, "Etapa": etapa, "Curso": curso, "Asignatura": m["nombre"],
                       "Contenidos": n["contenidos"], "Criterios": n["criterios"],
                       "Competencias": n["competencias_especificas"],
                       "Archivo": str(archivo.relative_to(salida)), "Identificador": m["id"]})
    con.close()
    _indice(salida, indice)
    _leeme_raiz(salida, indice)
    return indice


def _indice(salida: Path, filas: list[dict]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Indice"
    cab = list(filas[0])
    ws.append(cab)
    for c in range(1, len(cab) + 1):
        x = ws.cell(1, c)
        x.fill, x.font = CABECERA, Font(bold=True, color="FFFFFF")
    for f in sorted(filas, key=lambda f: (f["Departamento"], f["Etapa"], f["Curso"], f["Asignatura"])):
        ws.append([f[c] for c in cab])
    for c, w in zip("ABCDEFGHI", (30, 16, 20, 55, 11, 10, 12, 80, 50)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(salida / "Indice.xlsx")


def _leeme_raiz(salida: Path, filas: list[dict]) -> None:
    deptos = sorted({f["Departamento"] for f in filas})
    txt = [
        "REVISIÓN DEL CURRÍCULO POR DEPARTAMENTOS",
        "",
        "Cada departamento revisa las asignaturas de su carpeta:",
        "   <Departamento> / <Etapa> / <Curso> / <Asignatura> / <Asignatura>.xlsx",
        "",
        "Cada Excel tiene las hojas Leeme, Contenidos, Criterios y Competencias.",
        "Se corrigen, sobre todo, los CONTENIDOS (son la base de las programaciones),",
        "y también los criterios de evaluación y las competencias específicas.",
        "Instrucciones detalladas: hoja «Leeme» de cada Excel.",
        "",
        f"{len(filas)} asignaturas en {len(deptos)} departamentos:",
        *[f"   - {d} ({sum(1 for f in filas if f['Departamento'] == d)})" for d in deptos],
        "",
        "Indice.xlsx lista todas las asignaturas con su archivo y cuántos elementos tiene cada una.",
    ]
    (salida / "LEEME.txt").write_text("\n".join(txt), encoding="utf-8")


if __name__ == "__main__":
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "salida" / "Revision_Curriculo"
    filas = exportar(destino)
    sin = [f for f in filas if f["Departamento"] == SIN_DEPARTAMENTO]
    print(f"{len(filas)} asignaturas exportadas en {destino}")
    if sin:
        print("Sin departamento:", ", ".join(sorted({f['Asignatura'] for f in sin})))
