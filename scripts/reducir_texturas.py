"""
REDUCIR TEXTURAS DE PIEZAS — prepara las texturas finales de cada pieza en dos tamaños
(no modifica el .blend; lee horneado/piezas/ y escribe horneado/piezas_final/).

  blender -b museo_parte16.blend --python scripts/reducir_texturas.py

Por qué: todas las texturas juntas no caben en la memoria de un Quest o un celular.
  - baja/  -> la que se ve en la SALA (todas las piezas cargadas a la vez): pequeña.
  - alta/  -> la del VISOR aparte (una pieza a la vez, para rotarla y hacer zoom).

Qué hace con cada pieza:
  color  -> <atlas>_color.png (RGB; RGBA si la pieza tiene transparencia, p. ej. el mantel)
  rugosidad + metálico -> un solo <atlas>_orm.png, como pide glTF: G = rugosidad, B = metálico
            (R = 1, sin oclusión). Si los dos son de un solo valor, NO se guarda imagen: se
            anota el número en texturas.json y el material lo usa directo (ahorra memoria).
  normal -> <atlas>_normal.png (solo piezas con relieve)
"De un solo valor" se mide solo DENTRO de la pieza (su mapa UV 'Horneado'), no en el fondo.

Para cambiar los tamaños, editar las constantes de abajo y volver a correr (unos segundos).
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

ENTRADA = "museo_parte16.blend"
ORIGEN = os.path.join(comun.CARPETA, "horneado", "piezas")
DESTINO = os.path.join(comun.CARPETA, "horneado", "piezas_final")

MAX_ALTA = 2048   # visor aparte: tope de resolución (las de 4096 bajan a 2048)
DIVISOR_BAJA = 4  # sala: la textura alta dividida entre 4 ...
MIN_BAJA = 256    # ... pero nunca menos de 256 px
MAX_BAJA = 1024   # ... ni más de 1024 px
TOLERANCIA = 3 / 255  # diferencia máxima para considerar que una textura es de un solo valor

p = comun.Reporte("reducir_texturas")


# ---------------------------------------------------------------- leer / escribir
def leer_png(ruta):
    img = bpy.data.images.load(ruta)
    img.colorspace_settings.name = "Non-Color"  # valores tal cual vienen en el archivo
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()  # filas desde arriba


def guardar_png(arr, ruta):
    h, w, c = arr.shape
    if c == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], axis=2)
    img = bpy.data.images.new("_tmp", w, h, alpha=c == 4)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.clip(arr, 0, 1)[::-1].ravel())
    img.filepath_raw = ruta
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


# ---------------------------------------------------------------- reducir
def a_lineal(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def a_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def reducir(arr, res, tipo):
    """Reduce una imagen cuadrada a res×res promediando bloques (el tamaño siempre es potencia
    de 2, así que la división es exacta). El color se promedia en valores lineales (si no, se
    oscurece); la normal se vuelve a normalizar después de promediar."""
    n = arr.shape[0] // res
    if n <= 1:
        return arr
    trabajo = arr.copy()
    if tipo == "color":
        trabajo[..., :3] = a_lineal(trabajo[..., :3])
    trabajo = trabajo.reshape(res, n, res, n, -1).mean(axis=(1, 3))
    if tipo == "color":
        trabajo[..., :3] = a_srgb(trabajo[..., :3])
    elif tipo == "normal":
        v = trabajo[..., :3] * 2 - 1
        largo = np.linalg.norm(v, axis=2, keepdims=True)
        v = v / np.maximum(largo, 1e-6)
        trabajo[..., :3] = (v + 1) / 2
    return trabajo


def reducir_mascara(masc, res):
    n = masc.shape[0] // res
    return masc if n <= 1 else masc.reshape(res, n, res, n).any(axis=(1, 3))


# ---------------------------------------------------------------- por pieza
def procesar(atlas, info, masc_original):
    res_orig = info["resolucion"]
    res_alta = min(res_orig, MAX_ALTA)
    res_baja = int(min(max(res_alta // DIVISOR_BAJA, MIN_BAJA), MAX_BAJA))
    pas = info["pasadas"]
    masc = reducir_mascara(masc_original, res_alta)
    # para medir "un solo valor" se dejan fuera los píxeles del borde de cada isla
    p_ = np.pad(masc, 1)
    interior = masc & p_[:-2, 1:-1] & p_[2:, 1:-1] & p_[1:-1, :-2] & p_[1:-1, 2:]
    if not interior.any():
        interior = masc

    def cargar(nombre):
        return reducir(leer_png(os.path.join(comun.CARPETA, pas[nombre]["archivo"])), res_alta,
                       "color" if nombre == "color" else ("normal" if nombre == "normal" else "dato"))

    salida = {"pieza_id": info["pieza_id"], "objetos": info["objetos"],
              "resolucion_horneado": res_orig, "alta": res_alta, "baja": res_baja,
              "archivos": {}, "valores": {}}

    # color (+ alfa)
    color = cargar("color")[..., :3]
    if "alfa" in pas:
        alfa = cargar("alfa")[..., :1]
        color = np.concatenate([color, alfa], axis=2)
        salida["alfa"] = True

    # rugosidad + metálico
    canales = {}
    for nombre in ("rugosidad", "metalico"):
        valores = cargar(nombre)[..., 0]
        dentro = valores[interior]
        if dentro.max() - dentro.min() <= TOLERANCIA:
            salida["valores"][nombre] = round(float(np.median(dentro)), 3)
            canales[nombre] = np.full_like(valores, float(np.median(dentro)))
        else:
            canales[nombre] = valores
    orm = None
    if len(salida["valores"]) < 2:
        orm = np.stack([np.ones_like(canales["rugosidad"]), canales["rugosidad"], canales["metalico"]], axis=2)
        salida["valores"] = {}  # si hay imagen, el material usa la imagen para los dos

    normal = cargar("normal")[..., :3] if "normal" in pas else None

    for nivel, res in (("alta", res_alta), ("baja", res_baja)):
        carpeta = os.path.join(DESTINO, nivel)
        os.makedirs(carpeta, exist_ok=True)
        for tipo, arr in (("color", color), ("orm", orm), ("normal", normal)):
            if arr is None:
                continue
            ruta = os.path.join(carpeta, f"{atlas}_{tipo}.png")
            guardar_png(reducir(arr, res, "dato" if tipo == "orm" else tipo), ruta)
            salida["archivos"].setdefault(tipo, {})[nivel] = os.path.relpath(ruta, comun.CARPETA).replace("\\", "/")
    return salida


def mb(res, n_imagenes):
    return res * res * 4 * n_imagenes / 1e6


def main():
    comun.verificar_entrada(ENTRADA)
    with open(os.path.join(ORIGEN, "resumen.json"), encoding="utf-8") as f:
        resumen = json.load(f)
    resultado = {}
    antes = sala = visor_max = 0.0
    p(f"{'atlas':52s} {'horneado':>8s} {'alta':>5s} {'baja':>5s}  imágenes  valores fijos")
    for atlas, info in sorted(resumen.items()):
        obj = bpy.data.objects[info["objetos"][0]]
        masc = comun.mascara_uv(obj, comun.UV_HORNEADO, info["resolucion"], info["resolucion"])
        r = procesar(atlas, info, masc)
        resultado[atlas] = r
        n = len(r["archivos"])
        antes += mb(info["resolucion"], len(info["pasadas"]))
        sala += mb(r["baja"], n)
        visor_max = max(visor_max, mb(r["alta"], n))
        fijos = ", ".join(f"{k}={v}" for k, v in r["valores"].items()) or "-"
        p(f"{atlas:52s} {info['resolucion']:8d} {r['alta']:5d} {r['baja']:5d}  "
          f"{'+'.join(r['archivos']):22s} {fijos}")
    with open(os.path.join(DESTINO, "texturas.json"), "w", encoding="utf-8") as f:
        json.dump({"_nota": "Generado por scripts/reducir_texturas.py. 'valores': rugosidad/metálico "
                            "de un solo valor (sin imagen). 'alta' = visor aparte, 'baja' = sala.",
                   "piezas": resultado}, f, ensure_ascii=False, indent=1)
    p("")
    p("Memoria de texturas de PIEZAS (sin comprimir; con KTX2 queda ~4 veces menos):")
    p(f"  antes (todo lo horneado):                 {antes:8,.0f} MB")
    p(f"  en la sala (todas las piezas, 'baja'):    {sala:8,.0f} MB")
    p(f"  visor aparte (la pieza más pesada, 'alta'): {visor_max:6,.0f} MB")
    p.guardar()


main()
