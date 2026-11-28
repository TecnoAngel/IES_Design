"""Pruebas del ajuste de pesos con restricciones (``tools.ajuste_pesos``)::

    .venv\\Scripts\\python.exe -m unittest discover -s tests -t .
"""

from __future__ import annotations

import unittest

from tools import ajuste_pesos as aj

CE = ["1.1", "1.2", "2.1"]
P = {"1.1": 1, "1.2": 1, "2.1": 1}
SITS = [{"SA": 1, "HSA": 30}, {"SA": 2, "HSA": 10}]


def _il(il, ie, sa, cc="Nota"):
    return {"IL": il, "CE": il.rsplit(".", 1)[0], "PIL": 1, "IE": ie, "SA": sa, "CC": cc}


FILAS = [
    _il("1.1.1", "Examen", 1), _il("1.1.2", "Proyecto", 2, "Rúbrica"),
    _il("1.2.1", "Examen", 2), _il("1.2.2", "Proyecto", 1, "Rúbrica"),
    _il("2.1.1", "Examen", 1), _il("2.1.2", "Portfolio", 2),
]


def _res(*restricciones, filas=FILAS, **cfg):
    return aj.resolver(filas, P, CE, SITS, [], {"restricciones": list(restricciones), **cfg})


def _r(col, objetivos=None, modo="exacta"):
    return {"col": col, "modo": modo, "objetivos": objetivos or {}}


def _suma(res, filas, clave, valor):
    pesos = {il: w for il, _ce, _a, w in res["il"]}
    return sum(pesos[f["IL"]] for f in filas if str(f[clave]) == str(valor))


IE = _r("col:IE", {"Examen": 60, "Proyecto": 30, "Portfolio": 10})


class Ajuste(unittest.TestCase):
    def test_instrumentos_exactos_y_grados_de_libertad(self):
        res = _res(IE)
        for ie, v in IE["objetivos"].items():
            self.assertAlmostEqual(_suma(res, FILAS, "IE", ie), v, places=5)
        self.assertEqual(res["libertad"], 3)  # 6 pesos - 3 ecuaciones independientes
        self.assertEqual(res["restricciones"][0]["estado"], "cumplida")
        self.assertAlmostEqual(sum(res["p_por_ce"].values()), 100, places=2)
        self.assertTrue(all(v > 0 for v in res["pil_por_il"].values()))

    def test_porcentaje_imposible_se_explica_y_no_se_aplica(self):
        res = _res(_r("col:IE", {"Examen": 60, "Proyecto": 30, "Portfolio": 40}))
        inf = res["restricciones"][0]
        self.assertEqual(inf["estado"], "incompatible")
        self.assertIn("Portfolio", inf["mensajes"][0])
        self.assertAlmostEqual(_suma(res, FILAS, "IE", "Portfolio"), 10, places=5)

    def test_las_horas_se_aproximan_sin_estropear_las_exactas(self):
        res = _res(IE, _r("horas", modo="aprox"), minimo=0)
        self.assertAlmostEqual(_suma(res, FILAS, "SA", 1), 75, places=1)
        self.assertAlmostEqual(_suma(res, FILAS, "IE", "Examen"), 60, places=5)

    def test_una_restriccion_posterior_incompatible(self):
        res = _res(IE, _r("col:CC", {"Rúbrica": 80}))  # Rúbrica = Proyecto = 30
        inf = res["restricciones"][1]
        self.assertEqual(inf["estado"], "incompatible")
        opcion = {o["id"]: o for o in inf["opciones"]}["Rúbrica"]
        self.assertAlmostEqual(opcion["max"], 30, places=5)

    def test_sin_grados_de_libertad(self):
        res = _res(IE, _r("col:CE", {"1.1": 40, "1.2": 30}), _r("col:SA", {"1": 50}))
        self.assertEqual(res["libertad"], 0)
        self.assertTrue(all(c["fijables"] == 0 for c in res["candidatas"]))

    def test_solo_p_no_toca_los_pil(self):
        res = _res(_r("col:CE", {"1.1": 50}), variables="p")
        self.assertIsNone(res["pil_por_il"])
        self.assertAlmostEqual(res["p_por_ce"]["1.1"], 50, places=3)
        self.assertEqual(res["incognitas"], 3)

    def test_solo_pil_no_cambia_el_peso_de_los_criterios(self):
        res = _res(_r("col:IE", {"Examen": 55}), variables="pil")
        self.assertIsNone(res["p_por_ce"])
        for v in res["ce_nuevo"].values():
            self.assertAlmostEqual(v, 100 / 3, places=5)
        self.assertAlmostEqual(_suma(res, FILAS, "IE", "Examen"), 55, places=5)

    def test_sin_restricciones_se_quedan_los_pesos(self):
        res = _res()
        for _il_, _ce, antes, ahora in res["il"]:
            self.assertAlmostEqual(antes, ahora, places=4)

    def test_configuracion_rota_o_columna_desaparecida(self):
        cfg = aj.normalizar_config({"restricciones": [None, {"col": "cat:9", "objetivos": {"a": "x"}}]})
        self.assertEqual(cfg["restricciones"][0]["objetivos"], {})
        self.assertEqual(_res(*cfg["restricciones"])["restricciones"][0]["estado"], "sin_datos")


if __name__ == "__main__":
    unittest.main()
