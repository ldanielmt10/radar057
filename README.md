# RADAR 057

Detector de **historias que explotaron en redes** — Medellín / Colombia.
Para **ADN057**.

No es un lector de noticias. El radar busca específicamente lo que se volvió
viral en redes sociales y **tiene un video circulando**: la nota donde un
medio cita el TikTok, incrusta el post de Instagram o describe el clip que
está dando vueltas.

Una noticia institucional que cubrieron 6 medios pero que nadie compartió
en redes **no aparece en el reporte**. Ese es el punto.

---

## Desplegar en la nube (gratis)

El bot puede correr solo en **GitHub Actions** cada 12 horas y publicar el
reporte en una URL. Está todo configurado en `.github/workflows/`.

Ver **[DESPLIEGUE.md](DESPLIEGUE.md)** para el paso a paso.

> **Vercel no sirve para esto** — su plan gratuito limita los cron a una vez
> por día y corta las funciones a los 10 segundos. El detalle está en
> DESPLIEGUE.md.

---

## Instalación (una sola vez)

```bash
pip install -r requirements.txt
```

Eso es todo. No necesita API keys para funcionar.

---

## Uso

```bash
python radar057.py                  # últimas 12 h · solo historias virales
python radar057.py --solo-video     # solo las que tienen video confirmado
python radar057.py --horas 24       # ventana más amplia
python radar057.py --umbral 0       # ver TODO, incluso lo no-viral
python radar057.py --umbral 15      # más estricto: solo lo muy viral
python radar057.py --top 20         # mostrar más temas
python radar057.py --sin-x          # saltar X si Nitter está lento
python radar057.py --solo-consola   # sin generar HTML
```

**El más útil antes de grabar:** `python radar057.py --solo-video`
Te deja solo las historias con video circulando — las que pueden reaccionar
en cámara.

En Windows también podés hacer doble clic en **`radar057.bat`** — corre el
radar y abre el reporte en el navegador.

---

## Cómo detecta que algo es viral

El radar busca tres tipos de evidencia dentro del **cuerpo del artículo**,
no solo en el titular:

**1. Links incrustados a plataformas** — la evidencia más dura.
Si la nota tiene un `<a href="tiktok.com/...">` adentro, hay un video real
detrás. Detecta TikTok, Instagram, X, YouTube, Facebook, Twitch y Kick.

**2. Frases que delatan origen social**
"se hizo viral", "el video que", "circula en redes", "quedó grabado",
"millones de reproducciones", "los internautas reaccionaron"… unas 38 frases
que usan los medios colombianos cuando la historia viene de redes.

**3. Presencia cruzada**
La misma historia apareciendo en noticias *y* en Reddit *y* en X al mismo
tiempo. Eso es rebote real, no una nota aislada.

### Agrupación por link compartido

Si dos medios titulan *completamente distinto* la misma historia pero ambos
incrustan el **mismo link de TikTok**, el radar los agrupa igual. El link no
miente, el titular sí puede variar.

Esto importa porque la prensa colombiana titula el mismo video de formas muy
distintas — "el video del tatuador paisa" vs "insólito gesto en el centro".
Sin esta lógica quedarían como dos historias separadas y ninguna rankearía.

### Los tres puntajes

| Puntaje | Qué mide | Peso |
|---|---|---|
| **Social** | Evidencia de que explotó en redes | ×2.5 |
| **Viralidad** | Cobertura, frescura, engagement | ×0.7 |
| **Potencial** | Qué tan bueno es para un episodio | ×1.8 |

Social manda. Una historia con un solo medio pero con video de TikTok
confirmado rankea muy por encima de un decreto cubierto por cinco diarios.

En el reporte, las historias con video llevan la etiqueta **▶ VIDEO** y las
plataformas donde está circulando aparecen como badges rojos.

### Ajustar la sensibilidad

Si el reporte sale muy vacío, bajá el umbral con `--umbral 3`.
Si sale mucho ruido, subilo con `--umbral 15`.
El default es 6.

## Agendar cada 12 horas

### Windows (Programador de tareas)

1. Abrí **Programador de tareas** → *Crear tarea básica*
2. Nombre: `Radar 057`
3. Desencadenador: **Diariamente**, hora de inicio `07:00`
4. Acción: **Iniciar un programa**
   - Programa: la ruta completa a `radar057.bat`
5. Terminá el asistente, después buscá la tarea en la lista,
   clic derecho → **Propiedades** → pestaña **Desencadenadores** →
   *Editar* → marcá **Repetir cada: 12 horas**, durante *1 día*
6. Aceptar

Vas a tener el reporte listo a las 7am y a las 7pm.

### Alternativa sin agendar

Dejá el `.bat` en el escritorio y hacé doble clic antes de cada grabación.
Igual de útil y sin configurar nada.

---

## Agregar YouTube (opcional)

El bot funciona sin esto, pero YouTube agrega buena señal de tendencias.

