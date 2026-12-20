"""
Limpia texturas que se hicieron recortando fotos del museo y trajeron cosas pegadas
(vitrinas reales, bordes, manchas de luz). Pinta esas zonas del negro de la pared.

NO cambia el .blend: escribe copias en texturas_corregidas/ y un antes/después en reportes/.
La etapa 1 usa automáticamente las copias que encuentre en texturas_corregidas/.

Uso:
  blender -b museo_parte13.blend --python scripts/limpiar_texturas.py

Para ajustar una zona: editar ZONAS. Coordenadas en píxeles de la imagen original,
medidas desde ARRIBA a la izquierda (como en cualquier visor de imágenes): (x0, y0, x1, y1).
"""
import os
import sys

import bpy
import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

SALIDA = os.path.join(comun.CARPETA, "texturas_corregidas")

ZONAS = {
    "glifos_pared.png": {
        # Rectángulos que se pintan negros por completo
        "negro": [
            (0, 552, 970, 1158),    # las dos vitrinas reales de la foto (con sus piezas)
            (662, 0, 1000, 552),    # manchas de luz de las lámparas (arriba a la derecha, sin glifos)
        ],
    },
    "serpiente.png": {
        "negro": [
            (0, 0, 40, 1050),       # franja blanca de la izquierda (pared/ventana de la foto)
            (0, 0, 195, 95),        # viga de arriba a la izquierda
            (548, 0, 560, 1050),    # línea naranja del borde derecho
            (0, 0, 560, 8),         # borde de arriba
        ],
    },
    # --- Piezas hechas con recortes de foto (2026-12-20). Para ver qué parte de cada imagen usa
    # el modelo: scripts/revisar_texturas_foto.py -> reportes/uv_<imagen>.png (usan 91–100 %).
    # "conservar": contorno (x, y) de la pieza en la foto; lo de afuera (pared, estante, otros
    #              objetos) se pinta de un solo color: el del borde de la pieza.
    # "rellenar":  rectángulos (x0, y0, x1, y1) o contornos que se rellenan desde sus bordes.
    "mitra.png": {  # 500 x 700
        "conservar": [(257, 2), (200, 30), (150, 60), (100, 100), (65, 145), (32, 205), (16, 270),
                      (12, 325), (12, 400), (16, 475), (28, 525), (45, 575), (60, 620), (150, 665),
                      (300, 683), (500, 672), (500, 250), (480, 215), (425, 150), (350, 75)],
        # afuera quedan: pared gris de arriba, forro rojo (arriba a la derecha), estante blanco y
        # el pedazo de ínfula de abajo a la izquierda
    },
    "infula_der.png": {  # 160 x 480
        "conservar": [(5, 10), (110, 10), (130, 40), (150, 70), (160, 100), (160, 480), (15, 480),
                      (20, 155), (12, 100), (5, 50)],
        # afuera: franja negra de arriba, pared blanca (arriba a la derecha y a la izquierda) y
        # panel gris de la vitrina (izquierda)
    },
    "infula_izq.png": {  # 160 x 480
        "conservar": [(33, 0), (160, 0), (160, 480), (0, 480), (0, 200), (3, 150)],
        # afuera: pared blanca de arriba a la izquierda
    },
    "vasija_cara.png": {  # 370 x 260
        "conservar": [(0, 0), (370, 0), (370, 200), (345, 213), (320, 235), (320, 260), (25, 260),
                      (20, 225), (0, 205)],
        # afuera: fondo blanco de las esquinas de abajo
    },
    "cuadro.png": {  # 700 x 1000
        "rellenar": [
            (445, 0, 525, 175),     # reflejo blanco del vidrio (arriba, junto al brazo derecho)
            (688, 300, 700, 1000),  # franja blanca del borde derecho
        ],
        # la mancha borrosa de abajo (donde estaba el crucifijo) se deja: no hay con qué cambiarla
    },
}


def leer(img):
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4)[::-1].copy()  # de arriba hacia abajo


def escribir(nombre, arr):
    h, w = arr.shape[:2]
    im = bpy.data.images.new("_tmp_" + nombre, w, h, alpha=True)
    im.pixels.foreach_set(arr[::-1].ravel())
    im.filepath_raw = os.path.join(SALIDA, nombre)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def dentro_de(contorno, h, w):
    """Máscara (h×w) de los píxeles cuyo centro queda dentro del contorno [(x, y), ...]."""
    ys, xs = np.mgrid[0:h, 0:w] + 0.5
    dentro = np.zeros((h, w), dtype=bool)
    pts = list(contorno)
    for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
        if ya == yb:
            continue
        cruza = (ys >= min(ya, yb)) & (ys < max(ya, yb))
        x_corte = xa + (ys - ya) * (xb - xa) / (yb - ya)
        dentro ^= cruza & (xs < x_corte)
    return dentro


