"""
Prueba 1:1: renderiza la vista de una cámara dos veces con Cycles:
  A) materiales originales
  B) los objetos de un atlas muestran SOLO su textura horneada (emisión pura = lo que hará
     MeshBasicMaterial en three.js)
y compara los píxeles. No guarda el .blend.

Uso:
  blender -b museo_parte16.blend --python scripts/comparar_horneado.py -- murales Camara_Fondo
  blender -b museo_parte16.blend --python scripts/comparar_horneado.py -- sala Camara_Pasillo
Salida: reportes/comparar_<atlas>_<camara>.png (arriba A, abajo B) y la diferencia en el log.
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

atlas_nombre, camara = comun.args_despues_de_guiones()[:2]
esc = bpy.context.scene
esc.camera = bpy.data.objects[camara]
esc.render.engine = "CYCLES"
esc.cycles.device = "GPU"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.refresh_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
esc.cycles.samples = 256
esc.cycles.use_denoising = True
esc.render.resolution_x, esc.render.resolution_y, esc.render.resolution_percentage = 1280, 720, 100
esc.render.image_settings.file_format = "PNG"
for o in bpy.data.objects:  # igual que en el horneado
    if o.get("rol") in ("vidrio", "excluido"):
        o.hide_render = True

with open(os.path.join(comun.DATOS, "horneado.json"), encoding="utf-8") as f:
    todos = json.load(f)["atlas"]
# "sala" = todos los atlas de sala a la vez; si no, uno solo
lista = [a for a in todos if a["tipo"] == "sala"] if atlas_nombre == "sala" else \
        [a for a in todos if a["atlas"] == atlas_nombre]


def render(ruta):
    esc.render.filepath = ruta
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(ruta)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)[..., :3]
    bpy.data.images.remove(img)
    return px


tmp = bpy.app.tempdir
a = render(os.path.join(tmp, "a.png"))

# B: material de emisión con la textura horneada limpia (lineal). Ambos renders pasan por la
# misma transformación de color, así que se compara el horneado en sí.
for atlas in lista:
    img = bpy.data.images.load(os.path.join(comun.CARPETA, "horneado", atlas["atlas"] + "_limpio.exr"))
    mat = bpy.data.materials.new("_horneado_" + atlas["atlas"])
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = comun.UV_HORNEADO
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    for n in atlas["objetos"]:
        o = bpy.data.objects[n]
        for s in o.material_slots:
            s.link = "OBJECT"
            s.material = mat
b = render(os.path.join(tmp, "b.png"))

dif = np.abs(a - b).mean(axis=2)
cambiados = dif > 0.002  # píxeles donde se ven los objetos del atlas
p = comun.Reporte(f"comparar_{atlas_nombre}_{camara}")
if cambiados.any():
    p(f"Píxeles del atlas en pantalla: {cambiados.mean():.1%}")
    p(f"Diferencia media en esos píxeles: {dif[cambiados].mean():.4f} (0–1)  |  "
      f"percentil 95: {np.percentile(dif[cambiados], 95):.4f}")
    p(f"Brillo medio original: {a[cambiados].mean():.4f}  horneado: {b[cambiados].mean():.4f}  "
      f"(razón {b[cambiados].mean() / max(a[cambiados].mean(), 1e-6):.3f})")
else:
    p("Los objetos del atlas no se ven desde esta cámara.")
lienzo = np.concatenate([b, a], axis=0)  # Blender guarda de abajo hacia arriba: A queda arriba
h, w = lienzo.shape[:2]
res = bpy.data.images.new("cmp", w, h)
res.pixels[:] = np.concatenate([lienzo, np.ones((h, w, 1), np.float32)], axis=2).ravel()
res.filepath_raw = os.path.join(comun.REPORTES, f"comparar_{atlas_nombre}_{camara}.png")
res.file_format = "PNG"
res.save()
p(f"Imagen: {res.filepath_raw}")
p.guardar()
