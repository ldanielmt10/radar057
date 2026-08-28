#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
La distinción que define el radar:

    NO  ->  "este video tiene 3 millones de vistas"   (noticia popular)
    SI  ->  "se supo del abuso porque quedó grabado"  (video que destapa)

Las dos cosas son "virales". Solo la segunda sirve para el podcast, que
es de historias que salieron a la luz por un registro, no de tendencias.
"""
import radar057 as R
from datetime import timedelta

ahora = R.ahora_utc()


def nota(titulo, contenido, fuente="Medio", origen="noticias", horas=1):
    return {
        "titulo": titulo,
        "url": f"https://ejemplo.com/{abs(hash(titulo))}",
        "fuente": fuente,
        "fecha": ahora - timedelta(hours=horas),
        "origen": origen,
        "social": R.analizar_origen_social(titulo, contenido),
    }


print("=" * 64)
print("CASO 1 — Popular vs. destapada por video")
print("=" * 64)

popular = nota(
    "El video del perrito bailando que ya tiene 3 millones de vistas",
    "El clip es viral en redes sociales y no para de sumar "
    "reproducciones. Los internautas no dejan de comentar.",
)
destapada = nota(
    "Cámaras de seguridad captaron el momento en que golpean a un "
    "vendedor en el centro de Medellín",
    "El hecho quedó grabado y el video que circula desató la denuncia "
    "de los vecinos ante las autoridades.",
)

print(f"  popular   : social={popular['social']['puntaje']:5.1f}  "
      f"revelacion={popular['social']['revelacion']:5.1f}")
print(f"  destapada : social={destapada['social']['puntaje']:5.1f}  "
      f"revelacion={destapada['social']['revelacion']:5.1f}")

assert destapada["social"]["revelacion"] > popular["social"]["revelacion"], \
    "la nota destapada por video debe tener más revelación que la popular"
print("OK: la revelación distingue las dos, aunque ambas sean 'virales'")

assert popular["social"]["revelacion"] < R.UMBRAL_REVELACION, \
    "'millones de vistas' no puede alcanzar el umbral de revelación"
assert destapada["social"]["revelacion"] >= R.UMBRAL_REVELACION, \
    "'cámaras de seguridad' + 'quedó grabado' tiene que pasar el umbral"
print("OK: el umbral deja pasar una y frena la otra")


print()
print("=" * 64)
print("CASO 2 — El filtro del reporte")
print("=" * 64)

items = [popular, destapada]

sin_filtro = R.analizar(items, umbral_social=0)
con_filtro = R.analizar(items, umbral_social=0,
                        umbral_revelacion=R.UMBRAL_REVELACION)

print(f"  sin filtro : {len(sin_filtro)} historias")
print(f"  con filtro : {len(con_filtro)} historias")

assert len(sin_filtro) == 2, "sin filtro entran las dos"
assert len(con_filtro) == 1, "con filtro entra solo la destapada por video"
assert "Cámaras de seguridad" in con_filtro[0]["titulo"]
print("OK: el reporte se queda con la historia que un video destapó")

# El filtro no puede ser el default de la librería: analizar() sin pedirlo
# tiene que devolver todo, o rompe a cualquiera que la use de afuera.
assert len(R.analizar(items, umbral_social=0)) == 2, \
    "analizar() sin umbral_revelacion no debe filtrar"
print("OK: sin pedirlo, analizar() no filtra (no rompe a quien la llame)")


print()
print("=" * 64)
print("CASO 3 — La popularidad desempata, no decide")
print("=" * 64)

# Dos historias con el MISMO registro; una además está pegando en redes.
sola = nota(
    "Quedó grabado el momento del choque en la Oriental",
    "El video del momento fue difundido por un testigo.",
)
pegando = nota(
    "Quedó grabado el momento del atraco en Envigado",
    "El video del momento fue difundido por un testigo. La grabación "
    "se hizo viral en redes sociales y los internautas reaccionaron.",
)

r_sola = R.analizar([sola], umbral_social=0)[0]
r_pegando = R.analizar([pegando], umbral_social=0)[0]

print(f"  solo registro      : total={r_sola['total']:6.1f}  "
      f"revelacion={r_sola['revelacion']:5.1f}")
print(f"  registro + viral   : total={r_pegando['total']:6.1f}  "
      f"revelacion={r_pegando['revelacion']:5.1f}")

assert r_pegando["total"] > r_sola["total"], \
    "entre dos historias con registro, gana la que además está pegando"
print("OK: con el registro igualado, la popularidad decide el orden")


print()
print("=" * 64)
print("TODAS LAS PRUEBAS DE REVELACIÓN PASARON")
print("=" * 64)