def zona(z, h, w):
    """Una zona puede ser un rectángulo (x0, y0, x1, y1) o un contorno [(x, y), ...]."""
    if len(z) == 4 and not isinstance(z[0], (tuple, list)):
        m = np.zeros((h, w), dtype=bool)
        x0, y0, x1, y1 = z
        m[y0:y1, x0:x1] = True
        return m
    return dentro_de(z, h, w)


def rellenar(arr, hueco, suavizar=40):
    """Rellena los píxeles de `hueco` estirando el color de los vecinos buenos hacia adentro
    (anillo por anillo) y luego lo suaviza un poco, sin tocar los píxeles buenos."""
    h, w = hueco.shape
    color = arr[..., :3].copy()
    falta = hueco.copy()
    vecinos = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]

    def promedio_vecinos(col, validos):
        suma = np.zeros_like(col)
        n = np.zeros((h, w), np.float32)
        cp = np.pad(col, ((1, 1), (1, 1), (0, 0)), mode="edge")
        vp = np.pad(validos, 1, mode="constant")
        for dy, dx in vecinos:
            v = vp[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
            suma += cp[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] * v[..., None]
            n += v
        return suma, n

    while falta.any():
        suma, n = promedio_vecinos(color, ~falta)
        nuevos = falta & (n > 0)
        if not nuevos.any():
            break
        color[nuevos] = suma[nuevos] / n[nuevos][:, None]
        falta &= ~nuevos
    for _ in range(suavizar):  # quita las rayas que deja el estirado
        suma, n = promedio_vecinos(color, np.ones((h, w), bool))
        color[hueco] = (suma[hueco] / n[hueco][:, None])
    out = arr.copy()
    out[..., :3] = color
    return out


def encoger(masc, px):
    """Achica una máscara `px` píxeles (erosión con vecinos en cruz)."""
    m = masc.copy()
    for _ in range(px):
        p = np.pad(m, 1, mode="constant")
        m = m & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return m


def pintar_fuera(arr, pieza, ancho_borde=6, transicion=4):
    """Pinta todo lo que está fuera de `pieza` de un solo color: el del borde de la pieza
    (mediana de una franja de `ancho_borde` px por dentro del contorno). Así no se cuela
    nada de la pared ni de otros objetos. La unión se suaviza `transicion` px."""
    franja = pieza & ~encoger(pieza, ancho_borde)
    color = np.median(arr[franja][:, :3], axis=0)
    out = arr.copy()
    out[~pieza, :3] = color
    cerca = ~pieza & ~encoger(~pieza, transicion)  # lo de afuera pegado al contorno
    h, w = pieza.shape
    for _ in range(transicion * 3):
        col = out[..., :3]
        cp = np.pad(col, ((1, 1), (1, 1), (0, 0)), mode="edge")
        prom = (cp[:-2, 1:-1] + cp[2:, 1:-1] + cp[1:-1, :-2] + cp[1:-1, 2:] + col) / 5
        col[cerca] = prom[cerca]
    return out, color


def main():
    os.makedirs(SALIDA, exist_ok=True)
    antes_despues = []
    for nombre, zonas in ZONAS.items():
        img = bpy.data.images[nombre]
        px = leer(img)
        h, w = px.shape[:2]
        out = px.copy()
        if zonas.get("negro"):
            lum = px[..., :3].mean(axis=2)
            # Negro de la pared: mediana de los píxeles oscuros de la propia imagen
            negro = np.median(px[lum < 0.12][:, :3], axis=0)
            for x0, y0, x1, y1 in zonas["negro"]:
                out[y0:y1, x0:x1, :3] = negro
        if zonas.get("conservar"):
            out, color = pintar_fuera(out, dentro_de(zonas["conservar"], h, w))
            print(f"  {nombre}: fuera de la pieza se pinta del color del borde {np.round(color, 3)}")
        hueco = np.zeros((h, w), dtype=bool)
        for z in zonas.get("rellenar", []):
            hueco |= zona(z, h, w)
        if hueco.any():
            out = rellenar(out, hueco)
        out[..., 3] = 1.0
        escribir(nombre, out)
        cambiados = (np.abs(out - px)[..., :3].max(axis=2) > 1e-3).mean()
        print(f"LIMPIA {nombre}: {cambiados:.0%} de píxeles cambiados")
        antes_despues.append(np.concatenate([px, out], axis=1))

    # Una imagen de antes/después por textura, una al lado de otra
    alto = max(a.shape[0] for a in antes_despues)
    filas = [np.pad(a, ((0, alto - a.shape[0]), (0, 20), (0, 0)), constant_values=1) for a in antes_despues]
    escribir_prev = np.concatenate(filas, axis=1)
    destino = os.path.join(comun.REPORTES, "texturas_antes_despues.png")
    h, w = escribir_prev.shape[:2]
    im = bpy.data.images.new("_prev", w, h, alpha=True)
    im.pixels.foreach_set(escribir_prev[::-1].ravel())
    im.filepath_raw = destino
    im.file_format = "PNG"
    im.save()
    print("Guardado:", destino)


main()
