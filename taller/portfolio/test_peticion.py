import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import peticion  # noqa: E402
import registro  # noqa: E402

OFERTA = [
    {"nombre": "Meteo", "repo": "x/meteo", "series_en": "s.json", "ofrece": [
        {"que": "Bolsa", "estado": "hecho", "donde": "a.py", "etiquetas": ["bolsa", "cotización"], "series": ["vix"]},
        {"que": "API", "estado": "pendiente", "donde": "check", "etiquetas": ["api"]}]},
    {"nombre": "Semi", "repo": None, "ofrece": [{"que": "Chips", "estado": "hecho", "donde": "b", "etiquetas": ["chips"]}]},
]


def pide(etiquetas, **cambios):
    base = {c: "x" for c in peticion.CAMPOS}
    return {**base, "id": "p", "de": "Semi", "fecha": "2026-12-25", "etiquetas": etiquetas,
            "respuesta": None, **cambios}


class Peticiones(unittest.TestCase):
    def test_valida_y_rechaza(self):
        nombres = {"Semi"}
        self.assertEqual(peticion.validar(pide(["bolsa"]), "p", nombres), [])
        for mala in (pide([]), pide(["a"], decision=" "), pide(["a"], de="Nadie"),
                     pide(["a"], fecha="ayer"), pide(["a"], fecha="2026-99-99"), pide(["a"], inventado=1), pide(["a"], id="q"), []):
            self.assertTrue(peticion.validar(mala, "p", nombres), mala)

    def test_responde_segun_lo_que_hay(self):
        casos = ((["cotizacion"], "TENGO", "Meteo"), (["bolsa", "acciones"], "PARECIDO", "Semi"),
                 (["api"], "PARECIDO", "Semi"), (["nada"], "NO TENGO", "Semi"), (["chips"], "NO TENGO", "Semi"))
        for etiquetas, resultado, resuelve in casos:
            r = peticion.responder(pide(etiquetas), OFERTA)
            self.assertEqual((r["resultado"], r["resuelve"]), (resultado, resuelve), etiquetas)
        self.assertEqual(peticion.responder(pide(["nada"], unidad="por definir"), OFERTA)["por_definir"], ["unidad"])

    def test_valida_la_oferta(self):
        buena = {"nombre": "A", "repo": None, "comprobado": "2026-12-25", "ofrece": [
            {"que": "x", "estado": "hecho", "donde": "y", "etiquetas": ["z"]}]}
        self.assertEqual(peticion.validar_oferta([buena]), [])
        o = buena["ofrece"][0]
        malas = [{**o, "estado": "inventado"}, {**o, "etiquetas": None}, {**o, "etiquetas": []}, {**o, "etiqueta": ["z"]},
                 {k: v for k, v in o.items() if k != "etiquetas"}, None]
        for mala in [[{**buena, "ofrece": [m]}] for m in malas] + [[buena, buena], [{**buena, "ofrece": None}], [None], {}]:
            self.assertTrue(peticion.validar_oferta(mala), mala)

    def test_validar_rechaza_respuestas_que_no_salen_de_la_oferta(self):
        oferta = [{**{k: v for k, v in p.items() if k != "series_en"}, "comprobado": None} for p in OFERTA]
        with tempfile.TemporaryDirectory() as t, mock.patch.object(registro, "oferta", lambda: oferta), \
                mock.patch.object(peticion, "PETICIONES", Path(t)), mock.patch.object(sys, "argv", ["peticion.py", "--validar"]), \
                contextlib.redirect_stdout(io.StringIO()):
            p = pide(["bolsa"])
            for respuesta, codigo in ((peticion.responder(p, oferta), 0), ("mentira", 1), (None, 1)):
                (Path(t) / "p.json").write_text(json.dumps({**p, "respuesta": respuesta}), encoding="utf-8")
                self.assertEqual(peticion.main(), codigo, respuesta)

    def test_detecta_series_cambiadas(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "s.json").write_text(json.dumps({"kpis": [{"kpi": "vix"}, {"kpi": "sox"}]}), encoding="utf-8")
            self.assertEqual(peticion.series_cambiadas(OFERTA[0], Path(t)), ["sox"])

    def test_tema_incluye_la_oferta_y_excluye_el_propio_proyecto(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "meteo").mkdir()
            (Path(t) / "meteo" / "PROYECTO.md").write_text("---\nrepo: x/meteo\n---\n", encoding="utf-8")
            with mock.patch.object(registro, "PROYECTOS", Path(t)), mock.patch.object(registro, "oferta", lambda: OFERTA):
                self.assertIn("Meteo ofrece (hecho) · Bolsa", registro.tema("bolsa"))
                self.assertNotIn("Meteo ofrece (hecho) · Bolsa", registro.tema("bolsa", excluir="meteo"))
                self.assertFalse([l for l in registro.tema("api") if "ofrece" in l])  # pendiente no es «ya hecho»
                self.assertIn("- Semi: None", registro.tabla([{"nombre": "P", "repo": "x/meteo", "estado": "", "avance": "", "departamentos": [],
                                                              "etiquetas": [], "piezas": [], "lecciones": [], "derivo_a": ""}]))


if __name__ == "__main__":
    unittest.main()