1. Andá a [console.cloud.google.com](https://console.cloud.google.com)
2. Creá un proyecto → *APIs y servicios* → habilitá **YouTube Data API v3**
3. *Credenciales* → **Crear credenciales** → *Clave de API*
4. Copiá la clave y pegala en `radar057.bat`:

```bat
set YT_API_KEY=AIzaSy...tu_clave
```

La cuota gratuita es de 10.000 unidades/día. El bot usa ~5 por corrida,
así que corriendo cada 12h no te vas a acercar ni al 1%.

---

## Personalizar

Todo lo editable está arriba del archivo `radar057.py`:

| Qué | Dónde | Para qué |
|---|---|---|
| `QUERIES_NOTICIAS` | línea 57 | Qué busca en Google News |
| `RSS_MEDIOS` | línea 70 | Medios locales que revisa |
| `SUBREDDITS` | línea 80 | Subreddits colombianos |
| `NITTER_INSTANCIAS` | línea 90 | Espejos de X (actualizar si mueren) |
| `BUSQUEDAS_X` | línea 98 | Qué busca en X |
| `CUENTAS_X` | línea 106 | Cuentas de X que vigila |
| `MARCADORES_SOCIALES` | línea 120 | Frases que delatan origen viral |
| `DOMINIOS_SOCIALES` | línea 148 | Plataformas que detecta en links |
| `UMBRAL_SOCIAL` | línea 163 | Qué tan estricto es el filtro |
| `SENALES_PODCAST` | línea 168 | Palabras que suman potencial |
| `RUIDO` | línea 188 | Temas que descarta |

Si notás que se le escapan historias virales, agregá la frase que usó el
medio a `MARCADORES_SOCIALES`. Es el diccionario que más conviene ir
engordando con el uso real.

Si querés que el radar pese más los temas de tatuajes o de creadores,
subí el número en `SENALES_PODCAST`. Si algo aparece mucho y no sirve,
agregalo a `RUIDO`.

---

## X (Twitter)

Está incluido, pero por una vía indirecta que conviene entender.

X cerró la lectura gratuita de su API. El plan Basic — el mínimo que permite
buscar y leer posts — cuesta **100 USD/mes**. No hay tier gratuito de lectura.

Así que el radar usa **Nitter**: espejos públicos de X que exponen RSS sin
API key. El bot prueba varias instancias y se queda con la primera que
responda. Si todas están caídas, salta X y sigue con las demás fuentes.

**Lo que hay que saber:** las instancias de Nitter se caen seguido. Algunas
duran meses, otras semanas. Si notás que X nunca aparece en el reporte,
buscá instancias vivas en [status.d420.de](https://status.d420.de) y
actualizá la lista `NITTER_INSTANCIAS` en el script.

Si te está poniendo lento el radar, corré con `--sin-x`.

### Cómo pesa X en el ranking

X es señal *temprana* pero ruidosa — un tuit suelto no prueba nada. Por eso:

- Si un tema aparece **solo en X**, se le descuenta 45% de viralidad
- Si X **confirma** algo que ya está en noticias, suma puntos extra

Eso segundo es lo valioso: cuando una historia está en los medios *y* la
gente está tuiteando de eso, ahí sí está pegando en la calle de verdad.

---

## Facebook — por qué no está

Meta cerró el acceso público después de Cambridge Analytica y no lo va a
reabrir. La Graph API solo permite leer páginas que vos administrás — no hay
forma legítima de ver tendencias generales ni contenido público de terceros.

Cualquier herramienta que prometa "trending de Facebook" está scrapeando
contra los términos de servicio, con riesgo de bloqueo de IP o de cuenta.

**La buena noticia:** los medios colombianos publican en Facebook lo mismo
que sale en su RSS. Ese contenido el radar ya lo está capturando por la vía
directa. No te estás perdiendo la historia, solo el conteo de reacciones.

---

## TikTok e Instagram — tampoco están

Misma situación, sin API pública de tendencias. Todo lo que promete eso es
scraping frágil que se rompe cada pocas semanas, o un servicio pago
(Apify, Bright Data — unos 30–50 USD/mes).

**Lo práctico:** el radar cubre noticias, Reddit, X y YouTube, que es donde
las historias aparecen *primero*. Para TikTok lo más eficiente sigue siendo
revisar la pestaña de tendencias 5 minutos antes de grabar.

Si más adelante quieren TikTok automatizado, la vía realista es contratar
Apify y conectarlo al mismo script.

---

## Resumen de fuentes

| Fuente | Estado | Costo | Confiabilidad |
|---|---|---|---|
| Google News | ✅ Incluido | Gratis | Alta |
| Medios locales (RSS) | ✅ Incluido | Gratis | Alta |
| Reddit Colombia | ✅ Incluido | Gratis | Alta |
| YouTube tendencias | ✅ Opcional | Gratis con key | Alta |
| X (Twitter) | ✅ Vía Nitter | Gratis | Media — depende de instancias |
| Facebook | ❌ No viable | — | API cerrada |
| TikTok | ❌ No viable | ~40 USD/mes | Solo con servicio pago |
| Instagram | ❌ No viable | ~40 USD/mes | Solo con servicio pago |

---

## Si algo falla

**"Sin resultados"** — probá `--horas 24`. Puede que en esa ventana no haya
pasado nada relevante, sobre todo de madrugada.

**Un medio tira error** — el bot lo salta y sigue con los demás. Los medios
cambian sus URLs de RSS de vez en cuando; si uno queda muerto por semanas,
borralo de `RSS_MEDIOS` o buscá la URL nueva.

**Reddit devuelve 429** — estás corriendo el bot muy seguido. Reddit limita
por IP. Cada 12 horas no da problema.
