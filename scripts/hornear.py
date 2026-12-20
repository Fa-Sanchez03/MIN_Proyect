"""
HORNEADO — lee datos/horneado.json y hornea los atlas pedidos. NO guarda el .blend
(solo escribe imágenes en horneado/), así que se puede repetir cuantas veces haga falta.

Uso:
  blender -b museo_parte16.blend --python scripts/hornear.py -- murales
  blender -b museo_parte16.blend --python scripts/hornear.py -- murales fichas
  blender -b museo_parte16.blend --python scripts/hornear.py -- sala      (todos los de sala)
  blender -b museo_parte16.blend --python scripts/hornear.py -- piezas    (todas las piezas)
  blender -b museo_parte16.blend --python scripts/hornear.py -- todos
  (también se puede dar el nombre de un atlas de pieza, p. ej. -- pieza_mitra_solideo__Mitra)

Salida por atlas de sala (en horneado/):
  <atlas>_crudo.exr     lo que sale de Cycles (32 bits, con ruido)
  <atlas>_limpio.exr    después del denoise (32 bits)
  <atlas>.png           final para la web: con la transformación de color de la escena (8 bits)

Salida por atlas de PIEZA (en horneado/piezas/), solo el material, sin la luz de la sala:
  <atlas>_color.png      color (sRGB)
  <atlas>_rugosidad.png  rugosidad (0–1)
  <atlas>_metalico.png   metálico (0–1)
  <atlas>_normal.png     relieve, solo si algún material tiene nodo Bump
  <atlas>_alfa.png       transparencia, solo si algún material la tiene
  resumen.json           por pasada: archivo, mínimo, máximo y si es de un solo valor
                         (una textura de un solo valor se puede cambiar por un número al exportar)
"""
import json
import os
import sys
import time

import bpy
import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402
import denoise  # noqa: E402

ENTRADA = "museo_parte16.blend"
CARPETA_SALIDA = os.path.join(comun.CARPETA, "horneado")
p = comun.Reporte("horneado")

# Retoque de brillo por atlas de sala, aplicado DESPUÉS del denoise y antes de guardar el PNG.
# 1.0 = sin cambio; 1.12 = 12 % más luz (en valores lineales; a la vista se nota ~5 %).
# El piso sin reflejos quedaba algo oscuro (decisión del equipo, 2026-12-20: aclararlo "solo un poco").
# Para afinarlo basta cambiar el número y volver a hornear ese atlas: -- piso
BRILLO = {"piso": 1.12}


def activar_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = tipo
        except TypeError:
            continue
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == tipo]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == tipo
            bpy.context.scene.cycles.device = "GPU"
            p(f"GPU: {tipo} -> {', '.join(d.name for d in gpus)}")
            return
    raise RuntimeError("No se encontró GPU OptiX ni CUDA.")


def preparar_escena():
    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    # El vidrio y lo excluido no participan (el vidrio se recrea en three.js)
    ocultos = 0
    for o in bpy.data.objects:
        if o.get("rol") in ("vidrio", "excluido"):
            o.hide_render = True
            ocultos += 1
    p(f"Ocultos del render durante el horneado: {ocultos} objetos (vidrio + excluidos)")


def apuntar_bake_target(objs, img):
    """En cada material de estos objetos, el nodo BAKE_TARGET pasa a ser el activo y apunta a img."""
    for o in objs:
        for s in o.material_slots:
            m = s.material
            if not (m and m.node_tree):
                continue
            nodo = m.node_tree.nodes["BAKE_TARGET"]
            nodo.image = img
            for n in m.node_tree.nodes:
                n.select = False
            nodo.select = True
            m.node_tree.nodes.active = nodo


def hornear_sala(atlas):
    esc = bpy.context.scene
    objs = [bpy.data.objects[n] for n in atlas["objetos"]]
    img = bpy.data.images[atlas["imagen"]]
    if tuple(img.size) != (atlas["resolucion"],) * 2:
        img.scale(atlas["resolucion"], atlas["resolucion"])
    pasada = atlas["pasadas"][0]
    esc.cycles.samples = int(esc.get("muestras_sala", 1024))
    apuntar_bake_target(objs, img)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.hide_select = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    p(f"[{atlas['atlas']}] {len(objs)} objetos, {atlas['resolucion']}px, "
      f"{esc.cycles.samples} muestras, pasada {pasada['tipo']} {pasada['filtro']}")
    t0 = time.time()
    bpy.ops.object.bake(type=pasada["tipo"], pass_filter=set(pasada["filtro"]),
                        uv_layer=atlas["uv"], margin=esc.render.bake.margin,
                        margin_type="EXTEND", use_clear=True, target="IMAGE_TEXTURES")
    t_bake = time.time() - t0

    os.makedirs(CARPETA_SALIDA, exist_ok=True)
    base = os.path.join(CARPETA_SALIDA, atlas["atlas"])
    guardar_exr(img, base + "_crudo.exr")

    t0 = time.time()
    limpia = denoise.denoise_imagen(img)
    t_den = time.time() - t0
    factor = BRILLO.get(atlas["atlas"], 1.0)
    if factor != 1.0:
        aclarar(limpia, factor)
        p(f"  brillo x{factor} (ver BRILLO al inicio del script)")
    guardar_exr(limpia, base + "_limpio.exr")

    # PNG final: Blender aplica la transformación de color de la escena (Standard, exposición…)
    ajustes = esc.render.image_settings
    ajustes.file_format, ajustes.color_mode, ajustes.color_depth = "PNG", "RGB", "8"
    limpia.save_render(base + ".png", scene=esc)
    p(f"  horneado {t_bake:.0f} s + denoise {t_den:.0f} s -> {base}.png")


