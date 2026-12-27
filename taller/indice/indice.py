"""Índice barato de un proyecto para el coordinador (solo stdlib, sin IA).

Uso: python taller/indice/indice.py RUTA_PROYECTO
Lista carpetas y archivos (los que git no ignora), con la primera línea de cada .py,
sus funciones y clases de primer nivel, y el título de cada .md.
"""
import ast
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

SALTAR = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".runs"}
MAX_POR_CARPETA = 25


def archivos(carpeta):
    r = subprocess.run(["git", "-C", str(carpeta), "ls-files", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode == 0 and r.stdout.strip():
        rutas = r.stdout.splitlines()
    else:  # shortcut: sin git se recorre todo salvo SALTAR; no respeta .gitignore
        rutas = [p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*") if p.is_file()]
    return sorted(x for x in rutas if not SALTAR & set(Path(x).parts))


def resumen(ruta):
    try:
        texto = ruta.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    if ruta.suffix == ".md":
        return next((l.lstrip("# ").strip() for l in texto.splitlines() if l.startswith("#")), "")
    if ruta.suffix == ".py":
        try:
            arbol = ast.parse(texto)
        except SyntaxError:
            return "(no se pudo analizar)"
        doc = (ast.get_docstring(arbol) or "").strip().splitlines()
        nombres = [n.name for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        partes = ([doc[0]] if doc else []) + ([", ".join(nombres[:12]) + (" …" if len(nombres) > 12 else "")] if nombres else [])
        return " · ".join(partes)
    return ""


def generar(carpeta):
    carpeta = Path(carpeta)
    por_carpeta = defaultdict(list)
    for rel in archivos(carpeta):
        por_carpeta[str(Path(rel).parent).replace("\\", "/")].append(rel)
    lineas = [f"# Índice de {carpeta.name} (generado; no editar)"]
    for d in sorted(por_carpeta):
        lineas.append(f"\n## {'/' if d == '.' else d + '/'}")
        lista = por_carpeta[d]
        for rel in lista[:MAX_POR_CARPETA]:
            r = resumen(carpeta / rel)
            lineas.append(f"- {Path(rel).name}" + (f" — {r}" if r else ""))
        if len(lista) > MAX_POR_CARPETA:
            lineas.append(f"- … y {len(lista) - MAX_POR_CARPETA} archivos más")
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(generar(sys.argv[1] if len(sys.argv) > 1 else "."))
