"""Taller · peticiones entre proyectos (solo stdlib, sin IA).

Un proyecto pide algo con un formato fijo (moldes/peticion.json); CCC lo valida, lo busca por etiquetas
en proyectos/oferta.json y propone la respuesta: TENGO, PARECIDO o NO TENGO, con quién lo resuelve.
Los datos no pasan por aquí: solo la petición y dónde está lo pedido.

Uso (desde la raíz de CCC):
  python taller/portfolio/peticion.py proyectos/peticiones/ID.json            # valida y propone respuesta
  python taller/portfolio/peticion.py proyectos/peticiones/ID.json --write    # además la guarda en la petición
  python taller/portfolio/peticion.py --validar                               # valida la oferta, las peticiones y sus respuestas
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

import registro

PETICIONES = registro.CCC / "proyectos" / "peticiones"
CAMPOS = ("id", "de", "origen", "fecha", "pide", "decision", "unidad", "frecuencia", "historico",
          "fuente", "licencia", "urgencia")
POR_DEFINIR = "por definir"
ESTADOS = ("hecho", "parado", "pendiente", "diseño")


def _texto(v):
    return isinstance(v, str) and bool(v.strip())


def _lista(v):
    return isinstance(v, list) and bool(v) and all(_texto(e) for e in v)


def _fecha(v):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)):
        return False
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _campos(d, reglas, opcionales=()):
    """Errores de un objeto con campos fijos: los que faltan, los que sobran y los de tipo equivocado."""
    if not isinstance(d, dict):
        return ["no es un objeto JSON"]
    return ([f"falta «{c}»" for c in reglas if c not in d and c not in opcionales]
            + [f"campo desconocido «{c}»" for c in d if c not in reglas]
            + [f"«{c}» no es válido" for c, vale in reglas.items() if c in d and not vale(d[c])])


def validar_oferta(proyectos):
    if not isinstance(proyectos, list):
        return ["«proyectos» debe ser una lista"]
    errores, vistos = [], set()
    for i, p in enumerate(proyectos, 1):
        quien = p["nombre"] if isinstance(p, dict) and _texto(p.get("nombre")) else f"proyecto {i}"
        errores += [f"{quien}: {e}" for e in _campos(p, {
            "nombre": _texto, "repo": lambda v: v is None or _texto(v), "comprobado": lambda v: v is None or _fecha(v),
            "nota": _texto, "series_en": _texto, "ofrece": lambda v: isinstance(v, list)}, ("nota", "series_en"))]
        if registro._norm(quien) in vistos:
            errores.append(f"{quien}: nombre repetido")
        vistos.add(registro._norm(quien))
        ofrece = p.get("ofrece") if isinstance(p, dict) else None
        for n, o in enumerate(ofrece if isinstance(ofrece, list) else [], 1):
            errores += [f"{quien}, oferta {n}: {e}" for e in _campos(o, {
                "que": _texto, "estado": lambda v: v in ESTADOS, "donde": _texto,
                "etiquetas": _lista, "series": _lista}, ("series",))]
    return errores


def validar(p, nombre, proyectos):
    if not isinstance(p, dict):
        return ["no es un objeto JSON"]
    errores = [f"falta «{c}»" for c in CAMPOS if not isinstance(p.get(c), str) or not p[c].strip()]
    errores += [f"campo desconocido «{c}»" for c in p if c not in CAMPOS + ("etiquetas", "respuesta")]
    if p.get("de") not in proyectos:
        errores.append("«de» no está en proyectos/oferta.json")
    if p.get("id") != nombre:
        errores.append("«id» debe ser el nombre del archivo")
    if not _fecha(p.get("fecha")):
        errores.append("«fecha» debe ser una fecha real, AAAA-MM-DD")
    if not _lista(p.get("etiquetas")):
        errores.append("«etiquetas» debe tener al menos una")
    return errores


def responder(p, oferta):
    """Lo que falta lo busca siempre quien lo pide; si está completo, responde quien lo tiene."""
    pedidas = {registro._norm(e) for e in p["etiquetas"]}
    candidatos = []
    for proyecto in oferta:
        if proyecto["nombre"] == p["de"]:
            continue
        for o in proyecto["ofrece"]:
            comunes = pedidas & {registro._norm(e) for e in o["etiquetas"]}
            if comunes:
                candidatos.append((len(comunes), o["estado"] == "hecho", proyecto["nombre"], o, sorted(pedidas - comunes)))
    candidatos.sort(key=lambda c: (-c[0], not c[1]))
    pendiente = [c for c in CAMPOS if p[c] == POR_DEFINIR]
    if not candidatos:
        return {"resultado": "NO TENGO", "encontrado": [], "resuelve": p["de"], "por_definir": pendiente}
    n, hecho, quien, _, _ = candidatos[0]
    completo = n == len(pedidas) and hecho
    return {"resultado": "TENGO" if completo else "PARECIDO",
            "encontrado": [{"proyecto": q, "que": o["que"], "estado": o["estado"], "donde": o["donde"], "no_cubre": f}
                           for _, _, q, o, f in candidatos[:3]],
            "resuelve": quien if completo else p["de"], "por_definir": pendiente}


def series_cambiadas(proyecto, carpeta):
    """Series que el proyecto tiene en su repo y no están en la oferta, o al revés."""
    reales = {k["kpi"] for k in json.loads((carpeta / proyecto["series_en"]).read_text(encoding="utf-8-sig"))["kpis"]}
    return sorted(reales ^ {s for o in proyecto["ofrece"] for s in o.get("series", [])})


def main():
    a = argparse.ArgumentParser()
    a.add_argument("archivo", nargs="?", type=Path)
    a.add_argument("--write", action="store_true")
    a.add_argument("--validar", action="store_true")
    args = a.parse_args()
    if bool(args.archivo) == args.validar:
        a.error("indica una petición o --validar")
    try:
        oferta = registro.oferta()
        errores = validar_oferta(oferta)
    except (OSError, ValueError, KeyError, TypeError) as e:
        errores = [f"no se puede leer: {e!r}"]
    if errores:
        print("[STOP] oferta.json: " + " · ".join(errores))
        return 1
    nombres = {p["nombre"] for p in oferta}
    archivos = sorted(PETICIONES.glob("*.json")) if args.validar else [args.archivo]
    mal = False
    for ruta in archivos:
        try:
            p = json.loads(ruta.read_text(encoding="utf-8-sig"))
            errores = validar(p, ruta.stem, nombres)
            if args.validar and not errores and p.get("respuesta") != responder(p, oferta):
                errores = ["la respuesta guardada no es la que sale de la oferta: revísala y regenérala con --write"]
        except (OSError, ValueError) as e:
            errores = [f"no se puede leer: {e}"]
        if errores:
            mal = True
            print(f"[STOP] {ruta.name}: " + " · ".join(errores))
        elif args.validar:
            print(f"[OK] {ruta.name}")
        else:
            p["respuesta"] = responder(p, oferta)
            print(json.dumps(p["respuesta"], ensure_ascii=False, indent=2))
            if args.write:
                ruta.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    if args.validar:
        for proyecto in (p for p in oferta if p.get("series_en")):
            carpeta = registro.carpeta_de(proyecto["repo"])
            if carpeta is None:
                print(f"[--] {proyecto['nombre']}: su repo no está en este equipo; series sin contrastar")
            elif cambios := series_cambiadas(proyecto, carpeta):
                mal = True
                print(f"[STOP] {proyecto['nombre']}: series distintas a su repo: {', '.join(cambios)}")
            else:
                print(f"[OK] {proyecto['nombre']}: series iguales a su repo")
    return 1 if mal else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
