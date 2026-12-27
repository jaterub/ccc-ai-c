"""Hook PermissionRequest de Claude Code: lleva la pregunta de permiso al panel y espera tu decisión.

El panel lo instala solo en los encargos que lanza (con --settings); no añade permisos: solo decide quién responde.
Si no hay respuesta en ESPERA segundos, deniega.
"""
import json
import os
import sys
import time
from urllib.request import Request, urlopen

PANEL = os.environ.get("CCC_PANEL", "http://127.0.0.1:8765")
ESPERA = 540  # por debajo del timeout del hook (600 s)


def llamar(metodo, ruta, cuerpo=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    req = Request(PANEL + ruta, data=datos, method=metodo, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def respuesta(estado, motivo=""):
    decision = {"behavior": "allow"} if estado == "permitido" else {"behavior": "deny", "message": motivo or "Denegado desde el panel"}
    return {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": decision}}


def main():
    peticion = json.loads(sys.stdin.buffer.read() or b"{}")
    try:
        pid = llamar("POST", "/api/permisos", {"ejecucion": os.environ.get("CCC_EJECUCION", ""),
                                                "herramienta": peticion.get("tool_name", ""),
                                                "entrada": peticion.get("tool_input", {})})["id"]
        limite = time.time() + ESPERA
        while time.time() < limite:
            p = llamar("GET", f"/api/permisos/{pid}")
            if p["estado"] != "pendiente":
                print(json.dumps(respuesta(p["estado"], p.get("motivo", ""))))
                return
            time.sleep(1)
        print(json.dumps(respuesta("denegado", "Sin respuesta en el panel a tiempo")))
    except Exception as exc:  # sin panel no hay quien apruebe: se deniega
        print(json.dumps(respuesta("denegado", f"Panel no disponible: {exc}")))


if __name__ == "__main__":
    main()
