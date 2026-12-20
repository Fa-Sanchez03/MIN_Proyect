# PROGRESO — Museo virtual MIN, Sala Popol Vuh

> Leer este archivo al iniciar cada sesión y actualizarlo al terminar cada paso.
> Última actualización: 2026-12-20 (compresión hecha).

## Estado actual (para retomar en un chat nuevo)

**Archivo .blend más reciente: `museo_parte16.blend`** (etapas 1–3 regeneradas el 2026-12-20 con las correcciones de normales y de texturas).

| Archivo | Lo genera | Estado |
|---|---|---|
| museo_parte12.blend | original del equipo | **intocable** |
| museo_parte13.blend | copia exacta de la parte 12 | entrada de la etapa 1 |
| museo_parte14.blend | `scripts/etapa1_organizar.py` | ✅ al día |
| museo_parte15.blend | `scripts/etapa2_uvs.py` | ✅ al día (regenerada; ninguna pieza con islas encimadas) |
| museo_parte16.blend | `scripts/etapa3_config_horneado.py` | ✅ al día (también regeneró `datos/horneado.json`) |
| horneado/<7 atlas de sala>.png | `scripts/hornear.py -- sala` | ✅ horneados el 2026-12-20 con la parte 16 (38 min) |
| horneado/piezas/ (185 PNG + `resumen.json`) | `scripts/hornear.py -- piezas` | ✅ 2026-12-20 |
| horneado/piezas_final/{alta,baja}/ + `texturas.json` | `scripts/reducir_texturas.py` | ✅ 2026-12-20 |
| exportar/ (`sala.glb`, `piezas/{baja,alta}/`, `posiciones.json`) | `scripts/exportar.py` | ✅ 2026-12-20, **sin comprimir** |
| web/piezas.json | `scripts/generar_piezas_json.py` | ✅ 2026-12-20 |
| web/sala.glb, web/piezas/{baja,alta}/ (comprimidos) | `scripts/comprimir.ps1` | ✅ 2026-12-20 (Draco + KTX2, 9.7 min) |
| web/index.html, web/css/, web/js/ (visor) | a mano | ✅ 2026-12-20, probado en navegador de escritorio y vista de celular; **VR sin probar en un Quest** |

**Dónde quedamos**: pasos 8 (compresión) y 9 (visor) hechos y probados en local. Lo que sigue: decidir si se hace el script para meter escaneos (`agregar_escaneo.ps1`, propuesto; ver "Escaneos del museo"), arreglar el texto del panel `Poster_PopolVuh` (ver Pendientes) y publicar (paso 10). VR sin probar en un Quest.

Si algo cambia en una etapa anterior, hay que rehacer en cadena lo que sigue: horneado → `reducir_texturas.py` → `exportar.py` → `generar_piezas_json.py` → compresión.

Los scripts se niegan a sobrescribir un .blend existente. Para regenerar una etapa, primero hay que borrar a mano su archivo de salida (solo las partes 14, 15 y 16, nunca la 12 ni la 13).

## Siguientes pasos (en orden)

Pasos 1–5 hechos el 2026-12-20 (etapas 2 y 3 regeneradas, sala horneada, comparada y revisada; ver "Horneado de la sala" más abajo). Si hay que repetirlos:
`& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b museo_parte14.blend --python scripts/etapa2_uvs.py`, luego `… -b museo_parte15.blend --python scripts/etapa3_config_horneado.py`, luego `… -b museo_parte16.blend --python scripts/hornear.py -- sala > reportes/hornear_sala.log 2>&1` (**~38 min**, en segundo plano) y `… --python scripts/comparar_horneado.py -- sala <Camara_Fondo|Camara_Pasillo>`.

6. ✅ **Horneado de piezas** (2026-12-20): `… -b museo_parte16.blend --python scripts/hornear.py -- piezas > reportes/hornear_piezas.log 2>&1` (~15 min). Ver "Horneado de piezas" más abajo.
7. ✅ **Texturas finales de piezas** (2026-12-20): `… -b museo_parte16.blend --python scripts/reducir_texturas.py` (~4.5 min) → `horneado/piezas_final/{alta,baja}/` y `texturas.json`. Ver "Texturas finales de piezas" más abajo.
8. ✅ **Exportar y comprimir** (2026-12-20): GLB crudos listos (`… -b museo_parte16.blend --python scripts/exportar.py`) y `web/piezas.json` (`… -b --factory-startup --python scripts/generar_piezas_json.py`). Falta comprimir con Draco + KTX2 (instalar Node.js + gltf-transform). Ver "Exportación".
   Compresión hecha con `powershell -ExecutionPolicy Bypass -File scripts/comprimir.ps1` (opcional `-Solo sala` o `-Solo piezas`); ver "Compresión". Plan original: `exportar/sala.glb` → `web/sala.glb` y `exportar/piezas/{baja,alta}/` → `web/piezas/{baja,alta}/`, con `gltf-transform` (Draco para la geometría y KTX2 para las texturas: ETC1S para color/atlas de la sala, UASTC para normales). Revisar a ojo después que el color de la sala no cambie (ETC1S puede dejar bandas; si pasa, UASTC). Decidir con prueba en el Quest si los atlas de sala bajan a 2048.
