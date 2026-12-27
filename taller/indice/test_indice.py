import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import indice  # noqa: E402


class Indice(unittest.TestCase):
    def test_resume_py_y_md_y_salta_basura(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            (raiz / "motor").mkdir()
            (raiz / "motor" / "profile.py").write_text('"""Modelos del perfil."""\nclass ScoringConfig: pass\ndef cargar(): pass\n', encoding="utf-8")
            (raiz / "README.md").write_text("# Mi proyecto\ntexto", encoding="utf-8")
            (raiz / ".venv").mkdir()
            (raiz / ".venv" / "x.py").write_text("", encoding="utf-8")
            (raiz / "roto.py").write_text("def (", encoding="utf-8")
            texto = indice.generar(raiz)
        self.assertIn("- profile.py — Modelos del perfil. · ScoringConfig, cargar", texto)
        self.assertIn("- README.md — Mi proyecto", texto)
        self.assertIn("roto.py — (no se pudo analizar)", texto)
        self.assertNotIn(".venv", texto)

    def test_recorta_carpetas_grandes(self):
        with tempfile.TemporaryDirectory() as t:
            for i in range(indice.MAX_POR_CARPETA + 3):
                (Path(t) / f"d{i:02}.csv").write_text("a", encoding="utf-8")
            self.assertIn("… y 3 archivos más", indice.generar(t))


if __name__ == "__main__":
    unittest.main()
