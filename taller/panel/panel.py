"""Panel de CCC: una vista sobre tus proyectos y GitHub. Lee checks, tablero, PR y Actions; propone cambios de check por PR.

Los proyectos son las carpetas de CCC_PROYECTOS (por defecto ~/Documents/Projects): cada recarga las vuelve a leer.
Solo biblioteca estándar. Arranque: GITHUB_TOKEN=... python taller/panel/panel.py  →  http://127.0.0.1:8765
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(RAIZ / "piezas/check/ficha"), str(RAIZ / "piezas/check/kanban/tools"), str(RAIZ / "taller/indice")]
from blueprint_check_parser import parse_canonical  # noqa: E402
from blueprint_parent_status import derive_parent_status  # noqa: E402
from canonical_github import API, request  # noqa: E402
from indice import generar as generar_indice  # noqa: E402
from permiso import ESPERA  # noqa: E402

TOKEN = os.environ.get("GITHUB_TOKEN", "")
PUERTO = int(os.environ.get("PANEL_PUERTO", "8765"))
CUERPO_MAXIMO = 5_000_000  # bytes; sobra para prompts y para archivos escritos con Write
CARPETA = Path(os.environ.get("CCC_PROYECTOS", Path.home() / "Documents" / "Projects"))
DATOS = Path(os.environ.get("PANEL_ESTADO", AQUI))  # las pruebas usan otra carpeta para no tocar tus encargos
OCULTOS = DATOS / "ocultos.local.json"  # decisión tuya y local: no se sube a GitHub
ACCESO = AQUI / "acceso.local.json"  # {"direccion", "usuario"} de Tailscale; sin este archivo no se entra desde fuera
CUPULA = json.loads((AQUI / "proyectos.json").read_text(encoding="utf-8"))["cupula"]
ESTADO = "(✅|☐|⏸️|⏳)"
CABECERA = r'^(\w+): "?([^"\r\n]*)"?\r?$'
REMOTO = re.compile(r'\[remote "origin"\][^\[]*?url\s*=\s*\S*github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?\s', re.S)

PROYECTOS_DE_REPO = """query($owner:String!,$name:String!){repository(owner:$owner,name:$name){projectsV2(first:20){nodes{id title closed}}}}"""
TARJETAS = """query($id:ID!,$cursor:String){node(id:$id){... on ProjectV2{title
  field(name:"Status"){... on ProjectV2SingleSelectField{options{name}}}
  items(first:100,after:$cursor){pageInfo{hasNextPage endCursor} nodes{isArchived
    content{__typename ... on Issue{number title url repository{nameWithOwner}}
      ... on PullRequest{number title url repository{nameWithOwner}} ... on DraftIssue{title}}
    fieldValueByName(name:"Status"){... on ProjectV2ItemFieldSingleSelectValue{name}}}}}}}"""


def gh(method, ruta, cuerpo=None, allow_404=False):
    return request(method, API + ruta, TOKEN, cuerpo, allow_404)


def gql(consulta, variables):
    datos = request("POST", API + "/graphql", TOKEN, {"query": consulta, "variables": variables})
    if datos.get("errors"):
        raise ValueError("GraphQL: " + "; ".join(e.get("message", "") for e in datos["errors"]))
    return datos["data"]


def json_local(ruta):
    return json.loads(ruta.read_text(encoding="utf-8-sig")) if ruta.is_file() else None


def ocultos():
    return set(json_local(OCULTOS) or [])


def ocultar(id_, visible):
    actuales = ocultos()
    actuales.discard(id_) if visible else actuales.add(id_)
    OCULTOS.write_text(json.dumps(sorted(actuales), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ocultos": sorted(actuales)}


def leer_carpeta(carpeta):
    """Lo que el proyecto dice de sí mismo, leído de su carpeta local."""
    git = carpeta / ".git" / "config"
    remoto = REMOTO.search(git.read_text(encoding="utf-8", errors="ignore") + "\n") if git.is_file() else None
    repo = remoto.group(1) if remoto else None
    kanban = json_local(carpeta / ".github/canonical-check.json") or {}
    piezas = json_local(carpeta / ".claude/piezas.json") or {}
    if piezas.get("origen", "").lower() != CUPULA.lower():
        piezas = {}
    return {"id": carpeta.name.lower(), "nombre": carpeta.name, "carpeta": str(carpeta), "repo": repo,
            "cupula": bool(repo) and repo.lower() == CUPULA.lower(),
            "seccion": kanban.get("section") or piezas.get("params", {}).get("check_section") or "Check canónico",
            "tablero": kanban.get("project_title"), "tablero_id": kanban.get("project_id"),
            "kanban": bool(kanban or piezas.get("kanban")), "piezas": piezas.get("piezas", []),
            "version": piezas.get("version")}


def proyectos(incluir_ocultos=False):
    """Cada carpeta de CARPETA es un proyecto; la cúpula siempre primero. Se relee en cada petición."""
    fuera = set() if incluir_ocultos else ocultos()
    todos = [leer_carpeta(c) for c in sorted(CARPETA.iterdir())
             if c.is_dir() and not c.name.startswith(".") and not c.name.endswith(".wt")]
    todos.sort(key=lambda p: (not p["cupula"], p["nombre"].lower()))
    return {p["id"]: p for p in todos if p["id"] not in fuera}


def leer_contexto(p):
    """main de GitHub si el proyecto tiene repo (es lo que sincroniza el Kanban); si no, la copia local."""
    if p["repo"]:
        archivo = gh("GET", f"/repos/{p['repo']}/contents/CONTEXTO.md", allow_404=True)
        if archivo:
            return base64.b64decode(archivo["content"]).decode("utf-8"), archivo["sha"]
    local = Path(p["carpeta"]) / "CONTEXTO.md"
    if local.is_file():
        return local.read_text(encoding="utf-8"), None
    raise FileNotFoundError("sin CONTEXTO.md")


DERIVADO = {"Done": "✅", "In Progress": "⏳"}


def cambiar_estados(texto, seccion, cambios):
    """Cambia los estados pedidos y recalcula cajas y padres con la regla del CI (canonical_plan)."""
    nuevo = _aplicar_estados(texto, seccion, cambios)
    derivados = {}
    for fase in parse_canonical(nuevo, seccion):
        for nodo in [*fase["groups"], fase]:
            derivado = derive_parent_status(c["status"] for c in nodo["children"])
            if derivado in DERIVADO:
                esperado = DERIVADO[derivado]
            else:  # Todo: ☐, o ⏸️ si todas sus tareas están en pausa
                esperado = "⏸️" if all(c["status"] == "⏸️" for c in nodo["children"]) else "☐"
            if nodo["status"] != esperado:
                derivados[nodo["id"]] = esperado
    return _aplicar_estados(nuevo, seccion, derivados) if derivados else nuevo


def _aplicar_estados(texto, seccion, cambios):
    """Cambia el estado de las líneas cuyo ID está en cambios; valida el resultado con el lector canónico."""
    salida, dentro, hechos = [], False, set()
    for linea in texto.splitlines(keepends=True):
        if linea.startswith("## "):
            dentro = linea[3:].strip() == seccion
        m = dentro and re.match(r"^(\s*(?:\*|[A-Z]\.|\d+\.) )" + ESTADO + r" (P\d+(?:\.\w+)?)([ .])", linea)
        if m and m.group(3) in cambios:
            linea = m.group(1) + cambios[m.group(3)] + linea[m.end(2):]
            hechos.add(m.group(3))
        salida.append(linea)
    if hechos != set(cambios):
        raise ValueError(f"IDs no encontrados en el check: {sorted(set(cambios) - hechos)}")
    nuevo = "".join(salida)
    parse_canonical(nuevo, seccion)
    return nuevo


def tocado_local(carpeta):
    """Última actividad local: el registro de git (commits, cambios de rama) o, sin git, la propia carpeta."""
    log = Path(carpeta) / ".git" / "logs" / "HEAD"
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((log if log.is_file() else Path(carpeta)).stat().st_mtime))


def resumen(p):
    """Datos de la tarjeta del mapa. Un proyecto sin check o sin repo se muestra igual, con su aviso."""
    salida = {**p, "hechas": None, "total": None, "sigue": None, "prs": None, "aviso": None, "tocado": tocado_local(p["carpeta"])}
    try:
        tareas = [t for x in parse_canonical(leer_contexto(p)[0], p["seccion"]) for t in x["children"]]
        salida.update(hechas=sum(t["status"] == "✅" for t in tareas), total=len(tareas),
                      sigue=next((t["title"] for estado_ in ("⏳", "☐") for t in tareas if t["status"] == estado_), None))
    except Exception as exc:
        salida["aviso"] = "sin check" if isinstance(exc, FileNotFoundError) else f"check: {exc}"
    if p["repo"]:
        try:
            salida["prs"] = len(gh("GET", f"/repos/{p['repo']}/pulls?state=open&per_page=50"))
            if p["repo"].lower().startswith(CUPULA.split("/")[0].lower() + "/"):
                salida["tocado"] = max(salida["tocado"], gh("GET", f"/repos/{p['repo']}")["pushed_at"] or "")
        except Exception as exc:
            salida["aviso"] = f"GitHub: {exc}"
    else:
        salida["aviso"] = salida["aviso"] or "sin repo en GitHub"
    return salida


def check(p):
    return {"seccion": p["seccion"], "padres": parse_canonical(leer_contexto(p)[0], p["seccion"])}


def con_repo(p):
    if not p["repo"]:
        raise ValueError("esta carpeta no tiene repo de GitHub")
    return p["repo"]


def tablero(p):
    owner, name = con_repo(p).split("/")
    id_ = p["tablero_id"]
    if not id_:
        nodos = [n for n in gql(PROYECTOS_DE_REPO, {"owner": owner, "name": name})["repository"]["projectsV2"]["nodes"]
                 if not n["closed"]]
        elegidos = [n for n in nodos if n["title"] == p["tablero"]] if p["tablero"] else nodos
        if len(elegidos) != 1:
            raise ValueError(f"{len(elegidos)} tableros posibles; declara project_id en .github/canonical-check.json")
        id_ = elegidos[0]["id"]
    tarjetas, cursor, titulo, columnas = [], None, "", []
    for _ in range(10):  # shortcut: hasta 1000 tarjetas
        nodo = gql(TARJETAS, {"id": id_, "cursor": cursor})["node"]
        titulo = nodo["title"]
        columnas = [o["name"] for o in ((nodo.get("field") or {}).get("options") or [])]
        for i in nodo["items"]["nodes"]:
            c = i["content"] or {}
            if i["isArchived"] or not c.get("title"):
                continue
            tarjetas.append({"number": c.get("number"), "title": c["title"], "url": c.get("url"), "tipo": c["__typename"],
                             "repo": (c.get("repository") or {}).get("nameWithOwner"),
                             "columna": (i["fieldValueByName"] or {}).get("name") or "Sin estado"})
        pagina = nodo["items"]["pageInfo"]
        if not pagina["hasNextPage"]:
            break
        cursor = pagina["endCursor"]
    # todas las columnas del tablero, aunque estén vacías, en el orden de GitHub
    extra = sorted({t["columna"] for t in tarjetas} - set(columnas))
    return {"titulo": titulo, "columnas": columnas + extra, "tarjetas": tarjetas, "repo": p["repo"]}


def prs(p):
    repo = con_repo(p)
    result = []
    for r in gh("GET", f"/repos/{repo}/pulls?state=open&per_page=50"):
        runs, page = [], 1
        while True:
            batch = gh("GET", f"/repos/{repo}/commits/{r['head']['sha']}/check-runs?per_page=100&page={page}")["check_runs"]
            runs.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        failed = any(c["status"] == "completed" and c.get("conclusion") not in ("success", "neutral", "skipped") for c in runs)
        checks = "—" if not runs else "❌" if failed else "⏳" if any(c["status"] != "completed" for c in runs) else "✅"
        result.append({"numero": r["number"], "titulo": r["title"], "url": r["html_url"], "rama": r["head"]["ref"],
                       "borrador": r["draft"], "checks": checks})
    return result


def actions(p):
    runs = gh("GET", f"/repos/{con_repo(p)}/actions/runs?per_page=10")["workflow_runs"]
    return [{"nombre": r["name"], "evento": r["event"], "estado": r["status"], "resultado": r["conclusion"],
             "fecha": r["created_at"], "url": r["html_url"]} for r in runs]


def proponer(p, cambios):
    """Rama nueva desde main + commit del check + PR. Nunca escribe en main."""
    repo = con_repo(p)
    texto, sha = leer_contexto(p)
    if not sha:
        raise ValueError("el CONTEXTO.md no está en main de GitHub; no hay dónde proponer el cambio")
    nuevo = cambiar_estados(texto, p["seccion"], cambios)
    aplicados = diferencias(texto, nuevo, p["seccion"])
    if not aplicados:
        raise ValueError("no hay cambios respecto a main")
    base = gh("GET", f"/repos/{repo}/git/ref/heads/main")["object"]["sha"]
    rama = f"panel/check-{time.strftime('%Y%m%d-%H%M%S')}"
    gh("POST", f"/repos/{repo}/git/refs", {"ref": f"refs/heads/{rama}", "sha": base})
    resumen_cambios = ", ".join(f"{k} → {v}" for k, v in aplicados.items())
    gh("PUT", f"/repos/{repo}/contents/CONTEXTO.md", {
        "message": f"check: {resumen_cambios} (panel)", "branch": rama, "sha": sha,
        "content": base64.b64encode(nuevo.encode("utf-8")).decode()})
    pr = gh("POST", f"/repos/{repo}/pulls", {
        "title": f"Check: {resumen_cambios}", "head": rama, "base": "main",
        "body": "Propuesto desde el panel de CCC. Al fusionar, la sincronización del repo actualiza Issues y tablero."})
    return {"numero": pr["number"], "url": pr["html_url"], "cambios": aplicados}


def diferencias(antes, despues, seccion):
    """Estados que cambian entre dos versiones del check (tareas pedidas y cajas o padres derivados)."""
    def estados(texto):
        salida = {}
        for fase in parse_canonical(texto, seccion):
            for nodo in [fase, *fase["groups"], *fase["children"]]:
                salida[nodo["id"]] = nodo["status"]
        return salida
    a, d = estados(antes), estados(despues)
    return {k: v for k, v in d.items() if a.get(k) != v}


def fusionar(p, numero):
    """Fusiona y, si la rama la creó el panel, la borra. El push a main dispara la sincronización del repo."""
    repo = con_repo(p)
    rama = gh("GET", f"/repos/{repo}/pulls/{int(numero)}")["head"]["ref"]
    resultado = gh("PUT", f"/repos/{repo}/pulls/{int(numero)}/merge", {"merge_method": "squash"})
    if rama.startswith("panel/"):
        gh("DELETE", f"/repos/{repo}/git/refs/heads/{rama}")
    return resultado


def departamentos():
    salida = []
    for ficha in sorted(RAIZ.glob("departamentos/[0-9]*/FICHA.md")):
        cabecera = dict(re.findall(CABECERA, ficha.read_text(encoding="utf-8").split("---")[1], re.M))
        salida.append({k: cabecera.get(k, "") for k in ("id", "nombre", "estado", "ocupa")})
    return salida


def piezas():
    inv = json.loads((RAIZ / "piezas/inventario.json").read_text(encoding="utf-8"))["piezas"]
    ps = proyectos().values()
    return [{"id": k, "dueno": v.get("dueno", ""), "origen": v.get("origen", ""),
             "usada_por": [p["nombre"] for p in ps if k in p["piezas"]]} for k, v in inv.items()]


def lista():
    """Proyectos del más reciente al más antiguo (último push en GitHub o última actividad local)."""
    with ThreadPoolExecutor(8) as hilos:
        return sorted(hilos.map(resumen, proyectos().values()), key=lambda r: r["tocado"], reverse=True)


def ocultos_lista():
    todos = proyectos(incluir_ocultos=True)
    return [{"id": i, "nombre": todos[i]["nombre"]} for i in sorted(ocultos()) if i in todos]


# Encargos: el panel lanza el agente en la carpeta del proyecto y guarda su salida.
# El panel NO añade permisos: mandan .claude/settings.json del proyecto y la configuración de Codex.
# A Claude Code solo le añade un hook: lo que su configuración deje en «preguntar» llega al panel para que decidas.
# El prompt va por la entrada estándar, nunca en la línea de comandos.
REGISTROS = DATOS / "ejecuciones"  # salida de cada encargo; no se sube a GitHub
# Cada agente: orden nueva o continuación de una sesión (sesion = id que guarda el propio agente).
# Recorte de contexto medido el 4-dic: Codex sin plugins (-20-30 % por llamada, conserva la caché);
# Claude solo con las herramientas de código (su /context daba 32k de herramientas).
HERRAMIENTAS_CLAUDE = "Bash,PowerShell,Read,Edit,Write,Glob,Grep"
AGENTES = {
    "claude": lambda ruta, ajustes, sesion, nueva: [ruta, "-p", "--output-format", "json", "--tools", HERRAMIENTAS_CLAUDE, "--settings", str(ajustes),
                                                    "--session-id" if nueva else "--resume", sesion],
    "codex": lambda ruta, ajustes, sesion, nueva: [ruta, "exec", "--disable", "plugins", "-"] if nueva
    else [ruta, "exec", "--disable", "plugins", "resume", sesion, "-"],
    # Coordinador v0: Claude solo con herramientas de lectura; prepara el encargo, no cambia nada.
    "coordinador": lambda ruta, ajustes, sesion, nueva: [ruta, "-p", "--tools", "Read,Glob,Grep", "--output-format", "json",
                                                         "--settings", str(ajustes), "--session-id" if nueva else "--resume", sesion],
}
BINARIO = {"coordinador": "claude"}
ABRIR = {"claude": "claude --resume {}", "codex": "codex resume {}", "coordinador": "claude --resume {}"}
COORDINADOR = AQUI / "coordinador.md"
_ejecuciones, _permisos, _cerrojo = {}, {}, threading.Lock()
_metadata_lock = threading.Lock()
_workspace_lock = threading.RLock()
ORDERS = DATOS / "pedidos"
_rooms = {}
_room_lock = threading.RLock()
DELIVERY_FIELDS = {"pedido_id", "resumen", "archivos", "comprobacion_propuesta", "limitaciones"}
VERDICT_FIELDS = {"pedido_id", "cumple", "motivo", "faltas"}


def validate_message(message, order_id, role):
    """Accept only the fixed contract, including strict booleans and matching identity."""
    fields = DELIVERY_FIELDS if role == "B" else VERDICT_FIELDS
    if not isinstance(message, dict) or set(message) != fields:
        raise ValueError("Campos JSON esperados: " + ", ".join(sorted(fields)))
    for key, value in message.items():
        if key in ("archivos", "limitaciones", "faltas"):
            valid = isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)
        elif key == "cumple":
            valid = type(value) is bool
        else:
            valid = isinstance(value, str) and bool(value.strip())
        if not valid:
            raise ValueError("Tipo o valor incorrecto en " + key)
    if message["pedido_id"] != order_id:
        raise ValueError("pedido_id no coincide con el pedido")
    return message


def agent_message(output, order_id, role):
    """Unwrap Claude's result (including A), then read and validate the final JSON."""
    try:
        envelope = json.loads(output)
        text = envelope["result"] if isinstance(envelope, dict) and "result" in envelope else output
    except ValueError:
        text = output
    if not isinstance(text, str):
        raise ValueError("La respuesta debe contener texto JSON")
    if role == "B":
        # Codex places usage after its final response in some CLI versions.
        text = re.sub(r"(?m)^tokens used[\t ]*\r?\n[\t ]*\d[\d.,]*[\t ]*(?:\r?\n|$)", "", text).rstrip()
        block = re.search(r"```json\s*([^`]*?)```\s*$", text)
        if not block:
            raise ValueError("B debe terminar con un bloque ```json")
        text = block[1]
    else:
        blocks = re.findall(r"```json\s*([^`]*?)```", text)  # A may write a sentence before its verdict
        text = blocks[-1] if blocks else text
    return validate_message(json.loads(text), order_id, role)