9. ✅ **Visor three.js** (2026-12-20): `web/index.html` + `web/js/` + `web/css/`. Probar en local: `& "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe" scripts/servidor_local.py` y abrir http://localhost:8000. Ver "Visor three.js" más abajo. Pendiente: probar la VR en un Quest (necesita HTTPS: se puede probar ya publicado en GitHub Pages).
10. **Al final**: instalar Git, crear el repositorio y publicar en GitHub Pages. Decisión del equipo: Git no se instala antes de eso.

## Herramientas
- Blender 5.2.4 LTS en `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` (no está en el PATH). Siempre en modo consola (`-b`); no hace falta abrir Blender.
- GPU para Cycles: NVIDIA RTX 5070 Ti Laptop (OptiX). `hornear.py` la activa solo.
- Node.js 26.15.1 LTS (winget) y gltf-transform 4.5.1 (`npm install -g @gltf-transform/cli`).
- KTX-Software 4.4.2 (`toktx`, lo usa gltf-transform para KTX2) en `C:\Program Files\KTX-Software\bin`. No está en winget: se instaló desde las versiones oficiales de KhronosGroup en GitHub (firma digital de The Khronos Group verificada).
- Una consola abierta antes de instalar no ve Node en el PATH: `comprimir.ps1` agrega las rutas solo.
- Git: **no instalado** (a propósito, se deja para el final). El `.gitignore` ya está listo.

## Scripts (`scripts/`)
| Script | Qué hace | Modifica el .blend |
|---|---|---|
| `inspeccionar_escena.py` | Reporte de objetos, materiales, UV, modificadores y polígonos | no |
| `investigar_pendientes.py` | Paneles XR, fondos, opciones de denoise, prueba de Decimate | no |
| `propuesta_decimate_leon.py` | Renders comparando el león con distintos Decimate → `reportes/propuesta_leon.png` | no |
| `limpiar_texturas.py` | Corrige las texturas de foto según `ZONAS` (`negro`, `conservar`, `rellenar`) → `texturas_corregidas/` (la etapa 1 las usa) | no |
| `etapa1_organizar.py` | parte13 → parte14: roles, vidrio, escala, normales, texturas corregidas | guarda archivo nuevo |
| `etapa2_uvs.py` | parte14 → parte15: Decimate del león, UV "Horneado", atlas | guarda archivo nuevo |
| `etapa3_config_horneado.py` | parte15 → parte16: Cycles/GPU, imágenes y nodos de horneado, `datos/horneado.json` | guarda archivo nuevo |
| `hornear.py -- <atlas…>/sala/piezas/todos` | Sala: color + luz con denoise → `horneado/`. Piezas: color, rugosidad, metálico (+ normal, alfa) → `horneado/piezas/` y `resumen.json`. Tabla `BRILLO` para aclarar un atlas de sala | no |
| `reducir_texturas.py` | Texturas finales de piezas: `alta` (visor) y `baja` (sala), ORM y valores fijos → `horneado/piezas_final/` | no |
| `exportar.py` | Sala y piezas a GLB sin comprimir → `exportar/` (`sala.glb`, `piezas/{baja,alta}/`, `posiciones.json`) | no |
| `generar_piezas_json.py` | Junta piezas_base + fichas + posiciones → `web/piezas.json` (correr con `--factory-startup`) | no |
| `revisar_texturas_foto.py` | Marca qué parte de cada textura de foto usa el modelo → `reportes/uv_<imagen>.png` | no |
| `render_primer_plano.py -- <etiqueta> Objeto:Material…` | Render de cerca de piezas → `reportes/primer_plano/` | no |
| `inspeccionar_materiales_piezas.py` | Reporte de cómo está hecho cada material de pieza → `reportes/materiales_piezas.txt` | no |
| `comparar_horneado.py -- <atlas>/sala <cámara>` | Render original vs. horneado → `reportes/comparar_*.png` | no |
| `denoise.py` | Denoise (OIDN) por el compositor; lo usa `hornear.py` | no |
| `comun.py` | Funciones compartidas | — |
| `comprimir.ps1` | `exportar/` → `web/`: KTX2 (ETC1S para el color, UASTC para normal y ORM) y Draco al final; log en `reportes/comprimir.log` | no |
| `servidor_local.py` | Servidor para probar `web/` en http://localhost:8000 (con el Python de Blender). Si un `.glb` no está en `web/`, lo toma de `exportar/` | no |

