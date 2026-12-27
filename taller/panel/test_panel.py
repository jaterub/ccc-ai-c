import os
import re
import sys
import time
import unittest
import json
import shutil
import tempfile
import subprocess
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel  # noqa: E402

CHECK = """# Demo

## Check canónico

* ⏳ P0. Fase cero
  1. ✅ P0.1 Hecha
  2. ☐ P0.2 Pendiente

* ⏳ P1. Fase uno
  A. ☐ P1.A Caja
    1. ☐ P1.1 Tarea en caja

## Otra sección
* ☐ P0. Fuera del check
"""


class CambiarEstados(unittest.TestCase):
    def test_cambia_tarea_directa_y_en_caja(self):
        nuevo = panel.cambiar_estados(CHECK, "Check canónico", {"P0.2": "⏳", "P1.1": "⏸️"})
        self.assertIn("  2. ⏳ P0.2 Pendiente", nuevo)
        self.assertIn("    1. ⏸️ P1.1 Tarea en caja", nuevo)

    def test_no_toca_fuera_de_la_seccion(self):
        nuevo = panel.cambiar_estados(CHECK, "Check canónico", {"P0.2": "✅"})
        self.assertIn("* ✅ P0. Fase cero", nuevo)
        self.assertIn("* ☐ P0. Fuera del check", nuevo)

    def test_recalcula_caja_y_padre(self):
        nuevo = panel.cambiar_estados(CHECK, "Check canónico", {"P1.1": "✅"})
        self.assertIn("    1. ✅ P1.1 Tarea en caja", nuevo)
        self.assertIn("  A. ✅ P1.A Caja", nuevo)
        self.assertIn("* ✅ P1. Fase uno", nuevo)
        nuevo = panel.cambiar_estados(CHECK, "Check canónico", {"P0.1": "☐"})
        self.assertIn("* ☐ P0. Fase cero", nuevo)
        nuevo = panel.cambiar_estados(CHECK, "Check canónico", {"P1.1": "⏸️"})
        self.assertIn("  A. ⏸️ P1.A Caja", nuevo)
        self.assertIn("* ⏸️ P1. Fase uno", nuevo)

    def test_diferencias_incluye_derivados(self):
        nuevo = panel.cambiar_estados(CHECK, "Check canónico", {"P1.1": "⏳"})
        self.assertEqual(panel.diferencias(CHECK, nuevo, "Check canónico"), {"P1.A": "⏳", "P1.1": "⏳"})

    def test_id_inexistente_para(self):
        with self.assertRaises(ValueError):
            panel.cambiar_estados(CHECK, "Check canónico", {"P9.9": "✅"})


def carpeta(raiz, nombre, remoto=None, archivos=None):
    d = raiz / nombre
    (d / ".git").mkdir(parents=True)
    if remoto:
        (d / ".git/config").write_text(f'[core]\n\tbare = false\n[remote "origin"]\n\turl = {remoto}\n\tfetch = +refs/heads/*\n', encoding="utf-8")
    for ruta, contenido in (archivos or {}).items():
        (d / ruta).parent.mkdir(parents=True, exist_ok=True)
        (d / ruta).write_text(panel.json.dumps(contenido), encoding="utf-8-sig")


