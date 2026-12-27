"""Taller · instalador de piezas CCC <-> proyecto (solo stdlib).

Uso (desde la raíz de CCC):
  python taller/instalador/ccc_sync.py inventory [--write]                    # huellas del almacén al día (o regenerarlas)
  python taller/instalador/ccc_sync.py compare --proyecto RUTA [--piezas a,b]  # estado de cada archivo de sus piezas
  python taller/instalador/ccc_sync.py bajada  --proyecto RUTA [--piezas a,b] [--apply]
El proyecto declara sus piezas en .claude/piezas.json; --piezas solo hace falta la primera vez. Nunca escribe sin --apply.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

CCC = Path(__file__).resolve().parents[2]
INVENTARIO = "piezas/inventario.json"
PROYECTO = ".claude/piezas.json"


def load(ccc=CCC):
    return json.loads((ccc / INVENTARIO).read_text(encoding="utf-8"))


def read(path):
    return path.read_bytes().decode("utf-8", "surrogateescape")


def normalize(text, strip_tail=None):
    lines = text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if strip_tail and lines and lines[-1].strip() == strip_tail:
        lines = lines[:-1]
    return "\n".join(lines).rstrip("\n") + "\n"


def has_tail(text, tail):
    return normalize(text).rstrip("\n").split("\n")[-1].strip() == tail


def digest(text, strip_tail=None):
    return hashlib.sha256(normalize(text, strip_tail).encode("utf-8", "surrogateescape")).hexdigest()


def archivos(inv, piezas=None):
    """(pieza, archivo) de las piezas pedidas; todas si piezas es None."""
    sel = inv["piezas"] if piezas is None else {p: inv["piezas"][p] for p in piezas}
    return [(p, a) for p, d in sel.items() for a in d["archivos"]]


def current_hashes(ccc=CCC):
    return {a["src"]: digest(read(ccc / a["src"])) for _, a in archivos(load(ccc))}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True)


def git_show(repo, ref, path):
    r = git(repo, "show", f"{ref}:{path}")
    return r.stdout.decode("utf-8", "surrogateescape") if r.returncode == 0 else None


def read_proyecto(proyecto):
    f = proyecto / PROYECTO
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def version_valida(proyecto, ccc=CCC):
    v = read_proyecto(proyecto).get("version")
    return bool(v) and git(ccc, "cat-file", "-e", f"{v}^{{commit}}").returncode == 0


def selected_pieces(inv, decl, requested=None):
    """Add requested pieces without losing installed ones; resolve dependencies."""
    selected, visiting = [], set()

    def add(name):
        if name not in inv["piezas"]:
            raise SystemExit(f"[STOP] pieza desconocida: {name}")
        if name in visiting:
            raise SystemExit(f"[STOP] dependencia circular: {name}")
        if name in selected:
            return
        visiting.add(name)
        for dep in inv["piezas"][name].get("requiere", []):
            add(dep)
        visiting.remove(name)
        selected.append(name)

    for name in [*(decl.get("piezas") or []), *(requested or [])]:
        add(name)
    if not selected:
        raise SystemExit(f"[STOP] el proyecto no declara piezas: usa --piezas o crea {PROYECTO}")
    return selected


def compare(proyecto, piezas=None, ccc=CCC):
    """Estado por archivo: al_dia · bajada · falta · tocado (STOP) · nuevo_en_proyecto (candidato de subida).
    shortcut: un archivo retirado del almacén no se borra en el proyecto; añadirlo al retirar la primera pieza."""
    if not proyecto.is_dir():
        raise SystemExit(f"[STOP] no existe la carpeta del proyecto: {proyecto}")
    inv, decl = load(ccc), read_proyecto(proyecto)
    piezas = selected_pieces(inv, decl, piezas)
    version, rows, mapped = decl.get("version"), [], set()
    for pieza, a in archivos(inv, piezas):
        tail, target = a.get("append"), proyecto / a["dst"]
        cur = digest(read(ccc / a["src"]))
        old_text = git_show(ccc, version, a["src"]) if version else None
        base = digest(old_text) if old_text is not None else None
        mapped.add(a["dst"])
        text = read(target) if target.is_file() else None
        cli = digest(text, tail) if text is not None else None
        if target.is_symlink():
            state = "tocado"  # nunca se escribe a través de un enlace
        elif cli == cur and (not tail or has_tail(text, tail)):
            state = "al_dia"
        elif cli is None:
            state = "falta"
        elif cli in (base, cur):
            state = "bajada"  # incluye el CLAUDE.md que perdió la línea @CONTEXTO.md
        else:
            state = "tocado"
        rows.append({"pieza": pieza, "src": a["src"], "dst": a["dst"], "append": tail, "state": state})
    for d in inv["subida_dirs"]:
        for f in sorted((proyecto / d).rglob("*")) if (proyecto / d).exists() else []:
            rel = f.relative_to(proyecto).as_posix()
            if f.is_file() and not f.is_symlink() and "__pycache__" not in f.parts and rel not in mapped:
                rows.append({"pieza": None, "src": None, "dst": rel, "append": None, "state": "nuevo_en_proyecto"})
    return rows


def subida_permitida(path, inv=None):
    """Lista cerrada: solo destinos de piezas y carpetas de subida; nunca CONTEXTO.md, datos ni memoria."""
    inv = inv or load()
    p = path.replace("\\", "/")
    if ".." in p.split("/"):
        return False
    return p in {a["dst"] for _, a in archivos(inv)} or any(p.startswith(d) for d in inv["subida_dirs"])


def bajada(proyecto, piezas=None, apply=False, ccc=CCC):
    """Copia solo lo que está en 'falta' o 'bajada'; 'tocado' queda en [STOP] por archivo y la versión no avanza."""
    if apply and git(ccc, "status", "--porcelain", "--", "piezas").stdout.strip():
        raise SystemExit("[STOP] el almacén tiene cambios sin commit: commit antes de bajar")
    inv = load(ccc)
    piezas = selected_pieces(inv, read_proyecto(proyecto), piezas)
    if apply:
        for _, a in archivos(inv, piezas):
            if digest(read(ccc / a["src"])) != inv.get("hashes", {}).get(a["src"]):
                raise SystemExit(f"[STOP] huella SHA-256 incorrecta: {a['src']}")
    rows = compare(proyecto, piezas, ccc)
    stop = [r for r in rows if r["state"] == "tocado"]
    # The Kanban engine, parser, guard and workflows form one release.
    # Do not leave a partially upgraded writer in a client with a conflict.
    if apply and "check/kanban" in piezas and stop:
        return rows, 0, stop
    changed = 0
    for r in rows:
        if apply and r["state"] in ("falta", "bajada"):
            text = normalize(read(ccc / r["src"]))
            if r["append"]:
                text += "\n" + r["append"] + "\n"
            dest = proyecto / r["dst"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(text.encode("utf-8", "surrogateescape"))
            changed += 1
    stop = [r for r in rows if r["state"] == "tocado"]
    if apply and not stop:  # al día del todo: la versión avanza aunque no haya habido copias
        decl = read_proyecto(proyecto)
        decl.update(origen="demo/ccc-ai", version=git(ccc, "rev-parse", "--short", "HEAD").stdout.decode().strip(),
                    piezas=piezas)
        (proyecto / ".claude").mkdir(exist_ok=True)
        (proyecto / PROYECTO).write_text(json.dumps(decl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")  # LF también en Windows
    return rows, changed, stop


def main(argv=None):
    ap = argparse.ArgumentParser(description="Instalador de piezas CCC <-> proyecto")
    ap.add_argument("cmd", choices=["inventory", "compare", "bajada"])
    ap.add_argument("--proyecto", type=Path)
    ap.add_argument("--piezas", type=lambda s: [p.strip() for p in s.split(",") if p.strip()])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "inventory":
        inv, hashes = load(), current_hashes()
        sueltos = sorted(f.relative_to(CCC).as_posix() for f in (CCC / "piezas").rglob("*")
                         if f.is_file() and "__pycache__" not in f.parts and f.relative_to(CCC).as_posix() != INVENTARIO and f.relative_to(CCC).as_posix() not in hashes)
        if sueltos:
            print("[STOP] archivos del almacén que no pertenecen a ninguna pieza:", *sueltos, sep="\n  ")
            return 1
        if a.write:
            inv["hashes"] = hashes
            (CCC / INVENTARIO).write_text(json.dumps(inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")  # LF también en Windows
            print(f"[OK] inventario regenerado: {len(inv['piezas'])} piezas, {len(hashes)} archivos")
            return 0
        if hashes != inv.get("hashes"):
            print("[STOP] inventario desactualizado; ejecuta 'inventory --write'")
            return 1
        print(f"[OK] inventario al día: {len(inv['piezas'])} piezas, {len(hashes)} archivos")
        return 0
    if not a.proyecto:
        ap.error("--proyecto es obligatorio")
    if a.cmd == "compare":
        rows = compare(a.proyecto, a.piezas)
    else:
        rows, changed, stop = bajada(a.proyecto, a.piezas, a.apply)
    for r in rows:
        print(f"{r['state']:<18} {r['dst']}")
    if not version_valida(a.proyecto):
        print("[AVISO] el proyecto no tiene versión de CCC válida: lo que difiere sale como 'tocado'")
    if a.cmd == "bajada":
        pending = sum(r["state"] in ("falta", "bajada") for r in rows)
        print(f"[{'STOP' if stop else 'OK'}] {'aplicados' if a.apply else 'por aplicar'}: "
              f"{changed if a.apply else pending} · tocados en el proyecto: {len(stop)}")
        return 2 if stop else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
