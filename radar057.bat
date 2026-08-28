@echo off
REM ── RADAR 057 ─────────────────────────────────────────────
REM Ejecuta el radar y abre el reporte en el navegador.
REM Editá la ruta de abajo si moviste la carpeta.

cd /d "%~dp0"

REM Si tenés API key de YouTube, descomentá y pegala:
REM set YT_API_KEY=TU_KEY_AQUI

python radar057.py --horas 12 --solo-video

REM Abre el reporte automáticamente
if exist radar057.html start "" "radar057.html"