class Descubrimiento(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        self.guardado = panel.CARPETA, panel.OCULTOS
        panel.CARPETA, panel.OCULTOS = raiz / "Projects", raiz / "ocultos.json"
        carpeta(panel.CARPETA, "reservas", "https://github.com/demo/reservas.git",
                {".claude/piezas.json": {"origen": "demo/ccc-ai", "piezas": ["check/ficha"], "kanban": True,
                                         "params": {"check_section": "Check canónico de Reservas"}}})
        carpeta(panel.CARPETA, "Biblioteca", "git@github.com:demo/Biblioteca.git",
                {".github/canonical-check.json": {"section": "Check canónico", "project_id": "PVT_x"}})
        carpeta(panel.CARPETA, "CCC-AI", "https://github.com/demo/CCC-AI")
        carpeta(panel.CARPETA, "viejo", "https://github.com/demo/viejo",
                {".claude/piezas.json": {"origen": "otro/repo", "piezas": ["x"]}})
        carpeta(panel.CARPETA, "sin-remoto")

    def tearDown(self):
        panel.CARPETA, panel.OCULTOS = self.guardado
        self.tmp.cleanup()

    def test_todas_las_carpetas_y_cupula_primero(self):
        ps = list(panel.proyectos().values())
        self.assertEqual([p["nombre"] for p in ps], ["CCC-AI", "Biblioteca", "reservas", "sin-remoto", "viejo"])
        self.assertTrue(ps[0]["cupula"])
        self.assertEqual(ps[1]["repo"], "demo/Biblioteca")
        self.assertEqual(ps[1]["tablero_id"], "PVT_x")
        self.assertEqual(ps[2]["seccion"], "Check canónico de Reservas")
        self.assertIsNone(ps[3]["repo"])

    def test_piezas_de_otro_origen_no_cuentan(self):
        self.assertEqual(panel.proyectos()["viejo"]["piezas"], [])

    def test_ocultar_y_mostrar_sin_tocar_la_carpeta(self):
        panel.ocultar("viejo", False)
        self.assertNotIn("viejo", panel.proyectos())
        self.assertTrue((panel.CARPETA / "viejo").is_dir())
        self.assertEqual([o["id"] for o in panel.ocultos_lista()], ["viejo"])
        panel.ocultar("viejo", True)
        self.assertIn("viejo", panel.proyectos())

    def test_lista_del_mas_reciente_al_mas_antiguo(self):
        fechas = {"ccc-ai": "2026-12-01T00:00:00Z", "reservas": "2026-12-04T00:00:00Z"}
        original = panel.resumen
        panel.resumen = lambda p: {**p, "tocado": fechas.get(p["id"], "2020-01-01T00:00:00Z")}
        try:
            self.assertEqual([r["id"] for r in panel.lista()][:2], ["reservas", "ccc-ai"])
        finally:
            panel.resumen = original

    def test_tocado_local_sin_git_usa_la_carpeta(self):
        self.assertRegex(panel.tocado_local(panel.CARPETA / "sin-remoto"), r"^\d{4}-\d\d-\d\dT")

    def test_foreign_remote_activity_does_not_change_local_order(self):
        projects = {
            "rea": {"id": "rea", "repo": "morluto/rea", "carpeta": "rea", "seccion": "Check"},
            "local": {"id": "local", "repo": None, "carpeta": "local", "seccion": "Check"},
        }
        dates = {"rea": "2026-11-27T00:00:00Z", "local": "2026-12-01T00:00:00Z"}
        def remote(method, route):
            return [] if "/pulls?" in route else {"pushed_at": "2026-12-05T00:00:00Z"}
        with patch.object(panel, "proyectos", return_value=projects), \
             patch.object(panel, "tocado_local", side_effect=dates.get), \
             patch.object(panel, "leer_contexto", side_effect=FileNotFoundError), \
             patch.object(panel, "gh", side_effect=remote):
            results = panel.lista()
        self.assertEqual([item["id"] for item in results], ["local", "rea"])
        self.assertEqual(results[1]["tocado"], dates["rea"])

    def test_owner_remote_activity_is_case_insensitive(self):
        project = {"repo": "DeMo/demo", "carpeta": "demo", "seccion": "Check"}
        with patch.object(panel, "tocado_local", return_value="2026-11-27T00:00:00Z"), \
             patch.object(panel, "leer_contexto", side_effect=FileNotFoundError), \
             patch.object(panel, "gh", side_effect=[[], {"pushed_at": "2026-12-05T00:00:00Z"}]):
            self.assertEqual(panel.resumen(project)["tocado"], "2026-12-05T00:00:00Z")

    def test_resumen_dice_que_sigue(self):
        project = {"repo": None, "carpeta": "demo", "seccion": "Check canónico"}
        for estados, sigue in ((("✅", "☐", "⏳"), "Tarea 3"), (("✅", "☐", "⏸️"), "Tarea 2"), (("✅", "✅", "✅"), None)):
            tareas = [{"title": f"Tarea {i}", "status": e} for i, e in enumerate(estados, 1)]
            with self.subTest(estados=estados), patch.object(panel, "tocado_local", return_value=""), \
                 patch.object(panel, "leer_contexto", return_value=("", None)), \
                 patch.object(panel, "parse_canonical", return_value=[{"children": tareas}]):
                self.assertEqual(panel.resumen(project)["sigue"], sigue)

    def test_piezas_muestran_quien_las_usa(self):
        ficha = next(p for p in panel.piezas() if p["id"] == "check/ficha")
        self.assertEqual(ficha["usada_por"], ["reservas"])


def sample_order():
    return {"id": "S1", "que": "Update panel", "de": "coordinador", "para": "codex",
            "puede_tocar": ["taller/panel/panel.py"], "leer": ["taller/panel/test_panel.py"],
            "comprobacion": "python -m unittest", "presupuesto_tokens": 40000, "entrega": "Tested changes"}


class AgentRoom(unittest.TestCase):
    def setUp(self):
        import tempfile
        root = panel.RAIZ / ".runs" / "panel-s3"
        root.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=root)
        self.root = Path(self.tmp.name)
        self.saved = panel._ejecuciones, panel._rooms, panel.ORDERS, panel.REGISTROS
        panel._ejecuciones, panel._rooms = {}, {}
        panel.ORDERS, panel.REGISTROS = self.root / "pedidos", self.root / "ejecuciones"
        panel.REGISTROS.mkdir()
        self.project = {"id": "demo", "nombre": "Demo", "carpeta": str(self.root / "demo")}
        Path(self.project["carpeta"]).mkdir()
        (Path(self.project["carpeta"]) / ".git").mkdir()
        self.launcher = patch.object(panel, "encargar", side_effect=self.fake_launch)
        self.launcher.start()
        self.commands = patch.object(panel, "run_publish_command", return_value=subprocess.CompletedProcess([], 0, " file.py | 1 +\n", ""))
        self.command_mock = self.commands.start()
        self.order = sample_order()
        self.order["comprobacion"] = subprocess.list2cmdline([sys.executable, "-c", "from pathlib import Path; Path('panel-check.txt').write_text('checked'); print('panel checked')"])
        source = self.fake_launch(self.project, "coordinador", "Prepare")["id"]
        self.finish(source, self.order)
        self.room = panel.create_room(source, self.order)

    def tearDown(self):
        self.launcher.stop()
        self.commands.stop()
        panel._ejecuciones, panel._rooms, panel.ORDERS, panel.REGISTROS = self.saved
        self.tmp.cleanup()

    def fake_launch(self, project, agent, prompt, sesion=None, pedido=None, workspace=None):
        id_ = "turn-" + str(len(panel._ejecuciones))
        if agent != "coordinador" and workspace is None:
            folder = self.root / "demo.wt" / id_
            folder.mkdir(parents=True)
            workspace = {"main_folder": self.project["carpeta"], "folder": str(folder), "id": id_, "branch": "panel/" + id_}
            project = {**project, "carpeta": str(folder)}
        log = panel.REGISTROS / (id_ + ".log")
        log.write_text("", encoding="utf-8")
        execution = {"id": id_, "p": project, "proyecto": "Demo", "agente": agent, "prompt": prompt,
                     "sesion": sesion or "session-" + id_, "workspace": workspace, "registro": log,
                     "estado": "en curso", "inicio": "2026-12-05T00:00:00Z"}
        panel._ejecuciones[id_] = execution
        panel.save_execution(execution)
        return {"id": id_}

    def finish(self, id_, message, raw=False):
        execution = panel._ejecuciones[id_]
        text = message if raw else "```json\n" + json.dumps(message) + "\n```"
        if execution["agente"] == "coordinador":
            text = json.dumps({"result": text, "usage": {"input_tokens": 10, "output_tokens": 5}})
        else:
            text = "OpenAI Codex\ntokens used\n123\n" + text
        execution["registro"].write_text(text, encoding="utf-8")
        execution["estado"] = "terminado"
        panel.estado(execution)

    def delivery(self):
        return {"pedido_id": "S1", "resumen": "Done", "archivos": ["file.py"],
                "comprobacion_propuesta": "Do not execute this suggestion", "limitaciones": []}

    def complete_b(self):
        self.finish(self.room["ejecuciones"]["B"][-1], self.delivery())
        panel.advance_room(self.room)

    def verdict(self, complies):
        self.finish(self.room["ejecuciones"]["A"][-1],
                    {"pedido_id": "S1", "cumple": complies, "motivo": "Reviewed", "faltas": [] if complies else ["Fix file"]})
        panel.advance_room(self.room)

    def test_happy_path_and_panel_owns_check(self):
        panel.room_action("S1", "aprobar", {})
        b = panel._ejecuciones[self.room["ejecuciones"]["B"][-1]]
        with self.assertRaisesRegex(ValueError, "cumple=true"):
            panel.publish_execution(b["id"], "", "", "")
        self.assertFalse((Path(b["p"]["carpeta"]) / "panel-check.txt").exists())
        self.complete_b()
        self.assertTrue((Path(b["p"]["carpeta"]) / "panel-check.txt").is_file())
        self.assertEqual(self.room["comprobacion"]["codigo"], 0)
        a = panel._ejecuciones[self.room["ejecuciones"]["A"][-1]]
        self.assertEqual(a["sesion"], "session-turn-0")
        self.assertEqual(a["p"]["carpeta"], self.project["carpeta"])
        for evidence in ("panel checked", "file.py | 1 +", "Do not execute this suggestion"):
            self.assertIn(evidence, a["prompt"])
        self.verdict(True)
        self.assertEqual(self.room["estado"], "cumple")
        with patch.object(panel, "publish_execution", return_value={"url": "https://example.test/pull/1"}) as publish:
            panel.room_action("S1", "publicar", {"branch": "branch", "title": "Title", "snapshot": "snapshot"})
        publish.assert_called_once_with(b["id"], "branch", "Title", "snapshot")
        self.assertEqual(panel.json_local(panel.ORDERS / "S1.json")["estado"], "publicado")
        self.assertEqual(self.room["gasto"]["tokens"], 153)

    def test_invalid_json_does_not_advance_retry_same_session(self):
        panel.room_action("S1", "aprobar", {})
        first = self.room["ejecuciones"]["B"][-1]
        self.finish(first, {"pedido_id": "wrong"})
        panel.advance_room(self.room)
        self.assertEqual(self.room["estado"], "en_ejecucion")
        self.assertTrue(self.room["error"])
        self.assertEqual(self.room["mensajes"], [])
        self.command_mock.assert_not_called()
        panel.room_action("S1", "reintentar", {})
        retry = panel._ejecuciones[self.room["ejecuciones"]["B"][-1]]
        self.assertEqual(retry["sesion"], panel._ejecuciones[first]["sesion"])
        self.assertIn("solo el JSON", retry["prompt"])
        self.complete_b()
        self.finish(self.room["ejecuciones"]["A"][-1], {"pedido_id": "S1", "cumple": "true", "motivo": "Bad", "faltas": []})
        panel.advance_room(self.room)
        self.assertEqual(self.room["estado"], "en_revision")
        self.assertIn("cumple", self.room["error"])
        with self.assertRaisesRegex(ValueError, "cumple=true"):
            panel.room_action("S1", "publicar", {})
        panel.room_action("S1", "reintentar", {})
        self.verdict(True)
        self.assertEqual(self.room["estado"], "cumple")

    def test_return_and_two_return_limit(self):
        panel.room_action("S1", "aprobar", {})
        original = panel._ejecuciones[self.room["ejecuciones"]["B"][-1]]
        for turn in range(3):
            self.complete_b()
            self.verdict(False)
            self.assertEqual(self.room["estado"], "no_cumple")
            if turn < 2:
                panel.room_action("S1", "devolver", {})
                child = panel._ejecuciones[self.room["ejecuciones"]["B"][-1]]
                self.assertEqual(child["sesion"], original["sesion"])
                self.assertEqual(child["workspace"], original["workspace"])
                self.assertIn('"cumple": false', child["prompt"])
        self.assertEqual(self.room["vueltas"], 2)
        self.assertTrue(self.room["parado"])
        with self.assertRaisesRegex(ValueError, "tope"):
            panel.room_action("S1", "devolver", {})

    def test_restart_mid_execution_keeps_order_and_can_resume(self):
        panel.room_action("S1", "aprobar", {})
        expected = json.loads(json.dumps(self.room))
        panel._ejecuciones, panel._rooms = {}, {}
        panel.load_executions()
        panel.load_rooms()
        self.room = panel._rooms["S1"]
        self.assertEqual(self.room, expected)
        panel.advance_room(self.room)
        self.assertIn("interrumpida", self.room["error"])
        panel.room_action("S1", "continuar", {"agente": "B", "prompt": "Resume"})
        self.complete_b()
        self.verdict(True)
        self.assertEqual(self.room["estado"], "cumple")

    def test_verdict_with_text_before_json_inside_claude_envelope(self):
        verdict = {"pedido_id": "S1", "cumple": True, "motivo": "Ok", "faltas": []}
        output = json.dumps({"result": "He revisado la evidencia.\n```json\n" + json.dumps(verdict) + "\n```"})
        self.assertEqual(panel.agent_message(output, "S1", "A"), verdict)

    def test_message_contract_rejects_extra_fields_wrong_identity_and_non_json(self):
        for message in ({**self.delivery(), "extra": 1}, {**self.delivery(), "pedido_id": "other"},
                        {**self.delivery(), "archivos": "file.py"}):
            with self.assertRaises(ValueError):
                panel.validate_message(message, "S1", "B")
        with self.assertRaises(ValueError):
            panel.agent_message(json.dumps(self.delivery()), "S1", "B")

    def test_restart_during_review_preserves_evidence_without_rechecking(self):
        panel.room_action("S1", "aprobar", {})
        self.complete_b()
        expected = json.loads(json.dumps(self.room))
        panel._ejecuciones, panel._rooms = {}, {}
        panel.load_executions()
        panel.load_rooms()
        self.room = panel._rooms["S1"]
        self.assertEqual(self.room, expected)
        with patch.object(panel, "run_order_check") as check:
            panel.advance_room(self.room)
            panel.room_action("S1", "reintentar", {})
            self.verdict(True)
        check.assert_not_called()
        self.assertEqual(self.room["estado"], "cumple")

    def test_legacy_controls_cannot_publish_or_continue_outside_room(self):
        panel.room_action("S1", "aprobar", {})
        b = self.room["ejecuciones"]["B"][-1]
        with self.assertRaisesRegex(ValueError, "cumple=true"):
            panel.execution_action(b, "publicar", {})
        with self.assertRaisesRegex(ValueError, "Sala"):
            panel.continuar(b, "Bypass review")
        self.assertEqual(panel.ejecucion(b)["sala"], "S1")


