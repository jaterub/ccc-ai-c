---
titulo: PowerShell 5 escribe UTF-8 con BOM y rompe JSON, hooks y scripts
proyecto: CCC
departamento: "05"
etiquetas: [windows, powershell, encoding, bom, json, hooks]
fecha: 2026-12-06
revisar: 2027-03-06
---
# PowerShell 5 escribe UTF-8 con BOM y rompe JSON, hooks y scripts

**Qué pasó:** `json.loads` falló con «Unexpected UTF-8 BOM» al leer `.claude/settings.json` de un proyecto. El archivo se había guardado antes con `Set-Content -Encoding utf8` desde Windows PowerShell 5.1. El error se repite a diario porque cada escritura desde PowerShell 5 vuelve a poner el BOM.

**Qué aprendimos:**
- En Windows PowerShell 5.1, `-Encoding utf8` = UTF-8 **con** BOM (3 bytes `EF BB BF` al inicio). No hay forma de pedir «sin BOM» con `Set-Content`/`Out-File`.
- En PowerShell 7 (`pwsh`), `utf8` = **sin** BOM por defecto.
- El BOM rompe: `json.loads` de Python, el shebang de hooks de git (`#!/bin/sh`), y algunos parsers de YAML/CSV.

**Qué hacer la próxima vez:**
- Terminal por defecto: PowerShell 7 (`pwsh`), no Windows PowerShell 5.1. Comprobar con `$PSVersionTable.PSVersion` (debe empezar por 7).
- Si hay que usar 5.1: escribir con `[IO.File]::WriteAllText(ruta, texto, (New-Object Text.UTF8Encoding $false))`, o escribir desde Python.
- Al leer archivos que pueden venir de Windows: Python con `encoding="utf-8-sig"` (acepta con y sin BOM).
- Detectar BOM: `Format-Hex archivo | Select-Object -First 1` (si empieza por `EF BB BF`, lo tiene).
- Desde Python en Windows, escribir siempre con `newline="\n"`; si no, convierte a CRLF y el diff reescribe el archivo entero (visto el 6-dic en `panel.py` e `inventario.json`).