## Datos (`datos/`)
- `fichas.json`: información de 30 fichas (español e inglés), transcrita a mano de las imágenes `Panel_*.jpg` de Paneles_Info_XR.
- `piezas_base.json`: las 44 piezas seleccionables (id → objetos de Blender → ficha) y 2 soportes. Opcional por pieza: `nombre` (si no tiene ficha) y `ajustes` (posición/rotación/escala a mano, para escaneos).
- `horneado.json`: generado por la etapa 3; lista de atlas, objetos, resolución y pasadas de horneado.

## Lo hecho y lo que se encontró

### Inspección
- 327 objetos (303 mallas), unos 405,000 triángulos (99 % en las piezas), 166 materiales y 97 imágenes empaquetadas.

### Paneles XR y fichas
- Paneles_Info_XR SÍ tenía la información de las piezas, pero como texto dentro de imágenes. Se transcribió a `datos/fichas.json`.
- 7 piezas no tienen ficha: león, cofre, 2 ollas, cuenco naranja, corporal y libro rojo.

### `_Fondo` de las vitrinas
- Deben ser de vidrio. Así se ve en la foto, y detrás de cada fondo hay una pared a entre 1 y 31 cm.

### Etapa 1 (parte13 → parte14)
- Cada objeto tiene `rol`: pieza (54), sala (140), vidrio (65), excluido (44: Paneles_Info_XR, Quitado_Nicho_Pantalla y la vitrina oculta V_Der_4). Las partes de pieza tienen `pieza_id`; las partes NO se unen.
- El vidrio quedó unificado en 2 materiales (`Vidrio` y `V_Leon_Vidrio`). Mural_Fondo se movió a Fondo_PopolVuh. Se aplicó el Solidify de los vestidos.
- Se aplicó la escala en 148 objetos, con desplazamiento verificado de 0.000000 m.
- **Normales**: `Mural_Serpiente`, `Mural_Glifos` y `Glifos_Dintel` miraban hacia la pared y salían negros al hornear. Ahora se voltean solos: el script prueba 5 puntos de cada plano. El Piso no se voltea, porque solo tiene una franja encima.
- **Texturas corregidas**: `glifos_pared.png` traía pegadas las 2 vitrinas reales de la foto (con sus piezas) y manchas de luz de las lámparas; ahora esas zonas son negras como la pared. `serpiente.png` traía bordes de la foto (franja blanca, viga, línea naranja). Solo se cambian las IMÁGENES: los objetos 3D de las vitrinas (`V_Glifos_1`, `V_Glifos_2` y sus piezas) siguen igual. Antes y después: `reportes/texturas_antes_despues.png`.

### Etapa 2 (parte14 → parte15)
- El león se reduce con Decimate 0.35 (53,406 → 18,692 triángulos) antes de crear sus UV.
- Sala: 7 atlas. Densidad en px/m: fichas 2360, murales 553, vitrinas 313, azulejos 200, muros 157, piso 115, techo 45.
- Piezas: una textura por objeto. 51 objetos tienen UV nuevo (Smart UV + empaque AABB) y 4 conservan el suyo (Ínfulas, Corporal, Libro_Rojo). Los UV originales de 32 piezas tenían islas encimadas (estaban hechos para repetir texturas), por eso se rehicieron.
- Lecciones:
  - el empaque "convexo" tardaba hasta 112 s por pieza, y con AABB tarda menos de 0.4 s;
  - `correct_aspect=True` deformaba las islas según la imagen del material (ahora `False`).

### Etapa 3 (parte15 → parte16)
- Cycles en GPU, 1024 muestras para la sala y 16 para las piezas, margen de 16 px. Transformación de color de la escena: Standard, exposición −0.3.
- 61 atlas, cada uno con su imagen `HORNEADO_<atlas>`. 124 materiales tienen nodos `BAKE_TARGET` y `BAKE_UV`.