class OrderAndSpending(unittest.TestCase):
    def test_valid_order_and_full_prompt(self):
        order = sample_order()
        self.assertEqual(panel.validate_order(order), order)
        prompt = panel.order_prompt(order)
        self.assertIn("Solo puedes tocar: " + json.dumps(order["puede_tocar"]), prompt)
        embedded = prompt.split("Pedido:\n", 1)[1].split("\n\nSolo puedes tocar:", 1)[0]
        self.assertEqual(json.loads(embedded), order)

    def test_missing_fields_and_invalid_types(self):
        order = sample_order()
        for field in order:
            with self.subTest(field=field):
                missing = {key: value for key, value in order.items() if key != field}
                with self.assertRaisesRegex(ValueError, "falta " + field):
                    panel.validate_order(missing)
                invalid = dict(order, **{field: None})
                with self.assertRaisesRegex(ValueError, field):
                    panel.validate_order(invalid)
        for field, value in (("para", "other"), ("presupuesto_tokens", True), ("presupuesto_tokens", -1),
                             ("presupuesto_tokens", 1.5), ("leer", [5]), ("puede_tocar", "file.py")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                panel.validate_order(dict(order, **{field: value}))

    def test_effective_model(self):
        self.assertEqual(panel.read_model("codex", "header\nmodel: gpt-x\nrest"), "gpt-x")
        self.assertEqual(panel.read_model("claude", json.dumps({"modelUsage": {"m1": {}, "m2": {}}})), "m1, m2")
        for agent, output in (("codex", "no header"), ("claude", "not json"), ("claude", "{}")):
            self.assertIsNone(panel.read_model(agent, output))

    def test_old_record_without_end_or_model_loads(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(panel, "REGISTROS", Path(folder)):
            id_ = "20260101-000000-old-00000000"
            (Path(folder) / (id_ + ".log")).write_text("legacy", encoding="utf-8")
            (Path(folder) / (id_ + ".json")).write_text(json.dumps({"id": id_, "proyecto": "Old", "agente": "codex",
                "estado": "terminado", "inicio": "2026-01-01T00:00:00Z", "p": {"id": "old", "nombre": "Old", "carpeta": folder}}), encoding="utf-8")
            panel._ejecuciones.clear()
            panel.load_executions()
            record = json.loads((Path(folder) / (id_ + ".json")).read_text(encoding="utf-8"))
            self.assertIsNone(record["fin"])
            self.assertIsNone(record["modelo"])
            panel._ejecuciones.clear()

    def test_mission_totals_keep_unknowns(self):
        runs = [
            {"id": "a", "mision": "a", "padre": None, "agente": "coordinador", "tokens": 100, "coste_usd": 0.5,
             "inicio": "2026-12-07T10:00:00Z", "fin": "2026-12-07T10:01:00Z"},
            {"id": "b", "mision": "a", "padre": "a", "agente": "codex", "tokens": 300, "coste_usd": None,
             "inicio": "2026-12-07T10:01:00Z", "fin": "2026-12-07T10:03:00Z"},
            {"id": "c", "mision": "a", "padre": "b", "agente": "codex", "tokens": None, "coste_usd": None,
             "inicio": "2026-12-07T10:03:00Z", "fin": None},
            {"id": "old", "agente": "codex", "tokens": 7, "coste_usd": None, "inicio": "2026-01-01T00:00:00Z"}]
        self.assertEqual(panel.mission_totals(runs[:2])["a"]["segundos"], 180)
        self.assertEqual(panel.mission_totals(runs[:2])["a"]["segundos_agente"], 180)
        totals = panel.mission_totals(runs)
        self.assertEqual(totals["a"], {"intentos": 3, "agentes": 2, "tokens": 400, "sin_dato": 1,
                                       "coste_usd": None, "segundos": None, "segundos_agente": None, "titulo": None,
                                       "reintentos": 2, "aprobaciones": 0, "denegaciones": 0, "correctivas": 0,
                                       "presupuesto": None, "evaluacion": None})
        self.assertEqual(totals["old"]["intentos"], 1)
        runs[2]["tokens"] = 350
        with patch.object(panel, "CODEX_TOKENS_CUMULATIVE", True):
            self.assertEqual(panel.mission_totals(runs)["a"]["tokens"], 450)

    def test_closed_execution_reads_log_once(self):
        execution = {"id": "x", "estado": "terminado", "inicio": "2026-12-07T10:00:00Z", "p": {"id": "p"}}
        with patch.object(panel, "refresh_execution") as refresh, patch.object(panel, "save_execution"):
            for _ in range(3):
                panel.estado(execution)
        self.assertEqual(refresh.call_count, 1)

    def test_codex_token_separators(self):
        for value in ("43.924", "43,924"):
            with self.subTest(value=value):
                self.assertEqual(panel.read_spending("codex", "tokens used\r\n" + value + "\r\nDone")["tokens"], 43924)
        self.assertIsNone(panel.read_spending("codex", "Running")["tokens"])

    def test_provider_usage_and_cost(self):
        usage = {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 30}
        for agent in ("claude", "coordinador"):
            spending = panel.read_spending(agent, json.dumps({"usage": usage, "total_cost_usd": 0.02}))
            self.assertEqual(spending, {"tokens": 120, "tokens_cache": 80, "uso": usage, "coste_usd": 0.02})
        self.assertIsNone(panel.read_spending("claude", '{"usage":{"total_tokens":42}}')["tokens"])

    def test_project_and_day_totals(self):
        records = [{"p": {"id": project}, "inicio": date + "T12:00:00Z", "tokens": tokens, "coste_usd": cost}
                   for project, date, tokens, cost in (("a", "2026-12-05", 100, 0.1), ("a", "2026-12-05", 200, 0.2),
                       ("a", "2026-12-06", 20, None), ("b", "2026-12-05", 7, None), ("a", "2026-12-05", None, None))]
        totals = panel.daily_totals(records)
        self.assertEqual(totals[("a", "2026-12-05")]["tokens"], 300)
        self.assertAlmostEqual(totals[("a", "2026-12-05")]["coste_usd"], 0.3)
        self.assertEqual(totals[("a", "2026-12-05")]["sin_dato"], 1)
        self.assertEqual(totals[("a", "2026-12-06")]["tokens"], 20)
        self.assertEqual(totals[("b", "2026-12-05")]["tokens"], 7)

    def test_budget_warning_and_persistence(self):
        folder = panel.RAIZ / ".runs/panel-s1"
        folder.mkdir(parents=True, exist_ok=True)
        import tempfile
        with tempfile.TemporaryDirectory(dir=folder) as temporary:
            log = Path(temporary) / "budget.log"
            log.write_text("tokens used\n43.924\nDone", encoding="utf-8")
            execution = {"id": "budget", "registro": log, "agente": "codex", "p": {"id": "a", "carpeta": temporary},
                         "presupuesto_tokens": 40000, "estado": "terminado", "inicio": "2026-12-05T00:00:00Z"}
            self.assertEqual(panel.estado(execution), "terminado")
            saved = json.loads(log.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertTrue(saved["sobre_presupuesto"])
            self.assertEqual(saved["tokens"], 43924)
            execution["presupuesto_tokens"] = 43924
            panel.estado(execution)
            self.assertFalse(execution["sobre_presupuesto"])

    def test_budget_excludes_cached_tokens_and_preserves_breakdown(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "usage.log"
            usage = {"input_tokens": 10, "output_tokens": 20,
                     "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 2000}
            log.write_text(json.dumps({"usage": usage}), encoding="utf-8")
            execution = {"registro": log, "agente": "claude", "presupuesto_tokens": 30}
            panel.refresh_execution(execution)
            self.assertEqual(execution["tokens"], 30)
            self.assertEqual(execution["tokens_cache"], 3000)
            self.assertEqual(execution["uso"], usage)
            self.assertFalse(execution["sobre_presupuesto"])
            self.assertEqual(panel.daily_totals([{**execution, "p": {"id": "demo"}, "inicio": "2026-12-05"}])[
                ("demo", "2026-12-05")]["tokens_cache"], 3000)
            execution["agente"] = "coordinador"
            log.write_text(json.dumps({"result": '```json\n' + json.dumps(sample_order()) + '\n```'}), encoding="utf-8")
            panel.refresh_execution(execution)
            self.assertEqual(execution["pedido"], sample_order())
            log.write_text('{"result":"{}"}', encoding="utf-8")
            panel.refresh_execution(execution)
            self.assertIsNone(execution["pedido"])
            self.assertIn("falta id", execution["pedido_error"])


class Encargos(unittest.TestCase):
    def setUp(self):
        import tempfile
        execution_records = patch.dict(panel._ejecuciones, {}, clear=True)
        execution_records.start()
        self.addCleanup(execution_records.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.guardado = panel.AGENTES, panel.REGISTROS, panel.shutil.which
        panel.REGISTROS = Path(self.tmp.name) / "ejecuciones"
        # agente falso: devuelve el prompt recibido por la entrada estándar y la carpeta donde corre
        # agente falso: imprime la cabecera de sesión de Codex, la carpeta, sus argumentos y el prompt de stdin
        panel.AGENTES = {"falso": lambda ruta, ajustes, sesion, nueva: [sys.executable, "-c",
                         "import os,sys; sys.stdout.buffer.write(b'session id: s-123\\ncarpeta ' + os.path.basename(os.getcwd()).encode() + b'\\nargs ' + ' '.join(sys.argv[1:]).encode() + b'\\n' + sys.stdin.buffer.read())",
                         "nueva" if nueva else "resume", str(sesion)]}
        panel.ABRIR["falso"] = "falso resume {}"
        panel.shutil.which = lambda nombre: sys.executable

    def tearDown(self):
        for execution in list(panel._ejecuciones.values()):
            if execution.get("monitor"):
                execution["monitor"].join(timeout=20)
        panel.AGENTES, panel.REGISTROS, panel.shutil.which = self.guardado
        self.tmp.cleanup()

    def test_lanza_en_la_carpeta_con_el_prompt_por_stdin(self):
        carpeta = Path(self.tmp.name) / "miproyecto"
        carpeta.mkdir()
        id_ = panel.encargar({"id": "miproyecto", "nombre": "miproyecto", "carpeta": str(carpeta)},
                             "falso", "Hola ñ 'comillas' \"dobles\"\nsegunda línea")["id"]
        panel._ejecuciones[id_]["proceso"].wait(timeout=20)
        e = panel.ejecucion(id_)
        self.assertEqual(e["estado"], "terminado")
        self.assertIn("carpeta miproyecto", e["salida"])
        self.assertIn("Hola ñ 'comillas' \"dobles\"", e["salida"])
        self.assertIn("segunda línea", e["salida"])
        self.assertEqual(panel.ejecuciones()[0]["id"], id_)

    def test_continua_la_misma_sesion(self):
        carpeta = Path(self.tmp.name) / "miproyecto"
        carpeta.mkdir()
        id_ = panel.encargar({"id": "miproyecto", "nombre": "miproyecto", "carpeta": str(carpeta)}, "falso", "uno")["id"]
        panel._ejecuciones[id_]["proceso"].wait(timeout=20)
        e = panel.ejecucion(id_)
        self.assertEqual(e["sesion"], "s-123")
        self.assertIn("falso resume s-123", e["abrir"])
        time.sleep(1)  # el id de ejecución lleva segundos
        id2 = panel.continuar(id_, "dos")["id"]
        panel._ejecuciones[id2]["proceso"].wait(timeout=20)
        e2 = panel.ejecucion(id2)
        self.assertIn("args resume s-123", e2["salida"])
        self.assertIn("dos", e2["salida"])

    def test_no_continua_sin_sesion(self):
        id_ = "sin-sesion"
        panel._ejecuciones[id_] = {"sesion": None, "registro": Path(self.tmp.name) / "vacio.log",
                                   "proceso": type("P", (), {"poll": lambda s: 0})(), "archivo": open(os.devnull, "wb")}
        panel._ejecuciones[id_]["registro"].write_bytes(b"sin cabecera")
        with self.assertRaises(ValueError):
            panel.continuar(id_, "hola")

    def test_si_falla_la_preparacion_no_arranca_ningun_agente(self):
        project = {"id": "x", "nombre": "x", "carpeta": self.tmp.name}
        with patch.dict(panel.AGENTES, {"coordinador": panel.AGENTES["falso"]}), \
                patch.object(panel, "ya_hecho", side_effect=TypeError), patch.object(panel.subprocess, "Popen") as launch:
            with self.assertRaises(TypeError):
                panel.encargar(project, "coordinador", "Añade P4")
            launch.assert_not_called()

    def test_una_oferta_rota_no_impide_el_encargo(self):
        panel.ya_hecho("")  # deja taller/portfolio en el path
        import registro
        with patch.object(registro, "oferta", lambda: [{"nombre": "A", "repo": None, "ofrece": [{"que": "x", "etiquetas": None}]}]):
            self.assertEqual(panel.ya_hecho("rag"), "")

    def test_coordinador_recibe_la_plantilla_y_la_peticion(self):
        panel.AGENTES["coordinador"] = panel.AGENTES["falso"]
        id_ = panel.encargar({"id": "x", "nombre": "x", "carpeta": self.tmp.name}, "coordinador", "Añade P4")["id"]
        panel._ejecuciones[id_]["proceso"].wait(timeout=20)
        salida = panel.ejecucion(id_)["salida"]
        self.assertIn("Eres el coordinador de CCC", salida)
        self.assertIn("Petición:\nAñade P4", salida)
        self.assertIn("Índice del proyecto:", salida)
        self.assertEqual(panel.ejecucion(id_)["prompt"], "Añade P4")

    def test_rechaza_agente_desconocido_y_prompt_vacio(self):
        p = {"id": "x", "nombre": "x", "carpeta": self.tmp.name}
        with self.assertRaises(ValueError):
            panel.encargar(p, "otro", "hola")
        with self.assertRaises(ValueError):
            panel.encargar(p, "falso", "   ")

    def test_approved_order_launch_and_rejection(self):
        panel.AGENTES["codex"] = panel.AGENTES["falso"]
        order = sample_order()
        project = {"id": "demo", "nombre": "Demo", "carpeta": self.tmp.name}
        execution_id = panel.encargar(project, None, "", pedido=order)["id"]
        execution = panel._ejecuciones[execution_id]
        execution["monitor"].join(timeout=20)
        self.assertIn(panel.order_prompt(order), panel.ejecucion(execution_id)["salida"])
        self.assertEqual(execution["presupuesto_tokens"], 40000)
        self.assertEqual(execution["pedido"], order)
        child_id = panel.continuar(execution_id, "Only this follow-up")["id"]
        child = panel._ejecuciones[child_id]
        child["monitor"].join(timeout=20)
        self.assertEqual(child["prompt"], "Only this follow-up")
        self.assertNotIn("Pedido:", panel.ejecucion(child_id)["salida"])
        self.assertEqual(child["pedido"], order)
        self.assertEqual(child["presupuesto_tokens"], 40000)
        saved = json.loads(execution["registro"].with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(saved["pedido"], order)
        before = len(panel._ejecuciones)
        panel.reject_order(execution_id)
        self.assertEqual(len(panel._ejecuciones), before)
        self.assertTrue(json.loads(execution["registro"].with_suffix(".json").read_text(encoding="utf-8"))["pedido_rechazado"])
        with patch.object(panel.subprocess, "Popen") as launch:
            with self.assertRaisesRegex(ValueError, "falta id"):
                panel.encargar(project, None, "", pedido={})
            launch.assert_not_called()

    def test_continuation_links_parent_and_mission(self):
        project = {"id": "demo", "nombre": "Demo", "carpeta": self.tmp.name}
        root = panel.encargar(project, "falso", "Root")["id"]
        panel._ejecuciones[root]["proceso"].wait(timeout=20)
        panel._ejecuciones[root]["monitor"].join(timeout=20)
        self.assertEqual((panel._ejecuciones[root]["mision"], panel._ejecuciones[root]["padre"]), (root, None))
        panel._ejecuciones[root]["sesion"] = "s1"
        with patch.object(panel, "encargar", wraps=panel.encargar):
            child = panel.continue_execution(root, "Again")["id"]
        record = json.loads((panel.REGISTROS / (child + ".json")).read_text(encoding="utf-8"))
        self.assertEqual((record["mision"], record["padre"]), (root, root))

    def test_restart_restores_execution_and_interrupts_running_record(self):
        project = {"id": "demo", "nombre": "Demo ñ", "carpeta": self.tmp.name}
        execution_id = panel.encargar(project, "falso", "Prompt ñ")["id"]
        panel._ejecuciones[execution_id]["proceso"].wait(timeout=20)
        panel._ejecuciones[execution_id]["monitor"].join(timeout=20)
        original = panel.ejecucion(execution_id)
        with panel._cerrojo:
            panel._ejecuciones.clear()
            panel.load_executions()
        restored = panel.ejecucion(execution_id)
        for key in ("id", "proyecto", "proyecto_id", "agente", "prompt", "sesion", "estado", "inicio", "salida", "abrir"):
            self.assertEqual(restored[key], original[key], key)
        self.assertEqual(panel.ejecuciones()[0]["id"], execution_id)
        record = panel.REGISTROS / (execution_id + ".json")
        data = json.loads(record.read_text(encoding="utf-8"))
        self.assertEqual(data["carpeta"], self.tmp.name)
        data["estado"] = "en curso"
        record.write_text(json.dumps(data), encoding="utf-8")
        panel._ejecuciones.clear()
        panel.load_executions()
        self.assertEqual(panel.ejecucion(execution_id)["estado"], "interrumpida")
        self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["estado"], "interrumpida")

    @unittest.skipUnless(os.name == "nt", "Windows process tree test")
    def test_stop_terminates_agent_and_child(self):
        import ctypes
        from ctypes import wintypes
        child_file = Path(self.tmp.name) / "child.pid"
        script = ("import pathlib,subprocess,sys,time; "
                  "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)']); "
                  f"pathlib.Path({str(child_file)!r}).write_text(str(child.pid)); time.sleep(120)")
        panel.AGENTES["falso"] = lambda *args: [sys.executable, "-c", script]
        execution_id = panel.encargar({"id": "tree", "nombre": "Tree", "carpeta": self.tmp.name}, "falso", "Run")["id"]
        process = panel._ejecuciones[execution_id]["proceso"]
        deadline = time.monotonic() + 10
        while not child_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(child_file.exists())
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        child_handle = kernel.OpenProcess(0x100000, False, int(child_file.read_text()))
        self.assertTrue(child_handle)
        try:
            self.assertEqual(kernel.WaitForSingleObject(child_handle, 0), 258)
            try:
                result = panel.parar(execution_id)
            except ValueError as exc:
                if "Acceso denegado" in str(exc) or "Access is denied" in str(exc):
                    self.assertEqual(panel.estado(panel._ejecuciones[execution_id]), "en curso")
                    self.skipTest("Sandbox denies taskkill; real process tree verification requires local execution")
                raise
            self.assertEqual(result, {"estado": "parado"})
            self.assertIsNotNone(process.poll())
            self.assertEqual(kernel.WaitForSingleObject(child_handle, 0), 0)
            self.assertEqual(panel.ejecucion(execution_id)["estado"], "parado")
        finally:
            if kernel.WaitForSingleObject(child_handle, 0) != 0:
                import signal
                os.kill(int(child_file.read_text()), signal.SIGTERM)
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)
            panel._ejecuciones[execution_id]["monitor"].join(timeout=10)
            kernel.CloseHandle(child_handle)

    def test_windows_stop_waits_for_tree_before_marking_stopped(self):
        from unittest.mock import Mock
        execution = {"proceso": Mock(), "archivo": Mock(closed=True), "estado": "en curso"}
        execution["proceso"].poll.side_effect = [None, 1]
        panel._ejecuciones["stop"] = execution
        def stop_tree(pid):
            self.assertEqual(execution["estado"], "en curso")
            self.assertTrue(execution["stopping"])
        with patch.object(panel.os, "name", "nt"), patch.object(panel, "stop_windows_tree", side_effect=stop_tree) as stop:
            self.assertEqual(panel.parar("stop"), {"estado": "parado"})
        stop.assert_called_once_with(execution["proceso"].pid)
        execution["proceso"].wait.assert_called_once_with(timeout=20)


class ExecutionPullRequests(unittest.TestCase):
    def test_only_successful_create_output_provides_pr(self):
        url = "https://github.com/example/demo/pull/42"
        self.assertIsNone(panel.created_pr("codex\nSee " + url))
        self.assertIsNone(panel.created_pr("exec\ngh pr create\n exited 1 in 1s\n" + url))
        self.assertIsNone(panel.created_pr("exec\ngh pr view\n succeeded in 1s\n" + url))
        self.assertIsNone(panel.created_pr("exec\ngh pr create\n succeeded in 1s\ncodex\n" + url))
        self.assertIsNone(panel.created_pr("exec\ngh pr create; echo " + url + "\n succeeded in 1s\n" + url))
        self.assertEqual(panel.created_pr("exec\ngh pr create --title Demo\n succeeded in 1s\n" + url + "\ncodex\nDone"), url)
        wrapped = 'exec\n"C:\\Windows\\powershell.exe" -Command "gh pr create --title Demo" in C:\\demo succeeded in 1s:\n'
        self.assertEqual(panel.created_pr(wrapped + url), url)

    def test_panel_publication_remembers_its_own_pr(self):
        from unittest.mock import Mock
        execution = {"p": {"carpeta": "."}}
        result = Mock(returncode=1, stdout="")
        url = "https://github.com/example/demo/pull/43"
        def run(folder, command, *args):
            if command[:3] == ["gh", "pr", "create"]:
                return Mock(stdout=url, stderr="")
            if command[:2] == ["git", "ls-remote"]:
                return Mock(returncode=2)
            if command[:3] == ["git", "branch", "--show-current"]:
                return Mock(stdout="panel/test\n")
            return result
        changes = {"files": ["test.txt"], "snapshot": "snapshot"}
        with patch.dict(panel._ejecuciones, {"publish": execution}), \
             patch.object(panel, "unpublished_changes", return_value=changes), \
             patch.object(panel, "execution_workspace", return_value={"folder": ".", "branch": "panel/test"}), \
             patch.object(panel, "run_publish_command", side_effect=run), \
             patch.object(panel.shutil, "which", return_value="gh"), \
             patch.object(panel, "save_execution") as save:
            self.assertEqual(panel.publish_execution("publish", "panel/test", "Test", "snapshot"), {"url": url})
            self.assertEqual(execution["pr_url"], url)
            save.assert_called_once_with(execution)


class Recorte(unittest.TestCase):
    """Las órdenes reales llevan el recorte de contexto medido."""

    def test_codex_sin_plugins_nueva_y_continuacion(self):
        self.assertEqual(panel.AGENTES["codex"]("codex", "a", None, True), ["codex", "exec", "--disable", "plugins", "-"])
        self.assertEqual(panel.AGENTES["codex"]("codex", "a", "s1", False)[-3:], ["resume", "s1", "-"])
        self.assertIn("plugins", panel.AGENTES["codex"]("codex", "a", "s1", False))

    def test_coordinador_solo_lee(self):
        orden = panel.AGENTES["coordinador"]("claude", "a.json", "s1", True)
        self.assertEqual(orden[orden.index("--tools") + 1], "Read,Glob,Grep")
        self.assertEqual(panel.BINARIO["coordinador"], "claude")

    def test_claude_con_herramientas_acotadas(self):
        orden = panel.AGENTES["claude"]("claude", "a.json", "s1", True)
        self.assertEqual(orden[orden.index("--tools") + 1], panel.HERRAMIENTAS_CLAUDE)
        self.assertEqual(orden[-2:], ["--session-id", "s1"])


class Permisos(unittest.TestCase):
    """El hook pregunta al panel y espera; tú decides desde el panel."""

    def test_hook_espera_y_devuelve_tu_decision(self):
        import subprocess
        import threading
        from http.server import ThreadingHTTPServer
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), panel.Panel)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            for decision, esperado in (("permitir", "allow"), ("denegar", "deny")):
                hook = subprocess.Popen([sys.executable, str(Path(panel.__file__).parent / "permiso.py")],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        env={**panel.os.environ, "CCC_PANEL": f"http://127.0.0.1:{servidor.server_port}"})
                hook.stdin.write(b'{"tool_name": "Bash", "tool_input": {"command": "git push"}}')
                hook.stdin.close()
                for _ in range(50):
                    pendientes = panel.permisos()
                    if pendientes:
                        break
                    panel.time.sleep(0.1)
                self.assertEqual(pendientes[0]["detalle"][0]["texto"], "git push")
                panel.decidir(pendientes[0]["id"], "permitido" if decision == "permitir" else "denegado")
                salida = panel.json.loads(hook.stdout.read())
                hook.stdout.close()
                hook.wait(timeout=10)
                self.assertEqual(salida["hookSpecificOutput"]["decision"]["behavior"], esperado)
        finally:
            servidor.shutdown()
            servidor.server_close()

    def test_caducado_no_se_lista_ni_se_aprueba_tarde(self):
        pid = panel.pedir_permiso({"herramienta": "Bash"})["id"]
        self.addCleanup(panel._permisos.pop, pid)
        vence = panel._permisos[pid]["vence"]
        with patch.object(panel.time, "time", return_value=vence - 1):
            self.assertEqual([p["id"] for p in panel.permisos()], [pid])
        with patch.object(panel.time, "time", return_value=vence):
            with self.assertRaisesRegex(ValueError, "caducado"):
                panel.decidir(pid, "permitido")
            self.assertEqual(panel.permisos(), [])
            self.assertEqual(panel.permiso(pid)["estado"], "caducado")

    def test_el_panel_caduca_antes_que_el_hook_y_el_hook_deniega(self):
        import permiso
        self.assertLess(panel.VIGENCIA, permiso.ESPERA)
        self.assertEqual(permiso.respuesta("caducado")["hookSpecificOutput"]["decision"]["behavior"], "deny")

    def test_detalle_ensena_todo_y_delata_lo_oculto(self):
        fila = lambda valor, campo="command": panel.detalle_permiso({campo: valor})[0]
        self.assertEqual(fila("npm test" + "\n" * 81 + "orden final")["texto"], "npm test\n⟦80 líneas en blanco⟧\norden final")
        self.assertEqual(fila("a" + " \t\n" * 9 + "b")["raro"], True)
        self.assertEqual(fila("ls" + " " * 300 + "; orden")["texto"], "ls⟦300 espacios⟧; orden")
        for c in "\u202e\u200b\u2066\u00a0\u2028\u3164\u2800\x1b\r\ud800⟦\ufe0f\U000e0100\u180b\U00016fe4\U0001d159":
            with self.subTest(hex(ord(c))):
                self.assertEqual(fila(f"a{c}b")["texto"], f"a⟦U+{ord(c):04X}⟧b")
                self.assertTrue(fila("b", f"a{c}")["raro"])
        largo = "\n".join(f"línea {n}: ñ 日本 \tfin" for n in range(5000))
        self.assertEqual((fila(largo)["texto"], fila(largo)["raro"], fila(largo)["lineas"]), (largo, False, 5000))
        self.assertEqual((fila("a\r\nb")["texto"], fila("a\r\nb")["raro"]), ("a\nb", False))
        self.assertIn("no trae datos", panel.detalle_permiso({})[0]["texto"])
        self.assertEqual(json.loads(fila({"x": [1, None]})["texto"]), {"x": [1, None]})

    def test_entrada_rara_no_tumba_la_lista(self):
        from http.client import HTTPConnection
        from http.server import ThreadingHTTPServer
        import threading
        for entrada in (None, "texto", [1]):
            with self.assertRaises(ValueError):
                panel.pedir_permiso({"entrada": entrada})
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), panel.Panel)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        with patch.dict(panel._permisos, clear=True):
            panel.pedir_permiso({"herramienta": "Ba\u200bsh", "entrada": {"command": "a\ud800b"}})
            conexion = HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
            self.addCleanup(conexion.close)
            conexion.request("GET", "/api/permisos")
            respuesta = conexion.getresponse()
            self.assertEqual(respuesta.status, 200)
            permiso = json.loads(respuesta.read())[0]
            self.assertEqual((permiso["herramienta"], permiso["detalle"][0]["texto"]), ("Ba⟦U+200B⟧sh", "a⟦U+D800⟧b"))

    def test_ajustes_solo_contienen_el_hook(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ajustes = panel.json.loads(panel.ajustes_hook(Path(d) / "x.log").read_text(encoding="utf-8"))
        self.assertEqual(list(ajustes), ["hooks"])
        self.assertNotIn("permissions", ajustes)


class LecturaLocal(unittest.TestCase):
    def test_departamentos(self):
        self.assertEqual(len(panel.departamentos()), 10)

    def test_ficha_con_saltos_de_windows(self):
        texto = '---\r\nid: "04"\r\nnombre: Ingeniería\r\n---\r\n'
        cabecera = dict(panel.re.findall(panel.CABECERA, texto.split("---")[1], panel.re.M))
        self.assertEqual(cabecera["id"], "04")


class ExecutionLogs(unittest.TestCase):
    def setUp(self):
        import tempfile
        root = panel.RAIZ / ".runs/panel-qa-5dic"
        root.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "agent.log"
        self.execution = {"proyecto": "Demo", "p": {"id": "demo", "carpeta": self.tmp.name},
                          "agente": "codex", "prompt": "Do work", "inicio": "2026-12-05T00:00:00Z",
                          "sesion": "demo-session", "registro": self.log,
                          "proceso": type("Process", (), {"poll": lambda self: 0})(),
                          "archivo": type("File", (), {"closed": True})()}
        replacement = patch.dict(panel._ejecuciones, {"log-test": self.execution})
        replacement.start()
        self.addCleanup(replacement.stop)

    def test_long_log_preserves_header_and_tail_and_full_output(self):
        header = "OpenAI Codex v1\nmodel: demo\n"
        tail = "\nexec\ngit status\n succeeded in 1s\ncodex\nDone\ntokens used\n123\nRespuesta final\n"
        content = header + "a" * 9000 + "MIDDLE-ONLY" + "b" * 300_000 + tail
        self.log.write_text(content, encoding="utf-8", newline="")
        result = panel.ejecucion("log-test")
        self.assertTrue(result["salida_recortada"])
        self.assertTrue(result["salida"].startswith(header))
        self.assertTrue(result["salida"].endswith(tail))
        self.assertNotIn("MIDDLE-ONLY", result["salida"])
        self.assertLess(len(result["salida"].encode("utf-8")), 209_000)
        self.assertEqual(panel.execution_output("log-test")["salida"], content)

    def test_short_and_overlapping_ranges_are_not_duplicated(self):
        for size in (0, 100, 200_001, 208_000):
            with self.subTest(size=size):
                content = "x" * size
                self.log.write_bytes(content.encode())
                result = panel.ejecucion("log-test")
                self.assertEqual(result["salida"], content)
                self.assertFalse(result["salida_recortada"])


class PublishExecution(unittest.TestCase):
    def setUp(self):
        import tempfile
        root = panel.RAIZ / ".runs/panel-publish"
        root.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.folder = self.root / "project"
        self.folder.mkdir()
        self.remote = self.root / "remote.git"
        environment = patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                                              "GIT_TERMINAL_PROMPT": "0"})
        environment.start()
        self.addCleanup(environment.stop)
        try:
            self.git("init", "--bare", str(self.remote))
        except subprocess.CalledProcessError as exc:
            if re.search(r"permission denied|access is denied|operation not permitted|read-only file system", exc.output, re.I):
                self.skipTest("Git cannot write temporary repositories: " + exc.output.strip())
            raise
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Panel Test")
        self.git("config", "user.email", "panel@example.test")
        self.git("config", "commit.gpgsign", "false")
        (self.folder / "tracked.txt").write_text("initial", encoding="utf-8")
        self.git("add", "tracked.txt")
        self.git("commit", "-m", "Initial")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "origin", "main")
        self.initial = self.git("rev-parse", "HEAD").strip()
        self.main_folder = self.folder
        records = patch.dict(panel._ejecuciones, {}, clear=True)
        records.start()
        self.addCleanup(records.stop)
        logs = patch.object(panel, "REGISTROS", self.root / "logs")
        logs.start()
        self.addCleanup(logs.stop)
        self.project = {"id": "project", "nombre": "Project", "carpeta": str(self.main_folder)}
        self.agent_command = lambda *args: [sys.executable, "-c",
            "import sys; print('session id: test-session'); print(sys.stdin.read())"]
        agents = patch.dict(panel.AGENTES, {"codex": self.agent_command, "claude": self.agent_command})
        agents.start()
        self.addCleanup(agents.stop)
        with patch.object(panel.shutil, "which", return_value=sys.executable):
            execution_id = panel.encargar(self.project, "codex", "Work")["id"]
        execution = panel._ejecuciones.pop(execution_id)
        execution["monitor"].join(timeout=20)
        self.folder = Path(execution["p"]["carpeta"])
        self.branch = execution["workspace"]["branch"]
        self.changed = "new ñ file.txt"
        (self.folder / self.changed).write_text("new content", encoding="utf-8")
        executions = patch.dict(panel._ejecuciones, {"publish-test": execution})
        executions.start()
        self.addCleanup(executions.stop)
        # Replace only the gh executable with a Python process, like the fake agents.
        self.fake = self.root / "fake_gh.py"
        self.fake.write_text("import json,os,sys\nfrom pathlib import Path\n"
                             "Path('gh-call.json').write_text(json.dumps({'cwd':os.getcwd(),'args':sys.argv[1:]}))\n"
                             "print('https://github.com/example/demo/pull/42')\n", encoding="utf-8")
        self.real_run = subprocess.run
        self.commands = []
        runner = patch.object(panel.subprocess, "run", side_effect=self.run_command)
        runner.start()
        self.addCleanup(runner.stop)
        original_which = shutil.which
        discovery = patch.object(panel.shutil, "which", side_effect=lambda name: str(self.fake) if name == "gh" else sys.executable if name in ("codex", "claude") else original_which(name))
        discovery.start()
        self.addCleanup(discovery.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.folder, text=True, encoding="utf-8", stderr=subprocess.STDOUT)

    def run_command(self, command, **kwargs):
        self.commands.append(command)
        if command[0] == "gh":
            command = [sys.executable, str(self.fake), *command[1:]]
        return self.real_run(command, **kwargs)

    def publish(self, branch=None):
        changes = panel.unpublished_changes("publish-test")
        return panel.publish_execution("publish-test", branch or self.branch, "Publish test", changes["snapshot"])

    def test_publishes_to_local_remote_and_fake_gh(self):
        changes = panel.unpublished_changes("publish-test")
        self.assertEqual(changes["files"], [self.changed])
        self.assertIn("??", changes["status"])
        self.assertTrue(changes["branch"].startswith("panel/"))
        result = self.publish()
        self.assertEqual(result["url"], "https://github.com/example/demo/pull/42")
        self.assertEqual(self.git("show", f"{self.branch}:{self.changed}"), "new content")
        self.assertEqual(self.git("rev-parse", "main").strip(), self.initial)
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/main").split()[0], self.initial)
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/" + self.branch).split()[0], self.git("rev-parse", "HEAD").strip())
        call = json.loads((self.folder / "gh-call.json").read_text())
        self.assertEqual(Path(call["cwd"]), self.folder)
        self.assertEqual(call["args"][:6], ["pr", "create", "--head", self.branch, "--base", "main"])
        self.assertEqual(next(c for c in self.commands if c[:2] == ["git", "add"]), ["git", "add", "--", self.changed])
        self.assertFalse(any("--force" in c or "merge" in c for c in self.commands))
        self.assertFalse(any(c[:2] == ["git", "switch"] for c in self.commands))
        self.assertEqual(subprocess.check_output(["git", "branch", "--show-current"], cwd=self.main_folder, text=True).strip(), "main")

    def test_no_changes_stops(self):
        (self.folder / self.changed).unlink()
        with self.assertRaisesRegex(ValueError, "no hay cambios"):
            self.publish()
        self.assertFalse(any(c[:2] == ["git", "switch"] for c in self.commands))

    def test_other_branch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "rama existente"):
            self.publish("panel/other")
        self.assertEqual(self.git("branch", "--show-current").strip(), self.branch)

    def test_existing_remote_branch_is_updated(self):
        self.git("push", "origin", "HEAD:refs/heads/" + self.branch)
        self.publish()
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/" + self.branch).split()[0], self.git("rev-parse", "HEAD").strip())

    def test_missing_gh_stops_before_mutations(self):
        with patch.object(panel.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "gh no está instalado"):
                self.publish()
        self.assertEqual(self.git("branch", "--show-current").strip(), self.branch)

    def test_changed_file_list_requires_confirmation_again(self):
        snapshot = panel.unpublished_changes("publish-test")["snapshot"]
        (self.folder / "unexpected.txt").write_text("unexpected", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "confirma los archivos de nuevo"):
            panel.publish_execution("publish-test", self.branch, "Title", snapshot)

    def test_rename_and_deletion_publish(self):
        self.git("mv", "tracked.txt", "renamed.txt")
        self.publish()
        self.assertEqual(self.git("show", "HEAD:renamed.txt"), "initial")
        self.assertNotIn("tracked.txt", self.git("ls-tree", "--name-only", "HEAD"))

    def test_failure_reports_command_and_output_and_stops(self):
        for failing in ("add", "commit", "push", "pr"):
            with self.subTest(command=failing):
                self.commands.clear()
                def simulate(command, **kwargs):
                    self.commands.append(command)
                    code = 1 if command[1] == "show-ref" else 2 if command[1] == "ls-remote" else 0
                    if command[1] == failing:
                        code = 17
                    if command[:3] == ["git", "branch", "--show-current"]:
                        return subprocess.CompletedProcess(command, 0, self.branch + "\n", "")
                    return subprocess.CompletedProcess(command, code, "stdout evidence", "stderr evidence")
                with patch.object(panel.subprocess, "run", side_effect=simulate), \
                     patch.object(panel, "unpublished_changes", return_value={"files": [self.changed], "snapshot": "snapshot"}):
                    with self.assertRaisesRegex(ValueError, "stdout evidencestderr evidence") as failure:
                        panel.publish_execution("publish-test", self.branch, "Title", "snapshot")
                self.assertIn(failing, str(failure.exception))
                self.assertEqual(self.commands[-1][1], failing)

    def test_parallel_orders_and_continuation_use_isolated_worktrees(self):
        script = ("import pathlib,sys,time; print('session id: isolated', flush=True); "
                  "p=pathlib.Path('.'); (p/'ready').write_text('ready'); "
                  "exec(\"while not (p/'release').exists(): time.sleep(0.02)\"); "
                  "(p/'tracked.txt').write_text(sys.stdin.read())")
        command = lambda *args: [sys.executable, "-c", script]
        launched = []
        try:
            with patch.dict(panel.AGENTES, {"codex": command, "claude": command}), \
                 patch.object(panel, "timbre_ccc", return_value=""):
                for agent in ("codex", "claude"):
                    result = panel.encargar(self.project, agent, agent)
                    launched.append(panel._ejecuciones[result["id"]])
            deadline = time.monotonic() + 20
            while not all((Path(e["p"]["carpeta"]) / "ready").exists() for e in launched):
                self.assertLess(time.monotonic(), deadline, "Agents did not become ready")
                time.sleep(0.02)
            self.assertTrue(all(e["proceso"].poll() is None for e in launched))
            self.assertNotEqual(launched[0]["p"]["carpeta"], launched[1]["p"]["carpeta"])
            for e in launched:
                with self.assertRaisesRegex(ValueError, "un escritor"):
                    panel.discard_execution(e["id"])
                (Path(e["p"]["carpeta"]) / "release").touch()
            for e in launched:
                e["monitor"].join(timeout=20)
                self.assertEqual((Path(e["p"]["carpeta"]) / "tracked.txt").read_text(), e["agente"])
            self.assertEqual((self.main_folder / "tracked.txt").read_text(), "initial")
            parent = launched[0]
            self.commands.clear()
            child_id = panel.continuar(parent["id"], "Follow-up only")["id"]
            child = panel._ejecuciones[child_id]
            child["monitor"].join(timeout=20)
            self.assertEqual(child["p"]["carpeta"], parent["p"]["carpeta"])
            self.assertEqual(child["workspace"], parent["workspace"])
            self.assertFalse(any(c[:2] == ["git", "fetch"] or c[:3] == ["git", "worktree", "add"] for c in self.commands))
            panel._ejecuciones.clear()
            panel.load_executions()
            self.assertEqual(panel._ejecuciones[child_id]["workspace"], child["workspace"])
            panel.discard_execution(child_id)
            self.assertTrue(panel._ejecuciones[parent["id"]]["descartada"])
            with self.assertRaisesRegex(ValueError, "descartado"):
                panel.continuar(parent["id"], "Cannot resume removed folder")
        finally:
            for e in launched:
                if e["proceso"].poll() is None:
                    e["proceso"].kill()
                e["monitor"].join(timeout=20)

    def test_discard_removes_dirty_worktree_and_local_branch_only(self):
        self.publish()
        remote_before = self.git("ls-remote", "origin", "refs/heads/" + self.branch)
        panel.discard_execution("publish-test")
        self.assertFalse(self.folder.exists())
        self.folder = self.main_folder
        self.assertNotIn(self.branch, self.git("branch", "--list"))
        self.assertNotIn(str(Path(self.root / "project.wt")), self.git("worktree", "list"))
        self.assertEqual(self.git("branch", "--show-current").strip(), "main")
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/" + self.branch), remote_before)

    def test_coordinator_stays_in_main_folder_and_merge_does_not_change_it(self):
        self.publish()
        with patch.object(panel, "gh", side_effect=[{"head": {"ref": self.branch}}, {"merged": True}, None]):
            self.assertTrue(panel.fusionar({"repo": "example/demo"}, 42)["merged"])
        self.assertEqual(subprocess.check_output(["git", "branch", "--show-current"], cwd=self.main_folder, text=True).strip(), "main")
        with patch.dict(panel.AGENTES, {"coordinador": self.agent_command}), \
             patch.object(panel, "generar_indice", return_value="Index"):
            result = panel.encargar(self.project, "coordinador", "Prepare")
        execution = panel._ejecuciones[result["id"]]
        execution["monitor"].join(timeout=20)
        self.assertEqual(execution["p"]["carpeta"], str(self.main_folder))
        self.assertIsNone(execution["workspace"])

    def test_no_git_launch_and_resume_keep_original_folder(self):
        folder = self.root / "plain"
        folder.mkdir()
        project = {"id": "plain", "nombre": "Plain", "carpeta": str(folder)}
        self.commands.clear()
        result = panel.encargar(project, "codex", "First")
        execution = panel._ejecuciones[result["id"]]
        execution["monitor"].join(timeout=20)
        child = panel._ejecuciones[panel.continuar(result["id"], "Second")["id"]]
        child["monitor"].join(timeout=20)
        self.assertEqual(child["p"]["carpeta"], str(folder))
        self.assertIsNone(child["workspace"])
        self.assertEqual(self.commands, [])


