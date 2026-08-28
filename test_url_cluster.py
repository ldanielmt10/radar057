# -*- coding: utf-8 -*-
"""El link social compartido debe agrupar notas con titulares distintos."""
import sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0,'.')
import radar057 as R
ahora = datetime.now(timezone.utc)

MISMO = "https://www.tiktok.com/@tatuadorpaisa/video/7412345678"

def n(titulo, fuente, contenido):
    return {"titulo":titulo,"url":titulo[:18],"fuente":fuente,
            "fecha":ahora-timedelta(hours=1),"origen":"noticias",
            "social":R.analizar_origen_social(titulo,contenido)}

# Titulares MUY distintos, mismo video incrustado
items = [
    n("El video de un tatuador de Medellín que se hizo viral en TikTok","Minuto30",
      f'<p>Se hizo viral en TikTok. <a href="{MISMO}">Ver</a></p>'),
    n("Insólito gesto en una barbería del centro desata revuelo","Pulzo",
      f'<p>Las imágenes circulan en redes. <a href="{MISMO}?lang=es">Original</a></p>'),
    n("Nadie esperaba lo que hizo este hombre en Medellín","Q'Hubo",
      f'<p>El clip no para de circular. <a href="{MISMO}">Acá</a></p>'),
]

sim = R.similitud(R.tokens(items[0]["titulo"]), R.tokens(items[1]["titulo"]))
print(f"Similitud textual entre titulares 1 y 2: {sim:.2f}  (umbral 0.55)")
print("-> por texto NO se agruparian\n")

r = R.analizar(items, umbral_social=0)
print(f"Historias resultantes: {len(r)}")
t = r[0]
print(f"  titulo  : {t['titulo'][:52]}")
print(f"  notas   : {t['n_items']}")
print(f"  fuentes : {sorted(t['fuentes'])}")
print(f"  social  : {t['social']:.1f}  video={t['tiene_video']}")

assert len(r) == 1, f"FALLO: quedaron {len(r)} grupos, esperaba 1"
assert t["n_items"] == 3
print("\nOK: el link compartido agrupo las 3 notas pese a titulares distintos")

# Y no debe agrupar cosas con links DIFERENTES
otros = [
    n("Video viral en Medellín","A", '<p><a href="https://www.tiktok.com/@x/video/111">v</a> se hizo viral</p>'),
    n("Otro hecho distinto en Bogota","B", '<p><a href="https://www.tiktok.com/@y/video/222">v</a> se hizo viral</p>'),
]
r2 = R.analizar(otros, umbral_social=0)
assert len(r2) == 2, f"FALLO: agrupo cosas distintas ({len(r2)})"
print("OK: links diferentes NO se agrupan (sin falsos positivos)")
