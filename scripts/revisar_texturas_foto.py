"""
Reporte (no modifica nada): para cada textura hecha con recortes de foto, marca sobre la imagen
qué zonas usa de verdad el modelo 3D (según su mapa UV original). Lo que queda FUERA de la zona
marcada no se ve nunca, así que no hace falta limpiarlo.

  blender -b museo_parte16.blend --python scripts/revisar_texturas_foto.py

Salida: reportes/uv_<imagen>.png  (la textura; lo que no se usa queda oscurecido y con rayas)
"""
import os
import sys

import bpy
import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

IMAGENES = ["mitra.png", "infula_der.png", "infula_izq.png", "vasija_cara.png", "cuadro.png"]
p = comun.Reporte("revisar_texturas_foto")


def uv_de_nodo(obj, nodo):
    """Nombre del mapa UV que usa un nodo de imagen (el conectado o, si no, el activo para render)."""
    v = nodo.inputs["Vector"]
    if v.is_linked and v.links[0].from_node.bl_idname == "ShaderNodeUVMap":
        return v.links[0].from_node.uv_map
    capas = obj.data.uv_layers
    return next((c.name for c in capas if c.active_render), capas[0].name)


def main():
    for nombre in IMAGENES:
        img = bpy.data.images[nombre]
        w, h = img.size
        masc = np.zeros((h, w), dtype=bool)
        usos = []
        for o in bpy.data.objects:
            if o.type != "MESH":
                continue
            for i, s in enumerate(o.material_slots):
                m = s.material
                if not (m and m.node_tree):
                    continue
                for n in m.node_tree.nodes:
                    if n.bl_idname == "ShaderNodeTexImage" and n.image == img and n.name != "BAKE_TARGET":
                        uvn = uv_de_nodo(o, n)
                        masc |= comun.mascara_uv(o, uvn, w, h, materiales={i})
                        usos.append(f"{o.name} [{m.name}, UV '{uvn}']")
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]  # filas desde arriba
        sal = px.copy()
        rayas = ((np.add.outer(np.arange(h), np.arange(w)) // 6) % 2 == 0)
        fuera = ~masc
        sal[fuera] *= 0.25
        sal[fuera & rayas] = sal[fuera & rayas] * 0.5 + np.array([0.6, 0.0, 0.0]) * 0.5
        out = bpy.data.images.new("_uv", w, h, alpha=False)
        out.colorspace_settings.name = img.colorspace_settings.name
        rgba = np.concatenate([sal[::-1], np.ones((h, w, 1), np.float32)], axis=2)
        out.pixels.foreach_set(rgba.ravel())
        ruta = os.path.join(comun.REPORTES, "uv_" + nombre)
        out.filepath_raw = ruta
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        p(f"{nombre} {w}x{h}: se usa el {masc.mean() * 100:.0f} % de la imagen -> {ruta}")
        p(f"   usado por: {', '.join(usos)}")
    p.guardar()


main()
