# -*- coding: utf-8 -*-
"""Verifica el scoring especifico de X."""
import sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0,'.')
import radar057 as R

ahora = datetime.now(timezone.utc)

def mk(titulo, fuente, origen, h=1, **kw):
    return dict(titulo=titulo, url=titulo[:12], fuente=fuente,
                fecha=ahora-timedelta(hours=h), origen=origen, **kw)

# CASO A: tema SOLO en X (rumor suelto) -> debe penalizarse
solo_x = [
    mk("Polémica con streamer paisa en Medellín ahora mismo","X · @user1","x"),
    mk("Streamer paisa polémica Medellín que pasó","X · @user2","x"),
]
# CASO B: mismo peso de tema pero confirmado en noticias + X -> debe subir
cruzado = [
    mk("Polémica con tatuador paisa en Medellín ahora mismo","El Colombiano","noticias"),
    mk("Tatuador paisa polémica Medellín que pasó","X · @user2","x"),
]

ra = R.analizar(solo_x, umbral_social=0)
rb = R.analizar(cruzado, umbral_social=0)

print(f"Solo X    : total={ra[0]['total']:6.1f}  viral={ra[0]['viralidad']:5.1f}  origenes={ra[0]['origenes']}")
print(f"Cruzado   : total={rb[0]['total']:6.1f}  viral={rb[0]['viralidad']:5.1f}  origenes={rb[0]['origenes']}")

assert rb[0]['total'] > ra[0]['total'], "el cruce de fuentes deberia rankear mas alto que solo-X"
print("\nOK: tema confirmado en noticias+X supera al rumor solo-en-X")

# CASO C: un tema solo-X no debe superar a uno multi-medio
multi = [
    mk("Cantante colombiano genera controversia nacional","El Tiempo","noticias"),
    mk("Controversia nacional por cantante colombiano","Semana","noticias"),
    mk("El cantante colombiano y la controversia nacional","Pulzo","noticias"),
]
rc = R.analizar(multi, umbral_social=0)
print(f"3 medios  : total={rc[0]['total']:6.1f}  fuentes={len(rc[0]['fuentes'])}")
assert rc[0]['total'] > ra[0]['total'], "3 medios deberia superar 2 tuits"
print("OK: cobertura multi-medio supera al ruido de X")

# CASO D: origen 'x' aparece en el HTML sin romper
stats={"total":4,"grupos":len(ra),"ventana":12}
R.generar_html(ra, stats, "t.html")
html=open("t.html").read()
assert "x" in html.lower()
print("OK: HTML renderiza origen X")

import os; os.remove("t.html")
print("\nTodas las pruebas de X pasaron")