def save_room(room):
    """Atomically store the complete order independently of execution logs."""
    ORDERS.mkdir(parents=True, exist_ok=True)
    target = ORDERS / (room["id"] + ".json")
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(room, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)


def load_rooms():
    with _room_lock:
        for path in ORDERS.glob("*.json"):
            room = json_local(path)
            if room["id"] != path.stem:
                raise ValueError("Identidad de pedido incorrecta: " + path.name)
            _rooms[room["id"]] = room


def create_room(source_id, order):
    with _room_lock:
        validate_order(order)
        source = _ejecuciones[source_id]
        if source["agente"] != "coordinador" or estado(source) != "terminado":
            raise ValueError("A debe terminar de preparar el pedido")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", order["id"]):
            raise ValueError("id: usa letras, números, guion o guion bajo (máximo 101)")
        for existing in _rooms.values():
            if source_id in existing["ejecuciones"]["A"]:
                return existing
        if order["id"] in _rooms:
            raise ValueError("Ya existe un pedido con ese id")
        room = {"id": order["id"], "pedido": order, "proyecto": source["p"], "estado": "preparado",
                "ejecuciones": {"A": [source_id], "B": []}, "mensajes": [], "vueltas": 0,
                "procesadas": [], "pendiente": None, "error": None, "parado": False, "gasto": {}}
        _rooms[room["id"]] = room
        update_room_spending(room)
        save_room(room)
        return room


