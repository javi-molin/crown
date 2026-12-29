# CROWN

Panel y robot para publicar rápido sobre certámenes de belleza. El robot busca a las candidatas, sus fotos oficiales, sus datos y sus redes, y guarda lo que publican. El panel lo muestra ordenado y listo para descargar.

**Panel:** https://javi-molin.github.io/crown/

## Qué hay en el panel

Cinco secciones, abajo en el teléfono y arriba en el computador: **Hoy** (resumen, calendario, avisos), **Ideas** (sugerencias, teleprompter, mi lista), **Material** (novedades, looks, tomas, historias), **Concursos** (fechas, candidatas, Chile, noticias) y **Perfil** (mis cuentas, marca, estado).

| Pantalla | Para qué sirve |
|---|---|
| Hoy | La portada: qué grabar primero y cuánto tiempo queda, la agenda, el material nuevo y la meta de la semana. |
| Novedades | Lo último, ordenado por día, luego por concurso y luego por persona. La concentración en curso va siempre arriba. |
| Sugerencias | Cinco listas: grabar hoy, con más tiempo, expirados (con hasta cuándo se rescatan y cómo), sin fecha y en proceso. Cada tarjeta abre la página de esa propuesta. |
| Propuesta | Punteo, guion completo por partes (se pueden quitar y editar; calcula la duración), qué mostrar, fuentes, y un lugar para guardar su video y su portada. Los archivos se comprimen en el teléfono y se respaldan en Google Drive. |
| Calendario | Todo lo que tiene fecha en los concursos seguidos y en Chile, en hora chilena. También se puede suscribir desde el teléfono (`calendario.ics`). |
| Avisos | Lo importante que pasó, y la activación de las notificaciones en el teléfono. |
| Chile | Nacionales y regionales: candidatas, nombres que suenan con su fuente, fechas y titulares. |
| Looks | Los looks de cada concentración, una tarjeta por candidata: por día o por prueba (traje típico, gala, entrevista…). |
| Tomas | Los videos oficiales recortados en vertical por candidata (cuerpo entero, medio cuerpo, primer plano, pasarela), tu ranking en orden y la descarga. |
| Historias | Ronda diaria: abre una por una las historias de las candidatas y recuerda cuáles ya viste. Con HikerAPI activado, también las guarda. |
| Candidatas | Ficha de cada una: foto oficial, edad, ciudad, estatura, ocupación, redes y todas sus publicaciones. |
| Concursos | Calendario día a día, etapas, pases directos y puntajes de cada concurso, con sus fuentes. |
| Mi lista | Lo que marcaste con la estrella: por editar → listo → publicado. Se guarda solo en ese teléfono. |
| Noticias | Titulares de certámenes por concurso. |
| Teleprompter | Tu guion en pantalla y el estudio del nicho. |
| Estado | Qué fuente funciona y cuál falló en la última vuelta. |

## Cómo está armado

```
config/      lo que tú puedes cambiar: concursos, límites, cuentas a mano, países
crown/       el robot
  wiki.py        candidatas, fechas y resultados (Wikipedia)
  oficial.py     fotos y fichas de las webs oficiales
  wikidata.py    redes registradas en Wikidata
  instagram.py   API oficial de Instagram: descubre cuentas y lee publicaciones
  looks.py       día y prueba de cada look de una concentración
  agenda.py      calendario de cada concurso: anuncios, afiches, Wikipedia y lo que se publica
  historias.py   historias de Instagram (opcional, con HikerAPI)
  otras.py       TikTok, YouTube y Google Noticias
  chile.py       nacionales chilenos: titulares, cuentas y nombres nuevos
  marketing.py   sugerencias con hora límite y medición de cuentas de referencia
  guiones.py     el guion completo y el punteo de cada sugerencia
  calendario.py  fechas de todos los concursos en hora de Chile
  avisos.py      qué merece una notificación, y su envío cifrado al teléfono
  archivo.py     guarda fotos y videos
  espacio.py     pasa a zip las fotos antiguas y mantiene liviana la rama de fotos
  github.py      publica los datos y los archivos
  panel.py       prepara los archivos que lee el panel
  ciclo.py       una vuelta completa, en orden
  tomas/         recorta los videos oficiales y los asigna a cada candidata (flujo aparte: tomas.yml)
    fuentes.py     qué falta por recortar: piezas de una sola candidata y transmisiones completas
    ver.py         cortes de cámara, caras seguidas en el tiempo y texto de bandas y pantallas
    quien.py       de quién es cada toma
    corte.py       qué momentos valen, encuadre y exportación
    taller.py      la cola, las correcciones y lo que se publica
assets/      el panel (index.html, app.js, styles.css)
datos/       datos iniciales; el panel los usa solo si el robot aún no publicó
data/        datos del sistema anterior; ya no se usan
tests/       pruebas
```