class PullRequestChecks(unittest.TestCase):
    def test_four_check_states_use_latest_head(self):
        completed = lambda conclusion: {"status": "completed", "conclusion": conclusion}
        cases = [("—", []), ("⏳", [{"status": "in_progress", "conclusion": None}]),
                 ("✅", [completed("success"), completed("neutral"), completed("skipped")]),
                 ("❌", [completed("failure"), {"status": "queued"}]),
                 ("❌", [completed("cancelled")]), ("❌", [completed("timed_out")])]
        pr = {"number": 1, "title": "PR", "html_url": "https://example.test/pr", "draft": False,
              "head": {"ref": "panel/test", "sha": "latest-sha"}}
        for expected, runs in cases:
            with self.subTest(expected=expected, runs=runs), patch.object(panel, "gh", side_effect=[[pr], {"check_runs": runs}]) as remote:
                self.assertEqual(panel.prs({"repo": "example/demo"})[0]["checks"], expected)
                self.assertEqual(remote.call_args.args, ("GET", "/repos/example/demo/commits/latest-sha/check-runs?per_page=100&page=1"))

    def test_checks_are_paginated(self):
        pr = {"number": 1, "title": "PR", "html_url": "url", "draft": False, "head": {"ref": "branch", "sha": "sha"}}
        with patch.object(panel, "gh", side_effect=[[pr], {"check_runs": [{"status": "completed", "conclusion": "success"}] * 100},
                                                   {"check_runs": [{"status": "completed", "conclusion": "failure"}]}]):
            self.assertEqual(panel.prs({"repo": "example/demo"})[0]["checks"], "❌")


