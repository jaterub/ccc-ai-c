"""Taller · portfolio de proyectos (solo stdlib).

Lee cada proyecto hermano de CCC (../<proyecto>) y cruza tres fuentes por clave:
  PROYECTO.md (frontmatter: estado, departamentos, etiquetas, problema)
  .claude/piezas.json (piezas)  ·  CONTEXTO.md (avance del check)
y las etiquetas de cerebro/lecciones/*.md.

Uso (desde la raíz de CCC):
  python taller/portfolio/registro.py                    # muestra el registro
  python taller/portfolio/registro.py --write            # regenera proyectos/registro.md
  python taller/portfolio/registro.py --buscar a,b,c     # proyectos parecidos por etiquetas
  python taller/portfolio/registro.py --tema postgres    # qué hay ya hecho sobre un tema en todos los proyectos
"""
import unicodedata
import argparse
import json
import re
from pathlib import Path

CCC = Path(__file__).resolve().parents[2]
PROYECTOS = CCC.parent
REGISTRO = CCC / "proyectos" / "registro.md"
OFERTA = CCC / "proyectos" / "oferta.json"


def frontmatter(path):
    texto = path.read_text(encoding="utf-8-sig")
    m = re.match(r"---\n(.*?)\n---", texto.replace("\r\n", "\n"), re.S)
    datos = {}
    for linea in (m.group(1).splitlines() if m else []):
        clave, _, valor = linea.partition(":")
        valor = valor.split("#")[0].strip()
        if valor.startswith("["):
            valor = [v.strip() for v in valor.strip("[]").split(",") if v.strip()]
        datos[clave.strip()] = valor
    return datos


def avance(carpeta):
    contexto = carpeta / "CONTEXTO.md"
    if not contexto.exists():
        return "—"
    tareas = re.findall(r"^\s+\d+\. (✅|⏳|☐|⏸️)", contexto.read_text(encoding="utf-8-sig"), re.M)
    return f"{tareas.count('✅')}/{len(tareas)}" if tareas else "—"


def lecciones():
    return {p.stem: set(frontmatter(p).get("etiquetas") or []) for p in sorted((CCC / "cerebro" / "lecciones").glob("*.md"))}


def proyectos():
    lec = lecciones()
    filas = []
    for ficha in sorted(PROYECTOS.glob("*/PROYECTO.md")):
        carpeta, d = ficha.parent, frontmatter(ficha)
        piezas_json = carpeta / ".claude" / "piezas.json"
        piezas = json.loads(piezas_json.read_text(encoding="utf-8-sig")).get("piezas", []) if piezas_json.exists() else []
        etiquetas = set(d.get("etiquetas") or [])
        filas.append({"nombre": d.get("nombre") or carpeta.name, "repo": d.get("repo", ""), "estado": d.get("estado", ""),
                      "avance": avance(carpeta), "departamentos": d.get("departamentos") or [],
                      "etiquetas": sorted(etiquetas), "problema": d.get("problema", ""), "piezas": piezas,
                      "lecciones": [n for n, e in lec.items() if e & etiquetas], "derivo_a": d.get("derivo_a", "")})
    return filas


def oferta():
    """Qué ofrece cada proyecto a los demás (proyectos/oferta.json)."""
    return json.loads(OFERTA.read_text(encoding="utf-8-sig"))["proyectos"]


def carpeta_de(repo):
    """Carpeta hermana de CCC cuyo PROYECTO.md declara ese repo, o None."""
    return next((f.parent for f in sorted(PROYECTOS.glob("*/PROYECTO.md")) if frontmatter(f).get("repo", "").lower() == repo.lower()), None)


def tabla(filas):
    lineas = ["# Registro de proyectos", "",
              "> Generado con `python taller/portfolio/registro.py --write`. No editar a mano: se edita el `PROYECTO.md` de cada proyecto.", "",
              "| Proyecto | Repo | Estado | Check | Departamentos | Etiquetas | Piezas | Lecciones | Derivó a |",
              "|---|---|---|---|---|---|---|---|---|"]
    for f in filas:
        lineas.append("| " + " | ".join([f["nombre"], f["repo"], f["estado"], f["avance"], ", ".join(f["departamentos"]),
                                         ", ".join(f["etiquetas"]), ", ".join(f["piezas"]) or "—",
                                         ", ".join(f["lecciones"]) or "—", f["derivo_a"]]) + " |")
    con_ficha = {f["repo"].lower() for f in filas}
    lineas += ["", "## Sin ficha", "", "Están en `proyectos/oferta.json` pero no se ha encontrado su `PROYECTO.md`.", ""]
    lineas += [f"- {p['nombre']}: {p.get('nota') or p['repo']}" for p in oferta() if (p["repo"] or "").lower() not in con_ficha]
    return "\n".join(lineas) + "\n"


