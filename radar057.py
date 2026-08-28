#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR 057 — Detector de temas virales en Medellín / Colombia
Para ADN057 · Daniel & Alexander

Qué hace:
  1. Recoge titulares de medios colombianos (RSS, sin API key)
  2. Recoge tendencias de YouTube Colombia (API oficial, key gratuita)
  3. Recoge lo caliente en Reddit Colombia (JSON público, sin key)
  4. Agrupa historias repetidas entre fuentes (= señal de que está pegando)
  5. Puntúa por viralidad y "potencial de podcast"
  6. Genera un reporte HTML + resumen en consola

Uso:
    python radar057.py                 # reporte completo
    python radar057.py --solo-consola  # sin generar HTML
    python radar057.py --horas 24      # ventana de tiempo (default 12)
"""

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import quote

# La consola de Windows usa cp1252 y revienta con los caracteres de caja.
# Forzamos UTF-8 en la salida; si la terminal no lo soporta, reemplaza el caracter.
for _flujo in (sys.stdout, sys.stderr):
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

try:
    import feedparser
except ImportError:
    sys.exit("Falta feedparser. Instalá con:  pip install feedparser requests")

try:
    import requests
except ImportError:
    sys.exit("Falta requests. Instalá con:  pip install feedparser requests")


# ==========================================================
#  CONFIGURACIÓN
# ==========================================================

# Opcional: YouTube Data API v3 (gratis en console.cloud.google.com)
# Podés dejarlo vacío y el bot funciona igual, solo sin la sección de YouTube.
YOUTUBE_API_KEY = os.environ.get("YT_API_KEY", "")

VENTANA_HORAS_DEFAULT = 12
TIMEOUT = 12
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Radar057/1.0"}

# --- Búsquedas en Google News (RSS, gratis, sin key) ---
# Cada query es un ángulo distinto. Agregá o quitá según lo que les sirva.
QUERIES_NOTICIAS = [
    "Medellín denuncia",
    "Medellín polémica",
    "Antioquia escándalo",
    "Medellín riña video",
    "Medellín captura banda",
    "comuna Medellín",
    "Valle de Aburrá",
    "Medellín vecinos denuncian",
    "Antioquia corrupción",
    "Medellín viral",
]

# --- Medios locales con RSS propio ---
# Si alguno cambia de URL, el bot lo salta sin romperse.
# Verificados el 28/08/2026. Q'Hubo (404) y Pulzo (feed vacío) se cayeron
# de la lista: ya no publican RSS. Si vuelven, se reagregan acá.
RSS_MEDIOS = {
    "El Colombiano": "https://www.elcolombiano.com/rss/portada.xml",
    "Minuto30": "https://www.minuto30.com/feed/",
    "Telemedellín": "https://telemedellin.tv/feed/",
    "Semana": "https://www.semana.com/arc/outboundfeeds/rss/?outputType=xml",
    "El Tiempo Medellín": "https://www.eltiempo.com/rss/colombia_medellin.xml",
}

# --- Canales de YouTube que marcan el tono paisa/polémico ---
# Se leen por el RSS público del canal: no consume API key ni cuota.
# Para agregar uno: abrí el canal, "Compartir canal" -> "Copiar ID de canal"
# (empieza con UC...) y pegalo acá con el nombre que quieras que aparezca.
CANALES_YOUTUBE = {
    "F*cksNews": "UCc8o0cT4aD3n1Bw3k5GIdQQ",
    "Prensa Paisa": "UCQjX-HcLcmi73FNWoobKBvg",
    "Guardianes Antioquia": "UCriU6iYijBGXKbkl-TDgxcA",
}

# --- Subreddits colombianos (JSON público, sin key) ---
SUBREDDITS = ["Colombia", "Medellin", "BOGOTA"]

# --- X (Twitter) vía Nitter ---
# X cerró su API gratuita de lectura (el plan Basic cuesta 100 USD/mes).
# Nitter son espejos públicos que exponen RSS sin key. Funcionan, pero las
# instancias se caen seguido: el bot prueba varias y se queda con la primera
# que responda. Si ninguna anda, sigue sin X y no rompe nada.
#
# Si una instancia queda muerta por semanas, borrala y buscá otra activa en:
# https://status.d420.de  (lista instancias Nitter vivas)
NITTER_INSTANCIAS = [
    "https://nitter.net",
    "https://nitter.poast.org",
    "https://nitter.privacydev.net",
    "https://xcancel.com",
]

# Qué buscar en X. Menos es más: cada búsqueda es una petición extra.
BUSQUEDAS_X = [
    "Medellín",
    "Medellín polémica",
    "Colombia viral",
]

# Cuentas colombianas que vale la pena vigilar directo.
# Sin @ — solo el handle.
CUENTAS_X = [
    "MinutoMedellin",
    "elcolombiano",
    "PulzoCol",
]

# ==========================================================
#  DETECCIÓN DE ORIGEN SOCIAL
#  El corazón del radar: distinguir la noticia que EXPLOTÓ en redes
#  de la noticia institucional que solo publicaron los medios.
# ==========================================================

# Frases que usan los medios colombianos cuando la historia viene de redes.
# Peso alto = evidencia más fuerte de que hay un video/post circulando.
# ¿Por qué existe esta nota? Estos marcadores dicen que la nota existe
# PORQUE alguien grabó algo: el video no ilustra la historia, la destapó.
# Es el eje del radar. "Quedó grabado el momento en que...", "cámaras de
# seguridad captaron...", "el video que desató la denuncia".
MARCADORES_REVELACION = {
    # el registro ES la noticia
    "quedó grabado": 14.0, "quedo grabado": 14.0,
    "quedó registrado": 13.0, "quedo registrado": 13.0,
    "captado en video": 15.0, "captado por": 10.0,
    "grabó el momento": 14.0, "grabo el momento": 14.0,
    "quedó en video": 13.0, "quedo en video": 13.0,
    "registrado en video": 13.0, "captaron el momento": 14.0,
    "cámaras de seguridad": 15.0, "camaras de seguridad": 15.0,
    "cámara de seguridad": 15.0, "video de seguridad": 14.0,
    "circuito cerrado": 12.0,

    # el video como prueba o denuncia
    "video revela": 14.0, "video muestra": 12.0, "muestra el momento": 12.0,
    "las imágenes muestran": 12.0, "imágenes muestran": 12.0,
    "video de la agresión": 15.0, "video del momento": 12.0,
    "denuncia en video": 14.0, "denunció en video": 14.0,
    "grabó la agresión": 15.0, "video que desató": 14.0,
    "se conoció el video": 14.0, "se conocio el video": 14.0,
    "difundió un video": 13.0, "publicó un video": 11.0,
    "video difundido": 12.0, "video compartido": 10.0,

    # el video circulando como origen del hecho noticioso
    "circula un video": 13.0, "circula el video": 13.0,
    "video que circula": 13.0, "no para de circular": 11.0,
    "video viral": 11.0, "video en el que": 12.0,
    # "el video de X" es demasiado genérico para probar revelación por sí
    # solo: lo dice igual una denuncia grabada que un video de mascotas.
    # Suma poco y necesita compañía para pasar el umbral.
    "el video de": 5.0,

    # Formas que usan los medios colombianos a diario. Sin estas, el
    # filtro deja pasar 5 historias de 130 titulares: el registro existe
    # pero se cuenta con otras palabras.
    "video capta": 13.0, "captó el momento": 14.0, "capto el momento": 14.0,
    "video que muestra": 12.0, "video en el que se ve": 14.0,
    "video en el que se observa": 14.0, "se observa el momento": 13.0,
    "se ve el momento": 13.0, "en el video se ve": 14.0,
    "video del hecho": 13.0, "video de la pelea": 14.0,
    "video de la riña": 15.0, "video de la rina": 15.0,
    "video del accidente": 13.0, "video del robo": 14.0,
    "video de la captura": 13.0, "video del atraco": 14.0,
    "grabó a": 9.0, "grabaron a": 11.0, "grabaron el momento": 14.0,
    "quedó en evidencia": 10.0, "quedo en evidencia": 10.0,
    "se viralizó un video": 13.0, "se viralizo un video": 13.0,
    "video que se hizo viral": 13.0, "un video que circula": 13.0,
    "video en redes": 10.0, "compartió el video": 11.0,
    "publicó el video": 11.0, "subió el video": 11.0,
    "denunció con un video": 15.0, "mostró en video": 12.0,
    "imágenes de seguridad": 14.0, "video de vigilancia": 14.0,
    "así quedó registrado": 14.0, "asi quedo registrado": 14.0,
    "todo quedó grabado": 15.0, "todo quedo grabado": 15.0,
}

# Estos NO alcanzan solos. Dicen que algo está pegando, no que un video
# lo haya destapado. Sirven para desempatar, no para entrar al reporte.
MARCADORES_SOCIALES = {
    # explosión en redes (popularidad, no revelación)
    "se hizo viral": 4.0, "se volvió viral": 4.0, "es viral": 3.0,
    "viral en redes": 4.0, "circula en redes": 5.0, "ronda en redes": 4.0,
    "revuelo en redes": 4.0, "furor en redes": 3.0,

    # menciones sueltas de video
    "el video": 3.0, "video que": 3.0, "en video": 3.0,
    "las imágenes": 2.5, "clip": 2.5, "grabación": 3.0,

    # plataformas nombradas en el texto
    "en tiktok": 5.0, "en instagram": 4.0, "en twitter": 3.0,
    "en x": 2.0, "en youtube": 3.0, "en facebook": 3.0,
    "redes sociales": 2.5, "usuarios de": 2.0,

    # reacción de la audiencia
    "desató críticas": 4.0, "generó reacciones": 3.5,
    "usuarios reaccionaron": 4.0, "lluvia de comentarios": 4.0,
    "internautas": 3.5, "cibernautas": 3.5,
    "millones de reproducciones": 3.0, "miles de reproducciones": 2.5,
    "millones de vistas": 3.0, "no dejan de comentar": 4.0,
}

# Dominios de plataformas sociales. Si el artículo INCRUSTA un link a uno
# de estos, es prueba casi definitiva de que hay contenido social detrás.
DOMINIOS_SOCIALES = {
    "tiktok.com": ("TikTok", 14.0),
    "instagram.com": ("Instagram", 12.0),
    "twitter.com": ("X", 10.0),
    "x.com": ("X", 10.0),
    "youtube.com": ("YouTube", 10.0),
    "youtu.be": ("YouTube", 10.0),
    "facebook.com": ("Facebook", 8.0),
    "fb.watch": ("Facebook", 8.0),
    "twitch.tv": ("Twitch", 10.0),
    "kick.com": ("Kick", 10.0),
}

# Cuántas historias del MISMO tema pueden entrar al reporte. El agrupador
# junta las notas que hablan del mismo hecho, pero no las que hablan del
# mismo asunto con otro ángulo: un terremoto en Nepal puede generar 5
# historias distintas (el sismo, los elefantes, los turistas, el rescate)
# y llenar medio reporte. Con 2, se ven las dos mejores y se corta.
MAX_POR_TEMA = 2

# Palabras demasiado comunes para definir un tema: casi todo el reporte
# habla de Medellín, así que compartir "medellín" no significa nada.
TEMAS_GENERICOS = {
    "medellin", "colombia", "antioquia", "colombiano", "colombiana",
    "video", "videos", "viral", "redes", "sociales", "hombre", "mujer",
    "joven", "personas", "gente", "anos", "nuevo", "nueva", "tras",
    "pais", "ciudad", "sobre", "contra", "porque", "mientras",
}

# Umbral mínimo de señal social para que una historia entre al reporte.
# Subilo para ser más estricto, bajalo para ver más volumen.
UMBRAL_SOCIAL = 6.0

# Evidencia mínima de REVELACIÓN para entrar al reporte. Es el filtro que
# separa "noticia que salió a la luz por un video" de "noticia popular".
# Con --todo se ignora y entra cualquier historia con señal social.
UMBRAL_REVELACION = 9.0


# --- Señales de "esto da para episodio" ---
# Peso alto = tema con conflicto, emoción o identidad. Lo que engancha.
SENALES_PODCAST = {
    # polémica / conflicto
    "polémica": 3.0, "escándalo": 3.0, "controversia": 2.5, "denuncia": 2.5,
    "críticas": 2.0, "responde": 2.0, "arremete": 2.5, "pelea": 2.5,
    "demanda": 2.0, "acusa": 2.5, "revela": 2.0, "confiesa": 2.5,
    # creadores / cultura digital
    "influencer": 3.0, "streamer": 3.0, "youtuber": 2.5, "tiktoker": 2.5,
    "creador de contenido": 3.0, "viral": 3.0, "redes sociales": 2.0,
    # música / cultura urbana
    "cantante": 2.0, "artista": 1.5, "reggaetón": 2.0, "concierto": 1.5,
    "tatuaje": 3.0, "tatuador": 3.0,
    # identidad local
    "medellín": 2.0, "paisa": 2.5, "antioquia": 1.5, "comuna": 2.0,
    "barrio": 2.0, "metro de medellín": 2.0,
    # --- registro criollo: la calle, el conflicto de barrio, el escándalo ---
    # Esto es lo que separa "riña en la 80" de "tráiler de GTA 6".
    "denuncian": 4.5, "denunció": 4.0, "riña": 5.0, "pelea en": 4.5,
    "capturado": 3.5, "capturaron": 3.5, "alias": 4.5, "banda": 3.0,
    "combo": 4.0, "microtráfico": 4.5, "extorsión": 4.5, "fleteo": 4.5,
    "atraco": 4.5, "hurto": 3.5, "ladrón": 4.0, "sicario": 4.5,
    "vecinos": 4.0, "invasión": 3.5, "desalojo": 4.0, "trancón": 3.5,
    # La corrupción y la alcaldía siguen contando cuando tocan al vecino
    # (un contrato de malla vial, un EPM que no responde), pero con peso
    # bajo para que no arrastren la agenda política al reporte.
    "corrupción": 2.0, "irregularidades": 2.0, "epm": 3.5,
    "abuso": 4.0, "acoso": 4.0, "maltrato": 4.0, "estafa": 4.5,
    "explotación": 4.0, "turista": 3.5, "gringo": 4.0,
    "comuna 13": 4.5, "el poblado": 3.5, "aburrá": 3.5,
    "bello": 2.5, "itagüí": 2.5, "envigado": 2.5, "sabaneta": 2.0,
    "se le fueron encima": 5.0, "quedó en video": 5.0,
    # --- desastre y tragedia: enganchan aunque pasen del otro lado del
    # mundo, siempre que haya imágenes. Nepal cuenta. ---
    "desastre": 4.5, "tragedia": 4.5, "catástrofe": 4.5,
    "inundación": 4.0, "inundaciones": 4.0, "terremoto": 4.5,
    "derrumbe": 4.0, "avalancha": 4.0, "deslizamiento": 3.5,
    "incendio": 3.5, "explosión": 4.0, "accidente": 3.0,
    "rescate": 3.5, "rescatado": 4.0, "sobrevivientes": 4.0,
    "arrastrados": 4.5, "atrapados": 4.0, "evacuación": 3.5,
    "huracán": 4.0, "tormenta": 3.0, "erupción": 4.5,
    # historia humana
    "historia": 1.5, "murió": 2.0, "sobrevivió": 2.5, "logró": 1.5,
    "emprendedor": 2.0, "de la nada": 2.5,
}

# --- Política institucional: fuera del radar ---
# Decisión de Daniel: el radar es de calle, no de Casa de Nariño. Ojo que
# esto NO saca el crimen ni el escándalo local (capturas, alias, combos,
# denuncias de vecinos) — eso sigue puntuando alto. Solo saca la política
# de tarima: elecciones, congreso, ministros, reformas.
# Para volver a dejar entrar un tema, borrá la palabra de esta lista.
POLITICA = {
    "petro", "de la espriella", "casa de nariño", "presidencia",
    "senado", "senador", "senadora", "congreso", "congresista",
    "cámara de representantes", "representante a la cámara",
    "elecciones", "electoral", "cne", "registraduría",
    "candidato", "candidata", "campaña política", "curul", "bancada",
    "ministro", "ministra", "ministerio", "mindefensa", "minhacienda",
    "gobierno nacional", "consejo de ministros", "oposición",
    "reforma pensional", "reforma tributaria", "reforma a la salud",
    "constituyente", "plebiscito", "referendo", "uribe",
    "concejal", "concejo de medellín", "asamblea departamental",
    "polémica política", "debate de control",
}

# Temas a excluir: ruido que no aporta al podcast
RUIDO = {
    "horóscopo", "loterías", "resultados chance", "baloto",
    "pronóstico del tiempo", "sorteo",
    # Entretenimiento global: el radar es de calle, no de farándula gamer.
    "gameplay", "minecraft", "free fire", "roblox", "unboxing",
    "tráiler oficial", "trailer oficial", "official music video",
    "official video", "fortnite",
}

# --- Penalización: temas que existen pero NO son el tinte que buscamos ---
# No se descartan del todo (a veces la noticia local los toca), pero
# bajan de puesto. Peso negativo = resta puntos de potencial.
# --- Anclas geográficas ---
# Una inundación en Nepal puede tener video, ser viral y no servir para
# nada acá. Si el titular no menciona NINGUNA de estas palabras, la
# historia no está anclada en Colombia y baja de puesto.
ANCLAS_LOCALES = {
    "colombia", "colombiano", "colombiana", "medellín", "antioquia",
    "paisa", "aburrá", "bogotá", "cali", "barranquilla", "cartagena",
    "bucaramanga", "pereira", "manizales", "cúcuta", "santa marta",
    "envigado", "itagüí", "bello", "sabaneta", "rionegro", "caldas",
    "comuna", "fiscalía", "eln", "farc", "clan del golfo",
    "policía nacional", "eps", "sena", "ejército nacional",
}

# Temas que enganchan sin importar el país donde pasen. Si el titular
# toca alguno, no se le aplica la penalización geográfica.
ESPECTACULO_UNIVERSAL = {
    "desastre", "tragedia", "catástrofe", "inundación", "inundaciones",
    "terremoto", "derrumbe", "avalancha", "incendio", "explosión",
    "erupción", "huracán", "rescate", "sobrevivientes", "arrastrados",
    "atrapados", "polémica", "escándalo", "indignación", "denuncia",
    "viral", "video viral", "insólito", "increíble", "impactante",
}

PENALIZACION_TEMA = {
    "gta": 12.0, "trailer": 8.0, "tráiler": 8.0, "videojuego": 9.0,
    "reacciona": 6.0, "reaccionando": 8.0, "streamer reacciona": 9.0,
    "anime": 8.0, "k-pop": 8.0, "kpop": 8.0, "blackpink": 8.0,
    "bts": 6.0, "netflix": 5.0, "marvel": 7.0, "avengers": 8.0,
    "temporada": 3.0, "capítulo": 3.0, "estreno": 3.0,
    "tendencia youtube": 4.0, "challenge": 5.0, "tutorial": 5.0,
}

STOPWORDS = {
    "de","la","el","en","y","a","los","las","del","que","por","con","un","una",
    "para","se","su","al","lo","como","más","o","pero","sus","le","ya","este",
    "sí","no","esta","son","entre","cuando","muy","sin","sobre","también","me",
    "hasta","hay","donde","han","quien","están","estado","desde","todo","nos",
    "durante","estados","todos","uno","les","ni","contra","otros","fueron",
    "ese","eso","había","ante","ellos","e","esto","antes","algunos","qué",
    "unos","yo","otro","otras","otra","él","tanto","esa","estos","mucho",
    "quienes","nada","muchos","cual","poco","ella","estar","estas","algunas",
    "algo","nosotros","tras","tiene","tras","va","ver","dice","dijo","así",
    "video","fotos","foto","así","tras","mira","esto","esta","luego","según",
}


# ==========================================================
#  UTILIDADES
# ==========================================================

def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, sin puntuación."""
    texto = texto.lower()
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    texto = re.sub(r"[^a-z0-9ñ\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def tokens(texto: str) -> set:
    """Palabras significativas de un titular."""
    norm = normalizar(texto)
    return {p for p in norm.split() if len(p) > 3 and p not in STOPWORDS}


def similitud(a: set, b: set) -> float:
    """
    Coeficiente de solapamiento (no Jaccard).

    Jaccard castiga los titulares cortos: "Reacciones al streamer paisa"
    nunca se agruparía con una nota larga del mismo tema porque la unión
    de tokens crece y el índice se desploma. El solapamiento divide por el
    conjunto más chico, así que mide "¿cuánto de lo corto está en lo largo?".
    """
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def ahora_utc():
    return datetime.now(timezone.utc)


def parse_fecha(entry):
    """Saca la fecha de una entrada RSS, con fallback."""
    for campo in ("published_parsed", "updated_parsed"):
        val = getattr(entry, campo, None)
        if val:
            try:
                return datetime(*val[:6], tzinfo=timezone.utc)
            except Exception:
                pass
    return ahora_utc()


def es_ruido(titulo: str) -> bool:
    t = normalizar(titulo)
    if any(normalizar(r) in t for r in RUIDO):
        return True
    return any(normalizar(p) in t for p in POLITICA)


def extraer_contenido(entry) -> str:
    """
    Saca el cuerpo del artículo desde el RSS (con HTML crudo).

    Es donde vive la evidencia: los medios escriben "el video que se hizo
    viral en TikTok" en el resumen, e incrustan el link del post original.
    Leyendo solo el título esa señal se pierde entera.
    """
    partes = []
    for campo in ("summary", "description"):
        val = getattr(entry, campo, "")
        if val:
            partes.append(val)
    for c in getattr(entry, "content", []) or []:
        val = c.get("value", "") if isinstance(c, dict) else ""
        if val:
            partes.append(val)
    return " ".join(partes)


def analizar_origen_social(titulo: str, contenido: str) -> dict:
    """
    Mide qué tanta evidencia hay de que la historia explotó en redes.

    Devuelve el puntaje, qué plataformas se detectaron, si hay video
    confirmado, y qué marcadores dispararon — para poder auditar por qué
    el bot clasificó algo como viral.
    """
    texto_plano = re.sub(r"<[^>]+>", " ", contenido)
    busqueda = normalizar(f"{titulo} {texto_plano}")

    puntaje = 0.0
    revelacion = 0.0
    marcadores = []
    marcas_revelacion = []
    plataformas = set()

    # 1a. ¿El video destapó la historia? Este es el eje.
    for frase, peso in MARCADORES_REVELACION.items():
        if normalizar(frase) in busqueda:
            revelacion += peso
            puntaje += peso
            marcadores.append(frase)
            marcas_revelacion.append(frase)

    # 1b. Señales de popularidad: suman, pero no alcanzan solas.
    for frase, peso in MARCADORES_SOCIALES.items():
        if normalizar(frase) in busqueda:
            puntaje += peso
            marcadores.append(frase)

    # 2. Links incrustados a plataformas — la evidencia más dura.
    #    Se busca sobre el HTML crudo porque los href viven ahí.
    crudo = contenido.lower()
    urls_sociales = set()
    for dominio, (nombre, peso) in DOMINIOS_SOCIALES.items():
        if dominio in crudo:
            puntaje += peso
            # Un video incrustado es prueba de que hay registro, no solo
            # de que el tema es popular: cuenta como revelación.
            if nombre in ("TikTok", "Instagram", "YouTube", "Twitch", "Kick"):
                revelacion += peso * 0.8
            plataformas.add(nombre)
            # Se guarda la URL concreta: si dos notas incrustan el MISMO
            # video, hablan del mismo hecho aunque los titulares no se
            # parezcan en nada. Es la forma más precisa de agruparlas.
            for m in re.finditer(
                rf'https?://[^\s"\'<>]*{re.escape(dominio)}[^\s"\'<>]*', crudo
            ):
                url = m.group(0).rstrip('/').split('?')[0]
                if len(url) > len(f"https://{dominio}") + 3:
                    urls_sociales.add(url)

    # 3. ¿Hay video confirmado? Es lo que más les sirve para el podcast:
    #    una historia con video se puede reaccionar en cámara.
    marcas_video = set(MARCADORES_REVELACION) | {
        "el video", "video que", "en video", "grabación",
        "millones de reproducciones", "millones de vistas",
    }
    tiene_video = bool(marcas_video & set(marcadores))
    # Un embed de TikTok/YouTube/Instagram implica video casi siempre
    if plataformas & {"TikTok", "YouTube", "Instagram", "Twitch", "Kick"}:
        tiene_video = True

    return {
        "puntaje": round(puntaje, 1),
        "revelacion": round(revelacion, 1),
        "plataformas": sorted(plataformas),
        "urls": sorted(urls_sociales),
        "tiene_video": tiene_video,
        "marcadores": marcadores[:6],
        "marcas_revelacion": marcas_revelacion[:4],
    }


# ==========================================================
#  RECOLECCIÓN
# ==========================================================

def recoger_google_news(ventana_horas: int) -> list:
    """Titulares vía Google News RSS. Sin API key."""
    items = []
    limite = ahora_utc() - timedelta(hours=ventana_horas)

    for q in QUERIES_NOTICIAS:
        url = (
            "https://news.google.com/rss/search?"
            f"q={quote(q)}&hl=es-419&gl=CO&ceid=CO:es-419"
        )
        try:
            feed = feedparser.parse(url, request_headers=UA)
        except Exception as e:
            print(f"  ! Google News '{q}': {e}", file=sys.stderr)
            continue

        for e in feed.entries[:25]:
            fecha = parse_fecha(e)
            if fecha < limite:
                continue
            titulo = getattr(e, "title", "").strip()
            if not titulo or es_ruido(titulo):
                continue
            fuente = ""
            if hasattr(e, "source") and hasattr(e.source, "title"):
                fuente = e.source.title
            contenido = extraer_contenido(e)
            items.append({
                "titulo": titulo,
                "url": getattr(e, "link", ""),
                "fuente": fuente or "Google News",
                "fecha": fecha,
                "origen": "noticias",
                "social": analizar_origen_social(titulo, contenido),
            })
    return items


def recoger_medios_locales(ventana_horas: int) -> list:
    """RSS directo de medios colombianos."""
    items = []
    limite = ahora_utc() - timedelta(hours=ventana_horas)

    for nombre, url in RSS_MEDIOS.items():
        try:
            feed = feedparser.parse(url, request_headers=UA)
            if not feed.entries:
                print(f"  · {nombre}: sin entradas (feed pudo cambiar)", file=sys.stderr)
                continue
        except Exception as e:
            print(f"  ! {nombre}: {e}", file=sys.stderr)
            continue

        for e in feed.entries[:30]:
            fecha = parse_fecha(e)
            if fecha < limite:
                continue
            titulo = getattr(e, "title", "").strip()
            if not titulo or es_ruido(titulo):
                continue
            contenido = extraer_contenido(e)
            items.append({
                "titulo": titulo,
                "url": getattr(e, "link", ""),
                "fuente": nombre,
                "fecha": fecha,
                "origen": "noticias",
                "social": analizar_origen_social(titulo, contenido),
            })
    return items


def _probar_instancia_nitter() -> str:
    """
    Encuentra la primera instancia de Nitter que responda.
    Devuelve "" si ninguna está viva.

    Se llama una sola vez por corrida y el resultado se reutiliza:
    no tiene sentido reintentar las 4 instancias en cada búsqueda.
    """
    for base in NITTER_INSTANCIAS:
        try:
            r = requests.get(
                f"{base}/search/rss?f=tweets&q=test",
                timeout=8, headers=UA,
            )
            # Nitter sano devuelve 200 y XML; los muertos dan 502/503/timeout
            if r.status_code == 200 and "xml" in r.headers.get("content-type", "").lower():
                return base
        except Exception:
            continue
    return ""


def recoger_x(ventana_horas: int) -> list:
    """
    Posts de X vía Nitter (RSS, sin API key).

    Nota: X cerró la lectura gratuita de su API oficial. Nitter es la vía
    práctica, pero es best-effort — si las instancias están caídas, esta
    función devuelve lista vacía y el radar sigue con las demás fuentes.
    """
    base = _probar_instancia_nitter()
    if not base:
        print("  · X omitido (ninguna instancia Nitter responde)", file=sys.stderr)
        return []

    print(f"  · X vía {base.replace('https://','')}", file=sys.stderr)
    items = []
    limite = ahora_utc() - timedelta(hours=ventana_horas)

    # Búsquedas por término
    for q in BUSQUEDAS_X:
        url = f"{base}/search/rss?f=tweets&q={quote(q)}"
        try:
            feed = feedparser.parse(url, request_headers=UA)
        except Exception as e:
            print(f"  ! X búsqueda '{q}': {e}", file=sys.stderr)
            continue

        for e in feed.entries[:20]:
            fecha = parse_fecha(e)
            if fecha < limite:
                continue
            titulo = re.sub(r"<[^>]+>", "", getattr(e, "title", "")).strip()
            if not titulo or es_ruido(titulo):
                continue
            # El autor viene como "@handle" en el campo creator o en el título
            autor = getattr(e, "author", "") or "X"
            contenido = extraer_contenido(e)
            social = analizar_origen_social(titulo, contenido)
            social["puntaje"] += 5.0          # ya es contenido social nativo
            social["plataformas"] = sorted(set(social["plataformas"]) | {"X"})
            items.append({
                "titulo": titulo,
                "url": getattr(e, "link", ""),
                "fuente": f"X · {autor.lstrip('@')}" if autor != "X" else "X",
                "fecha": fecha,
                "origen": "x",
                "social": social,
            })

    # Cuentas específicas
    for cuenta in CUENTAS_X:
        url = f"{base}/{cuenta}/rss"
        try:
            feed = feedparser.parse(url, request_headers=UA)
        except Exception as e:
            print(f"  ! X @{cuenta}: {e}", file=sys.stderr)
            continue

        for e in feed.entries[:15]:
            fecha = parse_fecha(e)
            if fecha < limite:
                continue
            titulo = re.sub(r"<[^>]+>", "", getattr(e, "title", "")).strip()
            if not titulo or es_ruido(titulo):
                continue
            contenido = extraer_contenido(e)
            social = analizar_origen_social(titulo, contenido)
            social["puntaje"] += 5.0
            social["plataformas"] = sorted(set(social["plataformas"]) | {"X"})
            items.append({
                "titulo": titulo,
                "url": getattr(e, "link", ""),
                "fuente": f"X · @{cuenta}",
                "fecha": fecha,
                "origen": "x",
                "social": social,
            })

    return items


def recoger_canales_youtube(ventana_horas: int) -> list:
    """
    Ultimos videos de los canales paisas que marcan el tono.

    Usa el RSS publico de cada canal, no la API: no gasta cuota y funciona
    aunque no haya API key configurada. Un video de estos canales ES el
    contenido viral, no una nota sobre el, asi que entra con senal social
    alta y video confirmado.
    """
    items = []
    limite = ahora_utc() - timedelta(hours=ventana_horas)

    for nombre, cid in CANALES_YOUTUBE.items():
        url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
        try:
            feed = feedparser.parse(url, request_headers=UA)
            if not feed.entries:
                print(f"  · {nombre}: sin videos (¿cambió el ID del canal?)",
                      file=sys.stderr)
                continue
        except Exception as e:
            print(f"  ! Canal {nombre}: {e}", file=sys.stderr)
            continue

        for e in feed.entries[:15]:
            fecha = parse_fecha(e)
            if fecha < limite:
                continue
            titulo = getattr(e, "title", "").strip()
            if not titulo or es_ruido(titulo):
                continue
            items.append({
                "titulo": titulo,
                "url": getattr(e, "link", ""),
                "fuente": nombre,
                "fecha": fecha,
                "origen": "canal",
                "social": {
                    "puntaje": 18.0,
                    "plataformas": ["YouTube"],
                    "tiene_video": True,
                    "marcadores": [f"canal paisa: {nombre}"],
                },
            })
    return items


def recoger_youtube() -> list:
    """Tendencias de YouTube Colombia. Requiere API key gratuita."""
    if not YOUTUBE_API_KEY:
        return []

    items = []
    url = "https://www.googleapis.com/youtube/v3/videos"
    params = {
        "part": "snippet,statistics",
        "chart": "mostPopular",
        "regionCode": "CO",
        # 25 = "News & Politics". Sin esto, el chart devuelve el trending
        # global de Colombia: tráilers, K-pop y gameplays. No es el radar.
        "videoCategoryId": "25",
        "maxResults": 30,
        "key": YOUTUBE_API_KEY,
    }
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT, headers=UA)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print(f"  ! YouTube API: {e}", file=sys.stderr)
        return []

    for v in data.get("items", []):
        snip = v.get("snippet", {})
        stats = v.get("statistics", {})
        try:
            fecha = datetime.fromisoformat(
                snip.get("publishedAt", "").replace("Z", "+00:00")
            )
        except Exception:
            fecha = ahora_utc()

        titulo_yt = snip.get("title", "").strip()
        # Sin esto, el trending esquiva RUIDO y POLITICA por completo:
        # era la puerta por la que entraban Petro y los tráilers.
        if not titulo_yt or es_ruido(titulo_yt):
            continue

        vistas = int(stats.get("viewCount", 0))
        # Un video en tendencias ES el contenido viral, no una nota sobre él.
        social = {
            "puntaje": 12.0 + min(14.0, vistas / 120000),
            "plataformas": ["YouTube"],
            "tiene_video": True,
            "marcadores": ["tendencia YouTube CO"],
        }
        items.append({
            "titulo": titulo_yt,
            "url": f"https://youtube.com/watch?v={v.get('id','')}",
            "fuente": snip.get("channelTitle", "YouTube"),
            "fecha": fecha,
            "origen": "youtube",
            "vistas": vistas,
            "likes": int(stats.get("likeCount", 0)),
            "comentarios": int(stats.get("commentCount", 0)),
            "social": social,
        })
    return items


