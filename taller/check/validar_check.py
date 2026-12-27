"""Taller · valida un check canónico con la pieza check/ficha: gramática y estados derivados.

Uso: python taller/check/validar_check.py --check CONTEXTO.md --section "Check canónico"
Termina en [PASS] o [STOP] (código 1).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "piezas/check/ficha"))
from blueprint_check_parser import parse_canonical  # noqa: E402
from blueprint_parent_status import derive_parent_status  # noqa: E402

ALLOWED = {"Done": {"✅"}, "In Progress": {"⏳"}, "Todo": {"☐", "⏸️"}}


def problems(text, section):
    """Lista de incoherencias de estado; la gramática ya la exige parse_canonical (lanza ValueError)."""
    out = []
    for p in parse_canonical(text, section=section):
        for node, children in [(g, g["children"]) for g in p["groups"]] + [(p, p["children"])]:
            derived = derive_parent_status(t["status"] for t in children)
            if node["status"] not in ALLOWED[derived]:
                out.append(f"{node['id']} está {node['status']} pero sus tareas dan {derived}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Valida un check canónico")
    ap.add_argument("--check", type=Path, required=True)
    ap.add_argument("--section", required=True)
    a = ap.parse_args(argv)
    try:
        found = problems(a.check.read_text(encoding="utf-8"), a.section)
    except ValueError as e:
        print(f"[STOP] formato: {e}")
        return 1
    if found:
        print("[STOP] estados no derivados:", *found, sep="\n  ")
        return 1
    print(f"[PASS] {a.check} · sección «{a.section}»")
    return 0


if __name__ == "__main__":
    sys.exit(main())
