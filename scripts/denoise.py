"""
Quita el ruido de una imagen horneada usando el nodo Denoise (Open Image Denoise) del
compositor de Blender. El horneado de Cycles NO aplica denoise por sí solo (la opción
"Denoise" del render solo afecta renders normales), por eso se hace en un paso aparte.

Se puede importar (denoise_imagen) o correr solo para probar:
  blender -b --factory-startup --python scripts/denoise.py -- prueba
"""
import os
import sys
import time

import bpy
import numpy as np


def denoise_imagen(img, calidad="HIGH"):
    """Devuelve una imagen nueva (float) con el ruido de `img` quitado. No modifica `img`."""
    escena_original = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    escena = bpy.data.scenes.new("_denoise")
    escena.render.resolution_x, escena.render.resolution_y = img.size
    escena.render.resolution_percentage = 100
    escena.render.use_compositing = True
    escena.render.use_sequencer = False
    # Sin transformar colores: queremos los valores tal cual (lineales)
    escena.view_settings.view_transform = "Standard"
    escena.view_settings.look = "None"
    escena.display_settings.display_device = "sRGB"
    # Resultado intermedio en EXR de 32 bits (lineal, sin pérdida)
    escena.render.image_settings.file_format = "OPEN_EXR"
    escena.render.image_settings.color_depth = "32"

    arbol = bpy.data.node_groups.new("_denoise", "CompositorNodeTree")
    arbol.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    escena.compositing_node_group = arbol
    n_img = arbol.nodes.new("CompositorNodeImage")
    n_img.image = img
    n_den = arbol.nodes.new("CompositorNodeDenoise")
    for nombre, valor in (("prefilter", "ACCURATE"), ("quality", calidad)):
        if hasattr(n_den, nombre):
            setattr(n_den, nombre, valor)
    n_hdr = n_den.inputs.get("HDR")
    if n_hdr is not None and not n_hdr.is_linked:
        n_hdr.default_value = True
    n_out = arbol.nodes.new("NodeGroupOutput")
    arbol.links.new(n_img.outputs["Image"], n_den.inputs["Image"])
    arbol.links.new(n_den.outputs["Image"], n_out.inputs[0])

    if bpy.context.window:
        bpy.context.window.scene = escena
    with bpy.context.temp_override(scene=escena):
        bpy.ops.render.render(scene=escena.name)
    resultado = bpy.data.images["Render Result"]
    # Copiar los píxeles del resultado (se lee guardándolo como EXR temporal)
    tmp = os.path.join(bpy.app.tempdir, f"_denoise_{img.name}.exr")
    resultado.save_render(tmp, scene=escena)
    limpia = bpy.data.images.load(tmp)
    limpia.colorspace_settings.name = img.colorspace_settings.name
    limpia.name = img.name + "_denoise"
    limpia.pack()
    os.remove(tmp)

    if bpy.context.window:
        bpy.context.window.scene = escena_original
    bpy.data.scenes.remove(escena)
    bpy.data.node_groups.remove(arbol)
    return limpia


def _prueba():
    """Imagen sintética: degradado suave + ruido fuerte. Mide cuánto ruido queda."""
    w, h = 1024, 1024
    x, y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    limpio = np.stack([0.2 + 0.6 * x, 0.3 + 0.4 * y, 0.5 * np.ones_like(x)], axis=-1)
    rng = np.random.default_rng(0)
    ruidoso = np.clip(limpio + rng.normal(0, 0.15, limpio.shape), 0, None)
    rgba = np.concatenate([ruidoso, np.ones((h, w, 1))], axis=-1).astype(np.float32)
    img = bpy.data.images.new("prueba_ruido", w, h, float_buffer=True)
    img.pixels.foreach_set(rgba.ravel())
    t0 = time.time()
    salida = denoise_imagen(img)
    dt = time.time() - t0
    px = np.empty(w * h * 4, dtype=np.float32)
    salida.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[..., :3]
    err_antes = float(np.sqrt(np.mean((ruidoso - limpio) ** 2)))
    err_despues = float(np.sqrt(np.mean((px - limpio) ** 2)))
    print(f"DENOISE_PRUEBA tamaño={salida.size[0]}x{salida.size[1]} tiempo={dt:.1f}s "
          f"error_antes={err_antes:.4f} error_despues={err_despues:.4f} "
          f"mejora={err_antes / max(err_despues, 1e-9):.1f}x", flush=True)


if __name__ == "__main__" and "prueba" in sys.argv:
    _prueba()