def recoger_reddit(ventana_horas: int) -> list:
    """Posts calientes de subreddits colombianos. JSON público."""
    items = []
    limite = ahora_utc() - timedelta(hours=ventana_horas)

    # Reddit bloquea los .json publicos sin autenticar (403 desde
    # agosto 2026) pero sigue sirviendo el .rss abierto. Se pierde el
    # conteo de upvotes; a cambio no hay que registrar una app.
    for sub in SUBREDDITS:
        url = f"https://www.reddit.com/r/{sub}/hot.rss?limit=25"
        try:
            feed = feedparser.parse(url, request_headers=UA)
            if not feed.entries:
                print(f"  · Reddit r/{sub}: sin entradas", file=sys.stderr)
                continue
            data = {"data": {"children": [
                {"data": {
                    "title": getattr(e, "title", ""),
                    "permalink": getattr(e, "link", ""),
                    "url": getattr(e, "link", ""),
                    "selftext": extraer_contenido(e),
                    "created_utc": parse_fecha(e).timestamp(),
                    "ups": 0,
                    "num_comments": 0,
                }} for e in feed.entries
            ]}}
        except Exception as e:
            print(f"  ! Reddit r/{sub}: {e}", file=sys.stderr)
            continue

        for child in data.get("data", {}).get("children", []):
            d = child.get("data", {})
            if d.get("stickied"):
                continue
            fecha = datetime.fromtimestamp(d.get("created_utc", 0), tz=timezone.utc)
            if fecha < limite:
                continue
            titulo = d.get("title", "").strip()
            if not titulo or es_ruido(titulo):
                continue
            # El post puede enlazar directo a un TikTok/YouTube: eso es
            # evidencia de video circulando, no solo una discusión.
            destino = d.get("url", "") or ""
            cuerpo = d.get("selftext", "") or ""
            social = analizar_origen_social(titulo, f"{destino} {cuerpo}")
            # Reddit es red social: si el post ya tiene tracción, cuenta.
            if d.get("ups", 0) > 300:
                social["puntaje"] += 6.0
            if d.get("is_video") or "v.redd.it" in destino:
                social["tiene_video"] = True
                social["puntaje"] += 8.0

            items.append({
                "titulo": titulo,
                "url": "https://reddit.com" + d.get("permalink", ""),
                "fuente": f"r/{sub}",
                "fecha": fecha,
                "origen": "reddit",
                "upvotes": d.get("ups", 0),
                "comentarios": d.get("num_comments", 0),
                "social": social,
            })
    return items