# ---------------------------------------------------------------- piezas
CARPETA_PIEZAS = os.path.join(CARPETA_SALIDA, "piezas")


class Cambios:
    """Anota cada cambio temporal en un socket para deshacerlo al terminar la pasada.
    Los materiales se comparten entre piezas, así que hay que dejarlos como estaban."""

    def __init__(self):
        self.lista = []

    def guardar(self, arbol, sock):
        desde = sock.links[0].from_socket if sock.is_linked else None
        self.lista.append((arbol, sock, tuple(sock.default_value) if hasattr(sock.default_value, "__len__")
                           else sock.default_value, desde))

    def poner_valor(self, arbol, sock, valor):
        self.guardar(arbol, sock)
        for l in list(sock.links):
            arbol.links.remove(l)
        sock.default_value = valor

    def conectar(self, arbol, desde, sock):
        self.guardar(arbol, sock)
        arbol.links.new(desde, sock)

    def deshacer(self):
        for arbol, sock, valor, desde in reversed(self.lista):
            for l in list(sock.links):
                arbol.links.remove(l)
            sock.default_value = valor
            if desde is not None:
                arbol.links.new(desde, sock)
        self.lista.clear()


def principled_de(objs):
    vistos = set()
    for o in objs:
        for s in o.material_slots:
            m = s.material
            if m and m.node_tree and m.name not in vistos:
                vistos.add(m.name)
                for n in m.node_tree.nodes:
                    if n.bl_idname == "ShaderNodeBsdfPrincipled":
                        yield m.node_tree, n


def pasar_a_color(cambios, arbol, b, entrada):
    """Pone en Base Color lo que tenga la entrada `entrada` (Metallic o Alpha), como gris."""
    sock = b.inputs[entrada]
    if sock.is_linked:
        cambios.conectar(arbol, sock.links[0].from_socket, b.inputs["Base Color"])
    else:
        v = sock.default_value
        cambios.poner_valor(arbol, b.inputs["Base Color"], (v, v, v, 1.0))


def sin_capas(cambios, arbol, b):
    """Apaga las capas que van encima del color difuso (brillo especular, barniz, terciopelo).
    Si no, el color difuso horneado sale ~3.5 % más oscuro que el Base Color real (medido)."""
    for nombre in ("Specular IOR Level", "Coat Weight", "Sheen Weight"):
        sock = b.inputs.get(nombre)
        if sock is not None:
            cambios.poner_valor(arbol, sock, 0.0)


def aplicar_truco(truco, objs, cambios):
    for arbol, b in principled_de(objs):
        if truco:
            sin_capas(cambios, arbol, b)
        if truco == "metalico_a_cero":
            cambios.poner_valor(arbol, b.inputs["Metallic"], 0.0)
        elif truco == "metalico_a_color":
            pasar_a_color(cambios, arbol, b, "Metallic")
            cambios.poner_valor(arbol, b.inputs["Metallic"], 0.0)
        elif truco == "alfa_a_color":
            pasar_a_color(cambios, arbol, b, "Alpha")
            cambios.poner_valor(arbol, b.inputs["Metallic"], 0.0)
            cambios.poner_valor(arbol, b.inputs["Alpha"], 1.0)
        elif truco:
            raise RuntimeError(f"Truco desconocido: {truco}")


