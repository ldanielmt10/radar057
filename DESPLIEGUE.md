# Desplegar Radar 057 gratis

## Respuesta corta

**GitHub Actions.** Es gratis, corre cada 12 horas sin restricción y publica
el reporte en una URL propia. Ya está todo configurado en este repo.

**Vercel no sirve** para este caso. Las razones, abajo.

---

## Por qué Vercel no funciona

Vercel es excelente para sitios y APIs, pero este bot es una tarea programada
que hace muchas peticiones de red. Choca con tres límites del plan gratuito:

| Límite Hobby | El bot necesita | Resultado |
|---|---|---|
| Cron **1 vez al día** máximo | 2 veces al día (cada 12 h) | ❌ Rechazado al desplegar |
| Timeout **10 segundos** | ~20 peticiones a feeds RSS | ❌ Se corta a la mitad |
| Sin disco persistente | Guardar el HTML | ❌ Se pierde entre corridas |

El primero es el que mata la idea: Vercel **rechaza el deploy** si el cron
dispara más de una vez al día. Sale el error *"Hobby accounts are limited to
daily Cron Jobs"*. No es algo que se pueda esquivar con configuración.

Se podría hacer funcionar con un scheduler externo apuntando a la API route,
pero seguirías peleando con el timeout de 10 s. No vale la pena.

---

## Comparativa de opciones gratuitas

| Plataforma | Cada 12 h | Timeout | Reporte web | Veredicto |
|---|---|---|---|---|
| **GitHub Actions** | ✅ Sí | 6 horas | ✅ Pages | ⭐ **La opción** |
| Vercel Hobby | ❌ 1×/día | 10 s | ✅ | No sirve |
| Netlify Free | ❌ Sin cron nativo | 10 s | ✅ | No sirve |
| Render Free | ⚠️ Cron es de pago | — | ✅ | No sirve |
| PythonAnywhere Free | ❌ 1 tarea/día | — | ⚠️ | Limitado |
| **Tu propio PC** | ✅ Sí | Sin límite | Local | ✅ Buena alternativa |

Ya tenés el `.bat` y las instrucciones del Programador de tareas en el README
si preferís correrlo en el PC del estudio. Funciona igual de bien y no depende
de nadie.

---

## Configurar GitHub Actions — paso a paso

### 1. Subir el proyecto a GitHub

```bash
cd carpeta-del-radar
git init
git add .
git commit -m "Radar 057"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/radar057.git
git push -u origin main
```

### 2. Elegir la variante según el repo

El proyecto trae dos workflows. **Dejá solo uno.**

**Repo público** → quedate con `radar.yml`, borrá `radar-privado.yml`.
El reporte se publica en `https://TU_USUARIO.github.io/radar057/`

**Repo privado** → quedate con `radar-privado.yml`, borrá `radar.yml`.
El reporte queda descargable desde la pestaña **Actions**, se guarda 90 días.

> GitHub Pages en repos privados requiere plan pago. Por eso las dos variantes.

### 3. Si el repo es público: activar Pages

1. Repo → **Settings** → **Pages**
2. En *Source*, elegí **GitHub Actions**
3. Listo

### 4. Agregar la API key de YouTube (opcional)

1. Repo → **Settings** → **Secrets and variables** → **Actions**
2. **New repository secret**
3. Nombre: `YT_API_KEY` · Valor: tu clave
4. El workflow ya la lee sola

Sin esto el bot funciona igual, solo sin la sección de YouTube.

### 5. Probarlo ya mismo

No esperes 12 horas. Andá a **Actions** → *Radar 057* → **Run workflow**.
Corre en 1–2 minutos.

---

## Horarios

El cron está en `0 11,23 * * *` — GitHub usa **UTC siempre**.

Colombia es UTC-5 todo el año (no hay horario de verano), así que:

| UTC | Hora Colombia |
|---|---|
| 11:00 | **06:00** |
| 23:00 | **18:00** |

Para cambiarlo, editá la línea `- cron:` en el workflow y sumale 5 horas a la
hora local que querés.

Ejemplos:
- Reporte a las 7 am y 7 pm → `0 12,0 * * *`
- Solo antes de grabar, miércoles 5 pm → `0 22 * * 3`

---

## Cosas que conviene saber

**Los tests corren antes de publicar.** Si tocás los pesos del scoring y
rompés algo, el workflow falla y no publica un reporte malo. Vas a ver el
error en la pestaña Actions.

**GitHub apaga los workflows programados tras 60 días sin actividad** en el
repo. Si el radar deja de correr solo, entrá al repo y hacé cualquier commit.
También te llega un mail avisando antes de que pase.

**El cron de GitHub puede atrasarse 10–30 minutos** en horas pico. Para una
cadencia de 12 horas da igual, pero no esperes precisión de reloj.

**Si el repo es público, el reporte también lo es.** No hay nada sensible en
él — son titulares de prensa — pero tenelo en cuenta.

**Consumo de cuota:** en repos públicos, Actions es ilimitado. En privados
tenés 2.000 minutos/mes gratis y este bot usa ~120. Sobra muchísimo.

---

## Si algo falla

**El workflow no aparece** — los archivos tienen que estar exactamente en
`.github/workflows/`. Revisá que la carpeta empiece con punto.

**Falla en el paso de Pages** — casi siempre es que el repo es privado, o que
falta poner *Source: GitHub Actions* en Settings → Pages.

**Falla en los tests** — la lógica del scoring se rompió con algún cambio.
Corré `python test_social.py` local para ver qué se quebró.

**El reporte sale vacío** — puede que no haya pasado nada viral en esas 12
horas. Probá bajar el umbral en el workflow: cambiá el comando a
`python radar057.py --horas 24 --umbral 3 --salida public/index.html`
