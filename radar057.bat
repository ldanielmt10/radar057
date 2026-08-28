@echo off
REM ---- RADAR 057 --------------------------------------------
REM Ejecuta el radar y abre el reporte en el navegador.
REM Este archivo DEBE guardarse con finales de linea CRLF.

chcp 65001 >nul
cd /d "%~dp0"

REM Si tenes API key de YouTube, descomenta la linea de abajo
REM y pega la clave. Alternativa mas segura: dejarla como
REM variable de entorno de usuario con el nombre YT_API_KEY.
REM set YT_API_KEY=TU_KEY_AQUI

python radar057.py --horas 12 --solo-video
if errorlevel 1 (
    echo.
    echo El radar termino con error. Revisa el mensaje de arriba.
    pause
    exit /b 1
)

REM Abre el reporte automaticamente
if exist radar057.html start "" "radar057.html"