Dónde queda cada cosa:

- **Rama `data`**: los datos. Es un solo commit que se reemplaza, así el repositorio no crece.
- **Rama `media`**: miniaturas (640 px) y fotos en alta de los últimos 14 días (`foto_alta_dias`). Se publica sin historial, porque git guardaría para siempre lo que se quita.
- **Releases `fotos-<mes>`**: un zip por candidata con sus fotos en alta más antiguas. No se borran.
- **Releases `videos-AAAA-MM`**: los videos. Se borran a los 60 días.
- **Releases `videos-tomas-<edición>`**: las tomas recortadas. Su índice está en `tomas/<edición>.json`, en la rama `media`.

### Almacenamiento

GitHub recomienda no pasar de 5 GB por repositorio y pide no superar 10. Los archivos de Releases no cuentan en ese peso. `crown/espacio.py` mantiene la rama `media` bajo control:

1. En cada vuelta pasa a zip fotos en alta de más de 14 días, durante 200 segundos como máximo.
2. Solo da por guardado un zip si GitHub confirma el mismo peso. Recién entonces la publicación apunta al zip.
3. Con los datos ya publicados, la rama se vuelve a publicar sin esas fotos. Si iban a salir más de tres cuartos de los archivos, se detiene y avisa.
4. Si la rama pasa de 5 GB, las fotos se guardan a los 7 días en vez de 14.

La pantalla Estado muestra cuánto ocupa todo. GitHub limpia por su cuenta lo que ya no se usa, así que el tamaño que informa para el repositorio puede tardar en bajar.

En el teléfono se guardan como máximo 900 miniaturas y 60 fotos en alta, unos 60 MB.

## Tareas comunes

**Corregir o agregar el Instagram de una candidata.** Abre su ficha y toca "Corregir Instagram" (o "Agregar Instagram"). Se abre un aviso en GitHub ya escrito; envíalo y el robot lo aplica en la siguiente vuelta. También puedes escribirlo en `config/cuentas.json`.

**Agregar un concurso.** Copia un bloque en `config/concursos.json` y cambia el nombre, la página de Wikipedia (`{y}` es el año) y sus cuentas. Las candidatas aparecen solas.

**Ajustar una concentración.** En `config/pruebas.json` están las pruebas comunes y las palabras que las delatan. En `ediciones` puedes fijar la fecha de inicio y agregar eventos propios, como está hecho con Miss Cosmo 2026. Si un look quedó en la prueba equivocada, cámbialo al abrirlo (se guarda en ese dispositivo).

**Corregir el calendario o el formato de un concurso.** Está en `config/formatos.json`. Lo escrito ahí manda sobre lo que el robot encuentra solo.

**Actualizar Chile.** Las fichas (fechas, candidatas, nombres que suenan) están en `config/chile.json`. Cada persona lleva un nivel (`confirmada`, `abierta`, `mencionada`, `finalista`, `descartada`), la fecha y el enlace a su fuente. Los titulares y las publicaciones de las cuentas nacionales llegan solos, y el robot avisa cuando dos medios asocian un nombre nuevo a una candidatura.

**Sumar cuentas de referencia o ideas propias.** Las cuentas que el robot mide están en `config/referentes.json`. Las ideas trabajadas a mano, con su fecha de inicio y de caducidad, en `config/banco.json`. Los videos que no dependen de la fecha están en `assets/atemporales.json`: el panel los lee directo, sin esperar al robot, y `orden` marca los nueve de la primera tanda. En ambos, `resumen` es el punteo y `partes` el guion: `t` título, `m` qué mostrar, `x` lo que se dice (entre [corchetes], lo que completa quien graba).

**Google Drive.** `assets/comprimir.js` deja cada video en 1080 de ancho (HEVC a 6 Mbps, o H.264 a 8 Mbps si el navegador no codifica HEVC) y copia el audio tal cual; si no baja al menos un 25%, guarda el original. `assets/nube.js` lo sube a la carpeta CROWN con el permiso `drive.file`, que solo da acceso a lo que crea el panel. Necesita un ID de cliente web de Google Cloud (es público, va en `CLIENTE`); el secreto no se usa y no debe guardarse aquí. `assets/vendor/mediabunny.js` es una compilación de esa biblioteca (MPL 2.0) con esbuild.