### Prueba de horneado (atlas murales)
- El denoise del render no aplica al hornear; `denoise.py` lo hace después (probado: el error baja 14.8 veces).
- Comparado con el render original desde Camara_Fondo:
  - sin reflejos (GLOSSY), el horneado salía 29 % más oscuro (razón 0.71);
  - con GLOSSY, la razón es 1.05 y la diferencia media 0.031: se ve prácticamente igual.
  Por eso la sala se hornea con GLOSSY.
- Tiempo: unos 140 s por atlas de 4096 px, más 3 s de denoise.

### Horneado de la sala (2026-12-20, con la parte 16)
- Tiempo total **2,293 s (38 min)**, no 15–20 como se estimó. Lo que más tarda son los atlas con muchos objetos: vitrinas 840 s (58 objetos), fichas 783 s (36), muros 406 s (32). Murales 121 s, azulejos 49 s, piso 45 s, techo 29 s. El denoise tarda 1–2 s por atlas.
- Log: `reportes/hornear_sala.log`. Además de cada PNG quedan `<atlas>_crudo.exr` y `<atlas>_limpio.exr` (pesados, ~100 MB c/u; no van a la web).
- Comparación con el render (`reportes/comparar_sala_<camara>.png/.txt`):
  | Cámara | Razón de brillo | Diferencia media | Percentil 95 |
  |---|---|---|---|
  | Camara_Fondo | 1.080 | 0.037 | 0.082 |
  | Camara_Pasillo | 1.025 | 0.088 | 0.286 |
  - Fondo: murales, vitrinas y fichas se ven prácticamente iguales; las texturas corregidas ya no muestran las vitrinas de la foto.
  - Pasillo: casi toda la diferencia es el **piso de madera**. En el render es un espejo (refleja muros, vitrinas y luces según desde dónde se mire); el horneado no puede guardar eso, porque una textura es la misma desde cualquier ángulo. Quedaba un brillo borroso y fijo (manchas claras bajo las luces). Es un límite del horneado, no un error.
  - **Decisión del equipo**: esas manchas blancas se veían sucias, así que el piso se hornea **sin reflejos** (lista `SIN_REFLEJOS` en `etapa3_config_horneado.py`). Se regeneró la parte 16 y se volvió a hornear solo el piso (33 s): ahora es madera mate y limpia. Pasillo: razón 0.883, diferencia media 0.084 (los números casi no cambian porque el render sí tiene el espejo, pero visualmente se ve mejor). El piso anterior quedó en `horneado/piso_con_reflejos.png`. `reportes/comparar_sala_Camara_Fondo.png` es todavía de antes de este cambio (ahí el piso casi no se ve).
  - Después el equipo pidió aclararlo "solo un poco": tabla `BRILLO = {"piso": 1.12}` en `hornear.py` (se aplica después del denoise; para afinar, cambiar el número y hornear `-- piso`, ~40 s). Pasillo: razón 0.901, diferencia media 0.078. La versión sin aclarar quedó en `horneado/piso_sin_aclarar.png`.
- Revisión de los atlas: sin ruido visible ni costuras evidentes. Zonas negras:
  - `fichas`: unos 30 rectángulos negros y 2 círculos oscuros. Casi seguro son el reverso de las fichas pegado al soporte (no se ve). Desperdician casi la mitad del atlas; se podrían excluir del UV. **Sin verificar**.
  - `muros`: casi todo oscuro porque las paredes del mural son negras; las grises se ven bien en la comparación.
  - `vitrinas`: varias islas negras (probablemente caras de abajo o pegadas a la pared). En la comparación las vitrinas se ven bien. **Sin verificar** cuáles son.

### Horneado de piezas (2026-12-20)
- `reportes/materiales_piezas.txt`: 44 materiales; 43 son un Principled directo y 1 es MixShader (`P_CapitelDoradoGris`, oro + gris). 13 tienen relieve con nodo Bump (bronce, plata, oro, hierro, latón, cerámica negra, madera oscura, piel roja, galón, tela crema). `P_MantelFrente` tiene transparencia (flecos).
- El método cambió respecto al plan original (color por emisión), porque el truco de emisión no funciona con MixShader:
  - **color**: se hornea el color difuso con Metallic=0, y con brillo especular, barniz y terciopelo apagados. Sin apagar esas capas, el color salía ~3.5 % más oscuro (medido). Ahora coincide con el Base Color: el oro da (231, 200, 129) y se esperaba (231, 199, 130).
  - **metálico** y **alfa**: el valor se pasa al Base Color y se hornea igual que el color.
  - **rugosidad**: pase ROUGHNESS normal. **normal**: solo si hay Bump, en espacio tangente (convención glTF).
  - Los cambios en los materiales son temporales: se deshacen después de cada pasada, y el .blend no se guarda.
