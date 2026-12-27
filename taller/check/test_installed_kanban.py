"""Test the shipped pieces from a clean client directory, without GitHub writes."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ccc_sync_kanban", ROOT / "taller/instalador/ccc_sync.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class InstalledKanban(unittest.TestCase):
    def test_installed_multiclient_suite(self):
        fixtures = [
            ("reservas", "Check canónico de Reservas", ROOT / "taller/check/fixtures/reservas.md"),
            ("biblioteca", "Check canónico", None),
        ]
        for name, section, fixture in fixtures:
            with self.subTest(client=name), tempfile.TemporaryDirectory() as directory:
                client = Path(directory)
                check = (fixture.read_text(encoding="utf-8") if fixture else
                    "## Check canónico\n* ✅ P1. Profile\n  1. ✅ P1.1 Schema\n"
                    "* ⏳ P2. Backend\n  1. ✅ P2.1 Persistence\n  2. ☐ P2.2 Authentication\n")
                (client / "CONTEXTO.md").write_text(check, encoding="utf-8")
                _, changed, conflicts = installer.bajada(client, ["check/ficha", "check/kanban"], apply=True, ccc=ROOT)
                self.assertGreater(changed, 0)
                self.assertFalse(conflicts)
                config = {"repository": "demo/" + name, "project_id": "PVT_synthetic",
                          "project_title": "Synthetic", "section": section, "marker": "CHECK-ID"}
                (client / ".github/canonical-check.json").write_text(json.dumps(config), encoding="utf-8")
                commands = ["test_blueprint*.py", "test_guard_issue_closure.py", "test_canonical_sync.py"]
                for pattern in commands:
                    p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s",
                            "agentic-loop/tests", "-p", pattern, "-v"],
                            cwd=client, capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, name + "\n" + p.stdout + p.stderr)
                    print(f"[PASS] installed {name}: {pattern}\n" + p.stderr[-200:])
                self.assertEqual(installer.bajada(client, apply=True, ccc=ROOT)[1:], (0, []))
                self.assertEqual((client / "CONTEXTO.md").read_text(encoding="utf-8"), check)