# ==========================================================
#  ANÁLISIS
# ==========================================================

def agrupar_historias(items: list, umbral: float = 0.55) -> list:
    """
    Agrupa titulares que hablan de lo mismo.
    Si 5 medios publican la misma historia, es señal de que está pegando.

    Compara contra cada miembro del grupo, no contra la unión acumulada:
    si se compara contra la unión, cada nota nueva ensancha el conjunto y
    hace más difícil que entre la siguiente. Se queda con el mejor match.
    """
    grupos = []
    for item in items:
        item["_tokens"] = tokens(item["titulo"])
        if not item["_tokens"]:
            continue

        mejor_g, mejor_sim = None, 0.0
        urls_item = set(item.get("social", {}).get("urls", []))

        for g in grupos:
            # Prioridad absoluta: si comparten el link social exacto, es el
            # mismo hecho. Dos medios pueden titular completamente distinto
            # el mismo video de TikTok — el link no miente.
            if urls_item and (urls_item & g["urls"]):
                mejor_g, mejor_sim = g, 1.0
                break
            sim = max(similitud(item["_tokens"], m["_tokens"]) for m in g["items"])
            if sim > mejor_sim:
                mejor_g, mejor_sim = g, sim

        if mejor_g is not None and mejor_sim >= umbral:
            mejor_g["items"].append(item)
            mejor_g["fuentes"].add(item["fuente"])
            mejor_g["urls"] |= urls_item
        else:
            grupos.append({
                "items": [item],
                "fuentes": {item["fuente"]},
                "urls": set(urls_item),
            })
    return grupos