- Las pasadas extra se deciden en la etapa 3: 22 atlas con `normal` y 1 con `alfa` (Mantel_Altar). La parte 16 se regeneró por esto.
- Salida: `horneado/piezas/<atlas>_<pasada>.png` (color en sRGB, el resto en valores lineales, 8 bits, sin la transformación de color de la escena) y `horneado/piezas/resumen.json`, que marca las texturas de un solo valor (por ejemplo, metálico todo en 0) para cambiarlas por un número al exportar y ahorrar memoria.
- Prueba (cáliz de plata, capitel, mantel): la plata sale con su color real (no negra), el capitel muestra oro y gris, y el mantel conserva el alfa de los flecos.
- **Horneado completo**: 54 atlas, 185 PNG, 911 s (15 min), sin errores, 254 MB en `horneado/piezas/`. Según `resumen.json`, 30 atlas tienen el metálico de un solo valor y 2 también la rugosidad; ese conteo incluía el fondo y era inexacto: el bueno es el de `reducir_texturas.py` (34 piezas).
- Revisión a ojo (león, mitra, vasija estribo, cáliz, capitel): colores correctos, sin manchas negras dentro de las islas.
  - La mitra usa recortes de una foto: en los bordes del escudo se ve el fondo de la foto (pared blanca y gris) y, arriba, un pedazo de otro objeto. Ya venía así en la textura original, no lo causa el horneado. Habría que ver en el render si se nota; si se nota, se corrige como `glifos_pared.png` (con `limpiar_texturas.py`).
  - La vasija estribo tiene un cuadro con foto: es la textura de su material `P_CaraVasija` y viene así del original.

### Limpieza de texturas de foto (2026-12-20)
- `scripts/revisar_texturas_foto.py` → `reportes/uv_<imagen>.png`: el modelo usa el 91–100 % de cada foto, así que los restos de pared que hay en los bordes sí se ven en 3D.
- `limpiar_texturas.py` tiene dos opciones nuevas en `ZONAS`:
  - `conservar`: contorno de la pieza trazado a mano sobre una cuadrícula. Lo de afuera se pinta de un solo color, el del borde de la pieza, con 4 px de transición. Primero se probó estirar el borde hacia afuera, pero quedaba corrido y con tonos rojizos del forro.
  - `rellenar`: zonas que se rellenan desde sus bordes.
- Se aplicó a la mitra (pared, forro rojo, estante y pedazo de ínfula), a las dos ínfulas (pared y panel de la vitrina), a la vasija estribo (esquinas blancas) y al cuadro (reflejo del vidrio y franja blanca del borde derecho). `glifos_pared.png` y `serpiente.png` quedaron idénticas.
- Se regeneraron las partes 14, 15 y 16 y se volvieron a hornear solo esas 5 piezas (109 s). La sala no cambia.
- `scripts/render_primer_plano.py -- <etiqueta> Objeto:Material …` hace renders de cerca (la cámara se pone del lado abierto de la vitrina). Antes y después: `reportes/primer_plano/comparacion.png`. Ya no se ven la pared ni el estante en la mitra, ni las esquinas blancas en la vasija, ni la franja blanca en el cuadro. En el cuadro, el reflejo quedó como una mancha suave (más discreta que antes, pero se nota).

### Texturas finales de piezas (2026-12-20)
- `scripts/reducir_texturas.py` lee `horneado/piezas/` y hace dos juegos por pieza:
  - **alta** (visor aparte, una pieza a la vez): tamaño horneado con tope de 2048 (`MAX_ALTA`).
  - **baja** (sala, todas a la vez): alta ÷ 4, entre 256 y 1024 px (`DIVISOR_BAJA`, `MIN_BAJA`, `MAX_BAJA`).
  - La reducción promedia bloques: el color en valores lineales (para que no se oscurezca) y la normal se vuelve a normalizar.
- Formato glTF: `color` (RGBA en el mantel, con la transparencia), `orm` (R=1, G=rugosidad, B=metálico) y `normal`.
- **Valores fijos**: si la rugosidad y el metálico son de un solo valor dentro de la pieza, no se guarda imagen y el número queda en `texturas.json`. Pasa en 34 de 54 piezas. Se mide solo dentro del UV `Horneado`, porque el `resumen.json` del horneado los medía con el fondo incluido y se equivocaba (por ejemplo, botella de hierro, metálico 0.4).
- La máscara UV pasó a `comun.mascara_uv` (también la usa `revisar_texturas_foto.py`).
- Memoria de texturas de piezas, sin comprimir (con KTX2, unas 4 veces menos):
  | | MB |
  |---|---|
  | antes (todo lo horneado, todas las pasadas) | 5,306 |
  | **sala** (todas las piezas en `baja`) | **84** |
  | **visor** (la pieza más pesada en `alta`) | **50** |
