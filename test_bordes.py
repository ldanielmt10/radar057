# -*- coding: utf-8 -*-
"""Casos límite: entradas vacías, títulos raros, fechas malas."""
import sys
from datetime import datetime, timezone
sys.path.insert(0,'.')
import radar057 as R

# 1. Lista vacía
assert R.analizar([]) == [], "falla con lista vacía"
print("OK: lista vacía")

# 2. Títulos que quedan sin tokens tras filtrar stopwords
raros = [
    {"titulo":"de la y el en","url":"a","fuente":"X","fecha":datetime.now(timezone.utc),"origen":"noticias"},
    {"titulo":"???","url":"b","fuente":"Y","fecha":datetime.now(timezone.utc),"origen":"noticias"},
    {"titulo":"","url":"c","fuente":"Z","fecha":datetime.now(timezone.utc),"origen":"noticias"},
]
r = R.analizar(raros)
print(f"OK: titulos sin tokens -> {len(r)} grupos (esperado 0)")
assert len(r) == 0

# 3. Emojis y caracteres especiales
emoji = [{"titulo":"🔥 Polémica en Medellín 🔥 streamer responde","url":"e","fuente":"M","fecha":datetime.now(timezone.utc),"origen":"noticias"}]
r = R.analizar(emoji)
assert len(r) == 1 and r[0]["potencial"] > 0
print(f"OK: emojis -> potencial={r[0]['potencial']}")

# 4. HTML generado con lista vacía no debe romper
stats = {"total":0,"grupos":0,"ventana":12}
R.generar_html([], stats, "test_vacio.html")
print("OK: HTML con cero resultados")

# 5. Consola con lista vacía
R.imprimir_consola([], stats)
print("OK: consola con cero resultados")

# 6. Normalización de tildes
assert R.normalizar("Medellín Polémica") == "medellin polemica"
print("OK: normalizacion de tildes")

# 7. Ruido
assert R.es_ruido("Horóscopo de hoy") is True
assert R.es_ruido("Polémica en Medellín") is False
print("OK: filtro de ruido")

print("\nTodos los casos limite pasaron")
