"""Taller · pruebas del instalador de piezas (stdlib, sin red)."""
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ccc_sync", ROOT / "taller/instalador/ccc_sync.py")
ccc_sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ccc_sync)
PIEZAS = ["orquestadores/jefe-loop", "agentes/critic", "agentes/builder"]


def rm_readonly(func, path, _):
    """En Windows los objetos de git son de solo lectura: se quita el atributo y se reintenta."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


class InstaladorTests(unittest.TestCase):
    def setUp(self):
        """CCC de juguete con historial propio (CI clona con depth 1) y un proyecto instalado en v1."""
        self.tmp = Path(tempfile.mkdtemp())
        self.ccc, self.p = self.tmp / "ccc", self.tmp / "proyecto"
        shutil.copytree(ROOT / "piezas", self.ccc / "piezas")
        git(self.tmp, "init", "-q", str(self.ccc))
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(self.ccc, "config", k, v)
        git(self.ccc, "add", "-A")
        git(self.ccc, "commit", "-qm", "v1")
        self.p.mkdir()
        (self.p / "CONTEXTO.md").write_text("# proyecto\n", encoding="utf-8")
        ccc_sync.bajada(self.p, PIEZAS, apply=True, ccc=self.ccc)
        for name in ("critic", "builder"):
            (self.ccc / f"piezas/agentes/{name}.md").write_text(f"{name} v2\n", encoding="utf-8")
        self.refresh_inventory()
        git(self.ccc, "commit", "-qam", "v2")

    def refresh_inventory(self):
        inv = ccc_sync.load(self.ccc)
        inv["hashes"] = ccc_sync.current_hashes(self.ccc)
        (self.ccc / ccc_sync.INVENTARIO).write_text(
            json.dumps(inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, onerror=rm_readonly)

    def states(self):
        return {r["dst"]: r["state"] for r in ccc_sync.compare(self.p, ccc=self.ccc)}

    def head(self):
        return git(self.ccc, "rev-parse", "--short", "HEAD")

    def test_1_inventario_del_almacen(self):
        inv = ccc_sync.load()
        self.assertEqual(ccc_sync.current_hashes(), inv["hashes"], "inventario desactualizado: 'inventory --write'")
        en_disco = {f.relative_to(ROOT).as_posix() for f in (ROOT / "piezas").rglob("*")
                   if f.is_file() and "__pycache__" not in f.parts} - {ccc_sync.INVENTARIO}
        self.assertEqual(en_disco, set(inv["hashes"]), "archivo del almacén sin pieza, o pieza sin archivo")
        self.assertTrue(all(d["dueno"] and d["origen"] for d in inv["piezas"].values()))

    def test_2_ida_y_vuelta_solo_piezas_declaradas(self):
        self.assertEqual(json.loads((self.p / ccc_sync.PROYECTO).read_text(encoding="utf-8"))["piezas"], PIEZAS)
        self.assertFalse((self.p / ".claude/agents/planner.md").exists(), "solo baja lo que el proyecto monta")
        s = self.states()
        self.assertEqual((s[".claude/agents/critic.md"], s["CLAUDE.md"]), ("bajada", "al_dia"))
        _, changed, stop = ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)
        self.assertEqual((changed, stop), (2, []))
        self.assertTrue(all(v == "al_dia" for v in self.states().values()))
        self.assertEqual(json.loads((self.p / ccc_sync.PROYECTO).read_text(encoding="utf-8"))["version"], self.head())
        self.assertEqual((self.p / "CONTEXTO.md").read_text(encoding="utf-8"), "# proyecto\n", "la bajada no toca lo del proyecto")
        self.assertNotIn(b"\r", (self.p / ccc_sync.PROYECTO).read_bytes(), "piezas.json siempre en LF")

    def test_3_anticonflicto(self):
        (self.p / ".claude/agents/critic.md").write_text("mejorado en el proyecto\n", encoding="utf-8")
        version = json.loads((self.p / ccc_sync.PROYECTO).read_text(encoding="utf-8"))["version"]
        _, _, stop = ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)
        self.assertEqual([r["dst"] for r in stop], [".claude/agents/critic.md"])
        self.assertEqual((self.p / ".claude/agents/critic.md").read_text(encoding="utf-8"), "mejorado en el proyecto\n")
        self.assertEqual(self.states()[".claude/agents/builder.md"], "al_dia", "lo no tocado sí baja")
        self.assertEqual(json.loads((self.p / ccc_sync.PROYECTO).read_text(encoding="utf-8"))["version"], version)

    def test_4_repetible_y_crlf(self):
        ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)
        self.assertEqual(ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)[1:], (0, []))
        f = self.p / ".claude/agents/critic.md"
        f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.states()[".claude/agents/critic.md"], "al_dia")

    def test_5_subida_lista_cerrada(self):
        (self.p / ".claude/agents/documenter.md").write_text("nuevo\n", encoding="utf-8")
        self.assertEqual(self.states()[".claude/agents/documenter.md"], "nuevo_en_proyecto")
        ok = [".claude/agents/documenter.md", ".claude/skills/x/SKILL.md", "AGENTS.md", "CLAUDE.md"]
        ko = ["CONTEXTO.md", "3_datos/x.csv", "cv/master_cv.md", "memory/feedback.md", ".claude/piezas.json",
              ".claude/agents/../../CONTEXTO.md"]
        self.assertTrue(all(ccc_sync.subida_permitida(x) for x in ok))
        self.assertFalse(any(ccc_sync.subida_permitida(x) for x in ko))

    def test_6_version_avanza_si_ya_estaba_al_dia(self):
        for name in ("critic", "builder"):
            shutil.copy(self.ccc / f"piezas/agentes/{name}.md", self.p / f".claude/agents/{name}.md")
        self.assertEqual(ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)[1:], (0, []))
        self.assertEqual(json.loads((self.p / ccc_sync.PROYECTO).read_text(encoding="utf-8"))["version"], self.head())
        (self.ccc / "piezas/agentes/critic.md").write_text("critic v3\n", encoding="utf-8")
        self.refresh_inventory()
        git(self.ccc, "commit", "-qam", "v3")
        self.assertEqual(self.states()[".claude/agents/critic.md"], "bajada", "sin falso STOP")

    def test_7_casos_limite(self):
        claude = self.p / "CLAUDE.md"
        claude.write_text(ccc_sync.normalize(claude.read_text(encoding="utf-8")).replace("@CONTEXTO.md\n", ""), encoding="utf-8")
        self.assertEqual(self.states()["CLAUDE.md"], "bajada", "se repone @CONTEXTO.md")
        outside = self.tmp / "fuera.md"
        outside.write_text("externo\n", encoding="utf-8")
        (self.p / ".claude/agents/critic.md").unlink()
        try:
            (self.p / ".claude/agents/critic.md").symlink_to(outside)
        except OSError:  # Windows sin modo desarrollador no crea enlaces: se omite solo esta comprobación
            shutil.copy(self.ccc / "piezas/agentes/critic.md", self.p / ".claude/agents/critic.md")
        else:
            ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)
            self.assertEqual(outside.read_text(encoding="utf-8"), "externo\n", "nunca escribe a través de un enlace")
        (self.ccc / "piezas/agentes/critic.md").write_text("sin commit\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)
        with self.assertRaises(SystemExit):
            ccc_sync.compare(self.tmp / "no-existe", ccc=self.ccc)
        with self.assertRaises(SystemExit):
            ccc_sync.compare(self.p, ["piezas/inexistente"], ccc=self.ccc)
        self.assertFalse(ccc_sync.version_valida(self.tmp, self.ccc))
        self.assertTrue(ccc_sync.version_valida(self.p, self.ccc))

    def test_8_additive_selection_and_dependencies(self):
        _, changed, stop = ccc_sync.bajada(self.p, ["check/kanban"], apply=True, ccc=self.ccc)
        self.assertGreater(changed, 0)
        self.assertFalse(stop)
        declared = ccc_sync.read_proyecto(self.p)["piezas"]
        self.assertEqual(declared, PIEZAS + ["check/ficha", "check/kanban"])
        self.assertTrue((self.p / "agentic-loop/tools/blueprint_check_parser.py").is_file())

    def test_9_reject_mismatched_inventory_even_when_committed(self):
        (self.ccc / "piezas/agentes/critic.md").write_text("tampered\n", encoding="utf-8")
        git(self.ccc, "commit", "-qam", "bad hash")
        with self.assertRaisesRegex(SystemExit, "huella SHA-256"):
            ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)

    def test_10_kanban_conflict_blocks_entire_release(self):
        ccc_sync.bajada(self.p, ["check/kanban"], apply=True, ccc=self.ccc)
        config = self.p / "agentic-loop/tools/canonical_config.py"
        config.write_text("local edit\n", encoding="utf-8")
        source = self.ccc / "piezas/check/kanban/tools/canonical_plan.py"
        source.write_text("new version\n", encoding="utf-8")
        self.refresh_inventory()
        git(self.ccc, "commit", "-qam", "candidate update")
        before = (self.p / "agentic-loop/tools/canonical_plan.py").read_bytes()
        _, changed, stop = ccc_sync.bajada(self.p, apply=True, ccc=self.ccc)
        self.assertEqual(changed, 0)
        self.assertTrue(stop)
        self.assertEqual((self.p / "agentic-loop/tools/canonical_plan.py").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