- En disco: alta 160 MB y baja 15 MB (PNG).
- Revisión: el color de la mitra, la normal del cáliz de oro y el ORM del capitel se ven bien en `baja`.

### Exportación (2026-12-20)
- `scripts/exportar.py` (~30 s, no guarda el .blend) → `exportar/`:
  - `sala.glb` (34 MB): un objeto por atlas con material "sin luz" (`KHR_materials_unlit` → `MeshBasicMaterial`), más el vidrio en dos objetos (`Vidrio`, `V_Leon_Vidrio`, transparentes, sin textura; three.js les pone su propio material de vidrio).
  - `piezas/baja/<id>.glb` (28 MB en total) y `piezas/alta/<id>.glb` (173 MB): 44 piezas, con las partes unidas en un objeto. El **origen queda abajo al centro** de cada pieza. Llevan color, ORM (o valores fijos) y normal con tangentes. El mantel sale transparente (`BLEND`).
  - `posiciones.json`: dónde va cada pieza (coordenadas de three.js, Y arriba).
- Verificación: se reimportó todo en un Blender vacío y se colocó cada pieza con `posiciones.json`. La diferencia con el original es de 0.05 mm como máximo.
- `scripts/generar_piezas_json.py` → `web/piezas.json`: id, archivo de sala y de detalle, posición, rotación, escala, tamaño, nombre y ficha (solo los campos con texto). Si se pone `"ajustes": {"rotacion": [...], "escala": ...}` en una pieza de `datos/piezas_base.json`, se respeta al regenerar (sirve para los escaneos).
- 7 piezas sin ficha llevan un nombre provisional (campo `nombre` en `piezas_base.json`): león coronado, cofre, cuenco naranja, olla incisa, olla con asas, corporal y libro rojo.

### Compresión (2026-12-20)
- `scripts/comprimir.ps1`, 9.7 min para todo. Orden: texturas primero y Draco al final, porque cada paso de gltf-transform vuelve a comprimir la geometría Draco y eso suma pérdidas. Las coordenadas de textura van con 16 bits (con 12, que es el valor por defecto, los bordes del atlas de 4096 se moverían hasta 1 px).
  | | antes | después |
  |---|---|---|
  | sala.glb | 33.7 MB | 4.1 MB |
  | piezas baja (44) | 27.0 MB | 8.2 MB |
  | piezas alta (44) | 172.4 MB | 67.1 MB |
  Descarga para ver la sala (sala + piezas baja): 60.7 → **12.3 MB**.
- Calidad medida contra los PNG originales, sobre 255:
  - Atlas de sala: diferencia media 0.6–2.0 y brillo igual (razón 0.98–1.01).
  - Piezas alta (mitra, cáliz de oro, vasija estribo, cuadro, cofre, incensario): color con media 0.8–1.9; ORM ~0. La normal de las asas del cofre es la más alta (p99 19).
- **Fichas con UASTC en vez de ETC1S**: se probó. El p99 baja de 25 a 3, pero la sala sube de 4.3 a 11.5 MB, y a la vista el texto se lee igual. Decisión: ETC1S para todo el color.
- En el visor el incensario y la mitra se ven limpios. En la comparación de píxeles, ETC1S deja manchitas leves en zonas lisas, que a escala normal no se notan.
- `web/` ya tiene los GLB comprimidos, así que `servidor_local.py` ya no usa los de `exportar/`.

### Visor three.js (2026-12-20)
- Archivos en `web/` (sin herramientas de compilación; three.js 0.170.0 desde jsDelivr con un `importmap`):
  | Archivo | Qué hace |
  |---|---|
  | `index.html` | Estructura de la página (sala, ayuda, pantalla de carga, visor aparte) |
  | `css/estilo.css` | Aspecto; colores al principio (`:root`) |
  | `js/config.js` | **Todos los números ajustables**: altura de ojos, punto de inicio, velocidad, límites, luz de las piezas, opacidad del vidrio, idioma |
  | `js/sala.js` | Carga sala + piezas, caminar con choques, clic en piezas/piso, etiqueta al pasar el mouse, control táctil |
  | `js/detalle.js` | Visor aparte: carga `archivo_detalle`, OrbitControls (gira solo hasta que se toca), ficha ES/EN, cierra con ✕, Escape o clic afuera; libera la memoria al cerrar |
  | `js/vr.js` | Botón VR (solo aparece si el dispositivo tiene VR); gatillo al piso = teletransporte, a una pieza = ficha flotante; palanca izq. caminar, der. girar 30° |
  | `js/cargador.js` | GLTFLoader con Draco + KTX2 (carga también GLB sin comprimir) |