**Mi perfil.** `config/perfil.json` dice qué cuenta es la propia y cuántos videos por semana son la meta. `crown/mio.py` la mide en cada vuelta y guarda la historia en `mio.json` (rama `data`); la pantalla está en `assets/miperfil.js`. Las vistas, el alcance, los guardados y el tiempo de visualización de Instagram aparecen solos cuando `IG_TOKEN` incluye la página de Facebook de esa cuenta: se genera de nuevo la llave marcando las dos páginas. `IG_USER_ID` no cambia.

**Notificaciones.** Se activan en la pestaña Avisos, desde el teléfono (en iPhone, primero hay que guardar CROWN en la pantalla de inicio). El panel crea una clave que se pega una vez en el secreto `AVISOS`: contiene la dirección del teléfono, así que no va al repositorio. El robot decide en `crown/avisos.py` y el flujo `avisos.yml` envía. De 23:00 a 8:00 solo suenan finales y ganadoras.

**Tomas de video.** El robot detecta los videos oficiales de una sola candidata en una prueba y despierta el flujo `tomas.yml`, que los baja, confirma quién es, recorta y publica por tandas. Cada toma se confirma con al menos una prueba además del título: la cara contra su foto oficial, o el país leído en la banda o en la pantalla. Lo que no se puede confirmar queda en "Por revisar"; al corregirlo se abre un aviso de GitHub ya escrito (`toma …`).

Para una transmisión completa, la pestaña Tomas tiene dos caminos: intentar con el video de YouTube (un solo pedido normal; si YouTube pide iniciar sesión, el robot lo dice y no insiste) o pegar un enlace al archivo (Google Drive abierto a cualquiera con el enlace, o un enlace directo). También se puede hacer en un computador con Python, git y ffmpeg, sin publicar nada:

```bash
pip install -r requirements.txt -r requirements-tomas.txt
python -m crown.tomas archivo "transmision.mp4" mcosmo-2026 bano --en Tomas
```

Los umbrales de `quien.py` se midieron con 70 videos oficiales de Miss Cosmo 2026 mezclados como si fueran una sola transmisión: 318 de 336 apariciones bien asignadas, 17 sin asignar y 1 equivocada; las 70 candidatas quedaron reconocidas al menos una vez.

**Marca y portadas.** La pestaña Marca vive en `assets/marca.js`: series, textos y el generador de portadas. Los distintivos de cada concurso y los colores están en `assets/coronas.js`; para sumar un concurso se agrega su dibujo en `FORMAS` y su ficha en `DISTINTIVOS`.

**Guardar historias automáticamente.** La API oficial no entrega historias de otras cuentas. El robot puede leerlas con [HikerAPI](https://hikerapi.com), un servicio externo de pago por uso que Instagram no autoriza. Agrega tu clave como secreto `HIKER_KEY` en Settings → Secrets → Actions. Solo lee las concentraciones en curso, cada 8 horas y con tope mensual (`config/ajustes.json`). Sin ese secreto, esta parte queda apagada.

**Cambiar límites** (días que se guarda un video, tamaño máximo, frecuencia): `config/ajustes.json`.

## Límites que no dependen del robot

- La API de Instagram solo deja leer cuentas de creador o empresa. Las personales aparecen en la ficha, pero hay que abrirlas a mano.
- No entrega historias de otras cuentas, ni el archivo de los reels con música protegida. Esos quedan con portada, texto y enlace.
- De TikTok y YouTube se guarda la ficha y el enlace, no el video. La excepción son las tomas: los videos oficiales de TikTok de cada candidata.
- YouTube suele pedir iniciar sesión para bajar un video desde un servidor. Cuando pasa, la transmisión completa necesita que alguien aporte el archivo.
- El repositorio es público: lo archivado también. El material es de sus autoras; "Copiar texto con crédito" agrega la mención.

## Desarrollo

```bash
python -m unittest            # pruebas sin internet
python -m crown revisar       # lee una muestra de cada fuente, sin escribir nada
python -m crown vuelta --sin-publicar
python -m http.server 8000    # panel en http://localhost:8000
```

El robot necesita los secretos `IG_TOKEN` e `IG_USER_ID` en Settings → Secrets → Actions.
