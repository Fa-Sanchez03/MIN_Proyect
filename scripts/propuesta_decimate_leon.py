"""
Propuesta (no guarda nada): compara Leon_Coronado original vs. reducido con Decimate.
Hace renders rápidos (Workbench) de frente y de lado para cada proporción y los junta
en reportes/propuesta_leon.png.

Uso:
  blender -b museo_parte14.blend --python scripts/propuesta_decimate_leon.py
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

PROPORCIONES = (1.0, 0.5, 0.35, 0.25)
TAM = 512

escena = bpy.context.scene
leon = bpy.data.objects["Leon_Coronado"]
partes = [bpy.data.objects[n] for n in ("Leon_Base", "Leon_Coronado", "Leon_Corona")]

# Solo el león visible
for o in escena.objects:
    o.hide_render = o not in partes

escena.render.engine = "BLENDER_WORKBENCH"
escena.display.shading.light = "STUDIO"
escena.display.shading.color_type = "SINGLE"
escena.display.shading.single_color = (0.8, 0.75, 0.65)
escena.display.shading.show_cavity = True
escena.render.resolution_x = escena.render.resolution_y = TAM
escena.render.film_transparent = False
escena.world.color = (1, 1, 1) if escena.world else None

# Centro y tamaño del león
deps = bpy.context.evaluated_depsgraph_get()
pts = [o.matrix_world @ Vector(c) for o in partes for c in o.bound_box]
centro = sum(pts, Vector()) / len(pts)
radio = max((q - centro).length for q in pts)

cam_data = bpy.data.cameras.new("cam_prop")
cam_data.lens = 85
cam = bpy.data.objects.new("cam_prop", cam_data)
escena.collection.objects.link(cam)
escena.camera = cam

# Hacia dónde mira el león: eje -Y local de su vitrina (aprox.); probamos dos ángulos
angulos = (0, 60)
mod = leon.modifiers.new("prop", "DECIMATE")
filas = []
etiquetas = []
for r in PROPORCIONES:
    mod.ratio = r
    deps.update()
    ev = leon.evaluated_get(deps)
    me = ev.to_mesh()
    tris = sum(len(pl.vertices) - 2 for pl in me.polygons)
    ev.to_mesh_clear()
    etiquetas.append(f"ratio {r}: {tris:,} tris")
    fila = []
    for ang in angulos:
        rot = leon.matrix_world.to_3x3()
        frente = rot @ Vector((0, -1, 0))
        frente.z = 0
        frente.normalize()
        a = math.radians(ang)
        d = Vector((frente.x * math.cos(a) - frente.y * math.sin(a),
                    frente.x * math.sin(a) + frente.y * math.cos(a), 0.15)).normalized()
        dist = radio / math.tan(math.atan(18 / 85)) * 1.1
        cam.location = centro + d * dist
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        ruta = os.path.join(comun.REPORTES, f"_leon_{r}_{ang}.png")
        escena.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(ruta)
        fila.append(np.array(img.pixels[:]).reshape(TAM, TAM, 4))
        bpy.data.images.remove(img)
        os.remove(ruta)
    filas.append(np.concatenate(fila, axis=1))
leon.modifiers.remove(mod)

# Una columna por proporción (cada una con frente y lado, uno encima del otro)
columnas = [np.concatenate([f[:, :TAM], f[:, TAM:]], axis=0) for f in filas]
lienzo = np.concatenate(columnas, axis=1)  # de izquierda a derecha: 1.0, 0.5, 0.35, 0.25
h, w = lienzo.shape[:2]
out = bpy.data.images.new("propuesta_leon", w, h)
out.pixels[:] = lienzo.ravel()
out.filepath_raw = os.path.join(comun.REPORTES, "propuesta_leon.png")
out.file_format = "PNG"
out.save()
print("PROPUESTA", " | ".join(etiquetas))
print("Guardado:", out.filepath_raw)
