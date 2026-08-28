# -*- coding: utf-8 -*-
"""Prueba la lógica de agrupación, puntuación y HTML sin red."""
import sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, '.')
import radar057 as R

ahora = datetime.now(timezone.utc)

# Simulo: una historia cubierta por 4 medios (debería agruparse y rankear alto),
# una polémica de creador, algo de reddit, y ruido que debe filtrarse.
fake = [
    {"titulo":"Polémica por declaraciones de reconocido streamer paisa en Medellín","url":"u1","fuente":"El Colombiano","fecha":ahora-timedelta(hours=1),"origen":"noticias"},
    {"titulo":"Streamer paisa genera polémica con declaraciones en Medellín","url":"u2","fuente":"Minuto30","fecha":ahora-timedelta(hours=2),"origen":"noticias"},
    {"titulo":"Las declaraciones del streamer paisa que causaron polémica en Medellín","url":"u3","fuente":"Pulzo","fecha":ahora-timedelta(hours=2),"origen":"noticias"},
    {"titulo":"Medellín: streamer en el ojo del huracán por polémica declaraciones","url":"u4","fuente":"Semana","fecha":ahora-timedelta(hours=3),"origen":"noticias"},
    {"titulo":"Reacciones al streamer paisa y su polémica","url":"u5","fuente":"r/Colombia","fecha":ahora-timedelta(hours=1),"origen":"reddit","upvotes":1200,"comentarios":340},
    {"titulo":"Tatuador de Medellín regala tatuajes a personas en situación de calle","url":"u6","fuente":"El Tiempo","fecha":ahora-timedelta(hours=4),"origen":"noticias"},
    {"titulo":"Nuevo puente vehicular en Antioquia entra en operación","url":"u7","fuente":"El Colombiano","fecha":ahora-timedelta(hours=6),"origen":"noticias"},
    {"titulo":"Resultados chance y loterías de hoy","url":"u8","fuente":"Pulzo","fecha":ahora-timedelta(hours=1),"origen":"noticias"},
    {"titulo":"Cantante colombiano rompe récord viral en redes sociales","url":"u9","fuente":"YouTube","fecha":ahora-timedelta(hours=5),"origen":"youtube","vistas":2400000,"likes":180000,"comentarios":9500},
]

# Filtro de ruido
limpio = [i for i in fake if not R.es_ruido(i["titulo"])]
print(f"Ruido filtrado: {len(fake)} -> {len(limpio)} items")
assert len(limpio) == 8, "el filtro de ruido falló"

ranking = R.analizar(limpio, umbral_social=0)
print(f"Historias agrupadas: {len(ranking)}\n")

for n, t in enumerate(ranking, 1):
    print(f"{n}. [{t['total']:6.1f}] {t['titulo'][:60]}")
    print(f"   fuentes={len(t['fuentes'])} notas={t['n_items']} origenes={t['origenes']}")
    print(f"   viral={t['viralidad']:.0f} potencial={t['potencial']:.0f} señales={t['señales'][:4]}")
    print()

# Verificaciones
top = ranking[0]
assert top["n_items"] >= 4, f"la historia repetida no se agrupó (n={top['n_items']})"
assert "reddit" in top["origenes"] and "noticias" in top["origenes"], "no cruzó origenes"
print("OK: la historia cubierta por multiples medios quedo #1")

# HTML
stats = {"total": len(limpio), "grupos": len(ranking), "ventana": 12}
ruta = R.generar_html(ranking, stats, "test_out.html")
import os
size = os.path.getsize(ruta)
print(f"OK: HTML generado ({size} bytes)")
assert size > 3000, "HTML muy pequeño"

# Consola
R.imprimir_consola(ranking, stats, top=5)
print("OK: todas las pruebas pasaron")