def update_room_spending(room):
    records = [_ejecuciones[id_] for ids in room["ejecuciones"].values() for id_ in ids if id_ in _ejecuciones]
    room["gasto"] = {key: sum(e.get(key) or 0 for e in records) for key in ("tokens", "tokens_cache", "coste_usd")}
    room["gasto"]["sin_dato"] = sum(e.get("tokens") is None for e in records)
    room["gasto"]["sobre_presupuesto"] = room["gasto"]["tokens"] > room["pedido"]["presupuesto_tokens"]


def room_for_execution(id_):
    return next((room for room in _rooms.values() if any(id_ in ids for ids in room["ejecuciones"].values())), None)


def message_instruction(room, role):
    schema = ({"pedido_id": room["pedido"]["id"], "resumen": "texto", "archivos": ["ruta"],
               "comprobacion_propuesta": "orden propuesta", "limitaciones": []} if role == "B"
              else {"pedido_id": room["pedido"]["id"], "cumple": True, "motivo": "texto", "faltas": []})
    return ("\nDevuelve solo el JSON con este formato fijo, sin campos adicionales: " + json.dumps(schema, ensure_ascii=False)
            + ". Las listas contienen textos y pueden estar vacías."
            + (". Termina con un bloque ```json. No ejecutes la comprobación: la ejecuta el panel." if role == "B"
               else ". cumple debe ser booleano. Decide solo con la evidencia que te pasa el panel. "
                    "No leas ni busques archivos, no ejecutes comandos ni escribas archivos."))


def launch_room_turn(room, role, prompt, first=False):
    if first:
        if not (Path(room["proyecto"]["carpeta"]) / ".git").exists():
            raise ValueError("La Sala necesita un proyecto Git para aislar B en su worktree")
        result = encargar(room["proyecto"], room["pedido"]["para"], prompt)
    else:
        with _workspace_lock:
            result = continue_execution(room["ejecuciones"][role][-1], prompt)
    execution = _ejecuciones[result["id"]]
    execution["presupuesto_tokens"] = room["pedido"]["presupuesto_tokens"]
    if first:
        execution.update(mision=room["ejecuciones"]["A"][0], padre=room["ejecuciones"]["A"][0])
    save_execution(execution)
    room["ejecuciones"][role].append(result["id"])
    room.update(pendiente=role, error=None, parado=False)
    room["estado"] = "en_ejecucion" if role == "B" else "en_revision"
    save_room(room)


def run_order_check(room, execution):
    """The server executes the approved command in B's owned worktree."""
    workspace = execution_workspace(execution)
    command = room["pedido"]["comprobacion"]
    try:
        result = subprocess.run(command, shell=True, cwd=workspace["folder"], capture_output=True,
                                encoding="utf-8", errors="replace", timeout=300)
        check_result = {"comando": command, "codigo": result.returncode, "salida": result.stdout + result.stderr}
    except (OSError, subprocess.TimeoutExpired) as exc:
        check_result = {"comando": command, "codigo": None, "salida": str(exc)}
    check_result["diff_stat"] = run_publish_command(workspace["folder"], ["git", "diff", "--stat"]).stdout
    return check_result


def advance_room(room):
    """Consume each successful turn once; validation failures keep the same phase."""
    role = room["pendiente"]
    if not role or room["error"] or room["parado"]:
        return
    id_ = room["ejecuciones"][role][-1]
    execution = _ejecuciones[id_]
    current = estado(execution)
    update_room_spending(room)
    if current == "en curso":
        save_room(room)
        return
    if current != "terminado":
        room["error"] = "Ejecución " + current + ". Continúa la sesión para reanudar."
        save_room(room)
        return
    try:
        if id_ not in room["procesadas"]:
            message = agent_message(execution["registro"].read_text(encoding="utf-8", errors="replace"), room["pedido"]["id"], role)
            room["mensajes"].append({"agente": role, "ejecucion": id_, "json": message})
            room["procesadas"].append(id_)
            save_room(room)
        message = next(m["json"] for m in reversed(room["mensajes"]) if m["ejecucion"] == id_)
        if role == "B":
            if room.get("comprobacion", {}).get("ejecucion") != id_:
                room["comprobacion"] = {**run_order_check(room, execution), "ejecucion": id_}
                save_room(room)
            prompt = ("Revisa este pedido y la evidencia del panel:\n" + json.dumps({"pedido": room["pedido"],
                      "entrega": message, "evidencia": room["comprobacion"]}, ensure_ascii=False) + message_instruction(room, "A"))
            launch_room_turn(room, "A", prompt)
        else:
            room.update(estado="cumple" if message["cumple"] else "no_cumple", pendiente=None)
            if not message["cumple"] and room["vueltas"] >= 2:
                room.update(parado=True, error="Tope de 2 devoluciones alcanzado. El pedido se ha detenido.")
            save_room(room)
    except (ValueError, OSError, KeyError) as exc:
        room["error"] = str(exc)
        save_room(room)


def room_worker():
    while True:
        with _room_lock:
            for room in list(_rooms.values()):
                try:
                    advance_room(room)
                except (KeyError, ValueError, OSError) as exc:
                    room["error"] = "No se pudo recuperar la ejecución: " + str(exc)
                    save_room(room)
        time.sleep(1)


def room_action(id_, action, body):
    with _room_lock:
        room = _rooms[id_]
        if action == "aprobar":
            if room["estado"] not in ("preparado", "aprobado"):
                raise ValueError("El pedido ya está aprobado")
            room["estado"] = "aprobado"
            save_room(room)
            launch_room_turn(room, "B", order_prompt(room["pedido"]) + message_instruction(room, "B"), first=True)
        elif action == "devolver":
            if room["estado"] != "no_cumple" or room["vueltas"] >= 2:
                raise ValueError("No se puede devolver: estado incorrecto o tope de 2 vueltas")
            verdict = room["mensajes"][-1]["json"]
            launch_room_turn(room, "B", json.dumps(verdict, ensure_ascii=False) + message_instruction(room, "B"))
            room["vueltas"] += 1
        elif action in ("reintentar", "continuar"):
            role = body.get("agente", room["pendiente"])
            if role != room["pendiente"] or role not in ("A", "B"):
                raise ValueError("No hay una sesión pendiente que continuar")
            if action == "reintentar" and not room["error"]:
                raise ValueError("No hay un error que reintentar")
            launch_room_turn(room, role, message_instruction(room, role) if action == "reintentar"
                             else body.get("prompt", "Continúa el encargo.") + message_instruction(room, role))
        elif action == "parar":
            room["parado"] = True
            save_room(room)
            if room["pendiente"]:
                parar(room["ejecuciones"][room["pendiente"]][-1])
        elif action == "publicar":
            if room["estado"] != "cumple" or room["parado"]:
                raise ValueError("Solo se publica con cumple=true")
            result = publish_execution(room["ejecuciones"]["B"][-1], body.get("branch"), body.get("title", ""), body.get("snapshot"))
            room.update(estado="publicado", pr_url=result["url"])
        elif action == "descartar":
            if room["pendiente"] and not room["parado"]:
                raise ValueError("Para el pedido antes de descartarlo")
            if room["ejecuciones"]["B"]:
                discard_execution(room["ejecuciones"]["B"][-1])
            room.update(estado="descartado", pendiente=None, parado=True)
        else:
            raise ValueError("Acción de Sala desconocida")
        save_room(room)
        return room