def puntuar_grupo(g: dict) -> dict:
    """
    Puntúa un grupo de titulares en tres ejes.

    El eje que manda es SOCIAL: no interesa la noticia institucional que
    cubrieron 6 medios, interesa la historia que explotó en redes y tiene
    un video circulando. Un decreto de la alcaldía puede tener cobertura
    perfecta y valer cero para el podcast.
    """
    items = g["items"]
    principal = max(items, key=lambda i: len(i["titulo"]))

    # ------------------------------------------------------------------
    # 1. SEÑAL SOCIAL — el eje principal
    # ------------------------------------------------------------------
    # Se toma el mejor puntaje del grupo, no la suma: si un medio citó el
    # video de TikTok, la historia tiene video, aunque otros 4 medios la
    # hayan cubierto sin mencionarlo.
    social_scores = [i.get("social", {}).get("puntaje", 0.0) for i in items]
    social = max(social_scores) if social_scores else 0.0

    # El eje real: ¿la historia salió a la luz POR un video? Se toma el
    # mejor de todo el grupo — basta que un medio explique que el hecho
    # se conoció por una grabación.
    revel_scores = [i.get("social", {}).get("revelacion", 0.0) for i in items]
    revelacion = max(revel_scores) if revel_scores else 0.0
    marcas_revelacion = []
    for i in items:
        for m in i.get("social", {}).get("marcas_revelacion", []):
            if m not in marcas_revelacion:
                marcas_revelacion.append(m)

    # Los medios que SÍ citaron redes suman: si 3 de 5 medios mencionan el
    # video, la evidencia es más fuerte que si lo menciona uno solo.
    con_evidencia = sum(1 for x in social_scores if x >= UMBRAL_SOCIAL)
    if con_evidencia > 1:
        social += 5.0 * (con_evidencia - 1)

    plataformas = sorted({
        p for i in items for p in i.get("social", {}).get("plataformas", [])
    })
    tiene_video = any(i.get("social", {}).get("tiene_video") for i in items)
    marcadores = []
    for i in items:
        for m in i.get("social", {}).get("marcadores", []):
            if m not in marcadores:
                marcadores.append(m)

    # Video confirmado es lo que más sirve: se puede reaccionar en cámara.
    if tiene_video:
        social += 10.0
    # Multiplataforma = está rebotando por todo lado, no es un post aislado.
    if len(plataformas) > 1:
        social += 6.0 * (len(plataformas) - 1)

    # ------------------------------------------------------------------
    # 2. VIRALIDAD — cuánto se está moviendo
    # ------------------------------------------------------------------
    n_fuentes = len(g["fuentes"])
    cobertura = 9.0 * (n_fuentes ** 0.75)   # pesa menos que antes: la
                                            # cobertura ya no es el eje

    mas_reciente = max(i["fecha"] for i in items)
    horas = (ahora_utc() - mas_reciente).total_seconds() / 3600
    frescura = max(0.0, 20.0 - horas * 1.2)

    engagement = 0.0
    for i in items:
        if i["origen"] == "youtube":
            engagement += min(18.0, i.get("vistas", 0) / 90000)
            engagement += min(7.0, i.get("comentarios", 0) / 800)
        elif i["origen"] == "reddit":
            engagement += min(14.0, i.get("upvotes", 0) / 70)
            engagement += min(7.0, i.get("comentarios", 0) / 35)
    engagement = min(engagement, 30.0)

    viralidad = cobertura + frescura + engagement

    # ------------------------------------------------------------------
    # 3. POTENCIAL DE EPISODIO
    # ------------------------------------------------------------------
    texto = normalizar(" ".join(i["titulo"] for i in items))
    potencial = 0.0
    señales = []
    for palabra, peso in SENALES_PODCAST.items():
        if normalizar(palabra) in texto:
            potencial += peso
            señales.append(palabra)

    # Farándula global: resta. Un tráiler puede tener millones de vistas
    # y seguir sin servir para un episodio sobre Medellín.
    penalizacion = 0.0
    for palabra, peso in PENALIZACION_TEMA.items():
        if normalizar(palabra) in texto:
            penalizacion += peso
    potencial -= penalizacion

    origenes = {i["origen"] for i in items}
    if len(origenes) > 1:
        potencial += 4.0 * (len(origenes) - 1)

    # Los canales paisas definen el tinte: si el tema salió ahí, es del
    # palo que buscamos, aunque ningún medio lo haya levantado todavía.
    if "canal" in origenes:
        potencial += 12.0

    # Sin ancla en Colombia la historia compite en desventaja, PERO el
    # desastre y la polémica valen aunque pasen lejos: una inundación con
    # video engancha igual. Lo que se castiga es la nota extranjera de
    # rutina (una elección en Francia, un dato macro de Japón).
    if not any(normalizar(a) in texto for a in ANCLAS_LOCALES):
        if not any(normalizar(p) in texto for p in ESPECTACULO_UNIVERSAL):
            potencial -= 8.0
            penalizacion += 8.0

    # X solo: señal temprana pero sin confirmar.
    if origenes == {"x"}:
        viralidad *= 0.55
    elif "x" in origenes and len(origenes) > 1:
        potencial += 3.0

    # ------------------------------------------------------------------
    # TOTAL — social manda
    # ------------------------------------------------------------------
    # La revelación pesa más que la popularidad: entre un video con 3
    # millones de vistas y una denuncia que se conoció por una cámara de
    # seguridad, el radar prefiere la segunda.
    total = revelacion * 3.0 + social * 1.2 + viralidad * 0.6 + potencial * 1.6

    return {
        "titulo": principal["titulo"],
        "url": principal["url"],
        "fuentes": sorted(g["fuentes"]),
        "n_items": len(items),
        "items": items,
        "social": round(social, 1),
        "revelacion": round(revelacion, 1),
        "marcas_revelacion": marcas_revelacion[:4],
        "viralidad": round(viralidad, 1),
        "potencial": round(potencial, 1),
        "penalizacion": round(penalizacion, 1),
        "total": round(total, 1),
        "plataformas": plataformas,
        "tiene_video": tiene_video,
        "marcadores": marcadores[:6],
        "señales": señales[:6],
        "origenes": sorted(origenes),
        "fecha": mas_reciente,
    }


