# -*- coding: utf-8 -*-
"""
Prueba central: el radar debe priorizar la noticia que EXPLOTO en redes
sobre la noticia institucional bien cubierta.
"""
import sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0,'.')
import radar057 as R

ahora = datetime.now(timezone.utc)

def noticia(titulo, fuente, contenido="", h=2):
    return {
        "titulo": titulo, "url": titulo[:20], "fuente": fuente,
        "fecha": ahora-timedelta(hours=h), "origen":"noticias",
        "social": R.analizar_origen_social(titulo, contenido),
    }

# ---- CASO 1: noticia institucional, MUCHA cobertura, CERO redes ----
institucional = [
    noticia("Alcaldía de Medellín aprueba presupuesto para obras viales 2026",
            "El Colombiano",
            "<p>El concejo aprobó la partida presupuestal destinada a infraestructura.</p>"),
    noticia("Concejo aprueba presupuesto de obras viales en Medellín",
            "El Tiempo",
            "<p>La administración distrital confirmó la aprobación del rubro.</p>"),
    noticia("Medellín tendrá nuevo presupuesto para obras viales",
            "Semana",
            "<p>Los recursos se destinarán a mejorar la malla vial.</p>"),
    noticia("Aprobado el presupuesto para obras viales de Medellín",
            "Pulzo",
            "<p>Se aprobó en segundo debate.</p>"),
]

# ---- CASO 2: historia viral, POCA cobertura, MUCHA red ----
viral = [
    noticia("El video de un tatuador de Medellín que se hizo viral en TikTok",
            "Minuto30",
            '<p>El video se hizo viral en TikTok con millones de reproducciones. '
            'Los internautas reaccionaron masivamente. '
            '<a href="https://www.tiktok.com/@usuario/video/123">Ver el video</a></p>'),
    noticia("Tatuador paisa causa revuelo en redes con su gesto",
            "Pulzo",
            '<p>Las imágenes circulan en redes sociales. '
            '<a href="https://www.instagram.com/p/abc">Publicación original</a></p>'),
]

print("="*64)
print("CASO 1 — Institucional (4 medios, sin redes)")
r1 = R.analizar(institucional, umbral_social=0)
t1 = r1[0]
print(f"  titulo   : {t1['titulo'][:55]}")
print(f"  social   : {t1['social']:.1f}   video: {t1['tiene_video']}")
print(f"  fuentes  : {len(t1['fuentes'])}")
print(f"  TOTAL    : {t1['total']:.1f}")

print()
print("CASO 2 — Viral en redes (2 medios, con video)")
r2 = R.analizar(viral, umbral_social=0)
t2 = r2[0]
print(f"  titulo   : {t2['titulo'][:55]}")
print(f"  social   : {t2['social']:.1f}   video: {t2['tiene_video']}")
print(f"  plataformas: {t2['plataformas']}")
print(f"  evidencia: {t2['marcadores'][:4]}")
print(f"  fuentes  : {len(t2['fuentes'])}")
print(f"  TOTAL    : {t2['total']:.1f}")
print("="*64)

assert t2['total'] > t1['total'], "FALLO: lo viral deberia superar a lo institucional"
print("OK: la historia viral supera a la institucional pese a tener menos cobertura")

assert t2['tiene_video'] is True, "FALLO: no detecto el video"
print("OK: detecto video confirmado")

assert "TikTok" in t2['plataformas'], f"FALLO: no detecto TikTok {t2['plataformas']}"
print("OK: detecto la plataforma por el link incrustado")
# nota: las 2 notas virales tienen titulares muy distintos y links distintos,
# asi que NO se agrupan — es el comportamiento correcto (ver test_url_cluster)

# ---- CASO 3: el filtro por umbral debe descartar lo institucional ----
todo = institucional + viral
filtrado = R.analizar(todo, umbral_social=R.UMBRAL_SOCIAL)
sin_filtro = R.analizar(todo, umbral_social=0)
print(f"\nSin filtro : {len(sin_filtro)} historias")
print(f"Con filtro : {len(filtrado)} historias")
assert len(filtrado) < len(sin_filtro), "FALLO: el umbral no filtro nada"
assert all(h['social'] >= R.UMBRAL_SOCIAL for h in filtrado)
print("OK: el umbral descarta las historias sin origen social")

# ---- CASO 4: --solo-video ----
solo_v = R.analizar(todo, umbral_social=0, solo_video=True)
assert all(h['tiene_video'] for h in solo_v)
print(f"OK: --solo-video devuelve {len(solo_v)} historia(s), todas con video")

# ---- CASO 5: HTML no rompe con los campos nuevos ----
stats={"total":len(todo),"grupos":len(filtrado),"ventana":12,"con_video":1}
R.generar_html(filtrado, stats, "t.html")
html=open("t.html", encoding="utf-8").read()
assert "TikTok" in html and "VIDEO" in html
print("OK: HTML renderiza plataformas y badge de video")
import os; os.remove("t.html")

print("\n" + "="*64)
print("TODAS LAS PRUEBAS SOCIALES PASARON")