- Navegación: arrastrar para mirar; W A S D / flechas; clic en el piso para caminar ahí; en táctil, un control circular abajo a la izquierda. Choques: dos rayos (rodillas y pecho) contra paredes, vitrinas y vidrio; se "resbala" por las paredes. El vidrio bloquea el paso pero no el clic.
- Inicio: x=0, z=0.5, mirando al mural (como `Camara_Pasillo`).
- Probado (navegador del escritorio, 1024×768 y vista de celular 375×812): la sala carga en ~5 s en local sin errores en la consola, los colores se ven como el horneado, el clic abre el capitel con su ficha, ES/EN funciona, choques y clic en el piso funcionan.
- Por revisar a ojo: la parte gris del capitel se ve casi blanca en el visor aparte (luz del entorno quizá fuerte: `luz_piezas_detalle` y `luz_direccional_detalle` en `config.js`); comparar las piezas de la sala con el render de Blender para afinar `luz_piezas_sala`.
- En VR no se abre el visor aparte (no hay HTML en VR): se muestra la ficha flotante. Girar/acercar la pieza en VR queda pendiente.

- Enlace directo a una pieza: `index.html#pieza=<id>` (por ejemplo `#pieza=mitra_solideo`) abre su visor aparte; también funciona si se cambia el `#` con la página abierta.

### Escaneos del museo (propuesta, sin hacer)
- Hoy hace falta: preparar a mano las versiones alta y baja, ponerlas en `exportar/piezas/{alta,baja}/<id>.glb`, corregir origen, giro y escala con `ajustes` en `piezas_base.json`, regenerar `piezas.json` y comprimir. Son demasiados pasos para el museo.
- Propuesta: `scripts/agregar_escaneo.ps1 -Pieza <id> -Archivo <escaneo.glb>`. Haría solo lo siguiente:
  - pondría el origen abajo al centro;
  - revisaría la escala contra `tamano_m` (y avisaría si viene en cm);
  - crearía la versión alta (textura hasta 2048, quizá con UASTC porque se ve de cerca);
  - crearía la versión baja (geometría simplificada y textura chica);
  - comprimiría y regeneraría `piezas.json`.
- Limitación: la sombra horneada de cada pieza en su vitrina tiene la forma del modelo actual. Con un escaneo muy distinto no coincidirá del todo, pero casi no se nota.

### Notas para el visor (paso 9)
- Carpeta `web/` = lo que se publica: `index.html`, el JS, `sala.glb`, `piezas/{baja,alta}/<id>.glb`, `piezas.json`.
- Sala: materiales con `KHR_materials_unlit` (three.js los carga como `MeshBasicMaterial`). Usar `renderer.toneMapping = THREE.NoToneMapping` y salida sRGB para que se vea 1:1.
- Vidrio: los objetos/materiales `Vidrio` y `V_Leon_Vidrio` de `sala.glb` se reemplazan por un material transparente propio (no deben bloquear el clic en las piezas: excluirlos del raycasting).
- Piezas: `MeshStandardMaterial` (color, ORM, normal). Como no llevan la luz horneada, necesitan luz en three.js (por ejemplo un mapa de entorno suave + una luz ambiental) ajustada a ojo para que combinen con la sala.
- `piezas.json`: `posicion` [x, y, z] en metros = punto de abajo al centro; `rotacion` en grados; `archivo` (sala) y `archivo_detalle` (visor aparte); `ficha` trae solo los campos con texto (`titulo`, `procedencia`, `material`, `descripcion`, `coleccion` y sus versiones en inglés `*_en`).
- Cargadores necesarios: `GLTFLoader` + `DRACOLoader` + `KTX2Loader` (los decodificadores se pueden cargar desde un CDN gratuito).