def corroborar_con_tendencias(ranking: list, tendencias: list) -> list:
    """
    El trending de YouTube no genera historias, solo las confirma.

    Si una historia del reporte se parece a un video que está en
    tendencias, es señal de que además de tener registro está pegando.
    Suma puntos y lo deja anotado, pero nunca entra sola.
    """
    if not tendencias:
        return ranking

    perfiles = [(t, tokens(t["titulo"])) for t in tendencias]
    for historia in ranking:
        mias = tokens(historia["titulo"])
        for t, suyas in perfiles:
            if similitud(mias, suyas) >= 0.30:
                historia["total"] = round(historia["total"] + 12.0, 1)
                historia["marcadores"] = (
                    historia.get("marcadores", []) + ["también en tendencias YouTube"]
                )[:7]
                break
    return sorted(ranking, key=lambda x: x["total"], reverse=True)


def limitar_por_tema(ranking: list, maximo: int = None) -> list:
    """
    Corta la repetición de un mismo asunto en el reporte.

    Dos historias son "del mismo tema" si comparten alguna palabra
    distintiva: una que aparezca en pocas historias del reporte. Así
    "Nepal" agrupa las cinco notas del terremoto, pero "Medellín" no
    agrupa nada porque está en todas.
    """
    maximo = MAX_POR_TEMA if maximo is None else maximo
    if maximo <= 0 or len(ranking) <= maximo:
        return ranking

    # Frecuencia de cada palabra en el reporte
    palabras_por_historia = [tokens(h["titulo"]) for h in ranking]
    frecuencia = defaultdict(int)
    for p in palabras_por_historia:
        for t in p:
            frecuencia[t] += 1

    # Distintiva = aparece en pocas historias y no es genérica
    techo = max(2, int(len(ranking) * 0.15))

    def distintivas(idx):
        return {
            t for t in palabras_por_historia[idx]
            if frecuencia[t] <= techo and t not in TEMAS_GENERICOS
        }

    aceptadas, marcas, descartadas = [], [], 0
    for idx, historia in enumerate(ranking):
        mias = distintivas(idx)
        if mias:
            repetidas = sum(1 for previas in marcas if mias & previas)
            if repetidas >= maximo:
                descartadas += 1
                continue
        aceptadas.append(historia)
        marcas.append(mias)

    if descartadas:
        print(f"  · {descartadas} historia(s) recortadas por repetir tema",
              file=sys.stderr)
    return aceptadas