@unittest.skipUnless(shutil.which("node"), "Node.js is required for JavaScript unit tests")
class CommandDescriptions(unittest.TestCase):
    """Runs the functions of the React app that turn an agent's log into words."""

    def run_js(self, checks, fixture=None):
        module = (panel.AQUI / "frontend/src/format.ts").as_uri()
        script = ("import assert from 'node:assert/strict'\nimport * as f from " + json.dumps(module)
                  + "\nconst fixture = " + json.dumps(fixture) + "\n" + checks)
        result = subprocess.run([shutil.which("node"), "--experimental-strip-types", "--input-type=module", "-"], input=script,
                                text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_only_last_accumulated_patch_is_shown(self):
        self.run_js(r'''
const log = ["OpenAI Codex v1", "exec", "git status", " succeeded in 1s",
  "apply patch", "diff --git a/first.py b/first.py", "+first version",
  "apply patch", "diff --git a/first.py b/first.py", "+final version", "diff --git a/second.py b/second.py",
  "codex", "Done", "tokens used", "100", "Final response"].join("\n")
const parsed = f.splitCodex(log)
assert.deepEqual(parsed.steps.map((s) => s.tipo), ["exec", "apply patch"])
assert.ok(parsed.steps[1].lineas.includes("+final version"))
assert.ok(!parsed.steps[1].lineas.includes("+first version"))
assert.equal(parsed.final, "Final response")
''')

    def test_agent_response(self):
        cases = [
            ["codex", "exec\ngit status\n succeeded in 1s\ncodex\nIntermediate\ntokens used\n1,234\nRespuesta Codex", "Respuesta Codex"],
            ["codex", "tokens used\n43.924\nConsulta https://github.com/example/demo/pull/99", "Consulta https://github.com/example/demo/pull/99"],
            ["codex", "tokens used\n123\nHuman answer\nexec\ncodex", "Human answer\nexec\ncodex"],
            ["codex", "OpenAI Codex v1\nexec\ngit status\n" + "Log line\n" * 30_000 + "\ncodex\nIntermediate\ntokens used\n42\nFinal", "Final"],
            ["plain", "Respuesta Claude\nTexto plano completo.\n", None],
            ["json", json.dumps({"result": 'Respuesta\n```json\n{"id":"S1"}\n```'}), "Respuesta"],
        ]
        self.run_js(r'''
for (const [kind, output, expected] of fixture) {
  if (kind === "codex") assert.equal(f.splitCodex(output).final, expected)
  else if (kind === "json") {
    assert.equal(f.readCoordinator(output).texto, expected)
    assert.deepEqual(f.readCoordinator(output).encargo, {id: "S1"})
  } else { assert.equal(f.splitCodex(output), null); assert.equal(f.readCoordinator(output), null) }
}
''', cases)

    def test_commands_and_merge_question(self):
        self.run_js(r'''
assert.equal(f.describeCommand('"Get-Content CONTEXTO.md; git status"'), "Leer CONTEXTO.md · Revisar estado de Git")
assert.equal(f.describeCommand('$content = Get-Content CONTEXTO.md'), "Script")
assert.equal(f.describeCommand('Get-Content "a;b.md"; git status'), "Leer b.md · Revisar estado de Git")
assert.equal(f.describeCommand("Write-Output 'a;''b'; git status"), "Write-Output · Revisar estado de Git")
assert.equal(f.describeCommand('Write-Output "a&&b" && git status'), "Write-Output · Revisar estado de Git")
assert.ok(!f.mergeQuestion("CCC", 1, "Título", "✅").includes("Aviso"))
for (const state of ["⏳", "❌", "—"]) assert.ok(f.mergeQuestion("CCC", 1, "Título", state).includes("Aviso: checks " + state))
assert.equal(f.spendingText({tokens: null}), "Sin dato")
assert.equal(f.spendingText({tokens: 100, coste_usd: 0.02, sobre_presupuesto: true}), "100 tokens · $0.020000 · sobre presupuesto")
''')

    def test_every_order_field_has_a_label(self):
        self.run_js("assert.deepEqual(f.ORDER_LABELS.map(([k]) => k).sort(), fixture)", sorted(sample_order()))


@unittest.skipUnless(os.environ.get("PANEL_PLAYWRIGHT"), "opcional: PANEL_PLAYWRIGHT=<carpeta del módulo playwright> y la app compilada")
class PanelBrowser(unittest.TestCase):
    """La app compilada, servida por panel.py, en Chromium. Las rutas /api son simuladas: ni GitHub ni agentes."""

    def test_recorridos_en_escritorio_y_movil(self):
        result = subprocess.run([shutil.which("node"), str(panel.AQUI / "frontend/e2e.mjs")], text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class MissionEvaluation(unittest.TestCase):
    FULL = {"funcional": 90, "robustez": 80, "mantenibilidad": 70, "arquitectura": 60, "pruebas": 50, "documentacion": 100}
    OK = {key: "cumple" for key in panel.COMPLIANCE}

    def setUp(self):
        self.saved = dict(panel._ejecuciones)
        panel._ejecuciones.clear()
        self.save = patch.object(panel, "save_execution")
        self.save.start()
        for id_, parent, agent in (("root", None, "codex"), ("child", "root", "codex")):
            panel._ejecuciones[id_] = {"id": id_, "mision": "root", "padre": parent, "agente": agent, "tokens": 100,
                                       "coste_usd": None, "inicio": "2026-12-07T10:00:00Z", "fin": "2026-12-07T10:00:10Z",
                                       "estado": "terminado", "p": {"id": "p"}}

    def tearDown(self):
        self.save.stop()
        panel._ejecuciones.clear()
        panel._ejecuciones.update(self.saved)

    def totals(self):
        return panel.mission_totals(list(panel._ejecuciones.values()))["root"]

    def test_prepared_order_waits_until_opened_or_rejected(self):
        def waiting():
            with patch.object(panel, "refresh_execution"):
                return next(row["pedido_por_decidir"] for row in panel.ejecuciones() if row["id"] == "root")
        self.assertFalse(waiting())
        panel._ejecuciones["root"].update(agente="coordinador", pedido=sample_order(), proyecto="p")
        self.assertTrue(waiting())
        with patch.dict(panel._rooms, {"S1": {"ejecuciones": {"A": ["root"], "B": []}}}):
            self.assertFalse(waiting())
        panel.reject_order("root")
        self.assertFalse(waiting())

    def test_attempts_and_retries_differ(self):
        self.assertEqual((self.totals()["intentos"], self.totals()["reintentos"]), (2, 1))

    def test_incomplete_quality_is_provisional_not_zero(self):
        panel.evaluate("child", {"puntuaciones": {"funcional": 50, "robustez": 100}})
        evaluation = self.totals()["evaluacion"]
        self.assertEqual((evaluation["nota"], evaluation["cobertura"], evaluation["completa"]), (66.7, 60, False))
        self.assertIsNone(evaluation["aceptada"])

    def test_breach_blocks_high_score(self):
        with self.assertRaises(ValueError):
            panel.evaluate("root", {"puntuaciones": self.FULL, "cumplimiento": {**self.OK, "alcance": "incumple"}, "aceptada": True})
        panel.evaluate("root", {"puntuaciones": self.FULL, "cumplimiento": {**self.OK, "alcance": "incumple"}})
        self.assertEqual(self.totals()["evaluacion"]["cumplimiento"], "bloqueada")

    def test_pending_control_prevents_acceptance(self):
        with self.assertRaises(ValueError):
            panel.evaluate("root", {"puntuaciones": self.FULL, "cumplimiento": {**self.OK, "seguridad": None}, "aceptada": True})

    def test_accept_when_complete_and_compliant(self):
        evaluation = panel.evaluate("root", {"puntuaciones": self.FULL, "cumplimiento": self.OK, "aceptada": True,
                                             "criterios": [{"texto": "Login funciona", "resultado": "cumple", "evidencia": "tests 9/10"}]})
        self.assertTrue(evaluation["aceptada"])
        self.assertEqual((evaluation["metodo"], evaluation["rubrica"]), ("manual", "v1"))
        self.assertTrue(evaluation["evaluador"])
        self.assertEqual(self.totals()["evaluacion"]["nota"], 78.5)

    def test_budget_over_unknown_and_absent(self):
        self.assertIsNone(self.totals()["presupuesto"])
        for run in panel._ejecuciones.values():
            run["presupuesto_tokens"] = 150
        self.assertEqual(self.totals()["presupuesto"], "superado")
        with self.assertRaises(ValueError):
            panel.evaluate("root", {"puntuaciones": self.FULL, "cumplimiento": self.OK, "aceptada": True})
        panel._ejecuciones["child"]["tokens"] = None
        self.assertEqual(self.totals()["presupuesto"], "desconocido")
        with self.assertRaises(ValueError):
            panel.evaluate("root", {"puntuaciones": self.FULL, "cumplimiento": self.OK, "aceptada": True})

    def test_rubric_versions_are_reproducible(self):
        panel.evaluate("root", {"puntuaciones": self.FULL})
        with patch.dict(panel.RUBRICS, {"v2": {"funcional": 100}}), patch.object(panel, "CURRENT_RUBRIC", "v2"):
            self.assertEqual(self.totals()["evaluacion"]["rubrica"], "v1")
            self.assertEqual(self.totals()["evaluacion"]["nota"], 78.5)

    def test_server_validates_input(self):
        for body in ({"puntuaciones": {"funcional": 101}}, {"puntuaciones": {"velocidad": 5}},
                     {"cumplimiento": {"alcance": "quizá"}}, {"criterios": [{"texto": "", "resultado": "cumple"}]},
                     {"aceptada": "sí"}):
            with self.subTest(body=body), self.assertRaises(ValueError):
                panel.evaluate("root", body)

    def test_evaluator_comes_from_server_not_client(self):
        evaluation = panel.evaluate("root", {"evaluador": "codex", "metodo": "tests"})
        self.assertNotEqual(evaluation["evaluador"], "codex")
        self.assertEqual(evaluation["metodo"], "manual")

    def test_permission_decision_counted_once(self):
        panel._permisos["1"] = {"id": "1", "ejecucion": "child", "estado": "pendiente", "motivo": "", "vence": float("inf")}
        panel._permisos["2"] = {"id": "2", "ejecucion": "root", "estado": "pendiente", "motivo": "", "vence": float("inf")}
        panel.decidir("1", "permitido")
        panel.decidir("1", "denegado")
        panel.decidir("2", "denegado")
        totals = self.totals()
        self.assertEqual((totals["aprobaciones"], totals["denegaciones"]), (1, 1))
        panel._permisos.pop("1"); panel._permisos.pop("2")

    def test_stop_and_rejection_are_corrective(self):
        panel._ejecuciones["child"]["estado"] = "parado"
        panel._ejecuciones["root"]["pedido_rechazado"] = True
        self.assertEqual(self.totals()["correctivas"], 2)

    def test_counts_and_evaluation_survive_restart(self):
        self.save.stop()
        import tempfile
        with tempfile.TemporaryDirectory() as folder, patch.object(panel, "REGISTROS", Path(folder)):
            for run in panel._ejecuciones.values():
                run["registro"] = Path(folder) / (run["id"] + ".log")
                run["registro"].write_text("x", encoding="utf-8")
                run["p"]["carpeta"] = folder
            panel._permisos["3"] = {"id": "3", "ejecucion": "root", "estado": "pendiente", "motivo": "", "vence": float("inf")}
            panel.decidir("3", "permitido")
            panel.evaluate("root", {"puntuaciones": {"funcional": 80}})
            panel._ejecuciones.clear()
            panel.load_executions()
            totals = self.totals()
            self.assertEqual(totals["aprobaciones"], 1)
            self.assertEqual(totals["evaluacion"]["nota"], 80.0)
            panel._permisos.pop("3")
        self.save.start()


class SoloElPanel(unittest.TestCase):
    def setUp(self):
        import threading
        from http.server import ThreadingHTTPServer
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), panel.Panel)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.local = f"127.0.0.1:{self.server.server_port}"

    def pedir(self, metodo, ruta, **cabeceras):
        from http.client import HTTPConnection
        conexion = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(conexion.close)
        conexion.request(metodo, ruta, b"{}" if metodo == "POST" else None, cabeceras)
        return conexion.getresponse().status

    def test_rechaza_ordenes_de_otra_web_sin_ejecutarlas(self):
        with patch.object(panel, "ocultar") as ocultar:
            for origen in ("https://web-ajena.example", "null", "http://localhost:9999", "http://127.0.0.1.web-ajena.example"):
                with self.subTest(origen=origen):
                    self.assertEqual(self.pedir("POST", "/api/ocultar/demo", Origin=origen), 403)
            ocultar.assert_not_called()

    def test_desde_fuera_solo_el_dueno_consulta_y_decide_permisos(self):
        direccion = "pc.red-demo.ts.net"
        # Cabeceras que envía Tailscale Serve; Host llega tal como lo escribió el cliente
        dueno = {"Host": direccion, "X-Forwarded-Host": direccion, "X-Forwarded-For": "100.64.0.2",
                 "Tailscale-User-Login": "duena@example.com", "Origin": f"https://{direccion}"}
        permitir = ("POST", "/api/permisos/1/permitir")
        with tempfile.TemporaryDirectory() as carpeta, patch.object(panel, "ACCESO", Path(carpeta) / "acceso.json"), \
                patch.object(panel, "decidir", return_value={}) as decidir, patch.object(panel, "ocultar") as ocultar, \
                patch.object(panel, "encargar") as encargar, patch.object(panel, "pedir_permiso") as pedir_permiso:
            self.assertEqual(self.pedir("GET", "/api/permisos", **dueno), 403)  # sin configurar, cerrado
            for roto in ("no es json", "[]", '{"direccion": "", "usuario": ""}', '{"direccion": "pc.red-demo.ts.net"}'):
                panel.ACCESO.write_text(roto, encoding="utf-8")
                self.assertEqual(self.pedir("GET", "/api/permisos", **dueno), 403)
            panel.ACCESO.write_text(json.dumps({"direccion": direccion, "usuario": "Duena@example.com"}), encoding="utf-8")
            self.assertEqual(self.pedir("GET", "/api/permisos", **dueno), 200)
            self.assertEqual(self.pedir(*permitir, **dueno), 200)
            self.assertEqual(self.pedir("POST", "/api/permisos/1/denegar", **dueno), 200)
            self.assertEqual([llamada.args[1] for llamada in decidir.call_args_list], ["permitido", "denegado"])
            sin_identidad = {k: v for k, v in dueno.items() if k != "Tailscale-User-Login"}
            for nombre, cabeceras in {
                "otra cuenta": {**dueno, "Tailscale-User-Login": "otra@example.com"},
                "sin identidad (Funnel o equipo etiquetado)": sin_identidad,
                "otra web": {**dueno, "Origin": "https://web-ajena.example"},
                "otra direccion": {**dueno, "Host": "otro.red-demo.ts.net"},
                "local con reenvio vacio": {"Host": self.local, "X-Forwarded-Host": ""},
                "se hace pasar por local": {**sin_identidad, "Host": self.local, "Origin": f"http://{self.local}"},
            }.items():
                with self.subTest(nombre):
                    self.assertEqual(self.pedir(*permitir, **cabeceras), 403)
                    self.assertEqual(self.pedir("GET", "/api/permisos", **cabeceras), 403)
            self.assertEqual(decidir.call_count, 2)
            for ruta in ("/api/ocultar/demo", "/api/p/demo/encargar", "/api/p/demo/fusionar/1", "/api/permisos",
                         "/api/permisos/1/otra", "/api/p/demo/permitir", "/api/permisos/1/permitir/x",
                         "/api/ejecuciones/x/publish", "/api/pedidos"):
                with self.subTest(ruta=ruta):
                    self.assertEqual(self.pedir("POST", ruta, **dueno), 403)
            for accion in (ocultar, encargar, pedir_permiso):
                accion.assert_not_called()
            sin_login = {**sin_identidad, "Tailscale-User-Login": ""}
            for config, cabeceras in (({"direccion": direccion, "usuario": ""}, sin_login),
                                      ({"direccion": direccion, "usuario": ""}, sin_identidad),
                                      ({"direccion": "", "usuario": "duena@example.com"}, {**dueno, "Host": "", "Origin": "https://"})):
                panel.ACCESO.write_text(json.dumps(config), encoding="utf-8")
                self.assertEqual(self.pedir("GET", "/api/permisos", **cabeceras), 403)

    def test_cuerpo_con_tope_y_tamano_valido(self):
        for largo in (str(panel.CUERPO_MAXIMO + 1), "-1", "x"):
            with self.subTest(largo=largo):
                self.assertEqual(self.pedir("POST", "/api/ocultar/demo", **{"Content-Length": largo}), 413)

    def test_cada_permiso_tiene_su_id(self):
        with patch.object(panel.time, "time", return_value=1.0), patch.dict(panel._permisos, clear=True):
            self.assertNotEqual(panel.pedir_permiso({})["id"], panel.pedir_permiso({})["id"])

    def test_rechaza_host_ajeno_al_leer_y_al_ordenar(self):
        with patch.object(panel, "ocultar") as ocultar:
            for metodo, ruta in (("GET", "/api/permisos"), ("GET", "/"), ("POST", "/api/ocultar/demo")):
                with self.subTest(metodo=metodo, ruta=ruta):
                    self.assertEqual(self.pedir(metodo, ruta, Host="web-ajena.example"), 403)
            ocultar.assert_not_called()

    def test_no_se_puede_incrustar_en_otra_web(self):
        from http.client import HTTPConnection
        conexion = HTTPConnection(self.local, timeout=5)
        self.addCleanup(conexion.close)
        for ruta in ("/", "/api/no-existe"):  # con la app compilada o sin compilar, y también los errores
            conexion.request("GET", ruta)
            respuesta = conexion.getresponse()
            respuesta.read()
            self.assertEqual(respuesta.headers["X-Frame-Options"], "DENY")
            self.assertEqual(respuesta.headers["Content-Security-Policy"], "frame-ancestors 'none'")

    def leer(self, ruta):
        from http.client import HTTPConnection
        conexion = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(conexion.close)
        conexion.request("GET", ruta)
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.headers["Content-Type"], respuesta.read().decode("utf-8")

    def test_sirve_react_compilado_y_avisa_si_falta(self):
        with tempfile.TemporaryDirectory() as carpeta, patch.object(panel, "REACT", Path(carpeta) / "dist"):
            estado, tipo, aviso = self.leer("/")
            self.assertEqual((estado, tipo), (503, "text/html; charset=utf-8"))
            self.assertIn("panel.bat", aviso)
            (panel.REACT / "assets").mkdir(parents=True)
            (panel.REACT / "index.html").write_text("app react", encoding="utf-8")
            (panel.REACT / "assets/app.js").write_text("codigo", encoding="utf-8")
            (Path(carpeta) / "secreto.js").write_text("secreto", encoding="utf-8")
            self.assertEqual(self.leer("/")[2], "app react")
            self.assertEqual(self.leer("/clasico")[0], 404)
            self.assertEqual(self.leer("/assets/app.js"), (200, "text/javascript; charset=utf-8", "codigo"))
            (panel.REACT / "assets/app.js.map").write_text("mapa", encoding="utf-8")
            for ruta in ("/assets/app.js.map", "/%00.js", "/%5C%5Cservidor%5Crecurso%5Cx.png", "//servidor/recurso/x.png", "/C:/x.png",
                         "/../secreto.js", "/%2e%2e/secreto.js", "/..%2Fsecreto.js", "/..%5Csecreto.js", "/assets", "/no.js"):
                with self.subTest(ruta=ruta):
                    self.assertEqual(self.leer(ruta)[0], 404)

    def test_la_ruta_pedida_nunca_llega_al_disco(self):
        with tempfile.TemporaryDirectory() as carpeta, patch.object(panel, "REACT", Path(carpeta)):
            (panel.REACT / "app.js").write_text("codigo", encoding="utf-8")
            with patch.object(Path, "resolve", autospec=True, side_effect=Path.resolve) as resolver:
                self.assertIsNone(panel.archivo_react("\\\\servidor\\recurso\\x.png"))
                resolver.assert_not_called()
                self.assertEqual(panel.archivo_react("app.js"), panel.REACT / "app.js")

    def test_un_segundo_panel_no_comparte_puerto(self):
        with panel.Servidor(("127.0.0.1", 0), panel.Panel) as primero:
            with self.assertRaises(OSError):
                panel.Servidor(("127.0.0.1", primero.server_port), panel.Panel)

    def test_acepta_panel_react_y_hook(self):
        puerto = self.server.server_port
        with patch.object(panel, "ocultar", return_value={}) as ocultar:
            for cabeceras in ({}, {"Origin": f"http://{self.local}"}, {"Origin": "http://localhost:5173"},
                              {"Host": f"localhost:{puerto}", "Origin": f"http://localhost:{puerto}"}):
                with self.subTest(cabeceras=cabeceras):
                    self.assertEqual(self.pedir("POST", "/api/ocultar/demo", **cabeceras), 200)
            self.assertEqual(ocultar.call_count, 4)


