"""
Funciones compartidas por los scripts de etapas.
Cada etapa: abre un .blend, hace cambios, verifica y guarda con un nombre NUEVO.
"""
import json
import os
import sys

import bpy

CARPETA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(CARPETA, "datos")
REPORTES = os.path.join(CARPETA, "reportes")
ORIGINAL_PROTEGIDO = "museo_parte12.blend"

# Rol de cada objeto (se guarda como propiedad personalizada "rol"):
#   pieza    -> se exporta aparte en piezas/<id>.glb
#   sala     -> se hornea (color + luz) y va en sala.glb
#   vidrio   -> no se hornea; material transparente en three.js
#   excluido -> no se hornea ni se exporta (se deja en el .blend como referencia)
ROLES = ("pieza", "sala", "vidrio", "excluido")

# Colecciones que no entran en la sala web
COLECCIONES_EXCLUIDAS = ("Paneles_Info_XR", "Quitado_Nicho_Pantalla")

# Materiales que se consideran vidrio (prefijos)
PREFIJOS_VIDRIO = ("Vidrio", "V_Leon_Vidrio")

# Nombre del mapa UV donde se hornea
UV_HORNEADO = "Horneado"


class Reporte:
    def __init__(self, nombre):
        self.nombre = nombre
        self.lineas = []

    def __call__(self, texto=""):
        print(texto, flush=True)
        self.lineas.append(str(texto))

    def guardar(self):
        os.makedirs(REPORTES, exist_ok=True)
        ruta = os.path.join(REPORTES, f"{self.nombre}.txt")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lineas))
        print(f"Reporte: {ruta}")


def leer_json(nombre):
    with open(os.path.join(DATOS, nombre), encoding="utf-8") as f:
        return json.load(f)


def args_despues_de_guiones():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def guardar_como(nombre_nuevo):
    """Guarda con nombre nuevo. Se niega a sobrescribir el original o un archivo existente."""
    ruta = os.path.join(CARPETA, nombre_nuevo)
    if nombre_nuevo == ORIGINAL_PROTEGIDO:
        raise RuntimeError("No se puede sobrescribir el archivo original.")
    if os.path.exists(ruta):
        raise RuntimeError(f"{nombre_nuevo} ya existe; bórralo a mano o usa otro nombre.")
    bpy.ops.wm.save_as_mainfile(filepath=ruta, compress=True)
    print(f"Guardado: {ruta}")


def verificar_entrada(esperado):
    actual = os.path.basename(bpy.data.filepath)
    if actual != esperado:
        raise RuntimeError(f"Esta etapa se corre sobre {esperado}, no sobre {actual}.")


def es_vidrio(mat):
    return mat is not None and mat.name.startswith(PREFIJOS_VIDRIO)


def objetos_por_rol(rol):
    return [o for o in bpy.data.objects if o.get("rol") == rol]


def contar_tris(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def mascara_uv(obj, uv_nombre, w, h, materiales=None):
    """Máscara numpy (h×w, filas desde ARRIBA) de los píxeles de una imagen w×h que caen dentro
    de algún triángulo del mapa UV `uv_nombre` de `obj`. Con `materiales` (conjunto de índices
    de material) solo cuenta las caras de esos materiales."""
    import numpy as np
    malla = obj.data
    malla.calc_loop_triangles()
    uv = malla.uv_layers[uv_nombre].data
    masc = np.zeros((h, w), dtype=bool)
    for t in malla.loop_triangles:
        if materiales is not None and t.material_index not in materiales:
            continue
        pts = np.array([uv[l].uv for l in t.loops]) * (w, h)
        pts[:, 1] = h - pts[:, 1]
        x0, y0 = np.floor(pts.min(0)).astype(int)
        x1, y1 = np.ceil(pts.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        if x1 <= x0 or y1 <= y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = pts
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        masc[y0:y1, x0:x1] |= (l1 >= -0.01) & (l2 >= -0.01) & (l1 + l2 <= 1.01)
    return masc