def buscar(filas, etiquetas):
    pedidas = {e.strip() for e in etiquetas.split(",") if e.strip()}
    puntuadas = sorted(((len(pedidas & set(f["etiquetas"])), f) for f in filas), key=lambda x: -x[0])
    return [f"{n} coincidencias · {f['nombre']} ({f['estado']}, check {f['avance']}): {f['problema']}\n"
            f"   departamentos {', '.join(f['departamentos'])} · piezas {', '.join(f['piezas']) or '—'} · lecciones {', '.join(f['lecciones']) or '—'}"
            for n, f in puntuadas if n]


def _norm(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if not unicodedata.combining(c))


COMUNES = {"para", "como", "este", "esta", "esto", "todo", "sobre", "desde", "hacer", "crear", "monta", "montar",
           "quiero", "anade", "pon", "base", "datos", "dato", "nuevo", "nueva", "proyecto", "cosa", "algo", "donde",
           "cuando", "porque", "pero", "tambien", "solo", "palabra", "prueba"}


def tema(texto, limite=10, excluir=""):
    """Busca las palabras del tema en la oferta, los checks, agentes, skills y piezas de todos los proyectos y en el almacén de CCC."""
    ofertas = oferta()
    etiquetas = {_norm(e) for p in ofertas for o in p["ofrece"] for e in o["etiquetas"]}
    # las de menos de 4 letras solo cuentan si son etiqueta de la oferta (rag, api, voz) y como palabra entera
    palabras = [w for w in re.findall(r"[\w/-]+", _norm(texto)) if w not in COMUNES and (len(w) > 3 or w in etiquetas)]
    if not palabras:
        return []
    hay = lambda t: any(re.search(r"\b" + re.escape(w) + (r"\b" if len(w) < 4 else ""), _norm(t)) for w in palabras)
    propio = frontmatter(PROYECTOS / excluir / "PROYECTO.md").get("repo") if excluir and (PROYECTOS / excluir / "PROYECTO.md").exists() else None
    salida = [f"{p['nombre']} ofrece ({o['estado']}) · {o['que']}" for p in ofertas if not (propio and p["repo"] == propio)
              for o in p["ofrece"] if o["estado"] in ("hecho", "parado") and hay(" ".join([o["que"], *o["etiquetas"]]))][:3]
    for carpeta in sorted(p for p in PROYECTOS.iterdir() if p.is_dir() and not p.name.startswith((".", "_")) and p != CCC and p.name != excluir):
        contexto = carpeta / "CONTEXTO.md"
        if contexto.exists():
            salida += [f"{carpeta.name} · {l.strip()[3:].strip()}" for l in contexto.read_text(encoding="utf-8-sig").splitlines()
                       if re.match(r"\s+\d+\. (✅|⏳|☐|⏸️)", l) and hay(l)]
        for sub in (".claude/agents", ".claude/skills"):
            if (carpeta / sub).is_dir():
                salida += [f"{carpeta.name} · {sub.split('/')[-1][:-1]} {f.stem}" for f in sorted((carpeta / sub).iterdir()) if hay(f.stem)]
    inventario = json.loads((CCC / "piezas" / "inventario.json").read_text(encoding="utf-8"))["piezas"]
    piezas = [f"CCC · pieza {n}" for n, d in inventario.items() if hay(n + " " + d.get("descripcion", ""))]
    salida = salida[:limite - min(3, len(piezas))] + piezas[:3]  # primero lo hecho en proyectos; CCC, máx. 3
    return [l if len(l) <= 100 else l[:99] + "…" for l in salida]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--write", action="store_true")
    a.add_argument("--buscar")
    a.add_argument("--tema")
    args = a.parse_args()
    filas = [] if args.tema else proyectos()
    if args.tema:
        print("\n".join(tema(args.tema)) or "Nada hecho sobre ese tema")
    elif args.buscar:
        print("\n".join(buscar(filas, args.buscar)) or "Sin proyectos parecidos")
    elif args.write and not filas:
        raise SystemExit("[STOP] ningún PROYECTO.md junto a CCC: no se toca proyectos/registro.md")
    elif args.write:
        REGISTRO.write_text(tabla(filas), encoding="utf-8", newline="\n")
        print(f"[OK] registro: {len(filas)} proyectos")
    else:
        print(tabla(filas))
