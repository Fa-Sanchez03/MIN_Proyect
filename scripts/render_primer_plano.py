"""
Render de cerca de piezas, de frente a la cara que usa un material (no modifica el .blend).
Sirve para revisar cómo se ve una textura sobre el modelo 3D.

  blender -b <archivo>.blend --python scripts/render_primer_plano.py -- <etiqueta> Objeto:Material ...
  ej.: ... -- despues Mitra:P_Mitra Cuadro_Crucifixion:P_Cuadro

Salida: reportes/primer_plano/<Objeto>_<etiqueta>.png
Se ocultan el vidrio y los paneles para que no tapen la pieza.
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

CARPETA = os.path.join(comun.REPORTES, "primer_plano")


def es_vidrio(o):
    return any(s.material and s.material.name.startswith(comun.PREFIJOS_VIDRIO) for s in o.material_slots)


def buscar_frente(esc, centro, tam, normal):
    """Dirección horizontal desde la pieza hacia donde hay más espacio libre (el frente de la
    vitrina, hacia la sala). Si hay empate, gana la más parecida a la normal de la cara."""
    import math
    dg = bpy.context.evaluated_depsgraph_get()
    mejores = []
    for i in range(24):
        a = 2 * math.pi * i / 24
        d = Vector((math.cos(a), math.sin(a), 0.0))
        inicio = centro + d * tam * 1.05
        hit, loc, *_ = esc.ray_cast(dg, inicio, d, distance=50.0)
        libre = (loc - inicio).length if hit else 50.0
        mejores.append((libre, d.dot(normal), d))
    maximo = max(m[0] for m in mejores)
    candidatos = [m for m in mejores if m[0] >= maximo * 0.8]
    return max(candidatos, key=lambda m: m[1])[2]


def main():
    args = comun.args_despues_de_guiones()
    etiqueta, pedidos = args[0], args[1:]
    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    esc.cycles.device = "GPU"
    esc.cycles.samples = 128
    esc.cycles.use_denoising = True
    esc.render.resolution_x = esc.render.resolution_y = 800
    esc.render.resolution_percentage = 100
    for o in bpy.data.objects:
        if es_vidrio(o) or o.get("rol") == "excluido" or any(
                c.name in comun.COLECCIONES_EXCLUIDAS for c in o.users_collection):
            o.hide_render = True
            if o.name in bpy.context.view_layer.objects:
                o.hide_set(True)  # para que tampoco lo "vea" la búsqueda del frente

    cam_data = bpy.data.cameras.new("_cam_cerca")
    cam = bpy.data.objects.new("_cam_cerca", cam_data)
    esc.collection.objects.link(cam)
    esc.camera = cam
    os.makedirs(CARPETA, exist_ok=True)

    for pedido in pedidos:
        nombre, material = pedido.split(":")
        o = bpy.data.objects[nombre]
        mw = o.matrix_world
        idx = {i for i, s in enumerate(o.material_slots) if s.material and s.material.name == material}
        normal, centro, area = Vector(), Vector(), 0.0
        puntos = []
        for f in o.data.polygons:
            if f.material_index in idx:
                n = (mw.to_3x3() @ f.normal).normalized()
                normal += n * f.area
                centro += (mw @ f.center) * f.area
                area += f.area
                puntos += [mw @ o.data.vertices[v].co for v in f.vertices]
        centro /= area
        tam = max((p - centro).length for p in puntos)
        cam_data.lens = 50
        dist = tam * 2 / (36 / 50) * 1.15  # que la cara entre en el cuadro con un poco de margen
        frente = buscar_frente(esc, centro, tam, normal)
        cam.location = centro + frente * dist
        cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.clip_start = dist * 0.05
        esc.render.filepath = os.path.join(CARPETA, f"{nombre}_{etiqueta}.png")
        bpy.ops.render.render(write_still=True)
        print(f"RENDER {nombre} ({material}) -> {esc.render.filepath}")


main()
