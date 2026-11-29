import unittest

from tools import distribuciones as dist

IL = [
    {"IL": "1.1.1", "CE": "1.1", "PIL": 1, "IE": "Examen", "SA": 1, "CAT": {1: 2}},
    {"IL": "1.1.2", "CE": "1.1", "PIL": 1, "IE": "", "SA": 1, "CAT": {1: 2, 4: 5}},
    {"IL": "1.2.1", "CE": "1.2", "PIL": 1, "IE": "Examen", "SA": 2, "CAT": {}},
]
CATS = [
    {"id": 1, "nombre": "Destrezas", "opciones": [{"id": 2, "nombre": "Reading"}]},
    {"id": 4, "nombre": "Sub", "opciones": [{"id": 5, "nombre": "Readers"}]},
]
P = {"1.1": 60, "1.2": 40}


class Distribuciones(unittest.TestCase):
    def test_distribucion(self):
        datos, sin = dist.distribucion(IL, CATS, P, "col:IE")
        self.assertEqual([k for k, _ in datos], ["Examen"])
        self.assertAlmostEqual(datos[0][1], 70)
        self.assertAlmostEqual(sin, 30)

    def test_tabla_por_niveles(self):
        arbol = dist.tabla_dinamica(IL, CATS, P, ["cat:1", "cat:4"])
        self.assertEqual([n["nombre"] for n in arbol], ["Reading", "Sin categoría"])
        self.assertEqual([h["nombre"] for h in arbol[0]["hijos"]], ["Reading", "Readers"])
        self.assertAlmostEqual(sum(n["peso"] for n in arbol), 100)
        html = dist.tabla_dinamica_html(arbol, ["Destrezas", "Sub"])
        self.assertEqual(html.count('rowspan="2"'), 2)

    def test_columna_inexistente(self):
        self.assertEqual(dist.tabla_dinamica(IL, CATS, P, ["cat:99"]), [])


if __name__ == "__main__":
    unittest.main()