@unittest.skipUnless(os.name == "nt", "solo Windows")
class Lanzadores(unittest.TestCase):
    def test_arranque_automatico_se_pone_y_se_quita(self):
        with tempfile.TemporaryDirectory() as carpeta:
            inicio = Path(carpeta) / "Microsoft/Windows/Start Menu/Programs/Startup"
            inicio.mkdir(parents=True)
            entorno = {**os.environ, "APPDATA": carpeta}
            orden = ["cmd", "/c", str(panel.AQUI / "arranque-automatico.bat")]
            def lanzar(*argumentos):
                return subprocess.run([*orden, *argumentos], env=entorno, stdin=subprocess.DEVNULL, timeout=30).returncode
            self.assertEqual(lanzar("otra"), 1)
            self.assertEqual(list(inicio.iterdir()), [])
            self.assertEqual(lanzar(), 0)
            linea = (inicio / "CCC panel.bat").read_text(encoding="utf-8")
            self.assertIn(f'"{panel.AQUI / "panel.bat"}" segundoplano', linea)
            self.assertEqual(lanzar("QUITAR"), 0)
            self.assertEqual(list(inicio.iterdir()), [])
            inicio.rmdir()
            self.assertEqual(lanzar(), 1)

    @unittest.skipUnless(os.environ.get("CI"), "instala dependencias y usa el puerto 8765: solo en CI")
    def test_panel_bat_compila_y_sirve_react(self):
        from urllib.request import urlopen
        with tempfile.TemporaryDirectory() as proyectos, tempfile.TemporaryFile() as salida:
            proceso = subprocess.Popen(["cmd", "/c", str(panel.AQUI / "panel.bat"), "segundoplano"], stdin=subprocess.DEVNULL,
                                       stdout=salida, stderr=subprocess.STDOUT,
                                       env={**os.environ, "GITHUB_TOKEN": "prueba", "CCC_PROYECTOS": proyectos})
            try:
                html, limite = "", time.time() + 240
                while not html and time.time() < limite and proceso.poll() is None:
                    try:
                        with urlopen("http://127.0.0.1:8765/", timeout=5) as respuesta:
                            html = respuesta.read().decode("utf-8")
                    except OSError:
                        time.sleep(1)
                salida.seek(0)
                self.assertIn("/assets/index-", html, salida.read().decode("utf-8", errors="replace")[-3000:])
            finally:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True)
                proceso.wait(timeout=30)


if __name__ == "__main__":
    unittest.main()