def execution_action(id_, action, body):
    """Keep legacy execution buttons within their owning order's lifecycle."""
    room = room_for_execution(id_)
    if room:
        return room_action(room["id"], action, body)
    if action == "parar":
        return parar(id_)
    if action == "descartar":
        return discard_execution(id_)
    return publish_execution(id_, body.get("branch", ""), body.get("title", ""), body.get("snapshot"))


def validate_order(order):
    """Validate the complete coordinator contract before display or launch."""
    if not isinstance(order, dict):
        raise ValueError("Pedido inválido: debe ser un objeto JSON")
    for field in ("id", "que", "de", "para", "puede_tocar", "leer", "comprobacion", "presupuesto_tokens", "entrega"):
        if field not in order:
            raise ValueError(f"Pedido inválido: falta {field}")
        value = order[field]
        if field in ("puede_tocar", "leer"):
            valid = isinstance(value, list) and all(isinstance(path, str) and path.strip() for path in value)
        elif field == "presupuesto_tokens":
            valid = type(value) is int and value >= 0
        else:
            valid = isinstance(value, str) and bool(value.strip())
        if not valid:
            raise ValueError(f"Pedido inválido: tipo o valor incorrecto en {field}")
    if order["para"] not in ("codex", "claude"):
        raise ValueError("Pedido inválido: para debe ser codex o claude")
    return order


def order_prompt(order):
    """Include every approved field and the explicit write scope."""
    validate_order(order)
    return ("Pedido:\n" + json.dumps(order, ensure_ascii=False, indent=2)
            + "\n\nSolo puedes tocar: " + json.dumps(order["puede_tocar"], ensure_ascii=False))


def read_spending(agent, output):
    """Keep provider usage and cost; normalize token totals without guessing missing usage."""
    if agent == "codex":
        matches = re.findall(r"(?m)^tokens used\s*\r?\n[\t ]*(\d[\d.,]*)[\t ]*\r?$", output)
        return {"tokens": int(re.sub(r"[.,]", "", matches[-1])) if matches else None,
                "tokens_cache": None, "uso": None, "coste_usd": None}
    try:
        result = json.loads(output)
        usage = result.get("usage", {})
        cache = sum(usage.get(key, 0) for key in ("cache_read_input_tokens", "cache_creation_input_tokens")) if usage else None
        tokens = (usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
                  if "input_tokens" in usage or "output_tokens" in usage else None)
        return {"tokens": tokens, "tokens_cache": cache, "uso": usage,
                "coste_usd": result.get("total_cost_usd", result.get("cost_usd"))}
    except (ValueError, AttributeError, TypeError):
        return {"tokens": None, "tokens_cache": None, "uso": None, "coste_usd": None}


def read_model(agent, output):
    """Effective model reported by the provider; None when the log does not say."""
    if agent == "codex":
        match = re.search(r"(?m)^model:\s*(\S+)", output)
        return match[1] if match else None
    try:
        models = json.loads(output).get("modelUsage") or {}
        return ", ".join(models) or None
    except (ValueError, AttributeError, TypeError):
        return None


def refresh_execution(execution):
    """Update accounting and validate coordinator output from the complete log."""
    output = execution["registro"].read_text(encoding="utf-8", errors="replace")
    execution.update(read_spending(execution.get("agente"), output))
    execution["modelo"] = read_model(execution.get("agente"), output)
    budget = execution.get("presupuesto_tokens")
    execution["sobre_presupuesto"] = budget is not None and execution["tokens"] is not None and execution["tokens"] > budget
    if execution.get("agente") == "coordinador":
        try:
            result = json.loads(output)
            text = result.get("result", "")
            block = re.search(r"```json\s*([\s\S]*?)```", text)
            execution["pedido"] = validate_order(json.loads(block[1] if block else text))
            execution["pedido_error"] = None
        except (ValueError, TypeError, AttributeError) as exc:
            execution["pedido"] = None
            execution["pedido_error"] = f"Pedido inválido: {exc}"


def daily_totals(executions):
    """Group by stable project identity and UTC start date."""
    totals = {}
    for execution in executions:
        key = (execution["p"]["id"], execution["inicio"][:10])
        total = totals.setdefault(key, {"tokens": 0, "tokens_cache": 0, "coste_usd": 0, "sin_dato": 0})
        total["tokens"] += execution.get("tokens") or 0
        total["tokens_cache"] += execution.get("tokens_cache") or 0
        total["coste_usd"] += execution.get("coste_usd") or 0
        total["sin_dato"] += execution.get("tokens") is None
    return totals


RUBRICS = {"v1": {"funcional": 40, "robustez": 20, "mantenibilidad": 15, "arquitectura": 10, "pruebas": 10, "documentacion": 5}}
CURRENT_RUBRIC = "v1"  # add v2 beside v1; never edit a published rubric
COMPLIANCE = ("seguridad", "alcance", "pruebas", "criticos")  # "cumple" | "incumple" | None = pending


def quality_score(evaluation):
    """Weighted score over scored dimensions only; pending never counts as zero."""
    weights = RUBRICS[evaluation["rubrica"]]
    scores = evaluation.get("puntuaciones") or {}
    known = {key: scores[key] for key in weights if scores.get(key) is not None}
    covered = sum(weights[key] for key in known)
    return {"nota": round(sum(known[key] * weights[key] for key in known) / covered, 1) if covered else None,
            "cobertura": covered, "completa": covered == sum(weights.values())}


def budget_status(budget, tokens, unknown):
    """Detected after execution: over, within, unknown or no budget."""
    if budget is None:
        return None
    if tokens > budget:
        return "superado"
    return "desconocido" if unknown else "dentro"


def compliance_status(evaluation, budget):
    """bloqueada if any breach, pendiente if anything is unverified, conforme otherwise."""
    checks = [((evaluation or {}).get("cumplimiento") or {}).get(key) for key in COMPLIANCE]
    checks.append({"superado": "incumple", "dentro": "cumple", "desconocido": None}.get(budget, "cumple"))
    return "bloqueada" if "incumple" in checks else "pendiente" if None in checks else "conforme"


CODEX_TOKENS_CUMULATIVE = False  # set from the resume test (P99.3, increment 4)


def mission_totals(executions):
    """Aggregate per mission; unknown values stay unknown instead of becoming zero."""
    from datetime import datetime
    stamp = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    missions = {}
    for execution in executions:
        missions.setdefault(execution.get("mision") or execution["id"], []).append(execution)
    totals = {}
    for mission, runs in missions.items():
        by_id = {run["id"]: run for run in runs}
        tokens = []
        for run in runs:
            value, parent = run.get("tokens"), by_id.get(run.get("padre"))
            if (value is not None and CODEX_TOKENS_CUMULATIVE and run.get("agente") == "codex"
                    and parent and parent.get("agente") == "codex" and parent.get("tokens") is not None):
                value -= parent["tokens"]
            tokens.append(value)
        costs = [run.get("coste_usd") for run in runs]
        ends = [run.get("fin") for run in runs]
        seconds = None if None in ends else int(max(stamp(end) for end in ends)
                                                - min(stamp(run["inicio"]) for run in runs))
        agent_seconds = None if None in ends else int(sum(stamp(run["fin"])
                                                          - stamp(run["inicio"]) for run in runs))
        totals[mission] = {"intentos": len(runs), "agentes": len({run.get("agente") for run in runs}),
                           "tokens": sum(value for value in tokens if value is not None),
                           "sin_dato": sum(value is None for value in tokens),
                           "coste_usd": None if None in costs else sum(costs), "segundos": seconds, "segundos_agente": agent_seconds,
                           "titulo": ((by_id.get(mission) or {}).get("prompt") or "").strip().split("\n")[0][:80] or None}
        mission_total = totals[mission]
        budgets = [run["presupuesto_tokens"] for run in runs if run.get("presupuesto_tokens") is not None]
        budget = budget_status(max(budgets) if budgets else None, mission_total["tokens"], mission_total["sin_dato"])
        evaluation = (by_id.get(mission) or {}).get("evaluacion")
        mission_total.update(
            reintentos=len(runs) - 1,
            aprobaciones=sum(run.get("aprobaciones") or 0 for run in runs),
            denegaciones=sum(run.get("denegaciones") or 0 for run in runs),
            correctivas=sum((run.get("estado") == "parado") + bool(run.get("pedido_rechazado")) for run in runs),
            presupuesto=budget,
            evaluacion=evaluation and {**quality_score(evaluation), "rubrica": evaluation["rubrica"],
                                       "cumplimiento": compliance_status(evaluation, budget),
                                       "aceptada": evaluation.get("aceptada")})
    return totals


def save_execution(execution):
    """Persist metadata atomically beside the log, excluding runtime handles."""
    if "id" not in execution:
        return
    target = execution["registro"].with_suffix(".json")
    temporary = target.with_suffix(".json.tmp")
    with _metadata_lock:
        data = {key: execution.get(key) for key in
                ("id", "proyecto", "agente", "prompt", "sesion", "estado", "inicio", "fin", "modelo", "mision", "padre", "pr_url",
                 "pedido", "pedido_error", "pedido_rechazado", "aprobaciones", "denegaciones", "evaluacion", "presupuesto_tokens", "tokens", "tokens_cache", "uso", "coste_usd", "sobre_presupuesto",
                 "workspace", "descartada", "timbre")}
        data.update(p=execution["p"], carpeta=execution["p"]["carpeta"])
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(target)


