"""Taller · la ficha del check vale para un check sin cajas (CCC) y otro con cajas (ficticio)."""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("validar_check", HERE / "validar_check.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

REALES = [(ROOT / "CONTEXTO.md", "Check canónico"),
          (HERE / "fixtures/reservas.md", "Check canónico de Reservas")]


class FichaCheckTests(unittest.TestCase):
    def test_checks_reales_pasan(self):
        for path, section in REALES:
            with self.subTest(path=path.name):
                self.assertEqual(v.problems(path.read_text(encoding="utf-8"), section), [])

    def test_estado_no_derivado_se_detecta(self):
        text = (HERE / "fixtures/reservas.md").read_text(encoding="utf-8").replace(
            "* ⏳ P0. Reservas en línea", "* ✅ P0. Reservas en línea")
        self.assertTrue(any("P0 está ✅" in p for p in v.problems(text, "Check canónico de Reservas")))

    def test_formato_roto_para(self):
        text = "## Check canónico\n\n* ⏳ P0. Algo\n  1. ⏳ P0.1 Tarea\n### Tabla dentro\n"
        with self.assertRaises(ValueError):
            v.problems(text, "Check canónico")
        self.assertEqual(v.main(["--check", str(ROOT / "CONTEXTO.md"), "--section", "Check canónico"]), 0)


if __name__ == "__main__":
    unittest.main()