def a_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def guardar_png_datos(img, ruta, es_color):
    """Guarda la imagen horneada como PNG de 8 bits SIN la transformación de color de la escena
    (las piezas se iluminan en three.js). Color -> sRGB; rugosidad, metálico, normal y alfa -> tal cual.
    Devuelve (mínimo, máximo) en 0–1 para saber si la textura es de un solo valor."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    rgb = a_srgb(px[:, :3]) if es_color else np.clip(px[:, :3], 0.0, 1.0)
    salida = bpy.data.images.new("_png_tmp", w, h, alpha=False, float_buffer=False)
    salida.colorspace_settings.name = "Non-Color"  # sin conversiones: los valores ya están listos
    rgba = np.concatenate([rgb, np.ones((len(rgb), 1), np.float32)], axis=1)
    salida.pixels.foreach_set(rgba.ravel())
    salida.filepath_raw = ruta
    salida.file_format = "PNG"
    salida.save()
    bpy.data.images.remove(salida)
    return float(rgb.min()), float(rgb.max())


def hornear_pieza(atlas, resumen):
    esc = bpy.context.scene
    objs = [bpy.data.objects[n] for n in atlas["objetos"]]
    res = atlas["resolucion"]
    esc.cycles.samples = int(esc.get("muestras_piezas", 16))
    os.makedirs(CARPETA_PIEZAS, exist_ok=True)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.hide_select = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    t0 = time.time()
    info = {}
    for pasada in atlas["pasadas"]:
        img = bpy.data.images.new(f"_bake_{pasada['nombre']}", res, res, alpha=False, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"  # guarda los valores crudos (lineales)
        apuntar_bake_target(objs, img)
        cambios = Cambios()
        try:
            aplicar_truco(pasada.get("truco"), objs, cambios)
            extra = {}
            if pasada["tipo"] == "NORMAL":
                extra["normal_space"] = pasada.get("espacio", "TANGENT")
            if "filtro" in pasada:
                extra["pass_filter"] = set(pasada["filtro"])
            bpy.ops.object.bake(type=pasada["tipo"], uv_layer=atlas["uv"], margin=esc.render.bake.margin,
                                margin_type="EXTEND", use_clear=True, target="IMAGE_TEXTURES", **extra)
        finally:
            cambios.deshacer()
        ruta = os.path.join(CARPETA_PIEZAS, f"{atlas['atlas']}_{pasada['nombre']}.png")
        vmin, vmax = guardar_png_datos(img, ruta, es_color=pasada["nombre"] == "color")
        bpy.data.images.remove(img)
        uniforme = vmax - vmin < 2 / 255
        info[pasada["nombre"]] = {"archivo": os.path.relpath(ruta, comun.CARPETA).replace("\\", "/"),
                                  "min": round(vmin, 4), "max": round(vmax, 4), "uniforme": uniforme}
    resumen[atlas["atlas"]] = {"pieza_id": atlas["pieza_id"], "objetos": atlas["objetos"],
                               "resolucion": res, "pasadas": info}
    marcas = ", ".join(f"{k}{' (un solo valor)' if v['uniforme'] else ''}" for k, v in info.items())
    p(f"[{atlas['atlas']}] {res}px {time.time() - t0:.0f} s: {marcas}")


def aclarar(img, factor):
    """Multiplica el color (no el canal alfa) de una imagen float por `factor`."""
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    px[:, :3] *= factor
    img.pixels.foreach_set(px.ravel())
    img.update()


def guardar_exr(img, ruta):
    esc = bpy.context.scene
    ajustes = esc.render.image_settings
    ajustes.file_format, ajustes.color_mode, ajustes.color_depth = "OPEN_EXR", "RGB", "32"
    ajustes.exr_codec = "ZIP"
    img.save_render(ruta, scene=esc)


def main():
    comun.verificar_entrada(ENTRADA)
    pedidos = comun.args_despues_de_guiones()
    if not pedidos:
        raise RuntimeError("Indica qué atlas hornear, por ejemplo: -- murales")
    with open(os.path.join(comun.DATOS, "horneado.json"), encoding="utf-8") as f:
        todos = json.load(f)["atlas"]
    if "todos" in pedidos:
        elegidos = todos
    elif "sala" in pedidos:
        elegidos = [a for a in todos if a["tipo"] == "sala"]
    elif "piezas" in pedidos:
        elegidos = [a for a in todos if a["tipo"] == "pieza"]
    else:
        elegidos = [a for a in todos if a["atlas"] in pedidos]
        faltan = set(pedidos) - {a["atlas"] for a in elegidos}
        if faltan:
            raise RuntimeError(f"No existen esos atlas: {faltan}")

    activar_gpu()
    preparar_escena()
    t0 = time.time()
    resumen = {}
    for atlas in elegidos:
        if atlas["tipo"] == "sala":
            hornear_sala(atlas)
        else:
            hornear_pieza(atlas, resumen)
    if resumen:
        # Se mezcla con el resumen anterior, para poder hornear piezas sueltas sin perder las demás
        ruta = os.path.join(CARPETA_PIEZAS, "resumen.json")
        anterior = {}
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as f:
                anterior = json.load(f)
        anterior.update(resumen)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(anterior.items())), f, ensure_ascii=False, indent=1)
        p(f"Resumen de piezas: {ruta}")
    p(f"Tiempo total: {time.time() - t0:.0f} s")
    p.guardar()


main()