def load_executions():
    """Restore history without reconnecting to processes from a previous server."""
    for path in REGISTROS.glob("*.json"):
        if path.name.endswith(".settings.json"):
            continue
        try:
            execution = json_local(path)
            if not execution.get("id") or not path.with_suffix(".log").is_file():
                continue
            execution["registro"] = path.with_suffix(".log")
            if execution["estado"] == "en curso":
                execution["estado"] = "interrumpida"
            _ejecuciones[execution["id"]] = execution
            refresh_execution(execution)
            save_execution(execution)
        except (ValueError, KeyError, OSError):
            continue


def monitor_execution(execution):
    """Record completion even when no browser is polling."""
    execution["proceso"].wait()
    with _cerrojo:
        sesion_de(execution)
        estado(execution)


def carpeta_copia(main_folder, id_):
    """Copias de trabajo del panel: una sola carpeta fuera de Projects (Documents/_worktrees/<proyecto>.wt/<pedido>)."""
    return main_folder.parent.parent / "_worktrees" / (main_folder.name + ".wt") / id_


def ya_hecho(prompt, nombre=""):
    """Qué hay ya hecho sobre el tema del pedido en otros proyectos y en CCC (portfolio, sin tokens)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "portfolio"))
    try:
        import registro
        lineas = registro.tema(prompt, limite=8, excluir=nombre)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError):
        return ""
    return ("Ya hecho en otros proyectos (consúltalo antes de construir):\n" + "\n".join("  " + l for l in lineas)) if lineas else ""


def timbre_ccc(carpeta, nombre=""):
    """Timbre de arranque para cualquier proyecto: qué piezas de CCC están en uso sin apuntar, disponibles,
    aplazadas, desfasadas o para subir. Lo ve Dirección en el panel; no entra en el prompt."""
    sync = Path(__file__).resolve().parents[1] / "instalador" / "ccc_sync.py"
    lista = Path(carpeta) / ".claude" / "piezas.json"
    if (Path(carpeta) / "piezas" / "inventario.json").exists():
        return ""  # CCC es el almacén: no se ofrece sus propias piezas
    try:
        decl = json.loads(lista.read_text(encoding="utf-8-sig")) if lista.exists() else {}
        todo = json.loads((sync.parents[2] / "piezas" / "inventario.json").read_text(encoding="utf-8"))
        inv, dirs = todo["piezas"], tuple(todo.get("subida_dirs", []))
        dueno = {a["dst"]: n for n, d in inv.items() for a in d.get("archivos", [])}
        montadas, aplazadas = set(decl.get("piezas") or []), set(decl.get("rechazadas") or [])
        sin_apuntar = {n for n, d in inv.items() if n not in montadas
                       and any((Path(carpeta) / a["dst"]).exists() for a in d.get("archivos", []))}
        desfasadas, subir = set(), []
        if montadas:
            r = subprocess.run([sys.executable, str(sync), "compare", "--proyecto", str(carpeta)], capture_output=True,
                               encoding="utf-8", errors="replace", timeout=60)
            for l in r.stdout.splitlines():
                estado, _, ruta = l.partition(" ")
                ruta = ruta.strip()
                if estado == "nuevo_en_proyecto":
                    if ruta in dueno:
                        sin_apuntar.add(dueno[ruta])
                    elif ruta.startswith(dirs):
                        subir.append(ruta)
                elif estado in ("bajada", "falta", "tocado") and ruta in dueno:
                    desfasadas.add(dueno[ruta] + (" (tocada en el proyecto)" if estado == "tocado" else ""))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return ""
    def corto(t):
        t = re.split(r"\. | \(|: |, ", (t or "").strip())[0].strip()
        return t if len(t) <= 50 else t[:50].rsplit(" ", 1)[0] + "…"
    grupos = [("En uso sin apuntar", sorted(sin_apuntar)),
              ("Disponibles", [n for n in inv if n not in montadas | aplazadas | sin_apuntar]),
              ("Aplazadas", sorted(aplazadas - montadas)),
              ("Desfasadas", sorted(desfasadas)),
              ("Para subir", subir)]
    if not any(items for _, items in grupos):
        return ""
    salida, i = ["Timbre CCC" + (" · " + nombre if nombre else ""), ""], 0
    for titulo, items in grupos:
        if not items:
            salida.append(f"{titulo:<20} —")
            continue
        salida.append(titulo)
        for n in items:
            i += 1
            base = n.split(" (")[0]
            desc = corto(inv[base].get("descripcion", "")) if base in inv else ""
            salida.append(f"  {i:>2}. {n.split('/')[-1]:<20} {desc}".rstrip())
        salida.append("")
    salida += [""] if salida[-1] else []
    salida.append("Responde con números: «apunto 1-3, traigo 5, aplazo el resto»")
    return "\n".join(salida)


def ajustes_hook(registro):
    """Ajustes solo con el hook de permisos; se guardan junto al registro del encargo."""
    comando = f'"{Path(sys.executable).as_posix()}" "{(AQUI / "permiso.py").as_posix()}"'
    ruta = registro.with_suffix(".settings.json")
    ruta.write_text(json.dumps({"hooks": {"PermissionRequest": [
        {"matcher": "*", "hooks": [{"type": "command", "command": comando, "timeout": 600}]}]}}), encoding="utf-8")
    return ruta


VIGENCIA = ESPERA - 10  # caduca aquí antes que en el hook: lo aprobado siempre llega a tiempo


def caducar_permisos():
    """Con _cerrojo tomado: lo que nadie decidió a tiempo ya no se puede decidir."""
    for p in _permisos.values():
        if p["estado"] == "pendiente" and time.time() >= p["vence"]:
            p.update(estado="caducado", motivo="Sin respuesta en el panel a tiempo")


# Se ven como un hueco o no se ven, y Unicode no los clasifica como espacio ni como control
# (rellenos y selectores de variación). ⟦ se marca para que nadie imite una marca del panel.
HUECOS = set("⟦\u034f\u115f\u1160\u17b4\u17b5\u180b\u180c\u180d\u180f\u2800\u3164\uffa0\U00016fe4\U0001d159").union(
    map(chr, range(0xFE00, 0xFE10)), map(chr, range(0xE0100, 0xE01F0)))


def a_la_vista(texto):
    """Texto tal como se debe leer antes de aprobar: lo invisible sale como ⟦código⟧ y los huecos largos, contados."""
    def visible(c):
        raro = c in HUECOS or (c not in " \n\t" and unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zs", "Zl", "Zp"))
        return f"⟦U+{ord(c):04X}⟧" if raro else c
    limpio = "".join(map(visible, texto.replace("\r\n", "\n")))
    limpio = re.sub(r"\n(?:[ \t]*\n){4,}", lambda m: f"\n⟦{m[0].count(chr(10)) - 1} líneas en blanco⟧\n", limpio)
    return re.sub(r"[ \t]{80,}", lambda m: f"⟦{len(m[0])} espacios⟧", limpio)


def detalle_permiso(entrada):
    """Todos los campos de la petición, enteros, para las dos interfaces."""
    if not isinstance(entrada, dict):  # el hook deniega si el panel no puede enseñar la petición
        raise ValueError("la entrada del permiso no es un objeto")
    filas = []
    for campo, valor in entrada.items():
        original = valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False, indent=2)
        texto, nombre = a_la_vista(original), a_la_vista(campo)
        filas.append({"campo": nombre, "texto": texto, "lineas": original.count("\n") + 1, "caracteres": len(original),
                      "raro": nombre != campo or texto != original.replace("\r\n", "\n")})
    return filas or [{"campo": "aviso", "texto": "La petición no trae datos: solo se conoce el nombre de la herramienta.",
                      "lineas": 1, "caracteres": 0, "raro": False}]


def pedir_permiso(cuerpo):
    pid = uuid.uuid4().hex
    with _cerrojo:
        e = _ejecuciones.get(cuerpo.get("ejecucion"), {})
        _permisos[pid] = {"id": pid, "ejecucion": cuerpo.get("ejecucion", ""), "proyecto": e.get("proyecto", "?"),
                          "agente": e.get("agente", "?"), "herramienta": a_la_vista(str(cuerpo.get("herramienta", ""))),
                          "detalle": detalle_permiso(cuerpo.get("entrada", {})),
                          "estado": "pendiente", "motivo": "", "vence": time.time() + VIGENCIA,
                          "hora": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    return {"id": pid}


def permisos():
    with _cerrojo:
        caducar_permisos()
        return [p for p in _permisos.values() if p["estado"] == "pendiente"]


def permiso(pid):
    with _cerrojo:
        caducar_permisos()
        return _permisos[pid]


def decidir(pid, estado, motivo=""):
    with _cerrojo:
        caducar_permisos()
        if _permisos[pid]["estado"] == "caducado":
            raise ValueError("permiso caducado: el agente ya dejó de esperar")
        if _permisos[pid]["estado"] == "pendiente":
            _permisos[pid].update(estado=estado, motivo=motivo)
            execution = _ejecuciones.get(_permisos[pid]["ejecucion"])
            if execution and "id" in execution:
                key = "aprobaciones" if estado == "permitido" else "denegaciones"
                execution[key] = (execution.get(key) or 0) + 1
                save_execution(execution)
        return _permisos[pid]


def agentes():
    return {nombre: bool(shutil.which(BINARIO.get(nombre, nombre))) for nombre in AGENTES}


def encargar(p, agente, prompt, sesion=None, pedido=None, workspace=None):
    with _workspace_lock:
        return launch_execution(p, agente, prompt, sesion, pedido, workspace)


def launch_execution(p, agente, prompt, sesion=None, pedido=None, workspace=None):
    if pedido is not None:
        validate_order(pedido)
        agente, prompt = pedido["para"], order_prompt(pedido)
    if agente not in AGENTES:
        raise ValueError(f"agente desconocido: {agente}")
    ruta = shutil.which(BINARIO.get(agente, agente))
    if not ruta:
        raise ValueError(f"{agente} no está instalado o no está en el PATH")
    if not prompt.strip():
        raise ValueError("el prompt está vacío")
    REGISTROS.mkdir(exist_ok=True)
    id_ = time.strftime("%Y%m%d-%H%M%S-") + p["id"] + "-" + uuid.uuid4().hex[:8]
    if workspace is None and sesion is None and agente in ("codex", "claude") and (Path(p["carpeta"]) / ".git").exists():
        main_folder = Path(p["carpeta"]).resolve()
        folder = carpeta_copia(main_folder, id_)
        branch = "panel/" + id_
        run_publish_command(main_folder, ["git", "fetch", "origin", "main"])
        run_publish_command(main_folder, ["git", "worktree", "add", "-b", branch, str(folder), "origin/main"])
        workspace = {"main_folder": str(main_folder), "folder": str(folder), "branch": branch, "id": id_}
        p = {**p, "carpeta": str(folder)}
    # se prepara antes de arrancar el agente: si fallara después, quedaría vivo y sin registrar
    nueva = sesion is None
    entrada = prompt
    timbre = timbre_ccc(p["carpeta"], p["nombre"]) if nueva else ""  # lo ve Dirección en el panel; no entra en el prompt
    hecho = ya_hecho(prompt, p["nombre"]) if nueva and agente == "coordinador" else ""
    if hecho:
        timbre = (timbre + "\n\n" if timbre else "") + hecho
    if nueva and agente == "coordinador":  # el índice va dentro del prompt: el coordinador ve qué existe sin gastar llamadas
        entrada = (COORDINADOR.read_text(encoding="utf-8") + "\n\nÍndice del proyecto:\n" + generar_indice(p["carpeta"])
                   + "\n" + (hecho + "\n" if hecho else "") + "Petición:\n" + prompt)
    registro = REGISTROS / f"{id_}.log"
    salida = registro.open("wb")
    entorno = {**os.environ, "CCC_EJECUCION": id_, "CCC_PANEL": f"http://127.0.0.1:{PUERTO}"}
    if nueva and agente in ("claude", "coordinador"):
        sesion = str(uuid.uuid4())  # Claude acepta el id que le demos; Codex lo imprime en su cabecera
    proceso = subprocess.Popen(AGENTES[agente](ruta, ajustes_hook(registro), sesion, nueva), cwd=p["carpeta"], env=entorno,
                               stdin=subprocess.PIPE, stdout=salida, stderr=subprocess.STDOUT)
    proceso.stdin.write(entrada.encode("utf-8"))
    proceso.stdin.close()
    with _cerrojo:
        _ejecuciones[id_] = {"id": id_, "proyecto": p["nombre"], "agente": agente, "prompt": prompt,
                             "timbre": timbre,
                             "inicio": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                             "registro": registro, "proceso": proceso, "archivo": salida, "p": p, "sesion": sesion,
                             "workspace": workspace,
                             "pedido": pedido, "presupuesto_tokens": pedido["presupuesto_tokens"] if pedido else None,
                             "mision": id_, "padre": None}
        _ejecuciones[id_]["estado"] = "en curso"
        save_execution(_ejecuciones[id_])
    monitor = threading.Thread(target=monitor_execution, args=(_ejecuciones[id_],), daemon=True)
    _ejecuciones[id_]["monitor"] = monitor
    monitor.start()
    return {"id": id_}


def estado(e):
    if "id" in e and not e.get("cerrada"):
        refresh_execution(e)
        save_execution(e)
    elif "id" in e:
        over = e.get("presupuesto_tokens") is not None and e.get("tokens") is not None and e["tokens"] > e["presupuesto_tokens"]
        if e.get("sobre_presupuesto") != over:
            e["sobre_presupuesto"] = over
            save_execution(e)
    if "proceso" not in e:
        e["cerrada"] = True
        return e["estado"]
    codigo = e["proceso"].poll()
    if codigo is not None and not e["archivo"].closed:
        e["archivo"].close()
        e["fin"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    current = "en curso" if codigo is None or e.get("stopping") else "parado" if e.get("stopped") else "terminado" if codigo == 0 else f"error ({codigo})"
    if e.get("estado") != current:
        e["estado"] = current
        save_execution(e)
    e["cerrada"] = current != "en curso"
    return current


def ejecuciones():
    with _cerrojo:
        records = sorted(_ejecuciones.values(), key=lambda e: e["inicio"], reverse=True)
        rows = [{k: e.get(k) for k in ("id", "proyecto", "agente", "inicio", "mision", "modelo", "fin")} | {"estado": estado(e),
                **{k: e.get(k) for k in ("tokens", "tokens_cache", "coste_usd", "sobre_presupuesto")}} for e in records]
        totals = daily_totals(records)
        missions = mission_totals(records)
        for row, execution in zip(rows, records):
            row["total_dia"] = totals[(execution["p"]["id"], execution["inicio"][:10])]
            row["total_mision"] = missions[execution.get("mision") or execution["id"]]
            # Pedido preparado que nadie ha abierto como Sala ni rechazado: espera a Dirección
            row["pedido_por_decidir"] = bool(execution.get("pedido") and execution["agente"] == "coordinador"
                                             and row["estado"] == "terminado" and not execution.get("pedido_rechazado")
                                             and not room_for_execution(execution["id"]))
        return rows


def sesion_de(e):
    if not e["sesion"]:
        with e["registro"].open("rb") as log:
            m = re.search(rb"^session id: (\S+)", log.read(4000), re.M)
        e["sesion"] = m and m.group(1).decode()
        if e["sesion"]:
            save_execution(e)
    return e["sesion"]


def ejecucion(id_):
    e = _ejecuciones[id_]
    with e["registro"].open("rb") as log:
        size = log.seek(0, os.SEEK_END)
        log.seek(0)
        truncated = size > 208_000
        if truncated:
            head = log.read(8000).decode("utf-8", errors="replace")
            log.seek(size - 200_000)
            texto = head + "\n\n[... registro recortado ...]\n\n" + log.read(200_000).decode("utf-8", errors="replace")
        else:
            texto = log.read(size).decode("utf-8", errors="replace")
    sesion = sesion_de(e)
    current = estado(e)
    return {"id": id_, "proyecto": e["proyecto"], "proyecto_id": e["p"]["id"], "agente": e["agente"], "prompt": e["prompt"],
            "inicio": e["inicio"], "estado": current, "salida": texto, "salida_recortada": truncated, "sesion": sesion,
            **{key: e.get(key) for key in ("fin", "modelo", "mision", "padre", "pedido", "pedido_error", "pedido_rechazado", "tokens", "tokens_cache", "uso", "coste_usd", "presupuesto_tokens", "sobre_presupuesto", "workspace", "descartada", "timbre")},
            "total_mision": mission_totals([x for x in _ejecuciones.values() if "id" in x]).get(e.get("mision") or id_),
            "evaluacion": (_ejecuciones.get(e.get("mision") or id_) or {}).get("evaluacion"),
            "sala": (room_for_execution(id_) or {}).get("id"),
            "pr_url": e.get("pr_url") or created_pr(e["registro"].read_text(encoding="utf-8", errors="replace")),
            "abrir": sesion and f'cd "{e["p"]["carpeta"]}"; ' + ABRIR[e["agente"]].format(sesion)}


def created_pr(output):
    """Accept only a URL in a successful Codex command result, never prose."""
    for block in re.split(r"(?m)^exec\r?$", output)[1:]:
        block = re.split(r"(?m)^(?:codex|user|tokens used|apply patch)\r?$", block)[0]
        match = re.search(r"(?m)^([^\r\n]+?)(?:\r?\n\s*| in [^\r\n]*? )succeeded in [^\r\n]*\r?\n([\s\S]*)", block)
        if not match:
            continue
        command = match[1].strip()
        wrapper = re.match(r'^.*(?:powershell|pwsh)(?:\.exe)?"?\s+-Command\s+"(.*)"$', command, re.I)
        if wrapper:
            command = wrapper[1]
        if command.startswith('"gh ') and command.endswith('"'):
            command = command[1:-1]
        if not re.match(r"^gh(?:\.exe)?\s+pr\s+create(?:\s|$)", command):
            continue
        # A shell chain's exit status cannot establish which command printed the URL.
        unquoted = re.sub(r'''"(?:`.|[^"`])*"|'(?:''|[^'])*' ''', "", command, flags=re.X)
        if re.search(r"[;&|\r\n`<>]", unquoted):
            continue
        urls = re.findall(r"(?m)^https://github\.com/[\w.-]+/[\w.-]+/pull/\d+\s*$", match[2])
        if urls:
            return urls[-1].strip()
    return None


def execution_output(id_):
    """Read the complete agent log only when requested."""
    return {"salida": _ejecuciones[id_]["registro"].read_bytes().decode("utf-8", errors="replace")}


def run_publish_command(folder, command, allowed=(0,)):
    """Run as the panel user, without a shell, and preserve command diagnostics."""
    label = subprocess.list2cmdline(command)
    try:
        result = subprocess.run(command, cwd=folder, capture_output=True, encoding="utf-8", errors="replace",
                                env={**os.environ, "GIT_LITERAL_PATHSPECS": "1"})
    except OSError as exc:
        raise ValueError(f"Falló {label}\n{exc}") from exc
    if result.returncode not in allowed:
        raise ValueError(f"Falló {label} (código {result.returncode})\n{result.stdout}{result.stderr}")
    return result


def unpublished_changes(id_):
    execution = _ejecuciones[id_]
    workspace = execution_workspace(execution)
    folder = execution["p"]["carpeta"]
    raw = run_publish_command(folder, ["git", "status", "--short", "--untracked-files=all", "-z"]).stdout
    entries = iter(raw.rstrip("\0").split("\0") if raw else [])
    files = []
    for entry in entries:
        files.append(entry[3:])
        if "R" in entry[:2] or "C" in entry[:2]:
            files.append(next(entries))
    display = run_publish_command(folder, ["git", "status", "--short", "--untracked-files=all"]).stdout
    return {"status": display, "files": list(dict.fromkeys(files)), "snapshot": raw,
            "branch": workspace["branch"]}


_publish_lock = _workspace_lock


def execution_workspace(execution):
    """Validate ownership and block writes while any turn in this workspace runs."""
    workspace = execution.get("workspace")
    if not workspace or execution.get("descartada"):
        raise ValueError("esta ejecución no tiene una carpeta de encargo disponible")
    main_folder = Path(workspace["main_folder"]).resolve()
    folder = Path(workspace["folder"]).resolve()
    expected = (carpeta_copia(main_folder, workspace["id"]),
                main_folder.parent / (main_folder.name + ".wt") / workspace["id"])  # .wt: copias anteriores al 6-dic
    if (folder not in expected or Path(execution["p"]["carpeta"]).resolve() != folder
            or workspace["branch"] != "panel/" + workspace["id"]):
        raise ValueError("carpeta o rama del encargo inválida")
    for other in _ejecuciones.values():
        if other.get("p", {}).get("carpeta") == execution["p"]["carpeta"] and estado(other) == "en curso":
            raise ValueError("espera a que termine: una carpeta, un escritor a la vez")
    return workspace


def discard_execution(id_):
    """Remove only the owned worktree and local branch, never the remote branch."""
    with _workspace_lock:
        execution = _ejecuciones[id_]
        workspace = execution_workspace(execution)
        if Path(workspace["folder"]).exists():
            run_publish_command(workspace["main_folder"],
                                ["git", "worktree", "remove", "--force", workspace["folder"]])
        run_publish_command(workspace["main_folder"], ["git", "branch", "-D", workspace["branch"]])
        for other in _ejecuciones.values():
            if other.get("workspace") == workspace:
                other["descartada"] = True
                save_execution(other)
        return {"descartada": True}


def publish_execution(id_, branch, title, snapshot):
    """Publish only the confirmed paths; stop on failure without undoing completed steps."""
    room = room_for_execution(id_)
    if room and (room["estado"] != "cumple" or room["parado"] or id_ != room["ejecuciones"]["B"][-1]):
        raise ValueError("Solo se publica la última entrega con cumple=true desde la Sala")
    with _publish_lock:
        changes = unpublished_changes(id_)
        if not changes["files"]:
            raise ValueError("git status --short: no hay cambios sin publicar")
        if changes["snapshot"] != snapshot:
            raise ValueError("La lista de cambios ha cambiado; recarga y confirma los archivos de nuevo")
        execution = _ejecuciones[id_]
        workspace = execution_workspace(execution)
        folder = workspace["folder"]
        if branch != workspace["branch"]:
            raise ValueError("usa la rama existente del encargo")
        current = run_publish_command(folder, ["git", "branch", "--show-current"]).stdout.strip()
        if current != branch:
            raise ValueError("la carpeta ya no está en la rama del encargo")
        if not title.strip():
            raise ValueError("git commit: el título está vacío")
        run_publish_command(folder, ["git", "check-ref-format", "--branch", branch])
        if not shutil.which("gh"):
            raise ValueError("Falló gh pr create: gh no está instalado o no está en el PATH")
        indexed = set(run_publish_command(folder, ["git", "ls-files", "-z"]).stdout.rstrip("\0").split("\0"))
        add_paths = [path for path in changes["files"] if path in indexed or (Path(folder) / path).exists()]
        if add_paths:
            run_publish_command(folder, ["git", "add", "--", *add_paths])
        run_publish_command(folder, ["git", "commit", "-m", title, "--", *changes["files"]])
        run_publish_command(folder, ["git", "push", "-u", "origin", branch])
        result = run_publish_command(folder, ["gh", "pr", "create", "--head", branch, "--base", "main",
                                              "--title", title, "--body", "Publicado desde el panel de CCC."])
        urls = re.findall(r"https://[^\s]+/pull/\d+", result.stdout)
        if not urls:
            raise ValueError(f"gh pr create no devolvió la URL del PR\n{result.stdout}{result.stderr}")
        with _cerrojo:
            _ejecuciones[id_]["pr_url"] = urls[-1]
            save_execution(_ejecuciones[id_])
        return {"url": urls[-1]}


def continuar(id_, prompt):
    if room_for_execution(id_):
        raise ValueError("Continúa este pedido desde la Sala")
    with _workspace_lock:
        return continue_execution(id_, prompt)


def continue_execution(id_, prompt):
    e = _ejecuciones[id_]
    if e.get("descartada"):
        raise ValueError("la carpeta del encargo se ha descartado")
    if e.get("workspace"):
        execution_workspace(e)
    elif any(other.get("sesion") == e.get("sesion") and other.get("agente") == e.get("agente")
             and estado(other) == "en curso" for other in _ejecuciones.values()):
        raise ValueError("espera a que termine: una sesión, un escritor a la vez")
    if estado(e) == "en curso":
        raise ValueError("espera a que termine: una sesión, un escritor a la vez")
    if not sesion_de(e):
        raise ValueError("esta ejecución no tiene sesión que continuar")
    result = encargar(e["p"], e["agente"], prompt, e["sesion"], workspace=e.get("workspace"))
    child = _ejecuciones[result["id"]]
    child.update(pedido=e.get("pedido"), presupuesto_tokens=e.get("presupuesto_tokens"), padre=id_, mision=e.get("mision") or id_)
    save_execution(child)
    return result


def evaluate(id_, body):
    """Store the mission evaluation on its root execution. v1: local human evaluator only."""
    import getpass
    root = _ejecuciones[_ejecuciones[id_].get("mision") or id_]
    weights = RUBRICS[CURRENT_RUBRIC]
    scores = body.get("puntuaciones") or {}
    if set(scores) - set(weights) or any(v is not None and not (type(v) is int and 0 <= v <= 100) for v in scores.values()):
        raise ValueError("puntuaciones: enteros 0-100 o vacío, solo dimensiones de " + CURRENT_RUBRIC)
    checks = body.get("cumplimiento") or {}
    if set(checks) - set(COMPLIANCE) or any(v not in ("cumple", "incumple", None) for v in checks.values()):
        raise ValueError("cumplimiento: cumple, incumple o vacío")
    criteria = body.get("criterios") or []
    if not all(isinstance(c, dict) and isinstance(c.get("texto"), str) and c["texto"].strip()
               and c.get("resultado") in ("cumple", "incumple", "pendiente") and isinstance(c.get("evidencia", ""), str)
               for c in criteria):
        raise ValueError("criterios: texto, resultado (cumple/incumple/pendiente) y evidencia")
    accepted = body.get("aceptada")
    if accepted not in (True, False, None):
        raise ValueError("aceptada: sí, no o vacío")
    evaluation = {"rubrica": CURRENT_RUBRIC, "puntuaciones": {k: scores.get(k) for k in weights},
                  "cumplimiento": {k: checks.get(k) for k in COMPLIANCE},
                  "criterios": [{"texto": c["texto"].strip(), "resultado": c["resultado"], "evidencia": c.get("evidencia", "")} for c in criteria],
                  "metodo": "manual", "evaluador": getpass.getuser(),
                  "fecha": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if accepted:
        status = mission_totals([e for e in _ejecuciones.values() if "id" in e and (e.get("mision") or e["id"]) == root["id"]])
        if compliance_status(evaluation, status[root["id"]]["presupuesto"]) != "conforme":
            raise ValueError("No se puede aceptar: hay incumplimientos o controles pendientes")
        if not quality_score(evaluation)["completa"]:
            raise ValueError("No se puede aceptar: la evaluación de calidad está incompleta")
    evaluation["aceptada"] = accepted
    root["evaluacion"] = evaluation
    save_execution(root)
    return evaluation


def reject_order(id_):
    execution = _ejecuciones[id_]
    execution["pedido_rechazado"] = True
    save_execution(execution)
    return {"rechazado": True}


def parar(id_):
    execution = _ejecuciones[id_]
    if estado(execution) != "en curso":
        return {"estado": estado(execution)}
    process = execution["proceso"]
    execution["stopping"] = True
    try:
        if os.name == "nt":
            stop_windows_tree(process.pid)
        else:
            process.kill()
        process.wait(timeout=20)
        execution["stopped"] = True
    finally:
        execution["stopping"] = False
    with _cerrojo:
        return {"estado": estado(execution)}


def stop_windows_tree(pid):
    """Keep handles to the whole tree and wait for termination after taskkill."""
    import ctypes
    from ctypes import wintypes

    class ProcessEntry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD),
                    ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("parent", wintypes.DWORD), ("priority", wintypes.LONG),
                    ("flags", wintypes.DWORD), ("exe", wintypes.WCHAR * 260)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    parents = {}
    entry = ProcessEntry()
    entry.size = ctypes.sizeof(entry)
    try:
        available = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while available:
            parents[entry.pid] = entry.parent
            available = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    tree = {pid}
    while True:
        expanded = tree | {child for child, parent in parents.items() if parent in tree}
        if expanded == tree:
            break
        tree = expanded
    handles = []
    try:
        for child in tree:
            handle = kernel.OpenProcess(0x100000, False, child)
            if handle:
                handles.append(handle)
            elif ctypes.get_last_error() != 87:  # The process may already have exited.
                raise ctypes.WinError(ctypes.get_last_error())
        result = subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, text=True)
        if result.returncode:
            raise ValueError(f"taskkill: {result.stdout}{result.stderr}")
        for handle in handles:
            if kernel.WaitForSingleObject(handle, 20_000) != 0:
                raise ValueError("El árbol de procesos todavía no ha terminado")
    finally:
        for handle in handles:
            kernel.CloseHandle(handle)


GET = {"check": check, "tablero": tablero, "prs": prs, "actions": actions}
PUERTO_REACT = 5173  # la app React (Vite) reenvía /api conservando su propio Origin
REACT = AQUI / "frontend/dist"  # app compilada por panel.bat
# Lista propia: el registro de Windows puede asignar a .js un tipo que el navegador rechaza
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png"}

SIN_COMPILAR = """<!doctype html><html lang="es"><meta charset="utf-8"><title>CCC</title><body style="font:18px/1.5 system-ui;margin:10vh auto;max-width:36em;padding:0 16px">
<h1>Falta preparar la pantalla</h1><p>El motor funciona, pero la app no está compilada. Cierra el panel y vuelve a abrir <b>panel.bat</b>.</p>
<p>Si sigue igual, comprueba que Node.js está instalado y ejecuta en la carpeta del repo:</p>
<pre>npm --prefix taller/panel/frontend ci\nnpm --prefix taller/panel/frontend run build</pre></body></html>"""


def archivo_react(ruta):
    """Archivo compilado que corresponde a la ruta, nunca fuera de dist."""
    # Se busca entre los archivos que hay: con texto del cliente, Windows podría abrir una ruta de red (\\equipo\x)
    for archivo in REACT.rglob("*"):
        if (archivo.relative_to(REACT).as_posix() == ruta and archivo.suffix in TIPOS and archivo.is_file()
                and archivo.resolve().is_relative_to(REACT.resolve())):
            return archivo
    return None


class Panel(BaseHTTPRequestHandler):
    def responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8", errors="backslashreplace")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")  # ninguna web puede incrustar el panel y engañar un clic
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(datos)

    def atender(self, accion):
        try:
            self.responder(200, accion())
        except Exception as exc:  # el error llega a la página en vez de tumbar el servidor
            self.responder(500, {"error": str(exc)})

    def es_del_panel(self):
        """Host frena el DNS rebinding; Origin, las peticiones de otras webs. El hook de permisos no envía Origin."""
        def locales(*puertos):
            return {f"{nombre}:{puerto}" for nombre in ("127.0.0.1", "localhost") for puerto in puertos}
        puerto = self.server.server_port
        origen = self.headers.get("Origin")
        if self.headers.get("X-Forwarded-Host") is not None:  # Serve HTTP/HTTPS siempre lo añade, diga lo que diga Host
            return self.es_el_dueno(origen)
        return self.headers.get("Host") in locales(puerto) and (
            origen is None or origen in {f"http://{x}" for x in locales(puerto, PUERTO_REACT)})

    def es_el_dueno(self, origen):
        """Desde fuera: solo tu cuenta de Tailscale, por su dirección, para consultar y decidir permisos."""
        try:
            acceso = json.loads(ACCESO.read_text(encoding="utf-8-sig"))
            direccion, usuario = acceso["direccion"].strip().lower(), acceso["usuario"].strip().lower()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return False
        partes = self.partes()
        permitido = self.command == "GET" or (
            len(partes) == 4 and partes[:2] == ["api", "permisos"] and partes[3] in ("permitir", "denegar"))
        return bool(direccion and usuario and permitido
                    and self.headers.get("Host", "").lower() == direccion
                    and self.headers.get("Tailscale-User-Login", "").lower() == usuario
                    and (origen is None or origen == f"https://{direccion}"))

    def rechazar(self):
        self.responder(403, {"error": "petición rechazada: no viene del panel, o esa acción solo se puede hacer en el PC"})

    def partes(self):
        return [unquote(x) for x in urlparse(self.path).path.strip("/").split("/")]

    def do_GET(self):
        if not self.es_del_panel():
            return self.rechazar()
        partes = self.partes()
        if partes == ["api", "pedidos"]:
            return self.atender(lambda: list(_rooms.values()))
        if len(partes) == 3 and partes[:2] == ["api", "pedidos"]:
            return self.atender(lambda: _rooms[partes[2]])
        fijas = {"proyectos": lista, "departamentos": departamentos, "piezas": piezas, "ocultos": ocultos_lista,
                 "agentes": agentes, "ejecuciones": ejecuciones, "permisos": permisos}
        if len(partes) == 2 and partes[0] == "api" and partes[1] in fijas:
            return self.atender(fijas[partes[1]])
        if len(partes) == 3 and partes[:2] == ["api", "permisos"]:
            return self.atender(lambda: permiso(partes[2]))
        if len(partes) == 3 and partes[:2] == ["api", "ejecuciones"]:
            return self.atender(lambda: ejecucion(partes[2]))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "output":
            return self.atender(lambda: execution_output(partes[2]))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "changes":
            return self.atender(lambda: unpublished_changes(partes[2]))
        if len(partes) == 4 and partes[:2] == ["api", "p"] and partes[3] in GET:
            return self.atender(lambda: GET[partes[3]](proyectos()[partes[2]]))
        archivo = archivo_react("/".join(partes) or "index.html")
        if archivo:
            return self.responder(200, archivo.read_bytes(), TIPOS[archivo.suffix])
        if partes == [""]:
            return self.responder(503, SIN_COMPILAR.encode("utf-8"), TIPOS[".html"])
        self.responder(404, {"error": "no existe"})

    def do_POST(self):
        largo = self.headers.get("Content-Length", "0")
        if not (largo.isascii() and largo.isdigit() and int(largo) <= CUERPO_MAXIMO):
            return self.responder(413, {"error": "petición demasiado grande o sin tamaño válido"})
        datos = self.rfile.read(int(largo))
        if not self.es_del_panel():
            return self.rechazar()
        partes = self.partes()
        cuerpo = json.loads(datos or b"{}")
        if partes == ["api", "pedidos"]:
            return self.atender(lambda: create_room(cuerpo["coordinador"], cuerpo["pedido"]))
        if len(partes) == 4 and partes[:2] == ["api", "pedidos"]:
            return self.atender(lambda: room_action(partes[2], partes[3], cuerpo))
        if len(partes) == 4 and partes[:2] == ["api", "p"] and partes[3] == "proponer":
            return self.atender(lambda: proponer(proyectos()[partes[2]], cuerpo["cambios"]))
        if len(partes) == 5 and partes[:2] == ["api", "p"] and partes[3] == "fusionar":
            return self.atender(lambda: fusionar(proyectos()[partes[2]], partes[4]))
        if len(partes) == 4 and partes[:2] == ["api", "p"] and partes[3] == "encargar":
            return self.atender(lambda: encargar(proyectos()[partes[2]], cuerpo.get("agente"), cuerpo.get("prompt", ""), pedido=cuerpo.get("pedido")))
        if partes == ["api", "permisos"]:
            return self.atender(lambda: pedir_permiso(cuerpo))
        if len(partes) == 4 and partes[:2] == ["api", "permisos"] and partes[3] in ("permitir", "denegar"):
            return self.atender(lambda: decidir(partes[2], "permitido" if partes[3] == "permitir" else "denegado",
                                                cuerpo.get("motivo", "")))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "continuar":
            return self.atender(lambda: continuar(partes[2], cuerpo.get("prompt", "")))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "evaluar":
            return self.atender(lambda: evaluate(partes[2], cuerpo))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "rechazar":
            return self.atender(lambda: reject_order(partes[2]))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "descartar":
            return self.atender(lambda: execution_action(partes[2], "descartar", cuerpo))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "publish":
            return self.atender(lambda: execution_action(partes[2], "publicar", cuerpo))
        if len(partes) == 4 and partes[:2] == ["api", "ejecuciones"] and partes[3] == "parar":
            return self.atender(lambda: execution_action(partes[2], "parar", cuerpo))
        if len(partes) == 3 and partes[0] == "api" and partes[1] in ("ocultar", "mostrar"):
            return self.atender(lambda: ocultar(partes[2], partes[1] == "mostrar"))
        self.responder(404, {"error": "no existe"})


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # en Windows permitiría dos paneles en el mismo puerto


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("[STOP] Falta GITHUB_TOKEN (token con acceso a tus repos)")
    if not CARPETA.is_dir():
        sys.exit(f"[STOP] No existe la carpeta de proyectos: {CARPETA} (cámbiala con CCC_PROYECTOS)")
    try:
        servidor = Servidor(("127.0.0.1", PUERTO), Panel)
    except OSError as exc:
        sys.exit(f"[STOP] No se puede usar el puerto {PUERTO}: {exc}. ¿Hay otro panel abierto?")
    # Después de reservar el puerto: un segundo panel no debe marcar como interrumpidas las ejecuciones del primero
    load_executions()
    load_rooms()
    threading.Thread(target=room_worker, daemon=True).start()
    print(f"[OK] Panel en http://127.0.0.1:{PUERTO} · proyectos de {CARPETA}")
    servidor.serve_forever()