## Decisiones
1. **Sala**: color + luz + reflejos horneados juntos en una sola textura por atlas → `MeshBasicMaterial` en three.js (sin lightmap separado). Atlas: fichas, murales, azulejos, piso, techo, vitrinas, muros.
2. **Piezas**: solo su material (color, rugosidad y metálico; ver decisión 14), sin la luz de la sala. Una textura por objeto.
3. Las partes de una pieza NO se unen en el .blend, solo al exportar.
4. La preparación va en 3 etapas; cada una guarda un .blend nuevo.
5. El vidrio no se hornea; durante el horneado se oculta. Las piezas quedan visibles para que proyecten sombra.
6. Reflejos (GLOSSY) incluidos en el horneado de la sala. Quedan "congelados", pero se parecen mucho más al render.
7. Para que se vea 1:1: las texturas de la sala se guardan con la transformación de color de la escena, y en three.js se usa `NoToneMapping`.
8. `Plato_Atril` y `Soporte_Cabeza` son soportes: se hornean con la sala y no se pueden seleccionar.
9. El león va con Decimate 0.35.
10. Las texturas que venían de fotos se corrigen con `limpiar_texturas.py` (zonas definidas en el script) y no a mano.
11. Git y el repositorio se dejan para el final.
12. Los GLB finales comprimidos van en `web/` y sí se suben a git. Las exportaciones crudas van en `exportar/` (ignorada).
13. El piso se hornea sin reflejos (GLOSSY), porque congelados se veían como manchas sucias. El resto de la sala sí lleva GLOSSY. Además se aclara ×1.12 (tabla `BRILLO` de `hornear.py`).
14. Piezas: el color se hornea como color difuso con Metallic=0 y sin capas de brillo (funciona con MixShader). Se agregan `normal` (si hay Bump) y `alfa` (si hay transparencia).
15. Texturas de piezas en dos tamaños: `alta` (visor, tope 2048) y `baja` (sala, alta ÷ 4, entre 256 y 1024). Rugosidad y metálico van juntos en un ORM, o como número si son de un solo valor.
16. Cada pieza se exporta con el origen abajo al centro, en metros y Y arriba; su lugar en la sala va en `piezas.json`. Un escaneo del museo entra reemplazando `piezas/{baja,alta}/<id>.glb`; si su origen, giro o escala no coinciden, se corrige con `ajustes` en `datos/piezas_base.json`.

## Pendientes / a revisar con el museo
- **Texto del panel `Poster_PopolVuh` borroso** (lo notó el equipo el 2026-12-20, para resolver después). Causa probable: ese panel quedó en el atlas `muros`, que tiene solo **157 px/m** (las fichas tienen 2360 px/m), así que el texto ya se pierde al hornear, no por la compresión. Posible arreglo: pasarlo al atlas `fichas` en `etapa2_uvs.py` y rehacer en cadena (etapas 2–3, hornear `muros` y `fichas`, exportar, comprimir). **Sin verificar.**
- **Texturas hechas con recortes de foto** (6): `mitra.png`, `infula_der.png`, `infula_izq.png`, `vasija_cara.png` (Vasija_Estribo), `cuadro.png`, `mantel_frente.png`. El equipo mandó fotos del museo (`fotos_museo/`), pero llegaron comprimidas (1200 × 1600) y **no se pueden conseguir los originales**. Decisión: no cambiar las fotos ni agrandarlas con IA (inventaría detalle); solo limpiar los bordes (ver "Limpieza de texturas de foto"). Siguen igual: la nitidez, la mancha del crucifijo en el cuadro y el mantel.
- ⚠️ **Memoria**: las piezas ya están resueltas (84 MB en la sala; ver "Texturas finales de piezas"). Ahora lo más pesado son los **7 atlas de la sala**: cinco de 4096 y dos de 2048, unos 352 MB sin comprimir (~90 MB con KTX2). Para Quest y celulares quizá convenga una versión a 2048 (÷4 de memoria). Se decide al exportar y probar en el Quest.
- Transparencias: `Mantel_Altar` ya la conserva (alfa dentro del color; el GLB sale con `BLEND`). `Plato_Atril` (`P_Acrilico`) es de la sala y todavía la pierde.
- El piso (565 m²) y el techo (~1,430 m²) son mucho más grandes que lo visible y desperdician resolución. Se podrían recortar.
- Piezas que aprovechan poco su textura: Crisol 17 %, vestidos 19 %, Porta_Lampara 20 %, Cofre_Tachuelas 27 %.
- La revisión de UV encimados solo detecta cuando la suma de áreas pasa del 100 %. Un encimado parcial se vería en el horneado de las piezas.
- Fichas: diferencias entre español e inglés (Missale: "Agustino" / "Agustín"); `Crismera` aparece como "Naveta"; figurilla y vasija trípode sin inglés; 7 piezas sin ficha.
- En `glifos_pared.png` corregida queda un borde apenas visible arriba a la derecha (negro plano junto al negro con grano de la foto).