def analizar(items: list, umbral_social: float = None, solo_video: bool = False,
             umbral_revelacion: float = None) -> list:
    """
    Agrupa, puntúa y filtra.

    Por defecto descarta las historias sin evidencia de origen social —
    que es el punto del radar. Con umbral_social=0 se ve todo, útil para
    depurar o cuando hay poco volumen.
    """
    grupos = agrupar_historias(items)
    puntuados = [puntuar_grupo(g) for g in grupos]

    if umbral_social is not None and umbral_social > 0:
        puntuados = [p for p in puntuados if p["social"] >= umbral_social]

    # El filtro que define el radar: sin evidencia de que un video destapó
    # la historia, no entra. Una nota "viral" sin registro es otra cosa.
    #
    # Por defecto NO se aplica: es una decisión del reporte, no de la
    # librería. main() pasa UMBRAL_REVELACION explícitamente; quien use
    # analizar() desde afuera decide por su cuenta.
    if umbral_revelacion and umbral_revelacion > 0:
        puntuados = [p for p in puntuados if p["revelacion"] >= umbral_revelacion]
    if solo_video:
        puntuados = [p for p in puntuados if p["tiene_video"]]

    ordenados = sorted(puntuados, key=lambda x: x["total"], reverse=True)
    return limitar_por_tema(ordenados)


# ==========================================================
#  SALIDA
# ==========================================================

def imprimir_consola(ranking: list, stats: dict, top: int = 12):
    R, X, B, D = "\033[91m", "\033[0m", "\033[1m", "\033[2m"

    print()
    print(f"{R}{B}{'━' * 62}{X}")
    print(f"{R}{B}  RADAR 057{X}  ·  Temas calientes en Medellín / Colombia")
    print(f"{D}  {datetime.now().strftime('%d/%m/%Y · %H:%M')}  ·  "
          f"{stats['total']} titulares · {stats['grupos']} historias{X}")
    print(f"{R}{B}{'━' * 62}{X}")
    print()

    if not ranking:
        print("  Sin historias virales en esta ventana.")
        print("  Probá:  --horas 24    (ventana más amplia)")
        print("          --umbral 0    (ver también noticias sin origen social)")
        print()
        return

    for n, t in enumerate(ranking[:top], 1):
        # Barra de calor
        calor = min(10, int(t["total"] / 12))
        barra = R + "█" * calor + X + D + "░" * (10 - calor) + X

        video = f"{R}▶ VIDEO{X} " if t["tiene_video"] else ""
        print(f"  {B}{n:2d}.{X} {barra}  {D}{t['total']:.0f} pts{X}  {video}")
        print(f"      {t['titulo'][:78]}")

        if t["plataformas"]:
            print(f"      {R}◆{X} circulando en: {B}{', '.join(t['plataformas'])}{X}")

        meta = f"{len(t['fuentes'])} fuente{'s' if len(t['fuentes'])>1 else ''}"
        if t["n_items"] > 1:
            meta += f" · {t['n_items']} notas"
        meta += f" · social {t['social']:.0f}"
        print(f"      {D}{meta}{X}")

        if t["marcadores"]:
            print(f"      {D}evidencia: {', '.join(t['marcadores'][:4])}{X}")
        print()

    print(f"{R}{'━' * 62}{X}")
    con_video = sum(1 for t in ranking if t["tiene_video"])
    print(f"{D}  {con_video} de {len(ranking)} historias tienen video circulando{X}")
    print(f"{D}  Ordenado por: señal social > viralidad > potencial{X}")
    print()


def generar_html(ranking: list, stats: dict, ruta: str, top: int = 20):
    filas = []
    for n, t in enumerate(ranking[:top], 1):
        pct = min(100, int(t["total"] / 1.3))
        plats = "".join(
            f'<span class="plat">{escape(pl)}</span>' for pl in t["plataformas"]
        )
        evidencia = "".join(
            f'<span class="sig">{escape(m)}</span>' for m in t["marcadores"][:4]
        )
        video_tag = '<span class="video">▶ VIDEO</span>' if t["tiene_video"] else ""
        fuentes = escape(" · ".join(t["fuentes"][:4]))
        if len(t["fuentes"]) > 4:
            fuentes += f" +{len(t['fuentes']) - 4}"

        hace = (ahora_utc() - t["fecha"]).total_seconds() / 3600
        hace_txt = f"hace {int(hace)}h" if hace >= 1 else "hace minutos"

        filas.append(f"""
      <article class="card">
        <div class="rank">{n:02d}</div>
        <div class="body">
          <a class="title" href="{escape(t['url'])}" target="_blank" rel="noopener">{video_tag}{escape(t['titulo'])}</a>
          <div class="plats">{plats}</div>
          <div class="meta">{fuentes} · {escape(hace_txt)}</div>
          <div class="sigs">{evidencia}</div>
          <div class="bar"><span style="width:{pct}%"></span></div>
          <div class="scores">
            <span class="tot">social <b>{t['social']:.0f}</b></span>
            <span>viralidad <b>{t['viralidad']:.0f}</b></span>
            <span>potencial <b>{t['potencial']:.0f}</b></span>
          </div>
        </div>
      </article>""")

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radar 057 · {datetime.now().strftime('%d/%m %H:%M')}</title>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Space+Mono:wght@400;700&family=Syne:wght@600;700&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0A0A0A;color:#F2EDE4;font-family:'Space Mono',monospace;line-height:1.6;padding:32px 20px 60px}}
.wrap{{max-width:920px;margin:0 auto}}
header{{border-bottom:1px solid #2A2A2A;padding-bottom:24px;margin-bottom:32px;position:relative}}
header::before{{content:'';position:absolute;left:-20px;top:0;bottom:24px;width:3px;background:linear-gradient(180deg,#D12B1F,transparent)}}
.logo{{font-family:'Bebas Neue',sans-serif;font-size:52px;letter-spacing:-1.5px;line-height:1}}
.logo span{{color:#D12B1F}}
.sub{{font-size:11px;letter-spacing:.3em;color:#8A8A8A;text-transform:uppercase;margin-top:4px}}
.stats{{font-size:11px;color:#4A4A4A;letter-spacing:.15em;margin-top:12px}}
.card{{display:flex;gap:18px;background:#141414;border:1px solid #2A2A2A;border-radius:10px;padding:20px 22px;margin-bottom:12px;transition:border-color .2s}}
.card:hover{{border-color:#D12B1F}}
.card:nth-child(-n+3){{border-color:rgba(209,43,31,.4)}}
.rank{{font-family:'Bebas Neue',sans-serif;font-size:34px;color:#D12B1F;line-height:1;min-width:38px}}
.body{{flex:1;min-width:0}}
.title{{font-family:'Syne',sans-serif;font-weight:700;font-size:16px;color:#F2EDE4;text-decoration:none;display:block;line-height:1.4;margin-bottom:8px}}
.title:hover{{color:#FF4D1C}}
.meta{{font-size:11px;color:#6A6A6A;letter-spacing:.05em;margin-bottom:10px}}
.sigs{{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:12px}}
.sig{{font-size:10px;background:rgba(209,43,31,.12);color:#D12B1F;padding:2px 9px;border-radius:20px;letter-spacing:.05em}}
.plats{{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px}}
.plat{{font-size:10px;background:#D12B1F;color:#fff;padding:2px 10px;border-radius:20px;letter-spacing:.08em;font-weight:700}}
.video{{display:inline-block;font-size:10px;background:#FF4D1C;color:#0A0A0A;padding:1px 8px;border-radius:3px;letter-spacing:.1em;font-weight:700;margin-right:8px;vertical-align:middle}}
.bar{{height:3px;background:#222;border-radius:2px;overflow:hidden;margin-bottom:8px}}
.bar span{{display:block;height:100%;background:linear-gradient(90deg,#D12B1F,#FF4D1C)}}
.scores{{display:flex;gap:16px;font-size:10px;color:#5A5A5A;letter-spacing:.1em;text-transform:uppercase}}
.scores b{{color:#8A8A8A;font-weight:700}}
.tot b{{color:#D12B1F}}
footer{{margin-top:40px;padding-top:20px;border-top:1px solid #2A2A2A;font-size:10px;color:#3A3A3A;letter-spacing:.2em;text-transform:uppercase;text-align:center}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="logo">RADAR<span>057</span></div>
    <div class="sub">Virales en redes · Medellín / Colombia</div>
    <div class="stats">{datetime.now().strftime('%d/%m/%Y · %H:%M')} — {stats['total']} titulares · {stats['grupos']} historias virales · {stats.get('con_video',0)} con video · ventana {stats['ventana']}h</div>
  </header>
  {''.join(filas) if filas else '<p style="color:#6A6A6A">Sin historias virales en esta ventana. Probá --horas 24 o --umbral 0</p>'}
  <footer>ADN057 · generado automáticamente</footer>
</div>
</body>
</html>"""

    with open(ruta, "w", encoding="utf-8") as f:
        f.write(html)
    return ruta


# ==========================================================
#  MAIN
# ==========================================================

def main():
    ap = argparse.ArgumentParser(description="Radar 057 — temas virales en Medellín")
    ap.add_argument("--horas", type=int, default=VENTANA_HORAS_DEFAULT,
                    help="ventana de tiempo en horas (default 12)")
    ap.add_argument("--top", type=int, default=12, help="cuántos temas mostrar")
    ap.add_argument("--solo-consola", action="store_true", help="no generar HTML")
    ap.add_argument("--sin-x", action="store_true",
                    help="saltar X/Nitter (útil si las instancias están lentas)")
    ap.add_argument("--umbral", type=float, default=UMBRAL_SOCIAL,
                    help=f"señal social mínima (default {UMBRAL_SOCIAL}; usá 0 para ver todo)")
    ap.add_argument("--solo-video", action="store_true",
                    help="solo historias con video confirmado circulando")
    ap.add_argument("--todo", action="store_true",
                    help="incluir tambien las noticias solo virales, sin "
                         "evidencia de que un video las haya destapado")
    ap.add_argument("--salida", default="radar057.html", help="ruta del HTML")
    args = ap.parse_args()

    print("\n  Recogiendo señales...", file=sys.stderr)

    items = []
    print("  · Google News", file=sys.stderr)
    items += recoger_google_news(args.horas)
    print("  · Medios locales", file=sys.stderr)
    items += recoger_medios_locales(args.horas)
    print("  · Reddit Colombia", file=sys.stderr)
    items += recoger_reddit(args.horas)

    if not args.sin_x:
        items += recoger_x(args.horas)
    else:
        print("  · X omitido (--sin-x)", file=sys.stderr)

    print("  · Canales paisas (YouTube RSS)", file=sys.stderr)
    items += recoger_canales_youtube(args.horas)

    # El trending de YouTube ya NO entra como historia: un video popular
    # no es una noticia destapada por un video. Se usa solo para
    # corroborar — si una historia del reporte también está pegando en
    # YouTube, suma puntos, pero no genera entrada propia.
    tendencias = []
    if YOUTUBE_API_KEY:
        print("  · YouTube (corroboración)", file=sys.stderr)
        tendencias = recoger_youtube()
    else:
        print("  · YouTube omitido (sin YT_API_KEY)", file=sys.stderr)

    # Dedupe exacto por URL
    vistos, unicos = set(), []
    for i in items:
        clave = i["url"] or i["titulo"]
        if clave not in vistos:
            vistos.add(clave)
            unicos.append(i)

    ranking = analizar(unicos, umbral_social=args.umbral,
                       solo_video=args.solo_video,
                       umbral_revelacion=0.0 if args.todo else UMBRAL_REVELACION)
    ranking = corroborar_con_tendencias(ranking, tendencias)
    stats = {
        "total": len(unicos),
        "grupos": len(ranking),
        "ventana": args.horas,
        "con_video": sum(1 for t in ranking if t["tiene_video"]),
    }

    imprimir_consola(ranking, stats, top=args.top)

    if not args.solo_consola:
        ruta = generar_html(ranking, stats, args.salida)
        print(f"  Reporte HTML: {os.path.abspath(ruta)}\n")


if __name__ == "__main__":
    main()
